"""Six-view triangulated poses. All figure coordinates are metres above a white plinth."""
import math
from mathutils import Vector
from wulin_mesh import loft_faces,tube,pillar
from wulin_landmark_geometry import ellipsoid

PAINT=4
Z=Vector((0,0,1))

def bezier_rows(points,resolution=4):
    out=[]
    for i in range(len(points)-1):
        a,b=points[i:i+2]
        v=(points[min(i+1,len(points)-1)]-points[max(0,i-1)])*(.5 if i else 1)
        w=(points[min(i+2,len(points)-1)]-points[i])*(.5 if i+2<len(points) else 1)
        for j in range(resolution):
            t=j/resolution
            out.append(a*(2*t**3-3*t*t+1)+v*(t**3-2*t*t+t)+b*(-2*t**3+3*t*t)+w*(t**3-t*t))
    return out+[points[-1]]

def oval_shell(m,name,sections,u,v,n=18,fluting=.0):
    verts=[]
    for row,(c,w,d) in enumerate(sections):
        for j in range(n):
            a=math.tau*j/n
            wave=1+fluting*(math.cos(5*a+.2*row)+.43*math.cos(3*a-.4*row))
            verts.append(c+u*(math.cos(a)*w*wave)+v*(math.sin(a)*d*wave))
    f=loft_faces(n,len(sections))
    m.add(name,verts,f,PAINT,[False]+[True]*(len(f)-2)+[False])

def tube_line(m,name,pts,radii,sides=12):
    tube(m,name,[(*pt,r) for pt,r in zip(pts,radii)],PAINT,sides=sides)

