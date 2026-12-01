#!/usr/bin/env python
"""
Laser-forming CAM: DXF flat pattern  ->  Mlaser .chf file
==========================================================

Run it (VS Code "Run Python File", or `python laser_forming_app.py [part.dxf]`).
A web page opens in your browser. No packages to install (standard library only).
It listens on port 8750 on every network interface, so other computers on your network can open
http://<this PC's address>:8750/ (the address is printed at startup). Options: --port N, and
--host 127.0.0.1 to allow only this computer. The first run may trigger a Windows Firewall prompt:
allow Python on private networks. There is no login, so only use it on a network you trust.

What it does
------------
* Opens a flat-pattern .dxf (cut lines solid, bend lines dashed).
* Per bend you set: order, angle, radius, which side is the flange, the order of the lines
  inside the bend, an optional group number, and manual overrides for passes / lines / spacing / pass offset.
* Exports a .chf: layer 1 (index 0) = cut outline, layer 2 (index 1) = laser-forming lines.
  Every bend is ONE group; each pass of each line is one element of that group. Bends given the same
  group number share one .chf group and their lines are made in cyclic order (line 1 of every bend,
  then line 2 of every bend, ...). All passes of a line are always made in a row (line by line).
  Every forming line is extended past both ends by a configurable distance so the laser is
  at constant speed while it crosses the part.
* Projects (.lfproj, JSON incl. the DXF) can be saved to python/lf_projects/, downloaded and uploaded.

bend_calculator contract (python/bend_calculator.py)
----------------------------------------------------
The app calls   passes_for_angle(width, angle, radius=radius)   if the function accepts a
`radius` argument, otherwise   passes_for_angle(width, angle).   `width` is the bend-line
length in mm (clamped to the range of `calculator_data`, with a warning). `angle` is degrees.
bend_calculator.passes_for_angle currently returns a dict  {"lines", "passes", "spacing"}:
the number of bend lines, passes per line (default 1) and line spacing (default 0.01 mm).
The adapter also accepts
  * a number                        -> passes per line (1 line, spacing 0)
  * (passes, spacing)               -> or (passes, spacing, pass_offset)
  * a dict / object with any of     passes, lines (or n_lines), spacing, pass_offset
Meaning:  passes = passes PER LINE, lines = number of parallel lines for this bend,
spacing = centre-to-centre distance between neighbouring lines (mm), pass_offset = sideways
shift added per pass (mm, moves away from the flange).  Missing values default to
lines = 1, spacing = 0, pass_offset = DEFAULT_PASS_OFFSET (0.01 mm).
The module is re-imported automatically when bend_calculator.py changes, no restart needed.

Precise bend length (setting "precise_length"): instead of using the DXF bend line's length for
every line, each laser line (every line of a bend, every pass) is cut to the material: starting at
the middle of the line, it runs out to the nearest crossing with the outer cut outline on each side,
then the usual extension is added. Holes are ignored. A line that misses the outline keeps its nominal
length and a warning is shown.

Split bends (per-bend checkbox "Split into two bends"): instead of bending only the flange up by the full
angle, both sides of the DXF line bend up by half the angle (90 deg -> two 45 deg bends). bend_calculator is
asked for the half angle, and the lines (and any "Number of lines" override) are PER HALF, so the bend gets
2 x lines in total: one band of lines on each side of the DXF line, the innermost two `gap` apart (default
= line spacing). Within a half the lines always run from the outside in toward the DXF line, and passes drift
inward too. Setting "split_mode": "separate" finishes one half before the other; "alternate" alternates
between the halves (outer line of half 1, outer line of half 2, next line of half 1, ...) and ends in the
centre. "split_first" picks which half starts: the half on the side away from the part centre ("flange",
the side a normal bend's flange would be on) or the one toward the centre ("far"). The flange-side button
does nothing for a split bend, since both sides bend up.

Time estimate: every cut run, bend pass and laser-off travel move is a trapezoid speed profile
(accelerate to the set speed, cruise, brake) using the cut / bend / travel speed and acceleration
settings. Cut paths are split into separate runs at corners sharper than 15 degrees. An
acceleration of 0 means "ignore acceleration". The model is approximate: Mlaser's own look-ahead,
piercing and on/off delays are not included, so calibrate the settings against a real run.

Measured results: after running a part, type the measured bend angle (and optional notes) into the
bend's "Measured result" section. It is stored in the project, and "Save measurement" (also done
automatically when you save the project) logs a full snapshot of the bend to
python/lf_measurements/measurements.json: target and measured angle, line length, radius, lines,
passes, spacing, pass offset, calculator output, speeds, extension, material and more. One record per
distinct run: re-saving the same run updates it, changing any process setting adds a new record. Use
"Download CSV" / "Download JSON" in the Measurements panel to analyse the data or tune bend_calculator.

Layer numbering in the .chf: the layer value stored in the file is 0-based (0 = "layer 1").
"""

import base64
import hashlib
import importlib
import inspect
import json
import math
import re
import socket
import struct
import sys
import threading
import time
import warnings
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

DEFAULT_HOST = "0.0.0.0"        # every network interface, so other computers on the LAN can connect
DEFAULT_PORT = 8750             # fixed, so the address never changes. Override with --port N
PROJECT_DIR = HERE / "lf_projects"
EXPORT_DIR = HERE / "lf_exports"
MEAS_DIR = HERE / "lf_measurements"
MEAS_FILE = MEAS_DIR / "measurements.json"
DXF_DIR = HERE.parent / "dxf files"

DEFAULT_PASS_OFFSET = 0.01      # mm, used until bend_calculator returns its own value
CUT_LAYER_INDEX = 0             # "layer 1" in the laser software
BEND_LAYER_INDEX = 1            # "layer 2"
TOL = 1e-3                      # mm, endpoint matching tolerance

DEFAULT_SETTINGS = {
    "extension": 5.0,           # mm added to both ends of every forming line
    "offset_x": 100.0,          # part is moved so its lower-left corner sits here (mm)
    "offset_y": 100.0,
    "unit_scale": 1.0,          # extra scale on top of the DXF's own units
    "alternate_direction": False,           # every other pass runs the opposite way
    "precise_length": False,                # each line starts/ends on the material's cut outline
    "split_mode": "separate",               # split bends: "separate" = finish one half, then the other
                                            #              "alternate" = alternate between halves, ending at the centre
    "split_first": "flange",                # which half of a split bend is made first: "flange" | "far"
    # time estimate (placeholders: set them to what your machine really does). mm/s and mm/s^2
    "cut_speed": 300.0, "cut_accel": 1000.0,
    "bend_speed": 45.0, "bend_accel": 1000.0,
    "travel_speed": 1000.0, "travel_accel": 1000.0,    # laser-off moves between paths
    "bend_delay": 0.0,                                # s waited after every bend pass (cool-down)
    "arcs_as_polyline": False,              # export arcs as short line segments
    "material": "1 mm stainless steel",     # free text, saved with every measurement
    "layer_roles": {},
}

DEFAULT_BEND = {
    "include": True,
    "angle": 90.0,
    "radius": 0.5,
    "flange_flip": False,
    "line_order": "away",       # away | toward
    "group": None,              # bends with the same number are made together, lines interleaved
    "split": False,             # make this bend as two half-angle bends, one on each side of the DXF line
    "split_gap_override": None, # mm between the two innermost lines of a split bend (default: line spacing)
    "measured_angle": None,     # degrees, typed in after the part has been run
    "measured_note": "",
    "width_override": None,
    "passes_override": None,
    "lines_override": None,
    "spacing_override": None,
    "pass_offset_override": None,
}


# --------------------------------------------------------------------------------------
# small geometry helpers
# --------------------------------------------------------------------------------------
def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def f6(v):
    s = "%.6f" % v
    return "0.000000" if s == "-0.000000" else s


def pt(p):
    return f6(p[0]) + "," + f6(p[1])


# --------------------------------------------------------------------------------------
# DXF reader
# --------------------------------------------------------------------------------------
class DxfError(Exception):
    pass


INSUNITS_TO_MM = {0: 1.0, 1: 25.4, 2: 304.8, 3: 1609344.0, 4: 1.0, 5: 10.0, 6: 1000.0, 7: 1e6,
                  8: 25.4e-6, 9: 0.0254, 10: 914.4}


