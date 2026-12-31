#!/usr/bin/env python3
"""Generate the radio spectrum dashboard.

Data comes from apps/hackrf/: average and peak power per 1 MHz, one sample a minute.

Every value is negative (dB relative to full scale), which breaks two defaults in
_panels.py: heatmap() hides cells below 1e-9, which would be all of them, and ts() pins the
axis to include 0. Both are overridden here. An empty filterValues does not turn the
filter off: Grafana fills the 1e-9 back in.

Checked by rendering it in Grafana 13.3.2 against simulated data.
"""
import json

from _panels import *   # noqa: F403 - panel builders, palette, Layout, THR, fixed, ...

PEAK, AVG = "radio_power_peak_db", "radio_power_avg_db"
UNIT = "dB"
WAITING = "No data"
# (name, first MHz, last MHz, what is there). US allocations.
BANDS = [
    ("FM radio", 88, 107, "Broadcast stations. Always on, so it doubles as the check that the "
                          "antenna is connected."),
    ("Aircraft voice", 118, 136, "Towers and pilots. Short transmissions, so look for "
                                 "speckles, not stripes."),
    ("433 MHz devices", 430, 439, "Weather sensors, remotes, tire pressure sensors and "
                                  "amateur radio."),
    ("915 MHz devices", 902, 927, "Smart meters, LoRa, Z-Wave and cordless gadgets."),
]
COLORS = [CYAN, AMBER, PINK, GREEN]
# Marks a nearby 433 MHz remote. At LNA 32 / VGA 20 dB the usual peak is about -50, a remote in
# the house reads -16 to -19, and nothing else has passed -40. Revisit after a gain change.
STRONG_433 = -30


def sel(metric, lo, hi):
    return f'{metric}{{mhz=~"{"|".join(str(m) for m in range(lo, hi + 1))}"}}'


def waterfall(title, expr, desc):
    # Rows are drawn in the order the series arrive, and 100 sorts before 88 as text.
    # sort_by_label_numeric is VictoriaMetrics only.
    p = heatmap(title, [(f'sort_by_label_numeric({expr}, "mhz")', "{{mhz}}")], desc=desc,
                scheme="Blues")      # one hue; Grafana runs it dark to light on a dark theme
    p["options"]["filterValues"] = {"le": -1000}
    p["options"]["cellGap"] = 0
    p["options"]["yAxis"] = {"axisPlacement": "left", "reverse": False}
    p["options"]["cellValues"] = {"unit": UNIT, "decimals": 0}
    p["options"]["tooltip"]["showColorScale"] = True
    p["maxDataPoints"] = 240     # rows x columns is what the browser has to draw
    p["interval"] = "1m"
    return p


L = Layout()

L.add([
    (stat("RECEIVER", [("max(hackrf_up)", "")], graph="none", colormode="background",
          textsize=26, textmode="value", novalue="NOT DEPLOYED",
          mappings=[{"type": "value", "options": {
              "1": {"text": "LISTENING", "color": GREEN, "index": 0},
              "0": {"text": "NO HACKRF", "color": RED, "index": 1}}}],
          desc="NO HACKRF means the pod runs but gets no samples: unplugged, a charge-only "
               "cable, or something else is using it."), 6, 4),
    (stat("SWEEPS PER SECOND", [(f"rate(hackrf_sweeps_total[{RI}])", "")], decimals=1,
          color=fixed(BLUE), textsize=26, novalue=WAITING,
          desc="Passes over the whole range each second. A transmission shorter than one "
               "pass can be missed."), 6, 4),
    (stat("BACKGROUND NOISE", [(f"quantile(0.5, {AVG})", "")], unit=UNIT, decimals=1,
          color=fixed(TEAL), textsize=26, novalue=WAITING,
          desc="The median frequency's average power. If it jumps, look for a gain change or a "
               "noisy appliance near the antenna."), 6, 4),
    (stat("STRONGEST SIGNAL", [(f"topk(1, {PEAK})", "{{mhz}} MHz", {"instant": True})], unit=UNIT, decimals=0,
          graph="none", color=fixed(VIOLET), textsize=26, textmode="value_and_name", novalue=WAITING,
          desc="The frequency with the highest peak in the last minute."), 6, 4),
])

L.row("The whole range")
# 920 rows would be under a pixel each, so the overview takes the peak of every 10 MHz.
L.add([(waterfall(
    "Waterfall — peak power, 80 to 1000 MHz",
    f'max by (mhz) (label_replace({PEAK}, "mhz", "${{1}}0", "mhz", "(.+)."))',
    "Time runs left to right, frequency (MHz) bottom to top. A horizontal stripe is a "
    "transmitter that is always on; a speckle is a short burst. Each row is the strongest "
    "reading in 10 MHz. The levels are relative, not calibrated dBm."), 24, 13)])

