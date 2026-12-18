#!/usr/bin/env python3
"""IT Hackathon 2026 - fabric cutting layout solver.

Usage: python3 solve.py INPUT.json OUTPUT.json [--time-limit 110] [--safe 1.03]
       [--svg OUT.svg]

Strategy (v7 hybrid): the main engine is PackingSolver (official MIT
package ``packingsolver`` by Florian Fontan, see
solver/packingsolver_engine.py): strip packing (OpenDimensionX) on the
true concave polygons, continuous rotation, spacing = --safe, adaptive
K search starting at the K that reaches 70% utilisation, early stop on
fit, climb K+1 while time remains. The legacy solver below (bottom-left
greedy over convex hulls, mixK, racing scheduler) is the fallback when
the package is unavailable or the main engine finds nothing good.
Every candidate from either engine is verified globally on true
polygons before emit, so the returned incumbent is always verified.

Legacy strategy: bottom-left greedy over complete sets. Pieces are placed by their
convex hull (safe: hull contains the piece, so hull distance >= 1mm implies
true distance >= 1mm; hull inside the fabric implies the piece is inside).
For each piece and each rotation (0/90/180/270 deg in a canonical frame where
the hull diameter is horizontal), the lowest feasible position is found
exactly with convex No-Fit Polygons (Minkowski sums) via horizontal
cross-sections, then the piece is slid down/left exactly along NFP edges.
Sets are placed one at a time (largest piece first); when a set fails, it is
retried with different piece orderings. v4 is a hybrid scheduler (see
solve_file): the area run is timed; slow/medium decoders then run the full
deterministic v1 suite (height/width/perim/area_asc) under a fair-share
per-run cap so all four orders fit the hard cap, while fast decoders race
deterministic noisy orders (area * lognormal(0, sigma), fixed seeds) under a
patience limit. --safe sets the enforced hull gap (default 1.03mm; use
--safe 2.03 to quantify the 2mm-gap scenario from the BTC record).
Per-piece exact verification stays removed (as in v2); the best layout is
verified globally on true polygons before emit (truncating whole sets if it
ever failed), so the returned incumbent is always verified.

Only the Python standard library is required; Shapely is used for the final
exact verification when available (a pure-Python fallback is included).
No network access. Deterministic.
"""
import json, math, sys, time, bisect, argparse, random

try:
    from shapely.geometry import Polygon as _ShapelyPolygon
    HAVE_SHAPELY = True
except Exception:
    HAVE_SHAPELY = False

GAP = 1.025  # verification threshold = SAFE-0.005 (set by set_safe); the
             # 0.005 slack absorbs float noise so a layout built at exactly
             # SAFE is not truncated, while still clearing the official gap
SAFE = 1.03  # enforced hull gap: 0.03 margin over the official gap
            # (1mm per the PDF; --safe 2.03 tests the 2mm reading)
DISC_N = 16
DISC_R = SAFE / math.cos(math.pi / DISC_N)
DISC = [(DISC_R*math.cos(2*math.pi*i/DISC_N), DISC_R*math.sin(2*math.pi*i/DISC_N)) for i in range(DISC_N)]
ANGLES = (0, 90, 180, 270)

def set_safe(safe):
    """Set the enforced gap everywhere: NFP dilation disc, candidate-y
    offsets, exact-feasibility fallback and global verification threshold.
    Must be called before any Packer is built (solve_file does this)."""
    global GAP, SAFE, DISC_R, DISC
    if safe <= 0: raise ValueError(f"--safe must be positive, got {safe}")
    SAFE = float(safe); GAP = SAFE - 0.005
    DISC_R = SAFE / math.cos(math.pi / DISC_N)
    DISC = [(DISC_R*math.cos(2*math.pi*i/DISC_N),
             DISC_R*math.sin(2*math.pi*i/DISC_N)) for i in range(DISC_N)]

# ---------------- pure python geometry ----------------

def hull(points):
    pts = sorted(set(points))
    if len(pts) <= 1: return pts
    def cross(o,a,b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lower=[]
    for p in pts:
        while len(lower)>=2 and cross(lower[-2],lower[-1],p)<=0: lower.pop()
        lower.append(p)
    upper=[]
    for p in reversed(pts):
        while len(upper)>=2 and cross(upper[-2],upper[-1],p)<=0: upper.pop()
        upper.append(p)
    return lower[:-1]+upper[:-1]

def poly_area(v):
    return abs(sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1] for i in range(len(v)))/2)

def _lowest_idx(poly):
    return min(range(len(poly)), key=lambda i:(poly[i][1], poly[i][0]))

def minkowski_sum(P, Q):
    P=P[_lowest_idx(P):]+P[:_lowest_idx(P)] if False else P
    def reorder(poly):
        i=_lowest_idx(poly); return poly[i:]+poly[:i]
    P=reorder(P); Q=reorder(Q)
    n,m=len(P),len(Q)
    def edge(poly,i):
        a=poly[i]; b=poly[(i+1)%len(poly)]; return (b[0]-a[0], b[1]-a[1])
    i=j=0; cur=(P[0][0]+Q[0][0], P[0][1]+Q[0][1]); out=[cur]
    while i<n or j<m:
        if j>=m: e=edge(P,i); i+=1
        elif i>=n: e=edge(Q,j); j+=1
        else:
            ep=edge(P,i); eq=edge(Q,j)
            cr=ep[0]*eq[1]-ep[1]*eq[0]
            if cr>0: e=ep; i+=1
            elif cr<0: e=eq; j+=1
            else: e=(ep[0]+eq[0], ep[1]+eq[1]); i+=1; j+=1
        cur=(cur[0]+e[0], cur[1]+e[1]); out.append(cur)
    return hull(out[:-1])

def make_chains(poly):
    n=len(poly)
    bi=min(range(n), key=lambda i:(poly[i][1], poly[i][0]))
    ti=max(range(n), key=lambda i:(poly[i][1], poly[i][0]))
    def walk(i0,i1):
        out=[]; i=i0
        while True:
            out.append(poly[i])
            if i==i1: break
            i=(i+1)%n
        return out
    ch1=walk(bi,ti); ch2=list(reversed(walk(ti,bi)))
    def sort_chain(ch):
        ch=sorted(ch, key=lambda p:p[1])
        return [p[1] for p in ch],[p[0] for p in ch]
    y1,x1=sort_chain(ch1); y2,x2=sort_chain(ch2)
    return (y1,x1,y2,x2, poly[bi][1], poly[ti][1])

def _chain_x(ys, xs, y0):
    if y0<=ys[0]: return xs[0]
    if y0>=ys[-1]: return xs[-1]
    i=bisect.bisect_right(ys, y0)-1
    y_a,y_b=ys[i],ys[i+1]; x_a,x_b=xs[i],xs[i+1]
    if y_b==y_a: return x_a
    return x_a+(y0-y_a)/(y_b-y_a)*(x_b-x_a)

def nfp_interval(chains, y0):
    y1,x1,y2,x2,y_lo,y_hi=chains
    if y0<y_lo or y0>y_hi: return None
    xa=_chain_x(y1,x1,y0); xb=_chain_x(y2,x2,y0)
    return (xa,xb) if xa<=xb else (xb,xa)

_br = bisect.bisect_right
from operator import itemgetter as _itemgetter
_first = _itemgetter(0)
def _iv(chains, v):
    """nfp_interval inlined (identical arithmetic to _chain_x x2)."""
    y1,x1,y2,x2,y_lo,y_hi = chains
    if v<y_lo or v>y_hi: return None
    if v<=y1[0]: xa=x1[0]
    elif v>=y1[-1]: xa=x1[-1]
    else:
        i=_br(y1,v)-1; ya,yb=y1[i],y1[i+1]
        xa=x1[i] if yb==ya else x1[i]+(v-ya)/(yb-ya)*(x1[i+1]-x1[i])
    if v<=y2[0]: xb=x2[0]
    elif v>=y2[-1]: xb=x2[-1]
    else:
        i=_br(y2,v)-1; ya,yb=y2[i],y2[i+1]
        xb=x2[i] if yb==ya else x2[i]+(v-ya)/(yb-ya)*(x2[i+1]-x2[i])
    return (xa,xb) if xa<=xb else (xb,xa)

def _pt_seg_dist(px,py, ax,ay, bx,by):
    dx,dy=bx-ax,by-ay
    L2=dx*dx+dy*dy
    if L2==0: return math.hypot(px-ax,py-ay)
    t=max(0.0,min(1.0,((px-ax)*dx+(py-ay)*dy)/L2))
    return math.hypot(px-(ax+t*dx), py-(ay+t*dy))

