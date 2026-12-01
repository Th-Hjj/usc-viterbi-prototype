"""Blender-only study of the reception desk seen through the east door in PLand 030."""
from pathlib import Path
import json
import math
import sys

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view


REPO = Path(__file__).resolve().parents[2]
ID = "prop_center_south_reception"
SRC = REPO / "Art/Source/street" / ID
REVIEW = REPO / "Art/Exports/street" / ID / "review"
REFERENCE = "https://www.gooood.cn/hangzhou-center-landscape-design-by-pland.htm"
FULL = "https://oss.gooood.cn/uploads/2024/01/030-hangzhou-center-landscape-design-by-pland.jpg"


def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


def simple(name, rgb, rough, metal=0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    for k,v in {"Base Color": (*rgb, 1), "Roughness": rough, "Metallic": metal}.items():
        p.inputs[k].default_value = v
    return m,p


def field(m, kind, label, xy):
    n = m.node_tree.nodes.new(kind)
    n.label = label
    n.location = xy
    return n


def noise(m, vector, scale, detail, rough, dist, label, xy):
    n = field(m, "ShaderNodeTexNoise", label, xy)
    for k,v in {"Scale":scale, "Detail":detail, "Roughness":rough, "Distortion":dist}.items():
        n.inputs[k].default_value = v
    m.node_tree.links.new(vector,n.inputs["Vector"])
    return n.outputs["Fac"]


def ramp(m,socket,stops,label,xy):
    n=field(m,"ShaderNodeValToRGB",label,xy)
    r=n.color_ramp
    for i,(pos,rgb) in enumerate(stops):
        e=r.elements[i] if i<2 else r.elements.new(pos)
        e.position=pos
        e.color=(*rgb,1)
    r.interpolation="EASE"
    m.node_tree.links.new(socket,n.inputs[0])
    return n.outputs[0]


def bump(m,p,socket,strength,distance,xy):
    b=field(m,"ShaderNodeBump","Honed microrelief",xy)
    b.inputs["Strength"].default_value=strength
    b.inputs["Distance"].default_value=distance
    m.node_tree.links.new(socket,b.inputs["Height"])
    m.node_tree.links.new(b.outputs[0],p.inputs["Normal"])


def stone():
    m,p=simple("IvoryMineral",(.78,.74,.65),.34)
    nt=m.node_tree
    tex=field(m,"ShaderNodeTexCoord","Metre-space across the cut panels",(-1080,200))
    mapping=field(m,"ShaderNodeMapping","Mineral bedding / oblique to length",(-880,200))
    nt.links.new(tex.outputs["Object"],mapping.inputs[0])
    mapping.inputs["Rotation"].default_value[0]=math.radians(24)
    mapping.inputs["Scale"].default_value=(1.38,.60,1.95)
    grain=noise(m,mapping.outputs[0],1.35,3.5,.53,.48,"Pale folded mineral",(-625,350))
    shade=ramp(m,grain,[
        (.19,(.76,.721,.648)),(.407,(.84,.811,.751)),
        (.482,(.804,.773,.702)),(.490,(.67,.628,.546)),
        (.495,(.765,.725,.648)),(.505,(.835,.803,.741)),
        (.603,(.87,.845,.796)),(.72,(.802,.770,.701)),(.86,(.84,.809,.754))
    ],"Quiet veins; no photographic texture",(-335,355))
    nt.links.new(shade,p.inputs["Base Color"])
    fine=noise(m,tex.outputs["Object"],560,2.0,.50,0,"Fine mineral pores",(-625,-35))
    gloss=ramp(m,fine,[(.23,(.29,)*3),(.77,(.41,)*3)],"Honed gloss",(-330,45))
    nt.links.new(gloss,p.inputs["Roughness"])
    bump(m,p,fine,.13,.00023,(-130,-125))
    p.location=(130,260)
    nt.nodes.get("Material Output").location=(450,270)
    return m


def mesh(name,vs,fs,m,col=None,bevel=0):
    me=bpy.data.meshes.new(name)
    me.from_pydata(vs,[],fs)
    me.update()
    ob=bpy.data.objects.new(name,me)
    (col or asset).objects.link(ob)
    me.materials.append(m)
    if bevel:
        b=ob.modifiers.new("Arris · milled edge", "BEVEL")
        b.width=bevel
        b.segments=3
        b.limit_method="ANGLE"
        b.harden_normals=True
        w=ob.modifiers.new("Plane-weighted normals","WEIGHTED_NORMAL")
        w.keep_sharp=True
    return ob


def ccw(poly):
    area=sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1]))
    return poly if area>0 else poly[::-1]


