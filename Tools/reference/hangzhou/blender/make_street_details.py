"""Build a street-kit mesh, or render the saved mesh with --preview."""
import argparse
import json
import math
from pathlib import Path
import random
import sys

import bmesh
import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_street_furniture import (
    Mesh, box, branch, crown_shell, loft_faces, mannequin, pillar, render_objects,
    rounded_rect, surface, tube,
)

ROOT = Path(__file__).resolve().parents[2]


def profile(mesh, label, rings, materials):
    """Connect matching contour rings and cap both ends."""
    count = len(rings[0])
    mesh.add(label, [p for ring in rings for p in ring], loft_faces(count, len(rings)), materials)


def block(mesh, label, center, size, slot, edge=.007, corner=.012):
    """Solid with eased horizontal edges and rounded corners."""
    x, y, z = center
    width, length, height = size
    edge = min(edge, min(size) * .18)
    corner = min(corner, width * .32, length * .32)
    rings = []
    for inset, level in ((edge, -height/2), (0, -height/2+edge),
                         (0, height/2-edge), (edge, height/2)):
        outline = rounded_rect(width-2*inset, length-2*inset, max(.0005, corner-inset), 3)
        rings.append([(x+u, y+v, z+level) for u, v in outline])
    profile(mesh, label, rings, slot)


def sign_face(mesh, label, center, width, height, depth, radius, slot):
    x, y, z = center
    outline = rounded_rect(width, height, radius)
    rings = [[(x+at, y+u, z+v) for u,v in outline] for at in (-depth/2, depth/2)]
    profile(mesh, label, rings, slot)


def plaza_lamp(mesh, p):
    h = p["height_m"]
    radius = p["head_diameter_m"]/2
    pillar(mesh, "Foot", [(0,.148),(.032,.148),(.051,.127),(.067,.102),(.12,.093),
                          (.66,.085),(.689,.076),(.70,.060)])
    pillar(mesh, "Shaft", [(.67,.060),(h-.53,.045),(h-.48,.053)])
    pillar(mesh, "LanternFoot", [(h-.50,.053),(h-.47,.086),(h-.42,.106),(h-.37,.114)], 1)
    pillar(mesh, "LanternDiffuser", [(h-.38,.111),(h-.30,.124),(h-.19,.158),
                                     (h-.115,.195),(h-.090,radius*.85)], 2, sides=32)
    pillar(mesh, "RainCap", [(h-.103,radius*.83),(h-.086,radius),(h-.064,radius),
                             (h-.040,radius*.84),(h-.012,radius*.52),(h,.049)], 1, sides=32)


def bus_stop_sign(mesh, p):
    h, w = p["height_m"], p["width_m"]
    bottom = .34
    for side in (-1,1):
        y = side*(w/2-.047)
        block(mesh, "Feet", (0,y,.014), (.22,.09,.028), 0)
        block(mesh, "Legs", (0,y,.245), (.086,.071,.47), 0)
    sign_face(mesh, "Enclosure", (0,0,(h+bottom)/2), w,h-bottom,.118,.087,0)
    for side in (-1,1):
        sign_face(mesh, "InsetTrim", (side*.0615,0,(h+bottom)/2),
                  w-.033,h-bottom-.05,.008,.070,1)
        sign_face(mesh, "Gasket", (side*.067,0,(h+bottom)/2),
                  w-.059,h-bottom-.08,.006,.062,0)
        sign_face(mesh, "Header", (side*.0715,0,h-.188), w-.107,.248,.005,.045,3)
        for lo,hi in ((.438,1.22),(1.246,h-.337)):
            sign_face(mesh, "BlankTimetable", (side*.0715,0,(hi+lo)/2),
                      w-.107,hi-lo,.005,.028,2)


