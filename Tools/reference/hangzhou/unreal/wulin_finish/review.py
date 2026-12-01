"""Capture native Unreal photo evidence in one serial session; always restore clear afternoon."""
from pathlib import Path
import sys,subprocess,json
from editor import invoke,ROOT
HERE=Path(__file__).parent
GROUPS={
 'clear_afternoon':('final','guoda-city-plaza.plaza-gps center.south-entrance mall-walk.frame-240 mall-walk.frame-192 detail-study.garden center.winter-silver-sculpture hangzhou-center.forecourt garage-west.curb metro-a.front passage.department-c-north detail-study.median plane-west-bike baida.street-west ring-drone deptstore-corner hangzhou-theatre.east-aerial zhejiang-grand-hotel.upper-oblique hanglung-north.north-forecourt-west-lane'),
 'twilight':('final','garden.stair-lights detail-study.theatre-twilight hangzhou-tower-a.east-blue hangzhou-tower-b.east-night kunhe-center.south-front-night-2026 guoda-city-plaza.east-corner wulin-fountain.pan-gold wulin-fountain.pan-magenta zhejiang-exhibition-hall.festival-night'),
 'overcast_rain':('final','wulin-fountain.statues-937'),
 'rain_night':('rain_night','deptstore-corner guoda-city-plaza.plaza-gps center.south-entrance')}
def weather(key):
    return invoke(f"import runpy\nstr(runpy.run_path({(HERE/'install.py').as_posix()!r})['main']('weather',{key!r}))")
def main():
    try:
        for key,(phase,items) in GROUPS.items():
            if '--last-four' in sys.argv:
                if key=='clear_afternoon':continue
                if key=='twilight':items='zhejiang-exhibition-hall.festival-night'
            elif len(sys.argv)>1 and key not in sys.argv[1:]:continue
            print(key,weather(key),flush=True)
            subprocess.run([sys.executable,'-X','utf8',str(HERE/'cameras.py'),phase,*items.split()],check=True)
    finally:print('RESTORED',weather('clear_afternoon'),flush=True)
if __name__=='__main__':main()
