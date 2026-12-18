#!/usr/bin/env python3
"""Frontier-biased penalty SA compaction (v27, multi-AI direction D).

Takes a complete PackingSolver placement that overflows the objective
axis (excess > 0) and compresses it with warm-start local search:
translate/rotate single items, biased to the xmax frontier, score =
excess + PEN*(gap + boundary violations) + small mean-xmax tie-break.
Shapely distance + bbox grid; best feasible state tracked and verified
independently (full bbox-pruned pairwise distance). Measured
2026-12-18: set_000950 K23 seed excess +9.28mm -> -6.875mm feasible
in 90s (verify min_gap 1.0307); ~0.5mm/s from a +94mm seed.
v28: penalty ramp PEN 30->300 (geometric over the run) + excess cap
-2mm + early stop on first feasible fit, wired into the schedule as a
gated final stage on the speculative worker's snapshot (excess<=15mm).
Measured 2026-12-18 from the 950 K23 seed excess 9.28mm under heavy
CPU contention (load 3-17, ~870 moves/s vs ~2200 clean): ramp300/cap-2
first fit 56.6s / 49k moves, ramp1000/cap-1 56.0s / 54k moves, vs
~198k moves for the fixed-PEN30 v27 run; larger STEP0 (2.0-2.5) was
worse (no fit in 60s). Multi-AI (ChatGPT/Gemini/Duck.ai) all ranked
this repair ramp #1. Table claim still needs a clean 110s e2e run.
v29 speed (multi-AI: clean 8-core e2e ranked #1 but laptop busy
benching v26; profile-first speedup instead): shapely.polygons ufunc,
O(1) score via running sum + sorted xmax, per-item pair adjacency,
stamp-array neighbour dedup, inlined bbox check. Measured A/B same
seed under contention: ~+25% moves/CPU-second (5.7-5.9k vs 4.6k),
first fit 42.2s wall at load ~9 vs 56.6s v28, verify min_gap 1.0305;
invariants (sum/sorted/adjacency) rechecked after runs. Gate and
schedule unchanged; table still 354/79.26/min74.59 pending e2e.

Score = excess_mm + PEN*(gap violations + boundary violations)
        + 0.0005*mean(item xmax). Best feasible state tracked + verified
independently (full bbox-pruned pairwise Shapely distance).
"""
import bisect, json, math, random, sys, time
try:
    from shapely.geometry import Polygon
    try:
        from shapely import polygons as _shapely_polygons
    except Exception:
        _shapely_polygons = None
except Exception:  # compaction is an optional stage
    Polygon = None
    _shapely_polygons = None


def _make_poly(verts):
    # shapely.polygons (C ufunc) is ~1.4x faster than Polygon(verts)
    # and produces identical geometry (verified area/bounds/distance).
    if _shapely_polygons is not None:
        return _shapely_polygons([verts])[0]
    return Polygon(verts)

import os
SAFE = 1.03
PEN = float(os.environ.get('PEN','30'))
MEAN_W = float(os.environ.get('MEAN_W','0.0005'))
STEP0 = float(os.environ.get('STEP0','1.0'))
PEN_END = float(os.environ.get('PEN_END','300'))
CAP = float(os.environ.get('CAP','-2'))

