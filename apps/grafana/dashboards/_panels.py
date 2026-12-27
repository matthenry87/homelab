#!/usr/bin/env python3
"""Shared panel builders for the homelab Grafana dashboards.

Extracted from build_talos_k8s_cluster.py so build_networking.py can reuse the same
helpers and palette - two dashboards that read as one system. The extraction is
verified by regenerating talos-k8s-cluster.json and checking it is byte-identical.
"""
import re

DS = {"type": "prometheus", "uid": "victoriametrics"}

# cohesive palette
VIOLET, CYAN, GREEN, AMBER, RED = "#8B7CFF", "#22D3EE", "#34D399", "#FBBF24", "#F87171"
PINK, BLUE, ORANGE, TEAL, LIME = "#F472B6", "#60A5FA", "#FB923C", "#2DD4BF", "#A3E635"

_id = [0]
def nid():
    _id[0] += 1
    return _id[0]

class Layout:
    def __init__(self):
        self.y = 0
        self.panels = []
    def row(self, title):
        self.panels.append({
            "type": "row", "title": title, "id": nid(), "collapsed": False,
            "gridPos": {"h": 1, "w": 24, "x": 0, "y": self.y}, "panels": [],
        })
        self.y += 1
    def add(self, items):
        """items: list of (panel, w, h) laid out left-to-right, wrapping at 24."""
        x = 0
        maxh = 0
        for p, w, h in items:
            if x + w > 24:
                self.y += maxh
                x, maxh = 0, 0
            p["gridPos"] = {"h": h, "w": w, "x": x, "y": self.y}
            self.panels.append(p)
            x += w
            maxh = max(maxh, h)
        self.y += maxh


def tgt(expr, legend=None, instant=False, ref="A", fmt=None):
    t = {"datasource": DS, "editorMode": "code", "expr": expr, "refId": ref,
         "range": not instant, "instant": instant}
    if legend is not None:
        t["legendFormat"] = legend
    if fmt:
        t["format"] = fmt
    return t


def targets(specs):
    out = []
    for i, s in enumerate(specs):
        ref = chr(ord("A") + i)
        if isinstance(s, str):
            out.append(tgt(s, ref=ref))
        else:
            expr, legend = s[0], s[1]
            kw = s[2] if len(s) > 2 else {}
            out.append(tgt(expr, legend, ref=ref, **kw))
    return out


def base(title, ptype, specs, unit=None, desc=None, decimals=None, minv=None, maxv=None,
         thresholds=None, color=None, overrides=None, mappings=None, novalue=None):
    steps = thresholds or [{"color": "text", "value": None}]
    defaults = {
        "color": color or {"mode": "palette-classic"},
        "mappings": mappings or [],
        "thresholds": {"mode": "absolute", "steps": steps},
    }
    if novalue:
        defaults["noValue"] = novalue
    if unit:
        defaults["unit"] = unit
    if decimals is not None:
        defaults["decimals"] = decimals
    if minv is not None:
        defaults["min"] = minv
    if maxv is not None:
        defaults["max"] = maxv
    p = {
        "id": nid(), "type": ptype, "title": title, "datasource": DS,
        "targets": targets(specs),
        "fieldConfig": {"defaults": defaults, "overrides": overrides or []},
        "options": {},
    }
    if desc:
        p["description"] = desc
    return p


def ts(title, specs, unit=None, desc=None, fill=18, stack=False, width=2,
       legend="list", placement="bottom", gradient="opacity", thresholds=None,
       color=None, overrides=None, minv=None, maxv=None, decimals=None,
       fillbelow=False, points=False, calcs=None, smooth=True, axisLabel=None,
       novalue=None, max_points=None):
    p = base(title, "timeseries", specs, unit, desc, thresholds=thresholds,
             color=color, overrides=overrides, minv=minv, maxv=maxv, decimals=decimals,
             novalue=novalue)
    custom = {
        "drawStyle": "line",
        "lineInterpolation": "smooth" if smooth else "linear",
        "lineWidth": width,
        "fillOpacity": fill,
        "gradientMode": gradient,
        "showPoints": "auto" if points else "never",
        "pointSize": 5,
        "spanNulls": True,
        "axisPlacement": "auto",
        "axisSoftMin": 0,
        "scaleDistribution": {"type": "linear"},
        "stacking": {"mode": "normal" if stack else "none", "group": "A"},
        "thresholdsStyle": {"mode": "off"},
        "lineStyle": {"fill": "solid"},
        "hideFrom": {"legend": False, "tooltip": False, "viz": False},
    }
    if axisLabel:
        custom["axisLabel"] = axisLabel
    if fillbelow:
        custom["fillBelowTo"] = fillbelow
    p["fieldConfig"]["defaults"]["custom"] = custom
    if max_points:
        # Caps the query's point count, so Grafana widens the step on long ranges.
        # Needed for big histograms: VictoriaMetrics refuses a query whose
        # series x points won't fit its per-query memory budget (422).
        p["maxDataPoints"] = max_points
    p["options"] = {
        "legend": {"displayMode": legend, "placement": placement, "showLegend": True,
                   "calcs": calcs or []},
        "tooltip": {"mode": "multi", "sort": "desc", "maxHeight": 600},
    }
    return p


