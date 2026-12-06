#!/usr/bin/env python3
"""Cloudflare zone analytics -> Prometheus metrics.

Why this exists rather than an off-the-shelf exporter: the published ones query
`httpRequests1mGroups` (one-minute granularity), which Cloudflare does not serve to Free
plan zones - the API answers "zone does not have access to the path". lablabs'
FREE_TIER=true path emits nothing at all in its only released image (0.2.3 / latest, same
digest). The datasets a Free zone CAN serve are `httpRequestsAdaptiveGroups` and
`httpRequests1hGroups`, both verified against this zone before this file was written.

Standard library only - no pip install, no requirements file, nothing to resolve at build
time. It runs the stock python image with this script mounted from a ConfigMap.

Metrics are GAUGES over a rolling window, not counters: Cloudflare reports an aggregate for
a time range, and faking a monotonic counter from that would produce nonsense the first
time the window rolled. Graph them directly; do not wrap them in rate().

Scrapes never wait on Cloudflare. A background thread refreshes the data every
REFRESH_SECONDS and /metrics serves the last good copy. On 2026-12-06 one
`httpRequestsAdaptiveGroups` alias started taking ~30s to answer. Back then a scrape
queried Cloudflare inline with a 20s timeout, so every scrape failed and the dashboard
went blank. Serving from a background cache keeps a scrape quick however slow the API is.
Data older than MAX_STALE_SECONDS is dropped, so the panels show a gap rather than going
on showing old numbers.
"""
import json
import os
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API = "https://api.cloudflare.com/client/v4/graphql"

TOKEN = os.environ.get("CF_API_TOKEN", "")
ZONE_ID = os.environ.get("CF_ZONE_ID", "")
ZONE_NAME = os.environ.get("CF_ZONE_NAME", ZONE_ID)
PORT = int(os.environ.get("LISTEN_PORT", "9199"))
WINDOW = int(os.environ.get("WINDOW_SECONDS", "3600"))      # rolling window for adaptive
REFRESH = int(os.environ.get("REFRESH_SECONDS", "60"))      # start-to-start, background
TIMEOUT = int(os.environ.get("HTTP_TIMEOUT_SECONDS", "60"))
MAX_STALE = int(os.environ.get("MAX_STALE_SECONDS", "900"))  # then drop the series

if not TOKEN or not ZONE_ID:
    sys.exit("CF_API_TOKEN and CF_ZONE_ID are required")

# One request per breakdown, run in parallel. A single combined request takes as long as
# Cloudflare's slowest alias plus the rest, and one slow alias then fails all of them.
# Separate requests let each breakdown succeed or fail on its own, and each keeps its last
# good value. Cloudflare's GraphQL groups datasets aggregate to a single row when no
# `dimensions` are selected, which is what the totals want. Selecting a dimension groups
# by it instead. 6 requests a minute is far inside the GraphQL rate limit.
_ADAPTIVE = ('httpRequestsAdaptiveGroups(limit:%(limit)d,'
             'filter:{datetime_geq:"%%(from)s",datetime_lt:"%%(to)s"}){%(fields)s}')
QUERIES = {
    "total": _ADAPTIVE % {"limit": 1, "fields": "count sum{edgeResponseBytes}"},
    "byStatus": _ADAPTIVE % {"limit": 60, "fields": "count dimensions{edgeResponseStatus}"},
    "byCountry": _ADAPTIVE % {"limit": 60, "fields": "count dimensions{clientCountryName}"},
    "byCache": _ADAPTIVE % {"limit": 20, "fields": "count dimensions{cacheStatus}"},
    "byHost": _ADAPTIVE % {"limit": 30, "fields": "count dimensions{clientRequestHTTPHost}"},
    "daily": ('httpRequests1hGroups(limit:1,'
              'filter:{datetime_geq:"%(day)s",datetime_lt:"%(to)s"}){'
              'sum{threats pageViews} uniq{uniques}}'),
}


