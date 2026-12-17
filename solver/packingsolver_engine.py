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


def ps_attempt(data, k_sets, time_budget, safe=1.03, scheme='default',
               bin_len=None, abort_after=None, abort_xmax=None):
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
    ib.add_bin_type(_psi.build_rectangle(0, bin_len or L, 0, W), copies=1,
                    item_bin_minimum_spacing=0.0)
    def _area(v):
        return abs(sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1]
                       for i in range(len(v))))/2
    a_set = sum(_area(p["vertices"])*p["quantity"] for p in pieces)
    for p in pieces:
        copies = k_sets * p["quantity"]
        profit = (_area(p["vertices"])/a_set if scheme == 'profit_area'
                  else 1.0 / p["quantity"])
        ib.add_item_type(
            _psi.build_shape([tuple(v) for v in p["vertices"]]),
            copies=copies, copies_min=copies,
            allowed_rotations=[(0.0, 360.0, False)],
            profit=profit)
    instance = ib.build()

    params = _psi.OptimizeParameters()
    params.time_limit = float(time_budget)
    params.verbosity_level = 0
    if scheme in ('additive', 'additive_tight', 'profit_area'):
        params.local_search_weighting_scheme = \
            _psi.LocalSearchWeightingScheme.Additive
    if scheme == 'additive_tight':
        params.initial_maximum_approximation_ratio = 0.01
        params.minimum_maximum_approximation_ratio = 0.001
        params.maximum_approximation_ratio_factor = 0.5

    saved = {}

    def _callback(output):
        sol = output.solution
        if sol.number_of_items() >= expected:
            if sol.x_max() < saved.get("best_xmax", 1e18):
                saved["best_xmax"] = sol.x_max()
            if sol.x_max() <= L:
                saved["solution"] = sol
                raise _FitFound()
        # Slope abort (v13): a relaxed-bin attempt whose best complete
        # xmax is still far from L after abort_after seconds is on a
        # losing trajectory; stop it so the caller can spend the rest
        # of the budget on a different bin width.
        if (abort_after is not None and abort_xmax is not None
                and time.time() - t0 > abort_after
                and saved.get("best_xmax", 1e18) > abort_xmax):
            raise _FitFound()

    params.new_solution_callback = _callback

    t0 = time.time()
    solution = None
    try:
        output = _psi.optimize(instance, params)
        solution = output.solution
    except _FitFound:
        solution = saved.get("solution")
    except Exception:
        # PackingSolver can raise on degenerate boolean geometry
        # (observed set_000006 K16: "face area is not positive");
        # treat as a failed attempt so the schedule falls back
        # instead of crashing the whole solve.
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


def _race_worker(data, k_sets, time_budget, safe, scheme, queue):
    try:
        info, xmax, dt = ps_attempt(data, k_sets, time_budget, safe=safe,
                                    scheme=scheme)
        queue.put((scheme, info, xmax, dt))
    except Exception as exc:  # worker must never hang the race
        queue.put((scheme, None, None, 0.0))


def ps_race(data, k_sets, time_budget, safe=1.03,
            schemes=None):
    """Race schemes in parallel processes; first fit wins, losers killed.

    v11: on machines with fewer than 8 declared CPUs the climb attempt
    runs solo 'default' -- racing a second worker splits the effective
    CPU quota and measurably loses sets (20-file benchmark: solo
    default 350 sets / 77.70% mean util vs 2-worker race 344 / 76.60%,
    no file worse; the K75 jump attempt stays solo additive_tight).
    Only a many-core machine (>= 8 CPUs) races three schemes, where
    each worker can hold a full core. Falls back to a plain attempt
    when multiprocessing is unavailable.
    Returns (info, xmax, elapsed, winning_scheme)."""
    import multiprocessing as mp
    if schemes is None:
        schemes = (('default', 'additive_tight', 'profit_area')
                   if (os.cpu_count() or 1) >= 8
                   else ('default',))
    t0 = time.time()
    try:
        ctx = mp.get_context('spawn')
        queue = ctx.Queue()
        procs = [ctx.Process(target=_race_worker,
                             args=(data, k_sets, time_budget, safe, sc, queue),
                             daemon=True)
                 for sc in schemes]
        for pr in procs:
            pr.start()
    except Exception:
        info, xmax, dt = ps_attempt(data, k_sets, time_budget, safe=safe)
        return info, xmax, dt, 'default'
    result = (None, None, time_budget, None)
    deadline = t0 + time_budget + 5.0
    finished = 0
    while finished < len(procs) and time.time() < deadline:
        try:
            scheme, info, xmax, dt = queue.get(
                timeout=max(0.1, deadline - time.time()))
        except Exception:
            break
        finished += 1
        if info:
            result = (info, xmax, time.time() - t0, scheme)
            break
    for pr in procs:
        if pr.is_alive():
            pr.terminate()
    for pr in procs:
        pr.join(timeout=2)
    if result[0] is None:
        result = (None, None, time.time() - t0, None)
    return result
