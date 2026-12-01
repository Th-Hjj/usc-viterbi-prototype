"""Far cards: turn the per-card captures of the fine parts into the atlas textures.

    uv run --with pillow --with numpy python Tools/far_card_atlas.py Game/Saved/FarCards/<mesh name>

Tools/unreal/far_cards.py runs this itself (the editor's Python has no numpy). It reads analysis.json and
caps/r###_<pass>.png from the given folder and writes T_<mesh>_FC_Mask.tga and _BC / _N / _ORM / _E.png there,
then adds what it measured (how bright each tier's lights are, how much brighter when wet) to analysis.json.

  Mask  coverage of each tier in R, G, B, A (linear). The card material multiplies each by that tier's fade.
  BC    base colour of the fine parts times their coverage, sRGB
  N     their normal in mesh-local space times coverage, linear, * 0.5 + 0.5
  ORM   R = specular, G = roughness, B = metallic, each times coverage, linear
  E     emissive / emissive_max_nits times coverage, sRGB

Everything but Mask is stored multiplied by coverage, and the material divides by the coverage it reads from
Mask at the same place. That keeps the average right in every mip: a texel half covered by a grey rib reads as
that grey, not as grey mixed with whatever would have filled the empty half.
The capture tool writes display-encoded 8-bit PNGs, so every buffer is decoded from sRGB first.
Mask is a TGA because Unreal's PNG import overwrites the colour of fully transparent pixels ("PNG infill"),
and here alpha is just the fourth tier, zero almost everywhere.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

EMISSIVE_SCALE = 0.001   # must match far_cards.py
BRIGHT_NITS = 20.0       # a tier whose lights average more than this switches a little sooner
BRIGHT_PIXEL_SCALE = 1.35
LIGHT_MIN_STEPS = 2      # a light must raise the 8-bit capture by at least this much (about 0.3 nits)


def to_linear(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def to_srgb(a):
    a = np.clip(a, 0.0, 1.0)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def load(path, linear=True):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0
    return to_linear(a) if linear else a


def box(a, w, h):
    """Box-filter an (H, W, C) array to (h, w, C); the capture is rarely a whole multiple of the island."""
    out = np.empty((h, w, a.shape[2]))
    for ch in range(a.shape[2]):
        out[..., ch] = np.asarray(Image.fromarray(a[..., ch].astype(np.float32), "F").resize((w, h), Image.BOX))
    return out


def flatten_by_rows(e, weight, rows=256):
    """8-bit captures at a tiny emissive scale are steppy. Lights are flat-coloured along a strip, so within each
    band of rows replace every lit pixel by the band's median colour."""
    out = np.zeros_like(e)
    lit = weight[..., 0] > 0.5
    for y in range(0, e.shape[0], rows):
        sel = lit[y:y + rows]
        if sel.any():
            out[y:y + rows][sel] = np.median(e[y:y + rows][sel], axis=0)
    return out