def _seg_seg_dist(p1,p2,p3,p4):
    # 0 if segments intersect
    def orient(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def on(a,b,c): return min(a[0],c[0])-1e-12<=b[0]<=max(a[0],c[0])+1e-12 and min(a[1],c[1])-1e-12<=b[1]<=max(a[1],c[1])+1e-12
    o1,o2,o3,o4=orient(p1,p2,p3),orient(p1,p2,p4),orient(p3,p4,p1),orient(p3,p4,p2)
    if ((o1>0)!=(o2>0) and (o3>0)!=(o4>0)) or (o1==0 and on(p1,p3,p2)) or (o2==0 and on(p1,p4,p2)) or (o3==0 and on(p3,p1,p4)) or (o4==0 and on(p3,p2,p4)):
        return 0.0
    return min(_pt_seg_dist(*p1,*p3,*p4), _pt_seg_dist(*p2,*p3,*p4),
               _pt_seg_dist(*p3,*p1,*p2), _pt_seg_dist(*p4,*p1,*p2))

def _point_in_convex(pt, poly):
    # True if pt strictly inside convex CCW poly (boundary counts as inside)
    x,y=pt; n=len(poly)
    for i in range(n):
        ax,ay=poly[i]; bx,by=poly[(i+1)%n]
        if (bx-ax)*(y-ay)-(by-ay)*(x-ax) < -1e-9: return False
    return True

def convex_dist_ge(A, B, limit):
    """True if distance between convex polygons A,B is >= limit."""
    if _point_in_convex(A[0], B) or _point_in_convex(B[0], A): return False
    n,m=len(A),len(B)
    for i in range(n):
        a1,a2=A[i],A[(i+1)%n]
        for j in range(m):
            if _seg_seg_dist(a1,a2,B[j],B[(j+1)%m]) < limit: return False
    return True

# ---------------- pieces ----------------

def rot(pts, ang):
    c,s = math.cos(ang), math.sin(ang)
    return [(x*c - y*s, x*s + y*c) for x,y in pts]

def canon_angle(h):
    best=(0,0,0)
    for i in range(len(h)):
        for j in range(i+1,len(h)):
            dd=(h[i][0]-h[j][0])**2+(h[i][1]-h[j][1])**2
            if dd>best[0]: best=(dd,h[i],h[j])
    _,a,b=best
    return math.atan2(b[1]-a[1], b[0]-a[0])

def prep_piece(p):
    if 'radius' in p:
        r=p['radius']; n=48
        rr=r/math.cos(math.pi/n)
        verts=[(rr*math.cos(2*math.pi*i/n), rr*math.sin(2*math.pi*i/n)) for i in range(n)]
        return {'id':p['id'],'qty':p['quantity'],'circle':r,'verts':verts,'area':math.pi*r*r,'hull':verts}
    v=[tuple(x) for x in p['vertices']]
    return {'id':p['id'],'qty':p['quantity'],'verts':v,'hull':hull(v),'area':poly_area(v),'circle':None}

class Timeout(Exception): pass

class Packer:
    def __init__(self, L, W, types, angles, deadline):
        self.L, self.W=L, W
        self.angles=angles; self.deadline=deadline
        self.angle_filter=None  # optional fn(type)->angles (seltop1 mixK)
        for t in types:
            base=-canon_angle(t['hull']); t['base']=base; t['rots']={}
            for adeg in angles:
                ang=base+math.radians(adeg)
                rh=hull(rot(t['hull'],ang))
                minx=min(x for x,y in rh); miny=min(y for x,y in rh)
                ref=[(x-minx,y-miny) for x,y in rh]
                t['rots'][adeg]={'hull_ref':ref,'w':max(x for x,y in ref),'h':max(y for x,y in ref),'ang':ang,'off':(minx,miny)}
        self.types={t['id']:t for t in types}
        self.entries=[]  # {'type','adeg','x0','y0','w','h','hull':[(x,y)...] fabric coords, 'poly': shapely or None}
        self.gap_cache={}
        self.nfp_cache={}
        self.stats={'nfp_build':0,'verify_fail':0}
    def _check_time(self):
        if time.time()>self.deadline: raise Timeout()
    def _gap(self, b_key):
        g=self.gap_cache.get(b_key)
        if g is None:
            t=self.types[b_key[0]]; ref=t['rots'][b_key[1]]['hull_ref']
            g=minkowski_sum(ref, DISC)
            self.gap_cache[b_key]=g
        return g
    def _nfp(self, a_key, b_key):
        d=self.nfp_cache.get((a_key,b_key))
        if d is None:
            t=self.types[a_key[0]]; ref=t['rots'][a_key[1]]['hull_ref']
            bg=self._gap(b_key)
            neg=[(-x,-y) for (x,y) in ref]
            N=minkowski_sum(bg, neg)
            cy=make_chains(N)
            cx=make_chains([(y,x) for (x,y) in N])
            d={'cy':cy,'cx':cx,'ylo':cy[4],'yhi':cy[5],'xlo':cx[4],'xhi':cx[5],
               'ivc_y':{},'ivc_x':{}}  # pure-function interval caches
            self.nfp_cache[(a_key,b_key)]=d; self.stats['nfp_build']+=1
        return d
    def _feasible_exact(self, hull_pts):
        minx=min(x for x,y in hull_pts); maxx=max(x for x,y in hull_pts)
        miny=min(y for x,y in hull_pts); maxy=max(y for x,y in hull_pts)
        for e in self.entries:
            if maxx < e['x0']-SAFE or minx > e['x0']+e['w']+SAFE: continue
            if maxy < e['y0']-SAFE or miny > e['y0']+e['h']+SAFE: continue
            if HAVE_SHAPELY:
                if _ShapelyPolygon(hull_pts).distance(e['poly']) < SAFE: return False
            else:
                if not convex_dist_ge(hull_pts, e['hull'], SAFE): return False
        return True
    def _pre(self, a_key, ent, ymax=None):
        """Per-entry NFP data for one candidate angle, sorted by lo.
        ent = [(b_key, ex0, ey0)]; returns [(lo,hi,ex0,ey0,ey0r,cy,ivc_y,cx,ivc_x)] with
        lo=ey0+d.ylo, hi=ey0+d.yhi, ey0r=lo-d.ylo (exactly the float the
        original _search_angle subtracted from y0).
        Entries with lo>ymax are dropped. Caller sets ymax >= every y0
        that will be examined (search + slides) + 1e-9, so a dropped entry
        is provably inert: inactive in _search_angle (y0<lo) and
        _slide_left (yr<ylo), and in _slide_down its forbidden top
        ey0+iv[1] >= lo > y0+1e-9 fails the hi<=y0+1e-9 test."""
        d_by_b={}
        pre=[]
        for b_key,ex0,ey0 in ent:
            d=d_by_b.get(b_key)
            if d is None:
                d=self._nfp(a_key,b_key); d_by_b[b_key]=d
            lo=ey0+d['ylo']
            if ymax is not None and lo>ymax: continue
            pre.append((lo, ey0+d['yhi'], ex0, ey0, lo-d['ylo'],
                        d['cy'], d['ivc_y'], d['cx'], d['ivc_x']))
        pre.sort(key=_first)
        return pre
    def _slide_down(self, a_key, x0, y0, pre=None):
        if pre is None:
            pre=self._pre(a_key, [((e['type'],e['adeg']),e['x0'],e['y0'])
                                   for e in self.entries])
        best_y=0.0
        for lo,hi,ex0,ey0,ey0r,cy,ivc_y,cx,ivc_x in pre:
            # forbidden top ey0+iv[1] lies in [lo,hi] (to float eps):
            # skip if it cannot satisfy best_y < top <= y0+1e-9
            if lo>y0+2e-9 or hi<=best_y-1e-9: continue
            xr=x0-ex0; iv=ivc_x.get(xr)
            if iv is None:
                iv=_iv(cx, xr)
                if len(ivc_x)>=8192: ivc_x.clear()
                ivc_x[xr]=iv
            if iv is None: continue
            top=iv[1]+ey0
            if top<=y0+1e-9 and top>best_y: best_y=top
        return min(y0, best_y)
    def _slide_left(self, a_key, x0, y0, pre=None):
        if pre is None:
            pre=self._pre(a_key, [((e['type'],e['adeg']),e['x0'],e['y0'])
                                   for e in self.entries])
        best_x=0.0
        for lo,hi,ex0,ey0,ey0r,cy,ivc_y,cx,ivc_x in pre:
            if y0<lo or y0>hi: continue
            yr=y0-ey0; iv=ivc_y.get(yr)
            if iv is None:
                iv=_iv(cy, yr)
                if len(ivc_y)>=8192: ivc_y.clear()
                ivc_y[yr]=iv
            if iv is None: continue
            right=iv[1]+ex0
            if right<=x0+1e-9 and right>best_x: best_x=right
        return min(x0, best_x)
    def _search_angle(self, t, adeg, best_y, ys=None, ent=None):
        """Returns (x0,y0,pre) or None. pre is reused by the slides in
        place_one (entries do not change during place_one)."""
        r=t['rots'][adeg]; ref=r['hull_ref']; w,h=r['w'],r['h']
        if w>self.L or h>self.W: return None
        a_key=(t['id'], adeg)
        if ent is None:
            ent=[((e['type'],e['adeg']),e['x0'],e['y0']) for e in self.entries]
        if ys is None:
            ys=sorted({0.0} | {e['y0']+e['h']+SAFE for e in self.entries})
        # every examined y0 (search, then slides at y<=found y0) is
        # <= min(W-h, best_y)+1e-9; _pre drops entries inert above that
        ymax=(self.W-h if best_y is None else min(self.W-h,best_y))+3e-9
        pre=self._pre(a_key, ent, ymax)
        Lmw=self.L-w
        # sweep candidate ys in increasing order, maintaining the active
        # set {lo<=y0<=hi} instead of rescanning all entries per y0.
        # Same forb multiset as the original full scan (forb is sorted
        # afterwards), so the returned position is identical.
        active=[]; idx=0; npre=len(pre)
        for y0 in ys:
            if y0+h>self.W+1e-9: break
            if best_y is not None and y0>best_y+1e-9: break
            self._check_time()
            while idx<npre and pre[idx][0]<=y0:
                active.append(pre[idx]); idx+=1
            forb=[]; dead=0
            for lo,hi,ex0,ey0,ey0r,cy,ivc_y,cx,ivc_x in active:
                if y0>hi: dead+=1; continue
                yr=y0-ey0r; iv=ivc_y.get(yr)
                if iv is None:
                    iv=_iv(cy, yr)
                    if len(ivc_y)>=8192: ivc_y.clear()
                    ivc_y[yr]=iv
                if iv is None: continue
                a,b=iv[0]+ex0, iv[1]+ex0
                if b<0.0 or a>Lmw: continue
                forb.append((a,b))
            if dead>16 and dead*2>len(active):
                active=[p for p in active if p[1]>=y0]
            if not forb:
                return (0.0, y0, pre)
            forb.sort()
            x0=0.0
            for a,b in forb:
                if x0<a-1e-9: break
                if x0<b:
                    x0=b
                    if x0>Lmw+1e-9: break  # x0 only grows: cannot fit
            if x0+w<=self.L+1e-9:
                return (x0, y0, pre)
        return None
    def place_one(self, t):
        # entries are fixed during place_one: extract tuples and the
        # candidate-y list once, share across all 4 angles (the original
        # rebuilt and re-sorted ys inside every _search_angle call)
        ent=[]; ys_set={0.0}
        for e in self.entries:
            ent.append(((e['type'],e['adeg']), e['x0'], e['y0']))
            ys_set.add(e['y0']+e['h']+SAFE)
        ys=sorted(ys_set)
        best=None; best_pre=None
        for adeg in (self.angle_filter(t) if self.angle_filter else self.angles):
            found=self._search_angle(t, adeg, best[1] if best else None, ys, ent)
            if found:
                x0,y0,pre=found
                if best is None or (y0,x0)<(best[1],best[0]):
                    best=(x0,y0,adeg); best_pre=pre
        if best is None: return None
        x0,y0,adeg=best
        a_key=(t['id'],adeg)
        y0=self._slide_down(a_key, x0, y0, best_pre)
        x0=self._slide_left(a_key, x0, y0, best_pre)
        y0=self._slide_down(a_key, x0, y0, best_pre)
        r=t['rots'][adeg]; ref=r['hull_ref']
        hull_pts=[(x+x0,y+y0) for x,y in ref]
        # v2: no per-piece exact verify. The NFP is built from the hull dilated
        # by a circumscribed 16-gon of apothem SAFE (--safe), so NFP-feasible hull
        # placements keep >=SAFE true gap by construction; the chosen layout
        # is still verified globally on true polygons before emit.
        return (adeg,hull_pts)

def _order(types, key):
    if key=='area': return sorted(types, key=lambda t:-t['area'])
    if key=='height': return sorted(types, key=lambda t:-t['rots'][ANGLES[0]]['h'])
    if key=='width': return sorted(types, key=lambda t:-t['rots'][ANGLES[0]]['w'])
    if key=='area_asc': return sorted(types, key=lambda t:t['area'])
    if key=='perim': return sorted(types, key=lambda t:-(t['rots'][ANGLES[0]]['w']+t['rots'][ANGLES[0]]['h']))
    return sorted(types, key=lambda t:-t['area'])

def _order_spec(types, spec):
    # spec: ('det', key) for v1 deterministic orders, or
    # ('noise', seed, sigma) - deterministic per seed.
    if spec[0]=='noise':
        _,seed,sigma=spec
        rng=random.Random(1000+seed)
        return sorted(types, key=lambda t:-(t['area']*math.exp(rng.gauss(0.0,sigma))))
    return _order(types, spec[1])

def greedy(data, angles, order_spec, deadline, state=None):
    """Returns (nsets, info, pk, exhausted, near).

    info = list of (type, adeg, hull_pts). near in [0,1] is the near-miss
    signal: the largest fraction of one extra set that any failed attempt
    managed to place (pieces placed / pieces per set). near>=0.8 means the
    decoder almost squeezed in one more set, so extra racing time has a
    plausible +1 payoff; near small means the fabric is genuinely full for
    this ordering family.
    """
    L,W=data['L'],data['W']
    if state is not None:
        # Continuation of a timed-out run: reuse Packer (entries + NFP
        # caches), types and order; roll back the partial set in flight.
        types=state['types']; pk=state['pk']; order=state['order']
        nsets=state['nsets']; info=state['info']
        best_partial=state['best_partial']
        per_set=sum(t['qty'] for t in types)
        del pk.entries[nsets*per_set:]
        pk.deadline=deadline
    else:
        types=[prep_piece(p) for p in data['pieces']]
        per_set=sum(t['qty'] for t in types)
        pk=Packer(L,W,types,angles,deadline)
        order=_order_spec(types, order_spec)
        nsets=0; info=[]; best_partial=0
    exhausted=False
    try:
        while True:
            if time.time()>deadline: break
            trial=[]; ok=True; start=len(pk.entries); fail_type=None
            for t in order:
                for _ in range(t['qty']):
                    res=pk.place_one(t)
                    if res is None: ok=False; fail_type=t; break
                    adeg,hull_pts=res
                    minx=min(x for x,y in hull_pts); miny=min(y for x,y in hull_pts)
                    maxx=max(x for x,y in hull_pts); maxy=max(y for x,y in hull_pts)
                    e={'type':t['id'],'adeg':adeg,'x0':minx,'y0':miny,'w':maxx-minx,'h':maxy-miny,
                       'hull':hull_pts,'poly':_ShapelyPolygon(hull_pts) if HAVE_SHAPELY else None}
                    pk.entries.append(e); trial.append((t,adeg,hull_pts))
                if not ok: break
            if not ok:
                best_partial=max(best_partial,len(trial))
                del pk.entries[start:]
                # retry this set with different orderings
                retried=False
                for alt in ['height','width','area_asc']:
                    if time.time()>deadline: break
                    alt_order=_order(types, alt)
                    # failing type first
                    alt_order=[fail_type]+[t for t in alt_order if t is not fail_type]
                    trial2=[]; ok2=True; start2=len(pk.entries)
                    for t in alt_order:
                        for _ in range(t['qty']):
                            res=pk.place_one(t)
                            if res is None: ok2=False; break
                            adeg,hull_pts=res
                            minx=min(x for x,y in hull_pts); miny=min(y for x,y in hull_pts)
                            maxx=max(x for x,y in hull_pts); maxy=max(y for x,y in hull_pts)
                            e={'type':t['id'],'adeg':adeg,'x0':minx,'y0':miny,'w':maxx-minx,'h':maxy-miny,
                               'hull':hull_pts,'poly':_ShapelyPolygon(hull_pts) if HAVE_SHAPELY else None}
                            pk.entries.append(e); trial2.append((t,adeg,hull_pts))
                        if not ok2: break
                    if ok2:
                        info.extend(trial2); nsets+=1; retried=True; break
                    best_partial=max(best_partial,len(trial2))
                    del pk.entries[start2:]
                if not retried:
                    exhausted=True
                    break
                continue
            info.extend(trial); nsets+=1
    except Timeout:
        # entries may hold a partial extra set placed before the deadline
        best_partial=max(best_partial,len(pk.entries)-nsets*per_set)
    state={'types':types,'pk':pk,'order':order,'nsets':nsets,'info':info,
           'best_partial':best_partial}
    return nsets, info, pk, exhausted, best_partial/per_set if per_set else 0.0, state


def mix_greedy(data, angles, K, deadline, seed=None, sigma=0.5, sel_top=False):
    """Mixed-pieces run targeting exactly K complete sets (v5, 2026-12-15).

    All copies of K sets are placed in one stream sorted by piece area
    descending (or area*lognormal(0,sigma) with a fixed seed), skipping
    pieces that do not fit; complete sets are counted at the end and excess
    copies truncated. Dropping per-set discipline lets large pieces claim
    space first across all sets. Targeting K=incumbent+1 is essential:
    untargeted mixing (K=UB+2) collapses. Returns (n_complete, info) with
    info truncated to exactly n_complete sets worth of every type; set_id
    assignment is round-robin per type in emit()."""
    L,W=data['L'],data['W']
    types=[prep_piece(p) for p in data['pieces']]
    if sel_top:
        # seltop1: only the largest-area type gets diagonal angles too.
        # Measured deficit <= base 4-angle attempt on 4/4 files at similar
        # cost; set_000007 K13 deficit 21 -> 4 (seed4: deficit 1).
        pk=Packer(L,W,types,(0,45,90,135,180,225,270,315),deadline)
        top_id=max(types, key=lambda t:t['area'])['id']
        pk.angle_filter=lambda t: (0,45,90,135,180,225,270,315) if t['id']==top_id else angles
    else:
        pk=Packer(L,W,types,angles,deadline)
    if seed is None:
        key={t['id']:t['area'] for t in types}
    else:
        rng=random.Random(1000+seed)
        key={t['id']:t['area']*math.exp(rng.gauss(0.0,sigma)) for t in types}
    copies=[]
    for t in types: copies+=[t]*(t['qty']*K)
    copies.sort(key=lambda t:-key[t['id']])
    placed=[]; counts={}
    for t in copies:
        if time.time()>deadline: break
        try:
            res=pk.place_one(t)
        except Timeout:
            break
        if res is None:
            # Early abort: K complete sets need every copy placed, so the
            # first skipped piece proves this attempt cannot reach K.
            # Callers only target K=incumbent+1, so the truncated candidate
            # can never beat the incumbent; stopping here funds more seeds.
            break
        adeg,hull_pts=res
        minx=min(x for x,y in hull_pts); miny=min(y for x,y in hull_pts)
        maxx=max(x for x,y in hull_pts); maxy=max(y for x,y in hull_pts)
        pk.entries.append({'type':t['id'],'adeg':adeg,'x0':minx,'y0':miny,
                           'w':maxx-minx,'h':maxy-miny,'hull':hull_pts,
                           'poly':_ShapelyPolygon(hull_pts) if HAVE_SHAPELY else None})
        placed.append((t,adeg,hull_pts)); counts[t['id']]=counts.get(t['id'],0)+1
    n=min(counts.get(t['id'],0)//t['qty'] for t in types)
    keep=[]; seen={}
    for item in placed:
        t=item[0]; seen[t['id']]=seen.get(t['id'],0)+1
        if seen[t['id']]<=n*t['qty']: keep.append(item)
    return n, keep

# ---------------- global verification (true polygons) ----------------

def _true_geom(t, adeg, hull_pts):
    """Reconstruct the emitted geometry: ('poly', verts) or ('circle', cx, cy, r)."""
    minx=min(x for x,y in hull_pts); miny=min(y for x,y in hull_pts)
    maxx=max(x for x,y in hull_pts); maxy=max(y for x,y in hull_pts)
    if t.get('circle') is not None:
        return ('circle',(minx+maxx)/2,(miny+maxy)/2,t['circle'])
    r=t['rots'][adeg]; ox,oy=r['off']; Tx=minx-ox; Ty=miny-oy
    ang=r['ang']; c,sn=math.cos(ang),math.sin(ang)
    return ('poly',[(px*c-py*sn+Tx, px*sn+py*c+Ty) for (px,py) in t['verts']])

def _point_in_poly(pt, poly):
    x,y=pt; inside=False; n=len(poly)
    for i in range(n):
        x1,y1=poly[i]; x2,y2=poly[(i+1)%n]
        if (y1>y)!=(y2>y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: inside=not inside
    return inside

def _geom_bbox(g):
    if g[0]=='circle': return (g[1]-g[3],g[2]-g[3],g[1]+g[3],g[2]+g[3])
    xs=[p[0] for p in g[1]]; ys=[p[1] for p in g[1]]
    return (min(xs),min(ys),max(xs),max(ys))

def _geom_dist(g1, g2):
    if g1[0]=='circle' and g2[0]=='circle':
        return math.hypot(g1[1]-g2[1],g1[2]-g2[2])-g1[3]-g2[3]
    if g1[0]=='circle' or g2[0]=='circle':
        c=g1 if g1[0]=='circle' else g2; poly=(g2 if g1[0]=='circle' else g1)[1]
        if _point_in_poly((c[1],c[2]), poly): return -c[3]
        n=len(poly)
        return min(_pt_seg_dist(c[1],c[2],*poly[i],*poly[(i+1)%n]) for i in range(n))-c[3]
    A,B=g1[1],g2[1]
    if _point_in_poly(A[0],B) or _point_in_poly(B[0],A): return 0.0
    best=1e18; n,m=len(A),len(B)
    bsegs=[(B[j],B[(j+1)%m],min(B[j][0],B[(j+1)%m][0]),min(B[j][1],B[(j+1)%m][1]),
            max(B[j][0],B[(j+1)%m][0]),max(B[j][1],B[(j+1)%m][1])) for j in range(m)]
    for i in range(n):
        a1,a2=A[i],A[(i+1)%n]
        ax0,ax1=min(a1[0],a2[0]),max(a1[0],a2[0]); ay0,ay1=min(a1[1],a2[1]),max(a1[1],a2[1])
        lim=min(best,GAP)
        for (b1,b2,bx0,by0,bx1,by1) in bsegs:
            if bx0-ax1>=lim or ax0-bx1>=lim or by0-ay1>=lim or ay0-by1>=lim: continue
            d=_seg_seg_dist(a1,a2,b1,b2)
            if d<best:
                best=d; lim=min(best,GAP)
                if best==0.0: return 0.0
    return best

def verify_info(data, info):
    """Brute-force check on true geometry. Returns (ok, min_gap, message)."""
    L,W=data['L'],data['W']
    per_set=sum(p['quantity'] for p in data['pieces'])
    if len(info)%per_set!=0: return (False,0.0,f"piece count {len(info)} not multiple of {per_set}")
    need={p['id']:p['quantity'] for p in data['pieces']}
    nsets=len(info)//per_set
    cnt={}
    for (t,adeg,hp) in info: cnt[t['id']]=cnt.get(t['id'],0)+1
    want={pid:q*nsets for pid,q in need.items()}
    if cnt!=want: return (False,0.0,f"incomplete: {cnt} != {want}")
    geoms=[]; boxes=[]
    for (t,adeg,hp) in info:
        g=_true_geom(t,adeg,hp); bb=_geom_bbox(g)
        if bb[0]<-1e-9 or bb[1]<-1e-9 or bb[2]>L+1e-9 or bb[3]>W+1e-9:
            return (False,0.0,f"{t['id']} out of bounds {bb}")
        geoms.append(g); boxes.append(bb)
    # spatial grid: only pairs whose bboxes (expanded by GAP) share a cell can
    # violate the gap; all other pairs are >=GAP apart by bbox separation.
    cell=250.0; grid={}
    for i,bb in enumerate(boxes):
        for cx in range(int((bb[0]-GAP)//cell),int((bb[2]+GAP)//cell)+1):
            for cy in range(int((bb[1]-GAP)//cell),int((bb[3]+GAP)//cell)+1):
                grid.setdefault((cx,cy),[]).append(i)
    pairs=set()
    for idxs in grid.values():
        for a in range(len(idxs)):
            for b in range(a+1,len(idxs)):
                i,j=idxs[a],idxs[b]
                if i!=j: pairs.add((min(i,j),max(i,j)))
    min_gap=1e18
    for (i,j) in pairs:
        bi,bj=boxes[i],boxes[j]
        dx=max(bj[0]-bi[2], bi[0]-bj[2]); dy=max(bj[1]-bi[3], bi[1]-bj[3])
        if dx>=GAP or dy>=GAP: continue
        d=_geom_dist(geoms[i],geoms[j])
        if d<min_gap: min_gap=d
        if d<GAP-1e-9:
            return (False,d,f"gap {d:.6f} < {GAP} between #{i} and #{j}")
    return (True,min_gap,"ok")

def solve_file_legacy(input_path, time_limit=110, verbose=False, safe=1.03):
    """Legacy hull solver (v4-v6 scheduler), now the fallback engine.

    What the v3 laptop benchmark (8 files, --time-limit 110) showed:
    - set_000002 n=18 (v1: 22): slow tier, soft=60s stopped the queue after
      height, so width/perim/area_asc -- the restarts that found v1's extra
      sets -- never ran. A soft budget must not cut the deterministic suite.
    - set_000000 n=23 in 75.5s, set_000005 48.0s, set_000006 20.2s: fast
      tier raced 8-13 seeds with no improvement (patience 10 + repeated
      near-miss extensions). Runtime tie-break burned for nothing.
    - set_000007 n=12 found by seed7 at t=58.2s: fast racing does pay, but
      only if the queue actually reaches seed7. Patience must allow >=7
      non-improving seeds before it, and the soft budget must not cut in
      before seed7 starts (~7 decoder runs in).

    Rules (budgets scale linearly with time_limit; numbers for default 110s,
    reserve = verify time, hard = 110 - reserve ~= 104.5s):
    1. Area run first, capped at 60% of hard (~63s). Measure d0 and whether
       it exhausted or timed out. --safe is applied before anything runs.
    2. Tier by d0:
       - fast (exhausted, d0<=12s): race noise seeds 1..8 first (same seed
         order/sigmas as v3, so seed7 keeps its identity), then height,
         width, seeds 9.., perim, area_asc. Patience 7 non-improving noise
         runs -- seed7 is the 7th run, reached with 6 failures banked.
         Soft budget max(40s, 7.5*d0) capped at 75s: relative to d0 so a
         slower machine still reaches seed7, absolute floor so a very fast
         decoder (set_000006, d0=1.4s) is patience-bound, not soft-bound.
         After an improvement patience drops to 3: hunt briefly for one
         more, do not restart a full 7-seed drought.
       - medium (exhausted, 12<d0<=25s) and slow (d0>25s or area timeout):
         run the FULL deterministic suite height/width/perim/area_asc
         regardless of any soft budget, bounded only by hard and a
         fair-share per-run cap: each deterministic run may use at most
         (hard - elapsed) / (deterministic runs remaining, incl. itself),
         recomputed before every run, so time a run does not use is
         redistributed to the rest and all four orders always start.
         A truncated run still contributes its completed sets. Noise seeds
         run only after the suite, only if at least 0.8*d0 remains before
         hard, and (slow tier) only if d0<=30s -- a slower decoder cannot
         finish a seed anyway. Noise phase: patience 6 (medium) / 4
         (slow), soft 75s (medium) / hard (slow).
    3. Near-miss extension: at most ONCE per file, +15s to soft (capped at
       hard), only when a run at the incumbent level (n2>=best_n) placed
       >=90% of an extra set. Improvement also extends soft by 15s, at
       most once. Patience still binds in fast tier, so an extension
       cannot resurrect a long drought (set_000000 area near=0.95).
    4. Early stops: n reaches the area/hull UB; patience exhausted (fast:
       stop entirely, deterministic tail included -- runtime first once 7
       seeds failed; medium/slow: patience only stops the noise phase,
       never the deterministic suite); less than 0.5*d0 of soft left.
    5. Candidates verified best-first on true polygons at the --safe gap;
       returned incumbent always verified (whole sets truncated on
       failure). Hard cap never exceeded except the reserved verify.
    """
    set_safe(safe)
    t0=time.time()
    data=json.load(open(input_path))
    per_set=sum(p['quantity'] for p in data['pieces'])
    types0=[prep_piece(p) for p in data['pieces']]
    A_area=sum(t['area']*t['qty'] for t in types0)
    A_hull=sum(poly_area(t['hull'])*t['qty'] for t in types0)
    UB=min(int(data['L']*data['W']//A_area), int(data['L']*data['W']//A_hull))
    reserve=min(10.0,max(1.0,0.05*time_limit))
    hard=time_limit-reserve
    scale=time_limit/110.0
    candidates=[]  # (n, info)
    if verbose: print(f"  safe={SAFE:.2f} hard={hard:.0f}s UB={UB}")
    # 1. area run, capped so a slow decoder cannot eat the whole budget
    n,info,pk,exh,near,area_state=greedy(data, ANGLES, ('det','area'), t0+0.60*hard)
    d0=time.time()-t0; candidates.append((n,info)); best_n=n
    if verbose: print(f"  run area: n={n} t={d0:.1f}s exhausted={exh} near={near:.2f}")
    sigmas=(0.7,0.3,1.0,0.5)
    def noise(k): return ('noise',k,sigmas[(k-1)%len(sigmas)])
    det_suite=[('det','height'),('det','width'),('det','perim'),('det','area_asc')]
    extended=False  # near-miss / improvement extension spent (once per file)
    def maybe_extend(soft, why):
        nonlocal extended
        if extended or soft>=hard: return soft
        extended=True
        soft=min(hard,soft+15*scale)
        if verbose: print(f"  {why}: soft budget -> {soft:.0f}s (one-time)")
        return soft
    def run_one(spec, deadline):
        """Run one queue entry; update best_n; return (n2, near2, improved)."""
        nonlocal best_n
        label=spec[1] if spec[0]=='det' else f"seed{spec[1]} sigma={spec[2]}"
        n2,info2,pk2,exh2,near2,_st=greedy(data, ANGLES, spec, deadline)
        candidates.append((n2,info2))
        improved=n2>best_n
        if improved: best_n=n2
        if verbose: print(f"  run {label}: n={n2} t={time.time()-t0:.1f}s exhausted={exh2} near={near2:.2f}")
        return n2,near2,improved
    # 1a. Continuation: area run cut by the 60% cap while still far from
    # the UB means the fabric is not full, the decoder is just slow.
    # Restarting other orders cannot finish either, so resume this very
    # greedy run to the hard cap (n only grows). Wide-benchmark evidence:
    # set_000250 13->15, set_000650 9->12, set_000950 15->18. The
    # n < 0.75*UB condition protects the runtime tie-break on files like
    # set_000002 (22/29=0.76) where stopping early is right; mixK then
    # gets the remaining budget instead.
    if not exh and n < 0.75*UB:
        # Reserve the last ~35s (scaled) for mixK: continuation to the hard
        # cap starved mixK entirely on set_000250, where mixK area K16
        # passes standalone (incumbent was 15). If mixK fails there, the
        # tier phase below can still spend what remains.
        cont_deadline=max(t0+0.60*hard+5*scale, t0+hard-35*scale)
        if verbose: print(f"  continuation: n={n} < 0.75*UB={0.75*UB:.1f}, resuming area greedy, mixK reserve kept")
        n,info,pk,exh,near,area_state=greedy(data, ANGLES, ('det','area'),
                                              cont_deadline, state=area_state)
        candidates.append((n,info)); best_n=max(best_n,n)
        d0=time.time()-t0
        if verbose: print(f"  run area+cont: n={n} t={d0:.1f}s exhausted={exh} near={near:.2f}")
    # 1b. mixK phase (v5): target best_n+1 sets with mixed pieces. This was
    # the largest single gain measured (8-file total 129 -> 134, no file
    # regressing) and is cheap on fast files, so it runs before racing.
    # Phase deadline reserves racing time on fast/medium files; a slow
    # area run that timed out past half the budget gives mixK everything
    # left (the deterministic suite cannot finish then anyway).
    if best_n<UB:
        elapsed=time.time()-t0
        if not exh and elapsed>=0.5*hard:
            mix_deadline=t0+hard
        elif d0<=12*scale:
            mix_deadline=t0+max(50*scale, elapsed+25*scale)
        elif d0<=25*scale:
            mix_deadline=t0+max(85*scale, elapsed+20*scale)
        else:
            mix_deadline=t0+hard
        mix_deadline=min(mix_deadline, t0+hard)
        attempt_cap=max(20*scale, 2.2*d0)
        # Jump attempt: when the incumbent is far below a ~64%-utilisation
        # target (slow area run / continuation files), climbing one K at a
        # time burns an attempt per rung. One area attempt straight at the
        # target K: set_000250 K27 (64.3% util) and set_000950 K19 pass
        # standalone. Failure early-aborts and the climb below still runs.
        area_ub=int(data['L']*data['W']//A_area)
        k_jump=min(UB, int(0.64*area_ub))
        if k_jump>best_n+1 and time.time()<mix_deadline:
            # cap the jump at half the remaining mix budget so a timeout
            # still leaves room for the ordinary climb (set_000250 K28
            # timed out under load and ate the whole reserve)
            dl=min(mix_deadline, time.time()+min(max(attempt_cap,30*scale),
                                                  0.5*(mix_deadline-time.time())))
            n2,info2=mix_greedy(data, ANGLES, k_jump, dl)
            candidates.append((n2,info2))
            if verbose: print(f"  run mixK{k_jump} jump area: n={n2} t={time.time()-t0:.1f}s")
            if n2>best_n: best_n=n2
            else:
                # Jump can overshoot (set_000450: K24/23/22 fail, K21
                # passes): step down up to 3 rungs before the climb.
                for k_down in range(k_jump-1, max(best_n+1, k_jump-4), -1):
                    if time.time()>=mix_deadline: break
                    dl=min(mix_deadline, time.time()+min(max(attempt_cap,30*scale),
                                                          0.5*(mix_deadline-time.time())))
                    n2,info2=mix_greedy(data, ANGLES, k_down, dl)
                    candidates.append((n2,info2))
                    if verbose: print(f"  run mixK{k_down} jump-down area: n={n2} t={time.time()-t0:.1f}s")
                    if n2>best_n:
                        best_n=n2; break
        # Climb: area attempt at K=best+1; on failure, noise seeds 1..8
        # sigma=0.5 at the same K (seed2 rescued set_000006, seed6 passes
        # set_000004 K12; early abort in mix_greedy makes failed seeds
        # cheap). Any success restarts the climb at the new K.
        while best_n<UB and time.time()<mix_deadline:
            K=best_n+1
            dl=min(mix_deadline, time.time()+attempt_cap)
            n2,info2=mix_greedy(data, ANGLES, K, dl)
            candidates.append((n2,info2))
            if verbose: print(f"  run mixK{K} area: n={n2} t={time.time()-t0:.1f}s")
            if n2>best_n:
                best_n=n2; continue
            climbed=False
            # seltop1 area attempt: same cost class as a base attempt,
            # different geometry (largest type may rotate diagonally)
            if time.time()<mix_deadline:
                dl=min(mix_deadline, time.time()+max(15*scale,1.6*d0))
                n2,info2=mix_greedy(data, ANGLES, K, dl, sel_top=True)
                candidates.append((n2,info2))
                if verbose: print(f"  run mixK{K} seltop: n={n2} t={time.time()-t0:.1f}s")
                if n2>best_n:
                    best_n=n2; continue
            for seed in range(1,9):
                if time.time()>=mix_deadline: break
                dl=min(mix_deadline, time.time()+max(15*scale,1.6*d0))
                n2,info2=mix_greedy(data, ANGLES, K, dl, seed=seed, sigma=0.5)
                candidates.append((n2,info2))
                if verbose: print(f"  run mixK{K} noise{seed}: n={n2} t={time.time()-t0:.1f}s")
                if n2>best_n:
                    best_n=n2; climbed=True; break
            # seltop noise only after all base seeds: interleaving starved
            # base seed6 on set_000004 (the seed that passes K12)
            if not climbed:
                for seed in range(1,5):
                    if time.time()>=mix_deadline: break
                    dl=min(mix_deadline, time.time()+max(15*scale,1.6*d0))
                    n2,info2=mix_greedy(data, ANGLES, K, dl, seed=seed, sigma=0.5, sel_top=True)
                    candidates.append((n2,info2))
                    if verbose: print(f"  run mixK{K} seltop noise{seed}: n={n2} t={time.time()-t0:.1f}s")
                    if n2>best_n:
                        best_n=n2; climbed=True; break
            if not climbed: break
    # 2. tier dispatch
    if exh and d0<=12*scale:
        tier='fast'
        soft=min(hard,60*scale,max(40*scale,6.0*d0))
        patience=7
        queue=[noise(k) for k in range(1,9)]+[('det','height'),('det','width')]+\
              [noise(k) for k in range(9,25)]+[('det','perim'),('det','area_asc')]
        run_cap=max(10*scale,1.6*d0)
        if verbose: print(f"  tier=fast d0={d0:.1f}s soft={soft:.0f}s patience={patience} run_cap={run_cap:.0f}s")
        since_improve=0
        for spec in queue:
            if best_n>=UB: break
            elapsed=time.time()-t0
            if elapsed>=soft or soft-elapsed<0.5*d0: break
            if since_improve>=patience: break  # drought: stop, tail included
            n2,near2,improved=run_one(spec, min(t0+soft, time.time()+run_cap))
            if improved:
                since_improve=0; patience=3  # brief hunt for one more
                soft=maybe_extend(soft,"improvement")
            else:
                since_improve+=1
                if n2>=best_n and near2>=0.9:
                    soft=maybe_extend(soft,f"near-miss {near2:.2f}")
    else:
        tier='medium' if (exh and d0<=25*scale) else 'slow'
        noise_soft=min(hard,75*scale) if tier=='medium' else hard
        patience=6 if tier=='medium' else 4
        if verbose: print(f"  tier={tier} d0={d0:.1f}s det_suite=fair-share noise_soft={noise_soft:.0f}s patience={patience}")
        # 2a. deterministic suite, fair-share cap, no soft budget.
        # If the area run itself timed out past half the hard budget, other
        # orders cannot finish either (set_000002: area n=22 at 63s, four
        # 10s-capped det runs added nothing) -- keep the incumbent and stop.
        det_since_improve=0
        for i,spec in enumerate(det_suite):
            if not exh and (time.time()-t0)>=0.5*hard:
                if verbose: print("  det suite skipped: area run timed out past half budget")
                break
            if det_since_improve>=2:
                if verbose: print("  det suite stopped: 2 orders without improvement")
                break
            if best_n>=UB: break
            elapsed=time.time()-t0
            remaining=hard-elapsed
            if remaining<=0: break
            cap=remaining/(len(det_suite)-i)
            if verbose: print(f"  det {spec[1]}: fair-share cap={cap:.0f}s (remaining {remaining:.0f}s)")
            n2,near2,improved=run_one(spec, time.time()+cap)
            if improved:
                det_since_improve=0
                noise_soft=maybe_extend(noise_soft,"improvement")
            else:
                det_since_improve+=1
        # 2b. noise only with real time left and a decoder that can finish
        since_improve=0
        for k in range(1,15):
            if best_n>=UB: break
            elapsed=time.time()-t0
            if elapsed>=noise_soft or hard-elapsed<0.8*d0: break
            if tier=='slow' and d0>30*scale: break
            if since_improve>=patience: break
            run_cap=max(10*scale,1.6*d0)
            n2,near2,improved=run_one(noise(k), min(t0+noise_soft, time.time()+run_cap))
            if improved:
                since_improve=0
                noise_soft=maybe_extend(noise_soft,"improvement")
            else:
                since_improve+=1
                if n2>=best_n and near2>=0.9:
                    noise_soft=maybe_extend(noise_soft,f"near-miss {near2:.2f}")
    # 3. verify candidates best-first; truncate whole sets on failure
    candidates.sort(key=lambda c:-c[0])
    for (n,info) in candidates:
        while True:
            ok,min_gap,msg=verify_info(data,info)
            if ok:
                if verbose: print(f"  verify: n={len(info)//per_set} min_gap={min_gap:.4f} safe={SAFE:.2f} ok")
                return len(info)//per_set, info, data, time.time()-t0
            print(f"  WARNING verify failed ({msg}); truncating one set", file=sys.stderr)
            if len(info)<=per_set:
                return 0, [], data, time.time()-t0
            keep_n=len(info)//per_set-1; seen={}; trimmed=[]
            qty={p['id']:p['quantity'] for p in data['pieces']}
            for item in info:
                tid=item[0]['id']; seen[tid]=seen.get(tid,0)+1
                if seen[tid]<=keep_n*qty[tid]: trimmed.append(item)
            info=trimmed
    return 0, [], data, time.time()-t0

def solve_file(input_path, time_limit=110, verbose=False, safe=1.03):
    """Hybrid solver: PackingSolver (official MIT package) main engine,
    legacy hull/mixK solver as fallback. Lexicographic: n first.

    PackingSolver phase (strip OpenDimensionX on true concave polygons,
    continuous rotation, spacing = safe): first attempt targets
    K70 = ceil(0.70 * L * W / A_set) complete sets with a 70s-scaled
    budget and early stop on fit; success climbs K+1 (25s-scaled per
    attempt) while time remains, failure steps down to K70-1 / K70-2.
    Every candidate is verified globally on true polygons before it can
    become the incumbent. If the package is unavailable, the phase finds
    nothing, or the best utilisation is under 60% with real time left,
    the legacy solver runs with the remaining budget and the better
    verified result wins. --safe 2.03 works unchanged (spacing 2.03).
    """
    set_safe(safe)
    t0 = time.time()
    try:
        from packingsolver_engine import (HAVE_PACKINGSOLVER, ps_attempt,
                                        ps_attempt_checked,
                                        ps_race, usable_cpus,
                                        effective_workers,
                                        start_race_workers, poll_race,
                                        kill_race)
    except Exception:
        try:
            from solver.packingsolver_engine import (HAVE_PACKINGSOLVER,
                                               ps_attempt,
                                               ps_attempt_checked, ps_race,
                                               usable_cpus,
                                               effective_workers,
                                               start_race_workers, poll_race,
                                               kill_race)
        except Exception:
            HAVE_PACKINGSOLVER = False
    if not HAVE_PACKINGSOLVER:
        if verbose:
            print("  packingsolver package not available; legacy solver only")
        return solve_file_legacy(input_path, time_limit=time_limit,
                                 verbose=verbose, safe=safe)
    data = json.load(open(input_path))
    A_set = sum(poly_area(p['vertices']) * p['quantity']
                for p in data['pieces'])
    area_ub = int(data['L'] * data['W'] // A_set)
    k70 = min(area_ub, math.ceil(0.70 * data['L'] * data['W'] / A_set - 1e-9))
    reserve = min(10.0, max(1.0, 0.05 * time_limit))
    hard = time_limit - reserve
    scale = time_limit / 110.0
    ps_deadline = t0 + min(hard, 104 * scale)
    best_n, best_info = 0, []

    def attempt(k, budget, scheme='default', bin_len=None,
                abort_after=None, abort_xmax=None,
                abort_checkpoints=None, stall_abort=None,
                stall_band=None, band_checkpoints=None):
        nonlocal best_n, best_info
        if k <= best_n or k > area_ub or budget <= 0:
            return False
        if abort_checkpoints or stall_abort or stall_band \
                    or band_checkpoints:
            info, xmax, dt = ps_attempt_checked(
                data, k, budget, safe=SAFE, scheme=scheme,
                bin_len=bin_len, abort_checkpoints=abort_checkpoints,
                stall_abort=stall_abort, stall_band=stall_band,
                band_checkpoints=band_checkpoints)
        else:
            info, xmax, dt = ps_attempt(data, k, budget, safe=SAFE,
                                        scheme=scheme, bin_len=bin_len,
                                        abort_after=abort_after,
                                        abort_xmax=abort_xmax)
        if verbose:
            print(f"  run packingsolver K{k}: "
                  f"{'fit' if info else 'no fit'} xmax={xmax} "
                  f"attempt={dt:.1f}s t={time.time() - t0:.1f}s")
        if not info:
            return False
        ok, min_gap, msg = verify_info(data, info)
        if not ok:
            print(f"  WARNING packingsolver K{k} verify failed ({msg}); "
                  f"discarding", file=sys.stderr)
            return False
        if verbose:
            print(f"  verify: n={k} min_gap={min_gap:.4f} safe={SAFE:.2f} ok")
        best_n, best_info = k, info
        return True

    def attempt_race(k, budget, specs=None):
        nonlocal best_n, best_info
        if k <= best_n or k > area_ub or budget <= 0:
            return False
        if specs:
            # NOTE: spec_check is defined later in solve_file but
            # attempt_race is only called after that definition
            # (closure lookup at call time) -- keep that order.
            # v19 (multi-AI review 2026-12-18): portfolio races run
            # async so the speculative worker is polled during
            # jump/climb/band races instead of only after a blocking
            # ps_race returns -- a spec fit mid-race is accepted and
            # the adaptive kill fires on time. Solo (specs=None)
            # keeps the blocking ps_race path unchanged.
            handle = start_race_workers(data, k, budget, SAFE, specs)
            if handle is None:
                info, xmax, dt, scheme = ps_race(
                    data, k, budget, safe=SAFE, schemes=specs)
            else:
                info = xmax = scheme = None
                dt = budget
                # v19 hardening (multi-AI review): cap the race so
                # budget + teardown (<=4s in kill_race) cannot
                # overrun the solver time limit; reserve 4.5s.
                race_deadline = min(time.time() + budget + 1.0,
                                    t0 + time_limit - 4.5)
                while time.time() < race_deadline:
                    if spec_check():
                        # Speculative fit accepted (best_n == spec_k
                        # >= k); main race no longer needed.
                        kill_race(handle)
                        if verbose:
                            print(f"  race packingsolver K{k}: "
                                  f"superseded by speculative "
                                  f"K{best_n} t={time.time() - t0:.1f}s")
                        return True
                    res = poll_race(handle, timeout=0.25)
                    if res is not None:
                        info, xmax, dt, scheme = res
                        break
                kill_race(handle)
                # Final drain: a spec fit queued while the main race
                # finished must not be lost.
                if not info and spec_check():
                    return True
        else:
            info, xmax, dt, scheme = ps_race(data, k, budget, safe=SAFE,
                                             schemes=specs)
        if verbose:
            print(f"  race packingsolver K{k}: "
                  f"{'fit '+str(scheme) if info else 'no fit'} "
                  f"attempt={dt:.1f}s t={time.time() - t0:.1f}s")
        if not info:
            return False
        ok, min_gap, msg = verify_info(data, info)
        if not ok:
            print(f"  WARNING packingsolver K{k} verify failed ({msg}); "
                  f"discarding", file=sys.stderr)
            return False
        if verbose:
            print(f"  verify: n={k} min_gap={min_gap:.4f} safe={SAFE:.2f} ok")
        best_n, best_info = k, info
        return True

    # v9 schedule: K70 first attempt capped at 35s (median time-to-fit
    # ~12s) to reserve the rest for a 3-scheme race on the climb attempt,
    # which is where the weak files are decided (450K27 needs ~50s+
    # additive; 25s climb caps in v7 never reached it).
    # v14 (8-core judge machine): on >=8 effective CPUs every stage runs
    # a probe-calibrated portfolio of up to 6 workers (main process only
    # waits; headroom for memory/thermal contention). Each portfolio contains
    # the exact v13 winning spec for that stage, so on a true 8-core
    # machine the winner keeps a full core and the extra workers only
    # add trajectory diversity. Machines <8 CPUs keep the v13 solo
    # schedule unchanged. Specs: (label, scheme, bin_len, axis, bin_wid).
    # HACKATHON_MANY_CORE_MIN only lowers the threshold for scaled-down
    # simulation on fewer cores (worker count scales with it); the
    # production default stays 8 so <8-core machines keep v13 solo.
    import os as _os
    # Worker count is calibrated by a throughput probe when >=8 CPUs
    # are declared (a hidden quota makes affinity lie; see
    # effective_workers). <8 declared CPUs: probe skipped, solo v13.
    n_workers = effective_workers()
    many_core = n_workers >= 3
    L, W = data['L'], data['W']
    # v17 (direction A, multi-AI reviewed 2026-12-18): speculative early-start defX1.03 worker
    # targeting K_spec = K75+1, many-core only. Guard util(K_spec)<=83%
    # excludes large-per-set weak files (150/350/550/750/006: 84-93%).
    # HACKATHON_SPECULATIVE: 0=off, 1=spawn at t0 (A1), 2=after K70 (A2).
    # While it runs, other portfolios lose one worker so total worker
    # count is unchanged (A1/A2 as proposed; A3 = no reduction, env 3).
    _spec_mode = int(_os.environ.get('HACKATHON_SPECULATIVE', '2'))
    _k75_pre = min(area_ub, math.ceil(0.75 * L * W / A_set - 1e-9))
    spec_k = _k75_pre + 1
    _spec_util = spec_k * A_set / (L * W)
    _per_set = A_set / (L * W)
    spec_eligible = (many_core and _spec_mode > 0 and spec_k <= area_ub
                     and _spec_util <= 0.83
                     and (_spec_util <= 0.81 or _per_set <= 0.06))
    spec_handle = None
    spec_compact_done = False
    spec_done = False
    spec_spawn_t = None
    spec_adaptive_killed = False
    eff_workers = (n_workers - 1 if spec_eligible and _spec_mode != 3
                   else n_workers)

    def spec_spawn():
        nonlocal spec_handle, spec_done, spec_spawn_t
        if not spec_eligible or spec_handle is not None or spec_done:
            return
        if time.time() - t0 > 20 * scale:
            # Spawn budget (multi-AI review): a late trajectory
            # cannot fit before the deadline; keep the worker for
            # climb/band races instead.
            spec_done = True
            if verbose:
                print(f"  speculative K{spec_k} skipped: spawn budget "
                      f"exceeded t={time.time() - t0:.1f}s")
            return
        budget = ps_deadline - time.time()
        spec_spawn_t = time.time()
        spec_handle = start_race_workers(
            data, spec_k, budget, SAFE,
            [('defX1.03spec', 'default', L * 1.03, 'x', None)],
            progress=True)
        if verbose:
            print(f"  speculative defX1.03 K{spec_k} spawned "
                  f"t={time.time() - t0:.1f}s budget={budget:.1f}s "
                  f"handle={'ok' if spec_handle else 'FAILED'}")

    def spec_kill(why):
        nonlocal spec_handle, spec_done
        if spec_handle is not None:
            if verbose:
                print(f"  speculative K{spec_k} kill ({why}) "
                      f"t={time.time() - t0:.1f}s")
            kill_race(spec_handle)
            spec_handle = None
        spec_done = True

    def spec_accept(info, label):
        nonlocal best_n, best_info
        ok, min_gap, msg = verify_info(data, info)
        if not ok:
            print(f"  WARNING speculative K{spec_k} verify failed "
                  f"({msg}); discarding", file=sys.stderr)
            return False
        if verbose:
            print(f"  speculative fit {label}: n={spec_k} "
                  f"min_gap={min_gap:.4f} t={time.time() - t0:.1f}s")
        best_n, best_info = spec_k, info
        return True

    def spec_check(timeout=0.0):
        # Poll speculative worker; accept a verified fit. Returns True
        # if best_n just became spec_k.
        nonlocal spec_handle, spec_done, spec_adaptive_killed, spec_compact_done
        if spec_handle is None:
            return False
        if best_n >= spec_k:
            spec_kill('incumbent reached spec_k')
            return False
        res = poll_race(spec_handle, timeout=timeout)
        # v18 adaptive kill (probe 2026-12-18, multi-AI reviewed):
        # defX1.03 K+1 trajectories for band files 007/003/850 were
        # dead at 100s; R2 re-measure 2026-12-18 (v22) showed 450K29
        # actually fits (-2.74mm @90s, verify PASS) and 950K23 reaches
        # excess 3.27mm @105s -- both excess <=94mm at 65s, so this
        # kill (65s, >110mm/no complete) spares them and still cuts
        # truly dead 500K11 (no complete in 105s). Kill a spec
        # worker still >110mm excess (or no complete) 65s after spawn
        # so its core returns to a fresh band spec instead of burning
        # the whole budget on a dead trajectory.
        if (res is None and spec_handle is not None
                and spec_spawn_t is not None
                and time.time() - spec_spawn_t >= 65 * scale
                and (spec_handle.get('best_xmax') is None
                     or spec_handle['best_xmax'] > L + 110)):
            spec_adaptive_killed = True
            spec_kill('adaptive: excess>110mm/no complete at 65s')
            return False
        if res is None:
            # v28 compaction final stage (multi-AI ranked #1
            # 2026-12-18): spec snapshot excess<=15mm, incumbent at
            # spec_k-1, >=28s left -> main process (the otherwise idle
            # 8th core) runs penalty-ramp compaction on the snapshot
            # while race/spec workers keep running; a fit is accepted
            # only after the same independent verify_info as any
            # PackingSolver fit. One shot; HACKATHON_COMPACTION=0 off.
            snap = spec_handle.get('snapshot') if spec_handle else None
            remaining = ps_deadline - time.time()
            if (not spec_compact_done and snap is not None
                    and best_n == spec_k - 1
                    and snap[0] - L <= 15 and remaining >= 28 * scale
                    and _os.environ.get('HACKATHON_COMPACTION', '1') != '0'):
                spec_compact_done = True
                secs = min(remaining - 3 * scale, 45 * scale)
                if verbose:
                    print(f"  compaction stage K{spec_k}: snapshot "
                          f"excess={snap[0] - L:.2f}mm secs={secs:.0f} "
                          f"t={time.time() - t0:.1f}s")
                try:
                    try:
                        from compaction import compact_to_info
                    except Exception:
                        from solver.compaction import compact_to_info
                    info_c = compact_to_info(
                        data, snap[2], snap[1], secs, seed=1,
                        label=f'compactK{spec_k}')
                except Exception as exc:
                    info_c = None
                    if verbose:
                        print(f"  compaction stage error: {exc}")
                if info_c and spec_accept(info_c, 'compaction'):
                    spec_kill('compaction fit')
                    return True
                if verbose:
                    print(f"  compaction stage no fit "
                          f"t={time.time() - t0:.1f}s")
            return False
        info, xmax, dt, label = res
        spec_handle = None
        spec_done = True
        if info and spec_k > best_n:
            return spec_accept(info, label)
        if verbose:
            print(f"  speculative K{spec_k} finished no fit "
                  f"t={time.time() - t0:.1f}s")
        return False

    if _spec_mode in (1, 3):
        spec_spawn()

    # Ordered by proven value so a probe-calibrated worker count below
    # 7 still keeps the specs that actually fit weak files.
    weak_specs = [
        ('defX1.02', 'default', L * 1.02, 'x', None),        # fits 550K10
        ('defX1.10', 'default', L * 1.10, 'x', None),        # fits 750K9
        ('defX1.04', 'default', L * 1.04, 'x', None),        # fits 150K9 solo 72.8-80.1s (replicated 2026-12-17)
        ('defX1.03', 'default', L * 1.03, 'x', None),        # fits 006K16 solo 86.7-90.2s (replicated 2026-12-17)
        # 350's best spec must sit inside the probe-reachable worker
        # count: the probe burns 7 processes, so ratio <= ~7 and
        # floor(ratio*0.9) <= 6 (typically 5 at ratio 6.0-6.6); a 7th
        # spec would never run. The two Y1.04 specs below are backup
        # trajectories for 150, already covered by defX1.04 above.
        # v30 (multi-AI flag scan): manyhiY1.08 beat addtY1.08 on
        # 350 K10 head-to-head solo 105s same machine/day (excess
        # 83.15 vs 97.47mm, first complete 32.7 vs 48.7s; 99.07mm
        # @~46.5s replicated 3x) under a 1.5-CPU quota, so absolute
        # excess is far above the v25 diag (54.89mm) -- only the
        # relative ranking is claimed. manyhi takes the 5th slot so
        # a 5-worker probe still runs it for 350; addtY1.08 (proven
        # v25 trajectory) stays 6th, defY1.04 drops to 7th (150 is
        # already covered by defX1.04 above). Incumbent is secured
        # before this race, so reordering cannot regress n.
        ('manyhiY1.08', 'default_manyhi', None, 'y', W * 1.08),
        ('addtY1.08', 'additive_tight', None, 'y', W * 1.08),  # 350 excess 54.9mm@105s still dropping 6.2mm/20s (v25 diag; defX1.03/1.04 no complete, defY1.04 first complete 104s excess 60)
        ('defY1.04', 'default', None, 'y', W * 1.04),        # 150 excess 3.3mm
        ('xfineY1.04', 'default_xfine', None, 'y', W * 1.04),
    ][:eff_workers]
    # Next-weak band (v16, incumbent 75-78%): these files never got a
    # relaxed-bin K+1 attempt before (weak cascade stopped at <75%).
    # Probe 2026-12-18: set_000100 K17 defX1.03 FIT excess -2.74mm at
    # 95.9s (verify min_gap 1.0311); addtY1.08 was the most stable spec
    # across 100/007/950/450 (excess 16.5/31.7/24.1/105.5mm at 100/100/
    # 100/65s). Order keeps proven band specs inside the probe-reachable
    # worker count and retains the exact-bin climb spec as insurance.
    # Order per multi-AI review 2026-12-18 (ChatGPT+Gemini+Qwen): the
    # two proven trajectories first, exact-bin climb spec third as
    # insurance, then wide-X and the only Y-axis spec; near-duplicate
    # 1.02/1.04 last so a 5-worker probe cut keeps real diversity.
    band_specs_full = [
        ('defX1.03', 'default', L * 1.03, 'x', None),        # fits 100K17 + 450K29 probes (v22)
        ('addtY1.08', 'additive_tight', None, 'y', W * 1.08),
        ('defX1.00', 'default', None, 'x', None),
        ('defX1.10', 'default', L * 1.10, 'x', None),
        ('defY1.04', 'default', None, 'y', W * 1.04),
        ('defX1.04', 'default', L * 1.04, 'x', None),
        ('defX1.02', 'default', L * 1.02, 'x', None),
    ]
    band_specs = band_specs_full[:eff_workers]
    # Strong-file climb: v13 races plain default (<8) / 3 schemes (>=8)
    # on the exact bin; keep that exact spec first, then relaxed bins.
    climb_specs = [
        ('defX1.00', 'default', None, 'x', None),
        ('addtX1.10', 'additive_tight', L * 1.10, 'x', None),
        ('defX1.02', 'default', L * 1.02, 'x', None),
        ('defX1.10', 'default', L * 1.10, 'x', None),
        ('addtX1.00', 'additive_tight', None, 'x', None),
        ('defY1.04', 'default', None, 'y', W * 1.04),
        ('profitX1.00', 'profit_area', None, 'x', None),
    ][:eff_workers]
    # K70 stage: exact-bin 3 schemes first (current >=8 behaviour),
    # then relaxed-bin trajectories that can fit K70 sooner and free
    # budget for the climb.
    k70_specs = [
        ('defX1.00', 'default', None, 'x', None),
        ('addtX1.00', 'additive_tight', None, 'x', None),
        ('profitX1.00', 'profit_area', None, 'x', None),
        ('defX1.02', 'default', L * 1.02, 'x', None),
        ('defX1.10', 'default', L * 1.10, 'x', None),
        ('defY1.04', 'default', None, 'y', W * 1.04),
        ('addtX1.10', 'additive_tight', L * 1.10, 'x', None),
    ][:n_workers]
    jump_specs = [
        ('addtX1.10', 'additive_tight', L * 1.10, 'x', None),  # v13 jump
        ('defX1.02', 'default', L * 1.02, 'x', None),
        ('defX1.10', 'default', L * 1.10, 'x', None),
        ('defY1.04', 'default', None, 'y', W * 1.04),
        ('addtX1.02', 'additive_tight', L * 1.02, 'x', None),
        ('profitX1.02', 'profit_area', L * 1.02, 'x', None),
        ('addtY1.05', 'additive_tight', None, 'y', W * 1.05),
    ][:eff_workers]
    remaining = ps_deadline - time.time()
    if attempt_race(k70, min(35 * scale, remaining),
                    specs=k70_specs if many_core else None) or \
            attempt_race(k70, ps_deadline - time.time(),
                         specs=k70_specs if many_core else None):
        # Incumbent-first jump (v10): with the K70 incumbent secured, if
        # K75 (sets for >=75% util) skips at least one intermediate rung
        # and >=55s-scaled budget remains, jump straight to K75 solo
        # additive_tight on a relaxed bin (1.1*L; callback still requires
        # xmax <= L). A solo worker gets a full core -- racing schemes
        # split CPU and never fit set_000450 K28, solo fits it in ~69s
        # after a 16s K70. Failure keeps the incumbent; files where
        # K75-best < 2 keep the v9 rung-by-rung climb unchanged.
        if _spec_mode == 2:
            spec_spawn()
        k75 = min(area_ub, math.ceil(0.75 * data['L'] * data['W'] / A_set
                                     - 1e-9))
        if k75 >= best_n + 2 and ps_deadline - time.time() >= 55 * scale:
            if many_core:
                attempt_race(k75, ps_deadline - time.time(),
                             specs=jump_specs)
            else:
                attempt(k75, ps_deadline - time.time(),
                        scheme='additive_tight', bin_len=data['L'] * 1.1)
        while ps_deadline - time.time() > 8 * scale and best_n < area_ub:
            spec_check()
            if (spec_handle is not None and best_n < _k75_pre
                    and time.time() - t0 > 35 * scale):
                spec_kill('checkpoint: incumbent below K75 at 35s')
            remaining = ps_deadline - time.time()
            # Weak-file split climb (v12, extended v13): when incumbent
            # util < 75% and budget is ample, cap the normal-bin climb
            # at 8s and retry the same K on relaxed bins (callback
            # still requires xmax <= L). v13 tries a barely-relaxed
            # 1.02*L bin first (cap 45s, slope-abort at 30s if the best
            # complete xmax is still > 1.0075*L): the tight relaxation
            # keeps geometric pressure and fit set_000550 K10 in ~37s
            # where 1.1*L never got below xmax 6031mm, while files on a
            # losing 1.02 trajectory (set_000750: xmax 6065mm at 30s)
            # abort early and keep ~60s for the v12 1.1*L retry, which
            # fits set_000750 K9. Strong files keep the v11 full-budget
            # climb untouched.
            if many_core and best_n * A_set / (data['L'] * data['W']) < 0.78:
                # Weak/next-weak file on 8 cores: all retry trajectories
                # run at once for the whole remaining budget instead of
                # sequentially splitting it; first fit wins, losers are
                # hard-killed. Incumbent is already secured, so the
                # 75-78% band (v16) cannot regress n. Solo (<8 cores)
                # keeps the v15 cascade/climb unchanged: a 95.9s probe
                # trajectory does not fit after incumbent time solo.
                util_now = best_n * A_set / (data['L'] * data['W'])
                specs = weak_specs if util_now < 0.75 else band_specs
                # Do NOT kill speculative in weak race: incumbent may
                # still be an intermediate rung (set_000100 K15=71.3%
                # climbs to K16 next); speculative target spec_k-1
                # util is >=75% by construction, so band stage or the
                # final deadline wait collects it.
                if (spec_handle is not None and best_n == spec_k - 1
                        and util_now >= 0.75):
                    # Band stage with speculative defX1.03 already
                    # running since t0/K70: race the other band specs
                    # alongside it, first verified fit wins.
                    others = [sp for sp in band_specs
                              if sp[0] != 'defX1.03']
                    other_handle = start_race_workers(
                        data, best_n + 1, remaining, SAFE, others)
                    won = False
                    repl_handle = None
                    while time.time() < ps_deadline and not won:
                        if spec_check(timeout=0.25):
                            won = True
                            break
                        if spec_adaptive_killed and repl_handle is None:
                            # v18: dead speculative trajectory freed a
                            # core; spend it on the next band spec that
                            # was cut by the worker count, if any.
                            extra = [sp for sp in band_specs_full
                                     if sp not in band_specs]
                            if extra:
                                repl_handle = start_race_workers(
                                    data, best_n + 1,
                                    ps_deadline - time.time(), SAFE,
                                    extra[:1])
                                if verbose:
                                    print(f"  speculative replaced by "
                                          f"{extra[0][0]} t="
                                          f"{time.time() - t0:.1f}s")
                        if other_handle is not None:
                            res = poll_race(other_handle, timeout=0.25)
                            if res is not None:
                                info, xmax, dt, label = res
                                other_handle = None
                                if info:
                                    ok, min_gap, msg = verify_info(
                                        data, info)
                                    if ok:
                                        if verbose:
                                            print(f"  band race fit "
                                                  f"{label}: n={best_n + 1} "
                                                  f"min_gap={min_gap:.4f}")
                                        best_n, best_info = best_n + 1, info
                                        won = True
                                break
                        if repl_handle is not None:
                            res = poll_race(repl_handle, timeout=0.0)
                            if res is not None:
                                info, xmax, dt, label = res
                                repl_handle = None
                                if info:
                                    ok, min_gap, msg = verify_info(
                                        data, info)
                                    if ok:
                                        if verbose:
                                            print(f"  band race fit "
                                                  f"{label}: n={best_n + 1} "
                                                  f"min_gap={min_gap:.4f}")
                                        best_n, best_info = best_n + 1, info
                                        won = True
                                        break
                        if (spec_handle is None and other_handle is None
                                and repl_handle is None):
                            break
                    if repl_handle is not None:
                        kill_race(repl_handle)
                    if other_handle is not None:
                        kill_race(other_handle)
                    spec_kill('band stage done')
                    if not won:
                        break
                    continue
                if not attempt_race(best_n + 1, remaining, specs=specs):
                    break
            elif (best_n * A_set / (data['L'] * data['W']) < 0.75
                    and remaining > 50 * scale):
                if attempt_race(best_n + 1, min(3 * scale, remaining)):
                    continue
                k = best_n + 1
                # Stage 1.03: only 006-like (excess 118mm@10s) survives
                # checkpoint; 150/750 no complete, 550 excess ~180.
                if attempt(k, ps_deadline - time.time(),
                           scheme='default', bin_len=data['L'] * 1.03,
                           abort_checkpoints=[
                               (10 * scale, data['L'] + 140),
                               (35 * scale, data['L'] + 70)]):
                    continue
                if ps_deadline - time.time() <= 30 * scale:
                    break
                # Stage 1.10: only 750-like (excess 122mm@12s) survives;
                # 150 excess 221, 550 excess 172 at 12s.
                if attempt(k, ps_deadline - time.time(),
                           scheme='default', bin_len=data['L'] * 1.10,
                           abort_checkpoints=[
                               (12 * scale, data['L'] + 150)]):
                    continue
                if ps_deadline - time.time() <= 25 * scale:
                    break
                # Stage 1.04: 150 fits (stage ~62s when measured
                # 2026-12-18 v15; trajectory enters <=50mm excess
                # only ~64s); 550 reaches excess 37.34mm at 36.3s
                # then flatlines, so band-stall (20<excess<=50mm,
                # 8s no improvement, stage <=45s) routes it to 1.02
                # at ~44s instead of the 45s plain checkpoint,
                # widening the 100.5s/110s margin. 150 is exempt
                # via the 45s cap (excess 134.8mm at 35s).
                # v21: stall window 6s -> 8s (multi-AI review
                # 2026-12-18: ChatGPT 8s, Gemini 9-10s; 550 is
                # truly flat so +2s costs little, while a late-fit
                # trajectory in a temporary plateau is less likely
                # to be cut before its next jump).
                # Reserve ~32s for the 1.02 fallback: at the reserve
                # point a near-miss excess (15,60]mm aborts to 1.02,
                # a far-but-dropping trajectory (>60mm, 150-like)
                # keeps 1.04. Without this the slope checkpoints can
                # burn the whole budget (550 e2e 2026-12-18: 1.04
                # ran 64s, 1.02 never ran, K10 lost under load).
                _rem104 = ps_deadline - time.time()
                _band_cps = [
                    (max(40 * scale, _rem104 - 32 * scale),
                     data['L'] + 15, data['L'] + 60),
                    (max(50 * scale, _rem104 - 20 * scale),
                     data['L'] + 15, data['L'] + 60)]
                if attempt(k, ps_deadline - time.time(),
                           scheme='default', bin_len=data['L'] * 1.04,
                           band_checkpoints=_band_cps,
                           # Slope-aware checkpoints: plain 45s
                           # excess<=15 would kill 150-like on a
                           # slower machine (excess 98mm at 45s
                           # 2026-12-18 probe, still dropping
                           # 49mm/20s); abort only if the drop
                           # since from_s is also small (550-like
                           # drops 18mm 25->45s, band-stall cuts
                           # it earlier anyway).
                           abort_checkpoints=[
                               (45 * scale, data['L'] + 15,
                                25 * scale, 30),
                               (55 * scale, data['L'] + 15,
                                35 * scale, 35),
                               (70 * scale, data['L'] + 10,
                                50 * scale, 35)],
                           stall_abort=(data['L'] + 50, 15 * scale),
                           stall_band=(data['L'] + 20, data['L'] + 50,
                                       8 * scale, 45 * scale)):
                    continue
                if ps_deadline - time.time() <= 15 * scale:
                    break
                if attempt(k, ps_deadline - time.time(),
                           scheme='default', bin_len=data['L'] * 1.02):
                    continue
                break
            elif not attempt_race(best_n + 1, remaining,
                                  specs=climb_specs if many_core else None):
                break
    else:
        for k, cap in ((k70 - 1, 20 * scale), (k70 - 2, 15 * scale)):
            if ps_deadline - time.time() <= 3 * scale:
                break
            if attempt(k, min(cap, ps_deadline - time.time())):
                break

    if spec_handle is not None and best_n == spec_k - 1:
        spec_check(timeout=max(0.0, ps_deadline - time.time()))
    spec_kill('solve end')
    util = best_n * A_set / (data['L'] * data['W'])
    time_left = t0 + time_limit - time.time()
    if best_n and util >= 0.60:
        return best_n, best_info, data, time.time() - t0
    if time_left > 15 * scale:
        if verbose:
            print(f"  packingsolver best n={best_n} util={util:.3f}; "
                  f"legacy fallback with {time_left:.0f}s")
        n2, info2, data2, _dt = solve_file_legacy(
            input_path, time_limit=time_left, verbose=verbose, safe=safe)
        if n2 > best_n:
            return n2, info2, data2, time.time() - t0
    if best_n:
        return best_n, best_info, data, time.time() - t0
    # Nothing from either engine within budget: legacy with whatever is
    # left (at least a token run so output is well-formed).
    return solve_file_legacy(input_path,
                             time_limit=max(5.0, t0 + time_limit - time.time()),
                             verbose=verbose, safe=safe)

def emit(data, info, out_path, svg_path=None):
    per_set=sum(p['quantity'] for p in data['pieces'])
    placements=[]; seen={}
    for i,(t,adeg,hull_pts) in enumerate(info):
        # round-robin per type: correct for per-set layouts and for mixed
        # layouts (mix_greedy), where info is not grouped by set
        k=seen.get(t['id'],0); seen[t['id']]=k+1
        sid=k//t['qty'] + 1
        r=t['rots'][adeg]
        minx=min(x for x,y in hull_pts); miny=min(y for x,y in hull_pts)
        maxx=max(x for x,y in hull_pts); maxy=max(y for x,y in hull_pts)
        if t.get('circle') is not None:
            placements.append({"set_id":sid,"piece_id":t['id'],
                               "center":[round(minx+(maxx-minx)/2,9), round(miny+(maxy-miny)/2,9)]})
        else:
            ox,oy=r['off']; Tx=minx-ox; Ty=miny-oy
            ang=r['ang']; c,s=math.cos(ang),math.sin(ang)
            verts=[[round(px*c-py*s+Tx,9), round(px*s+py*c+Ty,9)] for (px,py) in t['verts']]
            placements.append({"set_id":sid,"piece_id":t['id'],"vertices":verts})
    json.dump({"placements":placements}, open(out_path,'w'))
    if svg_path:
        cols=['#e41a1c','#377eb8','#4daf4a','#984ea3','#ff7f00','#ffff33','#a65628','#f781bf']
        s=['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="300" viewBox="-10 -10 6020 1520">',
           '<rect x="0" y="0" width="6000" height="1500" fill="white" stroke="black"/>']
        for i,(t,adeg,hull_pts) in enumerate(info):
            pts=' '.join(f"{x:.1f},{1500-y:.1f}" for x,y in hull_pts)
            s.append(f'<polygon points="{pts}" fill="{cols[i%len(cols)]}" fill-opacity="0.55" stroke="black" stroke-width="2"/>')
        s.append('</svg>')
        open(svg_path,'w').write('\n'.join(s))
    return len(placements)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('input'); ap.add_argument('output')
    ap.add_argument('--time-limit', type=float, default=110)
    ap.add_argument('--safe', type=float, default=1.03,
                    help='enforced hull gap in mm (default 1.03; '
                         'use 2.03 for the 2mm-gap scenario)')
    ap.add_argument('--svg', default=None)
    ap.add_argument('--quiet', action='store_true')
    a=ap.parse_args()
    n,info,data,dt=solve_file(a.input, time_limit=a.time_limit,
                              verbose=not a.quiet, safe=a.safe)
    cnt=emit(data, info, a.output, a.svg)
    A_set=sum(t['area']*t['qty'] for t in [prep_piece(p) for p in data['pieces']])
    print(f"n={n} pieces={cnt} time={dt:.1f}s safe={SAFE:.2f} util={n*A_set/(data['L']*data['W']):.4f} WA={data['L']*data['W']-n*A_set:.2f} -> {a.output}")

if __name__=='__main__':
    main()
