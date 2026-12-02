"""Build the weather rig of the open level and apply a weather preset.

Run inside the editor (MCP execute_python with runpy, or -ExecutePythonScript). Environment:
    USC_WEATHER    preset name from weather_presets.json; default is that file's "default"
    USC_DISTRICT   district whose build data places local lights, default "equad"

What it makes:
  1. Sky rig, nine actors tagged USC.Weather: weather_director, weather_key_light (sun, index 0),
     weather_moon_light (index 1), weather_sky_atmosphere, weather_celestial_sky, weather_sky_light,
     weather_fog, weather_clouds, weather_post.
  2. Local lights (street, plaza, canopy fill, fountain), only when Data/City/build/<district>/blockout.json
     exists and lists them. Without that file the level gets the sky rig alone.
  3. The director's site (latitude, longitude, time zone) and presets, copied from weather_presets.json.
     The preset is then applied by C++ AUSCWeatherDirector::ApplyPresetImmediate, the one place the
     lighting formulas live.
"""

import json
import math
import os
from pathlib import Path

import unreal


REPO = Path(__file__).resolve().parents[2]
PRESETS = json.loads((Path(__file__).parent / "weather_presets.json").read_text(encoding="utf-8"))
SITE = PRESETS["site"]
DISTRICT = globals().get("CAPTURE_DISTRICT") or os.environ.get("USC_DISTRICT", "equad")
TAG = "USC.Weather"
TAG_SUN = "USC.Weather.SunLight"
TAG_MOON = "USC.Weather.MoonLight"
TAG_CELESTIAL_SKY = "USC.Weather.CelestialSky"
TAG_STREET = "USC.Weather.StreetLight"
TAG_PLAZA = "USC.Weather.PlazaLight"
TAG_CANOPY = "USC.Weather.CanopyFill"
TAG_FOUNTAIN = "USC.Weather.FountainLight"
COLLECTION = "/Game/USC/Materials/MPC_Weather"
WIND_RAIN_COLLECTION = "/Game/USC/Weather/MPC_WindRain"
CELESTIAL_COLLECTION = "/Game/USC/Weather/MPC_Celestial"
CELESTIAL_SKY_MAT = "/Game/USC/Weather/M_USC_CelestialSky"
CELESTIAL_SKY_MESH = "/Engine/EngineSky/SM_SkySphere"
NIGHT_LIGHT_FUNC_MAT = "/Game/USC/Materials/EQuadDetail/M_WF_NightWashFunction"  # optional; not built in this project yet
STREET_LIGHT_CLASSES = ("primary", "secondary", "tertiary")
STREET_LIGHT_SPACING_M = 40.0
STREET_LIGHT_HEIGHT_M = 9.0
LAMP_ARM_M = 1.5
LAMP_HEAD_HEIGHT_M = 6.35
HUANBEI_ARM_M = 3.1
HUANBEI_HEAD_HEIGHT_M = 11.35
PLAZA_GLOBE_HEIGHT_M = 3.60
BOLLARD_LAMP_HEIGHT_M = 2.80
CANOPY_FILL_HEIGHT_M = 4.6
# Warm 2750K-2900K USC campus acorn lamp color calibrated against USC eQuad dusk/night photos.
STREET_LIGHT_COLOR = (1.0, 0.78, 0.50)
PLAZA_LAMP_COLOR = (1.0, 0.77, 0.48)
CANOPY_FILL_COLOR = (1.0, 0.78, 0.50)


def _megalights_enabled():
    try:
        return unreal.SystemLibrary.get_console_variable_int_value("r.MegaLights.EnableForProject") > 0
    except Exception:
        return False


def _configure_local_light(component, cast_shadows=False, max_draw_cm=22000.0, fade_cm=3500.0, night_func=None):
    ml = _megalights_enabled()
    try:
        component.set_editor_property("allow_mega_lights", True)
    except Exception:
        pass
    if ml and cast_shadows:
        try:
            component.set_editor_property("mega_lights_shadow_method", unreal.MegaLightsShadowMethod.RAY_TRACING)
        except Exception:
            pass
        component.set_editor_property("cast_shadows", True)
    else:
        component.set_editor_property("cast_shadows", False)
    try:
        component.set_editor_property("max_draw_distance", float(max_draw_cm))
        component.set_editor_property("max_distance_fade_range", float(fade_cm))
    except Exception:
        pass
    if night_func is not None:
        try:
            component.set_editor_property("light_function_material", night_func)
        except Exception:
            pass


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


