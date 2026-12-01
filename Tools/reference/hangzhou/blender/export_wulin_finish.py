"""Translate the approved native review to per-owner local FBX files and an ENU install manifest."""
import bpy,json,re,math,hashlib,sys
from pathlib import Path
from mathutils import Matrix,Vector
import numpy as np
R=Path(__file__).resolve().parents[2]
OUT=R/'Art/Exports/blockout/wulin_detail_review/ue'
DATA=R/'Data/City/overrides/wulin'
def rd(p):return json.loads((R/p).read_text(encoding='utf8'))
def enc(v):return json.dumps(v,ensure_ascii=False,indent=2)+'\n'
def safe(s):return re.sub('[^A-Za-z0-9_]+','_',s).strip('_')
def slot_id(s):return 'D_'+safe(s)[:44]+'_'+hashlib.sha1(s.encode()).hexdigest()[:6]
def pose(M):
    p,r,s=M.decompose()
    return dict(xyz=[round(i,6) for i in p],yaw=round(-math.degrees(r.to_euler().z),6),scale=[round(i,6) for i in s])
def triangle_payload(me):
    # The north-return bisects can leave isolated edges and near-collinear corners.
    # Unreal rejects the whole FBX geometry on a single edge without a valid triangle.
    me.calc_loop_triangles();ts=[];fs=[];mi=[];smooth=[];pts=[v.co.copy() for v in me.vertices]
    for t in me.loop_triangles:
        a,b,c=list(t.vertices)
        if (pts[b]-pts[a]).cross(pts[c]-pts[a]).length_squared<1e-15:continue
        ts.append(tuple(t.loops));fs.append((a,b,c));mi.append(t.material_index);smooth.append(me.polygons[t.polygon_index].use_smooth)
    m=bpy.data.meshes.new('Measured_8F_Tris');m.from_pydata(pts,[],fs);m.update()
    for mat in me.materials:m.materials.append(mat)
    m.polygons.foreach_set('material_index',np.array(mi,'i'));m.polygons.foreach_set('use_smooth',np.array(smooth,np.bool_))
    ix=np.asarray(ts,'i').ravel()
    for l in me.uv_layers:
        coords=np.zeros(len(me.loops)*2,'f');l.data.foreach_get('uv',coords);uv=m.uv_layers.new(name=l.name);uv.data.foreach_set('uv',coords.reshape(-1,2)[ix].ravel())
    assert all(len(p.vertices)==3 for p in m.polygons)
    return m
