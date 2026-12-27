#!/usr/bin/env python3
"""Generate the Talos Kubernetes cluster dashboard JSON for Grafana 12.4."""
import json
import re

from _panels import *   # noqa: F403 - panel builders, palette, Layout, THR, fixed, ...

L = Layout()

# Two nodes, so an unscoped max() or avg() over node_* mixes them. The hero tiles and gauges
# take the WORST node, the Nodes row draws both, and every panel after it is pinned to the
# $node picker by scope_to_node() at the bottom of this file. `instance` is the node name.
CPU_PCT = '100 * (1 - avg by (instance) (rate(node_cpu_seconds_total{mode="idle"}[$__rate_interval])))'
MEM_PCT = "100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)"
TEMP_F = 'node_hwmon_temp_celsius{chip=~"platform_coretemp.*"} * 9 / 5 + 32'
def disk_pct(mount):
    return (f'100 - 100 * node_filesystem_avail_bytes{{mountpoint="{mount}"}} '
            f'/ node_filesystem_size_bytes{{mountpoint="{mount}"}}')

# ─────────────────────────── HERO ───────────────────────────
pct_thr = THR(("#34D399", None), ("#FBBF24", 70), ("#FB923C", 85), ("#F87171", 93))

L.add([
    (stat("CLUSTER", [('sum(kube_node_status_condition{condition="Ready",status="true"}) / count(kube_node_info)', "")],
          graph="none", colormode="background", textsize=30, textmode="value",
          mappings=[{"type": "value", "options": {
                        "0": {"text": "DOWN", "color": RED, "index": 0},
                        "1": {"text": "HEALTHY", "color": GREEN, "index": 1}}},
                    {"type": "range", "options": {"from": 0.001, "to": 0.999,
                     "result": {"text": "DEGRADED", "color": AMBER, "index": 2}}}],
          desc="Share of nodes that are Ready. DEGRADED means at least one is not."), 3, 4),
    (stat("Kubernetes", [('max by (kubelet_version) (kube_node_info)', "{{kubelet_version}}")],
          graph="none", textmode="name", textsize=30, color=fixed(BLUE),
          desc="kubelet version reported by the nodes. Two versions means an upgrade is half done."), 3, 4),
    (stat("Uptime", [("min(node_time_seconds - node_boot_time_seconds)", "")],
          unit="s", graph="none", textsize=30, color=fixed(CYAN),
          desc="Time since the most recent boot of any node"), 3, 4),
    (stat("Running Pods", [('sum(kube_pod_status_phase{phase="Running"})', "")],
          graph="area", textsize=36, color=fixed(VIOLET)), 3, 4),
    (stat("Containers", [("sum(kube_pod_container_status_running)", "")],
          graph="area", textsize=36, color=fixed(TEAL)), 3, 4),
    (stat("CPU", [(f"max({CPU_PCT})", "")],
          unit="percent", decimals=1, graph="area", textsize=36,
          color={"mode": "thresholds"}, thresholds=pct_thr, desc="The busiest node"), 3, 4),
    (stat("Memory", [(f"max({MEM_PCT})", "")],
          unit="percent", decimals=1, graph="area", textsize=36,
          color={"mode": "thresholds"}, thresholds=pct_thr, desc="The fullest node"), 3, 4),
    (stat("Restarts 24h", [("sum(changes_prometheus(kube_pod_container_status_restarts_total[24h])) or vector(0)", "")],
          decimals=0, graph="area", textsize=36, color={"mode": "thresholds"},
          thresholds=THR((GREEN, None), (AMBER, 5), (RED, 25)),
          desc="Container restarts in the last 24h, counted with changes_prometheus().\n\n"
               "NOT increase(): increase() extrapolates a counter to the window edges, and "
               "with pods being created and deleted inside a 24h window that inflates the "
               "result past what is physically possible — it read 99 here against an "
               "all-time total of 80.\n\n"
               "NOT plain changes(): VictoriaMetrics' changes() counts a series' first "
               "sample as a change, so every new CronJob pod added +1 (it read 385 with "
               "zero real restarts). changes_prometheus() uses Prometheus semantics and "
               "counts only real counter increments. Cumulative per-pod restarts are in "
               "'Top Container Restarts' below."), 3, 4),
])

L.add([
    (gauge("CPU Utilisation",
           [(f"max({CPU_PCT})", "")],
           thresholds=pct_thr, desc="The worst node. The Nodes row below shows each one."), 4, 5),
    (gauge("Memory Utilisation",
           [(f"max({MEM_PCT})", "")],
           thresholds=pct_thr, desc="The worst node. The Nodes row below shows each one."), 4, 5),
    (gauge("Root /var",
           [(f"max({disk_pct('/var')})", "")],
           thresholds=pct_thr, desc="The worst node. The Nodes row below shows each one."), 4, 5),
    (gauge("PV Store /var/mnt/local",
           [(f"max({disk_pct('/var/mnt/local')})", "")],
           thresholds=pct_thr, desc="The worst node. The Nodes row below shows each one."), 4, 5),
    (gauge("CPU Package Temp",
           [(f"max({TEMP_F})", "")],
           desc="The worst node. The Nodes row below shows each one.", unit="fahrenheit", minv=32, maxv=212, decimals=0,
           thresholds=THR((CYAN, None), (GREEN, 113), (AMBER, 158), (RED, 185))), 4, 5),
    (gauge("NVMe Temp",
           [('max(node_hwmon_temp_celsius{chip=~"nvme.*"}) * 9 / 5 + 32', "")],
           desc="The worst node. The Nodes row below shows each one.", unit="fahrenheit", minv=32, maxv=212, decimals=0,
           thresholds=THR((CYAN, None), (GREEN, 104), (AMBER, 140), (RED, 167))), 4, 5),
])

# ─────────────────────── NODES ───────────────────────
L.row("🖧  Nodes")
NODE_COLORS = [ovr_name("talos-m920q", {"color": fixed(VIOLET)}),
               ovr_name("talos-worker1", {"color": fixed(CYAN)})]
def by_node(expr):
    return [(f"max by (instance) ({expr})", "{{instance}}")]
L.add([
    (ts("CPU", by_node(CPU_PCT), unit="percent", minv=0, decimals=1, overrides=NODE_COLORS), 6, 7),
    (ts("Memory", by_node(MEM_PCT), unit="percent", minv=0, decimals=1, overrides=NODE_COLORS), 6, 7),
    (ts("PV Store Used", by_node(disk_pct("/var/mnt/local")), unit="percent", minv=0, decimals=1,
        overrides=NODE_COLORS,
        desc="/var/mnt/local on each node. A local-path volume stays on the node it was made on."), 6, 7),
    (ts("CPU Temperature", by_node(TEMP_F), unit="fahrenheit", decimals=0,
        overrides=NODE_COLORS), 6, 7),
])

# Every node_* query from here on is limited to $node by scope_to_node().
FIRST_SCOPED = len(L.panels)