RIG_LABEL_PREFIX = "weather_"
LIGHT_FAMILIES = ("weather_street_light_", "weather_canopy_fill_", "weather_plaza_lamp_", "weather_fountain_light_")


def _tracked_external_actor_packages():
    """Package names of this map's external actors that are committed in git (empty set if git is unavailable)."""
    import subprocess
    try:
        map_name = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).get_current_level().get_package().get_name()
        rel = "Game/Content/__ExternalActors__/" + map_name[len("/Game/"):]
        out = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-z", "--", rel],
                             cwd=str(REPO), capture_output=True, check=True).stdout.decode("utf-8")
    except Exception as exc:
        unreal.log_warning(f"setup_weather: cannot list git-tracked external actors ({exc}); keeping the first loaded copy")
        return set()
    packages = set()
    for path in out.split("\0"):
        if path.endswith(".uasset"):
            packages.add("/Game/" + path[len("Game/Content/"):-len(".uasset")])
    return packages


def _pick_keeper(actors, tracked):
    """One actor per label: a git-tracked one if any (deterministically the lowest package name), else the first."""
    def package_name(actor):
        try:
            return actor.get_package().get_name()
        except Exception:
            return ""
    committed = sorted((a for a in actors if package_name(a) in tracked), key=package_name)
    return committed[0] if committed else actors[0]


def _rig_actor_groups():
    """Every loaded USC.Weather actor grouped by label (duplicates kept, in level order)."""
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    groups = {}
    for actor in editor.get_all_level_actors():
        if unreal.Name(TAG) in actor.get_editor_property("tags"):
            groups.setdefault(actor.get_actor_label(), []).append(actor)
    return groups


def rig_actors(tracked=None):
    """Label -> actor. A duplicated label resolves to the same actor dedupe_rig_actors() would keep, with a warning."""
    groups = _rig_actor_groups()
    duplicated = [label for label, group in groups.items() if len(group) > 1]
    if duplicated:
        if tracked is None:
            tracked = _tracked_external_actor_packages()
        unreal.log_warning(f"setup_weather: {len(duplicated)} rig labels are duplicated (e.g. {duplicated[0]}); run dedupe_rig_actors()")
    return {label: (_pick_keeper(group, tracked) if len(group) > 1 else group[0]) for label, group in groups.items()}


def load_all_rig_actors():
    """Load every weather_* actor of the World Partition level, whatever cell it lives in.

    get_all_level_actors() only returns loaded actors; spatially loaded lights in unloaded cells are
    invisible to it, so without this ensure() spawned a new copy of each such light on every run.
    Loading through the actor-list loader is synchronous and keeps the actors loaded for the session.
    """
    library = getattr(unreal, "WorldPartitionBlueprintLibrary", None)
    if library is None:
        return {"world_partition": False, "descs": 0}
    # A bool-returning UFUNCTION with an out param returns None (False) or the out array (True) in Python.
    descs = library.get_actor_descs()
    if not descs:
        return {"world_partition": False, "descs": 0}
    guids = [desc.guid for desc in descs if str(desc.label).startswith(RIG_LABEL_PREFIX)]
    if guids:
        library.load_actors(guids)
    return {"world_partition": True, "descs": len(guids)}


def dedupe_rig_actors(tracked):
    """Keep exactly one actor per weather_* label and destroy the rest; returns removed counts per family."""
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    removed = {}
    for label, group in _rig_actor_groups().items():
        if len(group) < 2 or not label.startswith(RIG_LABEL_PREFIX):
            continue
        keeper = _pick_keeper(group, tracked)
        family = next((f.rstrip("_") for f in LIGHT_FAMILIES if label.startswith(f)), label)
        for actor in group:
            if actor is not keeper:
                editor.destroy_actor(actor)
                removed[family] = removed.get(family, 0) + 1
    return removed


def rig_family_counts():
    """Loaded weather actors per light family (actor count, not label count) plus the global rig."""
    counts = {f.rstrip("_"): 0 for f in LIGHT_FAMILIES}
    counts["global"] = 0
    for label, group in _rig_actor_groups().items():
        family = next((f.rstrip("_") for f in LIGHT_FAMILIES if label.startswith(f)), "global")
        counts[family] += len(group)
    return counts


