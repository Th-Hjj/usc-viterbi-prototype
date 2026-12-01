"""UE material equivalents for Blender-only detail: calibrated fills, LED sheets, and animated water."""
import importlib,install
importlib.reload(install)
from install import *
LIB=unreal.MaterialEditingLibrary;MP=unreal.MaterialProperty
def create(n,cls,fact):
    dest=MAT+'/'+n
    if EL.does_asset_exist(dest):return EL.load_asset(dest)
    return unreal.AssetToolsHelpers.get_asset_tools().create_asset(n,MAT,cls,fact())
def graph(kind,rebuild=False):
    name='M_WF_'+kind;ex=EL.does_asset_exist(MAT+'/'+name)
    mat=create(name,unreal.Material,unreal.MaterialFactoryNew)
    if ex and not rebuild:return mat
    LIB.delete_all_material_expressions(mat);LIB.set_material_usage(mat,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    mat.set_editor_property('two_sided',True)
    if kind=='Glass':
        mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_TRANSLUCENT)
        mat.set_editor_property('translucency_lighting_mode',unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    if kind=='Show':mat.set_editor_property('blend_mode',unreal.BlendMode.BLEND_MASKED)
    nodes={};row=0
    def n(cls,**fields):
        nonlocal row
        obj=LIB.create_material_expression(mat,cls,-850,row*105);row+=1
        for key,v in fields.items():obj.set_editor_property(key,v)
        return obj
    def scalar(k,default):nodes[k]=n(unreal.MaterialExpressionScalarParameter,parameter_name=k,default_value=default)
    def vector(k,rgb):nodes[k]=n(unreal.MaterialExpressionVectorParameter,parameter_name=k,default_value=unreal.LinearColor(*rgb,1))
    def out(prop,code,keys,dim=1):
        cu=n(unreal.MaterialExpressionCustom,code=code,description=prop,output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3 if dim==3 else unreal.CustomMaterialOutputType.CMOT_FLOAT1)
        pins=[]
        for k in keys.split():
            i=unreal.CustomInput();i.set_editor_property('input_name',k);pins.append(i)
        cu.set_editor_property('inputs',pins)
        for k in keys.split():assert LIB.connect_material_expressions(nodes[k],'',cu,k),(name,k)
        assert LIB.connect_material_property(cu,'',getattr(MP,'MP_'+prop))
    def direct(k,prop):assert LIB.connect_material_property(nodes[k],'',getattr(MP,'MP_'+prop))
    vector('Tint',(.5,.5,.5));vector('LightTint',(1,.82,.62))
    for k,v in [('Rough',.53),('Metal',0.),('DayNits',0.),('NightNits',0.),('RainNits',0.),('TileU',1.),('TileV',.55),('Pattern',0.),('Opacity',.12),('ProgramPhase',-1.)]:scalar(k,v)
    for k in ('Wetness','NightLights','NightEmissiveScale'):nodes[k]=n(unreal.MaterialExpressionCollectionParameter,collection=unreal.load_asset('/Game/HZD/Materials/MPC_Weather'),parameter_name=k)
    nodes['WP']=n(unreal.MaterialExpressionWorldPosition);nodes['N']=n(unreal.MaterialExpressionVertexNormalWS);nodes['Seconds']=n(unreal.MaterialExpressionTime)
    mix='float w=saturate(Wetness); float nl=smoothstep(.05,.85,saturate(NightLights)); float dayI=lerp(DayNits,DayNits*.32,w); float nightI=lerp(NightNits,RainNits,w); float I=lerp(dayI,nightI,nl); '
    if kind=='Screen':
        nodes['Picture']=n(unreal.MaterialExpressionTextureSampleParameter2D,parameter_name='Picture',texture=unreal.load_asset(MAT+'/T_WF_guoda'))
        out('BASE_COLOR','return Picture.rgb*.26;', 'Picture',3)
        out('EMISSIVE_COLOR',mix+'return Picture.rgb*I;','Picture DayNits NightNits RainNits Wetness NightLights',3)
    elif kind=='Show':
        out('BASE_COLOR','return Tint.rgb*lerp(.60,.028,saturate(NightLights));','Tint NightLights',3)
        code='float s=(ProgramPhase<0.)?frac(Seconds/13.):frac(ProgramPhase); float3 col=lerp(float3(.016,.53,.91),float3(1.,.37,.028),smoothstep(.12,.33,s)); col=lerp(col,float3(.71,.009,.47),smoothstep(.44,.64,s));col=lerp(col,float3(.016,.53,.91),smoothstep(.82,.99,s)); '
        out('EMISSIVE_COLOR',code+'return col*(.70+.3*abs(sin(WP.z*.083+WP.x*.04)))*NightNits*saturate(NightLights)*NightEmissiveScale;','Seconds ProgramPhase WP NightNits NightLights NightEmissiveScale',3)
        out('WORLD_POSITION_OFFSET','float p=ProgramPhase<0.?Seconds*0.63:ProgramPhase*6.283;float h=lerp(.18,.70+.25*sin(p+sin(WP.x*.0014+WP.y*.0009)*.52),saturate(NightLights));return float3(0,0,-max(0,WP.z-126.)*(1.-h));','Seconds ProgramPhase WP NightLights',3)
        out('OPACITY_MASK','return 1.-step(.50,Wetness)*(1.-step(.50,NightLights));','Wetness NightLights')
    else:
        pat="""float3 P=WP*.01;float3 an=abs(normalize(N));float2 uv=(an.z>.65)?P.xy:(an.x>an.y?P.yz:P.xz);
float2 cell=uv/max(float2(TileU,TileV),.07);cell.x+=.5*fmod(abs(floor(cell.y)),2.);
float2 D=min(frac(cell),1-frac(cell))*float2(TileU,TileV);float joint=smoothstep(.001,.007,min(D.x,D.y));
float noise=frac(sin(dot(floor(cell),float2(21.771,97.69)))*4375.123);float pat=lerp(1.,(.94+.085*noise)*lerp(.70,1.,joint),step(.5,Pattern)*(1.-step(1.5,Pattern)));
float vein=abs(sin(uv.x*.94+uv.y*2.6+1.44*sin(uv.y*1.7+uv.x*.43)+.22*sin(uv.x*6.-uv.y*3.)));
pat*=1.-step(1.5,Pattern)*(1.-smoothstep(.012,.075,vein))*.12;return Tint.rgb*pat;"""
        out('BASE_COLOR',pat,'WP N Tint TileU TileV Pattern',3)
        out('EMISSIVE_COLOR',mix+'return LightTint.rgb*I;','LightTint DayNits NightNits RainNits Wetness NightLights',3)
        if kind=='Glass':direct('Opacity','OPACITY')
    out('ROUGHNESS','return max(.045,Rough*lerp(1.,.65,saturate(Wetness)));','Rough Wetness');direct('Metal','METALLIC')
    LIB.layout_material_expressions(mat);LIB.recompile_material(mat);assert EL.save_loaded_asset(mat,False)
    return mat
def import_textures():
    for k in ('guoda','department'):
        name='T_WF_'+k
        if EL.does_asset_exist(MAT+'/'+name):continue
        task=unreal.AssetImportTask();task.filename=str(ROOT/'Art/Exports/blockout/wulin_detail_review/ue'/(name+'.png'))
        task.destination_path=MAT;task.destination_name=name;task.automated=True;task.save=True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task]);assert EL.load_asset(MAT+'/'+name)