# ─────────────────────── PULSE ───────────────────────
L.row("⚡ Pulse — $node")
L.add([
    (ts("CPU by Mode", [
        ('avg by (mode) (rate(node_cpu_seconds_total{mode!="idle"}[$__rate_interval]))', "{{mode}}")],
        unit="percentunit", stack=True, fill=42, gradient="opacity",
        legend="table", placement="right", calcs=["mean", "max"],
        desc="Fraction of total CPU time per mode, averaged across all 6 cores."), 12, 8),
    (ts("Memory Breakdown", [
        ("max(node_memory_MemTotal_bytes) - max(node_memory_MemAvailable_bytes)", "used"),
        ("max(node_memory_Cached_bytes)", "cached"),
        ("max(node_memory_Buffers_bytes)", "buffers"),
        ("max(node_memory_MemFree_bytes)", "free")],
        unit="bytes", stack=True, fill=40, legend="table", placement="right",
        calcs=["mean", "max"],
        overrides=[ovr_name("used", {"color": fixed(VIOLET)}),
                   ovr_name("cached", {"color": fixed(CYAN)}),
                   ovr_name("buffers", {"color": fixed(BLUE)}),
                   ovr_name("free", {"color": fixed(GREEN)})]), 12, 8),
])
L.add([
    (ts("Load Average", [
        ("max(node_load1)", "1m"), ("max(node_load5)", "5m"), ("max(node_load15)", "15m"),
        ("count(count by (cpu) (node_cpu_seconds_total))", "cores")],
        fill=10, overrides=[
            ovr_name("cores", {"color": fixed(RED), "custom.lineStyle": {"fill": "dash", "dash": [10, 10]},
                               "custom.fillOpacity": 0}),
            ovr_name("1m", {"color": fixed(VIOLET)}),
            ovr_name("5m", {"color": fixed(BLUE)}),
            ovr_name("15m", {"color": fixed(CYAN)})],
        desc="Load above the dashed core count means tasks are queueing for CPU."), 8, 7),
    (ts("Pods by Phase (cluster)", [
        ("sum by (phase) (kube_pod_status_phase)", "{{phase}}")],
        stack=True, fill=45, decimals=0,
        overrides=[ovr_name("Running", {"color": fixed(GREEN)}),
                   ovr_name("Pending", {"color": fixed(AMBER)}),
                   ovr_name("Failed", {"color": fixed(RED)}),
                   ovr_name("Succeeded", {"color": fixed(BLUE)}),
                   ovr_name("Unknown", {"color": fixed(PINK)})]), 8, 7),
    (ts("Node Network Throughput", [
        ('sum(rate(node_network_receive_bytes_total{device!~"lo|veth.*|cali.*|cbr.*|flannel.*|tailscale.*"}[$__rate_interval])) * 8', "rx"),
        ('-sum(rate(node_network_transmit_bytes_total{device!~"lo|veth.*|cali.*|cbr.*|flannel.*|tailscale.*"}[$__rate_interval])) * 8', "tx")],
        unit="bps", fill=30,
        overrides=[ovr_name("rx", {"color": fixed(CYAN)}),
                   ovr_name("tx", {"color": fixed(PINK)})],
        desc="Physical NIC only. Transmit is drawn negative."), 8, 7),
])

# ─────────────────────── NODE & HARDWARE ───────────────────────
L.row("🖥  Hardware — $node")
L.add([
    (bargauge("CPU per Core", [
        ('100 * (1 - max by (cpu) (rate(node_cpu_seconds_total{mode="idle"}[$__rate_interval])))', "core {{cpu}}")],
        unit="percent", maxv=100, display="lcd", decimals=1,
        color={"mode": "continuous-GrYlRd"}), 8, 8),
    (ts("Per-Core Utilisation", [
        ('100 * (1 - max by (cpu) (rate(node_cpu_seconds_total{mode="idle"}[$__rate_interval])))', "core {{cpu}}")],
        unit="percent", maxv=100, fill=8, width=1,
        legend="table", placement="right", calcs=["mean", "max"]), 16, 8),
])
L.add([
    (ts("Temperatures", [
        ('max by (sensor) (node_hwmon_temp_celsius{chip=~"platform_coretemp.*"}) * 9 / 5 + 32', "cpu {{sensor}}"),
        ('max by (sensor) (node_hwmon_temp_celsius{chip=~"nvme.*"}) * 9 / 5 + 32', "nvme {{sensor}}")],
        unit="fahrenheit", decimals=0, fill=6, width=2, legend="table", placement="right",
        calcs=["mean", "max"],
        overrides=[ovr_regex("/^cpu /", {"color": fixed(ORANGE)}),
                   ovr_regex("/^nvme /", {"color": fixed(CYAN)})]), 12, 7),
    (ts("Pressure Stall (PSI)", [
        ("max(rate(node_pressure_cpu_waiting_seconds_total[$__rate_interval]))", "cpu"),
        ("max(rate(node_pressure_memory_waiting_seconds_total[$__rate_interval]))", "memory"),
        ("max(rate(node_pressure_io_waiting_seconds_total[$__rate_interval]))", "io")],
        unit="percentunit", fill=25,
        overrides=[ovr_name("cpu", {"color": fixed(VIOLET)}),
                   ovr_name("memory", {"color": fixed(PINK)}),
                   ovr_name("io", {"color": fixed(AMBER)})],
        desc="Share of time tasks stalled waiting on a resource. Sustained >0.1 means real contention."), 12, 7),
])
L.add([
    (ts("Disk Throughput", [
        ('sum(rate(node_disk_read_bytes_total{device!~"loop.*"}[$__rate_interval]))', "read"),
        ('-sum(rate(node_disk_written_bytes_total{device!~"loop.*"}[$__rate_interval]))', "write")],
        unit="Bps", fill=30,
        overrides=[ovr_name("read", {"color": fixed(GREEN)}),
                   ovr_name("write", {"color": fixed(ORANGE)})]), 8, 7),
    (ts("Disk IOPS", [
        ('sum(rate(node_disk_reads_completed_total{device!~"loop.*"}[$__rate_interval]))', "read"),
        ('-sum(rate(node_disk_writes_completed_total{device!~"loop.*"}[$__rate_interval]))', "write")],
        unit="iops", fill=30,
        overrides=[ovr_name("read", {"color": fixed(TEAL)}),
                   ovr_name("write", {"color": fixed(PINK)})]), 8, 7),
    (ts("Disk Busy & Queue", [
        ('max by (device) (rate(node_disk_io_time_seconds_total{device!~"loop.*"}[$__rate_interval]))', "util {{device}}"),
        ('max by (device) (node_disk_io_now{device!~"loop.*"})', "queue {{device}}")],
        unit="percentunit", fill=15,
        overrides=[ovr_regex("/^queue/", {"custom.axisPlacement": "right", "unit": "short",
                                          "color": fixed(AMBER)})]), 8, 7),
])
L.add([
    (bargauge("Filesystem Usage", [
        ('100 - 100 * max by (mountpoint) (node_filesystem_avail_bytes{fstype!~"tmpfs|rootfs|ramfs"}) / max by (mountpoint) (node_filesystem_size_bytes{fstype!~"tmpfs|rootfs|ramfs"})',
         "{{mountpoint}}")],
        unit="percent", maxv=100, display="gradient", decimals=1,
        color={"mode": "continuous-GrYlRd"}), 8, 7),
    (ts("Sockets & File Descriptors", [
        ("max(node_sockstat_TCP_inuse)", "tcp inuse"),
        ("max(node_sockstat_TCP_tw)", "tcp time-wait"),
        ("max(node_filefd_allocated)", "file descriptors"),
        ("max(node_nf_conntrack_entries)", "conntrack")],
        fill=12,
        overrides=[ovr_name("tcp inuse", {"color": fixed(BLUE)}),
                   ovr_name("tcp time-wait", {"color": fixed(AMBER)}),
                   ovr_name("file descriptors", {"color": fixed(VIOLET)}),
                   ovr_name("conntrack", {"color": fixed(TEAL)})]), 8, 7),
    (ts("Kernel Activity", [
        ("max(rate(node_context_switches_total[$__rate_interval]))", "context switches"),
        ("max(rate(node_intr_total[$__rate_interval]))", "interrupts"),
        ("max(rate(node_vmstat_pgmajfault[$__rate_interval]))", "major page faults")],
        unit="ops", fill=12,
        overrides=[ovr_name("context switches", {"color": fixed(CYAN)}),
                   ovr_name("interrupts", {"color": fixed(LIME)}),
                   ovr_name("major page faults", {"color": fixed(RED)})]), 8, 7),
])

