// Ce que le bot sait du déroulement de la partie. Il l'apprend comme un joueur : par les annonces du chat.
const EventEmitter = require('events')

class Etat extends EventEmitter {
  constructor (bot, regles) {
    super()
    this.regles = regles
    this.enPartie = false
    this.finie = false
    this.debut = 0
    this.pvp = false
    this.bordureDepuis = 0       // instant où la bordure a commencé à se réduire
    this.deathmatch = false
    this.capture = null          // nom de l'attaquant en train de prendre le drapeau
    this.elimines = new Set()
    this.drapeauRevele = null    // coordonnées annoncées au deathmatch

    bot.on('messagestr', (msg, position) => {
      if (position === 'game_info') return
      this.lire(msg)
    })
  }

  lire (msg) {
    if (!this.enPartie && !this.finie && /Vous êtes (Attaquant|Défenseur)/.test(msg)) {
      this.enPartie = true
      this.debut = Date.now()
      this.emit('debut')
      this.emit('annonce', 'La partie commence')
    }
    if (!this.enPartie) return

    if (msg.includes('Le PvP est activé')) { this.pvp = true; this.emit('pvp'); this.emit('annonce', 'PvP activé') }
    if (msg.includes('La bordure commence à se réduire')) { this.bordureDepuis = Date.now(); this.emit('annonce', 'La bordure se réduit') }
    if (msg.includes('DEATHMATCH !')) {
      this.deathmatch = true
      this.emit('deathmatch')
      this.emit('annonce', 'Deathmatch')
    }
    let m = msg.match(/Le drapeau est révélé : (-?\d+) (-?\d+) (-?\d+)/)
    if (m) { this.drapeauRevele = { x: +m[1], y: +m[2], z: +m[3] }; this.emit('drapeauRevele', this.drapeauRevele) }

    m = msg.match(/(\S+) prend le drapeau !/)
    if (m) { this.capture = m[1]; this.emit('capture', m[1]); this.emit('annonce', m[1] + ' prend le drapeau') }
    if (msg.includes('la prise du drapeau est interrompue') || msg.includes('La prise du drapeau est interrompue')) {
      this.emit('annonce', 'Prise du drapeau interrompue (' + (this.capture || '?') + ')')
      this.capture = null
      this.emit('captureFin')
    }

    m = msg.match(/(\S+) (?:a été éliminé par (\S+?)\.|est éliminé)/)
    if (m) {
      this.elimines.add(m[1])
      this.emit('elimine', m[1])
      this.emit('annonce', m[1] + (m[2] ? ' éliminé par ' + m[2] : ' éliminé'))
    }
    m = msg.match(/(\S+) (?:a été tué par (\S+?)\.|est mort\.)/)
    if (m) this.emit('annonce', m[1] + (m[2] ? ' tué par ' + m[2] : ' mort') + ' (défenseur, il reviendra)')

    if (msg.includes('Fin de la partie')) {
      this.finie = true
      this.enPartie = false
      this.emit('annonce', msg.replace(/\s+/g, ' ').trim())
      this.emit('fin')
    }
  }

  /** Secondes écoulées depuis le début de la partie. */
  get secondes () { return this.debut ? (Date.now() - this.debut) / 1000 : 0 }
  get minutes () { return this.secondes / 60 }

  /** Rayon actuel de la bordure, calculé comme le fait le plugin (réduction linéaire à vitesse fixe). */
  rayonBordure () {
    const b = this.regles.bordure
    if (!b.active) return b.max   // bordure fixe : on y perd de la vie comme sous les autres
    // L'annonce peut avoir été manquée (bot mort à ce moment-là) : on se fie alors à la minute prévue
    const depart = this.bordureDepuis || (this.minutes >= b.minute ? this.debut + b.minute * 60000 : 0)
    if (!depart) return b.max
    return Math.max(b.min, b.max - b.vitesse * (Date.now() - depart) / 1000)
  }

  /** Rayon qu'aura la bordure dans `secondes` secondes : sert à anticiper, comme un joueur qui regarde l'heure. */
  rayonBordureDans (secondes) {
    const b = this.regles.bordure
    if (!b.active) return b.max
    const depart = this.bordureDepuis || (this.debut + b.minute * 60000)
    const ecoule = (Date.now() + secondes * 1000 - depart) / 1000
    if (ecoule <= 0) return b.max
    return Math.max(b.min, b.max - b.vitesse * ecoule)
  }
}

module.exports = { Etat }
