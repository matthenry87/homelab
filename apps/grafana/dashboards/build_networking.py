#!/usr/bin/env python3
"""Generate the homelab networking dashboard for Grafana 12.4.

Edge to NIC: Cloudflare tunnel, WAN probes, host interfaces, sockets, DNS and the
cluster overlay. Shares its panel builders and palette with the Talos dashboard
(_panels.py) so the two read as one system.

Writes one file, networking.json, for the Grafana ConfigMap.

It used to write a second `networking-dashboard.json` as a dashboard.grafana.app
resource, so the dashboard could be pushed with `gcx resources push` before its PR had
landed. That is why there were TWO "Homelab Networking - Edge to NIC" dashboards in
Grafana: the pushed one took uid `networking`, and this file carried no uid at all, so
provisioning imported its own copy under a generated uid (bdc97d5a-...) and the two could
never reconcile. Confirmed from Grafana's unified storage, where the pushed copy was
annotated `managedBy: kubectl` / `managerId: gcx` with a sourcePath under /private/tmp,
and the provisioned one `managedBy: classic-file-provisioning`.

So: the push path is gone and the uid below is explicit. Git is the only way a dashboard
reaches Grafana, which is what the other two builders already assumed.

Every query here was run against the live VictoriaMetrics before it became a panel.
The only panels that can be empty are the blackbox ones, which need PR #15 merged;
each of those says so in its description and carries a noValue telling you why.
"""
import json

from _panels import *   # noqa: F403 - panel builders, palette, Layout, THR, fixed, ...

BLACKBOX = 'job="integrations/blackbox"'
IFACE = 'device=~"$interface"'
PENDING = "Needs PR #15 (blackbox probes) merged"

# Mirrors the Talos dashboard's thresholds so a colour means the same thing on both.
pct_thr = THR(("#34D399", None), ("#FBBF24", 70), ("#FB923C", 85), ("#F87171", 93))
err_thr = THR(("#34D399", None), ("#FBBF24", 1), ("#F87171", 5))

L = Layout()

# ─────────────────────────── HERO ───────────────────────────
L.add([
    (stat("INTERNET", [(f'min(probe_success{{{BLACKBOX}, instance=~"gateway|cloudflare-dns|google-dns"}})', "")],
          graph="none", colormode="background", textsize=26, textmode="value",
          novalue="PENDING",
          mappings=[{"type": "value", "options": {
              "1": {"text": "ONLINE", "color": GREEN, "index": 0},
              "0": {"text": "DOWN", "color": RED, "index": 1}}}],
          desc="Lowest probe_success across the gateway, 1.1.1.1 and 8.8.8.8. "
               "DOWN means at least one of the three stopped answering. " + PENDING), 3, 4),

    (stat("WAN RTT", [(f'avg(probe_duration_seconds{{{BLACKBOX}, instance="cloudflare-dns"}})', "")],
          unit="s", decimals=1, graph="area", color=fixed(CYAN), textsize=26, novalue="—",
          desc="Round trip to 1.1.1.1. The honest measure of the line itself. " + PENDING), 3, 4),

    (stat("TUNNEL", [("sum(cloudflared_tunnel_ha_connections)", "")],
          graph="none", colormode="background", textsize=26,
          thresholds=THR(("#F87171", None), ("#FBBF24", 4), ("#34D399", 8)),
          color={"mode": "thresholds"},
          desc="Edge connections held open by both cloudflared replicas. Four per "
               "replica is healthy; fewer means connectors dropped."), 3, 4),

    (stat("EDGE REQ/S", [(f"sum(rate(cloudflared_tunnel_total_requests[{RI}]))", "")],
          unit="reqps", decimals=2, graph="area", color=fixed(VIOLET), textsize=26,
          desc="Requests arriving through the tunnel, both connectors summed."), 3, 4),

    (stat("5XX SHARE", [(f'sum(rate(cloudflared_tunnel_response_by_code{{status_code=~"5.."}}[{RI}])) '
                        f"/ clamp_min(sum(rate(cloudflared_tunnel_response_by_code[{RI}])), 0.0001) * 100", "")],
          unit="percent", decimals=1, graph="area", textsize=26,
          thresholds=err_thr, color={"mode": "thresholds"},
          desc="Share of tunnel responses that were 5xx. clamp_min keeps it from "
               "dividing by zero while the tunnel is idle."), 3, 4),

    (stat("LAN NOW", [(f"sum(rate(node_network_receive_bytes_total{{device=~\"eno.*\"}}[{RI}]) "
                       f"+ rate(node_network_transmit_bytes_total{{device=~\"eno.*\"}}[{RI}]))", "")],
          unit="Bps", decimals=1, graph="area", color=fixed(TEAL), textsize=26,
          desc="Bytes per second across every node's physical NIC, both directions. Traffic "
               "between the two nodes is counted at each end."), 3, 4),

    (stat("DNS QPS", [(f"sum(rate(coredns_dns_requests_total[{RI}]))", "")],
          unit="reqps", decimals=1, graph="area", color=fixed(BLUE), textsize=26,
          desc="Queries per second reaching CoreDNS."), 3, 4),

    (stat("NXDOMAIN", [(f'sum(rate(coredns_dns_responses_total{{rcode="NXDOMAIN"}}[{RI}])) '
                       f"/ clamp_min(sum(rate(coredns_dns_responses_total[{RI}])), 0.0001) * 100", "")],
          unit="percent", decimals=0, graph="area", textsize=26,
          thresholds=THR(("#34D399", None), ("#FBBF24", 40), ("#FB923C", 60)),
          color={"mode": "thresholds"},
          desc="Share of DNS answers that were NXDOMAIN. Sits around two thirds here, "
               "which is normal for Kubernetes: ndots:5 makes every short name try "
               "several search suffixes and miss on most of them."), 3, 4),
])

