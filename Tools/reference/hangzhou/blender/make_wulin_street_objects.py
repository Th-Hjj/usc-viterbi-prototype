"""Make the street objects directly identified in Wulin Square photographs."""
import math
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import begin,block,box,finish,pillar,tube


def directories(m,p):
    for i,(y,w) in enumerate([(-.59,.44),(-.015,.56),(.615,.58)]):
        h=1.95+i*.018
        block(m,'Heel',(0,y,.04),(.235,w+.065,.08),1)
        block(m,'DarkHousing',(0,y,h/2+.055),(.155,w,h-.10),0)
        for side in (-1,1):
            block(m,'InsetMapField',(side*.082,y,1.18),(.012,w-.082,.95),2 if i==1 else 3)
            box(m,'InsetContent',(side*.090,y-.018,1.37),(.009,w*.59,.21),3 if i==1 else 2)
            box(m,'HeaderBand',(side*.090,y+.01,1.78),(.009,w-.12,.043),3)


def road_name(m,p):
    w,h,z=p['width_m'],p['plate_height_m'],p['center_height_m']
    y=0.
    mid=p.get('cantilever_reach_m',w*.67)
    top=z+h/2+.28
    pillar(m,'Base',[(0,.125),(.08,.125),(.15,.100),(.48,.076)],0,0,y,sides=20)
    pillar(m,'Mast',[(.08,.075),(top+.05,.055)],0,0,y,sides=20)
    tube(m,'BentArm',[(0,y,top-.11,.054),(0,y+.18,top,.054),(0,mid+w*.4,top,.038)],0,sides=12)
    for v in (-w*.32,w*.28):
        tube(m,'DropHanger',[(0,mid+v,z+h/2,.019),(0,mid+v,top,.019)],0,sides=8)
    block(m,'RoadPlate',(0,mid,z),(.07,w,h),1,edge=.009,corner=.028)
    for sign in (-1,1):
        box(m,'NarrowDirectionBand',(sign*.036,mid,z-h*.37),(.009,w-.036,.043),2)


def light(m,p):
    pillar(m,'LampBody',[(0,.100),(.048,.106),(.054,.117),(.063,.117)],0,sides=42)
    pillar(m,'GlassLens',[(.059,.096),(.066,.093),(.070,.072)],1,sides=48)
    for j in range(4):
        t=j*math.pi/2+.15
        pillar(m,'MountingPin',[(.063,.007),(.067,.006)],2,.104*math.cos(t),.104*math.sin(t),8)


def bench(m,p):
    for i in range(5):
        block(m,'TimberSlat',(-.208+.104*i,0,.417),(.093,1.68,.053),0,edge=.010,corner=.012)
    for y in (-.57,.57):
        block(m,'UnderSeatBearer',(0,y,.365),(.43,.061,.05),1)
        for side in (-1,1):
            tube(m,'SplayedCastLeg',[(side*.16,y,.36,.031),(side*.071,y,.11,.030),(side*.13,y,.031,.036)],1,sides=10)
            block(m,'Shoe',(side*.13,y,.019),(.115,.115,.038),1,edge=.008)


def bollard(m,p):
    pillar(m,'SteelShell',[(.0,.125),(.025,.125),(.04,.111),(.18,.10),(.68,.10),(.725,.097),(.744,.079),(.749,.026)],0,sides=32)
    pillar(m,'ReflectiveRing',[(.58,.101),(.676,.101)],1,sides=32)
    pillar(m,'CapSeam',[(.709,.0985),(.719,.0985)],2,sides=32)


def road_rail(m,p):
    h=p['height_m']
    for y in (-.96,.96):
        block(m,'WeightedFoot',(0,y,.045),(.25,.18,.09),1,edge=.013,corner=.025)
        block(m,'SteelPost',(0,y,h/2),(.067,.076,h),0)
    for z in (.14,h-.052 if p['mode']=='median-rail' else h*.57):
        block(m,'Rail',(0,0,z),(.055,1.95,.055),0,edge=.012)
    if p['mode']=='median-rail':
        for y in (-.77,-.47,-.22,.22,.47,.77):
            box(m,'RectangularMotif',(0,y,h*.53),(.043,.033,h-.25),0)
        for side in (-1,1):
            tube(m,'TurnedCorner',[(0,side*.45,h-.12,.019),(0,side*.45,h*.55,.019),(0,side*.74,h*.55,.019),(0,side*.74,.21,.019)],0,sides=6)
        rad=.225
        pts=[(.0,math.cos(math.tau*i/32)*rad,h*.54+math.sin(math.tau*i/32)*rad,.019) for i in range(33)]
        tube(m,'RingBorder',pts,0,sides=7)
        for x in (-.016,.016):
            disc=[(x,math.cos(math.tau*i/32)*rad*.86,h*.54+math.sin(math.tau*i/32)*rad*.86) for i in range(32)]
            m.add('CentreMedallion',disc,[tuple(range(32)) if x>0 else tuple(reversed(range(32)))],0)
    else:
        for i in range(10):
            y=-.85+.187*i
            tube(m,'CantedFenceTip',[(0,y,.11,.015),(0,y,h*.70,.017),(-.17,y,h,.014)],0,sides=7)