# ─────────────────────── POWER & UPS ───────────────────────
# Fed by apps/nut/exporter.yaml. The cutoffs come from the UPS metrics themselves, so a change
# in apps/nut/ups.conf moves the lines here without touching this file.
UPS = "network_ups_tools_"
L.row("🔋 Power & UPS")
L.add([
    (stat("UPS", [(f'max({UPS}ups_status{{flag="OB"}}) + 2 * max({UPS}ups_status{{flag="LB"}})', "")],
          graph="none", colormode="background", textsize=26, textmode="value", novalue="NO DATA",
          mappings=[{"type": "value", "options": {
              "0": {"text": "ON MAINS", "color": GREEN, "index": 0},
              "1": {"text": "ON BATTERY", "color": AMBER, "index": 1},
              "2": {"text": "RECHARGING", "color": BLUE, "index": 2},
              "3": {"text": "LOW BATTERY", "color": RED, "index": 3}}}],
          desc="LOW BATTERY means on battery and past a cutoff, so the nodes are shutting down. "
               "RECHARGING means mains is back but the battery is still below a cutoff."), 4, 4),
    (stat("Battery", [(f"max({UPS}battery_charge)", "")], unit="percent", decimals=0,
          textsize=36, color={"mode": "thresholds"},
          thresholds=THR((RED, None), (AMBER, 31), (GREEN, 80)),
          desc="The nodes shut down at 30%, or at 15 minutes of runtime if that comes first."), 4, 4),
    (stat("Runtime Left", [(f"max({UPS}battery_runtime)", "")], unit="s", decimals=0,
          textsize=36, color={"mode": "thresholds"},
          thresholds=THR((RED, None), (AMBER, 901), (GREEN, 1800)),
          desc="The UPS's own estimate at the current load, down to an empty battery. The nodes "
               "shut down before that."), 4, 4),
    (stat("Power Draw", [(f"max({UPS}ups_realpower)", "")], unit="watt", decimals=0,
          textsize=36, color=fixed(VIOLET),
          desc="Everything plugged into the UPS, not just the nodes."), 4, 4),
    (stat("Energy per Day", [(f"max(avg_over_time({UPS}ups_realpower[24h])) * 24 / 1000", "")],
          unit="kwatth", decimals=2, graph="none", textsize=36, color=fixed(CYAN),
          desc="Average draw over the last 24 hours, scaled to a full day."), 4, 4),
    (stat("On Battery, 30 Days",
          [(f'60 * count_over_time((max({UPS}ups_status{{flag="OB"}}) == 1)[30d:1m]) or vector(0)', "")],
          unit="s", decimals=0, graph="none", textsize=36, color=fixed(ORANGE),
          desc="Counted from one sample a minute, so a flicker shorter than that can be missed, "
               "and so can any time talos-m920q was off."), 4, 4),
])
L.add([
    (ts("Battery Charge & Runtime", [
        (f"max({UPS}battery_charge)", "charge"),
        (f"max({UPS}battery_charge_low)", "charge cutoff"),
        (f"max({UPS}battery_runtime)", "runtime"),
        (f"max({UPS}battery_runtime_low)", "runtime cutoff")],
        unit="percent", minv=0, fill=12,
        overrides=[
            ovr_name("charge", {"color": fixed(GREEN)}),
            ovr_name("charge cutoff", {"color": fixed(GREEN), "custom.fillOpacity": 0, "custom.lineWidth": 1,
                                       "custom.lineStyle": {"fill": "dash", "dash": [10, 10]}}),
            ovr_name("runtime", {"color": fixed(CYAN), "unit": "s", "custom.axisPlacement": "right"}),
            ovr_name("runtime cutoff", {"color": fixed(CYAN), "unit": "s", "custom.axisPlacement": "right",
                                        "custom.fillOpacity": 0, "custom.lineWidth": 1,
                                        "custom.lineStyle": {"fill": "dash", "dash": [10, 10]}})],
        desc="The nodes power off when either solid line drops to its dashed cutoff."), 8, 7),
    (ts("Power Draw", [
        (f"max({UPS}ups_realpower)", "watts"),
        (f"max({UPS}ups_load)", "load")],
        unit="watt", minv=0, fill=20,
        overrides=[ovr_name("watts", {"color": fixed(VIOLET)}),
                   ovr_name("load", {"color": fixed(PINK), "unit": "percent",
                                     "custom.axisPlacement": "right", "custom.fillOpacity": 0})],
        desc="Load is the share of the UPS's capacity in use."), 8, 7),
    (ts("Mains Voltage", [
        (f"max({UPS}input_voltage)", "mains"),
        (f"max({UPS}input_transfer_high)", "high limit"),
        (f"max({UPS}input_transfer_low)", "low limit")],
        unit="volt", fill=0,
        overrides=[ovr_name("mains", {"color": fixed(AMBER)}),
                   ovr_regex(".* limit", {"color": fixed(RED), "custom.lineWidth": 1,
                                          "custom.lineStyle": {"fill": "dash", "dash": [10, 10]}})],
        desc="Outside the dashed limits the UPS switches to battery."), 8, 7),
])

# ─────────────────────── WORKLOADS ───────────────────────
L.row("📦 Workloads & Pods")

wl_overrides = [
    ovr_name("Unavailable", {"custom.cellOptions": {"type": "color-background", "mode": "basic"},
                             "thresholds": {"mode": "absolute",
                                            "steps": THR(("#18231d", None), (RED, 1))}}),
    ovr_name("Ready", {"custom.cellOptions": {"type": "color-text"}, "color": fixed(GREEN)}),
    ovr_name("Desired", {"custom.cellOptions": {"type": "color-text"}, "color": fixed(BLUE)}),
]
wl_tx = [
    {"id": "joinByLabels", "options": {"join": ["namespace", "deployment"], "value": "__name__"}},
]