def ensure(actors, label, actor_class, location=None, extra_tags=(), spatially_loaded=False):
    wanted_tags = [unreal.Name(TAG)] + [unreal.Name(t) for t in extra_tags]
    if label in actors:
        actor = actors[label]
        changed = False
        if [str(t) for t in actor.get_editor_property("tags")] != [str(t) for t in wanted_tags]:
            actor.modify()
            actor.set_editor_property("tags", wanted_tags)
            changed = True
        if bool(actor.get_editor_property("is_spatially_loaded")) != bool(spatially_loaded):
            if not changed:
                actor.modify()
            actor.set_editor_property("is_spatially_loaded", bool(spatially_loaded))
        return actor
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    actor = editor.spawn_actor_from_class(actor_class, location or unreal.Vector(0, 0, 0))
    require(actor, f"Could not spawn {label}")
    actor.set_actor_label(label)
    actor.set_editor_property("tags", wanted_tags)
    actor.set_editor_property("is_spatially_loaded", bool(spatially_loaded))
    actors[label] = actor
    return actor


def _blockout_data():
    """Blockout build data of the district, or None before the blockout exists."""
    path = REPO / "Data" / "City" / "build" / DISTRICT / "blockout.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def street_light_positions(blockout):
    """Points along the main roads in local metres: (x, y, heading_or_None, arm_m, head_h_m)."""
    props = blockout.get("props", {})
    placed = []
    if props.get("street_lights"):
        for position in props["street_lights"]:
            x, y = position[0], position[1]
            heading = position[2] if len(position) > 2 else None
            placed.append((x, y, heading, LAMP_ARM_M if heading is not None else 0.0,
                           LAMP_HEAD_HEIGHT_M if heading is not None else STREET_LIGHT_HEIGHT_M))
    else:
        build = REPO / "Data" / "City" / "build" / DISTRICT
        roads = json.loads((build / "local.json").read_text(encoding="utf-8"))["layers"]["roads"]
        half_extent = blockout["half_extent_m"]
        widths = {r["id"]: r["carriageway_m"] for r in blockout["roads"]}
        pts = []
        for road in sorted(roads, key=lambda r: r["id"]):
            if road["class"] not in STREET_LIGHT_CLASSES or road.get("tunnel") == "yes" or road["id"] not in widths:
                continue
            offset = widths[road["id"]] / 2 + 1.0
            travelled = STREET_LIGHT_SPACING_M / 2
            side = 1.0
            for (x0, y0), (x1, y1) in zip(road["xy"], road["xy"][1:]):
                length = math.hypot(x1 - x0, y1 - y0)
                while length > 0 and travelled <= length:
                    t = travelled / length
                    nx, ny = -(y1 - y0) / length, (x1 - x0) / length
                    x, y = x0 + (x1 - x0) * t + nx * offset * side, y0 + (y1 - y0) * t + ny * offset * side
                    if max(abs(x), abs(y)) < half_extent - 5 and all(math.hypot(x - px, y - py) > 22.0 for px, py in pts):
                        pts.append((round(x, 2), round(y, 2)))
                        placed.append((round(x, 2), round(y, 2), None, 0.0, STREET_LIGHT_HEIGHT_M))
                    side = -side
                    travelled += STREET_LIGHT_SPACING_M
                travelled -= length

    # Double-arm median lamps, if the blockout lists any (a Hangzhou street type).
    for entry in props.get("prop_huanbei_double_arm_lamp", []):
        x, y, heading = entry[0], entry[1], entry[2]
        placed.append((x, y, heading, HUANBEI_ARM_M, HUANBEI_HEAD_HEIGHT_M))
        placed.append((x, y, (heading + 180.0) % 360.0, HUANBEI_ARM_M, HUANBEI_HEAD_HEIGHT_M))
    return placed


def plaza_lamp_positions(blockout):
    """All plaza acorn globe lamps (3.60 m) and modern pole lamps (2.80 m) in local metres."""
    props = blockout.get("props", {})
    positions = [(p[0], p[1], PLAZA_GLOBE_HEIGHT_M) for p in props.get("prop_plaza_globe_lamp", [])]
    for p in props.get("prop_usc_bollard_lamp", []):
        positions.append((p[0], p[1], BOLLARD_LAMP_HEIGHT_M))
    return positions


def canopy_fill_positions(street_entries):
    """Every second roadside pole gets a soft sidewalk/tree-canopy under-glow point light."""
    fills = []
    for idx, (x, y, heading, arm_m, head_h) in enumerate(street_entries):
        if head_h > 10.0 or idx % 2 != 0:
            continue
        east, north = math.sin(math.radians(heading or 0.0)), math.cos(math.radians(heading or 0.0))
        fills.append((x - east * 0.8, y - north * 0.8, CANOPY_FILL_HEIGHT_M))
    return fills


