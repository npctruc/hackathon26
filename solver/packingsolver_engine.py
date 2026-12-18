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


def usable_cpus():
    # Judge machines may cap CPUs via affinity/cgroup while cpu_count()
    # reports the host; affinity is the count workers can really use.
    # HACKATHON_FORCE_CPUS overrides for scaled-down simulation tests.
    forced = os.environ.get('HACKATHON_FORCE_CPUS')
    if forced:
        try:
            return max(1, int(forced))
        except ValueError:
            pass
    try:
        n = len(os.sched_getaffinity(0))
    except Exception:
        n = os.cpu_count() or 1
    # cgroup v2 CPU quota: affinity 8 with quota 4 is not an 8-core
    # machine; effective CPUs = min(affinity, quota).
    try:
        with open('/sys/fs/cgroup/cpu.max') as f:
            quota, period = f.read().split()
        if quota != 'max':
            n = min(n, max(1, int(int(quota) / int(period))))
    except Exception:
        pass
    return max(1, n)


def _probe_burn(window, queue):
    t_end = time.time() + window
    x = 0.0
    n = 0
    while time.time() < t_end:
        for i in range(20000):
            x += (i % 7) * 0.001
        n += 20000
    queue.put(n)


_effective_workers = None


def effective_workers():
    """Worker count calibrated by measured parallel throughput.

    usable_cpus() trusts affinity/cgroup quota, but a judge machine can
    hide a CPU quota neither exposes (measured on a VM with affinity 4
    and ~1.5-CPU quota: 7 burners aggregate only 1.2-1.9x one burner).
    Racing 7 portfolio workers there splits the quota and loses sets,
    so when >=8 CPUs are declared, probe first: burn 0.6s solo vs
    0.6s on 7 processes (~1.8s wall incl. spawn). Aggregate ratio
    <3.5 means the parallelism is not really there -> 1 worker (the
    solo schedule); otherwise workers = min(7, floor(ratio*0.9)),
    capped by usable-1. With 7 burners ratio <= ~7, so this yields at
    most 6 workers (typically 5): portfolio spec lists must order by
    proven value with that reachable count in mind. Machines
    declaring <8 CPUs skip the probe
    entirely and keep the solo schedule at zero cost.
    HACKATHON_PROBE_FORCE=1 probes anyway (simulation tests).
    """
    global _effective_workers
    if _effective_workers is not None:
        return _effective_workers
    forced_workers = os.environ.get('HACKATHON_WORKERS')
    if forced_workers:
        try:
            _effective_workers = max(1, int(forced_workers))
            return _effective_workers
        except ValueError:
            pass
    usable = usable_cpus()
    if usable < 8 and not os.environ.get('HACKATHON_PROBE_FORCE'):
        _effective_workers = 1
        return _effective_workers
    procs = []
    try:
        import multiprocessing as mp
        window = 0.6
        # Solo baseline in-process (no spawn cost in the baseline).
        t_end = time.time() + window
        x = 0.0
        base = 0
        while time.time() < t_end:
            for i in range(20000):
                x += (i % 7) * 0.001
            base += 20000
        ctx = mp.get_context('fork' if 'fork' in mp.get_all_start_methods()
                             else 'spawn')
        queue = ctx.Queue()
        procs = [ctx.Process(target=_probe_burn, args=(window, queue))
                 for _ in range(7)]
        for pr in procs:
            pr.start()
        probe_deadline = time.time() + window + 5.0
        agg = 0
        for _ in procs:
            agg += queue.get(timeout=max(0.1, probe_deadline - time.time()))
        # Shared join deadline: 7 sequential 2s joins could eat 14s
        # of the solver budget if a burner ever hangs.
        join_deadline = time.time() + 2.0
        for pr in procs:
            pr.join(timeout=max(0.0, join_deadline - time.time()))
        ratio = agg / max(1, base)
    except Exception:
        ratio = 0.0
    finally:
        for pr in procs:
            if pr.is_alive():
                pr.terminate()
    if ratio < 3.5:
        workers = 1
    else:
        workers = min(7, int(ratio * 0.9))
    _effective_workers = max(1, min(workers, usable - 1)) \
        if usable >= 8 else workers
    if os.environ.get('HACKATHON_PROBE_DEBUG'):
        print(f"  probe: usable={usable} ratio={ratio:.2f} "
              f"workers={_effective_workers}", file=sys.stderr)
    return _effective_workers