def guardrail(mesh, p):
    length, h = p["length_m"], p["height_m"]
    # 拼缝在整柱中心，半柱的接触面与相邻节对齐，末端没有外伸的脚座。
    for sign in (-1,1):
        y = sign*length/2
        begin = 0 if sign < 0 else math.pi
        rings = []
        for z,r in ((0,.076),(.035,.076),(.055,.063),(.073,.043),
                    (h-.095,.037),(h-.082,.044),(h-.061,.046),
                    (h-.049,.036),(h-.024,.040),(h,.021)):
            rings.append([(r*math.cos(t), y+r*math.sin(t), z)
                          for t in [begin+math.pi*j/12 for j in range(13)]])
        profile(mesh, "SharedEndPosts", rings, 1)
    for z,height in ((.16,.047),(h-.117,.050)):
        box(mesh, "Rails", (0,0,z), (.044,length-.052,height), 0)
    n = p["picket_count"]
    for i in range(n):
        y = (i+1)*length/(n+1)-length/2
        block(mesh, "Pickets", (0,y,(.16+h-.117)/2), (.024,.024,h-.277),
              0, edge=.002, corner=.0038)


def bin_double(mesh, p):
    w, h, d = p["width_m"], p["height_m"], p["depth_m"]
    block(mesh, "Foot", (0,0,.027), (d-.024,w-.022,.054), 0)
    for y in (-w/2+.023,0,w/2-.023):
        block(mesh, "Uprights", (0,y,h/2), (d-.062,.044,h-.04), 0)
    block(mesh, "RainHood", (0,0,h-.025), (d,w,.05), 0,edge=.009,corner=.023)
    bin_w = (w-.17)/2
    depth = d-.072
    for side in (-1,1):
        cy = side*w*.247
        rings = []
        for dx,dy,z,r in ((depth-.023,bin_w-.025,.061,.018),
                          (depth,bin_w,.10,.023),(depth,bin_w,.685,.023),
                          (depth+.012,bin_w+.011,.706,.024),
                          (depth+.012,bin_w+.011,.732,.024),
                          (depth-.037,bin_w-.036,.732,.019),
                          (depth-.049,bin_w-.045,.705,.019),
                          (depth-.055,bin_w-.055,.45,.017)):
            rings.append([(x,cy+y,z) for x,y in rounded_rect(dx,dy,r,4)])
        count = len(rings[0])
        mats = [1]+[s for s in (1,1,1,1,1,2,2) for _ in range(count)]+[2]
        profile(mesh, "RemovableBins", rings, mats)
        for facing in (-1,1):
            sign_face(mesh, "PullRecesses", (facing*(depth/2+.0015),cy,.626),
                      .093,.027,.004,.009,2)
            sign_face(mesh, "PullEdges", (facing*(depth/2+.005),cy,.635),
                      .093,.012,.005,.004,1)


def disk(mesh, label, x, y, z, radius, thickness, material, sides=24):
    tube(mesh, label, [(x,y,z,radius),(x+thickness,y,z,radius)], material, sides)


def visor(mesh, x, y, z, radius, overhang):
    # 遮光帽有内外表面，前沿上部长、侧面短，斜视也能看见灯面。
    coords = []
    segments = 17
    for j in range(segments):
        angle = math.radians(-18+216*j/(segments-1))
        tip = overhang*(.44+.56*max(0,math.sin(angle)))
        for offset,r in ((0,radius),(0,radius-.012),(tip,radius-.012),(tip,radius)):
            coords.append((x+offset,y+r*math.cos(angle),z+r*math.sin(angle)))
    mesh.add("Visors", coords, loft_faces(4,segments), 0)