def build_global_sky_rig(actors):
    """Build the 8 persistent global actors of the level (is_spatially_loaded=False)."""
    key = ensure(actors, "weather_key_light", unreal.DirectionalLight, unreal.Vector(0, 0, 40000), extra_tags=(TAG_SUN,), spatially_loaded=False)
    key.modify()
    key.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    key.light_component.set_editor_property("atmosphere_sun_light_index", 0)
    key.light_component.set_editor_property("forward_shading_priority", 1)

    moon = ensure(actors, "weather_moon_light", unreal.DirectionalLight, unreal.Vector(0, 0, 40500), extra_tags=(TAG_MOON,), spatially_loaded=False)
    moon.modify()
    moon.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    moon.light_component.set_editor_property("atmosphere_sun_light", True)
    moon.light_component.set_editor_property("atmosphere_sun_light_index", 1)
    moon.light_component.set_editor_property("forward_shading_priority", 0)
    moon.light_component.set_editor_property("light_source_angle", 2.0)
    moon.light_component.set_atmosphere_sun_disk_color_scale(unreal.LinearColor(0.0, 0.0, 0.0, 1.0))

    atmo_actor = ensure(actors, "weather_sky_atmosphere", unreal.SkyAtmosphere, spatially_loaded=False)
    atmo_actor.modify()
    atmo = atmo_actor.get_component_by_class(unreal.SkyAtmosphereComponent)
    # Los Angeles / USC calibration: warmer terracotta+concrete ground albedo and thinner coastal inversion aerosol layer.
    atmo.set_editor_property("ground_albedo", unreal.Color(118, 102, 86, 255))
    atmo.set_editor_property("mie_exponential_distribution", 1.1)
    atmo.set_editor_property("mie_anisotropy", 0.76)

    # 204 km radius sky dome, no distance-field or GI cost
    sky_dome = ensure(actors, "weather_celestial_sky", unreal.StaticMeshActor, unreal.Vector(0, 0, 0), extra_tags=(TAG_CELESTIAL_SKY,), spatially_loaded=False)
    sky_dome.modify()
    sky_dome.set_actor_location_and_rotation(unreal.Vector(0.0, 0.0, 0.0), unreal.Rotator(0.0, 0.0, 0.0), False, True)
    sky_dome.set_actor_scale3d(unreal.Vector(5000.0, 5000.0, 5000.0))
    sky_mesh_comp = sky_dome.static_mesh_component
    sky_mesh = unreal.load_asset(CELESTIAL_SKY_MESH)
    if sky_mesh is not None:
        sky_mesh_comp.set_static_mesh(sky_mesh)
    sky_mesh_comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    sky_mesh_comp.set_editor_property("cast_shadow", False)
    sky_mesh_comp.set_editor_property("visible_in_real_time_sky_captures", True)
    sky_mesh_comp.set_editor_property("affect_distance_field_lighting", False)
    sky_mesh_comp.set_editor_property("affect_dynamic_indirect_lighting", False)
    sky_mesh_comp.set_editor_property("visible_in_ray_tracing", False)
    if unreal.EditorAssetLibrary.does_asset_exist(CELESTIAL_SKY_MAT):
        sky_mat = unreal.load_asset(CELESTIAL_SKY_MAT)
        if sky_mat is not None:
            sky_mesh_comp.set_material(0, sky_mat)

    sky = ensure(actors, "weather_sky_light", unreal.SkyLight, unreal.Vector(0, 0, 40000), spatially_loaded=False)
    sky.modify()
    sky.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", True)
    sky.light_component.set_editor_property("lower_hemisphere_is_black", True)

    fog_actor = ensure(actors, "weather_fog", unreal.ExponentialHeightFog, spatially_loaded=False)
    fog_actor.modify()
    fog_comp = fog_actor.get_component_by_class(unreal.ExponentialHeightFogComponent)
    # Los Angeles dry air: softer forward scatter (g=0.55) so clear nights avoid heavy cones while rain_night retains gentle halos.
    fog_comp.set_editor_property("volumetric_fog_scattering_distribution", 0.55)
    fog_comp.set_editor_property("volumetric_fog_distance", 9600.0)
    fog_comp.set_editor_property("volumetric_fog_start_distance", 0.0)
    fog_comp.set_editor_property("volumetric_fog_near_fade_in_distance", 40.0)

    clouds_actor = ensure(actors, "weather_clouds", unreal.VolumetricCloud, spatially_loaded=False)
    clouds_actor.modify()
    vc = clouds_actor.get_component_by_class(unreal.VolumetricCloudComponent)
    # LA mid-high altocumulus/cirrus canvas (4.8 km base, 2.2 km depth) for crisp daytime skies and pink/coral cotton-candy sunsets.
    vc.set_editor_property("layer_bottom_altitude", 4.8)
    vc.set_editor_property("layer_height", 2.2)
    vc.set_editor_property("use_per_sample_atmospheric_light_transmittance", True)
    vc.set_editor_property("ground_albedo", unreal.Color(118, 102, 86, 255))

    post = ensure(actors, "weather_post", unreal.PostProcessVolume, spatially_loaded=False)
    post.modify()
    post.set_editor_property("unbound", True)


