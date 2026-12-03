// Baguette et sorts, par les vraies commandes du jeu : jeter la baguette (Q) ouvre la roue, le Livre des sorts
// est à gauche, on y apprend un sort contre des niveaux ; accroupi + molette change de case ; clic droit lance.
const { pause, attendre, jusqua, nomObjet, reaction } = require('../util')

const NOMS = {
  fireball: 'Boule du Phénix',
  teleport: 'Portus Instantum',
  apparition: 'Apparition',
  ventus: 'Ventus',
  fulgurchaine: 'Fulgur Dumbledore',
  episkey: 'Episkey',
  lumos: 'Lumos',
  protegomaxima: 'Protego Maxima',
  freeze: 'Imobulus',
  avadakedavra: 'Avada Kedavra',
  accio: 'Accio',
  portals: 'Umbra Porta',
  switch: 'Switch',
  speed: 'Celeritas',
  expelliarmus: 'Expelliarmus',
  stupefix: 'Stupéfix',
  protego: 'Protego',
  reparo: 'Reparo',
  bombarda: 'Bombarda',
  skyvence: 'Bon anniversaire Skyvence !'
}
// Ordre d'enregistrement des sorts dans le plugin (c'est l'ordre du deck de départ)
const ORDRE = ['fireball', 'teleport', 'apparition', 'ventus', 'fulgurchaine', 'episkey', 'lumos', 'protegomaxima',
  'freeze', 'avadakedavra', 'accio', 'portals', 'switch', 'speed', 'expelliarmus', 'stupefix', 'protego', 'reparo',
  'bombarda', 'skyvence']
const TAILLE_DECK = 4

// Styles de jeu : la liste des sorts que le joueur veut apprendre, dans l'ordre
const STYLES = {
  duelliste: ['expelliarmus', 'fireball', 'stupefix'],
  mage: ['fireball', 'protego', 'avadakedavra'],
  gardien: ['protego', 'stupefix', 'freeze'],
  eclaireur: ['speed', 'expelliarmus', 'bombarda'],
  soigneur: ['protego', 'episkey', 'stupefix'],
  foudre: ['expelliarmus', 'fulgurchaine', 'fireball']
}

class Sorts {
  constructor (corps, regles, style, journal) {
    this.c = corps
    this.bot = corps.bot
    this.regles = regles
    this.journal = journal
    this.style = style
    const actif = id => !regles.sorts.retires.includes(id)
    this.cout = id => regles.sorts.cout[id] !== undefined ? regles.sorts.cout[id] : 99
    this.souhaits = (STYLES[style] || STYLES.duelliste).filter(actif)
    this.connus = new Set(ORDRE.filter(id => actif(id) && this.cout(id) === 0))
    this.deck = [...this.connus].slice(0, TAILLE_DECK)
    while (this.deck.length < TAILLE_DECK) this.deck.push(null)
    this.caseActive = 0
    this.pret = {}                 // id → instant où le sort sera rechargé
    this.dernierEssai = 0

    // Le serveur dit quand un sort n'était pas prêt : on recale notre horloge dessus
    this.bot.on('messagestr', (msg, position) => {
      if (position !== 'game_info') return
      const m = msg.match(/(.+) pas prêt — ([\d.,]+)s/)
      if (!m) return
      const id = Object.keys(NOMS).find(k => NOMS[k] === m[1].trim())
      if (id) this.pret[id] = Date.now() + parseFloat(m[2].replace(',', '.')) * 1000
    })
  }

  baguette () { return this.c.objets().find(i => i.name === 'paper' && nomObjet(i).includes('Baguette')) || null }

  async tenirBaguette () {
    const item = this.baguette()
    if (!item) return false
    if (this.bot.heldItem && this.bot.heldItem.slot === item.slot) return true
    try { await this.bot.equip(item, 'hand'); await pause(60); return true } catch (e) { return false }
  }

  /** Prochain sort de la liste de souhaits que le bot peut se payer, ou null. */
  aApprendre () {
    const libre = this.deck.includes(null)
    if (!libre || !this.baguette()) return null
    const id = this.souhaits.find(s => !this.connus.has(s))
    if (!id || this.bot.experience.level < this.cout(id)) return null
    return id
  }

