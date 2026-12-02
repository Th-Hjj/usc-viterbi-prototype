"""Create or rebuild the weather collections, the sky material and the blockout materials.

Run inside the editor (MCP execute_python with runpy, or -ExecutePythonScript).
Rebuilding keeps the asset paths, so references survive.

Assets:
    /Game/USC/Materials/MPC_Weather          Wetness, RainIntensity, NightLights, NightEmissiveScale
    /Game/USC/Weather/MPC_WindRain           wind vectors the weather director writes every frame
    /Game/USC/Weather/MPC_Celestial          moon and star visibility
    /Game/USC/Weather/M_USC_CelestialSky     sky dome material (sun, moon, stars, night skyglow)
    /Game/USC/Materials/Blockout/M_BlkSurface    ground surfaces, detail from world position
    /Game/USC/Materials/Blockout/M_BlkBuilding   building shells with a procedural window grid
    /Game/USC/Materials/Blockout/MI_<slot>       one instance per material slot of the blockout mesh,
                                                 only once Art/Source/blockout/blk_equad/asset.json exists

This project has no rain. Wetness and RainIntensity stay 0, the two rain shelter textures are not
generated, and the materials take their no-texture branch. The wet and puddle shader code is kept
because it costs nothing while dry and the ground material came with it.

Blockout materials need no UVs: pavers, asphalt grain and the window grid are computed from world
position and the surface normal. Buildings take their wall colour and facade style from vertex
colours written by the blockout builder.
"""

import json
from pathlib import Path

import unreal


REPO = Path(__file__).resolve().parents[2]
ROOT = "/Game/USC/Materials"
WEATHER_FOLDER = "/Game/USC/Weather"
PUDDLE_FOLDER = WEATHER_FOLDER
PUDDLE_MPC_NAME = "MPC_WindRain"
PUDDLE_MPC_PATH = f"{PUDDLE_FOLDER}/{PUDDLE_MPC_NAME}"
PUDDLE_MASK_PATH = f"{PUDDLE_FOLDER}/T_EQuad_PuddleShelterMask"
RAIN_CEILING_PATH = f"{WEATHER_FOLDER}/T_EQuad_RainCeiling"
DEFAULT_PUDDLE_BOUNDS = {
    "min_x_cm": -34000.0,
    "min_y_cm": -34000.0,
    "size_x_cm": 68000.0,
    "size_y_cm": 68000.0,
}
MEL = unreal.MaterialEditingLibrary

# How strongly each blockout surface reacts to rain, its porosity, dry/damp roughness, and surface kind:
# SurfaceKind:
#   0 = porous urban asphalt (SMA carriageway / cycle track)
#   1 = running-bond granite/brick pavers (0.60x0.30 sidewalk / 1.00x0.50 grand plaza / 0.25x0.125 community brick)
#   2 = cut granite/stone (TileX >= 0.5 -> 1.0 m cut-granite kerbstone joints)
#   3 = thermoplastic road paint
#   4 = natural matte green ground (TileX < 0.5 -> damp humus soil, TileX >= 0.5 -> matte turf; ZERO mirror puddles)
#   5 = brushed residential concrete alley (4.0 x 4.0 m saw-cut contraction joints)
SURFACES = {
    "BlkCarriageway":    {"wet": 1.00, "dry_roughness": 0.80, "damp_roughness": 0.25, "wet_darken": 0.44, "porosity": 0.90, "kind": 0.0, "tile": (0.0, 0.0), "base_color": (0.095, 0.098, 0.104)},
    "BlkCycle":          {"wet": 1.00, "dry_roughness": 0.80, "damp_roughness": 0.24, "wet_darken": 0.46, "porosity": 0.82, "kind": 0.0, "tile": (0.0, 0.0)},
    "BlkAlley":          {"wet": 0.94, "dry_roughness": 0.84, "damp_roughness": 0.34, "wet_darken": 0.54, "porosity": 0.85, "kind": 5.0, "tile": (2.0, 2.0)},
    "BlkSidewalk":       {"wet": 0.92, "dry_roughness": 0.78, "damp_roughness": 0.30, "wet_darken": 0.56, "porosity": 0.65, "kind": 5.0, "tile": (1.80, 1.80)},
    "BlkPlazaGrand":     {"wet": 0.92, "dry_roughness": 0.74, "damp_roughness": 0.28, "wet_darken": 0.58, "porosity": 0.65, "kind": 5.0, "tile": (1.60, 1.60)},
    "BlkCommunityBrick": {"wet": 0.90, "dry_roughness": 0.84, "damp_roughness": 0.34, "wet_darken": 0.52, "porosity": 0.80, "kind": 1.0, "tile": (0.25, 0.125)},
    "BlkBlock":          {"wet": 0.72, "dry_roughness": 0.94, "damp_roughness": 0.68, "wet_darken": 0.48, "porosity": 0.90, "kind": 4.0, "tile": (0.0, 0.0)},
    "BlkTurf":           {"wet": 0.55, "dry_roughness": 0.86, "damp_roughness": 0.74, "wet_darken": 0.62, "porosity": 0.85, "kind": 4.0, "tile": (1.0, 0.0), "base_color": (0.094, 0.172, 0.050)},
    "BlkWater":          {"wet": 0.00, "dry_roughness": 0.05, "damp_roughness": 0.05, "wet_darken": 1.00, "porosity": 0.00, "kind": 2.0, "tile": (0.0, 0.0)},
    "BlkTrunk":          {"wet": 0.60, "dry_roughness": 0.90, "damp_roughness": 0.36, "wet_darken": 0.56, "porosity": 0.60, "kind": 2.0, "tile": (0.0, 0.0)},
    "BlkLeaves":         {"wet": 0.40, "dry_roughness": 0.70, "damp_roughness": 0.30, "wet_darken": 0.72, "porosity": 0.25, "kind": 2.0, "tile": (0.0, 0.0)},
    "BlkJet":            {"wet": 0.00, "dry_roughness": 0.25, "damp_roughness": 0.25, "wet_darken": 1.00, "porosity": 0.00, "kind": 2.0, "tile": (0.0, 0.0)},
    "BlkStone":          {"wet": 0.92, "dry_roughness": 0.72, "damp_roughness": 0.28, "wet_darken": 0.58, "porosity": 0.72, "kind": 1.0, "tile": (0.25, 0.125), "base_color": (0.075, 0.064, 0.058)},
    "BlkKerb":           {"wet": 0.88, "dry_roughness": 0.70, "damp_roughness": 0.26, "wet_darken": 0.56, "porosity": 0.55, "kind": 2.0, "tile": (1.0, 0.0)},
    "BlkMarkWhite":      {"wet": 0.82, "dry_roughness": 0.56, "damp_roughness": 0.15, "wet_darken": 0.82, "porosity": 0.12, "kind": 3.0, "tile": (0.0, 0.0)},
    "BlkMarkYellow":     {"wet": 0.82, "dry_roughness": 0.56, "damp_roughness": 0.15, "wet_darken": 0.78, "porosity": 0.12, "kind": 3.0, "tile": (0.0, 0.0)},
}