def slab(name,poly,z0,z1,m,bevel=.002):
    poly=ccw(poly)
    n=len(poly)
    return mesh(name,[(x,y,z) for z in (z0,z1) for x,y in poly],
                [tuple(reversed(range(n))),tuple(range(n,2*n))]+
                [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],m,bevel=bevel)


def box(name,x0,x1,y0,y1,z0,z1,m,bevel=.002):
    return slab(name,[(x0,y0),(x1,y0),(x1,y1),(x0,y1)],z0,z1,m,bevel)


def return_panel(name,poly,m):
    # Staff-facing end closure, just behind the eased edge of the stone shell.
    poly=ccw(poly)
    n=len(poly)
    return mesh(name,[(x,y,z) for x in (-.665,-.644) for y,z in poly],
                [tuple(reversed(range(n))),tuple(range(n,2*n))]+
                [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],m,bevel=.002)


def path_shell(name,low,high,z0,z1,m,thickness,bevel,reverse=False):
    # The chain runs clockwise around the guest when seen from the staff opening.
    n=len(low)
    vs=[(x,y,z) for ring,z in ((low,z0),(high,z1)) for x,y in ring]
    fs=[(i,i+1,n+i+1,n+i) for i in range(n-1)]
    ob=mesh(name,vs,[tuple(reversed(f)) for f in fs] if reverse else fs,m)
    so=ob.modifiers.new("Return at exposed cuts","SOLIDIFY")
    so.thickness=thickness
    so.offset=-1
    so.use_even_offset=True
    if bevel:
        b=ob.modifiers.new("Diamond-eased edges","BEVEL")
        b.width=bevel
        b.segments=3
        b.harden_normals=True
        w=ob.modifiers.new("Keep each fold legible","WEIGHTED_NORMAL")
        w.keep_sharp=True
    return ob


def trim_point(p,q,dist):
    a,b=Vector(p),Vector(q)
    return tuple(a+(b-a).normalized()*dist)


def skin(prefix,low,high,z0,z1,thick,radius):
    # Actual 1.6 mm joints across the long face, not painted horizontal stripes.
    for label,i,j in (("L",0,4),("C",4,5),("R",5,len(low)-1)):
        a=low[i:j+1].copy()
        b=high[i:j+1].copy()
        for arr in (a,b):
            if i: arr[0]=trim_point(arr[0],arr[1],.0008)
            if j<len(low)-1: arr[-1]=trim_point(arr[-1],arr[-2],.0008)
        path_shell(prefix+"."+label,a,b,z0,z1,ivory,thick,radius)


def cylinder(name,center,r,h,m,axis=(0,0,1),n=32):
    a=Vector(axis).normalized()
    v=a.cross(Vector((1,0,0)) if abs(a.x)<.9 else Vector((0,1,0))).normalized()
    w=a.cross(v)
    c=Vector(center)
    vs=[tuple(c+a*z+r*(v*math.cos(t*math.tau/n)+w*math.sin(t*math.tau/n)))
        for z in (-h/2,h/2) for t in range(n)]
    fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(name,vs,fs,m,bevel=.0007)


