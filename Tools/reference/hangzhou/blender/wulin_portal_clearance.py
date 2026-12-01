"""Split facade strips at the actual 3D clearance of a bridge door.

The manifest supplies convex plan polygons in mesh metres. Each retained strip is
closed by the geometry builder, including end caps where it meets the opening.
"""
import math

def portals_for(mesh,asset):
    mesh.portals=[]
    for row in asset['source']['parameters'].get('portal_clearances',[]):
        ring=row['outline']
        area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(ring,ring[1:]+ring[:1]))
        if area<0:ring=ring[::-1]
        planes=[]
        for a,b in zip(ring,ring[1:]+ring[:1]):
            dx=b[0]-a[0];dy=b[1]-a[1];length=math.hypot(dx,dy)
            if length<.001:continue
            nx,ny=-dy/length,dx/length
            planes.append((nx,ny,-nx*a[0]-ny*a[1]))
        mesh.portals.append((planes,*row['z_m'],min(v[0] for v in ring),min(v[1] for v in ring),max(v[0] for v in ring),max(v[1] for v in ring)))

def through(a,b,portal,pad):
    planes,z0,z1,x0,y0,x1,y1=portal
    if max(a.x,b.x)<x0-pad or min(a.x,b.x)>x1+pad or max(a.y,b.y)<y0-pad or min(a.y,b.y)>y1+pad:return None
    lo,hi=0.,1.
    for nx,ny,c in planes:
        start=nx*a.x+ny*a.y+c+pad
        delta=nx*(b.x-a.x)+ny*(b.y-a.y)
        if abs(delta)<1e-8:
            if start<0:return None
            continue
        bound=-start/delta
        if delta>0:lo=max(lo,bound)
        else:hi=min(hi,bound)
        if hi<=lo:return None
    return lo,hi

def subtract(kept,lo,hi):
    return [(m,n) for a,b in kept for m,n in [(a,min(lo,b)),(max(hi,a),b)] if n-m>1e-5]

def strip_sections(mesh,a,b,z0,z1,pad):
    cuts=[]
    for p in getattr(mesh,'portals',()):
        if z1<=p[1] or z0>=p[2]:continue
        interval=through(a,b,p,pad+.025)
        if interval:cuts.append((p[1],p[2],*interval))
    if not cuts:return [(0.,1.,z0,z1)]
    heights=sorted({z0,z1,*[max(z0,min(z1,z)) for row in cuts for z in row[:2]]})
    pieces=[]
    for low,high in zip(heights,heights[1:]):
        kept=[(0.,1.)]
        for zlo,zhi,l,r in cuts:
            if zlo<(low+high)*.5<zhi:kept=subtract(kept,l,r)
        pieces.extend((l,r,low,high) for l,r in kept)
    return pieces

def line_sections(mesh,a,b,pad):
    kept=[(0.,1.)]
    for p in getattr(mesh,'portals',()):
        if max(a.z,b.z)<p[1]-pad or min(a.z,b.z)>p[2]+pad:continue
        xy=through(a,b,p,pad+.025)
        if not xy:continue
        l,r=xy
        if abs(b.z-a.z)>.00001:
            s,t=sorted(((p[1]-pad-a.z)/(b.z-a.z),(p[2]+pad-a.z)/(b.z-a.z)))
            l,r=max(l,s),min(r,t)
        if r>l:kept=subtract(kept,l,r)
    return kept
