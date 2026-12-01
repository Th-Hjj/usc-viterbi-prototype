"""Geometry for the surveyed facades. Dimensions, paths and UVs are in local metres."""
import math
from mathutils import Vector
from wulin_mesh import loft_faces,tube
from wulin_landmark_geometry import ring_shell
from wulin_portal_clearance import strip_sections,line_sections

UP=Vector((0,0,1))

def wall_edges(contour):
    loop=[Vector((x,y,0)) for x,y in contour]
    if sum(a.x*b.y-b.x*a.y for a,b in zip(loop,loop[1:]+loop[:1]))<0:loop=loop[::-1]
    for a,b in zip(loop,loop[1:]+loop[:1]):
        length=(b-a).length
        if length<.01:continue
        axis=(b-a)/length
        yield a,axis,Vector((axis.y,-axis.x,0)),length

def solid(mesh,part,slot,cap=None,elevation=None,grid=None):
    """grid: a FacadeGrid of this part's outline. Walls that lie on the outline then take their UVs from it,
    so what the wall material draws (panes, floor bands, lit rooms) falls on the grid's lines."""
    cap=slot if cap is None else cap
    base_material,roof_material=cap if isinstance(cap,tuple) else (cap,cap)
    for band in part['slices']:
        z0,z1=band['z']
        for piece in band['pieces']:
            rings=piece['rings'];flat=[v for r in rings for v in r];n=len(flat)
            pts=[(x,y,elevation(x,y,z) if elevation else z) for z in (z0,z1) for x,y in flat]
            fs=[tuple(reversed(t)) for t in piece['triangles']]+[tuple(n+j for j in t) for t in piece['triangles']]
            mats=[base_material]*len(piece['triangles'])+[roof_material]*len(piece['triangles']);start=0
            for ring in rings:
                dist=0.
                for i,a in enumerate(ring):
                    b=ring[(i+1)%len(ring)];l=math.dist(a,b);j=start+i;k=start+(i+1)%len(ring)
                    on_grid=grid.span(a,b) if grid else None
                    if on_grid:
                        ua,ub=on_grid
                        mesh.uv_faces[len(mesh.faces)+len(fs)]=[(ua,grid.v(pts[j][2])),(ub,grid.v(pts[k][2])),(ub,grid.v(pts[k+n][2])),(ua,grid.v(pts[j+n][2]))]
                    else:
                        mesh.uv_faces[len(mesh.faces)+len(fs)]=[(dist,pts[j][2]),(dist+l,pts[k][2]),(dist+l,pts[k+n][2]),(dist,pts[j+n][2])]
                    fs.append((j,k,k+n,j+n));mats.append(slot);dist+=l
                start+=len(ring)
            mesh.add(part['id'],pts,fs,mats)

class FacadeGrid:
    """The one table every element of a facade takes its position from: bay lines along the wall, floor lines up it.

        grid=FacadeGrid(part['outline'],bay=3.39,z0=lo,floor=3.6)
        for at,n in grid.lines():...            a rib on every bay line
        for at,n in grid.lines(every=.5):...    and on the half bays
        for z in grid.floors(z_top):...         a band on every floor line
        solid(mesh,part,glass,grid=grid)        the glass material's panes and floors land on the same lines

    The outline is cut into runs at corners sharper than corner_deg. Each run gets a whole number of bays, so a
    corner is always a bay line; a curve drawn as many short edges is one run and its bays are even along the arc.
    bay and floor are what the material's spacing parameters say (MullionSpacingU times panes per bay,
    MullionSpacingV): the UVs are scaled so that the material's lines fall on the grid's, whatever the run's
    actual bay comes to. Positions along the wall are counted in bays from the first corner."""
    def __init__(self,outline,bay,z0,floor,corner_deg=45.,uv_floor=None):
        edges=list(wall_edges(outline));count=len(edges)
        turn=[math.degrees(edges[i-1][1].angle(edges[i][1])) for i in range(count)]
        first=max(range(count),key=lambda i:turn[i])
        edges=edges[first:]+edges[:first];turn=turn[first:]+turn[:first]
        self.bay=bay;self.z0=z0;self.floor=floor;self.uv_floor=uv_floor or floor
        self.edges=[];self.runs=[]      # edges: (a,u,n,L,bays at its start,bays per metre); runs: (first bay,bays)
        run=[];done=0
        for i,e in enumerate(edges):
            run.append(e)
            if i==count-1 or turn[i+1]>corner_deg:
                length=sum(x[3] for x in run);bays=max(1,round(length/bay));at=0.
                for a,u,n,L in run:
                    self.edges.append((a,u,n,L,done+at/length*bays,bays/length));at+=L
                self.runs.append((done,bays));done+=bays;run=[]
        self.bays=done

    def at(self,g):
        """Point on the wall line and outward normal at g bays. On a vertex the normal is the corner's bisector."""
        g%=self.bays
        for i,(a,u,n,L,g0,rate) in enumerate(self.edges):
            x=(g-g0)/rate
            if -1e-6<=x<L-1e-4:
                if x<.01:n=(n+self.edges[i-1][2]).normalized()
                return a+u*x,n
        a,u,n,L,g0,rate=self.edges[-1]
        return a+u*L,(n+self.edges[0][2]).normalized()

    def lines(self,every=1.,phase=0.,start=None,stop=None):
        """(point, normal) at phase, phase+every, ... bays; start and stop limit the range, in bays."""
        k0=0 if start is None else math.ceil((start-phase)/every-1e-6)
        k1=math.ceil((self.bays-phase)/every-1e-6) if stop is None else math.floor((stop-phase)/every+1e-6)+1
        return [self.at(phase+k*every) for k in range(k0,k1)]

    def floors(self,top,skip=1):
        """Floor lines from z0 up to top, leaving out the first skip of them (the base, by default)."""
        return [self.z0+k*self.floor for k in range(skip,int((top-self.z0)/self.floor+1e-6)+1)]

    def nearest(self,x,y,every=1.,phase=0.):
        """Bays of the grid line (at phase + k*every) closest to a point near the wall."""
        best=None
        for a,u,n,L,g0,rate in self.edges:
            p=Vector((x,y,0))-a;t=min(L,max(0.,p.dot(u)));d=(p-u*t).length
            if best is None or d<best[0]:best=(d,g0+t*rate)
        return phase+round((best[1]-phase)/every)*every

    def span(self,a,b):
        """UV.x at both ends of a wall segment lying on the outline, or None if it is not on it."""
        a=Vector((a[0],a[1],0));b=Vector((b[0],b[1],0))
        for o,u,n,L,g0,rate in self.edges:
            ta=(a-o).dot(u);tb=(b-o).dot(u)
            if min(ta,tb)>-.02 and max(ta,tb)<L+.02 and abs((a-o).dot(n))<.02 and abs((b-o).dot(n))<.02:
                return (g0+ta*rate)*self.bay,(g0+tb*rate)*self.bay
        return None

    def v(self,z):
        return (z-self.z0)/self.floor*self.uv_floor

