"""Independent checker per the problem statement (uses shapely for geometry)."""
import json, math, sys
from shapely.geometry import Polygon
from shapely.strtree import STRtree

EPS = 1e-6
GAP = 1.0

def check(input_path, output_path, verbose=True):
    inp=json.load(open(input_path)); out=json.load(open(output_path))
    L,W=inp['L'],inp['W']
    types={p['id']:p for p in inp['pieces']}
    need={p['id']:p['quantity'] for p in inp['pieces']}
    # area of one set
    def poly_area(v):
        return abs(sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1] for i in range(len(v)))/2)
    A_set=0.0
    for p in inp['pieces']:
        a=math.pi*p['radius']**2 if 'radius' in p else poly_area(p['vertices'])
        A_set+=a*p['quantity']
    errors=[]
    placements=out.get('placements',[])
    # group by set_id
    from collections import defaultdict, Counter
    by_set=defaultdict(list)
    geoms=[]  # (set_id, piece_id, shapely geom)
    for i,pl in enumerate(placements):
        sid=pl.get('set_id'); pid=pl.get('piece_id')
        if pid not in types:
            errors.append(f"#{i}: unknown piece_id {pid}"); continue
        tp=types[pid]
        if 'radius' in tp:
            if 'center' not in pl:
                errors.append(f"#{i}: circle {pid} missing center"); continue
            cx,cy=pl['center']; r=tp['radius']
            from shapely.geometry import Point
            g=Point(cx,cy).buffer(r, resolution=64)
            if cx-r<-EPS or cx+r>L+EPS or cy-r<-EPS or cy+r>W+EPS:
                errors.append(f"#{i}: circle {pid} out of bounds center=({cx},{cy}) r={r}")
            geoms.append((sid,pid,g))
        else:
            v=pl.get('vertices')
            if v is None or len(v)!=len(tp['vertices']):
                errors.append(f"#{i}: {pid} vertex count {None if v is None else len(v)} != {len(tp['vertices'])}"); continue
            # rigid fit: centroid + complex rotation (spec method)
            P=tp['vertices']; Q=v
            n=len(P)
            pcx=sum(x for x,y in P)/n; pcy=sum(y for x,y in P)/n
            qcx=sum(x for x,y in Q)/n; qcy=sum(y for x,y in Q)/n
            # rotation via complex numbers: sum (Q-qc) * conj(P-pc)
            import cmath
            s=0j
            for (px,py),(qx,qy) in zip(P,Q):
                s+=(complex(qx-qcx,qy-qcy))*complex(px-pcx,-(py-pcy))
            if abs(s)<1e-12:
                errors.append(f"#{i}: {pid} degenerate fit"); continue
            th=cmath.phase(s)
            c,sn=math.cos(th),math.sin(th)
            maxerr=0.0
            for (px,py),(qx,qy) in zip(P,Q):
                rx=pcx+ (px-pcx)*c-(py-pcy)*sn  # not used; compute fitted Q:
                fx=qcx+ (px-pcx)*c-(py-pcy)*sn
                fy=qcy+ (px-pcx)*sn+(py-pcy)*c
                maxerr=max(maxerr, math.hypot(fx-qx, fy-qy))
            if maxerr>EPS:
                errors.append(f"#{i}: {pid} not a rigid copy (err {maxerr:.2e})")
            g=Polygon(Q)
            if not g.is_valid or g.area<=0:
                errors.append(f"#{i}: {pid} invalid polygon")
            minx,miny,maxx,maxy=g.bounds
            if minx<-EPS or miny<-EPS or maxx>L+EPS or maxy>W+EPS:
                errors.append(f"#{i}: {pid} out of bounds {g.bounds}")
            geoms.append((sid,pid,g))
        by_set[sid].append(pid)
    # pairwise gap (STRtree, only neighbours)
    if geoms:
        polys=[g for _,_,g in geoms]
        tree=STRtree(polys)
        for i,g in enumerate(polys):
            for j in tree.query(g, predicate='dwithin', distance=GAP-EPS):
                if j<=i: continue
                d=g.distance(polys[j])
                if d < GAP-EPS:
                    errors.append(f"gap violation between #{i} ({geoms[i][1]} set {geoms[i][0]}) and #{j} ({geoms[j][1]} set {geoms[j][0]}): dist={d:.4f}")
    # complete sets
    n=0; bad_sets=[]
    for sid, pids in by_set.items():
        if Counter(pids)==Counter(need):
            n+=1
        else:
            bad_sets.append(sid)
    WA=L*W - n*A_set
    util=n*A_set/(L*W)
    if verbose:
        print(f"placements={len(placements)} complete_sets n={n} WA={WA:.2f} util={util:.4f} bad_sets={bad_sets} errors={len(errors)}")
        for e in errors[:20]: print("  ERR:", e)
    return {'n':n,'WA':WA,'util':util,'errors':errors,'A_set':A_set}

if __name__=="__main__":
    check(sys.argv[1], sys.argv[2])
