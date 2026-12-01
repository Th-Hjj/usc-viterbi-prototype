"""Build the low-forking trees beside the east mall walk from their measured crown and stem group."""
import math
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from wulin_mesh import Vector, begin, finish, tube
from wulin_landmark_geometry import ellipsoid

def build():
    path, asset, mesh = begin()
    params = asset["source"]["parameters"]
    rng = random.Random(220)
    for i in range(params["stems"]):
        angle = i * math.tau / params["stems"] + rng.uniform(-.22, .22)
        radial = Vector((math.cos(angle), math.sin(angle), 0.))
        tangent = Vector((-radial.y, radial.x, 0.))
        foot = radial * rng.uniform(.10,.22)
        middle = foot + radial * rng.uniform(.28,.52) + Vector((0.,0.,2.25))
        leader = middle + radial * rng.uniform(.35,.72) + Vector((0.,0.,rng.uniform(1.82,2.12)))
        tube(mesh,"SmoothStem",[(*foot,.097),(*middle,.072),(*leader,.040)],0,sides=10)
        for side in (-1.,1.):
            tip = leader + tangent * (side*rng.uniform(.28,.56)) + Vector((0.,0.,rng.uniform(.22,.67)))
            fork = middle.lerp(leader, rng.uniform(.32,.68))
            tube(mesh,"OpenFork",[(*fork,.049),(*leader,.033),(*tip,.019)],0,sides=8)
            for j in range(2):
                c = tip + radial * (.10*j) + tangent * (side*.18*j)
                c.z += j*.52
                ellipsoid(mesh,"LeafCluster",c,(.61,.57,.66-j*.11),1+(i+j)%2,segments=10,rings=5)
                if j==1 and side>0 and i in (1,3):
                    ellipsoid(mesh,"SparseSummerPanicle",c+radial*.46+Vector((0,0,.29)),(.12,.10,.17),3,segments=7,rings=4)
    finish(path,asset,mesh,8000)

if __name__=="__main__":
    build()
