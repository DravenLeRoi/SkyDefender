# Pixelisation des textures (IA → Minecraft)

`pixelize.py` convertit une image générée par IA en texture pixel art propre :
détourage, recadrage, réduction à 16/32/64 px, palette imposée, nettoyage, contour.

Dépendances : Python 3.10+, `pip install pillow numpy`.

## Utilisation

```bash
# Une image -> 16×16 avec la palette du serveur, contour auto, aperçu agrandi
python pixelize.py concept.png -o out/ --size 16 --preview

# Tout un dossier en 32×32
python pixelize.py concepts/ -o out/ --size 32 --preview

# Palette extraite de l'image (8 couleurs), sans contour, détails fins conservés
python pixelize.py concept.png -o out/ --palette auto:8 --outline none --sampling mean
```

| Option | Rôle |
|---|---|
| `--size` | 16, 32, 64… (puissance de 2) |
| `--palette` | fichier `.hex` (défaut : `palettes/skydefender.hex`) ou `auto:N` |
| `--bg` | `auto` (alpha ou fond uni détecté), `none`, ou `#rrggbb` à retirer |
| `--tolerance` | sensibilité du détourage (0.08 par défaut ; monter si le fond reste, baisser si le sujet est rongé) |
| `--sampling` | `mode` = couleur dominante, très net ; `mean` = moyenne, garde les traits fins |
| `--alpha-threshold` | couverture mini d'une cellule pour être opaque (0.5) |
| `--outline` | `auto` (teinte assombrie), `none`, ou `#rrggbb` |
| `--margin` | marge en pixels finaux (défaut : 1 s'il y a un contour, sinon 0) |
| `--no-cleanup` | désactive tout le nettoyage : suppression des pixels orphelins/isolés et comblement des trous |
| `--preview` | écrit un aperçu agrandi sur damier dans `out/_preview/` (×16, réglable avec `--preview-scale`) |

## Bien générer l'image source

Pour que le script donne un bon résultat, demander à l'IA :

- **un seul objet, centré, vue de face ou 3/4**, qui remplit le cadre ;
- **fond uni** (blanc ou couleur franche absente de l'objet), **sans ombre portée** ni sol ;
- **formes simples et lisibles**, peu de détails fins, aplats de couleur, éclairage venant d'en haut à gauche ;
- style « icône de jeu vidéo, cel shading, contours nets ».

Exemple : *« Icône de jeu vidéo : une corde à sauter avec poignées rouges, vue de face, centrée, aplats de couleurs vives, cel shading, contours nets, fond blanc uni, sans ombre portée »*.

## Palette

`palettes/skydefender.hex` : une couleur par ligne (`rrggbb`, commentaires après `;`). C'est la palette du pack.
Les générateurs de `tools/resourcepack` ont leurs propres couleurs, recopiées de ce fichier : le modifier ne change
que les images passées par `pixelize.py`. (`palettes/partygames.hex` est la palette de l'autre projet.)

## Retouche finale

Le script vise 80 % du travail. Une retouche à la main (Aseprite, LibreSprite, Pixelorama ou Blockbench)
reste utile sur les icônes importantes : reflet, détail à 1 pixel, lisibilité.
