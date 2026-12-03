# Fabrication des maps PartyGames

> **Pour la carte SkyDefender** : le point d'entrée est `maps/skydefender/generer.py`, qui écrit directement les fichiers
> de région ; ses règles sont celles de `maps/skydefender/sd_common.py` (`check_world`), avec des feuilles
> `persistent=false` près d'un tronc. Ici, seules les sections « Outils » et « Règles Minecraft » la concernent
> (`check_rules.py` contrôle à 4 blocs ; `schem2template.py` et `template2schem.py` écrivent et lisent dans PartyGames).
> Tout le reste (Corde à sauter, Smash, `map.yml`, Floor, Spleef, Grand Casse, lobby en archipel) vient de l'autre projet.

Les maps sont generees par des scripts Python (Python 3.14, numpy et Pillow disponibles) qui
ecrivent des schematics WorldEdit (`.schem`, Sponge v3) et des apercus PNG.
Serveur de dev : `C:\Jeux\MC Servers\Dev 26.1.2` (Minecraft / Paper 26.1.2, DataVersion 4790).

## Outils (dossier `maps/`)

| Fichier | Role |
|---|---|
| `schemlib.py` | `Schematic(min_corner, size, origin)` : `set/get/is_air/top_y`, `block_entities`, `entities`, `set_biome`, `resized`, `Schematic.load(path)`, `save(path)`. Coordonnees ABSOLUES. |
| `shapes.py` | Formes 3D : `box, ellipsoid, sphere, cylinder, frustum, disc, ring, torus, segment, tube, line, triangle, quad, hang, bezier, catmull_rom, arc_points, spiral, rotate_x/y/z, mirror_x, mix, only_air, Noise, scatter, foundation, top_at`. `pick` = etat de bloc ou fonction `(x, y, z) -> etat ou None`. |
| `render.py` | Apercus : `render_iso(sch, path, angle=0..3, max_size, keep, bg)`, `render_top`, `render_sheet` (2 vues iso + dessus). `bg` : `sky`, `dusk`, `night`, `dark`. Couleurs reelles des textures du jeu. `python maps/render.py x.schem x.png --planche` |
| `blockcolors.py` | Table couleurs/formes des blocs (cache `block_colors.json`, construit depuis le jar client). |
| `schem2template.py` | Schematic -> map de template jouable (monde vide). |
| `template2schem.py` | Map de template -> schematic. |
| `check_rules.py` | Regles Minecraft d'une schematic (lave pres d'inflammables, gravite, feuilles, fonte, fuites de liquide, feu, coraux). `python maps/check_rules.py nom [nom ...]` : tout doit etre a 0. |
| `rope_jump/rope_common.py` | Regles et verifications de la Corde a Sauter, `finish()`. |
| `rope_jump/apercu_corde.py` | Gros plan de chaque arene avec la corde et le totem de son theme (`<map>_corde.png`, `cordes_themes.png`). |
| `smash_bros/smash_common.py` | Regles et verifications du Smash Bros, `finish()`. |