def main():
    OUT.mkdir(parents=True,exist_ok=True);DATA.mkdir(parents=True,exist_ok=True)
    previous=rd(DATA/'detail_finish.json') if (DATA/'detail_finish.json').exists() else {}
    subset=set(sys.argv[sys.argv.index('--')+1:]) if '--' in sys.argv else set()
    sc=bpy.context.scene;sc.frame_set(192)
    sys.dont_write_bytecode=True;sys.path.insert(0,str(Path(__file__).resolve().parent))
    from wulin_finish.ue_photo_geometry import run as photo_adjustments
    photo_adjustments(sc)
    cols={c.name[:2]:c for c in sc.collection.children}
    header={'schema':1,'district':'wulin','map':'/Game/HZD/Maps/L_Wulin_Blockout','basis':'photo','source_blend':Path(bpy.data.filepath).relative_to(R).as_posix(),
            'source_sha256':hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),'assets':{},'lights':[],'fields':{},'reused_fields':{}}
    base_data=rd('Data/City/build/wulin/blockout.json');all_source={p.parent.name:rd(p) for p in (R/'Art/Source').glob('*/*/asset.json')}
    mats={};specs={};covered=set();identity=Matrix.Identity(4)
    temp=bpy.data.collections.new('FBX DELIVERY');sc.collection.children.link(temp)
    tags={};original={};own={};allobs=list(sc.objects);ground_key='blk_wulin'
    def add(k,o,mode=None,pivot=None):
        if k not in own:own[k]=[[],mode,pivot or identity.copy()]
        own[k][0].append(o);covered.add(o.name)
    def legacy(o,id):
        a=all_source[id]
        for i,s in enumerate(a['material_slots']):
            if i<len(o.data.materials) and o.data.materials[i]:
                original[(id,o.data.materials[i].name)]=(s['name'],s['ue_material'])
    for o in [*cols['02'].objects,*cols['03'].objects,*cols['05'].objects]:
        if o.type!='MESH':continue
        m=re.match(r'^((?:lm_|str_|prop_)[a-z_0-9]+)\.(\d+) · ',o.name)
        if not m:continue
        k=m[1];header['reused_fields'].setdefault(k,[]).append(pose(o.matrix_world))
        if k.startswith('lm_') or (k.startswith('str_') and 'footbridge' not in k) or k in ('prop_theatre_bicycle','prop_tiyuchang_median_rail','prop_tiyuchang_verge_rail'):
            legacy(o,k)
            if k not in own:add(k,o,'field',o.matrix_world.copy())
        if k in ('prop_huanbei_double_arm_lamp','prop_traffic_signal','prop_bollard'):
            header['fields'][k]=header['reused_fields'][k]
    for o in cols['01'].objects:add(ground_key,o,'ground')
    for o in cols['03'].objects:
        if o.type=='MESH' and '实深构件' in o.name:add(o.name.split(' · ')[0],o)
    for o in cols['04'].objects:
        if o.type!='MESH':continue
        k='prop_center_south_reception' if o.name.startswith('030 接待台') else 'str_center_office_lobby' if o.name.startswith('030') else 'prop_center_silver_figure' if '银像' in o.name else 'lm_hangzhou_tower_a' if o.name.startswith('A ·') else 'lm_hangzhou_grand_hotel'
        add(k,o,'new',o.matrix_world.copy())
    for o in cols['05'].objects:
        if '拼接板' in o.name:add('str_bridge_sill_plates',o,'new')
    feature_owners={'国大北面':'lm_guoda_city_plaza','剧院':'lm_hangzhou_theatre','杭州中心':'lm_hangzhou_center','浙江展览馆':'lm_zhejiang_exhibition_hall','恒隆北区':'lm_hanglung_north','喷泉':'lm_wulin_fountain','八少女':'lm_wulin_fountain','水型':'lm_wulin_fountain','水景':'lm_wulin_fountain','大厦A':'lm_hangzhou_tower_a'}
    for o in cols['06'].objects:
        if o.type!='MESH':continue
        p=o.name.split(' · ')[0]
        if p.startswith('prop_'):
            if '近看五金.' not in o.name:add(p,o)
            else:covered.add(o.name) # identical hardware on the remaining registered instances
        else:add(feature_owners[p],o)
    for o in allobs:
        if o.type=='LIGHT' and o.data.type=='AREA' and o not in list(cols['07'].objects):
            direction=o.matrix_world.to_quaternion()@Vector((0,0,-1))
            header['lights'].append(dict(id='light_'+hashlib.sha1(o.name.encode()).hexdigest()[:12],name=o.name,xyz=list(o.location),direction=list(direction),color=list(o.data.color),watts=o.data.energy,width=o.data.size,height=o.data.size_y))
    # Replace the 20 km solid support plane by an annulus at the same grade outside the district.
    vs=[(x*s,y*s,0) for s in (340.,10000.) for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    me=bpy.data.meshes.new('FarRing');me.from_pydata(vs,[],[(i,i+4,4+(i+1)%4,(i+1)%4) for i in range(4)]);me.materials.append(bpy.data.materials.get('Street · neutral ground'))
    ob=bpy.data.objects.new('FarField',me);sc.collection.objects.link(ob);ob.location.z=-.25;bpy.context.view_layer.update()
    add('blk_wulin_far_ring',ob,'far',ob.matrix_world.copy())
    ground_names={'地面 · '+k:'Blk'+{'mark_white':'MarkWhite','mark_yellow':'MarkYellow'}.get(k,k.title()) for k in base_data['meshes']}
    export_mats={}
    for k,(obs,mode,P) in own.items():
        if subset and k not in subset:
            header['assets'][k]=previous['assets'][k]
            continue
        parts=[];slotmeta={};inv=P.inverted();deps=bpy.context.evaluated_depsgraph_get()
        for o in obs:
            ev=o.evaluated_get(deps);mesh=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=deps)
            old=list(mesh.materials);indices=np.empty(len(mesh.polygons),'i');mesh.polygons.foreach_get('material_index',indices)
            used=sorted(set(indices.tolist()));remap={};replacement=[]
            for i in used:
                m=old[i];name=m.name;source=None;slot=None
                if (k,name) in original:
                    slot,source=original[(k,name)]
                if k in (ground_key,'blk_wulin_far_ring') and (name.endswith(' · B') or name in ('Street · neutral ground','Street · grey setts','Street · water')):
                    slot='BlkBlock' if k=='blk_wulin_far_ring' else ground_names[o.name]
                    source='/Game/HZD/Materials/Blockout/MI_'+slot
                if k=='lm_wulin_fountain' and name in ('节目 · 水束与雾滴','水景 · fine splash'):
                    slot='FountainJet';source=None
                slot=slot or slot_id(name)
                if slot not in export_mats:
                    export_mats[slot]=bpy.data.materials.new('FBX_SLOT_'+slot)
                em=export_mats[slot];remap[i]=len(replacement);replacement.append(em)
                p=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if m.node_tree else None
                rgb=list(m.diffuse_color)[:3]
                if p and not p.inputs['Base Color'].is_linked:rgb=list(p.inputs['Base Color'].default_value)[:3]
                mi=dict(slot=slot,name=name,rgb=[round(x,5) for x in rgb],rough=round(p.inputs['Roughness'].default_value,4) if p else .55,
                        metal=round(p.inputs['Metallic'].default_value,4) if p else 0,source=source)
                if name.startswith('Court ·') or name in ('UG · gallery floor','UG · flamed granite','030 · honed terrazzo'):
                    brick=next((n for n in m.node_tree.nodes if n.type=='TEX_BRICK'),None)
                    if brick:mi['tile']=[brick.inputs[q].default_value for q in ('Brick Width','Row Height')]
                if slot not in slotmeta:slotmeta[slot]=mi
            mesh.materials.clear()
            for m in replacement:mesh.materials.append(m)
            if len(indices):
                lut=np.zeros(max(used)+1,dtype='i')
                for i,j in remap.items():lut[i]=j
                mesh.polygons.foreach_set('material_index',lut[indices])
            if o.name=='地面 · building':
                g=base_data['meshes']['building'];by={tuple(round(t,3) for t in p):v for p,v in zip(g['vertices'],g['colors'])}
                attr=mesh.color_attributes.new('Col','FLOAT_COLOR','POINT')
                attr.data.foreach_set('color',[x for v in mesh.vertices for x in by[tuple(round(t,3) for t in v.co)]])
                mesh.color_attributes.active_color=attr;mesh.color_attributes.render_color_index=0
            if not mesh.uv_layers:
                uv=mesh.uv_layers.new(name='UVMap');coords=np.zeros((len(mesh.loops),2),'f')
                for face in mesh.polygons:
                    axis=max(range(3),key=lambda a:abs(face.normal[a]));a,b=((1,2),(0,2),(0,1))[axis]
                    for lid in face.loop_indices:
                        v=mesh.vertices[mesh.loops[lid].vertex_index].co;coords[lid]=[v[a],v[b]]
                uv.data.foreach_set('uv',coords.ravel())
            # Plan-arc projection for both actual screens, across all facets of the LED.
            if k in ('lm_guoda_city_plaza','lm_hangzhou_grand_hotel') and o==obs[0]:
                a=all_source[k];cfg=next(p for p in a['source']['parameters']['parts'] if p.get('line') and 'screen' in p['id'])
                pts=np.asarray(cfg['line']);dv=pts[-1,:2]-pts[0,:2];L=np.linalg.norm(dv);dv=dv/L;z0=min(pts[:,2]);z1=cfg.get('top_z_m',z0+20);z1=max(z1) if isinstance(z1,list) else z1
                layer=mesh.uv_layers[0]
                for f in mesh.polygons:
                    if 'MediaGlow' not in mesh.materials[f.material_index].name and 'DepartmentScreenGlow' not in mesh.materials[f.material_index].name:continue
                    for j in f.loop_indices:
                        x,y,z=mesh.vertices[mesh.loops[j].vertex_index].co;layer.data[j].uv=(float(np.dot([x-pts[0,0],y-pts[0,1]],dv))/L,(z-z0)/(z1-z0))
            mesh.transform(inv@o.matrix_world)
            if k=='lm_guoda_city_plaza':mesh=triangle_payload(mesh)
            tmp=bpy.data.objects.new('FinishPart',mesh);temp.objects.link(tmp);parts.append(tmp)
        for o in bpy.context.selected_objects:o.select_set(False)
        for o in parts:o.select_set(True)
        bpy.context.view_layer.objects.active=parts[0]
        if len(parts)>1:bpy.ops.object.join()
        ob=parts[0];ob.name='SM_WF_'+k;file=OUT/(k+'.fbx')
        bpy.ops.export_scene.fbx(filepath=str(file),use_selection=True,object_types={'MESH'},apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,use_custom_props=False)
        tris=sum(len(p.vertices)-2 for p in ob.data.polygons)
        header['assets'][k]=dict(mode=mode,anchor=pose(P),file=file.relative_to(R).as_posix(),sha256=hashlib.sha256(file.read_bytes()).hexdigest(),source_objects=[o.name for o in obs],triangles=tris,slots=list(slotmeta.values()))
        bpy.data.objects.remove(ob,do_unlink=True)
    for slot,key in [('GuodaCornerMediaGlow','guoda'),('DepartmentScreenGlow','department')]:
        m=bpy.data.materials[slot];im=next(n.image for n in m.node_tree.nodes if n.type=='TEX_IMAGE');im.filepath_raw=str(OUT/('T_WF_'+key+'.png'));im.file_format='PNG';im.save()
    unknown=[o.name for o in allobs if o.type=='MESH' and o.name not in covered and not re.match(r'(lm_|str_|prop_)[a-z0-9_]+\.\d+ · ',o.name)]
    assert not unknown,unknown
    (DATA/'detail_finish.json').write_text(enc(header),encoding='utf8')
    print('Delivery groups',len(own),'lights',len(header['lights']))
if __name__=='__main__':main()