def build_district_local_lights(actors):
    """Build spatially-loaded district lights (World Partition streamable + distance culled + GPU NightLightFunction)."""
    blockout = _blockout_data()
    if blockout is None:
        unreal.log_warning(f"setup_weather: no blockout.json for {DISTRICT}; local lights skipped")
        return {"street_lights": 0, "plaza_lamps": 0, "canopy_fills": 0, "fountain_lights": 0}
    ground_z_m = blockout.get("levels_m", {}).get("plaza_and_sidewalk", 0.0)
    editor = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    night_func = unreal.load_asset(NIGHT_LIGHT_FUNC_MAT) if unreal.EditorAssetLibrary.does_asset_exist(NIGHT_LIGHT_FUNC_MAT) else None

    # 1. Street lights (single-arm kerb lamps + Huanbei double-arm median lamps) — World Partition streamable!
    street_entries = street_light_positions(blockout)
    wanted_street = {f"weather_street_light_{i:03d}": p for i, p in enumerate(street_entries)}
    for label in [l for l in actors if l.startswith("weather_street_light_") and l not in wanted_street]:
        editor.destroy_actor(actors.pop(label))
    for label, (x, y, heading, reach, head_h) in wanted_street.items():
        east, north = math.sin(math.radians(heading or 0.0)), math.cos(math.radians(heading or 0.0))
        location = unreal.Vector(100.0 * (x + east * reach), -100.0 * (y + north * reach), 100.0 * (ground_z_m + head_h))
        light = ensure(actors, label, unreal.SpotLight, location, extra_tags=(TAG_STREET,), spatially_loaded=True)
        light.modify()
        light.set_actor_location_and_rotation(location, unreal.Rotator(0, -90, 0), False, True)
        component = light.light_component
        component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        component.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        component.set_editor_property("outer_cone_angle", 76.0 if head_h < 10.0 else 78.0)
        component.set_editor_property("inner_cone_angle", 40.0)
        component.set_editor_property("attenuation_radius", 3000.0 if head_h < 10.0 else 3800.0)
        component.set_editor_property("source_radius", 22.0)
        component.set_editor_property("soft_source_radius", 65.0)
        component.set_editor_property("indirect_lighting_intensity", 1.6)
        _configure_local_light(component, cast_shadows=True, max_draw_cm=28000.0, fade_cm=4000.0, night_func=night_func)
        component.set_light_color(unreal.LinearColor(*STREET_LIGHT_COLOR, 1.0))

    # 2. Plaza bouquet globe lamps
    wanted_plaza = {f"weather_plaza_lamp_{i:03d}": p for i, p in enumerate(plaza_lamp_positions(blockout))}
    for label in [l for l in actors if l.startswith("weather_plaza_lamp_") and l not in wanted_plaza]:
        editor.destroy_actor(actors.pop(label))
    for label, (x, y, z_m) in wanted_plaza.items():
        location = unreal.Vector(100.0 * x, -100.0 * y, 100.0 * (ground_z_m + z_m))
        light = ensure(actors, label, unreal.PointLight, location, extra_tags=(TAG_PLAZA,), spatially_loaded=True)
        light.modify()
        light.set_actor_location(location, False, True)
        component = light.light_component
        component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        component.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        component.set_editor_property("attenuation_radius", 2400.0)
        component.set_editor_property("source_radius", 35.0)
        component.set_editor_property("indirect_lighting_intensity", 1.5)
        _configure_local_light(component, cast_shadows=False, max_draw_cm=20000.0, fade_cm=3000.0, night_func=night_func)
        component.set_light_color(unreal.LinearColor(*PLAZA_LAMP_COLOR, 1.0))

    # 3. Street tree canopy & sidewalk warm under-glow fills
    wanted_canopy = {f"weather_canopy_fill_{i:03d}": p for i, p in enumerate(canopy_fill_positions(street_entries))}
    for label in [l for l in actors if l.startswith("weather_canopy_fill_") and l not in wanted_canopy]:
        editor.destroy_actor(actors.pop(label))
    for label, (x, y, z_m) in wanted_canopy.items():
        location = unreal.Vector(100.0 * x, -100.0 * y, 100.0 * (ground_z_m + z_m))
        light = ensure(actors, label, unreal.PointLight, location, extra_tags=(TAG_CANOPY,), spatially_loaded=True)
        light.modify()
        light.set_actor_location(location, False, True)
        component = light.light_component
        component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        component.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        component.set_editor_property("attenuation_radius", 2200.0)
        component.set_editor_property("source_radius", 45.0)
        component.set_editor_property("indirect_lighting_intensity", 1.3)
        _configure_local_light(component, cast_shadows=False, max_draw_cm=18000.0, fade_cm=3000.0, night_func=night_func)
        component.set_light_color(unreal.LinearColor(*CANOPY_FILL_COLOR, 1.0))

    # 4. Fountain uplights, from blockout props "fountain_lights": [[x_m, y_m, z_m], ...]
    fountain_points = blockout.get("props", {}).get("fountain_lights", [])
    wanted_fountain = {f"weather_fountain_light_{i}": p for i, p in enumerate(fountain_points)}
    for label in [l for l in actors if l.startswith("weather_fountain_light_") and l not in wanted_fountain]:
        editor.destroy_actor(actors.pop(label))
    for index, (label, (x, y, z_m)) in enumerate(wanted_fountain.items()):
        location = unreal.Vector(100.0 * x, -100.0 * y, 100.0 * (ground_z_m + z_m))
        light = ensure(actors, label, unreal.PointLight, location, extra_tags=(TAG_FOUNTAIN,), spatially_loaded=True)
        light.modify()
        light.set_actor_location(location, False, True)
        component = light.light_component
        component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        component.set_editor_property("intensity_units", unreal.LightUnits.LUMENS)
        component.set_editor_property("attenuation_radius", 1500.0)
        component.set_editor_property("source_radius", 36.0)
        component.set_editor_property("specular_scale", 0.08)
        component.set_editor_property("indirect_lighting_intensity", 1.2)
        _configure_local_light(component, cast_shadows=False, max_draw_cm=18000.0, fade_cm=3000.0, night_func=night_func)
        color = (0.98, 0.90, 0.74) if index % 2 == 0 else (0.92, 0.96, 1.0)
        component.set_light_color(unreal.LinearColor(*color, 1.0))

    return {
        "street_lights": len(wanted_street),
        "plaza_lamps": len(wanted_plaza),
        "canopy_fills": len(wanted_canopy),
        "fountain_lights": len(wanted_fountain),
    }


