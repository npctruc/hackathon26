#!/usr/bin/env python3
"""IT Hackathon 2026 - fabric cutting layout solver.

Usage: python3 solve.py INPUT.json OUTPUT.json [--time-limit 110] [--svg OUT.svg]

Strategy: bottom-left greedy over complete sets. Pieces are placed by their
convex hull (safe: hull contains the piece, so hull distance >= 1mm implies
true distance >= 1mm; hull inside the fabric implies the piece is inside).
For each piece and each rotation (0/90/180/270 deg in a canonical frame where
the hull diameter is horizontal), the lowest feasible position is found
exactly with convex No-Fit Polygons (Minkowski sums) via horizontal
cross-sections, then the piece is slid down/left exactly along NFP edges.
Sets are placed one at a time (largest piece first); when a set fails, it is
retried with different piece orderings; when time remains, the whole greedy
is restarted with different orderings and the best result is kept.

Only the Python standard library is required; Shapely is used for the final
exact verification when available (a pure-Python fallback is included).
No network access. Deterministic.
"""
import json, math, sys, time, bisect, argparse

try:
    from shapely.geometry import Polygon as _ShapelyPolygon
    HAVE_SHAPELY = True
except Exception:
    HAVE_SHAPELY = False

GAP = 1.0
SAFE = 1.03  # safety margin over the 1mm gap (checker tolerance is 1e-6)
DISC_N = 16
DISC_R = SAFE / math.cos(math.pi / DISC_N)
DISC = [(DISC_R*math.cos(2*math.pi*i/DISC_N), DISC_R*math.sin(2*math.pi*i/DISC_N)) for i in range(DISC_N)]
ANGLES = (0, 90, 180, 270)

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
    def __init__(self, L, W, types, angles, t0, time_limit):
        self.L, self.W=L, W
        self.angles=angles; self.t0=t0; self.time_limit=time_limit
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
        if time.time()-self.t0>self.time_limit: raise Timeout()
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
            d={'cy':cy,'cx':cx,'ylo':cy[4],'yhi':cy[5],'xlo':cx[4],'xhi':cx[5]}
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
    def _slide_down(self, a_key, x0, y0):
        best_y=0.0
        for e in self.entries:
            d=self._nfp(a_key,(e['type'],e['adeg']))
            xr=x0-e['x0']
            if xr<d['xlo'] or xr>d['xhi']: continue
            iv=nfp_interval(d['cx'], xr)
            if iv is None: continue
            hi=iv[1]+e['y0']
            if hi<=y0+1e-9 and hi>best_y: best_y=hi
        return min(y0, best_y)
    def _slide_left(self, a_key, x0, y0):
        best_x=0.0
        for e in self.entries:
            d=self._nfp(a_key,(e['type'],e['adeg']))
            yr=y0-e['y0']
            if yr<d['ylo'] or yr>d['yhi']: continue
            iv=nfp_interval(d['cy'], yr)
            if iv is None: continue
            hi=iv[1]+e['x0']
            if hi<=x0+1e-9 and hi>best_x: best_x=hi
        return min(x0, best_x)
    def _search_angle(self, t, adeg, best_y):
        r=t['rots'][adeg]; ref=r['hull_ref']; w,h=r['w'],r['h']
        if w>self.L or h>self.W: return None
        a_key=(t['id'], adeg)
        pre=[]
        for e in self.entries:
            d=self._nfp(a_key,(e['type'],e['adeg']))
            pre.append((e['y0']+d['ylo'], e['y0']+d['yhi'], d, e['x0']))
        ys=sorted({0.0} | {e['y0']+e['h']+SAFE for e in self.entries})
        for y0 in ys:
            if y0+h>self.W+1e-9: break
            if best_y is not None and y0>best_y+1e-9: break
            self._check_time()
            forb=[]
            for (lo,hi,d,ex0) in pre:
                if y0<lo or y0>hi: continue
                iv=nfp_interval(d['cy'], y0-(lo-d['ylo']))
                if iv is None: continue
                a,b=iv[0]+ex0, iv[1]+ex0
                if b<0.0 or a>self.L-w: continue
                forb.append((a,b))
            if not forb:
                return (0.0, y0)
            forb.sort()
            x0=0.0
            for a,b in forb:
                if x0<a-1e-9: break
                if x0<b: x0=b
            if x0+w<=self.L+1e-9:
                return (x0, y0)
        return None
    def place_one(self, t):
        best=None
        for adeg in self.angles:
            found=self._search_angle(t, adeg, best[1] if best else None)
            if found:
                x0,y0=found
                if best is None or (y0,x0)<(best[1],best[0]):
                    best=(x0,y0,adeg)
        if best is None: return None
        x0,y0,adeg=best
        a_key=(t['id'],adeg)
        y0=self._slide_down(a_key, x0, y0)
        x0=self._slide_left(a_key, x0, y0)
        y0=self._slide_down(a_key, x0, y0)
        r=t['rots'][adeg]; ref=r['hull_ref']
        hull_pts=[(x+x0,y+y0) for x,y in ref]
        if not self._feasible_exact(hull_pts):
            self.stats['verify_fail']+=1
            return None
        return (adeg,hull_pts)

