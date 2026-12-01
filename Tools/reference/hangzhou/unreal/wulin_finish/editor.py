"""Run the Wulin delivery tasks sequentially in the designated live editor."""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'Data/City/raw/research/wulin_landmark_models'))
from replay_wulin_editor import Client,call_editor

def invoke(source):
    c=Client('http://127.0.0.1:8000/mcp',timeout=300)
    try:
        c.initialize()
        return call_editor(c,source)
    finally:c.close()

if __name__=='__main__':
    cmd=sys.argv[1]
    if cmd=='eval':print(invoke(sys.argv[2]))
    else:
        p=(Path(__file__).parent/(cmd+'.py')).resolve()
        code=f"import runpy,traceback\ntry:\n    wf_result=str(runpy.run_path({p.as_posix()!r})['main'](*{sys.argv[2:]!r}))\nexcept Exception:\n    wf_result='FAILED: '+traceback.format_exc()\nwf_result"
        ans=invoke(code);print(ans)
        if 'FAILED: Traceback' in ans:sys.exit(1)
