"""Finalize only the current deliverable, with a clean reopen and a file-based handoff."""
from editor import invoke,ROOT
from pathlib import Path
import subprocess,sys,ast
HERE=Path(__file__).resolve().parent
def call(*args):
    s=invoke(f"import runpy,traceback\ntry:\n    answer=str(runpy.run_path({(HERE/'install.py').as_posix()!r})['main'](*{list(args)!r}))\nexcept Exception:\n    answer=traceback.format_exc()\nanswer")
    print(s,flush=True);return s
def main():
    call('gallery_rail')
    call('weather','clear_afternoon')
    call('reopen')
    result=ast.literal_eval(call('validate','closeout'))
    if result['failures'] or result['dirty']:raise RuntimeError(result)
    subprocess.run([sys.executable,'-X','utf8',str(HERE/'cameras.py'),'final','mall-walk.frame-240','mall-walk.frame-192'],check=True)
    call('present')
    subprocess.run([sys.executable,'-X','utf8',str(HERE/'handoff.py')],check=True)
if __name__=='__main__':main()
