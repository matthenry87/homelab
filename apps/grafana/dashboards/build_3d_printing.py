#!/usr/bin/env python3
"""Generate the 3D printing dashboard.

Three sources, each used for what only it has:
  - InfluxDB, through Home Assistant: state, file, progress, temperatures and the smart plug.
    Home Assistant polls OctoPrint every 30 s.
  - apps/obico/exporter.py: failure scores. They exist only while a print runs.
  - OctoPrint's Prometheus Exporter plugin: filament and the cooling fan. Its counters start
    again at 0 when OctoPrint restarts.

Home Assistant writes a state only when it changes, hence fill(previous). InfluxDB does not
look before the start of the range, so a line begins at the first change inside it. It also
skips "unavailable", so the last known state stays up if OctoPrint goes away.

Checked by rendering it in Grafana 13.3.2 against a real print's InfluxDB history, with
simulated Obico and plugin series.
"""
import json

from _panels import *   # noqa: F403 - panel builders, palette, Layout, THR, fixed, ...

# Lives in Grafana's own database, not in datasources.yaml, which explains why.
INFLUX = {"type": "influxdb", "uid": "ffkzn9bzaqha8f"}
OP = "office_octoprint_"
PLUG = "office_printer_plug_"
# Where Obico puts its warning and its failure on the 0-1 scale.
WARN, FAIL = 0.333, 0.667
WAITING = "No data"


def influx(p, *queries):
    """Point a panel at InfluxDB. queries: (InfluxQL, series name)."""
    p["datasource"] = INFLUX
    p["targets"] = [{"datasource": INFLUX, "query": q, "rawQuery": True, "alias": alias,
                     "resultFormat": "time_series", "refId": chr(ord("A") + i)}
                    for i, (q, alias) in enumerate(queries)]
    return p


def latest(entity):
    return f'SELECT last("state") FROM "sensor.{OP}{entity}"'


def number(unit, entity, field='mean("value")', fill="none"):
    return (f'SELECT {field} FROM "{unit}" WHERE "entity_id" = \'{entity}\' AND $timeFilter '
            f'GROUP BY time($__interval) fill({fill})')


def celsius(entity, fn="mean", fill="none"):
    # Home Assistant stores these in Fahrenheit; slicers and filament labels use Celsius.
    return number("°F", OP + entity, f'({fn}("value") - 32) * 5 / 9', fill)


def beside(L, chart, stats):
    """A 16-wide chart with small panels stacked to its right, two to a line.

    Layout.add() only fills left to right, so it would put the second line under the chart.
    stats: list of (panel, width).
    """
    L.add([(chart, 16, 8)])
    x, y = 16, L.y - 8
    for p, w in stats:
        if x + w > 24:
            x, y = 16, y + 4
        p["gridPos"] = {"h": 4, "w": w, "x": x, "y": y}
        L.panels.append(p)
        x += w


STATES = [{"type": "value", "options": {
    "operational": {"text": "IDLE", "color": BLUE, "index": 0},
    "starting": {"text": "STARTING", "color": TEAL, "index": 1},
    "printing": {"text": "PRINTING", "color": GREEN, "index": 2},
    "finishing": {"text": "FINISHING", "color": TEAL, "index": 3},
    "pausing": {"text": "PAUSING", "color": AMBER, "index": 4},
    "paused": {"text": "PAUSED", "color": AMBER, "index": 5},
    "resuming": {"text": "RESUMING", "color": TEAL, "index": 6},
    "cancelling": {"text": "CANCELLING", "color": ORANGE, "index": 7},
    "error": {"text": "ERROR", "color": RED, "index": 8},
    "offline": {"text": "OFFLINE", "color": RED, "index": 9},
}}]
SCORE = THR((GREEN, None), (AMBER, WARN), (RED, FAIL))

L = Layout()

finish = influx(stat("FINISH TIME", [], graph="none", color=fixed(VIOLET), textsize=24,
                     unit="time:ddd h:mm A", novalue=WAITING,
                     desc="OctoPrint's estimate for the current print. Between prints it keeps "
                          "the last one."),
                (latest("estimated_finish_time"), "Finish"))
finish["transformations"] = [{"id": "convertFieldType", "options": {"fields": {}, "conversions": [
    {"targetField": "Finish", "destinationType": "time"}]}}]
finish["options"]["reduceOptions"]["fields"] = "/^Finish$/"

file = influx(stat("FILE", [], graph="none", color=fixed("text"), textsize=16,
                   novalue=WAITING, desc="The file loaded in OctoPrint."),
              (latest("current_file"), "File"))
