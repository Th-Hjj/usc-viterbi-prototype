"""Far cards: thin facade parts hand over to a baked picture on the wall when they get too narrow on screen.

Why. A rib, band or light strip narrower than a pixel or two flickers as the camera moves. Each such part
fades out when it is that narrow, and a card lying on the wall shows a baked picture of it instead. The card
is otherwise the wall's own material, so reflections and lit rooms do not change at the hand-over.
"That narrow" is measured in pixels from the real distance, resolution and field of view, per pixel, and one
number sets it: FarCardMinPixels (console: usc.FarCard.MinPixels, default 1.5).

The tool reads nothing but a static mesh and the materials on it, so it works for any building however it
was made, and it works per mesh: one bake serves every placed copy, rotated or not.

What it finds by itself
  walls        connected flat faces at least a metre wide and a metre tall (any tilt except near-horizontal),
               and the tall narrow facets that together make a curved wall
  fine parts   connected pieces that hug a wall (all within a metre in front of it) and whose narrow visible
               side is 2 to 30 cm, at any height; also fields of twenty or more like-sized units up to 80 cm.
               Sorted into up to four tiers by width per wall material
  cards        per wall that has fine parts, a copy of that wall's own triangles up to 3 cm in front of it
Anything else is left exactly as it was and listed in the report: thin parts that hug no wall, parts in front
of see-through walls, free-form surfaces.

A card is drawn only inside the footprint of its fine parts and only once one of them has begun to fade, so
with real parts everywhere the building looks exactly as it did before the tool touched it. It keeps the wall's
own texture coordinates (the wall's material may need them) and carries the atlas position in sets 4 to 7.

Shadows hand over with the parts. A fine part stops casting once it has faded, because its picture on the card
sits exactly where its own shadow falls and would be drawn dark. The card then draws the shadows the pictured
parts would throw on the wall, from the sun's direction, by day.

When to use it, how to read the results and what has gone wrong before: .agents/skills/far-view-baking/SKILL.md.

Use, inside the editor's execute_python tool (it provides call_tool). The argument is the actor's label.

    import sys; sys.path.insert(0, r"E:/USCViterbi/Tools/unreal")
    import importlib, far_cards as fc; importlib.reload(fc)
    await fc.refresh(call_tool, "props_lm_zhejiang_grand_hotel")   # everything; repeat until "done": True
    await fc.check(call_tool, "props_lm_zhejiang_grand_hotel")     # automatic acceptance; repeat until "done": True
    fc.status("props_lm_zhejiang_grand_hotel")                     # none / stale / current, and whether it is placed
    fc.report("props_lm_zhejiang_grand_hotel")                     # coverage, hand-over distances, what was left alone
    fc.revert("props_lm_zhejiang_grand_hotel")                     # back to the original mesh

One tool call may last about a minute and the whole job takes a little longer (the hotel: 2360 captures in
30 s, atlas 40 s, materials and saving 20 s), so refresh and check stop when their time is up and say where;
calling again continues. refresh does nothing when the far cards are current.

"Current" means built from this exact mesh, these materials and this version of the tool: a fingerprint of all
three is stored on the card mesh. Re-importing a landmark or re-placing it (landmark_render_parts.refresh) keeps
far cards that are still current and takes stale ones off, leaving the original mesh; run refresh again then.
Not covered by the fingerprint: edits inside a parent material's graph. After those, refresh(..., force=True).

The steps refresh runs can be called one by one when working on the tool itself:
analyze(label), await bake(call_tool, label), await atlas(label), build(label), place(label).

Files. Per mesh, next to it: <mesh folder>/FarCard/ (meshes, textures, material instances). Shared by every
building with the same parent material: /Game/USC/Materials/FarCard/. Working files, not shared between
machines: Game/Saved/FarCards/<mesh>/ (analysis.json, captures, report.json, check/).
"""
import asyncio
import base64
import hashlib
import json
import math
import struct
import subprocess
import sys
import time
from pathlib import Path

import unreal

REPO = Path(__file__).resolve().parents[2]
WORK =REPO / "Game" / "Saved" / "FarCards"
SHARED = "/Game/USC/Materials/FarCard"
MPC_WEATHER = "/Game/USC/Materials/MPC_Weather"
# Materials may reference two parameter collections at most; the wall and metal parents already use these two.
MPC_SHARED = "/Game/USC/Weather/MPC_WindRain"
MIN_PIXELS_PARAM = "FarCardMinPixels"
MIN_PIXELS_DEFAULT = 1.5
CODE_VERSION = "13"  # bump when the material code below changes; the shared parents are rebuilt when it differs
ANALYSIS_VERSION = "10"  # bump when the way walls, fine parts or cards are found changes; every building then counts as stale
# Reference view for the switch distances in reports: the owner's PIE window.
REPORT_VIEW = dict(width_px=2132, fov_deg=82.0)

TIERS = 4
SETTINGS = dict(
    wall_min_extent_cm=100.0, wall_min_area_cm2=20000.0, wall_max_abs_nz=0.9, wall_min_fill=0.3,
    # flat panels of one material lying in one plane with gaps up to this between them are one wall: the backing
    # panels of a ceramic screen, a row of spandrels. A panel must be at least panel_min_cm on its short side.
    wall_gap_cm=40.0, panel_min_cm=15.0,
    facet_min_width_cm=20.0, facet_min_area_cm2=2000.0, facet_max_turn_deg=12.0,
    shell_front_cm=100.0, shell_back_cm=6.0, shell_side_cm=45.0, shell_vertical_cm=10.0,
    # No lower height limit: a card is not drawn at all until its parts fade, so street-level parts lose nothing
    # close up and stop flickering from across the square (the old 8 m limit dated from always-on cards).
    fine_min_cm=2.0, fine_max_cm=30.0, fine_min_height_cm=-1.0e9,
    # Parts wider than fine_max are kept as geometry, except where at least field_min_count like-sized ones stand on
    # the same wall: a field of 40 cm ceramic units is one flickering texture from afar, not 300 silhouettes. Such
    # units are made of faces smaller than themselves, so they hand over while still field_pixel_scale times wider
    # on screen than a plain bar would.
    field_max_cm=80.0, field_min_count=20, field_pixel_scale=2.0,
    # Parts at least few_min_width wide that come fewer than few_min_count of a kind stay real (see _find_fine).
    few_min_width_cm=15.0, few_min_count=6,
    # A card stands card_offset in front of its wall, or half way to the nearest real thing in front of that wall
    # if that is closer (never under card_offset_min): signs and trims a centimetre or two proud of a wall are
    # common, and a card in front of them would hide them (a shop logo on Hanglung's podium did vanish).
    island_pad_cm=15.0, island_overhang_cm=6.0, facet_max_width_cm=150.0, card_offset_cm=3.0, card_offset_min_cm=0.3,
    # A card needs texels about texel_per_width times smaller than the narrowest part on it, no finer than texel_cm and
    # no coarser than texel_max_cm. A wall of 40 cm units takes a tenth of the atlas a wall of 4 cm trims does.
    texel_cm=3.5, texel_per_width=2.5, texel_max_cm=12.0, supersample=2.0, gutter_px=4,
    pages=((2048, 2048), (4096, 2048), (4096, 4096), (8192, 4096)), min_scale=0.75,
    # Deep upright ribs are seen mostly by their sides, and a picture taken from the front has no sides. Where a
    # wall carries a regular row of them, the card replaces a share of the wall with a "rib side" surface (colour,
    # roughness and metalness measured from the same parts) that grows with the viewing angle, as real ribs hide the
    # wall, and shades the rest as their shadows would. Without it ribbed towers lose their ribs to a faint line
    # (Hanglung, 2026-12-01). Ribs that glow are left out: what the front of a light strip looks like says nothing
    # about the side of the fin behind it (Guoda: whole walls went grey). False turns the whole thing off.
    rib_occlusion=True,
    # Sharpening gives fine parts their edge and width back on the card. It is on for lights only, because it
    # helps or hurts depending on the building: with it on for everything Guoda's pale fins on blue glass score
    # 0.70 instead of 0.86, and the Hangzhou Grand Hotel's grey mullions 0.56 instead of 0.40 (2026-12-01).
    # True turns it on for every tier of this building.
    sharpen_all=False,
)
BAKE_ORIGIN = (0.0, 0.0, 1000000.0)  # the fine parts are baked alone, 10 km up, away from everything
STANDOFF_CM = 5000.0
EMISSIVE_SCALE = 0.001
# A tier counts as a light when its parts average more than this at night. Ordinary frames and stone lit by the
# facade wash measure 1 to 4 nits and are not lights: treated as lights they were sharpened into heavy dark
# grid lines (Hangzhou Grand Hotel, 19 of 20 tiers). Light strips measure 20 and up.
LIT_NITS = 8.0
RIB_MIN_DEPTH_RATIO = 1.4  # a rib is a fin, for side occlusion, when it is this many times deeper than wide

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
GS = unreal


# ------------------------------------------------------------------ small helpers
def _pick(result, kind):
    """Geometry Script calls return tuples whose layout differs per function; take the value of the wanted type."""
    if isinstance(result, kind) and not isinstance(result, tuple):
        return result
    for value in result:
        if isinstance(value, kind) and not isinstance(value, bool):
            return value
    raise RuntimeError(f"no {kind} in {result}")


def _load(path):
    return unreal.load_asset(path) if EAL.does_asset_exist(path) else None


def _read_json(path):
    return json.loads(path.read_text()) if path.exists() else {}


def _index_list(ids, kind=None):
    return GS.GeometryScript_List.convert_array_to_index_list(ids, kind or unreal.GeometryScriptIndexType.TRIANGLE)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    length = math.sqrt(_dot(a, a))
    return (a[0] / length, a[1] / length, a[2] / length) if length > 1e-9 else (0.0, 0.0, 0.0)


def _actor(label):
    if unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world() is not None:
        raise RuntimeError("stop PIE first: level actors and mesh queries are not reliable while the game runs")
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for actor in sub.get_all_level_actors():
        if actor.get_actor_label() == label:
            return actor
    raise RuntimeError(f"no actor labelled {label}")


def _component(actor):
    return actor.instances if hasattr(actor, "instances") else actor.static_mesh_component


def _source_of(mesh):
    """The original mesh, whether the actor currently shows it or its NoFine copy."""
    tag = EAL.get_metadata_tag(mesh, "FarCardSource")
    return unreal.load_asset(tag) if tag else mesh


def names_for(source):
    name = source.get_name()
    folder = source.get_path_name().rsplit("/", 1)[0] + "/FarCard"
    return dict(name=name, folder=folder, nofine=f"{folder}/{name}_NoFine", fine=f"{folder}/{name}_Fine",
                card=f"{folder}/{name}_FarCard", work=WORK / name)


def _context(label):
    actor = _actor(label)
    comp = _component(actor)
    source = _source_of(comp.static_mesh)
    return actor, comp, source, names_for(source)


def load_analysis(label):
    return json.loads((_context(label)[3]["work"] / "analysis.json").read_text())


# ------------------------------------------------------------------ analysis
def _read(source):
    read = unreal.GeometryScriptMeshReadLOD(lod_type=unreal.GeometryScriptLODType.SOURCE_MODEL)
    dyn, ok = GS.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(
        source, unreal.DynamicMesh(), unreal.GeometryScriptCopyMeshFromAssetOptions(), read, False)
    if ok != unreal.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("could not read " + source.get_path_name())
    tris = GS.GeometryScript_List.convert_triangle_list_to_array(
        _pick(GS.GeometryScript_MeshQueries.get_all_triangle_indices(dyn, False), unreal.GeometryScriptTriangleList))
    verts = GS.GeometryScript_List.convert_vector_list_to_array(
        _pick(GS.GeometryScript_MeshQueries.get_all_vertex_positions(dyn, False), unreal.GeometryScriptVectorList))
    mats = GS.GeometryScript_List.convert_index_list_to_array(
        _pick(GS.GeometryScript_Materials.get_all_triangle_material_i_ds(dyn), unreal.GeometryScriptIndexList))
    tri = [(t.x, t.y, t.z) for t in tris]
    pts = [(v.x, v.y, v.z) for v in verts]
    # which way does this mesh wind? compare one triangle's cross product with the engine's own face normal
    sign = 1.0
    for tid, t in enumerate(tri):
        if t[0] < 0:
            continue
        c = _cross(_sub(pts[t[1]], pts[t[0]]), _sub(pts[t[2]], pts[t[0]]))
        if _dot(c, c) > 1.0:
            face = _pick(GS.GeometryScript_MeshQueries.get_triangle_face_normal(dyn, tid), unreal.Vector)
            sign = 1.0 if _dot(c, (face.x, face.y, face.z)) > 0 else -1.0
            break
    return dyn, tri, pts, list(mats), sign