# ─────────────────────── UNIFI ───────────────────────
# From apps/unpoller/, which refreshes once a minute: anything shorter is averaged away.
# receive/transmit are from the device's own point of view, so they mean download/upload on
# the gateway's WAN port, but the reverse on the access point.
UP = "unpoller_"
WAN_DOWN, WAN_UP = f"{UP}device_wan_receive", f"{UP}device_wan_transmit"
AIRTIME = f"{UP}device_radio_channel_utilization_total_ratio"
BANDS = [ovr_regex("2.4 GHz.*", {"color": fixed(AMBER)}), ovr_regex("5 GHz.*", {"color": fixed(CYAN)})]
airtime_thr = THR((GREEN, None), (AMBER, 0.5), (ORANGE, 0.7), (RED, 0.85))
AIRTIME_DESC = ("Share of time this Wi-Fi channel is busy, including neighbours' networks and "
                "other interference. Above about 70% expect slower, less reliable Wi-Fi.")

L.row("UniFi — the internet line, the gateway and the Wi-Fi")
L.add([
    (stat("DOWNLOAD", [(f"sum({WAN_DOWN}_rate_bytes) * 8", "")], unit="bps", decimals=1,
          color=fixed(CYAN), textsize=26, desc="Current download through the gateway, whole house."), 3, 4),
    (stat("UPLOAD", [(f"sum({WAN_UP}_rate_bytes) * 8", "")], unit="bps", decimals=1,
          color=fixed(VIOLET), textsize=26, desc="Current upload through the gateway, whole house."), 3, 4),
    (stat("LATENCY", [(f"max({UP}device_wan_latency_seconds)", "")], unit="s", decimals=0,
          color={"mode": "thresholds"}, textsize=26,
          thresholds=THR((GREEN, None), (AMBER, 0.05), (RED, 0.15)),
          desc="The gateway's own measurement of the internet line."), 3, 4),
    (stat("ONLINE FOR", [(f"max({UP}device_wan_uptime_stats_uptime_seconds)", "")], unit="s", decimals=1,
          graph="none", color=fixed(BLUE), textsize=26,
          desc="Time since the gateway last lost its internet connection."), 3, 4),
    (stat("WI-FI DEVICES", [(f"sum({UP}topology_connections_by_band)", "")], decimals=0,
          color=fixed(TEAL), textsize=26, desc="Devices connected to the access point now."), 3, 4),
    (stat("2.4 GHZ AIRTIME", [(f'max({AIRTIME}{{band="2.4"}})', "")], unit="percentunit", decimals=0,
          color={"mode": "thresholds"}, thresholds=airtime_thr, textsize=26, desc=AIRTIME_DESC), 3, 4),
    (stat("5 GHZ AIRTIME", [(f'max({AIRTIME}{{band="5"}})', "")], unit="percentunit", decimals=0,
          color={"mode": "thresholds"}, thresholds=airtime_thr, textsize=26, desc=AIRTIME_DESC), 3, 4),
    (stat("GATEWAY TEMP", [(f'max({UP}device_temperature_celsius{{temp_type="cpu"}}) * 9 / 5 + 32', "")],
          unit="fahrenheit", decimals=0, color={"mode": "thresholds"}, textsize=26,
          thresholds=THR((GREEN, None), (AMBER, 167), (RED, 194)), desc="Gateway CPU temperature."), 3, 4),
])
L.add([
    (ts("Internet speed", [
        (f"sum(rate({WAN_DOWN}_bytes_total[{RI}])) * 8", "download"),
        (f"sum(rate({WAN_UP}_bytes_total[{RI}])) * 8", "upload")],
        unit="bps", minv=0, fill=22, legend="table", calcs=["mean", "max"],
        overrides=[ovr_name("download", {"color": fixed(CYAN)}), ovr_name("upload", {"color": fixed(VIOLET)})],
        desc="Traffic in use, not the speed the line is capable of."), 12, 8),
    (ts("Internet latency by target", [
        (f'max by (target) ({UP}device_wan_monitor_latency_average_seconds{{monitor_type="icmp"}})', "{{target}}")],
        unit="s", minv=0, fill=8, legend="table", calcs=["mean", "max"],
        desc="Pings sent by the gateway. One target rising alone is that service; all of them "
             "rising together is the line."), 12, 8),
])
L.add([
    (ts("Wi-Fi airtime", [(f"max by (band) ({AIRTIME})", "{{band}} GHz")],
        unit="percentunit", minv=0, maxv=1, fill=15, overrides=BANDS, desc=AIRTIME_DESC), 6, 8),
    (ts("Wi-Fi devices by band", [
        (f'sum({UP}topology_connections_by_band{{band="ng"}})', "2.4 GHz"),
        (f'sum({UP}topology_connections_by_band{{band="na"}})', "5 GHz")],
        minv=0, decimals=0, stack=True, fill=35, smooth=False, overrides=BANDS), 6, 8),
    (ts("Wi-Fi traffic by band", [
        (f"sum by (band) (rate({UP}device_vap_transmit_bytes_total[{RI}])) * 8", "{{band}} GHz to devices"),
        (f"sum by (band) (rate({UP}device_vap_receive_bytes_total[{RI}])) * 8", "{{band}} GHz from devices")],
        unit="bps", minv=0, fill=10,
        overrides=BANDS + [ovr_regex(".*from devices", {"custom.lineStyle": {"fill": "dash", "dash": [8, 6]},
                                                        "custom.fillOpacity": 0})]), 6, 8),
    (ts("Gateway and access point load", [
        (f"max by (name) ({UP}device_cpu_utilization_ratio)", "{{name}} CPU"),
        (f"max by (name) ({UP}device_memory_utilization_ratio)", "{{name}} memory")],
        unit="percentunit", minv=0, maxv=1, fill=5,
        overrides=[ovr_regex(".* memory", {"custom.lineStyle": {"fill": "dash", "dash": [8, 6]},
                                          "custom.fillOpacity": 0})]), 6, 8),
])

