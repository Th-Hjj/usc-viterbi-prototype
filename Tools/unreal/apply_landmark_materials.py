"""Run in USCViterbi with USC_ASSET_MANIFEST=Art/Source/landmarks/<id>/asset.json.
Prepare the named MICs before first import, then rerun after every import to bind and verify.
"""
import json
import os
import runpy
from pathlib import Path
import unreal

ROOT=Path(__file__).resolve().parents[2]
LIB=unreal.MaterialEditingLibrary

def main():
    manifest=(ROOT/os.environ['USC_ASSET_MANIFEST']).resolve()
    if not manifest.is_relative_to(ROOT/'Art/Source/landmarks'):
        raise ValueError(str(manifest))
    asset=json.loads(manifest.read_text(encoding='utf-8'))
    folder=asset['ue']['content_path']
    assert folder=='/Game/USC/Assets/landmarks/'+asset['asset_id']
    mesh_path=folder+'/'+asset['ue']['asset_name']
    library=unreal.EditorAssetLibrary
    mesh=unreal.load_asset(mesh_path) if library.does_asset_exist(mesh_path) else None
    existing={str(s.material_slot_name):i for i,s in enumerate(mesh.static_materials)} if mesh else {}
    bound=[]
    for slot in asset['material_slots']:
        name=slot['name']
        path=folder+'/'+name
        assert slot['ue_material']==path
        look=slot['look']
        assert look['evidence'].strip()
        material=unreal.load_asset('/Game/USC/Materials/Landmark/'+look['parent'])
        assert isinstance(material,unreal.Material)
        inst=unreal.load_asset(path) if library.does_asset_exist(path) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,unreal.MaterialInstanceConstant,unreal.MaterialInstanceConstantFactoryNew())
        if not isinstance(inst,unreal.MaterialInstanceConstant):
            raise TypeError(path)
        LIB.set_material_instance_parent(inst,material)
        LIB.clear_all_material_instance_parameters(inst)
        scalars={str(n) for n in LIB.get_scalar_parameter_names(material)}
        vectors={str(n) for n in LIB.get_vector_parameter_names(material)}
        params=look['params']
        if set(params)!=(scalars|vectors):
            raise ValueError((name, sorted((scalars|vectors)-set(params)), sorted(set(params)-(scalars|vectors))))
        for key,value in params.items():
            if key in scalars:
                LIB.set_material_instance_scalar_parameter_value(inst,key,float(value))
            else:
                LIB.set_material_instance_vector_parameter_value(inst,key,unreal.LinearColor(*value,1.0))
        LIB.update_material_instance(inst)
        for key,value in params.items():
            if key in scalars:
                assert abs(LIB.get_material_instance_scalar_parameter_value(inst,key)-value)<.001,(path,key)
            else:
                actual=LIB.get_material_instance_vector_parameter_value(inst,key)
                assert max(abs(a-b) for a,b in zip((actual.r,actual.g,actual.b),value))<.001,(path,key)
        assert inst.parent==material and library.save_loaded_asset(inst,False)
        if name in existing:
            mesh.set_material(existing[name],inst)
            assert mesh.get_material(existing[name])==inst
        bound.append(name)
    if mesh:
        assert library.save_loaded_asset(mesh,False)
        if asset['ue'].get('split_translucency'):
            runpy.run_path(str(Path(__file__).with_name('landmark_render_parts.py')))['refresh'](asset)
    return {'mesh':mesh_path,'existing_slots':list(existing),'prepared':bound}
RESULT=main()