def pedestrian_icon(mesh, x, y, z, moving, slot):
    disk(mesh,"PedestrianIcons",x,y+.011,z+.069,.023,.007,slot,16)
    if moving:
        strokes = [[(.012,.044),(-.005,-.007)],[(.005,.028),(.037,.000),(.056,.008)],
                   [(.005,.026),(-.023,.012),(-.047,.024)],
                   [(-.005,-.006),(-.030,-.044),(-.056,-.073)],
                   [(-.005,-.006),(.022,-.039),(.037,-.073)]]
    else:
        strokes = [[(.010,.044),(.003,-.011)],[(.008,.031),(-.022,.008),(-.023,-.022)],
                   [(.008,.031),(.031,.011),(.032,-.020)],
                   [(.003,-.009),(-.012,-.040),(-.016,-.073)],
                   [(.003,-.009),(.014,-.041),(.017,-.073)]]
    for i,stroke in enumerate(strokes):
        radius = .018 if i == 0 else .009
        tube(mesh,"PedestrianIcons",[(x+.005,y+u,z+v,radius) for u,v in stroke],slot,8)


def traffic_signal(mesh, p):
    h, reach = p["pole_height_m"], p["arm_reach_m"]
    pillar(mesh,"Base",[(0,.186),(.035,.186),(.068,.152),(.18,.134),
                       (.78,.112),(.82,.094)])
    pillar(mesh,"Pole",[(.78,.096),(h-.27,.074),(h-.046,.073),(h,.055)])
    for z in (h-.60,h-.31):
        pillar(mesh,"MastCollars",[(z,.077),(z+.012,.087),(z+.092,.087),(z+.103,.077)])
    tube(mesh,"Arm",[(0,0,h-.27,.084),(reach*.25,0,h-.245,.071),
                     (reach,0,h-.19,.048)],0,16)
    tube(mesh,"Gusset",[(.01,0,h-.53,.043),(.76,0,h-.255,.036)],0,12)
    # 灯头下悬于挑臂，正面 +X；沿横排从观察者左至右为红、黄、绿。
    x, z = reach-.27, h-.65
    box(mesh,"Hanger",(x,0,h-.34),(.09,.11,.32),0)
    sign_face(mesh,"VehicleHousing",(x,0,z),1.09,.38,.20,.049,0)
    r = p["vehicle_lens_diameter_m"]/2
    for i, y in enumerate((-.345,0,.345)):
        disk(mesh,"LensRims",x+.095,y,z,r+.020,.035,0)
        disk(mesh,"TrafficLenses",x+.128,y,z,r,.010,i+1)
        visor(mesh,x+.115,y,z,r+.018,.133)
    ped_z = 2.43
    for level in (ped_z-.20,ped_z+.20):
        tube(mesh,"PedestrianMount",[(.05,0,level,.035),(.24,0,level,.035)],0,12)
    sign_face(mesh,"PedestrianHousing",(.265,0,ped_z),.294,.58,.132,.028,0)
    for dz,moving,slot in ((.131,False,1),(-.131,True,3)):
        z = ped_z+dz
        disk(mesh,"PedestrianBackplates",.327,0,z,.118,.016,0)
        visor(mesh,.335,0,z,.119,.069)
        pedestrian_icon(mesh,.345,0,z,moving,slot)

def flower_box(mesh, p):
    length, w, h = p["length_m"], p["width_m"], p["box_height_m"]
    for x in (-w*.35,w*.35):
        for y in (-length*.38,length*.38):
            rings = [[(x+.033*math.cos(j*math.tau/12),y+offset,
                       .033-.033*math.sin(j*math.tau/12)) for j in range(12)]
                     for offset in (-.013,.013)]
            profile(mesh,"RecessedCastors",rings,0)
            box(mesh,"CastorForks",(x,y,.058),(.035,.05,.031),0)
    rings = []
    for dx,dy,z in ((w-.065,length-.065,.047),(w-.057,length-.057,.075),
                    (w-.014,length-.014,h-.059),(w,length,h-.040),(w,length,h-.009),
                    (w-.015,length-.015,h),(w-.05,length-.05,h),(w-.05,length-.05,h-.052)):
        rings.append([(x,y,z) for x,y in rounded_rect(dx,dy,.020,3)])
    count = len(rings[0])
    profile(mesh,"FoldedPlanter",rings,[0]*(1+(len(rings)-1)*count)+[1])
    rng = random.Random(p["seed"])
    for row in range(2):
        for j in range(5):
            cy = (j-2)*length*.18 + rng.uniform(-.037,.037)
            cx = (row-.5)*w*.41 + rng.uniform(-.025,.025)
            for k in range(9):
                angle = k*math.tau/9+rng.uniform(-.27,.27)
                along = Vector((math.cos(angle),math.sin(angle),0))
                across = Vector((-along.y,along.x,0))
                reach = rng.uniform(.125,.215)
                rise = rng.uniform(.175,.31)
                width = rng.uniform(.024,.038)
                coords = []
                for t,spread in ((0,.23),(.28,.8),(.65,1),(.91,.47),(1,.035)):
                    center = Vector((cx,cy,h-.060+rise*math.sin(t*2.48)))+along*(t**1.6*reach)
                    for offset,depth in ((-spread*width,0),(0,-.004*spread),
                                         (spread*width,0),(0,.012*spread)):
                        coords.append(center+offset*across+Vector((0,0,depth)))
                slot = 3 if (row+j+k)%4 == 0 else 2
                mesh.add("LeafFans",coords,loft_faces(4,5),slot)


