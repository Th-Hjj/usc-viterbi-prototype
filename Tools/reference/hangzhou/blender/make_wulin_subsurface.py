"""Build the visible rim, stairs and retaining walls of measured underground entrances."""
import math
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import Vector,begin,box,finish,loft_faces,rectangular_span,tube


def strip(mesh,points,width,height,slot,thickness):
    for a,b in zip(points,points[1:]):
        rectangular_span(mesh,'Edge',Vector((*a,height)),Vector((*b,height)),width,thickness,slot)


def offset(points,dist):
    pts=[Vector(xy) for xy in points]
    tangents=[(b-a).normalized() for a,b in zip(pts,pts[1:])]
    normals=[Vector((-t.y,t.x)) for t in tangents]
    joins=[normals[0]]+[(a+b)/(1+a.dot(b)) for a,b in zip(normals,normals[1:])]+[normals[-1]]
    return [tuple(p+n*dist) for p,n in zip(pts,joins)]


def low_fence(mesh,points,height,slot):
    for a,b in zip(points,points[1:]):
        a,b=Vector((*a,0)),Vector((*b,0))
        for rh in (height*.57,height):
            up=Vector((0,0,rh))
            tube(mesh,'RimRail',[(*(a+up),.034),(*(b+up),.034)],slot,sides=8)
        num=max(1,math.ceil((b-a).length/1.65))
        for i in range(num):
            pt=a.lerp(b,(i+.18)/num)
            tube(mesh,'RimPost',[(*pt,.045),(*(pt+Vector((0,0,height))),.035)],slot,sides=8)


def garage(mesh,p):
    axis=p['local_line'];w=p['width_m']
    road_z=p.get('road_z',0.)
    visible=axis
    if 'visible_road_m' in p:
        a,b=map(Vector,axis)
        visible=[tuple(a),tuple(a+(b-a).normalized()*p['visible_road_m'])]
    strip(mesh,visible,w,road_z+.035,1,.030)
    for sign in (-1,1):
        line=offset(axis,sign*(w/2+.12))
        strip(mesh,line,.24,.70,0,.70)
        strip(mesh,line,.31,.75,3,.06)
        # The metal coping follows the curve at the two-sided mouth.
        strip(mesh,line,.115,.79,2,.05)
    for s in (0,1,2,3,4):
        start=Vector((*axis[0],0));end=Vector((*axis[1],0))
        t=(end-start).normalized();c=start+t*(.85+s*.57)
        left=Vector((-t.y,t.x,0))
        rectangular_span(mesh,'ThresholdGrate',c-left*(w*.47)+Vector((0,0,road_z+.041)),c+left*(w*.47)+Vector((0,0,road_z+.041)),.065,.031,2)
    if 'approach' in p:
        # Heights are relative to the project road surface (-0.15 m).
        path=p['approach']
        if 'approach_surface' in p:
            stations=p['approach_surface']
            axis=[(x,y) for x,y,z in stations]
            # The eastern public road currently terminates in the flat paved blockout.
            # Draw only the measured exposed approach, conforming to the local support.
            for half,slot,lift in [(w/2,1,.023),(.054,4,.030)]:
                left,right=offset(axis,half),offset(axis,-half)
                pts=[(*q,z+lift) for a,b,(_,_,z) in zip(left,right,stations) for q in (a,b)]
                mesh.add('CurvedApproach' if slot==1 else 'MedianPaint',pts,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(stations)-1)],slot)
            return
        smooth=[path[0]]
        for a,b in zip(path,path[1:]):
            a,b=Vector(a),Vector(b)
            smooth.extend([tuple(a.lerp(b,.25)),tuple(a.lerp(b,.75))])
        strip(mesh,smooth+[path[-1]],.115,-.127,4,.008)
        start=Vector((*path[0],-.115))
        tangent=(Vector((*path[1],-.115))-start).normalized()
        cross=Vector((-tangent.y,tangent.x,0))
        threshold=start+tangent*1.5
        for i in range(14):
            a=threshold+cross*((i-7)*.44)
            rectangular_span(mesh,'SpeedCushion',a,a+cross*.44,.28,.038,4 if i%2 else 1)
        if not p.get('parking_sign'):return
        post=start+tangent*7.3+cross*(w*.55)
        for y in (-.27,.27):
            foot=post+cross*y
            tube(mesh,'ParkingSignLeg',[(*foot,.041),(*(foot+Vector((0,0,2.60))),.041)],2,sides=10)
        rectangular_span(mesh,'BlankParkingBoard',post-cross*.43+Vector((0,0,2.58)),post+cross*.43+Vector((0,0,2.58)),.065,1.20,5)