def vparam(m,k,v):LIB.set_material_instance_vector_parameter_value(m,k,unreal.LinearColor(*v,1))
def sparam(m,k,v):LIB.set_material_instance_scalar_parameter_value(m,k,float(v))
def getmi(n,p):
    m=create('MI_WF_'+n,unreal.MaterialInstanceConstant,unreal.MaterialInstanceConstantFactoryNew);LIB.set_material_instance_parent(m,p);return m
def finish(m):
    LIB.update_material_instance(m);assert EL.save_loaded_asset(m,False);return m
# Native day/night/rain-night radiance in the physically exposed project, not Blender shader numbers.
LAMPS={'HallTitleGlow':(30,32,9),'HallGoldenEaveRim':(2,74,18),'ACanopyGridGlow':(180,80,22),'BTitleGlow':(42,52,10),
       'CenterMediaGlow':(1050,80,19),'TheatreScreenGlow':(850,70,22),'TheatreCanopyWashGlow':(90,65,21),
       'HanglungTerraceWash':(0,22,6),'HanglungTerraceGlow':(4,40,9),'ZhejiangTowerStripGlow':(0,19,6),'ZhejiangPortalGlow':(30,49,14),
       'FountainRimGlow':(5,46,11),'FountainLampGlow':(5,56,14)}
