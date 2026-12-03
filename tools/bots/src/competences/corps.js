// Gestes de base d'un joueur : se déplacer, creuser, poser, ramasser, manger, s'équiper, voir.
const { Movements, goals } = require('mineflayer-pathfinder')
const { Vec3 } = require('vec3')
const { pause, jusqua } = require('../util')

const BLOCS_A_POSER = ['cobblestone', 'cobbled_deepslate', 'dirt', 'stone', 'andesite', 'diorite', 'granite', 'tuff',
  'deepslate', 'netherrack', 'oak_planks', 'spruce_planks', 'birch_planks', 'dark_oak_planks', 'jungle_planks',
  'acacia_planks', 'cherry_planks', 'mangrove_planks', 'pale_oak_planks', 'sandstone', 'calcite', 'stone_bricks']
const INTOUCHABLES = ['chest', 'trapped_chest', 'barrier', 'spawner', 'bedrock', 'campfire', 'soul_campfire',
  'light_blue_banner', 'light_blue_wall_banner', 'ender_chest', 'barrel']
const NIVEAUX = ['wooden', 'golden', 'stone', 'copper', 'iron', 'diamond', 'netherite']
const NIVEAUX_ARMURE = ['leather', 'golden', 'copper', 'chainmail', 'iron', 'diamond', 'netherite']
const NOURRITURE = ['cooked_beef', 'cooked_porkchop', 'cooked_mutton', 'cooked_chicken', 'cooked_rabbit', 'cooked_cod',
  'cooked_salmon', 'bread', 'baked_potato', 'apple', 'carrot', 'beef', 'porkchop', 'mutton', 'chicken', 'melon_slice',
  'sweet_berries', 'cookie', 'pumpkin_pie', 'golden_carrot']

class Corps {
  constructor (bot, journal) {
    this.bot = bot
    this.journal = journal
    this.mc = require('minecraft-data')(bot.version)
    const ids = noms => noms.map(n => this.mc.itemsByName[n]).filter(Boolean).map(i => i.id)

    const base = () => {
      const m = new Movements(bot)
      m.allowParkour = true
      m.allowSprinting = true
      m.maxDropDown = 4
      m.infiniteLiquidDropdownDistance = false     // pas de saut de l'ange dans un lac (ni du haut de l'île)
      m.canOpenDoors = true
      m.scafoldingBlocks = ids(BLOCS_A_POSER)
      for (const n of INTOUCHABLES) if (this.mc.blocksByName[n]) m.blocksCantBreak.add(this.mc.blocksByName[n].id)
      for (const n of ['campfire', 'soul_campfire', 'magma_block', 'sweet_berry_bush', 'cobweb', 'powder_snow']) {
        if (this.mc.blocksByName[n]) m.blocksToAvoid.add(this.mc.blocksByName[n].id)
      }
      return m
    }
    // Deux façons de marcher : en se frayant un chemin (creuse, pose des blocs, monte en tour),
    // ou « proprement » (dans le château : on ne casse rien et on ne pose rien)
    this.mvLibre = base()
    this.mvLibre.canDig = true
    this.mvLibre.allow1by1towers = true
    this.mvPropre = base()
    this.mvPropre.canDig = false
    this.mvPropre.allow1by1towers = false
    this.mvPropre.scafoldingBlocks = []
    bot.pathfinder.thinkTimeout = 6000
    bot.pathfinder.tickTimeout = 12
    bot.pathfinder.setMovements(this.mvLibre)
    bot.setMaxListeners(60)
    this.corrigerEnchantements()
    this.replacements = 0
    bot.on('forcedMove', () => { this.replacements++ })
  }

  /**
   * Mineflayer 4.39 lit mal les enchantements des objets en 26.1 (il renvoie le composant brut au lieu d'une liste),
   * et le calcul du temps de creusage plante dès que l'outil est enchanté — or le plugin enchante tous les outils.
   * On remet la liste au format attendu : [{ name: 'efficiency', lvl: 3 }, …].
   */
  corrigerEnchantements () {
    const bot = this.bot
    const exemple = bot.inventory.items()[0] || bot.heldItem
    if (!exemple) { setTimeout(() => this.corrigerEnchantements(), 1000); return }
    const proto = Object.getPrototypeOf(exemple)
    if (proto.__enchantsCorriges) return
    const origine = Object.getOwnPropertyDescriptor(proto, 'enchants')
    const registre = bot.registry
    Object.defineProperty(proto, 'enchants', {
      configurable: true,
      get () {
        let brut
        try { brut = origine.get.call(this) } catch (e) { return [] }
        if (Array.isArray(brut)) return brut
        const liste = brut && (brut.enchantments || brut.levels)
        if (!Array.isArray(liste)) return []
        return liste.map(e => {
          const info = typeof e.id === 'number' ? (registre.enchantments[e.id] || registre.enchantmentsArray[e.id]) : registre.enchantmentsByName[String(e.id).replace('minecraft:', '')]
          return { name: info ? info.name : null, lvl: e.level !== undefined ? e.level : e.lvl }
        }).filter(e => e.name)
      }
    })
    proto.__enchantsCorriges = true
  }

