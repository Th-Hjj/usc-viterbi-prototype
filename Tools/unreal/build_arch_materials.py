"""Build the next-generation UE 5.9 + Lumen architectural master material library under /Game/USC/Materials/Arch/.

Design principles (modern 3A city pipeline, zero "painted-on AI look"):
1. M_Arch_GlassClean:
   Pure physical single-sheet glass with Schlick Fresnel grazing reflection and subtle glass wave normal.
   Zero procedural mullions drawn on top of 3D frames!
2. M_Arch_InteriorRoom:
   World-space analytical Ray-Box Interior Mapping (Matrix City Sample style) for mid/high-rise windows.
   Projects true 3D room depth (ceiling fixtures, warm recessed walls, soft floor bounce, varied curtains/blinds)
   with outer Fresnel glass reflection and subtle panel tilt — eliminates flat checkerboard emissive tiles.
   Default MullionWidth = 0.0 so it never clashes with 3D mullions.
3. M_Arch_PBRSurface:
   True physical PBR surface (Stone/Travertine, Brushed Anodized Metal, Concrete/Plaster) with multi-frequency
   procedural micro-albedo, roughness variation, and tangent-space normal relief.
   Zero fake Emissive WashNits painted onto walls — walls receive real Lumen GI and IES architectural lights!
4. M_Arch_TexturedPBR:
   Weather-aware external PBR texture master (BaseColorMap + NormalMap + ORMMap[R=AO, G=Rough, B=Metal] + UVTileU/V)
   with automatic MPC_Weather rain darkening/gloss response and ZERO fake wall emissive — supports historical brick,
   glazed roof tiles, carved stone reliefs, timber lacquer, weathered steel bridges, mosaic tiles, etc.
5. M_Arch_FixtureGlow:
   Dedicated physical emissive surface strictly for actual light fixtures (coves, recessed troughs, lightboxes),
   driving Lumen GI cleanly across clear_afternoon / night / rain_night via MPC_Weather.

Run inside the open Unreal Editor via MCP execute_python:
    import runpy
    res = runpy.run_path(r"E:\\USCViterbi\\Tools\\unreal\\build_arch_materials.py", run_name="__main__")["RESULT"]
"""

import sys
from pathlib import Path
import unreal

_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)
import weather_shader_contract as WSC

LIB = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
FOLDER = "/Game/USC/Materials/Arch"
MPC_PATH = "/Game/USC/Materials/MPC_Weather"
MP = unreal.MaterialProperty
TYPES = unreal.CustomMaterialOutputType


class ArchGraph:
    def __init__(self, name: str, mpc):
        if not EAL.does_directory_exist(FOLDER):
            EAL.make_directory(FOLDER)
        path = f"{FOLDER}/{name}"
        if EAL.does_asset_exist(path):
            mat = unreal.load_asset(path)
        else:
            mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
                name, FOLDER, unreal.Material, unreal.MaterialFactoryNew()
            )
        if not isinstance(mat, unreal.Material):
            raise RuntimeError(f"Failed to load/create material: {path}")
        LIB.delete_all_material_expressions(mat)
        LIB.set_base_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        self.mat = mat
        self.mpc = mpc
        self.row = 0
        self.inputs = {}

    def node(self, typ, x, **props):
        n = LIB.create_material_expression(self.mat, typ, x, self.row * 86)
        self.row += 1
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def param(self, key: str, val):
        if isinstance(val, tuple):
            self.inputs[key] = self.node(
                unreal.MaterialExpressionVectorParameter,
                -1300,
                parameter_name=key,
                default_value=unreal.LinearColor(*val, 1.0),
            )
        else:
            self.inputs[key] = self.node(
                unreal.MaterialExpressionScalarParameter,
                -1300,
                parameter_name=key,
                default_value=float(val),
            )

    def weather(self, name: str):
        self.inputs[name] = self.node(
            unreal.MaterialExpressionCollectionParameter,
            -1300,
            collection=self.mpc,
            parameter_name=name,
        )

    def setup_unified_exposure(self, default_use_shelter: float = 1.0):
        """Wire CAL-02 3D height-aware RainExposure + InstantWind + N.z soffit guard."""
        self.param("UseShelterMask", default_use_shelter)
        eval_node, inst_wind = WSC.add_unified_weather_exposure_node(
            self.mat,
            -880,
            self.row * 86,
            self.inputs["WP"],
            self.inputs["N"],
            self.inputs["Wetness"],
            self.inputs["WetResponse"],
            self.inputs["UseShelterMask"],
        )
        self.row += 7
        self.inputs["WeatherExp"] = eval_node
        self.inputs["InstantWind"] = inst_wind

    def custom_output(self, prop: str, code: str, names: str, rgb: bool = False):
        n = self.node(
            unreal.MaterialExpressionCustom,
            -380,
            description=prop,
            code=code,
            output_type=TYPES.CMOT_FLOAT3 if rgb else TYPES.CMOT_FLOAT1,
        )
        pins = []
        for key in names.split():
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", key)
            pins.append(pin)
        n.set_editor_property("inputs", pins)
        for key in names.split():
            if not LIB.connect_material_expressions(self.inputs[key], "", n, key):
                raise RuntimeError(f"Connect failed: {prop} <- {key}")
        if not LIB.connect_material_property(n, "", getattr(MP, f"MP_{prop}")):
            raise RuntimeError(f"Output connect failed: {prop}")

    def finish(self) -> str:
        LIB.layout_material_expressions(self.mat)
        WSC.assert_material_compiled(self.mat, self.mat.get_name())
        if not EAL.save_loaded_asset(self.mat, False):
            raise RuntimeError(f"Failed to save {self.mat.get_path_name()}")
        return self.mat.get_path_name()


