"""Individual storefronts, tower fenestration and interfaces along Wulin Square."""
import math
import random
from mathutils import Vector
from wulin_mesh import tube,pillar,loft_faces
from wulin_facade import UP,belt,every_opening,frame,mould,select_front,slab,solid,wall_edges
from wulin_landmark_geometry import phase,ring_shell,polygon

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

def building_a(mesh,p,s):
    id=p['id'];lo,hi=p['z_m'];detail=phase()!='massing'
    wall,glass,end,ivory,gold,shop,frame_s,link,glow=[s[k] for k in ('ATowerWall','ATowerRibbonGlass','ATowerDarkEnd','APodiumIvory','APodiumChampagne','AShopfront','ALinkFrame','ALinkGlass','ACanopyGridGlow')]
    primary={'retail_footprint':ivory,'east_west_hotel_slab':wall,'dark_east_end':end,'small_rooftop_housing':frame_s,'ab_upper_connector':link,'ab_east_entrance_light_canopy':frame_s}[id]
    solid(mesh,p,primary)
    if id=='retail_footprint':
        retail_windows(mesh,p,shop,frame_s,.25,6.1,4.1)
        for a,u,n,L in wall_edges(p['outline']):
            if L<3:continue
            if n.x>.85:
                south=a.y+p['_anchor'][1]
                for y0,y1,material in ((49.,68.65,gold),(68.65,76.75,frame_s),(76.75,104.,ivory)):
                    x0=max(.024,(y0-south)/u.y);x1=min(L-.024,(y1-south)/u.y)
                    slab(mesh,'LargeStoreSkins',a,u,n,x0,x1,6.21,hi-.26,.05,.24,material)
                if detail:
                    for j in range(max(1,round(L/.26))):
                        x=(j+.5)*.26
                        if x>L or not 50.<south+x*u.y<68.65:continue
                        at=a+u*x+n*.28
                        mould(mesh,'ChampagneFlutedScreen',at+UP*6.35,at+UP*(hi-.36),.062,.105,gold,n,8)
                    for tz in (10.6,15.0,19.4,23.8):
                        x0=max(.024,(50.-south)/u.y);x1=min(L-.024,(68.65-south)/u.y)
                        if x1>x0:slab(mesh,'ChampagneTransom',a,u,n,x0,x1,tz-.055,tz+.055,.20,.31,gold)
                    for j in range(1,round(L/2.25)):
                        pos=a+u*(j*2.25)+n*.26
                        y=pos.y+p['_anchor'][1]
                        mat=gold if y<68.65 else frame_s if y<76.75 else ivory
                        mould(mesh,'FacadeJoint',pos+UP*6.25,pos+UP*(hi-.2),.027,.042,mat,n,8)
            if detail:belt_z=6.17;slab(mesh,'ShopCanopy',a,u,n,0,L,belt_z,belt_z+.18,-.015,.89,frame_s)
        belt(mesh,p,hi-.36,.38,.26,frame_s,'PodiumParapetCap')
    elif id=='east_west_hotel_slab':
        belt(mesh,p,lo,.42,.22,frame_s,'TowerBaseCollar')
        nfloor=19
        for a,u,n,L in wall_edges(p['outline']):
            if abs(n.y)<.70:continue
            num=5 if n.y<0 else 4
            edge_hi=96.3 if n.y<0 else 101.3
            for r in range(nfloor):
                z0=lo+r*(hi-lo)/nfloor+.93;z1=z0+1.44
                if z1>edge_hi-.60:continue
                for j in range(num):
                    x0=(j+.11)*L/num;x1=(j+.89)*L/num
                    slab(mesh,'GroupedStripWindows',a,u,n,x0,x1,z0,z1,.016,.071,glass)
                    if detail:
                        frame(mesh,'SteppedWindowSill',a,u,n,x0,x1,z0,z1,.091,wall,.102,.16,10)
                        for i in (1,2,3):
                            pos=a+u*(x0+(x1-x0)*i/4)+n*.109
                            mould(mesh,'StripWindowDivision',pos+UP*z0,pos+UP*z1,.041,.055,frame_s,n,7)
            if detail:slab(mesh,'CrownGlazing',a,u,n,0,L,edge_hi-.64,edge_hi-.10,.016,.09,end)
    elif id=='dark_east_end' and detail:ribbed_edges(mesh,p,frame_s,1.45,3.57,.126,.073)
    elif id=='ab_upper_connector':
        if detail:ribbed_edges(mesh,p,frame_s,2.4,4.3,.16,.13)
        belt(mesh,p,lo,.37,.14,frame_s)
    elif id=='ab_east_entrance_light_canopy':
        q=p['outline'];m=6 if detail else 2;n=8 if detail else 3
        # Trace a lit rectangular grid inside its separate dark fascia.
        base=Vector(q[0]);u=Vector(q[1])-base;v=Vector(q[3])-base
        for i in range(n):
            for j in range(m):
                points=[base+u*((i+xx)/n)+v*((j+yy)/m) for xx,yy in ((.025,.025),(.975,.025),(.975,.975),(.025,.975))]
                mid=sum(points,Vector((0.,0.)))/4
                if mid.y+p['_anchor'][1]>124.2 and mid.x+p['_anchor'][0]<-136.6:continue
                polygon(mesh,'LuminousEntrancePanel',points,lo-.067,lo-.028,glow)
        if detail:
            u_dir=Vector((u.x,u.y,0.)).normalized()
            for t in (.10,.72):
                tip=base+u*.94+v*t;root=base+u*.48+v*(t-.08);rear=base+u*.06+v*(t-.08)
                # Dual grounded black steel structural mast columns carrying the canopy tie rods (matching real photo).
                mast_pt=Vector((root.x,root.y,0.))
                mould(mesh,'CanopySteelMast',mast_pt+UP*.02,mast_pt+UP*(hi+4.30),.44,.52,frame_s,u_dir,8)
                mould(mesh,'CanopyMastPlinth',mast_pt+UP*.005,mast_pt+UP*.42,.62,.68,frame_s,u_dir,8)
                mould(mesh,'CanopyMastBracket',mast_pt+UP*(hi+3.62),mast_pt+UP*(hi+4.18),.54,.68,frame_s,u_dir,8)
                tube(mesh,'SteelCanopyTie',[(tip.x,tip.y,hi,.082),(root.x,root.y,hi+3.84,.082)],frame_s,sides=12)
                tube(mesh,'SteelCanopyBackTie',[(rear.x,rear.y,hi,.082),(root.x,root.y,hi+3.84,.082)],frame_s,sides=12)

