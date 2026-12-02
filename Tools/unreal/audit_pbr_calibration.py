"""Automated World PBR Calibration & LookDev Auditor (CAL-01 + CAL-03).

Dual-mode execution:
1. Offline CLI mode (no Unreal Editor required):
       python Tools/unreal/audit_pbr_calibration.py --offline
   Checks:
     - Data/LookDev/pbr_calibration_contract.json & Tools/unreal/weather_presets.json integrity
     - CAL-03 code invariants (zero ddx/ddy height normals in M_Arch_PBRSurface, hard error on missing
       M_WF_NightWashFunction in arch_lighting.py, hash-tracked texture sync in setup_*_lookdev.py)
     - All Art/Source/**/asset.json slot definitions (dead-black / blown-out-white / malformed values)
     - Unit self-tests for arch_lighting.resolve_light_function & lookdev_utils.ensure_texture_synced

2. Live Unreal Editor mode (run via MCP execute_python / runpy):
       import runpy
       res = runpy.run_path(r"E:\\USCViterbi\\Tools\\unreal\\audit_pbr_calibration.py", run_name="__main__")["RESULT"]
   Checks:
     - Every MaterialInstanceConstant & Material under /Game/USC/Materials/ and /Game/USC/Assets/vegetation/PVE_Shared/
     - Albedo linear luminance & saturation, Roughness, Metallic, Emissive DayNits/NightNits/RainNits
     - M_Arch_InteriorRoom MullionWidth == 0 check
     - Live level USC.ArchLight LightFunction audit (zero missing or misbound daylight wash lights)
     - MPC_Weather coverage inventory (feeds CAL-02)
     - Separates `active_errors` (production / new-standard assets, MUST BE 0) from `legacy_backlog` (M_Lm*)
     - Writes JSON report to Game/Saved/Setup/pbr_calibration_audit.json
"""

import argparse
import colorsys
import json
import sys
import tempfile
import types
from pathlib import Path

try:
    import unreal
except ImportError:
    unreal = None

REPO = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPO / "Data/LookDev/pbr_calibration_contract.json"
WEATHER_PATH = REPO / "Tools/unreal/weather_presets.json"
REPORT_PATH = REPO / "Game/Saved/Setup/pbr_calibration_audit.json"


def _luminance(rgb) -> float:
    r, g, b = float(rgb[0]), float(rgb[1]), float(rgb[2])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _linear_to_srgb(c: float) -> float:
    c = max(0.0, min(1.0, float(c)))
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def _saturation(rgb) -> float:
    """Perceptual HSV saturation in sRGB space (avoids linear-gamma dark-channel distortion)."""
    r, g, b = (_linear_to_srgb(c) for c in rgb[:3])
    _, s, _ = colorsys.rgb_to_hsv(r, g, b)
    return s


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _load_contract() -> dict:
    return json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# OFFLINE AUDIT + CAL-03 SELF-TESTS
