"""Build the Five-Petal fountain from survey sections and projected figure landmarks.
Set HZD_LANDMARK_PASS=massing to inspect the occupied envelopes before sculpting.
"""
import json
import math
import random
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import Vector,begin,finish,loft_faces,pillar,tube
from wulin_landmark_geometry import ellipsoid,oval,phase,profile_band,inset_normals,ring_shell,uv_metres

TAU=math.tau
PAINT=4
WATER_Z=1.26

def arc_rim(survey):
    path=[]
    vertices=survey['plan']['source_ring_xy']
    for lobe in survey['plan']['lobes']:
        cx,cy=lobe['center'];i,j=lobe['start_end_vertex_indices']
        a,b=vertices[i],vertices[j]
        start=math.atan2(a[1]-cy,a[0]-cx)
        end=math.atan2(b[1]-cy,b[0]-cx)
        sweep=(end-start)%TAU-TAU
        for k in range(36):
            f=k/36;angle=start+sweep*f
            r=(1-f)*math.dist(a,(cx,cy))+f*math.dist(b,(cx,cy))
            path.append((cx+r*math.cos(angle),cy+r*math.sin(angle)))
    return path

def basin(mesh,survey):
    path=arc_rim(survey)
    normals=inset_normals(path)
    profile_band(mesh,'LowerPavementCoping',path,[(-.08,.015),(-.08,.095),(.28,.095),(.28,.015)],0)
    profile_band(mesh,'SlopedOverflowStone',path,[(2.38,.021),(2.23,.22),(2.10,.48),(2.39,1.21),(2.46,1.294),(2.57,1.261),(2.58,.02)],1)
    profile_band(mesh,'WarmRecessedLip',path,[(2.18,.104),(2.16,.161),(2.11,.152),(2.112,.10)],8)
    # The reference shows staggered course joints on the flared face and a smooth lower belt.
    length=[0.]
    for a,b in zip(path,path[1:]+path[:1]):length.append(length[-1]+math.dist(a,b))
    import bisect
    def position(s,z):
        s%=length[-1];i=bisect.bisect_right(length,s)-1
        p=Vector(path[i]).lerp(Vector(path[(i+1)%len(path)]),(s-length[i])/(length[i+1]-length[i]))
        t=(s-length[i])/(length[i+1]-length[i])
        p+=normals[i].lerp(normals[(i+1)%len(path)],t)*(2.089+.29*(z-.48)/.73)
        return (p.x,p.y,z)
    for j in range(4):
        n=round(length[-1]/.37);span=length[-1]/n
        for i in range(n):
            a=(i+(j%2)*.5)*span+.009;b=a+span-.018;lo=.49+j*.174;hi=lo+.165
            mesh.add('OverflowStoneFacing',[position(a,lo),position(a,hi),position(b,hi),position(b,lo)],[(0,1,2,3)],1)
    # Flat upper water follows the concave petal ring. Add lower catch-water trough inside LowerPavementCoping
    # (thin watertight slab so Nanite sees clean upward faces with zero coplanar back-faces).
    cap=[]
    for (x,y),n in zip(path,normals):
        cap.append((x+n.x*2.54,y+n.y*2.54,WATER_Z))
    mesh.add('UpperWater',[(0,0,WATER_Z),*cap],[(0,1+(i+1)%len(cap),i+1) for i in range(len(cap))],2)
    profile_band(mesh,'LowerCatchWater',path,[(.22,.040),(.22,.055),(2.22,.055),(2.22,.040)],2)
    # Single-sheet open translucent water veil cascading down the flared black stone wall & in front of
    # WarmRecessedLip (inset 2.11) straight into LowerCatchWater (slot 6 FountainJet -> _Glass part).
    veil_prof=[(2.04,.055),(2.06,.48),(2.35,1.21),(2.435,1.296)]
    veil_pts=[]
    for (x,y),n in zip(path,normals):
        for inset,z in veil_prof:
            veil_pts.append((x+n.x*inset,y+n.y*inset,z))
    vn=len(veil_prof);veil_faces=[]
    for i in range(len(path)):
        c=((i+1)%len(path))*vn
        for j in range(vn-1):
            veil_faces.append((i*vn+j,i*vn+j+1,c+j+1,c+j))
    mesh.add('OverflowWaterVeil',veil_pts,veil_faces,6,True)
    # Replace the detached south ski-ramp (which overlapped OSM plaza footway-025/028/030 by 84.56 m²)
    # with a ground-hugging 1.65 m five-petal granite plinth apron around LowerPavementCoping (+2.7 m clear of footways).
    profile_band(mesh,'FountainGraniteApron',path,[(-1.65,.000),(-1.55,.022),(-.06,.022),(-.06,.000)],7)

