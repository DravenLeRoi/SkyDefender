#!/usr/bin/env python3
"""
Modèles 3D du pack SkyDefender (baguette...).
  - blockbench/<id>.bbmodel : créé depuis models.py s'il n'existe pas (texture peinte incluse),
    puis il fait foi : on le retouche dans Blockbench et on relance ce script.
  - assets/skydefender/models/item/<id>.json + textures/item/<id>.png (texture animée qui pulse
    pour les modèles dotés de cubes lumineux).
  - resourcepack/apercus/<id>.png : planche d'aperçu (inventaire, main, profil).
Utilisation : python gen_models.py [--reset]   (--reset : réécrit les .bbmodel depuis models.py)
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import modelkit as mk
import models as sm
import paint

PULSE_FRAMES = 8


def build(pack: Path, previews: Path | None = None, reset: bool = False) -> list[str]:
    ids = []
    for mid, spec in sm.MODELS.items():
        bb = mk.bb_path(mid)
        if reset or not bb.exists():
            mk.write_bbmodel(mid, spec, mk.display_for(spec, spec["cubes"]))
        model = mk.load_bbmodel(bb)
        tex_ref = f"{mk.NS}:item/{mid}"
        tex_path = pack / "assets" / mk.NS / "textures" / "item" / f"{mid}.png"
        tex_path.parent.mkdir(parents=True, exist_ok=True)
        # "pulse": False dans la spec : texture fixe, sans l'animation de pulsation des parties lumineuses
        rects = mk.glow_rects(model) if spec.get("pulse", True) else []
        if rects:
            paint.charged_frames(model["texture"], rects, PULSE_FRAMES).save(tex_path)
            # Taille d'une image donnée explicitement : sans elle, le client suppose des images
            # carrées et découpe une texture 256×512 en deux, qui alternent en boucle (clignotement)
            fw, fh = model["texture"].size
            mk.write_json(tex_path.with_suffix(".png.mcmeta"),
                          {"animation": {"frametime": 2, "interpolate": True, "width": fw, "height": fh}})
        else:
            model["texture"].save(tex_path)
            mcmeta = tex_path.with_suffix(".png.mcmeta")
            if mcmeta.exists():
                mcmeta.unlink()
        mk.write_json(pack / "assets" / mk.NS / "models" / "item" / f"{mid}.json", mk.java_model(model, tex_ref))
        if previews is not None:
            preview_sheet(mid, model, previews / f"{mid}.png")
        ids.append(mid)
    return ids


def preview_sheet(mid: str, model: dict, out: Path) -> None:
    """Trois vues : inventaire (rotation gui), trois-quarts, profil."""
    views = [("inventaire", model["display"].get("gui", {}).get("rotation", (12, -18, -45))),
             ("trois-quarts", (20, 35, -30)), ("profil", (0, 0, 0))]
    S = 320
    sheet = Image.new("RGBA", (S * len(views), S + 30), (32, 34, 48, 255))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 16)
    for i, (label, rot) in enumerate(views):
        img = mk.render_model(model, tuple(rot), S - 20)
        sheet.alpha_composite(img, (i * S + 10, 10))
        d.text((i * S + S // 2, S + 12), label, fill=(220, 220, 230), font=font, anchor="mm")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    done = build(root / "resourcepack", root / "resourcepack" / "apercus", "--reset" in sys.argv)
    print("modèles :", ", ".join(done))
