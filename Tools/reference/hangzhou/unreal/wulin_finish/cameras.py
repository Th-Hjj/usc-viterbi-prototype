"""Use the live UE viewport, storing dedicated evidence instead of overwriting earlier reviews."""
import sys,json,base64
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
if str(ROOT / 'Tools') not in sys.path:
    sys.path.insert(0, str(ROOT / 'Tools'))
from view_projection import camera_transform, capture_rect, crop_box, perspective_camera, viewport_fov

OUT=ROOT/'Game/Saved/Views/wulin_finish'
REF=Path('E:/HangzhouDeliveryData')
def registry():
    return {v['id']:v for p in (ROOT/'Data/City/views/wulin').glob('*.json') for v in json.loads(p.read_text(encoding='utf8'))['views']}

async def shoot(call_tool,v,aspect,phase):
    import unreal,asyncio
    l=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem);k=l.get_active_viewport_config_key()
    orig=l.get_level_viewport_fov(k);old=l.get_level_viewport_camera_info(k);game=l.editor_get_game_view(k)
    tr = camera_transform(v)
    p = unreal.Vector(**tr['translation'])
    r = unreal.Rotator(**tr['rotation'])
    capture='SceneCaptureToolset.SceneCaptureToolset.CaptureEditorViewport'
    restores=[];world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    refresh=phase in ('final','rain_night') and (v.get('weather')!='clear_afternoon' or phase=='rain_night')
    cv=['r.SkyLight.RealTimeReflectionCapture.TimeSlice','r.LumenScene.Lighting.ForceLightingUpdate','r.Lumen.RadianceCache.ForceFullUpdate']
    saved=[unreal.SystemLibrary.get_console_variable_int_value(n) for n in cv] if refresh else []
    try:
        states=[]
        if v['id'].endswith(('.pan-gold','.pan-magenta')):
            states.append(('props_lm_wulin_fountain','FountainJet','ProgramPhase',.35 if v['id'].endswith('.pan-gold') else .65))
        if v['id'].endswith('.festival-night'):states.append(('props_lm_zhejiang_exhibition_hall','HallGlazing','Festival',1.))
        actors={a.get_actor_label():a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()} if states else {}
        for label,slot,param,val in states:
            c=actors[label].get_component_by_class(unreal.StaticMeshComponent);idx=c.get_material_index(slot);assert idx>=0
            oldmat=c.get_material(idx);orig_slots=list(c.get_editor_property('override_materials'))
            mid=c.create_dynamic_material_instance(idx,oldmat);mid.set_scalar_parameter_value(param,val);restores.append((c,orig_slots,idx,oldmat))
        l.editor_set_game_view(True,k);l.set_level_viewport_camera_info(p,r,k);l.editor_invalidate_viewports()
        raw = await call_tool(capture, captureTransform=tr)
        fov = viewport_fov(v, capture_rect(raw), aspect, current_setting=l.get_level_viewport_fov(k),
                           measured_fov=perspective_camera(raw)['fOV'])
        l.set_level_viewport_fov(fov, k)
        if refresh:
            for n,value in zip(cv,[0,1,1]):unreal.SystemLibrary.execute_console_command(world,n+' '+str(value))
            await asyncio.sleep(.65)
            for _ in range(4):
                await call_tool(capture,captureTransform=tr);await asyncio.sleep(.025)
            for n,val in zip(cv[1:],saved[1:]):unreal.SystemLibrary.execute_console_command(world,n+' '+str(val))
        frames=48 if refresh else 7
        for _ in range(frames):
            raw=await call_tool(capture,captureTransform=tr);await asyncio.sleep(0)
        actual = perspective_camera(raw)['fOV']
        W, H = raw['width'], raw['height']
        rect = capture_rect(raw)
        box = crop_box(v, rect, actual, aspect)
        dest=OUT/phase;dest.mkdir(parents=True,exist_ok=True);nm=v['id']
        (dest/(nm+'.png')).write_bytes(base64.b64decode(raw['image']['data']))
        (dest/(nm+'.json')).write_text(json.dumps({'view':v,'actual':raw['metadata']['camera'],'native':[W,H],'view_rect_px':rect,'crop':box,'frame_aspect':aspect,'settle_frames':frames,'sky_recapture':refresh},ensure_ascii=False,indent=2),encoding='utf8')
    finally:
        for n,val in zip(cv,saved):unreal.SystemLibrary.execute_console_command(world,n+' '+str(val))
        for c,orig_slots,idx,oldmat in restores:
            c.set_material(idx,orig_slots[idx] if idx<len(orig_slots) else None);c.set_editor_property('override_materials',orig_slots);assert c.get_material(idx)==oldmat
        l.set_level_viewport_fov(orig,k);l.set_level_viewport_camera_info(old[0],old[1],k);l.editor_set_game_view(game,k);l.editor_invalidate_viewports()
    return nm

def main():
    from PIL import Image,ImageDraw,ImageFont
    from editor import Client,call_editor
    by=registry();phase=sys.argv[1];ids=sys.argv[2:];dest=OUT/phase
    c=Client('http://127.0.0.1:8000/mcp',timeout=150)
    try:
        c.initialize()
        for nm in ids:
            v=by[nm if nm in by else 'wulin.'+nm];nm=v['id']
            ref=REF/v['reference']['file'];pic=Image.open(ref).convert('RGB')
            src=f"import runpy\ncap=runpy.run_path({Path(__file__).as_posix()!r})['shoot']\nstr(await cap(call_tool,{v!r},{pic.width/pic.height!r},{phase!r}))"
            call_editor(c,src);q=json.loads((dest/(nm+'.json')).read_text(encoding='utf8'))
            frame=Image.open(dest/(nm+'.png')).convert('RGB').crop(q['crop']);frame.save(dest/(nm+'_fit.png'))
            w=min(pic.width,900);h=round(w*pic.height/pic.width)
            sp=Image.new('RGB',(w*2+6,h+36),(31,34,35));sp.paste(pic.resize((w,h),Image.Resampling.LANCZOS),(0,36));sp.paste(frame.resize((w,h),Image.Resampling.LANCZOS),(w+6,36))
            dr=ImageDraw.Draw(sp);ft=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17)
            dr.text((10,6),'实拍  /  '+ref.name,fill='white',font=ft);dr.text((w+16,6),'Unreal  /  '+nm+'  /  '+phase,fill='white',font=ft);sp.save(dest/(nm+'_compare.jpg'),quality=94)
            print(nm,frame.size,flush=True)
    finally:c.close()
if __name__=='__main__':main()