  /** Décrit ce qui entoure le bot quand il est coincé (mode débogage). */
  diagnostic () {
    const bot = this.bot
    const P = bot.entity.position
    const lignes = []
    for (let dy = 2; dy >= -1; dy--) {
      const rang = []
      for (let dz = -1; dz <= 1; dz++) for (let dx = -1; dx <= 1; dx++) { const b = bot.blockAt(P.offset(dx, dy, dz)); rang.push(b ? b.name + '#' + b.stateId : '?') }
      lignes.push('y' + (dy >= 0 ? '+' : '') + dy + ': ' + rang.join(' '))
    }
    this.journal('COINCÉ en ' + P.x.toFixed(2) + ' ' + P.y.toFixed(2) + ' ' + P.z.toFixed(2) + ' sol=' + bot.entity.onGround + ' v=' + bot.entity.velocity.toString() +
      ' replacements serveur=' + this.replacements + ' ctrl=' + ['forward', 'back', 'left', 'right', 'jump', 'sprint', 'sneak'].filter(k => bot.getControlState(k)).join('+') +
      ' collH=' + bot.entity.isCollidedHorizontally + ' eau=' + bot.entity.isInWater + ' toile=' + bot.entity.isInWeb + ' | ' + lignes.join(' | '))
  }

  /** Fait contourner un endroit par tous les trajets (coût élevé pour y marcher, à `rayon` blocs près). */
  eviter (point, rayon) {
    const cout = b => (b && b.position && Math.abs(b.position.y - point.y) <= 3 &&
      Math.hypot(b.position.x + 0.5 - point.x, b.position.z + 0.5 - point.z) < rayon) ? 100 : 0
    this.mvLibre.exclusionAreasStep.push(cout)
    this.mvPropre.exclusionAreasStep.push(cout)
  }

  get pos () { return this.bot.entity.position }
  get vivant () { return this.bot.entity && this.bot.health > 0 && this.bot.game.gameMode === 'survival' }

  // ── Déplacements ────────────────────────────────────────────────────────

  /** Marche jusqu'au but. Renvoie true si le but est atteint. `jeton.annule` interrompt le trajet. */
  async aller (but, { delai = 30000, creuser = true, jeton = null } = {}) {
    const bot = this.bot
    if (!this.vivant) return false
    // Sans pioche, on ne se fraye pas un chemin à travers la roche
    this.mvLibre.canDig = this.niveau('pickaxe') >= 0
    bot.pathfinder.setMovements(creuser ? this.mvLibre : this.mvPropre)
    let termine = false
    // Coincé (ni déplacement ni creusage pendant 12 s) : on abandonne ce trajet, la décision suivante en choisira un autre
    let repere = this.pos.clone()
    let depuis = Date.now()
    const garde = setInterval(() => {
      if (termine) return
      if (jeton && jeton.annule) return bot.pathfinder.stop()
      if (this.pos.distanceTo(repere) > 0.8 || bot.targetDigBlock) { repere = this.pos.clone(); depuis = Date.now() } else if (Date.now() - depuis > 12000) {
        if (process.env.SD_DEBUG) this.diagnostic()
        bot.pathfinder.setGoal(null)
      }
    }, 150)
    const limite = setTimeout(() => { if (!termine) bot.pathfinder.setGoal(null) }, delai)
    try {
      await Promise.race([
        bot.pathfinder.goto(but),
        new Promise((resolve, reject) => setTimeout(() => reject(new Error('trop long')), delai + 3000))
      ])
      return true
    } catch (e) {
      if (process.env.SD_DEBUG) this.journal('aller: échec (' + e.message + ') depuis ' + this.pos.floored())
      return false
    } finally {
      termine = true
      clearInterval(garde)
      clearTimeout(limite)
      bot.pathfinder.setGoal(null)
    }
  }

  allerPres (p, rayon = 2, options = {}) { return this.aller(new goals.GoalNear(p.x, p.y, p.z, rayon), options) }
  allerXZ (x, z, rayon = 2, options = {}) { return this.aller(new goals.GoalNearXZ(x, z, rayon), options) }

