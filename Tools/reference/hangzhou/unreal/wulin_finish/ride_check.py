"""PIE follow-up: read actual support under the recorded centre/front/rear axle tracks."""
from install import *
def main():
    context()
    f=ROOT/'Game/Saved/Setup/wulin-pie-rides.json';runs=read(f)
    from validate import ray
    rows={}
    for k,v in runs.items():
        path=v['trace'];absences=[];axles=0;heights=[]
        for i,a in enumerate(path):
            x,y,z=a[1:4];e=path[min(len(path)-1,i+1)];s=path[max(0,i-1)]
            dx=e[1]-s[1];dy=e[2]-s[2];h=math.hypot(dx,dy)
            if h<.015:continue
            for d in (-.52,0,.52):
                px=x+dx/h*d;py=y+dy/h*d
                hit=ray((px,py,z+.09),(px,py,z-2.1))
                if not hit:absences.append([round(px,2),round(py,2),z])
                else:heights.append(round(z-hit['xyz'][2],3))
                axles+=1
        rows[k]=dict(outcome=v['outcome'],progress_m=v['progress_m'],length_m=v['length_m'],max_offset_m=v['max_path_offset_m'],terminal_error_m=v.get('terminal_distance_m'),wheel_and_center_ray_count=axles,unsupported=absences,pawn_pivot_above_support_m=[min(heights),max(heights)] if heights else [])
    write(REPORT/'pie_track_support.json',rows);return {k:[r['outcome'],r['wheel_and_center_ray_count'],len(r['unsupported'])] for k,r in rows.items()}