def shaft(mesh,p):
    # In a shaft with no confirmed descent direction only the observed rim is rendered.
    outline=p['local_polygon'];edge=outline+[outline[0]]
    order=list(range(len(outline)))
    if sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(edge,edge[1:]))<0:order.reverse()
    mesh.add('DarkWell',[(x,y,.036) for x,y in outline],[tuple(order)],1)
    strip(mesh,edge,.31,.31,0,.31)
    strip(mesh,edge,.38,.36,3,.068)
    if p['mode']=='lightwell':
        low_fence(mesh,edge,1.05,2)
        return
    width,length=p['width_m'],p['length_m']
    low_fence(mesh,[outline[0],outline[3],outline[2]],1.04,2)
    low_fence(mesh,[outline[0],outline[1]],1.04,2)
    for i in range(4):
        x=-length*.45+i*.32
        box(mesh,'VisibleStair',(x,0,.31-i*.061),(.33,width*.82,.09),3)
    for sign in (-1,1):
        y=sign*width*.22
        tube(mesh,'EscalatorNosing',[(-length*.42,y,.97,.08),(-length*.33,y,.93,.075),(-length*.23,y,.18,.075)],2,sides=10)


def garden(mesh,p):
    sections=p['survey_sections']
    for ix,(a,b) in enumerate(zip(sections,sections[1:])):
        left,right=[Vector((*pt,0)) for pt in a['xy']]
        ln,rn=[Vector((*pt,0)) for pt in b['xy']]
        # Model the observed plan at true scale. Until the ground cut exists only the upper
        # stair nosings and dark well may project above grade.
        descent=a['z']!=b['z']
        count=5 if descent else 1
        for i in range(count):
            hi=.23-i*.04 if descent else .035
            v=[left.lerp(ln,i/count),right.lerp(rn,i/count),right.lerp(rn,(i+1)/count),left.lerp(ln,(i+1)/count)]
            for pt in v:pt.z=hi
            faces=[(0,1,2,3)] if (v[1]-v[0]).cross(v[2]-v[0]).z>0 else [(3,2,1,0)]
            mesh.add('StairOrLanding',[tuple(pt) for pt in v],faces,3 if descent else 1)
            if descent:
                rectangular_span(mesh,'StepLight',v[2]+Vector((0,0,.005)),v[3]+Vector((0,0,.005)),.039,.027,4)
        for l,r in [(left,ln),(right,rn)]:
            edge=[(l.x,l.y),(r.x,r.y)]
            strip(mesh,edge,.23,.32,0,.32)
        # Planted flanks follow the measured bends without obstructing the stair.
        for a0,a1,ac in [(left,ln,right),(right,rn,left)]:
            outward=(a0-ac).normalized()
            for row in range(2):
                delta=outward*(.48+row*.65)
                rectangular_span(mesh,'PlantBed',a0+delta+Vector((0,0,.23+row*.11)),a1+delta+Vector((0,0,.23+row*.11)),.72,.23,5)
    upper=p['wall_top']
    strip(mesh,upper,.42,.46,0,.46)
    strip(mesh,upper,.47,.49,3,.05)
    low_fence(mesh,upper,1.02,2)
    for pts in p['light_segments']:
        strip(mesh,pts,.38,.42,0,.42)
        strip(mesh,pts,.40,.47,3,.06)
        strip(mesh,pts,.16,.487,4,.020)
        strip(mesh,offset(pts,-.63),.85,.43,5,.33)
    for a,b in zip(upper,upper[1:]):
        a,b=Vector((*a,0)),Vector((*b,0))
        for i in range(math.floor((b-a).length/.38)):
            c=a.lerp(b,(i+.3)*.38/(b-a).length)
            t=(b-a).normalized();n=Vector((-t.y,t.x,0))*.211
            h=.16+.26*abs(math.sin(i*17))
            for off in (n,-n):
                top=c+off+Vector((0,0,.45))
                rectangular_span(mesh,'StoneInlay',top-t*.076,top+t*.076,.024,h,3)


