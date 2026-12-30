#!/usr/bin/env python3
"""HackRF spectrum sweep -> Prometheus metrics.

Runs `hackrf_sweep` continuously and serves, for every 1 MHz of spectrum, the average and
the peak power over the last WINDOW_SECONDS. The window matches the scrape interval, so a
burst shorter than a minute still reaches a scrape through the peak.

Receive only. The RF amplifier and the antenna port's DC power are both switched off
explicitly.

The numbers are dB relative to the receiver's full scale, NOT dBm: a HackRF is not
calibrated. Compare a frequency with itself over time. Changing a gain shifts everything.

The sweep measures FFT_BIN_HZ-wide slices, narrower than the 1 MHz it reports. A narrow
signal such as a voice channel would drown in a full 1 MHz of noise. `peak` is the
strongest single slice; `avg` is the mean power per slice, averaged as power and not as dB.

Standard library only. hackrf_sweep comes from images/hackrf/.
"""
import math
import os
import signal
import struct
import subprocess
import sys
import threading
import time
from array import array
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("LISTEN_PORT", "9199"))
FREQ_MIN = int(os.environ.get("FREQ_MIN_MHZ", "80"))
FREQ_MAX = int(os.environ.get("FREQ_MAX_MHZ", "1000"))
LNA_GAIN = os.environ.get("LNA_GAIN_DB", "16")      # 0-40, steps of 8
VGA_GAIN = os.environ.get("VGA_GAIN_DB", "20")      # 0-62, steps of 2
FFT_BIN_HZ = os.environ.get("FFT_BIN_HZ", "100000")
WINDOW = int(os.environ.get("WINDOW_SECONDS", "60"))
SLOT = 5            # the rolling window moves in steps of this many seconds
STALL = 15          # seconds without data before hackrf_sweep is killed and restarted
RETRY = 15          # seconds between attempts, e.g. while the HackRF is unplugged

NBINS = FREQ_MAX - FREQ_MIN
HEADER = struct.Struct("<IQQ")      # record length, low edge Hz, high edge Hz

_lock = threading.Lock()
_slots = {}                         # slot number -> (sum of power, count, peak dB)
_state = {"last_data": 0.0, "sweeps": 0, "starts": 0}
_proc = None                        # the running hackrf_sweep