def _graphql(key, params):
    """Run one breakdown's query and return its rows."""
    query = '{viewer{zones(filter:{zoneTag:"%s"}){%s: %s}}}' % (
        ZONE_ID, key, QUERIES[key] % params)
    req = urllib.request.Request(
        API, data=json.dumps({"query": query}).encode(),
        headers={"Authorization": "Bearer " + TOKEN,
                 "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        payload = json.load(r)

    # GraphQL answers 200 with an `errors` array, so a bare status check proves nothing.
    if payload.get("errors"):
        raise RuntimeError("; ".join(e.get("message", "?") for e in payload["errors"])[:300])
    zones = (payload.get("data") or {}).get("viewer", {}).get("zones") or []
    if not zones:
        raise RuntimeError("no zones returned - is the token scoped to this zone?")
    return zones[0].get(key) or []


# key -> (rows, unix time fetched). Only the refresh thread writes it. It swaps in a whole
# new dict, so a reader always sees one consistent snapshot.
_data = {}
_status = {"ok": False, "duration": 0.0, "attempt_at": 0.0, "errors": {}}


def refresh():
    global _data
    now = datetime.now(timezone.utc).replace(microsecond=0)
    params = {
        "from": (now - timedelta(seconds=WINDOW)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "day": (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    started = time.time()
    with ThreadPoolExecutor(max_workers=len(QUERIES)) as pool:
        futures = {k: pool.submit(_graphql, k, params) for k in QUERIES}
    data, errors = dict(_data), {}
    for key, fut in futures.items():
        try:
            data[key] = (fut.result(), time.time())
        except Exception as exc:                              # noqa: BLE001
            # Never leak the token into an error string.
            errors[key] = str(exc).replace(TOKEN, "<redacted>")[:300]
    _data = data
    _status.update(ok=not errors, duration=round(time.time() - started, 4),
                   attempt_at=started, errors=errors)
    if errors:
        print("refresh failed for " + ", ".join(f"{k}: {v}" for k, v in errors.items()),
              flush=True)


def refresh_loop():
    while True:
        started = time.time()
        try:
            refresh()
        except Exception as exc:                              # noqa: BLE001
            # Keep the loop alive whatever happens, or the data would silently freeze.
            print("refresh crashed: " + str(exc).replace(TOKEN, "<redacted>"), flush=True)
        time.sleep(max(0.0, REFRESH - (time.time() - started)))


def _fresh(key):
    """Rows for a breakdown, or None if it has never loaded or is too old to show."""
    entry = _data.get(key)
    if entry is None or time.time() - entry[1] > MAX_STALE:
        return None
    return entry[0]


def _esc(v):
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def _series(out, name, value, **labels):
    labels.setdefault("zone", ZONE_NAME)
    lbl = ",".join(f'{k}="{_esc(v)}"' for k, v in sorted(labels.items()))
    out.append(f"{name}{{{lbl}}} {value}")


def render():
    out = []

    def head(name, kind, help_):
        out.append(f"# HELP {name} {help_}")
        out.append(f"# TYPE {name} {kind}")

    status = dict(_status)
    head("cloudflare_exporter_up", "gauge",
         "1 if every query in the last Cloudflare refresh succeeded")
    _series(out, "cloudflare_exporter_up", 1 if status["ok"] else 0)

    head("cloudflare_exporter_scrape_duration_seconds", "gauge",
         "Seconds the last background refresh spent querying the Cloudflare GraphQL API")
    _series(out, "cloudflare_exporter_scrape_duration_seconds", status["duration"])

    head("cloudflare_exporter_window_seconds", "gauge",
         "Width of the rolling window the request metrics are summed over")
    _series(out, "cloudflare_exporter_window_seconds", WINDOW)

    head("cloudflare_exporter_data_age_seconds", "gauge",
         "Seconds since each breakdown was last fetched successfully")
    for key in QUERIES:
        if key in _data:
            _series(out, "cloudflare_exporter_data_age_seconds",
                    round(time.time() - _data[key][1], 1), query=key)

    for key, err in status["errors"].items():
        out.append(f"# last error ({key}): {err}")

    total_rows = _fresh("total")
    if total_rows is not None:
        total = (total_rows or [{}])[0]
        head("cloudflare_zone_requests", "gauge",
             "Requests served at the Cloudflare edge over the rolling window")
        _series(out, "cloudflare_zone_requests", total.get("count", 0))

        head("cloudflare_zone_response_bytes", "gauge",
             "Bytes returned from the Cloudflare edge over the rolling window")
        _series(out, "cloudflare_zone_response_bytes",
                (total.get("sum") or {}).get("edgeResponseBytes", 0))

    for metric, key, dim, label, help_ in (
        ("cloudflare_zone_requests_by_status", "byStatus", "edgeResponseStatus", "status",
         "Requests by HTTP status returned at the edge"),
        ("cloudflare_zone_requests_by_country", "byCountry", "clientCountryName", "country",
         "Requests by client country"),
        ("cloudflare_zone_requests_by_cache_status", "byCache", "cacheStatus", "cache_status",
         "Requests by edge cache disposition"),
        ("cloudflare_zone_requests_by_host", "byHost", "clientRequestHTTPHost", "host",
         "Requests by requested hostname"),
    ):
        rows = _fresh(key)
        if rows is None:
            continue
        head(metric, "gauge", help_ + " over the rolling window")
        for row in rows:
            value = (row.get("dimensions") or {}).get(dim)
            if value is None or value == "":
                value = "unknown"
            _series(out, metric, row.get("count", 0), **{label: value})

    # threats / pageViews / uniques only exist in the 1h dataset, and are reported over a
    # fixed 24h window rather than the rolling one - hence the _24h suffix. Conflating the
    # two windows in one metric name would be a lie that is very hard to spot on a graph.
    daily_rows = _fresh("daily")
    if daily_rows is not None:
        daily = (daily_rows or [{}])[0]
        dsum = daily.get("sum") or {}
        for metric, value, help_ in (
            ("cloudflare_zone_threats_24h", dsum.get("threats", 0),
             "Requests Cloudflare classified as threats in the last 24h"),
            ("cloudflare_zone_pageviews_24h", dsum.get("pageViews", 0),
             "Page views in the last 24h"),
            ("cloudflare_zone_uniques_24h", (daily.get("uniq") or {}).get("uniques", 0),
             "Unique visitors in the last 24h"),
        ):
            head(metric, "gauge", help_)
            _series(out, metric, value)

    return "\n".join(out) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):                                          # noqa: N802
        path = self.path.split("?")[0]
        # Liveness/readiness land here, NOT on /metrics: probing /metrics would make
        # every probe cycle render the full exposition only for the kubelet to throw
        # the body away.
        if path in ("/healthz", "/-/healthy"):
            self._respond(b"ok\n", "text/plain; charset=utf-8")
            return
        if path not in ("/metrics", "/"):
            self.send_error(404)
            return
        self._respond(render().encode(),
                      "text/plain; version=0.0.4; charset=utf-8")

    def _respond(self, body, content_type):
        try:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # The kubelet's HTTP probe reads the status line and hangs up without
            # draining the body, so the write fails. That is normal client behaviour,
            # not an exporter fault - left unhandled it prints a traceback per probe.
            pass

    def log_message(self, *args):
        pass        # the access log adds nothing and would be one line per scrape


class Server(ThreadingHTTPServer):
    """Keeps a client hanging up mid-response out of the log."""

    daemon_threads = True

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            return
        super().handle_error(request, client_address)


if __name__ == "__main__":
    print(f"serving Cloudflare metrics for {ZONE_NAME} on :{PORT}"
          f" (window {WINDOW}s, refresh {REFRESH}s, timeout {TIMEOUT}s)", flush=True)
    threading.Thread(target=refresh_loop, name="refresh", daemon=True).start()
    Server(("", PORT), Handler).serve_forever()