DETAIL_CODE = """
// PUD-02 + 7-surface urban ground taxonomy micro-detail (zero axis-aligned waffle grid).
// Returns float4(tiltX, tiltY, albedoShade, microMask):
//   Kind 0 (Asphalt):   microMask = poreValley (1 = porous bitumen valley, 0 = mineral aggregate)
//   Kind 1 (Pavers):    microMask = groutMask  (1 = recessed mortar joint, 0 = slab center)
//   Kind 2 (Stone/Krb): microMask = graniteGrain / 1.0 m kerb joint mask
//   Kind 3 (Paint):     microMask = paintSolid (0.65..1.0)
//   Kind 4 (Soil/Turf): microMask = organicGrain (0..1)
//   Kind 5 (Concrete):  microMask = max(expansionJoint, concretePore)
struct GeoNoise
{
    float h21(float2 v)
    {
        float3 p3 = frac(float3(v.x, v.y, v.x) * 0.1031);
        p3 += dot(p3, p3.yzx + 33.33);
        return frac((p3.x + p3.y) * p3.z);
    }
    // C2 quintic value noise + exact analytical derivative (dval/dx, dval/dy) -> impossible to form waffle creases
    float3 vgrad(float2 q)
    {
        float2 i = floor(q);
        float2 f = frac(q);
        float2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
        float2 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);
        float a = h21(i);
        float b = h21(i + float2(1.0, 0.0));
        float c = h21(i + float2(0.0, 1.0));
        float d = h21(i + float2(1.0, 1.0));
        float k0 = a;
        float k1 = b - a;
        float k2 = c - a;
        float k3 = a - b - c + d;
        float val = k0 + k1 * u.x + k2 * u.y + k3 * u.x * u.y;
        float2 grad = du * float2(k1 + k3 * u.y, k2 + k3 * u.x);
        return float3(val, grad.x, grad.y);
    }
    float3 rotGrad(float2 p, float freq, float cs, float sn, float2 shift)
    {
        float2 qr = float2(cs * p.x - sn * p.y, sn * p.x + cs * p.y) * freq + shift;
        float3 vg = vgrad(qr);
        // Rotate gradient back to world XY via transpose rotation matrix
        float2 gw = float2(cs * vg.y + sn * vg.z, -sn * vg.y + cs * vg.z);
        return float3(vg.x, gw.x, gw.y);
    }
};
GeoNoise gn;
float3 n = normalize(N);
float2 p = WP.xy / 100.0;
// Evaluate screen-space footprint before any branch so quad derivatives stay strictly uniform
float pxSize = max(length(ddx(p)), length(ddy(p)));
int kind = (int)floor(SurfaceKind + 0.5);

// Vertical faces: cut-granite kerb risers (Kind 2, TileX >= 0.5) show crisp 1.0 m transverse block joints!
if (n.z < 0.7)
{
    if (kind == 2 && TileX >= 0.5)
    {
        float kStep = max(TileX, 0.5);
        float2 tDir = normalize(float2(-n.y, n.x) + float2(1e-5, 0.0));
        float sCoord = dot(p, tDir) / kStep;
        float sf = frac(sCoord);
        float sd = min(sf, 1.0 - sf) * kStep;
        float kJointAA = max(0.005, pxSize * 0.90);
        float kJoint = 1.0 - smoothstep(0.003, 0.003 + kJointAA, sd);
        float kCell = gn.h21(float2(floor(sCoord), 3.7));
        float kShade = lerp(0.91, 1.07, kCell) * lerp(1.0, 0.54, kJoint);
        return float4(0.0, 0.0, kShade, saturate(0.45 + 0.50 * kJoint));
    }
    return float4(0.0, 0.0, 1.0, 0.5);
}

float shade = 1.0;
float2 tilt = float2(0.0, 0.0);
float microMask = 0.5;

if (kind == 1)
{
    // Running-bond urban stone/brick pavers aligned to USC eQuad 28.13 deg campus grid!
    //   1.00 x 0.50 m = BlkPlazaGrand / 0.25 x 0.125 m = Terracotta Brick & Charcoal Accent Bands
    float tx = (TileX > 0.01) ? TileX : 0.6;
    float ty = (TileY > 0.01) ? TileY : 0.3;
    float isGrand = step(0.90, tx);
    float isBrick = step(tx, 0.35);

    // Pure +1-det rotation from UE XY into USC eQuad campus UV grid (parallel to buildings & walkways!)
    float2 pGrid = float2(0.8819 * p.x + 0.4715 * p.y, -0.4715 * p.x + 0.8819 * p.y);
    float2 q = pGrid / float2(tx, ty);
    q.x += 0.5 * floor(q.y);
    float2 cell = floor(q);
    float2 f = frac(q);

    float dxL = f.x * tx;
    float dxR = (1.0 - f.x) * tx;
    float dyB = f.y * ty;
    float dyT = (1.0 - f.y) * ty;
    float dX = min(dxL, dxR);
    float dY = min(dyB, dyT);
    float joint = min(dX, dY);

    float baseJointW = lerp(0.0040, 0.0032, isGrand);
    baseJointW = lerp(baseJointW, 0.0046, isBrick);
    float jointAA = max(0.0055, pxSize * 0.85);
    float groutRaw = 1.0 - smoothstep(baseJointW, baseJointW + jointAA, joint);
    // Physically conserve mortar area coverage at grazing/far distances so small bricks never alias into 100% wet grout!
    float minTile = min(tx, ty);
    float groutFade = 1.0 - smoothstep(minTile * 0.09, minTile * 0.36, pxSize);
    float avgGrout = saturate(baseJointW * 2.0 / max(minTile, 0.05));
    float grout = lerp(avgGrout, groutRaw, groutFade);

    // 3D chamfered stone edge bevels around every slab (rotated cleanly back to UE world XY!)
    float bevelW = lerp(0.020, 0.014, isBrick);
    float bevelFade = 1.0 - smoothstep(0.012, 0.075, pxSize);
    float bevU = (1.0 - smoothstep(baseJointW, bevelW, dX)) * (1.0 - grout) * ((dxL < dxR) ? -1.0 : 1.0);
    float bevV = (1.0 - smoothstep(baseJointW, bevelW, dY)) * (1.0 - grout) * ((dyB < dyT) ? -1.0 : 1.0);
    float2 bevelGrid = float2(bevU, bevV) * lerp(0.135, 0.115, isGrand) * bevelFade;
    float2 bevelTilt = float2(0.8819 * bevelGrid.x - 0.4715 * bevelGrid.y, 0.4715 * bevelGrid.x + 0.8819 * bevelGrid.y);

    // Flamed granite / porous brick micro-grain (2 rotated octaves, derivative-filtered)
    float gMedFade = 1.0 - smoothstep(0.020, 0.090, pxSize);
    float gFineFade = 1.0 - smoothstep(0.006, 0.026, pxSize);
    float3 g1 = gn.rotGrad(p, lerp(11.5, 16.0, isBrick), 0.79864, 0.60182, float2(3.1, 7.4));
    float3 g2 = gn.rotGrad(p, lerp(34.0, 46.0, isBrick), -0.32557, 0.94552, float2(-11.2, 5.7));
    float grainAmp = lerp(1.0, 0.78, isGrand) * lerp(1.0, 1.38, isBrick);
    float2 grainTilt = (g1.yz * 0.016 * gMedFade + g2.yz * 0.020 * gFineFade) * grainAmp * (1.0 - grout);

    // Per-slab natural height/tilt jitter + broad foot-traffic patina
    float slabH = gn.h21(cell);
    float tileFade = 1.0 - smoothstep(0.16, 0.55, pxSize);
    float2 slabTilt = (float2(gn.h21(cell + 7.0), gn.h21(cell + 13.0)) - 0.5) * lerp(0.026, 0.015, isGrand) * tileFade;
    float3 patina = gn.rotGrad(p, 0.14, 0.92050, 0.39073, float2(1.7, -4.3));

    float bandId = floor(pGrid.y * 0.5);
    float grandBand = lerp(1.0, lerp(0.945, 1.050, gn.h21(float2(bandId, 11.3))), isGrand * (1.0 - smoothstep(0.35, 1.20, pxSize)));

    float slabToneMin = lerp(lerp(0.88, 0.93, isGrand), 0.84, isBrick);
    float slabToneMax = lerp(lerp(1.08, 1.05, isGrand), 1.12, isBrick);
    float groutDark = lerp(0.56, 0.62, isGrand);

    shade = lerp(slabToneMin, slabToneMax, slabH)
          * grandBand
          * lerp(0.93, 1.05, patina.x)
          * lerp(1.0, lerp(0.94, 1.05, g2.x), gFineFade)
          * lerp(1.0, groutDark, grout);
    tilt = slabTilt + bevelTilt + grainTilt;
    microMask = saturate(grout + 0.22 * (1.0 - smoothstep(baseJointW, bevelW + 0.004, joint)) * bevelFade);
}
else if (kind == 0 || kind == 3)
{
    // Open-grade porous urban asphalt (Kind 0) or thermoplastic road marking conforming over asphalt (Kind 3)
    float broadFade = 1.0 - smoothstep(0.20, 0.75, pxSize);
    float medFade   = 1.0 - smoothstep(0.05, 0.22, pxSize);
    float mesoFade  = 1.0 - smoothstep(0.016, 0.068, pxSize);
    float fineFade  = 1.0 - smoothstep(0.004, 0.019, pxSize);
    float microFade = 1.0 - smoothstep(0.002, 0.010, pxSize);

    // Non-orthogonal rotated quintic-gradient octaves (37 deg, 109 deg, 161 deg, 23 deg, 79 deg) -> ZERO waffle grid!
    float3 o0 = gn.rotGrad(p,  0.18, 0.79864,  0.60182, float2( 1.3,  2.7));
    float3 o1 = gn.rotGrad(p,  1.65, -0.32557, 0.94552, float2(-4.1,  8.3));
    float3 o2 = gn.rotGrad(p,  5.70, -0.94552, 0.32557, float2( 9.4, -3.2));
    float3 o3 = gn.rotGrad(p, 17.50, 0.92050,  0.39073, float2(-6.7, -9.1));
    float3 o4 = gn.rotGrad(p, 44.00, 0.19081,  0.98163, float2(13.2,  4.8));
    float3 o5 = gn.rotGrad(p, 88.00, -0.68200, 0.73135, float2(-2.9, 17.5));

    float fineAgg = lerp(0.50, 0.52 * o4.x + 0.48 * o5.x, fineFade);
    float mesoAgg = lerp(0.50, 0.60 * o3.x + 0.40 * o2.x, mesoFade);
    float poreValley = saturate(1.0 - (0.58 * fineAgg + 0.42 * mesoAgg));

    // Subtle longitudinal traffic tire-path polish along USC grid axes (Downey Way U / Watt Way V)
    float2 pGrid = float2(0.8819 * p.x + 0.4715 * p.y, -0.4715 * p.x + 0.8819 * p.y);
    float tireU = 0.5 + 0.5 * sin(pGrid.y * 1.95 + o0.x * 1.2);
    float tireV = 0.5 + 0.5 * sin(pGrid.x * 1.95 + o0.x * 1.2);
    float roadWear = lerp(0.92, 1.07, 0.5 * tireU + 0.5 * tireV) * (1.0 - smoothstep(0.14, 0.65, pxSize)) + smoothstep(0.14, 0.65, pxSize);

    float2 asphaltTilt = o1.yz * 0.013 * broadFade
                       + o2.yz * 0.018 * medFade
                       + o3.yz * 0.025 * mesoFade
                       + o4.yz * 0.036 * fineFade
                       + o5.yz * 0.028 * microFade;

    if (kind == 0)
    {
        // Mineral salt-and-pepper stone aggregate contrast + natural traffic lane wear (8/10 California asphalt)
        float pebbleSpeck = smoothstep(0.62, 0.88, o5.x) * microFade;
        shade = (0.83 + 0.20 * o0.x + 0.08 * o1.x)
              * roadWear
              * lerp(1.0, lerp(0.88, 1.12, o4.x), fineFade)
              * lerp(1.0, 1.18, pebbleSpeck);
        tilt = asphaltTilt;
        microMask = poreValley;
    }
    else
    {
        float wear = smoothstep(0.14, 0.86, 0.65 * o1.x + 0.35 * o2.x);
        float scuff = smoothstep(0.18, 0.82, 0.55 * o3.x + 0.45 * o4.x);
        float paintSolid = saturate(0.72 + 0.28 * wear - 0.14 * (1.0 - scuff) * fineFade);
        shade = lerp(0.84, 1.03, paintSolid) * lerp(0.96, 1.03, o0.x);
        tilt = asphaltTilt * 0.42;
        microMask = paintSolid;
    }
}
else if (kind == 5)
{
    // Brushed California campus concrete aligned cleanly to USC eQuad 28.13 deg grid (1.60 m terrace / 1.80 m sidewalks)
    float tx = (TileX > 0.5) ? TileX : 4.0;
    float ty = (TileY > 0.5) ? TileY : 4.0;
    float2 pGrid = float2(0.8819 * p.x + 0.4715 * p.y, -0.4715 * p.x + 0.8819 * p.y);
    float2 q = pGrid / float2(tx, ty);
    float2 cell = floor(q);
    float2 f = frac(q);
    float dX = min(f.x, 1.0 - f.x) * tx;
    float dY = min(f.y, 1.0 - f.y) * ty;
    float joint = min(dX, dY);

    float jointAA = max(0.007, pxSize * 0.90);
    float expJointRaw = 1.0 - smoothstep(0.005, 0.005 + jointAA, joint);
    float jointFade = 1.0 - smoothstep(min(tx, ty) * 0.12, min(tx, ty) * 0.42, pxSize);
    float expJoint = expJointRaw * jointFade;

    float broadFade = 1.0 - smoothstep(0.18, 0.65, pxSize);
    float medFade   = 1.0 - smoothstep(0.04, 0.18, pxSize);
    float fineFade  = 1.0 - smoothstep(0.005, 0.024, pxSize);

    float3 c0 = gn.rotGrad(p,  0.18, 0.79864,  0.60182, float2( 5.2, -3.7));
    float3 c1 = gn.rotGrad(p,  1.40, -0.32557, 0.94552, float2(-8.1,  2.4));
    float3 c2 = gn.rotGrad(p,  8.50, 0.92050,  0.39073, float2( 3.9, 11.2));
    float3 c3 = gn.rotGrad(p, 32.00, 0.19081,  0.98163, float2(-14.5, 6.8));

    float slabTone = lerp(0.92, 1.07, gn.h21(cell));
    float bevFade = 1.0 - smoothstep(0.015, 0.085, pxSize);
    float bevU = (1.0 - smoothstep(0.005, 0.026, dX)) * (1.0 - expJoint) * ((f.x < 0.5) ? -1.0 : 1.0);
    float bevV = (1.0 - smoothstep(0.005, 0.026, dY)) * (1.0 - expJoint) * ((f.y < 0.5) ? -1.0 : 1.0);
    float2 jointGrid = float2(bevU, bevV) * 0.088 * bevFade;
    float2 jointTilt = float2(0.8819 * jointGrid.x - 0.4715 * jointGrid.y, 0.4715 * jointGrid.x + 0.8819 * jointGrid.y);

    shade = slabTone
          * lerp(0.91, 1.08, 0.60 * c0.x + 0.40 * c1.x)
          * lerp(1.0, lerp(0.93, 1.06, c3.x), fineFade)
          * lerp(1.0, 0.54, expJoint);
    tilt = jointTilt + c1.yz * 0.012 * broadFade + c2.yz * 0.020 * medFade + c3.yz * 0.024 * fineFade;
    float poreVal = saturate(1.0 - (0.55 * c3.x + 0.45 * c2.x));
    microMask = saturate(max(expJoint, poreVal * 0.72));
}
else if (kind == 4)
{
    // Commercial 8/10 California Campus Lawn Turf (TileX >= 0.5) & Rich Planting Soil (TileX < 0.5)
    float isTurf = step(0.5, TileX);
    float broadFade = 1.0 - smoothstep(0.18, 0.72, pxSize);
    float medFade   = 1.0 - smoothstep(0.025, 0.15, pxSize);
    float fineFade  = 1.0 - smoothstep(0.004, 0.026, pxSize);
    float microFade = 1.0 - smoothstep(0.0018, 0.011, pxSize);

    float3 e0 = gn.rotGrad(p,  0.16, 0.79864,  0.60182, float2( 2.1, -6.4));
    float3 e1 = gn.rotGrad(p,  0.95, -0.32557, 0.94552, float2(-5.3,  9.1));
    float3 e2 = gn.rotGrad(p,  4.80, 0.92050,  0.39073, float2( 8.7, -2.5));
    float3 e3 = gn.rotGrad(p, 18.00, 0.19081,  0.98163, float2(-3.6, 13.8));
    float3 e4 = gn.rotGrad(p, 48.00, -0.68200, 0.73135, float2(11.4, -7.2));
    float3 e5 = gn.rotGrad(p, 92.00, 0.54464,  0.83867, float2(-9.2,  4.6));

    // Organic macro moisture/sun mottling + clover/grass tuft clustering + crisp grass-blade speckle
    float macroPatch = 0.56 * e0.x + 0.44 * e1.x;
    float turfTuft   = 0.52 * e2.x + 0.48 * e3.x;
    float bladeGrain = 0.55 * e4.x + 0.45 * e5.x;

    // Subtle manicured USC groundskeeping mowing bands aligned to eQuad campus grid (2.6 m wide passes)
    float2 pGrid = float2(0.8819 * p.x + 0.4715 * p.y, -0.4715 * p.x + 0.8819 * p.y);
    float mowWave = 0.5 + 0.5 * sin(pGrid.y * 2.40 + e0.x * 0.45);
    float mowFade = 1.0 - smoothstep(0.09, 0.42, pxSize);
    float lawnMix = lerp(1.0, lerp(0.935, 1.065, mowWave), isTurf * mowFade);

    shade = lerp(0.74, 1.24, macroPatch)
          * lawnMix
          * lerp(1.0, lerp(0.86, 1.15, turfTuft), medFade)
          * lerp(1.0, lerp(0.82, 1.20, bladeGrain), fineFade);
    float bumpAmp = lerp(1.40, 1.65, isTurf);
    tilt = (e1.yz * 0.018 * broadFade
          + e2.yz * 0.030 * medFade
          + e3.yz * 0.044 * medFade
          + e4.yz * 0.052 * fineFade
          + e5.yz * 0.036 * microFade) * bumpAmp;
    // Pack blade/tuft blend into microMask for rich warm-olive vs deep-emerald turf hue variation downstream!
    microMask = saturate(lerp(macroPatch, 0.45 * macroPatch + 0.30 * turfTuft + 0.25 * bladeGrain, fineFade));
}
else
{
    // Kind 2: Cut granite kerb (TileX >= 0.5 adds 1.0 m block joints) / architectural stone
    float medFade = 1.0 - smoothstep(0.03, 0.14, pxSize);
    float fineFade = 1.0 - smoothstep(0.006, 0.028, pxSize);
    float3 s0 = gn.rotGrad(p,  0.45, 0.79864,  0.60182, float2(4.2, -1.9));
    float3 s1 = gn.rotGrad(p,  8.50, -0.32557, 0.94552, float2(-7.1, 3.3));
    float3 s2 = gn.rotGrad(p, 29.00, 0.92050,  0.39073, float2(2.6, 11.4));

    float kJoint = 0.0;
    float kBlockTone = 1.0;
    float2 kTilt = float2(0.0, 0.0);
    if (TileX >= 0.5)
    {
        float kStep = TileX;
        float2 kq = p / kStep;
        float2 kf = frac(kq);
        float kdX = min(kf.x, 1.0 - kf.x) * kStep;
        float kdY = min(kf.y, 1.0 - kf.y) * kStep;
        float kd = min(kdX, kdY);
        float kAA = max(0.005, pxSize * 0.90);
        kJoint = 1.0 - smoothstep(0.003, 0.003 + kAA, kd);
        kBlockTone = lerp(0.92, 1.06, gn.h21(floor(kq)));
        float kBevFade = 1.0 - smoothstep(0.012, 0.070, pxSize);
        float kbX = (1.0 - smoothstep(0.003, 0.018, kdX)) * (1.0 - kJoint) * ((kf.x < 0.5) ? -1.0 : 1.0);
        float kbY = (1.0 - smoothstep(0.003, 0.018, kdY)) * (1.0 - kJoint) * ((kf.y < 0.5) ? -1.0 : 1.0);
        kTilt = float2(kbX, kbY) * 0.095 * kBevFade;
    }

    shade = kBlockTone * lerp(0.90, 1.06, s0.x) * lerp(1.0, lerp(0.93, 1.06, s2.x), fineFade) * lerp(1.0, 0.58, kJoint);
    tilt = kTilt + s1.yz * 0.018 * medFade + s2.yz * 0.022 * fineFade;
    microMask = saturate(max(kJoint, 0.50 + (s1.x - 0.5) * 0.50 + (s2.x - 0.5) * 0.40 * fineFade));
}

return float4(tilt.x, tilt.y, shade, microMask);
"""