WET_SNIPPET = "float w = saturate(WeatherExp.x);\n"


def build_glass_clean(mpc) -> str:
    """Native Substrate physical translucent single-sheet architectural glass (IOR 1.5, Fresnel SubstrateWeight coverage + rain streak normal, zero fake mullions)."""
    g = ArchGraph("M_Arch_GlassClean", mpc)
    g.mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    g.mat.set_editor_property("two_sided", True)
    g.mat.set_editor_property(
        "translucency_lighting_mode",
        unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
    )

    g.inputs["WP"] = g.node(unreal.MaterialExpressionWorldPosition, -1300)
    g.inputs["N"] = g.node(unreal.MaterialExpressionVertexNormalWS, -1300)
    g.inputs["V"] = g.node(unreal.MaterialExpressionCameraVectorWS, -1300)
    g.weather("Wetness")
    g.weather("RainIntensity")
    g.inputs["Time"] = g.node(unreal.MaterialExpressionTime, -1300)

    g.param("GlassTint", (0.78, 0.88, 0.87))
    g.param("GlassThicknessCm", 1.0)
    g.param("OpacityMin", 0.08)
    g.param("OpacityMax", 0.34)
    g.param("Roughness", 0.032)
    g.param("WetResponse", 0.65)
    g.param("WaveStrength", 0.003)
    g.param("RainStreakStrength", 0.018)
    g.setup_unified_exposure(1.0)

    # Subtle glass surface tint (only visible proportional to Fresnel coverage Weight)
    diff_expr = g.node(
        unreal.MaterialExpressionCustom,
        -760,
        description="GlassSurfaceTint",
        code="return GlassTint.rgb * 0.14;",
        output_type=TYPES.CMOT_FLOAT3,
    )
    dpin = unreal.CustomInput()
    dpin.set_editor_property("input_name", "GlassTint")
    diff_expr.set_editor_property("inputs", [dpin])
    LIB.connect_material_expressions(g.inputs["GlassTint"], "", diff_expr, "GlassTint")

    rough_expr = g.node(
        unreal.MaterialExpressionCustom,
        -760,
        description="GlassRoughness",
        code=WET_SNIPPET + """
// Roughness is a surface property and does not depend on the camera (see build_landmark_materials.py).
return clamp(Roughness * lerp(1.0, 0.55, w), 0.022, 0.22);
""",
        output_type=TYPES.CMOT_FLOAT1,
    )
    pins = []
    for k in ("WP", "WeatherExp", "Roughness"):
        p = unreal.CustomInput()
        p.set_editor_property("input_name", k)
        pins.append(p)
    rough_expr.set_editor_property("inputs", pins)
    for k in ("WP", "WeatherExp", "Roughness"):
        LIB.connect_material_expressions(g.inputs[k], "", rough_expr, k)

    norm_expr = g.node(
        unreal.MaterialExpressionCustom,
        -760,
        description="GlassWaveAndRainNormal",
        code="""
float3 Nw = normalize(N);
float3 upRef = (abs(Nw.z) < 0.98) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
float3 Tw = normalize(cross(upRef, Nw));
float u_m = dot(WP * 0.01, Tw);
float v_m = WP.z * 0.01;
float px_m = max(fwidth(u_m), fwidth(v_m));
float waveFade = 1.0 - smoothstep(0.04, 0.18, px_m);
float rainFade = 1.0 - smoothstep(0.012, 0.045, px_m);

float3 p = WP * 0.0045;
float wx = sin(p.x * 1.7 + p.z * 0.9) * cos(p.y * 1.3 - p.z * 0.6) * waveFade;
float wy = cos(p.y * 1.5 + p.x * 0.8) * sin(p.z * 1.4 + p.x * 0.5) * waveFade;
float su = u_m * 14.0;
float sv = v_m * 3.8 + Time * lerp(0.95, 1.85, WeatherExp.z);
float streak = sin(su + sin(sv * 1.6) * 0.6) * smoothstep(0.35, 0.95, sin(sv * 2.3 + floor(su) * 3.7));
float rainAmp = saturate(RainIntensity) * RainStreakStrength * saturate(WeatherExp.y) * rainFade;
return normalize(float3(wx * WaveStrength + streak * rainAmp, wy * WaveStrength, 1.0));
""",
        output_type=TYPES.CMOT_FLOAT3,
    )
    npins = []
    for k in ("WP", "N", "Time", "RainIntensity", "WaveStrength", "RainStreakStrength", "WeatherExp"):
        p = unreal.CustomInput()
        p.set_editor_property("input_name", k)
        npins.append(p)
    norm_expr.set_editor_property("inputs", npins)
    for k in ("WP", "N", "Time", "RainIntensity", "WaveStrength", "RainStreakStrength", "WeatherExp"):
        LIB.connect_material_expressions(g.inputs[k], "", norm_expr, k)

    # Schlick Fresnel coverage weight for SubstrateWeight (controls true glass transparency!)
    cov_expr = g.node(
        unreal.MaterialExpressionCustom,
        -760,
        description="GlassFresnelCoverage",
        code="""
float ndv = saturate(abs(dot(normalize(N), normalize(V))));
float fres = pow(1.0 - ndv, 4.0);
float thickMul = clamp(GlassThicknessCm * 0.25 + 0.75, 0.75, 1.5);
return saturate(lerp(OpacityMin, OpacityMax, fres) * thickMul);
""",
        output_type=TYPES.CMOT_FLOAT1,
    )
    cpins = []
    for k in ("N", "V", "OpacityMin", "OpacityMax", "GlassThicknessCm"):
        p = unreal.CustomInput()
        p.set_editor_property("input_name", k)
        cpins.append(p)
    cov_expr.set_editor_property("inputs", cpins)
    for k in ("N", "V", "OpacityMin", "OpacityMax", "GlassThicknessCm"):
        LIB.connect_material_expressions(g.inputs[k], "", cov_expr, k)

    slab = g.node(unreal.MaterialExpressionSubstrateSlabBSDF, -480)
    f0_glass = g.node(unreal.MaterialExpressionConstant3Vector, -760, constant=unreal.LinearColor(0.048, 0.048, 0.048, 1.0))
    LIB.connect_material_expressions(diff_expr, "", slab, "Diffuse Albedo")
    LIB.connect_material_expressions(f0_glass, "", slab, "F0")
    LIB.connect_material_expressions(rough_expr, "", slab, "Roughness")
    LIB.connect_material_expressions(norm_expr, "", slab, "Normal")

    # SubstrateWeight scales SlabBSDF coverage cleanly so straight-on glass is ~88-93% crystal-clear!
    weight_node = g.node(unreal.MaterialExpressionSubstrateWeight, -220)
    LIB.connect_material_expressions(slab, "", weight_node, "A")
    LIB.connect_material_expressions(cov_expr, "", weight_node, "Weight")
    if not LIB.connect_material_property(weight_node, "", MP.MP_FRONT_MATERIAL):
        raise RuntimeError("Failed to connect SubstrateWeight to MP_FRONT_MATERIAL")
    return g.finish()


