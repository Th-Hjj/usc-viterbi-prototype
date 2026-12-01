"""Survey-specific Wulin roofs and street elevations. Mesh coordinates are east/north/up."""
import math
import random
from mathutils import Vector
from wulin_mesh import tube,loft_faces
from wulin_facade import UP,wall_edges,solid,slab,belt,frame,mould,select_front,every_opening
from wulin_commercial_buildings import retail_windows,ribbed_edges
from guoda_ground import build_guoda_ground,build_guoda_north_atrium
from theatre_facade import (
    build_unified_l_canopy, build_theatre_column, build_theatre_stairs,
    build_theatre_auditorium_and_foyer, build_ticket_office,
    build_rear_hotel_tower, build_rear_hotel_crown,
)
from hanglung_facade import build_hanglung
from hangzhou_center_facade import build_hangzhou_center
from zhejiang_grand_hotel_facade import build_zhejiang_grand_hotel
from wulin_landmark_geometry import phase,polygon,ring_shell,ellipsoid
from wulin_portal_clearance import line_sections

def detailed():return phase()!='massing'

def part_slots(s,names):return [s[key] for key in names.split()]

def adjusted_top(mesh,p,low,high,wall,cap,axis='y'):
    loop=p['outline'];dim=1 if axis=='y' else 0
    mi=min(pt[dim] for pt in loop);ma=max(pt[dim] for pt in loop)
    def z(pt):
        t=(pt[dim]-mi)/max(ma-mi,.01)
        return low+(high-low)*(2*t-1)**2
    corners=[]
    for pt,b in zip(loop,loop[1:]+loop[:1]):
        count=max(1,math.ceil(math.dist(pt,b)/2.3))
        corners.extend([(pt[0]+(b[0]-pt[0])*i/count,pt[1]+(b[1]-pt[1])*i/count) for i in range(count)])
    if sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(corners,corners[1:]+corners[:1]))<0:corners.reverse()
    lo=p['z_m'][0]
    # Both the tips and the soffit follow the shallow curve of the photographed roof.
    h1=high-lo
    bottom=[(x,y,z((x,y))-h1*.67 if high-lo<3.2 else lo) for x,y in corners]
    top=[(x,y,z((x,y))) for x,y in corners]
    ring_shell(mesh,p['id'],[bottom,top],wall,cap)

def decorative_bands(mesh,p,slot,interval,height=.20,depth=.15):
    lo,hi=p['z_m']
    for i in range(1,math.ceil((hi-lo)/interval)):
        z=lo+interval*i
        if z+height<hi:belt(mesh,p,z,height,depth,slot)

def luminous_panel(mesh,p,compass,width,height,z,slot,dist=.25,side=.5):
    faces=select_front(p,compass)
    if not faces:return
    a,u,n,L=max(faces,key=lambda e:e[3]);w=min(L*.85,width);x=(L-w)*side
    slab(mesh,'BlankMediaSurface',a,u,n,x,x+w,z,z+height,dist,dist+.042,slot)

def line_screen(mesh,p,screen,trim,inset=0.):
    pts=[Vector(v) for v in p['line']];top=p.get('top_z_m',23)
    hi=max(top) if isinstance(top,list) else top
    for a,b in zip(pts,pts[1:]):
        d=b-a;d.z=0;L=d.length;u=d/L;n=Vector((u.y,-u.x,0))
        # Generate a two-sided display wall seated flush into the facade fin rhythm.
        foot=Vector((a.x,a.y,0))-n*inset;lo=a.z
        slab(mesh,'UnletteredCornerDisplay',foot,u,n,0,L,lo,hi,-.14,.11,screen)
        for z in (lo,hi):
            p0=a-n*inset+UP*(z-a.z);p1=b-n*inset+UP*(z-b.z)
            mould(mesh,'DisplayEdge',p0,p1,.26,.34,trim,n,14)
    for idx,pt in enumerate((pts[0],pts[-1])):
        d=(pts[1]-pts[0]) if idx==0 else (pts[-1]-pts[-2]);d.z=0;u=d.normalized();n=Vector((u.y,-u.x,0))
        q=pt-n*inset
        tube(mesh,'ScreenJamb',[(*q,.15),(q.x,q.y,hi,.15)],trim,sides=12)

def theatre_soffit(mesh,p,metal,soffit):
    a,u,n,length=max(select_front(p,90),key=lambda e:e[3])
    depth=max((a-Vector((*xy,0))).dot(n) for xy in p['outline'])
    ns,nd=34,14
    def point(t,d,upper):
        curl=(max(0.,1.-d/10.5))**2
        sides=(2*t-1)**2
        high=17.32+.66*sides+2.65*curl
        low=15.57+.62*sides+4.00*curl
        return a+u*(t*length)-n*d+UP*(high if upper else low)
    vertices=[point(i/ns,depth*j/nd,upper) for upper in (False,True) for i in range(ns+1) for j in range(nd+1)]
    size=(ns+1)*(nd+1);faces=[]
    for i in range(ns):
        for j in range(nd):
            k=i*(nd+1)+j
            top=(k,k+nd+1,k+nd+2,k+1)
            faces.extend([tuple(reversed(top)),tuple(k+size for k in top)])
    border=[i*(nd+1) for i in range(ns+1)]+[ns*(nd+1)+j for j in range(1,nd+1)]+[i*(nd+1)+nd for i in reversed(range(ns))]+list(reversed(range(1,nd)))
    for i,j in zip(border,border[1:]+border[:1]):faces.append((i,j,j+size,i+size))
    mesh.add('RolledAluminiumCanopy',vertices,faces,[m for _ in range(ns*nd) for m in (soffit,metal)]+[metal]*len(border))
    for i in range(1,round(length/3.05)):
        t=i*3.05/length
        curve=[point(t,depth*j/nd,False)-UP*.018 for j in range(nd+1)]
        tube(mesh,'RolledPanelSeam',[(*pt,.024) for pt in curve],metal,sides=6)
    for j in range(1,6):
        d=j*1.77
        curve=[point(i/ns,d,False)-UP*.017 for i in range(ns+1)]
        tube(mesh,'TransversePanelSeam',[(*pt,.022) for pt in curve],metal,sides=6)

def theatre_shop_wings(mesh,p,s):
    ax,ay=p['_anchor']
    a=Vector((-134.55-ax,0,0));u=Vector((0,1,0));n=Vector((1,0,0))
    border=s['TheatreRetailFrame'];shop=s['TheatreShopfront'];dark=s['TheatreRetailWeave']
    for south,low,high in ((True,-32.,-17.3),(False,3.2,20.)):
        left,right=low-ay,high-ay
        # The rear return meets the recessed lobby. The front stays behind the six portico columns.
        slab(mesh,'WingRearEnclosure',a,u,n,left,right,.13,6.57,-6.65,-.25,shop)
        slab(mesh,'LightShopRoof',a,u,n,left-.08,right+.08,6.57,6.97,-6.65,.18,border)
        for x in (left,right-.30):
            slab(mesh,'StoneShopReturn',a,u,n,x,x+.30,.04,6.60,-4.05,.17,border)
        slab(mesh,'IntermediateShopFrame',a,u,n,left,right,3.11,3.53,-.25,.15,border)
        front=(a-n*.28+u*(left+.30),u,n,right-left-.60)
        retail_windows(mesh,p,shop,border,.15,3.10,2.65,faces=[front])
        if south:
            slab(mesh,'WovenSouthShopFascia',a,u,n,left+.30,right-.30,3.53,6.57,-.24,-.12,dark)
            # The woven panels flank the plain central sign. Each diagonal finishes inside its panel.
            mid=(left+right)/2
            for x0,x1 in ((left+.32,mid-2.1),(mid+2.1,right-.32)):
                for slope in (-1.,1.):
                    for j in range(math.ceil((x1-x0+3.)/.33)):
                        base=x0-3.+j*.33
                        lo=max(0.,x0-base);hi=min(3.,x1-base)
                        if hi-lo<.08:continue
                        z=lambda t:3.55+(t if slope>0 else 3.-t)
                        mould(mesh,'WovenFasciaStrand',a+u*(base+lo)+UP*z(lo)-n*.101,a+u*(base+hi)+UP*z(hi)-n*.101,.034,.031,s['TheatreSoffit'],n,6)
        else:
            slab(mesh,'NorthDisplayGlazing',a,u,n,left+.30,right-.30,3.53,6.57,-.24,-.145,shop)
            for frac in (.33,.66):
                x=left+(right-left)*frac
                slab(mesh,'NorthDisplayMullion',a,u,n,x-.065,x+.065,3.53,6.57,-.17,.06,border)