def building_b(mesh,p,s):
    id=p['id'];lo,hi=p['z_m'];detail=phase()!='massing'
    pale,cool,gold,red,shop,dark,glow=[s[k] for k in ('BLightPanel','BCoolPanel','BStoreGold','BStoreRed','BShopfront','BDarkReveal','BTitleGlow')]
    solid(mesh,p,pale if id=='flat_checkerboard_upper' else shop)
    if id=='flat_checkerboard_upper':
        belt(mesh,p,hi-.34,.36,.22,dark,'BParapetCap')
    else:
        belt(mesh,p,hi-.32,.34,.22,dark,'RetailTransferHeader')
    # Use sliced boundary rings: omit applied cladding on the interpolated door cutter walls.
    rng=random.Random(73)
    for a,u,n,L in wall_edges(p['outline']):
        if L<2:continue
        if id=='flat_checkerboard_upper':
            nr=round((hi-lo)/2.12);nc=max(1,round(L/2.68))
            for r in range(nr):
                for j in range(nc):
                    offset=.010
                    x0=j*L/nc+offset;x1=(j+1)*L/nc-offset
                    z0=lo+(hi-lo)*r/nr+offset;z1=lo+(hi-lo)*(r+1)/nr-offset
                    pos=a+u*((x0+x1)/2)
                    # Bridge aperture through first levels on north. Do not clad over its opening.
                    world=pos+Vector((*p['_anchor'],0))
                    if n.y>.75 and -179<world.x<-164 and z0<12.85:continue
                    if n.y<-.75 and -171<world.x<-156.5 and z0<23.6:continue
                    mat=cool if rng.random()<.29+.09*math.sin(j*.5+r*.37) else pale
                    if n.x>.83 and (133.9<world.y<138.9 or world.y>197.3):mat=dark
                    if detail:
                        face=.077+(j%3)*.004
                        points=[]
                        for d,bevel in ((.009,0.),(face-.018,0.),(face,.023)):
                            points.extend([a+u*x+n*d+UP*z for x,z in ((x0+bevel,z0+bevel),(x1-bevel,z0+bevel),(x1-bevel,z1-bevel),(x0+bevel,z1-bevel))])
                        mesh.add('BevelledMetalPanel',points,loft_faces(4,3),mat)
                    elif mat!=pale:slab(mesh,'CheckerboardStonePanel',a,u,n,x0,x1,z0,z1,.009,.077,mat)
            if n.x>.8 and L>18:
                for u0,u1,z0,z1 in ((.78,.792,hi-4.36,hi-3.22),(.803,.845,hi-4.12,hi-3.52),(.953,.967,hi-4.24,hi-2.95)):
                    slab(mesh,'BlankCornerIdentification',a,u,n,L*u0,L*u1,z0,z1,.18,.22,glow)
                if detail:
                    for wy0,wy1 in ((127.2,132.5),(133.9,138.9),(197.3,202.3)):
                        x0=max(.05,(wy0-a.y-p['_anchor'][1])/u.y);x1=min(L-.05,(wy1-a.y-p['_anchor'][1])/u.y)
                        if x1<=x0:continue
                        if wy0==127.2:
                            slab(mesh,'LitDisplayRecess',a,u,n,x0,x1,13.2,21.25,.089,.14,shop)
                            frame(mesh,'DisplayNicheJamb',a,u,n,x0,x1,13.2,21.25,.24,gold,.19,.35,12)
                        else:slab(mesh,'DarkEndCap',a,u,n,x0,x1,lo,hi-.04,.091,.15,dark)
        else:
            if n.y<-.75 or n.y>.75:continue
            count=max(3,round(L/8.))
            for j in range(count):
                x0=j*L/count;x1=(j+1)*L/count
                mat=[gold,shop,red,shop,dark][j%5]
                if n.x>.80:
                    wy=(a+u*((x0+x1)/2)).y+p['_anchor'][1]
                    mat=gold if 146.3<wy<164.2 else red if 164.2<=wy<181.3 else shop
                slab(mesh,'StoreEnvelope',a,u,n,x0+.04,x1-.04,3.4,hi,.03,.108,mat)
                if detail:
                    frame(mesh,'ShopPortal',a,u,n,x0+.24,x1-.24,.19,5.5,.13,gold if j%3==0 else dark,.16,.24,12)
                    for x in (x0+.23*(x1-x0),x0+.76*(x1-x0)):
                        pos=a+u*x+n*.13
                        mould(mesh,'StoreDoorReveal',pos+UP*.16,pos+UP*5.55,.085,.17,dark,n,12)
                        mould(mesh,'PullHandle',pos+n*.17+UP*.78,pos+n*.17+UP*1.32,.052,.065,gold,n,10)
                    if mat==red:
                        for z in range(4,10):
                            slab(mesh,'CrimsonLouvers',a,u,n,x0+.055,x1-.055,z,z+.16,.12,.23,red)
                            for j in range(max(2,round((x1-x0)/.58))):
                                x=x0+.075+j*.58
                                if x+.38<x1:slab(mesh,'PolishedRedShopInlay',a,u,n,x,x+.34,z+.04,z+.085,.235,.257,gold if (j+z)%5==0 else dark)