def jets(mesh,survey):
    detailed=phase()!='massing'
    rng=random.Random(91)
    for i,(cx,cy) in enumerate([(0,0)]+[m['anchor_xy'] for m in survey['musicians']]):
        num=(38 if i==0 else 24) if detailed else 9
        radius=3.65 if i==0 else 2.04
        for j in range(num):
            a=TAU*j/num
            c,s=math.cos(a),math.sin(a)
            x=cx+c*radius;y=cy+s*radius
            pillar(mesh,'BronzeJetHeads',[(WATER_Z,.073),(WATER_Z+.055,.079),(WATER_Z+.10,.043)],5,x,y,10)
            h=(10.50+1.88*math.sin(3*a+.3)) if i==0 else (.91+.31*math.cos(2*a))
            if i==0:
                stations=[(x,y,WATER_Z+.092,.057),(x+c*.12,y+s*.12,WATER_Z+h*.53,.043),(x+c*.31,y+s*.31,WATER_Z+h*.89,.027),(x+c*.38,y+s*.38,WATER_Z+h,.011)]
            else:
                stations=[(x+c*t*1.65,y+s*t*1.65,WATER_Z+.1+4*h*t*(1-t),.045*(1-.47*t)) for t in [0,.16,.34,.50,.67,.85,1.]]
            tube(mesh,'GroupedWaterJets',stations,6,sides=7)
            if j%4==0:
                # Shallow, upward-facing lenses on the wet ring around each figure.
                ux=cx+c*(radius*.78);uy=cy+s*(radius*.78)
                pillar(mesh,'SubmergedProjectorLens',[(WATER_Z+.004,.114),(WATER_Z+.021,.137),(WATER_Z+.033,.115)],9,ux,uy,14)
            if detailed:
                # Unequal parallel streams and separated froth give the captured show a broken edge.
                for strand in range(3 if i==0 else 1):
                    dx=rng.uniform(-.16,.16);dy=rng.uniform(-.16,.16);hs=rng.uniform(.73,1.20)
                    cloud=[(px+dx+math.sin(jj*2+strand)*.028,py+dy+.035*math.cos(jj+strand),WATER_Z+(pz-WATER_Z)*hs,rad*rng.uniform(.50,1.1)) for jj,(px,py,pz,rad) in enumerate(stations)]
                    tube(mesh,'FineSpray',cloud,6,sides=5)
                for j2 in range(9 if i==0 else 3):
                    t=rng.uniform(.52,1.);spread=.055+t*.12
                    px=x+c*.40*t+rng.uniform(-spread,spread);py=y+s*.40*t+rng.uniform(-spread,spread)
                    pz=WATER_Z+h*t+rng.uniform(-.08,.17)
                    ellipsoid(mesh,'AeratedDroplets',(px,py,pz),(.032,.033,rng.uniform(.045,.109)),6,5,3)
    if detailed:
        for lobe in survey['plan']['lobes']:
            cx,cy=lobe['center']
            for j in range(42):
                a=TAU*j/42;dist=lobe['radius']*.48
                x=cx+dist*math.cos(a);y=cy+dist*math.sin(a)
                pillar(mesh,'SubmergedJetRings',[(WATER_Z-.012,.054),(WATER_Z+.021,.052),(WATER_Z+.040,.032)],5,x,y,8)

def stroke(mesh,name,points,mat=PAINT,sides=12):
    tube(mesh,name,points,mat,sides=sides)