def municipal(mesh,p):
    w,l=p['width_m'],p['length_m']
    box(mesh,'DarkOpening',(-l/2,0,.04),(l,w,.058),1)
    for sign in (-1,1):
        side=[(0,sign*w*.5),(-l,sign*w*.5)]
        strip(mesh,side,.23,.62,0,.62)
        strip(mesh,side,.28,.67,3,.068)
        low_fence(mesh,side,1.03,2)
    strip(mesh,[(-l,-w*.5),(-l,w*.5)],.25,.79,0,.79)
    for i in range(4):
        box(mesh,'StairNosing',(-.25-i*.32,0,.29-.06*i),(.31,w-.3,.075),3)
    tube(mesh,'StairHandrail',[(-.17,0,1.01,.039),(-1.25,0,.72,.039),(-2.6,0,.12,.039)],2,sides=9)
    if p.get('glazed'):
        top=p.get('roof_height_m',3.32)
        if p.get('wheelchair_platform'):
            # The northern half of the C stair carries a fold-down wheelchair platform.
            y=-w*.32
            box(mesh,'LiftPlatform',(-.68,y,.43),(1.14,1.02,.095),6)
            box(mesh,'LiftCarriageBack',(-.90,y-.42,.94),(.79,.115,.92),6)
            tube(mesh,'LiftSafetyBar',[(-1.18,y-.4,1.39,.031),(-1.18,y+.37,1.39,.031),(-.32,y+.37,1.39,.031)],6,sides=10)
            for t in (.20,.47):
                rectangular_span(mesh,'LiftGuide',Vector((-.10,y-.55,1.19+t)),Vector((-2.75,y-.55,.12+t)),.055,.085,6)
        cover=p.get('cover_length_m',l)
        cross_count=p.get('cross_bays',5)
        for side in [-1,1]:
            y=side*w*.51
            for row in range(10):
                x=-cover*row/9
                roof=top-max(0,row/9-.45)*2.85
                box(mesh,'BlackSteelMullion',(x,y,(roof+.5)/2),(.10,.12,roof-.5),2)
                if row==9:continue
                nx=-cover*(row+1)/9
                next_roof=top-max(0,(row+1)/9-.45)*2.85
                pane=[(x,.65),(nx,.65),(nx,next_roof-.10),(x,roof-.10)]
                mesh.add('GlazedSide',[(xx,y+dy,zz) for dy in (-.015,.015) for xx,zz in pane],loft_faces(4,2),4)
                rectangular_span(mesh,'HeadRail',Vector((x,y,roof)),Vector((nx,y,next_roof)),.17,.15,2)
        for row in range(cross_count+1):
            x=-cover*row/cross_count
            roof=top-max(0,row/cross_count-.45)*2.85
            box(mesh,'TransverseBeam',(x,0,roof-.06),(.13,w+.16,.14),2)
            if 'ceiling_light_slot' in p and row%2==1:
                for y in (-w*.29,w*.29):
                    box(mesh,'RecessedDownlight',(x,y,roof-.141),(.12,.19,.023),p['ceiling_light_slot'])
            if row==cross_count:continue
            nx=-cover*(row+1)/cross_count
            nr=top-max(0,(row+1)/cross_count-.45)*2.85
            for side in [-1,1]:
                y=side*w*.25
                rectangular_span(mesh,'GlassRoof',Vector((x-.07,y,roof)),Vector((nx+.07,y,nr)),w*.48,.036,4)
        box(mesh,'SmallEntranceHeader',(.05,0,top-.15),(.12,w*.80,.27),2)
        if p.get('wayfinding_pole',True):
            box(mesh,'WayfindingPole',(.52,w*.62,1.38),(.094,.094,2.76),2)
            box(mesh,'BlueWayfindingPanel',(.55,w*.62,1.94),(.09,.65,.78),5)
        # Paired black top rails and dark balustrades are visible above the descending stairs.
        for y in (-w*.38,.05):
            pts=[(-.12,y,.84),(-.45,y,.94),(-.85,y,.85),(-2.15,y,.16)]
            tube(mesh,'EscalatorGrip',[(*v,.057) for v in pts],2,sides=12)
            for a,b in zip(pts,pts[1:]):
                profile=[a,b,(b[0],y,.073),(a[0],y,.073)]
                mesh.add('EscalatorCheek',[(x,yy+delta,z) for delta in (-.035,.035) for x,yy,z in profile],loft_faces(4,2),2)
        if p.get('side_map'):
            y=-w*.62
            tube(mesh,'MapMast',[(.29,y,0,.04),(.29,y,3.17,.035)],2,sides=12)
            box(mesh,'MapBacking',(.33,y,1.75),(.07,.71,.96),3)
            box(mesh,'BlueMap',(.375,y,1.75),(.025,.64,.86),5)
            for dy,dz,sw,sh in [(-.085,.18,.12,.32),(.05,-.01,.37,.09),(.17,-.19,.11,.35)]:
                box(mesh,'MapDiagram',(.393,y+dy,1.75+dz),(.010,sw,sh),3)