INTERIOR_RAYBOX_COMMON = """
float3 Nw = normalize(N);
float3 Vw = normalize(V);
float3 Rw = -Vw;
float3 upRef = (abs(Nw.z) < 0.98) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
float3 Tw = normalize(cross(upRef, Nw));
float3 Bw = normalize(cross(Nw, Tw));

float rw = max(RoomWidth, 0.8);
float rh = max(RoomHeight, 1.2);
float rd = max(RoomDepth, 1.2);


float u_m = dot(WP * 0.01, Tw);
float v_m = WP.z * 0.01;

float px_u = fwidth(u_m);
float px_v = fwidth(v_m);
float px_m = max(px_u, px_v);
float2 cell = floor(float2(u_m / rw, v_m / rh));
float2 f_uv = frac(float2(u_m / rw, v_m / rh));
float2 p_m = f_uv * float2(rw, rh);

float h1 = frac(sin(dot(cell, float2(127.1, 311.7))) * 43758.5453);
float h2 = frac(sin(dot(cell, float2(269.5, 183.3))) * 43758.5453);
float h3 = frac(sin(dot(cell, float2(419.2, 371.9))) * 43758.5453);

// Optional procedural mullion with derivative box-filter AA so distant mullions never shimmer
float2 edge_m = min(f_uv, 1.0 - f_uv) * float2(rw, rh);
float2 aa_m = clamp(float2(px_u, px_v) * 0.65, float2(0.002, 0.002), float2(rw, rh) * 0.35);
float paneRaw = (MullionWidth > 0.001)
    ? (smoothstep(max(0.0, MullionWidth * 0.5 - aa_m.x), MullionWidth * 0.5 + aa_m.x, edge_m.x)
     * smoothstep(max(0.0, MullionWidth * 0.5 - aa_m.y), MullionWidth * 0.5 + aa_m.y, edge_m.y))
    : 1.0;
float avgPane = (MullionWidth > 0.001) ? saturate((1.0 - MullionWidth / rw) * (1.0 - MullionWidth / rh)) : 1.0;
float pane = lerp(paneRaw, avgPane, smoothstep(0.25, 0.85, px_m / min(rw, rh)));

// Analytical Ray-Box intersection in room metres: [0..rw] x [0..rh] x [0..rd]
float rx = dot(Rw, Tw);
float ry = dot(Rw, Bw);
float rz = max(dot(Rw, -Nw), 0.06);

float tx = (abs(rx) > 1e-4) ? ((rx > 0.0 ? (rw - p_m.x) : -p_m.x) / rx) : 1e5;
float ty = (abs(ry) > 1e-4) ? ((ry > 0.0 ? (rh - p_m.y) : -p_m.y) / ry) : 1e5;
float tz = rd / rz;
float t_hit = min(min(tx, ty), tz);

float3 hit_m = float3(p_m.x, p_m.y, 0.0) + float3(rx, ry, rz) * t_hit;
float3 h = saturate(hit_m / float3(rw, rh, rd));

float isBack  = step(tz, tx) * step(tz, ty);
float isCeil  = (1.0 - isBack) * step(ty, tx) * step(0.0, ry);
float isFloor = (1.0 - isBack) * step(ty, tx) * (1.0 - step(0.0, ry));
float isSide  = (1.0 - isBack) * (1.0 - step(ty, tx));

// Architectural room shading: warm recessed ceiling fixtures, soft vertical wall falloff, floor & subtle decor bands
float2 cdist = abs(h.xz - float2(0.5, 0.48));
float ceilFixture = smoothstep(0.26, 0.08, cdist.x) * smoothstep(0.28, 0.10, cdist.y);
float wallGrad = lerp(0.32, 0.92, pow(h.y, 0.65)) * (0.72 + 0.28 * sin(h.x * 3.14159));
float depthAtten = lerp(1.0, 0.42, h.z);
float wainscot = lerp(0.76, 1.0, smoothstep(0.24, 0.30, h.y));
float roomShade = isCeil  * lerp(0.52, 1.85, ceilFixture) * depthAtten
                + isBack  * (0.62 * wallGrad * wainscot)
                + isSide  * (0.54 * wallGrad * wainscot * depthAtten)
                + isFloor * (0.28 * depthAtten * (0.85 + 0.15 * sin(h.x * 12.0)));

// Soft varied curtains / roller blinds near top or edges (breaks sterile repetition)
float blindDrop = lerp(0.0, 0.48, step(0.45, h2) * h3);
float blindMask = smoothstep(1.0 - blindDrop - 0.02, 1.0 - blindDrop + 0.02, f_uv.y);
float sideCurtain = step(0.62, h3) * (smoothstep(0.18, 0.12, f_uv.x) + smoothstep(0.82, 0.88, f_uv.x));
float drape = saturate(max(blindMask * 0.72, sideCurtain * 0.82));
float roomVis = lerp(roomShade, 0.22 + 0.18 * (1.0 - f_uv.y), drape);

// Natural occupancy: soft lit rooms + subtle dim rooms + genuinely dark unlit glass (NO binary checkerboard, NO GI flood!)
float litFull = smoothstep(1.0 - Occupancy - 0.06, 1.0 - Occupancy + 0.08, h1);
float litDim  = (1.0 - litFull) * smoothstep(0.66, 0.94, h2) * 0.09;
float roomLight = saturate(litFull * (0.58 + 0.42 * h3) + litDim);

float3 tintWarm = WarmLightColor.rgb;
float3 tintNeutral = NeutralLightColor.rgb;
float3 roomTint = lerp(tintWarm, tintNeutral, step(0.68, h2) * 0.55);

float ndv = saturate(abs(dot(Nw, Vw)));
float fres = 0.06 + 0.94 * pow(1.0 - ndv, 4.5);
"""


