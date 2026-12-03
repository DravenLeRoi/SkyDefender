# Pilotage du client Minecraft (tests en jeu)

Scripts Python (pyautogui, pygetwindow, Pillow) qui pilotent la fenêtre « Minecraft* » ouverte.
Coordonnées en pixels de la fenêtre (capture `shot` = même repère).

- `python mc.py shot <fichier.png>` : capture de la fenêtre
- `python mc.py click <x> <y> [right]` : clic (lent, sinon Minecraft l'ignore)
- `python mc.py move <x> <y>` : survol (lire une infobulle)
- `python mc.py key <touche> [n]` : touche maintenue 0,1 s
- `python sc.py esc t ... w0.5` : touches en scancode (`w0.5` = pause)
- `python commande.py "commande"` (sans la barre) : envoie une commande dans le chat, de la façon fiable (`mc.py chat`
  passe par la touche T, qui ne l'est pas)
- `python shot_s.py <nom>` : capture dans `previews/captures/` (ignoré par git), avec une copie réduite
- `carte.sh` et `lancer.sh` viennent de PartyGames et s'arrêtent aussitôt : leurs clics à des endroits fixes
  tomberaient au hasard dans les menus de SkyDefender
- La fenêtre pilotée est la première dont le titre commence par « Minecraft » : fermer le lanceur avant

Pièges constatés (clavier AZERTY) :
- La touche T n'ouvre pas le chat de façon fiable. Ouvrir avec `pyautogui.write("/")`, vider
  (`end` + `backspace`), puis coller la commande (presse-papiers via `clip`, `ctrl+v`) et `enter`.
- `ctrl+v` sans chat ouvert ouvre le menu Voice Chat (touche V).
- Passer un tutoriel : maintenir Maj 1,5 s (`pyautogui.keyDown('shift')`).
- Paramètres de la partie (hôte) : objet de la neuvième case de la barre, clic droit. « Lancer la partie » est le grand
  bouton du bas, au centre.
- Après `/pm reload`, le pack est renvoyé tout seul (gardé en cache s'il n'a pas changé). Deux connexions
  trop rapprochées donnent « Status: 429 » (attendre une minute).

## Touches de l'utilisateur (instance SVC)

- **Utiliser = Entrée** (`python sc.py enter`), **attaquer = clic droit**, **avancer = clic gauche**,
  s'accroupir = flèche du haut, chat = C, commande = touche « point ». Un clic droit simulé en jeu
  n'est donc PAS une interaction : pour cliquer une entité ou utiliser l'objet en main, viser avec
  `/tp @s x y z lacet tangage` puis envoyer Entrée. Les clics de souris restent bons dans les menus.
- `python vue.py capture.png <attente> "commande" ...` : commandes dans le chat puis capture (et
  version réduite `_s.png`). `python sequence.py planche.png <touche|-> délais...` : appuie sur une
  touche puis prend une capture à chaque délai (suivre un vol, un trajet). `souris.py` : clic matériel.
- Vue à la troisième personne : `python sc.py persp` (touche « crochet gauche » chez l'utilisateur ;
  trois appuis pour revenir à la première personne). Utile pour voir le joueur sur un siège.
  `sequence.py ... --images` garde aussi chaque capture en taille réelle (`<planche>_1.png`...).
- Si le jeu est en pause (menu « Game Menu » : la fenêtre a perdu le focus), cliquer « Back to Game »
  (`python mc.py click 1286 408`) avant toute commande.
- Ne pas envoyer Échap quand aucun menu n'est ouvert : ça ouvre le menu pause et les commandes
  suivantes partent dans le vide.
- Multiverse remet le mode de jeu du monde à chaque changement de monde (un spectateur redevient
  survie et tombe).
