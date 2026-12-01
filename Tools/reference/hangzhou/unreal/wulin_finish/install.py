"""Install/replay the approved Wulin additions on the existing actors in the actual district."""
import unreal,json,math,hashlib,sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));sys.path.insert(0,str(ROOT/'Tools/unreal'))
SPEC=ROOT/'Data/City/overrides/wulin/detail_finish.json'
REPORT=ROOT/'Game/Saved/Setup/WulinFinish';REPORT.mkdir(parents=True,exist_ok=True)
FOLDER='/Game/HZD/Assets/blockout/wulin_detail_review';MAT='/Game/HZD/Materials/WulinDetail'
MAP='/Game/HZD/Maps/L_Wulin_Blockout'
EL=unreal.EditorAssetLibrary;ED=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);MS=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def world():return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
def dirty():
    u=unreal.EditorLoadingAndSavingUtils
    return list(u.get_dirty_content_packages())+list(u.get_dirty_map_packages())
def context():
    assert Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.get_project_file_path())).resolve()==(ROOT/'Game/HangzhouDelivery.uproject').resolve()
    assert world().get_path_name().split('.')[0]==MAP and not unreal.EditorLevelLibrary.get_pie_worlds(False)
def registry():
    d={}
    for a in ED.get_all_level_actors():
        n=a.get_actor_label()
        if n in d and (n.startswith(('props_','wf_')) or n=='blk_wulin'):raise RuntimeError(('duplicate',n))
        d[n]=a
    return d
def meshname(k):return 'SM_WF_'+k+{'blk_wulin':'_Court030','lm_guoda_city_plaza':'_NorthReturn'}.get(k,'')
def path(k):return FOLDER+'/'+meshname(k)
def label(k,a):return 'props_'+k if a['mode']=='field' else 'blk_wulin' if a['mode']=='ground' else 'blockout_far_ground' if a['mode']=='far' else 'wf_'+k
def transform(t):
    x,y,z=t['xyz'];return unreal.Transform(unreal.Vector(100*x,-100*y,100*z),unreal.Rotator(roll=0,pitch=0,yaw=t['yaw']),unreal.Vector(*t.get('scale',[1,1,1])))
def tup(t):
    v=t.translation;r=t.rotation.rotator();s=t.scale3d
    return dict(xyz=[round(v.x/100,5),round(-v.y/100,5),round(v.z/100,5)],yaw=round(r.yaw,4),scale=[round(a,5) for a in (s.x,s.y,s.z)])
def err(a,b):
    return [math.dist(a['xyz'],b['xyz']),abs((a['yaw']-b['yaw']+180)%360-180),max(abs(x-y) for x,y in zip(a['scale'],b['scale']))]
def component(a):return a.get_component_by_class(unreal.StaticMeshComponent)
def snapshot(spec):
    f=REPORT/'baseline.json'
    if f.exists():
        anchor=SPEC.with_name('finish_install_basis.json')
        if not anchor.exists():archive_basis()
        return {'baseline':str(f),'already_recorded':True}
    anchor=SPEC.with_name('finish_install_basis.json')
    if anchor.is_file():
        compact=read(anchor);records={}
        for n,row in compact['actors'].items():
            records[n]={'mesh':row['mesh'],'slots':row['slots'],'transforms':[{'xyz':t[:3],'yaw':t[3],'scale':t[4:]} for t in row['poses']]}
        write(f,dict(world=MAP,actors=records,initial_weather=compact['initial_weather']))
        return {'baseline':str(f),'recovered_from':str(anchor)}
    actors=registry();records={}
    for n,a in actors.items():
        if not(n.startswith('props_') or n in ('blk_wulin','blockout_far_ground')):continue
        c=component(a)
        if not c or not c.static_mesh:continue
        rows=[tup(c.get_instance_transform(i,world_space=True)) for i in range(c.get_instance_count())] if isinstance(c,unreal.InstancedStaticMeshComponent) else [tup(a.get_actor_transform())]
        records[n]=dict(mesh=c.static_mesh.get_path_name().split('.')[0],transforms=rows,slots={str(s):c.get_material(i).get_path_name().split('.')[0] if c.get_material(i) else None for i,s in enumerate(c.get_material_slot_names())},package=a.get_package().get_name())
    assert not any(v['mesh'].startswith(FOLDER) for v in records.values()),'Baseline must predate integration'
    absent=[k for k,v in spec['reused_fields'].items() if 'props_'+k not in records or len(records['props_'+k]['transforms'])!=len(v)]
    assert not absent,absent
    assert not dirty(),[p.get_name() for p in dirty()]
    write(f,dict(world=MAP,actors=records,initial_weather=str(actors['weather_director'].get_editor_property('initial_preset'))))
    return {'fields_and_grounds':len(records),'clean':True}