def ps_attempt(data, k_sets, time_budget, safe=1.03, scheme='default',
               bin_len=None, abort_after=None, abort_xmax=None,
               axis='x', bin_wid=None, progress_queue=None):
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
    ib.set_objective(_psi.Objective.OpenDimensionY if axis == 'y'
                     else _psi.Objective.OpenDimensionX)
    ib.set_item_item_minimum_spacing(float(safe))
    ib.add_bin_type(_psi.build_rectangle(0, bin_len or L, 0, bin_wid or W),
                    copies=1, item_bin_minimum_spacing=0.0)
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
    if scheme == 'default_xfine':
        # Finer approximation ladder, multiplicative weighting kept:
        # set_000150 K9 on Y1.04 reached excess 3.31mm in 60s vs
        # 4.81mm default / 18.42mm coarse (2026-12-17 diag).
        params.initial_maximum_approximation_ratio = 0.02
        params.minimum_maximum_approximation_ratio = 0.0005
        params.maximum_approximation_ratio_factor = 0.5
    if scheme == 'default_manyhi':
        params.many_items_in_bins_threshold = 64
        params.many_items_in_section_threshold = 16

    saved = {}

    dim_limit = W if axis == 'y' else L

    def _dim(sol):
        return sol.y_max() if axis == 'y' else sol.x_max()

    def _callback(output):
        sol = output.solution
        if sol.number_of_items() >= expected:
            if _dim(sol) < saved.get("best_xmax", 1e18):
                saved["best_xmax"] = _dim(sol)
                if progress_queue is not None:
                    try:
                        progress_queue.put(("progress", _dim(sol)))
                        # v28: snapshot for the compaction final stage.
                        # Only near-fit complete solutions, throttled to
                        # >=1mm improvements, so the queue stays light.
                        if (_dim(sol) <= dim_limit + 30
                                and _dim(sol) < saved.get("snap_xmax", 1e18) - 1.0):
                            items = []
                            for bp in range(sol.number_of_different_bins()):
                                sb = sol.bin(bp)
                                for item in sb.items:
                                    if item.mirror:
                                        items = None
                                        break
                                    for _ in range(sb.copies):
                                        items.append({
                                            'type': item.item_type_id,
                                            'angle': item.angle,
                                            'x': item.bl_corner.x,
                                            'y': item.bl_corner.y})
                                if items is None:
                                    break
                            if items is not None and len(items) == expected:
                                saved["snap_xmax"] = _dim(sol)
                                progress_queue.put(
                                    ("snapshot", _dim(sol), axis, items))
                    except Exception:
                        pass
            if _dim(sol) <= dim_limit:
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
            xmax = _dim(solution)
        return None, xmax, elapsed
    xmax = _dim(solution)
    if xmax > dim_limit:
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


def _race_worker(data, k_sets, time_budget, safe, spec, queue,
                 progress=False):
    # spec: (label, scheme, bin_len, axis, bin_wid)
    label, scheme, bin_len, axis, bin_wid = spec
    try:
        info, xmax, dt = ps_attempt(data, k_sets, time_budget, safe=safe,
                                    scheme=scheme, bin_len=bin_len,
                                    axis=axis, bin_wid=bin_wid,
                                    progress_queue=queue if progress
                                    else None)
        queue.put((label, info, xmax, dt))
    except Exception:  # worker must never hang the race
        queue.put((label, None, None, 0.0))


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
                   if effective_workers() >= 3
                   else ('default',))
    # Normalize plain scheme names to portfolio specs.
    specs = []
    for sc in schemes:
        if isinstance(sc, str):
            specs.append((sc, sc, None, 'x', None))
        else:
            specs.append(sc)
    schemes = specs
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
    deadline = t0 + time_budget + 2.0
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
    # Hard-kill losers so their cores return to the next stage at once,
    # inside one shared teardown deadline: joining 7 processes with a
    # per-process timeout could otherwise overrun the solver cap.
    teardown_deadline = time.time() + 3.0
    for pr in procs:
        if pr.is_alive():
            pr.terminate()
    for pr in procs:
        pr.join(timeout=max(0.0, teardown_deadline - time.time()))
    for pr in procs:
        if pr.is_alive() and hasattr(pr, 'kill'):
            pr.kill()
    for pr in procs:
        pr.join(timeout=max(0.0, teardown_deadline + 1.0 - time.time()))
    if result[0] is None:
        result = (None, None, time.time() - t0, None)
    return result


