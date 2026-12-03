# Redécorer le château en modèles 3D : consignes

## But

Le château du Sky Defender (île en hauteur, x −66..86, z −61..69, y 142..293) est meublé avec des **blocs** Minecraft
(tables en dalles et escaliers retournés, bancs en escaliers, bibliothèques, lanternes sur chaîne, étagères en trappes…).
L'utilisateur veut les remplacer, pièce par pièce, par les **modèles 3D** du plugin (202 objets, `furniture.json`),
dans le style de ce qu'il a fait lui-même dans une salle de cours. On ne voit pas la carte : on lit les blocs et on en
déduit ce qu'ils représentent. Il valide ensuite en jeu.

Références à lire avant de commencer :
- `lib.py` (ce dossier) : lecture de la carte en ligne, pose, vérifications. **Ne pas le modifier** (plusieurs agents
  s'en servent en même temps) ; s'il manque quelque chose, contourner dans son propre fichier et le signaler.
- `exemple_potions.py` : une pièce complète déjà faite et appliquée (salle de potions de la tour). Relancé, il affiche
  des erreurs « déjà là », c'est normal.
- La salle de cours de l'utilisateur, déjà en 3D : `python voir.py -17 9 -5 11 205 210` (lettre `M` = modèle posé ;
  la liste en bas donne les types). C'est **son style** : bureaux et chaises, bibliothèques basses contre les murs,
  étagères à potions empilées par deux, étagères murales, appliques, lustres suspendus à une chaîne.
- Catalogue : `src/main/resources/furniture.json` (types : `id`, `name`, `category`, `mount` floor/wall/ceiling,
  `cells` = cases solides, `seats`, `light`, `hitboxes` = [x, y, z, largeur, hauteur]) et les aperçus
  `resourcepack/apercus/furniture/<id>.png` (trois vues par image ; en ouvrir quelques-uns pour choisir).

## Voir la carte

Depuis ce dossier : `python voir.py x0 x1 z0 z1 y0 y1` (ajouter `-q` pour le plan seul). Une lettre par bloc, une
couche par y. `#` structure, `.` vide, `M` modèle 3D déjà posé, `s` escalier, `_` dalle, `T` trappe, `f` barrière,
`k` bibliothèque, `E` étagère (bloc shelf), `C` coffre, `l` lanterne, `|` chaîne, `B` lit, `c` tapis, `D` porte,
`Q` chaudron, `F` feu de camp, `U` pot décoré, `p` pot de fleur, `?` autre décor (voir la liste). La liste en bas donne
les états (sens d'un escalier, dalle haute ou basse, trappe ouverte…) : ils sont indispensables pour comprendre un
meuble (un escalier `half=top` est un bout de table, `half=bottom` une chaise dont le dossier est du côté `facing`).
Les données sont déjà téléchargées dans `build/tmp/salle` : **ne rien télécharger, ne pas se connecter au serveur,
ne rien déployer**.

Repères : x vers l'est, z vers le sud. La « couche des meubles » d'une pièce est y = sol + 1.

## Écrire une pièce

Un fichier Python par lot (nom donné dans la mission), sur le modèle de `exemple_potions.py` : une `Room` par pièce,
puis sous `if __name__ == "__main__":` un `report()` par pièce. `Room(nom, seed=(x, z), y=couche des meubles,
box=(x0, x1, z0, z1), h=hauteur utile, probe=2, walls=[(x, z)…])` : l'intérieur est trouvé par remplissage depuis
`seed` à la hauteur y + probe ; les portes, trappes et vitres ferment la pièce ; `walls` ajoute des cases fermées
(ouverture sans porte) ; `box` borne le tout. Vérifier le nombre de cases annoncé par `report()`.

- `rm("mot", …, ys=…, where=…)` retire dans la pièce les blocs dont le nom contient le mot ; `rm_at((x,y,z)…,
  expect="mot")` retire des blocs précis ; `set(x, y, z, "etat")` pose un bloc ; `chain(cx, cz, y0, y1)` une chaîne.
- `cell(type, cx, cz, yaw, y=…)` pose au centre d'une case ; `at(type, x, y, z, yaw)` position libre ;
  `stack(type, cx, cz, yaw)` deux meubles l'un sur l'autre (bibliothèques : 4 de haut) ; `on(type, cx, cz, yaw)`
  un objet sur la table de la case (dessus à y + 1).
- **yaw = direction regardée par la face avant** : `S` 0 (+z), `W` 90 (−x), `N` 180 (−z), `E` −90 (+x). Un siège
  regarde dans le sens de son yaw. Un bureau ou une table a sa face avant du côté où l'on s'assoit. Un meuble adossé
  à un mur regarde vers la pièce. Un objet mural se pose dans la case d'air devant le mur, yaw = dos au mur.
  Un meuble large (2 ou 3 cases) s'étend **à la gauche de quelqu'un qui le regarde de face** : pour yaw S vers −x,
  W vers −z, N vers +x, E vers +z.
- Un lustre (`ceiling`) posé à y occupe y..y+1 et doit avoir un bloc à y+1 : plafond, ou chaîne ajoutée par `chain`.
  Hauteur habituelle : 4 au-dessus du sol si la pièce le permet. Candélabre mural ou applique : sol + 2.

`report()` doit finir par `ERREURS : aucune`. Lire aussi la ligne `gardes` (ce qui reste comme blocs de décor dans la
pièce) et le plan « après » : chaque lettre majuscule est un modèle, `+` une case solide d'un meuble large.

## Règles

1. **Garder ce qui sert en jeu** : coffres, tonneaux, fours, établis, enclumes, table d'enchantement, tailleur de
   pierre, chaudrons d'eau, portes, échelles, escaliers et dalles qui servent à monter ou à passer. Ne jamais retirer
   un coffre. Dans le doute sur un bloc, le garder et le signaler.
2. Ne remplacer que ce qu'on a **compris**. Un décor original (statue, machine, composition) qu'on ne sait pas nommer
   reste en blocs et est signalé.
3. Ne toucher ni aux murs, sols, plafonds, fenêtres, ni à l'extérieur, ni aux pièces déjà faites : salles de cours
   (y 205..211, x −15..7, z −17..23), salle de potions (y 219..224, x 5..19, z −30..−16), ni à ce qui est hors de sa
   mission. Ne retirer aucun modèle 3D déjà posé.
4. Garder la disposition de la pièce (où sont les tables, les lits, la chaire…) : on change la matière, pas le plan.
5. Lumière : toute lanterne retirée est compensée (candélabres muraux, appliques, lustres, chandeliers, bougeoirs).
   Dans les couloirs, laisser les lanternes.
6. **Sobriété** : chaque modèle coûte en affichage. Viser au plus un modèle pour 3 à 4 cases de sol, préférer un
   grand meuble à trois petits, pas de bibelots en série. Couloirs : ne remplacer que le mobilier évident.
7. Objets posés sur un meuble : seulement sur une table (dessus à y + 1). Pas d'objet flottant.
8. Français sans accents dans le code (console Windows), commentaires courts.

## À rendre

Le fichier Python qui tourne sans erreur, et un compte rendu en français : pour chaque pièce son nom supposé, ses
coordonnées, ce qui a été reconnu et par quoi c'est remplacé, ce qui est gardé en blocs, et **les doutes** (sens
d'un meuble, pièce mal comprise, blocs non identifiés). Dire aussi ce qui n'a pas été traité et pourquoi.
