# À faire

## Avant la mise en production

**Version 1.9.8 (3 décembre 2026)** : presque finie, avec les garde-fous de test encore coupés. À réactiver pour la vraie version : `playtest: false` (minimum d'attaquants, maximum de défenseurs, victoire des défenseurs, fin quand il n'y a plus d'attaquant) et `ores.required-to-launch: true` (pas de départ sans minerais générés), dans `src/main/resources/config.yml` et dans le `config.yml` du serveur.

Le `config.yml` du serveur ne se modifie que **serveur arrêté** : il n'est pas relu en route, et le menu Paramètres réécrit tout le fichier.

- [ ] **Mode playtest** : repasser `playtest` à `false` dans `src/main/resources/config.yml` et dans `plugins/SkyDefender/config.yml` du serveur (limites d'équipes et victoire des défenseurs désactivées le 2026-11-30, à sa demande).

- [x] **Remise à neuf de la carte** : réactivée le 2026-11-29 (`template.reset-on-load: true`, nouveau nom de `reset-on-start` pour que l'ancien `false` du serveur ne compte plus).

- [ ] **Modèle de la carte** : vérifier que `plugins/SkyDefender/map` du serveur (réécrit par le mode édition le 2026-11-29 à 17h48) ne contient pas de dégâts de parties de test ; `map_backups` garde les trois versions précédentes.

- [ ] **Minerais obligatoires au lancement** : passer `ores.required-to-launch` à `true` dans `src/main/resources/config.yml` (et dans `plugins/SkyDefender/config.yml` du serveur). La partie ne pourra plus démarrer tant que les minerais n'ont pas été générés (Paramètres → Récolte → Minerais → Générer). Désactivé pendant le développement.

- [ ] **Réglages d'event** dans Paramètres : PvP 40, bordure à 60 min, rayon de départ 500 (203 au moins pour l'autel, 200 pour les départs au sol), rayon final 100 à 130, vitesse ~0,5, deathmatch 90, minerais ×3 ou ×4 (le serveur est resté à ×2) puis Générer.

- [x] **Donjons du serveur en ligne** : `dungeons.health: 1.0` et `dungeons.damage: 0.7` (affaiblis à sa demande le 2026-12-01), mis sur le serveur arrêté le 2026-12-02 à 11h22 ; copie d'avant : `config.yml.avant_gardiens_20261202`. `dungeons.debug` absent ou à `false`.

- [ ] **Kit de départ** enregistré (nourriture et outils), `spawn-protection=0` dans `server.properties`.

- [ ] **Protection à la réapparition** : c'est maintenant la durée de Force 5 et Résistance 5 (`def.respawn-power`, 5 s) ; `respawn-protection` ne sert plus qu'au revenant du cimetière.

- [ ] **Commit final** : `git ls-files src/main/java` en minuscules, sans `src/main.rar`. Le dépôt est public : rien n'y est poussé avant l'annonce du cimetière. L'adresse du serveur est sortie des fichiers (`tools/deploy_serveur.env`, ignoré par git). À décider à ce moment-là : les aperçus et images régénérables (`maps/skydefender/apercus`, `sortie/carte` et `sortie/serre`, `resourcepack/apercus` sauf `durees_musiques.json` : une trentaine de Mo), les restes de PartyGames (`tools/resourcepack/reference_partygames`, `tools/pilotage/carte.sh` et `lancer.sh`, la fin de `maps/MAPS_partygames.md`), `.gradle/` encore suivi (`git rm -r --cached .gradle`), et la version exacte de Paper (`26.1.2.build.+` prend la dernière à chaque compilation).

- [ ] Blockbench : `risky_eval` recoupé.

## Relecture complète du 1er décembre 2026 (à vérifier en jeu)

126 bugs corrigés et 24 règles précisées : codé, essayé automatiquement sur le serveur de test local, **déployé en ligne le 2026-12-01 à 22h27 (E3 et E4 à 23h47), pas encore vu en jeu**. Le détail et les essais à faire sont dans `relecture/tests-en-jeu.md`.

## Minerais (à vérifier en jeu)

- [ ] Multiplicateur ×1 = Minecraft normal : vérifier la densité ressentie (taux mesurés dans `OreKind.share`, répartis dans toute la roche sans favoriser les parois) et le temps de génération à ×10.
- [ ] Les morceaux de carte rechargés reçoivent à nouveau leurs minerais (le monde de jeu n'est pas sauvegardé) : vérifier qu'un minerai miné ne réapparaît pas.

## Trésors (à vérifier en jeu)

- [ ] Sens de course du Patronus autour du joueur (le modèle doit regarder dans le sens du mouvement).

## Ombres des morts (Pierre de Résurrection, à vérifier en jeu)

- [ ] L'ombre suit bien son maître et n'attaque que son adversaire du moment (jamais un allié secret).
- [ ] Le mannequin colle au zombie invisible sans saccades ; les coups et les sorts sur l'ombre la blessent.
- [ ] Un joueur protégé par son Patronus la tient à 3 blocs.

## Bugs de l'audit (à vérifier en jeu)

Corrigés dans le code, compilés, déployés en ligne le 2026-11-29 à 15h44, pas encore vus en jeu.

- [ ] Drapeau bas en deathmatch : le poser vers y = 141, passer en deathmatch, le prendre avec un attaquant : il ne perd pas de vie pendant les 5 s et gagne. S'il est frappé, la prise s'arrête et les dégâts reprennent.
- [ ] Pierre philosophale, attaquant (PvP actif) : mourir avec la pierre, même sur l'île, se déconnecter pendant les 4 s, revenir : on est en survie, à un endroit au hasard de la carte, dans la bordure et jamais sur l'île, avec la moitié de la vie.
- [ ] Pierre philosophale, défenseur : retour immédiat à son point de l'île, sans écran noir, avec la moitié de la vie et les 5 s de Force 5 et Résistance 5.
- [ ] Même essai avec une absence plus longue que `disconnect-grace` : on reste éliminé. Et un défenseur parti pendant son décompte normal réapparaît toujours sur l'île.
- [ ] Drapeau entouré de lave, feu, magma ou cactus : le preneur est blessé mais la prise continue ; coup, flèche et Avada Kedavra (même dans la lave) l'interrompent.
- [ ] Poser le drapeau à y = 257 : accepté ; à y = 258 : refusé avec un message.
- [ ] Bordure : mourir hors de la bordure avec la pierre (attaquant) : retour au sol, dedans. Une ombre ne se relève pas hors de la bordure et s'y dissout.
- [ ] Deathmatch sur une montagne au-dessus de y = 150, loin de l'île : on perd de la vie (message « rejoignez l'île ») ; sur l'île et ses îlots, jusqu'à 134 blocs du centre : rien.
- [ ] Episkey dans l'aura du Maître de la Mort : pas de soin pour l'ennemi terrifié.
- [ ] Skyvence : avant le PvP, titre seulement à moins de 20 blocs ; PvP actif : aucun titre, mais gâteau, son, confettis et chat.

## Bouclier du château (particules à vérifier en jeu)

- [ ] Panneaux 3D remplacés par des particules le 2026-12-01 (déployé en ligne le 2026-12-01 à 18h03) : densité, lisibilité, onde au contact, fissures et éclat.

Codé et compilé. Vérifié sur le serveur de test local (joueurs simulés) : attaquant refusé et reposé, défenseur libre, fissures et chute au PvP. Déployé en ligne le 2026-11-29 à 15h44 ; visuel jugé par l'utilisateur le 2026-12-01 (panneaux 3D retirés, refait en particules).

- [ ] Attaquant : monter une tour sous l'île, on bute vers y = 136, reposé sans dégâts, même en sautant ou en courant contre le mur depuis une tour extérieure.
- [ ] Attaquant : ni bloc posé ou cassé, ni coffre ouvert, ni seau dans le bouclier ; perle, Portus, Switch et Umbra Porta refusés.
- [ ] Défenseur : descend, remonte au feu de camp et casse une tour sans être gêné ; son seau de lave et sa TNT ne passent pas à travers.
- [ ] Flèches, trident (rendu), sorts et sable arrêtés dans les deux sens.
- [ ] Paramètres → Règles : cliquer l'icône de la 4e carte (ou dessous) bascule le bouclier, et l'icône change.

## Brouillard de bordure (nouveau visuel à vérifier en jeu)

Volutes en volume près du joueur, fond en une seule couche : codé et essayé sur le serveur local le 2026-12-01, déployé en ligne à 18h03, pas encore vu en jeu.

- [ ] Limite exacte tracée par des braises orange à moins de 40 blocs, volutes reculées (2026-12-01, essayé en local, déployé à 18h28) : lisible de près, en vol et sous terre, sans alourdir le visuel.
- [ ] Trois voiles plats ajoutés (sur la limite, +10, +20 blocs) devant le fond, avec les volutes (2026-12-01, essayé en local, déployé à 18h28) : raccords entre panneaux, volutes visibles à travers, FPS, charge avec 15 joueurs (environ 140 panneaux par joueur).

- [ ] Plus aucune couche plate de près ; apparition douce des volutes en approchant ; pas de bord net au ras du sol ; FPS corrects.

- [ ] Le mur se voit de loin, sans trou ni couture nette entre les panneaux, et sans à-coups quand on court ou qu'on vole.
- [ ] Réduction fluide ; sommet et bas du mur discrets.
- [ ] Dedans : on n'y voit presque plus, dégâts chaque seconde ; la vue revient en ressortant.

## Gagnant unique côté attaquants (à vérifier en jeu)

Codé et compilé, déployé en ligne le 2026-11-29 à 17h20, pas encore vu en jeu.

- [ ] Prise du drapeau à 2 attaquants ou plus : bandeau VICTOIRE et musique de victoire pour le preneur seul, DÉFAITE pour les autres attaquants et les défenseurs.
- [ ] Tableau des scores : première page VICTOIRE avec le vainqueur seul, les autres attaquants en DÉFAITE ; flèches entre les pages.
- [ ] Attaquant seul dans son camp : pas de page d'attaquants vide.
- [ ] Victoire des défenseurs (avec `playtest: false`, sinon elle ne se déclenche pas) : VICTOIRE pour tous les défenseurs.

## Prise du drapeau et chat (à vérifier en jeu)

Codé et compilé, déployé en ligne le 2026-11-29 à 17h20, pas encore vu en jeu.

- [ ] Deathmatch : la prise dure 5 s ; une prise commencée juste avant garde ses 12 s.
- [ ] Cape d'invisibilité : prise refusée ; la mettre pendant une prise l'interrompt.
- [ ] Coup encaissé par des cœurs d'absorption (pomme dorée), ou paré avec un bouclier Minecraft : la prise s'interrompt. Coup arrêté par Protego : elle continue.
- [ ] Apparition lancée par le preneur : la prise est perdue. Le drapeau ne se pose pas au-delà du rayon final de la bordure (sauf à son emplacement de départ, ou si la bordure est fixe).
- [ ] Imobulus, Expelliarmus ou Stupéfix sur le preneur : la prise s'arrête, même sans blessure ; impossible de la commencer dans cet état. Immunisé (deuxième contrôle d'affilée) : elle continue. Sous Patronus : elle s'arrête (il ne bloque pas les sorts).
- [ ] Titre « Traître » : un attaquant qui en élimine d'autres le reçoit (chat, médaille case 3, badge à côté du pseudo) ; personne si aucun.
- [ ] Chat : un attaquant est lu par tous, avec ou sans « ! » ; un défenseur n'est lu que par les défenseurs et les spectateurs, sauf avec « ! ».

## Livre des règles (à vérifier en jeu)

Déployé en ligne le 2026-11-29 à 17h22, pas encore vu en jeu.

- [ ] Clic droit (lobby et partie) : une fenêtre s'ouvre, « Ouvrir le wiki » ouvre https://dravenleroi.github.io/SkyDefender/ dans le navigateur, « Fermer » et Échap la ferment.

## Camp d'entraînement personnel (à vérifier en jeu)

Déployé en ligne le 2026-11-29 à 17h29, pas encore vu en jeu.

- [ ] Plusieurs joueurs entrent en même temps : chacun est seul dans sa cour, avec son mannequin, sans voir les autres.
- [ ] Ressortir puis revenir : la cour est remise à neuf (blocs, objets au sol).
- [ ] Tomber dans le vide ramène dans sa propre cour ; la porte ramène au lobby.
- [ ] Double clic à l'entrée, ou lancement d'une partie pendant la préparation : pas de joueur envoyé au camp.
- [ ] Rechargement du plugin : plus de blocage de 6 à 8 secondes.
- [ ] Première entrée : le menu se ferme, le titre « Votre camp se génère… » s'affiche puis disparaît à l'arrivée. Entrées suivantes : pas de titre.

## Cimetière (validé)

Testé en jeu par l'utilisateur et gardé tel quel (2026-12-01) ; les cas ci-dessous n'ont pas été confirmés un par un. À ne pas annoncer publiquement pour l'instant.

- [ ] L'autel se voit au milieu du cimetière (-150, 136), posé sur le sol, sans bloc de la carte modifié ; il revient après s'être éloigné.
- [ ] Clic droit (attaquant vivant) : têtes des attaquants éliminés connectés, prix et vie restante justes. Défenseur : refusé.
- [ ] Rituel de 10 s annoncé à tous avec une barre ; coup, éloignement, gel, désarmement, Stupéfix ou Cape : interrompu, rien n'est payé.
- [ ] Fin du rituel : 15 cœurs → 11,3 → 7,5 → 3,8 (valeurs affichées, arrondies), pas de 4e retour. La perte reste après une reconnexion, une mort et un retour.
- [ ] Le revenant a tout son stuff, armure et niveaux compris, sans Relique ; ses sorts appris ; 3 s de protection. Le stuff tombé reste au sol.
- [ ] Éliminé par déconnexion puis revenu sur le serveur : il peut être ramené avec son stuff, même s'il était parti pendant les 4 s de sa Pierre philosophale.
- [ ] Avada Kedavra sur un joueur qui a déjà payé : sa vie maximale revient à la bonne valeur après la malédiction.
- [ ] Refus pendant le deathmatch et quand le brouillard a recouvert le cimetière.
- [ ] Lobby : tout le monde a 10 cœurs ; partie suivante : 15 (`def.health`), sans perte.

## Donjons

- [x] Ouverture d'un coffre après la vague : testée en jeu par l'utilisateur et gardée (2026-12-01).

## Jamais listé (à vérifier en jeu)

- [ ] Gardiens et chefs : sens et hauteur des modèles 3D, animations, 1 ou 2 compétences par chef, barre de vie à moins de 28 blocs, loots des 13 donjons au niveau de la Chambre des Secrets.
- [ ] Coffre dont les abords sont bouchés : message « dégagez les abords », puis les gardiens apparaissent.
- [ ] Reliques : Baguette de Sureau (recharge et dégâts, passe au tueur), Cape (invisible, ni frappe ni sort, 1 s d'attente), reliques au sol indestructibles, recachées quand le brouillard les atteint.
- [ ] Maître de la Mort : aura à 8 blocs, lueur (y compris après avoir retiré puis remis la Cape), point doré sur la carte de tous.
- [ ] Deathmatch : annonces 10, 5, 3 et 1 min, drapeau visible à travers les murs, dégâts croissants, plus de vie bonus.
- [ ] Meubles sous l'île : 3 coups pour casser, tombent si leur support part ; assise, lit, objets posés dessus.
- [ ] Cheminée de descente et feu de camp : 5 s, défenseurs seulement.
- [ ] Carte du Maraudeur ronde : fond 500, 350, 200, flèche du joueur, coéquipiers pour les défenseurs seulement.
- [ ] Aucun succès (achievement) ne s'affiche. Bandeau du vocal d'annonce.
- [ ] Boussole des spectateurs : présente après une mort, une reconnexion et une arrivée en cours de partie.
