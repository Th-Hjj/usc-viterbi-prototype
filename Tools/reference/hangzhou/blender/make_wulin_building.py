"""Build an asset's surveyed, metred building components. HZD_LANDMARK_PASS=massing for the silhouette review."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from wulin_mesh import begin,finish
from wulin_landmark_geometry import uv_metres

if __name__=='__main__':
    path,asset,mesh=begin()
    mesh.uv_faces={}
    from wulin_commercial_buildings import has_facade_plugin
    if asset['asset_id']=='lm_zhejiang_exhibition_hall' and not has_facade_plugin(asset['asset_id']):
        from wulin_exhibition_hall import make
    else:
        from wulin_commercial_buildings import make
    make(mesh,asset)
    finish(path,asset,mesh,200000,lambda obj:uv_metres(mesh,obj))
