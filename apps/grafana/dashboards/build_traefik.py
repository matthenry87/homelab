#!/usr/bin/env python3
"""Generate the Traefik Gateway dashboard for Grafana 12.4.

The edge of the cluster: what came in, which route served it, which backend answered,
how long it took, and whether the certificate is still good. Shares its panel builders
and palette with the Talos and networking dashboards (_panels.py) so all three read as
one system.

Writes one file, traefik.json, for the Grafana ConfigMap. Unlike build_networking.py
there is no second `*-dashboard.json` resource form: that one exists because the
networking dashboard was pushed through the API before its PR landed, and the two copies
have to avoid a uid collision (which is why networking.json carries no uid, while
talos-k8s-cluster.json does). This dashboard only ever arrives through git, so it gets a
stable uid in the one file and nothing to diverge from.

HONESTY NOTE, because the other builders in this directory can claim more: every query
in the Talos and networking dashboards was run against live VictoriaMetrics first. These
could not be - Traefik is being deployed in the same change set, so none of these series
exist yet. What was verified instead is the *schema*, read out of Traefik v3.7.19's own
source (pkg/observability/metrics/prometheus.go) rather than from docs or memory:

  traefik_config_reloads_total                                      (counter)
  traefik_config_last_reload_success                                (gauge, unix seconds)
  traefik_open_connections{entrypoint, protocol}                    (gauge)
  traefik_tls_certs_not_after{cn, serial, sans}                     (gauge, unix seconds)
  traefik_entrypoint_requests_total{code, method, protocol, entrypoint}
  traefik_entrypoint_request_duration_seconds{...same labels..., le}
  traefik_entrypoint_requests_bytes_total / _responses_bytes_total  {...same labels...}
  traefik_router_requests_total{code, method, protocol, router, service}
  traefik_router_request_duration_seconds{...same labels..., le}
  traefik_service_requests_total{code, method, protocol, service}
  traefik_service_request_duration_seconds{...same labels..., le}
  traefik_service_retries_total{service}
  traefik_service_server_up{service, url}                           (gauge)

So the metric names and label names are right. The LABEL VALUES were still unverified when
this was written; they have since been read off the live series (2026-12-06), and the
Gateway API provider names a router:

  httproute-<ns>-<route>-gw-traefik-traefik-gateway-ep-<listener>-0-<hash>@kubernetesgateway
  e.g. httproute-home-grafana-gw-traefik-traefik-gateway-ep-websecure-0-f05105e4b76a@...

which is what NO_WS below matches on. Services get the same name with a `-svc-...-0` or
`-wrr` suffix. Re-check with a port-forward rather than gcx - the `homelab` gcx context
still points at 192.168.50.222, the VIP Grafana gave up when it moved behind the Gateway:

  kubectl -n monitoring port-forward svc/vmsingle 18428:8428
  curl -s localhost:18428/api/v1/label/router/values

Every panel that depends on those values carries a noValue saying so.
"""
import json

from _panels import *   # noqa: F403 - panel builders, palette, Layout, THR, fixed, ...

# addInternals is false, so there is nothing internal to filter out here - but being
# explicit about the job keeps these queries correct if anything else ever exports
# traefik_* series.
J = 'job=~".*traefik.*"'
PENDING = "Needs the Traefik Gateway deployed; no series exist until then."
LABELS = ("Router/service labels are named by the Gateway API provider: "
          "httproute-<ns>-<route>-gw-traefik-traefik-gateway-ep-<listener>-0-<hash>"
          "@kubernetesgateway. Verified live 2026-12-06.")

