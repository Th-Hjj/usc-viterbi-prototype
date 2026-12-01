"""Build one street prop from its manifest, or render its saved Blender file with --preview."""
import argparse
import json
import math
from pathlib import Path
import random
import sys

import bmesh
import bpy
from mathutils import Vector, noise


ROOT = Path(__file__).resolve().parents[2]
TAU = math.tau


def surface(name, color, roughness=.69, metallic=0.0):
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return material


class Mesh:
    """Accumulate disconnected editable solids in one local-coordinate mesh."""
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.indices = []
        self.smooth = []
        self.groups = {}

    def add(self, name, coords, faces, material=0, smooth=False):
        start = len(self.vertices)
        self.vertices.extend(Vector(v) for v in coords)
        self.groups.setdefault(name, []).extend(range(start, len(self.vertices)))
        for i, face in enumerate(faces):
            self.faces.append(tuple(start + j for j in face))
            self.indices.append(material[i] if isinstance(material, list) else material)
            self.smooth.append(smooth[i] if isinstance(smooth, list) else smooth)

    def object(self, name, collection, materials):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.vertices, [], self.faces)
        data.update()
        for mat in materials:
            data.materials.append(mat)
        for poly, slot, smooth in zip(data.polygons, self.indices, self.smooth):
            poly.material_index = slot
            poly.use_smooth = smooth
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        for label, indices in self.groups.items():
            obj.vertex_groups.new(name=label).add(indices, 1, "REPLACE")
        return obj


def loft_faces(count, rings):
    faces = [tuple(reversed(range(count)))]
    for row in range(rings - 1):
        for j in range(count):
            k = (j + 1) % count
            a = row * count
            faces.append((a+j, a+k, a+k+count, a+j+count))
    faces.append(tuple(range((rings-1)*count, rings*count)))
    return faces


def tube(mesh, group, stations, slot=0, sides=16, bark=False):
    # 平行运输截面，避免弧臂或树枝过弯时出现扭折。
    centers = [Vector(s[:3]) for s in stations]
    previous = Vector((0, 1, 0))
    verts = []
    for i, station in enumerate(stations):
        tangent = (centers[min(len(centers)-1, i+1)] - centers[max(0, i-1)]).normalized()
        u = (previous - tangent * previous.dot(tangent)).normalized()
        if u.length < .5:
            u = tangent.orthogonal().normalized()
        v = tangent.cross(u)
        previous = u
        for j in range(sides):
            angle = TAU*(j + (.17*math.sin(i*1.7+j) if bark else 0))/sides
            d = math.cos(angle)*u + math.sin(angle)*v
            radius = station[3] * (1 + .065*math.sin(3*angle+.35*i) if bark else 1)
            p = centers[i] + radius*d
            if bark and i == 0 and centers[0].z == 0:
                p.z = 0
            if bark and 0 < i < len(stations)-1:
                p += tangent * (.07*math.sin(3*j+1.6*i))
            verts.append(p)
    faces = loft_faces(sides, len(stations))
    if bark:
        # 相邻树皮面共享边缘；色块随高度与树围错开。
        mats = []
        for f in faces:
            p = sum((verts[k] for k in f), Vector()) / len(f)
            value = noise.noise_vector(p * 2.35)[0] + .28*math.sin(p.z*2+p.x*5)
            mats.append(1 if value > (-.17 if p.z>2 else .16) else 0)
    else:
        mats = slot
    mesh.add(group, verts, faces, mats, [False]+[True]*(len(faces)-2)+[False])


def pillar(mesh, group, rings, slot=0, cx=0, cy=0, sides=24):
    verts = [(cx+r*math.cos(TAU*j/sides),cy+r*math.sin(TAU*j/sides),z)
             for z,r in rings for j in range(sides)]
    faces = loft_faces(sides,len(rings))
    mesh.add(group, verts, faces, slot, [False]+[True]*(len(faces)-2)+[False])


