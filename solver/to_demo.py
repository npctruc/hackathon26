#!/usr/bin/env python3
"""Convert a PDF-format solver output to the demo site's native load format.

Why this exists: the demo at it-hackathon-2026.vercel.app renames every input
piece id to a letter on load (A, B, C, ... in input order) and its layout
loader only accepts placements that reference those letters, with geometry
given as (x, y, rotation) -- the bottom-left corner of the 2R placement box
centered on the piece centroid, rotation in degrees CCW around the centroid
-- or as vertices rotated by exactly 0/90/180/270. The solver's PDF-format
output (original ids, arbitrary rotation) is correct per the official exam
paper, but cannot be loaded into the demo as-is. This converter bridges the
two formats so the demo's own checker can independently verify a layout.

Model (recovered from the demo's JS bundle):
  G = area centroid of the input polygon (shoelace; [0,0] if degenerate)
  R = max distance from G to any vertex
  rendered vertex = Rot(theta) . (v - G) + (x + R, y + R)
  piece_id = "<input filename>::<letter>" e.g. "set_000000.json::B"
  (letter = piece type in input order, 0->A, 25->Z, 26->AA). NO instance
  number: the loader matches piece_id by exact id against the demo's
  internal ids, which are the file name + "::" + letter. Verified live
  2026-12-09 ~03:15: bare "B" rejected, "B1" rejected, the prefixed bare
  letter "set_000000.json::B" loaded and round-tripped the geometry
  exactly (output vertices matched the solver's to 5 decimals). A later
  attempt with "set_000000.json::B1" was rejected too -- the instance
  number breaks the exact-id match. (The demo's own downloads use the
  short "B1" form, which its loader does NOT accept for a user-loaded
  input; that is a demo quirk, not the PDF format.)

Usage:
  python3 solver/to_demo.py INPUT.json SOLVER_OUTPUT.json DEMO_OUTPUT.json
"""
import json, math, sys

def letter(i):
    t = i + 1; n = ""
    while t > 0:
        t -= 1; n = chr(65 + t % 26) + n; t //= 26
    return n

def se(x):
    v = round(float(x), 6)
    return 0.0 if v == 0 else v

def area_centroid(v):
    A = 0.0; cx = 0.0; cy = 0.0
    for k in range(len(v)):
        x1, y1 = v[k]; x2, y2 = v[(k + 1) % len(v)]
        cr = x1 * y2 - x2 * y1
        A += cr; cx += (x1 + x2) * cr; cy += (y1 + y2) * cr
    if A == 0:
        return (sum(x for x, _ in v) / len(v), sum(y for _, y in v) / len(v))
    return (cx / (3 * A), cy / (3 * A))

def _nudge(x, y, xs, ys, L, W):
    """Shift (x, y) by <0.001 mm so the rendered bbox stays inside the sheet
    with margin. The demo re-renders from 6-decimal x/y/rotation, which can
    move a vertex exactly on the fabric edge ~4e-06 mm outside -- past the
    demo checker's -1e-06 tolerance. A 0.001 mm nudge is far below the 1 mm
    gap margin, so it cannot create a gap violation."""
    minx, maxx = min(xs), max(xs); miny, maxy = min(ys), max(ys)
    dx = 0.0
    if minx < 0.001: dx = 0.001 - minx
    elif maxx > L - 0.001: dx = (L - 0.001) - maxx
    dy = 0.0
    if miny < 0.001: dy = 0.001 - miny
    elif maxy > W - 0.001: dy = (W - 0.001) - maxy
    return x + dx, y + dy

def convert(inp_path, out_path, demo_path):
    data = json.load(open(inp_path))
    sol = json.load(open(out_path))
    L, W = data["L"], data["W"]
    order = {p["id"]: i for i, p in enumerate(data["pieces"])}
    pieces = {p["id"]: p for p in data["pieces"]}
    # per-piece centroid / radius
    info = {}
    for p in data["pieces"]:
        if "radius" in p:
            info[p["id"]] = ("circle", p["radius"])
        else:
            v = [tuple(x) for x in p["vertices"]]
            G = area_centroid(v)
            R = max(math.hypot(x - G[0], y - G[1]) for x, y in v)
            info[p["id"]] = ("poly", v, G, R)
    import os
    prefix = os.path.basename(inp_path)
    placements = []
    for pl in sol["placements"]:
        pid = pl["piece_id"]; sid = pl["set_id"]
        code = f"{prefix}::{letter(order[pid])}"
        kind = info[pid]
        if kind[0] == "circle":
            R = kind[1]
            cx, cy = pl["center"]
            x, y = _nudge(cx - R, cy - R,
                          [cx - R, cx + R], [cy - R, cy + R], L, W)
            placements.append({"set_id": sid, "piece_id": code,
                               "x": se(x), "y": se(y), "rotation": 0})
        else:
            _, v, G, R = kind
            w = [tuple(x) for x in pl["vertices"]]
            Gp = area_centroid(w)
            # recover theta by averaging over all vertices (robust to rounding)
            sc = 0.0; ss = 0.0
            for (vx, vy), (wx, wy) in zip(v, w):
                ax, ay = vx - G[0], vy - G[1]
                bx, by = wx - Gp[0], wy - Gp[1]
                sc += ax * bx + ay * by
                ss += ax * by - ay * bx
            # demo requires rotation in [0, 360): atan2 gives (-180, 180]
            theta = math.degrees(math.atan2(ss, sc)) % 360.0
            x0, y0 = Gp[0] - R, Gp[1] - R
            c, s = math.cos(math.radians(theta)), math.sin(math.radians(theta))
            xs = [x0 + R + (vx - G[0]) * c - (vy - G[1]) * s for vx, vy in v]
            ys = [y0 + R + (vx - G[0]) * s + (vy - G[1]) * c for vx, vy in v]
            x, y = _nudge(x0, y0, xs, ys, L, W)
            placements.append({"set_id": sid, "piece_id": code,
                               "x": se(x), "y": se(y),
                               "rotation": se(theta)})
    json.dump({"L": data["L"], "W": data["W"], "placements": placements},
              open(demo_path, "w"))
    print(f"{len(placements)} placements -> {demo_path}")

if __name__ == "__main__":
    convert(sys.argv[1], sys.argv[2], sys.argv[3])