def fabric(mesh,name,points,widths,slot,side=None):
    """A thick flared silk strip. The two visible rims follow the measured centres."""
    verts=[]
    for i,p in enumerate(points):
        p=Vector(p);t=(Vector(points[min(i+1,len(points)-1)])-Vector(points[max(0,i-1)])).normalized()
        lat=Vector(side) if side else Vector((0,0,1))-t*t.z
        lat-=t*t.dot(lat)
        if lat.length<.04:lat=t.orthogonal()
        lat.normalize()
        norm=t.cross(lat).normalized()
        w=widths[i]
        verts.extend([tuple(p+lat*(w*math.cos(k*TAU/8))+norm*(w*.27*math.sin(k*TAU/8))) for k in range(8)])
    faces=loft_faces(8,len(points));mesh.add(name,verts,faces,slot,True)

def sculptures(mesh,survey,study):
    from wulin_measured_figures import bezier_rows,figure
    bz=WATER_Z+.008
    pillar(mesh,'CentralChamferedDrum',[(bz+.01,1.42),(bz+.12,1.51),(bz+.24,1.46),(bz+.74,1.37),(bz+.84,1.56),(bz+1.,1.58),(bz+1.05,1.46)],3,sides=72)
    for p in survey['musicians']:
        x,y=p['anchor_xy']
        w=sum(p['base_breadth_m'])/2
        pillar(mesh,p['place']+'WhiteSeat',[(bz+.01,w*.46),(bz+.067,w*.49),(bz+.25,w*.475),(bz+.31,w*.51),(bz+.36,w*.50)],3,x,y,48)
    counts={}
    for ident,r in study['figures'].items():
        if phase()=='massing':
            ox,oy=r['map_anchor_xy'];dancer=ident in ('S','W','E')
            fx,fy,fz=r['skeleton_local_m']['face_centre']
            # Simpler seated and standing envelopes expose scale before individual poses are made.
            if dancer:
                radius=math.hypot(fx,fy);x,y=fx/radius,fy/radius
                stations=[(.85*x,.85*y,bz+1.02,.47,.48),(.60*x,.60*y,bz+1.94,.47,.46),(.90*x,.90*y,bz+3.02,.31,.32),(fx,fy,bz+3.74,.36,.25)]
            else:
                stations=[(ox,oy,bz+.34,.54,.55),(ox,oy,bz+.90,.60,.49),(ox,oy,bz+1.70,.39,.31),(ox,oy,bz+2.30,.33,.24)]
                fx,fy,fz=ox,oy,2.68
            oval(mesh,ident+'Envelope',stations,PAINT,12)
            ellipsoid(mesh,ident+'Head',(fx,fy,bz+fz),(.21,.22,.28),PAINT,12,4)
        else:
            counts[ident]=figure(mesh,ident,r,bz,ident not in ('S','W','E'))
    for name,coords in study['central_ribbon']['arc_guides_local_m'].items():
        anchors=[Vector((x,y,z+bz)) for x,y,z in coords]
        curve=bezier_rows(anchors,5)
        widths=[.12+.064*math.sin(math.pi*i/(len(curve)-1))+.017*math.sin(i*.34) for i in range(len(curve))]
        fabric(mesh,'Silk'+name,curve,widths,PAINT)
        p=anchors[0];rad=Vector((p.x,p.y,0)).normalized()
        fabric(mesh,'LooseFold',[p,p+rad*.13+Vector((0,0,.29)),p+rad*.26+Vector((0,0,.38)),p+rad*.34+Vector((0,0,.16)),p+rad*.23+Vector((0,0,-.04))],[.105,.145,.16,.124,.036],PAINT)
    print('Individual sculpture triangles:',counts)

def main():
    path,asset,mesh=begin()
    data=json.loads((Path(__file__).resolve().parents[2]/asset['source']['parameters']['survey']).read_text(encoding='utf-8'))
    basin(mesh,data);jets(mesh,data)
    study=json.loads((Path(__file__).resolve().parents[2]/'Data/City/raw/research/wulin_landmark_models/figure_study.json').read_text(encoding='utf8'))
    guides=Path(__file__).resolve().parents[2]/'Data/City/raw/research/wulin_landmark_models/fountain_ribbon_refit.json'
    study['central_ribbon']['arc_guides_local_m']=json.loads(guides.read_text(encoding='utf8'))['arc_guides_local_m']
    sculptures(mesh,data,study)
    finish(path,asset,mesh,150000,lambda obj:uv_metres(mesh,obj))
if __name__=='__main__':main()
