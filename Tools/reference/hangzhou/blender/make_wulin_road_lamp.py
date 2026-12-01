"""Huanbei double-arm lamp. Local X follows the horizontal head-to-head span."""
import math
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import begin,finish,tube,loft_faces

def lamp(mesh):
    tube(mesh,'ConicalMast',[(0,0,0,.175),(0,0,.38,.154),(0,0,8.9,.095),(0,0,10.45,.082)],0,sides=16)
    tube(mesh,'TieWire',[(-.75,0,10.36,.018),(-.38,0,10.23,.016),(0,0,10.17,.016),(.38,0,10.23,.016),(.75,0,10.36,.018)],0,sides=6)
    for s in (-1,1):
        tube(mesh,'ForkSockets',[(.065*s,0,8.98,.067),(.068*s,0,9.28,.068),(.125*s,0,9.48,.058)],0,sides=12)
        tube(mesh,'SweptArm',[(.096*s,0,9.27,.071),(.32*s,0,9.57,.070),(.79*s,0,10.42,.068),(1.32*s,0,11.01,.061),(2.04*s,0,11.37,.052),(2.60*s,0,11.56,.043),(2.86*s,0,11.63,.037)],0,sides=12)
        x=2.81*s;pts=[]
        for z,ratio in [(11.60,.64),(11.63,1),(11.71,.91),(11.77,.43)]:
            for i in range(20):
                a=math.tau*i/20;pts.append((x+.53*ratio*math.cos(a),.206*ratio*math.sin(a),z+.075*s*math.cos(a)))
        fs=loft_faces(20,4)
        mesh.add('HeadLensAndAluminium',pts,fs,[1]+[0]*(len(fs)-1),True)
if __name__=='__main__':
    path,asset,mesh=begin()
    lamp(mesh)
    finish(path,asset,mesh,4000)