def bollard(mesh, p):
    h, r = p["height_m"], p["diameter_m"]/2
    stations = [(0,1),(.032,1),(.047,.92),(.066,.855),(.105,.86),
                (.27,.88),(.46,.88),(.65,.88),(.83,.88),(.93,.87),
                (.96,.83),(.986,.68),(1,.43)]
    stations = [(t*h,ratio*r) for t,ratio in stations]
    sectors = 20
    rings = [[(radius*math.cos(j*math.tau/sectors),radius*math.sin(j*math.tau/sectors),z)
              for j in range(sectors)] for z,radius in stations]
    spans = [2,2,2,1,1,0,1,1,0,0,0,0]
    profile(mesh,"PostAndBands",rings,[2]+[s for s in spans for _ in range(sectors)]+[0])


def bench(mesh, p):
    length, h, depth = p["length_m"], p["seat_height_m"], p["depth_m"]
    for y in (-length*.413,length*.413):
        block(mesh,"StoneSupports",(0,y,(h-.043)/2),(depth-.02,.145,h-.043),1,
              edge=.009,corner=.016)
        block(mesh,"SeatFixings",(0,y,h-.052),(depth-.055,.16,.022),2)
    gap = .012
    width = (depth-4*gap)/5
    for i in range(5):
        x = -depth/2+width/2+i*(width+gap)
        block(mesh,"SeatSlats",(x,0,h-.024),(width,length,.048),0,edge=.005,corner=.011)


