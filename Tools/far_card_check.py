"""Far cards: compare the "real parts everywhere" and "cards everywhere" captures of one building.

    uv run --with pillow --with numpy python Tools/far_card_check.py Game/Saved/FarCards/<mesh name>/check

Tools/unreal/far_cards.py check() takes the captures (v<view>_<pass>_geo.png and ..._card.png) and runs this.
It writes check.json (numbers and a verdict per view) and check_sheet.jpg (real | cards | difference).

How they are compared. A card is a flat picture of parts that stand off the wall, so single pixels never match
along the edges of a rib; what must match is what a distant viewer sees. The images are therefore averaged over
8 x 8 pixel blocks first. Each view is captured three ways: geo (real parts), card (cards), none (neither).
  loss      how much "none" differs from "geo": what disappears when the fine parts fade with nothing in their place
  residual  how much "card" differs from "geo"
  ratio     residual / loss. 0 is a perfect stand-in, 1 is no better than having no card at all.
There is a fourth capture, orig: real parts with the card actor hidden, which is the building as it was before.
"geo" must equal it: with real parts everywhere the cards may not change the picture at all. intrusion is the
share of blocks where they differ, and more than INTRUSION_MAX in any pass of any view fails. This is what
catches a card that redraws the wall wrongly, covers something, or stands where there is no wall.

Base colour and night emissive decide the rest: the average ratio of each must be under RATIO_MEAN, and no
more than OVER_SHARE of the counted views may be over RATIO_VIEW. The normal pass is reported but does not
decide, because a flat picture of ribs can never have their side-facing normals. Views in which "none" hardly
differs from "geo" are not counted; if nothing counts at all, only intrusion decides and the result says so.

The views are taken from the distance at which the widest fine part is two pixels wide (far_cards.check), with
night lights at the bake's tiny emissive scale. Numbers measured this way are in the plan doc; a build with its
cards hidden is 1.0 by construction. This catches cards that are missing, misplaced, hidden or showing the wrong
part of the atlas, and nothing subtler. Lighting is not judged here.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

BLOCK = 8
FLOOR = 6.0          # block differences under this (of 255) are capture noise
RATIO_VIEW = 0.9
RATIO_MEAN = 0.8
PASSES = ("BaseColor", "Normal", "Night")
DECIDING = ("BaseColor", "Night")
OVER_SHARE = 0.25    # this share of the counted views may be over RATIO_VIEW: a view that happens to see the
                     # carded wall edge-on, where a flat picture cannot match, is not a defect
INTRUDES = 12.0      # a block of "geo" this far (of 255) from "orig" has been changed by the card actor
INTRUSION_MAX = 0.002


def blocks(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
    h, w = a.shape[0] // BLOCK * BLOCK, a.shape[1] // BLOCK * BLOCK
    return a[:h, :w].reshape(h // BLOCK, BLOCK, w // BLOCK, BLOCK, 3).mean(axis=(1, 3))


def main(folder):
    folder = Path(folder)
    meta = json.loads((folder / "views.json").read_text())
    views, rows = [], []
    ratios = {name: [] for name in PASSES}
    faded = False  # did hiding the fine parts change any picture at all
    for vi in range(len(meta["views"])):
        entry = dict(view=vi, passes={})
        tiles = []
        for name in PASSES:
            geo, card, none = (folder / f"v{vi}_{name}_{tag}.png" for tag in ("geo", "card", "none"))
            g = blocks(geo)
            residual_map = np.abs(g - blocks(card)).max(axis=2)
            residual = float(np.clip(residual_map - FLOOR, 0, None).sum())
            raw_loss = np.abs(g - blocks(none)).max(axis=2)
            faded = faded or bool(raw_loss.max() > 1.0)
            loss = float(np.clip(raw_loss - FLOOR, 0, None).sum())
            # a view that hardly sees any fine parts says nothing either way
            counted = loss > 0.0005 * 255.0 * residual_map.size
            ratio = residual / loss if loss > 0 else 0.0
            if counted:
                ratios[name].append(ratio)
            orig = folder / f"v{vi}_{name}_orig.png"
            intrusion = float((np.abs(g - blocks(orig)).max(axis=2) > INTRUDES).mean()) if orig.exists() else 0.0
            entry["passes"][name] = dict(ratio=round(ratio, 3), counted=counted, intrusion=round(intrusion, 4),
                                         ok=intrusion <= INTRUSION_MAX, over=counted and ratio > RATIO_VIEW)
            if name != "Normal":
                big = Image.fromarray(np.clip(residual_map * 4.0, 0, 255).astype(np.uint8)).resize((320, 320), Image.NEAREST).convert("RGB")
                tiles += [Image.open(f).convert("RGB").resize((320, 320), Image.LANCZOS) for f in (geo, card, none)] + [big]
        views.append(entry)
        rows.append(tiles)
    sheet = Image.new("RGB", (320 * len(rows[0]), 320 * len(rows)), (0, 0, 0))
    for j, tiles in enumerate(rows):
        for i, t in enumerate(tiles):
            sheet.paste(t, (i * 320, j * 320))
    sheet.save(folder / "check_sheet.jpg", quality=88)
    means = {name: round(sum(v) / len(v), 3) if v else None for name, v in ratios.items()}
    counted = sum(len(ratios[name]) for name in DECIDING)
    over = {name: sum(1 for v in views if v["passes"][name]["over"]) for name in DECIDING}
    ok = faded and all(p["ok"] for v in views for p in v["passes"].values()) and         all(means[name] is None or means[name] <= RATIO_MEAN for name in DECIDING) and         all(over[name] <= OVER_SHARE * max(len(ratios[name]), 1) for name in DECIDING)
    worst_intrusion = max(p["intrusion"] for v in views for p in v["passes"].values())
    # Nothing counted: the fine parts are too few or too faint to change any view measurably. The cards cannot be
    # judged then, but they did not change the picture either (intrusion is still checked), so this passes with a note.
    note = None if counted else "too little fine detail in view to measure; only intrusion was checked"
    if not faded:
        # "none" identical to "geo" in every view: the fine parts never faded, so nothing was compared at all
        note = "the fine parts did not fade in any view: the build is incomplete or its materials are wrong"
    result = dict(ok=ok, note=note, label=meta.get("label"), distance_m=meta.get("distance_m"), mean_ratio=means, counted=counted,
                  worst_intrusion=worst_intrusion,
                  limits=dict(view=RATIO_VIEW, mean=RATIO_MEAN), views=views, sheet=str(folder / "check_sheet.jpg"),
                  sheet_columns="per view: base colour geo, card, none, residual x4; then night the same")
    (folder / "check.json").write_text(json.dumps(result, indent=1))
    print("far card check:", "PASS" if ok else "FAIL", means, "worst intrusion", worst_intrusion)
    for v in views:
        print(" view", v["view"], {k: p["ratio"] for k, p in v["passes"].items()})


if __name__ == "__main__":
    main(sys.argv[1])
