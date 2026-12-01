"""Measure the placed components, their world collision, and the untouched surrounding level."""
import importlib,install
importlib.reload(install)
from install import *
def vec(p):return unreal.Vector(p[0]*100,-p[1]*100,p[2]*100)
def enu(v):return [round(v.x/100,4),round(-v.y/100,4),round(v.z/100,4)]
def ray(a,b):
    hit=unreal.SystemLibrary.line_trace_single(world(),vec(a),vec(b),unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,True,[],unreal.DrawDebugTrace.NONE,True)
    if hit is None:return None
    t=hit.to_tuple();pt=next(v for v in t if isinstance(v,unreal.Vector))
    c=next((v for v in t if isinstance(v,unreal.PrimitiveComponent)),None)
    actor=c.get_owner() if c else next((v for v in t if isinstance(v,unreal.Actor)),None)
    return {'xyz':enu(pt),'actor':actor.get_actor_label() if actor else None}
def ownray(c,a,b):
    v=c.line_trace_component(vec(a),vec(b),True,False,False)
    return enu(v[0]) if v else None
def main(spec,phase='final'):
    context();actors=registry();baseline=read(REPORT/'baseline.json')['actors']
    checks=read(ROOT/'Art/Exports/blockout/wulin_detail_review/checks.json')
    readback=read(ROOT/'Art/Exports/blockout/wulin_detail_review/blender_readback.json')
    bindings=read(REPORT/'bindings.json');fail=[];report={'phase':phase,'map':MAP}
    def check(test,message):
        if not test:fail.append(message)
    count=0;maxpos=maxangle=0.
    for k,rows in spec['reused_fields'].items():
        a=actors.get('props_'+k);c=component(a) if a else None
        if not c or c.get_instance_count()!=len(rows):fail.append(['instances',k,len(rows)]);continue
        for i,goal in enumerate(rows):
            errors=err(tup(c.get_instance_transform(i,world_space=True)),goal);maxpos=max(maxpos,errors[0]);maxangle=max(maxangle,errors[1]);count+=1
            check(all(x<=y for x,y in zip(errors,(.025,.06,.001))),['transform',k,i,errors])
    report['existing_placements']={'classes':len(spec['reused_fields']),'instances':count,'max_position_error_m':maxpos,'max_angle_error_deg':maxangle}
    total=0;geometry={}
    for k,r in spec['assets'].items():
        nm=label(k,r);a=actors[nm];c=component(a)
        m=c.static_mesh;sections=m.get_num_sections(0);ext=m.get_bounds().box_extent
        geometry[k]={'render_sections':sections,'size_m':[round(.02*u,4) for u in (ext.x,ext.y,ext.z)]}
        check(sections>0 and max(ext.x,ext.y,ext.z)>.75,['empty render bounds or sections',k,geometry[k]])
        check(c.static_mesh.get_path_name().split('.')[0]==path(k),['mesh',nm]);slots=[str(s) for s in c.get_material_slot_names()]
        check(set(slots)==set(bindings[k]),['slot names',nm])
        for i,s in enumerate(slots):
            m=c.get_material(i);check(m and m.get_path_name()==bindings[k].get(s),['material',nm,s,m.get_path_name() if m else None]);total+=1
        if r['mode']!='field':
            es=err(tup(a.get_actor_transform()),r['anchor']);check(max(es)<.035,['actor pose',nm,es])
    report['mesh_groups']=len(spec['assets']);report['actual_component_slots']=total
    report['built_world_geometry']=geometry
    untouched=0;untouched_instances=0
    for n,original in baseline.items():
        k=n.removeprefix('props_')
        if k in spec['reused_fields'] or n in ('blk_wulin','blockout_far_ground'):continue
        c=component(actors[n]);check(c.static_mesh.get_path_name().split('.')[0]==original['mesh'],['other mesh',n])
        same=c.get_instance_count()==len(original['transforms'])
        if same:
            same=all(max(err(tup(c.get_instance_transform(i,world_space=True)),t))<.001 for i,t in enumerate(original['transforms']))
        check(same,['other placement',n]);untouched+=1;untouched_instances+=len(original['transforms'])
    report['retained_other_fields']=[untouched,untouched_instances]
    ground=component(actors['blk_wulin']);far=component(actors['blockout_far_ground']);opens={}
    for k,a in checks['apertures'].items():
        c=component(actors['props_'+k]);samples=[]
        for q in a['probes']:
            x,y=q['xy'];A=(x,y,.015);B=(x,y,-9)
            direct=ownray(c,A,B);h=ray(A,B);cap=ownray(ground,(x,y,.08),(x,y,-.23));floor=ownray(far,A,B)
            samples.append(dict(xy=q['xy'],blender_z=q['z'],ue=direct,world=h,old_grade_hit=cap,far_plane_hit=floor))
            check(direct and abs(direct[2]-q['z'])<.085 and not cap and not floor,['aperture',k,samples[-1]])
            check(h and abs(h['xyz'][2]-q['z'])<.085,['world floor',k,h,q['z']])
        opens[k]=samples
    report['openings']=opens
    ga=[]
    for q in readback['garden_night_observer']:
        P=q['target_xyz'];A=[59.07,-56.16,1.51];B=[v+(v-a)*.09 for v,a in zip(P,A)];h=ray(A,B);ga.append([P,h])
        check(h and math.dist(P,h['xyz'])<.09,['garden sightline',h,P])
    for xy,_ in readback['preserved_path']:
        h=ray((*xy,.35),(*xy,-.40));check(h and abs(h['xyz'][2])<.025,['upper path',xy,h])
    report['garden_night_world_sightlines']=ga
    office=read(ROOT/'Data/City/raw/research/wulin_details/center_south_office_030_photo_fit.json')
    desk=component(actors['wf_prop_center_south_reception']);c0=office['camera']['xyz_m'];f=480/math.tan(math.radians(39));hd=math.radians(354.29)
    desk_samples={}
    for u,v in ((522,554),(530,563),(545,561),(550,557)):
        q=(u-480)/f;r=(720*.7673-v)/f;dv=(math.sin(hd)+q*math.cos(hd),math.cos(hd)-q*math.sin(hd),r)
        end=[p+d*46 for p,d in zip(c0,dv)]
        h=ownray(desk,c0,end);wh=ray(c0,end);desk_samples[f'{u},{v}']={'desk_surface':h,'world_first':wh}
    check(sum(1 for v in desk_samples.values() if v['desk_surface'])>=3,['030 desk silhouette',desk_samples])
    report['desk_native_photo_pixels']=desk_samples
    portals={}
    for k in spec['assets']:
        if not k.startswith(('str_metro','str_pedestrian_passage')):continue
        t=spec['reused_fields'][k][0];a,b,h=t['xyz'];theta=math.radians(-t['yaw']);co,si=math.cos(theta),math.sin(theta)
        def wp(x,y,z):return(a+co*x-si*y,b+si*x+co*y,h+z)
        T0,T1=wp(.36,.30,1.22),wp(-4.75,.30,.76);hit=ray(T0,T1);portals[k]=hit
        check(hit is None,['entry_first_run',k,hit])
    report['ground_entry_corridor_world']=portals
    bridges=[]
    for q,(dx,dy) in zip(checks['bridge_thresholds'],[(-.13,2.84),(1.57,-11.06),(15.83,.45),(-9.37,-1.56)]):
        x,y=q['threshold_xy'];z=q['target_z'];L=math.hypot(dx,dy);dx/=L;dy/=L
        row={'xy':[x,y],'deck':[],'blocked':[]}
        for lat in (-.85,0,.85):
            xx=x+.18*dx-dy*lat;yy=y+.18*dy+dx*lat;h=ray((xx,yy,z+.35),(xx,yy,z-.45));row['deck'].append(h)
            check(h and abs(h['xyz'][2]-z)<.055,['bridge deck',xx,yy,h])
            for dz in (.10,.85,1.65,2.05):
                h=ray((x+.87*dx-dy*lat,y+.87*dy+dx*lat,z+dz),(x-1.42*dx-dy*lat,y-1.42*dy+dx*lat,z+dz))
                if h:row['blocked'].append(h)
        check(not row['blocked'],['bridge clearance',row]);bridges.append(row)
    report['bridges']=bridges
    report['supports']=[]
    for name,x,y,z,_ in checks['supports']:
        p=ownray(ground,(x,y,.56),(x,y,-.78));report['supports'].append([name,p]);check(p and abs(p[2]-z)<.025,['support',name,p])
    for k in ('prop_huanbei_double_arm_lamp',):
        for t in spec['fields'][k]:
            x,y,z=t['xyz'];p=ownray(ground,(x+.25,y,.40),(x+.25,y,-.40));report['supports'].append([k,p]);check(p and abs(p[2]-z)<.025,['island support',k,p])
    lights=0
    for r in spec['lights']:
        a=actors.get('wf_'+r['id']);check(a and math.dist(enu(a.get_actor_location()),r['xyz'])<.012,['light',r['name']]);lights+=int(bool(a))
    report['rect_lights']=lights;report['dirty']=[p.get_name() for p in dirty()];report['failures']=fail
    report['actual_shading']={}
    for k,s in [('lm_guoda_city_plaza','GuodaCornerMediaGlow'),('lm_hangzhou_grand_hotel','DepartmentScreenGlow'),('lm_wulin_fountain','FountainJet'),('lm_hangzhou_tower_b','BTitleGlow'),('lm_zhejiang_exhibition_hall','HallGlazing')]:
        c=component(actors['props_'+k]);m=c.get_material(c.get_material_index(s));lib=unreal.MaterialEditingLibrary
        info={'binding':m.get_path_name(),'parent':m.parent.get_path_name()}
        params={str(v) for v in lib.get_scalar_parameter_names(m.parent)}
        for p in ('DayNits','NightNits','RainNits','ProgramPhase','Festival'):
            if p in params:info[p]=lib.get_material_instance_scalar_parameter_value(m,p)
        if s in ('DepartmentScreenGlow','GuodaCornerMediaGlow'):
            tex=lib.get_material_instance_texture_parameter_value(m,'Picture')
            info['texture']=tex.get_path_name();info['compression']=str(tex.compression_settings);info['srgb']=tex.srgb
            check(tex.srgb and tex.compression_settings==unreal.TextureCompressionSettings.TC_DEFAULT,['screen texture',s,info])
        report['actual_shading'][s]=info
    report['weather']=str(actors['weather_director'].get_editor_property('initial_preset'))
    report['pie_world_count']=len(unreal.EditorLevelLibrary.get_pie_worlds(False))
    write(REPORT/('audit_'+phase+'.json'),report)
    return {'placements':count,'slots':total,'openings':len(opens),'bridges':len(bridges),'lights':lights,'other_fields':untouched,'failures':fail[:14],'failure_count':len(fail),'dirty':report['dirty']}
