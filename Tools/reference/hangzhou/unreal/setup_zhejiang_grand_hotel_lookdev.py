"""Idempotent UE 5.9 Next-Gen LookDev setup for lm_zhejiang_grand_hotel (浙江大酒店).

Migrates all 17 material slots off legacy M_Lm* parents onto the Next-Gen UE 5.9 pipeline:
  - /Game/HZD/Materials/Arch/M_Arch_InteriorRoom  (MullionWidth=0.0, 3D Ray-Box rooms + PDO + rain streaks)
  - /Game/HZD/Materials/Arch/M_Arch_GlassClean    (Native Substrate Slab BSDF + TransmittanceToMFP + rain streaks)
  - /Game/HZD/Materials/Arch/M_Arch_PBRSurface    (Stone / Brushed Metal / Concrete, ZERO fake WashNits!)
  - /Game/HZD/Materials/Arch/M_Arch_FixtureGlow   (Dedicated physical emissive for real light fixtures)
  - M_GuodaSignAtlas + M_CenterSignCutout         (4K T_ZhejiangGrandHotel_SignAtlas, never_stream=True)

And deploys a calibrated MegaLights + ray-traced physical IES architectural lighting rig via
Tools/unreal/arch_lighting.py (tagged HZD.ArchLight.lm_zhejiang_grand_hotel).

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(
        r"E:\\HangzhouDelivery\\Tools\\unreal\\setup_zhejiang_grand_hotel_lookdev.py",
        run_name="__main__",
    )["RESULT"]
"""

import json
import math
import runpy
import sys
from pathlib import Path

import unreal

REPO = Path(__file__).resolve().parents[2]
TOOLS_UNREAL = Path(__file__).resolve().parent
if str(TOOLS_UNREAL) not in sys.path:
    sys.path.insert(0, str(TOOLS_UNREAL))

import arch_lighting  # noqa: E402
import lookdev_utils  # noqa: E402

ASSET_ID = "lm_zhejiang_grand_hotel"
MANIFEST_PATH = REPO / "Art/Source/landmarks/lm_zhejiang_grand_hotel/asset.json"
PNG_PATH = REPO / "Art/Source/landmarks/lm_zhejiang_grand_hotel/T_ZhejiangGrandHotel_SignAtlas.png"
MESH_PATH = "/Game/HZD/Assets/landmarks/lm_zhejiang_grand_hotel/SM_LM_ZhejiangGrandHotel"
TEX_FOLDER = "/Game/HZD/Assets/landmarks/lm_zhejiang_grand_hotel"
TEX_NAME = "T_ZhejiangGrandHotel_SignAtlas"

ARCH_ROOT = "/Game/HZD/Materials/Arch"
ARCH_FOLDER = f"{ARCH_ROOT}/{ASSET_ID}"
WF_FOLDER = "/Game/HZD/Materials/WulinDetail"
MAT_ATLAS_PATH = "/Game/HZD/Materials/Landmark/M_GuodaSignAtlas"
MAT_CUTOUT_PATH = "/Game/HZD/Materials/Landmark/M_CenterSignCutout"

MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary


def _require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def _ensure_dir(folder: str):
    if not EAL.does_directory_exist(folder):
        EAL.make_directory(folder)


def _get_or_create_mic(folder: str, name: str, parent_mat: unreal.Material) -> unreal.MaterialInstanceConstant:
    _ensure_dir(folder)
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mi = unreal.load_asset(path)
    else:
        mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
        )
    _require(isinstance(mi, unreal.MaterialInstanceConstant), f"Failed to load/create MIC: {path}")
    MEL.set_material_instance_parent(mi, parent_mat)
    MEL.clear_all_material_instance_parameters(mi)
    return mi


def _apply_params_and_save(mi: unreal.MaterialInstanceConstant, parent_mat: unreal.Material, params: dict) -> str:
    scalars = {str(n) for n in MEL.get_scalar_parameter_names(parent_mat)}
    vectors = {str(n) for n in MEL.get_vector_parameter_names(parent_mat)}
    for k, v in params.items():
        if k in scalars:
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        elif k in vectors:
            MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1.0))
        else:
            raise KeyError(f"Unknown param {k} on parent {parent_mat.get_name()}")
    MEL.update_material_instance(mi)
    _require(EAL.save_loaded_asset(mi, False), f"Failed to save {mi.get_path_name()}")
    return mi.get_path_name()


