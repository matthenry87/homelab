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
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API = "https://api.cloudflare.com/client/v4/graphql"

TOKEN = os.environ.get("CF_API_TOKEN", "")
ZONE_ID = os.environ.get("CF_ZONE_ID", "")
ZONE_NAME = os.environ.get("CF_ZONE_NAME", ZONE_ID)
PORT = int(os.environ.get("LISTEN_PORT", "9199"))
WINDOW = int(os.environ.get("WINDOW_SECONDS", "3600"))      # rolling window for adaptive
CACHE_TTL = int(os.environ.get("CACHE_SECONDS", "55"))      # < scrape interval (60s)
TIMEOUT = int(os.environ.get("HTTP_TIMEOUT_SECONDS", "20"))

if not TOKEN or not ZONE_ID:
    sys.exit("CF_API_TOKEN and CF_ZONE_ID are required")

# One request covers every breakdown. Cloudflare's GraphQL groups datasets aggregate to a
# single row when no `dimensions` are selected, which is exactly what the totals want;
# selecting a dimension groups by it instead.
QUERY = """
{viewer{zones(filter:{zoneTag:"%(zone)s"}){
  total: httpRequestsAdaptiveGroups(limit:1,filter:{datetime_geq:"%(from)s",datetime_lt:"%(to)s"}){
    count sum{edgeResponseBytes}}
  byStatus: httpRequestsAdaptiveGroups(limit:60,filter:{datetime_geq:"%(from)s",datetime_lt:"%(to)s"}){
    count dimensions{edgeResponseStatus}}
  byCountry: httpRequestsAdaptiveGroups(limit:60,filter:{datetime_geq:"%(from)s",datetime_lt:"%(to)s"}){
    count dimensions{clientCountryName}}
  byCache: httpRequestsAdaptiveGroups(limit:20,filter:{datetime_geq:"%(from)s",datetime_lt:"%(to)s"}){
    count dimensions{cacheStatus}}
  byHost: httpRequestsAdaptiveGroups(limit:30,filter:{datetime_geq:"%(from)s",datetime_lt:"%(to)s"}){
    count dimensions{clientRequestHTTPHost}}
  daily: httpRequests1hGroups(limit:1,filter:{datetime_geq:"%(day)s",datetime_lt:"%(to)s"}){
    sum{threats pageViews} uniq{uniques}}
}}}
"""


def _graphql():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    params = {
        "zone": ZONE_ID,
        "from": (now - timedelta(seconds=WINDOW)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "day": (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    body = json.dumps({"query": QUERY % params}).encode()
    req = urllib.request.Request(
        API, data=body,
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
    return zones[0]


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

    started = time.time()
    try:
        z = _graphql()
        err = ""
    except Exception as exc:                                  # noqa: BLE001
        # Never leak the token into an error string.
        err = str(exc).replace(TOKEN, "<redacted>")[:300]
        z = None

    head("cloudflare_exporter_up", "gauge",
         "1 if the last Cloudflare GraphQL query succeeded")
    _series(out, "cloudflare_exporter_up", 0 if z is None else 1)

    head("cloudflare_exporter_scrape_duration_seconds", "gauge",
         "Seconds spent querying the Cloudflare GraphQL API")
    _series(out, "cloudflare_exporter_scrape_duration_seconds",
            round(time.time() - started, 4))

    head("cloudflare_exporter_window_seconds", "gauge",
         "Width of the rolling window the request metrics are summed over")
    _series(out, "cloudflare_exporter_window_seconds", WINDOW)

    if z is None:
        out.append(f'# last error: {err}')
        return "\n".join(out) + "\n"

    total = (z.get("total") or [{}])[0]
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
        head(metric, "gauge", help_ + " over the rolling window")
        for row in z.get(key) or []:
            value = (row.get("dimensions") or {}).get(dim)
            if value is None or value == "":
                value = "unknown"
            _series(out, metric, row.get("count", 0), **{label: value})

    # threats / pageViews / uniques only exist in the 1h dataset, and are reported over a
    # fixed 24h window rather than the rolling one - hence the _24h suffix. Conflating the
    # two windows in one metric name would be a lie that is very hard to spot on a graph.
    daily = (z.get("daily") or [{}])[0]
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


_cache = {"at": 0.0, "body": ""}
_lock = threading.Lock()


def cached_render():
    """Cloudflare's GraphQL API is rate limited, so a burst of scrapes must not become a
    burst of upstream queries."""
    with _lock:
        if time.time() - _cache["at"] > CACHE_TTL or not _cache["body"]:
            _cache["body"] = render()
            _cache["at"] = time.time()
        return _cache["body"]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):                                          # noqa: N802
        path = self.path.split("?")[0]
        # Liveness/readiness land here, NOT on /metrics: probing /metrics would make
        # every probe cycle serve the full exposition (and, on a cold cache, call the
        # Cloudflare API) only for the kubelet to throw the body away.
        if path in ("/healthz", "/-/healthy"):
            self._respond(b"ok\n", "text/plain; charset=utf-8")
            return
        if path not in ("/metrics", "/"):
            self.send_error(404)
            return
        self._respond(cached_render().encode(),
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
          f" (window {WINDOW}s, cache {CACHE_TTL}s)", flush=True)
    Server(("", PORT), Handler).serve_forever()
