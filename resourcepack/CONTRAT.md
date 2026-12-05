# Contrat pack ↔ plugin

Identifiants que le code du plugin doit utiliser. Tout est généré par `python tools/resourcepack/build_pack.py` (⚠ il **efface d'abord tout le pack** : lire l'avertissement de `tools/resourcepack/README.md` avant de le lancer) et vérifié par `python tools/resourcepack/check_pack.py`. Espace de noms : `skydefender`.

**État du branchement côté plugin (vérifié le 2026-12-01)** : tout ce qui est listé ici est utilisé par le code, sauf les éléments du tableau du §13.

**Vu en jeu par l'utilisateur** : meubles, Carte du Maraudeur, minerais, coffres de donjon, bouclier et brouillard (visuels à revoir). Le reste n'a été vérifié que par le JSON, les références entre fichiers, les bornes des modèles Java et les aperçus en image : demander avant de le déclarer bon.

## 0. Principe : `item_model`, plus de `custom_model_data` par nom

L'ancien pack choisissait l'icône d'après le nom affiché du sort (`ToolBox.getIcon(spell.getName())`, `custom_model_data` = « Boule du Phénix »). Le nouveau pack expose des **définitions d'items**, à poser avec le composant `item_model` :

```java
ItemMeta meta = item.getItemMeta();
meta.setItemModel(new NamespacedKey("skydefender", "spell/accio"));
item.setItemMeta(meta);
```

Le matériau de base n'a plus d'importance pour l'apparence (on peut garder `PAPER`). L'identifiant d'icône de chaque sort est dans `SpellVisuals.ICONS`.

**Ancien pack** : il n'est plus nécessaire. Le nouveau pack redéfinit la police `minecraft:custom` (mêmes caractères, §6). On peut retirer l'ancien pack de Kearraa.

## 1. Baguette

| Identifiant | Rendu |
|---|---|
| `skydefender:wand` | Automatique : pointe lumineuse qui pulse, éteinte pendant la recharge vanilla de l'objet |
| `skydefender:wand_lit` | Toujours allumée |
| `skydefender:wand_unlit` | Toujours éteinte |

Modèle 3D (Blockbench : `tools/resourcepack/blockbench/wand.bbmodel` et `wand_ready.bbmodel`), tenu comme un outil, un peu plus long qu'un bâton vanilla.

