"""The 61.6 m portico, eight free piers, double eaves and two-storey wings."""
import math
from mathutils import Vector
from wulin_mesh import tube,pillar,loft_faces
from wulin_facade import UP,solid,wall_edges,slab,frame,mould,belt,select_front,scale_loop
from wulin_landmark_geometry import ring_shell,phase

def make(mesh,asset):
    params=asset['source']['parameters'];parts={p['id']:p for p in params['parts']}
    slots={s['name']:s['slot'] for s in asset['material_slots']}
    stone,column,glass,tile,green,steps,gold,lit=[slots[k] for k in ('HallStoneWall','HallColumn','HallGlazing','HallRoofTile','HallEaveUnder','HallGraniteStep','HallGoldRoundel','HallTitleGlow')]
    detail=phase()!='massing'
    for id,p in parts.items():
        if id=='flagpole':
            anchor=params['anchor'];coords=[(x-anchor[0],y-anchor[1],z,.093 if i==0 else .046) for i,(x,y,z) in enumerate(p['xyz_m'])]
            tube(mesh,'Flagstaff',coords,gold,sides=18);continue
        if id.startswith('free_pier_'):mat=slots['HallPierWash']
        elif 'end_pier' in id:mat=stone
        elif id=='central_hall_behind_colonnade':mat=glass
        elif id in ('main_overhanging_eave','title_eave') or 'wing_roofline' in id:mat=tile
        elif id=='portico_slab':mat=steps
        else:mat=stone
        solid(mesh,p,mat)
        lo,hi=p['z_m']
        if id.startswith('free_pier_'):
            belt(mesh,p,lo,.40,.11,mat,'PierPlinth')
            belt(mesh,p,hi-.05,.13,.16,mat,'CapitalLip')
            if detail:
                for j in range(1,21):
                    belt(mesh,p,lo+j*(hi-lo)/22,.020,.020,mat,'PolishedCoursing')
        if id=='portico_slab':
            for a,u,n,L in select_front(p,180):
                for j in range(5):
                    slab(mesh,'FrontGraniteSteps',a,u,n,0,L,0,.14*(j+1),(4-j)*.36,(5-j)*.36+.005,steps)
        if id in ('main_overhanging_eave','title_eave') or 'wing_roofline' in id:
            belt(mesh,p,lo,.19,.15,green,'GreenSoffit')
            for a,u,n,L in wall_edges(p['outline']):
                slab(mesh,'SoffitReturn',a,u,n,0,L,lo-.075,lo-.02,-.85,.12,green)
                if detail:
                    front_rim=id in ('main_overhanging_eave','title_eave') and n.y<-.75
                    for j in range(3):
                        rim=slots['HallGoldenEaveRim'] if front_rim and j<2 else tile
                        mould(mesh,'GlazedCeramicFascia',a+n*.07+UP*(hi-.28*j),a+u*L+n*.07+UP*(hi-.28*j),.084,.12,rim,n,12)
                    if front_rim:
                        slab(mesh,'FrontIlluminatedTileFascia',a,u,n,0,L,hi-.40,hi-.055,.012,.041,slots['HallGoldenEaveRim'])
                    if n.y<-.75:
                        # Small rolled tile leading edges, each tile has its own curved nose.
                        num=max(1,round(L/.30))
                        for j in range(num):
                            pos=a+u*((j+.5)*L/num)+UP*(hi+.06)+n*.10
                            tube(mesh,'GlazedTileEnds',[(*(pos-n*.29+UP*.07),.072),(*pos,.078),(*(pos+n*.04-UP*.03),.067)],tile,sides=8)
        if id in ('east_wing','west_wing'):
            for a,u,n,L in wall_edges(p['outline']):
                if L<3:continue
                count=max(1,round(L/5.36))
                # Glass stays behind projecting stone jambs, sills and the lintel.
                for row,(z0,z1) in enumerate([(1.35,7.62),(9.23,14.41)]):
                    for j in range(count):
                        start=j*L/count;end=(j+1)*L/count
                        left=start+.22*(end-start);right=end-.22*(end-start)
                        slab(mesh,'WingGlass',a,u,n,left,right,z0,z1,.020,.051,glass)
                        if detail:
                            frame(mesh,'SteppedStoneReturn',a,u,n,left,right,z0,z1,.10,stone,.105,.19,12)
                            frame(mesh,'WindowGasket',a,u,n,left+.082,right-.082,z0+.087,z1-.087,.087,green,.068,.08,9)
                            for frac in (.32,.68):
                                pos=a+u*(left+(right-left)*frac)+n*.096
                                mould(mesh,'VerticalGlazingBar',pos+UP*(z0+.12),pos+UP*(z1-.12),.052,.073,green,n,8)
                if n.y<-.7 and detail:
                    for j in range(round(L/.94)):
                        pos=a+u*((j+.5)*.94)+n*.095+UP*(hi-.38)
                        tube(mesh,'WingMedallion',[(*pos,.15),(*(pos+n*.041),.153),(*(pos+n*.063),.115)],gold,sides=14)
        if id=='central_hall_behind_colonnade' and detail:
            for a,u,n,L in select_front(p,180):
                for z,height in ((1.10,.18),(7.78,1.20),(14.36,1.05),(17.0,.35)):
                    slab(mesh,'ArchitraveBehindColumns',a,u,n,0,L,z,z+height,.03,.45,column)
                for j in range(1,round(L/2.7)):
                    x=j*2.7;slab(mesh,'LobbyMetalMullions',a,u,n,x-.047,x+.047,.70,18.,.04,.16,green)
        if id=='recessed_title_room':
            for a,u,n,L in select_front(p,180):
                slab(mesh,'TitleRecess',a,u,n,L*.09,L*.91,21.94,hi-.16,.025,.062,glass)
                # Blank unlettered relief in measured title band.
                slab(mesh,'UnletteredNamePanel',a,u,n,L*.29,L*.71,23.03,24.23,.10,.17,lit)
                if detail:
                    for j in range(1,16):
                        x=L*j/16
                        slab(mesh,'TitleBayDividers',a,u,n,x-.11,x+.11,21.64,hi-.07,.12,.25,stone)
        if id in ('west_end_pier','east_end_pier'):
            for a,u,n,L in select_front(p,180):
                for z in (15.10,17.4):
                    slab(mesh,'GreenFrieze',a,u,n,0,L,z,z+.55,.024,.12,green)
                    num=max(3,int(L/.48))
                    for j in range(num):
                        pos=a+u*((j+.5)*L/num)+UP*(z+.28)+n*.131
                        tube(mesh,'GoldRoundels',[(*pos,.102),(*(pos+n*.035),.11),(*(pos+n*.05),.078)],gold,sides=12)
    eave=parts['main_overhanging_eave']
    for a,u,n,L in select_front(eave,180):
        left,right=.15*L,.85*L
        slab(mesh,'PorticoDeepLintel',a,u,n,left,right,16.85,17.50,-1.74,-.65,column)
        slab(mesh,'RecessedGrilleBacking',a,u,n,left,right,17.50,19.24,-1.49,-1.36,glass)
        spacing=.24 if detail else .68
        for j in range(max(1,int((right-left)/spacing))):
            x=left+(j+.5)*spacing
            slab(mesh,'VerticalLouvre',a,u,n,x-.037,x+.037,17.47,19.20,-1.35,-.95,stone)
        for ratio in (.15,.30,.50,.70,.85):
            x=ratio*L;slab(mesh,'PorticoFriezeSupport',a,u,n,x-.23,x+.23,17.43,19.23,-1.80,-.63,column)
