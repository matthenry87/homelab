#!/usr/bin/env python3
"""Generate the Wi-Fi devices dashboard: which device has bad Wi-Fi, and who uses it.

Checked by rendering it in Grafana 13.3.2 against the live metrics.

Data comes from apps/unpoller/, which hashes client names and MACs on purpose, so devices are
told apart by IP address. Names are looked up when the page loads, from the UniFi device
trackers Home Assistant writes to InfluxDB. That keeps them out of the metrics and out of this
public repo. Most trackers are disabled in Home Assistant; enabling one adds its name here.

There is one access point, so this has no roaming panels. transmit/receive are from the access
point's side: transmit is download for the device.

For the first reading after a device connects, unpoller reports no radio and 0 satisfaction.
radio!="" drops those; otherwise every reconnect looks like a fault. The traffic and retry
counters have no radio label at all, so they must not use it.
"""
import json

from _panels import *   # noqa: F403 - panel builders, palette, Layout, THR, fixed, ...

# Lives in Grafana's own database, not in datasources.yaml, which explains why.
INFLUX = {"type": "influxdb", "uid": "ffkzn9bzaqha8f"}
C = "unpoller_client_"
COUNTER = 'wired="false", ip=~"$device"'
SEL = COUNTER + ', radio!=""'
AIRTIME = "unpoller_device_radio_channel_utilization_total_ratio"
WAITING = "No data"
# Fixed addresses this repo already names elsewhere.
KNOWN = {"192.168.50.160": "Kitchen camera", "192.168.50.169": "Printer camera",
         "192.168.50.171": "Ulanzi clock", "192.168.50.193": "OctoPrint"}

signal_thr = THR((RED, None), (ORANGE, -75), (AMBER, -67), (GREEN, -60))
happy_thr = THR((RED, None), (AMBER, 0.8), (GREEN, 0.9))
retry_thr = THR((GREEN, None), (AMBER, 0.3), (RED, 0.5))
airtime_thr = THR((GREEN, None), (AMBER, 0.5), (ORANGE, 0.7), (RED, 0.85))


def by_ip(metric):
    return f"max by (ip) ({C}{metric}{{{SEL}}})"


def steady(metric):
    return f"avg by (ip) (avg_over_time({C}{metric}{{{SEL}}}[10m]))"


def grown(metric, window):
    return f"sum by (ip) (increase({C}{metric}{{{COUNTER}}}[{window}]))"


def retries(window, least):
    """Share of sends that were retries. Under `least` sends the ratio is just noise."""
    return (f"{grown('transmit_retries_total', window)} / "
            f"({grown('wifi_attempts_transmit_total', window)} > {least})")


def rate(metric):
    return f"sum by (ip) (rate({C}{metric}{{{COUNTER}}}[{RI}])) * 8"


def count(expr):
    return f"count({expr}) or vector(0)"


NAMES = [ovr_name(ip, {"displayName": f"{name} ({ip.rsplit('.', 1)[1]})"})
         for ip, name in KNOWN.items()]
bad = THR((GREEN, None), (AMBER, 1), (RED, 5))
L = Layout()

L.add([
    (stat("DEVICES ONLINE", [(count(by_ip("uptime_seconds")), "")], decimals=0,
          color=fixed(TEAL), textsize=26, novalue=WAITING,
          desc="Connected to Wi-Fi now."), 4, 4),
    (stat("WEAK SIGNAL", [(count(f'{steady("radio_signal_db")} < -75'), "")], decimals=0,
          color={"mode": "thresholds"}, thresholds=bad, textsize=26,
          desc="Devices below -75 dBm: too far from the access point, or too much in the way."),
     4, 4),
    (stat("UNHAPPY", [(count(f'{steady("satisfaction_ratio")} < 0.8'), "")], decimals=0,
          color={"mode": "thresholds"}, thresholds=bad, textsize=26,
          desc="Devices whose UniFi satisfaction averages below 80% over 10 minutes."), 4, 4),
    (stat("RETRYING A LOT", [(count(f"{retries('1h', 100)} > 0.3"), "")], decimals=0,
          color={"mode": "thresholds"}, thresholds=bad, textsize=26,
          desc="Devices where over 30% of sends in the last hour were retries. When most are on "
               "2.4 GHz, the cause is usually the busy channel, not the devices."), 4, 4),
    (stat("2.4 GHZ AIRTIME", [(f'max({AIRTIME}{{band="2.4"}})', "")], unit="percentunit",
          decimals=0, color={"mode": "thresholds"}, thresholds=airtime_thr, textsize=26,
          desc="Share of time the channel is busy, neighbours included. Above about 70% expect "
               "slower, less reliable Wi-Fi."), 4, 4),
    (stat("5 GHZ AIRTIME", [(f'max({AIRTIME}{{band="5"}})', "")], unit="percentunit",
          decimals=0, color={"mode": "thresholds"}, thresholds=airtime_thr, textsize=26,
          desc="Share of time the channel is busy, neighbours included."), 4, 4),
])