  arreter () {
    this.bot.pathfinder.setGoal(null)
    this.bot.clearControlStates()
    try { this.bot.stopDigging() } catch (e) {}
  }

  // ── Blocs ───────────────────────────────────────────────────────────────

  bloc (p) { return this.bot.blockAt(p instanceof Vec3 ? p : new Vec3(p.x, p.y, p.z)) }
  solide (p) { const b = this.bloc(p); return !!b && b.boundingBox === 'block' }
  vide (p) { const b = this.bloc(p); return !!b && b.boundingBox === 'empty' && !/lava|water|fire/.test(b.name) }

  /** Un bloc touche-t-il de l'air ? (ce qu'un joueur peut voir dans une grotte ou sa galerie) */
  expose (p) {
    for (const d of [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]) {
      const b = this.bloc(p.offset(d[0], d[1], d[2]))
      if (b && b.boundingBox === 'empty') return true
    }
    return false
  }

  /** Ligne de vue dégagée entre les yeux du bot et un point (les blocs pleins la coupent). */
  voit (point, marge = 0.7) {
    const oeil = this.pos.offset(0, 1.62, 0)
    const d = point.minus(oeil)
    const longueur = d.norm()
    if (longueur < 0.5) return true
    const pas = d.scaled(0.4 / longueur)
    let p = oeil.clone()
    for (let l = 0; l < longueur - marge; l += 0.4) {
      p = p.plus(pas)
      const b = this.bot.blockAt(p)
      if (b && b.boundingBox === 'block' && !/glass|leaves|bars|fence|banner|barrier/.test(b.name)) return false
    }
    return true
  }

  /** Casse un bloc avec le bon outil. Renvoie true si le bloc a été cassé. */
  async creuser (bloc) {
    const bot = this.bot
    if (!bloc || bloc.boundingBox === 'empty' && bloc.name === 'air') return false
    if (INTOUCHABLES.includes(bloc.name)) return false
    const outil = bot.pathfinder.bestHarvestTool(bloc)
    // Règle de base de Minecraft : la roche et les minerais ne se cassent qu'avec la bonne pioche (sinon c'est très
    // lent et rien ne tombe). Terre, bois, feuilles : à la main ou avec l'outil adapté.
    if (bloc.harvestTools && Object.keys(bloc.harvestTools).length) {
      if (!outil || !bloc.harvestTools[outil.type]) return false
    }
    try {
      if (outil) await bot.equip(outil, 'hand')
      if (process.env.SD_DEBUG && outil && !this.enchVus) { this.enchVus = true; this.journal('outil ' + outil.name + ' enchantements lus : ' + JSON.stringify(outil.enchants) + ' → ' + Math.round(bot.digTime(bloc)) + ' ms sur ' + bloc.name) }
      const duree = bot.digTime(bloc)
      if (!isFinite(duree) || duree > 20000) return false
      let fini = false
      const resultat = await Promise.race([
        bot.dig(bloc, true).then(() => { fini = true; return true }),
        pause(duree + 4000).then(() => false)
      ])
      if (!fini) { try { bot.stopDigging() } catch (e) {} }
      if (process.env.SD_DEBUG && !resultat) this.journal('creuser: délai dépassé sur ' + bloc.name + ' (' + Math.round(duree) + ' ms)')
      return resultat
    } catch (e) {
      if (process.env.SD_DEBUG && !this.erreurVue) { this.erreurVue = true; this.journal('creuser: ' + bloc.name + ' → ' + e.message) }
      await pause(200)
      return false
    }
  }

  /** Pose un bloc de l'inventaire contre la face d'un bloc de référence. */
  async poser (nomItem, reference, face = new Vec3(0, 1, 0)) {
    const item = typeof nomItem === 'string' ? this.objet(nomItem) : nomItem
    if (!item || !reference) return false
    try {
      await this.bot.equip(item, 'hand')
      await this.bot.placeBlock(reference, face)
      return true
    } catch (e) {
      // Le serveur a pu poser le bloc sans que la confirmation arrive à temps
      const b = this.bloc(reference.position.plus(face))
      return !!b && b.name !== 'air'
    }
  }

  /** Premier bloc de construction disponible dans l'inventaire. */
  blocAPoser () {
    for (const n of BLOCS_A_POSER) { const i = this.objet(n); if (i) return i }
    return null
  }

  nombreBlocsAPoser () { return BLOCS_A_POSER.reduce((s, n) => s + this.compte(n), 0) }

