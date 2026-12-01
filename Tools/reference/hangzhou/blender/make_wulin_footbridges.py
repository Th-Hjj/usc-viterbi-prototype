"""Build a landmark pedestrian bridge using measured street alignments (metres)."""
import math
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import (ROOT,Vector,begin,finish,json,loft_faces,pillar,rails,rectangular_span,ribbon,stairs,tube)


def deck_edge(centre,toward,deck_normals,half_width):
    """Where a flight leaving the walkway centreline towards 	oward crosses the edge of the deck.

    The surveyed stair lines start on the centreline. A flight built from there steps down inside the deck
    and comes out of its side well below the walking surface, so the flight starts at the deck's edge.
    """
    run=Vector((toward.x-centre.x,toward.y-centre.y,0)).normalized()
    reach=max(half_width/abs(run.dot(n)) for n in deck_normals if abs(run.dot(n))>.2)
    return centre+run*reach


def flight(mesh,centre,bottom,deck_normals,half_width,width,tread_slot,fascia_slot,rail_slot):
    """A flight from the deck's edge down to ottom, joined to the deck by a landing.

    A flight rarely leaves square to the deck, so one corner of its top step would start inside the deck
    and the other short of it. The flight starts where its whole top edge is clear of the deck, and a
    landing slab, a few millimetres proud so the two surfaces do not flicker, runs from there back over
    the deck's rounded edge onto its flat top.
    """
    run=Vector((bottom.x-centre.x,bottom.y-centre.y,0)).normalized()
    skew=max(abs(run.cross(n).z)/abs(run.dot(n)) for n in deck_normals if abs(run.dot(n))>.2)
    top=deck_edge(centre,bottom,deck_normals,half_width)+run*(width/2*skew)
    stairs(mesh,top,bottom,width,tread_slot,fascia_slot,rail_slot)
    lift=Vector((0,0,.003))
    rectangular_span(mesh,'StairLanding',top-run*(width*skew+.45)+lift,top+run*.02+lift,width,.30,tread_slot)


def baida(mesh,s,p,point):
    deck=p["deck_m"]
    line=[point(xy,deck) for xy in s['walk_line_xy']]
    w=p["width_m"]
    profile=[(-w/2+.43,-.99),(w/2-.43,-.99),(w/2-.13,-.83),
             (w/2,-.48),(w/2,-.09),(w/2-.065,0),(-w/2+.065,0),
             (-w/2,-.09),(-w/2,-.48),(-w/2+.13,-.83)]
    vectors=[(b-a).normalized() for a,b in zip(line,line[1:])]
    normals=[Vector((-v.y,v.x,0)) for v in vectors]
    offsets=[normals[0]]+[(a+b)/(1+a.dot(b)) for a,b in zip(normals,normals[1:])]+[normals[-1]]
    deck_points=[tuple(c+n*y+Vector((0,0,z))) for c,n in zip(line,offsets) for y,z in profile]
    mesh.add('ContinuousFoldedDeck',deck_points,loft_faces(len(profile),len(line)),
             [1]+[1,1,1,1,1,0,1,1,1,1]*(len(line)-1)+[1])
    landings=[point(s[key][0],deck) for key in ('stairs_way_336677792_xy','stairs_way_336677793_xy')]
    for j,(a,b) in enumerate(zip(line,line[1:])):
        along=b-a
        left=Vector((-along.y,along.x,0)).normalized()
        for sign in (-1,1):
            start=a+offsets[j]*(sign*(w/2-.075))
            end=b+offsets[j+1]*(sign*(w/2-.075))
            steps=max(1,math.ceil((end-start).length/.28))
            for i in range(steps):
                v0,v1=start.lerp(end,i/steps),start.lerp(end,(i+1)/steps)
                foot=(v0+v1)*.5
                if any(abs(foot.x-at.x)<1.50 and .05<foot.y-at.y<3.7 for at in landings):
                    continue
                for height in (.72,1.14):
                    rise=Vector((0,0,height))
                    tube(mesh,'ContinuousRail',[(*(v0+rise),.032),(*(v1+rise),.032)],2,sides=4)
                radius=.035 if i%6==0 else .014
                tube(mesh,'FineInfill',[(*foot,radius),(*(foot+Vector((0,0,1.14))),radius)],2,sides=4)
        # Narrow panel joints follow the rolled fascia, leaving the walking surface uninterrupted.
        length=(b-a).length
        for i in range(1,math.ceil(length/2.2)):
            pos=a.lerp(b,i/math.ceil(length/2.2))
            for side in (-1,1):
                left=Vector((-(b-a).y,(b-a).x,0)).normalized()*side
                tube(mesh,'PanelJoints',[
                    (*(pos+left*(w/2-.43)+Vector((0,0,-.99))),.012),
                    (*(pos+left*(w/2-.13)+Vector((0,0,-.83))),.012),
                    (*(pos+left*(w/2)+Vector((0,0,-.48))),.012),
                    (*(pos+left*(w/2)+Vector((0,0,-.09))),.012)],3,sides=4)
    for key in ('stairs_way_336677792_xy','stairs_way_336677793_xy'):
        a,b=s[key]
        at=s['walk_line_xy'].index(a)
        flight(mesh,point(a,deck),point(b,0),normals[max(0,at-1):at+1],w/2,2.8,0,1,2)
    # Visible ground supports are at the side landings, outside the centre carriageway.
    for xy in [s['walk_line_xy'][0],s['walk_line_xy'][1],s['walk_line_xy'][3]]:
        at=point(xy,0)
        pillar(mesh,'SideSupport',[(0,.43),(.12,.43),(.20,.37),(deck-.91,.37)],1,at.x,at.y,24)