# One instant query per column, joined on ip. Dropping everything but ip and the value first
# is what lets the join line up.
COLUMNS = [   # (title, query, unit, decimals, thresholds)
    ("Signal", by_ip("radio_signal_db"), "suffix: dBm", 0, signal_thr),
    ("Satisfaction", by_ip("satisfaction_ratio"), "percentunit", 0, happy_thr),
    ("Retries 1h", retries("1h", 100), "percentunit", 0, retry_thr),
    ("Link speed", by_ip("radio_transmit_rate_bps"), "bps", 0, None),
    ("Download 24h", grown("transmit_bytes_total", "24h"), "bytes", 1, None),
    ("Upload 24h", grown("receive_bytes_total", "24h"), "bytes", 1, None),
    # The labels change with the channel, so resets() has to run on the merged series.
    ("Reconnects 24h", f"resets(({by_ip('uptime_seconds')})[24h:1m])", "short", 0, None),
    ("Connected for", by_ip("uptime_seconds"), "s", 0, None),
]
refs = [chr(ord("A") + i) for i in range(len(COLUMNS))]
band = (f'max by (ip, radio) (label_map({C}radio_signal_db{{{SEL}}}, "radio", '
        '"ng", "2.4 GHz", "na", "5 GHz", "6e", "6 GHz"))')
devices = table("Every device, weakest signal first", [], sortby="Signal", desc_sort=False,
                desc="Click a heading to sort. Names come from Home Assistant; to add one, "
                     "enable that device's UniFi tracker there.")
devices["fieldConfig"]["defaults"]["custom"]["filterable"] = False
devices["datasource"] = {"type": "datasource", "uid": "-- Mixed --"}
devices["targets"] = [tgt(q, instant=True, ref=r, fmt="table")
                      for r, (_, q, *_rest) in zip(refs, COLUMNS)]
devices["targets"].append(tgt(band, instant=True, ref="R", fmt="table"))
devices["targets"].append({
    "datasource": INFLUX, "refId": "N", "rawQuery": True, "resultFormat": "table",
    "query": 'SELECT last("ip_str") AS "ip", "friendly_name_str" AS "Name" FROM /^device_tracker\\./ '
             "WHERE \"source_type_str\" = 'router'"})
devices["transformations"] = [
    {"id": "filterFieldsByName", "options": {"include": {"pattern": "^(ip|radio|Name|Value #[A-H])$"}}},
    {"id": "joinByField", "options": {"byField": "ip", "mode": "outer"}},
    # Names of devices that are not connected have no readings.
    {"id": "filterByValue", "options": {"type": "exclude", "match": "any", "filters": [
        {"fieldName": "Value #A", "config": {"id": "isNull", "options": {}}}]}},
    {"id": "organize", "options": {
        "excludeByName": {},
        "indexByName": {"ip": 0, "Name": 1, "radio": 2,
                        **{f"Value #{r}": i + 3 for i, r in enumerate(refs)}},
        "renameByName": {"ip": "Device", "radio": "Band",
                         **{f"Value #{r}": c[0] for r, c in zip(refs, COLUMNS)}}}},
]
for title, _, unit, decimals, thr in COLUMNS:
    props = {"unit": unit, "decimals": decimals, "custom.width": 128}
    if thr:
        props.update({"thresholds": {"mode": "absolute", "steps": thr},
                      "custom.cellOptions": {"type": "color-text"}})
    devices["fieldConfig"]["overrides"].append(ovr_name(title, props))