def make_desk():
    # Three levels read on 030: landing, belly/arris, then the upper counter.
    ridge=[(-.67,-2.25),(-.30,-2.58),(.42,-2.76),(.665,-2.69),
           (.665,-.91),(.665,.91),(.665,2.31),(.55,2.70),(.24,2.76),(-.67,2.20)]
    foot=[(-.67,-1.94),(-.29,-2.056),(.19,-2.108),(.282,-2.07),
          (.282,-.91),(.282,.91),(.282,1.95),(.22,2.085),(.07,2.12),(-.67,1.92)]
    crest=[(-.67,-2.17),(-.30,-2.42),(.024,-2.55),(.13,-2.50),
           (.13,-.91),(.13,.91),(.13,1.06),(-.045,1.27),(-.30,1.40),(-.67,1.43)]
    sock=[(x*.92,y*.986) for x,y in foot]
    path_shell("01.01 · Inset toe",sock,sock,0,.083,metal,.035,.002)
    path_shell("01.02 · Recess below fold",sock,foot,.078,.091,shadow,.025,.0008)
    skin("02 · Lower cantilever",foot,ridge,.089,.746,.031,.0026)
    skin("03 · Raking shoulder",ridge,crest,.746,1.157,.029,.0024)
    back=[(-.67,-1.96),(-.29,-2.158),(-.105,-2.257),(-.105,-.91),
          (-.105,.91),(-.105,.99),(-.245,1.123),(-.43,1.175),(-.67,1.185)]
    slab("04.01 · Writing ledge / mitred return",crest+back[::-1],1.155,1.18,ivory,.0034)
    path_shell("04.02 · Inner riser",back,back,.748,1.156,lining,.018,.0015,reverse=True)
    for tag,i,inner in (("L",0,-1.917),("R",-1,1.898)):
        return_panel("04.03"+tag+" · Shoulder end lining",
                     [(ridge[i][1],.746),(crest[i][1],1.156),(back[i][1],1.156),(back[i][1],.746)],lining)
        return_panel("04.04"+tag+" · Lower mitre closure",
                     [(foot[i][1],.089),(ridge[i][1],.746),(inner,.746),(inner,.089)],lining)
    work=[(-.67,-2.237),(-.34,-2.45),(-.03,-2.48),(.085,-2.37),
          (.085,1.45),(-.165,1.88),(-.67,2.139)]
    slab("05.01 · Staff work surface",work,.722,.754,workmat,.0032)
    # Recesses below the working top; no freestanding props or electronics.
    box("05.02 · Modesty back",.049,.075,-1.926,1.92,.105,.725,lining)
    for sign in (-1,1):
        a,b=sorted((1.507*sign,1.892*sign))
        tag="L" if sign<0 else "R"
        box("06."+tag+" · End carcass",-.596,.068,a,b,.084,.722,lining,.004)
        box("06."+tag+" · End foot",-.537,.045,a+.024,b-.024,0,.089,metal,.002)
        box("06."+tag+" · Door panel",-.622,-.598,a+.004,b-.004,.093,.690,wood,.003)
        box("06."+tag+" · Recessed pull",-.604,-.595,a+.019,b-.019,.692,.714,shadow,.001)
    box("06.C · Service pedestal",-.598,.065,-.301,.301,.082,.722,lining,.003)
    box("06.C · Pedestal foot",-.52,.041,-.275,.275,0,.087,metal)
    for i,(za,zb) in enumerate(((.092,.367),(.378,.561),(.573,.692)),1):
        box(f"06.C{i} · Drawer",-.623,-.597,-.291,.291,za,zb,wood,.0026)
    # Small, flush, two-piece cable ports integrated into the staff work surface.
    for i,yy in enumerate((-.76,.82),1):
        cylinder(f"07.{i}a · Cable bezel",(-.255,yy,.7545),.031,.002,metal)
        cylinder(f"07.{i}b · Cable insert",(-.255,yy,.756),.027,.0013,shadow)
        box(f"07.{i}c · Sliding lid",-.274,-.237,yy-.016,yy+.016,.7566,.7578,metal,.0006)


def look(o,at):
    o.rotation_euler=(Vector(at)-o.location).to_track_quat("-Z","Y").to_euler()


def camera(name,loc,at,lens):
    d=bpy.data.cameras.new(name)
    d.lens=lens
    d.sensor_fit="HORIZONTAL"
    d.sensor_width=36
    o=bpy.data.objects.new(name,d)
    rig.objects.link(o)
    o.location=loc
    look(o,at)
    return o


def area(name,loc,at,energy,rgb,size,other):
    d=bpy.data.lights.new(name,"AREA")
    d.energy=energy;d.color=rgb;d.shape="RECTANGLE";d.size=size;d.size_y=other
    o=bpy.data.objects.new(name,d);rig.objects.link(o);o.location=loc;look(o,at)
    return o


