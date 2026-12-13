import json, math, pathlib, sys
def pt_seg(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]; L=dx*dx+dy*dy
    t=0 if L==0 else max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L))
    return math.hypot(p[0]-(a[0]+t*dx),p[1]-(a[1]+t*dy))
def seg_seg(p1,p2,p3,p4):
    def o(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    o1,o2,o3,o4=o(p1,p2,p3),o(p1,p2,p4),o(p3,p4,p1),o(p3,p4,p2)
    if (o1>0)!=(o2>0) and (o3>0)!=(o4>0): return 0.0
    return min(pt_seg(p1,p3,p4),pt_seg(p2,p3,p4),pt_seg(p3,p1,p2),pt_seg(p4,p1,p2))
def in_poly(pt,poly):
    x,y=pt; ins=False
    for i in range(len(poly)):
        x1,y1=poly[i]; x2,y2=poly[(i+1)%len(poly)]
        if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1: ins=not ins
    return ins
# usage: verify_external.py [input.json output.json [expected_gap]]
#   expected_gap (default 1.03) only widens the bbox pruning window so a
#   --safe 2.03 layout's true min_gap is not pruned away; pass 2.03 there.
#   (default with no args: v2 results 0-7)
_gap=float(sys.argv[3]) if len(sys.argv)>3 else 1.03
_prune=_gap+1.0
_pairs=[(sys.argv[1],sys.argv[2])] if len(sys.argv)>2 else [
    (pathlib.Path.home()/f"workspace/hackathon26/dataset/train/set_00000{i}.json",
     pathlib.Path.home()/f"workspace/hackathon-opt-scratch/v2/results/set_00000{i}.json") for i in range(8)]
for i,(inp_path,out_path) in enumerate(_pairs):
    inp=json.load(open(inp_path))
    out=json.load(open(out_path))
    types={p['id']:p for p in inp['pieces']}; pls=out['placements']
    sets={}
    for pl in pls: sets.setdefault(pl['set_id'],[]).append(pl)
    complete=all(sorted((p['id'],p['quantity']) for p in inp['pieces'])==sorted((k,sum(1 for x in v if x['piece_id']==k)) for k in types) for v in sets.values())
    polys=[]; bounds_ok=True; rigid_ok=True
    for pl in pls:
        v=[tuple(x) for x in pl['vertices']]; polys.append(v)
        if min(x for x,y in v)<-1e-9 or min(y for x,y in v)<-1e-9 or max(x for x,y in v)>inp['L']+1e-9 or max(y for x,y in v)>inp['W']+1e-9: bounds_ok=False
        src=types[pl['piece_id']]['vertices']
        if len(src)!=len(v): rigid_ok=False
        else:
            for a in range(len(v)):
                d1=math.dist(src[a],src[(a+1)%len(v)]); d2=math.dist(v[a],v[(a+1)%len(v)])
                if abs(d1-d2)>1e-6: rigid_ok=False
    boxes=[(min(x for x,y in v),min(y for x,y in v),max(x for x,y in v),max(y for x,y in v)) for v in polys]
    min_gap=1e18
    for a in range(len(polys)):
        for b in range(a+1,len(polys)):
            ba,bb=boxes[a],boxes[b]
            if max(bb[0]-ba[2],ba[0]-bb[2])>=_prune or max(bb[1]-ba[3],ba[1]-bb[3])>=_prune: continue
            A,B=polys[a],polys[b]
            if in_poly(A[0],B) or in_poly(B[0],A): d=0.0
            else: d=min(seg_seg(A[x],A[(x+1)%len(A)],B[y],B[(y+1)%len(B)]) for x in range(len(A)) for y in range(len(B)))
            min_gap=min(min_gap,d)
    print(f"{pathlib.Path(out_path).name}: n={len(sets)} pieces={len(pls)} complete={complete} bounds={bounds_ok} rigid_edges={rigid_ok} min_gap={min_gap:.4f}")