def _bulge_to_arc(p0, p1, bulge):
    """DXF bulge segment -> (centre, radius, start_deg, end_deg) counter-clockwise."""
    chord = dist(p0, p1)
    theta = 4.0 * math.atan(bulge)
    r = chord / (2.0 * abs(math.sin(theta / 2.0)))
    mx, my = (p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0
    ux, uy = (p1[0] - p0[0]) / chord, (p1[1] - p0[1]) / chord
    off = (chord / 2.0) / math.tan(theta / 2.0)
    c = (mx - uy * off, my + ux * off)          # left normal = (-uy, ux)
    a0 = math.degrees(math.atan2(p0[1] - c[1], p0[0] - c[0]))
    a1 = math.degrees(math.atan2(p1[1] - c[1], p1[0] - c[0]))
    return (c, r, a0, a1) if theta > 0 else (c, r, a1, a0)


def parse_dxf(text):
    """Parse an ASCII DXF into simple entity dicts (mm). Raises DxfError on unreadable input."""
    lines = text.splitlines()
    pairs = []
    for i in range(0, len(lines) - 1, 2):
        try:
            pairs.append((int(lines[i].strip()), lines[i + 1].strip()))
        except ValueError:
            raise DxfError("This does not look like an ASCII DXF (binary DXF is not supported).")
    if not pairs:
        raise DxfError("Empty DXF.")

    units_code = 0
    section = None
    raw = []          # raw entities: dict(type, layer, codes=[(c,v)])
    cur = None
    for idx, (code, val) in enumerate(pairs):
        if code == 0 and val == "SECTION":
            section = pairs[idx + 1][1] if idx + 1 < len(pairs) else None
            cur = None
            continue
        if code == 0 and val == "ENDSEC":
            section, cur = None, None
            continue
        if section == "HEADER" and code == 9 and val == "$INSUNITS" and idx + 1 < len(pairs):
            try:
                units_code = int(pairs[idx + 1][1])
            except ValueError:
                pass
        if section != "ENTITIES":
            continue
        if code == 0:
            cur = {"type": val, "layer": "0", "codes": []}
            raw.append(cur)
        elif cur is not None:
            if code == 8:
                cur["layer"] = val
            cur["codes"].append((code, val))

    scale = INSUNITS_TO_MM.get(units_code, 1.0) or 1.0
    ents, skipped = [], {}

    def num(codes, c, default=0.0):
        for cc, v in codes:
            if cc == c:
                return float(v)
        return default

    poly = None
    for e in raw:
        t, layer, codes = e["type"], e["layer"], e["codes"]
        if t == "LINE":
            ents.append({"t": "line", "layer": layer,
                         "a": [num(codes, 10), num(codes, 20)], "b": [num(codes, 11), num(codes, 21)]})
        elif t == "ARC":
            ents.append({"t": "arc", "layer": layer, "c": [num(codes, 10), num(codes, 20)],
                         "r": num(codes, 40), "s": num(codes, 50), "e": num(codes, 51)})
        elif t == "CIRCLE":
            ents.append({"t": "circle", "layer": layer, "c": [num(codes, 10), num(codes, 20)], "r": num(codes, 40)})
        elif t == "LWPOLYLINE":
            verts, closed = [], int(num(codes, 70)) & 1
            for c, v in codes:
                if c == 10:
                    verts.append([float(v), 0.0, 0.0])
                elif c == 20 and verts:
                    verts[-1][1] = float(v)
                elif c == 42 and verts:
                    verts[-1][2] = float(v)
            _poly_to_ents(verts, closed, layer, ents)
        elif t == "POLYLINE":
            poly = {"layer": layer, "closed": int(num(codes, 70)) & 1, "verts": []}
        elif t == "VERTEX" and poly is not None:
            poly["verts"].append([num(codes, 10), num(codes, 20), num(codes, 42)])
        elif t == "SEQEND" and poly is not None:
            _poly_to_ents(poly["verts"], poly["closed"], poly["layer"], ents)
            poly = None
        else:
            skipped[t] = skipped.get(t, 0) + 1

    # scale to mm
    for e in ents:
        for k in ("a", "b", "c"):
            if k in e:
                e[k] = [e[k][0] * scale, e[k][1] * scale]
        if "r" in e:
            e["r"] *= scale
    return {"entities": ents, "skipped": skipped, "units_code": units_code, "unit_scale": scale}


def _poly_to_ents(verts, closed, layer, ents):
    n = len(verts)
    if n < 2:
        return
    count = n if closed else n - 1
    for i in range(count):
        p0, p1 = verts[i], verts[(i + 1) % n]
        a, b = (p0[0], p0[1]), (p1[0], p1[1])
        if dist(a, b) < 1e-9:
            continue
        if abs(p0[2]) < 1e-12:
            ents.append({"t": "line", "layer": layer, "a": list(a), "b": list(b)})
        else:
            c, r, s, e = _bulge_to_arc(a, b, p0[2])
            ents.append({"t": "arc", "layer": layer, "c": list(c), "r": r, "s": s, "e": e})


def default_role(layer):
    return "bend" if "BEND" in layer.upper() else "cut"


_geom_cache = {}


def get_geometry(project):
    """Parsed DXF (cached by hash of the text) plus bbox of everything."""
    text = project.get("dxf_text", "")
    key = hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()
    if key not in _geom_cache:
        if len(_geom_cache) > 8:
            _geom_cache.clear()
        g = parse_dxf(text)
        layers = {}
        for e in g["entities"]:
            layers[e["layer"]] = layers.get(e["layer"], 0) + 1
        g["layers"] = layers
        _geom_cache[key] = g
    return _geom_cache[key]


# --------------------------------------------------------------------------------------
# glyphs (chf geometry): ('line', p0, p1)  |  ('arc', centre, r, start_rad, end_rad)
# arc angles are in travel order: end < start means clockwise (as in the sample files)
# --------------------------------------------------------------------------------------
def g_ends(g):
    if g[0] == "line":
        return g[1], g[2]
    c, r, s, e = g[1], g[2], g[3], g[4]
    return (c[0] + r * math.cos(s), c[1] + r * math.sin(s)), (c[0] + r * math.cos(e), c[1] + r * math.sin(e))


def g_reverse(g):
    return ("line", g[2], g[1]) if g[0] == "line" else ("arc", g[1], g[2], g[4], g[3])


def g_length(g):
    return dist(g[1], g[2]) if g[0] == "line" else g[2] * abs(g[4] - g[3])


def g_bbox(g):
    if g[0] == "line":
        xs, ys = [g[1][0], g[2][0]], [g[1][1], g[2][1]]
    else:
        c, r, s, e = g[1], g[2], g[3], g[4]
        a, b = g_ends(g)
        xs, ys = [a[0], b[0]], [a[1], b[1]]
        lo, hi = min(s, e), max(s, e)
        t = math.ceil(lo / (math.pi / 2) - 1e-12) * (math.pi / 2)
        while t <= hi + 1e-12:
            xs.append(c[0] + r * math.cos(t))
            ys.append(c[1] + r * math.sin(t))
            t += math.pi / 2
    return min(xs), min(ys), max(xs), max(ys)


def g_shift(g, dx, dy):
    if g[0] == "line":
        return ("line", (g[1][0] + dx, g[1][1] + dy), (g[2][0] + dx, g[2][1] + dy))
    return ("arc", (g[1][0] + dx, g[1][1] + dy), g[2], g[3], g[4])


def g_polyline(g, tol=0.005):
    """Replace an arc by short line glyphs (chord error <= tol)."""
    if g[0] == "line":
        return [g]
    c, r, s, e = g[1], g[2], g[3], g[4]
    sweep = abs(e - s)
    step = 2.0 * math.acos(max(-1.0, min(1.0, 1.0 - tol / r))) if r > tol else math.pi / 4
    n = max(2, int(math.ceil(sweep / max(step, 1e-3))))
    out, prev = [], g_ends(g)[0]
    for i in range(1, n + 1):
        a = s + (e - s) * i / n
        p = (c[0] + r * math.cos(a), c[1] + r * math.sin(a))
        out.append(("line", prev, p))
        prev = p
    return out


def entity_glyph(e):
    """DXF entity -> list of travel-order glyphs (circle gives two half arcs)."""
    if e["t"] == "line":
        return [("line", tuple(e["a"]), tuple(e["b"]))]
    if e["t"] == "arc":
        s, en = math.radians(e["s"]), math.radians(e["e"])
        while en <= s:
            en += 2 * math.pi
        return [("arc", tuple(e["c"]), e["r"], s, en)]
    c, r = tuple(e["c"]), e["r"]
    return [("arc", c, r, 0.0, math.pi), ("arc", c, r, math.pi, 2 * math.pi)]


def chain_glyphs(glyphs):
    """Join glyphs end-to-end into chains. Returns list of (glyph_list, closed)."""
    n = len(glyphs)
    cell = TOL * 4
    grid = {}

    def key(p):
        return (int(math.floor(p[0] / cell)), int(math.floor(p[1] / cell)))

    ends = [g_ends(g) for g in glyphs]
    for i, (a, b) in enumerate(ends):
        grid.setdefault(key(a), []).append((i, 0))
        grid.setdefault(key(b), []).append((i, 1))
    used = [False] * n

    def find(p):
        kx, ky = key(p)
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for (i, which) in grid.get((kx + dx, ky + dy), ()):
                    if used[i]:
                        continue
                    d = dist(p, ends[i][which])
                    if d <= TOL and (best is None or d < best[0]):
                        best = (d, i, which)
        return best

    chains = []
    for i0 in range(n):
        if used[i0]:
            continue
        used[i0] = True
        chain = [glyphs[i0]]
        closed = False
        while True:                                   # grow forward
            tail = g_ends(chain[-1])[1]
            if dist(tail, g_ends(chain[0])[0]) <= TOL:
                closed = True
                break
            hit = find(tail)
            if not hit:
                break
            _, i, which = hit
            used[i] = True
            chain.append(glyphs[i] if which == 0 else g_reverse(glyphs[i]))
        if not closed:                                # grow backwards (open chains)
            while True:
                head = g_ends(chain[0])[0]
                hit = find(head)
                if not hit:
                    break
                _, i, which = hit
                used[i] = True
                chain.insert(0, glyphs[i] if which == 1 else g_reverse(glyphs[i]))
        chains.append((chain, closed))
    return chains


def bbox_of(glyphs):
    bs = [g_bbox(g) for g in glyphs]
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def cut_chains(geom, roles):
    glyphs = []
    for e in geom["entities"]:
        if roles.get(e["layer"], default_role(e["layer"])) == "cut":
            glyphs.extend(entity_glyph(e))
    if not glyphs:
        return []
    chains = chain_glyphs(glyphs)

    def area(c):
        b = bbox_of(c[0])
        return (b[2] - b[0]) * (b[3] - b[1])

    # holes (small closed loops) first, the outer outline last, open chains at the very end
    chains.sort(key=lambda c: (0 if c[1] else 1, area(c)))
    return chains


# --------------------------------------------------------------------------------------
# bend_calculator adapter
# --------------------------------------------------------------------------------------
_calc = {"mod": None, "mtime": None}


def _load_calculator():
    path = HERE / "bend_calculator.py"
    mtime = path.stat().st_mtime
    if _calc["mod"] is None:
        _calc["mod"] = importlib.import_module("bend_calculator")
    elif _calc["mtime"] != mtime:
        _calc["mod"] = importlib.reload(_calc["mod"])
    _calc["mtime"] = mtime
    return _calc["mod"]


def _normalize(res):
    if isinstance(res, dict):
        src = dict(res)
    elif isinstance(res, (tuple, list)):
        src = dict(zip(("passes", "spacing", "pass_offset"), res))
    elif isinstance(res, (int, float)):
        src = {"passes": res}
    else:
        src = {k: getattr(res, k) for k in ("passes", "lines", "n_lines", "spacing", "pass_offset", "offset")
               if hasattr(res, k)}
    out = {}
    if src.get("passes") is not None:
        out["passes"] = max(1, int(math.ceil(float(src["passes"]) - 1e-9)))
    for k in ("lines", "n_lines"):
        if src.get(k) is not None:
            out["lines"] = max(1, int(src[k]))
    if src.get("spacing") is not None:
        out["spacing"] = float(src["spacing"])
    for k in ("pass_offset", "offset"):
        if src.get(k) is not None:
            out["pass_offset"] = float(src[k])
    return out


def call_calculator(width, angle, radius, lines_hint=None):
    """Returns dict(passes, lines, spacing, pass_offset, width_used, notes[], defaults[]) or raises."""
    mod = _load_calculator()
    fn = mod.passes_for_angle
    params = inspect.signature(fn).parameters
    takes_radius = "radius" in params or any(p.kind == p.VAR_KEYWORD for p in params.values())
    notes = []
    used = width
    data = getattr(mod, "calculator_data", None)
    if data:
        lo, hi = min(data), max(data)
        if width > hi:
            used = hi
            notes.append("line length %.1f mm is above the calibrated range, using %g mm data" % (width, hi))
        elif width < lo:
            used = lo
            notes.append("line length %.1f mm is below the calibrated range, using %g mm data" % (width, lo))

    def run(ang):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            res = fn(used, ang, radius=radius) if takes_radius else fn(used, ang)
        for w in caught:
            notes.append(str(w.message))
        return _normalize(res)

    out = run(angle)
    if "passes" not in out:
        raise ValueError("bend_calculator returned no pass count")
    if "lines" not in out and lines_hint and lines_hint > 1:
        # calculator does not know about multiple lines: share the angle between them
        out["lines"] = lines_hint
        out["passes"] = run(angle / lines_hint).get("passes", out["passes"])
    defaults = []
    for k, v in (("lines", 1), ("spacing", 0.0), ("pass_offset", DEFAULT_PASS_OFFSET)):
        if k not in out:
            out[k] = v
            defaults.append(k)
    out["width_used"] = used
    out["notes"] = notes
    out["defaults"] = defaults
    out["takes_radius"] = takes_radius
    return out


# --------------------------------------------------------------------------------------
# bend planning
# --------------------------------------------------------------------------------------
def _num(v, kind=float):
    if v is None or v == "":
        return None
    try:
        return kind(v)
    except (TypeError, ValueError):
        return None


def bend_lines(geom, roles):
    out, seen = [], set()
    for e in geom["entities"]:
        if roles.get(e["layer"], default_role(e["layer"])) != "bend" or e["t"] != "line":
            continue
        k = "%.3f,%.3f,%.3f,%.3f" % (e["a"][0], e["a"][1], e["b"][0], e["b"][1])
        if k in seen:
            continue
        seen.add(k)
        out.append({"key": k, "a": e["a"], "b": e["b"], "layer": e["layer"]})
    return out


def ensure_settings(project, geom):
    s = project.setdefault("settings", {})
    for k, v in DEFAULT_SETTINGS.items():
        s.setdefault(k, json.loads(json.dumps(v)))
    roles = s["layer_roles"]
    for layer in geom["layers"]:
        roles.setdefault(layer, default_role(layer))
    for layer in list(roles):
        if layer not in geom["layers"]:
            del roles[layer]
    return s


def sync_bends(project, lines):
    """Keep user settings for lines that still exist, add defaults for new ones, drop vanished ones."""
    existing = {}
    for b in project.get("bends", []):
        existing.setdefault(b.get("key"), b)
    keys = [l["key"] for l in lines]
    new = [existing[k] for k in [b.get("key") for b in project.get("bends", [])] if k in keys]
    seen = set()
    new = [b for b in new if not (b["key"] in seen or seen.add(b["key"]))]
    for k in keys:
        if k not in seen:
            new.append(dict(json.loads(json.dumps(DEFAULT_BEND)), key=k))
    for b in new:
        for dk, dv in DEFAULT_BEND.items():
            b.setdefault(dk, json.loads(json.dumps(dv)))
    project["bends"] = new


def _centroid(geom, roles):
    glyphs = []
    for e in geom["entities"]:
        if roles.get(e["layer"], default_role(e["layer"])) == "cut":
            glyphs.extend(entity_glyph(e))
    if glyphs:
        b = bbox_of(glyphs)
        return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    return (0.0, 0.0)


CORNER_COS = math.cos(math.radians(15))     # path direction changes above 15 deg make the laser slow down


def _setting(settings, key):
    """Positive speed / non-negative acceleration from the settings, else the default."""
    v = _num(settings.get(key))
    ok = v is not None and (v >= 0 if key.endswith("accel") or key == "bend_delay" else v > 0)
    return v if ok else DEFAULT_SETTINGS[key]


def _move_time(length, speed, accel):
    """Seconds to move `length` mm from rest to rest: accelerate to `speed`, cruise, brake."""
    if length <= 0:
        return 0.0
    if accel <= 0:
        return length / speed
    if length >= speed * speed / accel:
        return length / speed + speed / accel
    return 2.0 * math.sqrt(length / accel)          # too short to reach full speed


def g_tangents(g):
    """Unit travel direction at the start and at the end of a glyph."""
    if g[0] == "line":
        L = dist(g[1], g[2]) or 1.0
        d = ((g[2][0] - g[1][0]) / L, (g[2][1] - g[1][1]) / L)
        return d, d
    sg = 1.0 if g[4] >= g[3] else -1.0
    t = lambda a: (-sg * math.sin(a), sg * math.cos(a))
    return t(g[3]), t(g[4])


def cut_run_lengths(chain):
    """Lengths of the stretches of a cut path the laser can run without stopping at a corner."""
    runs, cur, prev = [], 0.0, None
    for g in chain:
        t0, t1 = g_tangents(g)
        if prev is not None and prev[0] * t0[0] + prev[1] * t0[1] < CORNER_COS:
            runs.append(cur)
            cur = 0.0
        cur += g_length(g)
        prev = t1
    runs.append(cur)
    return runs


def line_crossings(o, d, glyphs):
    """Parameters t where the line o + t*d (d unit length) crosses the glyphs. Tangent touches are skipped."""
    ts = []
    for g in glyphs:
        if g[0] == "line":
            e = (g[2][0] - g[1][0], g[2][1] - g[1][1])
            den = d[0] * e[1] - d[1] * e[0]
            if abs(den) < 1e-12:
                continue
            w = (g[1][0] - o[0], g[1][1] - o[1])
            t = (w[0] * e[1] - w[1] * e[0]) / den
            sp = (w[0] * d[1] - w[1] * d[0]) / den
            if -1e-9 <= sp <= 1 + 1e-9:
                ts.append(t)
        else:
            c, r, a0, a1 = g[1], g[2], g[3], g[4]
            w = (o[0] - c[0], o[1] - c[1])
            bq = d[0] * w[0] + d[1] * w[1]
            disc = bq * bq - (w[0] * w[0] + w[1] * w[1] - r * r)
            if disc <= 1e-12:
                continue
            sq = math.sqrt(disc)
            lo, sweep = min(a0, a1), abs(a1 - a0)
            for t in (-bq - sq, -bq + sq):
                ang = math.atan2(o[1] + t * d[1] - c[1], o[0] + t * d[0] - c[0])
                if (ang - lo) % (2 * math.pi) <= sweep + 1e-9:
                    ts.append(t)
    return ts


def material_span(o, d, t_mid, outline):
    """(t0, t1): where the line o + t*d leaves the material on each side of t_mid, or None if t_mid is not inside."""
    ts = line_crossings(o, d, outline)
    if sum(1 for t in ts if t > t_mid) % 2 == 0:
        return None
    after = [t for t in ts if t > t_mid]
    before = [t for t in ts if t < t_mid]
    if not after or not before:
        return None
    return max(before), min(after)


def outer_outline(chains):
    """Glyphs of the biggest closed cut path (the material's outer edge), or None."""
    best, area = None, -1.0
    for chain, closed in chains:
        if not closed or not chain:
            continue
        bb = bbox_of(chain)
        a = (bb[2] - bb[0]) * (bb[3] - bb[1])
        if a > area:
            best, area = chain, a
    return best


def plan_bend(bend, line, centroid, settings, geom_layer="", outline=None):
    p = {"key": bend["key"], "include": bool(bend.get("include", True)), "warnings": [], "error": None}
    a, b = tuple(line["a"]), tuple(line["b"])
    length = dist(a, b)
    p.update(length=length, a=list(a), b=list(b))
    if length < 1e-6:
        p["error"] = "bend line has zero length"
        return p
    d = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    nrm = (-d[1], d[0])
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    side = (mid[0] - centroid[0]) * nrm[0] + (mid[1] - centroid[1]) * nrm[1]
    sign = 1.0 if side >= 0 else -1.0       # default: flange is the side away from the part centre
    if bend.get("flange_flip") and not bend.get("split"):      # a split bend has no flange: both sides bend up
        sign = -sign
    fd = (nrm[0] * sign, nrm[1] * sign)
    p["flange_dir"] = list(fd)
    if "DOWN" in geom_layer.upper():
        p["warnings"].append("down bend: flip the part for this bend")

    angle = _num(bend.get("angle")) or 0.0
    radius = _num(bend.get("radius")) or 0.0
    split = bool(bend.get("split"))
    calc_angle = angle / 2.0 if split else angle        # a split bend is two bends of half the angle
    p.update(angle=angle, radius=radius, split=split, half_angle=calc_angle if split else None)
    width = _num(bend.get("width_override")) or length
    lines_over = _num(bend.get("lines_override"), int)
    try:
        calc = call_calculator(width, calc_angle, radius, lines_over)
    except Exception as exc:                            # calculator rejected the inputs
        p["error"] = "bend_calculator: %s" % exc
        return p
    p["warnings"].extend(calc["notes"])
    p["calc"] = {k: calc[k] for k in ("passes", "lines", "spacing", "pass_offset", "width_used")}
    if calc["defaults"]:
        p["calc"]["defaults"] = calc["defaults"]

    passes = _num(bend.get("passes_override"), int) or calc["passes"]
    n_lines = lines_over or calc["lines"]
    spacing = _num(bend.get("spacing_override"))
    spacing = calc["spacing"] if spacing is None else spacing
    pass_offset = _num(bend.get("pass_offset_override"))
    pass_offset = calc["pass_offset"] if pass_offset is None else pass_offset
    passes, n_lines = max(1, passes), max(1, n_lines)
    gap = _num(bend.get("split_gap_override"))
    gap = spacing if gap is None else max(0.0, gap)
    per_half = n_lines                                   # lines per half (== n_lines unless split)
    if split:
        n_lines = 2 * per_half
    if n_lines > 1 and spacing <= 0:
        p["warnings"].append("%d lines with spacing 0: set a spacing" % n_lines)
    if angle > 90.0 * (2 if split else 1):
        p["warnings"].append("angle above %d deg" % (180 if split else 90))
    elif split and calc_angle > 90.0:
        p["warnings"].append("half angle above 90 deg")

    if split:
        offsets, drifts, order = split_layout(per_half, spacing, gap, settings)
    else:
        offsets = [((n_lines - 1) / 2.0 - pos) * spacing for pos in range(n_lines)]   # position 0 = nearest the flange
        drifts = [-1] * n_lines
        order = list(range(n_lines))
        if bend.get("line_order", "away") == "toward":
            order.reverse()
    ext = float(settings.get("extension", 5.0))

    # where each line (pos, pass) starts and ends along the bend direction: the DXF line, or the material
    spans, missed = [], 0
    for pos in range(n_lines):
        row = []
        for k in range(passes):
            sp = None
            if outline:
                u = offsets[pos] + drifts[pos] * k * pass_offset
                sp = material_span((a[0] + fd[0] * u, a[1] + fd[1] * u), d, length / 2.0, outline)
                missed += sp is None
            row.append(sp or (0.0, length))
        spans.append(row)
    if missed:
        p["warnings"].append("%d of %d passes miss the outline, DXF length used"
                             % (missed, passes * n_lines))
    lens = [t1 - t0 + 2 * ext for row in spans for t0, t1 in row]
    scale = float(settings.get("unit_scale", 1.0) or 1.0)
    bs, ba, dly = _setting(settings, "bend_speed"), _setting(settings, "bend_accel"), _setting(settings, "bend_delay")
    p.update(passes=passes, n_lines=n_lines, lines_per_half=per_half if split else None, split_gap=gap if split else None,
             offsets=offsets, drifts=drifts, spacing=spacing, pass_offset=pass_offset, order=order,
             extension=ext, width_used=calc["width_used"], elements=passes * n_lines, laser_length=sum(lens),
             line_len_min=min(lens), line_len_max=max(lens), precise=bool(outline),
             spans=spans if outline else None,
             time_pass=_move_time(sum(lens) / len(lens) * scale, bs, ba),
             time_bend=sum(_move_time(L * scale, bs, ba) + dly for L in lens))
    p["lines"] = []
    for rank, pos in enumerate(order):
        u = offsets[pos]
        t0, t1 = spans[pos][0]
        la = (a[0] + fd[0] * u + d[0] * (t0 - ext), a[1] + fd[1] * u + d[1] * (t0 - ext))
        lb = (a[0] + fd[0] * u + d[0] * (t1 + ext), a[1] + fd[1] * u + d[1] * (t1 + ext))
        ln = {"pos": pos, "rank": rank + 1, "u": u, "drift": drifts[pos], "a": list(la), "b": list(lb)}
        if split:
            ln["half"] = "flange" if pos < per_half else "far"
            ln["half_line"] = pos + 1 if pos < per_half else 2 * per_half - pos      # 1 = outermost of its half
        p["lines"].append(ln)
    return p


def split_layout(n, spacing, gap, settings):
    """Line layout of a split bend with `n` lines per half. Positions 0..n-1 are the flange-side half
    (0 = outermost), positions n..2n-1 the far half (2n-1 = outermost). Returns (offsets, drifts, order):
    offset of every position from the DXF line (mm, + = toward the flange), the direction a line drifts with
    every extra pass (+1 / -1 along the flange direction, always inward), and the order the lines are made in.
    Inside a half the lines always run outside -> in."""
    offsets = [gap / 2.0 + (n - 1 - pos) * spacing for pos in range(n)] + \
              [-(gap / 2.0 + (pos - n) * spacing) for pos in range(n, 2 * n)]
    drifts = [-1] * n + [1] * n
    half_a = list(range(n))                              # outside -> in
    half_b = list(range(2 * n - 1, n - 1, -1))
    if settings.get("split_first") == "far":
        half_a, half_b = half_b, half_a
    if settings.get("split_mode") == "alternate":
        order = [pos for pair in zip(half_a, half_b) for pos in pair]
    else:
        order = half_a + half_b
    return offsets, drifts, order


def plan_groups(plans, bends, settings):
    """Execution plan for the laser: a list of groups, one .chf group each.
    Bends that share a `group` number are one group whose lines are made in cyclic order
    (line 1 of every bend, then line 2 of every bend, ...). Every line is made completely,
    all of its passes in a row, before the laser moves on. Other bends are a group of their own.
    Each group: {"group": number|None, "bends": [plan indices], "seq": [[bend, line pos, pass, reversed], ...]}
    `reversed` means the laser runs from the DXF line's end to its start (alternate-direction setting)."""
    groups, by_num = [], {}
    for i, p in enumerate(plans):
        if not (p["include"] and not p["error"]):
            continue
        num = _num(bends[i].get("group"), int)
        if num is None or num <= 0:
            groups.append({"group": None, "bends": [i]})
        else:
            if num not in by_num:
                by_num[num] = {"group": num, "bends": []}
                groups.append(by_num[num])
            by_num[num]["bends"].append(i)
    alt = bool(settings.get("alternate_direction"))
    for gi, gr in enumerate(groups):
        items = []
        for r in range(max(plans[i]["n_lines"] for i in gr["bends"])):
            for i in gr["bends"]:
                if r < plans[i]["n_lines"]:
                    items.extend((i, plans[i]["order"][r], k) for k in range(plans[i]["passes"]))
        gr["seq"] = [[i, pos, k, int(alt and n % 2 == 1)] for n, (i, pos, k) in enumerate(items)]
        for i in gr["bends"]:
            plans[i]["group_index"], plans[i]["group"] = gi, gr["group"]
    return groups


def group_elements(plans, group):
    """All laser passes of one group as [(a, b), ...] in execution order."""
    out = []
    for i, pos, k, rev in group["seq"]:
        p = plans[i]
        a, b, length = p["a"], p["b"], p["length"]
        d = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        fd, ext = p["flange_dir"], p["extension"]
        u = p["offsets"][pos] + p["drifts"][pos] * k * p["pass_offset"]   # passes drift away from the flange (split: inward)
        t0, t1 = p["spans"][pos][k] if p.get("spans") else (0.0, length)
        e = ((a[0] + fd[0] * u + d[0] * (t0 - ext), a[1] + fd[1] * u + d[1] * (t0 - ext)),
             (a[0] + fd[0] * u + d[0] * (t1 + ext), a[1] + fd[1] * u + d[1] * (t1 + ext)))
        out.append((e[1], e[0]) if rev else e)
    return out


def estimate_time(chains, plans, groups, settings):
    """Seconds for cutting, bending (passes + delays) and laser-off travel, in the exported order."""
    scale = float(settings.get("unit_scale", 1.0) or 1.0)
    cs, ca = _setting(settings, "cut_speed"), _setting(settings, "cut_accel")
    ts, ta = _setting(settings, "travel_speed"), _setting(settings, "travel_accel")
    t_cut = sum(_move_time(r * scale, cs, ca) for chain, _closed in chains for r in cut_run_lengths(chain))
    t_bend = sum(p["time_bend"] for g in groups for i in g["bends"] for p in [plans[i]])
    state = {"pos": None, "travel": 0.0}

    def go(start, end):                                  # laser-off move to `start`, then the path ends at `end`
        if state["pos"] is not None:
            state["travel"] += _move_time(dist(state["pos"], start) * scale, ts, ta)
        state["pos"] = end

    for chain, _closed in chains:
        go(g_ends(chain[0])[0], g_ends(chain[-1])[1])
    for g in groups:
        for a, b in group_elements(plans, g):
            go(a, b)
    t_travel = state["travel"]
    return {"cut": t_cut, "bend": t_bend, "travel": t_travel, "total": t_cut + t_bend + t_travel}


def plan_project(project):
    geom = get_geometry(project)
    settings = ensure_settings(project, geom)
    roles = settings["layer_roles"]
    lines = bend_lines(geom, roles)
    sync_bends(project, lines)
    by_key = {l["key"]: l for l in lines}
    centroid = _centroid(geom, roles)
    chains = cut_chains(geom, roles)
    outline = outer_outline(chains) if settings.get("precise_length") else None
    plans = [plan_bend(b, by_key[b["key"]], centroid, settings, by_key[b["key"]]["layer"], outline)
             for b in project["bends"]]
    warnings_ = []
    if settings.get("precise_length") and outline is None:
        warnings_.append("precise length needs a closed cut outline, using DXF line lengths")
    if geom["skipped"]:
        warnings_.append("ignored DXF entities: " + ", ".join("%s x%d" % kv for kv in geom["skipped"].items()))
    open_n = sum(1 for c in chains if not c[1])
    if open_n:
        warnings_.append("%d cut path(s) are not closed" % open_n)
    if not chains:
        warnings_.append("no cut geometry, check the layers")
    xs, ys = [], []
    for e in geom["entities"]:
        for g in entity_glyph(e):
            b = g_bbox(g)
            xs += [b[0], b[2]]
            ys += [b[1], b[3]]
    ok = [p for p in plans if p["include"] and not p["error"]]
    groups = plan_groups(plans, project["bends"], settings)
    est = estimate_time(chains, plans, groups, settings)
    if ok:
        bs, ba = _setting(settings, "bend_speed"), _setting(settings, "bend_accel")
        scale = float(settings.get("unit_scale", 1.0) or 1.0)
        ramp = bs * bs / (2 * ba) if ba > 0 else 0.0
        if settings.get("extension", 0) * scale < ramp - 1e-9:
            warnings_.append("extension %.1f mm is under the %.1f mm needed to reach %g mm/s: speed not constant"
                             % (settings.get("extension", 0) * scale, ramp, bs))
    summary = {"cut_paths": len(chains), "bends": len(plans), "included": len(ok),
               "passes": sum(p["elements"] for p in ok),
               "laser_length": sum(p["laser_length"] for p in ok), "time": est}
    return {"geometry": {"entities": geom["entities"], "layers": geom["layers"],
                         "bbox": [min(xs), min(ys), max(xs), max(ys)] if xs else [0, 0, 1, 1]},
            "bends": plans, "groups": groups, "bend_settings": project["bends"], "layer_roles": roles,
            "warnings": warnings_, "summary": summary}


# --------------------------------------------------------------------------------------
# .chf writer
# --------------------------------------------------------------------------------------
CRAFTS_BLOCK = ["<Crafts>", "-1", "0.0", "<PWM Control>", "1", "0", "0", "<End PWM Control>", "0.0", "0.0",
                "<GuideCurve Para>", "0", "90.000000", "2.000000", "1.000000", "0", "0", "90.000000",
                "2.000000", "1.000000", "<End GuideCurve Para>", "<coolPos Para>", "0", "<End coolPos Para>",
                "<End Crafts>"]


def _elem_info(glyphs):
    bb = bbox_of(glyphs)
    return {"length": sum(g_length(g) for g in glyphs), "bmin": (bb[0], bb[1]), "bmax": (bb[2], bb[3]),
            "start": g_ends(glyphs[0])[0], "end": g_ends(glyphs[-1])[1]}


def _write_elem(out, glyphs, layer, info):
    out += ["0.010000", "<Glyphs>", f6(info["length"]), pt(info["bmin"]), pt(info["bmax"]),
            pt(info["start"]), pt(info["end"]), str(len(glyphs))]
    for i, g in enumerate(glyphs, 1):
        out += ["####Gly: %d" % i, "1"]
        if g[0] == "line":
            out += ["2", pt(g[1]), pt(g[2]), "0"]
        else:
            out += ["3", pt(g[1]), f6(g[2]), f6(g[3]), f6(g[4])]
    garbage = struct.unpack(">I", struct.pack(">d", info["length"])[:4])[0]   # unused by the reader; mimics the samples
    out += [str(garbage), "0", "<Vision Feature>", "0", "<End Vision Feature>", "<End Glyphs>",
            str(layer), "1"] + CRAFTS_BLOCK


def build_chf(project, plan=None):
    """Return (chf_text, summary). Raises ValueError if an included bend has an error."""
    plan = plan or plan_project(project)
    geom = get_geometry(project)
    settings = project["settings"]
    scale = float(settings.get("unit_scale", 1.0) or 1.0)
    roles = settings["layer_roles"]

    chains = cut_chains(geom, roles)
    bad = [p for p in plan["bends"] if p["include"] and p["error"]]
    if bad:
        raise ValueError("fix bend errors first: " + "; ".join(p["error"] for p in bad))

    def sc(g):
        if scale == 1.0:
            return g
        if g[0] == "line":
            return ("line", (g[1][0] * scale, g[1][1] * scale), (g[2][0] * scale, g[2][1] * scale))
        return ("arc", (g[1][0] * scale, g[1][1] * scale), g[2] * scale, g[3], g[4])

    chains = [([sc(g) for g in c], closed) for c, closed in chains]
    # translate so the lower-left corner of the cut geometry sits at the configured offset
    if chains:
        bb = bbox_of([g for c, _ in chains for g in c])
    else:
        bb = (0.0, 0.0, 0.0, 0.0)
    dx, dy = float(settings.get("offset_x", 0)) - bb[0], float(settings.get("offset_y", 0)) - bb[1]

    graphs = []     # each: list of text lines
    for chain, _closed in chains:
        gl = [g_shift(g, dx, dy) for g in chain]
        if settings.get("arcs_as_polyline"):
            gl = [s for g in gl for s in g_polyline(g)]
        out = ["8"]
        _write_elem(out, gl, CUT_LAYER_INDEX, _elem_info(gl))
        graphs.append(out)

    n_elems = 0
    for group in plan["groups"]:
        seq = group_elements(plan["bends"], group)
        elems = []
        for a, b in seq:
            g = [("line", (a[0] * scale + dx, a[1] * scale + dy), (b[0] * scale + dx, b[1] * scale + dy))]
            elems.append((g, _elem_info(g)))
        all_pts = [q for _, i in elems for q in (i["bmin"], i["bmax"])]
        out = ["9", f6(sum(i["length"] for _, i in elems)),
               pt((min(q[0] for q in all_pts), min(q[1] for q in all_pts))),
               pt((max(q[0] for q in all_pts), max(q[1] for q in all_pts))),
               pt(elems[0][1]["start"]), pt(elems[-1][1]["end"]), str(len(elems))]
        for j, (g, info) in enumerate(elems, 1):
            out.append("####Group elem NO:%d" % j)
            _write_elem(out, g, BEND_LAYER_INDEX, info)
        out += [str(BEND_LAYER_INDEX), "1"]
        graphs.append(out)
        n_elems += len(elems)

    lines = ["scFlie", "9", "<Begin Graphs>", str(len(graphs))]
    for k, g in enumerate(graphs, 1):
        lines.append("####graph NO:%d" % k)
        lines.extend(g)
    lines += ["<End Graphs>", "<Begin Vision>", "0", "<End Vision>", "0", "0.0",
              "0.000000,0.000000", "0.000000,0.000000", "eof", ""]
    summary = {"graphs": len(graphs), "cut_paths": len(chains), "bend_groups": len(graphs) - len(chains),
               "bend_elements": n_elems, "offset": [dx, dy]}
    return "\r\n".join(lines), summary


# --------------------------------------------------------------------------------------
# .chf reader (used by --selftest to check files; understands what this app and the samples contain)
# --------------------------------------------------------------------------------------
def read_chf(text):
    L = text.replace("\r\n", "\n").split("\n")
    pos = [0]

    def nxt():
        v = L[pos[0]]
        pos[0] += 1
        return v

    def peek():
        return L[pos[0]] if pos[0] < len(L) else None

    def xy(s):
        a, b = s.split(",")
        return (float(a), float(b))

    if nxt() != "scFlie":
        raise ValueError("not a chf file")
    version = int(nxt())
    if nxt() != "<Begin Graphs>":
        raise ValueError("missing <Begin Graphs>")
    n = int(nxt())

    def read_elem():
        nxt()                                   # 0.010000
        if nxt() != "<Glyphs>":
            raise ValueError("expected <Glyphs> at line %d" % pos[0])
        e = {"length": float(nxt()), "bmin": xy(nxt()), "bmax": xy(nxt()), "start": xy(nxt()), "end": xy(nxt()),
             "glyphs": []}
        ng = int(nxt())
        for _ in range(ng):
            if not nxt().startswith("####Gly"):
                raise ValueError("expected ####Gly at line %d" % pos[0])
            d, typ = int(nxt()), int(nxt())
            if typ == 2:
                g = {"type": 2, "dir": d, "p0": xy(nxt()), "p1": xy(nxt())}
                nxt()
            elif typ == 3:
                g = {"type": 3, "dir": d, "c": xy(nxt()), "r": float(nxt()), "s": float(nxt()), "e": float(nxt())}
            elif typ == 6:
                closed, cnt = int(nxt()), int(nxt())
                g = {"type": 6, "dir": d, "closed": closed, "pts": [], "bulges": []}
                for _ in range(cnt):
                    g["pts"].append(xy(nxt()))
                    g["bulges"].append(float(nxt()))
            else:                               # other glyph types (text curves): skip to next marker
                g = {"type": typ, "dir": d}
                while not (peek().startswith("####Gly") or peek() == "<Vision Feature>"):
                    nxt()
                if peek() == "<Vision Feature>":
                    pos[0] -= 2                 # give back the two trailing ints
            e["glyphs"].append(g)
        nxt()
        nxt()                                   # two ints after the glyphs
        while nxt() != "<End Glyphs>":
            pass
        e["layer"] = int(nxt())
        e["flag"] = int(nxt())
        while nxt() != "<End Crafts>":
            pass
        return e

    graphs = []
    for _ in range(n):
        head = nxt()
        if not head.startswith("####graph"):
            raise ValueError("expected ####graph at line %d, got %r" % (pos[0], head))
        typ = int(nxt())
        g = {"type": typ, "elems": []}
        if typ == 8:
            g["elems"].append(read_elem())
        elif typ == 9:
            g["length"] = float(nxt())
            g["bmin"], g["bmax"], g["pa"], g["pb"] = xy(nxt()), xy(nxt()), xy(nxt()), xy(nxt())
            cnt = int(nxt())
            for _ in range(cnt):
                if not nxt().startswith("####Group elem"):
                    raise ValueError("expected group element at line %d" % pos[0])
                g["elems"].append(read_elem())
            g["trailer"] = (int(nxt()), int(nxt()))
        else:                                   # text graphs etc.: skip
            while peek() is not None and not peek().startswith("####graph") and peek() != "<End Graphs>":
                nxt()
        graphs.append(g)
    return {"version": version, "graphs": graphs}


# --------------------------------------------------------------------------------------
# project helpers
# --------------------------------------------------------------------------------------
def safe_name(name):
    s = re.sub(r"[^A-Za-z0-9 _.\-]", "_", name or "project").strip(" .")
    return s or "project"


def new_project(name, text):
    project = {"version": 1, "name": Path(name).stem, "dxf_name": name, "dxf_text": text,
               "settings": json.loads(json.dumps(DEFAULT_SETTINGS)), "bends": []}
    parse_dxf(text)             # validate early
    return project


def list_dxf():
    return sorted(p.name for p in DXF_DIR.glob("*.dxf")) if DXF_DIR.is_dir() else []


def list_projects():
    return sorted(p.stem for p in PROJECT_DIR.glob("*.lfproj")) if PROJECT_DIR.is_dir() else []


def read_text_file(path):
    raw = Path(path).read_bytes()
    for enc in ("utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


# --------------------------------------------------------------------------------------
# measured results
# --------------------------------------------------------------------------------------
_meas_lock = threading.Lock()
MEAS_COLUMNS = ["recorded", "project", "material", "bend", "target_angle", "measured_angle", "error", "radius",
                "width_mm", "width_used_mm", "lines", "passes_per_line", "total_passes", "line_spacing",
                "pass_offset", "calc_lines", "calc_passes_per_line", "calc_spacing", "line_len_min", "line_len_max",
                "laser_length_mm", "extension", "precise_length", "alternate_direction", "line_order",
                "flange_flip", "split", "half_angle", "lines_per_half", "split_gap", "split_mode", "split_first",
                "group", "group_bends", "bend_speed", "bend_accel", "bend_delay", "est_bend_time_s",
                "overrides", "note", "id"]


def bend_record(project, plan, i):
    """Everything known about bend `i` (0-based) at the moment, with its measured angle, as one flat-ish dict."""
    b, p, st = project["bends"][i], plan["bends"][i], project["settings"]
    if p.get("error") or not p.get("passes"):
        raise ValueError("bend %d has an error, fix it before saving a measurement" % (i + 1))
    measured = _num(b.get("measured_angle"))
    if measured is None:
        raise ValueError("enter the measured angle for bend %d first" % (i + 1))
    if not -180.0 <= measured <= 180.0:
        raise ValueError("measured angle must be between -180 and 180 degrees")
    members = plan["groups"][p["group_index"]]["bends"] if "group_index" in p else [i]
    calc = p.get("calc", {})
    rec = {
        "project": project.get("name", ""), "dxf": project.get("dxf_name", ""),
        "material": st.get("material", ""), "bend": i + 1, "bend_key": b["key"],
        "target_angle": p["angle"], "measured_angle": measured, "error": round(measured - p["angle"], 6),
        "radius": p["radius"], "width_mm": p["length"], "width_used_mm": p["width_used"],
        "lines": p["n_lines"], "passes_per_line": p["passes"], "total_passes": p["elements"],
        "line_spacing": p["spacing"], "pass_offset": p["pass_offset"],
        "calc_lines": calc.get("lines"), "calc_passes_per_line": calc.get("passes"), "calc_spacing": calc.get("spacing"),
        "line_len_min": p["line_len_min"], "line_len_max": p["line_len_max"], "laser_length_mm": p["laser_length"],
        "extension": p["extension"], "precise_length": bool(p["precise"]),
        "alternate_direction": bool(st.get("alternate_direction")), "line_order": b.get("line_order", "away"),
        "flange_flip": bool(b.get("flange_flip") and not p.get("split")), "group": p.get("group"), "group_bends": [m + 1 for m in members],
        "bend_speed": _setting(st, "bend_speed"), "bend_accel": _setting(st, "bend_accel"),
        "bend_delay": _setting(st, "bend_delay"), "est_bend_time_s": p["time_bend"],
        "overrides": {k: b[k] for k in ("width_override", "passes_override", "lines_override", "spacing_override",
                                         "pass_offset_override", "split_gap_override") if b.get(k) is not None},
        "note": str(b.get("measured_note") or ""),
    }
    if p.get("split"):      # target/measured angle are the TOTAL bend (the two halves added up), "lines" counts both halves
        rec.update(split=True, half_angle=p["half_angle"], lines_per_half=p["lines_per_half"], split_gap=p["split_gap"],
                   split_mode=st.get("split_mode", "separate"), split_first=st.get("split_first", "flange"))
    # same id = same run: re-saving corrects it, any change to the process makes a new record
    sig = {k: rec[k] for k in rec if k not in ("measured_angle", "error", "note", "bend_key", "est_bend_time_s")}
    rec["id"] = hashlib.sha1(json.dumps(sig, sort_keys=True).encode()).hexdigest()[:12]
    return rec


def load_measurements():
    try:
        return json.loads(MEAS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def save_measurements(project, indices=None, plan=None):
    """Upsert records for the given bends (default: every bend with a measured angle). Returns (records, saved)."""
    plan = plan or plan_project(project)
    if indices is None:
        indices = [i for i, b in enumerate(project["bends"]) if _num(b.get("measured_angle")) is not None]
    new = [bend_record(project, plan, i) for i in indices]
    with _meas_lock:
        records = load_measurements()
        for rec in new:
            for j, old in enumerate(records):
                if old.get("id") == rec["id"]:
                    rec["recorded"] = old.get("recorded", rec.get("recorded"))
                    records[j] = rec
                    break
            else:
                rec["recorded"] = time.strftime("%Y-%m-%d %H:%M:%S")
                records.append(rec)
        if new:
            MEAS_DIR.mkdir(exist_ok=True)
            tmp = MEAS_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(records, indent=1), encoding="utf-8")
            tmp.replace(MEAS_FILE)
    return records, new


def measurements_csv(records):
    def cell(v):
        if isinstance(v, (dict, list)):
            v = json.dumps(v)
        v = "" if v is None else str(v)
        return '"%s"' % v.replace('"', '""') if any(c in v for c in ',"\n') else v
    rows = [",".join(MEAS_COLUMNS)] + [",".join(cell(r.get(c)) for c in MEAS_COLUMNS) for r in records]
    return "\r\n".join(rows) + "\r\n"


# --------------------------------------------------------------------------------------
# HTTP server
# --------------------------------------------------------------------------------------
PRELOAD = {"path": None}


class Handler(BaseHTTPRequestHandler):
    server_version = "LaserFormingApp/1.0"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj))

    def do_GET(self):
        try:
            if self.path in ("/", "/index.html"):
                self._send(200, INDEX_HTML, "text/html")
            elif self.path == "/api/startup":
                pre = None
                if PRELOAD["path"]:
                    pre = new_project(Path(PRELOAD["path"]).name, read_text_file(PRELOAD["path"]))
                self._json({"dxf_files": list_dxf(), "projects": list_projects(), "preload": pre,
                            "measurements": len(load_measurements())})
            else:
                self._send(404, "not found", "text/plain")
        except Exception as exc:
            self._json({"error": str(exc)}, 500)

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(n) or b"{}")
            route = self.path
            if route == "/api/open-dxf":
                if body.get("file"):
                    if body["file"] not in list_dxf():
                        raise ValueError("unknown file")
                    name, text = body["file"], read_text_file(DXF_DIR / body["file"])
                else:
                    name, text = body.get("name", "part.dxf"), body.get("text", "")
                self._json({"project": new_project(name, text)})
            elif route == "/api/plan":
                project = body["project"]
                self._json(plan_project(project) | {"project_bends": project["bends"]})
            elif route == "/api/export-chf":
                project = body["project"]
                plan = plan_project(project)
                text, summary = build_chf(project, plan)
                fname = safe_name(project.get("name")) + ".chf"
                EXPORT_DIR.mkdir(exist_ok=True)
                (EXPORT_DIR / fname).write_bytes(text.encode("ascii", "replace"))
                self._json({"filename": fname, "text": text, "saved_to": str(EXPORT_DIR / fname),
                            "summary": summary})
            elif route == "/api/save-project":
                project = body["project"]
                PROJECT_DIR.mkdir(exist_ok=True)
                name = safe_name(body.get("name") or project.get("name"))
                project["name"] = name
                (PROJECT_DIR / (name + ".lfproj")).write_text(json.dumps(project), encoding="utf-8")
                logged, count = 0, None
                if any(_num(b.get("measured_angle")) is not None for b in project.get("bends", [])):
                    recs, new = save_measurements(project)          # keep the data log in step with the project
                    logged, count = len(new), len(recs)
                self._json({"saved_to": str(PROJECT_DIR / (name + ".lfproj")), "projects": list_projects(),
                            "name": name, "logged": logged, "measurements": count})
            elif route == "/api/save-measurement":
                project = body["project"]
                recs, new = save_measurements(project, [int(body["index"])], plan_project(project))
                self._json({"record": new[0], "measurements": len(recs),
                            "project_count": sum(1 for r in recs if r.get("project") == project.get("name"))})
            elif route == "/api/measurements":
                recs = load_measurements()
                if body.get("format") == "csv":
                    self._json({"text": measurements_csv(recs), "count": len(recs), "filename": "measurements.csv"})
                else:
                    self._json({"text": json.dumps(recs, indent=1), "count": len(recs), "filename": "measurements.json"})
            elif route == "/api/load-project":
                name = body["name"]
                if name not in list_projects():
                    raise ValueError("unknown project")
                self._json({"project": json.loads((PROJECT_DIR / (name + ".lfproj")).read_text(encoding="utf-8"))})
            else:
                self._send(404, "not found", "text/plain")
        except DxfError as exc:
            self._json({"error": str(exc)}, 400)
        except Exception as exc:
            self._json({"error": "%s: %s" % (type(exc).__name__, exc)}, 400)