def ensure_arch_masters() -> dict:
    names = ("M_Arch_GlassClean", "M_Arch_InteriorRoom", "M_Arch_InteriorRoomGrid", "M_Arch_PBRSurface", "M_Arch_FixtureGlow")
    if not all(EAL.does_asset_exist(f"{ARCH_ROOT}/{n}") for n in names):
        runpy.run_path(str(TOOLS_UNREAL / "build_arch_materials.py"), run_name="__main__")
    masters = {}
    for n in names:
        m = unreal.load_asset(f"{ARCH_ROOT}/{n}")
        _require(isinstance(m, unreal.Material), f"Missing master material {ARCH_ROOT}/{n}")
        masters[n] = m
    return masters


def ensure_sign_atlas_texture() -> tuple[unreal.Texture2D, dict]:
    return lookdev_utils.ensure_texture_synced(
        PNG_PATH,
        TEX_FOLDER,
        TEX_NAME,
        srgb=True,
        compression=unreal.TextureCompressionSettings.TC_DEFAULT,
        lod_group=unreal.TextureGroup.TEXTUREGROUP_WORLD_SPECULAR,
        never_stream=True,
        clamp=True,
    )


def build_hotel_materials(masters: dict, tex: unreal.Texture2D) -> dict:
    """Create/update all 12 Next-Gen MI_Arch_Zhejiang* + 5 MI_WF_Zhejiang* instances."""
    m_glass = masters["M_Arch_GlassClean"]
    m_room = masters["M_Arch_InteriorRoom"]
    m_pbr = masters["M_Arch_PBRSurface"]
    m_glow = masters["M_Arch_FixtureGlow"]
    m_atlas = unreal.load_asset(MAT_ATLAS_PATH)
    m_cutout = unreal.load_asset(MAT_CUTOUT_PATH)
    _require(isinstance(m_atlas, unreal.Material), f"Missing {MAT_ATLAS_PATH}")
    _require(isinstance(m_cutout, unreal.Material), f"Missing {MAT_CUTOUT_PATH}")

    # 12 non-glow slots -> /Game/HZD/Materials/Arch/lm_zhejiang_grand_hotel/MI_Arch_<SlotName>
    arch_specs = {
        # --- 3D Ray-Box Interior Mapping Glass (ALL with MullionWidth = 0.0: zero double-grid lines!) ---
        # The tower wall's UVs come from its FacadeGrid (zhejiang_grand_hotel_facade.py): rooms follow them, so
        # RoomWidth and RoomHeight must stay the grid's bay (3.39) and floor (3.58).
        "ZhejiangHotelGlass": (
            masters["M_Arch_InteriorRoomGrid"],
            dict(
                GlassTint=(0.045, 0.095, 0.130),
                MullionColor=(0.05, 0.06, 0.07),
                RoomWallTint=(0.48, 0.43, 0.36),
                WarmLightColor=(1.0, 0.72, 0.40),
                NeutralLightColor=(0.95, 0.88, 0.76),
                RoomWidth=3.39,
                RoomHeight=3.58,
                RoomDepth=4.4,
                MullionWidth=0.0,
                Occupancy=0.30,
                DayInteriorBoost=0.24,
                NightRoomNits=6.2,
                GlassRoughness=0.036,
                WetResponse=0.75,
                PanelTilt=0.015,
                RainStreakStrength=0.020,
                MaxDepthOffsetCm=16.0,
            ),
        ),
        # The round corner shaft and the crown band. Both are far too small for interior rooms: on the shaft's
        # forty narrow facets every facet drew its own room, which read as shards of glass stuck through each
        # other. A plain dark glazed surface instead.
        "ZhejiangHotelEnd": (
            m_pbr,
            dict(
                BaseColor=(0.030, 0.075, 0.072),
                Roughness=0.14,
                RoughnessVariation=0.03,
                Metallic=0.55,
                SurfaceType=1.0,
                TexScale=0.85,
                AlbedoVariation=0.02,
                NormalStrength=0.02,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.65,
            ),
        ),
        "ZhejiangLobbyGlass": (
            m_room,
            dict(
                GlassTint=(0.045, 0.085, 0.102),
                MullionColor=(0.05, 0.055, 0.06),
                RoomWallTint=(0.58, 0.50, 0.40),
                WarmLightColor=(1.0, 0.74, 0.40),
                NeutralLightColor=(1.0, 0.86, 0.68),
                RoomWidth=5.40,
                RoomHeight=4.20,
                RoomDepth=6.2,
                MullionWidth=0.0,
                Occupancy=0.82,
                DayInteriorBoost=0.26,
                NightRoomNits=5.8,
                GlassRoughness=0.036,
                WetResponse=0.78,
                PanelTilt=0.012,
                RainStreakStrength=0.020,
                MaxDepthOffsetCm=16.0,
            ),
        ),
        "ZhejiangShopfront": (
            m_room,
            dict(
                GlassTint=(0.048, 0.056, 0.064),
                MullionColor=(0.05, 0.045, 0.04),
                RoomWallTint=(0.62, 0.52, 0.39),
                WarmLightColor=(1.0, 0.73, 0.38),
                NeutralLightColor=(1.0, 0.84, 0.62),
                RoomWidth=5.20,
                RoomHeight=4.60,
                RoomDepth=5.5,
                MullionWidth=0.0,
                Occupancy=0.82,
                DayInteriorBoost=0.34,
                NightRoomNits=6.2,
                GlassRoughness=0.036,
                WetResponse=0.80,
                PanelTilt=0.010,
                RainStreakStrength=0.022,
                MaxDepthOffsetCm=16.0,
            ),
        ),
        # --- Native Substrate Single-Sheet Clear Glass (Colored Physical Transmittance!) ---
        "ZhejiangClearGlass": (
            m_glass,
            dict(
                GlassTint=(0.90, 0.95, 0.94),
                GlassThicknessCm=1.0,
                OpacityMin=0.04,
                OpacityMax=0.28,
                Roughness=0.028,
                WetResponse=0.72,
                WaveStrength=0.0025,
                RainStreakStrength=0.018,
            ),
        ),
        # --- Pure Physical PBR Surfaces (ZERO fake WashNits, refined sleek micro-relief!) ---
        "ZhejiangHotelFin": (
            m_pbr,
            dict(
                BaseColor=(0.50, 0.53, 0.54),
                Roughness=0.30,
                RoughnessVariation=0.06,
                Metallic=0.76,
                SurfaceType=1.0,
                TexScale=0.85,
                AlbedoVariation=0.03,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.65,
            ),
        ),
        "ZhejiangEntranceStone": (
            m_pbr,
            dict(
                BaseColor=(0.13, 0.068, 0.056),
                Roughness=0.24,
                RoughnessVariation=0.08,
                Metallic=0.0,
                SurfaceType=0.0,
                TexScale=0.75,
                AlbedoVariation=0.06,
                NormalStrength=0.06,
                JointSpacingU=2.40,
                JointSpacingV=1.60,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.85,
            ),
        ),
        "ZhejiangCanopyFrame": (
            m_pbr,
            dict(
                BaseColor=(0.11, 0.13, 0.15),
                Roughness=0.38,
                RoughnessVariation=0.06,
                Metallic=0.44,
                SurfaceType=1.0,
                TexScale=0.85,
                AlbedoVariation=0.035,
                NormalStrength=0.04,
                JointSpacingU=2.40,
                JointSpacingV=1.80,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.65,
            ),
        ),
        "ZhejiangCanopyUnder": (
            m_pbr,
            dict(
                BaseColor=(0.038, 0.042, 0.052),
                Roughness=0.22,
                RoughnessVariation=0.04,
                Metallic=0.48,
                SurfaceType=1.0,
                TexScale=0.80,
                AlbedoVariation=0.025,
                NormalStrength=0.03,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.50,
            ),
        ),
        "ZhejiangDoorBronze": (
            m_pbr,
            dict(
                BaseColor=(0.50, 0.33, 0.17),
                Roughness=0.34,
                RoughnessVariation=0.06,
                Metallic=0.58,
                SurfaceType=1.0,
                TexScale=1.0,
                AlbedoVariation=0.035,
                NormalStrength=0.04,
                JointSpacingU=2.00,
                JointSpacingV=2.00,
                JointWidth=0.0,
                JointDarken=0.0,
                WetResponse=0.55,
            ),
        ),
        "ZhejiangEntryCladding": (
            m_pbr,
            dict(
                BaseColor=(0.22, 0.25, 0.28),
                Roughness=0.40,
                RoughnessVariation=0.07,
                Metallic=0.48,
                SurfaceType=1.0,
                TexScale=0.80,
                AlbedoVariation=0.04,
                NormalStrength=0.05,
                JointSpacingU=2.00,
                JointSpacingV=1.60,
                JointWidth=0.004,
                JointDarken=0.12,
                WetResponse=0.72,
            ),
        ),
        "ZhejiangWarmStone": (
            m_pbr,
            dict(
                BaseColor=(0.68, 0.60, 0.49),
                Roughness=0.66,
                RoughnessVariation=0.09,
                Metallic=0.0,
                SurfaceType=0.0,
                TexScale=0.80,
                AlbedoVariation=0.055,
                NormalStrength=0.07,
                JointSpacingU=1.80,
                JointSpacingV=1.20,
                JointWidth=0.004,
                JointDarken=0.10,
                WetResponse=0.55,
            ),
        ),
    }

    slot_to_mat = {}
    for slot_name, (parent, params) in arch_specs.items():
        mi = _get_or_create_mic(ARCH_FOLDER, f"MI_Arch_{slot_name}", parent)
        _apply_params_and_save(mi, parent, params)
        slot_to_mat[slot_name] = mi

    # 3 real light-fixture glow slots -> upgraded to M_Arch_FixtureGlow under WulinDetail/MI_WF_*
    fixture_specs = {
        "ZhejiangInteriorGlow": dict(
            LightColor=(1.0, 0.78, 0.46),
            DayNits=600.0,
            NightNits=44.0,
            RainNits=68.0,  # * NightEmissiveScale(0.34) => ~23.1 nits driving rich Lumen GI inside lobby & shops
            EdgeSoftness=0.14,
        ),
        "ZhejiangTowerStripGlow": dict(
            LightColor=(1.0, 0.74, 0.34),
            DayNits=0.0,
            NightNits=78.0,
            RainNits=105.0,  # * 0.34 => ~35.7 nits crisp warm-gold vertical tower ribs
            EdgeSoftness=0.08,
        ),
        "ZhejiangPortalGlow": dict(
            LightColor=(1.0, 0.68, 0.28),
            DayNits=440.0,
            NightNits=60.0,
            RainNits=82.0,  # * 0.34 => ~27.9 nits warm golden canopy stars + KFC orange frame
            EdgeSoftness=0.10,
        ),
    }
    for slot_name, params in fixture_specs.items():
        mi = _get_or_create_mic(WF_FOLDER, f"MI_WF_{slot_name}", m_glow)
        _apply_params_and_save(mi, m_glow, params)
        slot_to_mat[slot_name] = mi

    # 2 4K atlas signage slots -> keep M_GuodaSignAtlas / M_CenterSignCutout with crisp calibrated nits
    for slot_name, parent, day_nits, night_nits in (
        ("ZhejiangSignGlow", m_atlas, 1850.0, 24.0),
        ("ZhejiangLogoCutoutGlow", m_cutout, 2100.0, 62.0),
    ):
        mi = _get_or_create_mic(WF_FOLDER, f"MI_WF_{slot_name}", parent)
        MEL.set_material_instance_texture_parameter_value(mi, "SignAtlas", tex)
        MEL.set_material_instance_scalar_parameter_value(mi, "DayNits", float(day_nits))
        MEL.set_material_instance_scalar_parameter_value(mi, "NightNits", float(night_nits))
        MEL.update_material_instance(mi)
        _require(EAL.save_loaded_asset(mi, False), f"Failed to save {mi.get_path_name()}")
        slot_to_mat[slot_name] = mi

    return slot_to_mat


