"""
Carte du Maraudeur, fixe en haut a gauche de l'ecran pendant la partie (HUD, aucun objet en main).
Meme principe que la carte du Dungeon Escape de PartyGames (gen_dungeon_minimap.py) :

Le plugin (game/MarauderMap.java) affiche DEUX barres de boss blanches (rendues invisibles par le pack,
voir extras.py). Leur TITRE est une suite de glyphes de la police skydefender:maraudeur, poses au texel
pres par des espaces positifs et negatifs :

  - barre 1 (fond, renvoyee seulement quand elle change) : parchemin rond de la bordure courante (4 tuiles
    de 128 x 128) et chateau ;
  - barre 2 (dessus, renvoyee quand une icone bouge) : autres defenseurs (vus par les seuls defenseurs),
    point dore du Maitre de la Mort (porteur des 3 reliques), fleche du joueur. Le drapeau
    n'est PAS sur la carte (demande de l'utilisateur : on ne doit pas pouvoir le localiser).

Chaque glyphe existe en plusieurs exemplaires, un par hauteur (ascent different) : le plugin choisit
l'exemplaire selon la ligne voulue. Le titre de la barre n est ecrit en y = 3 + 19 n ; le haut d'un
glyphe d'ascent A y tombe en y + 7 - A. Pour le poser a la ligne Y du panneau : A = y_barre + 7 - Y0 - Y.

  - code d'un glyphe : U+F0000 + 512 * sprite + Y (plan 15) ;
  - avance d'un glyphe = largeur + 1 : chaque image porte au besoin un pixel d'alpha 1 (jete par le
    shader) dans sa derniere colonne pour que le client ne la raccourcisse pas ;
  - espaces : U+F800 + k avance de 2^k, U+F810 + k recule de 2^k (k = 0..8).

Fonds : maps/skydefender/sortie/carte/maraudeur_r<200|350|500>_256_icones.png (session map : disque
de parchemin de rayon = bordure, transparent autour, filet d'encre au bord ; emprise = [-R, R-1], nord en
haut = -z, icones des structures deja dessinees). Regenerer avec  python maps/skydefender/generer.py --depuis-cache --carte.
Emprise en blocs de chaque image : EMPRISES ci-dessous (= carte.yml), recopiee dans MarauderMap.java.

Placement : le shader de texte (core/rendertype_text.vsh, vanilla 26.1.2) repere les glyphes de
couleur exacte #FFFEFD et les deplace contre le bord haut gauche de l'ecran, a l'echelle SCREEN_FRACTION
de la hauteur de l'ecran (quelle que soit l'echelle de l'interface).

Doit rester synchrone avec game/MarauderMap.java (SPRITES, tailles, couleur, espaces, emprises).

    python maraudeur.py      (aussi lance par build_pack.py)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "maps" / "skydefender" / "sortie" / "carte"
NS = "skydefender"

# ------------------------------------------------------------------ geometrie (= MarauderMap.java)
P = 256                     # cote du panneau (texels) = image de fond 256 x 256
TILE = P // 2               # le fond est coupe en 4 (une page de police fait 256 x 256)
BORDERS = (200, 350, 500)
#: emprise en blocs de chaque image (min, max inclus), identique en x et en z (carte.yml)
EMPRISES = {200: (-200, 199), 350: (-350, 349), 500: (-500, 499)}
CASTLE, ALLY, ARROW = 15, 9, 15     # cotes des icones (texels)
#: Marge autour du disque (= MarauderMap.java) : au bord de la bordure, l'icone est centree sur le filet du disque et
#: depasse d'une demi-icone. Sans elle, la fleche restait bloquee a une trentaine de blocs du brouillard (2026-12-05).
EDGE = 8
INNER = P - 2 * EDGE        # cote du disque dans le panneau
BAR_Y = (3, 22)             # ligne du titre de la 1re et de la 2e barre de boss
#: Haut du panneau AVANT le shader. Le client refuse un glyphe dont l'ascent depasse la hauteur :
#: avec Y0 >= 29, tous les ascents sont negatifs (le shader replace ensuite la carte).
Y0 = 30
CODE_BASE, STRIDE, SPACE_BASE = 0xF0000, 512, 0xF800
MARK = (255, 254, 253)      # couleur du texte de la carte (reconnue par le shader)
SCREEN_FRACTION = 0.266     # cote de la carte / hauteur de l'ecran (0,38 reduit de 30 %, 2026-11-24)
MARGIN_X, MARGIN_Y = 4, 4   # ecart au bord de l'ecran (pixels d'interface)

#: Ordre des sprites : DOIT suivre les constantes de MarauderMap.java
SPRITES = ([f"fond_{r}_{k}" for r in BORDERS for k in range(4)]
           + ["chateau", "allie_def", "reliques"] + [f"toi_{d}" for d in range(16)])

INK = (53, 40, 27)
GOLD = (250, 205, 60)
GOLD_DARK = (190, 140, 30)
DEF = (6, 124, 255)


# ================================================================== dessins

def background(radius: int) -> Image.Image:
    src = SOURCES / f"maraudeur_r{radius}_256_icones.png"
    if not src.is_file():
        raise SystemExit(f"{src} absent : lancer  python maps/skydefender/generer.py --depuis-cache --carte")
    img = Image.open(src).convert("RGBA")
    if img.size != (INNER, INNER):
        img = img.resize((INNER, INNER), Image.LANCZOS)
    out = Image.new("RGBA", (P, P))
    out.alpha_composite(img, (EDGE, EDGE))
    return out


def _seg_dist(px: float, py: float, a: tuple, b: tuple) -> float:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _inside(px: float, py: float, poly: list) -> bool:
    c = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            c = not c
    return c


def arrow(direction: int) -> Image.Image:
    """Fleche du joueur (doree, cernee d'encre), pointe vers l'ecran selon direction (0 = sud, comme
    le regard vanilla yaw 0 ; sens horaire par pas de 22,5 degres). Nord en haut de la carte."""
    ang = math.radians(direction * 22.5 + 180.0)      # angle a l'ecran, sens horaire depuis le haut
    ca, sa = math.cos(ang), math.sin(ang)
    base = [(0.0, -6.2), (4.6, 5.0), (0.0, 2.4), (-4.6, 5.0)]
    c = ARROW / 2.0
    poly = [(c + x * ca - y * sa, c + x * sa + y * ca) for x, y in base]
    img = Image.new("RGBA", (ARROW, ARROW))
    px = img.load()
    tip = poly[0]
    for y in range(ARROW):
        for x in range(ARROW):
            cx, cy = x + 0.5, y + 0.5
            d = min(_seg_dist(cx, cy, poly[i], poly[(i + 1) % 4]) for i in range(4))
            if _inside(cx, cy, poly):
                near_tip = math.hypot(cx - tip[0], cy - tip[1]) < 4.0
                px[x, y] = (GOLD if near_tip or d > 1.2 else GOLD_DARK) + (255,)
            elif d < 1.05:
                px[x, y] = INK + (255,)
    return img


def dot(color: tuple) -> Image.Image:
    """Coequipier : pastille de la couleur de l'equipe, cernee d'encre, reflet clair."""
    img = Image.new("RGBA", (ALLY, ALLY))
    px = img.load()
    c = ALLY / 2.0
    light = tuple(min(255, v + 110) for v in color)
    for y in range(ALLY):
        for x in range(ALLY):
            d = math.hypot(x + 0.5 - c, y + 0.5 - c)
            if d <= 3.1:
                px[x, y] = (light if (x, y) in ((3, 3), (3, 2), (2, 3)) else color) + (255,)
            elif d <= 4.4:
                px[x, y] = INK + (255,)
    return img


def relics_dot() -> Image.Image:
    """Maitre de la Mort (porteur des 3 reliques) : pastille doree cernee d'encre, eclat blanc
    et symbole des Reliques (triangle, cercle, trait) grave en brun."""
    img = Image.new("RGBA", (ALLY, ALLY))
    px = img.load()
    c = ALLY / 2.0
    for y in range(ALLY):
        for x in range(ALLY):
            d = math.hypot(x + 0.5 - c, y + 0.5 - c)
            if d <= 3.1:
                px[x, y] = GOLD + (255,)
            elif d <= 4.4:
                px[x, y] = INK + (255,)
    for (x, y) in ((4, 2), (3, 4), (5, 4), (3, 5), (4, 5), (5, 5), (4, 3), (4, 4)):
        px[x, y] = GOLD_DARK + (255,)
    px[2, 3] = (255, 250, 220, 255)
    return img


def from_rows(rows: list[str], colors: dict) -> Image.Image:
    img = Image.new("RGBA", (len(rows[0]), len(rows)))
    px = img.load()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in colors:
                px[x, y] = colors[ch] + (255,)
    return img


def castle() -> Image.Image:
    """Chateau de Poudlard : trois tours a toits bleus, porte doree."""
    rows = [
        "...k...k...k...",
        "..kbk.kbk.kbk..",
        ".kbbbkbbbkbbbk.",
        ".kkkkkkkkkkkkk.",
        ".kssk.kssk.kssk",
        ".ksskkkssskkssk",
        ".ksssssssssssk.",
        "kksssskkksssskk",
        "kssslsk.ksslssk",
        "kssssskgksssssk",
        "ksslsskgkslsssk",
        "kssssskgksssssk",
        "kssssskgksssssk",
        "kkkkkkkkkkkkkkk",
        "...............",
    ]
    # corrige la largeur (15) des lignes
    rows = [(r + "." * CASTLE)[:CASTLE] for r in rows]
    return from_rows(rows, {"k": INK, "b": (70, 110, 190), "s": (196, 186, 160), "l": (150, 140, 120),
                            "g": GOLD})


def keep_width(img: Image.Image) -> Image.Image:
    """Pixel d'alpha 1 en haut de la derniere colonne : avance = largeur + 1 pour le client."""
    px = img.load()
    x = img.width - 1
    if px[x, 0][3] == 0:
        px[x, 0] = (0, 0, 0, 1)
    return img


# ================================================================== police

def code(sprite: str, y: int) -> str:
    return chr(CODE_BASE + STRIDE * SPRITES.index(sprite) + y)


def sheet(images: list[Image.Image]) -> Image.Image:
    w, h = images[0].size
    out = Image.new("RGBA", (w * len(images), h))
    for k, im in enumerate(images):
        out.alpha_composite(im, (k * w, 0))
    return out


def icons() -> dict:
    return {"chateau": castle(), "allie_def": dot(DEF), "reliques": relics_dot(),
            **{f"toi_{d}": arrow(d) for d in range(16)}}


def build(pack: Path, previews: Path | None = None) -> list[str]:
    tex_dir = pack / "assets" / NS / "textures" / "font" / "maraudeur"
    tex_dir.mkdir(parents=True, exist_ok=True)
    for old in tex_dir.glob("*.png"):
        old.unlink()
    providers = [{"type": "space", "advances": {
        **{chr(SPACE_BASE + k): 2 ** k for k in range(9)},
        **{chr(SPACE_BASE + 16 + k): -(2 ** k) for k in range(9)}}}]

    def add(file: str, img: Image.Image, names: list[str], ys, bar: int) -> None:
        img.save(tex_dir / f"{file}.png")
        for y in ys:
            providers.append({"type": "bitmap", "file": f"{NS}:font/maraudeur/{file}.png",
                              "height": img.height, "ascent": BAR_Y[bar] + 7 - Y0 - y,
                              "chars": ["".join(code(n, y) for n in names)]})

    # barre 1 : fond de chaque bordure (4 tuiles), chateau
    backs = {}
    for r in BORDERS:
        big = background(r)
        backs[r] = big
        for k in range(4):
            x, y = (k % 2) * TILE, (k // 2) * TILE
            add(f"fond_{r}_{k}", keep_width(big.crop((x, y, x + TILE, y + TILE))), [f"fond_{r}_{k}"], [y], 0)
    ic = icons()
    add("chateau", keep_width(ic["chateau"].copy()), ["chateau"], range(0, P - CASTLE + 1), 0)
    # barre 2 : coequipiers (defenseurs seulement), porteur des trois reliques, fleche du joueur
    add("allies", sheet([keep_width(ic["allie_def"].copy()), keep_width(ic["reliques"].copy())]),
        ["allie_def", "reliques"], range(0, P - ALLY + 1), 1)
    add("toi", sheet([keep_width(ic[f"toi_{d}"].copy()) for d in range(16)]), [f"toi_{d}" for d in range(16)],
        range(0, P - ARROW + 1), 1)

    font = pack / "assets" / NS / "font" / "maraudeur.json"
    font.parent.mkdir(parents=True, exist_ok=True)
    font.write_text(json.dumps({"providers": providers}, ensure_ascii=True, separators=(",", ":")), encoding="utf-8")

    write_shader(pack)
    if previews is not None:
        preview(previews, backs, ic)
    return [f"police {NS}:maraudeur ({len(SPRITES)} sprites)", "shader core/rendertype_text.vsh"]


SHADER_VSH = """#version 330

#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>
#moj_import <minecraft:sample_lightmap.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
in ivec2 UV2;

uniform sampler2D Sampler2;

out float sphericalVertexDistance;
out float cylindricalVertexDistance;
out vec4 vertexColor;
out vec2 texCoord0;

void main() {
    vec4 pos = ModelViewMat * vec4(Position, 1.0);

    // SkyDefender : Carte du Maraudeur (texte de couleur #FFFEFD, titres des barres de boss, centre en
    // haut de l'ecran) deplacee dans le coin haut gauche, a l'echelle de la hauteur de l'ecran (maraudeur.py).
    // Taille au choix du joueur (/sd info), dans le bleu : %(b)d = x1, puis en descendant de 1 : x0,5, x1,5, x0,75,
    // x1,25 (MarauderMap.java).
    ivec3 sdc = ivec3(round(Color.rgb * 255.0));
    if (sdc.r == %(r)d && sdc.g == %(g)d && sdc.b <= %(b)d && sdc.b >= %(b)d - 4) {
        float guiW = 2.0 / ProjMat[0][0];
        float guiH = 2.0 / abs(ProjMat[1][1]);
        float left = floor(guiW * 0.5 + 0.01) - %(half)d.0;
        int sdk = %(b)d - sdc.b;
        float size = sdk == 1 ? 0.5 : (sdk == 2 ? 1.5 : (sdk == 3 ? 0.75 : (sdk == 4 ? 1.25 : 1.0)));
        float s = guiH * %(frac).3f / %(p)d.0 * size;
        pos.x = %(mx)d.0 + (pos.x - left) * s;
        pos.y = %(my)d.0 + (pos.y - %(y0)d.0) * s;
    }
    gl_Position = ProjMat * pos;

    sphericalVertexDistance = fog_spherical_distance(Position);
    cylindricalVertexDistance = fog_cylindrical_distance(Position);
    vertexColor = Color * sample_lightmap(Sampler2, UV2);
    texCoord0 = UV0;
}
"""


def write_shader(pack: Path) -> None:
    out = pack / "assets" / "minecraft" / "shaders" / "core"
    out.mkdir(parents=True, exist_ok=True)
    (out / "rendertype_text.vsh").write_text(SHADER_VSH % {
        "r": MARK[0], "g": MARK[1], "b": MARK[2], "half": (P + 1) // 2, "frac": SCREEN_FRACTION,
        "p": P, "mx": MARGIN_X, "my": MARGIN_Y, "y0": Y0}, encoding="utf-8")


# ================================================================== apercu

def to_px(radius: int, x: float, z: float) -> tuple[float, float]:
    lo, hi = EMPRISES[radius]
    n = hi - lo + 1
    return EDGE + (x - lo) * INNER / n, EDGE + (z - lo) * INNER / n


def place(radius: int, x: float, z: float, size: int) -> tuple[int, int]:
    """Coin haut gauche de l'icone (= MarauderMap.icon) : hors du disque, son centre reste sur le bord."""
    cx, cy = to_px(radius, x, z)
    c, lim = P / 2, INNER / 2
    d = math.hypot(cx - c, cy - c)
    if d > lim:
        cx, cy = c + (cx - c) * lim / d, c + (cy - c) * lim / d
    return (max(0, min(P - size, round(cx - size / 2))), max(0, min(P - size, round(cy - size / 2))))


def preview(out_dir: Path, backs: dict, ic: dict) -> None:
    """Carte telle que composee par le plugin, pour chaque bordure (apercus/maraudeur/r<R>.png)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    sample = [("allie_def", 30, 40), ("allie_def", -70, 15), ("reliques", 150, 60), ("allie_def", 900, -900)]
    tiles = []
    for r in BORDERS:
        img = backs[r].copy()

        def put(name, x, z, size):
            ix, iy = place(r, x, z, size)
            img.alpha_composite(ic[name], (ix, iy))

        put("chateau", 0.5, 0.5, CASTLE)
        for name, x, z in sample:
            put(name, x, z, ALLY)
        put("toi_6", -120, -90, ARROW)
        tiles.append(img.resize((P * 2, P * 2), Image.NEAREST))
        tiles[-1].save(out_dir / f"r{r}.png")
    arrows = sheet([ic[f"toi_{d}"] for d in range(16)])
    arrows.resize((arrows.width * 6, arrows.height * 6), Image.NEAREST).save(out_dir / "fleches.png")
    icons_img = sheet([ic["chateau"], _pad(ic["allie_def"]), _pad(ic["reliques"])])
    icons_img.resize((icons_img.width * 6, icons_img.height * 6), Image.NEAREST).save(out_dir / "icones.png")


def _pad(img: Image.Image) -> Image.Image:
    out = Image.new("RGBA", (CASTLE, CASTLE))
    out.alpha_composite(img, ((CASTLE - img.width) // 2, (CASTLE - img.height) // 2))
    return out


def main() -> int:
    root_pack = ROOT / "resourcepack"
    for line in build(root_pack, root_pack / "apercus" / "maraudeur"):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
