#!/usr/bin/env python3
"""PackingSolver (official MIT package) engine for the hackathon solver.

Uses the official ``packingsolver`` Python package by Florian Fontan
(https://github.com/fontanf/packingsolver, MIT license) -- NOT the
AGPL-3.0 ``pyckingsolver`` wrapper. Install with::

    pip install -r requirements.txt        # packingsolver==0.1.1446

or unpack it under ``tools/pylibs`` next to the repo root (the laptop
layout under D:\\Projects); that directory is added to ``sys.path`` if it
exists so no system-wide install is needed.

Formulation: strip packing (OpenDimensionX) on the true concave polygons,
continuous rotation 0-360 degrees, no mirroring, item-item spacing =
``safe`` mm, item-bin spacing 0 (touching the fabric edge is allowed).
Each attempt targets exactly K complete sets (copies = copies_min =
K * quantity per piece type) and stops as soon as a callback reports all
items placed with xmax <= L, so a successful attempt costs its
time-to-fit, not the whole attempt budget.

The returned placements use the same ``info`` entry format as the legacy
hull solver -- ``(type_dict, adeg, placed_vertices)`` -- with a synthetic
type dict whose single rotation is the identity, so the existing global
verification (``verify_info``) and emit (round-robin set_id) work
unchanged on true geometry.
"""
import math
import os
import sys
import time

# Laptop layout: dependencies unpacked under <repo>/tools/pylibs.
_TOOLS_PYLIBS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "tools", "pylibs")
if os.path.isdir(_TOOLS_PYLIBS) and _TOOLS_PYLIBS not in sys.path:
    sys.path.insert(0, _TOOLS_PYLIBS)

try:
    import packingsolver.irregular as _psi
    HAVE_PACKINGSOLVER = True
except Exception:  # pragma: no cover - exercised only without the package
    _psi = None
    HAVE_PACKINGSOLVER = False


class _FitFound(Exception):
    """Raised inside the new-solution callback to stop the search early."""


def _info_entry(piece, placed_verts):
    minx = min(x for x, _ in placed_verts)
    miny = min(y for _, y in placed_verts)
    t = {
        "id": piece["id"],
        "qty": piece["quantity"],
        "verts": placed_verts,
        "rots": {0: {"off": (minx, miny), "ang": 0.0}},
        "circle": None,
    }
    return (t, 0, placed_verts)


def ps_attempt(data, k_sets, time_budget, safe=1.03):
    """Try to pack exactly ``k_sets`` complete sets with PackingSolver.

    Returns ``(info, xmax, elapsed)`` on success (all items placed,
    xmax <= L, no mirroring) or ``(None, xmax_or_None, elapsed)`` when the
    attempt budget expires without a fit. ``info`` entries are in the
    legacy solver format; the caller must still run global verification
    before trusting them.
    """
    if not HAVE_PACKINGSOLVER or k_sets <= 0 or time_budget <= 0:
        return None, None, 0.0
    L, W = data["L"], data["W"]
    pieces = data["pieces"]
    expected = k_sets * sum(p["quantity"] for p in pieces)

    ib = _psi.InstanceBuilder()
    ib.set_objective(_psi.Objective.OpenDimensionX)
    ib.set_item_item_minimum_spacing(float(safe))
    ib.add_bin_type(_psi.build_rectangle(0, L, 0, W), copies=1,
                    item_bin_minimum_spacing=0.0)
    for p in pieces:
        copies = k_sets * p["quantity"]
        ib.add_item_type(
            _psi.build_shape([tuple(v) for v in p["vertices"]]),
            copies=copies, copies_min=copies,
            allowed_rotations=[(0.0, 360.0, False)],
            profit=1.0 / p["quantity"])
    instance = ib.build()

    params = _psi.OptimizeParameters()
    params.time_limit = float(time_budget)
    params.verbosity_level = 0

    saved = {}

    def _callback(output):
        sol = output.solution
        if sol.number_of_items() >= expected and sol.x_max() <= L:
            saved["solution"] = sol
            raise _FitFound()

    params.new_solution_callback = _callback

    t0 = time.time()
    solution = None
    try:
        output = _psi.optimize(instance, params)
        solution = output.solution
    except _FitFound:
        solution = saved.get("solution")
    elapsed = time.time() - t0

    if solution is None or solution.number_of_items() < expected:
        xmax = None
        if solution is not None and solution.number_of_items() > 0:
            xmax = solution.x_max()
        return None, xmax, elapsed
    xmax = solution.x_max()
    if xmax > L:
        return None, xmax, elapsed

    info = []
    for bin_pos in range(solution.number_of_different_bins()):
        sol_bin = solution.bin(bin_pos)
        for item in sol_bin.items:
            if item.mirror:
                return None, xmax, elapsed
            piece = pieces[item.item_type_id]
            ang = math.radians(item.angle)
            c, s = math.cos(ang), math.sin(ang)
            ox, oy = item.bl_corner.x, item.bl_corner.y
            # Placement = rotate(original vertices, angle) + bl_corner
            # (verified against shape_scaled on the official package).
            placed = [(x * c - y * s + ox, x * s + y * c + oy)
                      for x, y in piece["vertices"]]
            for _ in range(sol_bin.copies):
                info.append(_info_entry(piece, placed))
    if len(info) != expected:
        return None, xmax, elapsed
    return info, xmax, elapsed
