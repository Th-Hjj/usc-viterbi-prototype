"""Build the non-vegetation continuation as an editable, independent Blender district."""
import sys,os,traceback
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_finish.common import *
from wulin_finish import below_grade as ug,architecture as arch,ground,features,close_pass
from mathutils.bvhtree import BVHTree

def environment(sc,c):
    sc.world=bpy.data.worlds.new('武林 · 日光／雨夜');nt=sc.world.node_tree
    if not nt:sc.world.use_nodes=True;nt=sc.world.node_tree
    bg=nt.nodes.get('Background')
    # Studio world for reflections, plain sky for rays that leave the modelled district.
    path=Path(bpy.utils.system_resource('DATAFILES'))/'studiolights/world/city.exr'
    if not path.exists():path=Path(bpy.utils.system_resource('DATAFILES'))/'studiolights/world/studio.exr'
    if path.exists():
        im=bpy.data.images.load(str(path));im.pack()
        en=nt.nodes.new('ShaderNodeTexEnvironment');en.image=im;nt.links.new(en.outputs[0],bg.inputs[0])
    features.keyed(bg.inputs[1],[(1,.48),(48,.48),(72,.115),(96,.075),(240,.075)])
    sky=nt.nodes.new('ShaderNodeBackground')
    features.keyed(sky.inputs[0],[(1,(.44,.65,.93,1)),(48,(.44,.65,.93,1)),(72,(.075,.104,.17,1)),(96,(.027,.049,.102,1)),(240,(.027,.049,.102,1))])
    mix=nt.nodes.new('ShaderNodeMixShader');r=nt.nodes.new('ShaderNodeLightPath');nt.links.new(r.outputs['Is Camera Ray'],mix.inputs[0]);nt.links.new(bg.outputs[0],mix.inputs[1]);nt.links.new(sky.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],next(n for n in nt.nodes if n.type=='OUTPUT_WORLD').inputs[0])
    d=bpy.data.lights.new('武林 · low southwest sun','SUN');d.angle=math.radians(17);d.color=(1,.91,.81)
    sun=bpy.data.objects.new(d.name,d);c.objects.link(sun);sun.rotation_euler=(math.radians(26),math.radians(-34),-.47)
    for f,v in ((1,2.5),(48,2.5),(72,.18),(96,.09),(240,.09)):
        d.energy=v;d.keyframe_insert(data_path='energy',frame=f)
    from make_center_reception_sample import render_config
    import make_center_reception_sample as cfg
    cfg.scene=sc;render_config()
    sc.cycles.samples=32;sc.cycles.adaptive_threshold=.05;sc.cycles.max_bounces=6
    sc.render.fps=24;sc.frame_end=255
    for f,t in [(1,'晴天下午'),(72,'雨夜灯面'),(96,'蓝青'),(144,'暖金'),(192,'紫色'),(213,'展馆节展投影示意'),(240,'蓝青返场'),(255,'坤和 · 历史灯组对照')]:sc.timeline_markers.new(t,frame=f)