def box(mesh, group, center, size, slot):
    x,y,z = center
    a,b,c = (s/2 for s in size)
    pts = [(x+sx*a,y+sy*b,z+sz*c) for sz in (-1,1)
           for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    mesh.add(group,pts,loft_faces(4,2),slot)


def rounded_rect(width, height, radius, segments=6):
    loop = []
    for sy, sz, angle in ((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)):
        y,z = sy*(width/2-radius),sz*(height/2-radius)
        for j in range(segments+1):
            t = math.radians(angle+90*j/segments)
            loop.append((y+radius*math.cos(t),z+radius*math.sin(t)))
    return loop


def panel(mesh, cy, cz, depth, rings, slots):
    # 沿 +X 把暗色箱体、金属镶边、密封线和空白灯面接成一个连续闭合壳。
    coords=[]
    for x,w,h,r in rings:
        loop=rounded_rect(w,h,r)
        coords.extend((depth+x,cy+y,cz+z) for y,z in loop)
    n=len(loop)
    faces=loft_faces(n,len(rings))
    mats=[0]+[slot for slot in slots for _ in range(n)]+[3]
    mesh.add("Lightboxes",coords,faces,mats)


def street_lamp(mesh, p):
    h=p["pole_height_m"]
    reach=p["arm_reach_m"]
    rise=p["arm_rise_m"]
    radius=p["head_diameter_m"]/2
    pillar(mesh,"Base",[(0,.17),(.036,.17),(.054,.15),(.09,.145),(.24,.132),
                        (.27,.12),(.68,.113),(.73,.095),(.745,.093)])
    pillar(mesh,"Mast",[(.70,.092),(.80,.091),(h*.52,.073),(h,.052)])
    pillar(mesh,"Collar",[(h-.13,.055),(h-.1,.061),(h+.01,.061),(h+.028,.05)])
    # 起点竖直，终点略下垂，挂点外保留参考图里的一小段收梢。
    points=[]
    control=[Vector((0,0,h)),Vector((0,0,h+rise*.77)),
             Vector((reach*.45,0,h+rise*1.28)),Vector((reach*1.10,0,h+rise*.97))]
    for j in range(19):
        t=j/18
        a,b,c,d=control
        pos=(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
        points.append((*pos,.052*(1-t)+.024*t))
    tube(mesh,"CurvedArm",points,sides=16)
    mount=max((s for s in points if s[0]<=reach),key=lambda s:s[0])
    z=mount[2]-.18
    pillar(mesh,"Pendant",[(z-.01,.041),(z+.035,.046),(z+.05,.027),(mount[2],.027)],cx=reach)
    pillar(mesh,"Luminaire",[(z-.136,radius*.83),(z-.128,radius*.97),
        (z-.098,radius),(z-.055,radius*.92),(z-.016,radius*.62),(z,.07)],1,cx=reach,sides=32)
    pillar(mesh,"Diffuser",[(z-.155,radius*.55),(z-.149,radius*.73),
        (z-.136,radius*.83)],2,cx=reach,sides=32)


def shelter(mesh,p):
    length,depth,h=p["length_m"],p["depth_m"],p["eave_m"]
    span=length*.415
    # 后排柱围出开敞候车面；棚顶外缘细亮，顶下有透空横档。
    for y in (-span,0,span):
        box(mesh,"Columns",(-.47,y,.026),(.19,.18,.052),0)
        box(mesh,"Columns",(-.47,y,h/2),(.135,.125,h),0)
        box(mesh,"Rafters",(0,y,h-.045),(depth-.10,.08,.09),0)
    box(mesh,"RearTransom",(-.47,0,h-.205),(.12,2*span+.12,.095),0)
    for y in (-span*.83,-span*.18,span*.18,span*.83):
        box(mesh,"RoofTies",(-.47,y,h-.11),(.06,.055,.22),0)
    box(mesh,"Roof",(0,0,h+.027),(depth-.026,length-.024,.054),2)
    box(mesh,"RoofLip",(0,0,h+.062),(depth,length,.028),1)
    box(mesh,"Roof",(0,0,h+.082),(depth-.045,length-.045,.012),2)
    for cy in (-span*.5,span*.5):
        w=span-.14
        cz=1.48-.60*(2.60-h)
        # 最前面是整块灯面，凹进外沿，打开材质槽即可独立接夜间发光。
        rings=[(-.075,w,1.52,.116),(.042,w,1.52,.116),(.070,w-.034,1.492,.105),
               (.070,w-.136,1.39,.081),(.060,w-.154,1.372,.075),
               (.060,w-.188,1.338,.06)]
        rings=[(x,wid,hei-.40*(2.60-h),r) for x,wid,hei,r in rings]
        panel(mesh,cy,cz,-.465,rings,[0,0,1,1,0])
        for side in (-1,1):
            for level in (-.38,.38):
                box(mesh,"BoxMounts",(-.47,cy+side*w/2,cz+level),(.068,.14,.056),0)
        # 座板和两道弯折的支脚，保留灯箱下的透空。
        top=p["seat_height_m"]
        for xx in (.08,.19,.30):
            box(mesh,"Seats",(xx,cy,top-.02),(.095,span*.55,.04),0)
        for sy in (-1,1):
            y=cy+sy*span*.235
            box(mesh,"SeatFrames",(.19,y,top-.067),(.34,.066,.06),0)
            box(mesh,"SeatFrames",(.28,y,(top-.09)*.5),(.073,.070,top-.09),0)
            box(mesh,"SeatFrames",(.28,y,.016),(.103,.10,.032),0)
    floor=[v for v in mesh.vertices if abs(v.z)<.00001]
    shift=(min(v.x for v in floor)+max(v.x for v in floor))*.5
    for v in mesh.vertices:
        v.x-=shift

def branch(mesh, group, controls, sides):
    stations=[]
    for a,b in zip(controls,controls[1:]):
        dist=(Vector(b[:3])-Vector(a[:3])).length
        steps=max(1,math.ceil(dist/.26))
        for n in range(steps):
            t=n/steps
            stations.append(tuple((1-t)*x+t*y for x,y in zip(a,b)))
    stations.append(controls[-1])
    tube(mesh,group,stations,sides=sides,bark=True)


def crown_shell(mesh, centers, p, rng):
    # 枝梢上的叶团连成一层外壳，在主枝之间保留冠缘的凹口。
    bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
    bm.verts.ensure_lookup_table()
    verts=[v.co.copy() for v in bm.verts]
    faces=[tuple(v.index for v in face.verts) for face in bm.faces]
    bm.free()
    masses=Mesh()
    def lobe(center, radii):
        twist=rng.uniform(0,TAU)
        points=[]
        for v in verts:
            a=v.x*math.cos(twist)-v.y*math.sin(twist)
            b=v.x*math.sin(twist)+v.y*math.cos(twist)
            q=Vector((a*radii[0],b*radii[1],v.z*radii[2]))
            points.append(center+q*(1+.14*noise.noise_vector(q*1.3+center)[0]))
        masses.add("Crown",points,faces)
    for xyz, r in centers:
        center=Vector(xyz)
        lobe(center,r)
        for j in range(6):
            th=(j+rng.uniform(-.23,.23))*TAU/6
            dz=rng.uniform(-.62,.64)
            offset=Vector((math.cos(th)*r[0]*.72,math.sin(th)*r[1]*.70,dz*r[2]))
            scale=rng.uniform(.39,.59)
            lobe(center+offset,tuple(scale*a for a in r))
    coll=bpy.context.scene.collection
    obj=masses.object("CrownConstruction",coll,[])
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    obj.data.remesh_voxel_size=.105
    bpy.ops.object.voxel_remesh()
    # 先焊合相交体，再把大块轮廓上的细波折收敛为可编辑的三角面。
    soft=obj.modifiers.new("Join lobes","SMOOTH")
    soft.factor=.78
    soft.iterations=3
    bpy.ops.object.modifier_apply(modifier=soft.name)
    obj.data.update()
    displaced=[]
    for v in obj.data.vertices:
        n=noise.noise_vector(v.co*1.7)[0]*.185+noise.noise_vector(v.co*4.4)[1]*.11
        displaced.append(v.co+v.normal*n)
    for v,pt in zip(obj.data.vertices,displaced):
        v.co=pt
    obj.data.calc_loop_triangles()
    decimate=obj.modifiers.new("Crown facets","DECIMATE")
    decimate.ratio=min(1,3400/max(1,len(obj.data.loop_triangles)))
    decimate.use_collapse_triangulate=True
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    raw=[v.co.copy() for v in obj.data.vertices]
    low=Vector(tuple(min(v[i] for v in raw) for i in range(3)))
    high=Vector(tuple(max(v[i] for v in raw) for i in range(3)))
    extent=high-low
    pts=[((v.x-low.x)/extent.x*p["crown_width_m"]-p["crown_width_m"]*.47,
          (v.y-low.y)/extent.y*p["crown_depth_m"]-p["crown_depth_m"]*.50,
          p["crown_base_m"]+(v.z-low.z)/extent.z*(p["height_m"]-p["crown_base_m"])) for v in raw]
    polys=list(obj.data.polygons)
    indices=[3 if noise.noise_vector(f.center*.67)[1]+.28*f.normal.z>.24 else 2 for f in polys]
    mesh.add("Crown",pts,[tuple(f.vertices) for f in polys],indices)
    data=obj.data
    bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.meshes.remove(data)


def plane_tree(mesh,p):
    rng=random.Random(p["seed"])
    f=p["first_fork_m"]
    branch(mesh,"Trunk",[(0,0,0,.47),(.025,0,.32,.366),(.055,.01,1.28,.315),
        (-.06,.025,2.55,.29),(-.14,.07,3.55,.28),(-.12,.09,f,.285),
        (.02,.08,f+.45,.24),(.18,.02,f+.88,.19)],13)
    # 枝组呈不等角分布。前三个分叉周围保留天空，远处也能读出树形。
    limbs=[
        ((-.14,.07,f),(-.9,.16,5.08),(-1.77,.40,6.32),(-2.54,.65,7.27)),
        ((-.07,.12,f+.28),(.01,1.04,5.52),(.40,1.92,6.61),(.73,2.57,7.45)),
        ((.08,.06,f+.45),(.94,-.47,5.63),(1.88,-.98,6.69),(2.54,-1.11,7.71)),
        ((.17,0,f+.74),(.38,-.84,6.10),(-.25,-1.71,6.85),(-.85,-2.32,7.65)),
        ((.13,.07,f+.65),(.23,.28,6.66),(-.04,.43,7.83),(-.55,.58,9.43))]
    for i,(base,knee,fork,tip) in enumerate(limbs):
        group="Scaffold%02d"%(i+1)
        branch(mesh,group,[(*base,.205),(*knee,.171),(*fork,.112),(*tip,.060)],10)
        swing=Vector(tip)-Vector(fork)
        side=Vector((-swing.y,swing.x,.33))
        for sign in (-1,1):
            b=Vector(fork)+swing*.18
            c=b+swing*.53+sign*side*.50+Vector((0,0,.54))
            end=c+sign*side*.37+Vector((0,0,.82))
            branch(mesh,group,[(*b,.097),(*c,.060),(*end,.025)],7)
    centers=[
        ((-2.45,.52,7.28),(1.50,1.39,1.35)),((-1.92,1.46,8.25),(1.60,1.54,1.56)),
        ((-.65,2.24,8.67),(1.56,1.46,1.70)),((.93,2.13,7.90),(1.60,1.40,1.62)),
        ((2.26,1.40,9.12),(1.60,1.45,1.53)),((2.80,-.53,7.95),(1.50,1.20,1.37)),
        ((1.54,-1.66,9.36),(1.31,1.42,1.42)),((-.77,-2.33,7.74),(1.19,1.29,1.25)),
        ((-2.03,-1.42,8.35),(1.18,1.20,1.32)),((-1.43,.72,9.66),(1.87,1.51,1.59)),
        ((1.36,.48,9.85),(1.62,1.65,1.69)),((-.22,-.70,9.13),(1.39,1.35,1.36))]
    crown_shell(mesh,centers,p,rng)


BUILDERS={"prop_street_lamp":street_lamp,"prop_tree_plane_a":plane_tree,"prop_bus_shelter":shelter}


def build(manifest, asset):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=1
    src=asset["source"]
    coll=bpy.data.collections.new(src["collection"])
    scene.collection.children.link(coll)
    materials=[]
    for entry in asset["material_slots"]:
        name=entry["name"]
        metal=.38 if name in ("LampPole","LampHead","ShelterTrim","ShelterRoof") else 0
        materials.append(surface(name,entry["rgba"],.47 if metal else .74,metal))
    mesh=Mesh()
    BUILDERS[asset["asset_id"]](mesh,src["parameters"])
    obj=mesh.object(asset["ue"]["asset_name"],coll,materials)
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    if obj.data.validate(verbose=True):
        raise ValueError("Invalid geometry: "+obj.name)
    obj.data.calc_loop_triangles()
    count=len(obj.data.loop_triangles)
    assert 300<=count<=(8000 if asset["asset_id"]=="prop_tree_plane_a" else 4000), count
    assert {p.material_index for p in obj.data.polygons}==set(range(len(materials)))
    assert abs(min(v.co.z for v in obj.data.vertices))<1e-5
    sizes=[round(v,5) for v in obj.dimensions]
    asset["dimensions_m"].update(zip(("east","north","up"),sizes))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=="VIEW_3D":
                view=area.spaces.active
                view.shading.color_type="MATERIAL"
                view.overlay.show_floor=False
                view.region_3d.view_location=(0,0,sizes[2]*.5)
                view.region_3d.view_distance=max(sizes)*1.62
                view.region_3d.view_rotation=Vector((-1,.68,-.23)).to_track_quat("-Z","Y")
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(manifest.parent/src["blend_file"]),compress=True)
    manifest.write_text(json.dumps(asset,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print("MEASURED",obj.name,"triangles",count,"XYZ",sizes,flush=True)


def mannequin(scene,base):
    m=Mesh()
    def body(label,sections,sides=12):
        pts=[(x+rx*math.cos(TAU*j/sides),y+ry*math.sin(TAU*j/sides),z)
             for x,y,z,rx,ry in sections for j in range(sides)]
        m.add(label,pts,loft_faces(sides,len(sections)),0,True)
    body("Head",[(.012,0,1.459,.060,.063),(.015,0,1.505,.086,.079),
         (0,0,1.58,.102,.085),(-.007,0,1.657,.089,.077),(-.014,0,1.7,.047,.051)])
    body("Body",[(0,0,.78,.109,.143),(0,0,.89,.134,.163),(0,0,1.03,.110,.143),
         (.005,0,1.21,.135,.177),(0,0,1.365,.119,.194),(-.008,0,1.418,.09,.116),
         (-.005,0,1.426,.064,.061),(0,0,1.496,.059,.057)])
    for s in (-1,1):
        dx=s*.046
        tube(m,"Leg",[(dx,s*.098,.075,.052),(dx-.02,s*.105,.27,.065),
            (dx+.006,s*.10,.48,.077),(.004,s*.082,.74,.087),(0,s*.079,.87,.089)],sides=12)
        body("Foot",[(dx+.038,s*.102,0,.121,.052),(dx+.036,s*.102,.045,.12,.057),
             (dx+.008,s*.102,.096,.074,.047)])
        tube(m,"Arm",[(0,s*.154,1.36,.07),(-.015,s*.20,1.28,.065),(-.030,s*.232,1.08,.05),
            (.025,s*.243,.91,.040),(.028,s*.24,.84,.045),(.035,s*.239,.782,.027)],sides=10)
    obj=m.object("Scale_170cm",scene.collection,[surface("ScaleClay",(.235,.209,.18,1))])
    obj.location=base
    obj.rotation_euler.z=-.38
    return obj


def render(manifest,asset):
    bpy.ops.wm.open_mainfile(filepath=str(manifest.parent/asset["source"]["blend_file"]))
    scene=bpy.context.scene
    obj=bpy.data.objects[asset["ue"]["asset_name"]]
    setups={
        "prop_street_lamp":((-.96,-.45,0),(0.34,-1,.095),(720,900)),
        "prop_tree_plane_a":((-1.80,-1.30,0),(1,-1.48,.20),(920,920)),
        "prop_bus_shelter":((1.05,-4.39,0),(1,-.47,.23),(1230,700))}
    pos,view,res=setups[asset["asset_id"]]
    person=mannequin(scene,pos)
    path=(ROOT/asset["export"]["file"]).with_name("preview.png")
    render_objects(scene,(obj,person),view,res,path)


def render_objects(scene, objects, view, res, path):
    bpy.context.view_layer.update()
    points=[o.matrix_world@v.co for o in objects for v in o.data.vertices]
    direction=Vector(view).normalized()
    rotation=(-direction).to_track_quat("-Z","Y")
    right,up=rotation@Vector((1,0,0)),rotation@Vector((0,1,0))
    horiz,vert=([p.dot(axis) for p in points] for axis in (right,up))
    aim=right*((max(horiz)+min(horiz))/2)+up*((max(vert)+min(vert))/2)
    cam=bpy.data.cameras.new("ReviewCamera")
    camera=bpy.data.objects.new("ReviewCamera",cam)
    scene.collection.objects.link(camera)
    camera.location=aim+direction*32
    camera.rotation_euler=rotation.to_euler()
    cam.type="ORTHO"
    cam.clip_end=3000
    aspect=res[0]/res[1]
    cam.ortho_scale=1.17*max((max(horiz)-min(horiz))*max(1,1/aspect),
                              (max(vert)-min(vert))*max(1,aspect))
    scene.camera=camera
    bpy.ops.mesh.primitive_plane_add(size=2200,location=(0,0,-.003))
    bpy.context.object.data.materials.append(surface("Backdrop",(.555,.545,.51,1),.95))
    scene.world=bpy.data.worlds.new("Soft sky")
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.82,.88,1,1)
    bg.inputs["Strength"].default_value=.42
    key=bpy.data.lights.new("Daylight","SUN")
    key.energy=3.0
    key.color=(1,.946,.855)
    key.angle=math.radians(16)
    light=bpy.data.objects.new("Daylight",key)
    scene.collection.objects.link(light)
    light.rotation_euler=Vector((-.42,.53,-1)).to_track_quat("-Z","Y").to_euler()
    scene.render.engine="CYCLES"
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.render.resolution_x,scene.render.resolution_y=res
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    path.parent.mkdir(parents=True,exist_ok=True)
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)
    print("PREVIEW",path,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--preview",action="store_true",help="Render the saved editable mesh, without resaving it.")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    path=(ROOT/args.manifest).resolve()
    asset=json.loads(path.read_text(encoding="utf-8"))
    (render if args.preview else build)(path,asset)