# ─────────────────────── WAN / INTERNET ───────────────────────
L.row("WAN — the line, the edge, and what answers")

# Geomap of the Cloudflare POPs this tunnel is actually connected to. edge_location is
# like "den01"; the first three letters are the IATA code, which Grafana's bundled
# airports gazetteer can resolve to coordinates. PromQL has no upper() so the key comes
# out lowercase and a formatString transformation uppercases it for the lookup.
pops = base("Cloudflare edge POPs holding this tunnel",
            "geomap",
            [('sum by (iata) (label_replace(count by (edge_location) '
              '(cloudflared_tunnel_server_locations), "iata", "$1", "edge_location", "^(...).*"))',
              "", {"instant": True, "fmt": "table"})],
            desc="Where the eight connections terminate, resolved from the POP's IATA "
                 "code through Grafana's airports gazetteer. Marker size is the number "
                 "of connections at that POP.")
pops["transformations"] = [
    {"id": "formatString", "options": {"stringField": "iata", "outputFormat": "Upper Case",
                                       "substringStart": 0, "substringEnd": 0}},
]
pops["options"] = {
    "view": {"id": "coords", "lat": 36.5, "lon": -99.0, "zoom": 3.6},
    "controls": {"showZoom": True, "mouseWheelZoom": False, "showAttribution": True,
                 "showScale": False, "showMeasure": False, "showDebug": False},
    "basemap": {"type": "default", "name": "Basemap", "config": {}},
    "tooltip": {"mode": "details"},
    "layers": [{
        "type": "markers", "name": "POPs", "tooltip": True,
        "location": {"mode": "lookup", "lookup": "iata",
                     "gazetteer": "public/gazetteer/airports.geojson"},
        "config": {
            "style": {
                "size": {"field": "Value", "min": 8, "max": 26, "fixed": 12},
                "color": {"fixed": "#FB923C"},
                "opacity": 0.75,
                "symbol": {"mode": "fixed", "fixed": "img/icons/marker/circle.svg"},
                "symbolAlign": {"horizontal": "center", "vertical": "center"},
                "textConfig": {"fontSize": 12, "offsetX": 0, "offsetY": -14,
                               "textAlign": "center", "textBaseline": "middle"},
                "text": {"field": "iata", "fixed": "", "mode": "field"},
            },
            "showLegend": False,
        },
    }],
}

L.add([
    (pops, 9, 10),
    (bargauge("Connections per POP",
              [('sum by (iata) (label_replace(count by (edge_location) '
                '(cloudflared_tunnel_server_locations), "iata", "$1", "edge_location", "^(...).*"))',
                "{{iata}}", {"instant": True})],
              desc="The same data as the map, in a form that cannot fail to resolve. "
                   "Four connections per POP region is the steady state.",
              maxv=8, decimals=0, display="gradient"), 4, 10),
    (ts("Probe latency",
        [(f'probe_duration_seconds{{{BLACKBOX}, instance=~"gateway|cloudflare-dns|google-dns"}}',
          "{{instance}}"),
         (f'probe_duration_seconds{{{BLACKBOX}, instance=~".*public.*"}}', "{{instance}}")],
        unit="s", decimals=1, fill=8, novalue=PENDING,
        desc="Round-trip time per target. The gateway is the house, 1.1.1.1 and 8.8.8.8 "
             "are the line, and the public hostnames go out and back through Cloudflare. "
             + PENDING), 11, 10),
])

L.add([
    # Thresholds AND mappings: the mappings supply the words, but the panel colours from
    # thresholds, whose default single "text" step painted every band the same grey.
    (statetimeline("Reachability",
                   [(f"probe_success{{{BLACKBOX}}}", "{{instance}}")],
                   thresholds=THR((RED, None), (GREEN, 1)),
                   mappings=[{"type": "value", "options": {
                       "1": {"text": "up", "color": GREEN, "index": 0},
                       "0": {"text": "DOWN", "color": RED, "index": 1}}}],
                   rowheight=0.8,
                   desc="One row per probe. Any red band is an outage you can put a time on "
                        "— the thing that was missing during the hard-reset investigation. "
                        + PENDING), 12, 8),
    (ts("DNS resolver response time",
        [(f'probe_duration_seconds{{{BLACKBOX}, instance=~".*resolver"}}', "{{instance}}")],
        unit="s", decimals=1, fill=10, novalue=PENDING,
        desc="How long the router's resolver and 1.1.1.1 take to answer a real A query. "
             "Catches 'DNS is up but slow', which ICMP cannot see. " + PENDING), 6, 8),
    (bargauge("TLS certificate lifetime left",
              [(f"(probe_ssl_earliest_cert_expiry{{{BLACKBOX}}} - time()) / 86400",
                "{{instance}}", {"instant": True})],
              unit="d", decimals=0, maxv=90, display="lcd",
              thresholds=THR(("#F87171", None), ("#FBBF24", 14), ("#34D399", 30)),
              color={"mode": "thresholds"},
              desc="Days until the edge certificate expires. These are Cloudflare's own "
                   "certificates and renew automatically, so this is a smoke alarm, not a "
                   "chore. " + PENDING), 6, 8),
])