L.add([
    (table("Deployments", [
        ("kube_deployment_spec_replicas", "", {"instant": True, "fmt": "table"}),
        ("kube_deployment_status_replicas_available", "", {"instant": True, "fmt": "table"}),
        ("kube_deployment_status_replicas_unavailable", "", {"instant": True, "fmt": "table"})],
        transformations=merge_tx(
            {"namespace": "Namespace", "deployment": "Deployment",
             "Value #A": "Desired", "Value #B": "Ready", "Value #C": "Unavailable"},
            index={"namespace": 0, "deployment": 1, "Value #A": 2, "Value #B": 3,
                   "Value #C": 4}),
        overrides=wl_overrides, sortby="Unavailable",
        desc="Desired vs available replicas for every Deployment."), 12, 9),
    (table("StatefulSets", [
        ("kube_statefulset_replicas", "", {"instant": True, "fmt": "table"}),
        ("kube_statefulset_status_replicas_ready", "", {"instant": True, "fmt": "table"})],
        transformations=merge_tx(
            {"namespace": "Namespace", "statefulset": "StatefulSet",
             "Value #A": "Desired", "Value #B": "Ready"},
            index={"namespace": 0, "statefulset": 1, "Value #A": 2, "Value #B": 3}),
        overrides=[ovr_name("Namespace", {"custom.width": 115}),
                   ovr_name("StatefulSet", {"custom.width": 175}),
                   ovr_name("Desired", {"custom.width": 78,
                                        "custom.cellOptions": {"type": "color-text"},
                                        "color": fixed(BLUE)}),
                   ovr_name("Ready", {"custom.width": 70,
                                      "custom.cellOptions": {"type": "color-text"},
                                      "color": fixed(GREEN)})]), 6, 9),
    (table("DaemonSets", [
        ("kube_daemonset_status_desired_number_scheduled", "", {"instant": True, "fmt": "table"}),
        ("kube_daemonset_status_number_ready", "", {"instant": True, "fmt": "table"})],
        transformations=merge_tx(
            {"namespace": "Namespace", "daemonset": "DaemonSet",
             "Value #A": "Desired", "Value #B": "Ready"},
            index={"namespace": 0, "daemonset": 1, "Value #A": 2, "Value #B": 3}),
        overrides=[ovr_name("Namespace", {"custom.width": 115}),
                   ovr_name("DaemonSet", {"custom.width": 175}),
                   ovr_name("Desired", {"custom.width": 78,
                                        "custom.cellOptions": {"type": "color-text"},
                                        "color": fixed(BLUE)}),
                   ovr_name("Ready", {"custom.width": 70,
                                      "custom.cellOptions": {"type": "color-text"},
                                      "color": fixed(GREEN)})]), 6, 9),
])

L.add([
    (bargauge("Top Container Restarts", [
        ("topk(12, sum by (namespace, pod) (kube_pod_container_status_restarts_total))",
         "{{namespace}}/{{pod}}")],
        decimals=0, display="gradient",
        color={"mode": "continuous-GrYlRd"},
        desc="Cumulative restarts since each pod was created."), 8, 8),
    (table("Containers Not Running", [
        ("kube_pod_container_status_waiting_reason > 0", "", {"instant": True, "fmt": "table"})],
        transformations=[
            {"id": "organize", "options": {
                "excludeByName": {"Time": True, "job": True, "instance": True, "cluster": True,
                                  "k8s_cluster_name": True, "source": True, "__name__": True,
                                  "uid": True, "Value": True},
                "renameByName": {"namespace": "Namespace", "pod": "Pod",
                                 "container": "Container", "reason": "Reason"}}}],
        overrides=[ovr_name("Reason", {"custom.cellOptions": {"type": "color-background",
                                                              "mode": "gradient"},
                                       "color": fixed(RED)})],
        novalue="✓  every container running",
        desc="Any container stuck in a waiting state — CrashLoopBackOff, ImagePullBackOff, etc. "
             "Empty is healthy."), 8, 8),
    (ts("OOM Kills", [
        ("sum by (namespace, pod) (increase(container_oom_events_total[$__rate_interval])) > 0",
         "{{namespace}}/{{pod}}")],
        decimals=0, fill=50, stack=True, smooth=False,
        color={"mode": "fixed", "fixedColor": RED},
        novalue="✓  no OOM kills",
        desc="Containers killed by the kernel for exceeding their memory limit. "
             "Filtered to non-zero, so an empty panel means none occurred."), 8, 8),
])

L.add([
    (ts("Pod Churn", [
        ("sum(rate(kubelet_started_pods_total[$__rate_interval])) * 3600", "pods started/h"),
        ("sum(rate(kubelet_started_containers_total[$__rate_interval])) * 3600", "containers started/h"),
        ("sum by (namespace) (changes_prometheus(kube_pod_container_status_restarts_total[$__rate_interval]))",
         "restarts {{namespace}}")],
        fill=20, decimals=1,
        overrides=[ovr_name("pods started/h", {"color": fixed(BLUE)}),
                   ovr_name("containers started/h", {"color": fixed(TEAL)})],
        desc="Steady-state churn. kube_pod_created is a creation timestamp, not a counter, "
             "so the kubelet's own start counters are used instead."), 12, 7),
    (ts("Pod Start Latency (p50 / p99)", [
        ("histogram_quantile(0.50, sum by (le) (rate(kubelet_pod_start_duration_seconds_bucket[$__rate_interval])))", "p50"),
        ("histogram_quantile(0.99, sum by (le) (rate(kubelet_pod_start_duration_seconds_bucket[$__rate_interval])))", "p99")],
        unit="s", fill=15,
        overrides=[ovr_name("p50", {"color": fixed(GREEN)}),
                   ovr_name("p99", {"color": fixed(ORANGE)})],
        desc="How long the kubelet takes to get a pod running."), 12, 7),
])

