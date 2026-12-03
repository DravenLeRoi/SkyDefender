# Pack SkyDefender : proposition d'origine (brainstorm)

**Proposition de novembre 2026, réalisée.** La référence est `CONTRAT.md` ; seule la §2 (direction artistique, palette, couleurs des familles et des équipes) reste en vigueur. Le reste est gardé pour mémoire.

## 1. Ce qui existe aujourd'hui

L'ancien pack (crédité « Kearraa », installé à la main dans `.minecraft/resourcepacks/SkyDefender`, 47 fichiers, `pack_format` 64 périmé) contient :

- 13 icônes de sorts sur `minecraft:paper`, choisies par `custom_model_data` = **nom affiché du sort** (« Boule du Phénix »…). Si on renomme un sort, son icône disparaît.
- Une police `minecraft:custom` (U+E000 à U+E014) : logo, fond du menu des équipes, badges d'état (en attente, démarrage), icônes d'équipe.
- Styles mélangés : tailles de 21 à 32 px, pas de palette commune, une photo en guise d'icône (Skyvence).
- Manquants : **aucun modèle pour la baguette** (le code demande `wand`), pas d'icône pour Accio, Apparition, Celeritas, Switch ni Umbra Porta, pas de sons custom, pas de musique. Les glyphes `PLAYING`, `ENDING`, `HEART`, `DEATHS`, `TITRE` sont utilisés par le code mais absents de la police.
- Le serveur n'envoie pas de pack (`resource-pack=` vide dans `server.properties`).

## 2. Direction artistique proposée : « grimoire céleste »

- **Ambiance** : une île flottante la nuit. Bleu nuit profond, or ancien, parchemin, pierre grise. Les sorts apportent la couleur vive, une teinte par famille. Inspiration « école de magie », sans reprendre de blason, de logo ou de musique des films (tout est original).
- **Palette imposée** : 39 couleurs dans `tools/pixelart/palettes/skydefender.hex` (aperçu dans `apercus/palette_skydefender.png`) : ciel nocturne, bois/parchemin, or, pierre, puis feu, glace/foudre, vert maléfique, ombre violette, soin rose, vent.
- **Résolution** : 32 px par bloc partout, comme PartyGames (icônes 32×32, modèles 3D peints à 2 px par unité). C'est assez fin pour le détail des baguettes sans trop dénoter avec les blocs vanilla en 16 px.
- **Code couleur des familles de sorts** (le `Type` du code) : un cadre d'icône commun, un liseré par famille. Offensif = rouge-orangé, Défensif = or, Contrôle = violet, Mobilité = bleu ciel, Skyvence = rose. On reconnaît la famille d'un coup d'œil dans le menu radial et le livre.
- **Équipes** : on garde les couleurs du code (attaquants `#FF1B00`, défenseurs `#067CFF`), déclinées en blasons pixel « soleil/épée » et « bouclier/étoile ».

## 3. Liste priorisée

### P0 : le cœur du jeu (premier lot)

1. **Baguette 3D** (Blockbench, peinte par matériau : bois, manche gravé, embout). Deux états via `item_model` : normale, et « sort prêt » avec la pointe qui luit (texture animée). Option : l'état « en recharge » piloté par le cooldown vanilla de l'item (`minecraft:cooldown`), qui affiche en plus le balayage gris natif dans la barre d'action.
2. **15 icônes de sorts** au même style, cadre et liseré de famille : Accio, Apparition, Avada Kedavra, Episkey, Boule du Phénix, Imobulus, Fulgur Dumbledore, Lumos, Umbra Porta, Protego Maxima, Skyvence, Celeritas, Switch, Portus Instantum, Ventus. Plus les variantes « verrouillé » (grisé + cadenas) pour le livre.
3. **Icônes des menus** : livre des sorts, favoris, case vide, retour, coût en niveaux, déblocage, invisible (porteur d'infobulle).
4. **Sons de lancement des 15 sorts**, synthétisés (méthode `gen_sfx.py` : attaque, corps, queue), 2 à 3 variantes chacun, plus les impacts marquants (explosion Phénix, éclair Fulgur, gel Imobulus, crâne Avada, téléportation, soin). Mono, positionnels.
5. **Identifiants propres** : tout passe sous l'espace `skydefender:` avec `item_model` (ex. `skydefender:spell/accio`), indépendants des noms affichés. Le fichier `resourcepack/CONTRAT.md` liste chaque identifiant pour la session qui code le plugin.

### P1 : interface et effets

6. **Police HUD** (remplace `minecraft:custom`, mêmes caractères pour ne rien casser) : logo refait, badges d'état complets (attente, démarrage, en jeu, fin), icônes équipe/hôte/spectateur, cœur, mort, info. Plus une **jauge de recharge du sort équipé** dans la barre d'action (icône du sort + barre en 10 crans).
7. **Menus dessinés** (le fond dans le titre du coffre, comme `smash_menu.py`) : Livre des sorts façon grimoire ouvert, menu Favoris, menu des équipes.
8. **Menu radial** : cadre 3D autour des icônes (ItemDisplay) et halo de sélection.
9. **Effets des sorts en modèles 3D** (ItemDisplay, textures animées) en complément des particules : boule de feu du Phénix, crânes verts d'Avada, portail d'ombre d'Umbra Porta, dôme de Protego, pics de glace d'Imobulus, cercle runique au sol d'Episkey, tornade de Ventus.

### P2 : finitions

10. **Musiques originales** (FluidSynth + banque GeneralUser) : boucle de lobby (célesta, cordes, harpe, mystérieuse), boucle de combat, jingles victoire / défaite / début de partie.
11. **Drapeau de l'île** en 3D (l'objectif, aujourd'hui une bannière) et objets d'ambiance (feu de camp, etc.).
12. **Icône du pack** (`pack.png`) et description.

## 4. Technique

- Générateurs Python dans `tools/resourcepack/` sur le modèle de PartyGames (`models.py`/`paint.py` pour les modèles peints, `gen_sfx.py`, `gen_music.py`, `build_pack.py`). Le pack est entièrement régénéré par `build_pack.py`.
- Modèles 3D : écrits en code, puis retouchables dans Blockbench (le serveur MCP `blockbench` ne répond pas pour l'instant : Blockbench doit être ouvert avec le plugin MCP pour qu'on s'en serve).
- Icônes 2D : dessinées en code avec la palette, ou à partir d'images IA passées dans `pixelize.py` si tu en fournis.
- Format du pack : 84, comme PartyGames (même version 26.1.x). Le zip et l'envoi par le serveur seront à brancher côté plugin/Gradle.
- Limite : rien ne peut être testé en jeu de notre côté. On vérifie le JSON, les textures et les aperçus en image, pas le rendu dans le client.