def theatre_roof_plant(mesh,p,s):
    a,u,n,L=max(select_front(p,90),key=lambda e:e[3])
    depth=max((a-Vector((*xy,0))).dot(n) for xy in p['outline'])
    low,top=p['z_m'];metal=s['TheatreSoffit'];shadow=s['TheatreRoofMetal']
    slab(mesh,'RecessedPlantPan',a,u,n,0,L,low,low+.30,-depth,0,shadow)
    for i in range(13):
        d=.30+(depth-.60)*i/12
        start=a-n*d+u*.18;end=a-n*d+u*(L-.18)
        for z in (top-1.,top):
            mould(mesh,'SteelTrussChord',start+UP*z,end+UP*z,.14,.12,metal,n,8)
        for j in range(11):
            x=start.lerp(end,j/11);y=start.lerp(end,(j+1)/11)
            mould(mesh,'SteelTrussWeb',x+UP*(top-1.+j%2),y+UP*(top-j%2),.08,.08,metal,n,6)
        for pt in (start,end):
            mould(mesh,'RoofTrussPost',pt+UP*(low+.30),pt+UP*top,.13,.13,metal,n,8)
    for f in (.03,.32,.64,.97):
        pt=a+u*(L*f)
        mould(mesh,'LongitudinalTie',pt+UP*(top-.11),pt-n*depth+UP*(top-.11),.084,.10,metal,u,8)
    for j,h in enumerate((.57,.85,.46,1.18,.70,1.31,.62,.54)):
        x=L*(.083+.116*j)
        slab(mesh,'EdgeVentChest',a,u,n,x-.49,x+.49,low+.30,low+.30+h,-2.65,-1.36,metal)
        slab(mesh,'VentRainCap',a,u,n,x-.57,x+.57,low+.30+h,low+.40+h,-2.71,-1.30,shadow)


def theatre(mesh,p,s):
    roof,col,glass,wall,back,granite,shop,screen,light=part_slots(s,'TheatreRoofMetal TheatreColumn TheatreLobbyGlass TheatreBackWall TheatreBackGlass TheatreGranite TheatreShopfront TheatreScreenGlow TheatreCanopyWashGlow')
    id=p['id'];lo,hi=p['z_m']
    if id=='east_portico_roof':
        build_unified_l_canopy(mesh,s,detailed=detailed())
    elif id=='south_return_roof':
        # Seamless 45-deg mitered south return roof is now built jointly by build_unified_l_canopy.
        return
    elif id=='eastern_central_stairs':
        build_theatre_stairs(mesh,s)
    elif id=='rear_hotel_tower':
        build_rear_hotel_tower(mesh,p,s,detailed=detailed())
    elif id=='rear_hotel_crown':
        build_rear_hotel_crown(mesh,p,s)
    elif id=='auditorium_skylight':
        if detailed():theatre_roof_plant(mesh,p,s)
        else:solid(mesh,p,back)
    elif id=='rear_hotel_transition':
        solid(mesh,p,wall)
        if detailed():belt(mesh,p,hi-.29,.22,.20,roof)
    elif id.startswith('front_column'):
        build_theatre_column(mesh,p,s,detailed=detailed())
    elif id=='auditorium_recessed_from_east':
        build_theatre_auditorium_and_foyer(mesh,p,s,detailed=detailed())
    elif id=='stage_fly_tower':
        # Photo-matched blue-grey glazed stage fly tower (lm_theatre_reverse_2026.jpg) with dark metal roof cap
        solid(mesh,p,back,(roof,roof))
    elif id=='south_ticket_office':
        build_ticket_office(mesh,p,s)
    else:
        solid(mesh,p,wall,(s['TheatreRetailFrame'],s['TheatreRetailFrame']))