def bind_materials_to_mesh_and_actor(slot_to_mat: dict) -> dict:
    mesh = unreal.load_asset(MESH_PATH)
    _require(isinstance(mesh, unreal.StaticMesh), f"Missing mesh {MESH_PATH}")

    # Ensure Nanite stays enabled
    nanite_s = mesh.get_editor_property("nanite_settings")
    if not nanite_s.enabled:
        nanite_s.enabled = True
        mesh.set_editor_property("nanite_settings", nanite_s)

    bound_mesh = {}
    for idx, sm in enumerate(mesh.static_materials):
        sname = str(sm.material_slot_name)
        _require(sname in slot_to_mat, f"Unmapped slot on SM_LM_ZhejiangGrandHotel: {sname}")
        mat = slot_to_mat[sname]
        mesh.set_material(idx, mat)
        bound_mesh[sname] = mat.get_path_name()
    _require(EAL.save_loaded_asset(mesh, False), f"Failed to save {MESH_PATH}")

    # Sync level actor props_lm_zhejiang_grand_hotel component slots
    ea = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    prop_actor = next((a for a in ea.get_all_level_actors() if a.get_actor_label() == f"props_{ASSET_ID}"), None)
    _require(prop_actor is not None, f"Missing level actor props_{ASSET_ID}")
    asset = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    render = runpy.run_path(str(TOOLS_UNREAL / "landmark_render_parts.py"))["refresh"](
        asset, rebuild=False, overrides=slot_to_mat)

    return {
        "mesh_slots": len(bound_mesh),
        "render_parts": render,
        "mesh_verts": mesh.get_num_vertices(0),
        "nanite": bool(mesh.get_editor_property("nanite_settings").enabled),
        "bindings": bound_mesh,
    }