def gallery(mesh,s,p,point):
    track=s['walk_way_338147199_xy']
    h=p['deck_m']
    # Continuous ellipse. Glass stops against the roof and the deep metal belly.
    start,end=point(track[0],h),point(track[-1],h)
    width,height=p['width_m'],p['envelope_height_m']
    center=height/2-1.17
    n=48
    section=[(width/2*math.cos(math.tau*i/n),center+height/2*math.sin(math.tau*i/n)) for i in range(n)]
    slots=[]
    for i in range(n):
        f=math.sin(math.tau*(i+.5)/n)
        slots.append(2 if -.46<f<.73 else (1 if f>=.73 else 0))
    unit=(end-start).normalized()
    side=Vector((-unit.y,unit.x,0))
    def section_points(c,profile):
        return [tuple(c+side*y+Vector((0,0,z))) for y,z in profile]
    shell=section_points(start,section)+section_points(end,section)
    mesh.add('GallerySkin',shell,loft_faces(n,2)[1:-1],slots)
    bays=27
    # Reflections of the interior ceiling run along each pane, interrupted at the dark ribs.
    # The glass remains opaque. Offset 12 mm outward, inside the mullion depth.
    for bay in range(bays):
        a=start.lerp(end,(bay+.065)/bays)
        b=start.lerp(end,(bay+.935)/bays)
        for sign in (-1,1):
            for lo,hi in [(-.17,-.106),(.20,.49)]:
                stripe=[(sign*(width/2+.012)*math.sqrt(1-f*f),center+(height/2+.012)*f) for f in (lo,hi)]
                face=section_points(a,stripe)+section_points(b,stripe)
                mesh.add('ReflectedCeiling',face,[(0,1,3,2) if sign>0 else (2,3,1,0)],5)
    for i in range(bays+1):
        c=start.lerp(end,i/bays)
        rib=[(y*1.013,center+(z-center)*1.014) for y,z in section]
        rings=[]
        for along,outline in [(-.085,section),(-.085,rib),(.085,rib),(.085,section)]:
            rings+=section_points(c+unit*along,outline)
        mesh.add('ExternalRibs',rings,loft_faces(n,4)[1:-1],0)
    # Louvres and the thin continuous sill are visible across the curved glass.
    rectangular_span(mesh,'PassengerDeck',start,end,width*.78,.19,3)
    for sign in (-1,1):
        warm=side*sign*width*.30+Vector((0,0,center+height*.32))
        rectangular_span(mesh,'InteriorRibbonLight',start+warm,end+warm,.23,.09,5)
        offset=side*sign*width*.15
        rectangular_span(mesh,'MovingWalkway',start.lerp(end,.22)+offset,end.lerp(start,.22)+offset,1.48,.13,0)
        for margin in (-.78,.78):
            rail=offset+side*margin+Vector((0,0,.94))
            rectangular_span(mesh,'TravelatorHandrail',start.lerp(end,.22)+rail,end.lerp(start,.22)+rail,.095,.10,0)
    for sign in (-1,1):
        for z in (center-.56,center+.13,center+.83):
            y=width/2*math.sqrt(1-((z-center)/(height/2))**2)
            off=side*(sign*y*1.005)+Vector((0,0,z))
            rectangular_span(mesh,'WindowTransom',start+off,end+off,.065,.071,0)
    down=lambda top,to,z,wide:flight(mesh,point(top,h),point(to,z),[side],width*.78/2,wide,3,0,4)
    a,b,c=s['south_stairs_way_338147201_xy']
    down(b,a,0,3.65)
    down(b,c,0,3.65)
    a,b=s['north_west_stairs_way_338147202_xy']
    down(a,b,0,3.35)
    a,b=s['north_east_stairs_way_709819305_xy']
    down(a,b,h*.55,3.15)
    turn=s['north_east_return_way_338147200_xy']
    # Rounded mid-landing and the lower, returning flight share an edge.
    c=point(b,h*.55)
    pillar(mesh,'RoundTurnLanding',[(c.z-.34,2.45),(c.z,2.45)],0,c.x,c.y,36)
    arc=[c+Vector((2.37*math.cos(math.pi*(i/32-.5)),2.37*math.sin(math.pi*(i/32-.5)),0)) for i in range(33)]
    tube(mesh,'TurnLandingRail',[(*(v+Vector((0,0,1.12))),.048) for v in arc],4,sides=9)
    for i,(v0,v1) in enumerate(zip(arc,arc[1:])):
        off=Vector((0,0,1.04))
        mesh.add('CurvedLandingGuard',[tuple(v0),tuple(v1),tuple(v1+off),tuple(v0+off)],[(0,1,2,3)],2)
        if i%4==0: tube(mesh,'LandingBaluster',[(*v0,.048),(*(v0+off),.042)],4,sides=8)
    ts=[point(turn[1],h*.55),point(turn[2],0)]
    stairs(mesh,*ts,3.0,3,0,4)
    for xy in [track[1],track[-2]]:
        at=point(xy,0)
        pillar(mesh,'EndPiers',[(0,.54),(.16,.54),(h-1.15,.48)],0,at.x,at.y,24)
    # Tread ends and the commercial interior frame are separate from the street-facing shell.
    for coord in (track[0],track[-1]):
        c=point(coord,h)
        rectangular_span(mesh,'Threshold',c-unit*.55,c+unit*.55,width*.74,.17,3)


if __name__=='__main__':
    path,asset,mesh=begin()
    p=asset['source']['parameters']
    measure=json.loads((ROOT/p['measurements']).read_text(encoding='utf-8'))['footbridges'][p['bridge']]
    ox,oy=p['anchor_xy']
    point=lambda xy,z:Vector((xy[0]-ox,xy[1]-oy,z))
    (baida if p['bridge']=='baida' else gallery)(mesh,measure,p,point)
    finish(path,asset,mesh,30000)