# ---------------------------------------------------------------------------
def run_offline_checks() -> dict:
    contract = _load_contract()
    weather = json.loads(WEATHER_PATH.read_text(encoding="utf-8"))
    errors = []
    warnings = []

    # 1. Cross-check weather_presets.json exposure anchors against contract
    for pname, anchor in contract["exposure_anchors"]["presets"].items():
        if pname not in weather["presets"]:
            errors.append({"scope": "weather_presets", "msg": f"Missing preset {pname}"})
            continue
        wp = weather["presets"][pname]
        if abs(float(wp["exposure_ev100"]) - float(anchor["ev100"])) > 0.05:
            errors.append({"scope": "weather_presets", "msg": f"{pname} EV100 mismatch: {wp['exposure_ev100']} vs {anchor['ev100']}"})
        if abs(float(wp["night_emissive_scale"]) - float(anchor["night_emissive_scale"])) > 0.01:
            errors.append({"scope": "weather_presets", "msg": f"{pname} NightEmissiveScale mismatch"})

    # 2. Verify CAL-03 code invariants statically
    arch_src = (REPO / "Tools/unreal/build_arch_materials.py").read_text(encoding="utf-8")
    if "ddx(micro)" in arch_src or "ddy(micro)" in arch_src or "ddx(joint)" in arch_src or "ddy(joint)" in arch_src:
        errors.append({"scope": "CAL-03", "msg": "build_arch_materials.py still uses screen-space ddx/ddy on height normal!"})
    if "dmicro_duv" not in arch_src or "djoint_duv" not in arch_src:
        errors.append({"scope": "CAL-03", "msg": "build_arch_materials.py missing analytic UV gradient normal (dmicro_duv/djoint_duv)"})

    light_src = (REPO / "Tools/unreal/arch_lighting.py").read_text(encoding="utf-8")
    if "def resolve_light_function" not in light_src:
        errors.append({"scope": "CAL-03", "msg": "arch_lighting.py missing resolve_light_function()"})
    if "lf_path = INTERIOR_LIGHT_FUNC_PATH" in light_src and "if not unreal.EditorAssetLibrary.does_asset_exist(lf_path):" in light_src:
        errors.append({"scope": "CAL-03", "msg": "arch_lighting.py still silently falls back to INTERIOR_LIGHT_FUNC_PATH!"})

    lookdev_scripts = sorted((REPO / "Tools/unreal").glob("setup_*_lookdev.py"))
    lookdev_scripts_checked = []
    if not lookdev_scripts:
        warnings.append({
            "scope": "CAL-03",
            "msg": "No Tools/unreal/setup_*_lookdev.py scripts present yet; skipped PNG texture-sync static check.",
        })
    else:
        for script_path in lookdev_scripts:
            src = script_path.read_text(encoding="utf-8")
            loads_png = (".png" in src.lower()) or ("AssetImportTask" in src) or ("import_asset_tasks" in src)
            uses_sync = "ensure_texture_synced" in src
            lookdev_scripts_checked.append({
                "script": script_path.name,
                "loads_png": loads_png,
                "uses_ensure_texture_synced": uses_sync,
            })
            if loads_png and not uses_sync:
                errors.append({
                    "scope": "CAL-03",
                    "msg": f"{script_path.name} loads PNG textures without lookdev_utils.ensure_texture_synced()",
                })

    # 3. Unit self-tests for CAL-03 helpers (mocking `unreal` cleanly in memory)
    selftest_results = {}
    tools_unreal_dir = str(REPO / "Tools/unreal")
    if tools_unreal_dir not in sys.path:
        sys.path.insert(0, tools_unreal_dir)

    # Test A: arch_lighting.resolve_light_function MUST hard-error when NightWashFunction is missing
    orig_unreal = sys.modules.get("unreal")
    try:
        fake_unreal = types.ModuleType("unreal")
        fake_unreal.Vector = object
        fake_unreal.Rotator = object
        existing_assets = {"/Game/USC/Materials/EQuadDetail/M_WF_InteriorLightFunction": object()}

        class FakeEAL:
            @staticmethod
            def does_asset_exist(p):
                return p in existing_assets

        fake_unreal.EditorAssetLibrary = FakeEAL
        fake_unreal.load_asset = lambda p: existing_assets.get(p)
        sys.modules["unreal"] = fake_unreal

        import importlib
        import arch_lighting as al_mod
        importlib.reload(al_mod)

        # Interior succeeds when present
        _, lf_int = al_mod.resolve_light_function(night_only=False, context="selftest_int")
        assert lf_int == al_mod.INTERIOR_LIGHT_FUNC_PATH

        # Exterior MUST raise RuntimeError when NightWashFunction is missing (NO silent fallback!)
        raised = False
        try:
            al_mod.resolve_light_function(night_only=True, context="selftest_ext")
        except RuntimeError as exc:
            raised = "M_WF_NightWashFunction" in str(exc)
        if not raised:
            errors.append({"scope": "CAL-03_selftest", "msg": "arch_lighting.resolve_light_function(night_only=True) did not raise on missing NightWashFunction"})
        selftest_results["arch_lighting_hard_error"] = raised

        # Test B: lookdev_utils.ensure_texture_synced detects PNG byte changes
        import lookdev_utils as lu_mod
        importlib.reload(lu_mod)

        class FakeTex:
            def __init__(self):
                self.props = {}
                self.meta = {}

            def get_editor_property(self, k):
                return self.props.get(k)

            def set_editor_property(self, k, v):
                self.props[k] = v

        fake_store = {}
        import_count = {"n": 0}

        class FakeTask:
            pass

        class FakeTools:
            def import_asset_tasks(self, tasks):
                for t in tasks:
                    import_count["n"] += 1
                    p = f"{t.destination_path}/{t.destination_name}"
                    fake_store[p] = FakeTex()

        class FakeEAL2:
            @staticmethod
            def does_asset_exist(p):
                return p in fake_store

            @staticmethod
            def does_directory_exist(_):
                return True

            @staticmethod
            def make_directory(_):
                return True

            @staticmethod
            def get_metadata_tag(obj, k):
                return obj.meta.get(k, "")

            @staticmethod
            def set_metadata_tag(obj, k, v):
                obj.meta[k] = v

            @staticmethod
            def save_loaded_asset(obj, _):
                return True

        fake_unreal.Texture2D = FakeTex
        fake_unreal.AssetImportTask = FakeTask
        fake_unreal.AssetToolsHelpers = types.SimpleNamespace(get_asset_tools=lambda: FakeTools())
        fake_unreal.EditorAssetLibrary = FakeEAL2
        fake_unreal.load_asset = lambda p: fake_store.get(p)
        fake_unreal.TextureCompressionSettings = types.SimpleNamespace(TC_DEFAULT="TC_DEFAULT")
        fake_unreal.TextureGroup = types.SimpleNamespace(TEXTUREGROUP_WORLD_SPECULAR="WORLD_SPEC")
        fake_unreal.TextureAddress = types.SimpleNamespace(TA_CLAMP="TA_CLAMP")
        lu_mod.unreal = fake_unreal

        with tempfile.TemporaryDirectory() as td:
            old_dir = lu_mod.DIGEST_DIR
            lu_mod.DIGEST_DIR = Path(td) / "digests"
            try:
                png = Path(td) / "test_atlas.png"
                png.write_bytes(b"PNG_V1_BYTES")
                _, r1 = lu_mod.ensure_texture_synced(png, "/Game/Test", "T_TestAtlas")
                _, r2 = lu_mod.ensure_texture_synced(png, "/Game/Test", "T_TestAtlas")
                png.write_bytes(b"PNG_V2_MODIFIED_BYTES")
                _, r3 = lu_mod.ensure_texture_synced(png, "/Game/Test", "T_TestAtlas")
                ok_sync = (r1["reimported"] is True and r2["reimported"] is False and r3["reimported"] is True and import_count["n"] == 2)
                if not ok_sync:
                    errors.append({"scope": "CAL-03_selftest", "msg": f"ensure_texture_synced failed: {r1}, {r2}, {r3}"})
                selftest_results["png_hash_reimport_sync"] = ok_sync
            finally:
                lu_mod.DIGEST_DIR = old_dir
    finally:
        if orig_unreal is None:
            sys.modules.pop("unreal", None)
        else:
            sys.modules["unreal"] = orig_unreal
            # Rebind cached helper modules back to real `unreal` when invoked inside Unreal Editor
            for mod_name in ("arch_lighting", "lookdev_utils"):
                if mod_name in sys.modules:
                    importlib.reload(sys.modules[mod_name])

    # 4. Audit all Art/Source/**/asset.json manifest material slots (source RGBA sanity)
    manifests = sorted((REPO / "Art/Source").glob("*/*/asset.json"))
    manifest_slots_checked = 0
    manifest_warnings = []
    for mp in manifests:
        data = json.loads(mp.read_text(encoding="utf-8"))
        aid = data.get("asset_id", mp.parent.name)
        if aid.startswith("cal_"):
            continue
        for slot in data.get("material_slots", []):
            manifest_slots_checked += 1
            sname = slot.get("name", "")
            rgba = slot.get("rgba")
            if not rgba or len(rgba) < 3:
                continue
            if any(m in sname for m in ("Glow", "Glass", "Water", "Jet", "Soil")):
                continue
            # Blender manifest rgba is linear (or display color); catch pure zero dead-black / >0.98 pure white
            lum = _luminance(rgba)
            if lum < 0.012:
                manifest_warnings.append({"asset": aid, "slot": sname, "issue": f"Near-zero dead-black manifest rgba lum={lum:.4f}"})
            elif lum > 0.96 and "MarkWhite" not in sname and "White" not in sname:
                manifest_warnings.append({"asset": aid, "slot": sname, "issue": f"Near-unity blown-white manifest rgba lum={lum:.4f}"})

    return {
        "mode": "offline",
        "contract_version": contract["schema_version"],
        "cal03_selftests": selftest_results,
        "lookdev_scripts_checked": lookdev_scripts_checked,
        "manifests_scanned": len(manifests),
        "manifest_slots_checked": manifest_slots_checked,
        "active_errors": errors,
        "warnings": warnings + manifest_warnings[:25],
        "manifest_warnings_total": len(manifest_warnings),
    }


