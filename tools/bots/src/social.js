// Relations entre joueurs : ce qu'on entend (à moins de 40 blocs), les alliances entre attaquants.
// Sans stratège Claude, le bot décide seul avec son caractère (sociable ou solitaire) ; avec, c'est Claude qui lit les
// messages reçus et répond.
const { hasard, choix } = require('./util')

const PROPOSER = ['on fait équipe ?', 'team ?', 'alliance jusqu\'au drapeau ?', 'tu veux qu\'on monte ensemble ?', 'on s\'allie contre les def ?']
const ACCEPTER = ['ok go', 'vas-y on fait équipe', 'ça marche', 'ouais carrément', 'ok mais tu me trahis pas']
const REFUSER = ['non je joue solo', 'nan désolé', 'pas cette fois', 'je préfère rester seul']
const COMPLET = ['on est déjà au max dans mon groupe', 'désolé on est complets']

class Social {
  constructor ({ params, etat, parler, journal, bot }) {
    this.moi = params.nom
    this.attaquant = params.equipe === 'attaquant'
    this.attaquants = params.attaquants
    this.tailleMax = Math.max(1, params.defenseurs.length)    // un groupe d'attaquants ne dépasse pas le nombre de défenseurs
    this.etat = etat
    this.parler = parler
    this.journal = journal
    this.bot = bot
    this.groupe = new Set([this.moi])
    this.recus = []                 // messages entendus, pas encore lus par le stratège
    this.demandes = new Map()       // nom → instant de notre dernière proposition
    this.sociabilite = hasard(0.15, 0.9)
    this.automatique = true         // false quand un stratège Claude décide à notre place
    this.surChangement = () => {}
  }

  estAllie (nom) { return this.groupe.has(nom) }
  complet () { return this.groupe.size >= this.tailleMax }

  /** Attaquants (hors groupe) à portée de voix : moins de 40 blocs. */
  voisins () {
    const moi = this.bot.entity.position
    const liste = []
    for (const nom of Object.keys(this.bot.players)) {
      if (nom === this.moi || this.etat.elimines.has(nom)) continue
      const e = this.bot.players[nom].entity
      if (e && e.position.distanceTo(moi) <= 40) liste.push({ nom, distance: Math.round(e.position.distanceTo(moi)), attaquant: this.attaquants.includes(nom) })
    }
    return liste
  }

  surAlliance (membres) {
    this.groupe = new Set(membres)
    this.journal(membres.length > 1 ? 'fait équipe avec ' + membres.filter(n => n !== this.moi).join(', ') : 'joue de nouveau seul')
    this.surChangement()
  }

  entendre (de, texte, alliance) {
    this.recus.push({ de, texte, alliance, quand: Date.now() })
    if (this.recus.length > 12) this.recus.shift()
    if (!this.automatique || !this.attaquant) return
    // Réponse « de caractère » quand aucun stratège ne décide
    if (alliance === 'proposer') {
      setTimeout(() => {
        if (this.complet()) return this.parler(de, choix(COMPLET), 'refuser')
        if (Math.random() < this.sociabilite) this.parler(de, choix(ACCEPTER), 'accepter')
        else this.parler(de, choix(REFUSER), 'refuser')
      }, hasard(1500, 4000))
    }
  }

  /** Appelé de temps en temps : un attaquant sociable propose une alliance à un rival croisé. */
  tic () {
    if (!this.automatique || !this.attaquant || this.complet() || !this.etat.enPartie) return
    for (const v of this.voisins()) {
      if (!v.attaquant || this.estAllie(v.nom)) continue
      const derniere = this.demandes.get(v.nom) || 0
      if (Date.now() - derniere < 240000) continue
      this.demandes.set(v.nom, Date.now())
      if (Math.random() < this.sociabilite) this.parler(v.nom, choix(PROPOSER), 'proposer')
      return
    }
  }

  /** Messages entendus depuis la dernière lecture (pour le stratège). */
  lire () {
    const m = this.recus
    this.recus = []
    return m
  }
}

module.exports = { Social }