def tree_b(mesh, p):
    f = p["first_fork_m"]
    branch(mesh,"LeaningTrunk",[(0,0,0,.365),(.027,.01,.32,.279),
           (.15,.045,1.40,.251),(.19,.13,2.48,.242),(.39,.21,3.36,.229),
           (.53,.27,f,.224),(.67,.36,f+.36,.192)],13)
    # 一条长枝托起高冠，反向的短枝承担低冠，双叉之间留空。
    scaffolds = [
        [(.45,.23,f-.13,.176),(.00,-.03,4.40,.164),(-.57,-.43,4.76,.134),
         (-1.03,-.78,4.96,.099),(-1.29,-.97,5.60,.066)],
        [(.03,-.04,4.41,.108),(-.41,-.02,4.92,.096),(-.89,.11,5.19,.084),
         (-1.30,.24,5.71,.046)],
        [(.51,.25,f-.05,.193),(.87,.42,4.81,.171),(1.36,.64,5.44,.153),
         (1.72,.87,6.28,.126),(2.34,1.10,7.04,.084),(2.46,1.22,7.62,.051)],
        [(1.34,.64,5.43,.124),(1.72,.19,5.91,.106),(2.14,-.08,6.25,.084),
         (2.48,-.24,7.00,.053)],
        [(1.43,.68,5.58,.090),(1.26,.46,6.06,.075),(.86,.32,6.52,.052),
         (.78,.40,7.02,.034)],
        [(1.65,.85,6.16,.091),(1.27,1.26,6.70,.079),(.94,1.61,7.08,.058),
         (.83,1.78,7.74,.032)]]
    for i,points in enumerate(scaffolds):
        branch(mesh,"Fork%02d"%(i+1),points,9)
    centers = [
        ((-1.12,-.70,5.92),(.90,.98,.51)),
        ((-1.32,.04,6.01),(.73,.77,.47)),
        ((-.50,-.89,6.28),(.72,.87,.49)),
        ((-.51,-.11,6.32),(.74,.70,.45)),
        ((.94,.48,7.12),(.87,.79,.51)),
        ((.95,1.45,7.61),(.87,.78,.74)),
        ((1.71,1.37,8.10),(1.05,1.00,.71)),
        ((2.31,.75,8.00),(1.17,.99,.72)),
        ((2.75,.10,7.41),(.92,1.04,.63)),
        ((1.79,-.23,7.53),(.84,.87,.62)),
        ((2.74,1.44,7.83),(.87,.81,.55))]
    first = len(mesh.vertices)
    first_face = len(mesh.faces)
    crown_shell(mesh,centers,p,random.Random(p["seed"]))
    # 两片薄叶团的体素面偶尔会在减面时折成同一三角形。
    # 保留一份及其材质，避免重导时出现重面闪烁。
    seen = set()
    repeated = []
    for i in range(first_face,len(mesh.faces)):
        key = tuple(sorted(mesh.faces[i]))
        if key in seen:
            repeated.append(i)
        seen.add(key)
    for i in reversed(repeated):
        del mesh.faces[i], mesh.indices[i], mesh.smooth[i]
    for v in mesh.vertices[first:]:
        v.x += p["crown_offset_x_m"]
        v.y += p["crown_offset_y_m"]


def tree_pit(mesh, p):
    outer = p["width_m"]/2
    inner = outer-p["rim_width_m"]
    h = p["rim_height_m"]
    seam = .0028
    # 四块各自倒角的斜接石条，内壁一直落到下凹土层，树干可从土面穿出。
    for i in range(4):
        points = [(outer,-outer+seam),(outer,outer-seam),
                  (inner,inner-seam),(inner,-inner+seam)]
        stone = bmesh.new()
        vertices = []
        for z in (0,h):
            for x,y in points:
                a = math.pi*i/2
                vertices.append(stone.verts.new((x*math.cos(a)-y*math.sin(a),
                                                 x*math.sin(a)+y*math.cos(a),z)))
        for face in loft_faces(4,2):
            stone.faces.new([vertices[j] for j in face])
        bmesh.ops.bevel(stone,geom=list(stone.edges),offset=.006,segments=2,
                        affect="EDGES",profile=.5)
        stone.verts.index_update()
        stone.verts.ensure_lookup_table()
        mesh.add("MitredKerbs",[v.co.copy() for v in stone.verts],
                 [tuple(v.index for v in face.verts) for face in stone.faces],i%2)
        stone.free()
    n = 9
    size = inner+.003
    rng = random.Random(237)
    vertices = []
    faces = []
    for row in range(n+1):
        for col in range(n+1):
            x,y = ((2*t/n-1)*size for t in (col,row))
            z = p["soil_height_m"]
            if 0 < row < n and 0 < col < n:
                x += rng.uniform(-.028,.028)
                y += rng.uniform(-.028,.028)
                z += rng.uniform(-.007,.005)
            vertices.append((x,y,z))
    for row in range(n):
        for col in range(n):
            j = row*(n+1)+col
            faces.extend(((j,j+1,j+n+2),(j,j+n+2,j+n+1)))
    # 土层底盖和四周用同一圈顶点封合。
    border = list(range(n+1))+[row*(n+1)+n for row in range(1,n+1)]
    border += [n*(n+1)+col for col in range(n-1,-1,-1)]
    border += [row*(n+1) for row in range(n-1,0,-1)]
    lower = []
    for j in border:
        lower.append(len(vertices))
        vertices.append((*vertices[j][:2],.002))
    for k,j in enumerate(border):
        nxt = (k+1)%len(border)
        faces.append((j,lower[k],lower[nxt],border[nxt]))
    faces.append(tuple(reversed(lower)))
    mesh.add("RecessedEarth",vertices,faces,2)