file["options"]["reduceOptions"]["fields"] = "/^File$/"

state = influx(stat("PRINTER", [], graph="none", colormode="background", textsize=26,
                    mappings=STATES, novalue=WAITING,
                    desc="The last state Home Assistant saw. It does not change if OctoPrint "
                         "itself goes away."),
               (latest("current_state"), "State"))
state["options"]["reduceOptions"]["fields"] = "/^State$/"

L.add([
    (state, 4, 4),
    (influx(stat("PROGRESS", [], unit="percent", decimals=0, graph="none", color=fixed(CYAN),
                 textsize=26, novalue=WAITING, desc="How far through the file OctoPrint is."),
            (f'SELECT last("value") FROM "%" WHERE "entity_id" = \'{OP}job_percentage\'',
             "Progress")), 4, 4),
    (finish, 4, 4),
    (stat("FAILURE SCORE", [("max(obico_failure_score)", "", {"instant": True})], decimals=2, graph="none",
          color={"mode": "thresholds"}, thresholds=SCORE, textsize=26, novalue="NOT PRINTING",
          desc="Obico's score for the print now, 0 to 1. It warns at 0.33 and pauses the "
               "print at 0.67."), 4, 4),
    (influx(stat("POWER NOW", [], unit="watt", decimals=0, graph="none", color=fixed(AMBER),
                 textsize=26, novalue=WAITING, desc="The printer's smart plug."),
            (f'SELECT last("value") FROM "W" WHERE "entity_id" = \'{PLUG}power\'', "Power")),
     4, 4),
    (file, 4, 4),
])

timeline = influx(statetimeline("Printer state", [], mappings=STATES, legend=False,
                                desc="Starts at the first change inside the selected range."),
                  (f'SELECT last("state") FROM "sensor.{OP}current_state" WHERE $timeFilter '
                   'GROUP BY time($__interval) fill(previous)', "State"))
timeline["options"]["showValue"] = "auto"
timeline["interval"] = "30s"
L.add([(timeline, 24, 4)])

L.row("Temperatures and progress")
DASH = {"custom.lineStyle": {"fill": "dash", "dash": [8, 6]}, "custom.fillOpacity": 0,
        "custom.lineWidth": 1, "custom.lineInterpolation": "stepAfter"}
temps = influx(ts("Temperatures", [], unit="celsius", decimals=0, fill=0, smooth=False,
                  overrides=[ovr_name("Nozzle", {"color": fixed(ORANGE)}),
                             ovr_name("Nozzle target", {"color": fixed(ORANGE), **DASH}),
                             ovr_name("Bed", {"color": fixed(CYAN)}),
                             ovr_name("Bed target", {"color": fixed(CYAN), **DASH})],
                  desc="A solid line leaving its dashed target in the middle of a print points "
                       "at a heater, a sensor or a draft."),
               (celsius("actual_tool0_temp"), "Nozzle"),
               (celsius("target_tool0_temp", "last", "previous"), "Nozzle target"),
               (celsius("actual_bed_temp"), "Bed"),
               (celsius("target_bed_temp", "last", "previous"), "Bed target"))
temps["interval"] = "30s"
progress = influx(ts("Progress", [], unit="percent", decimals=0, minv=0, maxv=100, smooth=False,
                     color=fixed(CYAN), desc="A flat stretch is a pause."),
                  (number("%", OP + "job_percentage", 'last("value")', "previous"), "Progress"))
progress["interval"] = "30s"
L.add([(temps, 14, 9), (progress, 10, 9)])

L.row("Failure detection — Obico")
scores = ts(
    "Failure score", [("max(obico_failure_score)", "Score")], decimals=2, minv=0, maxv=1,
    fill=10, smooth=False, color=fixed(PINK), thresholds=THR(("transparent", None), (AMBER, WARN),
                                                             (RED, FAIL)),
    desc="Lines mark where Obico warns (0.33) and where it pauses the print (0.67). It pauses "
         "a print only once, so watch this after you resume one.")
scores["fieldConfig"]["defaults"]["custom"].update(
    spanNulls=False,   # a gap is no print
    thresholdsStyle={"mode": "dashed"})