class _Union:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, i):
        parent = self.parent
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def _find_walls(tri, pts, mats, key_of, slot_ok, sign, s):
    """Connected flat faces big enough to be walls. Returns tri -> wall index (or -1) and the wall list."""
    normal, area = {}, {}
    by_vertex = {}
    for tid, t in enumerate(tri):
        if t[0] < 0 or not slot_ok[mats[tid]]:
            continue
        c = _cross(_sub(pts[t[1]], pts[t[0]]), _sub(pts[t[2]], pts[t[0]]))
        length = math.sqrt(_dot(c, c))
        if length < 2.0:
            continue
        n = (c[0] / length * sign, c[1] / length * sign, c[2] / length * sign)
        if abs(n[2]) > s["wall_max_abs_nz"]:
            continue
        normal[tid], area[tid] = n, length / 2
        bucket = (round(n[0] * 40), round(n[1] * 40), round(n[2] * 40))
        for v in t:
            by_vertex.setdefault((key_of[v], bucket), []).append(tid)
    order = list(normal)
    index = {tid: i for i, tid in enumerate(order)}
    union = _Union(len(order))
    for tids in by_vertex.values():  # same point, same facing: same plane
        first = index[tids[0]]
        for tid in tids[1:]:
            union.join(first, index[tid])
    groups = {}
    for tid in order:
        groups.setdefault(union.find(index[tid]), []).append(tid)
    up = (0.0, 0.0, 1.0)
    # Panelled walls: separate flat panels in one plane, of one material, a small gap apart.
    panels = {}
    for root, tids in groups.items():
        total = sum(area[t] for t in tids)
        if total < s["facet_min_area_cm2"]:
            continue
        n = _norm(tuple(sum(normal[t][k] * area[t] for t in tids) for k in range(3)))
        u = _norm(_cross(n, up))
        v = _cross(u, n)
        ps = [pts[i] for i in {vv for t in tids for vv in tri[t]}]
        uu, vv = [_dot(p, u) for p in ps], [_dot(p, v) for p in ps]
        box = (min(uu), min(vv), max(uu), max(vv))
        if min(box[2] - box[0], box[3] - box[1]) < s["panel_min_cm"]:
            continue
        slots = {}
        for t in tids:
            slots[mats[t]] = slots.get(mats[t], 0.0) + area[t]
        key = (round(n[0] * 30), round(n[1] * 30), round(n[2] * 30), round(_dot(n, ps[0]) / 3.0), max(slots, key=slots.get))
        panels.setdefault(key, []).append((root, box))
    gap = s["wall_gap_cm"]
    for same in panels.values():
        if len(same) < 2:
            continue
        link = _Union(len(same))
        for i in range(len(same)):
            a = same[i][1]
            for j in range(i + 1, len(same)):
                b = same[j][1]
                if a[0] - gap <= b[2] and b[0] - gap <= a[2] and a[1] - gap <= b[3] and b[1] - gap <= a[3]:
                    link.join(i, j)
        for i in range(len(same)):
            j = link.find(i)
            if j != i:
                groups[same[j][0]].extend(groups.pop(same[i][0]))
    faces = []
    for tids in groups.values():
        total = sum(area[t] for t in tids)
        if total < s["facet_min_area_cm2"]:
            continue
        n = _norm(tuple(sum(normal[t][k] * area[t] for t in tids) for k in range(3)))
        u = _norm(_cross(n, up))  # to the right when the wall is looked at from outside
        v = _cross(u, n)          # up along the wall
        vids = {vv for t in tids for vv in tri[t]}
        origin = pts[tri[tids[0]][0]]
        uu = [_dot(_sub(pts[i], origin), u) for i in vids]
        vv = [_dot(_sub(pts[i], origin), v) for i in vids]
        box = (min(uu), min(vv), max(uu), max(vv))
        du, dv = box[2] - box[0], box[3] - box[1]
        big = du >= s["wall_min_extent_cm"] and dv >= s["wall_min_extent_cm"] and total >= s["wall_min_area_cm2"]
        facet = dv >= s["wall_min_extent_cm"] and du >= s["facet_min_width_cm"]
        if big or facet:
            faces.append(dict(tids=tids, n=n, u=u, v=v, origin=origin, box=box, area=total, big=big,
                              keys={key_of[i] for i in vids}))
    # A tall narrow face is a wall too when it is one facet of a curved wall: it shares an edge with a
    # neighbour that faces almost the same way. The side of a rib does not: its neighbours turn 30 degrees or more.
    by_key = {}
    for fi, f in enumerate(faces):
        for key in f["keys"]:
            by_key.setdefault(key, []).append(fi)
    limit = math.cos(math.radians(s["facet_max_turn_deg"]))
    shared = {}
    for fis in by_key.values():
        if len(fis) > 1:
            for i in fis:
                for j in fis:
                    if i < j and _dot(faces[i]["n"], faces[j]["n"]) >= limit:
                        shared[(i, j)] = shared.get((i, j), 0) + 1
    is_facet = set()
    for (i, j), count in shared.items():
        if count >= 2:
            is_facet.update((i, j))
    tri_wall = [-1] * len(tri)
    walls = []
    for fi, f in enumerate(faces):
        if not (f["big"] or fi in is_facet):
            continue
        slots = {}
        for t in f["tids"]:
            slots[mats[t]] = slots.get(mats[t], 0.0) + area[t]
        box = f["box"]
        fill = f["area"] / ((box[2] - box[0]) * (box[3] - box[1]))
        if fill < s["wall_min_fill"]:
            continue  # a frame or a grille: coplanar and connected, but mostly holes; nothing can be drawn on it
        for t in f["tids"]:
            tri_wall[t] = len(walls)
        walls.append(dict(n=f["n"], u=f["u"], v=f["v"], origin=f["origin"], box=box, area=f["area"], tids=f["tids"],
                          slot=max(slots, key=slots.get), fill=fill))
    return tri_wall, walls


def _find_fine(tri, pts, mats, key_of, slot_ok, tri_wall, walls, s):
    """Connected pieces that hug a wall and are narrow. Returns the pieces and what was left alone."""
    cand = [tid for tid, t in enumerate(tri) if t[0] >= 0 and slot_ok[mats[tid]] and tri_wall[tid] < 0]
    union = _Union(max(key_of) + 1 if key_of else 0)
    for tid in cand:
        a, b, c = (key_of[v] for v in tri[tid])
        union.join(a, b)
        union.join(a, c)
    pieces = {}
    for tid in cand:
        pieces.setdefault(union.find(key_of[tri[tid][0]]), []).append(tid)
    # wall boxes in mesh space, grown by the shell, for a quick reject
    reach = s["shell_front_cm"] + s["shell_side_cm"]
    bounds = []
    for w in walls:
        o, u, v, box = w["origin"], w["u"], w["v"], w["box"]
        corners = [tuple(o[k] + u[k] * a + v[k] * b for k in range(3)) for a in (box[0], box[2]) for b in (box[1], box[3])]
        bounds.append(tuple(min(c[k] for c in corners) - reach for k in range(3)) +
                      tuple(max(c[k] for c in corners) + reach for k in range(3)))
    found, left_alone = [], []

    def judge(tids):
        """Take the piece if it is a fine part. Returns (taken, a left-alone record or None)."""
        ps = [pts[v] for v in {v for tid in tids for v in tri[tid]}]
        lo = tuple(min(p[k] for p in ps) for k in range(3))
        hi = tuple(max(p[k] for p in ps) for k in range(3))
        if lo[2] < s["fine_min_height_cm"]:
            return False, None
        covered = [False] * len(ps)
        best, best_count, best_near, hits, spans, share = -1, 0, 0.0, {}, {}, {}
        for wid, w in enumerate(walls):
            b = bounds[wid]
            if hi[0] < b[0] or hi[1] < b[1] or hi[2] < b[2] or lo[0] > b[3] or lo[1] > b[4] or lo[2] > b[5]:
                continue
            o, n, u, v, box = w["origin"], w["n"], w["u"], w["v"], w["box"]
            inside, front = [], []
            for i, p in enumerate(ps):
                d = _sub(p, o)
                depth = _dot(d, n)
                if depth < -s["shell_back_cm"] or depth > s["shell_front_cm"]:
                    continue
                uu, vv = _dot(d, u), _dot(d, v)
                front.append((uu, vv))
                if box[0] - s["shell_side_cm"] <= uu <= box[2] + s["shell_side_cm"] and \
                        box[1] - s["shell_vertical_cm"] <= vv <= box[3] + s["shell_vertical_cm"]:
                    covered[i] = True
                    inside.append((uu, vv, depth))
            if inside:
                hits[wid] = inside
                # What of the piece stands in front of this wall: its whole outline there, not only the corners
                # that happen to lie inside the wall's edges. A post that starts 30 cm below a glass panel has
                # only its top corners inside, yet the panel is behind nearly all of it.
                fu, fv = [q[0] for q in front], [q[1] for q in front]
                full = (min(fu), min(fv), max(fu), max(fv))
                span = (max(full[0], box[0]), max(full[1], box[1]), min(full[2], box[2]), min(full[3], box[3]))
                if span[2] > span[0] and span[3] > span[1]:
                    spans[wid] = span
                    if len(front) == len(ps):
                        share[wid] = (span[2] - span[0]) * (span[3] - span[1]) / \
                            max((full[2] - full[0]) * (full[3] - full[1]), 1e-6)
                # The wall holding most of the piece; between walls that hold equally much, the one right behind
                # it. A window band standing 7 cm proud of a concrete wall is the wall of its own mullions.
                near = max(0.0, min(h[2] for h in inside))
                if len(inside) > best_count or (len(inside) == best_count and near < best_near):
                    best, best_count, best_near = wid, len(inside), near
        # A wall standing in front of the chosen one, facing the same way and behind most of the piece, hides the
        # chosen wall's card there, and the piece would vanish with nothing drawn in its place (the stone posts of
        # the exhibition hall's title room: counted to the stone wall, whose card sat behind the glass panel).
        # The piece belongs to the frontmost such wall.
        if best >= 0:
            back = walls[best]
            ahead = [(_dot(_sub(walls[wid]["origin"], back["origin"]), back["n"]), wid) for wid, part in share.items()
                     if wid != best and part >= 0.8 and _dot(back["n"], walls[wid]["n"]) > 0.98]
            ahead = [a for a in ahead if a[0] > 0.5]
            if ahead:
                best = max(ahead)[1]
        # A wall with another wall in front of it that holds the whole piece does not show this piece at all:
        # its card would sit behind that nearer wall.
        whole = [wid for wid, inside in hits.items() if len(inside) == len(ps)]
        for wid in [w for w in hits if w != best]:
            back = walls[wid]
            if any(other != wid and _dot(back["n"], walls[other]["n"]) > 0.98 and
                   _dot(_sub(walls[other]["origin"], back["origin"]), back["n"]) > 0.5 for other in whole):
                del hits[wid]
        if best < 0 or not all(covered):
            # narrow in every horizontal direction and tall, or flat and long, yet not on a wall: report it
            extent = sorted(hi[k] - lo[k] for k in range(3))
            if s["fine_min_cm"] <= extent[1] < s["fine_max_cm"] and extent[2] > 100.0:
                return False, dict(centre_cm=[round((lo[k] + hi[k]) / 2) for k in range(3)],
                                   size_cm=[round(hi[k] - lo[k]) for k in range(3)], triangles=len(tids),
                                   why="hugs no wall" if best < 0 else "reaches past its wall")
            return False, None
        w = walls[best]
        proj = [(_dot(_sub(p, w["origin"]), w["u"]), _dot(_sub(p, w["origin"]), w["v"])) for p in ps]
        du = max(p[0] for p in proj) - min(p[0] for p in proj)
        dv = max(p[1] for p in proj) - min(p[1] for p in proj)
        width = min(du, dv)
        # under 2 cm is a flat sheet seen edge-on (a roof cap whose corners all lie on the outline), not a bar
        if not (s["fine_min_cm"] <= width < s["field_max_cm"]):
            return False, None
        found.append(dict(tids=tids, wall=best, hits=hits, spans=spans, width=width, field=width >= s["fine_max_cm"],
                          depth=max(h[2] for h in hits[best]),
                          thick=max(h[2] for h in hits[best]) - max(0.0, min(h[2] for h in hits[best])),
                          upright=dv >= 3.0 * du and dv >= 200.0, centre_u=sum(p[0] for p in proj) / len(proj)))
        return True, None

    for tids in pieces.values():
        taken, note = judge(tids)
        if taken:
            continue
        slots_here = {mats[t] for t in tids}
        if len(slots_here) > 1:
            # Parts of different materials that merely touch (ceramic units on an aluminium frame) are one connected
            # lump and far too big to be fine. Judge each material's connected parts on their own.
            part_of = _Union(len(tids))
            seen = {}
            for i, t in enumerate(tids):
                for vtx in tri[t]:
                    j = seen.setdefault((key_of[vtx], mats[t]), i)
                    if j != i:
                        part_of.join(j, i)
            parts = {}
            for i, t in enumerate(tids):
                parts.setdefault(part_of.find(i), []).append(t)
            for sub in parts.values():
                taken, note = judge(sub)
                if note:
                    left_alone.append(note)
        elif note:
            left_alone.append(note)
    # wider units count only as a field: enough of a kind on one wall
    kinds = {}
    for p in found:
        if p["field"]:
            kinds[(p["wall"], round(p["width"] / 15.0))] = kinds.get((p["wall"], round(p["width"] / 15.0)), 0) + 1
    crowd = {}
    for (wall, size), count in kinds.items():  # neighbouring size classes are the same kind of unit
        crowd[(wall, size)] = count + kinds.get((wall, size - 1), 0) + kinds.get((wall, size + 1), 0)
    found = [p for p in found if not p["field"] or crowd[(p["wall"], round(p["width"] / 15.0))] >= s["field_min_count"]]
    # Wide parts that come only a few of a kind are not repeated detail: the letters of a rooftop name, a pair of
    # door posts. They hardly flicker, a card cannot stand in for something that sticks out and is looked at, and
    # each such handful would use up a tier. They stay real. Thin parts are taken however few they are.
    alike = {}
    for p in found:
        key = (mats[p["tids"][0]], round(p["width"] / 3.0))  # of a kind: the part's own material and width
        alike[key] = alike.get(key, 0) + 1
    def few(p):
        slot, size = mats[p["tids"][0]], round(p["width"] / 3.0)
        return p["width"] >= s["few_min_width_cm"] and \
            sum(alike.get((slot, size + d), 0) for d in (-1, 0, 1)) < s["few_min_count"]
    found = [p for p in found if not few(p)]
    return found, left_alone


def _tiers(pieces, walls, slot_names, s=SETTINGS):
    """Per wall material: the pieces' widths grouped into at most four tiers. Sets piece['group'] and piece['tier']."""
    groups = {}
    for p in pieces:
        groups.setdefault(walls[p["wall"]]["slot"], []).append(p)
    table = []
    for gi, (slot, mine) in enumerate(sorted(groups.items())):
        widths = sorted({round(p["width"]) for p in mine})
        clusters = [[w] for w in widths]
        while len(clusters) > TIERS:  # merge the two neighbouring clusters closest in width
            j = min(range(len(clusters) - 1), key=lambda k: clusters[k + 1][0] - clusters[k][-1])
            clusters[j:j + 2] = [clusters[j] + clusters[j + 1]]
        tier_of = {w: ci for ci, c in enumerate(clusters) for w in c}
        rows = [dict(width_cm=0.0, depth_cm=0.0, pieces=0, pixel_scale=1.0, base_scale=1.0, wet_boost=1.0) for _ in range(TIERS)]
        for ti in range(len(clusters)):
            members = [p for p in mine if tier_of[round(p["width"])] == ti]
            depths = sorted(p["depth"] for p in members)
            narrowest = min(p["width"] for p in members)
            rows[ti].update(width_cm=round(narrowest, 1), depth_cm=round(depths[len(depths) // 2], 1), pieces=len(members),
                            base_scale=s["field_pixel_scale"] if narrowest >= s["fine_max_cm"] else 1.0)
            rows[ti]["pixel_scale"] = rows[ti]["base_scale"]
        for p in mine:
            p["group"], p["tier"] = gi, tier_of[round(p["width"])]
        table.append(dict(slot=slot_names[slot], slot_index=slot, tiers=rows))
    return table


def _pack(sizes, want, s):
    """Shelf-pack (w, h) rectangles given in centimetres, each at its own wanted texel size (cm).
    Returns (page, scale, [(x, y, w, h) in texels]); every texel ends up 1 / scale times its wanted size."""
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1] / want[i])
    gutter = s["gutter_px"]
    for page in s["pages"]:
        last_page = page == s["pages"][-1]
        scale = 1.0
        while scale >= (0.3 if last_page else s["min_scale"]) - 1e-6:
            x = y = shelf = 0
            out = [None] * len(sizes)
            ok = True
            for i in order:
                texel = want[i] / scale
                w, h = max(2, round(sizes[i][0] / texel)), max(2, round(sizes[i][1] / texel))
                if w > page[0] or h > page[1]:
                    ok = False
                    break
                if x + w > page[0]:
                    x, y, shelf = 0, y + shelf + gutter, 0
                if y + h > page[1]:
                    ok = False
                    break
                out[i] = (x, y, w, h)
                x += w + gutter
                shelf = max(shelf, h)
            if ok:
                return page, scale, out
            scale -= 0.05
    raise RuntimeError("the cards do not fit the largest atlas page")


