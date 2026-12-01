"""Build a ginkgo or zelkova tree. Crown and scaffold dimensions come from the manifest."""
import math
import random
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import Vector,begin,finish,tube
from make_street_furniture import crown_shell,plane_tree
from make_street_details import tree_b
from make_plaza_planting import branching_canopy


def canopy(m,p):
    rng=random.Random(p['seed'])
    h,w,base=p['height_m'],p['crown_width_m'],p['crown_base_m']
    leader=p['species']=='ginkgo'
    lean=p['lean_m']
    def trunk(z):
        t=z/h
        return Vector((lean*t,.12*math.sin(t*3),z))
    levels=[(0,.26),(.20,.195),(p['first_fork_m'],.14),
            (h*(.58 if leader else .41),.10),(h*(.92 if leader else .56),.034)]
    slender=p.get('trunk_radius_factor',1.)
    tube(m,'Trunk', [(*trunk(z),r*slender) for z,r in levels],0,sides=12)
    masses=[]
    for i in range(p['limbs']):
        t=i/(p['limbs']-1)
        a=i*2.39996+rng.uniform(-.23,.23)
        v=Vector((math.cos(a),math.sin(a),0))
        across=Vector((-v.y,v.x,0))
        if leader:
            start=base-.8+t*(h-base)*.76
            span=w*(.28*(1-t)+.065)
            tip=start+1.15+(1-t)*.70
            rx=w*(.22-.10*t);rz=(h-base)*(.18-.055*t)
        else:
            start=p['first_fork_m']+t*1.03
            span=w*(.29+.08*math.sin(3.9*i))
            tip=h*(.62+.10*(i%3)/2)
            rx=w*.20;rz=(h-base)*(.22+.04*(i%3))
        fork=trunk(start)
        elbow=fork+v*(span*.40)+Vector((0,0,(tip-start)*.56))
        end=fork+v*span+Vector((0,0,tip-start))
        tube(m,'AscendingScaffold',[(*fork,.105*slender),(*elbow,.08*slender),(*end,.034*slender)],0,sides=9)
        for sign in (-1,1):
            shell=end+across*(rx*.37)*sign+v*.10
            shell.z+=rng.uniform(.35,.72)
            tube(m,'BranchTips',[(*elbow,.046),(*end,.032),(*shell,.016)],1,sides=7)
            masses.append((tuple(shell),(rx,rx*.91,rz)))
    masses.append((tuple(trunk(h*.87)),(w*(.12 if leader else .24),w*(.14 if leader else .22),(h-base)*.18)))
    crown_shell(m,masses,p,rng)
    for i,k in enumerate(m.indices):
        if k in (2,3):m.smooth[i]=True
    # Voxel decimation may collapse leaf-tip triangles on top of one another.
    seen=set()
    for i in reversed(range(len(m.faces))):
        key=tuple(sorted(m.faces[i]))
        if key in seen:
            del m.faces[i],m.indices[i],m.smooth[i]
        seen.add(key)


if __name__=='__main__':
    path,asset,mesh=begin()
    params=asset['source']['parameters']
    if params['species']=='plane':
        (plane_tree if params['variant']=='a' else tree_b)(mesh,params)
    elif params['species']=='broadleaf':
        branching_canopy(mesh,params)
    else:
        canopy(mesh,params)
    if params['species'] in ('plane','broadleaf'):
        seen=set()
        for i in reversed(range(len(mesh.faces))):
            k=tuple(sorted(mesh.faces[i]))
            if k in seen:
                del mesh.faces[i],mesh.indices[i],mesh.smooth[i]
            else:
                seen.add(k)
                if mesh.indices[i] in (2,3):mesh.smooth[i]=True
    finish(path,asset,mesh,8000)