def build_rig():
    loaded = load_all_rig_actors()
    tracked = _tracked_external_actor_packages()
    removed = dedupe_rig_actors(tracked)
    actors = rig_actors(tracked)
    build_global_sky_rig(actors)
    counts = build_district_local_lights(actors)
    counts["world_partition_descs_loaded"] = loaded["descs"]
    counts["duplicates_removed"] = sum(removed.values())
    counts["duplicates_removed_by_family"] = removed
    return counts


def post_settings(preset, settings):
    """Write a preset's exposure and colour grade into a post-process settings struct."""
    settings.set_editor_property("override_auto_exposure_method", True)
    settings.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
    settings.set_editor_property("override_auto_exposure_min_brightness", True)
    settings.set_editor_property("override_auto_exposure_max_brightness", True)
    settings.set_editor_property("auto_exposure_min_brightness", preset["exposure_ev100"])
    settings.set_editor_property("auto_exposure_max_brightness", preset["exposure_ev100"])
    settings.set_editor_property("override_auto_exposure_bias", True)
    settings.set_editor_property("auto_exposure_bias", 0.0)

    defaults = unreal.PostProcessSettings()
    graded = {key_name for other in PRESETS["presets"].values() for key_name in other["grade"]}
    for key_name in sorted(graded):
        value = preset["grade"].get(key_name)
        settings.set_editor_property("override_" + key_name, True)
        if value is None:
            settings.set_editor_property(key_name, defaults.get_editor_property(key_name))
        else:
            settings.set_editor_property(key_name, unreal.Vector4(*value) if isinstance(value, list) else value)
    return settings


