"""Offline regression for the Antigravity queue and the two UE-produced receipts."""
import ast
import asyncio
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

import landmark_evidence as evidence


class BatchReview(unittest.TestCase):
    def run_batch(self, fault=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = Path(__file__).with_name("batch_landmarks.py")
            workflow = compile(source.read_bytes(), str(source), "exec", ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
            aid = "lm_example"
            manifest = {"asset_id": aid, "export": {"file": "Art/Exports/example.fbx"},
                        "ue": {"asset_name": "SM_Example", "content_path": "/Game/Example"}}
            evidence.save_json(root / f"Art/Source/landmarks/{aid}/asset.json", manifest)
            fbx = root / manifest["export"]["file"]
            fbx.parent.mkdir()
            fbx.write_bytes(b"FBX" * 5000)
            queue = root / "queue.md"
            queue.write_text("| 1 | P0 | `todo` | `lm_example` | example | gap | notes | module | sheets |\n", encoding="utf-8")
            script = root / "Tools/unreal/setup_example_lookdev.py"
            script.parent.mkdir(parents=True)
            script.write_text("pass")
            (root / "Tools/workflows").mkdir()
            shutil.copyfile(evidence.__file__, root / "Tools/workflows/landmark_evidence.py")

            async def director(prompt, schema):
                self.assertIn("in_progress", queue.read_text())
                token = re.search(r"run_id=([0-9a-f]{32})", prompt)[1]
                folder = evidence.review_dir(root, aid, token)
                imported = dict(run_id=token, asset_id=aid, asset="/Game/Example/SM_Example.SM_Example",
                                source=manifest["export"]["file"], verts=24, render_sections=2, fbx_sha256=evidence.digest(fbx))
                evidence.save_json(folder / "import.json", imported)
                result = dict(asset_id=aid, fbx_sha256=imported["fbx_sha256"], verts=24, changes_summary="ready",
                              material_script=str(script), in_pie=False, dirty_packages=0, clearance_pass=True,
                              ride_surface_pass=True, identity_brief="test")
                sheets = {}
                for preset, field in zip(evidence.PRESETS, ("day_sheet", "night_sheet")):
                    sheet = folder / (preset + ".jpg")
                    sheet.write_bytes(preset.encode())
                    sheets[preset] = dict(preset=preset, sha256=evidence.digest(sheet), views=[
                        dict(id=str(i), transform={"x":i}, sha256=preset + str(i)) for i in range(8)])
                    result[field] = str(sheet)
                if fault == "duplicate view":
                    sheets["rain_night"]["views"][7] = sheets["rain_night"]["views"][0]
                if fault == "repeated weather panel":
                    sheets["rain_night"]["views"][0]["sha256"] = sheets["clear_afternoon"]["views"][0]["sha256"]
                capture = dict(asset_id=aid, run_id=token, district="equad", import_digest=evidence.digest(folder/"import.json"),
                               script_digest=evidence.digest(script), sheets=sheets, ride=dict(district="equad", status="passed",
                               samples=10, failed=0), collision=dict(asset_id=aid, district="equad", status="passed",
                               offline_clearance_status="fail" if fault == "blocked street" else "pass"),
                               restored_preset="clear_afternoon", in_pie=False, dirty_packages=[])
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
                return dict(asset_id=aid, asset_category="commercial_tower", clearance_pass=True,
                            clearance_summary="pass", fbx_path=str(fbx), facade_module="example.py",
                            openings_and_slots="slots", summary="model")

            async def critic():
                return dict(approved=fault != "critic", failed_red_lines=[], issues=[], must_fix_actions=[])

            def agent(*args, role, **kwargs):
                if "Modeling" in role:
                    return model()
                return critic() if args else director

            async def pipeline(items, fn):
                return [await fn(i) for i in items]

            env = dict(WORKSPACES=[str(root)], args={"queue_path":"queue.md", "asset_ids":[aid, aid],
                       "enable_critic":True, "max_rework":0}, phase=lambda _:None, log=lambda _:None,
                       agent=agent, pipeline=pipeline, print=lambda *_:None)
            with patch("subprocess.run") as geometry:
                geometry.return_value.returncode = 0
                if fault:
                    with self.assertRaises(RuntimeError):
                        asyncio.run(eval(workflow,env))
                    self.assertIn("in_progress", queue.read_text())
                else:
                    asyncio.run(eval(workflow,env))
                    self.assertIn("needs_review", queue.read_text())

    def test_handoffs(self):
        for fault in (None, "old image", "duplicate view", "repeated weather panel", "foreign asset",
                      "invalid mesh", "stale FBX", "blocked street", "critic"):
            with self.subTest(fault=fault):
                self.run_batch(fault)


if __name__ == "__main__":
    unittest.main()