GRID_ROOM_COORDS = """
// Rooms follow the wall's UVs (metres along the wall, metres up it) as laid out by FacadeGrid in
// Tools/blender/facade_grid.py, so that a room sits exactly between two ribs and two floor bands.
// UV.x may run either way along the wall; the ray-box needs it to grow along Tw.
float uvAlong = dot(ddx(WP) * ddx(UV.x) + ddy(WP) * ddy(UV.x), Tw);
float u_m = (uvAlong < 0.0 ? -1.0 : 1.0) * UV.x;
float v_m = 1.0 - UV.y;
"""
WORLD_ROOM_COORDS = """
float u_m = dot(WP * 0.01, Tw);
float v_m = WP.z * 0.01;
"""


def build_interior_room(mpc, grid=False) -> str:
    """Analytical Ray-Box Interior Mapping window material with PDO + rain streaks (zero double mullions).

    Rooms are laid out in world space (M_Arch_InteriorRoom), or with grid=True along the wall's UVs
    (M_Arch_InteriorRoomGrid) for walls whose UVs come from a FacadeGrid."""
    g = ArchGraph("M_Arch_InteriorRoomGrid" if grid else "M_Arch_InteriorRoom", mpc)
    coords = GRID_ROOM_COORDS if grid else WORLD_ROOM_COORDS
    room_common = INTERIOR_RAYBOX_COMMON.replace(WORLD_ROOM_COORDS, coords)
    if grid:
        g.inputs["UV"] = g.node(unreal.MaterialExpressionTextureCoordinate, -1300, coordinate_index=0)
    g.inputs["WP"] = g.node(unreal.MaterialExpressionWorldPosition, -1300)
    g.inputs["N"] = g.node(unreal.MaterialExpressionVertexNormalWS, -1300)
    g.inputs["V"] = g.node(unreal.MaterialExpressionCameraVectorWS, -1300)
    g.inputs["Time"] = g.node(unreal.MaterialExpressionTime, -1300)
    g.weather("Wetness")
    g.weather("RainIntensity")
    g.weather("NightLights")
    g.weather("NightEmissiveScale")

    for k, v in dict(
        GlassTint=(0.055, 0.085, 0.105),
        MullionColor=(0.06, 0.065, 0.075),
        RoomWallTint=(0.48, 0.44, 0.39),
        WarmLightColor=(1.0, 0.76, 0.48),
        NeutralLightColor=(0.94, 0.92, 0.88),
        RoomWidth=3.6,
        RoomHeight=3.4,
        RoomDepth=4.2,
        MullionWidth=0.0,
        Occupancy=0.38,
        DayInteriorBoost=0.32,
        NightRoomNits=5.5,
        GlassRoughness=0.045,
        WetResponse=0.70,
        PanelTilt=0.016,
        RainStreakStrength=0.022,
        MaxDepthOffsetCm=16.0,
    ).items():
        g.param(k, v)
    g.setup_unified_exposure(1.0)

    common_keys = (
        "WP N V RoomWidth RoomHeight RoomDepth MullionWidth Occupancy "
        "WarmLightColor NeutralLightColor" + (" UV" if grid else "")
    )
    g.custom_output(
        "BASE_COLOR",
        room_common
        + """
float3 dayRoom = RoomWallTint.rgb * roomVis * DayInteriorBoost;
float3 glassCol = lerp(GlassTint.rgb + dayRoom, GlassTint.rgb * 1.35, fres);
return lerp(MullionColor.rgb, glassCol, pane);
""",
        common_keys + " RoomWallTint DayInteriorBoost GlassTint MullionColor",
        rgb=True,
    )
    g.custom_output(
        "EMISSIVE_COLOR",
        room_common
        + """
float nl = saturate(NightLights);
// Subtle daytime interior warmth + rich parallax 3D warm rooms at night (attenuated realistically by glass Fresnel!)
float trans = saturate(1.0 - fres * 0.72);
float3 nightCol = roomTint * roomVis * roomLight * NightRoomNits * nl * NightEmissiveScale * trans;
float3 daySubtle = roomTint * roomVis * roomLight * 0.45 * (1.0 - nl) * trans;
return (nightCol + daySubtle) * pane;
""",
        common_keys + " NightLights NightEmissiveScale NightRoomNits",
        rgb=True,
    )
    g.custom_output(
        "ROUGHNESS",
        WET_SNIPPET + """
// Roughness is a surface property and does not depend on the camera (see build_landmark_materials.py).
return clamp(GlassRoughness * lerp(1.0, 0.55, w), 0.026, 0.24);
""",
        "WP WeatherExp GlassRoughness",
    )
    g.custom_output("METALLIC", "return 0.08;", "GlassRoughness")
    g.custom_output("SPECULAR", "return 0.85;", "GlassRoughness")
    g.custom_output(
        "NORMAL",
        """
float3 Nw = normalize(N);
float3 upRef = (abs(Nw.z) < 0.98) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
float3 Tw = normalize(cross(upRef, Nw));
""" + coords + """
float px_m = max(fwidth(u_m), fwidth(v_m));
float tiltFade = 1.0 - smoothstep(0.05, 0.24, px_m);
float rainFade = 1.0 - smoothstep(0.012, 0.042, px_m);

float2 cell = floor(float2(u_m / max(RoomWidth, 0.8), v_m / max(RoomHeight, 1.2)));
float h1 = (frac(sin(dot(cell, float2(127.1, 311.7))) * 43758.5453) - 0.5) * tiltFade;
float h2 = (frac(sin(dot(cell, float2(269.5, 183.3))) * 43758.5453) - 0.5) * tiltFade;
// Wind-modulated rain rivulets streaming down exposed window glass (faded cleanly beyond 25 m so zero far flicker!)
float su = u_m * 15.0;
float sv = v_m * 3.6 + Time * lerp(0.95, 1.85, WeatherExp.z);
float streak = sin(su + sin(sv * 1.7) * 0.55) * smoothstep(0.30, 0.95, sin(sv * 2.4 + floor(su) * 4.1));
float rainAmp = saturate(RainIntensity) * RainStreakStrength * saturate(WeatherExp.y) * rainFade;
return normalize(float3(h1 * PanelTilt + streak * rainAmp, h2 * PanelTilt, 1.0));
""",
        "WP N Time RainIntensity RoomWidth RoomHeight PanelTilt RainStreakStrength WeatherExp" + (" UV" if grid else ""),
        rgb=True,
    )
    # Fade Pixel Depth Offset smoothly to 0 beyond ~25-35 m so distant curtain-wall mullions NEVER Z-fight or HWRT black-speckle!
    g.custom_output(
        "PIXEL_DEPTH_OFFSET",
        room_common
        + """
float pdoFade = 1.0 - smoothstep(0.025, 0.075, px_m);
return clamp(h.z * MaxDepthOffsetCm * pane * pdoFade, 0.0, MaxDepthOffsetCm);
""",
        common_keys + " MaxDepthOffsetCm",
    )
    return g.finish()


