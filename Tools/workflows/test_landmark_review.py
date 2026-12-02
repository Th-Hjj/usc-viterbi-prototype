"""Offline regression for the USC eQuad tiered landmark workflow, queue, and UE receipts."""
import ast
import asyncio
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import landmark_evidence as evidence

REPO = Path(__file__).resolve().parents[2]
EXPECTED_EQUAD_IDS = [
    "lm_biegler_hall",
    "lm_vivian_hall",
    "lm_olin_hall",
    "lm_neely_hedco",
    "lm_tutor_hall",
    "lm_rapp_hall",
    "lm_seeley_mudd",
    "lm_hedco_neurosciences",
    "lm_seaver_science_center",
    "lm_seaver_science_library",
]


def load_batch_defs(workspace: Path | None = None, district: str = "equad", extra_args: dict | None = None) -> dict:
    """Load schemas, queue parsers, and prompt builders from batch_landmarks.py without running the batch loop."""
    source = Path(__file__).with_name("batch_landmarks.py")
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    defs_body = []
    for node in tree.body:
        if isinstance(node, ast.With):
            break
        defs_body.append(node)
    module = ast.Module(body=defs_body, type_ignores=[])
    code = compile(module, str(source), "exec")
    wf_args = {"district": district}
    if extra_args:
        wf_args.update(extra_args)
    env = {"WORKSPACES": [str(workspace or REPO)], "args": wf_args}
    exec(code, env)
    return env