def _record(low, high, values):
    """Add one 5 MHz record of dB values to the current slot."""
    width = (high - low) / len(values)
    now = time.time()
    slot = int(now // SLOT)
    with _lock:
        if slot not in _slots:
            _slots[slot] = ([0.0] * NBINS, [0] * NBINS, [-math.inf] * NBINS)
            for old in [s for s in _slots if s < slot - WINDOW // SLOT]:
                del _slots[old]
        total, count, peak = _slots[slot]
        for i, db in enumerate(values):
            b = int((low + (i + 0.5) * width) // 1e6) - FREQ_MIN
            # hackrf_sweep rounds the range up to a multiple of 20 MHz. -inf is a slice
            # with no signal at all, which real samples do not produce.
            if 0 <= b < NBINS and db > -math.inf:
                total[b] += 10 ** (db / 10)
                count[b] += 1
                if db > peak[b]:
                    peak[b] = db
        if low == FREQ_MIN * 1_000_000:
            _state["sweeps"] += 1
        _state["last_data"] = now


def _log_stderr(stream):
    """Pass on hackrf_sweep's messages, minus the status line it prints every second."""
    for line in stream:
        line = line.decode(errors="replace").strip()
        # On an error it prints its whole usage text, which says nothing useful here.
        if line.startswith("Usage"):
            break
        if line and "total sweeps completed" not in line:
            print("hackrf_sweep: " + line, flush=True)
    for _ in stream:
        pass


def _watchdog(proc, started):
    """Kill a hackrf_sweep that is still running but has stopped producing data."""
    while proc.poll() is None:
        if time.time() - max(_state["last_data"], started) > STALL:
            print(f"no data for {STALL}s, killing hackrf_sweep", flush=True)
            proc.kill()
            return
        time.sleep(1)


def sweep_once():
    global _proc
    started = time.time()
    proc = _proc = subprocess.Popen(
        ["hackrf_sweep", "-B", "-a", "0", "-p", "0", "-l", LNA_GAIN, "-g", VGA_GAIN,
         "-f", f"{FREQ_MIN}:{FREQ_MAX}", "-w", FFT_BIN_HZ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    _state["starts"] += 1
    threading.Thread(target=_log_stderr, args=(proc.stderr,), daemon=True).start()
    threading.Thread(target=_watchdog, args=(proc, started), daemon=True).start()
    try:
        while True:
            head = proc.stdout.read(HEADER.size)
            if len(head) < HEADER.size:
                break
            length, low, high = HEADER.unpack(head)
            size = length - 16      # the length covers both edges but not itself
            if size <= 0 or size % 4 or size > 65536:
                raise ValueError(f"bad record length {length}")
            body = proc.stdout.read(size)
            if len(body) < size:
                break
            _record(low, high, array("f", body))
    finally:
        proc.kill()
        print(f"hackrf_sweep exited with {proc.wait()}", flush=True)


def sweep_loop():
    while True:
        try:
            sweep_once()
        except Exception as exc:                              # noqa: BLE001
            # Keep the loop alive whatever happens, or the metrics would silently stop.
            print(f"sweep failed: {exc}", flush=True)
        time.sleep(RETRY)


def stop(*_):
    """Let hackrf_sweep close the HackRF properly. As PID 1, Python ignores SIGTERM unless
    it has a handler, so without this every restart would wait 30s and end in a kill."""
    if _proc and _proc.poll() is None:
        _proc.terminate()
        try:
            _proc.wait(5)
        except subprocess.TimeoutExpired:
            _proc.kill()
    os._exit(0)


def render():
    now = time.time()
    oldest = int(now // SLOT) - WINDOW // SLOT
    with _lock:
        live = [tuple(map(list, v)) for s, v in _slots.items() if s > oldest]
        state = dict(_state)
    out = [
        "# HELP hackrf_up 1 if the HackRF is delivering samples",
        "# TYPE hackrf_up gauge",
        f"hackrf_up {int(now - state['last_data'] < STALL)}",
        "# HELP hackrf_sweeps_total Passes over the whole frequency range",
        "# TYPE hackrf_sweeps_total counter",
        f"hackrf_sweeps_total {state['sweeps']}",
        "# HELP hackrf_sweep_starts_total Times hackrf_sweep was started",
        "# TYPE hackrf_sweep_starts_total counter",
        f"hackrf_sweep_starts_total {state['starts']}",
    ]
    avg, peak = [], []
    for b in range(NBINS):
        n = sum(v[1][b] for v in live)
        if not n:
            continue                # no data means a gap in the graph, not an old number
        label = f'{{mhz="{FREQ_MIN + b}"}}'
        avg.append(f"radio_power_avg_db{label} "
                   f"{10 * math.log10(sum(v[0][b] for v in live) / n):.2f}")
        peak.append(f"radio_power_peak_db{label} {max(v[2][b] for v in live):.2f}")
    out += ["# HELP radio_power_avg_db Mean power in this MHz over the window, "
            "in dB relative to full scale (uncalibrated)",
            "# TYPE radio_power_avg_db gauge", *avg,
            "# HELP radio_power_peak_db Strongest reading in this MHz over the window, "
            "in dB relative to full scale (uncalibrated)",
            "# TYPE radio_power_peak_db gauge", *peak]
    return "\n".join(out) + "\n"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):                                          # noqa: N802
        path = self.path.split("?")[0]
        # /healthz does not look at the HackRF: restarting the pod cannot plug it back in,
        # and the sweep loop already retries. hackrf_up reports that instead.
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
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        # The kubelet's probe hangs up without reading the body. That is not a fault.
        if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError)):
            super().handle_error(request, client_address)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    print(f"sweeping {FREQ_MIN}-{FREQ_MAX} MHz, metrics on :{PORT}", flush=True)
    threading.Thread(target=sweep_loop, name="sweep", daemon=True).start()
    Server(("", PORT), Handler).serve_forever()
