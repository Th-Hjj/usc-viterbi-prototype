"""Neutral-Lighting LookDev Calibration Rig (Macbeth 24-Patch ColorChecker + 4 Reference Spheres) for UE 5.9 (CAL-01).

Builds pure physical, zero-compression calibration materials under /Game/USC/Materials/LookDev/:
  - M_LookDev_CalibSurface  (parameterised Linear BaseColor / Roughness / Metallic, zero emissive)
  - M_LookDev_ColorChecker  (procedural 6x4 Macbeth 24-patch ColorChecker in exact sRGB->Linear values, Roughness 0.82)

Spawns (or cleanly removes) a portable rider-eye-height calibration rig tagged `USC.LookDevRig`:
  - 4 spheres (4% Charcoal, 18% Middle Grey, 72% White, 100% Chrome Mirror) at z = 1.45 m
  - 1 Macbeth 24-patch board (1.20 m x 0.80 m) directly beside the spheres

Usage inside Unreal Editor (MCP execute_python):
    import runpy
    rig = runpy.run_path(r"E:\\USCViterbi\\Tools\\unreal\\setup_lookdev_calibration_rig.py")
    res = rig["spawn_rig"](anchor_xy=(-18.0, -252.0), heading_deg=90.0)
    # Inspect / capture under clear_afternoon, then clean up so the level stays pristine:
    rig["clear_rig"]()
"""

import json
import math
from pathlib import Path

import unreal

REPO = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO / "Data/LookDev/pbr_calibration_contract.json"
MAT_DIR = "/Game/USC/Materials/LookDev"
RIG_TAG = "USC.LookDevRig"
RIG_FOLDER = "USC/LookDevRig"

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
TYPES = unreal.CustomMaterialOutputType


def _srgb_to_linear(v_255: int) -> float:
    c = float(v_255) / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _get_or_create_mat(name: str) -> unreal.Material:
    _ensure_dir(MAT_DIR)
    path = f"{MAT_DIR}/{name}"
    if EAL.does_asset_exist(path):
        mat = unreal.load_asset(path)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew()
        )
    if not isinstance(mat, unreal.Material):
        raise RuntimeError(f"Failed to load/create {path}")
    MEL.delete_all_material_expressions(mat)
    return mat