def archive_basis():
    q=read(REPORT/'baseline.json');data={'world':q['world'],'initial_weather':q['initial_weather'],'basis':'pre-install live component transforms and material bindings','actors':{}}
    for n,v in q['actors'].items():data['actors'][n]={'mesh':v['mesh'],'slots':v['slots'],'poses':[[*t['xyz'],t['yaw'],*t['scale']] for t in v['transforms']]}
    dest=SPEC.with_name('finish_install_basis.json')
    if dest.is_file():assert read(dest)==data
    else:dest.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    return len(data['actors'])
def import_one(k,a):
    import import_asset
    dest=path(k);fbx=ROOT/a['file']
    assert hashlib.sha256(fbx.read_bytes()).hexdigest()==a['sha256']
    pipe=import_asset.make_pipeline({'ue':{'asset_name':meshname(k),'nanite':False}})
    pipe.material_pipeline.import_materials=False;pipe.material_pipeline.create_new_materials=False
    pipe.material_pipeline.texture_pipeline.import_textures=False
    pars=unreal.ImportAssetParameters();pars.is_automated=True;pars.replace_existing=True;pars.destination_name=meshname(k)
    pars.override_pipelines=[unreal.SoftObjectPath(pipe.get_path_name())]
    mgr=unreal.InterchangeManager.get_interchange_manager_scripted()
    current=EL.load_asset(dest) if EL.does_asset_exist(dest) else None
    if current and current.get_num_sections(0)>0 and current.get_bounds().sphere_radius>1 and EL.get_metadata_tag(current,'WF.SourceSHA256')==a['sha256'] and {str(s.material_slot_name).removeprefix('FBX_SLOT_') for s in current.static_materials}=={s['slot'] for s in a['slots']}:return 'unchanged'
    if current:
        # Keep the FBX namespace on both sides of Interchange's reimport remap. Predeclare
        # genuinely new slots before reimport, including the final old building section.
        slots=list(current.static_materials);names=set()
        for s in slots:
            n='FBX_SLOT_'+str(s.material_slot_name).removeprefix('FBX_SLOT_')
            s.set_editor_property('material_slot_name',n);names.add(n)
        for row in a['slots']:
            n='FBX_SLOT_'+row['slot']
            if n not in names:
                s=unreal.StaticMaterial();s.set_editor_property('material_slot_name',n);slots.append(s)
        current.set_editor_property('static_materials',slots)
        result=mgr.reimport_asset(current,pars)
    else:result=mgr.import_asset(FOLDER,mgr.create_source_data(str(fbx)),pars)
    mesh=EL.load_asset(dest)
    if not mesh or mesh not in result:raise RuntimeError(('no mesh',dest,[str(r) for r in result]))
    slots=[str(s.material_slot_name).removeprefix('FBX_SLOT_') for s in mesh.static_materials];wanted={s['slot'] for s in a['slots']}
    if set(slots)!=wanted:raise RuntimeError((k,slots,sorted(wanted)))
    assert mesh.get_num_sections(0)>0 and mesh.get_bounds().sphere_radius>1,('empty render payload',k)
    EL.set_metadata_tag(mesh,'WF.SourceSHA256',a['sha256']);assert EL.save_loaded_asset(mesh,False)
    return len(slots)