def guoda(mesh,p,s):
    glass,deep,fin,band,pod,shop,screen=part_slots(s,'GuodaTowerGlass GuodaDeepGlass GuodaTowerFin GuodaFloorBand GuodaPodiumGlass GuodaShopfront GuodaCornerMediaGlow')
    clear=s.get('GuodaClearGlass',glass)
    id=p['id']
    if id=='screen_corner_arc':line_screen(mesh,p,screen,band,inset=.22);return
    lo,hi=p['z_m']
    def in_screen_arc(at,n):
        return at.x>31.2 and at.y>26.0 and n.x>.08 and n.y>.08
    if id=='upper_retail_terraces':
        # 10F set-back transparent rooftop skylight pavilion ("透明的顶楼") parallel to the podium wing.
        # Build dark interior floor slab, slender mullioned clear-glass walls, exposed internal steel roof
        # trusses (visible through the glass in baida_guoda_2020.jpg), and a glazed skylight ceiling grid.
        floor_part=dict(p,z_m=[lo,lo+.28],slices=[dict(z=[lo,lo+.28],pieces=sl['pieces']) for sl in p['slices']])
        solid(mesh,floor_part,band,(band,band))
        # Subtle warm recessed interior ceiling/core plinth inside the conservatory for realistic depth.
        wf=p.get('wing_frame')
        if wf:
            ox,oy=wf['origin'];ux,uy=wf['u'];vx,vy=wf['v'];u0,u1=wf['u_span'];v0,v1=wf['v_span']
            U=Vector((ux,uy,0.));V=Vector((vx,vy,0.));O=Vector((ox,oy,0.))
            def pt_uv(u_val,v_val,z_val):return O+U*u_val+V*v_val+UP*z_val
            # Perimeter glazed walls & slender mullions (no heavy projecting tower fins).
            for a,u,n,L in wall_edges(p['outline']):
                slab(mesh,'RooftopPavilionGlass',a,u,n,0,L,lo+.26,hi-.24,-.04,.04,clear)
                slab(mesh,'RooftopPavilionBase',a,u,n,0,L,lo,lo+.28,-.10,.08,band)
                slab(mesh,'RooftopPavilionHeader',a,u,n,0,L,hi-.28,hi+.04,-.12,.12,band)
                if detailed():
                    for tz in (lo+2.10,lo+4.15):
                        slab(mesh,'RooftopPavilionTransom',a,u,n,0,L,tz-.035,tz+.035,-.06,.065,band)
                    bays=max(1,round(L/1.55))
                    for j in range(bays+1):
                        mp=a+u*(L*j/bays)+n*.02
                        mould(mesh,'RooftopPavilionMullion',mp+UP*(lo+.24),mp+UP*(hi-.24),.065,.11,band,n,8)
            # Exposed internal steel Warren roof trusses & longitudinal skylight purlins (12 x 5 grid).
            z_bot_truss=hi-1.35;z_top_truss=hi-.18
            n_truss=11;n_purlin=5
            u_in0,u_in1=u0+1.5,u1-1.5;v_in0,v_in1=v0+1.5,v1-1.5
            for i in range(n_truss+1):
                uu=u_in0+(u_in1-u_in0)*i/n_truss
                mould(mesh,'SkylightTrussTop',pt_uv(uu,v_in0,z_top_truss),pt_uv(uu,v_in1,z_top_truss),.12,.16,band,U,8)
                mould(mesh,'SkylightTrussBot',pt_uv(uu,v_in0,z_bot_truss),pt_uv(uu,v_in1,z_bot_truss),.10,.13,band,U,8)
                if detailed():
                    n_web=8
                    for k in range(n_web):
                        va=v_in0+(v_in1-v_in0)*k/n_web;vb=v_in0+(v_in1-v_in0)*(k+1)/n_web
                        za,zb=(z_bot_truss,z_top_truss) if k%2==0 else (z_top_truss,z_bot_truss)
                        mould(mesh,'SkylightTrussWeb',pt_uv(uu,va,za),pt_uv(uu,vb,zb),.065,.075,band,U,6)
                # Grounded interior structural steel columns carrying the trusses cleanly to the 50.45 m floor.
                if i%2==0:
                    for vc in (v_in0+.6,v_in1-.6):
                        mould(mesh,'PavilionInteriorCol',pt_uv(uu,vc,lo+.26),pt_uv(uu,vc,z_bot_truss),.20,.20,fin,U,8)
            for j in range(n_purlin+1):
                vv=v_in0+(v_in1-v_in0)*j/n_purlin
                mould(mesh,'SkylightPurlin',pt_uv(u_in0,vv,z_top_truss+.03),pt_uv(u_in1,vv,z_top_truss+.03),.09,.12,band,V,8)
            # Transparent skylight glass roof sheet resting on top of the steel roof grid.
            roof_part=dict(p,z_m=[hi-.12,hi-.04],slices=[dict(z=[hi-.12,hi-.04],pieces=sl['pieces']) for sl in p['slices']])
            solid(mesh,roof_part,clear,(clear,clear))
        else:
            solid(mesh,p,clear,(band,clear))
        return
    if id=='continuous_crown':
        # Light, airy transparent glazed tower crown screen with recessed mechanical core inside.
        core_ring=[(27.6+(x-27.6)*.86,22.9+(y-22.9)*.86) for x,y in p['outline']]
        polygon(mesh,'CrownMechanicalCore',core_ring,lo,hi-2.35,band)
        for a,u,n,L in wall_edges(p['outline']):
            slab(mesh,'CrownClearScreen',a,u,n,0,L,lo+.15,hi-.28,-.04,.04,clear)
            slab(mesh,'CrownLowerRail',a,u,n,0,L,lo,lo+.28,-.10,.14,band)
            slab(mesh,'CrownTopCap',a,u,n,0,L,hi-.32,hi+.04,-.12,.16,fin)
        if detailed():
            ribbed_edges(mesh,p,fin,1.39,0,.15,.075,base=lo+.22,finish=hi-.28)
        return
    mat={'graduated_retail_base':pod,'main_retail_upper':pod,'curved_office_tower':glass,'oval_plant_lightwell':band,'north_atrium_inner_glass':deep}[id]
    cap=(band,band) if id in ('graduated_retail_base','main_retail_upper','curved_office_tower') else mat
    # Canonical shared exterior polylines so 3D fins and glass UV.x match to 0.000 m across all 3 parts and all slices.
    _chain_outer=[
        (54.936,-22.095),(52.678,26.425),(52.218,31.125),(50.618,36.625),(47.418,40.925),
        (43.118,44.025),(37.818,45.925),(31.618,46.625),(-39.212,50.097),(-55.956,50.717),
        (-55.016,18.271),(6.2,18.057),(6.7664,15.3542),(7.6712,12.8183),(8.8928,10.4772),
        (10.4096,8.3584),(12.2,6.4896),(14.2424,4.8986),(16.5152,3.6129),(18.9968,2.6603),
        (21.6656,2.0684),(24.5,1.865),
    ]
    _chain_se=[
        (24.5,1.865),(46.5,1.865),(48.8748,2.0324),(50.7213,2.5593),(52.0727,3.4825),
        (52.9623,4.8391),(53.4233,6.6659),(53.4889,9.0),
    ]
    def _build_segs(pts,anchor_idx,anchor_s):
        segs=[];cum=[0.]*len(pts)
        for i in range(anchor_idx+1,len(pts)):
            cum[i]=cum[i-1]+math.hypot(pts[i][0]-pts[i-1][0],pts[i][1]-pts[i-1][1])
        for i in range(anchor_idx-1,-1,-1):
            cum[i]=cum[i+1]-math.hypot(pts[i+1][0]-pts[i][0],pts[i+1][1]-pts[i][1])
        for i in range(len(pts)-1):
            ax,ay=pts[i];bx,by=pts[i+1];L=math.hypot(bx-ax,by-ay)
            if L>1e-6:segs.append((ax,ay,(bx-ax)/L,(by-ay)/L,L,cum[i]+anchor_s))
        return segs
    _segs_outer=_build_segs(_chain_outer,1,0.0)
    _s_se_end=-math.hypot(53.4889-52.678,9.0-26.425)
    _segs_se=_build_segs(_chain_se,len(_chain_se)-1,_s_se_end)

    def canonical_s_edge(x0,y0,x1,y1):
        """Return canonical arc-length s at (x0,y0) if edge (x0,y0)->(x1,y1) lies along a shared exterior chain."""
        ex,ey=x1-x0,y1-y0;eL=math.hypot(ex,ey)
        if eL<1e-5:return None
        ux,uy=ex/eL,ey/eL
        mx,my=(x0+x1)*.5,(y0+y1)*.5
        for segs in (_segs_outer,_segs_se):
            for ax,ay,dx,dy,L,s0 in segs:
                if ux*dx+uy*dy<.985:continue
                t=(mx-ax)*dx+(my-ay)*dy
                if t<-.08 or t>L+.08:continue
                perp=abs((mx-ax)*dy-(my-ay)*dx)
                if perp<.08:
                    return s0+((x0-ax)*dx+(y0-ay)*dy)
        return None

    g_slots={
        'band':band,'fin':fin,'clear':clear,'deep':deep,'shop':shop,
        'stone':s.get('GuodaBaseStone',band),
        'warm':s.get('GuodaInteriorWarm',fin),
        'champ':s.get('GuodaChampagneMetal',fin),
        'glow':s.get('GuodaShopLightGlow',fin),
        'red_glow':s.get('GuodaRedLogoGlow',screen),
        'white':s.get('GuodaWhiteFacade',fin),
        'wood':s.get('GuodaWarmWood',fin),
        'sign':s.get('GuodaStorefrontSignGlow',screen),
    }

    def guoda_solid_aligned():
        if id=='north_atrium_inner_glass':
            build_guoda_north_atrium(mesh,p,g_slots,detailed=detailed())
            return
        f_start=len(mesh.faces)
        if id=='graduated_retail_base' and len(p['slices'])>=2 and p['slices'][0]['z']==[0.0,5.85]:
            solid(mesh,dict(p,slices=[p['slices'][0]]),g_slots['stone'],(g_slots['stone'],g_slots['stone']))
            solid(mesh,dict(p,slices=[p['slices'][1]]),band,(band,band))
            f_start=len(mesh.faces)
            solid(mesh,dict(p,slices=p['slices'][2:]),mat,cap)
        else:
            solid(mesh,p,mat,cap)
        if id not in ('graduated_retail_base','main_retail_upper','curved_office_tower'):return
        for fi in range(f_start,len(mesh.faces)):
            uv=mesh.uv_faces.get(fi)
            if not uv or len(uv)!=4:continue
            v0,v1=mesh.vertices[mesh.faces[fi][0]],mesh.vertices[mesh.faces[fi][1]]
            s0=canonical_s_edge(v0[0],v0[1],v1[0],v1[1])
            if s0 is None:continue
            du=s0-uv[0][0]
            mesh.uv_faces[fi]=[(u+du,v) for u,v in uv]

    def guoda_ribs(base_z,finish_z,allow=None):
        spacing=1.39 if detailed() else 4.17
        depth=.30;width=.115
        cum=0.
        for a,u,n,L in wall_edges(p['outline']):
            b=a+u*L
            s0=canonical_s_edge(a.x,a.y,b.x,b.y)
            if s0 is None:s0=cum
            t=(-s0)%spacing
            if t<.001:t=0.
            while t<L-.016:
                at=a+u*t+n*(depth*.5)
                if allow is None or allow(at,n):
                    mould(mesh,'ExtrudedFacadeFin',at+UP*base_z,at+UP*finish_z,width,depth,fin,n,12)
                t+=spacing
            cum+=L

    guoda_solid_aligned()
    if id=='graduated_retail_base':
        if len(p['slices'])>=2 and p['slices'][0]['z']==[0.0,5.85]:
            build_guoda_ground(mesh,p,g_slots,detailed=detailed())
        else:
            retail_windows(mesh,p,shop,fin,.20,5.90,3.57)
        belt(mesh,p,5.90,.45,.28,band,'TransferCornice')
        if detailed():
            guoda_ribs(6.35,hi,allow=lambda at,n:not in_screen_arc(at,n))
            guoda_ribs(6.35,19.80,allow=in_screen_arc)
        for k in range(1,6):
            z=6.35+k*4.40
            if z<hi-.15:
                primary=(k%2==0)
                belt(mesh,p,z,.24 if primary else .13,.14 if primary else .11,band)
        if detailed():
            for a,u,n,L in wall_edges(p['outline']):
                if L<1.5:continue
                b=a+u*L
                y_cut=9.05 if (a.x>50. and b.x>50.) else 1.865
                if a.y>y_cut and b.y>y_cut:continue
                l0,l1=0.,L
                if abs(u.y)>1e-4:
                    ty=(y_cut-a.y)/u.y
                    if a.y>y_cut:l0=max(0.,min(L,ty))
                    elif b.y>y_cut:l1=max(0.,min(L,ty))
                if l1-l0<1.0:continue
                slab(mesh,'LowerTerraceGlassRail',a,u,n,l0,l1,hi+.04,hi+1.22,-.18,-.13,clear)
                slab(mesh,'LowerTerraceHandrail',a,u,n,l0,l1,hi+1.20,hi+1.28,-.20,-.11,fin)
                posts=max(1,round((l1-l0)/2.2))
                for j in range(posts+1):
                    pp=a+u*(l0+(l1-l0)*j/posts)-n*.155
                    mould(mesh,'LowerTerraceRailPost',pp+UP*hi,pp+UP*(hi+1.22),.045,.055,fin,n,6)
    if id=='main_retail_upper':
        if detailed():
            guoda_ribs(lo,hi,allow=lambda at,n:not in_screen_arc(at,n))
            guoda_ribs(39.55,hi,allow=in_screen_arc)
        for k in range(6,11):
            z=6.35+k*4.40
            if lo+.1<z<hi+.05:
                primary=(k%2==0)
                belt(mesh,p,min(z,hi-.24),.24 if primary else .13,.14 if primary else .11,band)
        if detailed():
            for a,u,n,L in wall_edges(p['outline']):
                if L<2.0:continue
                b=a+u*L
                if a.x>5.2 and b.x>5.2:continue
                l0,l1=0.,L
                if abs(u.x)>1e-4:
                    tx=(5.2-a.x)/u.x
                    if a.x>5.2:l0=max(0.,min(L,tx))
                    elif b.x>5.2:l1=max(0.,min(L,tx))
                if l1-l0<1.5:continue
                slab(mesh,'PodiumRoofFascia',a,u,n,l0,l1,hi-.34,hi+.02,-.02,.20,band)
                slab(mesh,'RoofTerraceGlassRail',a,u,n,l0,l1,hi+.04,hi+1.26,-.22,-.16,clear)
                slab(mesh,'RoofTerraceHandrail',a,u,n,l0,l1,hi+1.24,hi+1.32,-.24,-.14,fin)
                posts=max(1,round((l1-l0)/2.2))
                for j in range(posts+1):
                    pp=a+u*(l0+(l1-l0)*j/posts)-n*.19
                    mould(mesh,'RoofTerraceRailPost',pp+UP*hi,pp+UP*(hi+1.26),.045,.055,fin,n,6)
    if id=='curved_office_tower':
        guoda_ribs(lo,hi)
        if detailed():
            for k in range(11,27):
                z=6.35+k*4.40
                if lo+.2<z<hi-.2:
                    primary=(k%2==0)
                    belt(mesh,p,z,.24 if primary else .13,.14 if primary else .11,band)