def runtime_preset(name, preset):
    """A preset as the game's weather director holds it (FUSCWeatherPreset)."""
    light, fog, air = preset["key_light"], preset["fog"], preset["atmosphere"]
    wind = preset.get("wind", {})
    cel = preset.get("celestial_anchor", {})
    use_ephem = bool(cel.get("use_ephemeris", False))
    anc_year = int(cel.get("year", 2026))
    anc_month = int(cel.get("month", 9))
    anc_day = int(cel.get("day", 26))
    anc_hour = float(cel.get("local_hour", 14.5))
    sun_az = float(light["from_azimuth_deg"])
    sun_el = float(light["elevation_deg"])
    if use_ephem and hasattr(unreal, "USCCelestialLibrary"):
        cs = unreal.USCCelestialLibrary.compute_celestial_state(
            anc_year, anc_month, anc_day, anc_hour,
            float(SITE["latitude_deg"]), float(SITE["longitude_deg"]), float(SITE["timezone_offset_hours"]))
        sun_az = float(cs.sun.azimuth_deg)
        sun_el = float(cs.sun.altitude_deg)
    values = {
        "name": name, "title": preset["title"],
        "sun_from_azimuth_deg": sun_az, "sun_elevation_deg": sun_el,
        "sun_lux": light["lux"], "sun_color": unreal.LinearColor(*light["color"], 1.0),
        "sun_volumetric_scattering": light["volumetric_scattering"], "sun_direct": light.get("direct", True),
        "atmosphere_sun_light": light.get("atmosphere_sun_light", True),
        "sun_source_angle_deg": light.get("source_angle_deg", 0.55),
        "sky_light_intensity": preset["sky_light_intensity"],
        "lower_hemisphere_color": unreal.LinearColor(*preset.get("lower_hemisphere_color", [0.02, 0.02, 0.02]), 1.0),
        "mie_scattering_scale": air["mie_scattering_scale"], "rayleigh_scattering_scale": air["rayleigh_scattering_scale"],
        "sky_luminance_factor": unreal.LinearColor(*air["sky_luminance_factor"], 1.0),
        "clouds": preset["clouds"],
        "fog_density": fog["density"], "fog_height_falloff": fog["height_falloff"],
        "fog_start_distance_cm": fog.get("start_distance_cm", 0.0),
        "fog_max_opacity": fog.get("max_opacity", 1.0),
        "fog_inscattering": unreal.LinearColor(*fog["inscattering"], 1.0), "volumetric_fog": fog["volumetric"],
        "fog_extinction_scale": fog["extinction_scale"], "fog_albedo": unreal.LinearColor(*fog["albedo"], 1.0),
        "post_process": post_settings(preset, unreal.PostProcessSettings()),
        "exposure_ev100": preset["exposure_ev100"],
        "wetness": preset["wetness"],
        "rain_intensity": preset.get("rain_intensity", 0.0),
        "rain_streak_density": float(preset.get("rain_streak_density", 1.0)),
        "night_lights": preset["night_lights"],
        "night_emissive_scale": preset.get("night_emissive_scale", 1.0),
        "street_light_lumens": preset["street_light_lumens"], "street_light_haze": preset.get("street_light_haze", 1.0),
        "plaza_light_lumens": preset.get("plaza_light_lumens", 0.0),
        "canopy_fill_lumens": preset.get("canopy_fill_lumens", 0.0),
        "fountain_light_lumens": preset.get("fountain_light_lumens", 0.0),
        "wind_from_azimuth_deg": float(wind.get("from_azimuth_deg", 225.0)),
        "wind_speed_mps": float(wind.get("speed_mps", 2.5)),
        "wind_gust_amplitude": float(wind.get("gust_amplitude", 0.4)),
        "use_astronomical_anchor": use_ephem,
        "anchor_year": anc_year,
        "anchor_month": anc_month,
        "anchor_day": anc_day,
        "anchor_local_hour": anc_hour,
        "moon_visibility": float(cel.get("moon_visibility", 1.0 if preset.get("rain_intensity", 0.0) < 0.2 else 0.0)),
    }
    result = unreal.USCWeatherPreset()
    for key_name, value in values.items():
        result.set_editor_property(key_name, value)
    return result


