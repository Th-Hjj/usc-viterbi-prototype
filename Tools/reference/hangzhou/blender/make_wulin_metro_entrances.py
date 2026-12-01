"""Build measured Wulin Square transit entrances. Local +X points out through the door.

Exit A (str_metro_a — integrated into Hangzhou Center SW recessed arcade) is upgraded to
photo-matched AAA finish against refs/wulin/metro_a_front_2024.jpg, metro_a_door_2024.png,
and metro_a_sign-reverse-railfan_202404.jpg:
- Brushed dark-titanium fascia with illuminated 1号线/3号线 · 武林广场站 · A 出入口 sign atlas
- Seamless deep royal-sapphire upper glazed frieze with satin-silver vertical mullions
- Brightly lit granite stairwell vestibule with linear white baffle ceiling, glowing LED light bars,
  suspended LED train-info & directional sign, descending granite stairs, and brushed stainless handrails
- Refined brushed-stainless accessibility elevator with illuminated header plaque, call console & bollards
- Right-hand glass wing featuring iconic bold white/blue 'A'
- Authentic dark brushed-steel Hangzhou Metro totem + companion slim bronze Hangzhou Center wayfinding monolith.
"""
import math
from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from wulin_mesh import Vector, begin, box, finish, loft_faces, rectangular_span, tube
from wulin_landmark_geometry import uv_metres
from make_metro_a_atlas import tile_uv


def beam(mesh, label, a, b, width, depth, slot):
    rectangular_span(mesh, label, Vector(a), Vector(b), width, depth, slot)


def _sign_quad_x(mesh, group, x, y0, y1, z0, z1, tile_name, slot, face_pos_x=True):
    """Vertical textured quad facing +X (or -X) in str_metro_a local coordinates."""
    u0, v_bot, u1, v_top = tile_uv(tile_name)
    if face_pos_x:
        # Facing +X: bottom-left is (x, y0, z0) when looking from +X?
        # Wait: standing at +X looking toward -X, LEFT is -Y and RIGHT is +Y!
        # Let's check right-hand normal for CCW quad:
        # p0=(x,y0,z0), p1=(x,y1,z0), p2=(x,y1,z1), p3=(x,y0,z1)
        # (p1-p0) x (p3-p0) = (0, y1-y0, 0) x (0, 0, z1-z0) = (+(y1-y0)(z1-z0), 0, 0) -> +X outward!
        # And visually from +X looking at -X (in right-handed coords where +Z is up):
        # viewer's RIGHT is (look x up) = (-1,0,0) x (0,0,1) = (0, +1, 0) = +Y!!
        # YES! So y0 (smaller Y) is LEFT and y1 (larger Y) is RIGHT!
        verts = [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)]
    else:
        # Facing -X: viewer at -X looking at +X has RIGHT = (1,0,0) x (0,0,1) = (0, -1, 0) = -Y!
        # So y1 is LEFT and y0 is RIGHT! Normal (0, -(y1-y0), 0) x (0,0,z1-z0) = (-, 0, 0) -> -X outward!
        verts = [(x, y1, z0), (x, y0, z0), (x, y0, z1), (x, y1, z1)]
    fi = len(mesh.faces)
    mesh.uv_faces[fi] = [(u0, v_bot), (u1, v_bot), (u1, v_top), (u0, v_top)]
    mesh.add(group, verts, [(0, 1, 2, 3)], slot)


