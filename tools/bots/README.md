# Joueurs simulés SkyDefender

Des bots Mineflayer (Node.js) se connectent à un **serveur de test local** comme de vrais joueurs et jouent une partie
complète : préparation, cachette du drapeau, montée sur l'île, fouille, combats, prise du drapeau. Le but : regarder des
parties en spectateur et régler les paramètres du jeu sans réunir douze joueurs.

Rien ici ne touche au serveur en ligne. Le serveur de test est dans `run/` (ignoré par git), en mode hors ligne,
lié à `127.0.0.1` : personne d'autre que ce PC ne peut s'y connecter.

## Installation (une fois)

1. `npm install` dans `tools/bots`.
2. Un Paper 26.1.2 dans `run/server.jar`, avec `eula=true` dans `run/eula.txt` et, dans `run/server.properties`,
   `online-mode=false`, `server-ip=127.0.0.1` et `server-port=25599` (le lanceur ne vérifie pas ces réglages).
3. Un JDK 25 dans le `PATH` (`java`), et `JAVA_HOME` ou le `PATH` pour `javac` et `jar`, qui construisent les plugins.

Au tout premier démarrage, le plugin de test n'est pas encore compilé (il lui faut `run/libraries`) : ni pause ni
vitesse avant la deuxième fois. S'il manque, le jar du plugin est construit même sans `--construire`.

## Lancer une partie

```powershell
cd tools\bots
node src/main.js
```

1. Attendre la ligne « Connectez-vous à 127.0.0.1:25599 ».
2. Minecraft 26.1.2 → Multijoueur → Connexion directe → `127.0.0.1:25599`.
3. Rester sans équipe (spectateur au lancement) et écrire `go` dans le chat.
4. `Ctrl+C` dans le terminal arrête les bots et le serveur.

Pour suivre un joueur en spectateur : touche `1` (menu spectateur de Minecraft) → « Se téléporter vers un joueur ».

Une partie terminée laisse le serveur en écran de fin : relancer la commande pour en jouer une autre.

| Option | Effet |
|---|---|
| `--auto` | lance la partie sans attendre de `go` (simulation sans spectateur), arrête tout à la fin (il attend « Fin de la partie » sans limite : garder `"playtest": false` dans `config.json`, sinon les défenseurs ne gagnent jamais) |
| `--attente=5` | secondes d'attente avant le lancement automatique (`attenteAuto` de `config.json` par défaut) |
| `--construire` | recompile le plugin et réinstalle son jar dans `run/plugins` avant de démarrer |
| `--def=2 --att=4` | réduit les équipes (essais rapides) |
| `--regle=pvp=10` | réglage de test en plus de ceux de `config.json` (chemin de `config.yml` = valeur). Il est écrit dans `run/plugins/SkyDefender/config.yml` **et y reste pour les parties suivantes** : supprimer ce fichier pour repartir des valeurs du projet |
| `--cerveau=claude` | un stratège Claude par joueur (voir plus bas) ; sans l'option, tout est scripté |
| `--apres=60:"commande"` | commande console du serveur N + 25 secondes après l'ordre de lancement (mise au point) |

`SD_DEBUG=1` dans l'environnement ajoute au journal le détail des trajets et des blocages.

## Pause, ralenti, accéléré (spectateur)

Un petit plugin, `SkyDefenderTest`, est compilé et installé **uniquement sur le serveur de test** (sources dans
`plugin-test/`, jamais déployé en ligne). Il donne à l'opérateur spectateur quatre boutons dans son inventaire
(touche `E`, rangée du haut) : **Ralentir**, **Pause / Reprendre**, **Vitesse normale**, **Accélérer**.
Vitesses : x0,25 · x0,5 · x1 · x2 · x3 · x4. Même chose en commande : `/sdtest pause`, `/sdtest reprendre`,
`/sdtest vitesse 2`.

La vitesse est celle des ticks du serveur : minuteur de la partie, bordure, drapeau et minage suivent. **Restent en
temps réel** : les recharges et les durées des sorts, les 5 s du retour d'un défenseur, l'attente après la Cape, la
mémoire de Reparo, les minutes sans dégâts de feu et le délai de reconnexion. En accéléré, les combats ont donc moins de
sorts (en x4, une recharge de 20 s vaut 80 s de partie) : ne rien en conclure sur l'équilibrage des sorts. Le
serveur écrit sa vitesse dans sa console et le lanceur la transmet aux bots, qui passent tout leur temps par une horloge « du
jeu » (`src/temps.js`) : déplacements, temps de minage, délais de réaction, rythme des coups et rythme des décisions
(un stratège Claude décide donc deux fois plus souvent en x2). Si le PC ne tient pas la vitesse demandée, les bots
suivent la vitesse réellement tenue. En pause, le monde est figé et les bots ne font plus rien ; le minuteur de la
partie avance encore d'une seconde toutes les vingt secondes (le serveur ne sait pas descendre sous 1 tick/s).

