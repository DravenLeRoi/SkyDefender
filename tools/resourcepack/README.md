# Générateurs du pack SkyDefender

Tout le contenu de `resourcepack/` est régénéré par `python build_pack.py` (ajouter `--zip x.zip` pour un zip de test), puis vérifié par `python check_pack.py`. Les identifiants à utiliser côté plugin sont dans `resourcepack/CONTRAT.md`.

⚠ **`build_pack.py` commence par EFFACER** `resourcepack/assets/`, `pack.mcmeta` et `pack.png`, puis refait tout, sons et musiques compris, et réécrit `lobby_gui.json`, `furniture.json`, `end_gui.json`, `sidebar.json` et `gardiens.json` du plugin. S'il s'arrête en route (FluidSynth absent de `tools/audio/`, images de `maps/skydefender/sortie/carte/` absentes), le pack reste incomplet ; sans jar du client Minecraft, la police de la sidebar manque sans erreur. Ne le lancer que sur demande, après une copie de `resourcepack/`.

Pour une retouche, lancer seul le module concerné : `chat`, `donjons`, `end_menu`, `extras`, `fx_sorts`, `gardiens`, `gen_models`, `lobby_menu`, `lobby_models`, `maraudeur`, `meubles`, `minerais`, `reliques`, `sidebar`. `icons.py`, `hud.py` et `fx.py` ne se lancent pas seuls.

| Fichier | Rôle |
|---|---|
| `build_pack.py` | Assemble le pack : modèles, icônes, définitions d'items, sons, `pack.mcmeta`, `pack.png` |
| `check_pack.py` | Vérifie le JSON, les références entre fichiers, les bornes des modèles Java et les sons |
| `models.py` | Modèles 3D en cubes, chacun avec un matériau (palette du pack) |
| `paint.py` | Peint les textures face par face selon le matériau, rendu logiciel des aperçus |
| `modelkit.py` | `.bbmodel` ↔ modèle Java, positions d'affichage (main, inventaire, sol) |
| `gen_models.py` | Construit les modèles et leurs planches d'aperçu (`resourcepack/apercus/<id>.png`) |
| `blockbench/*.bbmodel` | Créés depuis `models.py` s'ils n'existent pas, puis ils font foi : on les retouche dans Blockbench et on relance le module qui les lit. `--reset` (`gen_models`, `lobby_models`, `gardiens`, `meubles`, `minerais`) RÉÉCRIT les `.bbmodel` du module depuis le code : les retouches Blockbench sont perdues |
| `hud.py` | Polices : `minecraft:custom` (logo, badges, équipes : mêmes caractères que l'enum `Ressources`), `minecraft:anton` (lettres pixel grasses, plus utilisée par le code), `skydefender:hud` (jauge de recharge), `skydefender:gui` (fonds de menus dessinés) |
| `lobby_menu.py` | Menus du lobby et Paramètres : fonds, calques, polices `skydefender:lobby*` ; écrit `src/main/resources/lobby_gui.json` |
| `lobby_models.py` | Objets 3D de la barre du lobby (étendard, engrenage, grimoire) |
| `sidebar.py` | Sidebar et badges d'équipe (police `skydefender:sidebar`) ; écrit `sidebar.json` |
| `chat.py` | Habillage des messages (police `skydefender:chat`, classe Java `Msg`) |
| `end_menu.py` | Écran de fin : tableau des scores, annonce, médailles ; écrit `end_gui.json` |
| `extras.py` | Brouillard de la bordure (fond, voiles, volutes), écran de réapparition et voile du lancement, bandeau « parole à tous », porte du camp d'entraînement |
| `maraudeur.py` | Carte du Maraudeur en HUD (police `skydefender:maraudeur`, shader `core/rendertype_text.vsh`) depuis les fonds de `maps/skydefender/sortie/carte/` ; voir `CONTRAT.md` §15 |
| `sources/` | Images reprises telles quelles : `logo_kearraa.png`, le logo de l'ancien pack (caractère U+E001 de `minecraft:custom`), `teams_kearraa.png`, et `blocs/` (texture de bloc Minecraft) |
| `fx.py` | Effets translucides / animés écrits directement en modèles Java (dôme Protego, cercle d'Episkey, voile du portail, tornade) |
| `fx_sorts.py` | Effets de la refonte des sorts : explosions, aperçus de visée, rafales de Ventus, gâteau de Skyvence |
| `donjons.py` | Barre de vie du gardien du trésor (police `skydefender:boss`) |
| `gardiens.py`, `gardiens_formes.py` | Gardiens des donjons, chefs et compétences, en pièces articulées ; écrit `gardiens.json` |
| `reliques.py` | Reliques de la Mort : Baguette de Sureau, Pierre de Résurrection, Cape d'invisibilité (objet + équipement porté), halo au sol `fx/relic_halo`, sons `relic.*` (fusionnés dans `sounds.json`). Se lance seul : `python reliques.py` |
| `minerais.py` | Minerais spéciaux (textures de `nether_quartz_ore`, `nether_gold_ore`, `ancient_debris` : Pierre de lune, Cristal de Patronus, Éclat de pierre philosophale), objets `ore/*`, six Patronus 3D `patronus/*`, barre de chargement (police `skydefender:loading`), sons `ores.*`. Se lance seul : `python minerais.py` (`--reset` RÉÉCRIT les `.bbmodel` des Patronus : retouches perdues) |
| `meubles.py` | Objets 3D de décoration (202 modèles : 152 meubles, leurs variantes de couleur, leurs états ouvert / éteint et la `cheminette` du château ; plus 12 ensembles prêts à poser) posés par le panel « Objets 3D » du mode édition. Écrit les modèles `furniture/<id>`, leurs définitions d'items et le catalogue `src/main/resources/furniture.json` lu par le plugin. Se lance seul : `python meubles.py` (`--reset` RÉÉCRIT tous les `.bbmodel` : retouches perdues) ; planche d'ensemble `resourcepack/apercus/furniture/catalogue.png` |
| `bb_bridge.py` | Pont vers Blockbench (serveur MCP) : `dump` exporte un modèle (texture + cubes + UV) pour le reconstruire dans Blockbench, `save` remplace `blockbench/<id>.bbmodel` par le projet retouché et relu |
| `icons.py` | Icônes 2D 32×32 dessinées en code (palette `tools/pixelart/palettes/skydefender.hex`) |
| `synth.py` | Briques de synthèse audio (reprises de PartyGames) |
| `gen_sfx.py` | Bruitages des sorts et de l'interface (`python gen_sfx.py spell.accio` pour n'en refaire qu'un ; un nom inconnu refait tout). Lancé seul, il n'écrit que les `.ogg` : ni `sounds.json`, ni les sous-titres |
| `gen_music.py` | Musiques (partition MIDI → FluidSynth + GeneralUser GS → mixage pedalboard) : boucles lobby et combat, jingles début / victoire / défaite. Demande `tools/audio/` (FluidSynth, banque de sons) et les paquets mido, pedalboard. Lancé seul, il n'écrit que les `.ogg` : ni `sounds.json`, ni `durees_musiques.json` |
| `reference_partygames/` | Scripts d'origine de PartyGames, pour mémoire (ne pas lancer) |

Dépendances : Python 3.14, numpy, Pillow, soundfile, mido, pedalboard ; FluidSynth et GeneralUser-GS.sf2 dans `tools/audio/` (hors git) ; jar du client 26.1.x dans `%APPDATA%/.minecraft/versions`, polices Arial de Windows (aperçus), images de `maps/skydefender/sortie/carte/`.
