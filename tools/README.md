# Outils SkyDefender (repris de PartyGames le 2026-11-21)

| Dossier | Rôle |
|---|---|
| `../maps/` | Génération de maps en Python : `schemlib.py` (schematics WorldEdit .schem), `shapes.py` (formes 3D, bruit), `render.py` (aperçus iso/dessus aux vraies couleurs), `check_rules.py` (règles Minecraft : gravité, liquides, feu…), `schem2template.py` / `template2schem.py`, `viewer3d.py`. La carte SkyDefender, elle, est écrite par `../maps/skydefender/generer.py`. Doc et règles : `../maps/MAPS_partygames.md` (les sections propres aux jeux PartyGames sont des exemples). |
| `resourcepack/` | Générateurs du pack de ressources (README dedans ; ⚠ `build_pack.py` efface d'abord tout le pack). |
| `bots/` | Joueurs simulés : parties complètes sur un serveur de test local (README dedans). |
| `wiki_page.py` | `wiki/*.md` → `site/index.html` (en local ; republier demande l'accord de l'utilisateur). |
| `deploy_serveur.sh` | Mise en ligne du jar (adresse dans `deploy_serveur.env`, hors git). **Seulement avec l'accord de l'utilisateur, à chaque fois.** |
| `pixelart/` | `pixelize.py` : image générée par IA → texture pixel art 16/32/64 px avec palette imposée (README dedans). Palette du projet : `palettes/skydefender.hex`. |
| `resourcepack/reference_partygames/` | Bibliothèque de référence du pack PartyGames : modèles 3D en code peints par matériau (`smash_models.py`, `smash_paint.py` avec `render()` pour les aperçus, `gen_smash.py`, `smash_menu.py`), modèles animés Blockbench → ItemDisplay (`bbanim.py`), musiques et bruitages synthétisés (`gen_music.py`, `gen_sfx.py`), assemblage du pack (`build_pack.py`). À adapter, pas à lancer tel quel (imports PartyGames). |
| `audio/` | FluidSynth + banque GeneralUser-GS pour rendre de la musique (binaires ignorés par git). |
| `pilotage/` | Pilotage du client Minecraft (captures, commandes). **Seulement si l'utilisateur le demande** dans la conversation. |

Blockbench : serveur MCP `blockbench` déclaré dans `../.mcp.json` (http://localhost:3000/bb-mcp) — Blockbench doit être ouvert avec le plugin MCP actif.
Serveur de dev : `C:\Jeux\MC Servers\Dev 26.1.2` (Paper 26.1.2).
Python 3.14 avec numpy et Pillow ; soundfile, mido et pedalboard pour les sons et les musiques.