def _edge_basis(p0, p1):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    # Right-handed outward normal for CCW outline: (u.y, -u.x)
    nx, ny = uy, -ux
    return p0, (ux, uy), (nx, ny), L


def _pt(a, u, n, s_m, d_m, z_m):
    return (a[0] + u[0] * s_m + n[0] * d_m, a[1] + u[1] * s_m + n[1] * d_m, float(z_m))


def build_hotel_ies_lights() -> dict:
    """Spawn calibrated MegaLights physical IES architectural lights for lm_zhejiang_grand_hotel."""
    removed = arch_lighting.clear_arch_lights(ASSET_ID)

    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    ax, ay = data["source"]["parameters"]["anchor"]
    parts = {p["id"]: p for p in data["source"]["parameters"]["parts"]}

    def world_edges(part_id, ground=False):
        ol = parts[part_id]["outline"]
        if ground:
            overrides = parts[part_id]["ground_corner_xy"]
            ol = [overrides.get(str(i), xy) for i, xy in enumerate(ol)]
        out = []
        for i in range(len(ol)):
            p0 = (ol[i][0] + ax, ol[i][1] + ay)
            p1 = (ol[(i + 1) % len(ol)][0] + ax, ol[(i + 1) % len(ol)][1] + ay)
            out.append(_edge_basis(p0, p1))
        return out

    podium_edges = world_edges("street_podium")
    ground_edges = world_edges("street_podium", ground=True)
    canopy_edges = world_edges("east_foyer_canopy")
    spawned = []

    # ------------------------------------------------------------------
    # 1. MAIN ENTRANCE CANOPY & SCULPTED FOLDED WAVE (east_foyer_canopy e[0])
    #    Front edge e[0]: L=10.51m, outward normal ~(+0.98, -0.21), z=5.10..6.05m
    #    Note: M_WF_InteriorLightFunction scales rain_night by ~0.0374.
    # ------------------------------------------------------------------
    ca, cu, cn, cL = canopy_edges[0]

    # 1a. Outer & inner canopy downlight rows (warm 2850K welcome pools on steps & forecourt)
    spawned.extend(
        arch_lighting.add_canopy_downlight_row(
            ASSET_ID, "canopy_outer",
            _pt(ca, cu, cn, cL * 0.18, -2.6, 4.94),
            _pt(ca, cu, cn, cL * 0.82, -2.6, 4.94),
            count=3, ies="canopy_star", intensity_lm=18000.0, color_k=2850.0,
            attenuation_m=10.0, outer_cone_deg=64.0,
        )
    )
    spawned.extend(
        arch_lighting.add_canopy_downlight_row(
            ASSET_ID, "canopy_inner",
            _pt(ca, cu, cn, cL * 0.18, -6.6, 4.94),
            _pt(ca, cu, cn, cL * 0.82, -6.6, 4.94),
            count=3, ies="canopy_star", intensity_lm=15000.0, color_k=2850.0,
            attenuation_m=9.5, outer_cone_deg=62.0,
        )
    )

    # 1b. Dramatic sculptural uplights grazing the 9 folded silver aluminum canopy ribbons
    for idx, frac in enumerate((0.20, 0.50, 0.80), 1):
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID, f"wave_uplight_{idx:02d}",
                pos_xyz=_pt(ca, cu, cn, cL * frac, -1.2, 6.25),
                target_xyz=_pt(ca, cu, cn, cL * frac, -7.8, 19.5),
                ies="narrow_wash", intensity_lm=42000.0, color_k=3600.0,
                attenuation_m=22.0, outer_cone_deg=50.0,
            )
        )

    # 1c. Grand round polished maroon-granite north column uplight (-37.34, -261.78)
    # Mounted low at ground level (z=0.18 m) with smooth soft beam so illumination rises naturally from the base!
    spawned.append(
        arch_lighting.add_ies_wall_washer(
            ASSET_ID, "north_round_pier",
            pos_xyz=(-36.20, -261.20, 0.18),
            target_xyz=(-37.30, -261.78, 5.20),
            ies="narrow_wash", intensity_lm=8500.0, color_k=2900.0,
            attenuation_m=10.0, outer_cone_deg=44.0, source_radius_cm=18.0,
        )
    )

    # 1d. Main Hotel Lobby recessed interior warm RectLights (shining softly through M_Arch_GlassClean)
    for idx, frac in enumerate((0.30, 0.70), 1):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID, f"main_lobby_{idx:02d}",
                pos_xyz=_pt(ca, cu, cn, cL * frac, -10.8, 3.95),
                target_xyz=_pt(ca, cu, cn, cL * frac, -12.6, 1.40),
                width_m=3.4, height_m=1.4, intensity_lm=24000.0, color_k=2850.0, attenuation_m=11.0,
            )
        )

    # ------------------------------------------------------------------
    # 2. FORECOURT FLANKS, ZARA FLAGSHIP & NE CORNER KFC PORTAL
    # ------------------------------------------------------------------
    # Edge 1 (South forecourt flank): SE granite corner uplights centered symmetrically between bronze reveals
    # (rx = 1.4, 2.8, 4.2, 5.6 -> bay centers 2.10 m & 4.90 m; mounted low at z=0.16 m with smooth non-ring beam!)
    a1, u1, n1, _ = podium_edges[1]
    tip, tip_axis, tip_n, tip_length = _edge_basis(
        ground_edges[1][0], _pt(a1, u1, n1, 6.50, 0, 0)[:2])
    for idx, sm in enumerate((2.10, 4.90), 1):
        position = sm * tip_length / 6.50
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID, f"se_granite_{idx:02d}",
                pos_xyz=_pt(tip, tip_axis, tip_n, position, 0.72, 0.16),
                target_xyz=_pt(tip, tip_axis, tip_n, position, 0.10, 4.40),
                ies="narrow_wash", intensity_lm=7200.0, color_k=2900.0,
                attenuation_m=8.5, outer_cone_deg=42.0, source_radius_cm=18.0,
                cast_shadows=False,
            )
        )
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID, "forecourt_silk",
            pos_xyz=_pt(a1, u1, n1, 10.85, -0.65, 3.85),
            target_xyz=_pt(a1, u1, n1, 10.85, -1.15, 1.40),
            width_m=4.2, height_m=1.0, intensity_lm=18000.0, color_k=2950.0, attenuation_m=9.0,
        )
    )

    # Edge 4 (ZARA Forecourt) & Edge 5 (ZARA East Yan'an Rd)
    a4, u4, n4, L4 = ground_edges[4]
    for idx, frac in enumerate((0.25, 0.65), 1):
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID, f"zara_forecourt_{idx:02d}",
                pos_xyz=_pt(a4, u4, n4, L4 * frac, -1.25, 4.10),
                target_xyz=_pt(a4, u4, n4, L4 * frac, -2.35, 1.30),
                width_m=4.8, height_m=1.2, intensity_lm=20000.0, color_k=3100.0, attenuation_m=9.5,
            )
        )
    a5, u5, n5, L5 = ground_edges[5]
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID, "zara_east",
            pos_xyz=_pt(a5, u5, n5, L5 * 0.5, -1.20, 4.10),
            target_xyz=_pt(a5, u5, n5, L5 * 0.5, -2.20, 1.30),
            width_m=3.8, height_m=1.2, intensity_lm=19000.0, color_k=3100.0, attenuation_m=9.0,
        )
    )

    # Edge 6 (NE Corner KFC Portal)
    a6, u6, n6, L6 = ground_edges[6]
    kfc_mid = (4.05 + L6 - 0.30) * 0.5
    spawned.append(
        arch_lighting.add_lobby_interior_fill(
            ASSET_ID, "kfc_portal_fill",
            pos_xyz=_pt(a6, u6, n6, kfc_mid, -1.45, 2.30),
            target_xyz=_pt(a6, u6, n6, kfc_mid, -3.50, 1.00),
            width_m=3.8, height_m=1.1, intensity_lm=21000.0, color_k=3200.0, attenuation_m=9.5,
        )
    )

    # ------------------------------------------------------------------
    # 3. GUODA ROAD NORTH FACADE (Edge 7 — 8 curated shops with varied colour temps!)
    # ------------------------------------------------------------------
    a7, u7, n7, L7 = podium_edges[7]
    guoda_shops = [
        ("guoda_wine",     1.35 + 2.7,        2750.0, 16000.0),
        ("guoda_tea",      1.35 + 5.4 + 3.3,  2950.0, 18500.0),
        ("guoda_cafe",     1.35 + 12.0 + 4.4, 2750.0, 20000.0),
        ("guoda_lawson",   1.35 + 20.8 + 4.7, 4800.0, 22000.0),  # Crisp cool-white convenience store contrast!
        ("guoda_silk",     1.35 + 30.2 + 4.3, 3000.0, 19000.0),
        ("guoda_patiss",   1.35 + 38.8 + 4.6, 2850.0, 20000.0),
        ("guoda_banquet",  1.35 + 48.0 + 4.9, 2900.0, 22000.0),
        ("guoda_book",     1.35 + 57.8 + 4.3, 2800.0, 18500.0),
    ]
    for name, s_mid, color_k, lm in guoda_shops:
        spawned.append(
            arch_lighting.add_lobby_interior_fill(
                ASSET_ID, name,
                pos_xyz=_pt(a7, u7, n7, s_mid, -1.20, 3.85),
                target_xyz=_pt(a7, u7, n7, s_mid, -2.30, 1.25),
                width_m=4.2, height_m=1.1, intensity_lm=lm, color_k=color_k, attenuation_m=9.5,
            )
        )
    # Banquet marquee exterior downlights + Silk Gallery & West bronze fin architectural pier wash
    banquet_mid = 1.35 + 48.0 + 4.9
    spawned.extend(
        arch_lighting.add_canopy_downlight_row(
            ASSET_ID, "guoda_banquet_marquee",
            _pt(a7, u7, n7, banquet_mid - 2.4, 0.85, 3.92),
            _pt(a7, u7, n7, banquet_mid + 2.4, 0.85, 3.92),
            count=2, ies="canopy_star", intensity_lm=12000.0, color_k=2850.0,
            attenuation_m=8.0, outer_cone_deg=60.0,
        )
    )
    for idx, sm in enumerate((1.35 + 30.2 + 0.3, 1.35 + 30.2 + 8.3, L7 - 5.0), 1):
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID, f"guoda_pier_{idx:02d}",
                pos_xyz=_pt(a7, u7, n7, sm, 1.35, 0.55),
                target_xyz=_pt(a7, u7, n7, sm, 0.08, 5.20),
                ies="narrow_wash", intensity_lm=7500.0, color_k=2900.0,
                attenuation_m=10.0, outer_cone_deg=48.0,
            )
        )

    # ------------------------------------------------------------------
    # 4. SOUTH & WEST 5-STAR HOTEL COLONNADE (Edges 0 & 8 — Rhythmic IES Pilaster Washers!)
    # ------------------------------------------------------------------
    # South facade e[0] (L=81.90m, safe_start=1.2, safe_end=71.4, n_bays=9, bay_w=7.80m, vip_idx=4)
    a0, u0, n0, L0 = podium_edges[0]
    s_safe_start, s_safe_end = 1.2, L0 - 10.5
    s_n_bays = max(3, round((s_safe_end - s_safe_start) / 7.8))
    s_bay_w = (s_safe_end - s_safe_start) / s_n_bays
    for j in range(0, s_n_bays + 1, 2):
        px = s_safe_start + j * s_bay_w
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID, f"south_pilaster_{j:02d}",
                pos_xyz=_pt(a0, u0, n0, px, 1.40, 0.85),
                target_xyz=_pt(a0, u0, n0, px, 0.15, 12.20),
                ies="narrow_wash", intensity_lm=24000.0, color_k=2950.0,
                attenuation_m=16.0, outer_cone_deg=50.0,
            )
        )
    # South VIP entrance marquee downlights (bay vip_idx = s_n_bays // 2)
    vip_mid = s_safe_start + (s_n_bays // 2 + 0.5) * s_bay_w
    spawned.extend(
        arch_lighting.add_canopy_downlight_row(
            ASSET_ID, "south_vip_canopy",
            _pt(a0, u0, n0, vip_mid - 1.8, 1.25, 4.34),
            _pt(a0, u0, n0, vip_mid + 1.8, 1.25, 4.34),
            count=2, ies="canopy_star", intensity_lm=14000.0, color_k=2850.0,
            attenuation_m=9.0, outer_cone_deg=62.0,
        )
    )

    # West facade e[8] (L=41.05m, safe_start=1.2, safe_end=39.85, n_bays=5, bay_w=7.73m)
    a8, u8, n8, L8 = podium_edges[8]
    w_safe_start, w_safe_end = 1.2, L8 - 1.2
    w_n_bays = max(3, round((w_safe_end - w_safe_start) / 7.8))
    w_bay_w = (w_safe_end - w_safe_start) / w_n_bays
    for j in range(0, w_n_bays + 1, 2):
        px = w_safe_start + j * w_bay_w
        spawned.append(
            arch_lighting.add_ies_wall_washer(
                ASSET_ID, f"west_pilaster_{j:02d}",
                pos_xyz=_pt(a8, u8, n8, px, 1.40, 0.85),
                target_xyz=_pt(a8, u8, n8, px, 0.15, 12.20),
                ies="narrow_wash", intensity_lm=22000.0, color_k=2950.0,
                attenuation_m=16.0, outer_cone_deg=50.0,
            )
        )

    light_summary = arch_lighting.summarize_arch_lights(ASSET_ID)
    _require(not light_summary["missing_light_function"], f"Lights missing LightFunction: {light_summary}")
    return {
        "removed_old_arch_lights": removed,
        "spawned_arch_lights": len(spawned),
        "light_functions": light_summary["light_functions"],
    }


def save_dirty_level_and_assets():
    le = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    le.save_current_level()
    utils = unreal.EditorLoadingAndSavingUtils
    dirty_content = list(utils.get_dirty_content_packages())
    saved_content = len(dirty_content)
    if dirty_content:
        names = [p.get_name() for p in dirty_content]
        ok = utils.save_packages(dirty_content, True)
        _require(ok, f"Failed to save dirty content packages: {names}")
    remaining = [
        p.get_name()
        for p in list(utils.get_dirty_map_packages()) + list(utils.get_dirty_content_packages())
    ]
    return {"saved_content": saved_content, "remaining_dirty": remaining}


def main():
    masters = ensure_arch_masters()
    tex, atlas_sync = ensure_sign_atlas_texture()
    slot_to_mat = build_hotel_materials(masters, tex)
    bind_res = bind_materials_to_mesh_and_actor(slot_to_mat)
    light_res = build_hotel_ies_lights()
    save_res = save_dirty_level_and_assets()
    out = {
        "asset_id": ASSET_ID,
        "arch_folder": ARCH_FOLDER,
        "atlas_sync": atlas_sync,
        "materials_bound": bind_res,
        "lighting": light_res,
        "save": save_res,
    }
    out["replay_receipt"] = lookdev_utils.write_replay_receipt(
        ASSET_ID,
        {
            "asset_id": ASSET_ID,
            "atlas_sync": atlas_sync,
            "lighting": light_res,
        },
    )
    return out


if __name__ == "__main__":
    RESULT = main()