# ---------------------------------------------------------------------------
# LIVE UNREAL EDITOR AUDIT
# ---------------------------------------------------------------------------
def _classify_mi(asset_path: str, parent_name: str, scalars: dict, vectors: dict) -> tuple[str, bool]:
    """Return (category_key, is_legacy_backlog)."""
    name = asset_path.rsplit("/", 1)[-1]
    if "/LookDev/" in asset_path:
        return ("calibration_rig", False)
    if parent_name in (
        "M_LmSolid", "M_LmMetal", "M_LmGlass", "M_LmShopfront", "M_LmClearGlass",
        "M_LmHeightWash", "M_LmSculptureUplight", "M_LmInteriorStone", "M_LmWater",
    ):
        return ("legacy_lm", True)
    if parent_name == "M_Arch_InteriorRoom":
        return ("arch_interior_glass", False)
    if parent_name == "M_Arch_GlassClean":
        return ("arch_clear_glass", False)
    if parent_name in ("M_Arch_PBRSurface", "M_Arch_TexturedPBR"):
        metal = float(scalars.get("Metallic", scalars.get("MetallicScale", 0.0)))
        return ("arch_opaque_metal" if metal >= 0.25 else "arch_opaque_dielectric", False)
    if parent_name in ("M_Arch_FixtureGlow", "M_GuodaSignAtlas", "M_CenterSignCutout"):
        return ("emissive_fixture", False)
    if parent_name == "M_WF_Screen":
        return ("emissive_screen", False)
    if parent_name == "M_PropGlow":
        if any(k in name for k in ("Signal", "Lamp", "PlazaGlow", "GlobeGlow", "LensGlow", "CeilingGlow", "CanopyDownlightGlow")):
            return ("emissive_street_lamp", False)
        return ("emissive_fixture", False)
    if parent_name == "M_Prop_WeatherSurface":
        if any(k in name.lower() for k in ("soil", "earth", "mineralground")):
            return ("vegetation_soil", False)
        if any(k in name.lower() for k in ("bark", "trunk", "branch", "stem", "culm")):
            return ("vegetation_bark", False)
        metal = float(scalars.get("Metallic", 0.0))
        return ("arch_opaque_metal" if metal >= 0.25 else "street_prop", False)
    if parent_name == "M_Prop_WeatherFoliage":
        if any(k in name.lower() for k in ("flower", "blossom", "rose", "pink")):
            return ("vegetation_blossom", False)
        return ("vegetation_leaf", False)
    if parent_name == "M_StructureOpaque":
        metal = float(scalars.get("Metallic", 0.0))
        return ("arch_opaque_metal" if metal >= 0.25 else "street_prop", False)
    if parent_name == "M_StructureGlazing":
        return ("other", False)
    if parent_name == "M_BlkSurface":
        if any(k in name for k in ("Soil", "BlkBlock", "BlkTurf")):
            return ("vegetation_soil", False)
        if any(k in name for k in ("Carriageway", "Cycle")):
            return ("road_asphalt", False)
        if "Mark" in name:
            return ("road_marking", False)
        if any(k in name for k in ("Water", "Jet", "Leaves", "Trunk")):
            return ("blockout_misc", False)
        return ("sidewalk_plaza", False)
    if parent_name == "M_BlkBuilding":
        return ("blockout_building", False)
    if "/PVE_Shared/" in asset_path:
        if "Bark" in name:
            return ("vegetation_bark", False)
        if "Blossom" in name:
            return ("vegetation_blossom", False)
        return ("vegetation_leaf", False)
    if parent_name == "M_WF_Surface":
        day_n = float(scalars.get("DayNits", 0.0))
        night_n = float(scalars.get("NightNits", 0.0))
        rain_n = float(scalars.get("RainNits", 0.0))
        if max(day_n, night_n, rain_n) > 0.01:
            return ("emissive_fixture", False)
        metal = float(scalars.get("Metal", 0.0))
        return ("arch_opaque_metal" if metal >= 0.25 else "street_prop", False)
    return ("other", False)