def freestanding(mesh, p):
    w, d, h = p['width_m'], p['depth_m'], p['height_m']
    rear = 2.55
    box(mesh, 'EntrancePlatform', (-1.12, 0, .235), (2.24, w - .44, .47), 0)
    for i in range(3):
        box(mesh, 'FrontStoneTreads', (.20 + i * .31, -.43, (3 - i) * .075), (.34, w - 1.30, (3 - i) * .15), 0)
    beam(mesh, 'AccessibleThreshold', (.92, w / 2 - .59, .05), (-1.75, w / 2 - .59, .47), 1.02, .18, 0)
    box(mesh, 'OpeningShadow', (-(d + 2.25) / 2, 0, .043), (d - 2.25, w - .5, .068), 4)
    for i in range(4):
        box(mesh, 'FirstStairNosing', (-2.36 - i * .31, 0, .41 - i * .095), (.31, w - .7, .12), 0)
    for sign in (-1, 1):
        y = sign * (w / 2 - .11)
        box(mesh, 'StonePlinth', (-d / 2, y, .44), (d, .26, .88), 0)
        box(mesh, 'StoneCoping', (-d / 2, y, .90), (d, .31, .09), 0)
        for i in range(8):
            x = -d * i / 7
            z = h + (rear - h) * i / 7
            box(mesh, 'DarkGlazingPost', (x, y, (z + .93) / 2), (.15, .16, z - .93), 1)
            if i < 7:
                x2 = -d * (i + 1) / 7
                z2 = h + (rear - h) * (i + 1) / 7
                beam(mesh, 'RoofEdge', (x, y, z), (x2, y, z2), .22, .19, 1)
                beam(mesh, 'Sill', (x, y, 1.14), (x2, y, 1.14), .12, .12, 1)
                box(mesh, 'GlassUpstand', ((x + x2) / 2, y, 1.40), (x - x2 - .12, .045, .90), 2)
                a = x - .08
                b = x2 + .08
                pane = [(a, 1.86), (b, 1.86), (b, z2 - .15), (a, z - .15)]
                mesh.add('UpperSideGlass', [(xx, y + dy, zz) for dy in (-.015, .015) for xx, zz in pane], loft_faces(4, 2), 2)
        tube(mesh, 'RakedFrontPost', [(.20, sign * (w / 2 + .24), .45, .135), (.02, y, h - .10, .135)], 1, sides=8)
        if p['exit'] == 'B' and sign == -1:
            box(mesh, 'BlankSidePanel', (-d * .46, y - .09, 2.02), (d * .47, .06, 2.00), 4)
    for i in range(8):
        x = -d * i / 7
        z = h + (rear - h) * i / 7
        box(mesh, 'RoofCrossbeam', (x, 0, z - .1), (.16, w, .2), 1)
        if i % 2 == 1:
            for side in (-1, 1):
                box(mesh, 'LinearLamp', (x, side * w * .28, z - .213), (.104, w * .22, .025), 5)
    for y in (-w * .35, -w * .12, w * .12, w * .35):
        beam(mesh, 'GlazedRoofLight', (0, y, h - .014), (-d, y, rear - .014), w * .204, .045, 2)
    box(mesh, 'CharcoalFrontFascia', (.03, 0, h - .29), (.22, w, .58), 1)
    box(mesh, 'InsetNamePanel', (.155, 0, h - .30), (.035, w - .43, .36), 4)
    for j in range(2):
        box(mesh, 'LineIDTile', (.181, -.34 * w + j * .21, h - .30), (.018, .17, .17), 3 if j else 0)
    box(mesh, 'BlankSuspendedSign', (-2.6, 0, h - 1.05), (.12, w * .48, .45), 4)
    for y in (-w * .22, w * .20):
        beam(mesh, 'EscalatorNewel', (-1.9, y, 1.37), (-5.6, y, .22), .14, .12, 1)
    box(mesh, 'RearStoneEnclosure', (-d + .08, 0, 1.31), (.18, w - .27, 2.56), 4)
    box(mesh, 'LowerStairBackwall', (-7.2, 0, .91), (.29, w - .60, 1.76), 4)
    for sign in (-1, 1):
        y = sign * (w / 2 - .27)
        box(mesh, 'StairLining', (-6.2, y, .88), (8.15, .15, 1.64), 0)
        dy = sign * w * .19
        outline = [(-1.89, .45), (-1.91, .98), (-2.09, 1.22), (-2.43, 1.24), (-5.9, .17), (-5.9, .06), (-2.4, .37)]
        skirt = [(x, dy + off, z) for off in (-.071, .071) for x, z in outline]
        mesh.add('BrushedEscalatorSkirt', skirt, loft_faces(len(outline), 2), 1)
        for dy2 in (-.10, .10):
            y2 = sign * w * .19 + dy2
            line = [(-1.8, y2, .60, .13), (-2.04, y2, 1.20, .15), (-2.42, y2, 1.32, .15), (-4.95, y2, .54, .12), (-6.15, y2, .16, .10)]
            tube(mesh, 'RoundedEscalatorHead', [(x, y, z, r * .58) for x, y, z, r in line], 1, sides=14)
    if p['exit'] == 'E':
        for y in (-w * .37, -w * .10, w * .17):
            box(mesh, 'CautionStrip', (.22, y, .46), (.065, w * .20, .014), 3)
    else:
        box(mesh, 'TactileThreshold', (.10, 0, .472), (.11, w * .73, .009), 3)