def stat(title, specs, unit=None, desc=None, graph="area", color=None, thresholds=None,
         mappings=None, decimals=None, textsize=42, titlesize=13, calc="lastNotNull",
         colormode="value", textmode="auto", justify="auto", novalue=None):
    p = base(title, "stat", specs, unit, desc, decimals=decimals,
             thresholds=thresholds, color=color, mappings=mappings, novalue=novalue)
    p["options"] = {
        "colorMode": colormode,
        "graphMode": graph,
        "justifyMode": justify,
        "orientation": "auto",
        "reduceOptions": {"calcs": [calc], "fields": "", "values": False},
        "textMode": textmode,
        "wideLayout": True,
        "showPercentChange": False,
        "percentChangeColorMode": "standard",
        "text": {"valueSize": textsize, "titleSize": titlesize},
    }
    return p


def gauge(title, specs, unit="percent", desc=None, minv=0, maxv=100, thresholds=None,
          decimals=1, textsize=26, neutral=None):
    p = base(title, "gauge", specs, unit, desc, decimals=decimals, minv=minv, maxv=maxv,
             thresholds=thresholds, color={"mode": "thresholds"})
    p["options"] = {
        "minVizWidth": 75, "minVizHeight": 75, "sizing": "auto",
        "orientation": "auto", "showThresholdLabels": False, "showThresholdMarkers": True,
        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        "text": {"valueSize": textsize},
    }
    if neutral is not None:
        p["fieldConfig"]["defaults"]["custom"] = {"neutral": neutral}
    return p


def bargauge(title, specs, unit=None, desc=None, display="lcd", minv=0, maxv=None,
             thresholds=None, decimals=1, color=None, orient="horizontal", calc="lastNotNull",
             textsize=14, maxheight=None, novalue=None):
    p = base(title, "bargauge", specs, unit, desc, decimals=decimals, minv=minv, maxv=maxv,
             thresholds=thresholds, color=color or {"mode": "continuous-GrYlRd"},
             novalue=novalue)
    p["options"] = {
        "displayMode": display, "orientation": orient, "showUnfilled": True,
        "valueMode": "color", "namePlacement": "auto", "sizing": "auto",
        "minVizWidth": 8, "minVizHeight": 16,
        "reduceOptions": {"calcs": [calc], "fields": "", "values": False},
        "text": {"valueSize": textsize, "titleSize": 12},
    }
    return p


def piechart(title, specs, unit=None, desc=None, legend="right"):
    p = base(title, "piechart", specs, unit, desc)
    p["fieldConfig"]["defaults"]["custom"] = {
        "hideFrom": {"legend": False, "tooltip": False, "viz": False}}
    p["options"] = {
        "pieType": "donut", "displayLabels": ["percent"],
        "legend": {"displayMode": "table", "placement": legend, "showLegend": True,
                   "values": ["value"]},
        "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
        "tooltip": {"mode": "single", "sort": "desc"},
    }
    return p


def table(title, specs, desc=None, overrides=None, transformations=None, unit=None,
          thresholds=None, sortby=None, desc_sort=True, footer=False, novalue=None):
    p = base(title, "table", specs, unit, desc, thresholds=thresholds,
             color={"mode": "thresholds"}, overrides=overrides, novalue=novalue)
    p["fieldConfig"]["defaults"]["custom"] = {
        "align": "auto", "cellOptions": {"type": "auto"}, "inspect": False,
        "filterable": True,
    }
    p["options"] = {
        "showHeader": True, "cellHeight": "sm",
        "footer": {"show": footer, "reducer": ["sum"], "countRows": False, "fields": ""},
    }
    if sortby:
        p["options"]["sortBy"] = [{"displayName": sortby, "desc": desc_sort}]
    if transformations:
        p["transformations"] = transformations
    return p