# ─────────────────────── NAMESPACE RESOURCES ───────────────────────
L.row("🧭 Namespace Resources")
L.add([
    (ts("CPU by Namespace", [
        ('sum by (namespace) (rate(container_cpu_usage_seconds_total{container!="", ' + NS + '}[$__rate_interval]))',
         "{{namespace}}")],
        unit="short", stack=True, fill=45, legend="table", placement="right",
        calcs=["mean", "max"], decimals=3, axisLabel="cores"), 12, 8),
    (ts("Memory by Namespace", [
        ('sum by (namespace) (container_memory_working_set_bytes{container!="", ' + NS + '})',
         "{{namespace}}")],
        unit="bytes", stack=True, fill=45, legend="table", placement="right",
        calcs=["mean", "max"]), 12, 8),
])
L.add([
    (bargauge("Top Pods — CPU", [
        ('topk(10, sum by (namespace, pod) (rate(container_cpu_usage_seconds_total{container!="", ' + NS + '}[$__rate_interval])))',
         "{{namespace}}/{{pod}}")],
        unit="short", decimals=3, display="gradient",
        color={"mode": "continuous-BlPu"}), 8, 8),
    (bargauge("Top Pods — Memory", [
        ('topk(10, sum by (namespace, pod) (container_memory_working_set_bytes{container!="", ' + NS + '}))',
         "{{namespace}}/{{pod}}")],
        unit="bytes", decimals=1, display="gradient",
        color={"mode": "continuous-GrYlRd"}), 8, 8),
    (piechart("Memory Share by Namespace", [
        ('sum by (namespace) (container_memory_working_set_bytes{container!="", ' + NS + '})',
         "{{namespace}}")],
        unit="bytes"), 8, 8),
])
L.add([
    (ts("CPU — Usage vs Requests vs Limits vs Allocatable", [
        ('sum(rate(container_cpu_usage_seconds_total{container!=""}[$__rate_interval]))', "usage"),
        ('sum(kube_pod_container_resource_requests{resource="cpu"})', "requests"),
        ('sum(kube_pod_container_resource_limits{resource="cpu"})', "limits"),
        ('sum(kube_node_status_allocatable{resource="cpu"})', "allocatable")],
        unit="short", decimals=2, fill=18, axisLabel="cores",
        overrides=[
            ovr_name("usage", {"color": fixed(VIOLET), "custom.fillOpacity": 30}),
            ovr_name("requests", {"color": fixed(CYAN), "custom.fillOpacity": 0}),
            ovr_name("limits", {"color": fixed(AMBER), "custom.fillOpacity": 0}),
            ovr_name("allocatable", {"color": fixed(RED), "custom.fillOpacity": 0,
                                     "custom.lineStyle": {"fill": "dash", "dash": [10, 10]}})],
        desc="Requests drive scheduling; usage above requests risks eviction under pressure."), 12, 7),
    (ts("Memory — Usage vs Requests vs Limits vs Allocatable", [
        ('sum(container_memory_working_set_bytes{container!=""})', "usage"),
        ('sum(kube_pod_container_resource_requests{resource="memory"})', "requests"),
        ('sum(kube_pod_container_resource_limits{resource="memory"})', "limits"),
        ('sum(kube_node_status_allocatable{resource="memory"})', "allocatable")],
        unit="bytes", fill=18,
        overrides=[
            ovr_name("usage", {"color": fixed(VIOLET), "custom.fillOpacity": 30}),
            ovr_name("requests", {"color": fixed(CYAN), "custom.fillOpacity": 0}),
            ovr_name("limits", {"color": fixed(AMBER), "custom.fillOpacity": 0}),
            ovr_name("allocatable", {"color": fixed(RED), "custom.fillOpacity": 0,
                                     "custom.lineStyle": {"fill": "dash", "dash": [10, 10]}})]), 12, 7),
])
L.add([
    (ts("CPU Throttling by Pod", [
        ('topk(10, sum by (namespace, pod) (rate(container_cpu_cfs_throttled_periods_total{' + NS + '}[$__rate_interval])) '
         '/ clamp_min(sum by (namespace, pod) (rate(container_cpu_cfs_periods_total{' + NS + '}[$__rate_interval])), 1))',
         "{{namespace}}/{{pod}}")],
        unit="percentunit", fill=20, maxv=1,
        desc="Share of CFS periods in which the container was throttled against its CPU limit. "
             "Sustained throttling means the limit is too low."), 24, 7),
])

# ─────────────────────── CONTROL PLANE ───────────────────────
L.row("🎛  Control Plane")
L.add([
    (ts("API Server — Request Rate by Verb", [
        ("sum by (verb) (rate(apiserver_request_total[$__rate_interval]))", "{{verb}}")],
        unit="reqps", stack=True, fill=40, legend="table", placement="right",
        calcs=["mean", "max"]), 12, 8),
    (ts("API Server — Latency", [
        ('histogram_quantile(0.99, sum by (le) (rate(apiserver_request_duration_seconds_bucket{verb!~"WATCH|CONNECT"}[$__rate_interval])))', "p99"),
        ('histogram_quantile(0.90, sum by (le) (rate(apiserver_request_duration_seconds_bucket{verb!~"WATCH|CONNECT"}[$__rate_interval])))', "p90"),
        ('histogram_quantile(0.50, sum by (le) (rate(apiserver_request_duration_seconds_bucket{verb!~"WATCH|CONNECT"}[$__rate_interval])))', "p50")],
        unit="s", fill=12,
        overrides=[ovr_name("p99", {"color": fixed(RED)}),
                   ovr_name("p90", {"color": fixed(AMBER)}),
                   ovr_name("p50", {"color": fixed(GREEN)})],
        max_points=300,   # ~6000 bucket series; full resolution over 48h hits VM's 422
        desc="WATCH and CONNECT excluded — they are long-lived by design."), 12, 8),
])
L.add([
    (ts("API Server — Errors", [
        ('sum by (code) (rate(apiserver_request_total{code=~"5.."}[$__rate_interval]))', "5xx {{code}}"),
        ('sum by (code) (rate(apiserver_request_total{code=~"4.."}[$__rate_interval]))', "4xx {{code}}")],
        unit="reqps", stack=True, fill=40,
        overrides=[ovr_regex("/^5xx/", {"color": fixed(RED)}),
                   ovr_regex("/^4xx/", {"color": fixed(AMBER)})]), 8, 7),
    (ts("API Server — Inflight Requests", [
        ("max by (request_kind) (apiserver_current_inflight_requests)", "{{request_kind}}")],
        fill=25, decimals=0,
        overrides=[ovr_name("mutating", {"color": fixed(PINK)}),
                   ovr_name("readOnly", {"color": fixed(BLUE)})]), 8, 7),
    (ts("etcd — Client Latency (p99)", [
        ("histogram_quantile(0.99, sum by (le, operation) (rate(etcd_request_duration_seconds_bucket[$__rate_interval])))",
         "{{operation}}")],
        unit="s", fill=10, max_points=300,   # ~9000 bucket series, same 422 risk
        desc="Measured by the API server's etcd client. The etcd server's own metrics "
             "endpoint (:2381) needs a node reboot to come up."), 8, 7),
])
L.add([
    (ts("Workqueue Depth", [
        ("sum by (name) (workqueue_depth) > 0", "{{name}}")],
        fill=20, decimals=0,
        desc="Controller work waiting to be processed. Persistent depth means a controller is behind."), 12, 7),
    (ts("Workqueue Latency (p99)", [
        ("topk(8, histogram_quantile(0.99, sum by (le, name) (rate(workqueue_queue_duration_seconds_bucket[$__rate_interval]))))",
         "{{name}}")],
        unit="s", fill=8,
        desc="Top 8 queues only — the control plane has ~40 and the rest sit at zero."), 12, 7),
])
L.add([
    (ts("Scheduler", [
        ("sum(scheduler_pending_pods)", "pending pods"),
        ("sum(rate(scheduler_schedule_attempts_total[$__rate_interval]))", "attempts/s"),
        ("sum(scheduler_cache_size)", "cache size")],
        fill=15,
        overrides=[ovr_name("pending pods", {"color": fixed(AMBER)}),
                   ovr_name("attempts/s", {"color": fixed(GREEN)}),
                   ovr_name("cache size", {"color": fixed(BLUE),
                                           "custom.axisPlacement": "right"})]), 8, 7),
    (ts("Kubelet — Runtime Operations", [
        ("sum by (operation_type) (rate(kubelet_runtime_operations_total[$__rate_interval]))",
         "{{operation_type}}")],
        unit="ops", stack=True, fill=35, legend="list"), 8, 7),
    (ts("Kubelet — PLEG Relist (p99)", [
        ("histogram_quantile(0.99, sum by (le) (rate(kubelet_pleg_relist_duration_seconds_bucket[$__rate_interval])))",
         "p99")],
        unit="s", fill=20, color=fixed(TEAL),
        desc="Pod Lifecycle Event Generator. Rising relist time is an early sign of "
             "container runtime trouble."), 8, 7),
])