class Compact:
    def __init__(self, seed_path, data_path):
        seed = seed_path if isinstance(seed_path, dict) else json.load(open(seed_path))
        data = data_path if isinstance(data_path, dict) else json.load(open(data_path))
        self.axis = seed.get('axis', 'x')
        # internal: L = objective-axis limit, W = other-axis limit;
        # axis 'y' works in swapped coordinates (reflection, gaps preserved)
        if self.axis == 'y':
            self.L, self.W = data['W'], data['L']
        else:
            self.L, self.W = data['L'], data['W']
        self.pieces = data['pieces']
        self.items = [{'type': it['type'], 'ang': math.radians(it['angle']),
                       'x': it['x'], 'y': it['y']} for it in seed['items']]
        if self.axis == 'y':
            # internal reflected frame: piece' = swap(piece), ang' = -ang,
            # offset' = swap(offset); then place() needs no swapping
            self.pieces = [dict(p, vertices=[(vy, vx) for vx, vy in p['vertices']])
                           for p in self.pieces]
            for it in self.items:
                it['ang'] = -it['ang']; it['x'], it['y'] = it['y'], it['x']
        self.n = len(self.items)
        self.verts = [self.place(i) for i in range(self.n)]
        self.polys = [_make_poly(v) for v in self.verts]
        self.bbox = [p.bounds for p in self.polys]  # minx,miny,maxx,maxy
        self.xmax_i = [b[2] for b in self.bbox]
        self.build_grid()
        self._stamp = [0] * self.n; self._stamp_cur = 0
        self.pair_viol = {}
        self.total_viol = 0.0
        self.item_viol = [0.0] * self.n
        for i in range(self.n):
            for j in self.neighbours(i):
                if j > i:
                    v = self.viol(i, j)
                    if v > 0:
                        self.pair_viol[(i, j)] = v
                        self.total_viol += v
                        self.item_viol[i] += v; self.item_viol[j] += v
        self.bound_viol = [self._bound(self.bbox[i]) for i in range(self.n)]
        self.total_bound = sum(self.bound_viol)
        # v29 speed (exact-equivalent): running xmax sum + sorted xmax
        # for O(1) score(), per-item pair adjacency instead of scanning
        # all pair_viol on every accept, stamp-array neighbour dedup.
        self.sum_xmax = sum(self.xmax_i)
        self.sorted_xmax = sorted(self.xmax_i)
        self.item_pairs = [set() for _ in range(self.n)]
        for k in self.pair_viol:
            self.item_pairs[k[0]].add(k); self.item_pairs[k[1]].add(k)

    def place(self, i, ang=None, x=None, y=None):
        it = self.items[i]
        ang = it['ang'] if ang is None else ang
        x = it['x'] if x is None else x; y = it['y'] if y is None else y
        c, s = math.cos(ang), math.sin(ang)
        return [(vx * c - vy * s + x, vx * s + vy * c + y)
                for vx, vy in self.pieces[it['type']]['vertices']]

    def _bound(self, b):
        return max(0.0, -b[0]) + max(0.0, -b[1]) + max(0.0, b[3] - self.W)

    def build_grid(self):
        self.cell = 250.0; self.grid = {}
        for i, b in enumerate(self.bbox):
            for gx in range(int(b[0] // self.cell), int(b[2] // self.cell) + 1):
                for gy in range(int(b[1] // self.cell), int(b[3] // self.cell) + 1):
                    self.grid.setdefault((gx, gy), []).append(i)

    def neighbours(self, i, bbox=None):
        b = bbox or self.bbox[i]; out = []
        self._stamp_cur += 1; cur = self._stamp_cur; stamp = self._stamp
        for gx in range(int((b[0] - SAFE) // self.cell),
                        int((b[2] + SAFE) // self.cell) + 1):
            for gy in range(int((b[1] - SAFE) // self.cell),
                            int((b[3] + SAFE) // self.cell) + 1):
                for j in self.grid.get((gx, gy), ()):
                    if j != i and stamp[j] != cur:
                        stamp[j] = cur; out.append(j)
        return out

    def viol(self, i, j, poly_i=None, bbox_i=None):
        bi = bbox_i or self.bbox[i]; bj = self.bbox[j]
        if (bi[2] + SAFE <= bj[0] or bj[2] + SAFE <= bi[0] or
                bi[3] + SAFE <= bj[1] or bj[3] + SAFE <= bi[1]):
            return 0.0
        d = (poly_i or self.polys[i]).distance(self.polys[j])
        return max(0.0, SAFE - d)

    def score(self, tv=None, tb=None, cand_max=None, sum_delta=0.0):
        tv = self.total_viol if tv is None else tv
        tb = self.total_bound if tb is None else tb
        mx = self.sorted_xmax[-1] if cand_max is None else cand_max
        return (max(mx - self.L, CAP) + getattr(self, 'pen_cur', PEN) * (tv + tb)
                + MEAN_W * (self.sum_xmax + sum_delta) / self.n)

    def excess(self):
        return self.sorted_xmax[-1] - self.L

    def snapshot(self):
        out = []
        for i, it in enumerate(self.items):
            vs = self.verts[i]
            if self.axis == 'y':
                vs = [(py, px) for px, py in vs]
            out.append({'type': it['type'], 'verts': vs})
        return out

    def run(self, secs, seed=1, label=''):
        rng = random.Random(seed); t0 = time.time()
        cur = self.score()
        best = None
        if self.total_viol <= 1e-9 and self.total_bound <= 1e-9:
            best = (self.excess(), self.snapshot())
        print(label, 'start excess', round(self.excess(), 2), 'viol',
              round(self.total_viol, 4), 'score', round(cur, 3), flush=True)
        moves = accepted = 0; last = 0.0; first_fit = None
        frontier = []
        while time.time() - t0 < secs:
            frac = (time.time() - t0) / secs
            self.pen_cur = PEN * (PEN_END / PEN) ** frac
            if moves % 500 == 0:
                cur = self.score()  # penalty changed; refresh baseline
            temp = 0.5 * (1 - frac) + 0.005
            step = STEP0 * (1 - frac) + 0.03
            if moves % 500 == 0:
                thresh = sorted(self.xmax_i)[int(self.n * 0.85)]
                frontier = [i for i in range(self.n) if self.xmax_i[i] >= thresh]
            i = rng.choice(frontier) if rng.random() < 0.75 else rng.randrange(self.n)
            it = self.items[i]
            if rng.random() < 0.25:
                dang = rng.gauss(0, 0.003 * (1 - frac) + 0.0003)
                vs = self.verts[i]
                cx = sum(p[0] for p in vs) / len(vs)
                cy = sum(p[1] for p in vs) / len(vs)
                rx, ry = cx - it['x'], cy - it['y']
                c, s = math.cos(dang), math.sin(dang)
                nx = cx - (rx * c - ry * s); ny = cy - (rx * s + ry * c)
                nang = it['ang'] + dang
            else:
                nang = it['ang']
                nx = it['x'] + rng.gauss(-0.4 * step, step)
                ny = it['y'] + rng.gauss(0, step)
            new_verts = self.place(i, nang, nx, ny)
            new_poly = _make_poly(new_verts)
            new_bbox = new_poly.bounds
            old_v = self.item_viol[i]
            new_pairs = {}; new_v = 0.0
            nb0, nb1, nb2, nb3 = new_bbox
            for j in self.neighbours(i, new_bbox):
                bj = self.bbox[j]
                if (nb2 + SAFE <= bj[0] or bj[2] + SAFE <= nb0 or
                        nb3 + SAFE <= bj[1] or bj[3] + SAFE <= nb1):
                    continue
                v = SAFE - new_poly.distance(self.polys[j])
                if v > 0:
                    new_pairs[(i, j) if i < j else (j, i)] = v; new_v += v
            new_bound = self._bound(new_bbox)
            old_xmax = self.xmax_i[i]
            top = self.sorted_xmax[-1]
            cand_max = (max(top, nb2) if old_xmax < top
                        else max(self.sorted_xmax[-2], nb2))
            new_score = self.score(tv=self.total_viol - old_v + new_v,
                                   tb=self.total_bound - self.bound_viol[i] + new_bound,
                                   cand_max=cand_max,
                                   sum_delta=nb2 - old_xmax)
            moves += 1
            if new_score <= cur or rng.random() < math.exp(-(new_score - cur) / temp):
                for k in list(self.item_pairs[i]):
                    a, b = k; v = self.pair_viol.pop(k)
                    self.item_viol[a] -= v; self.item_viol[b] -= v
                    self.item_pairs[a].discard(k); self.item_pairs[b].discard(k)
                for k, v in new_pairs.items():
                    self.pair_viol[k] = v
                    self.item_viol[k[0]] += v; self.item_viol[k[1]] += v
                    self.item_pairs[k[0]].add(k); self.item_pairs[k[1]].add(k)
                self.total_viol += new_v - old_v
                self.total_bound += new_bound - self.bound_viol[i]
                self.bound_viol[i] = new_bound
                it['ang'], it['x'], it['y'] = nang, nx, ny
                self.verts[i] = new_verts; self.polys[i] = new_poly
                self.bbox[i] = new_bbox; cur = new_score; accepted += 1
                self.xmax_i[i] = nb2
                self.sum_xmax += nb2 - old_xmax
                del self.sorted_xmax[bisect.bisect_left(self.sorted_xmax, old_xmax)]
                bisect.insort(self.sorted_xmax, nb2)
                if accepted % 300 == 0:
                    self.build_grid()
                if (self.total_viol <= 1e-9 and self.total_bound <= 1e-9 and
                        (best is None or self.excess() < best[0])):
                    best = (self.excess(), self.snapshot())
                    if best[0] <= 0 and first_fit is None:
                        first_fit = round(time.time() - t0, 1)
                        print(label, 'FIRST_FIT t', first_fit, 'excess',
                              round(best[0], 3), flush=True)
                        break  # first feasible fit is the goal
            if time.time() - t0 - last >= 15:
                last = time.time() - t0
                print(label, 't', round(last), 'excess', round(self.excess(), 2),
                      'viol', round(self.total_viol, 3), 'score', round(cur, 3),
                      'moves', moves, 'acc', accepted, 'best_feasible',
                      None if best is None else round(best[0], 2), flush=True)
        print(label, 'end excess', round(self.excess(), 2), 'viol',
              round(self.total_viol, 4), 'bound', round(self.total_bound, 4),
              'score', round(cur, 3), 'moves', moves, 'acc', accepted,
              'best_feasible_excess', None if best is None else round(best[0], 3),
              'first_fit_t', first_fit,
              flush=True)
        return best

    def verify_snapshot(self, snap):
        polys = [_make_poly(it['verts']) for it in snap]
        bboxes = [p.bounds for p in polys]
        xmax = max(b[3] if self.axis == 'y' else b[2] for b in bboxes)
        min_gap = 1e18; bad = 0
        for i in range(len(polys)):
            bi = bboxes[i]
            for j in range(i + 1, len(polys)):
                bj = bboxes[j]
                if (bi[2] + 5 <= bj[0] or bj[2] + 5 <= bi[0] or
                        bi[3] + 5 <= bj[1] or bj[3] + 5 <= bi[1]):
                    continue
                d = polys[i].distance(polys[j])
                min_gap = min(min_gap, d)
                if d < SAFE - 1e-9: bad += 1
        oob = sum(1 for b in bboxes if b[0] < -1e-9 or b[1] < -1e-9 or
                  (b[2] > self.W + 1e-9 if self.axis == 'y' else b[3] > self.W + 1e-9))
        return {'n': len(snap), 'xmax': round(xmax, 3),
                'excess': round(xmax - self.L, 3),
                'min_gap_near': round(min_gap, 4), 'gap_viol_pairs': bad,
                'oob': oob}

if __name__ == '__main__':
    seed_path, data_path = sys.argv[1], sys.argv[2]
    secs = float(sys.argv[3]); seed = int(sys.argv[4]); label = sys.argv[5]
    out_path = sys.argv[6] if len(sys.argv) > 6 else None
    cp = Compact(seed_path, data_path)
    best = cp.run(secs, seed=seed, label=label)
    if best is not None:
        print(label, 'verify_best', cp.verify_snapshot(best[1]), flush=True)
        if out_path:
            json.dump({'excess': best[0], 'items': best[1]}, open(out_path, 'w'))


def compact_to_info(data, seed_items, axis, secs, seed=1, label='compact'):
    """Run compaction on a PackingSolver snapshot; return solver info
    entries [(piece_dict, 0, placed_verts), ...] on a verified fit
    (excess<=0, min_gap>=SAFE, in bounds), else None."""
    if Polygon is None or secs <= 0:
        return None
    cp = Compact({'axis': axis, 'items': seed_items}, data)
    best = cp.run(secs, seed=seed, label=label)
    if best is None or best[0] > 0:
        return None
    ver = cp.verify_snapshot(best[1])
    if ver['gap_viol_pairs'] or ver['oob'] or ver['excess'] > 0:
        return None
    info = []
    for it in best[1]:
        piece = data['pieces'][it['type']]
        verts = [tuple(v) for v in it['verts']]
        minx = min(v[0] for v in verts); miny = min(v[1] for v in verts)
        t = {'id': piece['id'], 'qty': piece['quantity'], 'verts': verts,
             'rots': {0: {'off': (minx, miny), 'ang': 0.0}}, 'circle': None}
        info.append((t, 0, verts))
    return info