def center_office_lobby(mesh,p,s):
    data=p['surveyed_office_doors'];ax,ay=p['_anchor']
    metal=s['CenterHotelSteel'];stone=s['CenterEntryStone'];glass=s['CenterFritGlass']
    u=Vector((1.,.1,0.)).normalized();n=Vector((u.y,-u.x,0.))
    def local(xy):return Vector((xy[0]-ax,xy[1]-ay,0.))
    # The stock mullions are cut by these two surveyed openings. Author the door assemblies inside them.
    previous=mesh.portals
    try:
        mesh.portals=[]
        for xy,width in zip(data['columns_xy'],data['column_widths_m']):
            pt=local(xy)
            slab(mesh,'OfficeEntranceStonePier',pt,u,n,-width/2,width/2,.01,data['column_top_m'],-.92,.09,stone)
        for left,right in data['openings_xy']:
            a=local(left);L=(local(right)-a).length;z=data['lintel_m'];r=data['drum_diameter_m']/2
            slab(mesh,'RecessedLobbyFloor',a,u,n,0,L,.006,.033,-3.29,.04,stone)
            slab(mesh,'RecessedLobbyCeiling',a,u,n,0,L,z,z+.09,-3.29,.06,metal)
            for j in range(4):
                slab(mesh,'OfficeLobbyWarmPanel',a,u,n,L*j/4+.014,L*(j+1)/4-.014,.045,z-.03,-3.27,-3.23,stone)
            slab(mesh,'RevolvingDoorLintel',a,u,n,0,L,z-.19,z+.07,-.34,.075,metal)
            hub=a+u*(L/2)-n*.39
            tube(mesh,'RevolvingSpindle',[(*(hub+UP*.034),.056),(*(hub+UP*(z-.26)),.056)],metal,sides=14)
            for side in (-1,1):
                x=L/2+side*r
                slab(mesh,'DoorSidelightJamb',a,u,n,x-.042,x+.042,.035,z-.19,-.28,-.19,metal)
                # Two clear openings on opposite sides of the drum, with narrow framed return panes.
                for j in range(12):
                    t0=math.radians(-53.+106.*j/12);t1=math.radians(-53.+106.*(j+1)/12)
                    q0=hub+u*(side*r*math.cos(t0))+n*(r*math.sin(t0));q1=hub+u*(side*r*math.cos(t1))+n*(r*math.sin(t1))
                    for h in (.085,z-.24):
                        mould(mesh,'CurvedDoorTrack',q0+UP*h,q1+UP*h,.066,.063,metal,n,8)
                    if j in (0,6,11):
                        mould(mesh,'DrumGlassEdge',q0+UP*.07,q0+UP*(z-.23),.044,.045,metal,n,8)
            for j in range(3):
                t=math.radians(21+120*j);v=u*math.cos(t)+n*math.sin(t);side=Vector((v.y,-v.x,0))
                slab(mesh,'TintedGlassTurningWing',hub,v,side,.11,r-.10,.11,z-.27,-.014,.014,glass)
                slab(mesh,'TurningWingStile',hub,v,side,r-.102,r-.065,.07,z-.24,-.032,.032,metal)
    finally:
        mesh.portals=previous