def wheel(m,x,r):
    pts=[(x+r*math.cos(math.tau*i/24),0,r+r*math.sin(math.tau*i/24),.035) for i in range(25)]
    tube(m,'Tyre',pts,0,sides=7)
    for i in range(10):
        t=math.tau*i/10
        tube(m,'WheelSpokes',[(x,0,r,.007),(x+r*.91*math.cos(t),0,r+r*.91*math.sin(t),.007)],1,sides=4)
    tube(m,'Axle',[(x,-.065,r,.043),(x,.065,r,.043)],1,sides=10)


def cycle(m,p):
    r=.30 if p['mode']=='bicycle' else .245
    for x in (-.60,.60):wheel(m,x,r)
    def rod(name,a,b,rr,slot=1):
        tube(m,name,[(*a,rr),(*b,rr)],slot,sides=9)
    rod('HeadTube',(.6,0,r),(.42,0,.86),.032)
    rod('SteeringStem',(.42,0,.86),(.48,0,1.04),.022)
    rod('Handlebar',(.47,-.27,1.045),(.47,.27,1.045),.018)
    for sign in (-1,1):
        rod('Grip',(.47,sign*.19,1.045),(.47,sign*.29,1.045),.026,0)
    if p['mode']=='bicycle':
        for a,b in [((-.60,0,r),(-.18,0,.69)),((-.60,0,r),(-.04,0,.33)),((-.04,0,.33),(-.18,0,.74)),((-.04,0,.33),(.15,0,.39)),((.15,0,.39),(.42,0,.72))]:
            rod('CycleFrame',a,b,.027,2)
        rod('Seatpost',(-.18,0,.69),(-.21,0,.83),.02)
        block(m,'Saddle',(-.22,0,.85),(.27,.17,.072),0,corner=.06)
        for sign in (-1,1):rod('RackRail',(-.64,sign*.11,.61),(-.26,sign*.11,.61),.011)
    else:
        block(m,'StepThroughFloor',(-.04,0,.33),(.69,.31,.13),2,corner=.065)
        block(m,'BatteryCover',(-.41,0,.5),(.52,.39,.35),2,corner=.12)
        block(m,'BlackSaddle',(-.41,0,.71),(.59,.40,.115),0,corner=.12)
        for side in (-1,1):
            rod('LegShieldSupport',(.23,side*.11,.37),(.43,side*.12,.81),.042,2)
        block(m,'RearCase',(-.68,0,.86),(.33,.38,.29),2,corner=.065)
        block(m,'LampHousing',(.50,0,.91),(.20,.20,.115),1)
        rod('Kickstand',(-.22,-.075,.34),(-.35,-.245,.025),.012,0)
        for side in (-1,1):
            rod('MirrorStem',(.47,side*.21,1.04),(.45,side*.31,1.17),.010)
            block(m,'Mirror',(.45,side*.32,1.18),(.05,.10,.063),0,corner=.023)
        for x in (-.60,.60):
            points=[(x+r*1.12*math.cos(i*math.pi/10),0,r+r*1.12*math.sin(i*math.pi/10),.051) for i in range(2,10)]
            tube(m,'Mudguard',points,2,sides=8)


if __name__=='__main__':
    path,asset,mesh=begin()
    p=asset['source']['parameters']
    {'directory':directories,'street-name':road_name,'light':light,'bicycle':cycle,'scooter':cycle,
     'median-rail':road_rail,'verge-rail':road_rail,'garden-bench':bench,'steel-bollard':bollard}[p['mode']](mesh,p)
    finish(path,asset,mesh,4000)