PBR_MICRO_COMMON = """
float s = max(TexScale, 0.05);
float2 uv = float2(UV.x, 1.0 - UV.y) * s;
float2 fw_uv = fwidth(uv);
float fw = max(fw_uv.x, fw_uv.y);

// Multi-frequency organic variation + exact analytic UV partial derivatives (100% view-angle-independent!)
float a_ang = uv.x * 1.15 + sin(uv.y * 0.85);
float b_ang = uv.y * 1.05 - sin(uv.x * 0.72);
float sinA = sin(a_ang), cosA = cos(a_ang);
float sinB = sin(b_ang), cosB = cos(b_ang);
float n_low = sinA * cosB;
float dnlow_du = cosA * 1.15 * cosB - sinA * sinB * (-0.72 * cos(uv.x * 0.72));
float dnlow_dv = cosA * (0.85 * cos(uv.y * 0.85)) * cosB - sinA * sinB * 1.05;

float c_ang = uv.x * 5.7 + uv.y * 2.3 + n_low * 1.4;
float d_ang = uv.y * 6.1 - uv.x * 1.9;
float sinC = sin(c_ang), cosC = cos(c_ang);
float sinD = sin(d_ang), cosD = cos(d_ang);
float aa_mid = exp(-min(40.0, fw * 10.0));
float n_mid = sinC * cosD;
float dnmid_du = (cosC * (5.7 + 1.4 * dnlow_du) * cosD - sinC * sinD * (-1.9)) * aa_mid;
float dnmid_dv = (cosC * (2.3 + 1.4 * dnlow_dv) * cosD - sinC * sinD * 6.1) * aa_mid;

float e_ang = uv.x * 23.0 + uv.y * 19.0;
float f_ang = uv.x * 37.0 - uv.y * 29.0;
float sinE = sin(e_ang), cosE = cos(e_ang);
float sinF = sin(f_ang), cosF = cos(f_ang);
float aa_fine = exp(-min(40.0, fw * 32.0));
float n_fine = sinE * sinF;
float dnfine_du = (23.0 * cosE * sinF + 37.0 * sinE * cosF) * aa_fine;
float dnfine_dv = (19.0 * cosE * sinF - 29.0 * sinE * cosF) * aa_fine;

float g_ang = uv.x * 115.0 + sin(uv.y * 4.5) * 1.8;
float aa_br = exp(-min(40.0, fw_uv.x * 70.0));
float brushed = sin(g_ang) * aa_br;
float dbr_du = (115.0 * cos(g_ang)) * aa_br;
float dbr_dv = (8.1 * cos(uv.y * 4.5) * cos(g_ang)) * aa_br;

// SurfaceType: 0 = Stone/Travertine, 1 = Brushed Anodized Metal, 2 = Concrete/Plaster
float isMetal = smoothstep(0.5, 1.0, SurfaceType) * (1.0 - smoothstep(1.2, 1.8, SurfaceType));
float isConc  = smoothstep(1.5, 2.0, SurfaceType);
float isStone = saturate(1.0 - isMetal - isConc);

float micro = isStone * (0.45 * n_low + 0.35 * n_mid + 0.20 * n_fine)
            + isMetal * (0.25 * n_low + 0.75 * brushed)
            + isConc  * (0.60 * n_low + 0.25 * n_mid + 0.15 * n_fine);

// Frequency-balanced analytic UV gradient (zero screen-space ddx/ddy directional bias!)
float2 dmicro_duv = isStone * (0.45 * float2(dnlow_du, dnlow_dv) * 0.42
                             + 0.35 * float2(dnmid_du, dnmid_dv) * 0.10
                             + 0.20 * float2(dnfine_du, dnfine_dv) * 0.020)
                  + isMetal * (0.25 * float2(dnlow_du, dnlow_dv) * 0.30
                             + 0.75 * float2(dbr_du, dbr_dv) * 0.008)
                  + isConc  * (0.60 * float2(dnlow_du, dnlow_dv) * 0.42
                             + 0.25 * float2(dnmid_du, dnmid_dv) * 0.09
                             + 0.15 * float2(dnfine_du, dnfine_dv) * 0.018);

// Optional crisp architectural stone/panel joints + analytic UV-space bevel slope
float2 sp = max(float2(JointSpacingU, JointSpacingV), 0.10);
float2 fj = frac(uv / sp);
float2 dj = min(fj, 1.0 - fj) * sp;
float2 aaj = clamp(fw_uv * 0.6, 0.0005, sp * 0.25);
float jx = (JointWidth > 0.0005) ? (1.0 - smoothstep(JointWidth * 0.5 - aaj.x, JointWidth * 0.5 + aaj.x, dj.x)) : 0.0;
float jy = (JointWidth > 0.0005) ? (1.0 - smoothstep(JointWidth * 0.5 - aaj.y, JointWidth * 0.5 + aaj.y, dj.y)) : 0.0;
float joint = max(jx, jy);

float2 j_half = float2(JointWidth * 0.5, JointWidth * 0.5);
float2 j_band = max(aaj * 2.0, float2(0.002, 0.002));
float2 j_t = saturate((dj - (j_half - aaj)) / j_band);
float2 j_slope_mag = (JointWidth > 0.0005) ? (6.0 * j_t * (1.0 - j_t) * 1.35) : float2(0.0, 0.0);
float2 j_sign = float2(fj.x < 0.5 ? 1.0 : -1.0, fj.y < 0.5 ? 1.0 : -1.0);
float2 djoint_duv = j_slope_mag * j_sign;
"""