def hangzhou_center(mesh,p,s):
    glass,mull,fin,lower,soffit,steel,frit,stone,screen=part_slots(s,'CenterTowerGlass CenterTowerMullion CenterChampagneFin CenterLowerRetailGlass CenterFoldedSoffit CenterHotelSteel CenterFritGlass CenterEntryStone CenterMediaGlow')
    veil=s['CenterVeilGlass'];shade=s['CenterVeilShadowGlass']
    id=p['id'];lo,hi=p['z_m']
    if id.startswith('garden_'):
        foliage=s['CenterRoofFoliage'];surface=frit if p.get('surface_type')=='water' else foliage
        solid(mesh,p,stone,(stone,surface))
        for x,y,r,h in p.get('shrubs',[]):
            ax,ay=p['_anchor']
            ellipsoid(mesh,'ClippedEntryShrub',(x-ax,y-ay,hi+h*.43),(r,r*.93,h*.54),foliage,segments=15,rings=8)
        for x,y,r,h in p.get('plants',[]):
            ax,ay=p['_anchor'];x-=ax;y-=ay
            tube(mesh,'RoofGardenStem',[(x,y,hi,.095),(x+.05,y,hi+.57*h,.055)],stone,sides=7)
            ellipsoid(mesh,'RoofGardenCrown',(x+.05,y,hi+h*.67),(r,r*.94,h*.37),foliage,segments=9,rings=5)
        return
    upper=id in ('cantilevered_upper_retail','east_upper_retail')
    mat={'retail_ground':lower,'glazed_lower_shopping':lower,'cantilevered_upper_retail':veil,'east_upper_retail':veil,'setback_roof_garden_building':stone,'north_tower':glass,'south_tower':glass,'north_crown':mull,'south_crown':mull}[id]
    def prior_underside(y):
        t=max(0.,min(1.,(y+p['_anchor'][1]-175.715)/53.138))
        return 18.7+6.60*t
    def underside(y):
        world_y=y+p['_anchor'][1]
        t=max(0.,min(1.,(world_y-175.715)/53.138))
        weight=0. if id=='east_upper_retail' else max(0.,min(1.,(world_y-163.5)/12.215))
        return prior_underside(y)*(1.-weight)+(27.2+8.1*t)*weight
    def fold(x,y,z):
        if abs(z-15.2)>.005:return z
        ax,ay=p['_anchor']
        d=x+ax-145.854+.0894*(y+ay-175.715)
        return underside(y)-1.10*max(0.,1.-abs(d-9.5)/9.5)
    if id=='glazed_lower_shopping' or upper:
        solid(mesh,p,mat,(soffit,stone) if upper else mat,fold)
    else:solid(mesh,p,mat)
    if id=='retail_ground':
        for a,u,n,L in wall_edges(p['outline']):
            if L<6:continue
            mid=a+u*(.5*L);wx=mid.x+p['_anchor'][0];wy=mid.y+p['_anchor'][1]
            if n.x<-.7 and 166<wy<188:
                # Grounded structural lintel spanning the west garage portal so upper mullions never float.
                slab(mesh,'GaragePortalHeader',a,u,n,0,L,hi-.45,hi+.10,-.04,.22,steel)
                continue
            slab(mesh,'RaisedEntryPlinth',a,u,n,.14,L-.14,.04,.35,.032,.20,stone)
            if not detailed():continue
            bays=max(1,round(L/3.10))
            for j in range(bays):
                x=(j+.5)*L/bays
                slab(mesh,'TallPortalMullion',a,u,n,x-.075,x+.075,.34,hi,.06,.21,steel)
            if n.x<-.60 and wx<174 and 184.8<wy<233.4:
                if 202.5<wy<215.2:
                    frame(mesh,'LobbyDoorPortal',a,u,n,.18,L-.18,.30,hi-.22,.23,steel,.15,.27,10)
                elif L>3:
                    slab(mesh,'LowDisplayWindow',a,u,n,.17,L-.17,1.8,6.8,.17,.25,shade)
            if (n.x<-.60 or n.y<-.60) and not (n.y<-.70 and 220<wx<254):
                slab(mesh,'RetailMidTransom',a,u,n,.08,L-.08,4.20,4.36,.06,.21,steel)
        ax,ay=p['_anchor']
        if p.get('surveyed_office_doors'):
            center_office_lobby(mesh,p,s)
        if 'office_secondary' in p:
            study=p['office_secondary'];start,end=study['glass_front_xy']
            a=Vector((start[0]-ax,start[1]-ay,0.));b=Vector((end[0]-ax,end[1]-ay,0.))
            u=(b-a).normalized();n=Vector((u.y,-u.x,0));L=(b-a).length;h=study['canopy_top_m']
            slab(mesh,'SecondaryGlassVestibule',a,u,n,0,L,.005,h-.24,-study['return_m'],0.,lower)
            slab(mesh,'BrushedCanopyFascia',a,u,n,-.07,L+.07,h-.26,h,-.12,study['canopy_projection_m'],steel)
            for j in range(7):
                x=.063+j*(L-.126)/6
                slab(mesh,'VestibuleMullion',a,u,n,x-.037,x+.037,.025,h-.25,.003,.085,steel)
            angle=math.radians(study['seat_axis_deg_from_east'])
            u=Vector((math.cos(angle),math.sin(angle),0.));n=Vector((u.y,-u.x,0.))
            for x,y,l,w,h in study['seats_xy_lwh']:
                origin=Vector((x-ax,y-ay,0.))
                slab(mesh,'OfficeGraniteBench',origin,u,n,-l*.5,l*.5,.004,h-.019,-w*.5,w*.5,stone)
                slab(mesh,'HonedBenchTop',origin,u,n,-l*.5+.008,l*.5-.008,h-.019,h,-w*.5+.008,w*.5-.008,stone)
        for canopy in p.get('entrance_canopies',[]):
            start,end=canopy['wall_xy'];a=Vector((start[0]-ax,start[1]-ay,0.))
            b=Vector((end[0]-ax,end[1]-ay,0.));L=(b-a).length;u=(b-a)/L
            n=Vector((*canopy['outward_xy'],0.)).normalized()
            d=canopy['projection_m'];z=canopy['soffit_m'];bays=canopy['bays']
            first_vertex=len(mesh.vertices)
            for i in range(bays):
                cover=d if canopy['glazed'] else d*.57
                slab(mesh,'CanopyInfill',a,u,n,L*i/bays+.06,L*(i+1)/bays-.06,z+.16,z+.25,.0,cover,frit if canopy['glazed'] else soffit)
                if not canopy['glazed']:
                    for j in range(6):
                        depth=cover+(d-cover)*(j+.5)/6.
                        slab(mesh,'OfficeCanopyLouver',a,u,n,L*i/bays,L*(i+1)/bays,z+.12,z+.20,depth-.045,depth+.045,steel)
            for i in range(bays+1):
                p0=a+u*(i*L/bays)+UP*z
                mould(mesh,'CanopyOutrigger',p0,p0+n*d,.18,.24,steel,UP,10)
            mould(mesh,'OuterFascia',a+n*d+UP*z,b+n*d+UP*z,.27,.22,steel,n,10)
            rise=canopy.get('front_rise_m',0.)
            if rise:
                for j in range(first_vertex,len(mesh.vertices)):
                    v=Vector(mesh.vertices[j]);depth=max(0.,min(d,(v-a).dot(n)))
                    mesh.vertices[j]=(v.x,v.y,v.z+rise*depth/d)
    if id=='glazed_lower_shopping':
        # Align vertical mullions to 3.10 m matching retail_ground; replace south office face with clean blue-grey glass & dark transfer fascia.
        for a,u,n,L in wall_edges(p['outline']):
            if n.y<-.70 and L>6:
                slab(mesh,'SouthOfficeCurtainBack',a,u,n,0,L,lo+.85,hi,.01,.055,glass)
                slab(mesh,'SouthTransferFascia',a,u,n,0,L,lo-.12,lo+.88,-.02,.21,steel)
            elif L>4:
                slab(mesh,'LowerShoppingTransfer',a,u,n,0,L,lo-.08,lo+.22,-.02,.18,steel)
        if detailed():
            ribbed_edges(mesh,p,mull,3.10,3.35,.16,.115,base=lo+.88,allow=lambda at,n:n.y<-.70)
            ribbed_edges(mesh,p,mull,3.10,3.35,.16,.115,base=lo+.18,allow=lambda at,n:not (n.y<-.70))
        luminous_panel(mesh,p,270,17.,5.9,lo+.28,screen,.21)
    if upper:
        def veil_height(y,old):
            w=underside(y)
            old_base=prior_underside(y)
            return w+(hi-w)*(old-old_base)/(35.5-old_base)
        if id=='cantilevered_upper_retail' and detailed():
            # Architectural diamond/chevron panel seam relief hugging the exact triangulated soffit plane.
            soffit_tris=[]
            for band in p['slices']:
                z0,_=band['z']
                for piece in band['pieces']:
                    flat=[v for r in piece['rings'] for v in r]
                    pts3=[(x,y,fold(x,y,z0)) for x,y in flat]
                    for t0,t1,t2 in piece['triangles']:
                        soffit_tris.append((pts3[t0],pts3[t1],pts3[t2]))
            def soffit_z(px,py):
                for (x0,y0,z0),(x1,y1,z1),(x2,y2,z2) in soffit_tris:
                    denom=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
                    if abs(denom)<1e-9:continue
                    a=((y1-y2)*(px-x2)+(x2-x1)*(py-y2))/denom
                    b=((y2-y0)*(px-x2)+(x0-x2)*(py-y2))/denom
                    c=1.-a-b
                    if a>=-1e-4 and b>=-1e-4 and c>=-1e-4:
                        return a*z0+b*z1+c*z2
                return None
            xs=[q[0] for q in p['outline']];ys=[q[1] for q in p['outline']]
            cx=(min(xs)+max(xs))*.5;cy=(min(ys)+max(ys))*.5
            span=max(max(xs)-min(xs),max(ys)-min(ys))*.75
            for deg in (38.,-38.):
                ang=math.radians(deg)
                du=Vector((math.cos(ang),math.sin(ang),0.));dv=Vector((-du.y,du.x,0.))
                for k in range(-18,19):
                    off=k*3.85;seg=[]
                    steps=52
                    for s_i in range(steps+1):
                        t=-span+2*span*s_i/steps
                        px=cx+du.x*t+dv.x*off;py=cy+du.y*t+dv.y*off
                        zz=soffit_z(px,py)
                        if zz is not None:
                            seg.append(Vector((px,py,zz-.038)))
                        else:
                            if len(seg)>=2:
                                for p0,p1 in zip(seg,seg[1:]):
                                    mould(mesh,'FoldedSoffitPanelSeam',p0,p1,.085,.065,steel,-UP,6)
                            seg=[]
                    if len(seg)>=2:
                        for p0,p1 in zip(seg,seg[1:]):
                            mould(mesh,'FoldedSoffitPanelSeam',p0,p1,.085,.065,steel,-UP,6)
        for a,u,n,L in wall_edges(p['outline']):
            pairs=max(1,round(L/4.45));count=pairs*2
            module=L/pairs
            # On the west photo elevation, the upper centre is dark except one
            # complete bay and the brighter southern third of the facade.
            for j in range(count):
                if n.x<-.9 and (j==6 or j>=round(count*.68)):continue
                start=a+n*.045+u*(L*j/count);end=start+u*(L/count)
                verts=[tuple(at+UP*veil_height(at.y,z)) for at,z in ((start,28.2),(end,28.2),(end,33.7),(start,33.7))]
                mesh.add('RecessedVeilSpandrel',verts,[(0,1,2,3)],shade)
            for j in range(count):
                x=(j//2+(.36 if j%2==0 else .938))*module
                at=a+u*x+n*.16
                base=underside(at.y)
                points=[];direction=1 if j%2==0 else -1
                for z,width,depth,drift in ((base,.81,.37,0),(veil_height(at.y,28.2),.74,.46,-.05),(veil_height(at.y,31.9),.42,.59,.46),(hi,.95,.37,0)):
                    c=at+u*(direction*drift)+UP*z
                    points.extend([tuple(c-u*(width*.5)),tuple(c+n*depth-u*(direction*width*.18)),tuple(c+u*(width*.5)+n*.085),tuple(c+u*(width*.5)-n*.025)])
                mesh.add('FoldedChampagneBlade',points,loft_faces(4,4),fin)
            start=a+n*.17;end=start+u*L
            mould(mesh,'FoldedSoffitReturn',start+UP*underside(start.y),end+UP*underside(end.y),.19,.38,soffit,n,10)
    if id in ('north_tower','south_tower'):
        ribbed_edges(mesh,p,mull,2.89 if detailed() else 5.77,4.0,.17,.11)
        if detailed():decorative_bands(mesh,p,fin,15.97,.25,.10)
    if id.endswith('crown'):
        ribbed_edges(mesh,p,steel,1.63 if detailed() else 3.26,0,.115,.083)

def hangzhou_hotel(mesh,p,s):
    glass,shaft,metal,black,wall,gold,shop,screen,rim,red=part_slots(s,'HotelGuestGlass HotelSilverShaft HotelDiskMetal HotelDiskGlass DepartmentWall DepartmentGoldFrame DepartmentShopfront DepartmentScreenGlow HotelDiskRimGlow HotelShaftSignGlow')
    id=p['id']
    if id=='northwest_screen_arc':line_screen(mesh,p,screen,gold,inset=0.);return
    lo,hi=p['z_m'];mat={'retail_base':wall,'north_department_crown':wall,'blue_guestroom_slab':glass,'west_round_shaft':shaft,'disk_lower_ledge':metal,'disk_dark_waist':black,'upper_restaurant_disk':metal,'disk_top_lip':metal}[id]
    solid(mesh,p,mat)
    def in_nw_screen(pt,n):
        return pt.x<-4.2 and pt.y>13.0 and (n.x<-.04 or n.y>.04)
    if id=='retail_base':
        all_edges=list(wall_edges(p['outline']))
        arched_edges=[e for e in all_edges if not (e[2].x>.5 or e[2].y<-.6 or e[3]<5)]
        other_edges=[e for e in all_edges if (e[2].x>.5 or e[2].y<-.6 or e[3]<5)]
        if other_edges:
            retail_windows(mesh,p,shop,gold,.16,7.98 if detailed() else 5.70,3.76,faces=other_edges)
        for a,u,n,L in arched_edges:
            num=max(1,round(L/7.53))
            bay=L/num
            # Continuous horizontal bronze arch entablature cornice cleanly above arch crowns (z=11.45..12.15 m).
            slab(mesh,'ArchCorniceReveal',a,u,n,0,L,11.34,11.48,.02,.28,s['HotelLiftReveal'])
            slab(mesh,'ArchEntablatureCornice',a,u,n,0,L,11.45,12.15,-.02,.44,gold)
            # Align upper DepartmentVerticalFin directly over the structural piers (j*bay), starting above cornice (z=12.10 m).
            for j in range(num+1):
                x=j*bay;pos=a+u*x+n*.23
                if not in_nw_screen(pos,n):
                    mould(mesh,'DepartmentVerticalFin',pos+UP*12.10,pos+UP*(hi-.18),.34,.40,gold,n,12)
                # Grounded structural stone pier beneath each upper fin.
                pier_w=.52 if 0<j<num else .36
                x0=max(0.,x-pier_w);x1=min(L,x+pier_w)
                slab(mesh,'DepartmentBasePier',a,u,n,x0,x1,.02,11.45,.02,.28,wall)
            for j in range(num):
                x_mid=(j+.5)*bay;pos=a+u*x_mid+n*.23
                r=min(3.00,.43*bay)
                # Recessed arched storefront glazing + slender internal mullions aligned with ground piers.
                slab(mesh,'ArchStorefrontGlass',a,u,n,x_mid-r,x_mid+r,.16,7.80,.02,.085,shop)
                # Faceted semicircular arch fanlight glazing following exact arch silhouette.
                n_seg=12
                for k in range(n_seg):
                    t0=math.pi*k/n_seg;t1=math.pi*(k+1)/n_seg
                    dx0=r*math.cos(math.pi-t0);dx1=r*math.cos(math.pi-t1)
                    z_top=7.80+3.50*math.sin((t0+t1)*.5)
                    slab(mesh,'ArchFanlightGlass',a,u,n,x_mid+dx0,x_mid+dx1,7.80,z_top,.02,.085,shop)
                if detailed():
                    # Internal vertical bronze mullions stopping cleanly at arch soffit + transoms at 4.20 & 7.80 m.
                    for frac in (-.5,0.,.5):
                        dx=frac*r
                        z_arch=7.80+3.50*math.sqrt(max(0.,1.-(dx/r)**2))
                        mp=a+u*(x_mid+dx)+n*.125
                        mould(mesh,'ArchInternalMullion',mp+UP*.18,mp+UP*(z_arch-.06),.068,.095,gold,n,8)
                    for tz in (4.20,7.80):
                        slab(mesh,'ArchTransom',a,u,n,x_mid-r,x_mid+r,tz-.055,tz+.055,.06,.165,gold)
                    # Sculpted semicircular bronze arch surround molding.
                    points=[pos-u*r+UP*.18,pos-u*r+UP*7.80]
                    points.extend(pos+u*(r*math.cos(math.pi*k/18))+UP*(7.80+3.50*math.sin(math.pi*k/18)) for k in range(18,-1,-1))
                    points.append(pos+u*r+UP*.18)
                    runs=[]
                    for p0,p1 in zip(points,points[1:]):
                        if (p1-p0).length<.001:continue
                        for start,finish in line_sections(mesh,p0,p1,.121):
                            first=p0.lerp(p1,start);last=p0.lerp(p1,finish)
                            if runs and (runs[-1][-1]-first).length<.002:runs[-1].append(last)
                            else:runs.append([first,last])
                    for run in runs:tube(mesh,'ArchedShopfront',[(*pt,.121) for pt in run],gold,sides=11)
                    # Upper podium fluted/latticed bronze louver texture between vertical fins (12.15..22.15 m).
                    mid_pt=a+u*x_mid
                    if not in_nw_screen(mid_pt,n):
                        mould(mesh,'DepartmentMidMullion',a+u*x_mid+n*.14+UP*12.15,a+u*x_mid+n*.14+UP*(hi-.25),.095,.14,gold,n,8)
                        for lz in (13.4,14.8,16.2,17.6,19.0,20.4,21.6):
                            slab(mesh,'DepartmentUpperLouver',a,u,n,j*bay+.22,(j+1)*bay-.22,lz-.055,lz+.055,.05,.15,gold)
        belt(mesh,p,hi-.34,.34,.36,gold,'DepartmentMidCornice')
    if id=='blue_guestroom_slab':
        belt(mesh,p,lo,.45,.24,metal,'TowerPodiumCollar')
        ribbed_edges(mesh,p,metal,1.67 if detailed() else 4.18,3.5,.10,.073)
        for a,u,n,L in select_front(p,0)+select_front(p,180):
            if L<16:continue
            slab(mesh,'HotelTitleFascia',a,u,n,.45,L-.45,hi-3.28,hi-.37,.095,.23,s['HotelLiftReveal'])
            for j in range(5):
                x=L*(.22+.135*j)
                slab(mesh,'BlankHotelTitle',a,u,n,x-.40,x+.40,hi-2.18,hi-1.60,.235,.27,s['HotelCrownSignGlow'])
            if detailed():
                rng=random.Random(271 if n.y>0 else 396)
                for row in range(1,int((hi-lo-4)/3.5)):
                    for k in range(1,int(L/1.6)):
                        if rng.random()>.43:continue
                        x=k*1.6+rng.uniform(-.25,.25);z=lo+row*3.5+rng.uniform(.25,1.15)
                        slab(mesh,'GuestroomReadingLight',a,u,n,x-.095,x+.095,z,z+.093,.125,.15,s['HotelCrownSignGlow'])
    if id=='north_department_crown':
        for a,u,n,L in wall_edges(p['outline']):
            if n.y<-.65:continue
            if L>12.:
                count=max(1,round(L/7.53))
                for j in range(1,count):
                    pos=a+u*(j*L/count)+n*.15
                    if not in_nw_screen(pos,n):
                        mould(mesh,'UpperDepartmentFin',pos+UP*(lo+.02),pos+UP*(hi-.42),.62,.46,gold,n,12)
                if detailed():
                    for j in range(count):
                        mid_pt=a+u*((j+.5)*L/count)
                        if in_nw_screen(mid_pt,n):continue
                        for lz in (24.0,25.6,27.2,28.8,30.4,32.0,33.6):
                            slab(mesh,'CrownUpperLouver',a,u,n,j*L/count+.35,(j+1)*L/count-.35,lz-.055,lz+.055,.04,.14,gold)
        belt(mesh,p,hi-.46,.40,.21,wall,'NorthParapet')
        belt(mesh,p,hi-.95,.18,.36,gold,'GoldFasciaReturn')
    if id=='west_round_shaft':
        belt(mesh,p,lo,.45,.24,metal,'ShaftPodiumCollar')
        ribbed_edges(mesh,p,metal,1.49 if detailed() else 2.99,0,.064,.083)
        aim=Vector((-.93,-.37,0))
        a,u,n,L=max(wall_edges(p['outline']),key=lambda e:e[2].dot(aim))
        pos=a+u*(.5*L)+n*.09
        for offset in (-.44,.44):
            column=pos+u*offset
            mould(mesh,'ShaftVerticalSign',column+UP*48,column+UP*105.65,.065,.06,red,n,8)
        if detailed():
            for j in range(103):
                z=48+j*.55
                mould(mesh,'ShaftSignHorizontalLouver',pos-u*.44+UP*z,pos+u*.44+UP*z,.068,.06,red,n,6)
        for a,u,n,L in wall_edges(p['outline']):
            bearing=math.degrees(math.atan2(n.x,n.y))%360
            if not (297<=bearing<=307 or 323<=bearing<=334):continue
            slab(mesh,'LiftShaftRecess',a,u,n,0,L,lo+.12,hi-.11,.035,.089,s['HotelLiftReveal'])
            if detailed():
                for i in range(1,round((hi-lo)/1.15)):
                    z=lo+i*1.15
                    slab(mesh,'LiftTrackJoint',a,u,n,0,L,z,z+.041,.088,.11,metal)
    if id in ('disk_top_lip','disk_lower_ledge'):
        belt(mesh,p,hi-.17,.093,.095,rim,'DiskLightEdge')
    if id=='disk_dark_waist' and detailed():ribbed_edges(mesh,p,metal,1.24,0,.095,.083)
    if id in ('upper_restaurant_disk','disk_lower_ledge') and detailed():
        ribbed_edges(mesh,p,shaft,.86,0,.069,.038)
        belt(mesh,p,lo+.12,.12,.095,metal,'TurntableLowerFlashing')

def zhejiang_hotel(mesh,p,s):
    glass,end,fin,stone,frame_s,under,bronze,shop,strip,light=part_slots(s,'ZhejiangHotelGlass ZhejiangHotelEnd ZhejiangHotelFin ZhejiangEntranceStone ZhejiangCanopyFrame ZhejiangCanopyUnder ZhejiangDoorBronze ZhejiangShopfront ZhejiangTowerStripGlow ZhejiangPortalGlow')
    id=p['id'];lo,hi=p['z_m']
    if id=='east_foyer_canopy':
        a,u,n,L=max(select_front(p,90),key=lambda e:e[3])
        depth=9.
        slab(mesh,'ContinuousEntryHeader',a,u,n,0,L,lo,hi,-.17,.07,frame_s)
        slab(mesh,'EntryHeaderBlankSign',a,u,n,.39*L,.61*L,lo+.30,lo+.52,.073,.092,light)
        slab(mesh,'EntranceSoffit',a,u,n,0,L,lo+.04,lo+.23,-depth,-.10,under)
        slab(mesh,'MetalWallBehindFoldedSheets',a,u,n,-.12,L+.12,hi,22.63,-depth-.21,-depth-.09,s['ZhejiangEntryCladding'])
        slab(mesh,'LobbyDoorGlazing',a,u,n,.15,L-.15,.46,4.79,-depth+.09,-depth+.19,shop)
        slab(mesh,'EntranceStoneHeader',a,u,n,.12,L-.12,4.79,5.05,-depth+.06,-depth+.46,stone)
        for x in (.95,L-.95):
            slab(mesh,'PolishedStoneJamb',a,u,n,x-.27,x+.27,.46,4.79,-depth+.08,-depth+.44,stone)
        for j in range(7):
            x=(.055+.89*j/6)*L
            slab(mesh,'WarmLobbyDoorFrame',a,u,n,x-.078,x+.078,.46,4.80,-depth+.20,-depth+.38,bronze)
        slab(mesh,'GlazedDoorTransom',a,u,n,.22,L-.22,3.65,3.78,-depth+.21,-depth+.37,bronze)
        for k in range(3):
            slab(mesh,'PolishedEntryStep',a,u,n,-.15,L+.15,.005,.153*(3-k),-depth+.20,-depth+1.20+k*.35,stone)
        ax,ay=p['_anchor']
        cx,cy=-37.34-ax,-261.78-ay
        tube(mesh,'RoundPolishedNorthPier',[(cx,cy,.05,.60),(cx,cy,.45,.64),(cx,cy,6.53,.60)],stone,sides=32)
        tube(mesh,'SilverPierSleeve',[(cx,cy,6.53,.61),(cx,cy,22.58,.61)],fin,sides=32)
        for j in range(6):
            mid=L*(j+.5)/6;w=L*.090
            profile=[(0.,hi-.02),(-1.8,hi+.82),(-3.95,hi+2.21),(-6.05,hi+4.12),(-7.45,hi+6.69),(-8.40,hi+9.08),(-8.78,hi+12.07),(-8.90,22.55)]
            vertices=[]
            for d,z in profile:
                for side,dd in [(-1,0),(1,0),(1,-.11),(-1,-.11)]:
                    vertices.append(a+u*(mid+side*w*.5)+n*(d+dd)+UP*z)
            mesh.add('FlaredSilverEntrySheet',vertices,loft_faces(4,len(profile)),fin)
        for x in (.10,L-.10):
            def joint(d,z):return a+u*x+n*d+UP*z
            for j in range(3):
                d0=-j*3.;d1=d0-3.;top=hi+.10+j*1.25
                mould(mesh,'ExposedSideTruss',joint(d0,lo+.25),joint(d1,top+1.25),.16,.19,frame_s,u,8)
                mould(mesh,'ExposedSideTruss',joint(d0,top),joint(d1,top+1.25),.16,.19,frame_s,u,8)
        if detailed():
            for j in range(15):
                d=-.50-j*.53
                pts=[a+u*(L*k/14)+n*d+UP*(lo-.04-.41*math.sin(k*math.pi/14)) for k in range(15)]
                tube(mesh,'CatenaryCable',[(*v,.012) for v in pts],bronze,sides=6)
                for k,v in enumerate(pts):
                    if (j+k)%2==0:tube(mesh,'DoorCanopyFairyLight',[(*v,.024),(*(v-UP*.042),.025)],light,sides=6)
        return
    mat={'street_podium':s['ZhejiangEntryCladding'],'curved_lobby_glass':s['ZhejiangLobbyGlass'],'curved_sector_guest_tower':glass,'narrow_crown':end,'diagonal_end_spine':end}[id]
    def rim(x,y):
        coord=Vector((x+p['_anchor'][0],y+p['_anchor'][1]))
        trace=p['top_edge_xyz'];best_dist=float('inf');height=0.
        for a,b in zip(trace,trace[1:]+trace[:1]):
            start=Vector(a[:2]);delta=Vector(b[:2])-start
            t=max(0.,min(1.,(coord-start).dot(delta)/delta.length_squared))
            dist=(start+delta*t-coord).length_squared
            if dist<best_dist:best_dist=dist;height=a[2]+(b[2]-a[2])*t
        return height
    def stepped_rim(x,y,cx):
        for boundary,h in p.get('south_rim_steps',[]):
            if cx+p['_anchor'][0]<boundary:
                south=max(0.,min(1.,(-y-p['_anchor'][1]-266.5)/5.0))
                return south*h+(1.-south)*rim(x,y)
        return rim(x,y)
    if id in ('curved_sector_guest_tower','narrow_crown'):
        for row in p['slices']:
            for piece in row['pieces']:
                pts=piece['rings'][0];cx=sum(x for x,y in pts)/len(pts)
                def cap(x,y,z):
                    roof=stepped_rim(x,y,cx)
                    if id=='narrow_crown':return roof+(1.2 if z>lo+.01 else 0.)
                    return roof if z>lo+.01 else lo
                solid(mesh,dict(p,slices=[dict(z=row['z'],pieces=[piece])]),mat,elevation=cap)
    else:solid(mesh,p,mat)
    if id=='street_podium':
        faces=[e for e in wall_edges(p['outline']) if not (e[2].x>.9 and -276<(e[0]+e[1]*e[3]*.5).y+p['_anchor'][1]<-262)]
        retail_windows(mesh,p,shop,bronze,.28,5.1,3.58,faces=faces)
        belt(mesh,p,5.10,.42,.26,frame_s,'PodiumShopCornice')
        belt(mesh,p,hi-.38,.42,.26,fin,'PodiumParapetCap')
        if detailed():
            # Photo-faithful stone/aluminum panel grid & recessed upper podium windows across 5.5..13.1 m.
            for a,u,n,L in faces:
                if L<4.5:continue
                bays=max(1,round(L/3.58));pitch=L/bays
                for z_joint in (7.35,9.35,11.35):
                    slab(mesh,'PodiumCladdingJoint',a,u,n,0,L,z_joint-.035,z_joint+.035,.01,.055,frame_s)
                for j in range(bays):
                    x0=j*pitch;x1=(j+1)*pitch
                    slab(mesh,'PodiumVerticalSeam',a,u,n,x0-.03,x0+.03,5.52,hi-.38,.01,.055,frame_s)
                    # Recessed podium windows on 2F & 3F matching real Zhejiang Grand Hotel wings.
                    for wz0,wz1 in ((6.25,8.35),(9.65,11.65)):
                        slab(mesh,'PodiumUpperWindow',a,u,n,x0+.32,x1-.32,wz0,wz1,.015,.065,s['ZhejiangLobbyGlass'])
                        frame(mesh,'PodiumWindowFrame',a,u,n,x0+.32,x1-.32,wz0,wz1,.095,frame_s,.075,.11,8)
    if id=='curved_lobby_glass':
        ribbed_edges(mesh,p,bronze,2.15,4.15,.11,.075)
        belt(mesh,p,hi-.35,.38,.22,fin,'LobbyTopTransfer')
    if id=='curved_sector_guest_tower':
        # Continuous horizontal transfer cornice + grounded structural piers under east foyer overhang (z=0..22.66 m).
        belt(mesh,p,lo-.48,.56,.28,fin,'TowerBaseTransfer')
        belt(mesh,p,lo-.68,.24,.18,under,'TowerTransferSoffit')
        for px,py in ((26.4,-4.6),(26.4,-15.8)):
            tube(mesh,'EastOverhangGroundPier',[(px,py,.04,.58),(px,py,.48,.62),(px,py,6.50,.58)],stone,sides=24)
            tube(mesh,'EastOverhangPierSleeve',[(px,py,6.50,.60),(px,py,lo+.05,.60)],fin,sides=24)
        edges=[]
        for a,u,n,L in wall_edges(p['outline']):
            cuts=[0.,L]
            if abs(u.x)>.001:
                for x,_ in p.get('south_rim_steps',[]):
                    distance=(x-p['_anchor'][0]-a.x)/u.x
                    if .002<distance<L-.002:cuts.append(distance)
            cuts.sort()
            edges.extend((a+u*start,u,n,stop-start) for start,stop in zip(cuts,cuts[1:]))
        for a,u,n,L in edges:
            step=3.39 if detailed() else 6.78
            count=max(1,round(L/step));endpt=a+u*L
            side=(a.x+endpt.x)*.5
            za,zb=stepped_rim(a.x,a.y,side),stepped_rim(endpt.x,endpt.y,side)
            for j in range(count):
                t=(j+.5)/count;pos=a+u*(L*t)+n*.16;top=stepped_rim(pos.x,pos.y,pos.x)
                mould(mesh,'EmphasizedVerticalRib',pos+UP*lo,pos+UP*top,.20,.34,fin,n,12)
            for j in range(1,math.ceil((max(za,zb)-lo)/3.58)):
                z=lo+j*3.58
                left,right=0.,L
                if min(za,zb)<z and abs(za-zb)>.01:
                    x=max(0.,min(L,L*(z-za)/(zb-za)))
                    if za>zb:right=x
                    else:left=x
                if right-left<.12:continue
                slab(mesh,'CurvedFloorBand',a,u,n,left,right,z-.16,z+.11,.02,.17,fin)
                if detailed():
                    for dz in (-.20,.14):
                        f0=a+u*left+n*.18+UP*(z+dz);f1=a+u*right+n*.18+UP*(z+dz)
                        mould(mesh,'PressurePlate',f0,f1,.055,.10,bronze if dz<0 else fin,n,10)
        for strip_data in p['light_strips']:
            angle=math.radians(strip_data['outward_azimuth_deg'])
            n=Vector((math.sin(angle),math.cos(angle),0.));x,y=strip_data['local_xy']
            at=Vector((x-p['_anchor'][0],y-p['_anchor'][1],0.))+n*.33
            for low,high in (strip_data['long_streak_z_m'],strip_data['cap_z_m']):
                mould(mesh,'GuestroomWarmRib',at+UP*low,at+UP*high,.091,.06,strip,n,10)
    if id=='diagonal_end_spine':
        # Grounded into street_podium (z=12.5..105.0 m) with collar trims & continuous floor bands.
        belt(mesh,p,13.45,.42,.18,fin,'SpinePodiumCollar')
        belt(mesh,p,22.45,.38,.16,fin,'SpineTowerCollar')
        if detailed():decorative_bands(mesh,p,bronze,3.58,.11,.08)
        belt(mesh,p,hi-.64,.42,.11,bronze)
        ribbed_edges(mesh,p,strip,.58,0,.081,.052,base=hi-4.5,finish=hi-.44)
        if detailed():
            cx=sum(pt[0] for pt in p['outline'])/len(p['outline']);cy=sum(pt[1] for pt in p['outline'])/len(p['outline'])
            tube(mesh,'RoofAntenna',[(cx,cy,hi,.135),(cx,cy,hi+2.32,.067),(cx,cy,hi+3.46,.029)],fin,sides=12)

def ceramic_reveal(mesh,origin,u,n,width,h,fraction,metal,tile):
    outer=[(-width*.5,0.),(width*.5,0.),(width*.5,h),(-width*.5,h)]
    inset=[(-width*.5+.063,.075),(width*.5-.063,.075),(width*.5-.063,h-.075),(-width*.5+.063,h-.075)]
    w=width*fraction
    x0=-width*.5+.113
    rim=[(x0,.13),(x0+w,.13),(x0+w,h-.13),(x0,h-.13)]
    back=[(x0+.041,.20),(x0+w-.02,.20),(x0+w-.02,h-.20),(x0+.041,h-.20)]
    vertices=[origin+u*x+UP*z+n*d for corners,d in ((outer,.455),(inset,.464),(rim,.448),(back,.084)) for x,z in corners]
    faces=[(k+i,k+(i+1)%4,k+(i+1)%4+4,k+i+4) for k in (0,4,8) for i in range(4)]
    mesh.add('GlazedTerracottaReveal',vertices,faces,[metal]*4+[tile]*8)

def frontage_cells(outline,pitch,row):
    """Space cells by length along rounded returns, restarting at true corners."""
    edges=list(wall_edges(outline))
    joint=next((i for i,e in enumerate(edges) if e[1].dot(edges[i-1][1])<.80),0)
    edges=edges[joint:]+edges[:joint]
    chains=[]
    for edge in edges:
        if not chains or edge[1].dot(chains[-1][-1][1])<.80:chains.append([])
        chains[-1].append(edge)
    for chain in chains:
        length=sum(e[3] for e in chain)
        if length<.17:continue
        count=max(1,round(length/pitch));width=length/count
        def sample(distance):
            for a,u,n,L in chain:
                if distance<=L:return a+u*distance
                distance-=L
            return a+u*L
        for j in range(count+row%2):
            start=max(0.,(j-.5*(row%2))*width);end=min(length,(j+1-.5*(row%2))*width)
            if end-start<.18:continue
            a,b=sample(start),sample(end);u=(b-a).normalized()
            yield (a+b)*.5,u,Vector((u.y,-u.x,0)),(b-a).length

def hanglung(mesh,p,s):
    build_hanglung(mesh,p,s)

def kunhe(mesh,p,s):
    rib,glass,dark,cap,skin,mall,shop,lit=part_slots(s,'KunheRibStone KunheTowerGlass KunheDarkSpandrel KunheRoofCap KunheMallSkin KunheMallGlass KunheShopfront KunheCrownGlow')
    id=p['id'];lo,hi=p['z_m']
    if id=='tower_inset_waist_ground_and_shaft':
        def lit_return(pos,n):
            ax,ay=p['_anchor']
            return n.x>.80 and pos.x+ax>-151.0 and pos.y+ay>317.
        solid(mesh,p,glass)
        retail_windows(mesh,p,shop,rib,.20,5.85,4.40)
        # Continuous horizontal transfer beam directly beneath z=12.9/13.0 m vertical stone ribs + grounded column piers to z=0.
        belt(mesh,p,5.85,.36,.32,rib,'TowerRetailCornice')
        belt(mesh,p,12.25,.82,.56,rib,'TowerRibTransferBeam')
        for a,u,n,L in wall_edges(p['outline']):
            if L<3.0:continue
            bays=max(1,round(L/4.40))
            for j in range(bays+1):
                at=a+u*(L*j/bays)+n*.26
                mould(mesh,'TowerGroundPier',at+UP*.02,at+UP*12.35,.60,.54,rib,n,12)
        decorative_bands(mesh,p,dark,7.32 if detailed() else 14.64,.24,.12)
        if detailed():decorative_bands(mesh,p,cap,3.66,.073,.084)
        for a,u,n,L in wall_edges(p['outline']):
            if n.y<-.90 and L>24:
                for z,start,span in ((106.,.45,.34),(90.,.18,.40),(79.,.53,.34),(59.,.31,.57)):
                    slab(mesh,'OccupiedOfficeGroup',a,u,n,L*start,L*(start+span),z,z+1.76,.012,.033,s['KunheOfficeWindowGroup'])
            if not lit_return(a+u*(L*.5),n):continue
            for i in range(3):
                at=a+u*(L*(i+.5)/3)+n*.20
                mould(mesh,'EastReturnRib',at+UP*13.,at+UP*hi,.35,.41,s['KunheCornerRibWash'],n,12)
    elif id.startswith('saddle_roof_bay'):
        solid(mesh,p,glass,cap)
        # Restrict roof fins and crown highlights to the outward east/west sides. The
        # short internal edges are the surveyed saddle bands, not facade breaks.
        for a,u,n,L in wall_edges(p['outline']):
            if abs(n.x)<.61:
                south=id=='saddle_roof_bay_01' and n.y<-.84
                north=id=='saddle_roof_bay_19' and n.y>.84
                if (south or north) and L>4:
                    count=max(1,round(L/2.20))
                    for j in range(count):
                        at=a+u*(L*(j+.5)/count)+n*.20
                        mould(mesh,'StraightEndCrownRib',at+UP*12.9,at+UP*hi,.57,.55,s['KunheSouthRibWash'] if south else rib,n,12)
                    if south and L>24.:
                        for j in range(5):
                            x=L-5.15+.48*j
                            slab(mesh,'BlankSouthIdentityLight',a,u,n,x,x+.26,120.9,121.26,.52,.56,s['KunheSouthNameGlow'])
                continue
            pos=a+u*(L*.5)+n*.20
            if id!='saddle_roof_bay_10':
                east_return=n.x>.80 and pos.x+p['_anchor'][0]>-151. and pos.y+p['_anchor'][1]>317.
                if east_return:
                    mould(mesh,'SaddleCrownRib',pos+UP*109.,pos+UP*hi,.57,.55,s['KunheCornerRibWash'],n,12)
                else:mould(mesh,'SaddleCrownRib',pos+UP*12.9,pos+UP*hi,.57,.55,rib,n,12)
            slab(mesh,'SaddleRim',a,u,n,0,L,hi-.40,hi-.08,-.01,.23,cap)
            if id=='saddle_roof_bay_01' and n.x>.80:
                slab(mesh,'RecessedCornerLamp',a,u,n,.2*L,.8*L,hi-.10,hi-.04,.23,.26,lit)
    elif id in ('C_low_retail_and_east_arm','C_setback_west_volume'):
        solid(mesh,p,mall);ribbed_edges(mesh,p,skin,2.10 if detailed() else 4.20,0,.40,.25,base=max(lo,9.55))
        if lo==0:
            retail_windows(mesh,p,shop,skin,.20,9.10,4.20)
            belt(mesh,p,9.10,.58,.44,skin,'MallTransferBeam')
            for a,u,n,L in wall_edges(p['outline']):
                if L<3.5:continue
                bays=max(1,round(L/4.20))
                for j in range(bays+1):
                    at=a+u*(L*j/bays)+n*.21
                    mould(mesh,'MallGroundPier',at+UP*.02,at+UP*9.20,.36,.42,skin,n,10)
        else:
            belt(mesh,p,lo,.34,.28,skin,'SetbackBaseTrim')
        belt(mesh,p,hi-.32,.27,.20,skin)
    else:
        solid(mesh,p,mall)
        belt(mesh,p,lo,.24,.22,skin,'LinkBottomFascia')
        belt(mesh,p,hi-.24,.24,.22,cap,'LinkTopFascia')
        ribbed_edges(mesh,p,cap,2.6,0,.14,.09,base=lo+.20,finish=hi-.20)

models={'lm_hangzhou_theatre':theatre,'lm_guoda_city_plaza':guoda,'lm_hangzhou_center':build_hangzhou_center,'lm_hangzhou_grand_hotel':hangzhou_hotel,'lm_zhejiang_grand_hotel':build_zhejiang_grand_hotel,'lm_hanglung_north':hanglung,'lm_kunhe_center':kunhe}