def _read_mi_params(mi) -> tuple[dict, dict]:
    mel = unreal.MaterialEditingLibrary
    parent = mi.parent
    root = parent
    while isinstance(root, unreal.MaterialInstance):
        root = root.parent
    scalars, vectors = {}, {}
    if isinstance(root, unreal.Material):
        for n in mel.get_scalar_parameter_names(root):
            k = str(n)
            scalars[k] = float(mel.get_material_instance_scalar_parameter_value(mi, k))
        for n in mel.get_vector_parameter_names(root):
            k = str(n)
            c = mel.get_material_instance_vector_parameter_value(mi, k)
            vectors[k] = (float(c.r), float(c.g), float(c.b), float(c.a))
    return scalars, vectors


def _root_material_name(mat) -> str:
    cur = mat
    while isinstance(cur, unreal.MaterialInstance):
        cur = cur.parent
    return cur.get_name() if cur else "None"


def _audit_level_weather_compliance() -> tuple[dict, list]:
    """CAL-02 hard gate: walk EVERY rendered mesh component slot & light in the open level."""
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    reg = unreal.AssetRegistryHelpers.get_asset_registry()

    dep_cache = {}
    def _deps(pkg: str) -> list[str]:
        if pkg not in dep_cache:
            raw = reg.get_dependencies(pkg, unreal.AssetRegistryDependencyOptions())
            dep_cache[pkg] = [str(d) for d in (raw or [])]
        return dep_cache[pkg]

    total_slots = 0
    compliant_slots = 0
    null_slots = []
    fbx_legacy = []
    plugin_masters = []
    missing_mpc = []
    missing_shelter = []

    # World surface masters expected to participate in 3D RainExposure / shelter masking
    shelter_required_masters = {
        "M_BlkSurface", "M_BlkBuilding",
        "M_Arch_PBRSurface", "M_Arch_TexturedPBR", "M_Arch_GlassClean", "M_Arch_InteriorRoom",
        "M_StructureOpaque", "M_StructureGlazing",
        "M_Prop_WeatherSurface", "M_Prop_WeatherFoliage",
        "M_PVE_WeatherFoliage", "M_PVE_FlowerBlossom",
        "M_WF_Surface", "M_WF_Glass", "M_WF_HallProjection",
    }
    checked_shelter_masters = {}

    for actor in ea.get_all_level_actors():
        lbl = actor.get_actor_label()
        tags = [str(t) for t in actor.tags]
        if "USC.LookDevRig" in tags:
            continue
        for c in actor.get_components_by_class(unreal.MeshComponent):
            for i in range(c.get_num_materials()):
                mi = c.get_material(i)
                if mi is None:
                    # Catch wiped/null material slots on rendered world meshes (e.g., deleted MI refs on SKMs!)
                    if not isinstance(c, unreal.StaticMeshComponent) or c.get_editor_property("static_mesh") is not None:
                        total_slots += 1
                        null_slots.append({"actor": lbl, "comp": c.get_name(), "slot": i})
                    continue
                cur = mi
                while isinstance(cur, unreal.MaterialInstance):
                    cur = cur.parent
                if cur is None:
                    continue
                rpkg = cur.get_path_name().split(".")[0]
                rname = cur.get_name()
                if "/LookDev/" in rpkg or rname.startswith("M_Scooter"):
                    continue
                total_slots += 1
                if "FBXLegacyPhongSurfaceMaterial" in rpkg:
                    fbx_legacy.append({"actor": lbl, "slot": i, "mi": mi.get_path_name().split(".")[0]})
                    continue
                if rpkg.startswith("/ProceduralVegetationEditor/"):
                    plugin_masters.append({"actor": lbl, "slot": i, "master": rpkg})
                    continue
                deps = _deps(rpkg)
                has_mpc = any("MPC_Weather" in d for d in deps)
                if not has_mpc:
                    missing_mpc.append({"actor": lbl, "slot": i, "master": rpkg})
                else:
                    compliant_slots += 1
                if rname in shelter_required_masters and rname not in checked_shelter_masters:
                    has_sh = any("T_EQuad_PuddleShelterMask" in d or "T_EQuad_RainCeiling" in d for d in deps)
                    checked_shelter_masters[rname] = has_sh
                    if not has_sh:
                        missing_shelter.append(rpkg)

    # Also verify all EQuadFinish manual lights have a valid MPC_Weather LightFunction
    wf_lights_checked = 0
    wf_light_errors = []
    for actor in ea.get_all_level_actors():
        tags = [str(t) for t in actor.tags]
        if "USC.EQuadFinish" not in tags:
            continue
        for lc in actor.get_components_by_class(unreal.LightComponent):
            if isinstance(lc, (unreal.DirectionalLightComponent, unreal.SkyLightComponent)):
                continue
            wf_lights_checked += 1
            lf = lc.get_editor_property("light_function_material")
            if lf is None:
                wf_light_errors.append({"actor": actor.get_actor_label(), "check": "wf_light_missing_light_function"})

    errors = []
    if null_slots:
        errors.append({"scope": "CAL-02", "check": "null_material_slot_in_level", "count": len(null_slots), "sample": null_slots[:8]})
    if fbx_legacy:
        errors.append({"scope": "CAL-02", "check": "fbx_legacy_phong_in_level", "count": len(fbx_legacy), "sample": fbx_legacy[:8]})
    if plugin_masters:
        errors.append({"scope": "CAL-02", "check": "plugin_readonly_master_in_level", "count": len(plugin_masters), "sample": plugin_masters[:8]})
    if missing_mpc:
        errors.append({"scope": "CAL-02", "check": "level_slots_missing_mpc_weather", "count": len(missing_mpc), "sample": missing_mpc[:8]})
    if missing_shelter:
        errors.append({"scope": "CAL-02", "check": "masters_missing_rain_exposure", "masters": sorted(missing_shelter)})
    errors.extend(wf_light_errors)

    summary = {
        "total_level_material_slots": total_slots,
        "mpc_weather_compliant_slots": compliant_slots,
        "null_material_slots": len(null_slots),
        "fbx_legacy_slots": len(fbx_legacy),
        "plugin_master_slots": len(plugin_masters),
        "missing_mpc_slots": len(missing_mpc),
        "shelter_masters_verified": len(checked_shelter_masters),
        "shelter_masters_missing": sorted(missing_shelter),
        "wf_lights_checked": wf_lights_checked,
    }
    return summary, errors