PUDDLE_CODE = """
// Value noise in world metres; puddles collect where two octaves agree.
float2 p = WP.xy / 100.0;
float total = 0.0;
float amplitude = 0.65;
float frequency = 0.35;
for (int octave = 0; octave < 2; ++octave)
{
    float2 q = p * frequency;
    float2 i = floor(q);
    float2 f = frac(q);
    f = f * f * (3.0 - 2.0 * f);
    float a = frac(sin(dot(i, float2(127.1, 311.7))) * 43758.5453);
    float b = frac(sin(dot(i + float2(1, 0), float2(127.1, 311.7))) * 43758.5453);
    float c = frac(sin(dot(i + float2(0, 1), float2(127.1, 311.7))) * 43758.5453);
    float d = frac(sin(dot(i + float2(1, 1), float2(127.1, 311.7))) * 43758.5453);
    total += amplitude * lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
    amplitude *= 0.5;
    frequency *= 3.1;
}
return smoothstep(0.52, 0.68, total);
"""

PUDDLE_UV_CODE = """
float u = saturate((WP.x - MinX) / max(SizeX, 1.0));
float v = saturate((WP.y - MinY) / max(SizeY, 1.0));
return float2(u, v);
"""

EVAL_WET_AND_PUDDLE_CODE = """
float geo = saturate(UseGeo);
float wRaw = saturate(WetRaw) * WetResp;
float rRaw = saturate(RainRaw);
float inBounds = step(MinX, WP.x) * step(WP.x, MinX + SizeX) * step(MinY, WP.y) * step(WP.y, MinY + SizeY);
float gActive = geo * inBounds;

float mapHydro = saturate(MaskSample.r);
float mapDirectRainStatic = saturate(MaskSample.g);
float mapSurfaceWetStatic = saturate(MaskSample.b);
float mapSurfClass = saturate(MaskAlpha);

// PUD-03 v3: Three-Field Physically-Grounded Urban Shelter Hydrology (Zero Fluid Sim, Zero 66 cm Pixel Stairs, Zero Puddle Guillotine!)
//   Field A (directDrop): Heavy/medium raindrop impact -> governs puddle Voronoi ripples & splashes (bridge = mirror-calm water!)
//   Field B (fineMist):   Wide-spectrum fine drizzle & turbulent wind mist -> naturally infiltrates high narrow bridges, blocked by low/deep shelters
//   Field C (puddleSupply & SurfaceWet): Hydrostatic basin runoff continuity + tire/gutter/grout carry modulated by microH!
float dynDirectDrop = mapDirectRainStatic;
float dynFineMist = mapSurfaceWetStatic;
float dynEnable = saturate(UseDynWind) * inBounds;

// Compute exact shared micro-topography height FIRST so wet/dry boundaries break organically along pores, ruts & paver joints!
int skind = (int)floor(SurfaceKind + 0.5);
float2 pm = WP.xy / 100.0;
float microH = 0.34;
if (skind == 1 || (skind != 5 && mapSurfClass > 0.20 && mapSurfClass < 0.50))
{
    // Running-bond pavers matched to each tier's exact TileX x TileY (1.0x0.5 grand plaza, 0.6x0.3 sidewalk, 0.25x0.125 brick)
    float tx = (TileX > 0.01) ? TileX : 0.6;
    float ty = (TileY > 0.01) ? TileY : 0.3;
    float qy = pm.y / ty;
    float qx = pm.x / tx + 0.5 * floor(qy);
    float2 c = floor(float2(qx, qy));
    float2 f = frac(float2(qx, qy));
    float joint = min(min(f.x, 1.0 - f.x) * tx, min(f.y, 1.0 - f.y) * ty);
    float grout = 1.0 - smoothstep(0.005, 0.018, joint);
    float slabR = frac(sin(dot(c, float2(127.1, 311.7))) * 43758.5453);
    float slabH = 0.27 + 0.18 * (slabR - 0.5);

    float2 qm = (pm + float2(7.1, -3.9)) * 1.80;
    float2 im = floor(qm);
    float2 fm = frac(qm);
    fm = fm * fm * (3.0 - 2.0 * fm);
    float ma = frac(sin(dot(im, float2(127.1, 311.7))) * 43758.5453);
    float mb = frac(sin(dot(im + float2(1, 0), float2(127.1, 311.7))) * 43758.5453);
    float mc = frac(sin(dot(im + float2(0, 1), float2(127.1, 311.7))) * 43758.5453);
    float md = frac(sin(dot(im + float2(1, 1), float2(127.1, 311.7))) * 43758.5453);
    float microTex = 0.045 * lerp(lerp(ma, mb, fm.x), lerp(mc, md, fm.x), fm.y);
    microH = clamp(slabH + microTex - 0.15 * grout, 0.07, 0.48);
}
else
{
    // Asphalt & brushed concrete micro-topography: organic multi-scale relief breaking 33 cm texel edges
    float2 q1 = pm * 0.85;
    float2 i1 = floor(q1);
    float2 f1 = frac(q1);
    f1 = f1 * f1 * (3.0 - 2.0 * f1);
    float a1 = frac(sin(dot(i1, float2(127.1, 311.7))) * 43758.5453);
    float b1 = frac(sin(dot(i1 + float2(1, 0), float2(127.1, 311.7))) * 43758.5453);
    float c1 = frac(sin(dot(i1 + float2(0, 1), float2(127.1, 311.7))) * 43758.5453);
    float d1 = frac(sin(dot(i1 + float2(1, 1), float2(127.1, 311.7))) * 43758.5453);
    float n1 = lerp(lerp(a1, b1, f1.x), lerp(c1, d1, f1.x), f1.y);

    float2 q2 = (pm + float2(19.3, -11.7)) * 2.40;
    float2 i2 = floor(q2);
    float2 f2 = frac(q2);
    f2 = f2 * f2 * (3.0 - 2.0 * f2);
    float a2 = frac(sin(dot(i2, float2(127.1, 311.7))) * 43758.5453);
    float b2 = frac(sin(dot(i2 + float2(1, 0), float2(127.1, 311.7))) * 43758.5453);
    float c2 = frac(sin(dot(i2 + float2(0, 1), float2(127.1, 311.7))) * 43758.5453);
    float d2 = frac(sin(dot(i2 + float2(1, 1), float2(127.1, 311.7))) * 43758.5453);
    float n2 = lerp(lerp(a2, b2, f2.x), lerp(c2, d2, f2.x), f2.y);

    microH = 0.24 + 0.14 * n1 + 0.07 * n2;
    if (skind == 5)
    {
        // Concrete alley 4.0 x 4.0 m contraction joints trap shallow water slightly ahead of slab interiors
        float tx = (TileX > 0.5) ? TileX : 4.0;
        float ty = (TileY > 0.5) ? TileY : 4.0;
        float2 cf = frac(pm / float2(tx, ty));
        float cjoint = min(min(cf.x, 1.0 - cf.x) * tx, min(cf.y, 1.0 - cf.y) * ty);
        float cgroove = 1.0 - smoothstep(0.006, 0.024, cjoint);
        microH = clamp(microH + 0.02 - 0.10 * cgroove, 0.10, 0.48);
    }
}

if (dynEnable > 0.5)
{
    float2 invSize = 1.0 / max(float2(SizeX, SizeY), float2(1.0, 1.0));
    float2 baseUV = (floor(saturate((WP.xy - float2(MinX, MinY)) * invSize) * 1024.0) + 0.5) / 1024.0;
    float4 c0 = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, baseUV, 0.0);
    float gz = c0.b * 800.0 - 200.0;

    // Smooth 2-octave world-space organic warp (+/- ~107 cm) completely eliminates 66 cm grid stairs!
    float2 wq1 = pm * 0.34;
    float2 wi1 = floor(wq1); float2 wf1 = frac(wq1); wf1 = wf1 * wf1 * (3.0 - 2.0 * wf1);
    float w1x = lerp(lerp(frac(sin(dot(wi1, float2(127.1, 311.7))) * 43758.5453),
                          frac(sin(dot(wi1 + float2(1, 0), float2(127.1, 311.7))) * 43758.5453), wf1.x),
                     lerp(frac(sin(dot(wi1 + float2(0, 1), float2(127.1, 311.7))) * 43758.5453),
                          frac(sin(dot(wi1 + float2(1, 1), float2(127.1, 311.7))) * 43758.5453), wf1.x), wf1.y);
    float2 wq1b = (pm + float2(31.7, -19.3)) * 0.34;
    float2 wi1b = floor(wq1b); float2 wf1b = frac(wq1b); wf1b = wf1b * wf1b * (3.0 - 2.0 * wf1b);
    float w1y = lerp(lerp(frac(sin(dot(wi1b, float2(127.1, 311.7))) * 43758.5453),
                          frac(sin(dot(wi1b + float2(1, 0), float2(127.1, 311.7))) * 43758.5453), wf1b.x),
                     lerp(frac(sin(dot(wi1b + float2(0, 1), float2(127.1, 311.7))) * 43758.5453),
                          frac(sin(dot(wi1b + float2(1, 1), float2(127.1, 311.7))) * 43758.5453), wf1b.x), wf1b.y);
    float2 wq2 = (pm + float2(11.3, -7.7)) * 0.92;
    float2 wi2 = floor(wq2); float2 wf2 = frac(wq2); wf2 = wf2 * wf2 * (3.0 - 2.0 * wf2);
    float w2x = lerp(lerp(frac(sin(dot(wi2, float2(127.1, 311.7))) * 43758.5453),
                          frac(sin(dot(wi2 + float2(1, 0), float2(127.1, 311.7))) * 43758.5453), wf2.x),
                     lerp(frac(sin(dot(wi2 + float2(0, 1), float2(127.1, 311.7))) * 43758.5453),
                          frac(sin(dot(wi2 + float2(1, 1), float2(127.1, 311.7))) * 43758.5453), wf2.x), wf2.y);
    float2 wq2b = (pm + float2(-23.1, 14.9)) * 0.92;
    float2 wi2b = floor(wq2b); float2 wf2b = frac(wq2b); wf2b = wf2b * wf2b * (3.0 - 2.0 * wf2b);
    float w2y = lerp(lerp(frac(sin(dot(wi2b, float2(127.1, 311.7))) * 43758.5453),
                          frac(sin(dot(wi2b + float2(1, 0), float2(127.1, 311.7))) * 43758.5453), wf2b.x),
                     lerp(frac(sin(dot(wi2b + float2(0, 1), float2(127.1, 311.7))) * 43758.5453),
                          frac(sin(dot(wi2b + float2(1, 1), float2(127.1, 311.7))) * 43758.5453), wf2b.x), wf2b.y);
    float2 warpCm = (float2(w1x, w1y) - 0.5) * 150.0 + (float2(w2x, w2y) - 0.5) * 65.0;

    // Street-canyon drop-size spectrum slopes: heavy drops (1.0x) vs fine wind-blown drizzle/mist (1.65x)
    float2 sxy = WetnessWind.xy * (0.48 / 9.5);
    float slen = length(sxy);
    if (slen > 0.85) sxy *= (0.85 / slen);
    float2 mistSxy = sxy * 1.65;
    float mlen = length(mistSxy);
    if (mlen > 1.15) mistSxy *= (1.15 / mlen);

    float sampleH[8] = { 215.0, 290.0, 385.0, 510.0, 675.0,  920.0, 1320.0, 2000.0 };
    float bandMin[8] = {  40.0, 252.0, 337.0, 447.0, 592.0,  797.0, 1120.0, 1660.0 };
    float bandMax[8] = { 252.0, 337.0, 447.0, 592.0, 797.0, 1120.0, 1660.0, 3900.0 };

    float2 innerRay[4]  = { float2( 0.105,  0.042), float2(-0.105, -0.042), float2( 0.042, -0.105), float2(-0.042,  0.105) };
    float2 innerDisk[4] = { float2( 102.0,   42.0), float2(-102.0,  -42.0), float2(  42.0, -102.0), float2( -42.0,  102.0) };
    float2 outerRay[4]  = { float2( 0.275,  0.115), float2(-0.275, -0.115), float2( 0.115, -0.275), float2(-0.115,  0.275) };
    float2 outerDisk[4] = { float2( 205.0,   85.0), float2(-205.0,  -85.0), float2(  85.0, -205.0), float2( -85.0,  205.0) };

    float directSum = 0.0;
    for (int r = 0; r < 4; ++r)
    {
        float2 ray = sxy + innerRay[r];
        float2 baseXY = WP.xy + warpCm * 0.55 + innerDisk[r];
        float rayOpen = 1.0;
        for (int k = 0; k < 8; ++k)
        {
            float2 qxy = baseXY - ray * sampleH[k];
            float2 rawUV = saturate((qxy - float2(MinX, MinY)) * invSize);
            float2 quv = (floor(rawUV * 1024.0) + 0.5) / 1024.0;
            float4 ck = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, quv, 0.0);
            if (ck.a > 0.5)
            {
                float botZ = ck.r * 2800.0 - 200.0;
                float topZ = ck.g * 4000.0 - 200.0;
                if (botZ <= gz + bandMax[k] && topZ >= gz + bandMin[k])
                {
                    rayOpen = 0.0;
                    break;
                }
            }
        }
        directSum += 0.25 * rayOpen;
    }

    float outerSum = 0.0;
    for (int r = 0; r < 4; ++r)
    {
        float2 ray = mistSxy + outerRay[r];
        float2 baseXY = WP.xy + warpCm + outerDisk[r];
        float rayOpen = 1.0;
        for (int k = 0; k < 8; ++k)
        {
            float2 qxy = baseXY - ray * sampleH[k];
            float2 rawUV = saturate((qxy - float2(MinX, MinY)) * invSize);
            float2 quv = (floor(rawUV * 1024.0) + 0.5) / 1024.0;
            float4 ck = Texture2DSampleLevel(CeilMaskTex, CeilMaskTexSampler, quv, 0.0);
            if (ck.a > 0.5)
            {
                float botZ = ck.r * 2800.0 - 200.0;
                float topZ = ck.g * 4000.0 - 200.0;
                if (botZ <= gz + bandMax[k] && topZ >= gz + bandMin[k])
                {
                    rayOpen = 0.0;
                    break;
                }
            }
        }
        outerSum += 0.25 * rayOpen;
    }

    dynDirectDrop = saturate(directSum);
    dynFineMist = saturate(0.35 * directSum + 0.65 * outerSum);
}

float mapDirectRain = lerp(mapDirectRainStatic, dynDirectDrop, dynEnable);
float fineMist = lerp(mapSurfaceWetStatic, dynFineMist, dynEnable);

float baseWet = wRaw;
float basePuddleMix = saturate(NoisePuddle * wRaw);
float baseRain = rRaw;

// PUD-03 v3 Continuous Hydrostatic Urban Wetness & Shelter Model:
//  - Narrow high footbridge over arterial road (mapSurfClass >= 0.50): tire spray + kerb runoff + fine drizzle keep road richly dark wet (0.80..0.94)
//    and standing puddles hydrostatically continuous (ZERO straight-line guillotine!), while puddles turn mirror-calm inside the rain shadow!
//  - Low bus shelter / deep shopfront overhang (mapSurfClass < 0.50): outer eaves splash zone stays damp-wet, inner bench/arcade recess
//    organically recedes to semi-dry matte stone with darker moisture lingering along mortar joints!
float mapSurfaceWet = mapSurfaceWetStatic;
float puddleSupply = 1.0;
if (mapSurfClass >= 0.50)
{
    float deepShelterReach = saturate((mapSurfaceWetStatic - 0.20) / 0.52);
    float microBias = (0.34 - microH) * 0.32 * (1.0 - mapDirectRain);
    float roadCarry = saturate(mapSurfaceWetStatic * 0.94 + 0.06 * fineMist);
    float roadWetBase = lerp(roadCarry * 0.90, 1.00, saturate(0.55 * fineMist + 0.45 * mapDirectRain));
    mapSurfaceWet = saturate(max(roadWetBase, 0.78 * deepShelterReach) + microBias);
    float roadRunoff = lerp(0.86, 1.00, saturate(0.60 * fineMist + 0.40 * mapDirectRain));
    puddleSupply = roadRunoff * lerp(0.22, 1.00, deepShelterReach);
}
else
{
    float deepShelterReach = saturate((mapSurfaceWetStatic - 0.16) / 0.50);
    float microBias = (0.32 - microH) * 0.65 * (1.0 - mapDirectRain);
    float swCarry = mapSurfaceWetStatic * 0.76;
    float swWetBase = max(saturate(0.62 * fineMist + 0.38 * mapDirectRain), swCarry);
    mapSurfaceWet = saturate(swWetBase + microBias);
    float swRunoff = lerp(0.46, 1.00, saturate(0.65 * fineMist + 0.35 * mapDirectRain));
    puddleSupply = swRunoff * lerp(0.15, 1.00, deepShelterReach);
}

float geoWet = wRaw * mapSurfaceWet;
float waterLevel = mapHydro * puddleSupply * saturate(WetRaw) * saturate(WetResp);
float depthRaw = waterLevel - microH;
float topFace = smoothstep(0.65, 0.85, normalize(N).z);

// Mid-frequency organic sheet-wetness film sheen (breaks up flat damp roughness across open wet asphalt & stone!)
float2 qs = pm * 0.28;
float2 is_c = floor(qs);
float2 fs_c = frac(qs);
fs_c = fs_c * fs_c * (3.0 - 2.0 * fs_c);
float sa = frac(sin(dot(is_c, float2(127.1, 311.7))) * 43758.5453);
float sb = frac(sin(dot(is_c + float2(1, 0), float2(127.1, 311.7))) * 43758.5453);
float sc = frac(sin(dot(is_c + float2(0, 1), float2(127.1, 311.7))) * 43758.5453);
float sd = frac(sin(dot(is_c + float2(1, 1), float2(127.1, 311.7))) * 43758.5453);
float sheetWave = lerp(lerp(sa, sb, fs_c.x), lerp(sc, sd, fs_c.x), fs_c.y);

float geoCapillary = saturate(smoothstep(-0.11, 0.02, depthRaw) + 0.22 * sheetWave * fineMist) * saturate(WetRaw) * saturate(WetResp) * mapSurfaceWet * topFace;
float geoPuddleMix = smoothstep(0.00, 0.13, depthRaw) * topFace;
float geoRain = saturate(rRaw * mapDirectRain);

// Soil & turf (Kind 4) NEVER form standing mirror puddles; water absorbs into earthy matte moisture!
if (skind == 4)
{
    basePuddleMix = 0.0;
    geoPuddleMix = 0.0;
    geoCapillary *= 0.18;
}

float effWet = lerp(baseWet, geoWet, gActive);
float effPuddle = lerp(basePuddleMix, geoPuddleMix, gActive);
float effRain = lerp(baseRain, geoRain, gActive);
float effCapillary = geoCapillary * gActive;
return float4(effWet, effPuddle, effRain, effCapillary);
"""