def _checked_worker(data, k_sets, time_budget, safe, scheme, bin_len,
                    queue):
    try:
        info, xmax, dt = ps_attempt(data, k_sets, time_budget, safe=safe,
                                    scheme=scheme, bin_len=bin_len,
                                    progress_queue=queue)
        queue.put(("done", info, xmax, dt))
    except Exception:
        queue.put(("done", None, None, 0.0))


def stall_band_abort(best_xmax, elapsed, last_improve, stall_band):
    """Band-stall decision (pure, unit-testable): abort when a
    near-miss trajectory (xmax_lo < best <= xmax_hi) flatlines for
    stall_s, but only early (elapsed <= until_s) so slow steady
    trajectories entering the band late are exempt. See the
    set_000550/set_000150 1.04L trajectories in ps_attempt_checked."""
    if not stall_band or best_xmax is None:
        return False
    xmax_lo, xmax_hi, stall_s, until_s = stall_band
    return (xmax_lo < best_xmax <= xmax_hi
            and elapsed <= until_s
            and elapsed - last_improve >= stall_s)


def band_checkpoint_abort(best_xmax, cp):
    """Band checkpoint (after_s, xmax_lo, xmax_hi): abort at after_s
    only if best xmax is in (xmax_lo, xmax_hi] -- a near-miss
    trajectory is routed to the fallback stage while reserve time
    remains, a far-but-dropping trajectory (best > xmax_hi) keeps
    the stage, and a near-fit (best <= xmax_lo) keeps it too."""
    if best_xmax is None:
        return True
    return cp[1] < best_xmax <= cp[2]


def checkpoint_abort(best_xmax, elapsed, history, cp):
    """Checkpoint decision (pure, unit-testable). cp forms:
    (after_s, xmax_max) plain; (after_s, xmax_max, from_s, drop)
    slope-aware: abort only if best xmax also dropped by less than
    `drop` mm since from_s (a fast trajectory above xmax_max is
    kept). history is [(elapsed, best_xmax)] on each improvement."""
    xmax_max = cp[1]
    if best_xmax is not None and best_xmax <= xmax_max:
        return False
    if len(cp) >= 4 and best_xmax is not None:
        from_s, min_drop = cp[2], cp[3]
        base = None
        for t_hist, x_hist in history:
            if t_hist <= from_s:
                base = x_hist
        if base is not None and base - best_xmax >= min_drop:
            return False  # fast trajectory: keep it
    return True