# ───────────────────── CLOUDFLARE EDGE ─────────────────────
L.row("Cloudflare edge — what the internet asked for")

CFP = "Needs PR #16 (cloudflare-exporter) merged"

L.add([
    (ts("Edge requests and bandwidth",
        [("cloudflare_zone_requests", "requests (1h window)"),
         ("cloudflare_zone_response_bytes", "bytes (1h window)")],
        decimals=0, fill=16, novalue=CFP,
        overrides=[ovr_name("requests (1h window)", {"color": fixed(VIOLET)}),
                   ovr_name("bytes (1h window)",
                            {"color": fixed(CYAN), "unit": "bytes",
                             "custom.axisPlacement": "right"})],
        desc="Rolling one-hour totals straight from Cloudflare's analytics, NOT rates — "
             "the exporter reports an aggregate for a window, so do not wrap these in "
             "rate(). Bytes are on the right axis. " + CFP), 12, 8),

    (bargauge("Requests by hostname",
              [("cloudflare_zone_requests_by_host", "{{host}}", {"instant": True})],
              decimals=0, display="gradient", novalue=CFP,
              desc="Which published service the internet is actually hitting. This is the "
                   "one breakdown the off-the-shelf exporters could not give us, and it is "
                   "the most useful: it separates Home Assistant's Google Assistant traffic "
                   "from browser visits to Grafana and Frigate. " + CFP), 6, 8),

    (piechart("Cache disposition",
              [("cloudflare_zone_requests_by_cache_status", "{{cache_status}}",
                {"instant": True})],
              desc="Expect 'dynamic' to dominate: every published app here is a dynamic "
                   "application, so there is almost nothing Cloudflare may cache. A ~0% "
                   "hit rate is correct, not a misconfiguration. " + CFP), 6, 8),
])

L.add([
    (bargauge("Requests by status code",
              [("cloudflare_zone_requests_by_status", "{{status}}", {"instant": True})],
              decimals=0, display="lcd", novalue=CFP,
              desc="As seen at the edge, so it includes responses Cloudflare generated "
                   "itself — the 302s are Access redirecting unauthenticated visitors to "
                   "the login page, and never reach the tunnel. " + CFP), 8, 7),

    (bargauge("Requests by country",
              [("cloudflare_zone_requests_by_country", "{{country}}", {"instant": True})],
              decimals=0, display="gradient", novalue=CFP,
              desc="Client country as resolved by Cloudflare. All-US today; anything else "
                   "appearing is worth a look, since nothing here is meant for a public "
                   "audience. " + CFP), 8, 7),

    (bargauge("Last 24 hours",
              [("cloudflare_zone_threats_24h", "threats", {"instant": True}),
               ("cloudflare_zone_uniques_24h", "unique visitors", {"instant": True}),
               ("cloudflare_zone_pageviews_24h", "page views", {"instant": True})],
              decimals=0, display="lcd", novalue=CFP,
              desc="From Cloudflare's hourly dataset over a fixed 24h window, which is why "
                   "these carry a _24h suffix while everything else above is the rolling "
                   "hour. Threats is Cloudflare's own classification. " + CFP), 8, 7),
])

# ───────────────────── CLOUDFLARE TUNNEL ─────────────────────
L.row("Cloudflare tunnel — the only way in from the internet")

L.add([
    (ts("Requests per second, by connector",
        [(f"sum by (pod) (rate(cloudflared_tunnel_total_requests[{RI}]))", "{{pod}}")],
        unit="reqps", decimals=2, fill=22, stack=True,
        desc="Both replicas serve concurrently; Cloudflare picks per request, so an even "
             "split is normal and a flat zero on one connector is not."), 8, 8),
    (ts("Responses by status code",
        [(f"sum by (status_code) (rate(cloudflared_tunnel_response_by_code[{RI}]))",
          "{{status_code}}")],
        unit="reqps", decimals=2, fill=55, stack=True,
        overrides=[ovr_regex("/^2../", {"color": fixed(GREEN)}),
                   ovr_regex("/^3../", {"color": fixed(BLUE)}),
                   ovr_regex("/^4../", {"color": fixed(AMBER)}),
                   ovr_regex("/^5../", {"color": fixed(RED)})],
        desc="What the origin actually returned. The steady trickle of 404s is normal "
             "(favicons, probes); a step change in 5xx is the origin failing."), 8, 8),
    (heatmap("Origin connect latency",
             [(f"sum by (le) (increase(cloudflared_proxy_connect_latency_bucket[{RI}]))",
               "{{le}}", {"fmt": "heatmap"})],
             unit="s",
             desc="How long cloudflared takes to open a NEW connection to the origin "
                  "service inside the cluster. Usually empty, and that is the healthy "
                  "state: connections are kept alive and reused, so most requests open "
                  "nothing. Bands appearing, and drifting upward, mean the origin is "
                  "slow to accept - which is a different fault from the internet being "
                  "slow."), 8, 8),
])

