"""Recover the actual roof directions and the 017 long-lens pose from stable photographed features."""
import math,json
import numpy as np
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[3]
REF=Path('E:/HangzhouDeliveryData/refs/wulin')
LOOK=ROOT/'Data/City/overrides/wulin'
def rd(p):return json.loads(p.read_text(encoding='utf8'))
def registry():return {v['id']:v for p in (ROOT/'Data/City/views/wulin').glob('*.json') for v in rd(p)['views']}
def basis(v):
    h,p,r=np.radians([v['heading_deg'],v['pitch_deg'],v.get('roll_deg',0)])
    D=np.array([np.sin(h)*np.cos(p),np.cos(h)*np.cos(p),np.sin(p)])
    R=np.array([np.cos(h),-np.sin(h),0]);U=np.cross(R,D)
    return D,R*np.cos(r)-U*np.sin(r),U*np.cos(r)+R*np.sin(r)
def inv(v,w,h,uv,z):
    D,R,U=basis(v);cx,cy=v.get('principal_point_fraction',[.5,.5]);f=w*.5/math.tan(math.radians(v['fov_deg']/2))
    ray=D+R*(uv[0]-cx*w)/f+U*(cy*h-uv[1])/f;C=np.array(v['xyz']);return C+ray*((z-C[2])/ray[2])
def proj(v,w,h,xyz):
    D,R,U=basis(v);cx,cy=v.get('principal_point_fraction',[.5,.5]);f=w*.5/math.tan(math.radians(v['fov_deg']/2));q=np.array(xyz)-np.array(v['xyz'])
    return np.stack((cx*w+f*(q@R)/(q@D),cy*h-f*(q@U)/(q@D)),axis=-1)
def least(fn,p):
    p=np.array(p,dtype=float);damp=.05
    for _ in range(80):
        a=fn(p);J=np.column_stack([(fn(p+np.eye(1,len(p),j)[0]*.0001)-a)/.0001 for j in range(len(p))])
        d=np.linalg.lstsq(np.vstack((J,np.eye(len(p))*damp)),np.r_[-a,np.zeros(len(p))],rcond=None)[0]
        if np.linalg.norm(d)<1e-7:break
        if np.linalg.norm(fn(p+d))<np.linalg.norm(a):p+=d;damp=max(.0001,damp*.6)
        else:damp*=2.5
    return p
def main():
    v=registry();vc=v['wulin.mall-walk.frame-240'];cal=rd(ROOT/'Data/City/raw/research/wulin_details/center_forecourt_stone_and_beds.json')
    # Front valance and higher ridge of the two independent awnings. Values in the original 1920 x 1080.
    roofs=[]
    for name,pts in [('east',[(425,510),(664,508),(651,591),(397,597)]),('west',[(742,510),(991,514),(1066,598),(731,591)])]:
        q=np.array([inv(vc,1920,1080,p,z) for p,z in zip(pts,[-3.47,-3.47,-4.10,-4.10])]);print('canopy',name,q.round(2))
        roofs.append({'name':name,'photo_px':pts,'ridge_and_front_xy_if_old_height':q[:,:2].round(3).tolist()})
    # Independent crown location from the original overhead relative to its ground-plane homography.
    M=np.asarray(cal['calibration']['013_photo_to_xy'])
    pix=np.array([[700,489,1],[713,421,1],[770,440,1],[684,464,1]])
    print('013 landmarks', (pix@M.T).round(2))
    # Identify seats by the measured order: two with trunks on their own left, plus one small dark seat.
    xy=np.array([s['local_xy'] for s in cal['stone_seats']]+[s['as_built_local_xy'] for s in cal['visible_tree_bases'][:2]])
    xyz=np.vstack((np.c_[xy,np.zeros(len(xy))],[[128.5,232.0,7.18],[130.96,230.88,0]]))
    uv=np.array([(727,620),(247,586),(407,570),(148,535),(290,620),(190,551),(437,251),(565,497)])
    initial={**v['wulin.center.winter-silver-sculpture'],'xyz':[135.,190.,1.6],'heading_deg':353.,'pitch_deg':4.,'fov_deg':57.,
             'notes':'Original broad provisional 017 lens; frozen solely for comparison with the more constrained fit.'}
    def cam(p):return {'xyz':[p[0],p[1],p[2]],'heading_deg':p[3]%360,'pitch_deg':p[4],'fov_deg':np.clip(p[5],5.,100.)}
    def residual(p):return np.r_[((proj(cam(p),960,640,xyz)-uv)*np.array([1,.65,.65,0,1,0,.75,.45])[:,None]).ravel(),(p[2]-1.35)*12,p[4]*.32]
    p=least(residual,[134.,177.,1.57,-4.,1.2,35.])
    camera=cam(p);old=proj(initial,960,640,xyz);new=proj(camera,960,640,xyz)
    fit={'original':initial,'candidate':camera,'control_xy':xy.tolist(),'picked_native_uv':uv.tolist(),'old_uv':old.round(2).tolist(),'fitted_uv':new.round(2).tolist(),
         'rms_each_coordinate_px':[round(np.mean((a-uv)**2)**.5,2) for a in (old,new)],'predicted_sculpture_centre_foot_head_uv':proj(camera,960,640,[(130.96,230.88,0),(128.6,231.35,7.15)]).round(2).tolist()}
    print('017',fit)
    fit['initial_ground_controls_xyz_m']=xyz.tolist()
    fit['withheld_indices']=[3,5]
    data={'017':fit,'240':roofs,'013':{'pixels':pix[:,:2].tolist(),'homography_xy':(pix@M.T)[:,:2].round(3).tolist()},'notes':'017 用三块坐石、一处树脚、银像盔顶与底部估计同一摄影点。另一个树脚和最远座石只检查，不参与拟合；远石身份有遮挡。013 的离地头、背存在视差。240 檐脊与冬夏俯视及最后梯跑净空共同约束。'}
    (LOOK/'finish_photo_controls.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':main()