# ─────────────────────── NETWORK & DNS ───────────────────────
L.row("🌐 Network — $node, and Cluster DNS")
L.add([
    (ts("Pod Network by Namespace (cluster)", [
        ("sum by (namespace) (rate(container_network_receive_bytes_total{" + NS + "}[$__rate_interval])) * 8",
         "rx {{namespace}}"),
        ("-sum by (namespace) (rate(container_network_transmit_bytes_total{" + NS + "}[$__rate_interval])) * 8",
         "tx {{namespace}}")],
        unit="bps", fill=30, legend="table", placement="right", calcs=["mean", "max"]), 12, 8),
    (ts("NIC by Device — $node", [
        ('max by (device) (rate(node_network_receive_bytes_total{device!~"lo|veth.*|cali.*|bond.*|dummy.*|ip6tnl.*|sit.*|teql.*|gre.*|tunl.*|erspan.*"}[$__rate_interval])) * 8', "rx {{device}}"),
        ('-max by (device) (rate(node_network_transmit_bytes_total{device!~"lo|veth.*|cali.*|bond.*|dummy.*|ip6tnl.*|sit.*|teql.*|gre.*|tunl.*|erspan.*"}[$__rate_interval])) * 8', "tx {{device}}")],
        unit="bps", fill=25, legend="table", placement="right", calcs=["mean", "max"]), 12, 8),
])
L.add([
    (ts("CoreDNS — Query Rate", [
        ("sum by (type) (rate(coredns_dns_requests_total[$__rate_interval]))", "{{type}}")],
        unit="reqps", stack=True, fill=40), 8, 7),
    (ts("CoreDNS — Response Codes", [
        ("sum by (rcode) (rate(coredns_dns_responses_total[$__rate_interval]))", "{{rcode}}")],
        unit="reqps", stack=True, fill=40,
        overrides=[ovr_name("NOERROR", {"color": fixed(GREEN)}),
                   ovr_name("NXDOMAIN", {"color": fixed(AMBER)}),
                   ovr_name("SERVFAIL", {"color": fixed(RED)})]), 8, 7),
    (ts("CoreDNS — Latency", [
        ("histogram_quantile(0.99, sum by (le) (rate(coredns_dns_request_duration_seconds_bucket[$__rate_interval])))", "p99"),
        ("histogram_quantile(0.50, sum by (le) (rate(coredns_dns_request_duration_seconds_bucket[$__rate_interval])))", "p50")],
        unit="s", fill=12,
        overrides=[ovr_name("p99", {"color": fixed(ORANGE)}),
                   ovr_name("p50", {"color": fixed(GREEN)})]), 8, 7),
])
L.add([
    (gauge("CoreDNS Cache Hit Ratio", [
        ("100 * sum(rate(coredns_cache_hits_total[$__rate_interval])) / "
         "clamp_min(sum(rate(coredns_cache_requests_total[$__rate_interval])), 0.001)", "")],
        thresholds=THR((CYAN, None), (BLUE, 25), (TEAL, 60)),
        desc="Informational, not a health signal. Cluster-local names are answered "
             "authoritatively by CoreDNS's kubernetes plugin and count as cache MISSES, "
             "so only forwarded/external queries can ever hit cache. A low ratio is "
             "normal here."), 8, 6),
    (ts("Conntrack Utilisation — $node", [
        ("100 * max(node_nf_conntrack_entries) / max(node_nf_conntrack_entries_limit)", "used")],
        unit="percent", fill=25, maxv=100, color=fixed(TEAL)), 8, 6),
    (ts("NIC Errors & Drops — $node", [
        ('sum(rate(node_network_receive_errs_total{device!~"lo|veth.*"}[$__rate_interval]))', "rx errors"),
        ('sum(rate(node_network_transmit_errs_total{device!~"lo|veth.*"}[$__rate_interval]))', "tx errors"),
        ('sum(rate(node_network_receive_drop_total{device!~"lo|veth.*"}[$__rate_interval]))', "rx drops"),
        ('sum(rate(node_network_transmit_drop_total{device!~"lo|veth.*"}[$__rate_interval]))', "tx drops")],
        unit="pps", fill=25, smooth=False,
        overrides=[ovr_regex("/errors/", {"color": fixed(RED)}),
                   ovr_regex("/drops/", {"color": fixed(AMBER)})]), 8, 6),
])

# ─────────────────────── STORAGE ───────────────────────
L.row("💾 Storage — Cluster Volumes, and Disks on $node")
L.add([
    (table("Persistent Volumes", [
        ("kube_persistentvolume_capacity_bytes", "", {"instant": True, "fmt": "table"}),
        ("kube_persistentvolume_status_phase > 0", "", {"instant": True, "fmt": "table"})],
        transformations=merge_tx(
            {"persistentvolume": "Volume", "Value #A": "Capacity", "phase": "Phase"},
            index={"persistentvolume": 0, "Value #A": 1, "phase": 2},
            drop_extra=["Value #B"]),
        overrides=[ovr_name("Capacity", {"unit": "bytes"}),
                   ovr_name("Phase", {"custom.cellOptions": {"type": "color-text"},
                                      "mappings": PHASE_MAP})],
        sortby="Capacity"), 12, 8),
    (table("Persistent Volume Claims", [
        ("kube_persistentvolumeclaim_resource_requests_storage_bytes", "",
         {"instant": True, "fmt": "table"}),
        ("kube_persistentvolumeclaim_status_phase > 0", "", {"instant": True, "fmt": "table"})],
        transformations=merge_tx(
            {"namespace": "Namespace", "persistentvolumeclaim": "Claim",
             "Value #A": "Requested", "phase": "Phase"},
            index={"namespace": 0, "persistentvolumeclaim": 1, "Value #A": 2, "phase": 3},
            drop_extra=["Value #B"]),
        overrides=[ovr_name("Requested", {"unit": "bytes"}),
                   ovr_name("Phase", {"custom.cellOptions": {"type": "color-text"},
                                      "mappings": PHASE_MAP})],
        sortby="Requested"), 12, 8),
])
L.add([
    (ts("Filesystem Free Space — $node", [
        ('max by (mountpoint) (node_filesystem_avail_bytes{fstype!~"tmpfs|rootfs|ramfs"})', "{{mountpoint}}")],
        unit="bytes", fill=15,
        desc="Local-path PVs live on /var/mnt/local. Per-PVC usage is not available — the "
             "kubelet volume-stats endpoint is not scraped."), 12, 7),
    (ts("Disk Latency — $node", [
        ('max by (device) (rate(node_disk_read_time_seconds_total{device!~"loop.*"}[$__rate_interval])) / '
         'clamp_min(max by (device) (rate(node_disk_reads_completed_total{device!~"loop.*"}[$__rate_interval])), 1)', "read"),
        ('max by (device) (rate(node_disk_write_time_seconds_total{device!~"loop.*"}[$__rate_interval])) / '
         'clamp_min(max by (device) (rate(node_disk_writes_completed_total{device!~"loop.*"}[$__rate_interval])), 1)', "write")],
        unit="s", fill=15,
        overrides=[ovr_name("read", {"color": fixed(GREEN)}),
                   ovr_name("write", {"color": fixed(ORANGE)})]), 12, 7),
])