def _audit_weather_mpc(mat_paths: list[str]) -> dict:
    eal = unreal.EditorAssetLibrary
    connected, missing = [], []
    for p in mat_paths:
        m = unreal.load_asset(p)
        if not isinstance(m, unreal.Material):
            continue
        name = m.get_name()
        if "/LookDev/" in p or name.startswith("M_Scooter") or name.endswith("LightFunction") or name.endswith("WashFunction"):
            continue
        reg = unreal.AssetRegistryHelpers.get_asset_registry()
        deps = [str(d) for d in (reg.get_dependencies(p.split(".")[0], unreal.AssetRegistryDependencyOptions()) or [])]
        has_mpc = any("MPC_Weather" in d for d in deps)
        (connected if has_mpc else missing).append(p)
    return {
        "connected_count": len(connected),
        "missing_count": len(missing),
        "connected": sorted(connected),
        "missing_for_cal02": sorted(missing),
    }


def run_unreal_audit() -> dict:
    if unreal is None:
        raise RuntimeError("run_unreal_audit must run inside Unreal Editor")

    contract = _load_contract()
    rules = contract["rules"]
    rain_scale = float(contract["exposure_anchors"]["presets"]["rain_night"]["night_emissive_scale"])

    eal = unreal.EditorAssetLibrary
    scan_roots = [
        "/Game/USC/Materials",
        "/Game/USC/Assets/vegetation/PVE_Shared",
        "/Game/USC/Assets/landmarks",
    ]
    all_assets = []
    for root in scan_roots:
        if eal.does_directory_exist(root):
            all_assets.extend(eal.list_assets(root, recursive=True, include_folder=False))

    active_errors = []
    warnings = []
    legacy_backlog = []
    by_category = {}
    master_mat_paths = []
    mi_count = 0

    for full_path in sorted(set(all_assets)):
        pkg_path = full_path.split(".")[0]
        asset = unreal.load_asset(pkg_path)
        if isinstance(asset, unreal.Material):
            master_mat_paths.append(pkg_path)
            continue
        if not isinstance(asset, unreal.MaterialInstanceConstant):
            continue

        mi_count += 1
        parent_name = _root_material_name(asset)
        scalars, vectors = _read_mi_params(asset)
        cat, is_legacy = _classify_mi(pkg_path, parent_name, scalars, vectors)
        by_category[cat] = by_category.get(cat, 0) + 1

        if is_legacy:
            wash = float(scalars.get("WashNits", 0.0))
            legacy_backlog.append({
                "asset": pkg_path,
                "parent": parent_name,
                "wash_nits": round(wash, 2),
            })
            continue

        if cat not in rules:
            continue
        rule = rules[cat]
        mi_name = pkg_path.rsplit("/", 1)[-1]

        # 1. Albedo checks
        color_key = next(
            (k for k in ("BaseColor", "Tint", "BaseColor Tint", "BlossomColor", "GlassTint") if k in vectors),
            None,
        )
        if color_key and "luminance_min" in rule:
            rgb = vectors[color_key][:3]
            lum = _luminance(rgb)
            sat = _saturation(rgb)
            if lum < rule["luminance_min"]:
                active_errors.append({"asset": pkg_path, "category": cat, "check": "albedo_dead_black",
                                      "value": round(lum, 4), "min": rule["luminance_min"], "param": color_key})
            elif lum > rule["luminance_max"]:
                active_errors.append({"asset": pkg_path, "category": cat, "check": "albedo_blown_white",
                                      "value": round(lum, 4), "max": rule["luminance_max"], "param": color_key})
            if "saturation_max" in rule and sat > rule["saturation_max"]:
                active_errors.append({"asset": pkg_path, "category": cat, "check": "albedo_oversaturated",
                                      "value": round(sat, 4), "max": rule["saturation_max"], "param": color_key})

        # 2. Roughness checks
        rough_key = next((k for k in ("Roughness", "RoughnessScale", "DryRoughness", "GlassRoughness", "Rough") if k in scalars), None)
        if rough_key and "roughness_min" in rule:
            rv = scalars[rough_key]
            if rv < rule["roughness_min"] or rv > rule["roughness_max"]:
                active_errors.append({"asset": pkg_path, "category": cat, "check": "roughness_range",
                                      "value": round(rv, 4), "range": [rule["roughness_min"], rule["roughness_max"]], "param": rough_key})

        # 3. Interior room window checks
        if cat == "arch_interior_glass":
            if "GlassTint" in vectors:
                gl = _luminance(vectors["GlassTint"][:3])
                if gl < rule["glass_tint_lum_min"] or gl > rule["glass_tint_lum_max"]:
                    active_errors.append({"asset": pkg_path, "category": cat, "check": "glass_tint_lum",
                                          "value": round(gl, 4), "range": [rule["glass_tint_lum_min"], rule["glass_tint_lum_max"]]})
            if "NightRoomNits" in scalars:
                nr = scalars["NightRoomNits"]
                if nr < rule["night_room_nits_min"] or nr > rule["night_room_nits_max"]:
                    active_errors.append({"asset": pkg_path, "category": cat, "check": "night_room_nits",
                                          "value": round(nr, 2), "range": [rule["night_room_nits_min"], rule["night_room_nits_max"]]})
            if "MullionWidth" in scalars and scalars["MullionWidth"] > 0.001:
                warnings.append({"asset": pkg_path, "category": cat, "check": "procedural_mullion_enabled",
                                 "value": scalars["MullionWidth"]})

        # 4. Clear glass checks
        if cat == "arch_clear_glass":
            for k, rk in (("OpacityMin", "opacity_min_range"), ("OpacityMax", "opacity_max_range")):
                if k in scalars:
                    lo, hi = rule[rk]
                    if scalars[k] < lo or scalars[k] > hi:
                        active_errors.append({"asset": pkg_path, "category": cat, "check": k,
                                              "value": round(scalars[k], 4), "range": [lo, hi]})

        # 5. Emissive physical nits checks
        if cat in ("emissive_fixture", "emissive_screen", "emissive_street_lamp"):
            day_n = scalars.get("DayNits", 0.0)
            night_n = scalars.get("NightNits", scalars.get("GlowNits", 0.0))
            rain_raw = scalars.get("RainNits", night_n)
            # M_Arch_FixtureGlow / M_PropGlow multiply RainNits by NightEmissiveScale (0.34); M_WF_Surface uses direct RainNits
            rain_eff = rain_raw * rain_scale if parent_name in ("M_Arch_FixtureGlow", "M_PropGlow", "M_GuodaSignAtlas", "M_CenterSignCutout") else rain_raw
            if "day_nits_max" in rule and day_n > rule["day_nits_max"]:
                active_errors.append({"asset": pkg_path, "category": cat, "check": "day_nits_max",
                                      "value": round(day_n, 1), "max": rule["day_nits_max"]})
            if "night_nits_max" in rule and night_n > rule["night_nits_max"]:
                active_errors.append({"asset": pkg_path, "category": cat, "check": "night_nits_max",
                                      "value": round(night_n, 1), "max": rule["night_nits_max"]})
            if "rain_effective_nits_max" in rule and rain_eff > rule["rain_effective_nits_max"]:
                active_errors.append({"asset": pkg_path, "category": cat, "check": "rain_effective_nits_max",
                                      "value": round(rain_eff, 2), "max": rule["rain_effective_nits_max"]})
            if cat == "emissive_fixture":
                # Night-only architectural strip/wash slots MUST NOT leak daylight glow
                if any(m in mi_name for m in rule.get("night_only_slot_markers", ())) and day_n > 10.0 and parent_name == "M_Arch_FixtureGlow":
                    active_errors.append({"asset": pkg_path, "category": cat, "check": "night_only_day_leak",
                                          "value": round(day_n, 1)})

    # 6. Audit live level architectural lights (USC.ArchLight)
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    arch_lights_checked = 0
    arch_light_errors = []
    for actor in ea.get_all_level_actors():
        tags = [str(t) for t in actor.tags]
        if "USC.ArchLight" not in tags:
            continue
        arch_lights_checked += 1
        lbl = actor.get_actor_label()
        comp = getattr(actor, "spot_light_component", None) or getattr(actor, "rect_light_component", None)
        lf = comp.get_editor_property("light_function_material") if comp else None
        lf_name = lf.get_name() if lf else None
        if not lf_name:
            arch_light_errors.append({"actor": lbl, "check": "missing_light_function"})
        elif lbl.startswith("arch_wash_") and lf_name != "M_WF_NightWashFunction":
            arch_light_errors.append({"actor": lbl, "check": "exterior_wash_wrong_light_function", "actual": lf_name})

    active_errors.extend(arch_light_errors)

    # 7. Audit MPC_Weather connection across all USC master materials & live level slots (CAL-02 hard gate)
    mpc_coverage = _audit_weather_mpc(master_mat_paths)
    if mpc_coverage["missing_count"] > 0:
        active_errors.append({
            "scope": "CAL-02",
            "check": "usc_masters_missing_mpc_weather",
            "count": mpc_coverage["missing_count"],
            "masters": mpc_coverage["missing_for_cal02"],
        })
    level_weather_summary, level_weather_errors = _audit_level_weather_compliance()
    active_errors.extend(level_weather_errors)

    # 8. Also run offline static checks
    offline = run_offline_checks()
    active_errors.extend(offline["active_errors"])

    report = {
        "mode": "unreal_live",
        "contract_version": contract["schema_version"],
        "status": "pass" if not active_errors else "fail",
        "material_instances_scanned": mi_count,
        "master_materials_scanned": len(master_mat_paths),
        "counts_by_category": by_category,
        "arch_lights_checked": arch_lights_checked,
        "active_errors_count": len(active_errors),
        "active_errors": active_errors,
        "warnings_count": len(warnings),
        "warnings": warnings,
        "legacy_backlog_count": len(legacy_backlog),
        "legacy_backlog_summary": {
            "total_legacy_m_lm_instances": len(legacy_backlog),
            "with_fake_wash_nits": sum(1 for x in legacy_backlog if x["wash_nits"] > 0.01),
        },
        "weather_mpc_coverage": mpc_coverage,
        "cal02_level_weather_compliance": level_weather_summary,
        "cal03_selftests": offline["cal03_selftests"],
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    if unreal is not None and "--offline" not in sys.argv:
        return run_unreal_audit()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Run offline contract, manifest, and CAL-03 self-tests")
    parser.parse_args()
    res = run_offline_checks()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res


if __name__ == "__main__":
    RESULT = main()
    if unreal is None and RESULT.get("active_errors"):
        sys.exit(1)