class BatchReview(unittest.TestCase):
    def run_batch(
        self,
        fault=None,
        asset_category="academic_hero",
        priority="P0",
        precreate_manifest=True,
        presets_override=None,
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = Path(__file__).with_name("batch_landmarks.py")
            workflow = compile(source.read_bytes(), str(source), "exec", ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
            aid = "lm_example"
            manifest = {
                "asset_id": aid,
                "export": {"file": "Art/Exports/example.fbx"},
                "ue": {"asset_name": "SM_Example", "content_path": "/Game/USC/Assets/landmarks/lm_example"},
                "source": {"generator": "Tools/blender/make_building.py", "mesh_statistics": {"triangles": 18000}},
            }
            manifest_path = root / f"Art/Source/landmarks/{aid}/asset.json"
            fbx = root / manifest["export"]["file"]
            if precreate_manifest:
                evidence.save_json(manifest_path, manifest)
                fbx.parent.mkdir(parents=True, exist_ok=True)
                fbx.write_bytes(b"FBX" * 5000)

            queue = root / "queue.md"
            queue.write_text(
                f"| 1 | {priority} | `todo` | `lm_example` | example | pending | notes | module | pending |\n",
                encoding="utf-8",
            )
            script = root / "Tools/unreal/setup_example_lookdev.py"
            script.parent.mkdir(parents=True)
            script.write_text("pass")
            (root / "Tools/workflows").mkdir()
            shutil.copyfile(evidence.__file__, root / "Tools/workflows/landmark_evidence.py")

            tier = evidence.TIER_CONTRACTS[priority]
            req_presets = tuple(presets_override) if presets_override else tier["presets"]
            req_views = tier["expected_views"]

            async def director(prompt, schema):
                self.assertIn("in_progress", queue.read_text())
                token = re.search(r"run_id=([0-9a-f]{32})", prompt)[1]
                folder = evidence.review_dir(root, aid, token)
                imported = dict(
                    run_id=token, asset_id=aid,
                    asset="/Game/USC/Assets/landmarks/lm_example/SM_Example.SM_Example",
                    source=manifest["export"]["file"], verts=24, render_sections=2,
                    fbx_sha256=evidence.digest(fbx),
                )
                evidence.save_json(folder / "import.json", imported)
                result = dict(
                    asset_id=aid, fbx_sha256=imported["fbx_sha256"], verts=24, changes_summary="ready",
                    material_script=str(script), in_pie=False, dirty_packages=0, clearance_pass=True,
                    walk_surface_pass=True, identity_brief="USC academic campus lookdev brief",
                    shared_textures=["T_USC_RunningBrick"],
                )
                sheets = {}
                for preset in req_presets:
                    field = evidence.PRESET_RESULT_FIELDS[preset]
                    sheet = folder / (preset + ".jpg")
                    sheet.write_bytes(preset.encode())
                    sheets[preset] = dict(
                        preset=preset, sha256=evidence.digest(sheet),
                        views=[dict(id=str(i), transform={"x": i}, sha256=preset + str(i)) for i in range(req_views)],
                    )
                    result[field] = str(sheet)
                if fault == "duplicate view":
                    sheets["rain_night"]["views"][-1] = sheets["rain_night"]["views"][0]
                if fault == "repeated weather panel":
                    sheets["rain_night"]["views"][0]["sha256"] = sheets["clear_afternoon"]["views"][0]["sha256"]
                walk = dict(district="equad", status="passed", samples=48, failed=0, mode="pedestrian_walk", failures=[])
                capture = dict(
                    asset_id=aid, run_id=token, district="equad",
                    import_digest=evidence.digest(folder / "import.json"),
                    script_digest=evidence.digest(script),
                    presets=list(req_presets), expected_views=req_views,
                    sheets=sheets, ride=walk, walk_surface=walk,
                    collision=dict(
                        asset_id=aid, district="equad", status="passed",
                        offline_clearance_status="fail" if fault == "blocked street" else "pass",
                    ),
                    restored_preset="clear_afternoon", in_pie=False, dirty_packages=[],
                )
                evidence.save_json(folder / "review.json", capture)
                if fault == "old image":
                    result["night_sheet"] = result["day_sheet"]
                if fault == "foreign asset":
                    result["asset_id"] = "lm_other"
                if fault == "invalid mesh":
                    result["verts"] = 0
                if fault == "stale FBX":
                    fbx.write_bytes(b"different")
                return result

            async def model():
                if not precreate_manifest:
                    evidence.save_json(manifest_path, manifest)
                    fbx.parent.mkdir(parents=True, exist_ok=True)
                    fbx.write_bytes(b"FBX" * 5000)
                if fault == "over tri budget":
                    m = dict(manifest)
                    m["source"] = {"generator": "Tools/blender/make_building.py", "mesh_statistics": {"triangles": 99999}}
                    evidence.save_json(manifest_path, m)
                out = dict(
                    asset_id=aid, asset_category=asset_category,
                    manifest_path=f"Art/Source/landmarks/{aid}/asset.json",
                    clearance_pass=True, clearance_summary="pass",
                    fbx_path=str(fbx), facade_module="Tools/blender/example_facade.py",
                    openings_and_slots="slots", summary="model",
                )
                if not precreate_manifest:
                    out["placement"] = {
                        "replaces_buildings": ["bld.equad.example"],
                        "anchor_xy": [10.0, -5.0],
                        "heading_deg": 118.13,
                        "clearance_pads_local": [[-2.0, 2.0, -6.0, -4.0]],
                    }
                return out

            async def critic():
                return dict(approved=fault != "critic", failed_red_lines=[], issues=[], must_fix_actions=[])

            def agent(*args, role, **kwargs):
                if "Modeling" in role:
                    return model()
                return critic() if args else director

            async def pipeline(items, fn):
                return [await fn(i) for i in items]

            wf_args = {
                "queue_path": "queue.md", "asset_ids": [aid, aid],
                "enable_critic": True, "max_rework": 0,
            }
            if presets_override is not None:
                wf_args["presets"] = list(presets_override)

            env = dict(
                WORKSPACES=[str(root)], args=wf_args,
                phase=lambda _: None, log=lambda _: None,
                agent=agent, pipeline=pipeline, print=lambda *_: None,
            )
            with patch("subprocess.run") as subproc:
                subproc.return_value.returncode = 0
                if fault:
                    with self.assertRaises((RuntimeError, ValueError)):
                        asyncio.run(eval(workflow, env))
                    if fault != "over tri budget":
                        self.assertIn("in_progress", queue.read_text())
                else:
                    asyncio.run(eval(workflow, env))
                    self.assertIn("needs_review", queue.read_text())
                    if not precreate_manifest:
                        lm_file = root / "Data/City/normalized/equad/landmarks.json"
                        self.assertTrue(lm_file.is_file())
                        lm_data = json.loads(lm_file.read_text(encoding="utf-8"))
                        self.assertIn(aid, lm_data["kinds"])
                        self.assertEqual(lm_data["kinds"][aid]["clearance_pads_local"], [[-2.0, 2.0, -6.0, -4.0]])

    def test_handoffs(self):
        for fault in (None, "old image", "duplicate view", "repeated weather panel", "foreign asset",
                      "invalid mesh", "stale FBX", "blocked street", "critic"):
            with self.subTest(fault=fault):
                self.run_batch(fault)

    def test_usc_tiered_p0_p1_p2_and_zero_manifest_onboarding(self):
        # P0: 8 views x (clear_afternoon + dusk + rain_night)
        self.run_batch(fault=None, asset_category="academic_hero", priority="P0")
        # P1 midground: 6 views x (clear_afternoon + rain_night)
        self.run_batch(fault=None, asset_category="academic_midground", priority="P1")
        # P2 background: 4 views x (clear_afternoon + rain_night), and enforces <= 25k tri budget!
        self.run_batch(fault=None, asset_category="academic_background", priority="P2")
        self.run_batch(fault="over tri budget", asset_category="academic_background", priority="P2")
        # Brand-new USC building starting WITHOUT asset.json -> Relay 1 scaffolds, Phase 1.5 registers landmarks.json!
        self.run_batch(fault=None, asset_category="academic_hero", priority="P0", precreate_manifest=False)

    def test_usc_prompts_zero_hangzhou_leftovers(self):
        defs = load_batch_defs()
        enum_vals = defs["MODELING_SCHEMA"]["properties"]["asset_category"]["enum"]
        for cat in ("academic_hero", "academic_midground", "academic_background", "plaza_structure"):
            self.assertIn(cat, enum_vals)
        self.assertIn("walk_surface_pass", defs["LOOKDEV_SCHEMA"]["required"])
        self.assertNotIn("ride_surface_pass", defs["LOOKDEV_SCHEMA"]["required"])

        sample_item = {
            "asset_id": "lm_vivian_hall",
            "priority": "P0",
            "name": "Vivian Hall of Engineering",
            "clearance_status": "pending",
            "notes": "8层架空柱廊",
            "tier": defs["tier_for"]("P0"),
            "meta": {
                "manifest_rel": "Art/Source/landmarks/lm_vivian_hall/asset.json",
                "generator": "Tools/blender/make_building.py",
                "exists": False,
            },
        }
        p1 = defs["make_modeling_prompt"](sample_item)
        self.assertIn("Data/City/raw/research/equad_2026-11/", p1)
        self.assertIn("Tools/blender/biegler_hall_facade.py", p1)
        self.assertIn("def build_asset(mesh, asset):", p1)
        self.assertIn("landmarks.json", p1)
        self.assertNotIn("equad_tower_facades.py", p1)

        sample_modeling = {
            "asset_id": "lm_vivian_hall",
            "asset_category": "academic_hero",
            "facade_module": "Tools/blender/vivian_hall_facade.py",
            "fbx_path": "Art/Exports/landmarks/lm_vivian_hall/lm_vivian_hall.fbx",
            "clearance_summary": "pass",
            "openings_and_slots": "precast + brick + breezeway",
            "summary": "ok",
        }
        p2 = defs["make_lookdev_prompt"](sample_item, sample_modeling, refresh_blockout=True)
        self.assertIn("Tools/unreal/setup_biegler_hall_lookdev.py", p2)
        self.assertIn("Tools/unreal/make_usc_arch_textures.py", p2)
        self.assertIn("/Game/USC/Materials/Arch/SharedTextures/", p2)
        self.assertIn("Tools/unreal/check_walk_surface.py", p2)
        self.assertIn("8010", p2)
        self.assertIn("`dusk`", p2)
        self.assertIn("blk_equad", p2)
        self.assertNotIn("setup_zhejiang_grand_hotel_lookdev.py", p2)
        self.assertNotIn("check_ride_surface.py", p2)

        # P2 background prompt explicitly forbids translucent foyers & enforces 4 sightline views
        p2_item = dict(sample_item, asset_id="lm_seeley_mudd", priority="P2", tier=defs["tier_for"]("P2"))
        p1_bg = defs["make_modeling_prompt"](p2_item)
        self.assertIn("25,000", p1_bg)
        self.assertIn("严禁建透明大堂", p1_bg)
        p2_bg = defs["make_lookdev_prompt"](p2_item, sample_modeling)
        self.assertIn("4 个 eQuad 广场远眺", p2_bg)

    def test_equad_queue_parses_cleanly_without_preexisting_manifests(self):
        queue_path = REPO / "Docs/buildings/equad-landmark-queue.md"
        self.assertTrue(queue_path.is_file(), f"Missing official queue: {queue_path}")

        defs = load_batch_defs()
        rows = defs["parse_queue_rows"](queue_path)
        self.assertEqual([r["order"] for r in rows], list(range(1, 11)))
        self.assertEqual([r["asset_id"] for r in rows], EXPECTED_EQUAD_IDS)
        self.assertTrue(all(r["status"] in ("todo", "in_progress", "needs_review", "done") for r in rows))

        # Every numbered markdown table row must split into 11 pipe-separated segments for update_row()
        numbered_lines = [
            line for line in queue_path.read_text(encoding="utf-8").splitlines()
            if line.startswith("|") and line.strip().strip("|").split("|")[0].strip().isdigit()
        ]
        self.assertEqual(len(numbered_lines), 10)
        for line in numbered_lines:
            self.assertEqual(len(line.split("|")), 11, f"Malformed 9-column row: {line}")

        # Must resolve cleanly even for brand-new todo buildings without asset.json yet!
        picked = defs["parse_queue_todos"](queue_path, count=2, explicit_ids=[])
        self.assertEqual(len(picked), 2)
        self.assertEqual(picked[0]["asset_id"], "lm_vivian_hall")
        self.assertFalse(picked[0]["meta"]["exists"])
        self.assertEqual(picked[0]["tier"]["expected_views"], 8)
        self.assertEqual(picked[0]["tier"]["presets"], ("clear_afternoon", "dusk", "rain_night"))

        p2_pick = defs["parse_queue_todos"](queue_path, count=1, explicit_ids=["lm_seeley_mudd"])
        self.assertEqual(p2_pick[0]["tier"]["expected_views"], 4)
        self.assertEqual(p2_pick[0]["tier"]["tri_limit"], 25_000)

    def test_walk_surface_and_capture_surface_resolution(self):
        tools_unreal = str(REPO / "Tools/unreal")
        if tools_unreal not in sys.path:
            sys.path.insert(0, tools_unreal)
        import capture_landmark_review as cap_mod
        import check_walk_surface as walk_mod

        self.assertEqual(cap_mod._surface_check_script(REPO).name, "check_walk_surface.py")
        self.assertEqual(len(walk_mod.EQUAD_WALK_LOOP), 24)
        self.assertEqual(len({p[2] for p in walk_mod.EQUAD_WALK_LOOP}), 24)

        class FakeVector:
            def __init__(self, x, y, z):
                self.x, self.y, self.z = float(x), float(y), float(z)

        class FakeActor:
            def __init__(self, label):
                self._label = label

            def get_actor_label(self):
                return self._label

        class FakePrimitiveComponent:
            pass

        class FakeHit:
            def __init__(self, vec, actor):
                self._t = (True, False, 0.5, 120.0, vec, vec, FakeVector(0, 0, 1), FakeVector(0, 0, 1), None, actor, None)

            def to_tuple(self):
                return self._t

        fake_unreal = types.ModuleType("unreal")
        fake_unreal.Vector = FakeVector
        fake_unreal.Actor = FakeActor
        fake_unreal.PrimitiveComponent = FakePrimitiveComponent
        fake_unreal.UnrealEditorSubsystem = object
        fake_unreal.EditorActorSubsystem = object
        fake_unreal.TraceTypeQuery = types.SimpleNamespace(TRACE_TYPE_QUERY1=1)
        fake_unreal.DrawDebugTrace = types.SimpleNamespace(NONE=0)
        blk_actor = FakeActor("blk_equad")

        class FakeSub:
            def get_game_world(self):
                return None

            def get_editor_world(self):
                return object()

            def get_all_level_actors(self):
                return [blk_actor]

        fake_unreal.get_editor_subsystem = lambda _: FakeSub()
        fake_unreal.SystemLibrary = types.SimpleNamespace(
            line_trace_single=lambda world, start, end, *a: FakeHit(FakeVector(start.x, start.y, 0.0), blk_actor),
            sphere_trace_single=lambda world, start, end, radius, *a: None,
        )

        with tempfile.TemporaryDirectory() as tmp:
            orig_unreal = walk_mod.unreal
            orig_report = walk_mod.REPORT
            try:
                walk_mod.unreal = fake_unreal
                walk_mod.REPORT = Path(tmp) / "R-walk-surface.json"
                res = walk_mod.main(district="equad")
                self.assertEqual(res["district"], "equad")
                self.assertEqual(res["status"], "passed")
                self.assertEqual(res["samples"], 48)
                self.assertEqual(res["failed"], 0)
                self.assertEqual(res["mode"], "pedestrian_walk")
                self.assertTrue(walk_mod.REPORT.is_file())

                wall_actor = FakeActor("props_lm_biegler_hall")
                fake_unreal.SystemLibrary.sphere_trace_single = (
                    lambda world, start, end, radius, *a: FakeHit(start, wall_actor) if abs(start.x - (-4733.0)) < 1.0 else None
                )
                fail_res = walk_mod.main(district="equad")
                self.assertEqual(fail_res["status"], "failed")
                self.assertEqual(fail_res["failed"], 1)
                self.assertEqual(fail_res["failures"][0]["hit_actor"], "props_lm_biegler_hall")
            finally:
                walk_mod.unreal = orig_unreal
                walk_mod.REPORT = orig_report


if __name__ == "__main__":
    unittest.main()