def _write_mesh(dyn, path, slot_names, materials, nanite, source, template=None):
    asset = _load(path)
    if asset is None:
        if template:
            asset = EAL.duplicate_asset(template, path)
        else:
            opts = unreal.GeometryScriptCreateNewStaticMeshAssetOptions(enable_collision=False)
            asset, ok = GS.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dyn, path, opts)
            if ok != unreal.GeometryScriptOutcomePins.SUCCESS:
                raise RuntimeError("could not create " + path)
    ns = source.get_editor_property("nanite_settings").copy()
    ns.enabled = nanite
    opts = unreal.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True, new_material_slot_names=slot_names, new_materials=materials,
        apply_nanite_settings=True, new_nanite_settings=ns, emit_transaction=False)
    _, ok = GS.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dyn, asset, opts, unreal.GeometryScriptMeshWriteLOD(), False)
    if ok != unreal.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("could not write " + path)
    return asset


def _material_key(m):
    """A material's identity for the fingerprint: its path and, for an instance, every value it resolves to."""
    if m is None:
        return "none"
    key = [m.get_path_name()]
    if isinstance(m, unreal.MaterialInstance):
        base = m.get_base_material()
        key.append(base.get_path_name())
        for name in MEL.get_scalar_parameter_names(base):
            key.append(f"{name}={MEL.get_material_instance_scalar_parameter_value(m, name):.5g}")
        for name in MEL.get_vector_parameter_names(base):
            c = MEL.get_material_instance_vector_parameter_value(m, name)
            key.append(f"{name}={c.r:.4g},{c.g:.4g},{c.b:.4g},{c.a:.4g}")
        for name in MEL.get_texture_parameter_names(base):
            t = MEL.get_material_instance_texture_parameter_value(m, name)
            key.append(f"{name}={t.get_path_name() if t else ''}")
    return ";".join(key)


def _stored_overrides(nm):
    """Settings a mesh was last analysed with, kept on its NoFine copy so a fresh checkout knows them too."""
    nofine = _load(nm["nofine"])
    text = EAL.get_metadata_tag(nofine, "FarCardSettings") if nofine else ""
    return json.loads(text) if text else {}


def _inputs(label, overrides=None):
    """Everything the result depends on: the mesh, the materials shown on it, the settings; and their fingerprint."""
    actor, comp, source, nm = _context(label)
    if overrides is None:
        overrides = _stored_overrides(nm)
    s = dict(SETTINGS, **overrides)
    slot_names = [str(m.material_slot_name) for m in source.static_materials]
    # the materials actually shown: the actor's overrides where it has them
    shown = comp.static_mesh
    shown_names = [str(m.material_slot_name) for m in shown.static_materials]
    effective = []
    for i, name in enumerate(slot_names):
        effective.append(comp.get_material(shown_names.index(name)) if name in shown_names else source.get_material(i))
    dyn, tri, pts, mats, sign = _read(source)
    h = hashlib.sha1()
    h.update(f"{CODE_VERSION}|{ANALYSIS_VERSION}|".encode())
    h.update(json.dumps({k: s[k] for k in sorted(s)}, default=list).encode())
    geometry = hashlib.sha1()
    geometry.update(struct.pack(f"<{len(pts) * 3}i", *[round(c * 20.0) for p in pts for c in p]))
    geometry.update(struct.pack(f"<{len(tri) * 4}i", *[c for t, m in zip(tri, mats) for c in (t[0], t[1], t[2], m)]))
    look = hashlib.sha1("|".join(_material_key(m) for m in effective).encode())
    h.update(geometry.digest())
    h.update(look.digest())
    return dict(actor=actor, comp=comp, source=source, nm=nm, s=s, overrides=overrides, slot_names=slot_names,
                effective=effective, dyn=dyn, tri=tri, pts=pts, mats=mats, sign=sign,
                fingerprint=h.hexdigest()[:16], bake_base=geometry.hexdigest()[:12] + look.hexdigest()[:12])