L.add([
    (table("Edge connections",
           [("cloudflared_tunnel_server_locations", "", {"instant": True, "fmt": "table"})],
           desc="Every live connection: which replica holds it, its connection index, and "
                "the Cloudflare POP terminating it.",
           transformations=[
               {"id": "organize", "options": {"excludeByName": {
                   "Time": True, "__name__": True, "job": True, "instance": True,
                   "cluster": True, "k8s_cluster_name": True, "source": True,
                   "container": True, "namespace": True, "Value": True},
                   "renameByName": {"pod": "Connector", "connection_id": "Conn",
                                    "edge_location": "Edge POP"},
                   "indexByName": {}}},
           ],
           sortby="Connector", desc_sort=False), 8, 7),
    (ts("Active sessions",
        [("sum(cloudflared_tcp_active_sessions)", "TCP"),
         ("sum(cloudflared_udp_active_sessions)", "UDP")],
        decimals=0, fill=14,
        overrides=[ovr_name("TCP", {"color": fixed(CYAN)}),
                   ovr_name("UDP", {"color": fixed(PINK)})],
        desc="Long-lived proxied sessions, as opposed to one-shot HTTP requests."), 8, 7),
    (ts("Errors and retries",
        [(f"sum(rate(cloudflared_tunnel_request_errors[{RI}]))", "request errors"),
         (f"sum(rate(cloudflared_rpc_client_failures[{RI}]))", "rpc failures"),
         (f"sum(rate(cloudflared_proxy_connect_streams_errors[{RI}]))", "stream errors")],
        unit="reqps", decimals=3, fill=12,
        overrides=[ovr_name("request errors", {"color": fixed(RED)}),
                   ovr_name("rpc failures", {"color": fixed(ORANGE)}),
                   ovr_name("stream errors", {"color": fixed(AMBER)})],
        desc="Flat zero is the expected state. Any sustained line here is the tunnel "
             "itself struggling, distinct from the origin returning 5xx."), 8, 7),
])

# ───────────────────────── HOST NIC ─────────────────────────
# The node_* panels in this row, the sockets row and the overlay panel follow the $node
# picker: scope_to_node() runs over everything from here down. LAN NOW stays cluster-wide.
FIRST_SCOPED = len(L.panels)
L.row("Host interface — $node")

L.add([
    (ts("Throughput",
        [(f"rate(node_network_receive_bytes_total{{{IFACE}}}[{RI}])", "rx {{device}}"),
         (f"-rate(node_network_transmit_bytes_total{{{IFACE}}}[{RI}])", "tx {{device}}")],
        unit="Bps", decimals=1, fill=26, gradient="opacity",
        overrides=[ovr_regex("/^rx/", {"color": fixed(CYAN)}),
                   ovr_regex("/^tx/", {"color": fixed(VIOLET)})],
        desc="Receive above the line, transmit mirrored below it. The NIC links at "
             "1 Gb/s (125 MB/s), so the axis is a long way from saturation."), 12, 8),
    (ts("Packets per second",
        [(f"rate(node_network_receive_packets_total{{{IFACE}}}[{RI}])", "rx"),
         (f"-rate(node_network_transmit_packets_total{{{IFACE}}}[{RI}])", "tx")],
        unit="pps", decimals=0, fill=18,
        overrides=[ovr_name("rx", {"color": fixed(TEAL)}),
                   ovr_name("tx", {"color": fixed(PINK)})],
        desc="Packet rate rather than byte rate. A high packet count at low throughput "
             "means lots of small frames — chatty discovery traffic, usually."), 6, 8),
    (ts("Errors and drops",
        [(f"rate(node_network_receive_errs_total{{{IFACE}}}[{RI}])", "rx errors"),
         (f"rate(node_network_transmit_errs_total{{{IFACE}}}[{RI}])", "tx errors"),
         (f"rate(node_network_receive_drop_total{{{IFACE}}}[{RI}])", "rx drops"),
         (f"rate(node_network_transmit_drop_total{{{IFACE}}}[{RI}])", "tx drops")],
        unit="pps", decimals=3, fill=10,
        overrides=[ovr_regex("/errors/", {"color": fixed(RED)}),
                   ovr_regex("/drops/", {"color": fixed(AMBER)})],
        desc="Should be flat zero on a healthy wired link. Anything else points at the "
             "cable, the switch port, or a driver problem."), 6, 8),
])

iface_tx = merge_tx(
    rename={"device": "Device", "address": "MAC", "duplex": "Duplex",
            "Value #B": "MTU", "Value #C": "Speed", "Value #D": "Oper up"},
    drop_extra=["broadcast", "ifalias", "operstate", "adminstate", "nodename",
                "container", "pod", "namespace", "app", "component", "workload"])
iface_tx[-1]["options"]["excludeByName"] = {"Value #A": True}