# ─────────────────────── DISK & VOLUME USAGE ───────────────────────
# Every node_filesystem_* query is wrapped in `max by (mountpoint)`: node-exporter's
# pod name is part of the series identity, so a reboot or DaemonSet roll splits each
# filesystem into two series for the length of the query window.
FS = 'fstype!~"tmpfs|rootfs|ramfs"'
PVS = 'mountpoint="/var/mnt/local"'
def fsm(metric, sel=FS, by="mountpoint"):
    return f"max by ({by}) ({metric}{{{sel}}})"

# Only the claims mounted by pods on $node: a local-path volume lives on one node's disk, so
# comparing the whole cluster's claims with one node's PV store would be meaningless.
PVC_ON_NODE = ("(sum(max by (namespace, persistentvolumeclaim) (kube_persistentvolumeclaim_resource_requests_storage_bytes) "
               "and on (namespace, persistentvolumeclaim) (kube_pod_spec_volumes_persistentvolumeclaims_info "
               '* on (namespace, pod) group_left (node) kube_pod_info{node="$node"})) or vector(0))')

USED = f"({fsm('node_filesystem_size_bytes')} - {fsm('node_filesystem_avail_bytes')})"
DAYS_TO_FULL = (
    f"clamp_max({fsm('node_filesystem_avail_bytes')} / clamp_min(-deriv(({fsm('node_filesystem_avail_bytes')})[6h:5m]), 1e-9) / 86400, 365)")
days_map = [{"type": "range", "options": {"from": 365, "to": 1e12,
             "result": {"text": "stable", "color": GREEN, "index": 0}}}]
days_thr = THR((RED, None), (ORANGE, 7), (AMBER, 30), (GREEN, 90))

L.row("💽 Disk & Volume Usage — $node")
L.add([
    (stat("/var Used", [(f"max({fsm('node_filesystem_size_bytes', 'mountpoint=\"/var\"')}) - max({fsm('node_filesystem_avail_bytes', 'mountpoint=\"/var\"')})", "")],
          unit="bytes", decimals=1, graph="area", textsize=30, color=fixed(BLUE),
          desc="EPHEMERAL partition: container images, logs, emptyDirs and etcd."), 4, 4),
    (stat("PV Store Used", [(f"max({fsm('node_filesystem_size_bytes', PVS)}) - max({fsm('node_filesystem_avail_bytes', PVS)})", "")],
          unit="bytes", decimals=1, graph="area", textsize=30, color=fixed(VIOLET),
          desc="/var/mnt/local: every local-path PersistentVolume lives here."), 4, 4),
    (stat("PVC Requested", [(PVC_ON_NODE, "")],
          unit="bytes", decimals=1, graph="none", textsize=30, color=fixed(CYAN),
          desc="Storage requested by the PVCs that pods on $node have mounted."), 4, 4),
    (stat("Requested vs PV Store", [(
          f"100 * {PVC_ON_NODE} / "
          f"max({fsm('node_filesystem_size_bytes', PVS)})", "")],
          unit="percent", decimals=0, graph="none", textsize=30,
          color={"mode": "thresholds"},
          thresholds=THR((GREEN, None), (AMBER, 80), (RED, 100)),
          desc="PVC requests as a share of the PV store's size. local-path does NOT enforce "
               "PVC sizes, so over 100% is allowed — it means the claims, if they all filled "
               "up, would not fit on the disk. Watch PV Store Used, not the requests."), 4, 4),
    (stat("PV Store — Days to Full", [(DAYS_TO_FULL.replace(FS, PVS), "")],
          unit="d", decimals=1, graph="none", textsize=30, mappings=days_map,
          color={"mode": "thresholds"}, thresholds=days_thr,
          desc="Free space divided by the 6h linear trend of free space. 'stable' when the "
               "filesystem is flat or shrinking. Frigate recordings dominate this until "
               "retention starts deleting."), 4, 4),
    (stat("/var — Days to Full", [(DAYS_TO_FULL.replace(FS, 'mountpoint="/var"'), "")],
          unit="d", decimals=1, graph="none", textsize=30, mappings=days_map,
          color={"mode": "thresholds"}, thresholds=days_thr,
          desc="Same projection for the EPHEMERAL partition. Kubelet starts evicting pods "
               "when it runs low, so this one matters even though nothing is 'stored' here."), 4, 4),
])
L.add([
    (table("Filesystems", [
        (fsm("node_filesystem_size_bytes", by="mountpoint, device, fstype"), "", {"instant": True, "fmt": "table"}),
        (USED.replace("by (mountpoint)", "by (mountpoint, device, fstype)"), "", {"instant": True, "fmt": "table"}),
        (fsm("node_filesystem_avail_bytes", by="mountpoint, device, fstype"), "", {"instant": True, "fmt": "table"}),
        ("100 * " + USED.replace("by (mountpoint)", "by (mountpoint, device, fstype)") + " / "
         + fsm("node_filesystem_size_bytes", by="mountpoint, device, fstype"), "", {"instant": True, "fmt": "table"}),
        ("100 * (1 - " + fsm("node_filesystem_files_free", by="mountpoint, device, fstype") + " / "
         + fsm("node_filesystem_files", by="mountpoint, device, fstype") + ")", "", {"instant": True, "fmt": "table"})],
        transformations=merge_tx(
            {"mountpoint": "Mount", "device": "Device", "fstype": "FS",
             "Value #A": "Size", "Value #B": "Used", "Value #C": "Free",
             "Value #D": "Used %", "Value #E": "Inodes %"},
            index={"mountpoint": 0, "device": 1, "fstype": 2, "Value #A": 3, "Value #B": 4,
                   "Value #C": 5, "Value #D": 6, "Value #E": 7}),
        overrides=[ovr_regex("/^(Size|Used|Free)$/", {"unit": "bytes", "decimals": 1}),
                   ovr_regex("/%$/", {"unit": "percent", "decimals": 1, "max": 100, "min": 0,
                                      "custom.cellOptions": {"type": "gauge", "mode": "gradient",
                                                             "valueDisplayMode": "text"},
                                      "color": {"mode": "continuous-GrYlRd"}}),
                   ovr_name("FS", {"custom.width": 60}),
                   ovr_name("Device", {"custom.width": 130})],
        desc="Every real filesystem on $node."), 12, 6),
    (bargauge("PVC Requested by Claim (cluster)", [
        ("sort_desc(max by (namespace, persistentvolumeclaim) (kube_persistentvolumeclaim_resource_requests_storage_bytes))",
         "{{namespace}}/{{persistentvolumeclaim}}")],
        unit="bytes", decimals=0, display="gradient", color={"mode": "continuous-BlPu"},
        desc="Requested size, not usage. local-path volumes are plain directories on "
             "/var/mnt/local, so the kubelet reports no per-volume usage for them "
             "(kubelet_volume_stats_* is empty). Actual consumption is only visible for the "
             "PV store as a whole."), 6, 6),
    (piechart("Requested Storage by Namespace (cluster)", [
        ("sum by (namespace) (max by (namespace, persistentvolumeclaim) (kube_persistentvolumeclaim_resource_requests_storage_bytes))",
         "{{namespace}}")],
        unit="bytes"), 6, 6),
])
L.add([
    (ts("Filesystem Used vs Size", [
        (USED, "used {{mountpoint}}"),
        (fsm("node_filesystem_size_bytes"), "size {{mountpoint}}")],
        unit="bytes", fill=20, legend="table", placement="bottom", calcs=["lastNotNull", "max"],
        overrides=[ovr_regex("/^size /", {"custom.fillOpacity": 0,
                                         "custom.lineStyle": {"fill": "dash", "dash": [10, 10]}}),
                   ovr_regex("/\\/var\\/mnt\\/local$/", {"color": fixed(VIOLET)}),
                   ovr_regex("/ \\/var$/", {"color": fixed(BLUE)})],
        desc="Dashed line is the filesystem's size; the gap is your headroom."), 8, 8),
    (ts("Filesystem Growth Rate", [
        (f"deriv(({USED})[1h:1m]) * 3600", "{{mountpoint}}")],
        unit="bytes", fill=15, decimals=1, axisLabel="per hour",
        overrides=[ovr_name("/var/mnt/local", {"color": fixed(VIOLET)}),
                   ovr_name("/var", {"color": fixed(BLUE)})],
        desc="Bytes per hour, linear fit over the last hour. Negative means space is being "
             "freed (log rotation, image GC, recording retention)."), 8, 8),
    (ts("Inode Usage", [
        ("100 * (1 - " + fsm("node_filesystem_files_free") + " / " + fsm("node_filesystem_files") + ")",
         "{{mountpoint}}")],
        unit="percent", fill=12, decimals=2, minv=0,
        overrides=[ovr_name("/var/mnt/local", {"color": fixed(VIOLET)}),
                   ovr_name("/var", {"color": fixed(BLUE)})],
        desc="A filesystem can be 'full' with free bytes if it runs out of inodes. "
             "Lots of small files (container layers, recordings segments) drive this."), 8, 8),
])
L.add([
    (ts("Disk Throughput by Device", [
        ('max by (device) (rate(node_disk_read_bytes_total{device!~"loop.*"}[$__rate_interval]))', "read {{device}}"),
        ('-max by (device) (rate(node_disk_written_bytes_total{device!~"loop.*"}[$__rate_interval]))', "write {{device}}")],
        unit="Bps", fill=25,
        overrides=[ovr_regex("/^read/", {"color": fixed(GREEN)}),
                   ovr_regex("/^write/", {"color": fixed(ORANGE)})],
        desc="Write is drawn negative."), 8, 7),
    (ts("Bytes Written per Day", [
        ('max by (device) (increase(node_disk_written_bytes_total{device!~"loop.*"}[24h]))', "{{device}}")],
        unit="bytes", fill=20, color=fixed(ORANGE), decimals=1,
        desc="Rolling 24h write volume. Useful against the NVMe's TBW endurance rating."), 8, 7),
    (ts("Container Disk I/O by Namespace (cluster)", [
        ('sum by (namespace) (rate(container_fs_writes_bytes_total{' + NS + '}[$__rate_interval]))', "write {{namespace}}"),
        ('-sum by (namespace) (rate(container_fs_reads_bytes_total{' + NS + '}[$__rate_interval]))', "read {{namespace}}")],
        unit="Bps", fill=25, legend="table", placement="right", calcs=["mean", "max"],
        desc="Which workloads are hitting the disk. Read is drawn negative."), 8, 7),
])