# Every LATENCY panel computes its quantile over the EXPLICIT buckets only - le!="+Inf".
# That, and not a list of route names, is what keeps a websocket out of them.
#
# Traefik observes a duration when the request COMPLETES, so a browser tab held open for an
# hour arrives as one observation of ~3600s at the moment it closes. Measured here against
# live VictoriaMetrics on 2026-12-06: Grafana's route had 458 requests, a _sum of 3649s and
# exactly ONE observation past 10s - its own Live websocket - while all of Home Assistant
# summed to 14s.
#
# A single observation like that does not move a p95 by itself: 1 in 460 is 0.2%, and
# Grafana's p95 reads 0.08s with it in the data. The real failure mode is narrower - a
# rate() window where socket closures are a large share of the completions, i.e. a quiet
# night when the always-open Home Assistant tab finally closes, which sends the quantile to
# hours. An earlier version of this file excluded HA's router by name; that was aimed at the
# wrong route (Grafana is the one holding an hour-long socket) and overstated the effect.
#
# Dropping the +Inf bucket removes those observations from the quantile outright: a request
# longer than the top bucket appears in no explicit bucket, so it leaves the denominator
# with it. The panels then read "p95 among requests that finished inside the top bucket",
# for every route, with nothing to maintain when routes come and go. The tail is not hidden
# either - "Requests past the top bucket" below counts exactly what this drops.
#
# CAVEAT, and the reason this is commented at length: it works because VictoriaMetrics
# tolerates a histogram that is not +Inf-terminated. Prometheus's own histogram_quantile
# returns NaN without that bucket, so this query does not port to a Prometheus datasource.
# Verified on VM: 0.0804s over explicit buckets vs 0.0834s including +Inf.
JB = f'{J}, le!="+Inf"'

# The top explicit bucket AS A LABEL VALUE, for the panel that counts what the quantiles
# drop. It is "10.0", not "10": the series are stored with the trailing .0 and `le="10"`
# matches nothing at all (same for 1.0 and 5.0, while 2.5 and 0.005 keep their spelling).
TOP = "10.0"

lat_thr = THR(("#34D399", None), ("#FBBF24", 0.3), ("#FB923C", 1.0), ("#F87171", 2.5))
err_thr = THR(("#34D399", None), ("#FBBF24", 1), ("#F87171", 5))
# Certificate expiry, in days. Let's Encrypt certs are 90 days and cert-manager renews at
# 30 days remaining, so anything under 21 means renewal has actually failed.
cert_thr = THR(("#F87171", None), ("#FB923C", 14), ("#FBBF24", 21), ("#34D399", 30))

L = Layout()