# 机位看向主要工作面，小件和人形的距离均为米。
ASSETS = {
    "prop_plaza_lamp": (plaza_lamp, (0,-.74,0), (1,-.55,.13)),
    "prop_bus_stop_sign": (bus_stop_sign, (.04,-.72,0), (1,-.43,.17)),
    "prop_guardrail": (guardrail, (-.18,-1.47,0), (1,-.49,.25)),
    "prop_bin_double": (bin_double, (-.15,-.94,0), (1,-.53,.42)),
    "prop_traffic_signal": (traffic_signal, (.04,-1.00,0), (.88,-1.22,.14)),
    "prop_flower_box": (flower_box, (-.14,-1.00,0), (1,-.68,.39)),
    "prop_bollard": (bollard, (-.08,-.49,0), (1,-.48,.24)),
    "prop_bench": (bench, (-.20,-1.29,0), (1,-.67,.33)),
    "prop_tree_plane_b": (tree_b, (-1.38,-.94,0), (.83,-1.24,.15)),
    "prop_tree_pit": (tree_pit, (-.50,-1.16,0), (1,-.83,.70)),
}


def build(path, asset):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    source = asset["source"]
    coll = bpy.data.collections.new(source["collection"])
    scene.collection.children.link(coll)
    materials = []
    for slot in asset["material_slots"]:
        name = slot["name"]
        metal = .65 if name == "BinSteel" else .22 if name in (
            "RailIron","PlazaPole","SignalBody","PlazaCap","BinFrame","StopTrim") else 0
        materials.append(surface(name,slot["rgba"],.45 if metal else .73,metal))
    mesh = Mesh()
    builder, _, view = ASSETS[asset["asset_id"]]
    builder(mesh,source["parameters"])
    obj = mesh.object(asset["ue"]["asset_name"],coll,materials)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.context.view_layer.update()
    if obj.data.validate(verbose=True):
        raise ValueError(f"Invalid mesh: {obj.name}")
    obj.data.calc_loop_triangles()
    count = len(obj.data.loop_triangles)
    upper = 8000 if builder == tree_b else 4000
    if not 300 <= count <= upper:
        raise ValueError(f"{obj.name}: {count} triangles, expected 300–{upper}")
    assert {p.material_index for p in obj.data.polygons} == set(range(len(materials)))
    assert abs(min(v.co.z for v in obj.data.vertices)) < .00001
    dims = [round(d,5) for d in obj.dimensions]
    asset["dimensions_m"].update(zip(("east","north","up"),dims))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.color_type = "MATERIAL"
                space.region_3d.view_location = (0,0,dims[2]/2)
                space.region_3d.view_distance = max(dims)*1.65
                space.region_3d.view_rotation = (-Vector(view)).to_track_quat("-Z","Y")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path.parent/source["blend_file"]),compress=True)
    path.write_text(json.dumps(asset,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print("MEASURED",obj.name,count,dims,flush=True)


def render(path, asset):
    bpy.ops.wm.open_mainfile(filepath=str(path.parent/asset["source"]["blend_file"]))
    scene = bpy.context.scene
    model = bpy.data.objects[asset["ue"]["asset_name"]]
    _, stand, view = ASSETS[asset["asset_id"]]
    person = mannequin(scene,stand)
    output = (ROOT/asset["export"]["file"]).with_name("preview.png")
    render_objects(scene,(model,person),view,(900,820),output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--preview",action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    manifest = (ROOT/args.manifest).resolve()
    asset = json.loads(manifest.read_text(encoding="utf-8"))
    (render if args.preview else build)(manifest,asset)