def ps_attempt_checked(data, k_sets, time_budget, safe=1.03,
                       scheme='default', bin_len=None,
                       abort_checkpoints=None, stall_abort=None,
                       stall_band=None, band_checkpoints=None):
    """ps_attempt in a child process with parent-side checkpoint
    watchdog: new-solution callbacks can be far apart, so callback-only
    slope aborts fire too late (observed abort due 35s firing at 83.8s;
    a no-complete attempt never aborts). The child reports best
    complete xmax improvements; the parent terminates it at each
    checkpoint if the best complete xmax is still above xmax_max (or
    none exists). Checkpoint forms:
      (after_s, xmax_max)                 -- plain excess checkpoint
      (after_s, xmax_max, from_s, drop)   -- abort only if best xmax
          also dropped by less than `drop` mm since from_s (a fast
          trajectory above xmax_max is kept: set_000150 at 1.035L has
          excess 74.8mm at 30s but dropped 55mm since 15s and fits at
          79s, while set_000550/750 stall above 65mm).
    Returns (info, xmax, elapsed) like ps_attempt."""
    import multiprocessing as mp
    if not HAVE_PACKINGSOLVER or k_sets <= 0 or time_budget <= 0:
        return None, None, 0.0
    t0 = time.time()
    try:
        ctx = mp.get_context('spawn')
        queue = ctx.Queue()
        proc = ctx.Process(target=_checked_worker,
                           args=(data, k_sets, time_budget, safe,
                                 scheme, bin_len, queue),
                           daemon=True)
        proc.start()
    except Exception:
        return ps_attempt(data, k_sets, time_budget, safe=safe,
                          scheme=scheme, bin_len=bin_len)
    checkpoints = sorted(abort_checkpoints or [], key=lambda c: c[0])
    band_cps = sorted(band_checkpoints or [], key=lambda c: c[0])
    best_xmax = None
    history = []  # (elapsed, best_xmax) on each improvement
    last_improve = 0.0
    result = None
    while result is None:
        elapsed = time.time() - t0
        if elapsed >= time_budget + 5.0:
            break
        # Stall abort (xmax_max, stall_s): a trajectory still far from
        # fit with no improvement for stall_s is on a plateau (550 at
        # 1.035L: excess 62.7mm, gaps 17.6s; 750: 78.0mm, gap 13.6s+;
        # 150 keeps improving, max gap 10.8s, and fits).
        if stall_abort and best_xmax is not None \
                and best_xmax > stall_abort[0] \
                and elapsed - last_improve >= stall_abort[1]:
            result = (None, best_xmax, elapsed)
            break
        # Band stall (xmax_lo, xmax_hi, stall_s, until_s): a trajectory
        # that reaches near-miss excess early then flatlines is routed
        # to the next stage instead of burning to the plain checkpoint
        # (set_000550 at 1.04L: excess 37.34mm at 36.3s, no improvement
        # after; plain checkpoint only aborts at 45s). The until_s cap
        # exempts slow steady trajectories that enter the band late
        # (set_000150 at 1.04L enters <=50mm only at ~64s and fits;
        # its excess at 35s is still 134.8mm, so an early plain
        # checkpoint would kill it). Measured 2026-12-18.
        if stall_band_abort(best_xmax, elapsed, last_improve,
                            stall_band):
            result = (None, best_xmax, elapsed)
            break
        while band_cps and elapsed >= band_cps[0][0]:
            cp = band_cps.pop(0)
            if band_checkpoint_abort(best_xmax, cp):
                result = (None, best_xmax, elapsed)
                break
        if result is not None:
            break
        while checkpoints and elapsed >= checkpoints[0][0]:
            cp = checkpoints.pop(0)
            if checkpoint_abort(best_xmax, elapsed, history, cp):
                result = (None, best_xmax, elapsed)
                break
        if result is not None:
            break
        timeout = 0.25
        for pending in (checkpoints, band_cps):
            if pending:
                timeout = min(timeout,
                              max(0.01, pending[0][0] - elapsed))
        try:
            msg = queue.get(timeout=timeout)
        except Exception:
            if not proc.is_alive():
                break
            continue
        if msg[0] == "progress":
            if best_xmax is None or msg[1] < best_xmax:
                best_xmax = msg[1]
                last_improve = time.time() - t0
                history.append((last_improve, best_xmax))
        elif msg[0] == "done":
            _tag, info, xmax, _dt = msg
            result = (info, xmax if xmax is not None else best_xmax,
                      time.time() - t0)
    if proc.is_alive():
        proc.terminate()
    proc.join(timeout=2)
    if proc.is_alive():
        proc.kill()
        proc.join(timeout=2)
    if result is None:
        result = (None, best_xmax, time.time() - t0)
    return result


