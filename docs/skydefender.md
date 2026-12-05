# SkyDefender : fiche de référence pour les réseaux

> Fiche tirée du code, de la config, des scripts de carte et du resource pack, remise à jour le **1er décembre 2026** (après la relecture complète du projet ; ces derniers changements sont en ligne depuis le soir même, **pas encore vus en jeu**). Version affichée par le plugin : **V1.9.8**. Cible : Minecraft / Paper **26.1.2**.

## À lire avant d'écrire un post

**Légende**
- Sans mention : lu directement dans le code ou la config.
- **[ÉQUIPE]** : réponse de l'équipe (29 novembre 2026). Elle prime sur le code pour la communication.
- **[DÉDUIT]** : conséquence logique du code, jamais constatée en jeu. Ne pas en faire une promesse.
- **[À VÉRIFIER]** : ambigu, introuvable, ou jamais confirmé en jeu. Ne pas publier sans réponse de l'équipe.
- ♥ = un cœur = 2 points de vie (PV).

**Précautions**

1. **Les réglages d'event [ÉQUIPE] diffèrent des valeurs par défaut du plugin.** Ils changent selon les parties : dire « en général ».

| Réglage | En event, en général [ÉQUIPE] | Défaut du plugin |
|---|---|---|
| PvP | **40 min** | 20 min |
| Début de la bordure | **1 h** | 10 min |
| Rayon de départ | **toute la carte** (500 blocs) | 150 |
| Rayon final | **plus que le château** (valeur exacte [À VÉRIFIER]) | 50 |
| Vitesse de la bordure | environ **0,5 bloc/s** | 2 blocs/s |
| Deathmatch | **1 h 30** | 60 min |
| Minerais | sans doute **×3 ou ×4**, pas encore fixé | ×1 |
| Joueurs | **une quinzaine** | libre |
| Durée visée | **entre 1 h 30 et 2 h** | aucune |

2. **Le serveur n'est jamais public [ÉQUIPE]**, comme tous les modes de jeu de l'équipe. On y joue en **event**, et l'IP n'est révélée qu'au moment de l'event. Ne jamais publier d'IP ni écrire « ouvert 24 h/24 ».
3. **« Codé » ne veut pas dire « éprouvé en partie ».** Les ombres, les gardiens 3D et beaucoup de correctifs sont listés « à vérifier en jeu » dans `TODO.md`. Le visuel du bouclier et du brouillard est **à revoir** : ne pas les filmer pour l'instant.
4. **La bordure est le brouillard rond [ÉQUIPE].** Ne pas parler de bordure carrée.
5. **Un seul attaquant peut gagner [ÉQUIPE]** : celui qui prend le drapeau. Codé le 29 novembre 2026 (VICTOIRE pour lui seul, DÉFAITE pour les autres attaquants), déployé le même jour, **pas encore vu en jeu**.

**À ne jamais écrire**

| Faux | Vrai |
|---|---|
| « Les attaquants gagnent en tuant tous les défenseurs » | Ils doivent **prendre le drapeau**, même s'il n'y a plus aucun défenseur |
| « Les attaquants gagnent tous ensemble » | **Un seul attaquant gagne** [ÉQUIPE] : celui qui prend le drapeau |
| « Les attaquants réapparaissent » | Une seule vie, sauf Felix Felicis (avant le PvP), Pierre philosophale (après) et totem d'immortalité trouvé dans un coffre |
| « Avada Kedavra tue d'un coup » | Retire 25 % de la vie **maximale**. La limite remonte ensuite, pas les cœurs perdus |
| « Expelliarmus fait lâcher l'arme » | L'objet reste en main mais devient inutilisable 3 s |
| « Protego renvoie les sorts » | Il les arrête, rien n'est renvoyé |
| « Celeritas fait voler » | Les ailes sont visuelles : c'est un sort de vitesse |
| « La Pierre de Résurrection ressuscite » | Elle relève **vos victimes** en ombres qui combattent pour vous |
| « Felix Felicis est une potion » | C'est une protection automatique, une fois par joueur |
| « La Carte du Maraudeur montre tout le monde » | Elle ne montre ni les ennemis, ni le drapeau, ni les reliques |
| « Expecto Patronum » | Le cri affiché est « Spero Patronum ! » |
| « On choisit son Patronus » | L'animal est tiré au hasard |
| « Rejoignez le serveur, voici l'IP » | Serveur privé, IP révélée seulement pendant l'event [ÉQUIPE] |
| « On monte sur un balai » | Aucun balai. On monte en **construisant** |
| « Le mode a des classes et des kits à choisir » | Deux camps, un seul kit de départ, des sorts à apprendre |

---

## 1. Pitch

**En 1 phrase**
> Un château flotte dans le ciel, quelques défenseurs y gardent un drapeau, et tous les autres doivent survivre, apprendre des sorts et construire leur chemin jusqu'à lui pour le voler.

**En 3 phrases**
> SkyDefender est un mode Minecraft qui oppose jusqu'à 4 défenseurs (par défaut), installés dans un château volant, à des attaquants lâchés au sol avec une seule vie. Pendant une quarantaine de minutes, tout le monde mine, s'équipe et dépense ses niveaux d'XP dans 19 sorts d'un univers inspiré de Harry Potter, tandis qu'un bouclier magique ferme l'île aux attaquants. Puis le bouclier éclate, le PvP s'active, et le premier attaquant qui tient 12 secondes près du drapeau gagne seul : les alliances ne durent qu'un temps.