PUDDLE_RIPPLE_NORMAL_CODE = """
// PUD-02 non-periodic 3x3 Voronoi raindrop dispersion ripples + wind capillary chop + Toksvig distance roughness.
// Returns float4(worldNormal.xyz, waterRoughness).
struct DropHash
{
    float3 h3(float3 p3)
    {
        p3 = frac(p3 * float3(0.1031, 0.1030, 0.0973));
        p3 += dot(p3, p3.yxz + 33.33);
        return frac((p3.xxy + p3.yxx) * p3.zyx);
    }
};
DropHash dh;
float3 n = normalize(N);
float2 p = WP.xy / 100.0;
// Compute derivatives before any branch so quad gradients remain uniform
float pxSize = max(length(ddx(p)), length(ddy(p)));
float baseRough = clamp(BasePuddleRough, 0.012, 0.12);
if (n.z < 0.7) return float4(n, baseRough);

float rain = saturate(RainIntensity);
// Shoreline capillary damping: shallow edges stay calmed by surface tension while deeper interiors ripple freely
float depthWave = smoothstep(0.06, 0.52, saturate(PuddleMix));

float aa0 = 1.0 - smoothstep(0.022, 0.105, pxSize);
float aa1 = 1.0 - smoothstep(0.011, 0.052, pxSize);
float windAA = 1.0 - smoothstep(0.055, 0.240, pxSize);

float2 dropN = float2(0.0, 0.0);
if (rain * depthWave > 0.005)
{
    // Two non-orthogonal rotated, incommensurate 3x3 Voronoi ripple layers (zero cell clipping, zero periodic grid!)
    for (int layer = 0; layer < 2; ++layer)
    {
        float aa = (layer == 0) ? aa0 : aa1;
        if (aa < 0.005) continue;
        float scale = (layer == 0) ? 1.45 : 2.75;
        float cs = (layer == 0) ? 0.92050 : 0.48481; // 23 deg / 61 deg
        float sn = (layer == 0) ? 0.39073 : 0.87462;
        float amp = (layer == 0) ? 0.115 : 0.078;
        float freqK = (layer == 0) ? 34.0 : 42.0;
        float speed = (layer == 0) ? 0.95 : 1.35;
        float2 shift = (layer == 0) ? float2(0.0, 0.0) : float2(17.3, -11.9);

        float2 pr = float2(cs * p.x - sn * p.y, sn * p.x + cs * p.y) * scale + shift;
        float2 iCell = floor(pr);
        float2 fCell = frac(pr);
        float2 layerN = float2(0.0, 0.0);

        for (int oy = -1; oy <= 1; ++oy)
        {
            for (int ox = -1; ox <= 1; ++ox)
            {
                float2 off = float2((float)ox, (float)oy);
                float2 cell = iCell + off;
                float3 seed0 = dh.h3(float3(cell, (float)layer * 19.7 + 1.3));
                float rate = speed * (0.72 + 0.56 * seed0.x);
                float tVal = Time * rate + seed0.y * 17.0;
                float cycle = floor(tVal);
                float phase = frac(tVal);

                // Every drop cycle falls at a fresh random location & stochastically gates activity (no repeating faucet!)
                float3 seedC = dh.h3(float3(cell, cycle + (float)layer * 53.1));
                if (seedC.z > lerp(0.32, 0.78, rain)) continue;

                float2 center = off + lerp(float2(0.14, 0.14), float2(0.86, 0.86), seedC.xy);
                float2 d = fCell - center;
                float r2 = dot(d, d);
                if (r2 > 0.68 || r2 < 1e-6) continue;

                float dist = sqrt(r2);
                float radius = phase * 0.60;
                float dr = dist - radius;
                float pktW = 0.0080 + 0.015 * phase;
                float pkt = exp(-(dr * dr) / pktW);
                float env = smoothstep(0.0, 0.07, phase) * pow(max(1.0 - phase, 1e-4), 1.50);
                float wave = sin(dr * freqK) * pkt * env;
                layerN += (d / dist) * (wave * amp);
            }
        }
        // Rotate accumulated gradient back to world XY
        float2 worldLayerN = float2(cs * layerN.x + sn * layerN.y, -sn * layerN.x + cs * layerN.y);
        dropN += worldLayerN * (rain * depthWave * aa);
    }
}

// Wind-coupled capillary micro-chop aligned with real-time InstantWind.xy & scaled by wind speed!
float wSpd = length(InstantWind.xy);
float2 wA = (wSpd > 0.35) ? (InstantWind.xy / wSpd) : float2(0.88, 0.47);
float2 wB = float2(-wA.y * 0.85 + wA.x * 0.52, wA.x * 0.85 + wA.y * 0.52);
float windAmp = lerp(0.55, 1.85, saturate(wSpd / 12.0));
float pA = dot(p, wA) * 5.1 - Time * (1.25 + 0.22 * wSpd) + 0.65 * sin(dot(p, wB) * 2.1);
float pB = dot(p, wB) * 6.5 - Time * (1.05 + 0.14 * wSpd) + 0.55 * cos(dot(p, wA) * 2.4);
float2 windN = (wA * cos(pA) * 0.0068 + wB * cos(pB) * 0.0046) * windAmp * (0.25 + 0.75 * rain) * depthWave * windAA;

// Toksvig normal-to-roughness conservation: far filtered ripple energy raises water roughness instead of shimmering!
// The only camera-dependent part is the energy of the ripples that were filtered out just above.
float filteredEnergy = saturate(1.0 - (0.60 * aa0 + 0.40 * aa1));
float waterRough = clamp(baseRough + 0.042 * rain * depthWave * filteredEnergy + 0.007 * rain * depthWave, 0.016, 0.16);

float3 outN = normalize(float3(n.xy + windN + dropN, n.z));
return float4(outN, waterRough);
"""