def statetimeline(title, specs, desc=None, mappings=None, thresholds=None, overrides=None,
                  legend=True, rowheight=0.9, unit=None):
    p = base(title, "state-timeline", specs, unit, desc, mappings=mappings,
             thresholds=thresholds, color={"mode": "thresholds"}, overrides=overrides)
    p["fieldConfig"]["defaults"]["custom"] = {
        "lineWidth": 0, "fillOpacity": 85, "spanNulls": True,
        "hideFrom": {"legend": False, "tooltip": False, "viz": False},
        "insertNulls": False,
    }
    p["options"] = {
        "alignValue": "center", "mergeValues": True, "rowHeight": rowheight,
        "showValue": "never", "perPage": 40,
        "legend": {"displayMode": "list", "placement": "bottom", "showLegend": legend},
        "tooltip": {"mode": "single", "sort": "none"},
    }
    return p


def heatmap(title, specs, unit=None, desc=None, scheme="Turbo"):
    p = base(title, "heatmap", specs, unit, desc)
    p["options"] = {
        "calculate": False,
        "color": {"mode": "scheme", "scheme": scheme, "steps": 64, "fill": "dark-orange",
                  "reverse": False, "exponent": 0.5},
        "cellGap": 1, "cellValues": {}, "filterValues": {"le": 1e-9},
        "legend": {"show": True},
        "rowsFrame": {"layout": "auto"},
        "tooltip": {"mode": "single", "yHistogram": False, "showColorScale": False},
        "yAxis": {"axisPlacement": "left", "reverse": False, "unit": unit or "s"},
        "exemplars": {"color": "rgba(255,0,255,0.7)"},
    }
    return p


def merge_tx(rename, index=None, drop_extra=None):
    """Transformation chain for multi-query instant tables.

    The identity fields MUST be dropped before `merge`, not after. `merge` matches rows
    on every shared non-value field, so a leftover `__name__` (which differs per query)
    makes rows from different queries un-mergeable: the result is duplicated rows with
    half-empty value columns.
    """
    drop = {"Time": True, "__name__": True, "job": True, "instance": True,
            "cluster": True, "k8s_cluster_name": True, "source": True}
    for k in (drop_extra or []):
        drop[k] = True
    return [
        {"id": "organize", "options": {"excludeByName": drop, "renameByName": {},
                                       "indexByName": {}}},
        {"id": "merge", "options": {}},
        {"id": "organize", "options": {"excludeByName": {}, "renameByName": rename,
                                       "indexByName": index or {}}},
    ]


PHASE_MAP = [{"type": "value", "options": {
    "Bound": {"color": GREEN, "index": 0},
    "Available": {"color": BLUE, "index": 1},
    "Released": {"color": AMBER, "index": 2},
    "Failed": {"color": RED, "index": 3},
    "Pending": {"color": AMBER, "index": 4},
    "Lost": {"color": RED, "index": 5},
}}]


def THR(*pairs):
    """THR(('green',None),('yellow',70),('red',85))"""
    return [{"color": c, "value": v} for c, v in pairs]


def fixed(c):
    return {"mode": "fixed", "fixedColor": c}


def ovr_name(name, props):
    return {"matcher": {"id": "byName", "options": name},
            "properties": [{"id": k, "value": v} for k, v in props.items()]}


def ovr_regex(rx, props):
    return {"matcher": {"id": "byRegexp", "options": rx},
            "properties": [{"id": k, "value": v} for k, v in props.items()]}


NS = 'namespace=~"$namespace"'
RI = "$__rate_interval"


def scope_to_node(panels):
    """Limit every node_* selector in these panels to the dashboard's $node picker.

    `instance` is the node name on node-exporter series. kube_node_* and the rest are
    left alone, so it is safe to run over panels that are not about a node.
    """
    for p in panels:
        for t in p.get("targets", []):
            t["expr"] = re.sub(
                r"(?<![a-zA-Z0-9_:])(node_[a-zA-Z0-9_]+)(\{)?",
                lambda m: m[1] + '{instance="$node"' + (", " if m[2] else "}"), t["expr"])