def studio():
    floor,p=simple("STUDIO · smoked limestone",(.169,.174,.168),.54)
    tex=field(floor,"ShaderNodeTexCoord","Studio floor",(-750,0))
    v=noise(floor,tex.outputs["Object"],1.45,3,.55,.25,"Large soft field",(-550,120))
    color=ramp(floor,v,[(.18,(.144,.149,.144)),(.82,(.198,.202,.19))],"Subtle tonal variation",(-290,130))
    floor.node_tree.links.new(color,p.inputs["Base Color"])
    fine=noise(floor,tex.outputs["Object"],140,2,.53,0,"Micrograin",(-550,-150))
    bump(floor,p,fine,.17,.0006,(-200,-145))
    sweep=[(90,-.001),(-5.4,-.001)]+[
        (-5.4-4.7*math.sin(a*math.pi/48),4.7*(1-math.cos(a*math.pi/48))-.001)
        for a in range(1,25)]+[(-10.1,70)]
    backdrop=mesh("Studio sweep",[(x,y,z) for x,z in sweep for y in (-88,88)],
                  [(2*i,2*i+1,2*i+3,2*i+2) for i in range(len(sweep)-1)],floor,rig)
    for f in backdrop.data.polygons:f.use_smooth=True
    area("A · daylight through tall bay",(3.6,-4.0,6.4),(0,0,.6),760,(1,.933,.832),5.4,3.6)
    area("B · soft neutral fill",(3.4,4.6,3.6),(0,0,.5),355,(.80,.89,1),4.6,4.0)
    area("C · fine warm edge",(-3.0,1.7,4.3),(0,.7,.7),620,(1,.857,.69),5.4,1.6)
    area("D · staff bounce",(-3.9,-3.4,2.8),(0,0,.7),175,(.87,.92,1),3.3,3.4)
    area("E · lobby clerestory",(1.2,.6,5.5),(0,.1,.8),640,(1,.90,.755),2.1,6.8)
    scene.world=bpy.data.worlds.new("Studio · ambient")
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.47,.50,.54,1)
    bg.inputs["Strength"].default_value=.32


def render_config():
    scene.render.engine="CYCLES"
    prefs=bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX","CUDA","HIP","METAL"):
        try:
            prefs.compute_device_type=backend
            devices=prefs.get_devices_for_type(backend)
            if any(d.type==backend for d in devices):
                for d in devices:d.use=(d.type==backend)
                scene.cycles.device="GPU"
                break
        except (TypeError,RuntimeError):
            pass
    scene.cycles.samples=56
    scene.cycles.use_denoising=True
    scene.cycles.adaptive_threshold=.025
    scene.cycles.max_bounces=7
    scene.render.threads_mode="AUTO"
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.view_settings.view_transform="AgX"


def setup_view():
    # Open in a freely orbitable, material-coloured view, without studio rig overlays.
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=="VIEW_3D":
                s=a.spaces.active
                s.overlay.show_overlays=False
                s.shading.type="SOLID"
                s.shading.light="STUDIO"
                s.shading.studio_light="paint.sl"
                s.shading.color_type="MATERIAL"
                s.shading.show_shadows=True
                s.shading.show_cavity=True
                s.shading.cavity_type="WORLD"
                s.shading.cavity_ridge_factor=1.0
                s.shading.cavity_valley_factor=.8
                s.shading.type="MATERIAL"
                s.shading.studio_light="studio.exr"
                s.shading.studiolight_rotate_z=math.radians(28)
                s.clip_start=.01
                s.region_3d.view_rotation=hero.rotation_euler.to_quaternion()
                s.region_3d.view_location=(0,0,.58)
                s.region_3d.view_distance=7.4
                s.region_3d.view_perspective="PERSP"
                s.lens=49
    for o in rig.objects:o.hide_set(True)  # local viewport only; cameras/lights render
    bpy.context.view_layer.objects.active=asset.objects.get("03 · Raking shoulder.C")