def _order(types, key):
    if key=='area': return sorted(types, key=lambda t:-t['area'])
    if key=='height': return sorted(types, key=lambda t:-t['rots'][ANGLES[0]]['h'])
    if key=='width': return sorted(types, key=lambda t:-t['rots'][ANGLES[0]]['w'])
    if key=='area_asc': return sorted(types, key=lambda t:t['area'])
    if key=='perim': return sorted(types, key=lambda t:-(t['rots'][ANGLES[0]]['w']+t['rots'][ANGLES[0]]['h']))
    return sorted(types, key=lambda t:-t['area'])

def greedy(data, angles, order_key, t0, time_limit):
    """Returns (nsets, info, pk, exhausted). info = list of (type, adeg, hull_pts)."""
    L,W=data['L'],data['W']
    types=[prep_piece(p) for p in data['pieces']]
    pk=Packer(L,W,types,angles,t0,time_limit)
    order=_order(types, order_key)
    nsets=0; info=[]; exhausted=False
    try:
        while True:
            if time.time()-t0>time_limit: break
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
                del pk.entries[start:]
                # retry this set with different orderings
                retried=False
                for alt in ['height','width','area_asc']:
                    if time.time()-t0>time_limit: break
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
                    del pk.entries[start2:]
                if not retried:
                    exhausted=True
                    break
                continue
            info.extend(trial); nsets+=1
    except Timeout:
        pass
    return nsets, info, pk, exhausted

def solve_file(input_path, time_limit=110, verbose=False):
    t0=time.time()
    data=json.load(open(input_path))
    per_set=sum(p['quantity'] for p in data['pieces'])
    best=None  # (n, info)
    # first run: area order, full budget
    n,info,pk,exh=greedy(data, ANGLES, 'area', t0, time_limit)
    best=(n,info)
    if verbose: print(f"  run area: n={n} t={time.time()-t0:.1f}s exhausted={exh}")
    if exh:
        # time remains: try other orderings
        for key in ['height','width','perim','area_asc']:
            remain=time_limit-(time.time()-t0)
            if remain<8: break
            n2,info2,pk2,exh2=greedy(data, ANGLES, key, t0, time_limit)
            if verbose: print(f"  run {key}: n={n2} t={time.time()-t0:.1f}s exhausted={exh2}")
            if n2>best[0]:
                best=(n2,info2)
    return best[0], best[1], data, time.time()-t0

def emit(data, info, out_path, svg_path=None):
    per_set=sum(p['quantity'] for p in data['pieces'])
    placements=[]
    for i,(t,adeg,hull_pts) in enumerate(info):
        sid=i//per_set + 1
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
    ap.add_argument('--svg', default=None)
    ap.add_argument('--quiet', action='store_true')
    a=ap.parse_args()
    n,info,data,dt=solve_file(a.input, time_limit=a.time_limit, verbose=not a.quiet)
    cnt=emit(data, info, a.output, a.svg)
    A_set=sum(t['area']*t['qty'] for t in [prep_piece(p) for p in data['pieces']])
    print(f"n={n} pieces={cnt} time={dt:.1f}s util={n*A_set/(data['L']*data['W']):.4f} WA={data['L']*data['W']-n*A_set:.2f} -> {a.output}")

if __name__=='__main__':
    main()