def atrium(mesh,p):
    if p.get('walk_lawns'):
        from wulin_facade import solid
        mesh.uv_faces={}
        for patch in p['walk_lawns']:
            for key,z0,z1,mat in (('turf',.014,.085,5),('edging',.014,.115,3)):
                solid(mesh,{'id':patch['id']+key,'slices':[{'z':[z0,z1],'pieces':[patch[key]]}]},mat)
            for x,y,angle in patch['tufts']:
                for a in (angle,angle+1.9):
                    dx,dy=.022*math.cos(a),.022*math.sin(a)
                    mesh.add('MownGrass',[(x-dx,y-dy,.085),(x+dx,y+dy,.085),(x+dy*.45,y-dx*.45,.119)],[(0,1,2)],5)
    # Local axes match the project. The first and last stations flank the unblocked stair landing.
    rim=p['rim_xy']
    order=list(range(len(rim)))
    if sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(rim,rim[1:]+rim[:1]))<0:order.reverse()
    mesh.add('Opening',[(x,y,.024) for x,y in rim],[tuple(order)],1)
    strip(mesh,rim,.22,.20,0,.20)
    strip(mesh,rim,.25,.235,3,.045)
    for a,b in zip(rim,rim[1:]):
        a,b=Vector((*a,0)),Vector((*b,0))
        for ht in (.77,1.06):
            up=Vector((0,0,ht))
            tube(mesh,'StainlessRail',[(*(a+up),.032),(*(b+up),.032)],2,sides=10)
        length=(b-a).length;count=math.ceil(length/1.55)
        for i in range(count):
            c=a.lerp(b,i/count);e=a.lerp(b,(i+1)/count)
            tube(mesh,'ClampPost',[(*c,.035),(*(c+Vector((0,0,1.06))),.030)],2,sides=8)
            tangent=(e-c).normalized()
            rectangular_span(mesh,'GlassKerb',c+tangent*.035+Vector((0,0,.74)),e-tangent*.035+Vector((0,0,.74)),.022,.47,4)
    for i in range(5):
        box(mesh,'UpperNosing',(0,-.27-i*.31,.29-i*.05),(4.40,.31,.10),3)
    for x in (-2.28,2.28):
        tube(mesh,'StairGrip',[(x,.2,1.03,.034),(x,-.52,1.03,.034),(x,-2.28,.19,.034)],2,sides=10)
    # Break up the light stone along the visible outer rim with its narrow vertical inserts.
    for a,b in zip(rim[8:-1],rim[9:]):
        a,b=Vector((*a,0)),Vector((*b,0));t=(b-a).normalized()
        normal=Vector((-t.y,t.x,0))
        for i in range(int((b-a).length/.46)):
            c=a+t*(i+.45)*.46
            for side in (-1,1):
                top=c+normal*side*.111+Vector((0,0,.195))
                rectangular_span(mesh,'StoneStripe',top-t*.08,top+t*.08,.016,.12+.043*math.sin(i*.75),3)


if __name__=='__main__':
    path,asset,mesh=begin()
    p=asset['source']['parameters']
    {'garage':garage,'shaft':shaft,'lightwell':shaft,'garden':garden,'municipal':municipal,'atrium':atrium}[p['mode']](mesh,p)
    finish(path,asset,mesh,30000)
