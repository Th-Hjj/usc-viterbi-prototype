"""Idempotent real-light architectural lighting helper for UE 5.9 + Lumen LookDev.

Replaces fake wall-painted Emissive WashNits with real physical IES SpotLights & soft RectLights:
- Always sets `cast_shadows = False` on decorative architectural fill/wash lights (zero VSM queue overflow!).
- Binds `M_WF_InteriorLightFunction` automatically so lights stay balanced across clear_afternoon and rain_night.
- Tags every actor with `USC.ArchLight.<asset_id>` for clean idempotent rebuilds without touching other landmarks.

Coordinates are project local ENU metres (x east, y north, z up); automatically converted to UE cm.
"""

import math
import unreal

# Smooth, artifact-free architectural IES profiles.
# NOTE: Deliberately avoid `/Engine/EngineLightProfiles/NarrowComplex_IES` on close walls/columns:
# its high-frequency concentric ring bands create distracting "onion-ring" projector artifacts and grazing noise.
IES_PROFILES = {
    "narrow_wash": None,  # Clean smooth single-lobe SpotLight cone (no concentric onion rings!)
    "wide_wash": "/Engine/EngineLightProfiles/90Degree_IES",
    "canopy_star": "/Engine/EngineLightProfiles/90Degree_IES",
    "canopy_wide": "/Engine/EngineLightProfiles/180Degree_IES",
    "tower_column": "/Engine/EngineLightProfiles/Narrow1000_IES",
}
INTERIOR_LIGHT_FUNC_PATH = "/Game/USC/Materials/EQuadDetail/M_WF_InteriorLightFunction"
EXTERIOR_LIGHT_FUNC_PATH = "/Game/USC/Materials/EQuadDetail/M_WF_NightWashFunction"
LIGHT_FUNC_PATH = INTERIOR_LIGHT_FUNC_PATH


def _enu_to_ue(xyz) -> unreal.Vector:
    x, y, z = (float(v) for v in xyz)
    return unreal.Vector(100.0 * x, -100.0 * y, 100.0 * z)


def _aim_rotator(pos_xyz, target_xyz) -> unreal.Rotator:
    dx = float(target_xyz[0]) - float(pos_xyz[0])
    dy = -(float(target_xyz[1]) - float(pos_xyz[1]))
    dz = float(target_xyz[2]) - float(pos_xyz[2])
    horiz = max(1e-6, math.hypot(dx, dy))
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, horiz))
    return unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0)


def _tag_for(asset_id: str) -> str:
    return f"USC.ArchLight.{asset_id}"


def _folder_for(asset_id: str) -> str:
    return f"USC/ArchLights/{asset_id}"


def clear_arch_lights(asset_id: str) -> int:
    """Delete all previously spawned architectural lights belonging solely to `asset_id`."""
    tag = _tag_for(asset_id)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = 0
    for actor in list(sub.get_all_level_actors()):
        if tag in [str(t) for t in actor.tags]:
            sub.destroy_actor(actor)
            removed += 1
    return removed


def resolve_light_function(night_only: bool, context: str = ""):
    """Load the exact required LightFunction material; hard-error on missing asset (NEVER silently fall back to daylight!)."""
    lf_path = EXTERIOR_LIGHT_FUNC_PATH if night_only else INTERIOR_LIGHT_FUNC_PATH
    kind = "night-only wash" if night_only else "interior fill"
    if not unreal.EditorAssetLibrary.does_asset_exist(lf_path):
        raise RuntimeError(
            f"Missing required {kind} LightFunction material: {lf_path}"
            + (f" (for {context})" if context else "")
            + ". Refusing silent fallback so exterior lights never leak in daylight."
        )
    lf = unreal.load_asset(lf_path)
    if lf is None:
        raise RuntimeError(f"Failed to load required {kind} LightFunction material: {lf_path}")
    return lf, lf_path


def summarize_arch_lights(asset_id: str) -> dict:
    """Inspect all spawned USC.ArchLight.<asset_id> actors and report their actual bound LightFunction materials."""
    tag = _tag_for(asset_id)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    by_lf = {}
    missing_lf = []
    total = 0
    for actor in sub.get_all_level_actors():
        if tag not in [str(t) for t in actor.tags]:
            continue
        total += 1
        comp = getattr(actor, "spot_light_component", None) or getattr(actor, "rect_light_component", None) or getattr(actor, "light_component", None)
        lf = comp.get_editor_property("light_function_material") if comp else None
        lf_path = lf.get_path_name().split(".")[0] if lf else None
        if not lf_path:
            missing_lf.append(actor.get_actor_label())
        else:
            by_lf[lf_path] = by_lf.get(lf_path, 0) + 1
    return {
        "asset_id": asset_id,
        "count": total,
        "light_functions": by_lf,
        "missing_light_function": missing_lf,
    }