EVAL_SLAB_SHADING_CODE = """
// PUD-02 4-stage Dry / Damp / Wet / Standing-Puddle physical response per surface kind (porosity, grout trapping, road paint).
// Returns float4(baseAlbedoScale, baseRoughness, baseF0, waterAlbedoScale).
float w = saturate(EffWet);
float cap = saturate(Capillary);
float micro = saturate(MicroMask);
float por = saturate(Porosity);
int kind = (int)floor(SurfaceKind + 0.5);
float wetCurve = (w > 1e-5) ? pow(w, 0.78) : 0.0;

float baseAlbedoScale = DetailShade;
float baseRough = DryRough;
float baseF0 = 0.036;
float waterAlbedoScale = DetailShade * 0.58;

if (kind == 0)
{
    // Porous urban asphalt: binder pores darken & gloss FIRST while mineral aggregates stay slightly grittier
    float poreWet = (w > 1e-5) ? saturate(pow(w, 0.62) * (0.60 + 0.54 * micro)) : 0.0;
    float darken = lerp(1.0, WetDarken, lerp(wetCurve, poreWet, por));
    float capDark = lerp(1.0, 0.80, cap);
    baseAlbedoScale = DetailShade * darken * capDark;
    float poreRoughShift = lerp(0.068, -0.092, micro) * smoothstep(0.14, 0.78, w) * por;
    float wetR = clamp(lerp(DryRough, DampRough, wetCurve) + poreRoughShift, 0.12, 0.92);
    baseRough = lerp(wetR, 0.15, cap * 0.56);
    baseF0 = lerp(0.036, 0.025, saturate(wetCurve * 0.70 + cap * 0.30));
    waterAlbedoScale = baseAlbedoScale * 0.56;
}
else if (kind == 1)
{
    // Running-bond flamed granite pavers: recessed mortar joints trap glossy dark water before slabs flood
    float groutWater = micro * smoothstep(0.16, 0.64, w);
    float darken = lerp(1.0, WetDarken, wetCurve) * lerp(1.0, 0.56, groutWater) * lerp(1.0, 0.82, cap);
    baseAlbedoScale = DetailShade * darken;
    float wetR = lerp(DryRough, DampRough, wetCurve);
    float slabR = lerp(wetR, 0.17, cap * 0.50);
    baseRough = lerp(slabR, 0.085, groutWater);
    baseF0 = lerp(0.038, 0.024, saturate(wetCurve * 0.60 + groutWater * 0.40));
    waterAlbedoScale = baseAlbedoScale * 0.60;
}
else if (kind == 3)
{
    // Non-porous thermoplastic crosswalk / lane markings: stays bright & high-contrast when wet, glossy resin finish
    float effDarken = lerp(0.46, WetDarken, micro);
    float darken = lerp(1.0, effDarken, wetCurve) * lerp(1.0, 0.88, cap);
    baseAlbedoScale = DetailShade * darken;
    float wetR = lerp(DryRough, DampRough, wetCurve) + (1.0 - micro) * 0.15;
    baseRough = clamp(lerp(wetR, 0.11, cap * 0.45), 0.09, 0.85);
    baseF0 = lerp(0.044, 0.032, wetCurve);
    waterAlbedoScale = baseAlbedoScale * 0.78;
}
else if (kind == 4)
{
    // Natural damp soil & lawn turf: absorbs rain darkly while staying authentically matte (zero asphalt sheen!)
    float darken = lerp(1.0, WetDarken, wetCurve) * lerp(1.0, 0.90, cap);
    baseAlbedoScale = DetailShade * darken;
    baseRough = clamp(lerp(DryRough, DampRough, wetCurve) + (micro - 0.5) * 0.08, 0.54, 0.96);
    baseF0 = 0.028;
    waterAlbedoScale = baseAlbedoScale * 0.80;
}
else if (kind == 5)
{
    // Brushed residential concrete alley: saw-cut contraction joints & pores darken first; diffused wet sheen
    float jointWet = smoothstep(0.65, 0.95, micro) * smoothstep(0.16, 0.64, w);
    float poreWet = (w > 1e-5) ? saturate(pow(w, 0.66) * (0.58 + 0.50 * micro)) : 0.0;
    float darken = lerp(1.0, WetDarken, lerp(wetCurve, poreWet, por * 0.85)) * lerp(1.0, 0.66, jointWet) * lerp(1.0, 0.84, cap);
    baseAlbedoScale = DetailShade * darken;
    float wetR = clamp(lerp(DryRough, DampRough, wetCurve) + (0.5 - micro) * 0.08 * wetCurve, 0.20, 0.94);
    float slabR = lerp(wetR, 0.20, cap * 0.48);
    baseRough = lerp(slabR, 0.10, jointWet);
    baseF0 = lerp(0.036, 0.025, saturate(wetCurve * 0.65 + cap * 0.35));
    waterAlbedoScale = baseAlbedoScale * 0.60;
}
else
{
    // Cut granite kerbstone / architectural plinths / misc
    float darken = lerp(1.0, WetDarken, wetCurve) * lerp(1.0, 0.84, cap);
    baseAlbedoScale = DetailShade * darken;
    float wetR = lerp(DryRough, DampRough, wetCurve) + (micro - 0.5) * 0.06;
    baseRough = clamp(lerp(wetR, 0.16, cap * 0.50), 0.05, 0.95);
    baseF0 = lerp(0.038, 0.026, wetCurve);
    waterAlbedoScale = baseAlbedoScale * 0.62;
}

return float4(baseAlbedoScale, baseRough, baseF0, waterAlbedoScale);
"""

RECONSTRUCT_BASE_NORMAL_CODE = """
float3 n = normalize(N);
int kind = (int)floor(SurfaceKind + 0.5);
float2 t = TiltXY;
// Flatten water-filled paver mortar & concrete contraction joints toward meniscus level so wet joints catch continuous glints
if (kind == 1 || kind == 5)
{
    float groutWater = smoothstep(0.55, 0.95, saturate(MicroMask)) * smoothstep(0.22, 0.70, saturate(EffWet));
    t *= (1.0 - 0.80 * groutWater);
}
return normalize(float3(n.xy + t, n.z));
"""

WINDOW_INTERIOR_CODE = """
// Next-gen world-space analytical Ray-Box 3D Interior Mapping for background city buildings.
// Preserves per-building VertexColor wall tint & Alpha Style (0..5), replaces flat checkerboard tiles
// with true 3D room depth (ceiling fixtures, warm recessed walls, blinds/curtains, outer Fresnel glass).
// Returns float4(windowMask, roomVis, roomLight, coolMix).
float3 p = WP / 100.0;
float3 Nw = normalize(N);
if (abs(Nw.z) > 0.5) return float4(0.0, 0.0, 0.0, 0.0);

int style = (int)floor(Style * 8.0 + 0.5);
float bay = 3.2, storey = 3.6, x0 = 0.14, x1 = 0.86, y0 = 0.24, y1 = 0.82, litShare = 0.28, shop = 1.0, roomD = 4.2;
if (style == 1)      { bay = 1.8; storey = 3.9; x0 = 0.05; x1 = 0.95; y0 = 0.06; y1 = 0.94; litShare = 0.32; roomD = 4.6; }
else if (style == 2) { bay = 3.6; storey = 3.1; x0 = 0.22; x1 = 0.68; y0 = 0.28; y1 = 0.82; litShare = 0.36; roomD = 3.8; }
else if (style == 3) { bay = 5.4; storey = 4.8; x0 = 0.04; x1 = 0.96; y0 = 0.20; y1 = 0.88; litShare = 0.52; roomD = 5.0; }
else if (style == 4) { bay = 4.0; storey = 3.4; x0 = 0.18; x1 = 0.82; y0 = 0.26; y1 = 0.84; litShare = 0.30; roomD = 4.2; }
else if (style == 5) { bay = 4.8; storey = 10.0; x0 = 0.24; x1 = 0.76; y0 = 0.12; y1 = 0.86; litShare = 0.18; shop = 0.0; roomD = 5.5; }

float3 upRef = float3(0.0, 0.0, 1.0);
float3 Tw = normalize(cross(upRef, Nw));
float3 Bw = normalize(cross(Nw, Tw));
float3 Vw = normalize(V);
float3 Rw = -Vw;

float run = dot(p.xy, Tw.xy);
float fw_run = max(fwidth(run), 1e-4);
float fw_z = max(fwidth(p.z), 1e-4);
float2 seed = floor(Nw.xy * 8.0 + 0.5) * 13.0;
float base = (shop > 0.5) ? 4.6 : 0.6;

float rw = bay, rh = storey;
float u_coord, v_coord;
float winMask = 0.0;
float2 cell;
float2 f_uv;

if (p.z < base && shop > 0.5)
{
    rw = 4.4; rh = 3.6; roomD = 4.8;
    u_coord = run / rw;
    v_coord = (p.z - 0.40) / rh;
    cell = float2(floor(u_coord), -3.0) + seed;
    f_uv = saturate(float2(frac(u_coord), v_coord));
    float aau = clamp(fw_run / rw * 0.75, 0.004, 0.25);
    float aaz = clamp(fw_z * 0.75, 0.015, 0.65);
    float fu = frac(u_coord);
    float maskRaw = smoothstep(0.05 - aau, 0.05 + aau, fu)
                  * (1.0 - smoothstep(0.95 - aau, 0.95 + aau, fu))
                  * smoothstep(0.42 - aaz, 0.42 + aaz, p.z)
                  * (1.0 - smoothstep(3.85 - aaz, 3.85 + aaz, p.z));
    winMask = lerp(maskRaw, 0.82, smoothstep(0.24, 0.75, max(fw_run / rw, fw_z / rh)));
    litShare = 0.72;
}
else
{
    u_coord = run / rw;
    v_coord = (p.z - base) / rh;
    cell = float2(floor(u_coord), floor(v_coord)) + seed;
    f_uv = float2(frac(u_coord), frac(v_coord));
    float aau = clamp(fw_run / rw * 0.75, 0.004, 0.28);
    float aav = clamp(fw_z / rh * 0.75, 0.004, 0.28);
    float maskRaw = smoothstep(x0 - aau, x0 + aau, f_uv.x)
                  * (1.0 - smoothstep(x1 - aau, x1 + aau, f_uv.x))
                  * smoothstep(y0 - aav, y0 + aav, f_uv.y)
                  * (1.0 - smoothstep(y1 - aav, y1 + aav, f_uv.y));
    float avgWin = saturate((x1 - x0) * (y1 - y0));
    winMask = lerp(maskRaw, avgWin, smoothstep(0.22, 0.72, max(fw_run / rw, fw_z / rh)));
}

// Analytical Ray-Box room intersection in metres
float2 p_m = f_uv * float2(rw, rh);
float rx = dot(Rw, Tw);
float ry = dot(Rw, Bw);
float rz = max(dot(Rw, -Nw), 0.06);
float tx = (abs(rx) > 1e-4) ? ((rx > 0.0 ? (rw - p_m.x) : -p_m.x) / rx) : 1e5;
float ty = (abs(ry) > 1e-4) ? ((ry > 0.0 ? (rh - p_m.y) : -p_m.y) / ry) : 1e5;
float tz = roomD / rz;
float t_hit = min(min(tx, ty), tz);
float3 hit_m = float3(p_m.x, p_m.y, 0.0) + float3(rx, ry, rz) * t_hit;
float3 h = saturate(hit_m / float3(rw, rh, roomD));

float isBack  = step(tz, tx) * step(tz, ty);
float isCeil  = (1.0 - isBack) * step(ty, tx) * step(0.0, ry);
float isFloor = (1.0 - isBack) * step(ty, tx) * (1.0 - step(0.0, ry));
float isSide  = (1.0 - isBack) * (1.0 - step(ty, tx));

float2 cdist = abs(h.xz - float2(0.5, 0.48));
float ceilLamp = smoothstep(0.26, 0.08, cdist.x) * smoothstep(0.28, 0.10, cdist.y);
float wallGrad = lerp(0.30, 0.94, pow(h.y, 0.65)) * (0.72 + 0.28 * sin(h.x * 3.14159));
float depthAtten = lerp(1.0, 0.40, h.z);
float roomShade = isCeil  * lerp(0.50, 1.85, ceilLamp) * depthAtten
                + isBack  * (0.62 * wallGrad)
                + isSide  * (0.52 * wallGrad * depthAtten)
                + isFloor * (0.26 * depthAtten);

float h1 = frac(sin(dot(cell, float2(12.9898, 78.233))) * 43758.5453);
float h2 = frac(sin(dot(cell, float2(39.346, 11.135))) * 43758.5453);
float h3 = frac(sin(dot(cell, float2(73.156, 52.235))) * 43758.5453);

// Soft blinds & side curtains
float blindDrop = lerp(0.0, 0.44, step(0.48, h2) * h3);
float blindMask = smoothstep(1.0 - blindDrop - 0.02, 1.0 - blindDrop + 0.02, f_uv.y);
float sideCurtain = step(0.62, h3) * (smoothstep(0.18, 0.11, f_uv.x) + smoothstep(0.82, 0.89, f_uv.x));
float drape = saturate(max(blindMask * 0.72, sideCurtain * 0.80));
float roomVis = lerp(roomShade, 0.22 + 0.16 * (1.0 - f_uv.y), drape);

// Smooth occupancy (lit + subtle dim + genuinely dark unlit glass — zero binary checkerboard, zero Lumen GI flood!)
float litFull = smoothstep(1.0 - litShare - 0.05, 1.0 - litShare + 0.07, h1);
float litDim  = (1.0 - litFull) * smoothstep(0.68, 0.94, h2) * 0.08;
float ndv = saturate(abs(dot(Nw, Vw)));
float fres = 0.06 + 0.94 * pow(1.0 - ndv, 4.5);
float trans = saturate(1.0 - fres * 0.68);
float roomLight = winMask * saturate(litFull * (0.55 + 0.45 * h3) + litDim) * trans;

// Wall architectural floor-band variation when outside window
float wallTone = (p.z < base && shop > 0.5) ? ((p.z > 3.95) ? 0.72 : 0.95) : ((f_uv.y < 0.05) ? 0.84 : (0.94 + 0.08 * h2));
return float4(winMask, lerp(wallTone, roomVis, winMask), roomLight, step(0.65, h2));
"""


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def get_or_create(name, folder, asset_class, factory):
    path = f"{folder}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.load_asset(path)
    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, asset_class, factory)
    require(asset, f"Could not create {path}")
    return asset


