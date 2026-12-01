"""Landmark geometry in metres. Extruded wall UVs are unwrapped along the perimeter."""
import math
import os
from mathutils import Vector
from wulin_mesh import box, loft_faces, pillar, tube

def phase():
    return os.environ.get('HZD_LANDMARK_PASS','finish')

def ring_shell(mesh,name,rings,wall,cap=None,smooth=False):
    """Closed horizontal rings in CCW order. UV0 U follows cumulative footprint length."""
    n=len(rings[0])
    if not all(len(r)==n for r in rings):raise ValueError(name)
    v=[tuple(p) for row in rings for p in row]
    faces=loft_faces(n,len(rings))
    start=len(mesh.faces)
    cap=wall if cap is None else cap
    if not hasattr(mesh,'uv_faces'):mesh.uv_faces={}
    mesh.add(name,v,faces,[cap]+[wall]*(len(faces)-2)+[cap],[False]+[smooth]*(len(faces)-2)+[False])
    def distance(a,b):return math.hypot(a[0]-b[0],a[1]-b[1])
    base=rings[0]
    u=[0.]
    for j in range(n):u.append(u[-1]+distance(base[j],base[(j+1)%n]))
    for k in range(len(rings)-1):
        for i in range(n):
            f=1+k*n+i
            mesh.uv_faces[start+f]=[(u[i],v[faces[f][0]][2]),(u[i+1],v[faces[f][1]][2]),(u[i+1],v[faces[f][2]][2]),(u[i],v[faces[f][3]][2])]

def polygon(mesh,name,xy,z0,z1,wall,cap=None):
    xy=list(xy)
    if xy[-1]==xy[0]:xy=xy[:-1]
    if sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(xy,xy[1:]+xy[:1]))<0:xy=xy[::-1]
    ring_shell(mesh,name,[[(x,y,z) for x,y in xy] for z in (z0,z1)],wall,cap)

def oval(mesh,name,stations,slot,segments=16):
    """Elliptic horizontal sections: (x,y,z,radius_x,radius_y), in supplied local frame."""
    vs=[(x+rx*math.cos(math.tau*j/segments),y+ry*math.sin(math.tau*j/segments),z)
        for x,y,z,rx,ry in stations for j in range(segments)]
    faces=loft_faces(segments,len(stations))
    mesh.add(name,vs,faces,slot,[False]+[True]*(len(faces)-2)+[False])

def ellipsoid(mesh,name,centre,radii,slot,segments=16,rings=8):
    cx,cy,cz=centre;rx,ry,rz=radii
    stations=[]
    for j in range(rings+1):
        a=-math.pi/2+.006+(math.pi-.012)*j/rings
        stations.append((cx,cy,cz+rz*math.sin(a),rx*math.cos(a),ry*math.cos(a)))
    oval(mesh,name,stations,slot,segments)

def inset_normals(path):
    """Inward normals of a clockwise loop, with a mitre at the shared petal cusp."""
    out=[]
    for i,pt in enumerate(path):
        a=(Vector(pt)-Vector(path[i-1])).normalized()
        b=(Vector(path[(i+1)%len(path)])-Vector(pt)).normalized()
        u=Vector((a.y,-a.x));v=Vector((b.y,-b.x))
        m=(u+v).normalized()
        out.append(m/max(.35,m.dot(v)))
    return out

def profile_band(mesh,name,path,profile,slot):
    """Closed rib offset along each petal's own normal."""
    pts=[]
    for (x,y),normal in zip(path,inset_normals(path)):
        for inset,z in profile:
            pts.append((x+normal.x*inset,y+normal.y*inset,z))
    n=len(profile);faces=[]
    for i in range(len(path)):
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n;c=((i+1)%len(path))*n
            faces.append((a,b,c+(j+1)%n,c+j))
    mesh.add(name,pts,faces,slot)

def uv_metres(mesh,obj):
    data=obj.data
    uv=data.uv_layers.new(name='FacadeMetres').data
    overrides=getattr(mesh,'uv_faces',{})
    for p in data.polygons:
        if p.index in overrides:
            coords=overrides[p.index]
        else:
            n=p.normal
            tangent=Vector((-n.y,n.x,0)).normalized()
            verts=[data.vertices[j].co for j in p.vertices]
            coords=[(v.x,v.y) if abs(n.z)>.70 else (tangent.dot(v),v.z) for v in verts]
        for i,coords_i in zip(p.loop_indices,coords):
            uv[i].uv=coords_i
    if 'OfficeLobbyWarmPanel' in mesh.groups:
        # UV0 remains metre-scaled. Reserve UV1 for the importer's lightmap and use UV2.x for local stone finishes.
        data.uv_layers.new(name='LightmapUV')
        mask=data.uv_layers.new(name='OfficeSurfaceFinish').data
        pier=set(mesh.groups.get('OfficeEntranceStonePier',()))
        lining=set(mesh.groups['OfficeLobbyWarmPanel'])
        for loop in data.loops:
            index=loop.vertex_index
            mask[loop.index].uv=(1. if index in lining else .5 if index in pier else 0.,0.)
