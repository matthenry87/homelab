#!/usr/bin/env python3
"""Obico failure-detection scores -> Prometheus metrics.

Neither Obico's web server nor its ML API has a metrics endpoint. The scores are in its
SQLite database, in one row per printer that is overwritten after every detection (about
every 10s while printing), so this reads that row on each scrape. Standard library only,
run from a ConfigMap by the stock python image, like apps/cloudflare-exporter/.

The database is opened read-only, and the queries name their columns on purpose:
app_printer also holds the printer's auth token, which has no business here.

The tables are Obico's own and can change in any release. If a query fails, obico_up goes
to 0 and the other series stop, so check obico_up after bumping the chart.

The scores are only exported while a print is running. Obico leaves the last ones in place
when a print ends, and they would otherwise look like a live reading until the next print.
"""
import os
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB = os.environ.get("OBICO_DB", "/data/db.sqlite3")
PORT = int(os.environ.get("LISTEN_PORT", "9199"))

PRINTERS = """
SELECT p.id, p.name, p.watching,
       j.id IS NOT NULL AND j.finished_at IS NULL AND j.cancelled_at IS NULL AS printing,
       j.alerted_at IS NOT NULL AS alerted,
       s.normalized_p, s.current_p, s.ewm_mean, s.rolling_mean_short, s.rolling_mean_long,
       s.lifetime_frame_num, s.updated_at
FROM app_printer p
LEFT JOIN app_print j ON j.id = p.current_print_id
LEFT JOIN app_printerprediction s ON s.printer_id = p.id
WHERE p.deleted IS NULL AND p.archived_at IS NULL
"""

# Deleting a print in Obico's UI only marks the row, and it still happened, so these count it.
PRINTS = """
SELECT printer_id,
       SUM(finished_at IS NOT NULL AND cancelled_at IS NULL) AS finished,
       SUM(cancelled_at IS NOT NULL) AS cancelled,
       SUM(alerted_at IS NOT NULL) AS alerted
FROM app_print GROUP BY printer_id
"""

# metric, column, help
SCORES = (
    ("obico_failure_score", "normalized_p",
     "The score Obico's gauge shows, 0 to 1: a warning from 1/3, failing from 2/3"),
    ("obico_failure_score_raw", "current_p",
     "Summed confidence of the detections in the latest frame, before any smoothing"),
    ("obico_failure_score_smoothed", "ewm_mean",
     "Moving average of the raw score over about 12 frames"),
    ("obico_failure_score_mean_short", "rolling_mean_short",
     "Mean raw score over about 310 frames of this print"),
    ("obico_failure_score_mean_long", "rolling_mean_long",
     "Mean raw score over about 7200 frames across prints, which Obico treats as normal"),
)


def _query(sql):
    with closing(sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=5)) as db:
        db.row_factory = sqlite3.Row
        return db.execute(sql).fetchall()


def _epoch(text):
    """Django writes naive UTC timestamps to SQLite."""
    return datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp()


def _esc(v):
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def render():
    out = []

    def metric(name, kind, help_, samples):
        out.append(f"# HELP {name} {help_}")
        out.append(f"# TYPE {name} {kind}")
        for labels, value in samples:
            lbl = ",".join(f'{k}="{_esc(v)}"' for k, v in labels.items())
            out.append(f"{name}{{{lbl}}} {value}" if lbl else f"{name} {value}")

    up_help = "1 if Obico's database could be read"
    try:
        printers = _query(PRINTERS)
        prints = {r["printer_id"]: r for r in _query(PRINTS)}
    except sqlite3.Error as exc:
        print(f"cannot read {DB}: {exc}", flush=True)
        metric("obico_up", "gauge", up_help, [({}, 0)])
        return "\n".join(out) + "\n"
    metric("obico_up", "gauge", up_help, [({}, 1)])

    rows = [({"printer": r["name"]}, r) for r in printers]
    scored = [(lbl, r) for lbl, r in rows if r["updated_at"] is not None]
    printing = [(lbl, r) for lbl, r in scored if r["printing"]]

    metric("obico_printer_watching", "gauge",
           "1 if failure detection is switched on for the printer",
           [(lbl, int(r["watching"])) for lbl, r in rows])
    metric("obico_printer_printing", "gauge", "1 while Obico has a print in progress",
           [(lbl, int(r["printing"])) for lbl, r in rows])
    metric("obico_print_alerted", "gauge",
           "1 if Obico has raised a failure alert on the print in progress",
           [(lbl, int(r["alerted"])) for lbl, r in printing])
    for name, column, help_ in SCORES:
        metric(name, "gauge", help_, [(lbl, r[column]) for lbl, r in printing])
    metric("obico_frames_total", "counter", "Camera frames checked for failures",
           [(lbl, r["lifetime_frame_num"]) for lbl, r in scored])
    metric("obico_score_updated_timestamp_seconds", "gauge",
           "When the scores were last written; stops advancing if detection stalls",
           [(lbl, _epoch(r["updated_at"])) for lbl, r in scored])

    counts = [(lbl, prints[r["id"]]) for lbl, r in rows if r["id"] in prints]
    # Gauges, not counters: they are row counts, and go down if Obico purges old prints.
    metric("obico_prints", "gauge", "Ended prints in Obico's history, by how they ended",
           [({**lbl, "result": result}, c[result])
            for lbl, c in counts for result in ("finished", "cancelled")])
    metric("obico_prints_alerted", "gauge",
           "Prints in Obico's history that raised a failure alert",
           [(lbl, c["alerted"]) for lbl, c in counts])
    return "\n".join(out) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):                                          # noqa: N802
        path = self.path.split("?")[0]
        if path == "/healthz":
            self._respond(b"ok\n")
        elif path == "/metrics":
            self._respond(render().encode())
        else:
            self.send_error(404)

    def _respond(self, body):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass        # one line per scrape and probe, saying nothing


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # The kubelet's probe hangs up without reading the body. Not a fault.
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            super().handle_error(request, client_address)


if __name__ == "__main__":
    print(f"serving Obico metrics from {DB} on :{PORT}", flush=True)
    Server(("", PORT), Handler).serve_forever()