L.add([
    (gauge("Conntrack table",
           [("node_nf_conntrack_entries / node_nf_conntrack_entries_limit * 100", "")],
           desc="Tracked connections as a share of the kernel's limit. Filling this table "
                "drops new connections silently, which looks like random network failure.",
           thresholds=pct_thr), 4, 7),
    (stat("Link flaps (24h)",
          [(f"sum(increase(node_network_carrier_changes_total{{{IFACE}}}[24h]))", "")],
          graph="none", colormode="background", textsize=30, decimals=0,
          thresholds=THR(("#34D399", None), ("#FBBF24", 1), ("#F87171", 3)),
          color={"mode": "thresholds"},
          desc="Carrier transitions in the last day. Zero is correct. A non-zero count on "
               "a box that reboots unexpectedly would be a strong clue — the NIC losing "
               "link is one of the few things that leaves this trace."), 4, 7),
    (bargauge("ARP neighbours",
              [("node_arp_entries", "{{device}}", {"instant": True})],
              decimals=0, display="gradient",
              desc="Hosts each interface has resolved recently: eno1 or eno2 is the LAN, cni0 is "
                   "the pod network. A rough count of what is alive on the wire."), 4, 7),
    (ts("Softnet backlog",
        [(f"sum(rate(node_softnet_dropped_total[{RI}]))", "dropped"),
         (f"sum(rate(node_softnet_times_squeezed_total[{RI}]))", "times squeezed")],
        unit="pps", decimals=3, fill=12,
        overrides=[ovr_name("dropped", {"color": fixed(RED)}),
                   ovr_name("times squeezed", {"color": fixed(AMBER)})],
        desc="Packets the kernel could not hand up fast enough. Non-zero means the "
             "receive path is the bottleneck, not the link."), 6, 7),
    # merge_tx keeps every value column; "Value #A" is node_network_info's constant 1,
    # which carries no information once the labels it holds have become columns.
    (table("Interfaces",
           [("node_network_info", "", {"instant": True, "fmt": "table"}),
            ("node_network_mtu_bytes", "", {"instant": True, "fmt": "table"}),
            ("node_network_speed_bytes * 8", "", {"instant": True, "fmt": "table"}),
            ("node_network_up", "", {"instant": True, "fmt": "table"})],
           desc="Every interface the host has, with its MAC, MTU, negotiated speed and "
                "link state. 'Oper up' is node-exporter's operstate, so the virtual "
                "interfaces (flannel.1, tailscale0) read 'no' even while carrying traffic "
                "- the kernel reports their operstate as unknown. Judge those by the "
                "throughput panels instead. The veth pairs are one per running pod.",
           transformations=iface_tx,
           overrides=[
               # node_network_speed_bytes is bytes/s; *8 makes it bits/s, which `bps`
               # renders as 1 Gb/s rather than 1000000000. node-exporter reports -1 for
               # "the driver would not say", which *8 turns into a nonsense negative -
               # mapped to a dash rather than shown as -1 Mb/s.
               ovr_name("Speed", {"unit": "bps", "mappings": [
                   {"type": "range", "options": {"from": -1e12, "to": 0,
                                                 "result": {"text": "—", "index": 0}}}]}),
               ovr_name("Oper up", {"mappings": [{"type": "value", "options": {
                   "1": {"text": "yes", "color": GREEN, "index": 0},
                   "0": {"text": "no", "color": RED, "index": 1}}}]}),
           ],
           sortby="Device", desc_sort=False), 6, 7),
])

# ──────────────────────── SOCKETS / TCP ────────────────────────
L.row("Sockets and TCP health — $node")

L.add([
    (ts("Connection states",
        [("node_netstat_Tcp_CurrEstab", "established"),
         ("node_sockstat_TCP_tw", "time-wait"),
         ("node_sockstat_TCP_orphan", "orphan")],
        decimals=0, fill=16, stack=False,
        overrides=[ovr_name("established", {"color": fixed(GREEN)}),
                   ovr_name("time-wait", {"color": fixed(BLUE)}),
                   ovr_name("orphan", {"color": fixed(ORANGE)})],
        desc="Established is real work. A time-wait pile far above it means something is "
             "opening and closing connections instead of reusing them."), 8, 7),
    (ts("Retransmission rate",
        [(f"rate(node_netstat_Tcp_RetransSegs[{RI}]) "
          f"/ clamp_min(rate(node_netstat_Tcp_OutSegs[{RI}]), 0.001) * 100", "retransmitted %"),
         (f"rate(node_netstat_TcpExt_TCPSynRetrans[{RI}])", "SYN retransmits/s")],
        decimals=3, fill=12,
        overrides=[ovr_name("retransmitted %", {"color": fixed(AMBER), "unit": "percent"}),
                   ovr_name("SYN retransmits/s", {"color": fixed(RED)})],
        desc="The clearest single indicator of a lossy path. Healthy wired LAN traffic "
             "sits near zero; sustained tenths of a percent means packets are being lost "
             "somewhere upstream."), 8, 7),
    (ts("Accept queue drops",
        [(f"rate(node_netstat_TcpExt_ListenDrops[{RI}])", "listen drops"),
         (f"rate(node_netstat_TcpExt_ListenOverflows[{RI}])", "listen overflows"),
         (f"rate(node_netstat_Tcp_OutRsts[{RI}])", "resets sent")],
        unit="pps", decimals=3, fill=12,
        overrides=[ovr_name("listen drops", {"color": fixed(RED)}),
                   ovr_name("listen overflows", {"color": fixed(ORANGE)}),
                   ovr_name("resets sent", {"color": fixed(AMBER)})],
        desc="Connections refused because a service's accept backlog was full. These show "
             "up to clients as timeouts, with nothing in the application log."), 8, 7),
])

L.add([
    (ts("UDP errors",
        [(f"rate(node_netstat_Udp_RcvbufErrors[{RI}])", "receive buffer full"),
         (f"rate(node_netstat_Udp_SndbufErrors[{RI}])", "send buffer full"),
         (f"rate(node_netstat_Udp_InErrors[{RI}])", "in errors"),
         (f"rate(node_netstat_Udp_NoPorts[{RI}])", "no listener")],
        unit="pps", decimals=3, fill=12,
        overrides=[ovr_regex("/buffer full/", {"color": fixed(RED)}),
                   ovr_name("in errors", {"color": fixed(ORANGE)}),
                   ovr_name("no listener", {"color": fixed(AMBER)})],
        desc="Matters more here than on most hosts: MQTT, RTSP camera streams and DNS all "
             "ride UDP, and a full receive buffer drops them with no retransmission."), 8, 7),
    (bargauge("Socket inventory",
              [("node_sockstat_sockets_used", "total used", {"instant": True}),
               ("node_sockstat_TCP_inuse", "TCP", {"instant": True}),
               ("node_sockstat_UDP_inuse", "UDP", {"instant": True}),
               ("node_sockstat_TCP_alloc", "TCP allocated", {"instant": True}),
               ("node_sockstat_RAW_inuse", "raw", {"instant": True})],
              decimals=0, display="gradient",
              desc="What is holding sockets open right now, by protocol."), 8, 7),
    (ts("Socket memory",
        [("node_sockstat_TCP_mem_bytes", "TCP"),
         ("node_sockstat_UDP_mem_bytes", "UDP")],
        unit="bytes", decimals=1, fill=16,
        overrides=[ovr_name("TCP", {"color": fixed(CYAN)}),
                   ovr_name("UDP", {"color": fixed(PINK)})],
        desc="Kernel memory committed to socket buffers."), 8, 7),
])