# ─────────────────────── OBSERVABILITY ───────────────────────
L.row("🔭 Observability Health")
L.add([
    (statetimeline("Scrape Target Health", [("min by (job) (up)", "{{job}}")],
        mappings=[{"type": "value", "options": {
            "0": {"text": "DOWN", "color": RED, "index": 0},
            "1": {"text": "UP", "color": GREEN, "index": 1}}}],
        thresholds=THR((RED, None), (GREEN, 1)),
        rowheight=0.82,
        desc="One row per scrape job (min across its targets, so any target down shows red). "
             "integrations/etcd stays down until the node reboots and etcd binds its "
             "metrics port."), 24, 16),
])
L.add([
    (ts("Scrape Duration by Job", [
        ("max by (job) (scrape_duration_seconds)", "{{job}}")],
        unit="s", fill=5, width=1, legend="table", placement="right",
        calcs=["mean", "max"]), 12, 7),
    (ts("VictoriaMetrics Ingestion", [
        ("sum(rate(vm_rows_inserted_total[$__rate_interval]))", "rows/s"),
        ('sum(vm_cache_entries{type="storage/hour_metric_ids"})', "active series")],
        fill=20,
        overrides=[ovr_name("rows/s", {"color": fixed(VIOLET)}),
                   ovr_name("active series", {"color": fixed(CYAN),
                                              "custom.axisPlacement": "right"})]), 12, 7),
])


def scope_to_node(expr):
    """Add instance="$node" to every node_* selector. kube_node_* and the rest are untouched."""
    return re.sub(r"(?<![a-zA-Z0-9_:])(node_[a-zA-Z0-9_]+)(\{)?",
                  lambda m: m[1] + '{instance="$node"' + (", " if m[2] else "}"), expr)


for panel in L.panels[FIRST_SCOPED:]:
    for target in panel.get("targets", []):
        target["expr"] = scope_to_node(target["expr"])

dashboard = {
    "uid": "talos-k8s-cluster",
    "title": "Talos Kubernetes — Cluster Command Center",
    "description": "Full-stack view of the two-node Talos cluster: node hardware, UPS, "
                   "workloads, namespace resources, control plane, network, storage and "
                   "the monitoring pipeline itself.",
    "tags": ["kubernetes", "talos", "infrastructure"],
    "timezone": "browser",
    "editable": True,
    "graphTooltip": 1,
    "schemaVersion": 41,
    "version": 0,
    "refresh": "30s",
    "time": {"from": "now-6h", "to": "now"},
    "timepicker": {"refresh_intervals": ["10s", "30s", "1m", "5m", "15m", "1h"]},
    "fiscalYearStartMonth": 0,
    "weekStart": "",
    "panels": L.panels,
    "templating": {"list": [
        {"name": "namespace", "label": "Namespace", "type": "query", "datasource": DS,
         "query": {"qryType": 1, "query": "label_values(kube_pod_info, namespace)",
                   "refId": "namespace"},
         "definition": "label_values(kube_pod_info, namespace)",
         "multi": True, "includeAll": True, "allValue": ".*",
         "current": {"text": ["All"], "value": ["$__all"]},
         "refresh": 2, "sort": 1, "options": []},
        {"name": "node", "label": "Node", "type": "query", "datasource": DS,
         "query": {"qryType": 1, "query": "label_values(kube_node_info, node)", "refId": "node"},
         "definition": "label_values(kube_node_info, node)",
         "multi": False, "includeAll": False,
         "current": {"text": "talos-m920q", "value": "talos-m920q"},
         "refresh": 2, "sort": 1, "options": []},
    ]},
    "annotations": {"list": [{
        "builtIn": 1, "datasource": {"type": "grafana", "uid": "-- Grafana --"},
        "enable": True, "hide": True, "iconColor": "rgba(0, 211, 255, 1)",
        "name": "Annotations & Alerts", "type": "dashboard"}]},
}

if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "dashboard.json"
    with open(out, "w") as f:
        json.dump(dashboard, f, indent=2)
    npanels = len([p for p in L.panels if p["type"] != "row"])
    nrows = len([p for p in L.panels if p["type"] == "row"])
    print(f"wrote {out}: {npanels} panels in {nrows} rows, max y={L.y}")