def run():
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;sc.name='武林 · 非植被细部'
    sc.unit_settings.system='METRIC';OUT.mkdir(parents=True,exist_ok=True);VIEWS.mkdir(parents=True,exist_ok=True)
    data=read('Data/City/build/wulin/blockout.json');pp=read('Data/City/normalized/wulin/placements.json')
    g=coll('01 · 地面与硬铺');cL=coll('02 · 十一件地标');cU=coll('03 · 地下空间');cH=coll('04 · 门厅、银像和店窗');cS=coll('05 · 街具与天桥');cF=coll('06 · 建筑与水景细部');rig=coll('07 · 镜头与光')
    report={'file':'wulin_detail_review.blend','basis':'Blender 米制场景；原有单件只读追加。','apertures':{},'supports':[],'display_bays':{},'photos':{},'renders':[]}
    shapes=[];probes={};land={};assets={};u_assets={};u_mats=ug.finishes()
    features.emission(u_mats['l'],.035,.77,1.85,(1,.71,.39))
    signalset=[(89.96,235.76),(-125.83,211.19),(321.76,315.27),(115.04,-82.33),(-87.20,-74.78),(317.55,-96.62),(-97.44,47.27),(307.87,53.43),(323.69,264.86)]
    base={'street_lights':'street_lamp','plaza_lamps':'plaza_lamp','bus_shelters':'bus_shelter','bus_stop_signs':'bus_stop_sign','bins':'bin_double','signals':'traffic_signal','bollards':'bollard','benches':'bench'}
    lamps=read(REF/'wulin_details/ring_lamps_and_route31_sightline.json')['ring_lights']['points']
    signal_objs=[];counts={}
    for key,rows in data['props'].items():
        if key in base:mp='Art/Source/street/prop_'+base[key]+'/asset.json'
        elif key.startswith(('str_','lm_','prop_')):mp=data['prop_assets'][key]
        else:continue
        if not rows:continue
        a,lib=library(key,mp);id=a['asset_id'];assets[id]=a;counts[id]=len(rows)
        if id.startswith('str_'):
            for ob in lib.objects:
                for s,m in zip(a['material_slots'],ob.data.materials):
                    if s['name'] in ('ClearRoof','ShelterGlass','GlassRim','BridgeGlass','SideGlass','RoofGlass') or ('glass' in s['name'].lower() and ('footbridge' in id or 'atrium' in id)):
                        clear(m,.14)
        c=cL if id.startswith('lm_') else cU if id.startswith('str_') and 'footbridge' not in id else cS
        for i,row in enumerate(rows):
            x,y,h=row[:3];scale=row[3] if len(row)>3 and isinstance(row[3],(int,float)) else 1;z=row[4] if len(row)>4 and isinstance(row[4],(int,float)) else 0
            if id=='prop_huanbei_double_arm_lamp':
                r=min(lamps,key=lambda q:math.dist((x,y),q['on_blockout_island_xyz_m'][:2]));x,y,z=r['real_estimated_xyz_m']
            M=xf(x,y,h,scale);M.translation.z=z
            obs=place(lib,c,M,f'{id}.{i+1:02}');o=obs[0]
            if id.startswith('lm_'):land[id]=o
            if c==cU:u_assets[id]=(a,o,M)
            if key in ('signals','bollards') and min(math.dist((x,y),p) for p in signalset)<.08:signal_objs.append(o)
    bpy.context.view_layer.update()
    _,desk=library('desk','Art/Source/street/prop_center_south_reception/asset.json')
    T,D,bk=arch.lobby(land['lm_hangzhou_center'],cH,desk)
    report['lobby']={'backing_faces_opened':bk,'desk_centre':list(D.translation),'source':'center_south_office_030_photo_fit.json'}
    arch.sculpture(cH)
    for id,tag,aim,key in [('lm_hangzhou_tower_a','A',(1,0),'retail_footprint'),('lm_hangzhou_grand_hotel','百货',(0,1),'retail_base')]:
        p=assets[id]['source']['parameters'];pt=next(q for q in p['parts'] if q['id']==key)
        report['display_bays'][tag]=arch.display(tag,land[id],pt,cH,p['anchor'],aim,None)
    report['tower_fit']=arch.tower_fit(land['lm_hangzhou_center'],assets['lm_hangzhou_center']['source']['parameters']['parts'])
    report['permanent_edges']=close_pass.skylines(land,assets)
    print('STAGE I · lobby and storefronts complete',flush=True)
    for id,(a,o,M) in u_assets.items():
        paths,checks=ug.build(id,a['source']['parameters'],o,M,cU,u_mats);shapes+=paths;probes[id]=checks
        report['apertures'][id]={'plan_area_m2':round(sum(abs(ground.area(p)) for p in paths),2),'probes':[]}
        if id=='str_metro_a':
            # Only the subterranean stair lane is opened; the separate lift retains its floor.
            volume_cut(land['lm_hangzhou_center'],M,[(-12,-2.54),(-1.53,1.53),(-.10,3.30)],{'retail_ground','RaisedEntryPlinth','TallPortalMullion'})
    civil=ground.civil(g);soilobjs,matcounts=ground.build(data,shapes+civil,g,pp['ground'])
    report['ground_faces_by_material']=matcounts
    print('STAGE II · cut ground and fifteen entrances',flush=True)
    features.finish_facades(land,assets,cF);features.fountain(land['lm_wulin_fountain'],cF)
    close_pass.fittings(land,assets,cS,cF);close_pass.jets_and_wash(cF)
    # Weather-dependent roughness is local to the actual ground/roof materials.
    for name in ('Street · grey setts','BlkCarriageway · B','UG · flamed granite','UG · gallery floor','Civil · lane restoration'):
        m=bpy.data.materials.get(name)
        if m:
            p=shader(m);r=p.inputs['Roughness'].default_value
            features.keyed(p.inputs['Roughness'],[(1,r),(48,r),(72,.21),(96,.34),(240,.34)])
    environment(sc,rig);sc.frame_set(1);bpy.context.view_layer.update()
    deps=bpy.context.evaluated_depsgraph_get();terrain_bvh={k:BVHTree.FromObject(v,deps) for k,v in soilobjs.items() if k in ('block','sidewalk','carriageway','cycle')}
    for o in signal_objs:
        x,y=o.location[:2];hits=[(h[0].z,k) for k,bvh in terrain_bvh.items() if (h:=bvh.ray_cast((x,y,.5),(0,0,-1),1.2))[0] is not None]
        if hits:
            z,k=max(hits);o.location.z=z;report['supports'].append([o.name,round(x,3),round(y,3),round(z,3),k])
    assert len(report['supports'])==9,report['supports']
    report['base_instances']=counts
    bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get()
    report['bridge_thresholds']=close_pass.bridge_check(sc,deps,cS)
    for id,checks in probes.items():
        for (x,y),expected in checks:
            cap=[k for k,tree in terrain_bvh.items() if tree.ray_cast((x,y,.28),(0,0,-1),.65)[0] is not None]
            hit,pos,_,_,obj,_=sc.ray_cast(deps,Vector((x,y,.015)),Vector((0,0,-1)),distance=12)
            item={'xy':[round(x,3),round(y,3)],'z':round(pos.z,3) if hit else None,'first_mesh':obj.name if hit else None,'blocking_ground':cap,'control_z':expected}
            report['apertures'][id]['probes'].append(item)
            if cap or not hit or pos.z>-.18:raise ValueError((id,item))
            if expected is not None and abs(pos.z-expected)>.28:raise ValueError(('height',id,item))
    cameras={}
    def cam(id,pt,target,lens=36):
        o=camera(id,rig,pt,target,lens);cameras[id]=o;return o
    cam('01 门厅 · 访客视角',wp(T,(-.8,4.70,1.68)),wp(T,(3.85,12.8,1.5)),27)
    ph=cam('02 门厅 · 030 原片',(238.916,70.849,1.08),wp(T,(.60,8,1.08)),36/(2*math.tan(math.radians(39))))
    ph.rotation_euler=(Vector((-.099504,.995037,0)).to_track_quat('-Z','Y')).to_euler()
    ph.data.shift_y=(.7673-.5)*720/960
    cam('03 商城 · 北梯望向 B1',(67.45,24.75,1.72),(62.9,4.98,-4.9),22)
    cam('04 花园 · 三级平台',(61.9,-56.65,4.45),(39.3,-51.9,-2.70),27)
    cam('05 西车库 · 顺坡',(-76.1,39.2,2.25),(-74.5,7.1,-2.2),27)
    cam('06 银像 · 斜侧',(112.4,242.4,3.5),(130.9,230.8,3.5),50)
    cam('07 国大 · 媒体墙',(-.5,-86,5),(-54,-140,35),24)
    cam('08 百货 · 转角',(-4,-80.0,3.5),(54,-142,21),32)
    cam('09 喷泉 · 南轴',(-3,-47.5,2.5),(-1,2.8,5.8),34)
    cam('10 总览 · 武林广场',(375,-485,306),(-12,18,23),33)
    cam('11 展馆 · 正面',(-5,69,3.1),(-5,151,13),37)
    cam('12 剧院 · 前廊',(-68,-41,5.3),(-150,-5,12),34)
    cam('13 恒隆 · 露台',(84,-101,48),(173,-171,45),28)
    cam('14 坤和 · 南立面',(-104,213,8.6),(-168,294,61),27)
    cam('15 浙江酒店 · 门廊',(-1,-294,5),(-43,-264,13),32)
    # Use the actual storefront axes for close-up viewpoints.
    for key,tag in [('A','16 大厦A · 橱窗'),('百货','17 百货 · 橱窗')]:
        vitrines=[o for o in cH.objects if o.name.startswith(key+' · 橱窗')]
        ob=vitrines[len(vitrines)//2];M=ob.matrix_world
        cam(tag,wp(M,(-2.85,-6.1,1.64) if key=='A' else (-1.06,-2.72,1.51)),wp(M,(0,.57,1.81)),35 if key=='A' else 26)
    for label,prefix,offset,tgt in [('18 剧院 · 黄单车','prop_theatre_bicycle.',(2.3,-3.2,1.56),(-.02,0,.58)),
                                    ('19 体育场路 · 圆章栏','prop_tiyuchang_median_rail.',(3.4,-2.3,1.16),(0,0,.46)),
                                    ('20 体育场路 · 折头栏','prop_tiyuchang_verge_rail.',(2.9,-2.2,1.09),(0,0,.49))]:
        mob=next(o for o in cS.objects if o.name.startswith(prefix));M=mob.matrix_world;cam(label,wp(M,offset),wp(M,tgt),44)
    cam('21 场地 · 国大圆形拼花',(-20,-121,12),(-36,-132,.0),40)
    G=read(REF/'wulin_details/garden_stairs_two_cameras_2023.json')['night']['camera_xyz_heading_pitch_roll_hfov']
    hd,pi=map(math.radians,G[3:5]);d=Vector((math.sin(hd)*math.cos(pi),math.cos(hd)*math.cos(pi),math.sin(pi)))
    gc=cam('22 下沉花园 · 夜景登记位',G[:3],Vector(G[:3])+d,36/(2*math.tan(math.radians(G[6]/2))))
    gc.rotation_euler.rotate_axis('Z',math.radians(-G[5]))
    for i,(id,(a,o,M)) in enumerate(u_assets.items()):
        p=a['source']['parameters']
        if p.get('mode')=='municipal' or id.startswith('str_metro'):
            if id in ('str_metro_b','str_metro_e'):
                cam('口部 · '+id,wp(M,(-1.30,-.70,2.13)),wp(M,(-8.1,.16,-1.63)),20)
            else:cam('口部 · '+id,wp(M,(3.35,-.5,1.56)),wp(M,(-5.1,.04,-.68)),21)
        elif p.get('mode') in ('shaft','lightwell'):
            length=p['length_m'];cam('口部 · '+id,wp(M,(-length*.64,-p['width_m']*.28,4.35)),wp(M,(length*.08,0,-2.92)),25)
        elif id=='str_garage_east':
            cam('口部 · '+id,wp(M,(-4.9,1.68,2.65)),wp(M,(22,-.6,-2.40)),26)
    # Source-to-image test for the desk. Ignore actual panes, never walls, in this material-aware ray.
    photo_obj=next(o for o in cH.objects if o.name.startswith('030 接待台') and 'Lower cantilever.C' in o.name)
    for name,pt in [('upper',(.39,-.50,.94)),('lower',(.53,.47,.53))]:
        A=ph.location.copy();E=D@Vector(pt);ray=(E-A).normalized();found=[]
        for _ in range(40):
            hit,pos,_,idx,ob,_=sc.ray_cast(deps,A,ray,distance=48)
            if not hit:break
            me=ob.evaluated_get(deps).data
            mat=me.materials[me.polygons[idx].material_index].name if me.materials and 0<=idx<len(me.polygons) else ''
            found.append([ob.name,mat]);A=pos+ray*.009
            if '接待台' in ob.name or 'Glass' not in mat:break
        report['photos']['desk_line_'+name]=found
    report['photo_limits']=[
        '三张街具只缺独立第二实拍，已有模型、款式与已确认摆放沿用；本次渲染不作为补拍。',
        '两车坡纵断、地铁/通道首跑及小井深度、花园局部极短的梯段水平投影均为照片或建模估算。',
        '国大北缘按八层图重测，浙江酒店按2016近侧肩线微调；两者绝对套合、浙江酒店北端及坤和正轴两翼仍不确定。展馆背侧及剧院机电内构为推定。',
        '桥下现场净高、站号/箱位、地图登记、UE天气组件/碰撞/骑行和第二实拍验收不在本Blender文件内。']
    txt=bpy.data.texts.new('交付说明 · 现场与推定')
    txt.write('武林 · 非植被续作\n01—07 集合按部位组织；镜头目录可在 Outliner 选择。\n'
              '帧1 晴天；72 雨夜材质；96 青蓝／144 暖金／192 紫色。未还原节目的实际时间表。\n\n'+
              '\n'.join(report['photo_limits'])+'\n\n'+json.dumps(report,ensure_ascii=False,indent=2))
    sc.camera=cameras['01 门厅 · 访客视角'];sc.frame_set(1)
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=='VIEW_3D':
                s=a.spaces.active;s.overlay.show_overlays=False;s.clip_end=2500;s.shading.color_type='MATERIAL'
                s.region_3d.view_rotation=sc.camera.rotation_euler.to_quaternion();s.region_3d.view_location=wp(T,(4,12,1.3));s.region_3d.view_distance=9
                s.region_3d.view_perspective='CAMERA'
    sc.render.resolution_x=1400;sc.render.resolution_y=840;sc.render.filepath='//wulin_review.png'
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'wulin_detail_review.blend'),compress=True)
    (VIEWS/'checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('STAGE III · geometry and ray checks saved',flush=True)
    return sc,cameras

if __name__=='__main__':run()