# ─────────────────────────── DNS ───────────────────────────
L.row("DNS — CoreDNS, and what it is being asked")

L.add([
    (ts("Queries by type",
        [(f"sum by (type) (rate(coredns_dns_requests_total[{RI}]))", "{{type}}")],
        unit="reqps", decimals=2, fill=45, stack=True,
        desc="AAAA roughly matching A is the signature of dual-stack lookups on an "
             "IPv4-only network: every name is asked for twice and half the answers are "
             "empty."), 8, 8),
    (ts("Answers by result",
        [(f"sum by (rcode) (rate(coredns_dns_responses_total[{RI}]))", "{{rcode}}")],
        unit="reqps", decimals=2, fill=55, stack=True,
        overrides=[ovr_name("NOERROR", {"color": fixed(GREEN)}),
                   ovr_name("NXDOMAIN", {"color": fixed(AMBER)}),
                   ovr_name("SERVFAIL", {"color": fixed(RED)})],
        desc="NXDOMAIN running at two thirds of all answers is expected in Kubernetes "
             "(ndots:5 search-suffix expansion), not a fault. SERVFAIL appearing is."), 8, 8),
    (heatmap("Query latency",
             [(f"sum by (le) (increase(coredns_dns_request_duration_seconds_bucket[{RI}]))",
               "{{le}}", {"fmt": "heatmap"})],
             unit="s",
             desc="Nearly everything should land in the fastest bucket, because it is "
                  "answered from cache or from local cluster records."), 8, 8),
])

L.add([
    (gauge("Cache hit rate",
           [(f"sum(rate(coredns_cache_hits_total[{RI}])) "
             f"/ clamp_min(sum(rate(coredns_cache_requests_total[{RI}])), 0.0001) * 100", "")],
           desc="Low here, and that follows from the NXDOMAIN panel: search-suffix misses "
                "are mostly unique names, so there is little to re-serve from cache.",
           thresholds=THR(("#FBBF24", None), ("#34D399", 40))), 4, 7),
    (stat("Cached entries",
          [("sum(coredns_cache_entries)", "")],
          graph="area", color=fixed(BLUE), textsize=30, decimals=0,
          desc="Records currently held across CoreDNS' cache zones."), 4, 7),
    (ts("Upstream forwarding",
        [(f"histogram_quantile(0.99, sum by (le, to) (rate(coredns_proxy_request_duration_seconds_bucket[{RI}])))",
          "p99 {{to}}"),
         (f"histogram_quantile(0.50, sum by (le, to) (rate(coredns_proxy_request_duration_seconds_bucket[{RI}])))",
          "p50 {{to}}")],
        unit="s", decimals=3, fill=10,
        overrides=[ovr_regex("/^p99/", {"color": fixed(ORANGE)}),
                   ovr_regex("/^p50/", {"color": fixed(GREEN)})],
        desc="Time for CoreDNS to get an answer from the upstream resolver for names it "
             "does not own. This is the hop that leaves the cluster."), 8, 7),
    (ts("Upstream answers",
        [(f"sum by (rcode) (rate(coredns_proxy_request_duration_seconds_count[{RI}]))",
          "{{rcode}}")],
        unit="reqps", decimals=2, fill=30, stack=True,
        overrides=[ovr_name("NOERROR", {"color": fixed(GREEN)}),
                   ovr_name("NXDOMAIN", {"color": fixed(AMBER)})],
        desc="What the upstream resolver said, for the queries CoreDNS had to forward."), 8, 7),
])

# ───────────────────── CLUSTER NETWORK ─────────────────────
L.row("Cluster network and service exposure")

L.add([
    (ts("Pod traffic (top 10 by receive)",
        [(f'topk(10, sum by (pod) (rate(container_network_receive_bytes_total{{interface="eth0"}}[{RI}])))',
          "rx {{pod}}")],
        unit="Bps", decimals=1, fill=55, stack=True,
        desc="Filtered to interface eth0 on purpose. hostNetwork pods — Home Assistant, "
             "Tailscale, wyze-bridge, kube-proxy and the control plane — report the "
             "host's own NIC counters instead of their own, so including them would "
             "show the same number ten times over."), 12, 8),
    (ts("Overlay and tunnel interfaces — $node",
        [(f'rate(node_network_receive_bytes_total{{device=~"cni0|flannel.1|tailscale0"}}[{RI}])',
          "rx {{device}}"),
         (f'-rate(node_network_transmit_bytes_total{{device=~"cni0|flannel.1|tailscale0"}}[{RI}])',
          "tx {{device}}")],
        unit="Bps", decimals=1, fill=18,
        desc="cni0 is pod-to-pod traffic, flannel.1 the VXLAN overlay, and tailscale0 the "
             "tailnet. Tailscale has no exporter here — this interface counter is how "
             "remote-access traffic gets measured."), 12, 8),
])

