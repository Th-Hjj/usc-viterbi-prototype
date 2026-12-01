"""Shared facade elements reused across buildings: vertical fins with floor caps, and ground-floor glazing bays."""
import math
import random
from mathutils import Vector
from mesh_kit import tube,pillar,loft_faces
from facade_grid import UP,belt,every_opening,frame,mould,select_front,slab,solid,wall_edges
from landmark_geometry import phase,ring_shell,polygon

def slots_of(asset):
    return {s['name']:s['slot'] for s in asset['material_slots']}

def ribbed_edges(mesh,p,slot,spacing,height,depth=.19,width=.083,base=None,finish=None,allow=None):
    z0,z1=p['z_m'];z0=base if base is not None else z0;z1=finish if finish is not None else z1
    # Reuse one phase across short segments around a curved corner.
    carry=0.
    for a,u,n,L in wall_edges(p['outline']):
        t=(spacing*.5-carry)%spacing
        while t<L-.016:
            at=a+u*t+n*(depth*.5)
            if allow is None or allow(at,n):
                mould(mesh,'ExtrudedFacadeFin',at+UP*z0,at+UP*z1,width,depth,slot,n,12)
            t+=spacing
        carry=(carry+L)%spacing
    if height>0:
        for j in range(1,math.ceil((z1-z0)/height)):
            z=z0+j*height
            if z<z1-.025:belt(mesh,p,z,.09,.083,slot,'HorizontalPressureCap')

def retail_windows(mesh,p,glass,frame_slot,lo,hi,spacing=3.6,step=0.,faces=None):
    for a,u,n,L in (faces if faces is not None else wall_edges(p['outline'])):
        if L<1.9:continue
        count=max(1,round(L/spacing))
        span_h=hi-lo
        transom_z=lo+min(3.35,span_h*.68) if span_h>=4.1 else None
        for j in range(count):
            x0=L*j/count+.085;x1=L*(j+1)/count-.085
            slab(mesh,'GroundStorefront',a,u,n,x0,x1,lo,hi,.025+step,.076+step,glass)
            if phase()!='massing':
                frame(mesh,'ShopWindowFrame',a,u,n,x0,x1,lo,hi,.106+step,frame_slot,.098,.15,10)
                mid=a+u*((x0+x1)/2)+n*(.121+step)
                # Full-height center mullion grounded from sill to head (no floating 0.82*hi bar).
                mould(mesh,'ShopDoorBar',mid+UP*(lo+.02),mid+UP*(hi-.02),.071,.088,frame_slot,n,10)
                if transom_z is not None:
                    p0=a+u*(x0+.02)+n*(.118+step)+UP*transom_z
                    p1=a+u*(x1-.02)+n*(.118+step)+UP*transom_z
                    mould(mesh,'ShopWindowFrame',p0,p1,.082,.115,frame_slot,n,10)