def slab(mesh,group,origin,u,out,x0,x1,z0,z1,d0,d1,slot):
    if x1-x0<.003 or z1-z0<.001 or d1-d0<.001:return
    # Horizontal footprint traversed CCW, with front face on the outward normal.
    mid=origin+out*((d0+d1)/2)
    for l,r,low,high in strip_sections(mesh,mid+u*x0,mid+u*x1,z0,z1,(d1-d0)/2):
        start=x0+l*(x1-x0);end=x0+r*(x1-x0)
        ring=[origin+u*start+out*d1,origin+u*end+out*d1,origin+u*end+out*d0,origin+u*start+out*d0]
        ring_shell(mesh,group,[[(p.x,p.y,z) for p in ring] for z in (low,high)],slot)

def mould(mesh,group,a,b,thick,depth,slot,out,segments=10):
    if getattr(mesh,'portals',None):
        for lo,hi in line_sections(mesh,a,b,max(thick,depth)*.5):
            rolled_section(mesh,group,a.lerp(b,lo),a.lerp(b,hi),thick,depth,slot,out,segments)
    else:rolled_section(mesh,group,a,b,thick,depth,slot,out,segments)

def rolled_section(mesh,group,a,b,thick,depth,slot,out,segments):
    line=(b-a).normalized()
    if line.length<.9:return
    normal=line.cross(out).normalized()
    if normal.length<.5:return
    # Squarish rolled section with small rounded corners.
    vertices=[]
    for p in (a,b):
        for j in range(segments):
            t=2*math.pi*j/segments+math.pi/segments
            c,s=math.cos(t),math.sin(t)
            vertices.append(p+out*(math.copysign(abs(c)**.52,c)*depth*.5)+normal*(math.copysign(abs(s)**.52,s)*thick*.5))
    faces=loft_faces(segments,2)
    # Ring orientation around the axis reverses when the local cross basis is left handed.
    mesh.add(group,vertices,faces,slot,[False]+[True]*(len(faces)-2)+[False])

def frame(mesh,group,origin,u,no,x0,x1,z0,z1,d,metal,width=.11,depth=.14,sides=10):
    pts=[origin+u*x+no*d+UP*z for x,z in [(x0,z0),(x1,z0),(x1,z1),(x0,z1)]]
    for a,b in zip(pts,pts[1:]+pts[:1]):
        mould(mesh,group,a,b,width,depth,metal,no,sides)

def scale_loop(points,factor):
    x0=min(p[0] for p in points);x1=max(p[0] for p in points);y0=min(p[1] for p in points);y1=max(p[1] for p in points)
    cx=(x0+x1)*.5;cy=(y0+y1)*.5
    return [(cx+(x-cx)*factor,cy+(y-cy)*factor) for x,y in points]

def belt(mesh,part,z,thick,depth,slot,group='EdgeFlashing'):
    for a,u,n,L in wall_edges(part['outline']):
        slab(mesh,group,a,u,n,0,L,z,z+thick,-.015,depth,slot)

def every_opening(mesh,part,slot_glass,slot_frame,floor,bay,windowsill,head_gap,wall_margin=.15,upper=None):
    lo,hi=part['z_m'];hi=min(hi,upper) if upper else hi
    rows=max(1,round((hi-lo)/floor));floor=(hi-lo)/rows
    for a,u,n,L in wall_edges(part['outline']):
        if L<bay*.68:continue
        count=max(1,round(L/bay));pitch=L/count
        for row in range(rows):
            z0=lo+row*floor+windowsill;z1=lo+(row+1)*floor-head_gap
            for j in range(count):
                x0=(j+wall_margin)*pitch;x1=(j+1-wall_margin)*pitch
                slab(mesh,'WindowGlass',a,u,n,x0,x1,z0,z1,.016,.057,slot_glass)
                frame(mesh,'WindowGasket',a,u,n,x0,x1,z0,z1,.083,slot_frame,.075,.087,8)

def select_front(part,compass):
    v=Vector((math.sin(math.radians(compass)),math.cos(math.radians(compass)),0))
    return [e for e in wall_edges(part['outline']) if e[2].dot(v)>.84 and e[3]>3]