Pour juger une map : ouvrir les PNG produits (outil Read sur l'image), sous plusieurs angles
(`render_iso(..., angle=1)`), en coupe (`keep=lambda x, y, z: z <= 0`), et iterer.

## Regles Minecraft (un monde de jeu n'est jamais "repare")

Tout ce qui est instable finit par casser au premier tick aleatoire ou a la premiere mise a jour :

- **Feuilles** : toujours `xxx_leaves[persistent=true]` (sinon elles disparaissent loin d'un tronc). Pas sur la carte
  SkyDefender : voir en tête.
- **Glace qui fond** : `ice`, `frosted_ice` et les couches de neige fondent pres d'une lumiere >= 12
  (torches, lanternes, glowstone...). Utiliser `packed_ice`, `blue_ice`, `snow_block`.
- **Blocs soumis a la gravite** (`sand`, `red_sand`, `gravel`, `*_concrete_powder`, enclumes,
  `pointed_dripstone`, `scaffolding`) : toujours poses sur un support solide.
- **Liquides** : sources contenues ; une cascade doit etre alimentee par une source et finir dans
  un bassin ; jamais de lave a moins de 3 blocs d'un bloc inflammable (bois, laine, feuilles,
  planches, tapis, foin, bibliotheques...) : ca met le feu.
- **Pas de `fire`** (il se propage) : `campfire[lit=true]`, `soul_campfire`, `magma_block`,
  `shroomlight`, `jack_o_lantern`...
- **Coraux** : morts sans eau. Hors de l'eau, utiliser les variantes `dead_*`.
- **Plantes** : fleurs/herbes sur `grass_block`, `dirt`, `moss_block`, `podzol`... ; petits
  champignons seulement a l'ombre ou sur `mycelium`/`podzol` (sinon blocs de champignon geant) ;
  canne a sucre au bord de l'eau ; cactus sur du sable sans bloc colle ; nenuphars sur l'eau ;
  algues/herbes marines dans l'eau ; lianes contre un bloc ; couches de neige sur un bloc plein.
- **Blocs en deux parties** (portes, lits, grandes fleurs, `tall_grass`) : poser `half=lower` et `half=upper`.
- Hauteur du monde : y de -64 a 319. Lumiere : en mettre beaucoup ; `light[level=15]` est invisible.
- Etats de bloc : uniquement des proprietes valides (ex. `oak_stairs[facing=north,half=bottom]`).

## Corde a Sauter (`rope_jump/`)

Voir l'en-tete de `rope_common.py`. En bref : sol de jeu plein a y=99 dans un disque de
rayon 11 centre en (0.5, 100, 0.5) ; rien au-dessus du sol de jeu dans un rayon de 20 (jusqu'a
`clear_top`) ; anneau de vide (rayon 11 a 20) sans aucun bloc au-dessus de y=96 ; elimination
sous y=98. `finish()` verifie tout et refuse d'ecrire une map invalide. Le decor est libre en
dehors du cylindre de rayon 20. Le joueur reste sur le disque : la map est un decor a 360 degres.

La corde et le totem prennent l'apparence du theme de la map, choisi d'apres son nom
(`JumpRopeTheme.forMap` dans le plugin) : `forge`/`volcan`, `banquise`/`glace`/`polaire`,
`cirque`/`circus`, `celeste`/`paradis` ; tout autre nom garde la corde de magma d'origine.
Une corde de deux couleurs reste visible sur un sol bariole (il y a toujours un troncon qui
contraste) ; verifier avec `apercu_corde.py` et ajouter le theme dans `THEMES` pour une nouvelle map.

## Smash Bros (`smash_bros/`)

Voir l'en-tete de `smash_common.py` : spawns cherches dans le carre x, z de -50 a 50, mort
sous y=70, aucun bloc qui arrete un joueur (ni liquide) a partir de y=69 hors de l'ile de jeu
dans un rayon de 85 blocs (un joueur ejecte s'y rattraperait). `finish()` verifie et refuse une
variante injouable. Passer aussi `check_rules.py` : le decor est colle avec WorldEdit, donc l'eau
mal contenue coule et le gravier sans support tombe.
Les variantes restent en schematic `smash_<map>_<variante>_test.schem` (dossier WorldEdit).

## Réglages de chaque map (`map.yml`)

Les maps d'un jeu sont des dimensions d'un seul template : elles partagent UNE horloge
(`templates/<jeu>/data/minecraft/world_clocks.dat`), donc `/time set` dans une map change toutes
les autres. Les réglages propres à une map sont dans `templates/<jeu>/dimensions/minecraft/<map>/map.yml`,
relu à chaque manche (pas de redémarrage) :

```yaml
time: 12500   # ticks, figé : 0 = lever du soleil, 6000 = midi, 12000 = coucher, 18000 = minuit
```

Dans une arène, le temps est toujours figé (`advance_time` à false). Sans `time`, la map garde
l'heure avec laquelle elle s'est chargée, figée.

**Corde à Sauter** : le même fichier porte aussi le thème et les effets (classe `JumpRopeEffects`) :

```yaml
theme: banquise              # classique, forge, banquise, cirque, celeste : corde, totem, musique, éclats
particules:
  corde: snowflake           # le long des cordes qui tournent
  deploiement: snowflake     # apparition d'un bloc de corde
  totem-montee: snowflake    # montée du totem
  accent: snowflake          # gerbes du totem, joueur touché
  couleur-principale: "#A8D4FF"   # poussière colorée
  couleur-secondaire: "#FFFFFF"
son-totem: block.glass.place
```

Toute clé absente garde la valeur du thème (choisi par `theme`, sinon d'après le nom de la map).
Particules : noms Minecraft SANS données (pas de dust/item/block). Une valeur invalide est signalée
dans la console et ignorée. Nouvelle map = construire le décor + écrire son `map.yml`.
Maps actuelles : `temple_celeste` 700, `banquise` 12500, `cirque` / `forge_volcanique` / `stone` 18000.

## The Floor is Water (`floor/`)

La tour est assemblée par le plugin à chaque manche (`FloorTower`) : un hall, des étages tirés
au hasard (faciles en bas, durs en haut, tournés au hasard), puis le sommet. Le contrat entre
étages (paliers d'angle, zones d'approche) et les règles de saut sont dans l'en-tête de
`floor/floor_common.py` ; `finish()` vérifie avec un chercheur de chemin que chaque coin mène à
l'étage du dessus, puis écrit `floor/modules/<difficulte>_<nom>.schem` et l'aperçu 3D.

- Un étage : `floor/etage_<nom>.py` (voir `etage_chantier.py`), puis
  `python maps/floor/etage_<nom>.py`.
- Tour d'essai, vérifiée du hall au damier d'arrivée, avec ses aperçus : `python maps/floor/tour.py`.
- Publication : copier `base.schem`, `sommet.schem` et les `facile_/moyen_/dur_*.schem` dans
  `plugins/PartyGames/schematics/floor/` du serveur (pris en compte à la manche suivante).
- La map `tour` du template `the_floor_is_water` est l'île autour de la tour (`floor/entourage.py`,
  puis `schem2template.py ... --map tour --biome minecraft:warm_ocean` : eau turquoise, marée comprise).

## Spleef (`spleef/`)

Contrat complet : `spleef/CONTRAT.md` (geometrie de l'arene, map.yml, modeles, sons, regles).
En bref : trois sols pleins de rayon 28 a y = 120, 110 et 100, centres sur (0.5, 0.5), dessines
comme de grands motifs (tout bloc de ces couches est cassable) ; cylindre de rayon 32 vide de
y = 80 a 136 ; decor libre au-dela du rayon 34 ; elimination sous y = 88.

- Une map : `python maps/spleef/<map>.py` (ecrit `<map>.schem`, `<map>.yml` et `apercus/`),
  `verify()` refuse une map hors contrat ; puis `python maps/check_rules.py maps/spleef/<map>.schem`.
- Installation : `python maps/schem2template.py maps/spleef/<map>.schem --template spleef --map <map> --remplacer`
  puis copier `<map>.yml` en `templates/spleef/dimensions/minecraft/<map>/map.yml`.
- Maps actuelles : `vitraux_celestes` (theme vitraux, 12500), `horloge_geante` (horloge, 18000),
  `piste_neon` (neon, 18000), `cite_jungle` (jungle, 1500), `casino_royal` (casino, 18000),
  `temple_des_sables` (sables, 10500). Le theme choisit la bordure 3D, la pelle, le voile et la musique.

## Le Grand Casse (`casse/`)

Contrat complet : `casse/CONTRAT.md` (regles, map.yml, modeles, sons, objets par map). Template
`grand_casse`. Chaque map : quatre zones a voler, une piece maitresse au centre, quatre camions
dehors, un poste de garde. Le map.yml donne les departs, les zones avec leurs herses et lasers,
les vitrines (socle + oeuvre), la piece maitresse, les rondes des gardiens, les camions, les
caisses a gadgets et la caisse doree. Socle commun et verification : `casse/casse_common.py`.

- Maps : `musee` (Egypte, Dinosaures, Galerie, Joyaux), `banque` (guichets, coffres, direction,
  monnaie ; chambre forte au centre), `manoir` (bal, bibliotheque, serre, cave en sous-sol).
  Une map : `python maps/casse/<map>.py` (ecrit `<map>.schem`, `<map>.yml`, `apercus/`).
- Installation : `python maps/schem2template.py maps/casse/<map>.schem --template grand_casse --map <map> --remplacer`
  puis copier `<map>.yml` en `templates/grand_casse/dimensions/minecraft/<map>/map.yml`.
  Les trois sont installees sur le serveur de dev (template cree depuis `spleef`).

## Lobby en archipel (`lobby/`)

Archipel flottant resserré dans un carré de 250 x 250 blocs (x de -121 à 128, z de -117 à 132 : la
Grand-Place reste en 0, 0), îles à 5-10 blocs les unes des autres : la Grand-Place (portail, hall des champions,
classements, kiosque) et neuf îles autour (Duels, Parcours, Sommet, Port des dirigeables, Phare,
Village du marché, Bois des Noisettes, Ferme, Îlot du pêcheur), reliées par des ponts à ballons,
trois tyroliennes, deux canons (tirs qui traversent tout l'archipel) et une boucle de dirigeables qui
tourne juste en dehors du carré. Le ciel est rempli de sculptures géantes en blocs.
Aucune zone n'est liée à un mini-jeu.

- `lobby_plan.py` : plan 2D validé (positions des îles, liaisons). `lobby_common.py` : carte, terrain
  des îles flottantes, arbres, maisons, ponts, raccords des barrières, block entities.
  `lobby_iles*.py` : décor de chaque île. `lobby_extras.py` : parcours (générés plateforme par
  plateforme avec des règles de saut), îlots, nuages, liaisons, noisettes. `verifier.py` : marche à
  pied depuis l'arrivée et vérifie que chaque point utile est atteint (transports compris).
- `python maps/lobby/lobby.py` écrit `lobby.schem`, `lobby.yml` (tous les points lus par le plugin :
  arrivée, portail, hall, classements, PNJ, parcours, tyroliennes, canons, route des dirigeables,
  noisettes...) et `apercus/`. Options : `--iles 1,7` (essai rapide), `--zoom nom,x0,z0,x1,z1[,y0,y1[,angle]]`.
  La vérification doit afficher tous les points atteints ; `check_rules.py` doit rester à 0.
- Carte du lobby : un mur de 4 x 4 à l'ouest de la rotonde d'arrivée (`lobby_iles.carte_du_lobby`), où le plugin
  accroche 16 cartes Minecraft dans des cadres (`ArchipelDecor.startMap`). L'image (`carte.png`, 512 x 512 :
  vue de dessus des îles, noms et explications tirés de `ZONES`) est écrite par `lobby_carte.py` à chaque
  génération et copiée par `installer.py`. L'utilisateur veut de vraies cartes Minecraft, pas une carte en blocs.
- Village du marché (`lobby_village.py`, île 7) : maisons médiévales (rez-de-chaussée en pierre, étage à
  colombages, toit pentu, étage desservi par une échelle), place pavée avec fontaine, halle, six étals,
  charrettes et pilori. Les meubles sont des modèles 3D (`tools/resourcepack/lobby_meubles.py`) : la map
  écrit leur place dans lobby.yml (« meubles »), `ArchipelDecor` les pose ; un bloc invisible (barrier)
  sous chaque meuble massif. Les habitants (`ArchipelNpcs`) se déplacent par recherche de chemin au sol
  (A*) : ils contournent les obstacles et ne passent plus au-dessus du vide ; « villageois » en fait
  flâner quatorze entre les « lieux » de la place, « vendeur » en poste un derrière chaque étal.
- Seconde passe de décor (`lobby_details.py`) : `enrichir` pose sur l'herbe libre de chaque île des
  éléments propres à son thème (massifs, statuettes, obélisques, cristaux, arches fleuries, meules, ruches,
  cibles, champignons...), à l'écart des trajets des habitants, des câbles et des tirs de canon ;
  `autour_des_iles` ajoute des rochers flottants près des rivages et des lanternes sous les îles.
- Décor du ciel (`lobby_ciel.py`), tout en blocs, sur demande de l'utilisateur (pas de modèles 3D) : deux
  dragons célestes de plus de 200 blocs, quatre statues d'archanges de 37 blocs sur un nuage, cinq
  montgolfières, des lanternes volantes, la porte des cieux au bord nord de la Grand-Place (dans l'axe du
  point d'arrivée, le dragon azur passe dessous), un arc-en-ciel de verre, une lune, des étoiles et
  l'astrolabe céleste (trois anneaux d'or de près de 90 blocs autour d'une étoile de verre) au-dessus de la
  place. La map monte à y = 319, le décor à y = 270 : l'utilisateur affiche 9 chunks, tout doit rester à
  moins de 140 blocs (en 3D) de la Grand-Place pour être vu. Ce qui surplombe une île est mince ou en verre
  pour ne pas l'assombrir ; rien sous y = 157 au-dessus des tirs de canon.
- Dirigeables et canons sont des modèles 3D du pack (`tools/resourcepack/lobby_vehicules.py`), posés
  par le plugin sur les points de lobby.yml. Gabarit que la map doit laisser libre : autour de la
  route d'un dirigeable, 3 blocs de chaque côté, 2 dessous et 9 au-dessus du pont ; un quai s'arrête
  à 3,2 blocs de l'axe du navire, son tablier un bloc sous le point d'arrêt ; un canon tient sur une
  dalle de 2,7 blocs de rayon et tire au-dessus de ce qui se trouve devant lui (fût levé à 45-60°).
- `python maps/lobby/installer.py` installe la map dans `plugins/PartyGames/lobby/` (region/,
  lobby.yml, level.dat). Le plugin (`LobbyArchipel`) la recopie dans son monde `pg_lobby` à chaque
  démarrage ; si la `version` de lobby.yml a changé, un simple `/pm reload PartyGames` remplace le
  monde. Sans ce dossier, le lobby redevient le point de config.yml.
- Le monde du lobby n'est jamais sauvegardé. Son heure est gérée par le plugin (heure propre à
  chaque joueur, la nuit passe 4 fois plus vite) : ne pas y régler l'heure du serveur à la main.