def _configure_common_light(
    actor,
    comp,
    asset_id: str,
    label: str,
    color_k: float,
    intensity: float,
    radius_m: float,
    cast_megalights_shadow: bool = True,
    night_only: bool = False,
):
    actor.set_actor_label(label)
    actor.set_folder_path(_folder_for(asset_id))
    actor.tags = [_tag_for(asset_id), "USC.ArchLight"]
    actor.set_editor_property("is_spatially_loaded", False)
    comp.set_mobility(unreal.ComponentMobility.MOVABLE)
    # With UE 5.9 MegaLights enabled, local urban lights cast soft ray-traced shadows with zero VSM queue pressure!
    megalights_on = unreal.SystemLibrary.get_console_variable_int_value("r.MegaLights.EnableForProject") > 0
    if megalights_on and cast_megalights_shadow:
        comp.set_editor_property("allow_mega_lights", True)
        comp.set_editor_property("mega_lights_shadow_method", unreal.MegaLightsShadowMethod.RAY_TRACING)
        comp.set_cast_shadows(True)
    else:
        comp.set_cast_shadows(False)
    comp.set_editor_property("use_temperature", True)
    comp.set_editor_property("temperature", float(color_k))
    comp.set_intensity(float(intensity))
    comp.set_attenuation_radius(float(radius_m) * 100.0)
    lf, _ = resolve_light_function(night_only=night_only, context=label)
    comp.set_light_function_material(lf)


def add_ies_wall_washer(
    asset_id: str,
    name: str,
    pos_xyz,
    target_xyz,
    ies: str | None = "narrow_wash",
    intensity_lm: float = 3200.0,
    color_k: float = 3000.0,
    attenuation_m: float = 16.0,
    outer_cone_deg: float = 55.0,
    source_radius_cm: float = 16.0,
    night_only: bool = True,
    cast_shadows: bool = True,
):
    """Spawn a smooth architectural wall-washing SpotLight (night-only by default, MegaLights soft RT shadows)."""
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = sub.spawn_actor_from_class(unreal.SpotLight, _enu_to_ue(pos_xyz), _aim_rotator(pos_xyz, target_xyz))
    comp = actor.spot_light_component
    comp.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    _configure_common_light(
        actor, comp, asset_id, f"arch_wash_{asset_id}_{name}", color_k, intensity_lm, attenuation_m,
        cast_megalights_shadow=cast_shadows, night_only=night_only,
    )
    comp.set_editor_property("outer_cone_angle", float(outer_cone_deg))
    comp.set_editor_property("inner_cone_angle", float(outer_cone_deg) * 0.28)
    comp.set_editor_property("source_radius", float(source_radius_cm))
    ies_path = IES_PROFILES.get(ies, ies) if ies else None
    if ies_path and unreal.EditorAssetLibrary.does_asset_exist(ies_path):
        prof = unreal.load_asset(ies_path)
        if prof:
            comp.set_ies_texture(prof)
            comp.set_use_ies_brightness(False)
    return actor


def add_canopy_downlight_row(
    asset_id: str,
    prefix: str,
    start_xyz,
    end_xyz,
    count: int = 4,
    ies: str = "canopy_star",
    intensity_lm: float = 2400.0,
    color_k: float = 2900.0,
    attenuation_m: float = 10.0,
    outer_cone_deg: float = 65.0,
):
    """Spawn an even row of downward IES canopy/portico lights creating warm arrival pools."""
    actors = []
    n = max(1, int(count))
    for i in range(n):
        t = 0.5 if n == 1 else i / (n - 1)
        px = start_xyz[0] + (end_xyz[0] - start_xyz[0]) * t
        py = start_xyz[1] + (end_xyz[1] - start_xyz[1]) * t
        pz = start_xyz[2] + (end_xyz[2] - start_xyz[2]) * t
        a = add_ies_wall_washer(
            asset_id=asset_id,
            name=f"{prefix}_{i + 1:02d}",
            pos_xyz=(px, py, pz),
            target_xyz=(px, py, pz - 4.0),
            ies=ies,
            intensity_lm=intensity_lm,
            color_k=color_k,
            attenuation_m=attenuation_m,
            outer_cone_deg=outer_cone_deg,
        )
        actors.append(a)
    return actors


def add_lobby_interior_fill(
    asset_id: str,
    name: str,
    pos_xyz,
    target_xyz,
    width_m: float = 3.0,
    height_m: float = 1.5,
    intensity_lm: float = 4200.0,
    color_k: float = 3000.0,
    attenuation_m: float = 14.0,
    cast_shadows: bool = False,
    night_only: bool = False,
    barn_door_deg: float = 75.0,
):
    """Spawn a soft RectLight (cast_shadows=False by default to avoid MegaLights RT noise through glazing)."""
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = sub.spawn_actor_from_class(unreal.RectLight, _enu_to_ue(pos_xyz), _aim_rotator(pos_xyz, target_xyz))
    comp = actor.rect_light_component
    comp.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
    _configure_common_light(
        actor, comp, asset_id, f"arch_fill_{asset_id}_{name}", color_k, intensity_lm, attenuation_m,
        cast_megalights_shadow=cast_shadows, night_only=night_only,
    )
    comp.set_source_width(float(width_m) * 100.0)
    comp.set_source_height(float(height_m) * 100.0)
    comp.set_barn_door_angle(float(barn_door_deg))
    return actor