# ─────────────────────────── HERO ───────────────────────────
L.add([
    (stat("REQUESTS/s", [(f'sum(rate(traefik_entrypoint_requests_total{{{J}}}[{RI}]))', "")],
          unit="reqps", decimals=2, graph="area", color=fixed(CYAN), textsize=26,
          novalue="—",
          desc="Everything arriving on any entrypoint, LAN and tunnel together. "
               "Measured baseline before Traefik existed was ~856 requests/hour at the "
               "Cloudflare edge, so expect roughly 0.2-0.3/s plus LAN traffic."), 3, 4),

    (stat("ERROR RATE", [(f'100 * sum(rate(traefik_entrypoint_requests_total{{{J}, code=~"5.."}}[{RI}])) '
                          f'/ clamp_min(sum(rate(traefik_entrypoint_requests_total{{{J}}}[{RI}])), 0.001)', "")],
          unit="percent", decimals=2, graph="area", colormode="value",
          thresholds=err_thr, color={"mode": "thresholds"}, textsize=26, novalue="0",
          desc="5xx as a share of all requests. 4xx is deliberately excluded: a 404 from "
               "a bare-IP request or a 302 from an Access-gated hostname is correct "
               "behaviour, not a fault."), 3, 4),

    (stat("p95 LATENCY", [(f'histogram_quantile(0.95, sum by (le) '
                           f'(rate(traefik_router_request_duration_seconds_bucket{{{JB}}}[{RI}])))', "")],
          unit="s", decimals=3, graph="area", colormode="value", thresholds=lat_thr,
          color={"mode": "thresholds"}, textsize=26, novalue="—",
          desc="p95 among requests that finished inside the top bucket (10s). Buckets are "
               "set explicitly in apps/traefik/values.yaml - Traefik's four defaults "
               "(0.1/0.3/1.2/5.0) are too coarse for a quantile to mean anything. Anything "
               "longer than 10s is counted in 'Requests past the top bucket' instead of "
               "distorting this; that is mostly websockets, which Traefik times as one "
               "request lasting the whole session. The router histogram is used rather than "
               "the entrypoint one because only it can be split per route; the difference "
               "is requests that matched no route (bare-IP 404s)."), 3, 4),

    (stat("BACKENDS UP", [(f'sum(traefik_service_server_up{{{J}}})', "")],
          decimals=0, graph="none", colormode="value", textsize=26, novalue="—",
          color=fixed(GREEN),
          desc="Backend servers Traefik believes are healthy, one per Service endpoint "
               "behind an HTTPRoute. Should equal the number of routes while every app "
               "has a single replica. " + LABELS), 3, 4),

    (stat("CERT DAYS LEFT", [(f'(min(traefik_tls_certs_not_after{{{J}}}) - time()) / 86400', "")],
          decimals=0, graph="none", colormode="background", textsize=26,
          thresholds=cert_thr, color={"mode": "thresholds"}, novalue="—",
          desc="Soonest expiry among the certificates Traefik is serving. The Let's "
               "Encrypt wildcard is 90 days and cert-manager renews at 30 remaining, so "
               "this should sit between 30 and 90 forever. Below 21 means renewal is "
               "actually failing - this panel is the local replacement for Let's "
               "Encrypt's expiry email, which is not configured (no ACME address, because "
               "this repo is public)."), 3, 4),

    (stat("CONFIG RELOAD", [(f'(time() - max(traefik_config_last_reload_success{{{J}}})) / 60', "")],
          unit="m", decimals=0, graph="none", colormode="value", textsize=26,
          color=fixed(VIOLET), novalue="—",
          desc="Minutes since Traefik last successfully loaded its dynamic configuration. "
               "It reloads whenever an HTTPRoute or the Gateway changes, so a small number "
               "right after a sync is expected and a very large one is just a quiet day."), 3, 4),

    (stat("OPEN CONNS", [(f'sum(traefik_open_connections{{{J}}})', "")],
          decimals=0, graph="area", color=fixed(BLUE), textsize=26, novalue="0",
          desc="Connections currently held open across all entrypoints. HTTP keep-alive "
               "and Grafana's live-update streams keep this well above the request rate."), 3, 4),

    (stat("RELOAD FAILURES", [(f'sum(increase(traefik_config_reloads_total{{{J}}}[24h])) '
                               f'- sum(increase(traefik_config_reloads_total{{{J}}}[24h]))', "")],
          decimals=0, graph="none", colormode="background", textsize=26, novalue="0",
          thresholds=THR(("#34D399", None), ("#F87171", 1)), color={"mode": "thresholds"},
          desc="Placeholder arithmetic that is always zero: Traefik v3 exports only "
               "traefik_config_reloads_total and no matching failure counter, so a failed "
               "reload shows up as CONFIG RELOAD ageing rather than as a count here. Kept "
               "as a labelled gap so the next person does not go looking for the metric."), 3, 4),
])

# ─────────────────────── PER ROUTE ───────────────────────
L.row("Per route — which app, and is it healthy")

L.add([
    (ts("Requests/s by route", [(f'sum by (router) (rate(traefik_router_requests_total{{{J}}}[{RI}]))',
                                 "{{router}}")],
        unit="reqps", stack=True, novalue=PENDING,
        desc="Router labels come from the HTTPRoutes, so this is the per-app split: "
             "Argo CD, Grafana and Frigate. This is the panel that justifies turning on "
             "addRoutersLabels, which Traefik leaves off by default - without it you can "
             "only see that something on :443 was busy, not what. " + LABELS), 12, 8),

    (ts("p95 latency by route", [(f'histogram_quantile(0.95, sum by (le, router) '
                                  f'(rate(traefik_router_request_duration_seconds_bucket{{{JB}}}[{RI}])))',
                                 "{{router}}")],
        unit="s", novalue=PENDING, thresholds=lat_thr,
        desc="Per-route p95, over requests that finished inside 10s. Grafana is usually the "
             "slow one, and the reason is worth knowing: part of it is a dashboard load "
             "fanning out into datasource queries, which is the case where the trace for "
             "the same request tells you WHICH query - but part of it is Grafana Live's "
             "websocket, which is why the +Inf bucket is dropped here (see JB in "
             "build_traefik.py) rather than any route being singled out. " + LABELS), 12, 8),
])