COLOR_CHILD={'APodiumChampagne','BCoolPanel','TheatreSoffit','CenterFoldedSoffit','HanglungCeramicRed','HanglungCeramicOchre','ZhejiangCanopyUnder','DepartmentWall','KunheRibStone','SculptureWhitePaint'}
def binding(k,s,base,parents,cache):
    slot=s['slot'];name=s['name'];src=s['source'];old=(base.get('props_'+k) or {}).get('slots',{}).get(slot)
    ident=(k,slot) if src else ('',slot)
    if ident in cache:return cache[ident]
    if src and slot not in COLOR_CHILD|set(LAMPS)|{'GuodaCornerMediaGlow','DepartmentScreenGlow','RailGlass'}:
        m=unreal.load_asset(old or src)
        if not m:raise RuntimeError(('unresolved original material',k,slot,old,src))
        cache[ident]=m;return m
    if slot in COLOR_CHILD:
        parent=unreal.load_asset(src);m=getmi(slot,parent)
        vectors={str(x) for x in LIB.get_vector_parameter_names(parent)};scalars={str(x) for x in LIB.get_scalar_parameter_names(parent)}
        if 'BaseColor' in vectors:vparam(m,'BaseColor',s['rgb'])
        if 'Roughness' in scalars:sparam(m,'Roughness',s['rough'])
        if 'Metallic' in scalars:sparam(m,'Metallic',s['metal'])
        cache[ident]=finish(m);return m
    typ='Surface';opacity=.12;day=night=rain=0.;rgb=s['rgb'];glow=rgb;rough=s['rough'];metal=s['metal'];pattern=0
    if slot in ('GuodaCornerMediaGlow','DepartmentScreenGlow'):
        typ='Screen';day,night,rain=(2900,85,19) if slot.startswith('Guoda') else (2450,72,17)
    elif slot=='FountainJet':typ='Show';night=40
    elif slot in LAMPS:
        day,night,rain=LAMPS[slot];glow={'HallGoldenEaveRim':(1,.67,.28),'ACanopyGridGlow':(1,.8,.51),'BTitleGlow':(.96,.90,.82),'TheatreCanopyWashGlow':(1,.78,.54)}.get(slot,rgb)
    elif slot=='RailGlass':
        typ='Glass';opacity=.085;rgb=(.48,.60,.61);metal=.14;rough=.16
    elif any(q in name for q in ('laminated','optical glass','clear clerestory')):typ='Glass';opacity=.10
    else:
        if 'tile' in s:pattern=1
        if any(x in name for x in ('travertine','Mineral','veined','window stone')):pattern=2
        if name.startswith('030 ·'):
            day,night,rain=(3840,18,4.5) if any(q in name for q in ('pale travertine','acoustic plaster','smoked oak')) else (310,6,1.8)
            if 'reveal' in name:day,night,rain=2350,9,2.8
            if 'terrazzo' in name:day,night,rain=1950,9,2.6
            if 'cool veined' in name:day,night,rain=1080,6,1.8
            if 'diffuser' in name:day,night,rain=3100,95,22
        if k=='prop_center_south_reception':day,night,rain=1150,10,3.0
        if 'spot face' in name or 'opal lens' in name or 'warm lens' in name:day,night,rain=990,87,20
        if '3000K' in name:day,night,rain=24,72,17;glow=(1,.62,.32)
        if name.startswith(('A ·','百货 ·')) and 'optical' not in name and 'spot face' not in name:day,night,rain=190,5.0,2.4
        if name=='UG · shop glazing':day,night,rain=70,3,1.1
    m=getmi(slot,parents[typ]);vparam(m,'Tint',rgb);vparam(m,'LightTint',glow)
    for par,val in [('Rough',rough),('Metal',metal),('Pattern',pattern),('DayNits',day),('NightNits',night),('RainNits',rain),('Opacity',opacity)]:sparam(m,par,val)
    if 'tile' in s:sparam(m,'TileU',s['tile'][0]);sparam(m,'TileV',s['tile'][1])
    if typ=='Screen':LIB.set_material_instance_texture_parameter_value(m,'Picture',unreal.load_asset(MAT+'/T_WF_'+('guoda' if slot.startswith('Guoda') else 'department')))
    cache[ident]=finish(m);return m