def build_pbr_surface(mpc) -> str:
    """True physical PBR architectural surface (Stone, Brushed Metal, Concrete) — ZERO fake wall emissive!"""
    g = ArchGraph("M_Arch_PBRSurface", mpc)
    g.inputs["UV"] = g.node(unreal.MaterialExpressionTextureCoordinate, -1300, coordinate_index=0)
    g.inputs["WP"] = g.node(unreal.MaterialExpressionWorldPosition, -1300)
    g.inputs["N"] = g.node(unreal.MaterialExpressionVertexNormalWS, -1300)
    g.weather("Wetness")

    for k, v in dict(
        BaseColor=(0.44, 0.41, 0.37),
        Roughness=0.58,
        RoughnessVariation=0.14,
        Metallic=0.0,
        SurfaceType=0.0,
        TexScale=1.0,
        AlbedoVariation=0.075,
        NormalStrength=0.18,
        JointSpacingU=1.20,
        JointSpacingV=0.60,
        JointWidth=0.008,
        JointDarken=0.22,
        WetResponse=0.75,
    ).items():
        g.param(k, v)
    g.setup_unified_exposure(1.0)

    micro_keys = "UV SurfaceType TexScale JointSpacingU JointSpacingV JointWidth"
    g.custom_output(
        "BASE_COLOR",
        WET_SNIPPET
        + PBR_MICRO_COMMON
        + """
float3 col = BaseColor.rgb * (1.0 + AlbedoVariation * micro) * (1.0 - JointDarken * joint);
return col * lerp(1.0, 0.68, w);
""",
        "WeatherExp BaseColor AlbedoVariation JointDarken " + micro_keys,
        rgb=True,
    )
    g.custom_output(
        "ROUGHNESS",
        WET_SNIPPET
        + PBR_MICRO_COMMON
        + """
float r = clamp(Roughness + RoughnessVariation * (-micro) + joint * 0.22, 0.08, 0.96);
return max(0.06, r * lerp(1.0, 0.44, w));
""",
        "WeatherExp Roughness RoughnessVariation " + micro_keys,
    )
    g.custom_output("METALLIC", "return saturate(Metallic);", "Metallic")
    g.custom_output(
        "NORMAL",
        PBR_MICRO_COMMON
        + """
// Analytic UV-space height gradient -> DirectX/UE tangent space (u=UV.x*s, v=(1-UV.y)*s => dh/dU=+dh/du, dh/dV=-dh/dv).
// Completely independent of camera orientation and screen-space ddx/ddy: zero bump drift during yaw/pitch/roll!
float2 grad_uv = clamp(dmicro_duv + djoint_duv, -1.5, 1.5);
float ns = clamp(NormalStrength, 0.0, 1.2);
return normalize(float3(-grad_uv.x * ns, grad_uv.y * ns, 1.0));
""",
        "NormalStrength " + micro_keys,
        rgb=True,
    )
    return g.finish()


