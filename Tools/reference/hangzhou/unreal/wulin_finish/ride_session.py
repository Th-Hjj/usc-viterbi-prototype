"""Run the registered PIE rides and capture support; the editor is left out of Play mode."""
import ast,json,sys
from pathlib import Path
from editor import Client,call_editor,ROOT
SRC=ROOT/'Data/City/raw/research/wulin_details/drive_wulin_routes.py'
sys.path.insert(0,str(SRC.parent))
from drive_wulin_routes import ROUTES,RESULT
def main():
    c=Client('http://127.0.0.1:8000/mcp',timeout=100);entered=False
    setup=ROOT/'Game/Saved/Setup/WulinFinish'
    try:
        c.initialize()
        from replay_wulin_editor import verify_editor_context
        verify_editor_context(c)
        # This wrapper's fresh run is distinct from any previous project handback.
        temp=setup/'live_rides.json';temp.write_text('{}',encoding='utf8')
        call_editor(c,"await call_tool('EditorToolset.EditorAppToolset.StartPIE')\nimport asyncio,unreal\n"
                    "for _ in range(80):\n    wf_world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()\n"
                    "    if wf_world and unreal.GameplayStatics.get_player_pawn(wf_world,0):break\n    await asyncio.sleep(.10)\n"
                    "del wf_world\nstr(True)")
        entered=True
        for route in ROUTES:
            for _ in range(25):
                cmd=f"import runpy,pathlib\nwf_drive=runpy.run_path({SRC.as_posix()!r})['drive_segment']\nwf_drive.__globals__['RESULT']=pathlib.Path({temp.as_posix()!r})\nstr(await wf_drive({route!r}))"
                outcome,progress,error=ast.literal_eval(call_editor(c,cmd))
                print(route,outcome,progress,error,flush=True)
                if outcome!='driving':break
            else:raise RuntimeError('Route exceeded its time budget: '+route)
        snapshot=temp.read_bytes()
        if RESULT.exists() and RESULT.read_bytes()!=snapshot:
            backup=setup/'preexisting_project_ride_results.json'
            if not backup.exists():backup.write_bytes(RESULT.read_bytes())
        RESULT.write_bytes(snapshot)
    finally:
        try:
            if entered:call_editor(c,"await call_tool('EditorToolset.EditorAppToolset.StopPIE')\nstr(True)")
        finally:c.close()
if __name__=='__main__':main()