# --- v17: async race handles (speculative early-start) ---
def start_race_workers(data, k_sets, time_budget, safe, specs,
                       progress=False):
    """Spawn race workers without blocking; returns handle or None."""
    import multiprocessing as mp
    specs = [(sc, sc, None, 'x', None) if isinstance(sc, str) else sc
             for sc in specs]
    if not specs or time_budget <= 0:
        return None
    try:
        ctx = mp.get_context('spawn')
        queue = ctx.Queue()
        procs = [ctx.Process(target=_race_worker,
                             args=(data, k_sets, time_budget, safe, sc,
                                   queue, progress),
                             daemon=True)
                 for sc in specs]
        for pr in procs:
            pr.start()
    except Exception:
        return None
    return {'procs': procs, 'queue': queue, 'k': k_sets,
            'finished': 0, 't0': time.time(), 'best_xmax': None}


def poll_race(handle, timeout=0.0):
    """Wait up to timeout for a fit; returns (info, xmax, dt, label),
    (None, ...) when all workers finished without fit, or None if
    still running.

    v19 (multi-AI review 2026-12-18): always drain every message
    already queued, even with timeout=0. The old code returned None
    immediately at timeout=0 without reading the queue, so
    best_xmax stayed stale/None and a queued fit behind progress
    messages could be lost to the adaptive kill / solve end."""
    if handle is None:
        return (None, None, 0.0, None)
    import queue as _queue
    deadline = time.time() + max(0.0, timeout)
    while True:
        if handle['finished'] >= len(handle['procs']):
            return (None, None, time.time() - handle['t0'], None)
        wait = deadline - time.time()
        try:
            if wait > 0:
                msg = handle['queue'].get(timeout=wait)
            else:
                msg = handle['queue'].get_nowait()
        except _queue.Empty:
            if all(not pr.is_alive() for pr in handle['procs']):
                # v19 hardening (multi-AI review): a worker that died
                # without sending (crash) must not hang the race, but
                # its queue feeder thread may flush a fit slightly
                # after process death -- one bounded 0.3s grace drain
                # before reconciling the missing workers as no-fit.
                if (handle['finished'] < len(handle['procs'])
                        and not handle.get('dead_drain_done')):
                    handle['dead_drain_done'] = True
                    deadline = max(deadline, time.time() + 0.3)
                    continue
                return (None, None, time.time() - handle['t0'], None)
            return None
        except Exception:
            if all(not pr.is_alive() for pr in handle['procs']):
                return (None, None, time.time() - handle['t0'], None)
            return None
        if msg[0] == 'progress':
            # Best complete xmax so far (v18 adaptive kill).
            if (handle.get('best_xmax') is None
                    or msg[1] < handle['best_xmax']):
                handle['best_xmax'] = msg[1]
            continue
        if msg[0] == 'snapshot':
            # v28 compaction seed: keep only the best complete snapshot.
            if (handle.get('snapshot') is None
                    or msg[1] < handle['snapshot'][0]):
                handle['snapshot'] = (msg[1], msg[2], msg[3])
            if (handle.get('best_xmax') is None
                    or msg[1] < handle['best_xmax']):
                handle['best_xmax'] = msg[1]
            continue
        label, info, xmax, dt = msg
        handle['finished'] += 1
        if info:
            return (info, xmax, time.time() - handle['t0'], label)
        # No fit from this worker: keep draining queued messages;
        # the loop returns None once the queue is empty (and the
        # wait, if any, has expired) or no-fit when all finished.


def kill_race(handle):
    if handle is None:
        return
    teardown_deadline = time.time() + 3.0
    for pr in handle['procs']:
        if pr.is_alive():
            pr.terminate()
    for pr in handle['procs']:
        pr.join(timeout=max(0.0, teardown_deadline - time.time()))
    for pr in handle['procs']:
        if pr.is_alive() and hasattr(pr, 'kill'):
            pr.kill()
    for pr in handle['procs']:
        pr.join(timeout=max(0.0, teardown_deadline + 1.0 - time.time()))
    # v19 hardening: release the queue feeder thread so a terminated
    # worker's pipe cannot hang interpreter exit.
    try:
        handle['queue'].close()
        handle['queue'].cancel_join_thread()
    except Exception:
        pass