def audit():
    bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get()
    lo=Vector((100,100,100));hi=-lo;tris=0
    for o in asset.objects:
        ev=o.evaluated_get(deps);me=ev.to_mesh()
        me.calc_loop_triangles()
        tris+=len(me.loop_triangles)
        for v in me.vertices:
            for i,c in enumerate(ev.matrix_world@v.co):
                lo[i]=min(lo[i],c);hi[i]=max(hi[i],c)
        ev.to_mesh_clear()
    print("Evaluated asset:",len(asset.objects),"parts;",tris,"triangles;",tuple(lo),tuple(hi))
    assert -.001<lo.z<.001 and 1.175<hi.z<1.185 and 5.49<hi.y-lo.y<5.54
    return [round(v,4) for v in hi-lo]


def manifest(dims):
    matlist=[ivory,metal,shadow,lining,workmat,wood]
    info={"asset_id":ID,"kind":"street_prop","title":"杭州中心南办公入口 · 接待台（独立评样）","status":"wip",
          "source":{"blend_file":ID+".blend","collection":asset.name,"generator":"Tools/blender/make_center_reception_sample.py","parameters":{}},
          "provenance":[{"type":"photo","source":REFERENCE,"date":"2024-01","license":"仅实景研究，照片未用作模型贴图",
                        "notes":"博度景观 / 岸木摄影，030 办公区入口，原图 1700×1275。"},
                        {"type":"photo","source":"Data/City/raw/research/wulin_details/center_south_office_030_photo_fit.json",
                         "date":"2026-11-24","license":"项目内测读","notes":"用原片登记的水平镜头和门柱基准约束接待台画面中的折线、收脚与亮面。"},
                        {"type":"inferred","source":"Blender sample / staff side","date":"2026-11-24","license":"项目自建",
                         "notes":"右端遮挡、进深、石材具体种类及纹理、内侧工作台与柜体均属近景样件推定；只有一个实拍方位。"}],
          "dimensions_m":{"east":dims[0],"north":dims[1],"up":dims[2],"basis":"photo",
                          "evidence":"030 相机眼高与可见落脚线限制尺度；模型约 5.5 m 长，深度及遮挡端长度为推定，非实测。"},
          "origin":{"rule":"base_center","notes":"长向居中、Z0 落地；本地 +X 朝访客，+Y 沿台身。"},
          "front_axis":"+X",
          "material_slots":[{"slot":i,"name":m.name,"rgba":list(m.diffuse_color),"ue_material":f"/Game/HZD/Assets/street/{ID}/{m.name}"} for i,m in enumerate(matlist)],
          "export":{"format":"FBX","preset":"static_mesh_meters","file":f"Art/Exports/street/{ID}/{ID}.fbx","lod":"LOD0","collision":"none"},
          "ue":{"content_path":f"/Game/HZD/Assets/street/{ID}","asset_name":"SM_Prop_CenterSouthReception","nanite":False},"entity_ids":[]}
    (SRC/"asset.json").write_text(json.dumps(info,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    # Match the per-mesh slot order to the declared asset slots.
    for o in asset.objects:
        me=o.data;assigned=me.materials[0]
        me.materials.clear()
        for m in matlist:me.materials.append(m)
        for f in me.polygons:f.material_index=matlist.index(assigned)


def frame(cam,width,height):
    scene.camera=cam
    scene.render.resolution_x=width;scene.render.resolution_y=height
    bpy.context.view_layer.update()


def shot(cam,w,h,filename):
    frame(cam,w,h)
    scene.render.filepath=str(REVIEW/filename)
    bpy.ops.render.render(write_still=True)


def build():
    global scene,asset,rig,ivory,metal,shadow,lining,workmat,wood,hero
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.name="030 · Reception study"
    scene.unit_settings.system="METRIC"
    asset=collection("EXPORT_"+ID)
    rig=collection("STUDIO · render cameras and illumination")
    ivory=stone()
    metal,_=simple("SatinPewter",(.245,.223,.177),.39,.72)
    shadow,_=simple("DarkRebate",(.045,.041,.036),.53,.12)
    lining,_=simple("SatinLining",(.48,.444,.372),.45)
    workmat,_=simple("StaffSolidSurface",(.555,.52,.453),.36)
    wood,p=simple("StaffAsh",(.29,.212,.135),.43)
    tex=field(wood,"ShaderNodeTexCoord","Metre-space",(-730,0))
    mp=field(wood,"ShaderNodeVectorMath","Straight vertical grain",(-530,0))
    mp.operation="MULTIPLY";mp.inputs[1].default_value=(5,52,1.7)
    wood.node_tree.links.new(tex.outputs["Object"],mp.inputs[0])
    grain=noise(wood,mp.outputs[0],2.8,2,.53,.36,"Close-grain ash",(-320,0))
    tone=ramp(wood,grain,[(.20,(.243,.174,.105)),(.80,(.357,.267,.178))],"Low contrast",(-100,0))
    wood.node_tree.links.new(tone,p.inputs["Base Color"])
    make_desk()
    SRC.mkdir(parents=True,exist_ok=True)
    REVIEW.mkdir(parents=True,exist_ok=True)
    dims=audit()
    manifest(dims)
    studio()
    hero=camera("01 · Guest / arrival",(7.8,-5.1,2.67),(0,-.03,.59),52)
    rear=camera("02 · Staff / construction",(-7.6,4.4,2.84),(-.02,0,.58),49)
    detail=camera("03 · Fold / left end",(3.19,-3.94,1.53),(.18,-1.69,.59),49)
    cx,cy=480,720*.7673
    f=480/math.tan(math.radians(39))
    u0,v0,u1,v1=484,527,630,581
    k=u1-u0
    photo=camera("04 · 030 east door / registered crop",(34.75,-4.63,1.08),(0,-4.63,1.08),36*f/k)
    photo.data.shift_x=((u0+u1)/2-cx)/k
    photo.data.shift_y=(cy-(v0+v1)/2)/k
    scene["reference"]="PLand / 岸木摄影 · 030 · 访客面与左端可见；右端和内侧推定。"
    notes=bpy.data.texts.new("读我 · 030依据与打开方式")
    notes.write("杭州中心 / 南办公入口接待台　|　单件评样\n\n"
                "打开为自由旋转视图。小键盘 0 切换访客面相机；F12 可渲染当前相机。\n"
                "EXPORT 集合是可编辑的模型，STUDIO 集合只供评图。\n\n"
                "030 实景：水平长折线、左端斜切、下收台脚、浅暖色外观。右端被人遮挡。\n"
                "几何假设：眼高 1.08m；距台身约 34.75m。折线高约 0.75m，工作台面亦约 0.75m。\n"
                "右端延伸、台体进深、板材品种、分缝、柜体、线孔为本次近看推定。"
                "025 无法作为台身的第二实拍机位。\n\n"
                "实拍出处："+REFERENCE+"\n")
    render_config()
    frame(photo,k*6,(v1-v0)*6)
    for name,p,uv in (("左端折点",(.42,-2.76,.746),(512,558.3)),("左端台脚",(.19,-2.108,0),(523,571)),
                        ("左侧上缘",(.024,-2.55,1.18),(515.5,550.6))):
        q=world_to_camera_view(scene,photo,Vector(p))
        su=u0+q.x*k;sv=v0+(1-q.y)*(v1-v0)
        print("030 control",name,"photo",uv,"Blender",round(su,2),round(sv,2))
        assert abs(su-uv[0])<2 and abs(sv-uv[1])<2
    frame(hero,1680,960)
    setup_view()
    scene.render.filepath="//"+ID+"_render.png"
    bpy.context.preferences.filepaths.save_version=0
    shot(hero,1680,960,"01_guest.png")
    shot(rear,1440,830,"02_staff.png")
    shot(detail,1200,810,"03_fold.png")
    scene.cycles.samples=40
    shot(photo,k*6,(v1-v0)*6,"04_registered.png")
    # Keep the product plate at hand even if the .blend is moved by itself.
    preview=bpy.data.images.load(str(REVIEW/"01_guest.png"))
    preview.name="访客侧 · Blender 渲染"
    preview.pack()
    preview.use_fake_user=True
    ws=bpy.data.workspaces.get("Rendering")
    if ws:
        ws.name="效果图"
        for screen in ws.screens:
            for area_ in screen.areas:
                if area_.type=="IMAGE_EDITOR":
                    area_.spaces.active.image=preview
    scene.cycles.samples=56
    frame(hero,1680,960)
    scene.render.filepath="//"+ID+"_render.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC/(ID+".blend")),compress=True)


if __name__=="__main__":
    build()