def main(folder):
    folder = Path(folder)
    a = json.loads((folder / "analysis.json").read_text())
    name = Path(a["source"]).name.split(".")[0]
    W, H = a["atlas"]
    # float32: an 8192 x 4096 atlas in float64 would need over 4 GB for these five
    mask = np.zeros((H, W, 4), dtype=np.float32)
    bc, nrm, orm, emi = (np.zeros((H, W, 3), dtype=np.float32) for _ in range(4))
    cap = folder / "caps"
    groups = len(a["groups"])
    dry = np.zeros((groups, 4))
    wet = np.zeros((groups, 4))
    area = np.zeros((groups, 4))
    bc_sum = np.zeros((groups, 4, 3))    # what each tier looks like on average: the card's rib sides use it
    orm_sum = np.zeros((groups, 4, 3))
    for ri, r in enumerate(a["regions"]):
        x, y, w, h = r["px"]
        p = lambda k: cap / f"r{ri:03d}_{k}.png"
        id_a, id_b = load(p("IdA"), False), load(p("IdB"), False)
        m = np.stack([id_a[..., 0] > 0.5, id_a[..., 1] > 0.5, id_a[..., 2] > 0.5, id_b[..., 0] > 0.5], axis=2).astype(float)
        fine = m.max(axis=2, keepdims=True)
        mask[y:y + h, x:x + w] = box(m, w, h)
        base = load(p("BaseColor"))
        srm = np.concatenate([load(p(k))[..., :1] for k in ("Specular", "Roughness", "Metallic")], axis=2)
        bc[y:y + h, x:x + w] = box(base * fine, w, h)
        nrm[y:y + h, x:x + w] = box((load(p("Normal")) * 2.0 - 1.0) * fine, w, h)
        orm[y:y + h, x:x + w] = box(srm * fine, w, h)
        night = load(p("Unlit_n0"))

        def lights(key):
            # Two captures of a part that does not glow can still differ by one 8-bit step in a channel or two.
            # Divided by the tiny emissive scale that is a coloured light of a nit or so, enough to draw unlit
            # window frames as cyan and green lines at night. Only count what clearly rose.
            lit = load(p(key))
            rose = (load(p(key), False) - load(p("Unlit_n0"), False)).max(axis=2, keepdims=True) * 255.0 >= LIGHT_MIN_STEPS - 0.5
            return np.clip(lit - night, 0, None) / EMISSIVE_SCALE * rose

        e_dry = lights("Unlit_s1")
        e_wet = lights("Unlit_w1")
        e = np.zeros_like(e_dry)
        for t in range(4):
            sel = m[..., t:t + 1]
            if sel.any():
                e += flatten_by_rows(e_dry, sel) * sel
                dry[r["group"], t] += float((e_dry.mean(axis=2, keepdims=True) * sel).sum())
                wet[r["group"], t] += float((e_wet.mean(axis=2, keepdims=True) * sel).sum())
                area[r["group"], t] += float(sel.sum())
                bc_sum[r["group"], t] += (base * sel).sum(axis=(0, 1))
                orm_sum[r["group"], t] += (srm * sel).sum(axis=(0, 1))
        emi[y:y + h, x:x + w] = box(e * fine, w, h)
    peak = float(np.percentile(emi, 99.99)) if emi.max() > 0 else 0.0
    max_nits = max(peak, 1.0)
    Image.fromarray((np.clip(mask, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(folder / f"T_{name}_FC_Mask.tga")
    Image.fromarray((to_srgb(bc) * 255 + 0.5).astype(np.uint8)).save(folder / f"T_{name}_FC_BC.png")
    Image.fromarray((np.clip(nrm * 0.5 + 0.5, 0, 1) * 255 + 0.5).astype(np.uint8)).save(folder / f"T_{name}_FC_N.png")
    Image.fromarray((np.clip(orm, 0, 1) * 255 + 0.5).astype(np.uint8)).save(folder / f"T_{name}_FC_ORM.png")
    Image.fromarray((to_srgb(emi / max_nits) * 255 + 0.5).astype(np.uint8)).save(folder / f"T_{name}_FC_E.png")
    a["emissive_max_nits"] = round(max_nits, 2)
    for gi, g in enumerate(a["groups"]):
        for t, row in enumerate(g["tiers"]):
            nits = dry[gi, t] / area[gi, t] if area[gi, t] else 0.0
            row["light_nits"] = round(float(nits), 2)
            if area[gi, t]:
                row["mean_bc"] = [round(float(c), 4) for c in bc_sum[gi, t] / area[gi, t]]
                row["mean_orm"] = [round(float(c), 4) for c in orm_sum[gi, t] / area[gi, t]]
            # base_scale: 1 for bars, more for fields of wider units (set by far_cards.py)
            row["pixel_scale"] = row.get("base_scale", 1.0) * (BRIGHT_PIXEL_SCALE if nits > BRIGHT_NITS else 1.0)
            row["wet_boost"] = round(float(wet[gi, t] / dry[gi, t]), 3) if dry[gi, t] > 1e-6 and nits > 0.5 else 1.0
    (folder / "analysis.json").write_text(json.dumps(a, indent=1))
    print("atlas", W, "x", H, "texel", a["texel_cm"], "cm; coverage per tier",
          [round(float(v), 4) for v in mask.reshape(-1, 4).mean(axis=0)], "; brightest light", round(max_nits, 1), "nits")
    for g in a["groups"]:
        print(" ", g["slot"], [(t["width_cm"], t["light_nits"], t["pixel_scale"], t["wet_boost"]) for t in g["tiers"] if t["pieces"]])


if __name__ == "__main__":
    main(sys.argv[1])