L.add([
    (gauge("MetalLB pool in use",
           [("metallb_allocator_addresses_in_use_total / "
             "clamp_min(metallb_allocator_addresses_total, 1) * 100", "")],
           desc="LoadBalancer IPs handed out from 192.168.50.220-227.",
           thresholds=pct_thr), 5, 7),
    (table("Advertised services",
           [("metallb_speaker_announced", "", {"instant": True, "fmt": "table"})],
           desc="Which LoadBalancer IPs this speaker is answering ARP for. If a service "
                "is missing here, its VIP is unreachable on the LAN whatever Kubernetes "
                "reports.",
           transformations=[
               {"id": "organize", "options": {"excludeByName": {
                   "Time": True, "__name__": True, "job": True, "instance": True,
                   "cluster": True, "k8s_cluster_name": True, "source": True,
                   "container": True, "pod": True, "endpoint": True, "Value": True,
                   # metallb-system is the speaker's namespace, not the service's - the
                   # Service column already carries the real one (e.g. home/grafana).
                   "protocol": True, "node": True, "namespace": True},
                   "renameByName": {"service": "Service", "ip": "VIP"},
                   "indexByName": {}}},
           ],
           sortby="Service", desc_sort=False), 7, 7),
    (ts("Layer 2 ARP activity",
        [(f"sum(rate(metallb_layer2_requests_received[{RI}]))", "requests received"),
         (f"sum(rate(metallb_layer2_responses_sent[{RI}]))", "responses sent"),
         (f"sum(rate(metallb_layer2_gratuitous_sent[{RI}]))", "gratuitous sent")],
        unit="pps", decimals=3, fill=14,
        overrides=[ovr_name("requests received", {"color": fixed(CYAN)}),
                   ovr_name("responses sent", {"color": fixed(GREEN)}),
                   ovr_name("gratuitous sent", {"color": fixed(VIOLET)})],
        desc="How LoadBalancer VIPs are claimed on a flat L2 network: MetalLB answers ARP "
             "for them. A burst of gratuitous ARP is a VIP moving."), 12, 7),
])

# ─────────────────────────── ASSEMBLY ───────────────────────────
scope_to_node(L.panels[FIRST_SCOPED:])

spec = {
    # Explicit, and the fix for the duplicate: without a uid here the file provisioner
    # invents one per import, so this dashboard could never be the same object as the one
    # that was pushed to uid `networking`. Keeping `networking` preserves the /d/networking
    # URL, which is the copy that was bookmarked.
    #
    # It must stay DIFFERENT from its folder uid (`networking-folder`). Grafana's
    # browse-dashboards page builds a tree keyed by uid, so a dashboard whose uid equals its
    # parent folder's becomes its own parent and the folder page dies with "RangeError:
    # Maximum call stack size exceeded" in DashboardListPage - while /d/<uid> still loads
    # perfectly, which makes it look like a folder permissions problem. Same convention as
    # k8s-folder / talos-k8s-cluster.
    "uid": "networking",
    "title": "Homelab Networking — Edge to NIC",
    "description": "Every networking signal this cluster produces: Cloudflare tunnel and "
                   "edge POPs, WAN probes, host NIC, sockets and TCP health, CoreDNS, and "
                   "the cluster overlay with MetalLB.",
    "tags": ["networking", "homelab", "cloudflare"],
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
    "templating": {"list": [
        {"name": "node", "label": "Node", "type": "query", "datasource": DS,
         "query": {"qryType": 1, "query": "label_values(kube_node_info, node)", "refId": "node"},
         "definition": "label_values(kube_node_info, node)",
         "multi": False, "includeAll": False,
         "current": {"text": "talos-m920q", "value": "talos-m920q"},
         "refresh": 2, "sort": 1, "options": []},
        # veth* is one interface per running pod and would swamp the picker; the rest are
        # kernel pseudo-devices that never carry traffic. The NIC is eno2 on talos-m920q and
        # eno1 on talos-worker1, so both are selected and the list is not filtered by $node:
        # switching nodes then always lands on that node's NIC.
        {"name": "interface", "label": "Interface", "type": "query", "datasource": DS,
         "query": {"qryType": 1, "query": "label_values(node_network_up, device)",
                   "refId": "interface"},
         "definition": "label_values(node_network_up, device)",
         "regex": "/^(?!veth|dummy|sit0|ip6tnl|teql|tunl|bond|lo$)/",
         "multi": True, "includeAll": True, "allValue": ".*",
         "current": {"text": ["eno1", "eno2"], "value": ["eno1", "eno2"]},
         "refresh": 2, "sort": 1, "options": []},
    ]},
    "annotations": {"list": [
        {"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
         "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
         "name": "Annotations & Alerts", "type": "dashboard"},
        # The node has hard-reset unexpectedly eight times. Every traffic cliff on this
        # dashboard should be attributable to one of these or to something real.
        #
        # The query MUST live in `target`, not as a top-level `expr`. The top-level form is
        # the pre-schemaVersion-33 shape; Grafana only rewrites it during schema migration,
        # and this dashboard declares schemaVersion 41, so no migration runs and the
        # Prometheus annotation handler is handed an undefined query.
        {"datasource": DS, "enable": True, "hide": False, "iconColor": RED,
         "name": "Node reboot", "iconSize": 12,
         "target": {"expr": "changes(node_boot_time_seconds[5m]) > 0",
                    "refId": "Anno", "interval": "", "legendFormat": "{{instance}} rebooted"},
         "titleFormat": "{{instance}} rebooted"},
    ]},
}

if __name__ == "__main__":
    # ensure_ascii=False keeps em dashes as literal UTF-8. With the default escaping they
    # come out as —, and gcx's YAML reader rejects that escape when parsing the
    # resource manifest ("',' or '}' must be specified").
    with open("networking.json", "w") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)
        f.write("\n")

    npanels = len([p for p in L.panels if p["type"] != "row"])
    nrows = len([p for p in L.panels if p["type"] == "row"])
    print(f"wrote networking.json: {npanels} panels in {nrows} rows, max y={L.y}")