  /** Ramasse les objets tombés à proximité (ce qu'on vient de casser). */
  async ramasser (rayon = 6, jeton = null) {
    const bot = this.bot
    for (let i = 0; i < 6; i++) {
      if (jeton && jeton.annule) return
      const butin = Object.values(bot.entities)
        .filter(e => e.name === 'item' && e.position.distanceTo(this.pos) < rayon)
        .sort((a, b) => a.position.distanceTo(this.pos) - b.position.distanceTo(this.pos))[0]
      if (!butin) return
      await this.aller(new goals.GoalNear(butin.position.x, butin.position.y, butin.position.z, 0.7), { delai: 5000, jeton })
      await pause(150)
    }
  }

  // ── Inventaire ──────────────────────────────────────────────────────────

  objets () { return this.bot.inventory.items() }
  objet (nom) { return this.objets().find(i => i.name === nom) || null }
  compte (nom) { return this.objets().filter(i => i.name === nom).reduce((s, i) => s + i.count, 0) }
  compteSuffixe (suffixe) { return this.objets().filter(i => i.name.endsWith(suffixe)).reduce((s, i) => s + i.count, 0) }

  /** Niveau du meilleur outil de ce type (« pickaxe », « sword », « axe ») : -1 si aucun, 0 bois … 5 diamant. */
  niveau (type) {
    let best = -1
    for (const i of this.objets()) {
      if (!i.name.endsWith('_' + type)) continue
      best = Math.max(best, NIVEAUX.indexOf(i.name.slice(0, -type.length - 1)))
    }
    return best
  }

  meilleur (type) {
    return this.objets().filter(i => i.name.endsWith('_' + type))
      .sort((a, b) => NIVEAUX.indexOf(b.name.split('_')[0]) - NIVEAUX.indexOf(a.name.split('_')[0]))[0] || null
  }

  /** Arme de mêlée : la meilleure épée, à défaut la meilleure hache. */
  arme () { return this.meilleur('sword') || this.meilleur('axe') }

  /** Met les meilleures pièces d'armure de l'inventaire. */
  async equiperArmure () {
    const cases = { helmet: ['head', 5], chestplate: ['torso', 6], leggings: ['legs', 7], boots: ['feet', 8] }
    for (const [piece, [destination, slot]] of Object.entries(cases)) {
      const portee = this.bot.inventory.slots[slot]
      const rang = i => i ? NIVEAUX_ARMURE.indexOf(i.name.split('_')[0]) : -1
      const mieux = this.objets().filter(i => i.name.endsWith('_' + piece) && i.slot !== slot)
        .sort((a, b) => rang(b) - rang(a))[0]
      if (mieux && rang(mieux) > rang(portee)) {
        try { await this.bot.equip(mieux, destination); await pause(150) } catch (e) {}
      }
    }
    const bouclier = this.objet('shield')
    if (bouclier && bouclier.slot !== 45) { try { await this.bot.equip(bouclier, 'off-hand') } catch (e) {} }
  }

  /** Points d'armure portés (indicatif, pour décider si on est prêt à se battre). */
  pointsArmure () {
    const valeur = { leather: 1, golden: 2, chainmail: 2, copper: 2, iron: 3, diamond: 4, netherite: 4 }
    let total = 0
    for (const slot of [5, 6, 7, 8]) {
      const i = this.bot.inventory.slots[slot]
      if (i) total += valeur[i.name.split('_')[0]] || 0
    }
    return total
  }

  // ── Survie ──────────────────────────────────────────────────────────────

  aFaim () { return this.bot.food <= 14 || (this.bot.health < 14 && this.bot.food < 20) }

  /** Mange ce qu'il y a de mieux. Pomme dorée gardée pour les urgences. */
  async manger ({ urgence = false } = {}) {
    const bot = this.bot
    let item = null
    if (urgence) item = this.objet('golden_apple') || this.objet('enchanted_golden_apple')
    if (!item) for (const n of NOURRITURE) { item = this.objet(n); if (item) break }
    if (!item) return false
    try {
      await bot.equip(item, 'hand')
      bot.clearControlStates()
      await Promise.race([bot.consume(), pause(4000)])
      return true
    } catch (e) {
      return false
    }
  }

  nourritureRestante () { return NOURRITURE.reduce((s, n) => s + this.compte(n), 0) }

  /** Attend d'être posé au sol (après une chute ou une téléportation). */
  async auSol (delai = 6000) { return jusqua(() => this.bot.entity.onGround, delai) }
}

module.exports = { Corps, goals, BLOCS_A_POSER }