def build_fixture_glow(mpc) -> str:
    """Dedicated physical emissive material ONLY for true light fixtures (coves, troffers, sign lightboxes)."""
    g = ArchGraph("M_Arch_FixtureGlow", mpc)
    g.inputs["UV"] = g.node(unreal.MaterialExpressionTextureCoordinate, -1300, coordinate_index=0)
    g.weather("Wetness")
    g.weather("NightLights")
    g.weather("NightEmissiveScale")

    for k, v in dict(
        LightColor=(1.0, 0.80, 0.56),
        DayNits=180.0,
        NightNits=28.0,
        RainNits=14.0,
        EdgeSoftness=0.12,
    ).items():
        g.param(k, v)

    g.custom_output("BASE_COLOR", "return LightColor.rgb * 0.85;", "LightColor", rgb=True)
    g.custom_output("ROUGHNESS", "return 0.35;", "EdgeSoftness")
    g.custom_output(
        "EMISSIVE_COLOR",
        """
float nl = smoothstep(0.08, 0.85, saturate(NightLights));
float w  = saturate(Wetness);
float nightVal = lerp(NightNits, RainNits, w) * NightEmissiveScale;
float nits = lerp(DayNits * lerp(1.0, 0.45, w), nightVal, nl);
// Subtle edge falloff across fixture lens so coves feel like diffused architectural luminaires
float2 f = frac(UV);
float edge = smoothstep(0.0, max(EdgeSoftness, 0.001), min(min(f.x, 1.0 - f.x), min(f.y, 1.0 - f.y)));
return LightColor.rgb * nits * lerp(0.72, 1.0, edge);
""",
        "UV Wetness NightLights NightEmissiveScale LightColor DayNits NightNits RainNits EdgeSoftness",
        rgb=True,
    )
    return g.finish()


def _ensure_default_orm_texture() -> unreal.Texture2D:
    """Create a tiny 4x4 pure-white linear TC_Masks texture so ORMMap (R=AO, G=Rough, B=Metal) defaults cleanly to 1.0."""
    import struct
    import tempfile
    import zlib

    tex_name = "T_Arch_DefaultORM"
    tex_path = f"{FOLDER}/{tex_name}"
    if EAL.does_asset_exist(tex_path):
        tex = unreal.load_asset(tex_path)
        if isinstance(tex, unreal.Texture2D):
            return tex

    def _chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    w, h = 4, 4
    raw = b"".join(b"\x00" + b"\xff\xff\xff" * w for _ in range(h))
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    try:
        tmp.write(png)
        tmp.close()
        task = unreal.AssetImportTask()
        task.filename = tmp.name
        task.destination_path = FOLDER
        task.destination_name = tex_name
        task.replace_existing = True
        task.automated = True
        task.save = True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    finally:
        import os
        try:
            os.unlink(tmp.name)
        except OSError:
            pass

    tex = unreal.load_asset(tex_path)
    if not isinstance(tex, unreal.Texture2D):
        raise RuntimeError(f"Failed to create {tex_path}")
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    EAL.save_loaded_asset(tex, False)
    return tex