*(La deuxième phrase compte les sorts payants. Le 20ᵉ, gratuit, est une blague d'anniversaire.)*

---

## 2. Principe et but du jeu

| | Défenseurs (bleu) | Attaquants (rouge) |
|---|---|---|
| **But** | Protéger le drapeau, ensemble | Prendre le drapeau **soi-même** |
| **Victoire** | Commune : plus aucun attaquant en vie | **Individuelle [ÉQUIPE]** : celui qui achève la prise (12 s près du drapeau) gagne seul |
| **Départ** | Dans la Grande Salle du château | Au sol, répartis sur le pourtour (détail ci-dessous) |
| **Places** | 4 max (réglable de 1 à 10) | Pas de limite dans le code |
| **Vies** | 3 (réglable de 1 à 10) | 1 |
| **Vie max** | 15 ♥ | 15 ♥ |
| **Mort** | Garde inventaire et niveaux, revient après 15 s | Éliminé, son stuff tombe |
| **Tirs alliés** | Désactivés | **Activés** : les attaquants peuvent se frapper et s'ensorceler |
| **Sur la Carte du Maraudeur** | Voient les autres défenseurs | Ne voient aucun autre joueur |

- **Défenseurs : victoire d'équipe. Attaquants : un seul vainqueur [ÉQUIPE].** Les alliances entre attaquants sont provisoires et la trahison est possible (tirs alliés actifs). Les attaquants n'ont **pas de chat d'équipe** [ÉQUIPE] : tout le monde lit leurs messages (déployé le 29 novembre 2026, pas vu en jeu).
- Les sorts, leurs coûts et leurs recharges sont **identiques** pour les deux camps.
- **Départ des attaquants** : en event (carte entière), **au sol**, sur des points répartis près du bord du disque (70 points prévus, à environ 480 blocs du centre). Avec une bordure de départ sous 200 blocs, ils partiraient du ciel, ou du sol sous l'île si ce point du ciel est dans le bouclier.
- **Spectateurs** : toute personne sans équipe, éliminée, ou arrivée en cours de partie. Une boussole dans l'inventaire permet de rejoindre un joueur, le drapeau ou l'île.
- **Hôte** : un opérateur du serveur, qui règle et lance la partie par le menu. Commande `/skydefender` (alias `/sd`, sans plugin.yml : posée et retirée par le plugin, voir `command/SkyDefenderCommand.java`) : `info` (panneau du joueur, aussi ouvert par le livre des règles : crafts, carte affichée ou non et sa taille ×0,5 / ×0,75 / ×1 / ×1,25 / ×1,5, tableau de droite, détail des meubles 3D, wiki ; voir `command/InfoMenu.java`, fonds dessinés par le pack comme les menus du lobby : menus `info`, `crafts` et `recipe` de `tools/resourcepack/lobby_menu.py`), `craft`, `sidebar` et `map` (raccourcis, choix gardé sur le joueur) pour tous ; `give` (baguette, minerais, blocs de minerai ; en partie, les trois Reliques de la Mort `baguette_sureau`, `pierre_resurrection`, `cape_invisibilite` : la relique reste unique, elle quitte son coffre, le sol ou son porteur), `revive` (là où le joueur est mort, Résistance 2 et Résistance au feu 15 s), `addlife`, `pvp`, `bordure`, `deathmatch` (qui active aussi le PvP s'il ne l'est pas) pour les opérateurs. La Carte du Maraudeur s'affiche aussi au lobby.

---

## 3. Déroulé complet d'une partie

Minutages **d'event, en général [ÉQUIPE]**. Les délais relatifs (annonces, fissures) viennent du code.

| Moment | Ce qui se passe |
|---|---|
| **Lobby** | Choix d'équipe, livre des règles, Livre des sorts, camp d'entraînement. L'hôte règle la partie et peut générer les minerais. |
| **Lancement : 10 s** | Compte à rebours dans le lobby. |
| **Voile : 5 s** | Écran noir. « Je jure solennellement que mes intentions sont mauvaises. » s'écrit lettre à lettre. Les équipes sont placées dessous. |
| **Révélation puis 5 s** | Le rôle s'affiche, joueurs figés sur un cercle de runes, spirale d'étincelles bleues ou rouges, « Préparez vos baguettes ». |
| **0 min** | « Que le méfait commence ! » Onde de feu, 3 éclairs sans dégâts près du château, fanfare. Niveaux d'XP à 0. |
| **0 à 30 s** | Tout le monde est invulnérable. |
| **0 à 10 min** | Feu et lave ne blessent pas. |
| **0 à 40 min** | **Préparation.** Pas de PvP. Bouclier levé. Les défenseurs peuvent déplacer le drapeau. Felix Felicis actif. |
| **39 min** | « Le PvP s'active dans 1 minute ! » Le bouclier se fissure. |
| **40 min** | **PvP activé.** Tout le monde est soigné entièrement, le bouclier éclate, le drapeau ne peut plus bouger, la musique de combat démarre. |
| **1 h** | **La bordure se réduit**, de toute la carte jusqu'au château, à environ 0,5 bloc/s. De 500 à 130 blocs, il faut 12 min 20 s ; jusqu'à 50 blocs, 15 min. Elle est donc en place entre **1 h 12 et 1 h 15** selon le rayon final [DÉDUIT]. |
| **1 h 20, 1 h 25, 1 h 27, 1 h 29** | Annonces du deathmatch (10, 5, 3 et 1 min avant). À 3 et 1 min, titre plein écran pour ceux qui sont hors de l'île. |
| **1 h 30** | **Deathmatch**, sans limite de temps ensuite. |
| **Victoire** | Annonce de 8 s (caméra tournante, feux d'artifice), tableau des scores pendant 30 s, puis tout le monde reste spectateur. |

- **Pas de chronomètre final** : ni match nul, ni victoire au temps. Le deathmatch force la conclusion.
- **La partie peut finir avant**, par exemple si tous les attaquants meurent pendant la préparation.
- **Format événementiel [ÉQUIPE]** : pas de retour automatique au lobby. Après le tableau, tout le monde reste en spectateur, c'est voulu.

---

## 4. Mécaniques et vraies valeurs

### 4.1 Le drapeau

- Bannière bleu clair, en **modèle 3D** avec le pack. Au départ, au fond de la Grande Salle (0, 192, 22).
- **Avant le PvP**, un défenseur le frappe pour l'obtenir en main, puis le repose où il veut sur l'île : hauteur de **140 à 257**, à **134 blocs** du centre au maximum, et **jamais au-delà du rayon final de la bordure**. Les îlots comptent. Il reste visible à sa place tant qu'il n'est pas reposé.
- **Après le PvP**, plus aucun déplacement.
- **Prise** : un attaquant frappe le drapeau, puis reste à **4 blocs** au plus pendant **12 s** (réglable de 3 à 60), ou **5 s en deathmatch** [ÉQUIPE]. Impossible sous la Cape d'invisibilité, Protego autorisé [ÉQUIPE]. Les 5 s et le blocage de la Cape sont déployés, pas vus en jeu.
- Tous les joueurs voient la **barre de progression** et l'annonce « X prend le drapeau ! Il reste 12 s pour le blesser ou le repousser. »
- **Interrompt la prise** : tout dégât réel (coup, flèche, sort, chute, explosion, monstre, noyade, brouillard), même un coup **paré au bouclier** [ÉQUIPE], être gelé, désarmé ou stupéfixé [ÉQUIPE], lancer Apparition, mettre la Cape d'invisibilité, s'éloigner, mourir, se déconnecter. Il faut alors tout recommencer.
- **N'interrompt pas** : lave, feu, magma, cactus, feu de camp, baies, stalagmite, ni un coup arrêté par Protego.
- **Un seul preneur à la fois.** Les autres attaquants peuvent le couvrir… ou l’arrêter, puisqu’un seul gagne.
- Le bloc du drapeau et son support ne se cassent pas et n'explosent pas. Les pistons sont neutralisés à 15 blocs.

### 4.2 Le bouclier du château

- Actif **du départ jusqu'au PvP** (40 min en event), désactivable. Cylindre de **136 blocs** de rayon, à partir de la couche **138**, **sans plafond**.
- **Attaquants** : ne peuvent ni entrer, ni y poser, casser ou ouvrir quoi que ce soit, ni s'y téléporter (perles, Portus, Switch, Umbra Porta). Un attaquant qui entre est reposé à son dernier point sûr, **sans dégâts**.
- **Défenseurs** : passent librement. Leur lave et leur TNT, elles, ne traversent pas.
- Flèches, sorts, explosions, sable, liquides et pistons sont bloqués **dans les deux sens**.
- Les attaquants peuvent **construire leur tour en dessous** pendant la préparation.
- Dernière minute : panneaux qui vacillent et étincelles. Au PvP : gerbes sur tout le pourtour, 6 éclairs sans dégâts, bruit de verre brisé.

### 4.3 Accès au ciel

- **Attaquants** : aucun ascenseur, balai ni portail prévu. Il faut monter en construisant, en s'aidant éventuellement des sorts de déplacement.
- **Défenseurs, descendre** : la cheminée aux flammes vertes, devant le château, marche comme celles du réseau : clic droit avec une **poudre de Cheminette**, menu, arrivée dans la cheminée choisie. Plus de descente gratuite.
- **Défenseurs, remonter** : rester **5 s** sur un **feu de camp** allumé, partout **sauf sur l'île**. Celui qu'un joueur a posé est détruit à l'arrivée (ceux du décor restent), ses dégâts sont annulés. Effet de flammes vertes façon cheminette. Ce que des joueurs ont posé autour du point d'arrivée est détruit.
- Quitter la zone annule. Aucune recharge, aucun coût, utilisable aussi après le PvP. Être frappé ou contrôlé n'annule pas.
- **Réseau de cheminées (poudre de Cheminette)** : toute cheminée 3D « cheminette » (vraie cheminée de pierre adossée à un mur, flammes vertes et texte flottant, incassable, cases pleines) posée sous l'île en fait partie, plus celle de l'île (une poudre, pas de menu : cheminée du sol au hasard), nommée d'après la structure la plus proche. Clic droit avec une poudre : flammes vertes 8 s, menu des destinations, 3 s de tourbillon devant l'âtre, puis le voyage. Pendant les 8 s, n'importe qui suit sans poudre. **1 fois sur 10** (`floo.wrong-percent`), arrivée ailleurs. **L'île** : interdite aux attaquants avant le PvP (jamais par erreur non plus) ; après, **2 poudres** pour un attaquant qui la choisit, 1 s'il y tombe par erreur ; arrivée devant la cheminée de l'île ; les défenseurs sont prévenus **3 s avant**. Pas de départ dans les 5 s après un coup ; un coup, un contrôle ou s'éloigner pendant le tourbillon annule (poudre perdue). Seau d'eau : cheminée éteinte 2 min. Fermé en deathmatch, cheminée dans le brouillard hors service.

### 4.4 Mort et réapparition

- **Défenseur avec des vies** : écran noir, sablier et décompte de **15 s** ; ni vue, ni chat. Puis retour à la Grande Salle, toujours au même point, avec **5 s de Force 1 et de Résistance 2** [ÉQUIPE], même s'il attaque. Un **feu d'artifice** y détruit les blocs et les liquides posés par des joueurs, à 3 blocs autour.
- **Éliminé** : spectateur. Il garde une discussion réservée aux spectateurs et ne peut pas renseigner les vivants par le chat du jeu. Les messages privés (`/msg`, `/tell`, `/w`, `/me`) sont coupés pour tous pendant la partie.
- **Kill indirect** : le dernier adversaire à vous avoir touché dans les **10 s** est crédité (chute, vide…).
- Un éclair sans dégâts frappe le lieu de chaque mort.
- **Déconnexion** : **5 min** pour revenir (réglable de 0 à 30), sinon éliminé ; son stuff ne tombe pas, ses reliques tombent à ses pieds. Même délai pour qui part pendant le lancement.

### 4.5 Bordure : le brouillard rond

- **En event [ÉQUIPE]** : départ à 1 h, de toute la carte jusqu'au château, environ 0,5 bloc/s. Rayon final exact **[À VÉRIFIER]**. Défaut du plugin : 150 → 50, minute 10, 2 blocs/s.
- Mur de brouillard rond et **traversable**, de la couche -10 à 270. Dedans : cécité et dégâts **chaque seconde** de 1 PV + 0,2 PV par bloc d'enfoncement, plafonnés à 20 PV.

### 4.6 Deathmatch (1 h 30 en event, 60 min par défaut)

- **Plus de vies bonus** : tout défenseur restant n'a plus qu'une vie.
- **Drapeau révélé à tous** : coordonnées dans le chat, contour visible à travers les murs, faisceau vertical.
- Sous la **couche 150**, ou à plus de **134 blocs** du centre, on perd de la vie : 1 ♥ toutes les 5 s pendant 30 s, puis de plus en plus vite et fort, jusqu'à **50 % de la vie max toutes les 2 s** après 3 min.
- Remonter en zone sûre remet ce compteur à zéro. Pendant la prise du drapeau, ces dégâts sont en pause.

### 4.7 Survie et récolte (en partie)

| Mécanique | Valeur par défaut |
|---|---|
| Kit | Variable selon les parties, possiblement juste de la nourriture et des outils [ÉQUIPE]. Le code en retire toute baguette (elle se fabrique) et y ajoute le livre des règles |
| Arbres | Abattus d'un coup, 128 bûches max ; accroupi = un seul bloc |
| CutClean | Fer et or fondus, viandes cuites ; les zombies donnent un steak cuit |
| Butin | Diamant, or, redstone, lapis **×2** |
| Autres | Cuir ×2, flèches de squelette ×3, gravier : +1 flèche, sauf s'il a été posé par un joueur |
| Pommes | 5 % par feuille (les feuilles ne donnent rien d'autre) |
| Outils | Efficacité III et Solidité III d'office (pioches, haches, pelles, houes, cisailles) |
| Monstres et chutes | Dégâts divisés par 2, toute la partie. Les gardiens de donjon frappent plus fort (×0,7 de Minecraft) |
| Faim | Deux fois plus lente |
| Régénération naturelle | **Aucune** (ultra hardcore) : pommes dorées, potions et sorts soignent toujours |
| Monstres absents | Creeper, phantom, ghast, vex, blaze, breeze |
| Nether | Portails désactivés |
| Chat | Défenseurs : entre eux, `!` pour parler à tous. Attaquants : lus par tout le monde [ÉQUIPE] |

**Felix Felicis** : avant le PvP, la **première mort** de chaque joueur due à l'environnement ou aux monstres est annulée. Retour à **4 ♥**, 8 s de Régénération II et de Résistance au feu, animation de totem.

### 4.8 Minerais

- Aucun minerai naturel sous la carte : le plugin les **sème au hasard dans toute la roche** (densité de Minecraft normal à ×1), quand l'hôte clique sur « Générer » dans le lobby. Ce n'est **pas automatique**, et une partie peut démarrer sans.
- Quantité **×1 à ×10** : sans doute **×3 ou ×4** en event, pas encore fixé [ÉQUIPE] (défaut ×1). Les minerais spéciaux, eux, restent **toujours à ×1**. XP réglable de 0 à 500 %.
- L'île a ses propres filons fixes : fer, or, lapis, diamant.

| Minerai spécial | Où | Ce que ça donne |
|---|---|---|
| **Fragment de poudre de Cheminette** (56 % des spéciaux) | Couches hautes surtout, plus **176 blocs posés dans la carte de l'île** (38 en surface en 6 veines qui scintillent, 138 sous la surface en 26 veines à creuser ; surface : roche visible de roche visible au bord des chemins, `minerais_ile.csv`, là à chaque partie sans générer, étincelles vertes) | Clic droit : **27 points** d'XP (niveau 0 → 3) ; **2** fragments = une **poudre de Cheminette** |
| **Cristal de Patronus** (42 %) | Milieu surtout | **8** cristaux = un **Souvenir heureux** |
| **Éclat de pierre philosophale** (2 %) | Milieu et profond | **3** éclats = une **Pierre philosophale** |

Tous ensemble, les spéciaux sont cinq fois moins présents que le diamant.

- **Souvenir heureux → Patronus** : 30 s, absorbe **50 %** des dégâts jusqu'à **6 ♥** (sauf brouillard, deathmatch, noyade, étouffement, faim et vide), arrête flèches et boules de neige, tient les ombres à 3 blocs, immunise à l'aura de terreur. Un seul à la fois. **Ne bloque pas les sorts** et ne protège pas la prise du drapeau. Animal 3D parmi 6, tiré au hasard par joueur : cerf, loutre, chat, lièvre, loup, cygne.
- **Pierre philosophale** : mort annulée, retour avec **50 %** de la vie. Un **défenseur** revient aussitôt à son point de l'île ; un **attaquant**, après **4 s**, à un endroit au hasard de la carte, hors du brouillard et jamais sur l'île [ÉQUIPE]. **Seulement une fois le PvP actif et avant le deathmatch.** Il suffit de l'avoir dans l'inventaire. Fonctionne pour les deux camps, ne coûte pas de vie, ne compte pour personne. Annonce anonyme à tous : « quelqu'un échappe à la mort… »

### 4.9 Les Reliques de la Mort

Trois objets **uniques**, cachés à chaque partie dans les coffres de **trois structures différentes**, si possible dans la bordure.

| Relique | Effet |
|---|---|
| **Baguette de Sureau** | Sorts rechargés **30 %** plus vite (tenue en main), dégâts des sorts **+15 %** |
| **Pierre de Résurrection** | Les joueurs que vous tuez après le PvP se relèvent en **ombres** : 15 s, 2 à la fois, 10 ♥, 2 ♥ par coup. Elles portent le skin de la victime et n'attaquent que votre adversaire du moment (frappé, ou qui vous a frappé, depuis moins de 5 s) |
| **Cape d'invisibilité** | Portée à la place du plastron : corps, armure, objets et pseudo invisibles, des joueurs comme des créatures. Interdit de blesser un joueur ou de lancer un sort, plus 1 s d'attente après l'avoir retirée. **On peut quand même vous toucher**, mais pas avec un sort qui choisit seul sa cible (Fulgur, Switch, Accio, Apparition) |
| **Les trois : Maître de la Mort** | Aura de **8 blocs** : ennemis en Lenteur I et sans régénération. Ombres deux fois plus longues. En échange, il **brille** et apparaît en **point doré** sur la carte de tous |

- Découverte et changement de main sont annoncés à tous **sans nom ni lieu**.
- On ne peut pas les ranger dans un coffre. Au sol, elles sont indestructibles.
- À la mort : la Baguette va directement au joueur crédité ; la Pierre et la Cape tombent. À la déconnexion, toutes tombent aux pieds du joueur.
- Le Maître de la Mort **ne gagne pas la partie** pour autant. Son aura touche tous les autres joueurs ; seul un Maître **défenseur** épargne son équipe.

### 4.10 Scores et titres de fin

- Titres : **MVP**, **Meilleur duelliste** (éliminations), **Gardien du drapeau** (temps à moins de 8 blocs, défenseurs), **Sorcier le plus actif** (sorts lancés), **Traître** (attaquants éliminés par un attaquant ; pas vu en jeu).
- Score MVP : 3 pts par kill, 1 pt par 4 ♥ infligés, 1 pt par minute près du drapeau, 1 pt par 10 sorts.

---

## 5. Rôles et sorts

**Pas de classes ni de kits à choisir.** Chaque joueur compose son style avec les sorts qu'il apprend.

| Nom | Rôle | Capacités | Effets |
|---|---|---|---|
| **Défenseur** | Garde du château | Déplace le drapeau avant le PvP, voyage par feu de camp, traverse le bouclier, voit ses alliés | 15 ♥, 3 vies, protégé des tirs alliés |
| **Attaquant** | Assaut | Seul à pouvoir prendre le drapeau | 15 ♥, 1 vie, tirs alliés actifs |
| **Spectateur** | Public | Suit les joueurs à la boussole, lit les chats | Hors jeu |

### Fonctionnement de la magie

- Tous partent à **0 niveau**, sans baguette (elle se fabrique), avec un seul sort gratuit (Skyvence). On **achète** les sorts avec des niveaux d'XP. Aucun mana : lancer ne coûte que la recharge.
- **4 cases** de sorts, modifiables à volonté.
- **Clic droit** : lancer. **Accroupi + molette** : changer de sort. **Jeter (Q)** : roue 3D des sorts et Livre des sorts.
- Tout apprendre coûte **124 niveaux**.
- **Anti-enchaînement** : un 2ᵉ contrôle (Expelliarmus, Stupéfix, Imobulus, Ventus, Accio, Switch) moins de 5 s après la fin du premier rend immunisé aux suivants, pendant ce contrôle puis 5 s.
- Avant le PvP, les sorts n'affectent aucun ennemi et ne détruisent pas le décor.
- Les sorts appris restent acquis après une mort.
- Désarmer ou stupéfixer quelqu'un n'annule pas ce qu'il a déjà lancé. Un joueur gelé ne peut lancer ni Portus, ni Apparition, ni Switch, ni passer un portail.
- Baguette : 1 diamant et 2 bâtons, en diagonale. Aucune n'est donnée, ni au départ ni après un revive.

### Les 20 sorts

| Sort | Niveaux | Recharge | Rôle | Effet réel |
|---|---|---|---|---|
| **Lumos** | 3 | 30 s | Info | 5 s : vous seul voyez tous les joueurs et les créatures en surbrillance à 15 blocs, même à travers les murs. Contrecoup : cécité 1 s |
| **Celeritas** | 3 | 35 s | Mobilité | Vitesse +100 %, qui décroît sur 10 s. Ailes visuelles |
| **Protego** | 4 | 18 s | Défense | Bulle de 2,5 s : arrête coups, projectiles, explosions, sorts hostiles. Pas la chute, le feu ni la lave |
| **Portus Instantum** | 5 | 25 s | Mobilité | Téléportation jusqu'à 12 blocs, jamais à travers un mur |
| **Accio** | 5 | 30 s | Contrôle | Attire joueurs ennemis, créatures **et objets au sol** à 8 blocs |
| **Ventus** | 5 | 20 s | Contrôle | Tornade de 5 s, posée jusqu'à 30 blocs : aspire les ennemis et les créatures à 5 blocs |
| **Expelliarmus** | 5 | 15 s | Contrôle | Trait de 30 blocs : 3 s sans sorts, coups ni tirs |
| **Reparo** | 5 | 25 s | Défense | Répare les blocs cassés depuis moins de 90 s : rayon 4, 64 blocs max, portée 30 |
| **Switch** | 6 | 40 s | Contrôle | Échange de place avec un ennemi ou une créature à 15 blocs |
| **Boule du Phénix** | 6 | 12 s | Attaque | Boule de feu explosive (puissance 3) ; casse et enflamme après le PvP. Dégâts précis **[À VÉRIFIER]** |
| **Stupéfix** | 6 | 20 s | Contrôle | Trait de 30 blocs : 2 s immobile, sans sorts ni coups |
| **Bombarda** | 7 | 20 s | Attaque | Trait explosif de 40 blocs : rayon 2,5 pour les blocs, 4 pour les joueurs, jusqu'à 3 ♥, détruit le décor après le PvP |
| **Episkey** | 8 | 40 s | Soin | Zone de rayon 3 pendant 5 s : 1 ♥/s, pour **tous**, ennemis compris |
| **Imobulus** | 8 | 30 s | Contrôle | Gèle le sol et les ennemis à 10 blocs pendant 2,5 s. Ils peuvent encore frapper et lancer |
| **Fulgur Dumbledore** | 8 | 60 s | Attaque | Éclair à 10 blocs qui rebondit : 4 cibles max, 4 / 3,5 / 3 / 2,5 ♥ avant réductions |
| **Umbra Porta** | 8 | 90 s | Mobilité | Jusqu'à 10 portails reliés par paires, rayon 30, 20 s, utilisables par tous |
| **Apparition** | 10 | 50 s | Assaut | 1 s invisible et invulnérable, puis dans le dos d'un ennemi à 20 blocs. Cible prévenue, puis +25 % de dégâts subis pendant 5 s |
| **Protego Maxima** | 10 | 45 s | Défense | Dôme fixe, rayon 4,5, 8 s : arrête les projectiles et traits entrants. Les joueurs passent |
| **Avada Kedavra** | 12 | 35 s | Malédiction | 3 crânes : −25 % de vie max, 1 ♥ de maximum rendu toutes les 5 s, mais les cœurs perdus restent vides. Interrompt la prise du drapeau |
| **Bon anniversaire Skyvence !** | 0 | 60 s | Fun | Gâteau 3D, confettis, message à tous. Aucun effet de combat |

---

## 6. La carte

> Décrit la carte **produite par les scripts** (23 novembre 2026). La carte en ligne est retouchée en jeu : quai et train de la gare abaissés d'un bloc, tour de l'horloge retirée du hall, guichet en U, viaduc à l'est de la gare. **[À VÉRIFIER]** avant de décrire un autre détail.

### Vue d'ensemble

- Disque de **500 blocs de rayon**, entouré de montagnes de décor. **En event, toute la carte est jouable au départ [ÉQUIPE].**
- **7 biomes personnalisés**, en quadrants autour du parc central.
- **18 structures**, **85 coffres**. Dans 13 lieux, les 52 coffres sont **scellés** : une vague de gardiens surgit à 10 blocs, menée par un chef dans les meilleures salles, et le coffre s'ouvre quand le dernier est vaincu (35 salles, 30 chefs). Au lancement, ces coffres sont mis au niveau de la Chambre des Secrets : 26 communs, 15 moyens, 15 rares et 29 très rares en tout. **Aucun générateur de monstres.** Grottes sur toute la carte, jusqu'à y = 0.
- Aucune potion dans les coffres. Les très rares peuvent contenir diamants, équipement en diamant enchanté, totem ou pomme de Notch.

### L'île du château (couche 143 et plus)

- Grand château gothique et **terrain de Quidditch** aux tribunes colorées.
- **Grande Salle** : départ des défenseurs, drapeau derrière l'estrade.
- **Trois îles nues** flottantes (nord, est, sud), sans pont. Il faut construire pour les rejoindre. Elles **seront décorées plus tard [ÉQUIPE]** : ne pas les présenter comme finies.
- **Décor magique** : immense cercle runique dans le ciel (y = 300), anneaux de glace inclinés, sceaux géants (dont le signe des Reliques), cristaux sous l'île.
- Ne pas parler de château de Noël, de remparts, de Tour d'Astronomie ni de ponts vers les îlots : cette version n'est plus construite.

### Zones au sol

| Zone | Lieux | Coffres (C commun, M moyen, R rare, TR très rare ; raretés de la carte, avant la mise à niveau du lancement) |
|---|---|---|
| **Centre**, parc | Cercle de pierres | 0 |
| | Cabane de Hagrid | 2C |
| | Saule Cogneur (décor, cave sous les racines) | 1C 1M |
| | **Chambre des Secrets** : visage géant, chef « Serpent-Roi » | 2M 2R **3TR** |
| **Nord-ouest**, montagnes | **Pré-au-Lard** : village enneigé, boutiques, passage secret | 19C 6M |
| | Cabane hurlante | 1C 2M 1R |
| | Gare et train rouge | 3C 1M |
| **Nord-est**, Forêt Interdite | **Repaire d'Aragog** : cocons, araignée sculptée, chef « Matriarche des Acromentules » ; le fond est une seule salle | 2M 3R |
| | Clairière des centaures | 1C 2M |
| | Voiture volante bleue contre un chêne | 2C |
| **Sud-est**, Lac Noir et marais | Cabanes sur pilotis | 2C 1M |
| | Épave de Durmstrang, engloutie | 1C 2M 2R |
| | Village sous-marin des êtres de l'eau | 2M 3R |
| | Tombeau blanc | 1R |
| | Grotte inondée | 1M 2R |
| **Sud-ouest**, lande | Cimetière | 2M 1R |
| | Maison des Gaunt, cachette sous le plancher | 1M 1R |
| | Mine des gobelins, chambre forte | 4C 3M 2R |

**Bordure et lieux** : en event, les 18 lieux et les 85 coffres sont dans la zone au départ. Les reliques peuvent donc être dans n'importe laquelle des 17 structures à coffres. À partir de 1 h, le brouillard les avale de l'extérieur vers le centre ; une relique dont le coffre est dépassé par la bordure est déplacée, sans annonce. (Avec la bordure par défaut de 150, seuls 8 coffres seraient accessibles.)

---

## 7. Joueurs et durée

| Donnée | Valeur |
|---|---|
| Minimum pour lancer | **1 attaquant** en ligne (0 défenseur possible, avec un avertissement) |
| Maximum | Défenseurs : 4 par défaut. Attaquants : aucune limite dans le plugin |
| Nombre visé | **Une quinzaine de joueurs [ÉQUIPE]**. Répartition entre les camps : **[À VÉRIFIER]** |
| Durée visée | **Entre 1 h 30 et 2 h [ÉQUIPE]**. C'est un objectif, pas une moyenne mesurée |
| Repères | PvP à 40 min, bordure à 1 h, deathmatch à 1 h 30 [ÉQUIPE] |
| Vocal | **Simple Voice Chat obligatoire [ÉQUIPE]** (le plugin, lui, ne l'impose pas) |
| Accès | **Event, serveur jamais public. IP révélée uniquement pendant l'event [ÉQUIPE]** |

---

## 8. Éléments visuels et sonores custom

**Resource pack obligatoire par défaut** (le refuser déconnecte).

- **517 modèles 3D** : 202 de meubles, 252 pièces de gardiens de donjon (13 chefs nommés et leurs monstres), 45 d'effets, 6 Patronus, le reste pour baguettes, reliques, drapeau et menus.
- **Mobilier** : **152 meubles distincts** et la cheminée de descente (202 modèles avec variantes et états). Certains permettent de s'asseoir ou s'allonger, s'allument ou s'ouvrent ; le Choixpeau annonce une maison au hasard. En partie, ils se cassent en 3 coups au sol ; ils sont incassables sur l'île. Ils sont posés sur la carte en ligne.
- **Sorts** : modèles et particules propres (crânes verts, tornade, dôme doré, bulle bleutée, portails, pics de glace, cercles runiques, ailes). **14 sorts** montrent un aperçu de visée, visible du lanceur seul.
- **Carte du Maraudeur** fixe **en haut à gauche** : parchemin rond, château, structures, flèche du joueur.
- **Interfaces** : roue de sorts 3D, Livre des sorts, menus des équipes et des paramètres, tableau latéral parchemin, jauges de recharge, tableau des scores, écran de réapparition, bandeau « PAROLE À TOUS » quand un administrateur diffuse sa voix.
- **Son** : **73 événements sonores**, bruitages synthétisés par script. **5 musiques générées par IA [ÉQUIPE]** (partitions produites par script, jouées avec la banque d'instruments GeneralUser GS ; ne pas créditer de compositeur) : lobby « Les Îles du Ciel », combat « Défendre l'île » (à partir du PvP), fanfare de départ, victoire, défaite. **Pas de musique custom entre le départ et le PvP.**
- **Mise en scène** : serment écrit lettre à lettre, éclat du bouclier, caméra tournante et feux d'artifice de fin.
- **Pas de shaders graphiques** : un seul shader de texte modifié, pour placer la carte à l'écran.

**Images utilisables comme références** : `resourcepack/apercus/furniture/catalogue.png`, `maps/skydefender/apercus/plan_avec_ile.png`, `chateau_iso_0.png`, `chateau_iso_2.png`. Ce sont des **rendus générés**, pas des captures en jeu. Ne pas utiliser `chateau_plan.png`, `chateau_mine_coupe.png` et `chateau_grande_salle.png`, périmés.

**Prudence**
- Le logo et l'illustration du menu des équipes viennent d'un ancien pack crédité à **Kearraa**. **L'équipe a tous les accords [ÉQUIPE].** L'illustration contient des écussons proches des blasons de Harry Potter.
- Univers **inspiré de Harry Potter** : dire « projet de fans, non officiel ». Ne pas suggérer d'affiliation, ni utiliser les musiques ou logos des films.
- **Ne pas filmer la description de « Skyvence » dans le Livre des sorts** : le libellé affiché est une blague obscène, voulue et gardée [ÉQUIPE].
- **Ne pas filmer le chat ni les annonces** côté attaquant au départ, ni chez aucun joueur après l'élimination d'un attaquant, sans l'accord de l'équipe : une information n'est pas encore publique. Même précaution pour les plans 6 et 7 du §9.

**Crédits affichés en jeu (liste des joueurs et MOTD)** : organisé par _Pqin & FFManchot.

---

## 9. Moments forts à filmer

À tourner en jeu avant toute promesse : plusieurs de ces scènes n'ont pas encore été vues par des joueurs.

1. **Le bouclier éclate (40 min)** (visuel du bouclier à revoir : ne pas tourner avant). *Plan :* large depuis le sol, île en contre-plongée. Commencer une minute avant, sur les fissures, et couper le son une demi-seconde avant l'éclat.
2. **Les 12 dernières secondes.** Un attaquant tient le drapeau, la barre monte. *Plan :* vue subjective du preneur, puis vue d'un défenseur qui traverse la salle. Finir sur le coup qui interrompt à 1 s, ou sur la victoire.
3. **Le Switch au bord du vide.** Un défenseur échange sa place avec l'attaquant posé sur l'île. *Plan :* caméra spectateur de profil, ralenti sur l'échange, puis chute en plongée.
4. **La tour qui s'écroule.** Bombarda ou Boule du Phénix sur une tour d'attaquants après le PvP. *Plan :* travelling depuis les fenêtres du château. Deuxième prise : Reparo rebouche la brèche.
5. **Le Maître de la Mort entre dans la salle.** Il brille, les ennemis ralentissent, deux ombres le suivent. *Plan :* face caméra au bout d'un couloir, puis le point doré sur la Carte du Maraudeur.
6. **« Tu viens de me tuer, et maintenant je te sers. »** Le mort se voit revenir en ombre à son skin. *Plan :* écran partagé, réaction du mort en spectateur et ombre qui attaque son ancien allié.
7. **La trahison.** Deux attaquants montent ensemble, l'un pousse l'autre. *Plan :* dialogue en vocal, vue subjective, coupe nette sur le message d'élimination. Accroche : « un seul peut gagner ».
8. **Le Patronus sauve la mise.** *Plan :* pluie de flèches au ralenti, animal argenté en orbite, réaction au tirage (« un lièvre ?! »).
9. **Episkey, le soin de trop.** Le soigneur guérit aussi l'ennemi entré dans le cercle. *Plan :* plongée sur le cercle rose, zoom sur la réaction.
10. **Le lancement.** Écran noir, serment, runes, « Que le méfait commence ! » *Plan :* capture d'écran côté **défenseur**, ou chat réglé sur « Masqué » dans les options du jeu : le rappel des règles des attaquants contient une information à garder secrète. Ouverture idéale de 10 à 15 s pour un TikTok.

---

## 10. Stratégies et astuces

**Attaquants**
- Préparez la tour **sous l'île** pendant la préparation : seul le volume du bouclier est interdit.
- Les minerais et les Pierres de lune paient les sorts. Quelques sorts bon marché (Protego, Portus, Expelliarmus) coûtent moins que les plus chers.
- Faites-vous **couvrir pendant la prise** : un seul coup annule tout. Reste à convaincre quelqu'un.
- Protego pendant la prise bloque les coups, donc l'interruption. Un bouclier Minecraft, non : un coup paré annule tout.
- Attention aux alliés : leurs coups et leurs sorts vous touchent, et **un seul attaquant gagne**. Couvrir le preneur, c'est lui offrir la victoire.
- Éliminer les défenseurs aide, mais ne remplace jamais la prise du drapeau.

**Défenseurs**
- Déplacez le drapeau **avant le PvP (40 min)**, dans le rayon final du brouillard : ensuite c'est définitif, et il sera révélé au deathmatch.
- Entourer le drapeau de lave ne bloque pas la prise : il faut **toucher** le preneur.
- Gardez un feu de camp sur vous quand vous descendez miner : il se pose au sol, jamais sur l'île.
- Reparo rebouche les brèches récentes. Ventus, Accio et Switch peuvent sortir le preneur des 4 blocs.
- Avada Kedavra inflige un dégât symbolique, suffisant pour interrompre une prise.

**Tous**
- Les 13 lieux gardés ont tous au moins un coffre très rare, scellé jusqu'à la mort des gardiens.
- 3 éclats de pierre philosophale valent une vie, une fois le PvP actif et sauf en deathmatch.
- La Cape fait gagner de l'information et du placement, mais ne permet ni frappe ni sort.
- Alternez les contrôles : les enchaîner immunise la cible.
- Testez tout au **camp d'entraînement** du lobby : tous les sorts, recharge de 3 s au plus, mannequin à votre skin.

---

## 11. Ce qui nous différencie d'un SkyDefender classique

> Le repo ne contient pas de règles de référence du « SkyDefender classique ». Comparaison exacte avec les autres versions : **[À VÉRIFIER]**. Ne pas prétendre avoir inventé le mode, ni écrire « unique » ou « premier ». Points distinctifs vérifiables :

- **20 sorts** à apprendre avec l'XP, avec une roue 3D et des effets propres.
- **Drapeau à tenir** 12 s, à la vue de tous, et **un seul attaquant vainqueur** [ÉQUIPE].
- **Drapeau déplaçable** par les défenseurs avant le PvP.
- **Bouclier magique** qui ferme le ciel puis éclate.
- **Reliques de la Mort**, avec ombres, invisibilité et Maître de la Mort.
- **Minerais tirés au hasard** par le plugin et trois minerais spéciaux.
- **Deathmatch** qui révèle le drapeau et force la montée.
- **Carte à thème** de 18 structures et château volant, HUD Carte du Maraudeur.
- **Musiques, bruitages, modèles 3D et interfaces** du pack.
- **Vitesse de survie** : arbres, CutClean, outils enchantés, Felix Felicis.

---

## 12. État du mode

**Statut affiché : V2.0** (5 décembre 2026 : le mode de jeu est déclaré prêt à jouer ; garde-fous de lancement remis en 1.9.9). Le cycle complet (lobby, partie, fin) est codé.

### Codé, mais listé « à vérifier en jeu » (`TODO.md`)

- Gagnant unique, prise en 5 s, chat, titre « Traître », fenêtre du livre des règles, camp d'entraînement par joueur, ombres, gardiens 3D et compétences des chefs.
- Visuel à revoir : bouclier du château, brouillard de bordure. Validé en jeu : ouverture des coffres de donjon.
- Densité des minerais, sens de course du Patronus.
- Correctifs : drapeau en deathmatch, Pierre philosophale et déconnexion, Episkey contre l'aura, Skyvence.
- Tous les changements du 1er décembre 2026 (126 bugs corrigés et 24 règles précisées, déployés le soir même).

### Désactivé ou réglé pour les tests

- `playtest: false` (depuis la 1.9.9) : il faut au moins un attaquant et un défenseur pour lancer, pas plus de défenseurs que `def.max`, et les défenseurs gagnent dès qu'il ne reste aucun attaquant. À `true` (essais) : aucune limite, pas de victoire des défenseurs.
- `ores.required-to-launch: true` (depuis la 1.9.9) : pas de départ tant que les minerais ne sont pas générés.
- `template.reset-on-load: true` : la carte est remise à neuf à chaque démarrage ou rechargement du plugin (pas en fin de partie).
- Par défaut : Pierre philosophale inactive en deathmatch, tirs alliés des défenseurs coupés. Aucun sort désactivé.

### Inachevé ou à préciser

- Trois îles satellites nues, à décorer plus tard [ÉQUIPE].
- Présents dans le pack mais inutilisés : menu Favoris, baguettes allumée et éteinte, quelques effets.

### Ce qui reste connu

Les bugs listés ici jusqu'au 29 novembre ont été corrigés le 1er décembre 2026 (relecture complète du code), sans avoir été revus en jeu.

1. **Carte** (notes internes) : échelle de la forge bloquée par un four, échelle de la Cabane hurlante coupée par un coffre. Correction en ligne **[À VÉRIFIER]**.
2. **Bouclier et brouillard** : visuels à revoir avant de les filmer.

---

## Questions pour compléter la fiche

Répondu par l'équipe le 29 novembre 2026 : minutages d'event, forme et vitesse de la bordure, nombre de joueurs, durée, kit, vocal, minerais, gagnant unique, fin de partie, îles, nom (**SkyDefender**), accès au serveur, accords, musique.

**Il reste à préciser**

1. Les échelles de la forge et de la Cabane hurlante sont-elles corrigées en ligne ?
2. Quels modèles ou effets ne doivent pas être montrés ?
3. « Tous les accords » couvre-t-il aussi l'univers Harry Potter ? Sans confirmation, garder « projet de fans, non officiel ».
4. Date du prochain event, Discord, façon de s'inscrire ? Édition Java uniquement ?
9. Quel ton par réseau ? Tutoiement ?
10. À quel SkyDefender se comparer, et peut-on le citer ?
11. Avez-vous des clips de parties réelles, et l'accord des joueurs visibles ?
12. Quelles nouveautés peut-on teaser, et lesquelles restent secrètes ?