L.add([
    (bargauge("Requests past the top bucket (since Traefik started)",
              [(f'sum by (router) (traefik_router_request_duration_seconds_bucket{{{J}, le="+Inf"}}) '
                f'- sum by (router) (traefik_router_request_duration_seconds_bucket{{{J}, le="{TOP}"}})',
                "{{router}}")],
              decimals=0, novalue="0", color=fixed(BLUE), maxheight=6,
              desc="What the latency panels above leave out: requests that took longer than "
                   "the 10s top bucket. A websocket session lands here when it closes, so a "
                   "number roughly equal to the day's browser tabs is the expected reading, "
                   "not a fault - Grafana Live and Home Assistant's frontend both hold one "
                   "open. It earns its place as the check that the exclusion is hiding only "
                   "sockets: a count climbing on a route nobody is sitting on means real "
                   "requests are running past 10s, and the trace for one of them will say "
                   "why. Plain counter values, not increase() - the series are hours old and "
                   "extrapolation over 24h inflated this by 100x - so it resets whenever the "
                   "Traefik pod restarts. " + LABELS), 24, 5),
])

L.add([
    (ts("Status codes", [(f'sum by (code) (rate(traefik_entrypoint_requests_total{{{J}}}[{RI}]))',
                          "{{code}}")],
        unit="reqps", stack=True, novalue=PENDING,
        overrides=[ovr_regex("/^2../", {"color": fixed(GREEN)}),
                   ovr_regex("/^3../", {"color": fixed(BLUE)}),
                   ovr_regex("/^4../", {"color": fixed(AMBER)}),
                   ovr_regex("/^5../", {"color": fixed(RED)})],
        desc="A healthy baseline here is mostly 2xx with a steady trickle of 301 - the "
             "web entrypoint permanently redirects every request to HTTPS, so each plain "
             "HTTP hit is one 301 plus one 2xx."), 8, 7),

    (ts("Entrypoint throughput", [
        (f'sum(rate(traefik_entrypoint_requests_bytes_total{{{J}}}[{RI}]))', "in"),
        (f'sum(rate(traefik_entrypoint_responses_bytes_total{{{J}}}[{RI}]))', "out")],
        unit="Bps", novalue=PENDING,
        overrides=[ovr_name("in", {"color": fixed(CYAN)}),
                   ovr_name("out", {"color": fixed(VIOLET)})],
        desc="Bytes through the proxy. The measured Cloudflare-side figure before Traefik "
             "was ~22MB/hour, which is the floor for the tunnel share of this."), 8, 7),

    (bargauge("Backend retries (24h)", [(f'sum by (service) (increase(traefik_service_retries_total{{{J}}}[24h]))',
                                         "{{service}}")],
              decimals=0, novalue="0",
              thresholds=THR(("#34D399", None), ("#FBBF24", 1), ("#F87171", 10)),
              color={"mode": "thresholds"},
              desc="Times Traefik had to retry a backend. Should be flat zero; anything "
                   "here means an app was refusing connections. " + LABELS), 8, 7),
])

# ─────────────────────── ENTRYPOINTS + TLS ───────────────────────
L.row("Entrypoints, TLS and the proxy itself")

L.add([
    (ts("Requests/s by entrypoint", [(f'sum by (entrypoint) (rate(traefik_entrypoint_requests_total{{{J}}}[{RI}]))',
                                      "{{entrypoint}}")],
        unit="reqps", stack=True, novalue=PENDING,
        desc="`websecure` is where real traffic lives. `web` should only ever carry the "
             "redirect, so sustained volume there means something is talking plain HTTP "
             "that should not be - most likely cloudflared, which must target https:// or "
             "it loops."), 8, 7),

    (ts("TLS handshakes/s by version", [(f'sum by (tls_version) (rate(traefik_entrypoint_requests_tls_total{{{J}}}[{RI}]))',
                                         "{{tls_version}}")],
        unit="reqps", stack=True, novalue=PENDING,
        desc="Anything below 1.2 appearing here is worth chasing down to a device."), 8, 7),

    (table("Certificates served", [
        (f'max by (cn, sans, serial) (traefik_tls_certs_not_after{{{J}}})', "", {"instant": True})],
        novalue=PENDING,
        desc="One row per certificate Traefik is serving, from its own view rather than "
             "cert-manager's - so this is the check that the Secret actually reached the "
             "Gateway. The SANs column must show BOTH *.matthenry87.com and "
             "*.home.matthenry87.com; a wildcard covers one label, so the second is not "
             "implied by the first.",
        transformations=merge_tx({"Value": "Expires (unix)", "cn": "Common name",
                                  "sans": "SANs", "serial": "Serial"}),
        overrides=[ovr_name("Expires (unix)", {"unit": "dateTimeAsIso"})]), 8, 7),
])