def main(spec,*args):
    import_textures()
    # The blue Guoda waterscape is RGB content. Interchange can misidentify it as a normal
    # map; a normal-sampled parent will give *both* screens invalid colours.
    for texture in ('T_WF_guoda','T_WF_department'):
        tex=EL.load_asset(MAT+'/'+texture)
        if tex.compression_settings!=unreal.TextureCompressionSettings.TC_DEFAULT or not tex.srgb:
            tex.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_DEFAULT)
            tex.set_editor_property('lod_group',unreal.TextureGroup.TEXTUREGROUP_WORLD);tex.set_editor_property('srgb',True)
            assert EL.save_loaded_asset(tex,False)
    parents={k:graph(k,'rebuild' in args or k in args) for k in ('Surface','Screen','Show','Glass')}
    cache={};base=read(REPORT/'baseline.json')['actors'];log={}
    for k,a in spec['assets'].items():
        mesh=unreal.load_asset(path(k));assert mesh,k
        meta={s['slot']:s for s in a['slots']}
        arr=list(mesh.static_materials);applied={}
        for i,st in enumerate(arr):
            nm=str(st.material_slot_name).removeprefix('FBX_SLOT_');s=meta[nm]
            m=binding(k,s,base,parents,cache)
            st.set_editor_property('material_slot_name',nm);st.set_editor_property('material_interface',m);applied[nm]=m.get_path_name()
        mesh.set_editor_property('static_materials',arr)
        body=mesh.get_editor_property('body_setup');body.set_editor_property('collision_trace_flag',unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        body.set_editor_property('double_sided_geometry',True)
        for idx in range(mesh.get_num_sections(0)):
            ix=MS.get_lod_material_slot(mesh,0,idx);s=meta[str(arr[ix].material_slot_name)]
            disabled=(s['slot'] in ('FountainJet','BlkMarkWhite','BlkMarkYellow') or any(w in s['slot'] for w in ('Foliage','Glow','Leaf')) or 'nosing' in s['name'] or 'traffic paint' in s['name'])
            if MS.is_section_collision_enabled(mesh,0,idx)==disabled:MS.enable_section_collision(mesh,not disabled,0,idx)
        assert EL.save_loaded_asset(mesh,False);log[k]=applied
    write(REPORT/'bindings.json',log)
    festival()
    return {'meshes':len(log),'resolved_material_identities':len(cache),'slots':sum(map(len,log.values()))}

def festival():
    """Add the separate architectural projection control without changing the daytime glazing."""
    parent=create('M_WF_HallProjection',unreal.Material,unreal.MaterialFactoryNew)
    LIB.delete_all_material_expressions(parent);LIB.set_material_usage(parent,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    def node(cls,**p):
        e=LIB.create_material_expression(parent,cls,-450,0)
        for k,v in p.items():e.set_editor_property(k,v)
        return e
    bc=node(unreal.MaterialExpressionConstant3Vector,constant=unreal.LinearColor(.115,.15,.17,1));LIB.connect_material_property(bc,'',MP.MP_BASE_COLOR)
    r=node(unreal.MaterialExpressionConstant,r=.22);LIB.connect_material_property(r,'',MP.MP_ROUGHNESS)
    m=node(unreal.MaterialExpressionConstant,r=.53);LIB.connect_material_property(m,'',MP.MP_METALLIC)
    p=node(unreal.MaterialExpressionScalarParameter,parameter_name='Festival',default_value=0.);wp=node(unreal.MaterialExpressionWorldPosition)
    cu=node(unreal.MaterialExpressionCustom,code='float3 p=WP*.01;float v=.5+.5*sin(p.x*.39+p.z*.57+2.1*cos(p.z*.67));return Festival*52.*lerp(float3(.63,.095,.087),float3(.16,.37,.84),smoothstep(.18,.82,v));',output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    pins=[]
    for k in ('WP','Festival'):
        pin=unreal.CustomInput();pin.set_editor_property('input_name',k);pins.append(pin)
    cu.set_editor_property('inputs',pins);LIB.connect_material_expressions(wp,'',cu,'WP');LIB.connect_material_expressions(p,'',cu,'Festival');LIB.connect_material_property(cu,'',MP.MP_EMISSIVE_COLOR)
    LIB.layout_material_expressions(parent);LIB.recompile_material(parent);EL.save_loaded_asset(parent,False)
    s=getmi('HallGlazing',parent);sparam(s,'Festival',0.);finish(s)
    mesh=unreal.load_asset(path('lm_zhejiang_exhibition_hall'));idx=next(i for i,st in enumerate(mesh.static_materials) if str(st.material_slot_name)=='HallGlazing')
    mesh.set_material(idx,s);assert EL.save_loaded_asset(mesh,False)
    q=read(REPORT/'bindings.json');q['lm_zhejiang_exhibition_hall']['HallGlazing']=s.get_path_name();write(REPORT/'bindings.json',q);return idx

def gallery_rail(spec):
    k='str_mall_eastern_atrium';key='RailGlass';s=next(x for x in spec['assets'][k]['slots'] if x['slot']==key)
    m=binding(k,s,read(REPORT/'baseline.json')['actors'],{'Glass':graph('Glass')},{})
    mesh=unreal.load_asset(path(k));ix=next(i for i,v in enumerate(mesh.static_materials) if str(v.material_slot_name)==key)
    mesh.set_material(ix,m);assert EL.save_loaded_asset(mesh,False)
    q=read(REPORT/'bindings.json');q[k][key]=m.get_path_name();write(REPORT/'bindings.json',q)
    return {'slot':ix,'parent':m.parent.get_path_name(),'opacity':LIB.get_material_instance_scalar_parameter_value(m,'Opacity')}