def setup_director_and_apply(name):
    """Push all presets into AUSCWeatherDirector and apply via C++ ApplyPresetImmediate (single source of truth)."""
    director_class = unreal.load_class(None, "/Script/USCViterbi.USCWeatherDirector")
    require(director_class, "Build the game module with USCWeatherDirector first")
    actors = rig_actors()
    for actor in actors.values():
        actor.modify()

    director = ensure(actors, "weather_director", director_class, spatially_loaded=False)
    director.modify()
    # The site decides where the sun is. The time zone must match the preset dates (PDT -7, PST -8).
    director.set_editor_property("latitude_deg", float(SITE["latitude_deg"]))
    director.set_editor_property("longitude_deg", float(SITE["longitude_deg"]))
    director.set_editor_property("timezone_offset_hours", float(SITE["timezone_offset_hours"]))
    director.set_editor_property("presets", [runtime_preset(key, value) for key, value in PRESETS["presets"].items()])
    director.set_editor_property("initial_preset", name)
    director.set_editor_property("collection", unreal.load_asset(COLLECTION))
    if unreal.EditorAssetLibrary.does_asset_exist(WIND_RAIN_COLLECTION):
        director.set_editor_property("wind_rain_collection", unreal.load_asset(WIND_RAIN_COLLECTION))
    if unreal.EditorAssetLibrary.does_asset_exist(CELESTIAL_COLLECTION):
        director.set_editor_property("celestial_collection", unreal.load_asset(CELESTIAL_COLLECTION))

    ok = director.apply_preset_immediate(name)
    require(ok, f"USCWeatherDirector.apply_preset_immediate({name}) failed")

    # Editor-viewport-only cloud visibility toggle + immediate DynamicWind preview
    preset = PRESETS["presets"][name]
    if "weather_clouds" in actors:
        actors["weather_clouds"].set_is_temporarily_hidden_in_editor(not preset["clouds"])
    wind = preset.get("wind", {})
    wind_az = float(wind.get("from_azimuth_deg", 225.0))
    wind_spd = float(wind.get("speed_mps", 2.5))
    wind_gust = float(wind.get("gust_amplitude", 0.4))
    rad = math.radians(wind_az)
    blow_x, blow_y = -math.sin(rad), math.cos(rad)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    try:
        unreal.USCTechEvalLibrary.configure_dynamic_wind(world, unreal.Vector(blow_x, blow_y, 0.0), wind_spd, max(0.15, wind_gust))
    except Exception:
        pass
    del world

    sun = director.get_current_celestial_state().sun
    return {
        "preset": name,
        "sun": {"azimuth_deg": round(float(sun.azimuth_deg), 2), "altitude_deg": round(float(sun.altitude_deg), 2)},
        "site": dict(SITE),
        "title": preset["title"],
        "runtime_presets": len(PRESETS["presets"]),
        "mpc": {
            "NightLights": float(preset["night_lights"]),
            "NightEmissiveScale": float(preset.get("night_emissive_scale", 1.0)),
        },
        "wind": {"from_az": wind_az, "speed_mps": wind_spd, "blow_ue": [round(blow_x * wind_spd, 2), round(blow_y * wind_spd, 2)]},
    }


def save():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    map_name = levels.get_current_level().get_package().get_name()
    utils = unreal.EditorLoadingAndSavingUtils
    prefixes = tuple(f"/Game/{folder}/{map_name[len('/Game/'):]}/" for folder in ("__ExternalActors__", "__ExternalObjects__"))
    packages = [p for p in list(utils.get_dirty_map_packages()) + list(utils.get_dirty_content_packages())
                if p.get_name() in (map_name, COLLECTION, CELESTIAL_COLLECTION) or p.get_name().startswith(prefixes)]
    ok = utils.save_packages(packages, True) if packages else True
    del packages
    require(ok, "Could not save the weather rig")


def main():
    name = globals().get("CAPTURE_PRESET") or os.environ.get("USC_WEATHER") or PRESETS["default"]
    require(name in PRESETS["presets"], f"Unknown weather preset {name}; choose from {sorted(PRESETS['presets'])}")
    rig_counts = build_rig()
    result = setup_director_and_apply(name)
    save()
    result["rig_counts"] = rig_counts
    # Actor counts after the run; running the script again must leave these unchanged.
    result["final_counts"] = rig_family_counts()
    return result


RESULT = main()