def lan_ip():
    """This machine's address on the local network, or None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sk:
            sk.connect(("10.255.255.255", 1))          # no packet is sent, this only picks the outgoing interface
            ip = sk.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


class Server(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR lets a second program share a port that is already in use; keep it off there
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True


def serve(port=DEFAULT_PORT, open_browser=True, host=DEFAULT_HOST):
    try:
        httpd = Server((host, port), Handler)
    except OSError as exc:
        raise SystemExit("Cannot listen on %s:%d (%s). Is the app already running? Close it, or pick another "
                         "port with  --port N." % (host, port, exc))
    port = httpd.server_address[1]
    url = "http://127.0.0.1:%d/" % port
    print("Laser forming app running (Ctrl+C to stop)")
    print("  this computer:  ", url)
    if host in ("0.0.0.0", ""):
        ip = lan_ip()
        print("  local network:  ", "http://%s:%d/" % (ip, port) if ip else "port %d (could not find this PC's address)" % port)
        print("  Anyone on the network can open it. Use  --host 127.0.0.1  to allow only this computer.")
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("stopped")


# --------------------------------------------------------------------------------------
# self test:  python laser_forming_app.py --selftest
# --------------------------------------------------------------------------------------
def selftest():
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    hexf = DXF_DIR / "basic hexagon cup.dxf"
    project = new_project(hexf.name, read_text_file(hexf))
    plan = plan_project(project)
    check(len(plan["bends"]) == 6, "hexagon cup: 6 bend lines")
    check(abs(plan["bends"][0]["length"] - 27.874) < 0.01, "bend length %.3f mm" % plan["bends"][0]["length"])
    chains = cut_chains(get_geometry(project), project["settings"]["layer_roles"])
    check(len(chains) == 1 and chains[0][1] and len(chains[0][0]) == 24, "cut outline: 1 closed loop of 24 glyphs (18 lines + 6 arcs)")
    for p in plan["bends"]:
        # flange must point away from the part centre
        mid = ((p["a"][0] + p["b"][0]) / 2, (p["a"][1] + p["b"][1]) / 2)
        check(mid[0] * p["flange_dir"][0] + mid[1] * p["flange_dir"][1] > 0, "flange points outward")
        break
    text, summ = build_chf(project, plan)
    back = read_chf(text)
    layers = [(g["type"], g["elems"][0]["layer"]) for g in back["graphs"]]
    check(layers[0] == (8, 0) and all(l == (9, 1) for l in layers[1:]), "layer indices: cut=0, bends=1 %s" % layers[:3])
    check(len(back["graphs"]) == 1 + 6, "graph count 7")
    g1 = back["graphs"][1]
    check(len(g1["elems"]) == plan["bends"][0]["elements"], "group has %d elements" % len(g1["elems"]))
    e = g1["elems"][0]
    check(abs(dist(e["start"], e["end"]) - (plan["bends"][0]["length"] + 10)) < 1e-4, "extended by 5 mm each end")
    cut = back["graphs"][0]["elems"][0]
    prev_end = None
    cont = True
    for g in cut["glyphs"]:
        if g["type"] == 2:
            s, en = g["p0"], g["p1"]
        else:
            s = (g["c"][0] + g["r"] * math.cos(g["s"]), g["c"][1] + g["r"] * math.sin(g["s"]))
            en = (g["c"][0] + g["r"] * math.cos(g["e"]), g["c"][1] + g["r"] * math.sin(g["e"]))
        if prev_end is not None and dist(prev_end, s) > 1e-4:
            cont = False
        prev_end = en
    check(cont and dist(prev_end, cut["start"]) < 1e-4, "cut outline is continuous and closed in the written file")

    # multi-line bend ordering (away from flange)
    p0 = plan_project(project)["bends"][0]
    check(p0["passes"] == 1 and p0["n_lines"] == p0["calc"]["lines"] > 1 and abs(p0["spacing"] - 0.01) < 1e-12,
          "calculator default: %d lines x %d pass, spacing %g mm" % (p0["n_lines"], p0["passes"], p0["spacing"]))
    project["bends"][0].update(lines_override=3, spacing_override=2.0, passes_override=3)
    p0 = plan_project(project)["bends"][0]
    us = [l["u"] for l in p0["lines"]]
    check(us == sorted(us, reverse=True) and us[0] > 0, "lines ordered away from flange: u=%s" % us)
    project["bends"][0].update(line_order="toward")
    p0 = plan_project(project)["bends"][0]
    check([l["u"] for l in p0["lines"]][0] < 0, "toward-flange order reversed")
    project["bends"][0].update(line_order="away")
    # bend groups: cyclic line order across bends, all passes of a line in a row
    project["bends"][1].update(lines_override=2, passes_override=2, spacing_override=2.0, group=1)
    project["bends"][0].update(passes_override=2, group=1)
    pl = plan_project(project)
    grp = pl["groups"][0]
    check(grp["bends"] == [0, 1] and len(pl["groups"]) == 5, "bends 1+2 share a group, the other 4 stay alone")
    check([(q[0], q[1], q[2]) for q in grp["seq"]] ==
          [(0, 0, 0), (0, 0, 1), (1, 0, 0), (1, 0, 1), (0, 1, 0), (0, 1, 1), (1, 1, 0), (1, 1, 1), (0, 2, 0), (0, 2, 1)],
          "cyclic order: line 1 of bend 1, line 1 of bend 2, line 2 of bend 1, ... passes never jump between bends")
    text2, summ2 = build_chf(project, pl)
    back2 = read_chf(text2)
    check(len(back2["graphs"]) == 1 + 5 and len(back2["graphs"][1]["elems"]) == 10 and summ2["bend_groups"] == 5,
          "grouped bends are ONE .chf group with %d elements" % len(back2["graphs"][1]["elems"]))
    el = group_elements(pl["bends"], grp)
    q1 = pl["bends"][1]
    check(dist(el[2][0], q1["a"]) < 5 + 2 * q1["spacing"] + 1e-6 and dist(el[0][0], pl["bends"][0]["a"]) < 5 + 3 * 2.0,
          "exported element 3 lies on bend 2")
    project["settings"]["alternate_direction"] = True
    pl = plan_project(project)
    grp = pl["groups"][0]
    el = group_elements(pl["bends"], grp)
    check([q[3] for q in grp["seq"][:4]] == [0, 1, 0, 1], "alternating direction flags run across the whole group")
    check(dist(el[0][0], el[1][1]) < 1e-9 + 2 * pl["bends"][0]["pass_offset"] and dist(el[0][0], el[1][0]) > pl["bends"][0]["length"],
          "alternate direction reverses every other exported element")
    project["settings"]["alternate_direction"] = False
    for b in project["bends"][:2]:
        b.update(group=None)

    # time estimate
    check(abs(_move_time(100, 20, 1000) - 5.02) < 1e-9 and abs(_move_time(0.1, 20, 1000) - 0.02) < 1e-9
          and abs(_move_time(100, 20, 0) - 5.0) < 1e-9, "trapezoid move time: cruise, short triangle, no accel")
    tm = plan["summary"]["time"]
    check(tm["cut"] > 0 and tm["bend"] > 0 and abs(tm["total"] - tm["cut"] - tm["bend"] - tm["travel"]) < 1e-9,
          "time estimate: cut %.1f s, bend %.1f s, travel %.1f s" % (tm["cut"], tm["bend"], tm["travel"]))
    pb = plan["bends"][0]
    check(abs(pb["time_bend"] - pb["elements"] * pb["time_pass"]) < 1e-9
          and abs(pb["time_pass"] - _move_time(pb["length"] + 10, project["settings"]["bend_speed"], project["settings"]["bend_accel"])) < 1e-9, "bend time = passes x pass time")
    ps = json.loads(json.dumps(project))
    ps["settings"].update(bend_speed=40.0, bend_delay=2.0, alternate_direction=False)
    pp = plan_project(ps)
    t2 = pp["summary"]["time"]
    check(abs(t2["bend"] - sum(q["elements"] * (_move_time(q["length"] + 10, 40, 1000) + 2.0)
                               for q in pp["bends"])) < 1e-6, "bend speed and delay settings change the bend time")
    ps["settings"]["alternate_direction"] = True
    t3 = plan_project(ps)["summary"]["time"]
    check(t3["travel"] < t2["travel"], "alternating direction cuts the travel time (%.1f -> %.1f s)" % (t2["travel"], t3["travel"]))
    ps["settings"].update(bend_speed=40.0, bend_accel=100.0, extension=5.0)
    check(any("not constant" in w for w in plan_project(ps)["warnings"]), "warns when the extension is shorter than the ramp")

    # precise bend length on a tapered part: trapezoid, bend line across the middle, 3 lines 20 mm apart
    def dxf_lines(items):
        out = ["0", "SECTION", "2", "ENTITIES"]
        for layer, (x0, y0), (x1, y1) in items:
            out += ["0", "LINE", "8", layer, "10", str(x0), "20", str(y0), "11", str(x1), "21", str(y1)]
        return "\n".join(out + ["0", "ENDSEC", "0", "EOF", ""])
    tp = [(0, 0), (100, 0), (80, 50), (20, 50)]
    tz = new_project("trapezoid.dxf", dxf_lines(
        [("CUT", tp[i], tp[(i + 1) % 4]) for i in range(4)] + [("BEND_LINES", (10, 25), (90, 25))]))
    tz["bends"] = []
    plan_project(tz)
    tz["bends"][0].update(lines_override=3, spacing_override=20.0, passes_override=1, angle=30.0)
    tz["settings"]["extension"] = 5.0
    pn = plan_project(tz)
    el = group_elements(pn["bends"], pn["groups"][0])
    check(all(abs(dist(a, b) - 90) < 1e-6 for a, b in el), "precise off: every line is the DXF length + extensions")
    tz["settings"]["precise_length"] = True
    pn = plan_project(tz)
    el = group_elements(pn["bends"], pn["groups"][0])
    lens = [round(dist(a, b) - 10, 6) for a, b in el]
    check(lens == [64.0, 80.0, 96.0], "precise on: lines cut to the tapered material %s" % lens)
    xs = sorted(round(min(a[0], b[0]), 6) for a, b in el)
    check(xs == [-3.0, 5.0, 13.0], "line ends sit 5 mm outside the cut edge: %s" % xs)
    pb = pn["bends"][0]
    check(abs(pb["line_len_min"] - 74.0) < 1e-6 and abs(pb["line_len_max"] - 106.0) < 1e-6, "length range reported")
    tz["settings"]["precise_length"] = False

    # split bends: two half-angle bends, lines outside -> in on each side of the DXF line
    tz["bends"][0].update(lines_override=3, spacing_override=2.0, passes_override=2, pass_offset_override=0.5,
                          angle=90.0, split=True)
    pn = plan_project(tz)
    ps = pn["bends"][0]
    check(ps["split"] and ps["half_angle"] == 45.0 and ps["n_lines"] == 6 and ps["lines_per_half"] == 3 and ps["elements"] == 12,
          "split bend: 3 lines per half, 6 lines, 12 passes, calculator asked for %s deg" % ps["half_angle"])
    ys = lambda pl: [round(l["u"], 6) for l in pl["lines"]]
    check(ys(ps) == [5, 3, 1, -5, -3, -1], "split, separate halves, flange first: outside -> in %s" % ys(ps))
    ao = [abs(ps["offsets"][pos]) for pos in ps["order"]]
    check(ao[0] > ao[1] > ao[2] and ao[3] > ao[4] > ao[5] and ps["order"] == [0, 1, 2, 5, 4, 3],
          "each half runs outside -> in")
    tz["settings"]["split_mode"] = "alternate"
    ps = plan_project(tz)["bends"][0]
    check(ps["order"] == [0, 5, 1, 4, 2, 3] and ys(ps) == [5, -5, 3, -3, 1, -1],
          "alternate halves, ends in the centre: %s" % ys(ps))
    tz["settings"]["split_first"] = "far"
    ps = plan_project(tz)["bends"][0]
    check(ps["order"] == [5, 0, 4, 1, 3, 2] and ys(ps) == [-5, 5, -3, 3, -1, 1], "alternate, far half first: %s" % ys(ps))
    tz["settings"]["split_mode"], tz["settings"]["split_first"] = "separate", "flange"
    pn = plan_project(tz)
    el = group_elements(pn["bends"], pn["groups"][0])
    yy = [round((a[1] + b[1]) / 2 - 25, 6) for a, b in el]
    check(yy == [5, 4.5, 3, 2.5, 1, 0.5, -5, -4.5, -3, -2.5, -1, -0.5],
          "all passes of a line in a row, passes drift toward the DXF line on both sides: %s" % yy)
    tz["bends"][0]["split_gap_override"] = 0.5
    ps = plan_project(tz)["bends"][0]
    check(ys(ps) == [4.25, 2.25, 0.25, -4.25, -2.25, -0.25], "gap override sets the two innermost lines %s" % ys(ps))
    tz["bends"][0]["split_gap_override"] = None
    fd0 = plan_project(tz)["bends"][0]["flange_dir"]
    tz["bends"][0]["flange_flip"] = True
    ps = plan_project(tz)["bends"][0]
    check(ps["flange_dir"] == fd0 and ys(ps) == [5, 3, 1, -5, -3, -1], "flange flip is ignored for a split bend")
    tz["bends"][0]["split"] = False
    check(plan_project(tz)["bends"][0]["flange_dir"] == [-fd0[0], -fd0[1]], "flange flip works again once unsplit")
    tz["bends"][0]["flange_flip"] = False
    ps = plan_project(tz)["bends"][0]
    check(not ps["split"] and ps["n_lines"] == 3 and ps["half_angle"] is None, "split off again: normal bend")
    tz["bends"][0].update(lines_override=None, spacing_override=None, passes_override=None, pass_offset_override=None)

    # measured results log (written to a temporary folder)
    import tempfile
    real_dir, real_file = MEAS_DIR, MEAS_FILE
    tmpd = Path(tempfile.mkdtemp())
    globals().update(MEAS_DIR=tmpd, MEAS_FILE=tmpd / "m.json")
    try:
        hp = new_project(hexf.name, read_text_file(hexf))
        plan_project(hp)
        hp["bends"][0].update(measured_angle=84.5, measured_note="first run")
        recs, new = save_measurements(hp, [0])
        r0 = new[0]
        check(len(recs) == 1 and abs(r0["error"] + 5.5) < 1e-9 and r0["lines"] == 71 and r0["target_angle"] == 90.0
              and r0["material"] and r0["line_spacing"] == 0.01 and r0["bend_speed"] > 0,
              "measurement record holds target, measured, error and the bend data")
        hp["bends"][0]["measured_note"] = "typo fixed"
        hp["bends"][0]["measured_angle"] = 85.0
        recs, _ = save_measurements(hp)
        check(len(recs) == 1 and recs[0]["measured_angle"] == 85.0 and recs[0]["note"] == "typo fixed"
              and recs[0]["recorded"] == r0["recorded"], "re-saving the same run updates its record")
        hp["settings"]["bend_speed"] = 30.0
        recs, _ = save_measurements(hp)
        check(len(recs) == 2 and recs[0]["id"] != recs[1]["id"], "changing a process setting adds a new record")
        check(len(load_measurements()) == 2, "records persist on disk")
        hp["bends"][0].update(split=True, measured_angle=88.0)
        recs3, new = save_measurements(hp, [0])
        check(len(recs3) == 3 and new[0]["split"] and new[0]["half_angle"] == 45.0 and new[0]["target_angle"] == 90.0
              and new[0]["lines"] == 2 * new[0]["lines_per_half"], "split bend measurement records the halves")
        hp["bends"][0]["split"] = False
        try:
            save_measurements(hp, [1])
            check(False, "bend without a measured angle is refused")
        except ValueError:
            check(True, "bend without a measured angle is refused")
        csv_text = measurements_csv(recs)
        check(len(csv_text.strip().split("\r\n")) == 3 and csv_text.startswith("recorded,project,"), "CSV export")
    finally:
        globals().update(MEAS_DIR=real_dir, MEAS_FILE=real_file)

    # real sample files
    for name in ("1mm SS bend process calibration test.chf", "1mm SS bend test coupon.chf"):
        f = HERE.parent / "laser_forming" / name
        if f.exists():
            r = read_chf(f.read_bytes().decode("latin-1"))
            check(len(r["graphs"]) > 0, "read sample %s: %d graphs" % (name, len(r["graphs"])))

    # adapter variants
    for res in (3, (4, 1.5), (4, 1.5, 0.02), {"passes": 5, "lines": 3, "spacing": 2, "pass_offset": 0.03}):
        n = _normalize(res)
        check("passes" in n, "adapter normalizes %r -> %s" % (res, n))
    print("ALL PASSED" if ok else "SOME CHECKS FAILED")
    return ok


# --------------------------------------------------------------------------------------
# the web page
# --------------------------------------------------------------------------------------
INDEX_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Laser Forming CAM</title>
<link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&family=Roboto+Condensed:wght@500;700&family=Roboto+Mono:wght@400;500;700&display=swap" rel="stylesheet">
<!-- EO style (github.com/ExcessiveOverkill/eo-style-guide): tokens.css and ax-fx.js inlined so this stays one file -->
<style>
/* EO style tokens + components. Values mirror ../tokens.json.
   Dark is the default. Put data-mode="light" on <html> for reports and print.
   Load the fonts first:
   <link href="https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&family=Roboto+Condensed:wght@500;700&family=Roboto+Mono:wght@400;500;700&display=swap" rel="stylesheet"> */

:root {
  --ax-font: 'Roboto', system-ui, sans-serif;
  --ax-font-title: 'Roboto Condensed', 'Roboto', sans-serif;
  --ax-font-mono: 'Roboto Mono', ui-monospace, Menlo, monospace;

  --ax-bg: #000000;
  --ax-panel: #0a0a0a;
  --ax-border: #2b2b2b;
  --ax-border-strong: #3d3d3d;
  --ax-rule: #1c1c1c;
  --ax-grid: #1f1f1f;
  --ax-axis: #4d4d4d;
  --ax-ink: #ffffff;
  --ax-muted: #8f8f8f;
  --ax-accent: #ffffff;
  --ax-accent-rgb: 255, 255, 255;
  --ax-on-accent: #000000;
  /* EO mark as a mask, so it can take any color (see .ax-logo). Same shape as assets/logo/eo-mark-white.svg */
  --ax-mark: url("data:image/svg+xml,%3Csvg width=%22782%22 height=%22781%22 viewBox=%220 0 782 781%22 fill=%22none%22 xmlns=%22http://www.w3.org/2000/svg%22%3E %3Cpath fill-rule=%22evenodd%22 clip-rule=%22evenodd%22 d=%22M367.19 1.253C273.819 6.60782 180.45 48.9808 114.143 116.095C35.9928 195.195 -4.22573 301.177 1.70223 412.396C10.6111 579.522 127.295 723.133 289.952 767.162C396.27 795.942 510.368 777.832 603.85 717.34C695.88 657.787 760.008 558.647 776.587 450.292C779.163 433.458 782.36 398.249 782.114 389.442C781.691 374.363 779.076 346.486 776.605 330.708C748.055 148.426 595.867 11.1954 411.071 1.10061C399.994 0.495282 389.28 0.0709179 387.262 0.156637C385.243 0.242357 376.211 0.736567 367.19 1.253ZM371.952 33.8719C325.122 35.8974 275.121 49.2083 230.416 71.5515C83.8218 144.815 6.10111 310.064 42.8297 470.399C72.7298 600.923 171.884 702.68 302.112 736.485C366.232 753.13 434.848 751.32 498.406 731.308C682.758 673.262 787.807 478.673 734.951 293.14C693.973 149.305 568.929 46.7394 419.571 34.454C408.513 33.5449 396.846 32.8867 393.645 32.9925C390.444 33.0983 380.682 33.4941 371.952 33.8719ZM120.894 390.765L121.162 574.109H160.315H199.468L199.736 390.765L200.003 207.42H160.315H120.627L120.894 390.765ZM222.219 238.639V269.858H289.04H355.861L355.201 257.952C354.838 251.405 354.269 238.903 353.937 230.173C353.604 221.442 353.095 212.751 352.806 210.859L352.28 207.42H287.25H222.219V238.639ZM464.544 208.528C441.083 210.929 422.715 219.373 410.442 233.398C403.927 240.842 399.77 248.977 396.616 260.447L394.174 269.329V390.5C394.174 505.912 394.269 512.048 396.178 519.608C400.335 536.068 409.907 550.405 422.411 558.897C438.106 569.555 454.407 573.319 489.123 574.297L513.22 574.976V543.211V511.446L499.635 510.896C484.211 510.27 479.703 508.584 475.042 501.698L472.48 497.914V390.952V283.99L475.391 279.591C479.969 272.673 484.645 270.886 500.087 270.156L513.22 269.536V238.478V207.42L492.85 207.568C481.647 207.65 468.909 208.081 464.544 208.528ZM535.442 238.338V269.55L548.466 270.113C568.495 270.977 574.085 274.674 576.709 288.786C578.221 296.918 578.139 484.397 576.619 492.692C574.04 506.781 568.867 510.188 548.934 510.924L535.442 511.423V543.199V574.976L559.824 574.289C578.153 573.773 586.882 573.057 594.983 571.406C627.273 564.825 645.536 548.19 653.011 518.55L655.546 508.497V389.971V271.445L653.106 262.571C646.551 238.728 633.392 223.477 612.161 215.115C598.141 209.593 589.517 208.341 561.103 207.703L535.442 207.126V238.338ZM222.219 390.5V419.073H274.599H326.979V390.5V361.927H274.599H222.219V390.5ZM222.219 542.89V574.638H287.233H352.246L352.796 570.141C353.288 566.112 355.562 519.43 355.554 513.523L355.55 511.142H288.885H222.219V542.89Z%22 fill=%22white%22/%3E %3C/svg%3E");
  --ax-glow: 0 0 14px rgba(var(--ax-accent-rgb), 0.28);

  /* Categorical order is fixed. Never cycle past 6; fold the rest into "Other". */
  --ax-s1: #2f62e8;
  --ax-s2: #e03a2f;
  --ax-s3: #0f9a66;
  --ax-s4: #a45ee0;
  --ax-s5: #1a9cc0;
  --ax-s6: #d9539a;

  --ax-good: #4fbf5a;
  --ax-warning: #e6c229;
  --ax-critical: #ff5a4a;
  --ax-off: #5a5c5e;

  --ax-line-w: 2.5;
  --ax-grid-dash: 2 4;
  --ax-gap: 8px;
  --ax-ease: cubic-bezier(0.2, 0.9, 0.3, 1.2);
}

[data-mode="light"] {
  --ax-bg: #ffffff;
  --ax-panel: #ffffff;
  --ax-border: #d0d0d0;
  --ax-border-strong: #0b0b0b;
  --ax-rule: #e6e6e6;
  --ax-grid: #e6e6e6;
  --ax-axis: #0b0b0b;
  --ax-ink: #0b0b0b;
  --ax-muted: #595959;
  --ax-accent: #000000;
  --ax-accent-rgb: 0, 0, 0;
  --ax-on-accent: #ffffff;
  --ax-glow: none;

  --ax-s1: #1f4fd8;
  --ax-s2: #e3241b;
  --ax-s3: #0f8a5f;
  --ax-s4: #8a3fd1;
  --ax-s5: #0e7fa3;
  --ax-s6: #c2307a;

  --ax-good: #1d8a3e;
  --ax-warning: #b58900;
  --ax-critical: #d42a1c;
  --ax-off: #9a9a95;
}

/* ── Base ───────────────────────────────────────────────────── */
.ax, .ax * { box-sizing: border-box; }
.ax { background: var(--ax-bg); color: var(--ax-ink); font: 14px/1.5 var(--ax-font); font-variant-numeric: tabular-nums; }
.ax h1 { font: 700 24px/1.1 var(--ax-font-title); letter-spacing: 0.06em; text-transform: uppercase; margin: 0; }
.ax h1::before { content: ""; display: inline-block; width: 0.9em; height: 0.9em; margin-right: 0.4em; vertical-align: -0.08em; background: var(--ax-accent); -webkit-mask: var(--ax-mark) center / contain no-repeat; mask: var(--ax-mark) center / contain no-repeat; }
.ax h2 { font: 500 14px/1.3 var(--ax-font-title); letter-spacing: 0.1em; text-transform: uppercase; margin: 0 0 2px; }
.ax p { max-width: 70ch; }
.ax-page { max-width: 1120px; margin: 0 auto; padding: 28px 32px 64px; }
.ax-label { font: 500 10px var(--ax-font-mono); letter-spacing: 0.12em; text-transform: uppercase; color: var(--ax-muted); }
.ax-mono { font-family: var(--ax-font-mono); }
.ax-muted { color: var(--ax-muted); }
.ax-cap { color: var(--ax-muted); font-size: 12px; margin-bottom: 10px; }

/* Header bar: title left, controls right, one rule under it */
.ax-mast { display: flex; align-items: flex-end; justify-content: space-between; gap: 24px; padding-bottom: 14px; margin-bottom: 22px; border-bottom: 1px solid var(--ax-border); }
.ax-meta { display: flex; gap: 14px; color: var(--ax-muted); font: 12px var(--ax-font-mono); margin-top: 6px; }

/* ── Brand ──────────────────────────────────────────────────────
   <span class="ax-logo"></span>            EO mark in the accent color (h1 gets one automatically)
   <span class="ax-logo ink"></span>        EO mark in the text color
   <img class="ax-wordmark" src="../assets/logo/eo-wordmark-white.png" alt="Excessive Overkill">
   The wordmark PNG is white; light mode inverts it to black. */
.ax-logo { display: inline-block; width: 28px; height: 28px; flex: none; background: var(--ax-accent); -webkit-mask: var(--ax-mark) center / contain no-repeat; mask: var(--ax-mark) center / contain no-repeat; }
.ax-logo.ink { background: var(--ax-ink); }
.ax-wordmark { display: block; height: 14px; width: auto; }
[data-mode="light"] .ax-wordmark { filter: invert(1); }
.ax-brand { display: flex; align-items: center; gap: 12px; }
.ax-foot { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-top: 40px; padding-top: 14px; border-top: 1px solid var(--ax-border); color: var(--ax-muted); font: 11px var(--ax-font-mono); }
.ax-foot .ax-wordmark { height: 10px; opacity: 0.7; }

/* ── Panels and tiles ───────────────────────────────────────── */
.ax-panel, .ax-tile { position: relative; background: var(--ax-panel); border: 1px solid var(--ax-border); padding: 16px 18px; }
.ax-panel::before, .ax-tile::before { content: ""; position: absolute; top: -1px; left: -1px; width: 8px; height: 8px; border-top: 2px solid var(--ax-accent); border-left: 2px solid var(--ax-accent); }
.ax-tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: var(--ax-gap); margin-bottom: var(--ax-gap); }
.ax-tile { padding: 14px 16px; }
.ax-value { width: fit-content; font: 500 32px/1 var(--ax-font-mono); margin-top: 6px; color: var(--ax-accent); text-shadow: var(--ax-glow); transition: background-color 0.6s; }
.ax-value small { font-size: 0.45em; color: var(--ax-muted); margin-left: 4px; font-weight: 400; text-shadow: none; }
.ax-value.changed { background-color: rgba(var(--ax-accent-rgb), 0.14); transition: none; }
.ax-sub { font: 12px var(--ax-font-mono); color: var(--ax-muted); margin-top: 4px; }
.ax-grid { display: grid; gap: var(--ax-gap); margin-bottom: var(--ax-gap); }

/* ── Controls ───────────────────────────────────────────────── */
.ax-btn { position: relative; display: inline-flex; align-items: center; gap: 8px; font: 500 12px/1 var(--ax-font-mono); text-transform: uppercase; letter-spacing: 0.1em; padding: 9px 13px; border: 1px solid var(--ax-border-strong); background: var(--ax-panel); color: var(--ax-ink); border-radius: 0; cursor: pointer; transition: border-color 0.15s, transform 0.08s; }
.ax-btn:hover { border-color: var(--ax-accent); }
.ax-btn:active { transform: translateY(1px); }
.ax-btn:focus-visible { outline: 2px solid var(--ax-accent); outline-offset: 2px; }
.ax-btn.primary { background: var(--ax-accent); color: var(--ax-on-accent); border-color: var(--ax-accent); }
.ax-btn.danger { border-color: var(--ax-critical); color: var(--ax-critical); }
.ax-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.ax-input { font: 13px var(--ax-font-mono); background: var(--ax-bg); color: var(--ax-ink); border: 1px solid var(--ax-border); border-radius: 0; padding: 6px 8px; }
.ax-input:focus { outline: none; border-color: var(--ax-accent); }
.ax-range { accent-color: var(--ax-accent); width: 100%; }

/* Status: always a square + a word. Never color alone. */
.ax-status { display: inline-flex; align-items: center; gap: 6px; font: 12px var(--ax-font-mono); }
.ax-status::before { content: ""; width: 8px; height: 8px; background: var(--ax-off); }
.ax-status.good::before { background: var(--ax-good); }
.ax-status.warning::before { background: var(--ax-warning); }
.ax-status.critical::before { background: var(--ax-critical); }
/* Live indicator: the square breathes while data is streaming */
.ax-status.live::before { background: var(--ax-good); animation: ax-breathe 1.6s ease-in-out infinite; }
@keyframes ax-breathe { 50% { opacity: 0.35; transform: scale(0.75); } }

/* ── Tables ─────────────────────────────────────────────────── */
.ax table { width: 100%; border-collapse: collapse; }
.ax th { text-align: left; font: 500 10px var(--ax-font-mono); letter-spacing: 0.12em; text-transform: uppercase; color: var(--ax-muted); padding: 6px 8px; border-bottom: 1px solid var(--ax-border-strong); }
.ax td { padding: 7px 8px; border-bottom: 1px solid var(--ax-rule); }
.ax td.num, .ax th.num { text-align: right; font-family: var(--ax-font-mono); }
.ax .ax-n { font-family: var(--ax-font-mono); font-variant-numeric: tabular-nums; }
.ax td.time { color: var(--ax-muted); font-family: var(--ax-font-mono); }
.ax tbody tr { transition: background 0.12s; }
.ax tbody tr:hover { background: rgba(var(--ax-accent-rgb), 0.06); }

/* ── Charts ─────────────────────────────────────────────────── */
.ax-legend { display: flex; flex-wrap: wrap; gap: 14px; font: 12px var(--ax-font-mono); color: var(--ax-muted); margin-bottom: 6px; }
.ax-legend span::before { content: ""; display: inline-block; width: 10px; height: 10px; background: var(--c); margin-right: 6px; vertical-align: -1px; }
.ax svg { display: block; width: 100%; height: auto; overflow: visible; }
.ax svg text { font-family: var(--ax-font-mono); font-size: 11px; fill: var(--ax-muted); }
.ax svg text.ax-axis-title { font-family: var(--ax-font); font-size: 11px; fill: var(--ax-ink); }
.ax-tip { position: fixed; pointer-events: none; z-index: 50; display: none; background: var(--ax-bg); color: var(--ax-ink); border: 1px solid var(--ax-border); padding: 6px 8px; font: 12px/1.45 var(--ax-font-mono); }

/* ── Report prose ───────────────────────────────────────────── */
.ax figure { margin: 0; }
.ax figcaption { font-size: 12px; color: var(--ax-muted); margin-top: 6px; }
.ax figcaption b { color: var(--ax-ink); }
.ax code { font-family: var(--ax-font-mono); font-size: 0.92em; color: var(--ax-accent); }

/* ── Spinner ────────────────────────────────────────────────────
   <span class="ax-spin"></span>, or add data-busy to any element (ax-fx.js
   puts a spinner in it). An arc chases around a track while a small
   satellite dot orbits the other way and the center dot bobs. */
.ax-spin { --sz: 16px; position: relative; display: inline-block; width: var(--sz); height: var(--sz); flex: none; vertical-align: -3px; }
.ax-spin::before { content: ""; position: absolute; inset: 0; border-radius: 50%; border: 2px solid rgba(var(--ax-accent-rgb), 0.18); border-top-color: var(--ax-accent); border-right-color: var(--ax-accent); animation: ax-spin 0.9s var(--ax-ease) infinite; }
.ax-spin::after { content: ""; position: absolute; width: 4px; height: 4px; left: 50%; top: 50%; margin: -2px; border-radius: 50%; background: var(--ax-ink); animation: ax-orbit 1.8s linear infinite reverse, ax-bob 0.9s ease-in-out infinite; }
.ax-spin.lg { --sz: 40px; }
.ax-spin.lg::before { border-width: 3px; }
.ax-spin.lg::after { width: 6px; height: 6px; margin: -3px; }
@keyframes ax-spin { to { transform: rotate(360deg); } }
@keyframes ax-orbit { from { transform: rotate(0deg) translateX(calc(var(--sz) * 0.22)); } to { transform: rotate(360deg) translateX(calc(var(--sz) * 0.22)); } }
@keyframes ax-bob { 50% { opacity: 0.4; } }
/* Panel-level loading: dims the content and centers a big spinner */
.ax-loading { position: relative; }
.ax-loading > *:not(.ax-spin-wrap) { opacity: 0.35; transition: opacity 0.2s; }
.ax-spin-wrap { position: absolute; inset: 0; display: grid; place-items: center; gap: 8px; align-content: center; font: 11px var(--ax-font-mono); color: var(--ax-muted); text-transform: uppercase; letter-spacing: 0.12em; z-index: 2; }

/* ── Main-feature hover effects (driven by ax-fx.js) ────────── */
.ax-fx-layer { position: fixed; inset: 0; pointer-events: none; z-index: 40; overflow: visible; }
.ax-fx-layer path, .ax-fx-layer circle, .ax-fx-layer rect { fill: none; }
[data-fx] { transition: box-shadow 0.25s, transform 0.15s var(--ax-ease); }
[data-fx]:hover { box-shadow: 0 0 0 1px var(--ax-accent), 0 0 22px rgba(var(--ax-accent-rgb), 0.45); transform: translateY(-1px); }
[data-fx]:active { transform: translateY(1px); }

@media (prefers-reduced-motion: reduce) {
  .ax-spin::before, .ax-spin::after, .ax-status.live::before { animation-duration: 3s; }
  [data-fx]:hover { transform: none; }
}

/* ── Laser Forming CAM: app layout on top of the EO tokens above ───────── */
html { color-scheme: dark; }
body { margin: 0; height: 100vh; display: flex; flex-direction: column; overflow: hidden; }
.ax-mast { flex: none; flex-wrap: wrap; align-items: center; gap: 12px 24px; margin: 0; padding: 12px 16px; }
.ax h1 { font-size: 20px; }
.ax-meta { flex-wrap: wrap; align-items: center; max-width: 100%; }
.ax-meta #fname { color: var(--ax-ink); }
#st { min-width: 0; max-width: 62vw; }
#stTxt { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ctl { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.ctl select.ax-input { padding: 8px; font-size: 12px; max-width: 190px; cursor: pointer; }
.ax-btn.sm { padding: 3px 7px; font-size: 11px; white-space: nowrap; }

main { flex: 1; display: flex; gap: var(--ax-gap); min-height: 0; padding: var(--ax-gap) 16px; }

/* Canvas */
#canvasWrap { flex: 1; min-width: 0; padding: 0; }
.ax svg#cv { width: 100%; height: 100%; overflow: hidden; cursor: grab; touch-action: none; }
.ax svg#cv.drag { cursor: grabbing; }
.cut { stroke: var(--ax-ink); fill: none; stroke-width: 2; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.bend { stroke: var(--ax-s2); fill: none; stroke-width: 2; stroke-dasharray: 7 5; vector-effect: non-scaling-stroke; }
.bend.sel { stroke: var(--ax-accent); stroke-width: 3; }
.hit { stroke: transparent; stroke-width: 14; fill: none; vector-effect: non-scaling-stroke; cursor: pointer; }
.laser { stroke: var(--ax-s1); fill: none; stroke-width: 1.2; vector-effect: non-scaling-stroke; opacity: .9; }
.laser.sel { stroke-width: 2; opacity: 1; }
.off { opacity: .3; }
.ax svg text.lbl { fill: var(--ax-ink); font-weight: 700; paint-order: stroke; stroke: var(--ax-bg); stroke-width: 3px; stroke-linejoin: round; }
.arrow { fill: var(--ax-accent); stroke: none; }
.arrowl { stroke: var(--ax-accent); stroke-width: 2; vector-effect: non-scaling-stroke; }
#empty { position: absolute; inset: 0; display: grid; place-items: center; padding: 24px; text-align: center; color: var(--ax-muted); font: 12px var(--ax-font-mono); pointer-events: none; }
#legend { position: absolute; left: 12px; top: 12px; z-index: 1; display: flex; flex-direction: column; gap: 4px; margin: 0; padding: 8px 10px; background: var(--ax-bg); border: 1px solid var(--ax-border); }
.ax-legend .dash::before { width: 16px; height: 0; background: none; border-top: 2px dashed var(--c); vertical-align: 3px; }
#passbar { position: absolute; right: 12px; top: 12px; z-index: 1; width: 270px; padding: 8px 10px; background: var(--ax-bg); border: 1px solid var(--ax-border); }
#passbar .chk { display: flex; align-items: center; gap: 8px; cursor: pointer; font: 500 11px var(--ax-font-mono); letter-spacing: .08em; text-transform: uppercase; }
#passbar .row { margin: 6px 0; }
#passbar .row > label { width: 64px; }
#passbar .row .ax-input[type=number] { width: 80px; }
#passbar .ax-cap { margin: 6px 0 0; }
#passbar #passStep { flex: 1; min-width: 0; width: auto; }
#passbar #stepTxt { white-space: nowrap; }
.pass { stroke: var(--ax-s1); fill: none; stroke-width: 1.2; vector-effect: non-scaling-stroke; opacity: .85; pointer-events: none; }
.pass.cur { stroke: var(--ax-accent); stroke-width: 2.5; opacity: 1; }
.pdot { fill: var(--ax-s1); pointer-events: none; }
.parrow { fill: var(--ax-s1); stroke: none; pointer-events: none; }
.pdot.cur, .parrow.cur { fill: var(--ax-accent); }
.ax svg text.plbl { fill: var(--ax-ink); font-weight: 500; paint-order: stroke; stroke: var(--ax-bg); stroke-width: 3px; stroke-linejoin: round; pointer-events: none; }
#hint { position: absolute; left: 12px; bottom: 10px; font: 10px var(--ax-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--ax-muted); pointer-events: none; }

/* Side panel */
aside { flex: none; width: 480px; max-width: 46vw; overflow-y: auto; display: flex; flex-direction: column; gap: var(--ax-gap); padding: 1px 2px 1px 1px; scrollbar-color: var(--ax-border-strong) transparent; }
aside .ax-panel { flex: none; padding: 12px 14px; }
aside .ax-tiles { grid-template-columns: repeat(2, 1fr); margin: 0; }
aside .ax-tile { padding: 10px 12px; }
aside .ax-value { font-size: 24px; margin-top: 4px; }
#editor:empty { display: none; }
.sub { margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--ax-rule); }
.row { display: flex; align-items: center; gap: 8px; margin: 6px 0; }
.row > label { flex: none; width: 150px; font: 500 10px var(--ax-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--ax-muted); }
.row.wide > label { width: auto; flex: 1; }
.row .ax-input[type=number] { width: 96px; }
.row select.ax-input { flex: 1; min-width: 0; cursor: pointer; }
.row .hintv { font: 12px var(--ax-font-mono); color: var(--ax-muted); }
input[type=checkbox] { accent-color: var(--ax-accent); width: 15px; height: 15px; margin: 0; cursor: pointer; }
details summary { cursor: pointer; margin: 8px 0 2px; font: 500 10px var(--ax-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--ax-muted); }
details summary:hover { color: var(--ax-accent); }

.bendrow { display: flex; align-items: center; gap: 8px; margin: 4px 0; padding: 6px 8px; border: 1px solid var(--ax-border); cursor: pointer; transition: border-color .15s, background .12s; }
.bendrow:hover { background: rgba(var(--ax-accent-rgb), .06); }
.bendrow.sel { border-color: var(--ax-accent); background: rgba(var(--ax-accent-rgb), .08); }
.bendrow .n { width: 20px; text-align: center; font: 700 13px var(--ax-font-mono); color: var(--ax-accent); }
.bendrow .t { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font: 11.5px var(--ax-font-mono); }
.bendrow .ax-status { font-size: 11px; }

.kv { display: grid; grid-template-columns: auto 1fr; gap: 3px 12px; font: 12px var(--ax-font-mono); color: var(--ax-muted); }
.kv b { color: var(--ax-ink); font-weight: 500; text-align: right; }
.kv small { color: var(--ax-muted); font-size: .85em; margin-left: 3px; }
.msg { display: flex; gap: 8px; margin: 6px 0; font-size: 12px; }
.msg::before { content: ""; flex: none; width: 8px; height: 8px; margin-top: 5px; background: var(--ax-off); }
.msg.w::before { background: var(--ax-warning); }
.msg.e::before { background: var(--ax-critical); }
.msg.m { color: var(--ax-muted); }
.msg.m::before { display: none; }
.msg > span > b { margin-right: 6px; font: 500 10px var(--ax-font-mono); letter-spacing: .1em; text-transform: uppercase; }
.lineorder .l { display: flex; gap: 8px; align-items: center; margin: 4px 0; font: 12px var(--ax-font-mono); }
.lineorder .l > span { flex: 1; min-width: 0; }

.ax-foot { flex: none; margin: 0; padding: 8px 16px; }

@media (max-width: 800px) { main { flex-direction: column; } aside { width: auto; max-width: none; height: 50%; } }
</style>
<script>
// eo-style ax-fx.js: axBusy() spinners, data-fx hover effects, axSet() value flash, mono numbers in tables.
(function () {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const NS = 'http://www.w3.org/2000/svg';
  const tok = v => getComputedStyle(document.documentElement).getPropertyValue('--ax-' + v).trim();

  // ── Busy / loading ────────────────────────────────────────────
  function busy(el, on, label) {
    const isControl = el.matches('button, .ax-btn, a, input');
    if (isControl) {
      if (on) {
        if (!el.dataset.axIdle) el.dataset.axIdle = el.innerHTML;
        el.innerHTML = `<span class="ax-spin"></span>${label || el.textContent.trim()}`;
        el.disabled = true; el.setAttribute('aria-busy', 'true');
      } else if (el.dataset.axIdle !== undefined) {
        el.innerHTML = el.dataset.axIdle; delete el.dataset.axIdle;
        el.disabled = false; el.removeAttribute('aria-busy');
      }
      return;
    }
    el.querySelector(':scope > .ax-spin-wrap')?.remove();
    el.classList.toggle('ax-loading', on);
    el.toggleAttribute('aria-busy', on);
    if (on) {
      const w = document.createElement('div');
      w.className = 'ax-spin-wrap';
      w.innerHTML = `<span class="ax-spin lg"></span>${label ? `<span>${label}</span>` : ''}`;
      el.appendChild(w);
    }
  }
  window.axBusy = busy;

  function watchBusy(root) {
    root.querySelectorAll('[data-busy]').forEach(el => busy(el, true, el.dataset.busy));
    new MutationObserver(ms => ms.forEach(m => {
      if (m.attributeName === 'data-busy') busy(m.target, m.target.hasAttribute('data-busy'), m.target.dataset.busy);
    })).observe(root, { attributes: true, subtree: true, attributeFilter: ['data-busy'] });
  }

  // ── Hover effects ─────────────────────────────────────────────
  let layer;
  function getLayer() {
    if (!layer) { layer = document.createElementNS(NS, 'svg'); layer.setAttribute('class', 'ax-fx-layer'); document.body.appendChild(layer); }
    return layer;
  }
  const rand = (a, b) => a + Math.random() * (b - a);

  // A point on the element's border and the outward direction at that point
  function edgePoint(r) {
    const per = 2 * (r.width + r.height); let d = rand(0, per);
    if (d < r.width) return [r.left + d, r.top, 0, -1];
    if ((d -= r.width) < r.height) return [r.right, r.top + d, 1, 0];
    if ((d -= r.height) < r.width) return [r.right - d, r.bottom, 0, 1];
    d -= r.width; return [r.left, r.bottom - d, -1, 0];
  }

  function add(tag, attrs, frames, opts) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    getLayer().appendChild(e);
    e.animate(frames, opts).onfinish = () => e.remove();
    return e;
  }

  const effects = {
    sparks(r, accent) {
      const [x, y, nx, ny] = edgePoint(r);
      const a = Math.atan2(ny, nx) + rand(-0.7, 0.7), dist = rand(14, 34);
      const dx = Math.cos(a), dy = Math.sin(a);
      add('path', { d: `M${x} ${y}l${dx * 6} ${dy * 6}`, stroke: Math.random() < 0.3 ? '#fff' : accent, 'stroke-width': 2, 'stroke-linecap': 'square' },
        [{ transform: 'translate(0,0)', opacity: 1 }, { transform: `translate(${dx * dist}px,${dy * dist + 6}px)`, opacity: 0 }],
        { duration: rand(300, 480), easing: 'cubic-bezier(.2,.8,.4,1)' });
    },
    ripple(r, accent) {
      add('rect', { x: r.left, y: r.top, width: r.width, height: r.height, stroke: accent, 'stroke-width': 1.5, style: 'transform-box:fill-box;transform-origin:center' },
        [{ transform: 'scale(1)', opacity: 0.9 }, { transform: 'scale(1.25, 1.6)', opacity: 0 }],
        { duration: 900, easing: 'ease-out' });
    },
    orbit(r, accent) {
      const per = 2 * (r.width + r.height);
      const e = add('rect', { x: r.left - 3, y: r.top - 3, width: r.width + 6, height: r.height + 6, stroke: accent, 'stroke-width': 2, 'stroke-dasharray': `14 ${per}` },
        [{ strokeDashoffset: 0, opacity: 1 }, { strokeDashoffset: -(per + 24), opacity: 1 }], { duration: 900, easing: 'linear' });
      e.style.filter = `drop-shadow(0 0 3px ${accent})`;
    },
  };
  const rate = { sparks: 40, ripple: 450, orbit: 900 };

  function bindFx(el) {
    if (el.dataset.fxBound) return; el.dataset.fxBound = '1';
    const kind = effects[el.dataset.fx] ? el.dataset.fx : 'sparks';
    let timer;
    const fire = n => { const r = el.getBoundingClientRect(), c = tok('accent'); for (let i = 0; i < n; i++) effects[kind](r, c); };
    el.addEventListener('mouseenter', () => {
      if (reduced || el.disabled) return;
      fire(kind === 'sparks' ? 4 : 1);
      timer = setInterval(() => fire(1), rate[kind]);
    });
    el.addEventListener('mouseleave', () => clearInterval(timer));
    el.addEventListener('click', () => { if (!reduced) fire(kind === 'sparks' ? 14 : 2); });
  }

  // ── Value updates ─────────────────────────────────────────────
  window.axSet = function (el, value, { digits = 0, ms = 400 } = {}) {
    const node = [...el.childNodes].find(n => n.nodeType === 3) || el.insertBefore(document.createTextNode(''), el.firstChild);
    const from = parseFloat(node.textContent) || 0, t0 = performance.now();
    el.classList.add('changed');
    requestAnimationFrame(() => requestAnimationFrame(() => el.classList.remove('changed')));
    const step = now => {
      const k = reduced ? 1 : Math.max(0, Math.min(1, (now - t0) / ms)), e = 1 - Math.pow(1 - k, 3);
      node.textContent = (from + (value - from) * e).toFixed(digits);
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };

  // ── Numbers in mono ───────────────────────────────────────────
  // 61.4 °C · -3 ms · 1,024 · 98% · 13:42:07.114 · 0x12 · 2026-10-15 · 24.1–24.3 V
  const NUMERIC = /^[-+−±~≈]?(0x[0-9a-f]+|\d[\d,.:_'–-]*)\s?(%|°[CF]?|[a-zA-Zµ°Ω/·²³]{1,6})?$/i;
  function markNumbers(root) {
    root.querySelectorAll('td:not(.ax-n), th.num:not(.ax-n)').forEach(td => {
      if (td.children.length === 0 && NUMERIC.test(td.textContent.trim())) td.classList.add('ax-n');
    });
  }

  function init() {
    markNumbers(document.body);
    new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => n.nodeType === 1 && markNumbers(n.parentNode || n))))
      .observe(document.body, { childList: true, subtree: true });
    watchBusy(document.body);
    document.querySelectorAll('[data-fx]').forEach(bindFx);
    new MutationObserver(() => document.querySelectorAll('[data-fx]:not([data-fx-bound])').forEach(bindFx))
      .observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
</script>
</head>
<body class="ax">
<header class="ax-mast">
  <div>
    <h1>Laser Forming CAM</h1>
    <div class="ax-meta"><span id="fname">No file loaded</span><span id="st" class="ax-status"><span id="stTxt">Open a DXF to start.</span></span></div>
  </div>
  <div class="ctl">
    <input id="fileDxf" type="file" accept=".dxf" hidden>
    <input id="fileProj" type="file" accept=".lfproj,.json" hidden>
    <button class="ax-btn" onclick="fileDxf.click()">Upload DXF</button>
    <select id="dxfSel" class="ax-input"><option value="">DXF folder</option></select>
    <select id="projSel" class="ax-input"><option value="">Open saved project</option></select>
    <button class="ax-btn" onclick="saveProject(this)">Save project</button>
    <button class="ax-btn" onclick="fileProj.click()">Upload project</button>
    <button class="ax-btn" onclick="downloadProject()">Download project</button>
    <button class="ax-btn primary" id="btnExport" onclick="exportChf(this)">Export .chf</button>
  </div>
</header>
<main>
  <div id="canvasWrap" class="ax-panel">
    <svg id="cv"></svg>
    <div id="empty">No DXF loaded.</div>
    <div id="legend" class="ax-legend">
      <span style="--c:var(--ax-ink)">Cut (layer 1)</span>
      <span class="dash" style="--c:var(--ax-s2)">Bend line</span>
      <span style="--c:var(--ax-s1)">Laser line (layer 2)</span>
      <span style="--c:var(--ax-accent)">Flange side</span>
      <span id="lgPass" style="--c:var(--ax-s1);display:none">Pass: dot start, arrow end</span>
    </div>
    <div id="passbar">
      <label class="chk"><input type="checkbox" id="chkPasses"><span>Show all laser passes</span></label>
      <div id="passopts" style="display:none">
        <div class="row"><label>Bends</label><select id="passScope" class="ax-input"><option value="sel">Selected bend</option><option value="all">All bends</option></select></div>
        <div class="row"><label>Offset ×</label><input id="passX" class="ax-input" type="number" min="1" step="1" value="5"></div>
        <div class="row"><label></label><button class="ax-btn sm" id="btnZoomBend">Zoom to bend</button></div>
        <div class="row" id="stepRow"><label>Step</label><input id="passStep" class="ax-range" type="range" min="1" max="1" value="1"><span id="stepTxt" class="hintv"></span></div>
        <div id="passInfo" class="ax-cap"></div>
      </div>
    </div>
    <div id="hint">Wheel zoom · drag pan · click a bend</div>
  </div>
  <aside>
    <div class="ax-tiles">
      <div class="ax-tile"><div class="ax-label">Cut paths</div><div class="ax-value" id="tvCut">0</div></div>
      <div class="ax-tile"><div class="ax-label">Bends exported</div><div class="ax-value" id="tvBend">0<small>/ 0</small></div></div>
      <div class="ax-tile"><div class="ax-label">Laser elements</div><div class="ax-value" id="tvEl">0</div></div>
      <div class="ax-tile"><div class="ax-label">Laser path</div><div class="ax-value" id="tvLen">0<small>m</small></div></div>
      <div class="ax-tile"><div class="ax-label">Est. cut time</div><div class="ax-value" id="tvTCut">0<small>s</small></div></div>
      <div class="ax-tile"><div class="ax-label">Est. bend time</div><div class="ax-value" id="tvTBend">0<small>s</small></div></div>
    </div>
    <div class="ax-cap" id="timeLine"></div>
    <div id="summaryMsgs"></div>
    <section class="ax-panel">
      <h2>Bends</h2>
      <div class="ax-cap">Make order, first to last. Click to edit.</div>
      <div class="row"><button class="ax-btn sm" id="btnPick" onclick="togglePick()">Pick order on drawing</button><span class="hintv" id="pickInfo"></span></div>
      <div id="bendList"></div>
    </section>
    <section id="editor" class="ax-panel"></section>
    <section class="ax-panel">
      <h2>Measurements</h2>
      <div class="ax-cap">Measured angles and bend data, for tuning bend_calculator.</div>
      <div class="row"><label>Logged</label><span class="hintv" id="measCount">0</span>
        <button class="ax-btn sm" onclick="downloadMeas('csv')">Download CSV</button>
        <button class="ax-btn sm" onclick="downloadMeas('json')">Download JSON</button></div>
    </section>
    <section class="ax-panel">
      <h2>Settings</h2>
      <div class="ax-cap">Apply to every bend.</div>
      <div id="settings"></div>
    </section>
    <section class="ax-panel">
      <h2>Layers</h2>
      <div class="ax-cap">What each DXF layer is.</div>
      <div id="layers"></div>
    </section>
  </aside>
</main>
<footer class="ax-foot"><img class="ax-wordmark" src="data:image/png;base64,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" alt="Excessive Overkill"><span id="host"></span></footer>
<script>
const $=id=>document.getElementById(id);
let P=null, PLAN=null, sel=0, seq=0, view=null, showLaser=true, timer=null;

async function api(path, body){
  const r=await fetch(path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  let j; try{j=await r.json();}catch(e){j={error:'bad response from server'};}
  if(!r.ok||j.error) throw new Error(j.error||r.statusText);
  return j;
}
/* kind: true = error, 'ok' = success, otherwise neutral. The square always comes with a word. */
function status(msg,kind){const s=$('st');s.className='ax-status'+(kind===true?' critical':kind==='ok'?' good':'');
  $('stTxt').textContent=(kind===true?'Error: ':'')+msg;s.title=msg;}
function busy(el,on,label){if(window.axBusy)axBusy(el,on,label);}
function msgHtml(cls,tag,text){return `<div class="msg ${cls}"><span>${tag?'<b>'+tag+'</b>':''}${esc(text)}</span></div>`;}
function setVal(id,v,digits,unit){const el=$(id);if(!el)return;const k=String(v)+'|'+(unit||'');if(el.dataset.v===k)return;el.dataset.v=k;
  if(unit!==undefined){const sm=el.querySelector('small');if(sm)sm.textContent=unit;}
  if(window.axSet)axSet(el,v,{digits:digits||0});else el.firstChild.textContent=v;}
function fmtTime(sec){
  if(!(sec>0))return '0 s';
  if(sec<60)return sec.toFixed(1)+' s';
  const m=Math.floor(sec/60),r=Math.round(sec-m*60);
  if(m<60)return m+' min '+String(r).padStart(2,'0')+' s';
  return Math.floor(m/60)+' h '+String(m%60).padStart(2,'0')+' min';}
function timeVal(id,sec){  // tile value with a unit that suits the size
  if(sec<100)setVal(id,+sec.toFixed(1),1,'s');
  else if(sec<6000)setVal(id,+(sec/60).toFixed(1),1,'min');
  else setVal(id,+(sec/3600).toFixed(2),2,'h');}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function fmt(v,d=2){return (v===null||v===undefined||isNaN(v))?'–':Number(v).toFixed(d).replace(/\.?0+$/,'');}

/* ---------- loading ---------- */
async function startup(){
  try{
    const s=await api('/api/startup');
    fillSelect($('dxfSel'),s.dxf_files,'DXF folder');
    fillSelect($('projSel'),s.projects,'Open saved project');
    $('measCount').textContent=s.measurements||0;
    if(s.preload){await loadWith(()=>setProject(s.preload));}
    else if(s.dxf_files.includes('basic hexagon cup.dxf')){openFolder('basic hexagon cup.dxf');}
  }catch(e){status(e.message,true);}
}
function fillSelect(el,items,first){el.innerHTML='<option value="">'+first+'</option>'+items.map(i=>'<option>'+esc(i)+'</option>').join('');}
/* Spinner over the canvas while a file is read and planned. */
async function loadWith(fn,label){const w=$('canvasWrap');busy(w,true,label||'Loading');
  try{await fn();}catch(e){status(e.message,true);}finally{busy(w,false);}}
function openFolder(name){return loadWith(async()=>{const r=await api('/api/open-dxf',{file:name});await setProject(r.project);},'Reading DXF');}
$('dxfSel').onchange=e=>{if(e.target.value)openFolder(e.target.value);e.target.value='';};
$('projSel').onchange=e=>{const n=e.target.value;e.target.value='';if(!n)return;
  loadWith(async()=>{const r=await api('/api/load-project',{name:n});await setProject(r.project);},'Opening project');};
$('fileDxf').onchange=async e=>{const f=e.target.files[0];if(!f)return;const text=await f.text();e.target.value='';
  loadWith(async()=>{const r=await api('/api/open-dxf',{name:f.name,text});await setProject(r.project);},'Reading DXF');};
$('fileProj').onchange=async e=>{const f=e.target.files[0];if(!f)return;e.target.value='';
  let p;try{p=JSON.parse(await f.text());}catch(x){status('not a valid project file',true);return;}
  loadWith(()=>setProject(p),'Opening project');};
function setProject(p){P=p;sel=0;PLAN=null;view=null;$('fname').textContent=p.dxf_name||p.name||'untitled';
  $('empty').style.display='none';const r=runPlan(true);status('Loaded '+(p.dxf_name||p.name),'ok');return r;}

/* ---------- planning ---------- */
function schedulePlan(){clearTimeout(timer);timer=setTimeout(()=>runPlan(false),160);}
async function runPlan(fit){
  if(!P)return; const my=++seq;
  try{
    const r=await api('/api/plan',{project:P});
    if(my!==seq)return;
    const same=JSON.stringify(P.bends.map(b=>b.key))===JSON.stringify(r.bend_settings.map(b=>b.key));
    if(!same){P.bends=r.bend_settings;}
    P.settings.layer_roles=r.layer_roles;
    PLAN=r; if(sel>=PLAN.bends.length)sel=Math.max(0,PLAN.bends.length-1);
    if(fit||!view)fitView();
    renderAll(!same||fit===true);
  }catch(e){status(e.message,true);}
}

/* ---------- canvas ---------- */
const cv=$('cv');
function canvasSize(){const r=cv.getBoundingClientRect();return [Math.max(r.width,50),Math.max(r.height,50)];}
function fitView(){
  if(!PLAN)return; const b=PLAN.geometry.bbox.slice();
  for(const p of PLAN.bends)for(const l of (p.lines||[])){for(const q of [l.a,l.b]){b[0]=Math.min(b[0],q[0]);b[1]=Math.min(b[1],q[1]);b[2]=Math.max(b[2],q[0]);b[3]=Math.max(b[3],q[1]);}}
  const [W,H]=canvasSize(); const w=(b[2]-b[0])||1,h=(b[3]-b[1])||1;
  const s=Math.max(w/(W*0.86),h/(H*0.86));
  view={cx:(b[0]+b[2])/2,cy:-(b[1]+b[3])/2,s};
}
function arcPath(e){
  const r=e.r,s=e.s*Math.PI/180,en=e.e*Math.PI/180;
  const sx=e.c[0]+r*Math.cos(s),sy=e.c[1]+r*Math.sin(s),ex=e.c[0]+r*Math.cos(en),ey=e.c[1]+r*Math.sin(en);
  let sweep=((e.e-e.s)%360+360)%360; if(sweep===0)sweep=360;
  return `M${sx},${-sy}A${r},${r} 0 ${sweep>180?1:0} 0 ${ex},${-ey}`;
}
/* ---------- laser pass preview ----------
   pv.x exaggerates line spacing and per-pass drift (0.01 mm is under a pixel), so it is drawn bigger than true scale.
   Each pass: dot = where the laser starts, arrow = where it ends, number = order within its group.
   A group is one or more bends whose lines are made in cyclic order (PLAN.groups). */
const pv={on:false,scope:'sel',x:5,step:0,stepKey:''};   // step 0 = show every pass
function selGroup(){const p=PLAN&&PLAN.bends[sel];return p&&p.group_index!==undefined?PLAN.groups[p.group_index]:null;}
function passSvg(g,s){
  const seqs=g.seq,n=seqs.length,X=Math.max(1,pv.x||1);
  const stepping=pv.scope==='sel'&&pv.step>0&&pv.step<n, last=stepping?pv.step:n;
  // Each pass sits at screen offset t (px, across its bend's lines). Dots/arrows/labels are drawn only
  // when no already-drawn one of the same bend is within a few px of that offset.
  const per={},free=(list,t,gap)=>{for(const q of list)if(Math.abs(q-t)<gap)return false;list.push(t);return true;};
  let o='';
  for(let j=0;j<last;j++){
    const [bi,pos,k,rev]=seqs[j],p=PLAN.bends[bi]; if(!p||!p.lines)continue;
    const st=per[bi]||(per[bi]={arr:[],lbl:[],fd:p.flange_dir||[0,0],by:Object.fromEntries(p.lines.map(l=>[l.pos,l]))});
    const l=st.by[pos],fd=st.fd; if(!l)continue;
    const dr=l.drift||-1, cur=stepping&&j===last-1, sh=l.u*(X-1)+dr*k*p.pass_offset*X, t=(l.u*X+dr*k*p.pass_offset*X)/s;
    let a=[l.a[0]+fd[0]*sh,l.a[1]+fd[1]*sh], b=[l.b[0]+fd[0]*sh,l.b[1]+fd[1]*sh];
    if(rev){const t=a;a=b;b=t;}
    const L=Math.hypot(b[0]-a[0],b[1]-a[1])||1, dx=(b[0]-a[0])/L, dy=-(b[1]-a[1])/L, c=cur?' cur':'';
    o+=`<line class="pass${c}" x1="${a[0]}" y1="${-a[1]}" x2="${b[0]}" y2="${-b[1]}"/>`;
    const edge=j===0||j===last-1;
    if(cur||free(st.arr,t,5)||edge){
      const hl=7*s,hw=3.2*s,tx=b[0],ty=-b[1],px=-dy,py=dx;
      o+=`<circle class="pdot${c}" cx="${a[0]}" cy="${-a[1]}" r="${2.4*s}"/>`;
      o+=`<path class="parrow${c}" d="M${tx},${ty}L${tx-dx*hl+px*hw},${ty-dy*hl+py*hw}L${tx-dx*hl-px*hw},${ty-dy*hl-py*hw}Z"/>`;
    }
    if(cur||free(st.lbl,t,16)||edge)
      o+=`<text class="plbl" x="${a[0]-dx*12*s}" y="${-a[1]-dy*12*s}" style="font-size:${10*s}px;stroke-width:${3*s}px" text-anchor="middle" dominant-baseline="middle">${j+1}</text>`;
  }
  return o;
}
function updatePassUI(){
  $('passopts').style.display=pv.on?'':'none';
  $('lgPass').style.display=pv.on?'':'none';
  if(!pv.on||!PLAN)return;
  const g=selGroup(),n=g?g.seq.length:0,one=pv.scope==='sel',gk=g?PLAN.groups.indexOf(g):-1;
  if(pv.stepKey!==gk){pv.stepKey=gk;pv.step=0;}
  if(pv.step>=n)pv.step=0;
  const st=$('passStep'),v=pv.step||n; st.max=Math.max(1,n); st.value=v;
  $('stepRow').style.display=one&&n?'':'none'; $('stepTxt').textContent=v+' / '+n;
  let h='';
  if(one){
    if(!g)h='No passes: bend excluded or has an error.';
    else{
      const nb=g.bends.length,p0=PLAN.bends[g.bends[0]];
      h=nb>1?`Group ${g.group}: bends ${g.bends.map(i=>i+1).join(', ')}, ${n} passes, lines in cyclic order. `
            :`Bend ${sel+1}: ${n} passes, ${p0.passes} per line on ${p0.n_lines} line${p0.n_lines>1?'s':''}`+(p0.split?` (split, ${p0.lines_per_half} per half, ${P.settings.split_mode==='alternate'?'alternating halves':'one half at a time'})`:'')+'. ';
      h+=P.settings.alternate_direction?'Direction alternates each pass.':'Same direction every pass.';
      if(pv.step>0){const [bi,pos,k,rev]=g.seq[v-1],q=PLAN.bends[bi];
        const ql=q.lines.find(x=>x.pos===pos)||{};
        h+=` Step ${v}: bend ${bi+1}, ${q.split?(ql.half==='flange'?'outer half':'inner half')+' line '+ql.half_line+' of '+q.lines_per_half:(pos===0?'flange-side line':'line '+(q.order.indexOf(pos)+1))}, pass ${k+1} of ${q.passes}, ${rev?'end to start':'start to end'}.`;}
    }
  }else{
    const t=PLAN.groups.reduce((a,q)=>a+q.seq.length,0);
    h=`${PLAN.groups.length} group${PLAN.groups.length===1?'':'s'}, ${t} passes. Numbers restart per group.`;
  }
  if(pv.x>1)h+=` Spacing and pass offsets drawn ×${fmt(pv.x,1)}.`;
  $('passInfo').textContent=h;
}
/* Zoom so the selected bend's group (including the drift) fills the canvas. */
function fitBend(){
  const g=selGroup(); if(!g)return;
  const X=Math.max(1,pv.x||1);
  let b=[1e9,1e9,-1e9,-1e9];
  for(const bi of g.bends){const p=PLAN.bends[bi],fd=p.flange_dir||[0,0];
    for(const l of p.lines)for(const q of [l.a,l.b])for(const sh of [l.u*(X-1),l.u*(X-1)+(l.drift||-1)*(p.passes-1)*p.pass_offset*X]){
      const x=q[0]+fd[0]*sh,y=q[1]+fd[1]*sh;b=[Math.min(b[0],x),Math.min(b[1],y),Math.max(b[2],x),Math.max(b[3],y)];}}
  const [W,H]=canvasSize(),w=(b[2]-b[0])||1,h=(b[3]-b[1])||1;
  view={cx:(b[0]+b[2])/2,cy:-(b[1]+b[3])/2,s:Math.max(w/(W*0.7),h/(H*0.5),0.0005)};renderCanvas();
}
$('btnZoomBend').onclick=fitBend;
$('chkPasses').onchange=e=>{pv.on=e.target.checked;updatePassUI();if(pv.on&&pv.scope==='sel')fitBend();else renderCanvas();};
$('passScope').onchange=e=>{pv.scope=e.target.value;updatePassUI();renderCanvas();};
$('passX').oninput=e=>{const v=parseFloat(e.target.value);if(v>=1){pv.x=v;updatePassUI();renderCanvas();}};
$('passStep').oninput=e=>{const g=selGroup(),n=g?g.seq.length:0,v=+e.target.value;
  pv.step=v>=n?0:v;updatePassUI();renderCanvas();};

function renderCanvas(){
  if(!PLAN||!view){cv.innerHTML='';return;}
  const [W,H]=canvasSize(),s=view.s;
  cv.setAttribute('viewBox',`${view.cx-s*W/2} ${view.cy-s*H/2} ${s*W} ${s*H}`);
  const roles=P.settings.layer_roles; let o='';
  for(const e of PLAN.geometry.entities){
    const role=roles[e.layer]||'cut'; if(role==='ignore'||role==='bend')continue;
    if(e.t==='line')o+=`<line class="cut" x1="${e.a[0]}" y1="${-e.a[1]}" x2="${e.b[0]}" y2="${-e.b[1]}"/>`;
    else if(e.t==='arc')o+=`<path class="cut" d="${arcPath(e)}"/>`;
    else o+=`<circle class="cut" cx="${e.c[0]}" cy="${-e.c[1]}" r="${e.r}"/>`;
  }
  const fs=12*s,drawn=new Set();
  if(pv.on&&PLAN.groups){const sg=selGroup();
    PLAN.groups.forEach(g=>{if(pv.scope==='all'||g===sg){g.bends.forEach(b=>drawn.add(b));o+=passSvg(g,s);}});}
  PLAN.bends.forEach((p,i)=>{
    const on=p.include&&!p.error, isel=i===sel;
    const cls=(on?'':' off');
    o+=`<g class="${cls}">`;
    o+=`<line class="bend${isel?' sel':''}" x1="${p.a[0]}" y1="${-p.a[1]}" x2="${p.b[0]}" y2="${-p.b[1]}"/>`;
    if(!drawn.has(i)&&showLaser&&p.lines)for(const l of p.lines)
      o+=`<line class="laser${isel?' sel':''}" x1="${l.a[0]}" y1="${-l.a[1]}" x2="${l.b[0]}" y2="${-l.b[1]}"/>`;
    o+=`<line class="hit" data-i="${i}" x1="${p.a[0]}" y1="${-p.a[1]}" x2="${p.b[0]}" y2="${-p.b[1]}"/>`;
    const mx=(p.a[0]+p.b[0])/2,my=(p.a[1]+p.b[1])/2,fd=p.flange_dir||[0,0];
    if(fd[0]||fd[1]){
      // a split bend has no flange: both sides bend up, so the arrow points both ways
      for(const sg of (p.split?[1,-1]:[1])){
        const gx=fd[0]*sg,gy=fd[1]*sg;
        const L=26*s,x0=mx,y0=my,x1=mx+gx*L,y1=my+gy*L,hx=gx,hy=gy,px=-hy,py=hx,hl=8*s,hw=4*s;
        o+=`<line class="arrowl" x1="${x0}" y1="${-y0}" x2="${x1}" y2="${-y1}"/>`;
        o+=`<path class="arrow" d="M${x1+hx*hl},${-(y1+hy*hl)}L${x1+px*hw},${-(y1+py*hw)}L${x1-px*hw},${-(y1-py*hw)}Z"/>`;
      }
      // the number sits beside the arrows for a split bend (arrows occupy both sides), below the line otherwise
      const dl=Math.hypot(p.b[0]-p.a[0],p.b[1]-p.a[1])||1,lx=p.split?mx+(p.b[0]-p.a[0])/dl*16*s:mx-fd[0]*14*s,ly=p.split?my+(p.b[1]-p.a[1])/dl*16*s:my-fd[1]*14*s;
      o+=`<text class="lbl" x="${lx}" y="${-ly}" style="font-size:${fs}px;stroke-width:${3*s}px" text-anchor="middle" dominant-baseline="middle">${pick.on&&i>=pick.n?'?':i+1}</text>`;
    }
    o+='</g>';
  });
  cv.innerHTML=o;
}
let drag=null;
cv.addEventListener('wheel',e=>{if(!view)return;e.preventDefault();
  const r=cv.getBoundingClientRect(),[W,H]=canvasSize();
  const mx=view.cx+(e.clientX-r.left-W/2)*view.s,my=view.cy+(e.clientY-r.top-H/2)*view.s;
  const k=Math.exp(e.deltaY*0.0015); view.s*=k;
  view.cx=mx-(e.clientX-r.left-W/2)*view.s; view.cy=my-(e.clientY-r.top-H/2)*view.s; renderCanvas();},{passive:false});
cv.addEventListener('pointerdown',e=>{if(!view)return;drag={x:e.clientX,y:e.clientY,cx:view.cx,cy:view.cy,moved:false,t:e.target};cv.setPointerCapture(e.pointerId);cv.classList.add('drag');});
cv.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(Math.abs(dx)+Math.abs(dy)>3)drag.moved=true; if(!drag.moved)return;
  view.cx=drag.cx-dx*view.s;view.cy=drag.cy-dy*view.s;renderCanvas();});
cv.addEventListener('pointerup',e=>{cv.classList.remove('drag');if(drag&&!drag.moved){const i=drag.t&&drag.t.dataset&&drag.t.dataset.i;if(i!==undefined){bendClick(+i);}}drag=null;});
window.addEventListener('resize',()=>renderCanvas());

/* ---------- panel ---------- */
function renderAll(structural){renderBendList();if(structural||!$('editor').dataset.k||$('editor').dataset.k!==(P.bends[sel]||{}).key)renderEditor();renderComputed();renderSettings();renderSummary();updatePassUI();renderCanvas();}
function selectBend(i){sel=i;renderAll(true);}
/* Pick order: click the bends on the drawing in the order they should be made. Each click moves that bend
   to the next free place at the front (1, 2, 3, ...); the bends not picked yet follow in their old order. */
const pick={on:false,n:0};
function togglePick(){
  if(pick.on)return endPick();
  if(!P||P.bends.length<2)return;
  pick.on=true;pick.n=0;status('Click the bends in the order to make them.');renderAll(true);}
function endPick(){pick.on=false;renderAll(true);}
function bendClick(i){
  if(!pick.on||i<pick.n)return selectBend(i);
  sel=i;moveBendTo(i,pick.n);pick.n++;
  if(pick.n>=P.bends.length)endPick();else renderAll(true);}
window.addEventListener('keydown',e=>{if(e.key==='Escape'&&pick.on)endPick();});
function renderBendList(){
  if(!PLAN)return;
  if(pick.on&&(!P||pick.n>=P.bends.length))pick.on=false;
  const pb=$('btnPick');pb.textContent=pick.on?'Done picking':'Pick order on drawing';
  $('pickInfo').textContent=pick.on?pick.n+' of '+P.bends.length+' picked · Esc to stop':'';
  $('bendList').innerHTML=PLAN.bends.map((p,i)=>{
    const b=P.bends[i]||{};
    let badge=p.error?'<span class="ax-status critical">Error</span>':(p.warnings&&p.warnings.length?'<span class="ax-status warning">'+p.warnings.length+' Warn</span>':'');
    return `<div class="bendrow${i===sel?' sel':''}" onclick="${pick.on?'bendClick':'selectBend'}(${i})">
      <span class="n" title="Make order">${pick.on&&i>=pick.n?'–':i+1}</span>
      <input type="checkbox" title="Include in export" ${b.include?'checked':''} onclick="event.stopPropagation()" onchange="setInc(${i},this.checked)">
      <span class="t">${fmt(p.length,1)}mm · ${fmt(p.angle,1)}°${b.measured_angle!==null&&b.measured_angle!==undefined&&b.measured_angle!==''?'→'+fmt(b.measured_angle,1)+'°':''} · r${fmt(p.radius,2)} ${p.passes?'· '+p.passes+'p×'+p.n_lines+'L':''}${p.split?' · split':''}${p.group?' · G'+p.group:''}</span>${badge}</div>`;}).join('')||'<div class="msg m">No bend lines. Set a layer to "bend" under Layers.</div>';
}
function setInc(i,v){P.bends[i].include=v;schedulePlan();}
/* Move bend i to make-order position n (0-based); the selection follows whichever bend it was on. */
function moveBendTo(i,n){n=Math.max(0,Math.min(P.bends.length-1,n));if(n===i)return;
  const [b]=P.bends.splice(i,1);P.bends.splice(n,0,b);const [q]=PLAN.bends.splice(i,1);PLAN.bends.splice(n,0,q);
  if(sel===i)sel=n;else if(i<sel&&n>=sel)sel--;else if(i>sel&&n<=sel)sel++;
  renderAll(true);schedulePlan();}
function setOrderNo(v){moveBendTo(sel,Math.max(1,Math.min(P.bends.length,parseInt(v)||1))-1);}
function bset(k,v,num){const b=P.bends[sel];if(!b)return;
  if(num){v=v===''?null:parseFloat(v);if(v!==null&&isNaN(v))return;}
  b[k]=v;schedulePlan();}
function flip(){const b=P.bends[sel];b.flange_flip=!b.flange_flip;schedulePlan();}
function numRow(label,k,ph,step){const b=P.bends[sel];const v=b[k];
  return `<div class="row"><label>${label}</label><input class="ax-input" type="number" step="${step||'any'}" placeholder="${ph||''}" value="${v===null||v===undefined?'':v}" oninput="bset('${k}',this.value,true)"></div>`;}
function sOpt(cur,opts){return opts.map(o=>`<option value="${o[0]}" ${cur===o[0]?'selected':''}>${o[1]}</option>`).join('');}
function renderEditor(){
  const ed=$('editor');if(!P||!P.bends[sel]){ed.innerHTML='';ed.dataset.k='';return;}
  const b=P.bends[sel];ed.dataset.k=b.key;
  ed.innerHTML=`<h2>Bend ${sel+1}</h2>
   <div class="row"><label>Order #</label><input class="ax-input" type="number" min="1" max="${P.bends.length}" value="${sel+1}" onchange="setOrderNo(this.value)"></div>
   <div class="row"><label></label><button class="ax-btn sm" onclick="moveBendTo(sel,0)" ${sel===0?'disabled':''}>Make first</button><button class="ax-btn sm" onclick="moveBendTo(sel,P.bends.length-1)" ${sel===P.bends.length-1?'disabled':''}>Make last</button></div>
   ${numRow('Angle, °','angle','',0.5)}${numRow('Radius, mm','radius','',0.1)}
   <div class="row"><label>Flange side</label><button class="ax-btn sm" onclick="flip()" ${b.split?'disabled title="Both sides bend up in a split bend"':''}>Flip flange side</button><span class="hintv">${b.split?'both sides bend up':(b.flange_flip?'flipped':'auto')}</span></div>
   <div class="row wide"><label>Split into two bends</label><input type="checkbox" ${b.split?'checked':''} onchange="bset('split',this.checked);renderEditor()"></div>
   ${b.split?`<div class="ax-cap">${fmt((parseFloat(b.angle)||0)/2,1)}° each side, lines outside in. Half order is under Settings. Measured angle = total.</div>
   ${numRow('Gap between halves, mm','split_gap_override','= line spacing')}`
   :`<div class="row"><label>Line order</label><select class="ax-input" onchange="bset('line_order',this.value);renderComputed()">${sOpt(b.line_order,[['away','away from flange'],['toward','toward flange']])}</select></div>`}
   ${numRow('Group #','group','none',1)}
   <div class="ax-cap">Same group # = made together, line 1 of each bend, then line 2, and so on.</div>
   <details><summary>Overrides (blank = auto)</summary>
   ${numRow('Width for calc, mm','width_override','line length')}${numRow('Passes per line','passes_override','auto',1)}
   ${numRow('Number of lines','lines_override','auto',1)}${numRow('Line spacing, mm','spacing_override','auto')}${numRow('Pass offset, mm','pass_offset_override','auto')}</details>
   <div class="sub"><h2>Measured result</h2>
    <div class="ax-cap">Enter the angle you measured, then save.</div>
    ${numRow('Measured angle, °','measured_angle','not measured',0.1)}
    <div class="row"><label>Notes</label><input class="ax-input" type="text" style="flex:1;min-width:0" placeholder="power, gas, cooldown, ..." value="${esc(b.measured_note||'')}" oninput="bset('measured_note',this.value)"></div>
    <div class="row"><label></label><button class="ax-btn sm" onclick="saveMeas(this)">Save measurement</button><span class="hintv" id="measInfo"></span></div></div>
   <div id="computed" class="sub"></div>`;
}
let loOpen=false;   // the "Line order" list is collapsed until opened, and stays as the user left it
function renderComputed(){
  const el=$('computed');if(!el||!PLAN)return;const p=PLAN.bends[sel],b=P.bends[sel];if(!p)return;
  const u=(v,d,unit)=>fmt(v,d)+'<small>'+unit+'</small>';
  let h='<h2>Result</h2>';
  if(p.error)h+=msgHtml('e','Error',p.error);
  else{
    h+=`<div class="kv"><span>Passes per line</span><b>${p.passes}</b><span>Lines</span><b>${p.split?p.n_lines+' ('+p.lines_per_half+' per half, '+fmt(p.half_angle,1)+'° each)':p.n_lines}</b>
    <span>Line spacing</span><b>${u(p.spacing,3,'mm')}</b><span>Pass offset</span><b>${u(p.pass_offset,3,'mm')}</b>
    <span>Calc width used</span><b>${u(p.width_used,1,'mm')}</b><span>Group elements</span><b>${p.elements}</b>
    <span>Laser line length</span><b>${p.precise&&p.line_len_max-p.line_len_min>0.005?fmt(p.line_len_min,1)+' to '+u(p.line_len_max,1,'mm'):u(p.line_len_max,1,'mm')}</b><span>Bend time</span><b>${fmtTime(p.time_bend)}</b><span>Per pass</span><b>${fmtTime(p.time_pass)}</b>
    <span>Group</span><b>${p.group?p.group+' (bends '+PLAN.groups[p.group_index].bends.map(i=>i+1).join(', ')+')':'none'}</b>
    ${b.measured_angle!==null&&b.measured_angle!==undefined&&b.measured_angle!==''?`<span>Target / measured</span><b>${fmt(p.angle,1)}° / ${fmt(b.measured_angle,1)}°</b><span>Error</span><b>${(b.measured_angle-p.angle>0?'+':'')+fmt(b.measured_angle-p.angle,1)}°</b>`:''}</div>`;
    if(p.calc&&p.calc.defaults&&p.calc.defaults.length)h+=msgHtml('m','','Defaults: '+p.calc.defaults.join(', '));
    if(p.n_lines>1){
      h+=`<details style="margin-top:10px" ${loOpen?'open':''} ontoggle="loOpen=this.open"><summary>Line order (${p.n_lines} lines)</summary><div class="ax-cap">`+(p.split?'First to last, each half outside in.':'First to last.')+'</div><div class="lineorder">';
      p.order.forEach((pos,k)=>{const l=p.lines[k];h+=`<div class="l"><b>${k+1}.</b><span>${p.split?(l.half==='flange'?'Outer half':'Inner half')+', line '+l.half_line+' of '+p.lines_per_half:(pos===0?'Flange side':'Position '+(pos+1))}, ${fmt(l.u,2)} mm from centre</span>
</div>`;});
      h+='</div></details>';
    }
  }
  (p.warnings||[]).forEach(w=>h+=msgHtml('w','Warning',w));
  el.innerHTML=h;
}
function renderSettings(){
  const s=P.settings, el=$('settings'); if(el.dataset.built===P.name+'|'+Object.keys(s.layer_roles).join())return; el.dataset.built=P.name+'|'+Object.keys(s.layer_roles).join();
  const n=(k,l,step)=>`<div class="row"><label>${l}</label><input class="ax-input" type="number" step="${step||'any'}" value="${s[k]}" oninput="sset('${k}',parseFloat(this.value))"></div>`;
  el.innerHTML=`${n('extension','Line extension, mm',0.5)}${n('offset_x','Part offset X, mm')}${n('offset_y','Part offset Y, mm')}${n('unit_scale','Extra unit scale',0.001)}
   <details open><summary>Speeds (time estimate)</summary>
   ${n('cut_speed','Cut speed, mm/s')}${n('cut_accel','Cut accel, mm/s²')}${n('bend_speed','Bend speed, mm/s')}${n('bend_accel','Bend accel, mm/s²')}
   ${n('travel_speed','Travel speed, mm/s')}${n('travel_accel','Travel accel, mm/s²')}${n('bend_delay','Delay per bend pass, s',0.5)}
   <div class="ax-cap">Travel = laser-off moves. Accel 0 = ignored.</div></details>
   <div class="row"><label>Material</label><input class="ax-input" type="text" style="flex:1;min-width:0" value="${esc(s.material||'')}" oninput="sset('material',this.value)"></div>
   <div class="row wide"><label>Precise bend length (to material edge)</label><input type="checkbox" ${s.precise_length?'checked':''} onchange="sset('precise_length',this.checked)"></div>
   <details open><summary>Split bends</summary>
   <div class="row"><label>Half order</label><select class="ax-input" onchange="sset('split_mode',this.value)">${sOpt(s.split_mode,[['separate','one half, then the other'],['alternate','alternate, end in centre']])}</select></div>
   <div class="row"><label>Start with</label><select class="ax-input" onchange="sset('split_first',this.value)">${sOpt(s.split_first,[['flange','outer half'],['far','inner half']])}</select></div></details>
   <div class="row wide"><label>Alternate pass direction</label><input type="checkbox" ${s.alternate_direction?'checked':''} onchange="sset('alternate_direction',this.checked)"></div>
   <div class="row wide"><label>Export arcs as segments</label><input type="checkbox" ${s.arcs_as_polyline?'checked':''} onchange="sset('arcs_as_polyline',this.checked)"></div>
   <div class="row wide"><label>Show laser lines on canvas</label><input type="checkbox" ${showLaser?'checked':''} onchange="showLaser=this.checked;renderCanvas()"></div>`;
  $('layers').innerHTML=Object.keys(s.layer_roles).map(l=>`<div class="row"><label style="width:auto;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis" title="${esc(l)}">${esc(l)}</label>
   <select class="ax-input" style="flex:none;width:190px" onchange="lset('${esc(l).replace(/'/g,"\\'")}',this.value)">${sOpt(s.layer_roles[l],[['cut','cut (layer 1)'],['bend','bend (layer 2)'],['ignore','ignore']])}</select></div>`).join('')||'<div class="msg m">No layers.</div>';
}
function sset(k,v){if(typeof v==='number'&&isNaN(v))return;P.settings[k]=v;schedulePlan();}
async function saveMeas(btn){const b=P&&P.bends[sel];if(!b)return;
  if(b.measured_angle===null||b.measured_angle===undefined||b.measured_angle===''){status('Enter the measured angle first.',true);return;}
  busy(btn,true,'Saving');
  try{const r=await api('/api/save-measurement',{project:P,index:sel});
    $('measCount').textContent=r.measurements; const mi=$('measInfo'); if(mi)mi.textContent='saved ('+r.project_count+' for this project)';
    status(`Saved measurement for bend ${sel+1}: ${fmt(r.record.measured_angle,1)}° measured, ${fmt(r.record.target_angle,1)}° target, ${r.record.lines} line(s) × ${r.record.passes_per_line} pass(es).`,'ok');}
  catch(e){status(e.message,true);}finally{busy(btn,false);}}
async function downloadMeas(fmtName){try{const r=await api('/api/measurements',{format:fmtName});
  if(!r.count){status('No measurements saved yet.',true);return;}
  download(r.filename,r.text,fmtName==='csv'?'text/csv':'application/json');}catch(e){status(e.message,true);}}
function lset(l,v){P.settings.layer_roles[l]=v;$('settings').dataset.built='';schedulePlan();}
function renderSummary(){
  const sm=PLAN.summary;
  setVal('tvCut',sm.cut_paths);setVal('tvBend',sm.included,0,'/ '+sm.bends);setVal('tvEl',sm.passes);setVal('tvLen',+(sm.laser_length/1000).toFixed(2),2,'m');
  const t=sm.time||{cut:0,bend:0,travel:0,total:0};
  timeVal('tvTCut',t.cut);timeVal('tvTBend',t.bend);
  $('timeLine').textContent='Travel '+fmtTime(t.travel)+' · total '+fmtTime(t.total)+' (estimate)';
  $('summaryMsgs').innerHTML=PLAN.warnings.map(w=>msgHtml('w','Warning',w)).join('');
}

/* ---------- save / export ---------- */
function download(name,text,type){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:type||'application/octet-stream'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);}
async function saveProject(btn){if(!P){status('Open a DXF first.',true);return;}
  const name=prompt('Project name',P.name||'project');if(!name)return;
  busy(btn,true,'Saving');
  try{const r=await api('/api/save-project',{project:P,name});P.name=r.name;fillSelect($('projSel'),r.projects,'Open saved project');if(r.measurements!==null&&r.measurements!==undefined)$('measCount').textContent=r.measurements;
    status('Saved '+r.saved_to+(r.logged?` and logged ${r.logged} measurement(s)`:''),'ok');}
  catch(e){status(e.message,true);}finally{busy(btn,false);}}
function downloadProject(){if(!P){status('Open a DXF first.',true);return;}download((P.name||'project')+'.lfproj',JSON.stringify(P),'application/json');}
async function exportChf(btn){if(!P){status('Open a DXF first.',true);return;}
  busy(btn,true,'Exporting');
  try{const r=await api('/api/export-chf',{project:P});download(r.filename,r.text,'text/plain');
    status(`Exported ${r.filename}: ${r.summary.cut_paths} cut path(s), ${r.summary.bend_groups} bend group(s), ${r.summary.bend_elements} laser elements. Copy also saved to ${r.saved_to}`,'ok');}
  catch(e){status(e.message,true);}finally{busy(btn,false);}}
$('host').textContent=location.host;
startup();
</script></body></html>
'''


def main(argv):
    port, host, open_browser, dxf = DEFAULT_PORT, DEFAULT_HOST, True, None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--selftest":
            return 0 if selftest() else 1
        if a == "--no-browser":
            open_browser = False
        elif a == "--port" and i + 1 < len(argv):
            port = int(argv[i + 1])
            i += 1
        elif a == "--host" and i + 1 < len(argv):
            host = argv[i + 1]
            i += 1
        elif not a.startswith("--"):
            dxf = a
        i += 1
    if dxf:
        PRELOAD["path"] = dxf
    serve(port, open_browser, host)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