devices["fieldConfig"]["overrides"].append(ovr_name("Device", {"mappings": [
    {"type": "value", "options": {ip: {"text": f"{ip}  {name}", "index": i}
                                  for i, (ip, name) in enumerate(KNOWN.items())}}],
    "custom.width": 230}))
devices["fieldConfig"]["overrides"].append(ovr_name("Band", {"custom.width": 80}))
L.add([(devices, 24, 20)])

WORST = "The six worst over the selected range. Pick devices at the top to see only those."


def worst(title, expr, desc, **kw):
    return ts(title, [(expr, "{{ip}}")], desc=f"{desc} {WORST}", fill=0, smooth=False,
              overrides=NAMES, legend="table", placement="right", calcs=["mean"], **kw)


L.row("Trouble over time")
signal = worst("Weakest signal", f"bottomk_avg(6, {steady('radio_signal_db')})",
               "10-minute average. Closer to 0 is stronger: -60 is good, below -75 is trouble.", unit="suffix: dBm", decimals=0)
del signal["fieldConfig"]["defaults"]["custom"]["axisSoftMin"]
L.add([
    (signal, 12, 9),
    (worst("Lowest satisfaction", f"bottomk_avg(6, {steady('satisfaction_ratio')})",
           "UniFi's own score for each connection, 10-minute average.", unit="percentunit", decimals=0, maxv=1), 12, 9),
    (worst("Most retries", f"topk_avg(6, {retries('30m', 100)})",
           "Share of sends that had to be repeated, over 30 minutes.", unit="percentunit", decimals=0, minv=0), 12, 9),
    (ts("Airtime by band", [(f"max by (band) ({AIRTIME})", "{{band}} GHz")], unit="percentunit",
        decimals=0, minv=0, maxv=1, fill=10, smooth=False,
        overrides=[ovr_name("2.4 GHz", {"color": fixed(AMBER)}),
                   ovr_name("5 GHz", {"color": fixed(CYAN)})],
        desc="If retries rise with this, the channel is the problem, not one device."), 12, 9),
])

L.row("Who is using it")
BUSY = "The six busiest over the selected range. Pick devices at the top to see only those."
L.add([
    (ts(title, [(f"topk_avg(6, {rate(metric)})", "{{ip}}")], unit="bps", decimals=1, minv=0,
        fill=10, smooth=False, overrides=NAMES, legend="table", placement="right",
        calcs=["mean"], desc=f"{what} {BUSY}"), 12, 9)
    for title, metric, what in [
        ("Downloads", "transmit_bytes_total", "Traffic to each device."),
        ("Uploads", "receive_bytes_total", "Traffic from each device. Cameras send all day.")]
])

spec = {
    "uid": "wifi-devices",
    "title": "Wi-Fi devices",
    "description": "Which device has bad Wi-Fi, and which one is using it all. The Networking "
                   "dashboard has the whole-house totals.",
    "tags": ["wifi", "unifi", "homelab", "networking"],
    "timezone": "browser",
    "editable": True,
    "graphTooltip": 1,
    "schemaVersion": 41,
    "version": 0,
    "refresh": "1m",
    "time": {"from": "now-24h", "to": "now"},
    "timepicker": {"refresh_intervals": ["1m", "5m", "15m", "1h"]},
    "fiscalYearStartMonth": 0,
    "weekStart": "",
    "panels": L.panels,
    "templating": {"list": [{
        "name": "device", "label": "Device", "type": "query", "datasource": DS,
        "definition": f'label_values({C}radio_signal_db{{wired="false"}}, ip)',
        "query": {"query": f'label_values({C}radio_signal_db{{wired="false"}}, ip)', "refId": "Var"},
        "refresh": 2, "sort": 7, "multi": True, "includeAll": True, "allValue": ".*",
        "current": {"text": ["All"], "value": ["$__all"]}, "options": [], "hide": 0}]},
    "annotations": {"list": [
        {"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
         "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
         "name": "Annotations & Alerts", "type": "dashboard"},
    ]},
}

if __name__ == "__main__":
    with open("wifi.json", "w") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"wrote wifi.json: {len([p for p in L.panels if p['type'] != 'row'])} panels, max y={L.y}")