def integrated(mesh, p):
    """Photo-matched Wulin Square Station Exit A integrated into Hangzhou Center arcade."""
    h = p['height_m']                 # 8.30 m
    lift = p['lift_offset_m']         # 4.41 m
    scale = lift / 6.66
    left = -2.65 * scale              # -1.755 m (North edge)
    right = lift + 1.42 * scale       # +5.350 m (South edge of main portal)
    width = right - left              # 7.105 m
    mid = (left + right) * 0.5
    soffit = p.get('clear_soffit_m', 3.82)
    head = p.get('fascia_top_m', 4.78)
    lift_h = p.get('lift_door_m', 2.56)

    # Slots: 0 Granite, 1 MetalFrame, 2 BlueFrieze, 3 BlueTotem, 4 UndergroundShadow, 5 CeilingGlow, 6 MetroASignGlow
    s_granite, s_metal, s_blue, s_accent, s_shadow, s_glow, s_sign = 0, 1, 2, 3, 4, 5, 6

    # 1. Grounded Honed-Granite Portal Piers (exact coursing from metro_a_front_2024.jpg)
    # Left jamb (-1.75..-1.40), Center pier between stair & lift (+1.50..+3.55), Right jamb (+5.08..+5.38)
    door_y0 = left + 0.34
    door_y1 = 2.44 * scale - 0.16     # ~1.45 m
    lift_y0 = lift - 0.68
    lift_y1 = lift + 0.68
    for cy, thick in [
        ((left + door_y0) * 0.5, door_y0 - left),
        ((door_y1 + lift_y0) * 0.5, lift_y0 - door_y1),
        ((lift_y1 + right) * 0.5, right - lift_y1),
    ]:
        for row in range(6):
            rz0 = soffit * row / 6.0
            rz1 = soffit * (row + 1) / 6.0 - 0.012
            box(mesh, 'GranitePierCourse', (-0.36, cy, (rz0 + rz1) * 0.5), (0.94, thick, rz1 - rz0), s_granite)
    # Granite spandrel lintel above accessibility elevator (z = lift_h..soffit)
    box(mesh, 'LiftGraniteSpandrel', (-0.36, lift, (lift_h + soffit) * 0.5), (0.94, lift_y1 - lift_y0 + 0.04, soffit - lift_h), s_granite)
    # Flush honed-granite vestibule floor + dark perforated entry mat grille (metro_a_front_2024.jpg)
    box(mesh, 'EntryFloorGranite', (-0.95, mid, 0.025), (3.10, width + 1.50, 0.05), s_granite)
    box(mesh, 'EntryFloorMatGrille', (0.72, mid, 0.032), (1.05, width + 0.20, 0.02), s_metal)

    # 2. Dark Brushed-Titanium Fascia Header + Illuminated 武林广场站 A 口 Sign (z = 3.82..4.78)
    box(mesh, 'DoorHeadBacking', (-0.32, mid, (soffit + head) * 0.5), (0.86, width + 0.12, head - soffit), s_metal)
    box(mesh, 'DoorFasciaBezel', (0.14, mid, (soffit + head) * 0.5), (0.14, width + 0.08, head - soffit), s_metal)
    # Crisp 1:1 illuminated sign face on +X front (width 7.05m x height 0.88m == exact 8.0:1 aspect!)
    fascia_h = min(head - soffit - 0.08, (width - 0.08) / 8.0)
    fascia_w = fascia_h * 8.0
    fz_mid = (soffit + head) * 0.5
    _sign_quad_x(
        mesh, 'MetroAFasciaSign', 0.225,
        mid - fascia_w * 0.5, mid + fascia_w * 0.5,
        fz_mid - fascia_h * 0.5, fz_mid + fascia_h * 0.5,
        'metro_a_fascia', s_sign, face_pos_x=True,
    )

    # 3. Clean, Well-Balanced Metro Stairwell Vestibule (legible stone courses, crisp stairs/rails, ZERO glare!)
    vest_depth = 3.85
    door_mid = (door_y0 + door_y1) * 0.5
    door_w = door_y1 - door_y0
    # Coursed light-granite stairwell side walls with crisp shadow-reveal joints + dark base skirting
    for sy in (door_y0 - 0.05, door_y1 + 0.05):
        box(mesh, 'StairwellSideBacking', (-vest_depth * 0.5, sy + (-0.06 if sy < door_mid else 0.06), soffit * 0.5),
            (vest_depth + 0.10, 0.04, soffit), s_shadow)
        box(mesh, 'StairwellSideSkirt', (-vest_depth * 0.5, sy, 0.11), (vest_depth, 0.13, 0.22), s_metal)
        for row in range(6):
            rz0 = 0.22 + (soffit - 0.22) * row / 6.0
            rz1 = 0.22 + (soffit - 0.22) * (row + 1) / 6.0 - 0.018
            box(mesh, 'StairwellSideGranite', (-vest_depth * 0.5, sy, (rz0 + rz1) * 0.5), (vest_depth, 0.12, rz1 - rz0), s_granite)
    # Coursed granite upper stairwell back wall (zero blowout!)
    box(mesh, 'StairwellBackSeal', (-vest_depth - 0.12, door_mid, soffit * 0.5), (0.06, door_w + 0.20, soffit), s_shadow)
    for row in range(4):
        rz0 = 1.05 + (soffit - 1.05) * row / 4.0
        rz1 = 1.05 + (soffit - 1.05) * (row + 1) / 4.0 - 0.018
        box(mesh, 'StairwellBackUpper', (-vest_depth - 0.06, door_mid, (rz0 + rz1) * 0.5), (0.14, door_w + 0.16, rz1 - rz0), s_granite)
    # Deep stairwell lower recess accent (uses UndergroundShadow cleanly ONLY at very bottom of stairs)
    box(mesh, 'StairwellDeepShadow', (-vest_depth - 0.04, door_mid, 0.52), (0.16, door_w + 0.08, 1.04), s_shadow)
    # Linear baffle ceiling + restrained slim recessed 4000K LED strips (no huge blinding wall-wash block!)
    box(mesh, 'StairwellCeilingDeck', (-vest_depth * 0.5, door_mid, soffit - 0.04), (vest_depth + 0.4, door_w + 0.24, 0.10), s_granite)
    for k in range(10):
        by = door_y0 + 0.14 + (door_w - 0.28) * k / 9.0
        box(mesh, 'StairwellCeilingBaffle', (-vest_depth * 0.45, by, soffit - 0.14), (vest_depth * 0.88, 0.045, 0.12), s_metal)
    # 3 slim linear LED light strips inside vestibule & above elevator soffit (bound to MI_WF_MetroACeilingGlow)
    for lx in (-0.50, -1.70, -2.90):
        box(mesh, 'VestibuleLEDStrip', (lx, door_mid, soffit - 0.16), (0.11, door_w * 0.72, 0.032), s_glow)
    box(mesh, 'LiftSoffitLED', (-0.18, lift, soffit - 0.08), (0.18, 1.18, 0.032), s_glow)
    # Subtle slim recessed ceiling-junction cove at back of stairwell (instead of glaring wall bar)
    box(mesh, 'StairwellBackGlow', (-vest_depth + 0.08, door_mid, soffit - 0.16), (0.08, door_w * 0.70, 0.045), s_glow)

    # Descending granite stair treads with dark-metal anti-slip nosing strips + brushed stainless handrails
    for st in range(7):
        sx = -1.55 - st * 0.32
        sz = max(0.06, 0.36 - st * 0.05)
        box(mesh, 'MetroStairTread', (sx, door_mid, sz * 0.5), (0.31, door_w - 0.12, sz), s_granite)
        box(mesh, 'MetroStairNosing', (sx + 0.135, door_mid, sz + 0.008), (0.045, door_w - 0.16, 0.018), s_metal)
    for hy in (door_y0 + 0.16, door_mid, door_y1 - 0.16):
        tube(mesh, 'MetroHandrail', [(-1.35, hy, 1.05, 0.032), (-3.55, hy, 0.62, 0.032)], s_metal, sides=10)
        tube(mesh, 'MetroHandrailMidBar', [(-1.35, hy, 0.62, 0.018), (-3.55, hy, 0.32, 0.018)], s_metal, sides=8)
        tube(mesh, 'MetroHandrailPost', [(-1.35, hy, 0.04, 0.028), (-1.35, hy, 1.05, 0.028)], s_metal, sides=8)
        tube(mesh, 'MetroHandrailPost', [(-2.65, hy, 0.04, 0.028), (-2.65, hy, 0.82, 0.028)], s_metal, sides=8)

    # Suspended LED Train-Info & ↓ 1号线 3号线 Directional Sign (metro_a_door_2024.png!)
    hs_w = min(2.05, door_w - 0.40)
    hs_h = hs_w / 4.0
    hs_x = -0.82
    hs_z = soffit - 0.56
    box(mesh, 'HangingSignBody', (hs_x, door_mid, hs_z), (0.14, hs_w + 0.06, hs_h + 0.06), s_metal)
    _sign_quad_x(
        mesh, 'HangingSignFace', hs_x + 0.08,
        door_mid - hs_w * 0.5, door_mid + hs_w * 0.5,
        hs_z - hs_h * 0.5, hs_z + hs_h * 0.5,
        'metro_a_hanging_sign', s_sign, face_pos_x=True,
    )
    for ry in (door_mid - hs_w * 0.36, door_mid + hs_w * 0.36):
        tube(mesh, 'HangingSignRod', [(hs_x, ry, hs_z + hs_h * 0.5, 0.022), (hs_x, ry, soffit - 0.05, 0.022)], s_metal, sides=6)

    # 4. Refined Accessibility Elevator Portal (Right side, matched to metro_a_door_2024.png)
    # Recessed brushed-steel outer door frame & sill
    box(mesh, 'LiftFrameL', (-0.18, lift_y0 + 0.05, lift_h * 0.5), (0.48, 0.10, lift_h), s_metal)
    box(mesh, 'LiftFrameR', (-0.18, lift_y1 - 0.05, lift_h * 0.5), (0.48, 0.10, lift_h), s_metal)
    box(mesh, 'LiftFrameTop', (-0.18, lift, lift_h + 0.16), (0.48, lift_y1 - lift_y0 + 0.04, 0.34), s_metal)
    # Illuminated 1号线 3号线 武林广场站 无障碍电梯 lintel sign (4:1 aspect)
    lh_w = min(lift_y1 - lift_y0 - 0.06, 1.32)
    lh_h = lh_w / 4.0
    _sign_quad_x(
        mesh, 'LiftHeaderSign', 0.075,
        lift - lh_w * 0.5, lift + lh_w * 0.5,
        lift_h + 0.02, lift_h + 0.02 + lh_h,
        'metro_a_lift_header', s_sign, face_pos_x=True,
    )
    # Brushed stainless double elevator doors with crisp vertical center reveal seam
    leaf_w = (lift_y1 - lift_y0 - 0.24) * 0.5
    box(mesh, 'LiftDoorBack', (-0.42, lift, lift_h * 0.5), (0.06, lift_y1 - lift_y0 - 0.18, lift_h), s_shadow)
    box(mesh, 'LiftLeafL', (-0.34, lift - leaf_w * 0.5 - 0.012, lift_h * 0.5), (0.08, leaf_w, lift_h - 0.04), s_metal)
    box(mesh, 'LiftLeafR', (-0.34, lift + leaf_w * 0.5 + 0.012, lift_h * 0.5), (0.08, leaf_w, lift_h - 0.04), s_metal)
    # Call-button console plate & floor indicator on right pier + protective corner bollards
    box(mesh, 'LiftCallPanel', (0.13, lift_y1 + 0.18, 1.25), (0.04, 0.14, 0.34), s_metal)
    box(mesh, 'LiftCallButtonGlow', (0.155, lift_y1 + 0.18, 1.32), (0.02, 0.05, 0.06), s_glow)
    for by in (lift_y0 + 0.04, lift_y1 - 0.04):
        tube(mesh, 'LiftGuardBollard', [(0.16, by, 0.03, 0.038), (0.16, by, 0.68, 0.038)], s_metal, sides=10)

    # 5. Right-Side Iconic Glass Wing with Bold White/Blue 'A' (metro_a_front_2024.jpg!)
    wing_y0 = right + 0.02
    wing_y1 = right + 1.48
    box(mesh, 'WingAFrameL', (0.08, wing_y0 + 0.05, head * 0.5), (0.24, 0.10, head), s_metal)
    box(mesh, 'WingAFrameR', (0.08, wing_y1 - 0.05, head * 0.5), (0.24, 0.10, head), s_metal)
    box(mesh, 'WingAFrameTop', (0.08, (wing_y0 + wing_y1) * 0.5, head - 0.05), (0.24, wing_y1 - wing_y0, 0.12), s_metal)
    box(mesh, 'WingAFrameBot', (0.08, (wing_y0 + wing_y1) * 0.5, 0.06), (0.24, wing_y1 - wing_y0, 0.12), s_metal)
    box(mesh, 'WingABacking', (0.04, (wing_y0 + wing_y1) * 0.5, head * 0.5), (0.08, wing_y1 - wing_y0 - 0.14, head - 0.16), s_metal)
    _sign_quad_x(
        mesh, 'WingAGlassLetter', 0.105,
        wing_y0 + 0.08, wing_y1 - 0.08,
        0.14, head - 0.12,
        'metro_a_glass_letter', s_sign, face_pos_x=True,
    )

    # 6. Upper Seamless Royal-Sapphire Architectural Curtain Wall Frieze (z = 4.78..8.22 m)
    frieze_y0 = left
    frieze_y1 = wing_y1
    frieze_w = frieze_y1 - frieze_y0
    frieze_mid = (frieze_y0 + frieze_y1) * 0.5
    frieze_h = h - head
    box(mesh, 'BlueFriezeBacking', (-0.18, frieze_mid, head + frieze_h * 0.5), (0.50, frieze_w, frieze_h), s_blue)
    _sign_quad_x(
        mesh, 'BlueFriezeGlaze', 0.085,
        frieze_y0 + 0.04, frieze_y1 - 0.04,
        head + 0.04, h - 0.08,
        'metro_a_blue_panel', s_sign, face_pos_x=True,
    )
    # Crisp satin-silver vertical glazing mullions & top/bottom horizontal trim rails
    n_bays = 6
    for i in range(n_bays + 1):
        my = frieze_y0 + frieze_w * i / n_bays
        box(mesh, 'PanelUprights', (0.11, my, head + frieze_h * 0.5), (0.10, 0.055, frieze_h + 0.04), s_metal)
    box(mesh, 'FriezeTopRail', (0.11, frieze_mid, h - 0.06), (0.14, frieze_w + 0.06, 0.12), s_metal)
    box(mesh, 'FriezeBotRail', (0.11, frieze_mid, head + 0.03), (0.14, frieze_w + 0.06, 0.08), s_metal)
    # Clean side returns capping north & south sides of upper frieze
    for sy in (frieze_y0 - 0.06, frieze_y1 + 0.06):
        box(mesh, 'FriezeSideCap', (-0.95, sy, h * 0.5), (2.15, 0.12, h), s_metal)

    # 7. Authentic Forecourt Hangzhou Metro Totem + Companion Hangzhou Center Wayfinding Monolith
    # Positioned neatly along the north arcade edge (clear of walking aisle & clear of wall!)
    totem_x = 2.65
    totem_y = -3.35
    totem_w = 0.78
    totem_h = 3.12   # exact 0.25:1 aspect matching metro_a_totem_front!
    box(mesh, 'MetroTotemPlinth', (totem_x, totem_y, 0.05), (0.34, totem_w + 0.10, 0.10), s_metal)
    box(mesh, 'MetroTotemBody', (totem_x, totem_y, 0.10 + totem_h * 0.5), (0.24, totem_w + 0.06, totem_h + 0.06), s_metal)
    box(mesh, 'MetroTotemCapAccent', (totem_x, totem_y, 0.10 + totem_h + 0.045), (0.26, totem_w + 0.08, 0.03), s_accent)
    _sign_quad_x(
        mesh, 'MetroTotemFaceFront', totem_x + 0.128,
        totem_y - totem_w * 0.5, totem_y + totem_w * 0.5,
        0.12, 0.12 + totem_h,
        'metro_a_totem_front', s_sign, face_pos_x=True,
    )
    _sign_quad_x(
        mesh, 'MetroTotemFaceBack', totem_x - 0.128,
        totem_y - totem_w * 0.5, totem_y + totem_w * 0.5,
        0.12, 0.12 + totem_h,
        'metro_a_totem_front', s_sign, face_pos_x=False,
    )

    # Companion slim dark-bronze Hangzhou Center wayfinding monolith (metro_a_sign-reverse-railfan_202404.jpg!)
    hc_x = 2.65
    hc_y = -2.35
    hc_w = 0.60
    hc_h = 2.40   # exact 0.25:1 aspect matching hc_wayfinding_totem!
    box(mesh, 'HCWayfindingPlinth', (hc_x, hc_y, 0.04), (0.24, hc_w + 0.08, 0.08), s_metal)
    box(mesh, 'HCWayfindingBody', (hc_x, hc_y, 0.08 + hc_h * 0.5), (0.16, hc_w + 0.05, hc_h + 0.05), s_metal)
    _sign_quad_x(
        mesh, 'HCWayfindingFront', hc_x + 0.088,
        hc_y - hc_w * 0.5, hc_y + hc_w * 0.5,
        0.10, 0.10 + hc_h,
        'hc_wayfinding_totem', s_sign, face_pos_x=True,
    )
    _sign_quad_x(
        mesh, 'HCWayfindingBack', hc_x - 0.088,
        hc_y - hc_w * 0.5, hc_y + hc_w * 0.5,
        0.10, 0.10 + hc_h,
        'hc_wayfinding_totem', s_sign, face_pos_x=False,
    )

    if p.get('blockout_clearance_south_m'):
        angle = math.radians(p['heading_deg'])
        for i, xyz in enumerate(mesh.vertices):
            dist = p['blockout_clearance_south_m'] if xyz[1] > -3.3 else p['blockout_totem_south_m']
            mesh.vertices[i] = (xyz[0] - dist * math.cos(angle), xyz[1] - dist * math.sin(angle), xyz[2])


if __name__ == '__main__':
    path, asset, mesh = begin()
    mesh.uv_faces = {}
    p = asset['source']['parameters']
    (integrated if p['exit'] == 'A' else freestanding)(mesh, p)
    finish(path, asset, mesh, 30000, lambda obj: uv_metres(mesh, obj))