spectrum = ts("Spectrum now", [], unit=UNIT, axisLabel="", fill=0, width=1, smooth=False,
              desc="Power at each frequency over the last minute of the selected range. A wide gap "
                   "between peak and average means short bursts; lines close together mean "
                   "a steady transmitter.",
              overrides=[ovr_name("Peak", {"color": fixed(CYAN)}),
                         ovr_name("Average", {"color": fixed(VIOLET)}),
                         ovr_name("Frequency", {"unit": "suffix:MHz", "decimals": 0})])
spectrum["type"] = "trend"
spectrum["targets"] = [tgt(PEAK, instant=True, ref="A", fmt="table"),
                       tgt(AVG, instant=True, ref="B", fmt="table")]
del spectrum["fieldConfig"]["defaults"]["custom"]["axisSoftMin"]
spectrum["options"]["xField"] = "Frequency"
spectrum["options"]["tooltip"]["sort"] = "none"
spectrum["transformations"] = [
    {"id": "filterFieldsByName", "options": {"include": {"pattern": "^(mhz|Value.*)$"}}},
    {"id": "merge", "options": {}},
    {"id": "convertFieldType", "options": {"fields": {}, "conversions": [
        {"targetField": "mhz", "destinationType": "number"}]}},
    {"id": "organize", "options": {"excludeByName": {}, "indexByName": {}, "renameByName": {
        "mhz": "Frequency", "Value #A": "Peak", "Value #B": "Average"}}},
    {"id": "sortBy", "options": {"fields": {}, "sort": [{"field": "Frequency"}]}},
]
L.add([(spectrum, 16, 10),
       (table("Louder than usual",
              [(f"sort_desc(topk(15, {PEAK} - median_over_time({PEAK}[24h]) > 6))", None,
                {"instant": True, "fmt": "table"})],
              desc="Frequencies whose peak is more than 6 dB above their own median for the "
                   "past 24 hours. Needs a few hours of history before it means much.",
              novalue="Nothing unusual", sortby="Above usual",
              overrides=[ovr_name("Above usual", {"unit": UNIT, "decimals": 0,
                                                  "color": fixed("text")})],
              transformations=[
                  {"id": "filterFieldsByName", "options": {"include": {"names": ["mhz", "Value"]}}},
                  {"id": "convertFieldType", "options": {"fields": {}, "conversions": [
                      {"targetField": "mhz", "destinationType": "number"}]}},
                  {"id": "organize", "options": {"excludeByName": {}, "indexByName": {},
                                                 "renameByName": {"mhz": "MHz", "Value": "Above usual"}}}]),
        8, 10)])

L.row("Bands — one row per MHz")
L.add([(waterfall(name, sel(PEAK, lo, hi), f"{lo}-{hi + 1} MHz. {what}"), 12, 9)
       for name, lo, hi, what in BANDS])

activity = ts("Strongest signal in each band",
              [(f"max({sel(PEAK, lo, hi)})", name) for name, lo, hi, _ in BANDS],
              unit=UNIT, fill=0, decimals=0, smooth=False,
              overrides=[ovr_name(b[0], {"color": fixed(c)}) for b, c in zip(BANDS, COLORS)],
              desc="Compare a band with itself over time, not with the others: the antenna "
                   "hears some bands far better than others.")
del activity["fieldConfig"]["defaults"]["custom"]["axisSoftMin"]
activity["interval"] = "1m"
L.add([(activity, 24, 8)])

spec = {
    "uid": "radio",
    "title": "Radio spectrum — 80 to 1000 MHz",
    "description": "What the HackRF hears, minute by minute. Shows that a frequency is busy, "
                   "not who is transmitting or what they send.",
    "tags": ["radio", "hackrf", "homelab", "networking"],
    "timezone": "browser",
    "editable": True,
    "graphTooltip": 1,
    "schemaVersion": 41,
    "version": 0,
    "refresh": "1m",
    "time": {"from": "now-3h", "to": "now"},
    "timepicker": {"refresh_intervals": ["1m", "5m", "15m", "1h"]},
    "fiscalYearStartMonth": 0,
    "weekStart": "",
    "panels": L.panels,
    "templating": {"list": []},
    "annotations": {"list": [
        {"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
         "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
         "name": "Annotations & Alerts", "type": "dashboard"},
        # The query must live in `target`; build_networking.py explains why. A marker sits at
        # the scrape, so the signal came in the minute before it. count() because Grafana drops
        # annotations whose value is not above 0, and every power reading is negative.
        {"datasource": DS, "enable": True, "hide": False, "iconColor": AMBER,
         "name": "Strong 433 MHz signal", "iconSize": 12,
         "target": {"expr": f'count({PEAK}{{mhz="433"}} > {STRONG_433})',
                    "refId": "Anno", "interval": "", "legendFormat": "Strong 433 MHz signal"},
         "titleFormat": "Strong 433 MHz signal"},
    ]},
}

if __name__ == "__main__":
    with open("radio.json", "w") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"wrote radio.json: {len([p for p in L.panels if p['type'] != 'row'])} panels, max y={L.y}")