def build_textured_pbr(mpc) -> str:
    """Weather-aware external-texture PBR master (BaseColorMap + NormalMap + ORMMap[R=AO, G=Rough, B=Metal]).

    Enables authentic material diversity across all杭州 districts (historical brick/grey roof tiles, carved stone reliefs,
    lacquered timber, ceramic mosaic, weathered bridge steel, glazed tiles) with automatic MPC_Weather rain response
    and ZERO fake wall emissive. For truly unique optical skins (iridescent ceramics, clear-coat lacquer, multi-layer
    foliage/water), landmarks may also author bespoke Substrate master materials under /Game/USC/Materials/Arch/<asset_id>/.
    """
    g = ArchGraph("M_Arch_TexturedPBR", mpc)
    uv_raw = g.node(unreal.MaterialExpressionTextureCoordinate, -1550, coordinate_index=0)
    g.inputs["WP"] = g.node(unreal.MaterialExpressionWorldPosition, -1300)
    g.inputs["N"] = g.node(unreal.MaterialExpressionVertexNormalWS, -1300)
    g.weather("Wetness")

    for k, v in dict(
        BaseColorTint=(1.0, 1.0, 1.0),
        UVTileU=1.0,
        UVTileV=1.0,
        RoughnessScale=0.58,
        RoughnessMin=0.06,
        RoughnessMax=0.96,
        MetallicScale=0.0,
        NormalIntensity=1.0,
        AOStrength=0.65,
        WetResponse=0.75,
        WetDarken=0.65,
    ).items():
        g.param(k, v)
    g.setup_unified_exposure(1.0)

    # Scaled UV coordinate fed into all 3 TextureSampleParameter2D nodes
    uv_scaled = g.node(
        unreal.MaterialExpressionCustom,
        -1220,
        description="ScaledUV",
        code="return float2(UV.x * UVTileU, UV.y * UVTileV);",
        output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT2,
    )
    uv_pins = []
    for nm in ("UV", "UVTileU", "UVTileV"):
        p = unreal.CustomInput()
        p.set_editor_property("input_name", nm)
        uv_pins.append(p)
    uv_scaled.set_editor_property("inputs", uv_pins)
    LIB.connect_material_expressions(uv_raw, "", uv_scaled, "UV")
    LIB.connect_material_expressions(g.inputs["UVTileU"], "", uv_scaled, "UVTileU")
    LIB.connect_material_expressions(g.inputs["UVTileV"], "", uv_scaled, "UVTileV")

    def _tex_param(name: str, default_tex, sampler_type, y_col: int):
        node = g.node(unreal.MaterialExpressionTextureSampleParameter2D, y_col, parameter_name=name)
        node.set_editor_property("texture", default_tex)
        node.set_editor_property("sampler_type", sampler_type)
        LIB.connect_material_expressions(uv_scaled, "", node, "UVs")
        return node

    white_tex = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    norm_tex = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
    orm_tex = _ensure_default_orm_texture()

    g.inputs["TexAlbedo"] = _tex_param("BaseColorMap", white_tex, unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, -960)
    g.inputs["TexNormal"] = _tex_param("NormalMap", norm_tex, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, -960)
    g.inputs["TexORM"] = _tex_param("ORMMap", orm_tex, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, -960)

    g.custom_output(
        "BASE_COLOR",
        WET_SNIPPET
        + """
float ao = lerp(1.0, saturate(TexORM.r), saturate(AOStrength));
float3 col = TexAlbedo.rgb * BaseColorTint.rgb * ao;
return col * lerp(1.0, WetDarken, w);
""",
        "WeatherExp WetDarken TexAlbedo BaseColorTint TexORM AOStrength",
        rgb=True,
    )
    g.custom_output(
        "ROUGHNESS",
        WET_SNIPPET
        + """
float r = clamp(TexORM.g * RoughnessScale, RoughnessMin, RoughnessMax);
return max(0.05, r * lerp(1.0, 0.42, w));
""",
        "WeatherExp TexORM RoughnessScale RoughnessMin RoughnessMax",
    )
    g.custom_output(
        "METALLIC",
        "return saturate(TexORM.b * MetallicScale);",
        "TexORM MetallicScale",
    )
    g.custom_output(
        "NORMAL",
        "return normalize(float3(TexNormal.xy * NormalIntensity, max(0.05, TexNormal.z)));",
        "TexNormal NormalIntensity",
        rgb=True,
    )
    return g.finish()


def main():
    mpc = unreal.load_asset(MPC_PATH)
    if mpc is None:
        raise RuntimeError(f"Missing MPC_Weather: {MPC_PATH}")
    built = [
        build_glass_clean(mpc),
        build_interior_room(mpc),
        build_interior_room(mpc, grid=True),
        build_pbr_surface(mpc),
        build_textured_pbr(mpc),
        build_fixture_glow(mpc),
    ]
    return {"folder": FOLDER, "materials": built}


if __name__ == "__main__":
    RESULT = main()