  /** Ouvre la roue des sorts, vise le Livre des sorts à gauche, y apprend le sort. */
  async apprendre (id) {
    const bot = this.bot
    if (Date.now() - this.dernierEssai < 20000) return false
    this.dernierEssai = Date.now()
    if (!await this.tenirBaguette()) return false
    bot.clearControlStates()
    const oeil = () => bot.entity.position.offset(0, 1.62, 0)
    // Face au sud : la roue s'oriente d'après le regard au moment de l'ouverture
    await bot.lookAt(oeil().offset(0, 0, 5), true)
    await pause(250)
    bot._client.write('block_dig', { status: 4, location: { x: 0, y: 0, z: 0 }, face: 0, sequence: 0 })   // touche « jeter »
    await pause(450)
    await bot.lookAt(oeil().offset(2.5, 0, 0), true)        // le Livre des sorts, à gauche
    await pause(350)
    let ouverture = attendre(bot, 'windowOpen', 3000)
    bot.activateItem()
    let fenetre = await ouverture
    bot.deactivateItem()
    if (process.env.SD_DEBUG) this.journal('sorts: livre ' + (fenetre ? 'ouvert (' + fenetre.slots.slice(0, 54).filter(Boolean).map(i => nomObjet(i)).filter(Boolean).slice(0, 6).join(' / ') + '…)' : 'PAS ouvert, objet en main ' + (bot.heldItem ? nomObjet(bot.heldItem) : '-')))
    if (!fenetre) return false
    await reaction(400)
    const slot = fenetre.slots.findIndex((it, i) => i < 54 && it && nomObjet(it).trim().endsWith(NOMS[id]))
    if (process.env.SD_DEBUG) this.journal('sorts: case du sort ' + NOMS[id] + ' = ' + slot)
    if (slot < 0) { bot.closeWindow(fenetre); return false }
    ouverture = attendre(bot, 'windowOpen', 3000)
    bot.clickWindow(slot, 0, 0).catch(() => {})
    fenetre = await ouverture
    if (!fenetre) { if (bot.currentWindow) bot.closeWindow(bot.currentWindow); return false }
    await reaction(400)
    const niveauAvant = bot.experience.level
    ouverture = attendre(bot, 'windowOpen', 2500)
    bot.clickWindow(22, 0, 0).catch(() => {})
    await ouverture
    await jusqua(() => bot.experience.level < niveauAvant, 1500)
    if (bot.currentWindow) bot.closeWindow(bot.currentWindow)
    await pause(200)
    if (process.env.SD_DEBUG) this.journal('sorts: niveau ' + niveauAvant + ' → ' + bot.experience.level)
    if (bot.experience.level >= niveauAvant) return false
    this.connus.add(id)
    this.deck[this.deck.indexOf(null)] = id
    this.journal('apprend le sort ' + NOMS[id] + ' (' + this.cout(id) + ' niveaux)')
    return true
  }

  /** Accroupi + molette : amène la case voulue du deck en case active. */
  async choisirCase (voulue) {
    const bot = this.bot
    if (voulue === this.caseActive) return true
    const avance = (voulue - this.caseActive + TAILLE_DECK) % TAILLE_DECK
    const sens = avance <= 2 ? 1 : -1
    const pas = avance <= 2 ? avance : TAILLE_DECK - avance
    bot.setControlState('sneak', true)
    await pause(130)
    for (let i = 0; i < pas; i++) {
      const tenu = bot.quickBarSlot
      bot.setQuickBarSlot((tenu + sens + 9) % 9)
      // Le serveur refuse le changement d'objet et le traduit en changement de case du deck
      await jusqua(() => bot.quickBarSlot === tenu, 600, 20)
      if (bot.quickBarSlot !== tenu) bot.setQuickBarSlot(tenu)
      this.caseActive = (this.caseActive + sens + TAILLE_DECK) % TAILLE_DECK
      await pause(60)
    }
    bot.setControlState('sneak', false)
    await pause(80)
    return true
  }

  disponible (id) { return this.deck.includes(id) && (this.pret[id] || 0) <= Date.now() }

  /** Lance un sort du deck en visant un point. */
  async lancer (id, point) {
    const bot = this.bot
    if (!this.disponible(id)) return false
    if (!await this.tenirBaguette()) return false
    await this.choisirCase(this.deck.indexOf(id))
    if (point) await bot.lookAt(point, true).catch(() => {})
    await pause(90)
    bot.activateItem()
    await pause(80)
    bot.deactivateItem()
    this.pret[id] = Date.now() + (this.regles.sorts.recharge[id] || 20) * 1000
    return true
  }

  /**
   * Sort à lancer dans la situation donnée, ou null.
   * @param s { dist, vue, pv, pvMax, capture: le bot prend le drapeau, poursuite: la cible s'éloigne }
   */
  choisir (s) {
    const d = s.dist
    const ok = id => this.disponible(id)
    if (ok('protego') && d <= 5 && (s.capture || s.pv <= s.pvMax * 0.45)) return 'protego'
    if (ok('protegomaxima') && s.capture && d > 6) return 'protegomaxima'
    if (ok('episkey') && s.pv <= s.pvMax * 0.5 && d > 7) return 'episkey'
    if (!s.vue) return null
    if (ok('freeze') && d <= 4) return 'freeze'
    if (ok('stupefix') && d >= 2.5 && d <= 18) return 'stupefix'
    if (ok('expelliarmus') && d <= 16) return 'expelliarmus'
    if (ok('fulgurchaine') && d <= 9) return 'fulgurchaine'
    if (ok('avadakedavra') && d >= 4 && d <= 20) return 'avadakedavra'
    if (ok('fireball') && d >= 5 && d <= 24) return 'fireball'
    if (ok('bombarda') && d >= 6 && d <= 28) return 'bombarda'
    if (ok('apparition') && d >= 7 && d <= 18) return 'apparition'
    if (ok('speed') && d >= 10) return 'speed'
    return null
  }
}

module.exports = { Sorts, NOMS, STYLES }
