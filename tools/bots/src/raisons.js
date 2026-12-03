// Pourquoi un joueur scripté fait ce qu'il fait : la règle du cerveau qui a déclenché l'action, dite à la première
// personne. Sert au suivi (fichiers de réflexion et page web) ; avec un stratège Claude, sa pensée s'y ajoute.
const REGLES = [
  [/^cherche du bois/, 'Je n\'ai pas encore mes outils : il me faut du bois pour l\'établi et la première pioche.'],
  [/^cherche de la pierre/, 'J\'ai une pioche en bois : je passe aux outils en pierre.'],
  [/^va fouiller un coffre/, 'Un coffre de structure est à portée : c\'est plus rapide que de miner.'],
  [/^mine en profondeur/, 'J\'ai mon équipement en fer : je descends chercher du diamant.'],
  [/^mine dans la roche de l'île/, 'Je reste sur l\'île : je creuse sa roche pour trouver du minerai.'],
  [/^mine des blocs pour monter/, 'Il me faut assez de blocs pour bâtir ma tour jusqu\'à l\'île.'],
  [/^mine/, 'Je cherche du charbon et du fer pour m\'équiper.'],
  [/^s'écarte du château/, 'Trop près du château pour creuser : je m\'éloigne avant de miner.'],
  [/^remonte miner plus haut/, 'Je suis trop près du dessous de l\'île : creuser ici me ferait tomber.'],
  [/^ne peut pas creuser ici/, 'Du vide, de l\'eau ou de la lave partout : impossible de creuser ici.'],
  [/^se dégage/, 'Je suis coincé ici : j\'avance droit devant moi pour en sortir.'],
  [/^change de coin/, 'Rien d\'utile ici depuis un moment : je tente ailleurs.'],
  [/^ouvre le Livre des sorts/, 'J\'ai assez de niveaux pour apprendre un sort.'],
  [/^va au pied de l'île/, 'Il est temps de partir : je veux être sur l\'île quand le PvP compte.'],
  [/^monte sur l'île/, 'J\'ai mes blocs : je monte en tour sous l\'île puis je perce la roche.'],
  [/^redescend de sa tour/, 'Plus de blocs pour finir la tour : je redescends en chercher.'],
  [/^se rapproche du défenseur/, 'Un défenseur monte la garde par là : le drapeau ne doit pas être loin.'],
  [/^cherche le drapeau/, 'Je suis sur l\'île sans savoir où est le drapeau : je quadrille.'],
  [/^prend le drapeau/, 'Je sais où est le drapeau et la voie est libre : je vais le frapper.'],
  [/^tient le drapeau/, 'Je dois rester à moins de 4 blocs sans être touché.'],
  [/^combat pour couvrir|^couvre /, 'Un allié prend le drapeau : je le protège.'],
  [/^combat : fonce sur/, 'Un attaquant prend le drapeau : c\'est la priorité absolue.'],
  [/^se met hors de portée/, 'Je suis mal en point : trois blocs sous les pieds, je me soigne hors d\'atteinte.'],
  [/^fuit un monstre/, 'Je ne suis pas en état de me battre : je m\'éloigne et je me soigne.'],
  [/^sort de la lave/, 'Je suis dans la lave : je nage vers le haut pour en sortir.'],
  [/^s'éloigne du point de descente/, 'Rester ici me téléporterait au sol : un défenseur reste sur l\'île.'],
  [/^combat un monstre/, 'Un monstre est trop près pour l\'ignorer.'],
  [/^combat \w/, 'Mon stratège m\'a désigné cette cible.'],
  [/^combat/, 'Un ennemi est en vue.'],
  [/^rentre dans la bordure/, 'La bordure va me rattraper : je me rapproche du centre.'],
  [/^attend le PvP/, 'Je suis en place : j\'attends que le PvP s\'active.'],
  [/^va chercher le drapeau pour le cacher|^cache le drapeau/, 'Je suis le porteur : je cache le drapeau avant le PvP.'],
  [/^monte la garde/, 'Le PvP est là ou tout proche : je reste près du drapeau.'],
  [/^suit /, 'Mon stratège veut que je reste avec ce joueur.'],
  [/^attend et observe/, 'Mon stratège préfère attendre et observer.']
]

function pourquoi (activite) {
  for (const [motif, raison] of REGLES) if (motif.test(activite)) return raison
  return null
}

module.exports = { pourquoi }