def build_calibration_materials() -> dict:
    """Create/rebuild M_LookDev_CalibSurface, M_LookDev_ColorChecker, and 4 sphere MICs."""
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    rig_cfg = contract["calibration_rig"]

    # 1. Pure neutral PBR surface master (zero emissive, zero weather tint)
    m_surf = _get_or_create_mat("M_LookDev_CalibSurface")
    bc = MEL.create_material_expression(m_surf, unreal.MaterialExpressionVectorParameter, -450, -120)
    bc.set_editor_property("parameter_name", "BaseColor")
    bc.set_editor_property("default_value", unreal.LinearColor(0.18, 0.18, 0.18, 1.0))
    rg = MEL.create_material_expression(m_surf, unreal.MaterialExpressionScalarParameter, -450, 80)
    rg.set_editor_property("parameter_name", "Roughness")
    rg.set_editor_property("default_value", 0.85)
    mt = MEL.create_material_expression(m_surf, unreal.MaterialExpressionScalarParameter, -450, 220)
    mt.set_editor_property("parameter_name", "Metallic")
    mt.set_editor_property("default_value", 0.0)
    MEL.connect_material_property(bc, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(rg, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(mt, "", MP.MP_METALLIC)
    MEL.layout_material_expressions(m_surf)
    MEL.recompile_material(m_surf)
    EAL.save_loaded_asset(m_surf, False)

    # 2. Procedural 6x4 Macbeth 24-Patch ColorChecker in exact Linear RGB
    m_cc = _get_or_create_mat("M_LookDev_ColorChecker")
    m_cc.set_editor_property("two_sided", True)
    uv = MEL.create_material_expression(m_cc, unreal.MaterialExpressionTextureCoordinate, -750, 0)
    patches = rig_cfg["macbeth_24_srgb"]
    lin_entries = [
        f"float3({_srgb_to_linear(r):.5f}, {_srgb_to_linear(g):.5f}, {_srgb_to_linear(b):.5f})"
        for r, g, b in patches
    ]
    hlsl = (
        "float3 P[24] = {\n  "
        + ",\n  ".join(lin_entries)
        + "\n};\n"
        "// Plane rotated pitch=+90 maps local Y -> horizontal (col), local X -> vertical (row)\n"
        "float2 g = saturate(float2(UV.y, UV.x)) * float2(6.0, 4.0);\n"
        "int col = clamp((int)floor(g.x), 0, 5);\n"
        "int row = clamp((int)floor(g.y), 0, 3);\n"
        "float2 f = frac(g);\n"
        "float border = step(0.08, f.x) * step(f.x, 0.92) * step(0.08, f.y) * step(f.y, 0.92);\n"
        "float3 card = P[row * 6 + col];\n"
        "return lerp(float3(0.032, 0.032, 0.032), card, border);\n"
    )
    cu = MEL.create_material_expression(m_cc, unreal.MaterialExpressionCustom, -420, -40)
    cu.set_editor_property("description", "Macbeth24Linear")
    cu.set_editor_property("code", hlsl)
    cu.set_editor_property("output_type", TYPES.CMOT_FLOAT3)
    pin = unreal.CustomInput()
    pin.set_editor_property("input_name", "UV")
    cu.set_editor_property("inputs", [pin])
    MEL.connect_material_expressions(uv, "", cu, "UV")
    r_cc = MEL.create_material_expression(m_cc, unreal.MaterialExpressionConstant, -420, 140)
    r_cc.set_editor_property("r", 0.82)
    m_cc_z = MEL.create_material_expression(m_cc, unreal.MaterialExpressionConstant, -420, 240)
    m_cc_z.set_editor_property("r", 0.0)
    MEL.connect_material_property(cu, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(r_cc, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(m_cc_z, "", MP.MP_METALLIC)
    MEL.layout_material_expressions(m_cc)
    MEL.recompile_material(m_cc)
    EAL.save_loaded_asset(m_cc, False)

    # 3. 4 Reference sphere MICs
    sphere_mats = {}
    for sp in rig_cfg["spheres"]:
        mi_name = f"MI_LookDev_{sp['name']}"
        mi_path = f"{MAT_DIR}/{mi_name}"
        if EAL.does_asset_exist(mi_path):
            mi = unreal.load_asset(mi_path)
        else:
            mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
                mi_name, MAT_DIR, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
            )
        MEL.set_material_instance_parent(mi, m_surf)
        rgb = sp["linear_rgb"]
        MEL.set_material_instance_vector_parameter_value(mi, "BaseColor", unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", float(sp["roughness"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", float(sp["metallic"]))
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi, False)
        sphere_mats[sp["name"]] = mi_path

    return {
        "surface_master": m_surf.get_path_name(),
        "color_checker": m_cc.get_path_name(),
        "sphere_mics": sphere_mats,
    }


def clear_rig() -> int:
    """Remove all spawned USC.LookDevRig actors from the open level."""
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for actor in list(ea.get_all_level_actors()):
        if RIG_TAG in [str(t) for t in actor.tags]:
            ea.destroy_actor(actor)
            removed += 1
    return removed


def spawn_rig(anchor_xy=(-18.0, -252.0), heading_deg=90.0, z_m=0.0) -> dict:
    """Spawn the 4 reference spheres + Macbeth 24-patch board facing `heading_deg` (compass ENU)."""
    mats = build_calibration_materials()
    clear_rig()

    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    sphere_mesh = unreal.load_asset("/Engine/BasicShapes/Sphere")
    plane_mesh = unreal.load_asset("/Engine/BasicShapes/Plane")
    if not sphere_mesh or not plane_mesh:
        raise RuntimeError("Missing /Engine/BasicShapes/Sphere or Plane")

    # Facing direction in UE coordinates: yaw = heading_deg - 90
    yaw_deg = float(heading_deg) - 90.0
    rad = math.radians(yaw_deg)
    # Right vector perpendicular to forward (cos, sin, 0) in UE XY: (-sin, cos, 0)
    rx, ry = -math.sin(rad), math.cos(rad)
    ax_cm, ay_cm, az_cm = 100.0 * float(anchor_xy[0]), -100.0 * float(anchor_xy[1]), 100.0 * float(z_m)

    spawned = []
    sphere_names = ["Charcoal_4pct", "MidGrey_18pct", "White_72pct", "Chrome_100pct"]
    offsets_cm = [-110.0, -60.0, -10.0, 40.0]

    for name, off in zip(sphere_names, offsets_cm):
        loc = unreal.Vector(ax_cm + rx * off, ay_cm + ry * off, az_cm + 145.0)
        actor = ea.spawn_actor_from_class(unreal.StaticMeshActor, loc, unreal.Rotator(0.0, 0.0, yaw_deg))
        actor.set_actor_label(f"lookdev_sphere_{name}")
        actor.set_folder_path(RIG_FOLDER)
        actor.tags = [RIG_TAG]
        smc = actor.static_mesh_component
        smc.set_mobility(unreal.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sphere_mesh)
        smc.set_material(0, unreal.load_asset(mats["sphere_mics"][name]))
        smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        actor.set_actor_scale3d(unreal.Vector(0.38, 0.38, 0.38))
        spawned.append(actor.get_actor_label())

    # Macbeth ColorChecker vertical plane (1.20 m wide x 0.80 m tall) facing forward (+yaw_deg)
    cc_off = 135.0
    cc_loc = unreal.Vector(ax_cm + rx * cc_off, ay_cm + ry * cc_off, az_cm + 145.0)
    # Engine BasicShapes/Plane faces +Z; pitch=+90 rotates +Z to +X (forward along heading_deg)
    cc_rot = unreal.Rotator(roll=0.0, pitch=90.0, yaw=yaw_deg)
    cc_actor = ea.spawn_actor_from_class(unreal.StaticMeshActor, cc_loc, cc_rot)
    cc_actor.set_actor_label("lookdev_macbeth_colorchecker")
    cc_actor.set_folder_path(RIG_FOLDER)
    cc_actor.tags = [RIG_TAG]
    smc = cc_actor.static_mesh_component
    smc.set_mobility(unreal.ComponentMobility.MOVABLE)
    smc.set_static_mesh(plane_mesh)
    smc.set_material(0, unreal.load_asset(mats["color_checker"]))
    smc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    # Plane is 100x100 cm; pitch=-90 maps local X to vertical (-Z) and local Y to horizontal
    cc_actor.set_actor_scale3d(unreal.Vector(0.80, 1.20, 1.0))
    spawned.append(cc_actor.get_actor_label())

    return {"materials": mats, "spawned": spawned, "anchor_xy": list(anchor_xy), "heading_deg": heading_deg}


if __name__ == "__main__":
    RESULT = build_calibration_materials()