def _load_facade_plugin(asset_id):
    """Auto-discover standalone `Tools/blender/<slug>_facade.py` plugin without editing shared routers.

    Supports either:
    - part-level callable: `build_<slug>(mesh, part, slots)` (matches existing modules)
    - asset-level callable: `build_asset(mesh, asset)`
    Returns `(mode, callable)` or `(None, None)` when no standalone plugin exists.
    """
    import importlib
    from pathlib import Path
    slug = asset_id[3:] if asset_id.startswith('lm_') else asset_id
    mod_name = f'{slug}_facade'
    mod_file = Path(__file__).resolve().parent / f'{mod_name}.py'
    if not mod_file.exists():
        return None, None
    mod = importlib.import_module(mod_name)
    if hasattr(mod, 'build_asset'):
        return 'asset', getattr(mod, 'build_asset')
    part_fn = getattr(mod, f'build_{slug}', None)
    if callable(part_fn):
        return 'part', part_fn
    return None, None


def has_facade_plugin(asset_id):
    mode, _ = _load_facade_plugin(asset_id)
    return mode is not None


def make(mesh,asset):
    from wulin_portal_clearance import portals_for
    portals_for(mesh,asset)
    s=slots_of(asset);id=asset['asset_id']
    mode,plugin_fn=_load_facade_plugin(id)
    if mode=='asset':
        plugin_fn(mesh,asset)
        return
    fn=plugin_fn if mode=='part' else {'lm_hangzhou_tower_a':building_a,'lm_hangzhou_tower_b':building_b}.get(id)
    if fn is None:
        from wulin_tower_facades import models
        fn=models[id]
    for p in asset['source']['parameters']['parts']:
        p['_anchor']=asset['source']['parameters']['anchor']
        fn(mesh,p,s)