def analyze(label, **overrides):
    """Find walls and fine parts, write the NoFine and Fine meshes, and lay the cards out in the atlas."""
    inp = _inputs(label, overrides)
    s, actor, comp, source, nm = inp["s"], inp["actor"], inp["comp"], inp["source"], inp["nm"]
    slot_names, effective = inp["slot_names"], inp["effective"]
    opaque = (unreal.BlendMode.BLEND_OPAQUE, unreal.BlendMode.BLEND_MASKED)
    slot_ok = [m is not None and m.get_blend_mode() in opaque for m in effective]

    dyn, tri, pts, mats, sign = inp["dyn"], inp["tri"], inp["pts"], inp["mats"], inp["sign"]
    weld, key_of = {}, []
    for p in pts:  # 0.2 mm: neighbouring walls end millimetres apart at a corner and must not chain together
        key_of.append(weld.setdefault((round(p[0] * 50), round(p[1] * 50), round(p[2] * 50)), len(weld)))
    tri_wall, walls = _find_walls(tri, pts, mats, key_of, slot_ok, sign, s)
    pieces, left_alone = _find_fine(tri, pts, mats, key_of, slot_ok, tri_wall, walls, s)
    skipped_thin = len(left_alone)
    nm["work"].mkdir(parents=True, exist_ok=True)
    if not pieces:
        (nm["work"] / "progress.json").write_text(json.dumps(dict(fingerprint=inp["fingerprint"], nothing=True)))
        return dict(label=label, fine_pieces=0, walls=len(walls), thin_parts_left_alone=skipped_thin, note="nothing to do")
    table = _tiers(pieces, walls, slot_names, s)

    # islands: per wall, the footprint of its fine parts
    foot = {}
    for p in pieces:
        for wid, inside in p["hits"].items():
            b = foot.setdefault(wid, [1e18, 1e18, -1e18, -1e18])
            for uu, vv, _ in inside:
                b[0], b[1], b[2], b[3] = min(b[0], uu), min(b[1], vv), max(b[2], uu), max(b[3], vv)
            span = p["spans"].get(wid)
            if span:
                b[0], b[1], b[2], b[3] = min(b[0], span[0]), min(b[1], span[1]), max(b[2], span[2]), max(b[3], span[3])
    regions = []
    group_of_slot = {g["slot_index"]: gi for gi, g in enumerate(table)}
    for wid, b in sorted(foot.items()):
        w = walls[wid]
        if w["slot"] not in group_of_slot:
            continue  # a part only brushes this wall; it is drawn on the card of the wall it belongs to
        # Narrow walls are the facets of a curve: a part standing on the corner between two facets would be
        # half outside both, so their islands and quads reach a little past their ends and overlap.
        box, pad = w["box"], s["island_pad_cm"]
        over = s["island_overhang_cm"] if box[2] - box[0] < s["facet_max_width_cm"] else 0.0
        rect = (max(b[0] - pad, box[0] - over), max(b[1] - pad, box[1] - over),
                min(b[2] + pad, box[2] + over), min(b[3] + pad, box[3] + over))
        if rect[2] - rect[0] < 2.0 or rect[3] - rect[1] < 2.0:
            continue
        # Upright ribs hide the wall from slanted views. Take the tier of uprights that is thickest front to back
        # (a strip floating off the wall is thin; a rib is solid from the wall out) and compare that with their spacing.
        k, rib_tier = 0.0, -1
        by_tier = {}
        for p in pieces:
            if p["wall"] == wid and p["upright"]:
                by_tier.setdefault(p["tier"], []).append(p)
        best_thick = 0.0
        for tier, mine in (by_tier.items() if s["rib_occlusion"] else ()):
            if len(mine) < 2:
                continue
            thick = sorted(p["thick"] for p in mine)[len(mine) // 2]
            centres = sorted(p["centre_u"] for p in mine)
            gaps = sorted(b2 - a2 for a2, b2 in zip(centres, centres[1:]) if b2 - a2 > 20.0)
            if gaps and thick > best_thick:
                best_thick, rib_tier = thick, tier
                k = min(thick / gaps[len(gaps) // 2], 0.5)
        # The card is the wall's own triangles moved 3 cm out: it has the wall's shape, holes included, and the
        # wall's own texture coordinates, so the wall's material draws on it exactly as it does on the wall.
        group = group_of_slot[w["slot"]]
        regions.append(dict(wall=wid, n=w["n"], u=w["u"], v=w["v"], origin=w["origin"], rect=rect, tids=sorted(w["tids"]),
                            slots=sorted({mats[t] for t in w["tids"]}), group=group, rib_k=round(k, 4), rib_tier=rib_tier))
    # One wall is often too short to measure rib spacing (a facet of a curve may carry a single rib), and
    # neighbouring facets that measure 0.09 and 0.11 would shade differently. Per wall material, take the
    # usual value and give it to every wall that carries those ribs unless its own measurement clearly differs.
    for gi in range(len(table) if s["rib_occlusion"] else 0):
        mine = [r for r in regions if r["group"] == gi]
        measured = [r for r in mine if r["rib_tier"] >= 0]
        if not measured:
            continue
        tiers_seen = [r["rib_tier"] for r in measured]
        tier = max(set(tiers_seen), key=tiers_seen.count)
        usual = sorted(r["rib_k"] for r in measured if r["rib_tier"] == tier)
        usual = usual[len(usual) // 2]
        carriers = {wid for p in pieces if p["upright"] and p["group"] == gi and p["tier"] == tier for wid in p["hits"]}
        for r in mine:
            if r["rib_tier"] == tier and abs(r["rib_k"] - usual) <= 0.25 * usual:
                r["rib_k"] = usual
            elif r["rib_tier"] < 0 and r["wall"] in carriers:
                r["rib_k"], r["rib_tier"] = usual, tier
    # clearance: how far in front of each carded wall the nearest thing that stays real is
    fine_all = {t for p in pieces for t in p["tids"]}
    cell = 200.0
    grid = {}
    for tid, t in enumerate(tri):
        if t[0] < 0 or tid in fine_all:
            continue
        for vtx in t:
            q = pts[vtx]
            grid.setdefault((int(q[0] // cell), int(q[1] // cell), int(q[2] // cell)), []).append((q, tri_wall[tid]))
    reach = 2.0 * s["card_offset_cm"]
    for r in regions:
        wid = r["wall"]
        o, n, u, v, box = r["origin"], r["n"], r["u"], r["v"], walls[wid]["box"]
        corners = [tuple(o[k] + u[k] * x + v[k] * y + n[k] * z for k in range(3))
                   for x in (box[0], box[2]) for y in (box[1], box[3]) for z in (0.0, reach)]
        lo = [int(min(c[k] for c in corners) // cell) for k in range(3)]
        hi = [int(max(c[k] for c in corners) // cell) for k in range(3)]
        near = reach
        if (hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1) * (hi[2] - lo[2] + 1) <= 20000:
            for i in range(lo[0], hi[0] + 1):
                for j in range(lo[1], hi[1] + 1):
                    for l in range(lo[2], hi[2] + 1):
                        for q, owner in grid.get((i, j, l), ()):
                            if owner == wid:
                                continue
                            d = _sub(q, o)
                            depth = _dot(d, n)
                            if 0.2 < depth < near and box[0] <= _dot(d, u) <= box[2] and box[1] <= _dot(d, v) <= box[3]:
                                near = depth
        r["offset_cm"] = round(max(min(s["card_offset_cm"], near * 0.5), s["card_offset_min_cm"]), 2)
    narrowest = {}
    for p in pieces:
        for wid in p["hits"]:
            narrowest[wid] = min(narrowest.get(wid, 1e9), p["width"])
    want = [min(max(narrowest.get(r["wall"], 0.0) / s["texel_per_width"], s["texel_cm"]), s["texel_max_cm"]) for r in regions]
    page, scale, placed = _pack([(r["rect"][2] - r["rect"][0], r["rect"][3] - r["rect"][1]) for r in regions], want, s)
    for r, px, texel_want in zip(regions, placed, want):
        r["px"] = px
        r["texel_cm"] = round(texel_want / scale, 3)

    # meshes
    edits, mat_fn = GS.GeometryScript_MeshEdits, GS.GeometryScript_Materials
    fine_tids = sorted(t for p in pieces for t in p["tids"])
    fine_set = set(fine_tids)
    tri_class = {t: (p["group"], p["tier"]) for p in pieces for t in p["tids"]}
    body = unreal.DynamicMesh()
    edits.append_mesh(body, dyn, unreal.Transform())
    edits.delete_triangles_from_mesh(body, _index_list(fine_tids))
    nofine = _write_mesh(body, nm["nofine"], slot_names, [source.get_material(i) for i in range(len(slot_names))],
                         bool(source.get_editor_property("nanite_settings").enabled), source, template=source.get_path_name())
    EAL.set_metadata_tag(nofine, "FarCardSource", source.get_path_name())
    EAL.set_metadata_tag(nofine, "FarCardSettings", json.dumps(inp["overrides"], sort_keys=True))
    keys = sorted({(mats[t],) + tri_class[t] for t in fine_tids})
    index = {k: i for i, k in enumerate(keys)}
    part = unreal.DynamicMesh()
    edits.append_mesh(part, dyn, unreal.Transform())
    ids = [index[(mats[t],) + tri_class[t]] if t in fine_set else 0 for t in range(len(tri))]
    mat_fn.set_all_triangle_material_i_ds(part, _index_list(ids, unreal.GeometryScriptIndexType.MATERIAL_ID))
    edits.delete_triangles_from_mesh(part, _index_list([t for t in range(len(tri)) if t not in fine_set]))
    fine_slots = [dict(name=f"{slot_names[m]}|G{g}|T{t}", source_slot=slot_names[m], group=g, tier=t,
                       source_material=effective[m].get_path_name()) for m, g, t in keys]
    # Not Nanite. Nanite was tried (2026-12-01) to take the fine parts out of the virtual shadow map's non-Nanite
    # queue, which overflows in this level; it changed nothing visible, and a mesh with more than 64 material slots
    # (Hangzhou Center 69, Zhejiang Grand Hotel 72) gets no Nanite data at all, so buildings ended up mixed.
    fine = _write_mesh(part, nm["fine"], [f["name"] for f in fine_slots], [effective[k[0]] for k in keys], False, source)
    for asset in (nofine, fine):
        EAL.save_loaded_asset(asset, False)
    for g in table:
        g["wall_material"] = effective[g["slot_index"]].get_path_name()
    texel = min(r["texel_cm"] for r in regions)  # the finest; each region carries its own
    # What the captures depend on. Unchanged means the captures on disk are still good (say after a change that
    # only touches the card mesh), so a refresh need not take them again.
    bake_key = hashlib.sha1(json.dumps(
        [inp["bake_base"], list(page), texel, s["supersample"], s["shell_front_cm"], s["shell_back_cm"], fine_slots,
         [[r[k] for k in ("n", "u", "v", "origin", "rect", "px", "texel_cm")] for r in regions], sorted(fine_tids)[:2000], len(fine_tids)],
        default=list).encode()).hexdigest()[:16]
    result = dict(
        label=label, source=source.get_path_name(), fingerprint=inp["fingerprint"], bake_key=bake_key,
        settings={k: v for k, v in s.items() if k != "pages"},
        slot_names=slot_names, slot_materials=[m.get_path_name() if m else "" for m in effective],
        atlas=list(page), texel_cm=texel, groups=table, regions=regions, fine_slots=fine_slots,
        counts=dict(triangles=len([t for t in tri if t[0] >= 0]), walls=len(walls), walls_with_cards=len(regions),
                    fine_pieces=len(pieces), fine_triangles=len(fine_tids), body_triangles=nofine.get_num_triangles(0),
                    thin_parts_left_alone=skipped_thin),
        left_alone=left_alone[:50])
    progress = dict(fingerprint=inp["fingerprint"], bake_key=bake_key)
    old = _read_json(nm["work"] / "progress.json")
    if old.get("bake_key") == bake_key and old.get("baked"):
        progress["baked"] = True
        # Same captures, so the atlas on disk and what it measured (how bright each tier's lights are, and so on)
        # still hold: a change to the material code alone then costs neither a bake nor an atlas run.
        before = _read_json(nm["work"] / "analysis.json")
        same = old.get("atlas") and before.get("bake_key") == bake_key and len(before.get("groups", [])) == len(table) and             all((nm["work"] / f"T_{nm['name']}_FC_{key}").with_suffix(ext).exists()
                for key, ext in (("Mask", ".tga"), ("BC", ".png"), ("N", ".png"), ("ORM", ".png"), ("E", ".png")))
        if same:
            for g_new, g_old in zip(result["groups"], before["groups"]):
                for row_new, row_old in zip(g_new["tiers"], g_old["tiers"]):
                    for key in ("light_nits", "wet_boost", "mean_bc", "mean_orm", "pixel_scale"):
                        if key in row_old:
                            row_new[key] = row_old[key]
            result["emissive_max_nits"] = before.get("emissive_max_nits", 80.0)
            progress["atlas"] = True
            if old.get("textures") and _load(f"{nm['folder']}/T_{nm['name']}_FC_Mask"):
                progress["textures"] = True  # already imported from these very files
    else:
        for stale in (nm["work"] / "caps").glob("*.png"):
            stale.unlink()
    (nm["work"] / "progress.json").write_text(json.dumps(progress))
    (nm["work"] / "analysis.json").write_text(json.dumps(result, indent=1))
    return dict(result["counts"], atlas=result["atlas"], texel_cm=result["texel_cm"],
                tiers=[[(t["width_cm"], t["pieces"]) for t in g["tiers"] if t["pieces"]] for g in table])


# ------------------------------------------------------------------ bake
def _id_material():
    path = SHARED + "/M_FarCardBakeId"
    if EAL.does_asset_exist(path):
        return unreal.load_asset(path)
    mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_FarCardBakeId", SHARED, unreal.Material, unreal.MaterialFactoryNew())
    colour = MEL.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -300, 0)
    colour.set_editor_property("parameter_name", "Color")
    MEL.connect_material_property(colour, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)
    return mat


async def bake(call_tool, label, budget_s=None):
    """Orthographic captures of the fine parts alone, ten per card.

    Captures already on disk are kept, so this can be called again and again: with budget_s it stops when the
    time is up and returns how far it got, {"captured": n, "total": m}."""
    started = time.monotonic()
    actor, comp, source, nm = _context(label)
    a = json.loads((nm["work"] / "analysis.json").read_text())
    s = dict(SETTINGS, **a["settings"])
    caps = nm["work"] / "caps"
    caps.mkdir(parents=True, exist_ok=True)
    # name, capture mode, which materials are on the parts, (NightLights, NightEmissiveScale, Wetness)
    passes = [("IdA", "BaseColor", "ida", (0.0, 1.0, 0.0)), ("IdB", "BaseColor", "idb", (0.0, 1.0, 0.0)),
              ("BaseColor", "BaseColor", "real", (0.0, 1.0, 0.0)), ("Normal", "Normal", "real", (0.0, 1.0, 0.0)),
              ("Roughness", "Roughness", "real", (0.0, 1.0, 0.0)), ("Metallic", "Metallic", "real", (0.0, 1.0, 0.0)),
              ("Specular", "Specular", "real", (0.0, 1.0, 0.0)),
              ("Unlit_n0", "Unlit", "real", (1.0, 0.0, 0.0)), ("Unlit_s1", "Unlit", "real", (1.0, EMISSIVE_SCALE, 0.0)),
              ("Unlit_w1", "Unlit", "real", (1.0, EMISSIVE_SCALE, 1.0))]
    have = {f.name for f in caps.glob("*.png")}
    todo = [(p, ri) for p in passes for ri in range(len(a["regions"])) if f"r{ri:03d}_{p[0]}.png" not in have]
    total = len(passes) * len(a["regions"])
    if not todo:
        return {"captured": total, "total": total}
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    world_ref = {"refPath": world.get_path_name()}
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    lib = unreal.MaterialLibrary
    mpc = unreal.load_asset(MPC_WEATHER)
    saved = {str(n): lib.get_scalar_parameter_value(world, mpc, n) for n in mpc.get_scalar_parameter_names()}
    temp = sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(*BAKE_ORIGIN), unreal.Rotator(0.0, 0.0, 0.0), transient=True)
    tcomp = temp.static_mesh_component
    tcomp.set_static_mesh(unreal.load_asset(nm["fine"]))
    slots = a["fine_slots"]
    source_mats = [unreal.load_asset(f["source_material"]) for f in slots]
    id_parent = _id_material()
    id_colours = {"ida": ((1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, 0)), "idb": ((0, 0, 0), (0, 0, 0), (0, 0, 0), (1, 1, 1))}

    def dress(kind):
        for i, f in enumerate(slots):
            if kind == "real":
                tcomp.set_material(i, source_mats[i])
            else:
                mid = lib.create_dynamic_material_instance(world, id_parent)
                mid.set_vector_parameter_value("Color", unreal.LinearColor(*id_colours[kind][f["tier"]], 1.0))
                tcomp.set_material(i, mid)

    def weather(night, scale, wet):
        for name, value in (("NightLights", night), ("NightEmissiveScale", scale), ("Wetness", wet), ("RainIntensity", 0.0)):
            lib.set_scalar_parameter_value(world, mpc, name, value)

    done = total - len(todo)
    state = None
    try:
        for (name, mode, kind, sky), ri in todo:
            if budget_s is not None and time.monotonic() - started > budget_s:
                break
            if state != (kind, sky):
                dress(kind)
                weather(*sky)
                state = (kind, sky)
                await asyncio.sleep(0.4)
            r = a["regions"][ri]
            rect, n, u, v, o = r["rect"], r["n"], r["u"], r["v"], r["origin"]
            w_cm, h_cm = rect[2] - rect[0], rect[3] - rect[1]
            per_px = r["texel_cm"] / min(s["supersample"], 4096.0 * r["texel_cm"] / max(w_cm, h_cm))
            w, h = max(4, round(w_cm / per_px)), max(4, round(h_cm / per_px))
            cu, cv = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
            centre = [BAKE_ORIGIN[k] + o[k] + u[k] * cu + v[k] * cv + n[k] * STANDOFF_CM for k in range(3)]
            rot = unreal.MathLibrary.make_rot_from_xz(unreal.Vector(-n[0], -n[1], -n[2]), unreal.Vector(*v))
            camera = {"location": {"x": centre[0], "y": centre[1], "z": centre[2]},
                      "rotation": {"pitch": rot.pitch, "yaw": rot.yaw, "roll": rot.roll},
                      "projectionMode": "Orthographic", "orthoWidth": h_cm * w / h,
                      "orthographicClipPlanes": {"x": STANDOFF_CM - s["shell_front_cm"], "y": STANDOFF_CM + s["shell_back_cm"]}}
            res = await call_tool("SceneCaptureToolset.SceneCaptureToolset.Capture", world=world_ref, camera=camera, mode=mode,
                                  options={"width": w, "height": h, "screenPercentage": 1.0, "visualizationSubMode": ""})
            (caps / f"r{ri:03d}_{name}.png").write_bytes(base64.b64decode(res["image"]["data"]))
            done += 1
    finally:
        sub.destroy_actor(temp)
        for name, value in saved.items():
            lib.set_scalar_parameter_value(world, mpc, name, value)
    return {"captured": done, "total": total}


async def _run_outside(key, script, args, log, wait_s):
    """Run one of the numpy scripts with uv as its own process (the editor's Python has no numpy).

    Returns its last lines, or "running" if it has not finished after wait_s; calling again picks the same run up."""
    jobs = sys.__dict__.setdefault("_hzd_far_card_jobs", {})  # survives importlib.reload of this module
    proc = jobs.get(key)
    if proc is None:
        with open(log, "w", encoding="utf-8") as handle:
            proc = subprocess.Popen(
                ["uv", "run", "--with", "pillow", "--with", "numpy", "python", str(REPO / "Tools" / script)] + [str(x) for x in args],
                stdout=handle, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(REPO),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        jobs[key] = proc
    end = time.monotonic() + wait_s
    while proc.poll() is None and time.monotonic() < end:
        await asyncio.sleep(0.5)
    if proc.poll() is None:
        return "running"
    del jobs[key]
    text = Path(log).read_text(encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"{script} failed:\n" + text[-1500:])
    return text.strip().splitlines()[-8:]


async def atlas(label, wait_s=45.0):
    """Turn the captures into the atlas textures. A 4096 atlas takes about 40 s, close to what one tool call may
    last, so this may return "running"; call it again."""
    nm = _context(label)[3]
    return await _run_outside("atlas:" + nm["name"], "far_card_atlas.py", [nm["work"]], nm["work"] / "atlas.log", wait_s)


# ------------------------------------------------------------------ materials
# Nothing hands over nearer than this, however thin. By the pixel rule alone a 4 cm trim starts to fade at about
# 20 m, so street-level parts would dither in and out all around the player, seen at grazing angles where a flat
# picture on the wall is a poor stand-in. Close up is where the real parts are worth having; cards are for far.
NEAR_REAL_CM = 6000.0

PIXELS_WIDE = """
// How many pixels wide a part of the given width is at this pixel's distance, in the current view.
float fc_dist = max(length(WP - CamPos), 1.0);
float fc_pixelAngle = 2.0 * ResolvedView.ClipToView[0][0] * ResolvedView.ViewSizeAndInvSize.z;
"""

FADE_CODE = PIXELS_WIDE + """
float px = ElementWidthCm / (fc_dist * fc_pixelAngle);
float k = max(MinPixels, 0.05) * PixelScale;
// 1 = wide enough to draw as real geometry. The band is wide on purpose: the threshold is a distance, so on a tall
// wall it is a line that moves as the camera does, and a narrow band shows as a front sweeping over the facade.
float geo = max(smoothstep(k * 0.65, k * 1.45, px), 1.0 - smoothstep(NearRealCm * 0.85, NearRealCm * 1.15, fc_dist));
float n = InterleavedGradientNoise(Parameters.SvPosition.xy, ResolvedView.StateFrameIndexMod8);
return (geo > n) ? 1.0 : 0.0;
"""

# In the shadow pass the part stops casting half way through its fade, and the card draws its shadow from there
# (castGone in LAYER_CODE, same numbers). If it kept casting, its picture on the card would sit exactly in its own
# shadow and turn dark (Hanglung, 2026-12-01: bright ribs became dark lines). A plain threshold, not a dither:
# noise in a shadow map is read back through randomly jittered shadow rays and flickers.
# The shadow pass has no screen of its own, so this uses the reference view's pixel size.
FADE_SHADOW_CODE = """
float dist = max(length(WP - CamPos), 1.0);
float px = ElementWidthCm / (dist * ShadowPixelAngle);
float k = max(MinPixels, 0.05) * PixelScale;
return (px > k || dist < NearRealCm) ? 1.0 : 0.0;
"""

LAYER_CODE = PIXELS_WIDE + """
float4 px = TierWidthCm / (fc_dist * fc_pixelAngle);
float4 k = max(MinPixels, 0.05) * TierPixelScale;
float nearReal = 1.0 - smoothstep(NearRealCm * 0.85, NearRealCm * 1.15, fc_dist);
float4 geo = max(smoothstep(k * 0.65, k * 1.45, px), nearReal);
// Show a tier's baked picture as soon as its geometry starts to fade: where geometry still draws it covers the card.
float4 reveal = saturate((1.0 - geo) * 8.0) * step(0.01, TierWidthCm);

// Each card owns one rectangle of the atlas; outside it there is nothing of this card's to show.
struct FCIsland
{
    float2 lo; float2 hi;
    float inside(float2 uv) { return step(lo.x, uv.x) * step(uv.x, hi.x) * step(lo.y, uv.y) * step(uv.y, hi.y); }
};
FCIsland isle; isle.lo = IslandMin; isle.hi = IslandMax;
// Whether each tier's real shadow has gone (FADE_SHADOW_CODE, same numbers). From there the card draws the shadow,
// so there is always exactly one: a mullion without its shadow looks half gone (Hangzhou Center, 60 m).
float4 castGone = step(TierWidthCm / (fc_dist * ShadowPixelAngle), k) * step(NearRealCm, fc_dist) * step(0.01, TierWidthCm);
// The card is drawn only where it has something to add: inside its island, once any tier has let go of its shadow
// or begun to fade. Nearer than that the wall behind it shows, so close up the picture is the original one.
float4 any4 = max(reveal, castGone);
Shown = (max(max(any4.x, any4.y), max(any4.z, any4.w)) > 0.0 ? 1.0 : 0.0) * isle.inside(UV);

float3 Ngn = normalize(Ng);
// Which way the atlas U runs across the wall, from screen derivatives: the mesh tangent follows the wall's own
// first texture coordinates, which are the wall material's business and may point anywhere.
float3 dpx = ddx(WP), dpy = ddy(WP);
float2 dux = ddx(UV), duy = ddy(UV);
float det = dux.x * duy.y - dux.y * duy.x;
float3 Tg = (dpx * duy.y - dpy * dux.y) * ((det < 0.0) ? -1.0 : 1.0);
Tg -= Ngn * dot(Tg, Ngn);
float tgLen = length(Tg);
float3 T = (tgLen > 1e-12) ? Tg / tgLen : normalize(cross(float3(0.0, 0.0, 1.0), Ngn) + float3(1e-6, 0.0, 0.0));
float3 B = cross(T, Ngn);                        // up the wall, toward smaller V
float vn = max(dot(V, Ngn), 0.05);
// A part standing d in front of the wall is seen over the wall point d * slope further along.
// Past about 63 degrees a flat picture cannot be right anyway, and an unbounded shift samples far-off texels.
float2 slope = clamp(float2(dot(V, T), dot(V, B)) / vn, -2.0, 2.0);
float2 perCm = float2(UVPerCm.x, -UVPerCm.y) / max(RibInfo.y, 0.5);   // UVPerCm is 1 / atlas size; RibInfo.y the card's texel
float2 uv0 = UV + TierDepthCm.x * slope * perCm;
float2 uv1 = UV + TierDepthCm.y * slope * perCm;
float2 uv2 = UV + TierDepthCm.z * slope * perCm;
float2 uv3 = UV + TierDepthCm.w * slope * perCm;
float4 m = float4(Texture2DSample(MaskTex, MaskTexSampler, uv0).r * isle.inside(uv0),
                  Texture2DSample(MaskTex, MaskTexSampler, uv1).g * isle.inside(uv1),
                  Texture2DSample(MaskTex, MaskTexSampler, uv2).b * isle.inside(uv2),
                  Texture2DSample(MaskTex, MaskTexSampler, uv3).a * isle.inside(uv3)) * reveal;
// Light strips are a texel or two wide in the atlas and come out soft and thin. Steepening their coverage gives
// them an edge and their width back; TierSharpen is 1 for tiers that glow and 0 for the rest.
m = lerp(m, smoothstep(0.10, 0.50, m), TierSharpen);
float cover = saturate(m.x + m.y + m.z + m.w);
float2 uvBest = uv0; float best = m.x; float wetBoost = TierWetBoost.x;
if (m.y > best) { best = m.y; uvBest = uv1; wetBoost = TierWetBoost.y; }
if (m.z > best) { best = m.z; uvBest = uv2; wetBoost = TierWetBoost.z; }
if (m.w > best) { best = m.w; uvBest = uv3; wetBoost = TierWetBoost.w; }
uvBest = clamp(uvBest, isle.lo, isle.hi);
float2 dx = dux, dy = duy;
// BC, N, ORM and E are stored multiplied by coverage; divide by the coverage read at the same place.
float covAny = max(dot(Texture2DSampleGrad(MaskTex, MaskTexSampler, uvBest, dx, dy), float4(1.0, 1.0, 1.0, 1.0)), 0.004);
BC = saturate(Texture2DSampleGrad(BCTex, BCTexSampler, uvBest, dx, dy).rgb / covAny);
float3 nPre = Texture2DSampleGrad(NTex, NTexSampler, uvBest, dx, dy).rgb * 2.0 - 1.0;
float nLen = length(nPre);
NLocal = (nLen > 0.02) ? nPre / nLen : float3(0.0, 0.0, 1.0);
ORM = saturate(Texture2DSampleGrad(ORMTex, ORMTexSampler, uvBest, dx, dy).rgb / covAny);
E = Texture2DSampleGrad(ETex, ETexSampler, uvBest, dx, dy).rgb / covAny;

// Shadows of the handed-over parts on the wall. Their real shadows left with them (FADE_SHADOW_CODE), and much of
// what a mullion looks like from afar is the dark band it throws on the glass beside it. A wall point is in
// shadow if, toward the sun, a part stands over it: the parallax step again, along the light instead of the view.
// Eight steps up the part's depth, each read blurred along the step so the band has no gaps however long it is.
// A sun that only grazes the wall throws long shadows but adds little light to begin with, so the darkening
// scales with how squarely the sun faces the wall; 0.6 is a wall in full sun under a clear sky. Direct sun is
// "not night and not wet", which is what the weather presets come to.
float shade = 0.0;
float sunN = dot(L, Ngn);
if (L.z > 0.0 && sunN > 0.02)
{
    float2 sl = clamp(float2(dot(L, T), dot(L, B)) / max(sunN, 0.05), -8.0, 8.0) * perCm;
    float2 s0 = (TierDepthCm.x + 3.0) * sl, s1 = (TierDepthCm.y + 3.0) * sl;
    float2 s2 = (TierDepthCm.z + 3.0) * sl, s3 = (TierDepthCm.w + 3.0) * sl;
    for (int i = 0; i < 8; i++)
    {
        float f = (i + 0.5) / 8.0;
        float2 a0 = UV + s0 * f, a1 = UV + s1 * f, a2 = UV + s2 * f, a3 = UV + s3 * f;
        shade += Texture2DSampleGrad(MaskTex, MaskTexSampler, a0, dx + s0 / 8.0, dy).r * isle.inside(a0) * castGone.x;
        shade += Texture2DSampleGrad(MaskTex, MaskTexSampler, a1, dx + s1 / 8.0, dy).g * isle.inside(a1) * castGone.y;
        shade += Texture2DSampleGrad(MaskTex, MaskTexSampler, a2, dx + s2 / 8.0, dy).b * isle.inside(a2) * castGone.z;
        shade += Texture2DSampleGrad(MaskTex, MaskTexSampler, a3, dx + s3 / 8.0, dy).a * isle.inside(a3) * castGone.w;
    }
}
Shade = saturate(shade) * (1.0 - cover) * saturate(1.0 - NightLights) * saturate(1.0 - Wetness) * 0.6 * saturate(sunN * 2.0);

// Upright ribs stand depth / spacing (the fraction of RibInfo.x) proud of the wall. Once they are only a picture, the wall
// between them still has to be hidden from slanted views and shaded from a slanted sun as real ribs would.
float ribTier = floor(RibInfo.x + 0.002) - 1.0;
float4 ribMask = float4(abs(ribTier) < 0.5, abs(ribTier - 1.0) < 0.5, abs(ribTier - 2.0) < 0.5, abs(ribTier - 3.0) < 0.5);
float ribShown = dot(reveal, ribMask);
float RibK = (RibInfo.x > 0.5) ? frac(RibInfo.x + 0.002) - 0.002 : 0.0;
float tv = dot(V, T) / vn;
float visV = saturate(1.0 - RibK * abs(tv));
float sunFront = dot(L, Ngn);
float lit = 1.0;
if (L.z > 0.0 && sunFront > 0.0)
{
    float ts = dot(L, T) / max(sunFront, 0.02);
    float joint = (tv * ts < 0.0) ? saturate(1.0 - RibK * (abs(tv) + abs(ts))) : saturate(1.0 - RibK * max(abs(tv), abs(ts)));
    lit = (visV > 0.001) ? saturate(joint / visV) : 0.0;
}
Side = T * ((tv >= 0.0) ? 1.0 : -1.0);
// Draw the card only where it changes something: under a baked part, in a baked part's shadow, or where rib sides
// hide the wall. Everywhere else the real wall shows through, with whatever sits a centimetre in front of it: a
// sign, a decal, another actor's panel (a shop logo on Hanglung's podium vanished behind an always-drawn card).
Shown *= (cover + Shade + (1.0 - visV) * ribShown > 0.004) ? 1.0 : 0.0;
// x: baked parts cover this pixel, y: wall hidden by rib sides, z: share of the visible wall the sun reaches,
// w: how much brighter this tier's lights are when wet
return float4(cover, (1.0 - visV) * ribShown, lerp(1.0, lit, ribShown), wetBoost);
"""

# The atlas data rides in the last four of a static mesh's eight texture-coordinate sets, clear of whatever the
# wall's own material reads (the M_Lm family reads set 0 in metres; M_LmInteriorStone reads set 2).
CARD_UV = dict(atlas=4, island_min=5, island_max=6, rib=7)


def _expr(mat, cls, x, y, **props):
    node = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        node.set_editor_property(k, v)
    return node


def _custom(mat, row, desc, code, inputs, out_type, extra_outputs=()):
    node = _expr(mat, unreal.MaterialExpressionCustom, 1400, row * 220, description=desc, code=code, output_type=out_type)
    pins = []
    for name in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    if extra_outputs:
        outs = []
        for name, kind in extra_outputs:
            o = unreal.CustomOutput()
            o.set_editor_property("output_name", name)
            o.set_editor_property("output_type", kind)
            outs.append(o)
        node.set_editor_property("additional_outputs", outs)
    for name, (src, out) in inputs.items():
        if not MEL.connect_material_expressions(src, out, node, name):
            raise RuntimeError(f"{desc}: could not connect {name}")
    return node


def ensure_min_pixels_param():
    mpc = unreal.load_asset(MPC_SHARED)
    scalars = list(mpc.get_editor_property("scalar_parameters"))
    if not any(str(p.get_editor_property("parameter_name")) == MIN_PIXELS_PARAM for p in scalars):
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", MIN_PIXELS_PARAM)
        p.set_editor_property("default_value", MIN_PIXELS_DEFAULT)
        scalars.append(p)
        mpc.set_editor_property("scalar_parameters", scalars)
        mpc.modify()
        EAL.save_loaded_asset(mpc, False)
    return mpc


def _tga(path, rgba):
    """A 4x4 one-colour TGA, written by hand: default textures for the shared parents."""
    header = bytes([0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 4, 0, 32, 8])
    path.write_bytes(header + bytes([rgba[2], rgba[1], rgba[0], rgba[3]]) * 16)


def _default_textures():
    comp = unreal.TextureCompressionSettings
    spec = {"Mask": ((0, 0, 0, 0), False, comp.TC_BC7), "BC": ((0, 0, 0, 255), True, comp.TC_DEFAULT),
            "N": ((128, 128, 255, 255), False, comp.TC_BC7), "ORM": ((0, 0, 0, 255), False, comp.TC_MASKS),
            "E": ((0, 0, 0, 255), True, comp.TC_DEFAULT)}
    out = {}
    WORK.mkdir(parents=True, exist_ok=True)
    for key, (colour, srgb, compression) in spec.items():
        path = f"{SHARED}/T_FarCardDefault_{key}"
        if not EAL.does_asset_exist(path):
            file = WORK / f"T_FarCardDefault_{key}.tga"
            _tga(file, colour)
            task = unreal.AssetImportTask()
            task.filename, task.destination_path, task.automated, task.replace_existing, task.save = str(file), SHARED, True, True, False
            unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            tex = unreal.load_asset(path)
            tex.set_editor_properties(dict(srgb=srgb, compression_settings=compression))
            EAL.save_loaded_asset(tex, False)
        out[key] = unreal.load_asset(path)
    return out


def _shared_path(parent, prefix):
    # The version is in the name. A building keeps the copy it was built with until it is refreshed, and nothing
    # has to be swapped under live material instances (consolidating and renaming leaves redirectors behind).
    return f"{SHARED}/{prefix}_{parent.get_name()}_v{CODE_VERSION}"


def _shared_copy(parent, prefix):
    """(new copy to build on, None) or (None, the existing copy when it is already finished)."""
    path = _shared_path(parent, prefix)
    existing = _load(path)
    if existing and EAL.get_metadata_tag(existing, "FarCardCode") == CODE_VERSION:
        return None, existing
    if existing:  # left half made by a run that failed
        EAL.delete_asset(path)
    return EAL.duplicate_asset(parent.get_path_name(), path), None


def _finish_shared(mat, parent, prefix):
    MEL.recompile_material(mat)
    EAL.set_metadata_tag(mat, "FarCardCode", CODE_VERSION)
    EAL.save_loaded_asset(mat, False)
    return mat


def tidy(label):
    """Delete this mesh's material instances that neither its fine-parts mesh nor its card mesh uses any more
    (left over from an earlier build that named or grouped them differently). Returns their names."""
    nm = _context(label)[3]
    used = set()
    for key in ("fine", "card"):
        mesh = _load(nm[key])
        if mesh:
            used.update(m.material_interface.get_name() for m in mesh.static_materials if m.material_interface)
    gone = []
    for path in EAL.list_assets(nm["folder"], False, False):
        name = path.split("/")[-1].split(".")[0]
        if name.startswith(f"MI_{nm['name']}_F") and name not in used and EAL.delete_asset(path.split(".")[0]):
            gone.append(name)
    return gone


def drop_old_shared():
    """Delete shared parents of earlier versions that no building uses any more. Returns their names."""
    registry = unreal.AssetRegistryHelpers.get_asset_registry()
    gone = []
    for data in registry.get_assets_by_path(SHARED, False, True):
        name = str(data.asset_name)
        if not name.startswith(("M_FarFade_", "M_FarCard_")) or name.endswith(f"_v{CODE_VERSION}"):
            continue
        path = f"{SHARED}/{name}"
        if not EAL.find_package_referencers_for_asset(path, False) and EAL.delete_asset(path):
            gone.append(name)
    return gone


def _check_collections(mat, parent):
    used = set()
    for e in MEL.get_material_expressions(mat):
        if isinstance(e, unreal.MaterialExpressionCollectionParameter) and e.get_editor_property("collection"):
            used.add(e.get_editor_property("collection").get_path_name())
    extra = used - {unreal.load_asset(MPC_WEATHER).get_path_name(), unreal.load_asset(MPC_SHARED).get_path_name()}
    if extra:
        raise RuntimeError(f"{parent.get_name()} uses {sorted(extra)}; with MPC_Weather and the shared one that is more than two")


def fade_parent(parent):
    """Copy of a fine part's parent material that fades out, by dithering, where the part is too narrow on screen."""
    mat, current = _shared_copy(parent, "M_FarFade")
    if current:
        return current
    mpc = ensure_min_pixels_param()
    _check_collections(mat, parent)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.5)
    f1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
    fade = _custom(mat, 0, "FarFade", FADE_CODE, {
        "WP": (_expr(mat, unreal.MaterialExpressionWorldPosition, 900, 0), ""),
        "CamPos": (_expr(mat, unreal.MaterialExpressionCameraPositionWS, 900, 120), ""),
        "MinPixels": (_expr(mat, unreal.MaterialExpressionCollectionParameter, 900, 240, collection=mpc, parameter_name=MIN_PIXELS_PARAM), ""),
        "ElementWidthCm": (_expr(mat, unreal.MaterialExpressionScalarParameter, 900, 360, parameter_name="ElementWidthCm", default_value=20.0), ""),
        "PixelScale": (_expr(mat, unreal.MaterialExpressionScalarParameter, 900, 480, parameter_name="PixelScale", default_value=1.0), ""),
        "NearRealCm": (_expr(mat, unreal.MaterialExpressionScalarParameter, 900, 560, parameter_name="NearRealCm", default_value=NEAR_REAL_CM), ""),
    }, f1)
    existing = MEL.get_material_property_input_node(mat, unreal.MaterialProperty.MP_OPACITY_MASK)
    if existing is not None:  # a cut-out material keeps its own mask as well
        both = _custom(mat, 1, "FarFadeAndMask", "return min(Fade, Own);", {
            "Fade": (fade, ""), "Own": (existing, MEL.get_material_property_input_node_output_name(mat, unreal.MaterialProperty.MP_OPACITY_MASK))}, f1)
        fade = both
    reference = 2.0 * math.tan(math.radians(REPORT_VIEW["fov_deg"] / 2.0)) / REPORT_VIEW["width_px"]
    shadow = _custom(mat, 2, "FarFadeShadow", FADE_SHADOW_CODE, {
        "WP": (_expr(mat, unreal.MaterialExpressionWorldPosition, 900, 620), ""),
        "CamPos": (_expr(mat, unreal.MaterialExpressionCameraPositionWS, 900, 740), ""),
        "MinPixels": (_expr(mat, unreal.MaterialExpressionCollectionParameter, 900, 860, collection=mpc, parameter_name=MIN_PIXELS_PARAM), ""),
        "ElementWidthCm": (_expr(mat, unreal.MaterialExpressionScalarParameter, 900, 980, parameter_name="ElementWidthCm", default_value=20.0), ""),
        "PixelScale": (_expr(mat, unreal.MaterialExpressionScalarParameter, 900, 1100, parameter_name="PixelScale", default_value=1.0), ""),
        "ShadowPixelAngle": (_expr(mat, unreal.MaterialExpressionScalarParameter, 900, 1220, parameter_name="ShadowPixelAngle", default_value=reference), ""),
        "NearRealCm": (_expr(mat, unreal.MaterialExpressionScalarParameter, 900, 1340, parameter_name="NearRealCm", default_value=NEAR_REAL_CM), ""),
    }, f1)
    replace = _expr(mat, unreal.MaterialExpressionShadowReplace, 1700, 240)
    MEL.connect_material_expressions(fade, "", replace, "Default")
    MEL.connect_material_expressions(shadow, "", replace, "Shadow")
    if not MEL.connect_material_property(replace, "", unreal.MaterialProperty.MP_OPACITY_MASK):
        raise RuntimeError("opacity mask")
    return _finish_shared(mat, parent, "M_FarFade")


def card_parent(parent):
    """Copy of the wall's parent material with the baked fine parts layered over it."""
    mat, current = _shared_copy(parent, "M_FarCard")
    if current:
        return current
    mpc = ensure_min_pixels_param()
    _check_collections(mat, parent)
    if not mat.get_editor_property("tangent_space_normal"):
        raise RuntimeError(f"{parent.get_name()}: the card layer assumes a tangent-space normal")
    for e in MEL.get_material_expressions(mat):
        if isinstance(e, unreal.MaterialExpressionTextureCoordinate) and e.get_editor_property("coordinate_index") >= CARD_UV["atlas"]:
            raise RuntimeError(f"{parent.get_name()} reads texture-coordinate set {e.get_editor_property('coordinate_index')}, which the card needs")
    weather = unreal.load_asset(MPC_WEATHER)
    defaults = _default_textures()
    mp = unreal.MaterialProperty
    f1, f3, f4 = (unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                  unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    y = [0]

    def make(cls, **props):
        y[0] += 120
        return _expr(mat, cls, 900, y[0], **props)

    # the wall's own outputs; a parent that leaves one unconnected gets the engine's default for it
    fallback = {mp.MP_BASE_COLOR: (0.5, 0.5, 0.5), mp.MP_EMISSIVE_COLOR: (0.0, 0.0, 0.0), mp.MP_ROUGHNESS: 0.5,
                mp.MP_METALLIC: 0.0, mp.MP_SPECULAR: 0.5, mp.MP_NORMAL: (0.0, 0.0, 1.0)}
    wall = {}
    for prop, value in fallback.items():
        node = MEL.get_material_property_input_node(mat, prop)
        if node is not None:
            wall[prop] = (node, MEL.get_material_property_input_node_output_name(mat, prop))
        elif isinstance(value, tuple):
            wall[prop] = (make(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*value, 1.0)), "")
        else:
            wall[prop] = (make(unreal.MaterialExpressionConstant, r=value), "")
    st = unreal.MaterialSamplerType
    tex = {key: make(unreal.MaterialExpressionTextureObjectParameter, parameter_name=f"{key}Tex", texture=defaults[key], sampler_type=sampler)
           for key, sampler in (("Mask", st.SAMPLERTYPE_LINEAR_COLOR), ("BC", st.SAMPLERTYPE_COLOR), ("N", st.SAMPLERTYPE_LINEAR_COLOR),
                                ("ORM", st.SAMPLERTYPE_MASKS), ("E", st.SAMPLERTYPE_COLOR))}

    def vec4(name, value):
        node = make(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(*value))
        app = _expr(mat, unreal.MaterialExpressionAppendVector, 1150, y[0])
        MEL.connect_material_expressions(node, "", app, "A")
        MEL.connect_material_expressions(node, "A", app, "B")
        return app

    rib_colour = make(unreal.MaterialExpressionVectorParameter, parameter_name="RibSideColor", default_value=unreal.LinearColor(0.38, 0.40, 0.39, 1.0))
    rib_rough = make(unreal.MaterialExpressionScalarParameter, parameter_name="RibSideRoughness", default_value=0.34)
    rib_metal = make(unreal.MaterialExpressionScalarParameter, parameter_name="RibSideMetallic", default_value=1.0)
    max_nits = make(unreal.MaterialExpressionScalarParameter, parameter_name="EmissiveMaxNits", default_value=80.0)
    uv_per_cm = make(unreal.MaterialExpressionVectorParameter, parameter_name="UVPerCm", default_value=unreal.LinearColor(0.0001, 0.0001, 0.0, 0.0))
    w = {name: make(unreal.MaterialExpressionCollectionParameter, collection=weather, parameter_name=name)
         for name in ("Wetness", "NightLights", "NightEmissiveScale")}
    layer = _custom(mat, 1, "FarCardLayer", LAYER_CODE, {
        "WP": (make(unreal.MaterialExpressionWorldPosition), ""), "CamPos": (make(unreal.MaterialExpressionCameraPositionWS), ""),
        "MinPixels": (make(unreal.MaterialExpressionCollectionParameter, collection=mpc, parameter_name=MIN_PIXELS_PARAM), ""),
        "UV": (make(unreal.MaterialExpressionTextureCoordinate, coordinate_index=CARD_UV["atlas"]), ""),
        "IslandMin": (make(unreal.MaterialExpressionTextureCoordinate, coordinate_index=CARD_UV["island_min"]), ""),
        "IslandMax": (make(unreal.MaterialExpressionTextureCoordinate, coordinate_index=CARD_UV["island_max"]), ""),
        "RibInfo": (make(unreal.MaterialExpressionTextureCoordinate, coordinate_index=CARD_UV["rib"]), ""),
        "V": (make(unreal.MaterialExpressionCameraVectorWS), ""), "Ng": (make(unreal.MaterialExpressionVertexNormalWS), ""),
        "L": (make(unreal.MaterialExpressionSkyAtmosphereLightDirection), ""),
        "MaskTex": (tex["Mask"], ""), "BCTex": (tex["BC"], ""), "NTex": (tex["N"], ""), "ORMTex": (tex["ORM"], ""), "ETex": (tex["E"], ""),
        "TierWidthCm": (vec4("TierWidthCm", (0, 0, 0, 0)), ""), "TierDepthCm": (vec4("TierDepthCm", (0, 0, 0, 0)), ""),
        "TierPixelScale": (vec4("TierPixelScale", (1, 1, 1, 1)), ""), "TierWetBoost": (vec4("TierWetBoost", (1, 1, 1, 1)), ""),
        "TierSharpen": (vec4("TierSharpen", (0, 0, 0, 0)), ""),
        "UVPerCm": (uv_per_cm, ""), "NightLights": (w["NightLights"], ""), "Wetness": (w["Wetness"], ""),
        "NearRealCm": (make(unreal.MaterialExpressionScalarParameter, parameter_name="NearRealCm", default_value=NEAR_REAL_CM), ""),
        "ShadowPixelAngle": (make(unreal.MaterialExpressionScalarParameter, parameter_name="ShadowPixelAngle",
                                  default_value=2.0 * math.tan(math.radians(REPORT_VIEW["fov_deg"] / 2.0)) / REPORT_VIEW["width_px"]), ""),
    }, f4, extra_outputs=(("BC", f3), ("NLocal", f3), ("ORM", f3), ("E", f3), ("Side", f3), ("Shown", f1), ("Shade", f1)))
    # masked: the card exists only where the layer says so
    shown = (layer, "Shown")
    own_mask = MEL.get_material_property_input_node(mat, mp.MP_OPACITY_MASK)
    if own_mask is not None and mat.get_editor_property("blend_mode") == unreal.BlendMode.BLEND_MASKED:
        both = _custom(mat, 2, "FarCardShownAndMask", "return min(Shown, Own);", {
            "Shown": shown, "Own": (own_mask, MEL.get_material_property_input_node_output_name(mat, mp.MP_OPACITY_MASK))}, f1)
        shown = (both, "")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("opacity_mask_clip_value", 0.5)
    if not MEL.connect_material_property(shown[0], shown[1], mp.MP_OPACITY_MASK):
        raise RuntimeError("opacity mask")

    def to_tangent(out, row, local):
        node, name = layer, out
        if local:
            world = _expr(mat, unreal.MaterialExpressionTransform, 1750, row, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                          transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
            MEL.connect_material_expressions(node, name, world, "")
            node, name = world, ""
        tangent = _expr(mat, unreal.MaterialExpressionTransform, 1950, row, transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
                        transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
        MEL.connect_material_expressions(node, name, tangent, "")
        return tangent

    baked_n, side_n = to_tangent("NLocal", 300, True), to_tangent("Side", 420, False)
    lay = (layer, "")
    outs = {
        mp.MP_BASE_COLOR: _custom(mat, 3, "FarCardBaseColor", "return lerp(lerp(Wall * (1.0 - Shade), RibSide.rgb, Lay.y), BC, Lay.x);",
                                  {"Wall": wall[mp.MP_BASE_COLOR], "RibSide": (rib_colour, ""), "Lay": lay, "BC": (layer, "BC"),
                                   "Shade": (layer, "Shade")}, f3),
        mp.MP_ROUGHNESS: _custom(mat, 4, "FarCardRoughness", "return lerp(lerp(Wall, RibRough, Lay.y), ORM.g, Lay.x);",
                                 {"Wall": wall[mp.MP_ROUGHNESS], "RibRough": (rib_rough, ""), "Lay": lay, "ORM": (layer, "ORM")}, f1),
        mp.MP_METALLIC: _custom(mat, 5, "FarCardMetallic", "return lerp(lerp(Wall, RibMetal, Lay.y), ORM.b, Lay.x);",
                                {"Wall": wall[mp.MP_METALLIC], "RibMetal": (rib_metal, ""), "Lay": lay, "ORM": (layer, "ORM")}, f1),
        mp.MP_SPECULAR: _custom(mat, 6, "FarCardSpecular", "return lerp(lerp(Wall * Lay.z, 0.5, Lay.y), ORM.r, Lay.x);",
                                {"Wall": wall[mp.MP_SPECULAR], "Lay": lay, "ORM": (layer, "ORM")}, f1),
        mp.MP_NORMAL: _custom(mat, 7, "FarCardNormal", "return normalize(lerp(lerp(Wall, SideT, Lay.y), BakedT, Lay.x));",
                              {"Wall": wall[mp.MP_NORMAL], "SideT": (side_n, ""), "BakedT": (baked_n, ""), "Lay": lay}, f3),
        mp.MP_EMISSIVE_COLOR: _custom(mat, 8, "FarCardEmissive",
                                      "float3 lights = E * MaxNits * saturate(NightLights) * NightEmissiveScale * lerp(1.0, Lay.w, saturate(Wetness));\n"
                                      "return Wall * (1.0 - Lay.y) * (1.0 - Lay.x) + lights * Lay.x;",
                                      {"Wall": wall[mp.MP_EMISSIVE_COLOR], "Lay": lay, "E": (layer, "E"), "MaxNits": (max_nits, ""),
                                       "Wetness": (w["Wetness"], ""), "NightLights": (w["NightLights"], ""),
                                       "NightEmissiveScale": (w["NightEmissiveScale"], "")}, f3),
    }
    for prop, node in outs.items():
        if not MEL.connect_material_property(node, "", prop):
            raise RuntimeError(str(prop))
    return _finish_shared(mat, parent, "M_FarCard")


def _instance(folder, name, parent, source):
    """Material instance of `parent` carrying every scalar, vector and texture value `source` resolves to."""
    path = f"{folder}/{name}"
    mi = _load(path) or unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    MEL.clear_all_material_instance_parameters(mi)
    if isinstance(source, unreal.MaterialInstance):
        base = source.get_base_material()
        for pname in MEL.get_scalar_parameter_names(base):
            MEL.set_material_instance_scalar_parameter_value(mi, pname, MEL.get_material_instance_scalar_parameter_value(source, pname))
        for pname in MEL.get_vector_parameter_names(base):
            MEL.set_material_instance_vector_parameter_value(mi, pname, MEL.get_material_instance_vector_parameter_value(source, pname))
        for pname in MEL.get_texture_parameter_names(base):
            value = MEL.get_material_instance_texture_parameter_value(source, pname)
            if value:
                MEL.set_material_instance_texture_parameter_value(mi, pname, value)
    return mi


def _import_textures(nm):
    comp = unreal.TextureCompressionSettings
    spec = {"Mask": ("tga", False, comp.TC_BC7), "BC": ("png", True, comp.TC_DEFAULT), "N": ("png", False, comp.TC_BC7),
            "ORM": ("png", False, comp.TC_MASKS), "E": ("png", True, comp.TC_DEFAULT)}
    tasks = []
    for key, (ext, _, _) in spec.items():
        task = unreal.AssetImportTask()
        task.filename = str(nm["work"] / f"T_{nm['name']}_FC_{key}.{ext}")
        task.destination_path, task.automated, task.replace_existing, task.save = nm["folder"], True, True, False
        tasks.append(task)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    out = {}
    for key, (_, srgb, compression) in spec.items():
        tex = unreal.load_asset(f"{nm['folder']}/T_{nm['name']}_FC_{key}")
        # No normal-to-roughness composite: with 8-bit captured normals it turns mirror glass matte (tried 2026-11-30).
        # never_stream: the streamer sizes a texture from the mesh's first texture-coordinate set, which on a card is
        # the wall's own and says nothing about the atlas. Left to stream, the atlas stays at a low mip and thin
        # lines average away to nothing (seen 2026-12-01: cards drawn, baked layer invisible).
        tex.set_editor_properties(dict(srgb=srgb, compression_settings=compression, address_x=unreal.TextureAddress.TA_CLAMP,
                                       address_y=unreal.TextureAddress.TA_CLAMP, lod_group=unreal.TextureGroup.TEXTUREGROUP_WORLD,
                                       never_stream=True))
        EAL.save_loaded_asset(tex, False)
        out[key] = tex
    return out


def _card_mesh(a, nm, source, material_for):
    """The cards: each carded wall's own triangles, moved out by card_offset. They keep every texture-coordinate
    set the wall has; the atlas position, the island and the rib numbers go into sets 4 to 7.
    material_for(group, slot index) gives the material for a triangle of that wall group and source slot."""
    s = a["settings"]
    dyn, tri, pts, mats, sign = _read(source)
    uvs, mat_fn, edits, q = GS.GeometryScript_UVs, GS.GeometryScript_Materials, GS.GeometryScript_MeshEdits, GS.GeometryScript_MeshQueries
    card = unreal.DynamicMesh()
    mat_fn.enable_material_i_ds(card)
    uvs.set_num_uv_sets(card, 8)
    W, H = a["atlas"]
    keys = []
    for r in a["regions"]:
        n, u, v, o, rect, px = r["n"], r["u"], r["v"], r["origin"], r["rect"], r["px"]
        texel = r["texel_cm"]
        sub = unreal.DynamicMesh()
        got = GS.GeometryScript_MeshDecomposition.get_sub_mesh_from_mesh(dyn, sub, _index_list(r["tids"]))
        if isinstance(got, tuple):  # (target, submesh): take the one that is not the source
            sub = next((x for x in got if isinstance(x, unreal.DynamicMesh) and x != dyn), sub)
        offset = r.get("offset_cm", s["card_offset_cm"])
        GS.GeometryScript_MeshTransforms.translate_mesh(sub, unreal.Vector(*[n[k] * offset for k in range(3)]))
        uvs.set_num_uv_sets(sub, 8)
        t_idx = GS.GeometryScript_List.convert_triangle_list_to_array(_pick(q.get_all_triangle_indices(sub, False), unreal.GeometryScriptTriangleList))
        v_pos = GS.GeometryScript_List.convert_vector_list_to_array(_pick(q.get_all_vertex_positions(sub, False), unreal.GeometryScriptVectorList))
        t_mat = GS.GeometryScript_List.convert_index_list_to_array(_pick(mat_fn.get_all_triangle_material_i_ds(sub), unreal.GeometryScriptIndexList))
        lo = unreal.Vector2D(px[0] / W, px[1] / H)
        hi = unreal.Vector2D((px[0] + px[2]) / W, (px[1] + px[3]) / H)
        rib_k, rib_tier = r["rib_k"], r["rib_tier"]
        if rib_tier >= 0:
            row = a["groups"][r["group"]]["tiers"][rib_tier]
            # Only fins: clearly deeper than wide, and not lights (see SETTINGS["rib_occlusion"]). A square
            # mullion is seen by its front as much as its sides; shading the wall for it greyed whole towers
            # (Guoda 11 x 11 cm, Hangzhou Grand Hotel 9 x 8 cm). This used to be kept off those two only by
            # accident: capture noise read as a faint glow, and anything that glowed was left out.
            if row.get("light_nits", 0.0) > LIT_NITS or row["depth_cm"] < RIB_MIN_DEPTH_RATIO * row["width_cm"]:
                rib_k, rib_tier = 0.0, -1
        # x: rib tier + 1 in the whole part, depth over spacing in the fraction (0 = no ribs). y: this card's texel in cm.
        info = unreal.Vector2D((rib_tier + 1) + min(rib_k, 0.99) if rib_tier >= 0 else 0.0, texel)
        for tid, t in enumerate(t_idx):
            if t.x < 0:
                continue
            corners = []
            for vid in (t.x, t.y, t.z):
                d = (v_pos[vid].x - o[0], v_pos[vid].y - o[1], v_pos[vid].z - o[2])
                uu, vv = _dot(d, u), _dot(d, v)
                # U follows u across the island, V runs down the wall
                corners.append(unreal.Vector2D((px[0] + (uu - rect[0]) / texel) / W, (px[1] + (rect[3] - vv) / texel) / H))
            uvs.set_mesh_triangle_u_vs(sub, CARD_UV["atlas"], tid, unreal.GeometryScriptUVTriangle(*corners))
            uvs.set_mesh_triangle_u_vs(sub, CARD_UV["island_min"], tid, unreal.GeometryScriptUVTriangle(lo, lo, lo))
            uvs.set_mesh_triangle_u_vs(sub, CARD_UV["island_max"], tid, unreal.GeometryScriptUVTriangle(hi, hi, hi))
            uvs.set_mesh_triangle_u_vs(sub, CARD_UV["rib"], tid, unreal.GeometryScriptUVTriangle(info, info, info))
            key = (r["group"], t_mat[tid])
            if key not in keys:
                keys.append(key)
            mat_fn.set_triangle_material_id(sub, tid, keys.index(key))
        edits.append_mesh(card, sub, unreal.Transform())
    asset = _write_mesh(card, nm["card"], [f"FarCard|G{g}|{a['slot_names'][si]}" for g, si in keys],
                        [material_for(g, si) for g, si in keys], False, source)
    EAL.save_loaded_asset(asset, False)
    return asset


def build(label, import_textures=True):
    """Textures, materials and the card mesh, from analysis.json and the atlas files."""
    actor, comp, source, nm = _context(label)
    a = json.loads((nm["work"] / "analysis.json").read_text())
    tex = _import_textures(nm) if import_textures else         {key: unreal.load_asset(f"{nm['folder']}/T_{nm['name']}_FC_{key}") for key in ("Mask", "BC", "N", "ORM", "E")}
    fine = unreal.load_asset(nm["fine"])
    report = {"fade": [], "card": []}
    for i, slot in enumerate(a["fine_slots"]):
        src = unreal.load_asset(slot["source_material"])
        tier = a["groups"][slot["group"]]["tiers"][slot["tier"]]
        mi = _instance(nm["folder"], f"MI_{nm['name']}_FF_{slot['source_slot']}_G{slot['group']}T{slot['tier']}", fade_parent(src.get_base_material()), src)
        MEL.set_material_instance_scalar_parameter_value(mi, "ElementWidthCm", tier["width_cm"])
        MEL.set_material_instance_scalar_parameter_value(mi, "PixelScale", tier["pixel_scale"])
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi, False)
        fine.set_material(i, mi)
        report["fade"].append((slot["name"], tier["width_cm"], tier["pixel_scale"]))
    EAL.save_loaded_asset(fine, False)
    lc = lambda vals: unreal.LinearColor(*vals)
    made = {}

    def material_for(gi, si):
        if (gi, si) in made:
            return made[(gi, si)]
        g = a["groups"][gi]
        wall = unreal.load_asset(a["slot_materials"][si])
        mi = _instance(nm["folder"], f"MI_{nm['name']}_FC_G{gi}_{a['slot_names'][si]}", card_parent(wall.get_base_material()), wall)
        rows = g["tiers"]
        MEL.set_material_instance_vector_parameter_value(mi, "TierWidthCm", lc([r["width_cm"] for r in rows]))
        # depth in front of the card, which itself stands card_offset in front of the wall
        MEL.set_material_instance_vector_parameter_value(mi, "TierDepthCm", lc([max(r["depth_cm"] - a["settings"]["card_offset_cm"], 0.0) for r in rows]))
        MEL.set_material_instance_vector_parameter_value(mi, "TierPixelScale", lc([r["pixel_scale"] for r in rows]))
        MEL.set_material_instance_vector_parameter_value(mi, "TierWetBoost", lc([r["wet_boost"] for r in rows]))
        MEL.set_material_instance_vector_parameter_value(mi, "TierSharpen", lc([1.0 if r.get("light_nits", 0.0) > LIT_NITS or a["settings"].get("sharpen_all") else 0.0 for r in rows]))
        MEL.set_material_instance_vector_parameter_value(mi, "UVPerCm", lc([1.0 / a["atlas"][0], 1.0 / a["atlas"][1], 0.0, 0.0]))
        MEL.set_material_instance_scalar_parameter_value(mi, "EmissiveMaxNits", a.get("emissive_max_nits", 80.0))
        # what the sides of this group's ribs look like, as measured from the captures of that tier
        ribs = [r["rib_tier"] for r in a["regions"] if r["group"] == gi and r["rib_tier"] >= 0]
        if ribs:
            row = rows[max(set(ribs), key=ribs.count)]
            if "mean_bc" in row:
                MEL.set_material_instance_vector_parameter_value(mi, "RibSideColor", lc(row["mean_bc"] + [1.0]))
                MEL.set_material_instance_scalar_parameter_value(mi, "RibSideRoughness", row["mean_orm"][1])
                MEL.set_material_instance_scalar_parameter_value(mi, "RibSideMetallic", row["mean_orm"][2])
        for key, texture in tex.items():
            MEL.set_material_instance_texture_parameter_value(mi, f"{key}Tex", texture)
        MEL.update_material_instance(mi)
        EAL.save_loaded_asset(mi, False)
        made[(gi, si)] = mi
        report["card"].append((g["slot"], a["slot_names"][si], [r["width_cm"] for r in rows]))
        return mi

    card = _card_mesh(a, nm, source, material_for)
    # The finished set carries what it was made from; status() compares that with the mesh as it is now.
    EAL.set_metadata_tag(card, "FarCardBuilt", a.get("fingerprint", ""))
    EAL.save_loaded_asset(card, False)
    report["card_triangles"] = card.get_num_triangles(0)
    report["old_instances_removed"] = tidy(label)
    report["old_shared_removed"] = drop_old_shared()
    return report


# ------------------------------------------------------------------ level
def _siblings(label):
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    by = {x.get_actor_label(): x for x in sub.get_all_level_actors()}
    return sub, by.get(label + "_fine"), by.get(label + "_farcard")


def _swap(actor, comp, mesh):
    """Show `mesh` on the actor, keeping its transforms and material overrides (the slots stay the same)."""
    materials = [comp.get_material(i) for i in range(comp.get_num_materials())]
    comp.modify()
    if hasattr(actor, "instances"):
        transforms = [comp.get_instance_transform(i, world_space=True) for i in range(comp.get_instance_count())]
        actor.set_instances(mesh, transforms)
    else:
        transforms = [actor.get_actor_transform()]
        comp.set_static_mesh(mesh)
    for i, m in enumerate(materials):
        comp.set_material(i, m)
    return transforms


def _attach(sub, existing, label, mesh, parent, transforms, cast_shadow, in_ray_tracing):
    field = hasattr(parent, "instances")
    actor = existing or sub.spawn_actor_from_class(unreal.USCPropField if field else unreal.StaticMeshActor,
                                                   parent.get_actor_location(), parent.get_actor_rotation())
    actor.set_actor_label(label)
    actor.set_folder_path(parent.get_folder_path())
    actor.set_editor_property("tags", ["USC.Props", "USC.FarCard"])
    actor.set_editor_property("is_spatially_loaded", parent.get_editor_property("is_spatially_loaded"))
    if field:
        comp = actor.instances
        comp.set_editor_property("override_materials", [])
        actor.set_instances(mesh, transforms)
    else:
        actor.set_actor_transform(transforms[0], False, False)
        comp = actor.static_mesh_component
        comp.set_static_mesh(mesh)
        comp.set_mobility(unreal.ComponentMobility.STATIC)
    comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", cast_shadow)
    if hasattr(unreal, "ShadowCacheInvalidationBehavior"):
        # Not ALWAYS. Which parts cast does depend on where the camera is, so cached shadow pages can be a little
        # stale, but invalidating tens of thousands of non-Nanite triangles every frame overflows the virtual
        # shadow map's non-Nanite queue and whole surfaces flicker black (rain night, 2026-12-01).
        comp.set_editor_property("shadow_cache_invalidation_behavior", unreal.ShadowCacheInvalidationBehavior.AUTO)
    comp.set_editor_property("visible_in_ray_tracing", in_ray_tracing)
    if existing is None:
        rule = unreal.AttachmentRule.KEEP_WORLD
        actor.attach_to_actor(parent, "", rule, rule, rule, False)
    return actor


def place(label):
    actor, comp, source, nm = _context(label)
    sub, fine, card = _siblings(label)
    transforms = _swap(actor, comp, unreal.load_asset(nm["nofine"]))
    # Fine parts: shadows yes; left out of ray tracing so reflections do not show them twice, once real and once baked.
    fine = _attach(sub, fine, label + "_fine", unreal.load_asset(nm["fine"]), actor, transforms, True, False)
    # Card: the wall behind it already casts the shadow.
    card = _attach(sub, card, label + "_farcard", unreal.load_asset(nm["card"]), actor, transforms, False, True)
    ok = unreal.EditorLoadingAndSavingUtils.save_packages([actor.get_package(), fine.get_package(), card.get_package()], True)
    return {"saved": ok, "mesh": _component(actor).static_mesh.get_name(), "copies": len(transforms)}


def revert(label, save=True, keep_actors=False):
    """Put the actor back on its original mesh and remove the two far-card actors. Returns whether there were any.
    keep_actors leaves the two actors in place for replace_after to reuse."""
    actor, comp, source, nm = _context(label)
    sub, fine, card = _siblings(label)
    had = comp.static_mesh != source or fine is not None or card is not None
    if comp.static_mesh != source:
        _swap(actor, comp, source)
    gone = []
    if not keep_actors:
        for extra in (fine, card):
            if extra is not None:
                gone.append(extra.get_package())
                sub.destroy_actor(extra)
    if save and had:
        # the packages of deleted external actors have to be saved too, or the files stay on disk
        unreal.EditorLoadingAndSavingUtils.save_packages([actor.get_package()] + gone, True)
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    return {"had_cards": had, "mesh": _component(actor).static_mesh.get_name()}


# ------------------------------------------------------------------ keeping it current
def status(label):
    """Where this actor stands: state "none" (never built), "stale" (the mesh, its materials or the tool changed
    since) or "current"; and whether the level shows the far-card version."""
    inp = _inputs(label)
    nm, comp = inp["nm"], inp["comp"]
    card = _load(nm["card"])
    built = EAL.get_metadata_tag(card, "FarCardBuilt") if card else ""
    progress = _read_json(nm["work"] / "progress.json")
    if progress.get("fingerprint") == inp["fingerprint"] and progress.get("nothing"):
        state = "nothing to do"
    elif not card:
        state = "none"
    else:
        state = "current" if built == inp["fingerprint"] else "stale"
    sub, fine, far = _siblings(label)
    shown = comp.static_mesh.get_path_name().split(".")[0]
    return dict(state=state, placed=shown == nm["nofine"] and fine is not None and far is not None,
                fingerprint=inp["fingerprint"], built_from=built, mesh=inp["source"].get_name())


async def refresh(call_tool, label, force=False, budget_s=40.0, **overrides):
    """The whole job in one command. One tool call may not last long enough for it, so this does as much as fits
    in budget_s and says where it stopped; call it again until the result has "done": True.

        r = await fc.refresh(call_tool, "props_lm_zhejiang_grand_hotel")

    Does nothing if the far cards are current and placed, unless force=True. Settings given here (see SETTINGS)
    are remembered for this mesh."""
    started = time.monotonic()
    left = lambda: budget_s - (time.monotonic() - started)
    nm = _context(label)[3]
    if overrides:
        kept = _stored_overrides(nm)
        if kept != overrides and _load(nm["nofine"]):
            EAL.set_metadata_tag(unreal.load_asset(nm["nofine"]), "FarCardSettings", json.dumps(overrides, sort_keys=True))
    st = status(label)
    path = nm["work"] / "progress.json"
    progress = _read_json(path)
    if st["state"] == "nothing to do" and not force:
        return dict(done=True, did="nothing: this mesh has no fine parts on walls", **st)
    # A rebuild that was started and not finished leaves the meshes half done (the fine parts without their fading
    # materials) while the card mesh still carries the fingerprint of the last complete build. That is not current.
    unfinished = progress.get("fingerprint") == st["fingerprint"] and not progress.get("built") and not progress.get("nothing")
    if st["state"] == "current" and not force and not unfinished:
        if not st["placed"]:
            place(label)
            return dict(done=True, did="placed", **status(label))
        return dict(done=True, did="nothing: already current", **st)
    restart = force and (progress.get("built") or not progress)
    if restart or progress.get("fingerprint") != st["fingerprint"]:
        if restart:
            for old in (nm["work"] / "caps").glob("*.png"):
                old.unlink()
            path.unlink(missing_ok=True)
        counts = analyze(label, **(overrides or _stored_overrides(nm)))
        if counts.get("note"):
            if st["placed"]:
                revert(label)
            return dict(done=True, did="nothing: this mesh has no fine parts on walls", **counts)
        progress = _read_json(path)
    if not progress.get("baked"):
        got = await bake(call_tool, label, budget_s=max(left() - 4.0, 1.0))
        if got["captured"] < got["total"]:
            return dict(done=False, stage="bake", **got)
        progress["baked"] = True
        path.write_text(json.dumps(progress))
    if not progress.get("atlas"):
        if left() < 4.0:
            return dict(done=False, stage="atlas")
        if await atlas(label, wait_s=left() - 2.0) == "running":
            return dict(done=False, stage="atlas")
        progress["atlas"] = True
        path.write_text(json.dumps(progress))
    if not progress.get("built"):
        # Shared parent materials first, a few per call: each new one takes several seconds to copy and compile,
        # and a building with many materials would otherwise push one call past its limit.
        a = _read_json(nm["work"] / "analysis.json")
        wanted = [("fade", unreal.load_asset(f["source_material"]).get_base_material()) for f in a["fine_slots"]]
        slots = {(r["group"], si) for r in a["regions"] for si in r.get("slots", [])}
        wanted += [("card", unreal.load_asset(a["slot_materials"][si]).get_base_material()) for _, si in sorted(slots)]
        for kind, parent in wanted:
            prefix = "M_FarFade" if kind == "fade" else "M_FarCard"
            made = _load(_shared_path(parent, prefix))
            if made and EAL.get_metadata_tag(made, "FarCardCode") == CODE_VERSION:
                continue
            if left() < 14.0:
                return dict(done=False, stage="materials")
            (fade_parent if kind == "fade" else card_parent)(parent)
        if not progress.get("textures"):  # a call of its own: an 8192 atlas takes a while to import and compress
            if left() < 30.0:
                return dict(done=False, stage="textures")
            _import_textures(nm)
            progress["textures"] = True
            path.write_text(json.dumps(progress))
        if left() < 25.0:  # instances, card mesh and saving
            return dict(done=False, stage="build")
        build(label, import_textures=False)
        place(label)
        progress["built"] = True
        path.write_text(json.dumps(progress))
    return dict(done=True, did="rebuilt", **report(label))


def replace_after(label):
    """For tools that re-place an actor (see landmark_render_parts.refresh): they call
    revert(label, save=False, keep_actors=True) first, do their work on the original mesh, then call this.
    Current far cards go back on; stale ones are taken off for good."""
    st = status(label)
    if st["state"] == "current":
        place(label)
        return "current, placed again"
    revert(label)
    return f"{st['state']}: showing the original mesh; run far_cards.refresh to rebuild"


def verify(label):
    """Check a placed far-card set against its source. Raises on the first thing wrong."""
    actor, comp, source, nm = _context(label)
    st = status(label)
    if st["state"] != "current" or not st["placed"]:
        raise RuntimeError(f"far cards on {label} are {st['state']}, placed={st['placed']}")
    sub, fine_actor, card_actor = _siblings(label)
    nofine, fine, card = (unreal.load_asset(nm[k]) for k in ("nofine", "fine", "card"))
    if nofine.get_num_triangles(0) + fine.get_num_triangles(0) != source.get_num_triangles(0):
        raise RuntimeError(f"body {nofine.get_num_triangles(0)} + fine {fine.get_num_triangles(0)} triangles "
                           f"differ from the source's {source.get_num_triangles(0)} on {label}")
    if fine.has_valid_nanite_data() or card.has_valid_nanite_data():
        raise RuntimeError(f"fine parts and cards must not be Nanite on {label}")

    def poses(owner):
        c = _component(owner)
        if not hasattr(owner, "instances"):
            return [owner.get_actor_transform()]
        return [c.get_instance_transform(i, world_space=True) for i in range(c.get_instance_count())]

    want = [[round(v, 2) for v in t.translation.to_tuple() + t.rotation.to_tuple() + t.scale3d.to_tuple()] for t in poses(actor)]
    for owner, mesh in ((fine_actor, fine), (card_actor, card)):
        if owner.get_attach_parent_actor() != actor or _component(owner).static_mesh != mesh:
            raise RuntimeError(f"{owner.get_actor_label()} is detached or shows the wrong mesh")
        got = [[round(v, 2) for v in t.translation.to_tuple() + t.rotation.to_tuple() + t.scale3d.to_tuple()] for t in poses(owner)]
        if got != want:
            raise RuntimeError(f"{owner.get_actor_label()} is not where {label} is")
    return dict(body_triangles=nofine.get_num_triangles(0), fine_triangles=fine.get_num_triangles(0),
                card_triangles=card.get_num_triangles(0), copies=len(want), fingerprint=st["fingerprint"])


def report(label):
    """What the tool did to this mesh, in numbers: coverage, tiers with the distance each hands over at, and what
    it left alone. Also written to Game/Saved/FarCards/<mesh>/report.json."""
    nm = _context(label)[3]
    a = _read_json(nm["work"] / "analysis.json")
    st = status(label)
    if not a:
        return dict(st, note="no analysis on this machine (Game/Saved is not shared); refresh(force=True) rebuilds it")
    pixel_cm_per_m = 2.0 * math.tan(math.radians(REPORT_VIEW["fov_deg"] / 2.0)) / REPORT_VIEW["width_px"] * 100.0
    tiers = []
    for g in a["groups"]:
        for t in g["tiers"]:
            if t["pieces"]:
                hand_over = t["width_cm"] / (MIN_PIXELS_DEFAULT * t.get("pixel_scale", 1.0) * pixel_cm_per_m)
                tiers.append(dict(wall=g["slot"], width_cm=t["width_cm"], pieces=t["pieces"], hands_over_at_m=round(hand_over),
                                  lit=t.get("light_nits", 0.0) > LIT_NITS))
    c = a["counts"]
    out = dict(state=st["state"], placed=st["placed"], mesh=st["mesh"], walls=c["walls"], walls_with_cards=c["walls_with_cards"],
               fine_pieces=c["fine_pieces"], fine_triangles=c["fine_triangles"], body_triangles=c["body_triangles"],
               atlas=a["atlas"], texel_cm=a["texel_cm"], tiers=tiers,
               thin_parts_left_alone=c["thin_parts_left_alone"], left_alone=a.get("left_alone", [])[:10],
               reference_view=REPORT_VIEW)
    (nm["work"] / "report.json").write_text(json.dumps(out, indent=1))
    return out


# ------------------------------------------------------------------ acceptance
# All three passes run with night lights on: by day the cards darken their base colour to draw the shadows of
# handed-over parts, which is right in the lit picture and would count as an error in a base-colour comparison.
CHECK_PASSES = (("BaseColor", "BaseColor", 1.0), ("Normal", "Normal", 1.0), ("Night", "Unlit", 1.0))
CHECK_AZIMUTHS = (0.0, 45.0, 90.0, 135.0, 180.0, 225.0, 270.0, 315.0)
CHECK_SIZE = 1024
CHECK_FOV = 60.0
CHECK_PITCH = 20.0        # looking down this many degrees, so neighbours hide less
CHECK_PIXELS_WIDE = 2.0   # the widest fine part in view is this many pixels wide


async def check(call_tool, label, budget_s=45.0, restart=False):
    """Automatic acceptance without PIE: up to eight views around the building, each drawn four ways -- real parts
    everywhere, cards everywhere, neither (fine parts faded, cards hidden), and the original (real parts, no card
    actor) -- in base colour, normal and night emissive. To pass, real parts everywhere must equal the original
    exactly, and the cards must bring back a good part of what "neither" loses.

    This catches cards that are missing, misplaced or showing the wrong part of the atlas. It does not judge
    lighting; far_card_shots.py is for that. Takes a couple of calls: repeat until the result has "done": True.
    The verdict comes from Tools/far_card_check.py and is also in Game/Saved/FarCards/<mesh>/check/check.json,
    with check_sheet.jpg to look at."""
    started = time.monotonic()
    actor, comp, source, nm = _context(label)
    st = status(label)
    if not st["placed"]:
        raise RuntimeError(f"{label} does not show its far cards; run refresh first")
    folder = nm["work"] / "check"
    folder.mkdir(parents=True, exist_ok=True)
    meta = _read_json(folder / "views.json")
    if restart or meta.get("fingerprint") != st["fingerprint"]:
        for old in list(folder.glob("*.png")) + list(folder.glob("check*.*")):
            old.unlink()
        meta = {}
    if not meta:
        # Each view looks at the carded walls that face it, from the distance at which the widest fine part there
        # is CHECK_PIXELS_WIDE pixels wide: near enough to resolve what is being compared, whatever the building's
        # size. (From a fixed distance, 4 cm mullions seen at 200 m are single-sample noise in both pictures.)
        analysis = _read_json(nm["work"] / "analysis.json")
        t = comp.get_instance_transform(0, world_space=True) if hasattr(actor, "instances") else actor.get_actor_transform()
        pixel_angle = 2.0 * math.tan(math.radians(CHECK_FOV / 2.0)) / CHECK_SIZE
        views = []
        for az in CHECK_AZIMUTHS:
            d = (math.cos(math.radians(az)), math.sin(math.radians(az)), 0.0)
            total, centre, widest = 0.0, [0.0, 0.0, 0.0], 0.0
            for r in analysis.get("regions", []):
                facing = _dot(r["n"], d)
                if facing < 0.5:
                    continue
                rect = r["rect"]
                weight = facing * facing * (rect[2] - rect[0]) * (rect[3] - rect[1])
                cu, cv = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
                for k in range(3):
                    centre[k] += weight * (r["origin"][k] + r["u"][k] * cu + r["v"][k] * cv)
                total += weight
                widest = max([widest] + [row["width_cm"] for row in analysis["groups"][r["group"]]["tiers"] if row["pieces"]])
            if total <= 0.0 or widest <= 0.0:
                continue
            target = t.transform_location(unreal.Vector(*[c / total for c in centre]))
            out_dir = unreal.MathLibrary.transform_direction(t, unreal.Vector(*d))
            distance = min(max(widest / (CHECK_PIXELS_WIDE * pixel_angle), 3000.0), 20000.0)
            flat = distance * math.cos(math.radians(CHECK_PITCH))
            yaw = math.degrees(math.atan2(out_dir.y, out_dir.x))
            views.append(dict(location=dict(x=target.x + out_dir.x * flat, y=target.y + out_dir.y * flat,
                                            z=target.z + distance * math.sin(math.radians(CHECK_PITCH))),
                              rotation=dict(pitch=-CHECK_PITCH, yaw=yaw + 180.0, roll=0.0), distance_m=round(distance / 100.0)))
        if not views:
            raise RuntimeError(f"{label}: no carded wall to look at; run refresh on this machine first")
        meta = dict(fingerprint=st["fingerprint"], label=label, views=views,
                    distance_m=round(sum(v["distance_m"] for v in views) / len(views)))
        (folder / "views.json").write_text(json.dumps(meta, indent=1))
    # geo: real parts everywhere. card: cards everywhere. none: fine parts faded and cards hidden.
    # orig: real parts and no card actor at all, which is what the building looked like before.
    todo = [(vi, p, tag) for p in CHECK_PASSES for tag in ("geo", "card", "none", "orig") for vi in range(len(meta["views"]))
            if not (folder / f"v{vi}_{p[0]}_{tag}.png").exists()]
    if todo:
        card_comp = _component(_siblings(label)[2])
        # Other buildings' fine parts and cards answer to the same switch and would change between the captures
        # too; a neighbour filling half the view then decides the score. They are hidden for the whole check.
        own = {label + "_fine", label + "_farcard"}
        others = [_component(x) for x in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
                  if x.get_actor_label().endswith(("_fine", "_farcard")) and x.get_actor_label() not in own]
        others = [c for c in others if c and c.is_visible()]
        for c in others:
            c.set_visibility(False, False)
        world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        world_ref = {"refPath": world.get_path_name()}
        lib = unreal.MaterialLibrary
        weather, shared = unreal.load_asset(MPC_WEATHER), unreal.load_asset(MPC_SHARED)
        saved = {str(n): lib.get_scalar_parameter_value(world, weather, n) for n in weather.get_scalar_parameter_names()}
        state = None
        try:
            for vi, (name, mode, night), tag in todo:
                if time.monotonic() - started > budget_s - 6.0:
                    return dict(done=False, stage="capture", left=len(todo))
                if state != (night, tag):
                    # Night lights at the bake's tiny scale: at full scale the 8-bit Unlit capture is white wherever
                    # anything glows at all, and a white part on a white wall cannot be told from no part.
                    for key, value in (("NightLights", night), ("NightEmissiveScale", EMISSIVE_SCALE if night else 1.0),
                                       ("Wetness", 0.0), ("RainIntensity", 0.0)):
                        lib.set_scalar_parameter_value(world, weather, key, value)
                    lib.set_scalar_parameter_value(world, shared, MIN_PIXELS_PARAM, 0.05 if tag in ("geo", "orig") else 50.0)
                    card_comp.set_visibility(tag in ("geo", "card"), False)
                    state = (night, tag)
                    await asyncio.sleep(0.4)
                view = meta["views"][vi]
                camera = dict(location=view["location"], rotation=view["rotation"], projectionMode="Perspective", fOV=CHECK_FOV)
                res = await call_tool("SceneCaptureToolset.SceneCaptureToolset.Capture", world=world_ref, camera=camera, mode=mode,
                                      options={"width": CHECK_SIZE, "height": CHECK_SIZE, "screenPercentage": 1.0, "visualizationSubMode": ""})
                (folder / f"v{vi}_{name}_{tag}.png").write_bytes(base64.b64decode(res["image"]["data"]))
                todo = todo[1:]
        finally:
            for key, value in saved.items():
                lib.set_scalar_parameter_value(world, weather, key, value)
            lib.set_scalar_parameter_value(world, shared, MIN_PIXELS_PARAM, MIN_PIXELS_DEFAULT)
            card_comp.set_visibility(True, False)
            for c in others:
                c.set_visibility(True, False)
    wait = budget_s - (time.monotonic() - started) - 2.0
    if wait < 2.0:
        return dict(done=False, stage="compare")
    if await _run_outside("check:" + nm["name"], "far_card_check.py", [folder], folder / "check.log", wait) == "running":
        return dict(done=False, stage="compare")
    result = _read_json(folder / "check.json")
    if result.get("worst_intrusion", 0.0) > 0.0 and meta.get("retries", 0) < 2:
        # New materials and textures compile in the background and draw as placeholders until done; a check taken
        # in that window sees cards that change the picture. Take the captures again, twice at most.
        for old in list(folder.glob("*.png")) + list(folder.glob("check*.*")):
            old.unlink()
        meta["retries"] = meta.get("retries", 0) + 1
        (folder / "views.json").write_text(json.dumps(meta, indent=1))
        await asyncio.sleep(max(min(budget_s - (time.monotonic() - started) - 1.0, 10.0), 0.0))
        return dict(done=False, stage="retake: the cards changed the picture, which right after a refresh usually means shaders were still compiling")
    return dict(done=True, **result)