L.add([
    (ts("Open connections by entrypoint", [(f'sum by (entrypoint) (traefik_open_connections{{{J}}})',
                                            "{{entrypoint}}")],
        decimals=0, novalue="0",
        desc="Held-open connections. A steady climb that never falls back is the shape of "
             "a connection leak."), 8, 6),

    (ts("Traefik memory", [('sum by (pod) (container_memory_working_set_bytes{namespace="traefik", container="traefik"})', "{{pod}}"),
                           ('max(kube_pod_container_resource_limits{namespace="traefik", container="traefik", resource="memory"})', "limit")],
        unit="bytes", novalue="—",
        overrides=[ovr_name("limit", {"color": fixed(RED), "custom.lineStyle": {"fill": "dash", "dash": [8, 8]},
                                      "custom.fillOpacity": 0})],
        desc="One line per replica against the per-pod limit. "
             "Sized at 96Mi requested / 192Mi limit as a first guess. If a working set "
             "tracks the limit, raise it - there is no cpu limit to worry about, per the "
             "repo convention, but memory is the one that gets a pod OOM-killed."), 8, 6),

    (ts("Config reloads (cumulative)", [(f'max(increase(traefik_config_reloads_total{{{J}}}[1h]))', "reloads/hour")],
        decimals=0, novalue="0", color=fixed(VIOLET),
        desc="Each HTTPRoute or Gateway change triggers one in every replica, so this is "
             "the busiest replica rather than the sum. A continuous stream with no "
             "git activity behind it means something is fighting Argo CD - which under "
             "selfHeal is a real possibility worth noticing."), 8, 6),
])

spec = {
    # Stable uid so /d/traefik is a durable link. Safe against the folder-uid rule: the
    # folder is `networking-folder`, and a dashboard whose uid equals its parent folder's
    # becomes its own parent, which breaks the folder page with a stack overflow.
    "uid": "traefik",
    "title": "Traefik Gateway — the edge of the cluster",
    "description": "Traefik as the Gateway API controller: requests and latency per route, "
                   "entrypoints, TLS and certificate expiry, and the proxy's own health. "
                   "Traces for the same requests are in Grafana Cloud Tempo (Tempo "
                   "datasource); this shows the rates, the traces show the individual "
                   "slow request.",
    "tags": ["traefik", "gateway-api", "homelab", "networking"],
    "timezone": "browser",
    "editable": True,
    "graphTooltip": 1,
    "schemaVersion": 41,
    "version": 0,
    "refresh": "1m",
    "time": {"from": "now-6h", "to": "now"},
    "timepicker": {"refresh_intervals": ["30s", "1m", "5m", "15m", "1h"]},
    "fiscalYearStartMonth": 0,
    "weekStart": "",
    "panels": L.panels,
    "templating": {"list": []},
    "annotations": {"list": [
        {"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
         "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
         "name": "Annotations & Alerts", "type": "dashboard"},
        # The node has hard-reset unexpectedly eight times, and every one of them is a
        # cliff in these series. Same annotation as the networking dashboard so a gap can
        # be attributed at a glance rather than investigated as a Traefik fault.
        #
        # The query MUST live in `target`, not as a top-level `expr`: the top-level form is
        # the pre-schemaVersion-33 shape, Grafana only rewrites it during schema migration,
        # and this dashboard declares 41, so no migration runs.
        {"datasource": DS, "enable": True, "hide": False, "iconColor": RED,
         "name": "Node reboot", "iconSize": 12,
         "target": {"expr": "changes(node_boot_time_seconds[5m]) > 0",
                    "refId": "Anno", "interval": "", "legendFormat": "Node rebooted"},
         "titleFormat": "Node rebooted"},
    ]},
}

if __name__ == "__main__":
    # ensure_ascii=False keeps em dashes as literal UTF-8. With the default escaping they
    # come out as —, and gcx's YAML reader rejects that escape when parsing the
    # resource manifest ("',' or '}' must be specified").
    with open("traefik.json", "w") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)
        f.write("\n")

    npanels = len([p for p in L.panels if p["type"] != "row"])
    nrows = len([p for p in L.panels if p["type"] == "row"])
    print(f"wrote traefik.json: {npanels} panels in {nrows} rows, max y={L.y}")