class Graph:
    """Small helper for laying out and wiring material expressions."""

    def __init__(self, material):
        self.material = material
        MEL.delete_all_material_expressions(material)
        self.row = 0

    def node(self, expression_class, column=-600, **properties):
        self.row += 1
        expression = MEL.create_material_expression(self.material, expression_class, column, self.row * 110 - 600)
        for key, value in properties.items():
            expression.set_editor_property(key, value)
        return expression

    def scalar(self, name, value):
        return self.node(unreal.MaterialExpressionScalarParameter, -1200, parameter_name=name, default_value=value)

    def vector(self, name, rgb):
        return self.node(unreal.MaterialExpressionVectorParameter, -1200, parameter_name=name,
                         default_value=unreal.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))

    def constant(self, value):
        return self.node(unreal.MaterialExpressionConstant, -1200, r=value)

    def weather(self, collection, name):
        expression = self.node(unreal.MaterialExpressionCollectionParameter, -1200)
        expression.set_editor_property("collection", collection)
        expression.set_editor_property("parameter_name", name)
        return expression

    def multiply(self, a, b):
        expression = self.node(unreal.MaterialExpressionMultiply)
        MEL.connect_material_expressions(a, "", expression, "A")
        MEL.connect_material_expressions(b, "", expression, "B")
        return expression

    def lerp(self, a, b, alpha):
        expression = self.node(unreal.MaterialExpressionLinearInterpolate)
        MEL.connect_material_expressions(a, "", expression, "A")
        MEL.connect_material_expressions(b, "", expression, "B")
        MEL.connect_material_expressions(alpha, "", expression, "Alpha")
        return expression

    def channels(self, source, names):
        flags = {name: name in names for name in "rgba"}
        expression = self.node(unreal.MaterialExpressionComponentMask, -300, **flags)
        MEL.connect_material_expressions(source, "", expression, "")
        return expression

    def custom(self, description, code, output_type, inputs):
        expression = self.node(unreal.MaterialExpressionCustom, -900, description=description, code=code.strip(),
                               output_type=output_type)
        pins = []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        expression.set_editor_property("inputs", pins)
        for name, source in inputs.items():
            if isinstance(source, tuple):
                src_node, src_pin = source
            else:
                src_node, src_pin = source, ""
            require(MEL.connect_material_expressions(src_node, src_pin, expression, name),
                    f"Could not connect {description} <- {name} (pin='{src_pin}')")
        return expression

    def output(self, expression, material_property):
        require(MEL.connect_material_property(expression, "", material_property), f"Could not connect {material_property}")

    def finish(self):
        MEL.recompile_material(self.material)
        require(unreal.EditorAssetLibrary.save_loaded_asset(self.material, False), "Could not save material")


def build_collection():
    collection = get_or_create("MPC_Weather", ROOT, unreal.MaterialParameterCollection,
                               unreal.MaterialParameterCollectionFactoryNew())
    wanted = [
        ("Wetness", 0.0),
        ("RainIntensity", 0.0),
        ("NightLights", 0.0),
        ("NightEmissiveScale", 1.0),
    ]
    # NEVER mutate existing MPC_Weather scalar_parameters list length once created (preserves all 38+ material FGuid refs!)
    parameters = list(collection.get_editor_property("scalar_parameters"))
    existing_names = {str(p.get_editor_property("parameter_name")) for p in parameters}
    if not existing_names:
        for name, default in wanted:
            parameter = unreal.CollectionScalarParameter()
            parameter.set_editor_property("parameter_name", name)
            parameter.set_editor_property("default_value", float(default))
            parameters.append(parameter)
        collection.set_editor_property("scalar_parameters", parameters)
        collection.modify()
        require(unreal.EditorAssetLibrary.save_loaded_asset(collection, False), "Could not save MPC_Weather")
    return collection


def build_celestial_collection():
    """Dedicated /Game/USC/Weather/MPC_Celestial for MoonDiskVisibility, StarVisibility, MoonIllumination, UrbanSkyglow
    (keeps MPC_Weather schema untouched so existing materials never lose FGuid bindings)."""
    if not unreal.EditorAssetLibrary.does_directory_exist(WEATHER_FOLDER):
        unreal.EditorAssetLibrary.make_directory(WEATHER_FOLDER)
    collection = get_or_create("MPC_Celestial", WEATHER_FOLDER, unreal.MaterialParameterCollection,
                               unreal.MaterialParameterCollectionFactoryNew())
    wanted = [
        ("MoonDiskVisibility", 1.0),
        ("StarVisibility", 0.0),
        ("MoonIllumination", 1.0),
        ("UrbanSkyglow", 1.0),
    ]
    existing = [str(p.get_editor_property("parameter_name")) for p in collection.get_editor_property("scalar_parameters")]
    if existing != [name for name, _ in wanted]:
        parameters = []
        for name, default in wanted:
            parameter = unreal.CollectionScalarParameter()
            parameter.set_editor_property("parameter_name", name)
            parameter.set_editor_property("default_value", float(default))
            parameters.append(parameter)
        collection.set_editor_property("scalar_parameters", parameters)
        collection.modify()
        require(unreal.EditorAssetLibrary.save_loaded_asset(collection, False), "Could not save MPC_Celestial")
    return collection


CELESTIAL_SKY_CODE = """
// WTH-03/WTH-01 Hangzhou City-Wide Dual-Celestial Sky Dome (bIsSky=true, MSM_UNLIT):
// Composites UE 5.9 SkyAtmosphereViewLuminance + Sun Disk (Index 0) +
// Hangzhou Bortle-8/9 urban night skyglow dome (preventing dead-black sky behind towers & feeding SkyLight) +
// astronomically exact 3D phase-shaded Lunar Disk (visible crisp at night AND pale in clear daylight) +
// subtle horizon Moon-illusion magnification + Bortle-8 zenith stars.
float3 rd = normalize(WP - CamPos);
float3 sDir = normalize(SunDir);
float3 mDir = normalize(MoonDir);

float clearMask = saturate(1.0 - RainInt * 1.45);
float3 skyCol = ViewLum + SunDisk * clearMask;

// 1. Los Angeles / USC Urban Night Skyglow Dome (directional NE DTLA amber dome + darker SW Pacific horizon + warm-taupe rain cloud canopy)
float nightMask = smoothstep(-0.04, -0.18, sDir.z);
float skyElev = saturate(rd.z);
float horizGlow = pow(1.0 - skyElev, 2.8);
// Unreal axes: +X East, -Y North -> NE toward Downtown LA (~Az 37 deg, 3.5 km away) = normalize(float2(0.60, -0.80))
float2 rdHoriz = normalize(float2(rd.x, rd.y) + float2(1e-5, 0.0));
float dtlaBias = saturate(dot(rdHoriz, float2(0.60, -0.80)) * 0.5 + 0.5);
float3 nightZenith = float3(0.16, 0.24, 0.52);
float3 nightHorizon = lerp(float3(0.62, 0.58, 0.78), float3(1.65, 1.05, 0.68), dtlaBias * dtlaBias);
float3 urbanNightDome = lerp(nightZenith, nightHorizon, horizGlow) * saturate(UrbanGlow) * clearMask;
// LA winter post-rain overcast urban cloud bounce (calibrated so vertical pale walls stay moody, never washed out!)
float3 rainCloudZenith = float3(0.22, 0.20, 0.22);
float3 rainCloudHoriz = lerp(float3(0.34, 0.29, 0.27), float3(0.56, 0.42, 0.32), dtlaBias);
float3 rainNightDome = lerp(rainCloudZenith, rainCloudHoriz, pow(1.0 - skyElev, 1.8)) * saturate(UrbanGlow) * (1.0 - clearMask);
skyCol += (urbanNightDome * nightMask + rainNightDome * saturate(NightLit)) * smoothstep(-0.04, 0.03, rd.z);

// 2. Physical 3D Phase-Shaded Lunar Disk & Aureole anchored to AtmosphereLightDirection(1)
float mVis = saturate(MoonDiskVis) * clearMask;
if (mVis > 0.001 && mDir.z > -0.04)
{
    float cosAng = dot(rd, mDir);
    if (cosAng > 0.85)
    {
        float3 refUp = (abs(mDir.z) < 0.99) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
        float3 mRight = normalize(cross(refUp, mDir));
        float3 mUp = cross(mDir, mRight);

        // Subtle photographic horizon Moon-illusion taper (0.0142 low over skyline -> 0.0112 high overhead)
        float horizT = smoothstep(-0.01, 0.30, mDir.z);
        float moonRad = lerp(0.0142, 0.0112, horizT);
        float2 dXY = float2(dot(rd, mRight), dot(rd, mUp)) / moonRad;
        float r2 = dot(dXY, dXY);
        float rLen = sqrt(max(r2, 1e-6));

        // Horizon reddening & atmospheric extinction (warm harvest amber low on horizon -> silver-white higher up)
        float3 moonTint = lerp(float3(1.0, 0.72, 0.44), float3(0.95, 0.97, 1.0), horizT);
        float aboveH = smoothstep(-0.015, 0.025, rd.z);

        // Soft lunar atmospheric aureole / Mie corona halo around the disk (visible at night/twilight)
        float angRad = acos(clamp(cosAng, -1.0, 1.0));
        float aureole = exp(-angRad / 0.046) * 0.44 * saturate(MoonIllum) * aboveH * saturate(0.25 + 0.75 * nightMask);
        skyCol += moonTint * aureole * mVis;

        if (r2 < 1.15)
        {
            float diskAA = (1.0 - smoothstep(0.94, 1.02, rLen)) * aboveH;
            float nz = sqrt(max(0.0, 1.0 - min(r2, 1.0)));
            float3 nMoon = normalize(mRight * dXY.x + mUp * dXY.y - mDir * nz);

            // Procedural lunar maria (basaltic plains + highlands)
            float2 muv = dXY * 2.05 + float2(0.16, -0.10);
            float m1 = sin(muv.x * 2.3 + cos(muv.y * 2.0) * 0.95) * cos(muv.y * 2.1 - sin(muv.x * 1.7) * 0.75);
            float m2 = sin(muv.x * 4.9 - muv.y * 3.6 + 1.1) * cos(muv.x * 3.4 + muv.y * 4.7);
            float m3 = sin(muv.x * 11.7 + muv.y * 9.3) * 0.5 + 0.5;
            float mariaMask = smoothstep(-0.18, 0.52, m1 * 0.65 + m2 * 0.35);
            float lunarAlbedo = lerp(0.50, 1.00, mariaMask) * (0.92 + 0.08 * m3);

            // Retro-reflective lunar regolith shading (Lommel-Seeliger-like flat bright disk, crisp phase terminator)
            float ndl = dot(nMoon, sDir);
            float litPhase = smoothstep(-0.05, 0.20, ndl) * lerp(0.72, 1.00, saturate(ndl));
            float earthshine = 0.012 * (1.0 - saturate(MoonIllum) * 0.65);

            // Exposure-adaptive physical nits:
            //   Night (EV 5.2): ~28-40 nits so maria stay crisp without ACES whiteout;
            //   Twilight (EV 6.5): ~100-180 nits;
            //   Daytime (EV 13.1): ~1800-2400 nits so clear-day gibbous/quarter Moon appears authentically pale!
            float dayT = smoothstep(-0.03, 0.20, sDir.z);
            float twilT = smoothstep(-0.12, -0.02, sDir.z);
            float nightNits = lerp(26.0, 40.0, horizT);
            float moonPeakNits = lerp(lerp(nightNits, 140.0, twilT), 2200.0, dayT * dayT);
            float3 diskCol = moonTint * lunarAlbedo * (litPhase + earthshine * nightMask) * moonPeakNits;

            // Occlude background sky/stars behind dark lunar limb at night; additive pale disk over daytime sky
            float nightOcc = saturate(1.0 - smoothstep(-0.05, 0.06, sDir.z));
            skyCol = lerp(skyCol, skyCol * (1.0 - diskAA * 0.92), nightOcc * mVis) + diskCol * diskAA * mVis;
        }
    }
}

// 3. Subtle Hangzhou Bortle-8/9 Urban Zenith Stars (brightest 1st/2nd mag stars high above city light dome)
float sVis = saturate(StarVis) * clearMask * smoothstep(0.18, 0.58, rd.z);
if (sVis > 0.005)
{
    float3 sc = rd * 165.0;
    float3 cell = floor(sc);
    float3 f = frac(sc) - 0.5;
    float3 h3 = frac(sin(float3(
        dot(cell, float3(127.1, 311.7, 74.7)),
        dot(cell, float3(269.5, 183.3, 246.1)),
        dot(cell, float3(113.5, 271.9, 124.6))
    )) * 43758.5453);
    float3 jitter = (h3 - 0.5) * 0.62;
    float d2 = dot(f - jitter, f - jitter);
    float isStar = step(0.992, h3.x);
    float starSpot = exp(-d2 * 420.0) * isStar;
    float3 starTint = lerp(float3(1.0, 0.88, 0.74), float3(0.78, 0.88, 1.0), h3.y);
    float starNits = lerp(3.0, 11.5, h3.z * h3.z);
    skyCol += starTint * starSpot * starNits * sVis;
}

return max(skyCol, float3(0.0, 0.0, 0.0));
"""