beside(L, scores, [
    (stat("WORST SCORE", [("max(max_over_time(obico_failure_score[$__range]))", "",
                             {"instant": True})],
          decimals=2, graph="none", color={"mode": "thresholds"}, thresholds=SCORE, textsize=24,
          novalue=WAITING, desc="In the selected range."), 4),
    (stat("FRAMES", [("sum(increase(obico_frames_total[$__range]))", "",
                              {"instant": True})],
          unit="short", decimals=0, graph="none", color=fixed(BLUE), textsize=24, novalue=WAITING,
          desc="Camera frames checked in the selected range. 0 during "
               "a print means nothing is watching it."), 4),
    (stat("WATCHING", [("min(obico_printer_watching) * min(obico_up)", "", {"instant": True})],
          graph="none", colormode="background", textsize=24, textmode="value", novalue=WAITING,
          mappings=[{"type": "value", "options": {
              "1": {"text": "ON", "color": GREEN, "index": 0},
              "0": {"text": "OFF", "color": RED, "index": 1}}}],
          desc="Whether failure detection is switched on in Obico. OFF also means the exporter "
               "could not read Obico's database."), 4),
    (stat("ALL PRINTS", [('sum(obico_prints{result="finished"})', "Finished", {"instant": True}),
                               ('sum(obico_prints{result="cancelled"})', "Cancelled", {"instant": True}),
                               ("sum(obico_prints_alerted)", "Alerted", {"instant": True})],
          graph="none", color=fixed("text"), textsize=18, titlesize=11,
          textmode="value_and_name", novalue=WAITING,
          desc="Prints in Obico's history. Alerted ones are also counted as finished or "
               "cancelled."), 4),
])

L.row("Power and filament")
power = influx(ts("Power", [], unit="watt", decimals=0, color=fixed(AMBER), smooth=False,
                  desc="Peaks at the start are the bed and nozzle heating."),
               (number("W", PLUG + "power"), "Power"))
power["interval"] = "1m"
energy = influx(stat("ENERGY", [], unit="kwatth", graph="none", color=fixed(AMBER),
                     textsize=24, novalue=WAITING,
                     desc="In the selected range, idle time included."),
                ('SELECT sum("d") FROM (SELECT non_negative_difference(last("value")) AS "d" '
                 f'FROM "kWh" WHERE "entity_id" = \'{PLUG}energy\' AND $timeFilter '
                 'GROUP BY time(5m))', "Energy"))
hours = influx(stat("PRINT TIME", [], unit="m", decimals=1, graph="none", color=fixed(GREEN),
                    textsize=24, novalue=WAITING, desc="In the selected range, pauses excluded."),
               ('SELECT sum("on") FROM (SELECT last("value") AS "on" '
                f'FROM "binary_sensor.{OP}printing" WHERE $timeFilter '
                'GROUP BY time(1m) fill(previous))', "Printing"))
beside(L, power, [
    (energy, 4),
    (hours, 4),
    (stat("FILAMENT USED", [("sum(increase(octoprint_extrusion_total[$__range]))", "",
                             {"instant": True})],
          unit="lengthmm", decimals=1, graph="none", color=fixed(VIOLET), textsize=24,
          novalue=WAITING, desc="In the selected range."), 8),
])
fan = ts("Part cooling fan", [("max(octoprint_print_fan_speed) / 255", "Fan")],
         unit="percentunit", decimals=0, minv=0, maxv=1, smooth=False, color=fixed(TEAL),
         desc="The speed the file asks for, not a measurement: a stalled fan still reads 100%.")
filament = ts("Filament in this print", [("max(octoprint_extrusion_print)", "Filament")],
              unit="lengthmm", decimals=1, smooth=False, color=fixed(VIOLET),
              desc="Back to 0 half a minute after a print ends.")
L.add([(filament, 12, 8), (fan, 12, 8)])

spec = {
    "uid": "3d-printing",
    "title": "3D printing",
    "description": "What the printer is doing, whether Obico thinks it is failing, and what a "
                   "print costs in power and filament.",
    "tags": ["3d-printing", "octoprint", "obico", "homelab"],
    "timezone": "browser",
    "editable": True,
    "graphTooltip": 1,
    "schemaVersion": 41,
    "version": 0,
    "refresh": "1m",
    "time": {"from": "now-12h", "to": "now"},
    "timepicker": {"refresh_intervals": ["30s", "1m", "5m", "15m"]},
    "fiscalYearStartMonth": 0,
    "weekStart": "",
    "panels": L.panels,
    "templating": {"list": []},
    "annotations": {"list": [
        {"builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
         "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
         "name": "Annotations & Alerts", "type": "dashboard"},
    ]},
}

if __name__ == "__main__":
    with open("3d-printing.json", "w") as f:
        json.dump(spec, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"wrote 3d-printing.json: {len([p for p in L.panels if p['type'] != 'row'])} panels, max y={L.y}")