def music_object(m,id,p,forward,right):
    label=id+'Instrument'
    if id=='SW':
        a,b=p['flute_tail'],p['flute_tip']
        tube_line(m,label,[a,b],[.031,.030],12)
        for t in (.08,.93):
            tube_line(m,label,[a.lerp(b,t),a.lerp(b,t+.022)],[.037,.037],12)
    elif id=='SE':
        a,b=p['chamber_bottom'],p['neck_tip'];axis=(b-a).normalized()
        u=axis.cross(forward).normalized();v=axis.cross(u).normalized()
        oval_shell(m,label,[(a.lerp(b,t),w,d) for t,w,d in [(0,.08,.055),(.06,.23,.082),(.17,.31,.106),(.25,.30,.11),(.34,.23,.098),(.43,.11,.069),(.50,.067,.048),(.91,.054,.041),(.97,.092,.052),(1,.047,.032)]],u,v,18)
        for t in (.79,.83,.87,.91):
            pt=a.lerp(b,t);sgn=1 if t in (.79,.87) else -1
            tube_line(m,label,[pt,pt+u*sgn*.135],[.025,.035],7)
        for i in range(4):
            off=u*(i-1.5)*.017+v*.104
            tube_line(m,label,[a.lerp(b,.10)+off,a.lerp(b,.37)+off,a.lerp(b,.90)+off*.48],[.009,.009,.008],6)
    elif id=='WZ':
        a,b=p['south_end'],p['north_end'];axis=(b-a).normalized();u=axis.cross(Z).normalized();v=axis.cross(u).normalized()
        pts=[(a.lerp(b,t)+Z*(.07*math.sin(math.pi*t)),w,h) for t,w,h in [(0,.13,.052),(.10,.18,.082),(.45,.205,.092),(.84,.18,.082),(1,.15,.052)]]
        oval_shell(m,label,pts,u,v,14)
        for t in (.14,.88):
            pt=a.lerp(b,t);bottom=Vector((pt.x,pt.y,min(a.z,b.z)-.28))
            tube_line(m,label,[bottom,pt],[.065,.057],9)
        for i in range(7):
            off=u*(i-3)*.033
            tube_line(m,label,[a+off+Z*.063,a.lerp(b,.5)+off+Z*.15,b+off+Z*.063],[.008]*3,5)
    elif id=='EJ':
        low=p['chamber'];hi=p['upper_pipes'];ellipsoid(m,label,low,(.12,.112,.091),PAINT,14,6)
        tube_line(m,label,[p['mouth'],p['mouth'].lerp(low,.47)+right*.037,low],[.029,.039,.047],9)
        for i,f in enumerate([1.,.9,.77,.64,.72,.53,.4,.61,.66]):
            off=right*((i%5)-2)*.039+forward*((i//5)-.5)*.035
            tube_line(m,label,[low+off,low.lerp(hi,f)+off*1.40],[.029,.023],8)
    elif id=='NH':
        a=p['soundbox'];b=p['bird'];width=(b-a);width.z=0;width.normalize()
        base=a-width*.50
        outer=[base,a+width*.17,a+width*.53+Z*.22,b+width*.16-Z*.38,b+width*.13-Z*.11,b,b-width*.14+Z*.065,b-width*.23+Z*.014]
        curve=bezier_rows(outer,4)
        tube_line(m,label,curve,[.138-.098*i/(len(curve)-1) for i in range(len(curve))],12)
        neck=[b-width*.09,b-width*.26+Z*.07,b-width*.52+Z*.04,b-width*.85-Z*.14,b-width*1.00-Z*.29]
        tube_line(m,label,bezier_rows(neck,4),[.050]*(4*(len(neck)-1)+1),10)
        for j in range(9):
            t=j/9;top=b-width*(.14+.82*t)+Z*(.06-.33*t*t)
            bottom=base+width*(.93-.78*t)+Z*(.05+.105*(1-t))
            tube_line(m,label,[bottom,top],[.010,.011],6)

def figure(mesh,id,r,base_z,outer):
    anchor=Vector((*r['map_anchor_xy'],base_z))
    k={n:anchor+Vector(v) for n,v in r['skeleton_local_m'].items()}
    points={n:anchor+Vector(v['xyz']) for n,v in r['photo_points'].items()}
    rad=math.radians(r['approximate_face_heading_deg']);fwd=Vector((math.sin(rad),math.cos(rad),0));right=Vector((math.cos(rad),-math.sin(rad),0))
    start=len(mesh.faces)
    def shell(group,sections,n=18,fluting=0):
        oval_shell(mesh,id+group,sections,right,fwd,n,fluting)
    def ball(group,pt,rs,n=13,levels=6):
        ellipsoid(mesh,id+group,pt,rs,PAINT,n,levels)
    hip=k['pelvis'];waist=k['waist'];chest=k['sternum'];neck=k['neck'];face=k['face_centre']
    if outer:
        heel=(k['foot_R']+k['foot_L'])*.5;knee=(k['knee_L']+k['knee_R'])*.5
        bottom=heel.lerp(knee,.55);bottom.z=base_z+.315
        shell('GatheredSkirt',[(bottom,.49,.46),(bottom+Z*.085,.56,.53),(knee.lerp(hip,.2),.50,.48),(hip,.37,.34),(waist,.235,.19)],20,.042)
        for hand in ('L','R'):
            p=k['knee_'+hand];ankle=k['ankle_'+hand];foot=k['foot_'+hand]
            tube_line(mesh,id+'FoldedRobe',[hip,p.lerp(hip,.40),p,p.lerp(ankle,.54),ankle,foot],[.22,.205,.19,.15,.097,.055],13)
    else:
        feet=(k['foot_L']+k['foot_R'])*.5
        bottom=feet.copy();bottom.z=base_z+1.025
        knee=(k['knee_L']+k['knee_R'])*.5
        shell('FlaredGown',[(bottom,.49,.53),(bottom.lerp(knee,.27),.48,.52),(knee,.43,.45),(knee.lerp(hip,.67),.41,.425),(hip,.375,.36),(waist,.255,.23)],22,.046)
    scale=1. if outer else 1.33
    shoulder=(k['shoulder_R']+k['shoulder_L'])*.5
    shell('Bodice',[(hip,.29*scale,.22*scale),(hip.lerp(waist,.56),.24*scale,.20*scale),(waist,.208*scale,.155*scale),(waist.lerp(chest,.54),.24*scale,.185*scale),(chest,.26*scale,.20*scale),(shoulder,.26*scale,.176*scale),(neck-Z*.062,.092*scale,.095*scale)],18,.018)
    ball('Neck',neck,(.089*scale,.09*scale,.13*scale),12,5)
    ball('Face',face,(.153*scale,.148*scale,.194*scale),16,8)
    ball('HairCap',face-fwd*.042*scale+Z*.076*scale,(.153*scale,.149*scale,.15*scale),15,6)
    nose=face+fwd*.131*scale-Z*.024*scale
    ball('Nose',nose,(.052*scale,.057*scale,.067*scale),9,4)
    hair=k['hair_swept_tip']
    crown=k['crown']-Z*.02
    coiffure=[crown,crown-fwd*.13*scale,crown.lerp(hair,.6)-fwd*.07,hair]
    tube_line(mesh,id+'Hair',bezier_rows(coiffure,3),[.110*scale*(1-i/11) for i in range(10)],11)
    for h in ('R','L'):
        sh=k['shoulder_'+h];el=k['elbow_'+h];wr=k['wrist_'+h];hand=k['hand_'+h]
        tube_line(mesh,id+'Sleeve',[sh,sh.lerp(el,.30),el,el.lerp(wr,.25),el.lerp(wr,.62),wr,hand],[.12*scale,.132*scale,.112*scale,.127*scale,.079*scale,.048*scale,.048*scale],13)
        ball('Hand',hand,(.060*scale,.060*scale,.072*scale),11,5)
    if outer:music_object(mesh,id,points,fwd,right)
    count=sum(len(f)-2 for f in mesh.faces[start:])
    if not 1500<=count<=4000:raise ValueError((id,count,'per-sculpture budget'))
    return count