**Choix du plugin** : aucune des deux. La baguette porte `skydefender:wand` sans recharge vanilla (une recharge vanilla empêcherait le client d'envoyer le clic droit, donc le message « pas prêt » et la validation du menu radial) ; les recharges sont par sort et s'affichent dans la barre d'action (`SpellHud`). La pointe reste donc allumée, sauf pour un joueur désarmé : Expelliarmus pose une recharge vanilla sur les objets tenus (`Expelliarmus.hit`), la pointe s'éteint et le clic droit est bloqué.

Deux façons d'afficher la recharge (si on y revient un jour) :
- **A. Recharge vanilla** (avec `skydefender:wand`). Le plugin pose une recharge sur la baguette quand un sort part, de la durée du cooldown du sort équipé (`player.setCooldown(wandItem, ticks)`), et la remet à jour quand on change de sort. La pointe s'éteint, et la case de la barre montre le voile gris vanilla qui se retire. ⚠ Pendant une recharge vanilla, le client peut **ne plus envoyer le clic droit** avec cet objet. Il faut vérifier en jeu que les clics (et le message « pas prêt ») passent encore.
- **B. Échange explicite**. Le plugin met `skydefender:wand_unlit` au lancement et `skydefender:wand_lit` quand le sort est prêt. Aucun effet sur les clics, mais la main rejoue la petite animation de changement d'objet à chaque échange.

## 2. Icônes des sorts (32×32, médaillon + liseré de la famille)

| Classe | Nom affiché | Icône | Icône verrouillée | Famille (liseré) |
|---|---|---|---|---|
| `Accio` | Accio | `skydefender:spell/accio` | `skydefender:spell/accio_locked` | CONTROL (violet) |
| `Apparition` | Apparition | `skydefender:spell/apparition` | `…/apparition_locked` | OFFENSIVE (rouge) |
| `AvadaKedavra` | Avada Kedavra | `skydefender:spell/avada_kedavra` | `…/avada_kedavra_locked` | OFFENSIVE |
| `Episkey` | Episkey | `skydefender:spell/episkey` | `…/episkey_locked` | DEFENSIVE (or) |
| `Fireball` | Boule du Phénix | `skydefender:spell/boule_du_phenix` | `…/boule_du_phenix_locked` | OFFENSIVE |
| `Freeze` | Imobulus | `skydefender:spell/imobulus` | `…/imobulus_locked` | CONTROL |
| `FulgurChaine` | Fulgur Dumbledore | `skydefender:spell/fulgur` | `…/fulgur_locked` | OFFENSIVE |
| `Lumos` | Lumos | `skydefender:spell/lumos` | `…/lumos_locked` | DEFENSIVE |
| `Portals` | Umbra Porta | `skydefender:spell/umbra_porta` | `…/umbra_porta_locked` | MOBILITY (bleu ciel) |
| `ProtegoMaxima` | Protego Maxima | `skydefender:spell/protego_maxima` | `…/protego_maxima_locked` | DEFENSIVE |
| `Skyvence` | Bon anniversaire Skyvence ! | `skydefender:spell/skyvence` | `…/skyvence_locked` | SKYVENCE (rose) |
| `Speed` | Celeritas | `skydefender:spell/celeritas` | `…/celeritas_locked` | MOBILITY |
| `Switch` | Switch | `skydefender:spell/switch` | `…/switch_locked` | CONTROL |
| `Teleport` | Portus Instantum | `skydefender:spell/portus_instantum` | `…/portus_instantum_locked` | MOBILITY |
| `Ventus` | Ventus | `skydefender:spell/ventus` | `…/ventus_locked` | CONTROL |
| `Expelliarmus` | Expelliarmus | `skydefender:spell/expelliarmus` | `…/expelliarmus_locked` | CONTROL |
| `Stupefix` | Stupéfix | `skydefender:spell/stupefix` | `…/stupefix_locked` | CONTROL |
| `Protego` | Protego | `skydefender:spell/protego` | `…/protego_locked` | DEFENSIVE |
| `Reparo` | Reparo | `skydefender:spell/reparo` | `…/reparo_locked` | DEFENSIVE |
| `Bombarda` | Bombarda | `skydefender:spell/bombarda` | `…/bombarda_locked` | OFFENSIVE |

(`…` = `skydefender:spell`.) La couleur du liseré suit le `Spell.Type` actuel du code. Si un sort change de famille, il faut le changer aussi dans `tools/resourcepack/icons.py` (`SPELLS`).

Usages : menu radial (`RadialSpellMenu`, ItemDisplay), Livre des sorts (`SpellBook` : icône si débloqué, `_locked` sinon, au lieu de `ENCHANTED_BOOK` / `BOOK`).

**Menu radial (lot P1)** : dans une ItemDisplay restée en transformation `NONE` (le défaut, comme aujourd'hui), `skydefender:spell/<id>` s'affiche **dans un cadre octogonal 3D** argent et bleu. Pour le sort survolé, le plugin lève le premier drapeau de `custom_model_data` : le cadre devient doré, avec des gemmes lumineuses qui pulsent. Dans un inventaire, l'icône reste plate.

```java
CustomModelDataComponent cmd = meta.getCustomModelDataComponent();
cmd.setFlags(List.of(isSelected));   // true : cadre doré
meta.setCustomModelDataComponent(cmd);
```

Fait : ce drapeau a remplacé la surbrillance (gardée pour le Livre des sorts). L'entrée Livre des sorts du menu radial utilise `skydefender:menu/spellbook` (sans cadre).

## 3. Icônes des menus

| Identifiant | Remplace (code actuel) |
|---|---|
| `skydefender:menu/spellbook` | objet « Livre des sorts » de la barre du lobby (case 4, `LobbyItems`), entrée « Livre des sorts » du menu radial |
| `skydefender:menu/favorites` | entrée Favoris du menu radial (supprimée, voir §13) |
| `skydefender:menu/empty` | menu radial quand aucun sort n'est appris |
| `skydefender:menu/back` | `ARROW` « ← Retour » |
| `skydefender:menu/xp_cost` | `EXPERIENCE_BOTTLE` « Coût : N niveaux » |
| `skydefender:menu/unlock` | `EMERALD_BLOCK` (déblocage possible) |
| `skydefender:menu/cannot_unlock` | `REDSTONE_BLOCK` (pas assez de niveaux) |
| `skydefender:menu/unlocked` | `LIME_STAINED_GLASS_PANE` « ✔ Déjà débloqué » |
| `skydefender:menu/invisible` | objet invisible porteur d'infobulle (ancien `ToolBox.getIcon("transparent")`) |

## 4. Sons

À jouer avec Adventure : `player.playSound(Sound.sound(Key.key("skydefender", "spell.accio"), Sound.Source.PLAYER, 1f, 1f), x, y, z)`, ou `world.playSound(loc, "skydefender:spell.accio", SoundCategory.PLAYERS, 1f, 1f)`. Tous les sons sont mono (positionnels), avec sous-titres FR/EN. Quand il y a plusieurs variantes, le client en tire une au hasard.

| Événement | Moment | Remplace (son vanilla actuel) |
|---|---|---|
| `skydefender:spell.accio` | lancement d'Accio | `ENTITY_ILLUSIONER_CAST_SPELL` |
| `skydefender:spell.accio_pull` | la cible arrive | `ENTITY_ENDERMAN_TELEPORT` (cible) |
| `skydefender:spell.apparition` | téléportation derrière la cible | |
| `skydefender:spell.apparition_mark` | cible marquée | |
| `skydefender:spell.avada_kedavra` | lancement des crânes | `ENTITY_WITHER_SHOOT` + `ENTITY_WITHER_AMBIENT` |
| `skydefender:spell.avada_kedavra_impact` | explosion d'un crâne | |
| `skydefender:spell.episkey` | création de la zone de soin | `BLOCK_BEACON_ACTIVATE` + `ITEM_TOTEM_USE` |
| `skydefender:spell.episkey_pulse` | chaque soin de la zone (discret) | |
| `skydefender:spell.boule_du_phenix` | lancement | |
| `skydefender:spell.boule_du_phenix_impact` | explosion | |
| `skydefender:spell.imobulus` | gel de la zone | `BLOCK_GLASS_BREAK` + `ITEM_TRIDENT_THUNDER` |
| `skydefender:spell.imobulus_shatter` | fin du gel | |
| `skydefender:spell.fulgur` | lancement (charge + départ) | |
| `skydefender:spell.fulgur_strike` | impact sur la première cible | `ENTITY_LIGHTNING_BOLT_THUNDER` / `_IMPACT` |
| `skydefender:spell.fulgur_chain` | chaque rebond | `ITEM_TRIDENT_THUNDER` + `BLOCK_BEACON_ACTIVATE` |
| `skydefender:spell.lumos` | lancement | |
| `skydefender:spell.umbra_porta` | ouverture des portails | `ENTITY_ENDERMAN_TELEPORT` (lanceur) |
| `skydefender:spell.umbra_porta_travel` | passage dans un portail | `ENTITY_ENDERMAN_TELEPORT` (joueur) |
| `skydefender:spell.protego_maxima` | bouclier levé | `ITEM_TOTEM_USE` + `BLOCK_GLASS_BREAK` |
| `skydefender:spell.protego_maxima_fade` | fin du dôme (8 s) | |
| `skydefender:spell.skyvence` | lancement | |
| `skydefender:spell.celeritas` | lancement | `ENTITY_HORSE_GALLOP` |
| `skydefender:spell.switch` | échange de place | |
| `skydefender:spell.portus_instantum` | téléportation | `ENTITY_ENDERMAN_TELEPORT` + `ENTITY_SHULKER_TELEPORT` |
| `skydefender:spell.ventus` | cyclone (≈ 2,3 s), rejoué chaque seconde | `ENTITY_PHANTOM_FLAP` |
| `skydefender:spell.ventus_gust` | entité aspirée, une fois par seconde | |
| `skydefender:spell.expelliarmus` / `_hit` | lancement / cible désarmée | |
| `skydefender:spell.stupefix` / `_hit` | lancement / cible stupéfixée | |
| `skydefender:spell.protego` / `protego_block` | bulle levée / coup ou sort arrêté par Protego, trait arrêté par un dôme de Protego Maxima ou par le bouclier du château, immunité aux contrôles | |
| `skydefender:spell.reparo` / `reparo_block` | lancement / chaque bloc remis en place | |
| `skydefender:spell.bombarda` / `_impact` | lancement / explosion | |
| `skydefender:ui.spell_ready` | fin de recharge du sort équipé (au joueur seul) | |
| `skydefender:ui.spell_cooldown` | sort pas prêt, ou joueur désarmé / stupéfixé | |
| `skydefender:ui.menu_open` | ouverture du menu radial, du livre, des menus du lobby et du panel des meubles | `BLOCK_AMETHYST_BLOCK_CHIME` |
| `skydefender:ui.menu_select` | survol, molette du deck, clic dans les menus | |
| `skydefender:ui.menu_confirm` | sort équipé, lancement, génération des minerais, meuble pris | |
| `skydefender:ui.unlock` | sort débloqué | |
| `skydefender:ui.denied` | action refusée | |

### Événements de partie

Branchés par `GameSounds` (son joué au joueur seul, catégorie Maître), sauf `team_join` et le décompte du tableau de fin, sans son de repli. Si le pack est désactivé (`resource-pack.enabled: false`), le son vanilla de la colonne de droite est joué à la place.

| Événement | Moment | Remplace (son vanilla actuel) |
|---|---|---|
| `skydefender:game.countdown` | secondes 10 à 4 du décompte du lobby (hauteur 0,8 → 1,1) | `BLOCK_NOTE_BLOCK_BANJO` (`LaunchGame`, décompte de 10 s) |
| `skydefender:game.countdown_final` | 3, 2, 1 du lobby ; 5 à 1 des joueurs figés à leur départ (1,5 → 1,9) ; 3, 2, 1 du tableau de fin | `BLOCK_NOTE_BLOCK_BANJO` (`LaunchGame`, second décompte) |
| `skydefender:game.go` | le départ (les plateformes, s'il y en a, disparaissent) | `BLOCK_BAMBOO_BREAK` |
| `skydefender:game.start_cancelled` | démarrage annulé | `ENTITY_PARROT_IMITATE_WITHER` (`GameManager`) |
| `skydefender:game.teleport_island` | le voile tombe, avant la téléportation | `ENTITY_PLAYER_LEVELUP` (`LaunchGame.preStart`) |
| `skydefender:game.pvp_enabled` | activation du PvP, début du deathmatch | `BLOCK_NOTE_BLOCK_PLING` (`GameLoop`) |
| `skydefender:game.border_shrink` | la bordure se réduit ; alerte du deathmatch aux joueurs en bas | `BLOCK_NOTE_BLOCK_PLING` (`GameLoop`) |
| `skydefender:game.announce` | annonce de l'hôte (`&`), PvP dans 1 min, avertissements du deathmatch, rituel | `ENTITY_EXPERIENCE_ORB_PICKUP` (`Chat`) |
| `skydefender:game.death` | un joueur meurt, il lui reste des vies | `ENTITY_PARROT_IMITATE_WITHER` (`GamePlayerInteracts`) |
| `skydefender:game.eliminated` | un joueur est éliminé | `BLOCK_NOTE_BLOCK_IMITATE_ENDER_DRAGON` |
| `skydefender:game.respawn_tick` | chaque seconde d'attente avant la réapparition | `BLOCK_NOTE_BLOCK_HAT` |
| `skydefender:game.respawn` | réapparition | `ENTITY_PLAYER_LEVELUP` |
| `skydefender:game.flag_taken` | début d'une prise (à tous) ; un défenseur reprend le drapeau (à lui seul) | |
| `skydefender:game.flag_placed` | prise interrompue (à tous) ; drapeau reposé (défenseurs) | |
| `skydefender:game.campfire_teleport` | téléportation par le feu de camp | `BLOCK_CAMPFIRE_CRACKLE` (`CampFire`) |
| `skydefender:game.team_join` | choix d'une équipe dans le menu des équipes | |

Les sons de partie qui concernent tout le monde (décompte, PvP, bordure, mort) se jouent **à chaque joueur, sur lui-même** (`Sound.Emitter.self()`). Ils sont en mono : joués sur le joueur, ils s'entendent à pleine puissance.

Les particules vanilla restent conseillées en plus des sons.

## 5. Effets 3D des sorts

À afficher avec des `ItemDisplay` (transformation d'objet `NONE`, le défaut), en les mettant à l'échelle et en les orientant avec `setTransformation`. Un modèle fait 16 unités = 1 bloc à l'échelle 1, et le centre (8, 8, 8) du modèle tombe sur la position de l'entité.

| Identifiant | Forme (à l'échelle 1) | Usage suggéré |
|---|---|---|
| `skydefender:fx/boule_du_phenix` | boule de feu (≈ 0,6 bloc) avec une traînée vers +z | suit la boule de feu ; orienter +z à l'opposé du vol ; échelle ≈ 1,5 |
| `skydefender:fx/avada_kedavra` | crâne vert, orbites lumineuses, face vers +z | remplace visuellement les crânes de Wither (les rendre invisibles et faire suivre l'ItemDisplay) |
| `skydefender:fx/imobulus` | grappe de pics de glace, base en y = 0 (≈ 1,4 bloc de haut) | posés au sol autour des joueurs gelés, puis retirés avec `spell.imobulus_shatter` |
| `skydefender:fx/protego_maxima` | dôme doré translucide (Ø ≈ 1,9 bloc, base en y = 0) | dôme fixe posé au sol autour du point de lancement pendant 8 s, échelle rayon / 0,95 ≈ 4,7 |
| `skydefender:fx/episkey` | cercle runique au sol (2×2 blocs), qui tourne | au centre de la zone de soin, échelle = diamètre de la zone / 2 |
| `skydefender:fx/umbra_porta` | portail ovale vertical (≈ 1 × 2 blocs), voile en spirale animée | à chaque portail ouvert, orienté une fois pour toutes |
| `skydefender:fx/ventus` | tornade translucide (2 blocs de haut), rayures de vent qui défilent | sur le cyclone ; faire tourner l'entité (rotation y) pour le tourbillon |
| `skydefender:fx/fulgur` | éclair en zigzag (2 blocs de haut, base en y = 0), cœur blanc, gaine bleue, ramifications | entre le ciel et chaque cible touchée (étirer en y avec l'échelle), quelques ticks ; un par rebond |
| `skydefender:fx/lumos` | orbe de lumière, rayons en étoile (≈ 1 bloc) | au-dessus du lanceur (ou au bout de la baguette) pendant l'effet ; `Billboard.CENTER` |
| `skydefender:fx/apparition` | marque de cible octogonale orange, quatre pointes, face à +z | au-dessus de la tête de la cible marquée ; `Billboard.CENTER`, échelle ≈ 0,6 |
| `skydefender:fx/celeritas` | paire d'ailes (plumes blanches, pointes bleues), face à +z | (inutilisé, voir §13) |
| `skydefender:fx/switch` | deux flèches qui tournent en cercle (bleue / orange), face à +z | au-dessus des deux joueurs échangés ; `Billboard.CENTER`, faire tourner (rotation z) pendant ≈ 1 s |
| `skydefender:fx/portus_instantum` | cercle d'arrivée au sol (2×2 blocs), bleu glacé, qui tourne | départ et arrivée (échelle 1,1) ; cercles du lancement de partie (2,2) |
| `skydefender:fx/accio` | rayon violet translucide (tube, y de 0 à 2 blocs), chevrons qui descendent vers y = 0 | base sur le lanceur, axe +y orienté vers la cible (rotation de l'entité) ; étirer en y à la distance (échelle y = distance / 2) |

### Effets ajoutés par la refonte des sorts (`tools/resourcepack/fx_sorts.py`)

| Identifiant | Forme (à l'échelle 1) | Usage dans le plugin |
|---|---|---|
| `skydefender:fx/phenix_onde` | anneau de feu au sol (2×2 blocs, base y = 0) | onde de choc de la Boule du Phénix, agrandie à ≈ 6,5 ; départ de la partie (échelle 5) |
| `skydefender:fx/phenix_explosion` | sphère de feu translucide (Ø ≈ 0,9 bloc, centrée) | explosion de la Boule du Phénix, gonfle à ≈ 4 |
| `skydefender:fx/avada_eclat` | sphère verte translucide | explosion d'un crâne d'Avada Kedavra |
| `skydefender:fx/apparition_fumee` | sphère d'ombre violette | départ/arrivée d'Apparition, sortie d'Umbra Porta |
| `skydefender:fx/umbra_porta_fantome` / `umbra_porta_bloque` | ovale en pointillés violet / rouge, mêmes dimensions que `fx/umbra_porta` | (inutilisés, voir §13) |
| `skydefender:fx/ventus_rafale` | croissant de vent vertical, face +z | quatre rafales en orbite autour de la tornade de Ventus |
| `skydefender:fx/zone/glace`, `or`, `rose`, `vent`, `rouge` | cercle en pointillés au sol (2×2 blocs, base y = 0) ; échelle = rayon | aperçu des zones d'Imobulus (glace), Lumos et Protego Maxima (or), Episkey (rose), Ventus (vent), et cercle posé pendant l'effet (sauf Episkey) ; `rouge` inutilisé (§13) |
| `skydefender:fx/visee_ok` / `visee_bloque` | cercle d'arrivée (flèches bleues) / croix rouge, au sol | aperçu du point d'arrivée de Portus Instantum ; `visee_bloque` aussi pour Ventus |
| `skydefender:fx/skyvence_gateau` | gâteau en cubes peints, bougies allumées (Blockbench : `blockbench/fx__skyvence_gateau.bbmodel`) | au-dessus du lanceur de Skyvence |
| `skydefender:fx/expelliarmus`, `fx/stupefix`, `fx/bombarda` | sphères lumineuses (Ø ≈ 0,9 bloc) écarlate / rouge-rose / orange | traits de `SpellBolt` (échelle ≈ 0,45) |
| `skydefender:fx/protego` | sphère bleu glacé très translucide | bulle de Protego autour du lanceur (échelle ≈ 2,4) |
| `skydefender:fx/bombarda_explosion` | sphère feu et poussière | souffle de Bombarda (échelle = diamètre / 0,9) |
| `skydefender:fx/zone/argent`, `fx/zone/orange` | cercles d'aperçu (comme les autres `fx/zone/*`) | aperçus de Reparo / de Bombarda ; `argent` aussi posé pendant Reparo |

Équipement `skydefender:celeritas` (couche `wings`, gabarit des élytres, texture `textures/entity/equipment/wings/celeritas.png`) : ailes portées pendant Celeritas, via le composant `equippable` (asset `skydefender:celeritas`) posé sur une copie du plastron.

Code : `game/spells/system/SpellFx` (création, animation, sons), `SpellAim` + `Aimable` (aperçus de visée, au lanceur seul), `SafeSpot` (visée partagée aperçu/lancer). Aperçus : `resourcepack/apercus/sorts/`.

Les textures animées (rotation, spirale, vent, pulsation du feu) tournent toutes seules côté client. Le plugin n'a qu'à placer, orienter, mettre à l'échelle et supprimer les entités.

## 6. Polices

### `minecraft:custom` : mêmes caractères que l'enum `Ressources` (rien à changer côté code)

| Caractère | Constante | Contenu |
|---|---|---|
| U+E000 | `TITRE` | lettrage « SKYDEFENDER » doré (hauteur d'une ligne) |
| U+E001 | `LOGO` | logo de l'ancien pack (Kearraa), repris tel quel de `sources/logo_kearraa.png` (150 px, ascent 100) ; le logo dessiné en code, `hud.logo()`, n'est pas utilisé |
| U+E002 | `TEAMS_GUI` | fond du menu des équipes : cadre rouge (cases 1-3, 10-12, 19-21, 28-30), cadre bleu (5-7, 14-16, 23-25, 32-34), cadre gris des spectateurs (39-41, 48-50), épée, bouclier, « VS », œil |
| U+E003 | `OFFSET` | espace de −8 px : avec `asGUITitle()`, colle le fond au bord gauche du coffre |
| U+E004 à U+E007 | `WAITING`, `STARTING`, `PLAYING`, `ENDING` | pastilles « EN ATTENTE » (bleu), « DÉMARRAGE » (vert), « EN JEU » (or), « TERMINÉE » (brun) |
| U+E008 / U+E009 | `DEF` / `ATT` | bouclier bleu / épée |
| U+E010 / U+E011 | `SPEC` / `HOST` | œil gris / couronne |
| U+E012 / U+E013 | `INFO` / `DEATHS` | pastilles « INFO » (or) / « MORT » (rouge) pour le chat (plus utilisées : le chat passe par `Msg`) |
| U+E014 | `HEART` | cœur |

⚠ Les glyphes sont teintés par la couleur du texte : il les faut en blanc. `Ressources.asComponent()` le fait déjà.

### `skydefender:chat` : habillage des messages du chat (`tools/resourcepack/chat.py`, classe Java `Msg`)

| Caractères | Constante `Msg` | Contenu |
|---|---|---|
| U+E900..E90A | `Tag.INFO`, `GAME`, `ANNOUNCE`, `FLAG`, `DEATH`, `RELIC`, `TEAM`, `GLOBAL`, `SPECTATOR`, `TRAINING`, `EDIT` | pastilles de 12 px, icône + mot : INFO, PARTIE, ANNONCE, DRAPEAU, MORT, RELIQUE, ÉQUIPE, GLOBAL, SPECT, CAMP, ÉDITION |
| U+E910..E915 | `Seal.OK`, `ERROR`, `WARN`, `TIP`, `JOIN`, `QUIT` | sceaux de 9 px : validé, erreur, attention, astuce, arrivée, départ |
| U+E920 | `Msg.rule()` | filet doré de 160 px qui encadre les grandes annonces |

Tous les messages du plugin passent par `Msg` (sauf ceux de refus du pack, en texte simple). Sans pack actif, les pastilles deviennent « [Mot] » et les sceaux un symbole. Aperçu : `apercus/chat/planche.png`.

### `minecraft:anton` : remplace la police TTF de l'ancien pack (rien à changer côté code)

Lettres pixel grasses : majuscules, chiffres, ponctuation courante, ★, ⚔, accents français (É È À Ê Ë Ô Î Ù Û Ç Â Ï). Les minuscules s'affichent en petites capitales (même dessin que les majuscules). Plus utilisée par le code (voir §13).

### `skydefender:broadcast` : bandeau « parole à tous » (`extras.py`, `broadcast/BroadcastFrame`)

Titre d'une barre de boss blanche : U+E800..E803 parchemin (4 opacités), U+E810..E812 anneau de la tête, U+E820 / E821 « ● PAROLE À TOUS », U+E830..E837 ondes de voix, U+E838 ondes au repos. Les mesures `BC_*` sont recopiées dans `BroadcastFrame`.

### `skydefender:hud` : barre d'action (jauge de recharge du sort équipé)

| Caractères | Contenu |
|---|---|
| U+E100 + i | mini-icône du sort, i = rang dans l'ordre du §2 (0 = Accio … 14 = Ventus), 16 px de haut |
| U+E130 + k | mini-icône des sorts suivants (rang 15 + k : 0 = Expelliarmus, 1 = Stupéfix, 2 = Protego, 3 = Reparo, 4 = Bombarda) ; U+E10F reste la case vide |
| U+E120 + k | jauge de recharge, k crans bleus remplis sur 10 (k = 0..10), 42×8 px |
| U+E12B | jauge pleine dorée : sort prêt |
| U+E10F | case vide du deck : médaillon éteint avec un « ? » doré (16 px, comme les mini-icônes) |
| U+F801 / F802 / F803 / F804 / F808 / F810 / F820 / F840 / F880 | espaces négatifs −1 / −2 / −3 / −4 / −8 / −16 / −32 / −64 / −128 |
| U+F821 / F822 / F824 / F828 / F830 | espaces positifs +1 / +2 / +4 / +8 / +16 |

Exemple : `Component.text("").font(Key.key("skydefender", "hud")).color(NamedTextColor.WHITE)` affiche l'icône d'Imobulus, un espace, puis la jauge à 7/10. À rafraîchir toutes les 2 à 5 ticks pendant la recharge. Le nom du sort peut suivre en police normale.

### `skydefender:hud_label` : noms des sorts au-dessus des jauges

Majuscules pixel 5×7 en blanc (A-Z, É, È, !, ', ., espace de 3 px), teintées par la couleur du texte. Cellule 8×24, `height` 24, `ascent` 22 : le bas des lettres est 13 px au-dessus de la ligne de base, juste au-dessus des mini-icônes. Avance : 6 px par lettre, 4 pour I, 2 pour ! ' . (le plugin s'en sert pour centrer le nom sur la jauge, `SpellVisuals.hudLabelWidth`). Généré par `hud.hud_label_font`.

### `skydefender:gui` : fonds dessinés des menus (dans le titre du coffre)

Titre = `"" + fond + ""` en police `skydefender:gui`, couleur **blanche**, puis le texte du titre en police normale. `` recule de 8 px jusqu'au bord du coffre, `` revient au début du titre. Le titre SERT à reconnaître le menu (`SpellListener`, `title.equals`) : ne jamais le changer sans changer la comparaison.

| Caractère | Menu | Disposition attendue |
|---|---|---|
| U+E200 | Livre des sorts (54 cases) | grimoire ouvert, les 54 cases gravées sur le parchemin |
| U+E201 | Apprendre un sort (27 cases) | cases 4 (sort), 13 (coût), 18 (retour), 22 (confirmer) mises en valeur, le reste est du parchemin |
| U+E202 | Favoris (54 cases ; supprimé, voir §13) | cadres dorés des combos en 10, 12, 14, 16, étiquetés « D·G », « D·D », « G·D », « G·G » (droit / gauche), sorts en 27 à 53 |

Pour que les fonds se voient, les cases de remplissage sont `skydefender:menu/invisible` (`SpellBook.buildFiller`).

## 7. Musiques (lot P2)

**Branchées par `Music.java`** (section `music` de config.yml) : `music.lobby` en boucle dans le lobby, `music.start` au « GO », `music.combat` en boucle à partir de l'activation du PvP, `music.victory` / `music.defeat` sur l'écran de fin (`EndGame`). Les durées des boucles sont lues dans `durees_musiques.json`, que Gradle embarque dans le jar (`processResources`).

Compositions originales, en stéréo, et « streamées » : elles ne sont pas positionnelles, et le client les charge au fil de l'écoute. On les joue **au joueur** (`player.playSound(Sound.sound(Key.key("skydefender", "music.lobby"), Sound.Source.MUSIC, 1f, 1f))`). On les coupe avec `player.stopSound(SoundStop.named(Key.key("skydefender", "music.lobby")))`, ou toute la catégorie avec `SoundStop.source(Sound.Source.MUSIC)`. ⚠ Le volume « Musique » du joueur s'applique, et la musique vanilla peut se superposer (à vérifier en jeu) : le plugin coupe la catégorie MUSIC avant de lancer la sienne (`Music`, `EndGame`), au changement de morceau. Toutes suivent `music.volume`.

| Événement | Durée exacte | Usage |
|---|---|---|
| `skydefender:music.lobby` | 101,053 s, **boucle** | « Les Îles du Ciel » (harpe, cordes, célesta, flûte, chœur, vent d'altitude) : lobby et attente |
| `skydefender:music.combat` | 58,182 s, **boucle** | « Défendre l'île » (ostinato de cordes, cuivres, timbales, tambours) : pendant la partie, ou seulement après l'activation du PvP |
| `skydefender:music.start` | 10,33 s | fanfare : fin du décompte, début de partie |
| `skydefender:music.victory` | 10,554 s | aux gagnants, en fin de partie |
| `skydefender:music.defeat` | 12,627 s | aux perdants |

Les boucles se raccordent sans coupure : le client ne sait pas boucler un son tout seul, le plugin relance donc la boucle **pile à la fin**, d'après un chrono par joueur en millisecondes (`Music.tick`). Les durées sont aussi dans `resourcepack/apercus/durees_musiques.json`, réécrit à chaque build. Si un morceau change, ces valeurs changent aussi.

## 8. Drapeau de l'île (lot P2)

`skydefender:flag` : drapeau 3D des défenseurs. Mât de bois cerclé d'or, orbe lumineux au sommet, étendard bleu à queue d'aronde avec un emblème (losange blanc, étoile d'or). Hauteur 2 blocs, comme une bannière.

- **Objet** (dans `Flag.createFlagItem()`) : **fait**, `item_model` = `skydefender:flag` est posé sur la bannière (quand le pack est actif). L'objet s'affiche alors en 3D en main et dans l'inventaire. Rien ne change pour le gameplay (c'est toujours une bannière posable).
- **Drapeau planté** : **fait** (2026-11-24, `game/Flag.putModel`). Quand le pack est actif, le bloc du drapeau devient une `BARRIER` (collision et clic gardés) et une `ItemDisplay` non persistante porte l'objet `skydefender:flag` à `location + (0.5, 0.5, 0.5)`, transformation `NONE`, tournée comme la bannière posée. En survie, le drapeau se « frappe » par clic gauche (une barrière ne se casse pas). Sans pack, la bannière vanilla reste posée.

## 9. Installer / distribuer

- Test local : `python tools/resourcepack/build_pack.py --zip <chemin>.zip`, puis mettre le zip (ou le dossier `resourcepack/`) dans `.minecraft/resourcepacks` (l'ancien pack de Kearraa n'est plus nécessaire). ⚠ `build_pack.py` efface d'abord tout le pack : lire `tools/resourcepack/README.md`.
- Envoi par le serveur : **branché**. Gradle zippe `resourcepack/` (tâche `packResourcePack`) et l'embarque dans le jar ; `resourcepack/ResourcePackManager` le sert en HTTP sur le port Minecraft et le propose pendant la phase de configuration (section `resource-pack` de config.yml).

## 10. Écran de fin de partie (session écran de fin, `tools/resourcepack/end_menu.py`)

Tableau des scores dessiné dans le titre d'un coffre de 6 rangées. Le fond couvre aussi l'inventaire du joueur : lignes 6 à 8 = rangées de l'inventaire, barre d'action = hotbar. Le plugin lit `src/main/resources/end_gui.json`, réécrit à chaque build : chaînes des fonds, glyphes, chasse des lettres, positions. Code : `end/EndGui.java`, `end/EndBoard.java`.

| Identifiant | Contenu |
|---|---|
| police `skydefender:end` | U+E400 et plus (alloués à la suite) : 4 fonds de page (`att`/`def` × `win`/`lose`), 4 bandeaux plein écran VICTOIRE / DÉFAITE à mettre en titre, badges des titres honorifiques (un glyphe par ligne × titre). Espaces : U+F100+k = −2^k px, U+F120+k = +2^k px |
| polices `skydefender:end_line0..7` | texte 5×7 (pseudos, valeurs) centré dans la ligne de joueur n |
| `skydefender:end/medal_mvp`, `medal_duelist`, `medal_guardian`, `medal_wizard`, `medal_traitor` | médailles des titres (hotbar 1, 2, 6, 7, 3) |
| `skydefender:end/clock` | horloge (non utilisée : le tableau des scores n'a plus de compte à rebours) |
| `skydefender:end/arrow_left`, `end/arrow_right` | page précédente / suivante (hotbar 0 / 8) |
| `skydefender:end/board` | parchemin « tableau des scores » (hotbar 4, clic droit : rouvrir) |

Disposition d'une ligne : case 0 = tête du joueur, pseudo à x = 28, valeurs centrées sur les cases 5, 6 et 7 (éliminations, morts, dégâts en cœurs), case 8 = icône du sort favori (`skydefender:spell/<id>`, quantité = lancers).

⚠ Le pack vide le libellé « Inventaire » des coffres (`container.inventory` = "" dans `assets/minecraft/lang/fr_fr.json` et `en_us.json`) : sans ça, il s'écrit au milieu des fonds dessinés. Ça touche tous les coffres du jeu.

Sons utilisés : `music.victory` aux gagnants, `music.defeat` aux perdants.

## 11. Menus du lobby (session menus du lobby, `tools/resourcepack/lobby_menu.py`, `lobby_models.py`)

| Identifiant | Usage |
|---|---|
| `skydefender:lobby/team_flag` | objet « Rejoindre une équipe » (case 0 de la hotbar, `LobbyItems`) : étendard mi-rouge / mi-bleu, vif d'or |
| `skydefender:lobby/settings` | objet « Paramètres de la partie » (case 8, opérateurs) : engrenage de laiton et baguette |
| `skydefender:lobby/rules_book` | objet « Règles du jeu » (case 2 au lobby, case 8 de l'inventaire de départ en partie, `RulesBook`) : grimoire de cuir bordeaux, coins et fermoir d'or, écusson mi-rouge / mi-bleu |
| `skydefender:lobby/door` | objet « Retour au lobby » du camp d'entraînement et bouton du Livre des sorts (`extras.py`) |
| `skydefender:menu/spellbook` | objet « Livre des sorts » (case 4) |

Modèles : `tools/resourcepack/blockbench/lobby__team_flag.bbmodel`, `lobby__settings.bbmodel`, `lobby__rules_book.bbmodel` (font foi, retouche dans Blockbench).

Panneau des paramètres (2026-11-23) : page principale = 3 cartes (Équipes, Bordure, Récolte), ligne d'état sur les colonnes 0-7 (texte centré sur x = 77), bouton « Éditer le lobby » en case 35 (pinceau posé par le plugin), Sorts / Lancer / Jeu en bas. Équipes = places, tirs alliés, vies, santé, délai de retour, protection au retour ; Règles du jeu = PvP, retour si déconnexion, kit de départ, bouclier du château (icône posée sur le décor : cliquer la carte le bascule), fin de partie, reliques.

Polices :
- `skydefender:lobby` : fonds dessinés (glyphes U+E300 et suivants, tuiles ≤ 256 px de texture à double résolution) et calques ; espaces U+F100+k (−2^k px) et U+F120+k (+2^k px).
- `skydefender:lobby_row0..6` : texte des valeurs (police 5×7 blanche, teintée par la couleur du texte), centré dans le rang r du coffre (rang 6 : sous le coffre).
- Le plugin lit `src/main/resources/lobby_gui.json` (écrit par `lobby_menu.py`) : chaînes des fonds `teams`, `settings_main`, `settings_teams`, `settings_border`, `settings_harvest`, `settings_rules`, `settings_endgame` (Fin de partie : prise du drapeau et deathmatch, ouverte depuis la 5e carte des Règles), `settings_relics`, `settings_ores` (Minerais, ouverte depuis la 3e carte de Récolte, voir §18), `spells` et `spell` (pages des sorts), calques `launch`, `cancel`, `chosen_att`, `chosen_def`, `chosen_spec`, `ores_amount_0..10` (jauge du multiplicateur), chasse des lettres.

Illustration du menu des équipes : `tools/resourcepack/sources/teams_kearraa.png` (ancien pack), carte des spectateurs recalée sur les cases 39-41 / 48-50. Aperçus : `resourcepack/apercus/lobby/`.

## 12. Sidebar et badges d'équipe (session menus du lobby)
- Générateur : `tools/resourcepack/sidebar.py` (bloc « 3d » de `build_pack.py`), écrit `src/main/resources/sidebar.json`.
- Police `skydefender:sidebar` : glyphes U+E600+, espaces négatives U+F200..F20x, positives U+F220..F22x.
- Style « parchemin du Maraudeur » : `logo` (logo SkyDefender d'origine, `sources/logo_kearraa.png`), `slice.title` (rouleau de bois du haut), `slice.row.0..13` (i-ème tranche d'une même feuille : taches, auréoles, pliure et bords brûlés se raccordent), `slice.last` (bas de feuille + rouleau du bas), `icon.<joueurs|horloge|coeur|coeur_vide|drapeau|couronne|sablier|epee|bouclier|oeil|crane|bordure|boussole|eclair|chateau|etoile|check|croix>` (à l'encre sépia), `seal.<att|def|spec|host>` (sceaux de cire), `wave.<8|16|32|64>` et `wave.end` (arabesques blanches, teintées par la couleur du titre), `sep` (traces de pas), `badge.<att|def|spec|host>` (préfixes des pseudos).
- Thèmes `lobby`, `att`, `def`, `spec` : seule la couleur d'encre des titres change (`headers` de sidebar.json).
- Code : `sidebar/SidebarFont`, `sidebar/SidebarBuilder`, utilisés par `ScoreboardManager`.
- Modèles du lobby : affichages refaits (`lobby/settings` à plat comme un objet, `lobby/team_flag` tenu comme une bannière en 3e personne).

## 13. Présents dans le pack mais pas utilisés par le plugin (vérifié le 2026-12-01)

| Élément | Pourquoi il ne sert pas | Que faire |
|---|---|---|
| `skydefender:menu/favorites`, glyphe U+E202 de `skydefender:gui` (fond « Favoris ») | les favoris et les combos de clics ont été supprimés (deck de 4 sorts) | à retirer des générateurs (`icons.py`, `hud.py`, et l'aperçu `build_pack.hud_previews`, qui appelle `hud.favorites_background` : sans ça, `build_pack.py` s'arrête après avoir effacé le pack) |
| `skydefender:wand_lit`, `skydefender:wand_unlit` | le plugin n'échange pas la baguette (voir §1) | à garder si on veut un jour une pointe éteinte pendant la recharge du sort actif |
| `skydefender:fx/celeritas` | remplacé par l'équipement `skydefender:celeritas` (ailes portées) | à retirer |
| `skydefender:fx/umbra_porta_fantome`, `fx/umbra_porta_bloque` | Umbra Porta n'a pas d'aperçu de visée (10 portails placés au hasard) | à retirer, ou à utiliser pour montrer le premier portail |
| `skydefender:fx/zone/rouge` | aucune zone « interdite » n'est affichée | à garder (utile pour un futur aperçu de zone hostile) |
| `minecraft:anton`, `TITRE` / `TEAMS_GUI` / `OFFSET` / pastilles d'état, `INFO` / `DEATHS` (U+E012, U+E013) de `minecraft:custom` | le menu des équipes passe par `skydefender:lobby`, la sidebar par `skydefender:sidebar`, le chat par `Msg` | à retirer quand on nettoiera l'enum `Ressources` |
| sidebar : `icon.couronne`, `oeil`, `eclair`, `chateau`, `etoile`, `check`, `croix`, `seal.host` | jamais affichés | à garder en réserve |

## 14. Ajouts du 2026-11-22 (bordure, réapparition, pages Sorts et Règles)

| Identifiant | Usage dans le plugin |
|---|---|
| `skydefender:fx/brume` (`tools/resourcepack/extras.py`) | mur de brouillard de la bordure (`game/Borders`) : fond de 3 blocs de côté à l'échelle 1 (une couche), animé, raccordable avec ses voisins, en retrait derrière les volutes |
| `skydefender:fx/brume_voile_0` et `_1` (`tools/resourcepack/extras.py`) | voiles plats du brouillard, sur la limite et derrière : 3 blocs de côté, une moitié de la texture `fx/brume` chacun, posés en alternance |
| `skydefender:fx/brume_volute_0` à `_3` (`tools/resourcepack/extras.py`) | volutes du brouillard : plan de 3 blocs de côté, animé, affiché face au joueur (billboard), réparties en profondeur près de lui |
| police `skydefender:respawn` (`extras.py`) | écran de réapparition (`game/RespawnScreen`) et voile du lancement de partie (`LaunchGame`), en titre plein écran : U+E700 voile noir (4 px étirés sur 1024), U+E701 emblème au sablier (28 px, au-dessus du texte), espaces U+F300+k (−2^k) et U+F320+k (+2^k), k = 0..11 |
| fonds `settings_rules`, `spells`, `spell` de `skydefender:lobby` (`lobby_menu.py`) | page « Règles du jeu » (6 cartes comme les autres pages), liste des sorts (25 alvéoles, colonnes 2-6, rangs 0-4), réglage d'un sort (icône case 0, nom au rang 0, cartes recharge 9-21, coût 14-26, autorisé 27-39, réglage propre 32-44) |
| fond `settings_main`, calques `launch` / `cancel` | bouton Lancer réduit aux colonnes 2-6 ; cartes « Sorts » (colonnes 0-1, icône en 36) et « Jeu » (colonnes 7-8, icône en 44) |

Ces éléments ont été générés seuls (`python extras.py`, `python lobby_menu.py`) ; `build_pack.py` les reconstruit aussi (blocs 3b et 3e).

**Cinq nouveaux sorts (2026-11-22)** : la liste `spells` a maintenant **25 alvéoles** (colonnes 2-6, rangs 0-4 ; plus de mode d'emploi dessiné, il est dans l'infobulle) et la page `spell` a une 4e carte « réglage propre au sort » en (5, 3) : icône case 32, libellé écrit par le plugin au rang 3 (centré sur x = 142), [−] valeur [+] en 41-44 (valeur centrée sur x = 133). Icônes, police HUD et sons générés à part (icons/hud/gen_sfx), effets par `python fx_sorts.py`, menus par `python lobby_menu.py`.

## 15. Carte du Maraudeur en haut à gauche (`tools/resourcepack/maraudeur.py`, plugin `game/MarauderMap`)

Même principe que la carte du Dungeon Escape de PartyGames : titres de **deux barres de boss blanches** (invisibles, textures de `extras.py`) écrits dans la police `skydefender:maraudeur` de couleur exacte **#FFFEFD**, sans ombre ; le shader `minecraft:shaders/core/rendertype_text.vsh` (copie de la vanilla 26.1.2) déplace ce texte dans le coin haut gauche de l'écran, côté = 0,266 × hauteur de l'écran (0,38 réduit de 30 %, 2026-11-24), marge 4 px. Les deux barres doivent être **les deux premières** de l'écran (le plugin remet les autres après elles). Le texte #FFFEFD n'importe où ailleurs serait aussi déplacé : ne pas utiliser cette couleur.

| Codepoint | Contenu |
|---|---|
| U+F0000 + 512 × sprite + Y | sprite posé à la ligne Y du panneau (0 = haut), panneau de 256 × 256 texels |
| U+F800 + k / U+F810 + k | espace de +2^k / −2^k texels (k = 0..8) |

Avance d'un glyphe = largeur + 1. Barre 1 (fond) : lignes du titre en y = 3 ; barre 2 (icônes) : y = 22.

| Sprite | Barre | Taille | Rôle |
|---|---|---|---|
| 0-3 / 4-7 / 8-11 | 1 | 128 × 128 (Y = 0 ou 128) | fond de la bordure 200 / 350 / 500 : tuiles haut-gauche, haut-droite, bas-gauche, bas-droite de `maps/skydefender/sortie/carte/maraudeur_r<R>_256_icones.png` (disque de parchemin de rayon = bordure, transparent autour, filet d'encre, structures dessinées) |
| 12 | 1 | 15 | château |
| 13 | 2 | 9 | point bleu : autre défenseur (vu seulement par les défenseurs) |
| 14 | 2 | 9 | point doré : Maître de la Mort (porteur des 3 reliques), visible de tous sauf de lui-même |
| 15 + d | 2 | 15 | flèche du joueur, d = 0..15 = round(yaw / 22,5) mod 16 (0 = sud ; nord en haut de la carte) |

Position : pixel = (bloc − min) × 256 / (max − min + 1), même formule en x et en z, emprises (bornes incluses) : bordure 200 → −200..199, 350 → −350..349, 500 → −500..499 (`carte.yml`, `forme: ronde`). Le plugin prend le plus petit fond qui contient la bordure courante (`Borders.getRadius()`), 500 au-delà. Icône centrée sur la position, collée au bord du disque si elle en sort. **Pas de drapeau sur la carte** (on ne doit pas pouvoir le localiser).

Aperçus : `resourcepack/apercus/maraudeur/` (`r200.png`, `r350.png`, `r500.png`, `fleches.png`, `icones.png`).

## 16. Reliques de la Mort (`tools/resourcepack/reliques.py`, plugin `game/relics/`)

`python reliques.py` les (re)construit sans toucher au reste du pack ; `build_pack.py` l'appelle aussi (étape 4b, après l'écriture de `sounds.json`).

| Identifiant | Usage |
|---|---|
| `skydefender:relic/elder_wand` | Baguette de Sureau (`item_model` de la relique ; l'objet reste une baguette du plugin, mêmes commandes). Bois gris pâle, nœuds en chapelet |
| `skydefender:relic/resurrection_stone` | Pierre de Résurrection : bague d'or, pierre noire marquée du signe des Reliques |
| `skydefender:relic/invisibility_cloak` | Cape d'invisibilité, objet : cape suspendue vue de face (capuche rabattue, mantelet, agrafe d'argent, pans plissés ouverts sur la doublure) |
| équipement `skydefender:invisibility_cloak` | Cape portée (composant `equippable` posé par le plugin, case du plastron) : couche `humanoid` (dos et flancs couverts, devant ouvert avec col et agrafe, mantelet sur le haut des bras ; le reste transparent) + couche `wings` (les élytres repliées pendent des épaules comme une cape : plis, doublure sombre, ourlet irrégulier). Textures `textures/entity/equipment/humanoid/` et `wings/invisibility_cloak.png` |
| `skydefender:fx/relic_halo` | Halo d'objet légendaire au sol : anneau doré animé + colonne de lumière, `light_emission` 15. ItemDisplay posée par le plugin sur la relique (transform `NONE`, entité 0,49 bloc au-dessus de l'objet : l'anneau touche le sol) |

Sons (sous-titres FR/EN) : `skydefender:relic.pickup` (relique trouvée ou ramassée, joué à tous), `relic.resurrect` (Pierre : la mort et le retour, positionnel), `relic.cloak_on` (on enfile la cape, joué au seul porteur), `relic.master` (Maître de la Mort, joué à tous).

Modèles : `tools/resourcepack/blockbench/relic__*.bbmodel` (créés depuis `reliques.py` s'ils n'existent pas, puis font foi). Aperçus : `resourcepack/apercus/reliques/`.

Menu : fond `settings_relics` (thème argent sur nuit) de `lobby_menu.py`, ouvert depuis la 6e carte des Règles du jeu (« RELIQUES DE LA MORT », bouton OUVRIR).

## 17. Objets 3D de décoration, « meubles » (`tools/resourcepack/meubles.py`, plugin `furniture/`)

`python meubles.py` les (re)construit sans toucher au reste du pack (`--reset` RÉÉCRIT tous les `.bbmodel` depuis le code : les retouches Blockbench sont perdues) ; `build_pack.py` l'appelle aussi (étape 3c).

203 modèles `skydefender:furniture/<id>` (`item_model` d'un papier affiché par une ItemDisplay, transform `NONE`) : 153 meubles (dont `cheminette`, la cheminée de pierre du réseau de poudre de Cheminette, à poser contre un mur), leurs variantes de couleur et leurs états secondaires, et `cheminette_ile` (cachée, hors panel : garniture de la niche de la cheminée du château, posée par `game/Floo` ; ne pas la retirer). Planche d'ensemble : `resourcepack/apercus/furniture/catalogue.png`.

| Catégorie | Identifiants |
|---|---|
| Sièges (on s'y assoit) | `chaise`, `chaise_haute`\*, `tabouret`, `banc` (2 places), `banc_dossier` (2), `banc_long` (3), `banc_pierre` (2), `fauteuil`\*, `canape`\* (2), `trone`, `pouf` (violet), `pouf_rouge`, `pouf_vert`, `pouf_bleu`, `banquette_train` (2) |
| Tables | `table`, `table_longue` (2 cases), `table_banquet`\* (3 cases), `table_dressee` (3 cases, garnie), `table_ronde`, `table_basse`, `table_potions` (2 cases), `bureau` (2 cases), `lutrin`, `chevet`, `echiquier`, `plan_travail` (2 cases, garni), `etabli_forgeron` (2 cases) |
| Rangement | `armoire`°, `bibliotheque` (2 de haut), `bibliotheque_basse`, `etagere_potions`, `vaisselier`, `commode`°, `malle`°, `coffre_or`°, `vitrine`, `ratelier_armes`, `tonneau`, `tonneau_couche`, `caisse`, `sacs`, `etagere_murale`, `garde_manger` (2 de haut), `panier`, `comptoir` (2 cases), `presentoir_bonbons` (2 de haut), `etagere_farces` (2 de haut), `fut_biere`, `casiers_poste` (2 de haut), `sac_postal`, `valises` |
| Lits (on s'y allonge) | `lit`\*, `lit_baldaquin`\* (une case de large, deux de long vers l'avant) |
| Lumières (bloc de lumière posé)° | `bougeoir`, `chandelier`, `torchere`, `lustre` (suspendu), `applique` (murale), `candelabre_mural` (mural), `lanterne`, `brasero`, `bougies_flottantes`, `citrouille`, `cheminee` (2 cases), `fourneau` |
| Magie | `chaudron`, `chaudron_fumant`°, `pensine`, `globe`, `telescope`, `sablier`, `boule_cristal`, `pile_livres`, `fioles`, `choixpeau`, `balai`, `cage_hibou`, `perchoir_phenix`, `vif_dor`, `mandragore`, `crane`°, `harpe`, `miroir` |
| Décor | `coupe`, `armure`, `statue`, `gargouille`, `fontaine`, `colonne` (2 de haut), `rambarde`, `horloge`, `plante`, `vase`, `paravent`, `banniere_rouge` / `_bleue` / `_verte` / `_jaune` (murales, pendent sur 2 cases), `tapis_rouge` / `_vert` / `_bleu` / `_jaune` (2 × 2), `rideaux`\* (muraux, 2 de haut), `tapisserie` (murale, 2 cases), `tableau`, `tableau_dame`, `paysage` (2 cases), `trophee_cerf`, `bouclier_mural`, `sapin`, `cadeaux`, `baquet`, `seau`, `baignoire` (2 cases), `porte_manteau` (2 de haut), `bocaux_bonbons` et `chopes` (à poser sur une table), `soufflet`, `perchoir_hiboux` |
| Extérieur | `chariot_bagages`, `charrette` (2 cases), `brouette`, `puits` (2 de haut), `panneau` (2 de haut), `botte_foin`, `epouvantail` (2 de haut), `tente` (2 cases de large, déborde devant et derrière), `sac_couchage` (une case de large, deux de long vers l'avant, on s'y allonge), `feu_camp`°, `abreuvoir` (2 cases), `barque` (une case de large, trois de long : z de -1 à +1), `filet_peche` (2 cases), `casier_peche`, `etendoir` (2 cases), `niche_chien`, `citrouille_geante` (déborde de sa case), `pierre_tombale`, `croix_tombe` (2 de haut), `cercueil` (une case de large, deux de long vers l'avant), `tas_buches` (2 cases), `etal_marche` (2 cases, 2 de haut), `caisses_pile` (2 de haut) |
| Donjons | `ossements`, `squelette_enchaine` (mural, 2 de haut), `chaines` (suspendu, pend sur près de 2 cases), `cocon` (2 de haut avec son fil), `oeufs_araignee`, `statue_serpent` (2 de haut, yeux lumineux), `wagonnet`, `pioches` (dos au mur, lanterne allumée), `tas_or`, `cage_fer` (2 de haut), `autel` (2 cases, bougies), `sarcophage` (une case de large, deux de long vers l'avant), `ancre` (dos au mur), `barre_navire`, `hamac` (une case de large, deux de long, on s'y allonge), `amphore`, `stalagmites` (2 de haut), `toiles` (2 de haut, dans l'angle du mur du fond et du mur du côté −x du modèle, c'est-à-dire à droite de qui regarde l'objet de face) |

\* **Variantes de couleur** : l'identifiant nu est la version rouge, puis `<id>_vert`, `<id>_bleu`, `<id>_jaune` (ex. `fauteuil_bleu`, `lit_baldaquin_jaune`). Dans le panel, une famille n'occupe qu'une case : clic droit pour changer de couleur (champs `group` / `color` de furniture.json).

° **Deux états**, clic droit en jeu pour passer de l'un à l'autre (tout le monde, à tout moment) : lumières (dont `fourneau`), `feu_camp`, `chaudron_fumant`, `crane` ↔ `<id>_eteint` (le bloc de lumière suit) ; `armoire`, `commode`, `malle` ↔ `<id>_ouverte` ; `coffre_or` (ouvert) ↔ `coffre_or_ferme`. Les états secondaires se posent aussi par fichier (ex. `cheminee_eteint`), mais ne sont pas dans le panel (`hidden`). Champs `toggle` / `kind` (`fire`, `door`, `chest`, `drawer`) / `on`. Un état garde les zones de clic et les cases solides de son meuble de base.

Autres réactions au clic droit (champ `use`) : `horloge` (cloche), `harpe` (arpège), `chaudron` (bouillonnement), `choixpeau` (annonce une maison). Lits, `sac_couchage` et `hamac` (`lie`) : le joueur est assis sur le lit en pose allongée, il se relève en s'accroupissant.

**Ensembles** (section `sets` de furniture.json, `SETS` de meubles.py, onglet « Ensembles » du panel) : `coin_repas` (table et 4 chaises), `banquet` (table dressée et 2 longs bancs), `coin_cheminee`, `salon`, `coin_lecture`, `chambre`, `dortoir`, `bureau_etude`, `mur_livres`, `labo_potions`, `salle_trone`, `echecs`. Chaque pièce a une position et un yaw relatifs à l'ancrage, dans les axes d'un meuble ; une fois posées, ce sont des meubles ordinaires et indépendants.

**Aperçu fantôme** (`FurniturePreview`) : un éditeur qui tient un objet ou un ensemble voit, là où il vise, le ou les meubles tels qu'ils seront posés (ItemDisplay non sauvegardées, visibles de lui seul, contour vert, tag `skydefender_ghost`). L'aperçu et la pose passent par le même calcul (`Furniture.aim`).

Repère d'un modèle : case d'origine 0..16, sol en y = 0, **face avant vers -z** ; un objet mural a le dos en z = 16, un objet suspendu est accroché en y = 16 ; les meubles larges s'étendent vers +x (2 cases : x 0..32 ; 3 cases : x -16..32).

`src/main/resources/furniture.json` (écrit par `meubles.py`, lu par `FurnitureType`) donne pour chaque meuble, en blocs par rapport au point d'ancrage (centre de la case d'origine, au sol) et dans les axes du modèle : zones de clic (entités Interaction), assises, cases solides (blocs `barrier`, posés seulement si le meuble est droit sur la grille), source de lumière (bloc `light`), type de pose (`floor`, `wall`, `ceiling`).

En jeu : clic droit sur un siège pour s'asseoir, à tout moment de la partie et au lobby. Hauteur d'assise réglable par `furniture.seat-offset` de config.yml. Sens du corps sur un lit : `furniture.lie-yaw`.

Affichage (2026-12-02) : chaque meuble est affiché jusqu'à une distance qui dépend de sa taille (`furniture.view-distance.small` 32, `medium` 48, `large` 64 blocs, à 100 % de « distance des entités » ; taille tirée des zones de clic : moins de 1,3 bloc, moins de 2,2, au-delà) et reçoit une boîte de masquage qui évite de le dessiner hors du champ de vision (`furniture.culling`). Les modèles qui descendent sous leur point d'ancrage (bannières, tapisserie, chaînes) n'ont pas de boîte. Les meubles déjà posés sont réglés au chargement de leur morceau de carte (`Furniture.retuneAll`).

Zones de clic inutiles (2026-12-02, `furniture.hide-idle-zones`) : sur l'île, la zone de clic d'un meuble où l'on ne peut ni s'asseoir, ni rien ouvrir, allumer ou faire sonner n'est plus envoyée aux joueurs (`setVisibleByDefault(false)`) ; elle est montrée aux éditeurs autour d'eux, chaque seconde. Sous l'île elles restent, pour casser les meubles.

Niveau d'affichage par joueur (2026-12-03, `FurnitureDetail`, bouton « Meubles 3D » du livre des règles, gardé avec le joueur) : Normal ; Réduit (sans les petits objets qui n'ont ni case solide ni assise) ; Minimal (seulement les meubles à case solide). Le serveur cache au joueur les meubles écartés et leurs zones de clic (`hideEntity`). Un meuble à case solide n'est jamais caché. En mode édition, tout est montré.

`banquet_complet` (quatre couleurs) : table de banquet et ses deux bancs en un seul modèle, une seule zone de clic de 3 × 3, six places. Une place peut porter une 4e valeur dans `seats` : angle ajouté au sens du meuble (180 pour le banc d'en face). Avec une seule zone pour plusieurs places, on s'assoit à la place libre la plus proche de soi.

Végétation et rouages (3 décembre 2026, 216 objets au catalogue) : `buisson`, `buisson_fleuri`, `arbuste` (deux blocs de haut), `fougere`, `massif_fleurs`, `champignons`, `souche` et `rocher` (une case solide chacun) en catégorie Extérieur ; `engrenage` (mural) et `mecanisme_horloge` (au sol, deux cases solides en hauteur) en Décor. Posés par `maps/skydefender/meubles_chateau/verdure.py` et `tour_horloge.py`.

### Poser des objets sans être en jeu : `plugins/SkyDefender/furniture_import.yml`

Le fichier est appliqué au démarrage du plugin (ou depuis le panel « Objets 3D », bouton « Importer un fichier »), la carte est enregistrée dans le modèle, puis il est renommé `furniture_import.fait.yml`. Résultat dans la console (« Objets 3D : n posé(s), m retiré(s) »).

```yaml
clear:                                   # facultatif : retire d'abord tous les objets 3D de ces zones (blocs, bornes comprises)
  - {from: [-20, 200, -20], to: [20, 260, 20]}
place:
  - {type: chaise, block: [10, 215, -3], yaw: 90}        # case de bloc où poser (le meuble est centré dessus, sol = bas de la case)
  - {type: bougeoir, pos: [10.5, 216.0, -2.5], yaw: 0}   # position exacte : x/z du centre, y du sol (ex. sur une table : y + 1)
  - {set: coin_repas, block: [4, 215, -3], yaw: 180}     # ensemble prêt à poser : ancré sur son meuble principal, même sens de yaw
```

`yaw` = direction vers laquelle regarde la face avant : 0 sud (+z), 90 ouest (−x), 180 nord (−z), −90 est (+x), valeurs libres. Un siège tourné vers une table placée au nord de lui a donc `yaw: 180`. Un objet mural se pose dans la case d'air devant le mur, `yaw` = direction opposée au mur. Un meuble large s'étend à la gauche de quelqu'un qui le regarde de face.

`plugins/SkyDefender/furniture_placed.yml` liste tout ce qui est posé (`groupe;type;x;y;z;yaw`, tenu à jour par le plugin). Quand le modèle de carte est refait depuis une nouvelle carte, tout ce qu'il liste est reposé automatiquement.

**Carte du bas** (`maps/skydefender/meubles_carte.py`, 2026-11-29) : l'aménagement des maisons, boutiques, donjons et coins de nature est écrit en Python dans les coordonnées locales de chaque structure, vérifié contre les blocs de la carte régénérée (`meubles_outils.py` : case libre, sol dessous, mur derrière, pas deux meubles au même endroit), puis écrit dans `maps/skydefender/sortie/furniture_import.yml`. L'île du Sky Defender n'est jamais touchée.

Le fichier d'import accepte aussi une section `blocks` (faite avant tout le reste), qui sert à retirer les anciens meubles en blocs : `- {at: [x, y, z], set: air}` ou `- {from: [...], to: [...], set: "stone_brick_stairs[facing=south]"}`. Les retouches appliquées sont retenues dans `plugins/SkyDefender/furniture_blocks.yml` et rejouées, comme le registre des meubles, quand le modèle de carte est refait.

**En partie**, sur la carte du bas (sous `island-min-y`) : un joueur en survie casse un meuble en 3 coups (clic gauche sur le meuble ou sur son bloc invisible), et un meuble dont le support est détruit (sol, mur d'un meuble mural, plafond d'un meuble suspendu, meuble sur lequel il était posé), par un joueur, une explosion (Bombarda comprise), un piston, le feu ou un bloc qui tombe, tombe en morceaux. Baguette en main, le sort part toujours : le meuble ne répond que sans baguette. Assis ou allongé, tout coup ou sort reçu fait lever. Rien ne tombe au sol, et ni le registre ni le modèle de carte ne changent. Les meubles de l'île restent incassables.

Panel : neuf catégories sur la rangée du haut, l'onglet « Ensembles » est passé sur la rangée du bas (case 47).

## 18. Minerais spéciaux et Patronus (`tools/resourcepack/minerais.py`)

`python minerais.py` les (re)construit sans toucher au reste du pack (`--reset` : réécrit les `.bbmodel` des Patronus depuis le code) ; `build_pack.py` l'appelle aussi (étape 4c, juste après les reliques). Aperçus : `resourcepack/apercus/minerais/` (`blocs.png`, `objets.png`, `patronus.png` + `patronus_<id>.png`, `chargement.png`, sons `ores.*.ogg`).

### Blocs (le jeu n'a pas de Nether : on retexture des minerais du Nether)

| Bloc vanilla posé par le plugin | Devient | Textures remplacées (`assets/minecraft/textures/block/`) |
|---|---|---|
| `NETHER_QUARTZ_ORE` | Poudre de Cheminette : paillettes vert émeraude qui luisent, grains de suie, dans la pierre | `nether_quartz_ore.png` |
| `NETHER_GOLD_ORE` | Cristal de Patronus : éclats argent-bleu, halo lumineux, dans la pierre | `nether_gold_ore.png` |
| `CHISELED_NETHER_BRICKS` | Poudre de Cheminette, même motif dans la deepslate | `chiseled_nether_bricks.png` |
| `CRACKED_NETHER_BRICKS` | Cristal de Patronus, même motif dans la deepslate | `cracked_nether_bricks.png` |
| `RED_NETHER_BRICKS` | Éclat de pierre philosophale, même motif dans la pierre | `red_nether_bricks.png` |
| `ANCIENT_DEBRIS` | Éclat de pierre philosophale : éclats rouge sang / grenat dans la deepslate (même motif dessus et sur les côtés) | `ancient_debris_side.png`, `ancient_debris_top.png` |

16×16, fond = la vraie texture `stone` / `deepslate` lue dans le jar local (`%APPDATA%/.minecraft/versions/26.1.x`), pierre dessinée en code s'il manque. Les modèles de bloc vanilla (`cube_all`, `cube_column` pour `ancient_debris`) et les objets-blocs ne sont pas redéfinis : ils pointent déjà vers ces textures (l'objet en main / au sol prend donc le même aspect). Les noms et les particules de casse restent ceux du vanilla (le plugin renomme les objets qu'il donne). Les minerais ne brillent pas (pas d'émissif sans shader).

### Objets (`item_model`, icônes plates 32×32 `item/generated`)

| Identifiant | Objet |
|---|---|
| `skydefender:ore/floo_fragment` | Fragment de poudre de Cheminette : petit tas de poudre verte scintillante |
| `skydefender:ore/floo_powder` | Poudre de Cheminette : pot de terre plein de poudre verte qui fume |
| `skydefender:ore/patronus_crystal` | Cristal de Patronus : éclat de cristal argent-bleu en biais, petit cristal au pied |
| `skydefender:ore/philosopher_shard` | Éclat de pierre philosophale : éclat rouge sang taillé en biais |
| `skydefender:ore/philosopher_stone` | Pierre philosophale : brillant octogonal rouge, reflets, étincelles dorées |
| `skydefender:ore/happy_memory` | Souvenir heureux : petite fiole bouchée pleine de lumière argentée qui tourbillonne |

### Patronus 3D (ItemDisplay)

`skydefender:patronus/stag` (cerf), `patronus/otter` (loutre), `patronus/cat` (chat), `patronus/hare` (lièvre), `patronus/wolf` (loup), `patronus/swan` (cygne).

- À afficher dans une `ItemDisplay`, transformation d'objet `NONE` (défaut) ou `FIXED` (son affichage `fixed` est l'identité : même résultat). Échelle 1 ≈ taille réelle : cerf 1,4 bloc de haut (bois compris) pour 0,95 de long, loup 1,05 de long (0,65 de haut), chat 0,9 de long (0,75 de haut, queue comprise), loutre 1,2 de long (0,35 de haut), lièvre 0,95 de haut (oreilles comprises), cygne 1 de haut pour 1,1 de long. Le plugin peut agrandir l'ensemble par `setTransformation` (l'origine au sol reste au sol).
- **Origine** : le point de l'entité tombe entre les pattes, **au niveau du sol** (pattes en y = 8 du modèle, centré en x et z). Poser l'entité sur le sol, sans décalage vertical.
- **Direction** : la tête est vers **−z du modèle**, comme la face avant des meubles (§17). L'`ItemDisplay` faisant faire un demi-tour au modèle, le Patronus **regarde dans la direction du yaw de l'entité** (yaw 0 → sud, 90 → ouest, 180 → nord, −90 → est), comme une créature. À vérifier en jeu ; si ce n'est pas le cas, ajouter 180° au yaw.
- Aspect spectral : argent-bleu, haut clair, bas qui bleuit, voiles et étincelles, liseré blanc ; tous les cubes ont `light_emission` 15 et `shade: false` (pleinement lumineux, même de nuit). Opaques (pas de translucidité).
- Modèles : `tools/resourcepack/blockbench/patronus__<id>.bbmodel` (créés depuis `minerais.py` s'ils n'existent pas, puis font foi).

### Barre de chargement (police `skydefender:loading`)

Titre d'une **barre de boss blanche** (barre invisible, textures de `extras.py`), placée **sous** une autre barre de boss qui porte le texte (« Génération des minerais… »).

| Caractère | Rôle |
|---|---|
| U+E900 | cadre : bleu nuit étoilé, contour nuit, liseré doré (reflet en haut, repères à ¼, ½, ¾) |
| U+E901 … U+E928 | remplissage k/40 (k = 1..40, caractère U+E900 + k) : argent-bleu, dégradé, bord avant blanc ; transparent au-delà |
| U+E930 | espace (provider `space`) d'avance −183 = −(W + 1) |

- **W = 182 px** (largeur de la barre de boss), **hauteur 12**, **ascent 10** pour tous les glyphes bitmap (le haut du glyphe est 3 px au-dessus de la ligne du titre : la barre occupe la bande du titre et de la barre invisible, à ~8 px sous le texte de la barre du dessus). Zone de remplissage : x 3..178, y 3..8 (176 × 6 px) ; k/40 remplit `round(176·k/40)` colonnes.
- Titre à envoyer : `"" + (char) (0xE900 + k)` en police `skydefender:loading`, couleur blanche (défaut), **pour k = 1..40** ; **pour k = 0 : `""` seul**. Avance totale toujours W + 1 = 183 px : le titre centré tombe pile sur la barre et ne bouge pas (chaque glyphe de remplissage a un pixel d'alpha 1 dans sa dernière colonne pour garder la largeur 182).
- Conseillé : pas d'ombre de texte (`shadow_color` à 0, Adventure `ShadowColor.none()`) ; sinon une ombre sombre de 1 px apparaît en bas à droite du cadre. Ne pas utiliser la couleur #FFFEFD (réservée à la carte du Maraudeur, §15).

### Menu des paramètres (`lobby_menu.py`)

- Page **Récolte** (`settings_harvest`) : la 3e carte devient une action « MINERAIS / GÉNÉRATION » (bouton **OUVRIR**) qui ouvre la page Minerais (elle remplace la carte « MINERAIS BONUS », déplacée dans la page Minerais).
- Nouvelle page **Minerais**, fond `settings_ores` (thème `ores` : roche bleu nuit, liseré cristal), cartes dans l'ordre : 1 « QUANTITÉ MINERAIS » (num, valeur montrée par la jauge `ores_amount_0..10`), 2 « XP DES MINERAIS » (num), 3 « MINERAIS BONUS » (num), 4 « FRAGMENT DE CHEMINETTE » (num, points d'XP), 5 « PATRONUS DURÉE » (num), 6 « GÉNÉRER MINERAIS » (action, bouton **LANCER**). Même grille que les autres pages (cartes en 0/5, 18/23, 36/41, Retour en 49).
- Une carte action peut porter un 4e élément = libellé du bouton (`("action", l1, l2, "OUVRIR")`), « MODIFIER » par défaut.

### Sons (sous-titres FR/EN, fusionnés dans `sounds.json`)

| Événement | Quand |
|---|---|
| `skydefender:ores.moonstone` | Fragment de Cheminette absorbé (nom d'origine gardé) : souffle qui rentre, tintement cristallin |
| `skydefender:ores.patronus_summon` | Spero Patronum : souffle lumineux qui jaillit, accord argenté, étincelles |
| `skydefender:ores.patronus_fade` | le Patronus se dissipe : accord qui descend et s'efface |
| `skydefender:ores.philosopher_revive` | retour à la vie par la pierre philosophale, et au retour d'un éliminé : battement de cœur, accord chaud, cloche dorée |
| `skydefender:ores.generated` | fin de génération des minerais : carillon court de quatre notes |

## 19. Donjons : barre de vie du gardien du trésor (`tools/resourcepack/donjons.py`, plugin `game/Dungeons`)

Police `skydefender:boss`, dans le titre d'une **seule** barre de boss blanche (invisible). W = 182 px, hauteur 22, ascent 10.

| Caractère | Rôle |
|---|---|
| U+E900 | cadre, nom « GARDIEN DU TRÉSOR » gravé |
| U+E901 … U+E93C | vie restante k/60 |
| U+E960 | espace d'avance −183 |

Titre : cadre + U+E960 + remplissage (k ≥ 1), couleur blanche, sans ombre.

## 20. Gardiens des donjons : modèles 3D articulés et compétences des chefs (`tools/resourcepack/gardiens.py`, plugin `game/dungeons/`)

Chaque créature est un `.bbmodel` (`tools/resourcepack/blockbench/guard__<id>.bbmodel`, qui fait foi) dont les **groupes sont les pièces mobiles** ; le pivot du groupe est l'articulation. Formes initiales : `gardiens_formes.py` (`python gardiens.py --reset` les réécrit et écrase les retouches). Le pack reçoit **un modèle par pièce**, recentré sur son pivot :

- objet `skydefender:guard/<id>/<pièce>` (une texture par créature : `textures/item/guard/<id>.png`) ;
- `src/main/resources/gardiens.json` (écrit par le script, lu par `GuardData`) : échelle, pivots, pièce mère et angle de repos de chaque pièce, puis chef, monstres et compétences de chaque donjon.

Repère des modèles : pixels (16 = un bloc), pieds en y = 0, **face vers −Z**, main droite en +X. Dans le `.bbmodel`, décalage (8, −16, 8). Une pièce ne dépasse pas 24 px autour de son pivot (bornes Java).

Zombies et squelettes (18 modèles, depuis le 2026-12-02) : **style décharné**, toujours 6 pièces — `zombie()` et `skeleton()` de `gardiens_formes.py` (torse aux côtes en relief ou cage thoracique ouverte, crâne `gaunt_skull`, dos voûté par l'angle de repos de `body`). Les accessoires dessinés pour l'humanoïde carré y sont recalés par `GAUNT_FIT`. Matières peintes par `paint.paint_organic` : `flesh`, `gore`, `oldbone`, `rags`, avec un réglage après deux-points (`flesh:0.3` = plus de sang, `rags:torn` = bas déchiré, découpé par la transparence de la texture). Les illageois, les chefs et la ronce du Saule (`block_zombie`) gardent l'humanoïde carré. Anciens `.bbmodel` : `build/gardiens_avant_decharnes_20261202/`.

Noms de pièces compris par le plugin (`GuardSkins.pose`) : `body`, `head`, `arm_r`, `arm_l`, `leg_r` / `leg_l` / `leg_fr` / `leg_fl` / `leg_br` / `leg_bl` (jambes alternées), `sleg_r1`…`sleg_r4`, `sleg_l1`…`sleg_l4` et `stip_*` (cuisse et bout de chaque patte d'araignée, le bout a la cuisse pour parent), `neck` (cou du serpent), `tail`, et `fx` (pièce unique d'un effet de compétence). Toute autre pièce est affichée sans animation propre.

Yeux des araignées : `assets/minecraft/textures/entity/spider/spider_eyes.png` est remplacée par une texture vide (écrite par `gardiens.py`), parce que Minecraft dessine cette couche lumineuse même sur une araignée invisible et qu'elle dépasserait du modèle 3D. Toutes les araignées du jeu perdent donc la lueur de leurs yeux.

Affichage : le monstre de Minecraft reste le cerveau (hitbox, vie, déplacements, attaques) et devient invisible ; son armure est remplacée par les mêmes points d'armure, son arme reçoit le modèle vide `skydefender:menu/invisible`. Une ItemDisplay par pièce (contexte `fixed`, non enregistrée, marque `skydefender_gardien_modele`), **passagère du monstre**. Le nom du chef est une TextDisplay passagère elle aussi, posée au-dessus du modèle (`height` × `scale` de `gardiens.json`) ; la plaque de nom du monstre est masquée. Animations par transformation interpolée : marche, attaque, coup reçu (recul et éclair de lumière), incantation (bras levés), mort (chute puis disparition). Sans le pack, ou avec `dungeons.models: false`, les gardiens gardent leur apparence de Minecraft et les chefs n'ont pas de compétence.

Marques d'annonce : `guard/marque_cercle/fx` (rayon 8 px, agrandi au rayon de la compétence) et `guard/marque_ligne/fx` (16 px de long vers −Z, étirée à la longueur de la trajectoire).

Types de compétence (`ChiefSkills`) : **zone** (marque sous chaque joueur, trois au plus, puis l'effet surgit du sol ou tombe du ciel), **trait** (projectile lent en ligne droite, trajectoire montrée au sol une demi-seconde avant le tir), **ligne** (bande au sol devant le chef, puis l'effet la parcourt), **onde** (cercle autour du chef, puis déflagration). Réglages : `dungeons.models`, `dungeons.skills`, `dungeons.skill-damage`, `dungeons.skill-cooldown` ; `dungeons.debug: true` écrit le suivi dans la console.

| Donjon | Chef | Monstres | Compétences |
|---|---|---|---|
| `chambre_des_secrets` | Serpent-Roi (`chef_serpent_roi`, cerveau zombie) | skeleton → `ch_squelette`, zombie → `ch_zombie`, cave_spider → `ch_araignee` | Regard pétrifiant (ligne, `regard`, 4 dégâts) ; Crachat de venin (zone, `venin`, 3 dégâts) |
| `repaire_d_aragog` | Matriarche des Acromentules (`chef_matriarche`, cerveau spider) | spider → `ar_acromentule`, cave_spider → `ar_rejeton` | Jet de toile (trait, `toile`, 3 dégâts) ; Herse de chitine (onde, `pics_chitine`, 5 dégâts) |
| `cimetiere` | Fossoyeur (`chef_fossoyeur`, cerveau zombie) | zombie → `ci_zombie`, skeleton → `ci_squelette`, husk → `ci_goule` | Mains de la tombe (zone, `mains_tombe`, 4 dégâts) ; Lanterne des âmes (trait, `lanterne_ames`, 5 dégâts) |
| `maison_des_gaunt` | Héritier maudit (`chef_heritier`, cerveau vindicator) | zombie → `ga_zombie`, vindicator → `ga_possede` | Anneau maudit (onde, `anneau_maudit`, 4 dégâts) ; Serpent d'ombre (trait, `serpent_ombre`, 4 dégâts) |
| `mine_des_gobelins` | Contremaître gobelin (`chef_contremaitre`, cerveau vindicator) | vindicator → `mi_gobelin`, pillager → `mi_arbaletrier`, zombie → `mi_mineur` | Wagonnet fou (ligne, `wagonnet`, 6 dégâts) ; Pluie de pioches (zone, `pioches`, 4 dégâts) |
| `cabane_hurlante` | Loup-garou (`chef_loup_garou`, cerveau husk) | stray → `cb_spectre`, husk → `cb_goule` | Hurlement (onde, `hurlement`, 3 dégâts) ; Coup de griffes (ligne, `griffes`, 6 dégâts) |
| `saule_cogneur` | Rejeton du Saule (`chef_rejeton`, cerveau zombie) | spider → `sa_araignee`, zombie → `sa_ronce` | Racines (zone, `racines`, 4 dégâts) ; Branche cogneuse (ligne, `branche`, 6 dégâts) |
| `clairiere_des_centaures` | Centaure archer (`chef_centaure`, cerveau skeleton) | bogged → `cl_moussu`, skeleton → `cl_archer` | Pluie de flèches (zone, `fleches`, 5 dégâts) ; Charge (ligne, `charge`, 6 dégâts) |
| `cabanes_sur_pilotis` | Sorcière des marais (`chef_sorciere`, cerveau drowned) | drowned → `pi_noye`, bogged → `pi_vaseux` | Fiole de vase (trait, `fiole`, 3 dégâts) ; Geyser de vase (zone, `geyser`, 4 dégâts) |
| `tombeau_blanc` | Gardien de marbre (`chef_marbre`, cerveau husk) | skeleton → `to_garde`, husk → `to_momie` | Lame de lumière (ligne, `lame_lumiere`, 6 dégâts) ; Colonne brisée (zone, `colonne`, 5 dégâts) |
| `epave_de_durmstrang` | Capitaine noyé (`chef_capitaine`, cerveau drowned) | drowned → `ep_matelot` | Ancre (zone, `ancre`, 6 dégâts) ; Boulet (trait, `boulet`, 5 dégâts) |
| `village_des_etres_de_l_eau` | Chef des Êtres de l'eau (`chef_des_eaux`, cerveau drowned) | drowned → `vi_guerrier`, guardian → `vi_sentinelle` | Trident de nacre (trait, `trident`, 5 dégâts) ; Tourbillon (onde, `tourbillon`, 3 dégâts) |
| `grotte_inondee` | Strangulot ancien (`chef_strangulot`, cerveau drowned) | drowned → `gr_inferius` | Tentacule (zone, `tentacule`, 5 dégâts) ; Onde noire (onde, `onde_noire`, 4 dégâts) |

Aperçus : `resourcepack/apercus/gardiens/<donjon>.png`, `chefs.png`, `marques.png`.