def build_celestial_sky_material(collection, celestial_mpc):
    """Build /Game/USC/Weather/M_USC_CelestialSky (bIsSky=true) for UE 5.9 dual Sun/Moon SkyAtmosphere."""
    if not unreal.EditorAssetLibrary.does_directory_exist(WEATHER_FOLDER):
        unreal.EditorAssetLibrary.make_directory(WEATHER_FOLDER)
    material = get_or_create("M_USC_CelestialSky", WEATHER_FOLDER, unreal.Material, unreal.MaterialFactoryNew())
    material.set_editor_property("blend_mode", unreal.BlendMode.BLEND_OPAQUE)
    material.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property("two_sided", False)
    material.set_editor_property("is_sky", True)

    g = Graph(material)
    wp = g.node(unreal.MaterialExpressionWorldPosition, -1200)
    cam = g.node(unreal.MaterialExpressionCameraPositionWS, -1200)
    view_lum = g.node(unreal.MaterialExpressionSkyAtmosphereViewLuminance, -1200)
    sun_dir = g.node(unreal.MaterialExpressionSkyAtmosphereLightDirection, -1200, light_index=0)
    moon_dir = g.node(unreal.MaterialExpressionSkyAtmosphereLightDirection, -1200, light_index=1)
    sun_disk = g.node(unreal.MaterialExpressionSkyAtmosphereLightDiskLuminance, -1200, light_index=0)

    moon_vis = g.weather(celestial_mpc, "MoonDiskVisibility")
    star_vis = g.weather(celestial_mpc, "StarVisibility")
    moon_illum = g.weather(celestial_mpc, "MoonIllumination")
    urban_glow = g.weather(celestial_mpc, "UrbanSkyglow")
    rain_int = g.weather(collection, "RainIntensity")
    night_lit = g.weather(collection, "NightLights")

    sky_eval = g.custom(
        "CelestialSkyDiskAndStars",
        CELESTIAL_SKY_CODE,
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {
            "WP": wp,
            "CamPos": cam,
            "ViewLum": view_lum,
            "SunDir": sun_dir,
            "MoonDir": moon_dir,
            "SunDisk": sun_disk,
            "MoonDiskVis": moon_vis,
            "StarVis": star_vis,
            "MoonIllum": moon_illum,
            "UrbanGlow": urban_glow,
            "RainInt": rain_int,
            "NightLit": night_lit,
        },
    )
    g.output(sky_eval, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    g.finish()
    return material


def _ensure_dir(folder):
    if not unreal.EditorAssetLibrary.does_directory_exist(folder):
        unreal.EditorAssetLibrary.make_directory(folder)


def _load_puddle_bounds(district="equad"):
    meta_path = REPO / "Data" / "City" / "build" / district / "puddle_mask.json"
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            return {
                "min_x_cm": float(meta["min_x_cm"]),
                "min_y_cm": float(meta["min_y_cm"]),
                "size_x_cm": float(meta["size_x_cm"]),
                "size_y_cm": float(meta["size_y_cm"]),
            }
        except Exception:
            pass
    return dict(DEFAULT_PUDDLE_BOUNDS)


def build_puddle_collection(bounds=None, use_geometric_default=1.0):
    """Create or update MPC_WindRain (wind vectors, shelter-map bounds) without touching MPC_Weather GUIDs.
    Keeping wind vectors here keeps every ground & rain material within UE's 2-MPC-per-material limit."""
    _ensure_dir(PUDDLE_FOLDER)
    puddle_mpc = get_or_create(
        PUDDLE_MPC_NAME,
        PUDDLE_FOLDER,
        unreal.MaterialParameterCollection,
        unreal.MaterialParameterCollectionFactoryNew(),
    )
    b = bounds or _load_puddle_bounds("equad")
    wanted_scalars = [
        ("UseGeometricPuddles", float(use_geometric_default)),
        ("PuddleMinXCm", float(b["min_x_cm"])),
        ("PuddleMinYCm", float(b["min_y_cm"])),
        ("PuddleSizeXCm", float(b["size_x_cm"])),
        ("PuddleSizeYCm", float(b["size_y_cm"])),
        ("UseDynamicWindWetness", 1.0),
        ("FoliageWindPhase", 0.0),
        # Written by the weather director every frame; without the parameter each play session logs a warning.
        ("RainStreakDensity", 1.0),
    ]
    existing_params = list(puddle_mpc.get_editor_property("scalar_parameters"))
    existing_by_name = {str(p.get_editor_property("parameter_name")): p for p in existing_params}
    new_scalars = []
    for name, default in wanted_scalars:
        if name in existing_by_name:
            p = existing_by_name[name]
            p.set_editor_property("default_value", float(default))
            new_scalars.append(p)
        else:
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", name)
            p.set_editor_property("default_value", float(default))
            new_scalars.append(p)
    # Keep parameters other scripts own. Dropping them orphans their GUIDs in every material that reads
    # them (they then fail to compile).
    wanted_names = {n for n, _ in wanted_scalars}
    new_scalars += [p for p in existing_params if str(p.get_editor_property("parameter_name")) not in wanted_names]
    puddle_mpc.set_editor_property("scalar_parameters", new_scalars)

    wanted_vectors = [
        ("InstantWind",         unreal.LinearColor(3.85, -3.22, 6.0, 1.1)),
        ("WetnessWind",         unreal.LinearColor(3.85, -3.22, 6.0, 1.0)),
        ("CameraVelocity",      unreal.LinearColor(0.0, 0.0, 0.0, 0.0)),
        ("RainAdvectionOffset", unreal.LinearColor(0.0, 0.0, 0.0, 0.0)),
        ("DripClock",           unreal.LinearColor(0.0, 0.0, 0.0, 0.0)),
    ]
    ex_v = list(puddle_mpc.get_editor_property("vector_parameters"))
    ex_v_by_name = {str(p.get_editor_property("parameter_name")): p for p in ex_v}
    new_vectors = []
    for name, default in wanted_vectors:
        if name in ex_v_by_name:
            p = ex_v_by_name[name]
            p.set_editor_property("default_value", default)
            new_vectors.append(p)
        else:
            p = unreal.CollectionVectorParameter()
            p.set_editor_property("parameter_name", name)
            p.set_editor_property("default_value", default)
            new_vectors.append(p)
    wanted_v_names = {n for n, _ in wanted_vectors}
    new_vectors += [p for p in ex_v if str(p.get_editor_property("parameter_name")) not in wanted_v_names]
    puddle_mpc.set_editor_property("vector_parameters", new_vectors)

    puddle_mpc.modify()
    require(unreal.EditorAssetLibrary.save_loaded_asset(puddle_mpc, False), f"Could not save {PUDDLE_MPC_PATH}")
    return puddle_mpc


def build_surface_material(collection, puddle_mpc=None):
    """Native UE 5.9 Substrate dual-slab urban road/sidewalk material:
    Bottom Slab = porous asphalt / running-bond stone pavers with micro-normal;
    Top Water Slab = thin standing-water puddle film (IOR 1.333, F0=0.022) with animated raindrop/wind ripples,
    driven by the baked geometric road-crossfall + overhead rain-shelter mask (with A/B fallback to procedural noise).
    Preserves all existing MI_Blk* parameter names 100%."""
    material = get_or_create("M_BlkSurface", ROOT + "/Blockout", unreal.Material, unreal.MaterialFactoryNew())
    # The blockout mesh has no UVs, so all detail and ripple normals are in world space.
    material.set_editor_property("tangent_space_normal", False)
    g = Graph(material)
    base = g.vector("BaseColor", (0.5, 0.5, 0.5))
    position = g.node(unreal.MaterialExpressionWorldPosition, -1400)
    normal_ws = g.node(unreal.MaterialExpressionVertexNormalWS, -1400)
    time_node = g.node(unreal.MaterialExpressionTime, -1400)
    wet_raw = g.weather(collection, "Wetness")
    rain_raw = g.weather(collection, "RainIntensity")
    wet_resp = g.scalar("WetResponse", 1.0)
    surface_kind = g.scalar("SurfaceKind", 0.0)
    tile_x = g.scalar("TileX", 0.0)
    tile_y = g.scalar("TileY", 0.0)
    puddle_noise = g.custom("PuddlesNoise", PUDDLE_CODE, unreal.CustomMaterialOutputType.CMOT_FLOAT1, {"WP": position})

    mask_tex = unreal.load_asset(PUDDLE_MASK_PATH) if unreal.EditorAssetLibrary.does_asset_exist(PUDDLE_MASK_PATH) else None
    ceil_tex = unreal.load_asset(RAIN_CEILING_PATH) if unreal.EditorAssetLibrary.does_asset_exist(RAIN_CEILING_PATH) else None
    instant_wind = g.weather(puddle_mpc, "InstantWind") if puddle_mpc is not None else g.node(
        unreal.MaterialExpressionConstant4Vector, -1200, constant=unreal.LinearColor(3.85, -3.22, 6.0, 1.1)
    )
    wetness_wind = g.weather(puddle_mpc, "WetnessWind") if puddle_mpc is not None else instant_wind
    use_dyn_wind = g.weather(puddle_mpc, "UseDynamicWindWetness") if (puddle_mpc is not None and isinstance(ceil_tex, unreal.Texture2D)) else g.constant(0.0)

    if puddle_mpc is not None and isinstance(mask_tex, unreal.Texture2D):
        use_geo = g.weather(puddle_mpc, "UseGeometricPuddles")
        min_x = g.weather(puddle_mpc, "PuddleMinXCm")
        min_y = g.weather(puddle_mpc, "PuddleMinYCm")
        size_x = g.weather(puddle_mpc, "PuddleSizeXCm")
        size_y = g.weather(puddle_mpc, "PuddleSizeYCm")
        puddle_uv = g.custom(
            "PuddleMaskUV",
            PUDDLE_UV_CODE,
            unreal.CustomMaterialOutputType.CMOT_FLOAT2,
            {"WP": position, "MinX": min_x, "MinY": min_y, "SizeX": size_x, "SizeY": size_y},
        )
        tex_node = g.node(unreal.MaterialExpressionTextureSampleParameter2D, -1050, parameter_name="PuddleShelterMask")
        tex_node.set_editor_property("texture", mask_tex)
        tex_node.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        MEL.connect_material_expressions(puddle_uv, "", tex_node, "UVs")

        ceil_obj = g.node(unreal.MaterialExpressionTextureObjectParameter, -1050, parameter_name="RainCeilingMaskObj")
        ceil_obj.set_editor_property("texture", ceil_tex if isinstance(ceil_tex, unreal.Texture2D) else mask_tex)
        ceil_obj.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

        wet_puddle_eval = g.custom(
            "EvalWetAndPuddle",
            EVAL_WET_AND_PUDDLE_CODE,
            unreal.CustomMaterialOutputType.CMOT_FLOAT4,
            {
                "WP": position,
                "N": normal_ws,
                "UseGeo": use_geo,
                "WetRaw": wet_raw,
                "RainRaw": rain_raw,
                "WetResp": wet_resp,
                "NoisePuddle": puddle_noise,
                "MaskSample": tex_node,
                "MaskAlpha": (tex_node, "A"),
                "MinX": min_x,
                "MinY": min_y,
                "SizeX": size_x,
                "SizeY": size_y,
                "CeilMaskTex": ceil_obj,
                "WetnessWind": wetness_wind,
                "UseDynWind": use_dyn_wind,
                "SurfaceKind": surface_kind,
                "TileX": tile_x,
                "TileY": tile_y,
            },
        )
        eff_wet = g.channels(wet_puddle_eval, "r")
        puddle_mix = g.channels(wet_puddle_eval, "g")
        eff_rain = g.channels(wet_puddle_eval, "b")
        capillary = g.channels(wet_puddle_eval, "a")
    else:
        eff_wet = g.multiply(wet_raw, wet_resp)
        # Strictly enforce top-face guard AND zero standing puddles on SurfaceKind == 4 (turf/soil)!
        puddle_mix = g.custom(
            "EvalFallbackPuddle",
            """
float topFace = smoothstep(0.65, 0.85, normalize(N).z);
int skind = (int)floor(SurfaceKind + 0.5);
return (skind == 4) ? 0.0 : saturate(NoisePuddle * EffWet * topFace);
""",
            unreal.CustomMaterialOutputType.CMOT_FLOAT1,
            {"N": normal_ws, "SurfaceKind": surface_kind, "NoisePuddle": puddle_noise, "EffWet": eff_wet},
        )
        eff_rain = rain_raw
        capillary = g.constant(0.0)

    porosity = g.scalar("Porosity", 0.85)
    dry_rough = g.scalar("DryRoughness", 0.85)
    damp_rough = g.scalar("DampRoughness", 0.26)
    wet_darken = g.scalar("WetDarken", 0.44)
    puddle_rough_param = g.scalar("PuddleRoughness", 0.018)

    detail = g.custom("SurfaceDetail", DETAIL_CODE, unreal.CustomMaterialOutputType.CMOT_FLOAT4, {
        "WP": position,
        "N": normal_ws,
        "TileX": tile_x,
        "TileY": tile_y,
        "SurfaceKind": surface_kind,
    })
    detail_tilt = g.channels(detail, "rg")
    detail_shade = g.channels(detail, "b")
    detail_micro = g.channels(detail, "a")

    base_normal = g.custom("ReconstructBaseNormal", RECONSTRUCT_BASE_NORMAL_CODE, unreal.CustomMaterialOutputType.CMOT_FLOAT3, {
        "N": normal_ws,
        "TiltXY": detail_tilt,
        "MicroMask": detail_micro,
        "EffWet": eff_wet,
        "SurfaceKind": surface_kind,
    })

    slab_eval = g.custom("EvalSlabShading", EVAL_SLAB_SHADING_CODE, unreal.CustomMaterialOutputType.CMOT_FLOAT4, {
        "EffWet": eff_wet,
        "Capillary": capillary,
        "MicroMask": detail_micro,
        "DetailShade": detail_shade,
        "DryRough": dry_rough,
        "DampRough": damp_rough,
        "WetDarken": wet_darken,
        "Porosity": porosity,
        "SurfaceKind": surface_kind,
    })
    base_albedo_scale = g.channels(slab_eval, "r")
    base_rough = g.channels(slab_eval, "g")
    base_f0_scalar = g.channels(slab_eval, "b")
    water_albedo_scale = g.channels(slab_eval, "a")

    water_ripple_eval = g.custom("PuddleRippleNormal", PUDDLE_RIPPLE_NORMAL_CODE, unreal.CustomMaterialOutputType.CMOT_FLOAT4, {
        "WP": position,
        "N": normal_ws,
        "Time": time_node,
        "RainIntensity": eff_rain,
        "PuddleMix": puddle_mix,
        "BasePuddleRough": puddle_rough_param,
        "InstantWind": instant_wind,
    })
    water_normal = g.channels(water_ripple_eval, "rgb")
    water_rough = g.channels(water_ripple_eval, "a")

    # Substrate Slab 1 (Porous asphalt / 3D chamfered granite pavers / rich multi-hue California turf)
    base_albedo = g.custom(
        "ModulateSurfaceColor",
        """
int kind = (int)floor(SurfaceKind + 0.5);
float3 col = Base.rgb * AlScale;
if (kind == 4 && TileX >= 0.5)
{
    // Organic California grass hue richness: deep cool emerald thatch -> lush sunlit olive-yellow blade tips!
    float t = saturate(MicroMask);
    float3 shadeTint = lerp(float3(0.72, 0.88, 0.66), float3(1.24, 1.16, 0.68), smoothstep(0.18, 0.85, t));
    col *= shadeTint;
}
else if (kind == 0)
{
    // Subtle warm-cool road mineral aggregate shift between dark bitumen pores & pale granite flecks
    float agg = saturate(1.0 - MicroMask);
    col *= lerp(float3(0.93, 0.95, 0.98), float3(1.08, 1.05, 1.01), smoothstep(0.25, 0.82, agg));
}
return max(col, float3(0.008, 0.008, 0.008));
""".strip(),
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {
            "Base": base,
            "AlScale": base_albedo_scale,
            "MicroMask": detail_micro,
            "SurfaceKind": surface_kind,
            "TileX": tile_x,
        },
    )
    base_f0 = g.multiply(g.node(unreal.MaterialExpressionConstant3Vector, -900, constant=unreal.LinearColor(1.0, 1.0, 1.0, 1.0)), base_f0_scalar)

    slab_asphalt = g.node(unreal.MaterialExpressionSubstrateSlabBSDF, -420)
    MEL.connect_material_expressions(base_albedo, "", slab_asphalt, "Diffuse Albedo")
    MEL.connect_material_expressions(base_f0, "", slab_asphalt, "F0")
    MEL.connect_material_expressions(base_rough, "", slab_asphalt, "Roughness")
    MEL.connect_material_expressions(base_normal, "", slab_asphalt, "Normal")

    # Substrate Slab 2 (Standing water film: submerged surface beneath clear IOR 1.333 water with 3x3 Voronoi ripples & Toksvig AA)
    puddle_albedo = g.multiply(base, water_albedo_scale)
    water_f0 = g.node(unreal.MaterialExpressionConstant3Vector, -900, constant=unreal.LinearColor(0.022, 0.022, 0.022, 1.0))
    slab_water = g.node(unreal.MaterialExpressionSubstrateSlabBSDF, -420)
    MEL.connect_material_expressions(puddle_albedo, "", slab_water, "Diffuse Albedo")
    MEL.connect_material_expressions(water_f0, "", slab_water, "F0")
    MEL.connect_material_expressions(water_rough, "", slab_water, "Roughness")
    MEL.connect_material_expressions(water_normal, "", slab_water, "Normal")

    # Mix asphalt & standing-water slabs smoothly by puddle_mix
    hmix = g.node(unreal.MaterialExpressionSubstrateHorizontalMixing, -180)
    MEL.connect_material_expressions(slab_asphalt, "", hmix, "Background")
    MEL.connect_material_expressions(slab_water, "", hmix, "Foreground")
    MEL.connect_material_expressions(puddle_mix, "", hmix, "Mix")

    g.output(hmix, unreal.MaterialProperty.MP_FRONT_MATERIAL)
    g.finish()
    return material


def build_building_material(collection):
    """Next-gen 3D parallax Interior Mapping background city building material with CAL-02 unified rain exposure."""
    import sys as _sys
    _td = str(Path(__file__).resolve().parent)
    if _td not in _sys.path:
        _sys.path.insert(0, _td)
    import weather_shader_contract as WSC

    material = get_or_create("M_BlkBuilding", ROOT + "/Blockout", unreal.Material, unreal.MaterialFactoryNew())
    g = Graph(material)
    vertex = g.node(unreal.MaterialExpressionVertexColor, -1500)
    wall_colour = g.node(unreal.MaterialExpressionPower, -1200)
    MEL.connect_material_expressions(vertex, "", wall_colour, "Base")
    MEL.connect_material_expressions(g.constant(2.2), "", wall_colour, "Exp")

    wp_node = g.node(unreal.MaterialExpressionWorldPosition, -1200)
    n_node = g.node(unreal.MaterialExpressionVertexNormalWS, -1200)
    v_node = g.node(unreal.MaterialExpressionCameraVectorWS, -1200)
    time_node = g.node(unreal.MaterialExpressionTime, -1200)
    wet_node = g.weather(collection, "Wetness")
    rain_node = g.weather(collection, "RainIntensity")
    wet_resp = g.scalar("WetResponse", 0.78)
    use_shelter = g.scalar("UseShelterMask", 1.0)

    weather_exp, _ = WSC.add_unified_weather_exposure_node(
        material, -920, 420, wp_node, n_node, wet_node, wet_resp, use_shelter
    )
    eff_wet = g.channels(weather_exp, "r")

    windows = g.node(unreal.MaterialExpressionCustom, -900, description="InteriorMapping3D",
                     code=WINDOW_INTERIOR_CODE.strip(),
                     output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    pins = []
    for name in ("WP", "N", "V", "Style"):
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    windows.set_editor_property("inputs", pins)
    MEL.connect_material_expressions(wp_node, "", windows, "WP")
    MEL.connect_material_expressions(n_node, "", windows, "N")
    MEL.connect_material_expressions(v_node, "", windows, "V")
    MEL.connect_material_expressions(vertex, "A", windows, "Style")

    window = g.channels(windows, "r")     # 1 inside window pane, 0 on facade wall
    vis_or_tone = g.channels(windows, "g") # roomVis inside window, wallTone outside window
    room_light = g.channels(windows, "b")  # Fresnel-attenuated 3D room occupancy
    cool_mix = g.channels(windows, "a")    # warm vs neutral/cool interior tone

    wall_dry = g.multiply(wall_colour, vis_or_tone)
    # CAL-02: Exterior blockout walls darken physically when wet (respecting soffits, windward sides & low shelter)
    wall = g.multiply(wall_dry, g.lerp(g.constant(1.0), g.scalar("WetDarken", 0.68), eff_wet))
    # Daytime interior silhouette + dark architectural glass tint (never muddy matte!)
    day_room_tint = g.multiply(g.vector("RoomDayTint", (0.14, 0.14, 0.13)), vis_or_tone)
    glass_base = g.node(unreal.MaterialExpressionAdd, -500)
    MEL.connect_material_expressions(g.vector("GlassColor", (0.04, 0.06, 0.08)), "", glass_base, "A")
    MEL.connect_material_expressions(day_room_tint, "", glass_base, "B")
    g.output(g.lerp(wall, glass_base, window), unreal.MaterialProperty.MP_BASE_COLOR)

    # Outer architectural glass stays physically glossy near camera, lifting smoothly at distance (Toksvig specular AA)
    wall_roughness = g.lerp(g.scalar("DryRoughness", 0.78), g.scalar("DampRoughness", 0.34), eff_wet)
    glass_rough = g.custom(
        "BlkGlassDistRoughness",
        """
// Roughness is a surface property and does not depend on the camera (see build_landmark_materials.py).
return clamp(lerp(GlassRoughness, 0.032, saturate(EffWet)), 0.030, 0.25);
""".strip(),
        unreal.CustomMaterialOutputType.CMOT_FLOAT1,
        {"WP": wp_node, "GlassRoughness": g.scalar("GlassRoughness", 0.055), "EffWet": eff_wet},
    )
    g.output(g.lerp(wall_roughness, glass_rough, window), unreal.MaterialProperty.MP_ROUGHNESS)

    # Wind-modulated rain streaks on exposed window glass panes (faded cleanly beyond ~25 m so zero distant tower normal flicker!)
    glass_rain_norm = g.custom(
        "BlkGlassRainNormal",
        """
float3 Nw = normalize(N);
float3 upRef = (abs(Nw.z) < 0.98) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
float3 Tw = normalize(cross(upRef, Nw));
float u_m = dot(WP * 0.01, Tw);
float v_m = WP.z * 0.01;
float rainFade = 1.0 - smoothstep(0.012, 0.045, max(fwidth(u_m), fwidth(v_m)));
float su = u_m * 14.0;
float sv = v_m * 3.6 + Time * lerp(0.95, 1.85, WeatherExp.z);
float streak = sin(su + sin(sv * 1.7) * 0.55) * smoothstep(0.32, 0.95, sin(sv * 2.4 + floor(su) * 4.1));
float amp = saturate(RainIntensity) * 0.020 * saturate(WeatherExp.y) * saturate(WindowMask) * rainFade;
return normalize(float3(streak * amp, 0.0, 1.0));
""".strip(),
        unreal.CustomMaterialOutputType.CMOT_FLOAT3,
        {"WP": wp_node, "N": n_node, "Time": time_node, "RainIntensity": rain_node, "WeatherExp": weather_exp, "WindowMask": window},
    )
    g.output(glass_rain_norm, unreal.MaterialProperty.MP_NORMAL)

    light_color = g.lerp(g.vector("WarmLightColor", (1.0, 0.74, 0.44)), g.vector("CoolLightColor", (0.86, 0.90, 0.96)), cool_mix)
    night_power = g.multiply(g.weather(collection, "NightLights"), g.weather(collection, "NightEmissiveScale"))
    room_glow = g.multiply(g.multiply(room_light, vis_or_tone), light_color)
    # Calibrated for EV100=4.6 rain_night + Lumen Surface Cache so background towers glow warmly
    # without flooding adjacent landmarks with stray white GI.
    g.output(g.multiply(room_glow, g.multiply(g.scalar("WindowLightNits", 4.2), night_power)),
             unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    g.finish()
    WSC.assert_material_compiled(material, "M_BlkBuilding")
    return material


def build_instances(surface, building):
    manifest = REPO / "Art/Source/blockout/blk_equad/asset.json"
    if not manifest.is_file():
        unreal.log_warning("build_weather_materials: no blk_equad/asset.json yet; blockout instances skipped")
        return []
    asset = json.loads(manifest.read_text(encoding="utf-8"))
    created = []
    for slot in asset["material_slots"]:
        name = slot["name"]
        instance = get_or_create("MI_" + name, ROOT + "/Blockout", unreal.MaterialInstanceConstant,
                                 unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(instance, building if name == "BlkBuilding" else surface)
        r, g, b, _ = slot["rgba"]
        if name in SURFACES and "base_color" in SURFACES[name]:
            r, g, b = SURFACES[name]["base_color"]
        MEL.set_material_instance_vector_parameter_value(instance, "BaseColor", unreal.LinearColor(r, g, b, 1.0))
        if name in SURFACES:
            s = SURFACES[name]
            MEL.set_material_instance_scalar_parameter_value(instance, "WetResponse", s["wet"])
            MEL.set_material_instance_scalar_parameter_value(instance, "DryRoughness", s["dry_roughness"])
            MEL.set_material_instance_scalar_parameter_value(instance, "DampRoughness", s["damp_roughness"])
            MEL.set_material_instance_scalar_parameter_value(instance, "WetDarken", s["wet_darken"])
            MEL.set_material_instance_scalar_parameter_value(instance, "Porosity", s["porosity"])
            MEL.set_material_instance_scalar_parameter_value(instance, "SurfaceKind", s["kind"])
            MEL.set_material_instance_scalar_parameter_value(instance, "TileX", s["tile"][0])
            MEL.set_material_instance_scalar_parameter_value(instance, "TileY", s["tile"][1])
        MEL.update_material_instance(instance)
        require(unreal.EditorAssetLibrary.save_loaded_asset(instance, False), f"Could not save MI_{name}")
        created.append(instance.get_path_name())
    return created


def build_light_functions(collection):
    """Build /Game/USC/Materials/EQuadDetail/M_WF_NightWashFunction and M_WF_InteriorLightFunction
    required by Tools/unreal/arch_lighting.py and setup_weather.py."""
    import sys as _sys
    _td = str(Path(__file__).resolve().parent)
    if _td not in _sys.path:
        _sys.path.insert(0, _td)
    import weather_shader_contract as WSC

    folder = f"{ROOT}/EQuadDetail"
    if not unreal.EditorAssetLibrary.does_directory_exist(folder):
        unreal.EditorAssetLibrary.make_directory(folder)
    built = []
    specs = (
        (
            "M_WF_NightWashFunction",
            "NightWashGate",
            "float gate = smoothstep(0.05, 0.85, saturate(NightLights)) * saturate(NightEmissiveScale);\nreturn float3(gate, gate, gate);",
        ),
        (
            "M_WF_InteriorLightFunction",
            "InteriorExposureScale",
            "float s = lerp(1.0, 0.11 * saturate(NightEmissiveScale), smoothstep(0.05, 0.85, saturate(NightLights)));\nreturn float3(s, s, s);",
        ),
    )
    for mat_name, desc, code in specs:
        material = get_or_create(mat_name, folder, unreal.Material, unreal.MaterialFactoryNew())
        material.set_editor_property("material_domain", unreal.MaterialDomain.MD_LIGHT_FUNCTION)
        g = Graph(material)
        out = g.custom(
            desc,
            code,
            unreal.CustomMaterialOutputType.CMOT_FLOAT3,
            {
                "NightLights": g.weather(collection, "NightLights"),
                "NightEmissiveScale": g.weather(collection, "NightEmissiveScale"),
            },
        )
        g.output(out, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
        g.finish()
        WSC.assert_material_compiled(material, mat_name)
        built.append(material.get_path_name())
    return built


def main():
    collection = build_collection()
    puddle_mpc = build_puddle_collection()
    celestial_mpc = build_celestial_collection()
    surface = build_surface_material(collection, puddle_mpc)
    building = build_building_material(collection)
    celestial_sky = build_celestial_sky_material(collection, celestial_mpc)
    light_functions = build_light_functions(collection)
    return {"collection": collection.get_path_name(),
            "puddle_collection": puddle_mpc.get_path_name(),
            "celestial_collection": celestial_mpc.get_path_name(),
            "materials": [surface.get_path_name(), building.get_path_name(), celestial_sky.get_path_name()],
            "light_functions": light_functions,
            "instances": build_instances(surface, building)}


RESULT = main()