def persist(owned):
    packages=dirty();others=[p.get_name() for p in packages if p.get_name() not in owned]
    wanted=[p for p in packages if p.get_name() in owned]
    if wanted:assert unreal.EditorLoadingAndSavingUtils.save_packages(wanted,True)
    return {'saved':len(wanted),'other_dirty':others}
def _build_light_function(name,code,keys):
    p=MAT+'/'+name;lib=unreal.MaterialEditingLibrary
    m=EL.load_asset(p) if EL.does_asset_exist(p) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,MAT,unreal.Material,unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(m)
    m.set_editor_property('material_domain',unreal.MaterialDomain.MD_LIGHT_FUNCTION)
    mpc=unreal.load_asset('/Game/HZD/Materials/MPC_Weather')
    nodes={}
    for i,k in enumerate(keys):
        e=lib.create_material_expression(m,unreal.MaterialExpressionCollectionParameter,-500,i*90)
        e.set_editor_property('collection',mpc);e.set_editor_property('parameter_name',k)
        nodes[k]=e
    cu=lib.create_material_expression(m,unreal.MaterialExpressionCustom,-220,0)
    cu.set_editor_property('description',name);cu.set_editor_property('code',code)
    cu.set_editor_property('output_type',unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    pins=[]
    for k in keys:
        pin=unreal.CustomInput();pin.set_editor_property('input_name',k);pins.append(pin)
    cu.set_editor_property('inputs',pins)
    for k in keys:assert lib.connect_material_expressions(nodes[k],'',cu,k)
    assert lib.connect_material_property(cu,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.layout_material_expressions(m);lib.recompile_material(m);assert EL.save_loaded_asset(m,False);return m
def night_function():
    return _build_light_function('M_WF_NightWashFunction','return saturate(NightLights)*NightEmissiveScale;',('NightLights','NightEmissiveScale'))
def interior_light_function():
    return _build_light_function('M_WF_InteriorLightFunction','float nl=smoothstep(.10,.85,saturate(NightLights)); float dayS=lerp(1.,.32,saturate(Wetness)); float nightS=.11*NightEmissiveScale; return lerp(dayS,nightS,nl);',('Wetness','NightLights','NightEmissiveScale'))
def metro_light_function():
    return _build_light_function('M_WF_MetroLightFunction','float nl=smoothstep(.10,.85,saturate(NightLights)); float dayS=lerp(1.,.45,saturate(Wetness)); float nightS=lerp(1.25,1.05,saturate(Wetness)); return lerp(dayS,nightS,nl);',('Wetness','NightLights'))
def owned_spawn(actors,n,cls,loc,rot=None):
    a=actors.get(n)
    if a:
        assert isinstance(a,cls) and unreal.Name('HZD.WulinFinish') in a.tags,(n,a)
        return a
    a=ED.spawn_actor_from_class(cls,loc,rot or unreal.Rotator());assert a
    a.set_actor_label(n);a.set_editor_property('tags',[unreal.Name('HZD.Manual'),unreal.Name('HZD.WulinFinish')]);a.set_editor_property('is_spatially_loaded',False)
    a.set_folder_path('HZD/WulinFinish');actors[n]=a;return a
def place(spec):
    actors=registry();baseline=read(REPORT/'baseline.json')['actors'];owned={MAP};log={};altered={};flags={}
    pre={p.get_name() for p in dirty()}
    meshes={k:unreal.load_asset(path(k)) for k in spec['assets']}
    assert all(meshes.values()) and (REPORT/'bindings.json').exists()
    for k,rec in spec['assets'].items():
        nm=label(k,rec);m=meshes[k];mode=rec['mode'];a=actors.get(nm)
        if mode=='new':
            a=owned_spawn(actors,nm,unreal.StaticMeshActor,transform(rec['anchor']).translation)
        else:
            expected=[baseline[nm]['mesh'],path(k),FOLDER+'/SM_WF_'+k]
            glass=actors.get(nm+'_glass')
            has_glass=bool(glass and unreal.Name('HZD.LandmarkGlass') in glass.tags and glass.get_attach_parent_actor()==a)
            if has_glass:
                manifest=read(ROOT/'Art/Source/landmarks'/k/'asset.json')
                source=manifest['ue']['content_path']+'/'+manifest['ue']['asset_name']
                expected.append(source+'_Opaque')
            assert a and component(a).static_mesh.get_path_name().split('.')[0] in expected,('unexpected live mesh',nm)
            if has_glass:
                # This explicit historical replay swaps in the complete WF mesh.
                # Retain the companion so the current placement can restore it.
                cglass=component(glass)
                if cglass.get_instance_count():
                    glass.set_instances(cglass.static_mesh,[])
                    owned.add(glass.get_package().get_name())
        a.modify();c=component(a);c.modify()
        if mode in ('new','far'):
            a.set_actor_transform(transform(rec['anchor']),False,True)
        if c.static_mesh!=m:c.set_static_mesh(m)
        c.set_editor_property('override_materials',[])
        c.set_collision_profile_name('BlockAll')
        if mode=='new':c.set_mobility(unreal.ComponentMobility.STATIC)
        if k=='blk_wulin_far_ring':
            c.set_editor_property('cast_shadow',False)
        if k in ('prop_center_silver_figure','prop_center_south_reception','str_center_office_lobby'):
            flags[nm]=[int(c.get_num_materials()),c.get_collision_profile_name().__str__()]
        owned.add(a.get_package().get_name());log[k]=[nm,len(c.get_material_slot_names())]
    for k,rows in spec['fields'].items():
        a=actors['props_'+k];c=component(a)
        assert c.get_instance_count()==len(rows)
        old=[tup(c.get_instance_transform(i,world_space=True)) for i in range(len(rows))]
        changed=[i for i,t in enumerate(rows) if err(old[i],t)[0]>.003]
        if changed:
            for i in changed:
                assert err(old[i],baseline['props_'+k]['transforms'][i])[0]<.012,(k,i,old[i])
            a.set_instances(c.static_mesh,[transform(r) for r in rows])
            owned.add(a.get_package().get_name())
        altered[k]=changed
    nf=night_function();inf=interior_light_function();mf=metro_light_function()
    for r in spec['lights']:
        name='wf_'+r['id'];x,y,z=r['xyz'];dx,dy,dz=r['direction'];pos=unreal.Vector(x*100,-y*100,z*100)
        rot=unreal.Rotator(roll=0,pitch=math.degrees(math.atan2(dz,math.hypot(dx,dy))),yaw=math.degrees(math.atan2(-dy,dx)))
        a=owned_spawn(actors,name,unreal.RectLight,pos,rot);a.modify();c=a.get_component_by_class(unreal.RectLightComponent);c.modify();c.set_mobility(unreal.ComponentMobility.MOVABLE)
        a.set_actor_location_and_rotation(pos,rot,False,True)
        c.set_editor_property('intensity_units',unreal.LightUnits.LUMENS);c.set_intensity(max(18,r['watts'])*62.)
        c.set_light_color(unreal.LinearColor(*r['color'],1))
        c.set_editor_property('source_width',max(8,r['width']*100));c.set_editor_property('source_height',max(8,r['height']*100))
        exterior=r['name'].startswith(('池中上照','檐下柱洗'));lobby=r['name'].startswith('030');metro=r['name'].startswith(('str_metro','str_pedestrian'))
        if r['name'].startswith('池中上照'):c.set_intensity(max(18,r['watts'])*8.)
        c.set_attenuation_radius(1500 if exterior else 900 if lobby else 620 if metro else 490)
        c.set_cast_shadows(True);c.set_volumetric_scattering_intensity(.12)
        c.set_light_function_material(nf if exterior else mf if metro else inf)
        owned.add(a.get_package().get_name())
    owned.update(p.get_name() for p in dirty() if p.get_name() not in pre and p.get_name().startswith('/Game/__ExternalObjects__/HZD/Maps/L_Wulin_Blockout/'))
    save=persist(owned);write(REPORT/('replay_install.json' if (REPORT/'install.json').exists() else 'install.json'),dict(meshes=log,updated_indices=altered,light_count=len(spec['lights']),save=save,new_component_checks=flags))
    assert not save['other_dirty'],save
    return {'mesh_groups':len(log),'updated_field_indices':altered,'lights':len(spec['lights']),'save':save}
def weather(name):
    # Do not rebuild the rig or change the runtime preset list during photographic review.
    p=ROOT/'Tools/unreal/setup_weather.py';scope={'__file__':str(p),'__name__':'wulin_finish_weather'}
    exec(compile(p.read_text(encoding='utf8').rsplit('RESULT = main()',1)[0],str(p),'exec'),scope)
    result=scope['apply_preset'](name)
    if name=='clear_afternoon':
        scope['save']()
    return result
def main(command,*args):
    context();spec=read(SPEC)
    if command=='snapshot':return snapshot(spec)
    if command=='archive_basis':return archive_basis()
    if command=='present':
        v=next(v for p in (ROOT/'Data/City/views/wulin').glob('*.json') for v in read(p)['views'] if v['id']=='wulin.mall-walk.frame-240')
        l=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);key=l.get_active_viewport_config_key();x,y,z=v['xyz']
        ED.set_selected_level_actors([])
        l.editor_set_game_view(True,key);l.set_level_viewport_fov(v['fov_deg'],key)
        l.set_level_viewport_camera_info(unreal.Vector(x*100,-y*100,z*100),unreal.Rotator(roll=v.get('roll_deg',0),pitch=v['pitch_deg'],yaw=v['heading_deg']-90),key)
        l.editor_invalidate_viewports();return v['id']
    if command=='import':
        keys=args or spec['assets'].keys()
        return {k:import_one(k,spec['assets'][k]) for k in keys}
    if command=='reopen':
        assert not dirty(),[p.get_name() for p in dirty()]
        return unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(MAP)
    if command=='materials':
        import runpy
        return runpy.run_path(str(HERE/'surfaces.py'))['main'](spec,*args)
    if command=='festival':
        import runpy
        return runpy.run_path(str(HERE/'surfaces.py'))['festival']()
    if command=='gallery_rail':
        import runpy
        return runpy.run_path(str(HERE/'surfaces.py'))['gallery_rail'](spec)
    if command=='place':return place(spec)
    if command in ('retire_ground_draft','retire_guoda_draft'):
        retired=FOLDER+'/SM_WF_'+('blk_wulin' if command=='retire_ground_draft' else 'lm_guoda_city_plaza')
        if not EL.does_asset_exist(retired):return 'already retired'
        refs=EL.find_package_referencers_for_asset(retired,True)
        assert not refs,refs
        assert all(not component(a) or not component(a).static_mesh or component(a).static_mesh.get_path_name().split('.')[0]!=retired for a in ED.get_all_level_actors())
        assert EL.delete_asset(retired)
        return {'retired':retired,'dirty':[p.get_name() for p in dirty()]}
    if command=='finish_folders':
        p=REPORT/'install.json';q=read(p);names=q['save']['other_dirty']
        assert all(n.startswith('/Game/__ExternalObjects__/HZD/Maps/L_Wulin_Blockout/') for n in names)
        q['folder_save']=persist(set(names));write(p,q);return q['folder_save']
    if command=='weather':return weather(args[0])
    if command=='validate':
        import runpy
        return runpy.run_path(str(HERE/'validate.py'))['main'](spec,*args)
    raise ValueError(command)