Ne pas utiliser `/tick rate` à la main : une accélération échapperait aux bots et l'horloge de la partie partirait sans eux.

## Réglages

`config.json` :

- `defenseurs`, `attaquants` : pseudos des bots (lettres, chiffres, `_` ; le premier défenseur est l'hôte, opérateur) ;
- `operateurs` : pseudos humains rendus opérateurs sur le serveur de test ;
- `lancement` : `chat` (attend `go`) ou `auto` ; `attenteAuto` : secondes d'attente en `auto` ;
- `serveur` : adresse, port et mémoire du serveur de test ;
- `reglages` : valeurs écrites dans le `config.yml` du serveur de test avant chaque démarrage, où elles restent (par
  défaut une partie classique : PvP à 40 min, bordure à 60 min depuis 500 blocs, deathmatch à 90 min, carte remise à
  neuf, `playtest` à `false`).

Les bots lisent ensuite dans ce `config.yml` : le PvP, la bordure, la minute et la hauteur du deathmatch, les vies et
la réapparition des défenseurs, les recharges, les coûts et les sorts retirés ; et la carte dans `skydefender_map.yml`.
Changer un de ces réglages change leur comportement (heure de départ vers l'île, zone jouable…). Le reste (vie maximale :
ils raisonnent sur 20 PV, bouclier, donjons, Reliques, minerais, réglages propres des sorts) ne change que le jeu, pas
leur façon de jouer. La durée de la prise n'est donnée qu'au stratège Claude.

## Résultats

Chaque partie écrit dans `resultats/` (ignoré par git) :

- `partie-<date>.log` : le journal complet (ce que fait chaque bot) ;
- `partie-<date>.json` : durée, vainqueur, chronologie (PvP, morts, prises du drapeau), réglages utilisés.

Au PvP et à la fin, chaque bot écrit son bilan : arme, armure, sorts appris, niveau, minerais minés.

## Suivre la réflexion de chaque joueur

Pendant une partie, ouvrir **http://127.0.0.1:8765** : la liste des joueurs à gauche (ce qu'ils font, leur vie) ; un
clic sur un joueur montre où il en est (équipement, position, sorts, alliance, consigne de Claude) et tout le fil de sa
réflexion, le plus récent en haut : chaque action avec sa raison, ce qu'il dit et entend, et — avec un stratège
Claude — sa pensée et ce qu'il savait au moment de décider.

Chaque joueur écrit lui-même ses fichiers dans `resultats/reflexions-<date>/` : `<nom>.jsonl` (une ligne par action,
pensée ou parole, avec son état du moment) et `<nom>.json` (état courant, toutes les 2 s) ; le lanceur y écrit
`_partie.jsonl` (annonces). Pour rouvrir la dernière partie sans la relancer : `node src/suivi.js` (toujours sur le port
8765). Pendant une partie, le port se change avec `"suivi": { "port": … }` dans `config.json`.

## Ce que font les bots

Ordre des priorités, réévalué en permanence : manger → se défendre d'un monstre → rester dans la bordure → rôle.

**Bases de Minecraft** (`competences/`) : bois → planches → établi → pioche en bois → pierre → pioche, épée, hache en
pierre → fer (pioche, épée, armure, bouclier) → diamant. La roche ne se creuse qu'avec la bonne pioche. Un minerai n'est
visé que s'il touche de l'air (paroi de grotte ou galerie du bot) : pas de vision à travers la roche. Sans rien en vue,
le bot creuse un escalier puis une galerie à la bonne profondeur. Les attaquants fouillent aussi les coffres des
structures proches.

**Prudence** : un joueur en bonne santé combat le monstre qui l'approche ; à 8 PV ou moins il se met hors de portée
(trois blocs sous les pieds) ou s'éloigne sans descendre, puis mange. Il ne casse pas un minerai collé à de la lave ;
s'il tombe dedans il en sort et ne mine plus à cette profondeur. Un défenseur ne perce jamais le dessous de l'île et
contourne le point de descente (y rester 5 s téléporte au sol). Un joueur immobile depuis deux minutes abandonne ce
qu'il faisait et change d'endroit. La cause de chaque mort est notée dans le journal (« est mort (monstre : zombie) »).

**Attaquants** : s'équipent, apprennent des sorts (roue de la baguette → Livre des sorts, payés en niveaux), partent
quelques minutes avant le PvP, montent en tour de blocs sous l'île et percent la roche, fouillent l'île jusqu'à voir le
drapeau (ligne de vue dégagée, ou moins de 6 blocs), l'annoncent à leurs alliés, puis le frappent et tiennent la zone ;
les alliés couvrent celui qui le prend.

**Défenseurs** : le premier cache le drapeau (enterré s'il a une pioche et des blocs, dans la bordure finale), tous
s'équipent sur l'île, puis montent la garde près du drapeau, foncent sur l'attaquant qui le prend et combattent ceux
qui arrivent.

**Rivaux et alliances** : les défenseurs forment une équipe ; les attaquants jouent chacun pour soi. Deux joueurs
ne peuvent se parler qu'à moins de 40 blocs l'un de l'autre. Deux attaquants à portée de voix peuvent s'allier, mais un
groupe ne dépasse jamais le nombre de défenseurs ; les alliés partagent ce qu'ils savent du drapeau et se couvrent.
Un attaquant rival n'est combattu que de près, s'il a frappé le premier ou s'il prend le drapeau. Sans stratège, chaque
bot a une sociabilité tirée au hasard. Les paroles et les alliances apparaissent dans le journal (pas dans le chat du jeu).

**Combat** : épée au bon rythme, pas de côté, sorts selon la distance et la vie, repli pour manger.

## Stratège Claude (`--cerveau=claude`)

Chaque joueur a son propre Claude, avec un caractère (prudent, fonceur, sociable, solitaire, opportuniste…). Toutes
les 50 à 70 secondes, ou dès que quelqu'un lui parle, le bot lui décrit sa situation (phase, équipement, voisins,
messages entendus, annonces) et Claude choisit une intention parmi les actions du bot : s'équiper encore, fouiller des
coffres, miner du diamant, monter, chercher ou prendre le drapeau, attaquer ou suivre un joueur, attendre — et
décide quoi dire, s'il propose, accepte, refuse ou rompt une alliance. Les gestes et les urgences restent scriptés.

- Il passe par la ligne de commande `claude -p` (modèle Haiku, sans outils) : il faut être connecté dans un terminal
  (`claude` puis `/login`). L'application de bureau ne suffit pas.
- **Chaque décision compte dans les limites d'usage de l'abonnement**, partagées avec Claude Code. Douze joueurs
  pendant deux heures, c'est de l'ordre de 1 500 décisions : faire d'abord un essai court et regarder `/usage`.
- Après trois échecs d'affilée (pas connecté, limite atteinte), le bot repasse seul en mode scripté et le dit dans le
  journal. Les lignes « Claude : … → intention » du journal montrent chaque décision et son raisonnement.

## Fichiers

- `src/main.js` : lanceur (serveur, bots, résumé) ; `src/serveur.js` : serveur de test ; `src/bot.js` : un joueur ;
- `src/regles.js` : règles et carte ; `src/etat.js` : phases de la partie, lues dans le chat ;
- `src/lobby.js` : menus du lobby (équipes, minerais, lancement) ; `src/cerveau.js` : décisions ;
- `src/social.js` : voix et alliances ; `src/stratege.js` : stratège Claude ;
- `src/suivi.js` et `src/suivi.html` : page de suivi ; `src/raisons.js` : phrases de cette page ;
- `src/temps.js` : horloge du jeu ; `src/connexion.js` : connexion (pack de ressources) ; `src/util.js` : outils ;
- `src/competences/` : gestes (déplacement, fabrication, récolte, sorts, combat, escalade, drapeau) ;
- `plugin-test/` : plugin de pause et de vitesse, pour le serveur de test seulement.

## Limites connues

- Les bots ne construisent pas de défenses, ne tirent pas à l'arc et n'utilisent ni reliques, ni Patronus, ni pierre
  philosophale ; les défenseurs ne descendent pas au sol.
- Ils ne connaissent ni le bouclier du château (leurs tours butent dessous jusqu'au PvP), ni les coffres scellés (ils
  les ratent une fois et n'y reviennent pas), ni la prise de 5 s en deathmatch. Les durées, l'arrivée sur l'île et
  l'intérêt des coffres mesurés en simulation datent donc d'avant le bouclier et les donjons.
- Leur niveau est celui d'un joueur moyen et prévisible : utile pour les durées, l'équipement atteint à chaque phase et
  les grandes tendances, pas pour l'équilibrage fin des sorts.
- Trois corrections locales contournent des défauts de Mineflayer 4.39 en 26.1 (réponse au pack de ressources,
  largeur du joueur, enchantements des outils) et la fabrication passe par des clics dans la grille : voir les
  commentaires de `connexion.js`, `corps.js` et `artisanat.js`.
