// Fabrication : planches, bâtons, établi, outils, armes, armure — dans l'ordre où un joueur s'équipe.
const { Vec3 } = require('vec3')
const { pause, jusqua } = require('../util')
const { goals } = require('./corps')

class Artisanat {
  constructor (corps) {
    this.c = corps
    this.bot = corps.bot
    this.mc = corps.mc
  }

  /**
   * Fabrique `fois` fois la recette en cliquant dans la grille, comme un joueur : les ingrédients sont posés un à un,
   * puis le résultat est pris avec Maj + clic. (bot.craft de Mineflayer se fige en 26.1 : le serveur ne renvoie
   * plus la case du résultat quand elle ne change pas.)
   */
  async grille (recette, fois, etabli) {
    const bot = this.bot
    let fenetre = bot.inventory
    let largeur = 2
    if (etabli) {
      fenetre = await Promise.race([bot.openBlock(etabli).catch(() => null), pause(4000).then(() => null)])
      if (!fenetre) return false
      largeur = 3
      await pause(150)
    }
    const clic = async (slot, bouton, mode) => {
      await Promise.race([bot.clickWindow(slot, bouton, mode).catch(() => {}), pause(1500)])
      await pause(70)
    }
    const cellules = []
    if (recette.inShape) {
      recette.inShape.forEach((ligne, r) => ligne.forEach((it, col) => {
        if (it && it.id >= 0) cellules.push({ slot: 1 + r * largeur + col, id: it.id })
      }))
    } else {
      recette.ingredients.forEach((it, i) => cellules.push({ slot: 1 + i, id: it.id }))
    }
    const resultat = recette.result.id
    const total = () => this.c.objets().filter(i => i.type === resultat).reduce((t, i) => t + i.count, 0)
    const avant = total()
    fois = Math.max(1, Math.min(fois, 32))
    let complet = true
    for (const cel of cellules) {
      let source = null
      for (let i = fenetre.inventoryStart; i < fenetre.inventoryEnd; i++) {
        const it = fenetre.slots[i]
        if (it && it.type === cel.id && (!source || it.count > source.count)) source = { slot: i, count: it.count }
      }
      if (!source) { complet = false; break }
      await clic(source.slot, 0, 0)
      const n = Math.min(fois, source.count)
      if (n >= source.count) await clic(cel.slot, 0, 0)
      else {
        for (let i = 0; i < n; i++) await clic(cel.slot, 1, 0)
        if (fenetre.selectedItem) await clic(source.slot, 0, 0)
      }
    }
    if (complet) {
      await jusqua(() => !!fenetre.slots[0], 1200, 60)
      await clic(0, 0, 1)
      await pause(250)
    }
    // Ce qui reste dans la grille retourne dans l'inventaire
    for (let slot = 1; slot <= largeur * largeur; slot++) if (fenetre.slots[slot]) await clic(slot, 0, 1)
    if (fenetre.selectedItem) {
      for (let i = fenetre.inventoryStart; i < fenetre.inventoryEnd; i++) if (!fenetre.slots[i]) { await clic(i, 0, 0); break }
    }
    if (etabli) { bot.closeWindow(fenetre); await pause(200) }
    return jusqua(() => total() > avant, 1500, 100)
  }

  etabliProche () {
    const id = this.mc.blocksByName.crafting_table.id
    const p = this.bot.findBlock({ matching: id, maxDistance: 4 })
    return p || null
  }

  /** Transforme les bûches en planches (en garde `garder` pour un feu de camp). */
  async planches (garder = 0) {
    const bot = this.bot
    let fait = false
    for (const item of this.c.objets()) {
      const m = item.name.match(/^(stripped_)?(.+)_(log|wood|stem|hyphae)$/)
      if (!m) continue
      const nombre = item.count - garder
      if (nombre <= 0) continue
      garder = 0
      const planche = this.mc.itemsByName[m[2] + '_planks']
      if (!planche) continue
      const recettes = bot.recipesFor(planche.id, null, 1, null)
      if (process.env.SD_DEBUG) this.c.journal('planches: ' + item.name + '×' + item.count + ' recettes=' + recettes.length)
      if (!recettes.length) continue
      if (await this.grille(recettes[0], nombre, null)) fait = true
    }
    return fait
  }

  nombrePlanches () { return this.c.compteSuffixe('_planks') }
  nombreBuches () { return this.c.objets().filter(i => /_(log|wood|stem)$/.test(i.name)).reduce((s, i) => s + i.count, 0) }

  async batons (minimum) {
    if (this.c.compte('stick') >= minimum) return true
    if (this.nombrePlanches() < 2) await this.planches()
    const recettes = this.bot.recipesFor(this.mc.itemsByName.stick.id, null, 1, null)
    if (!recettes.length) return false
    const fois = Math.ceil((minimum - this.c.compte('stick')) / 4)
    await this.grille(recettes[0], fois, null)
    return this.c.compte('stick') >= minimum
  }

  /** Pose un établi à côté de soi (le fabrique s'il n'y en a pas dans l'inventaire). */
  async poserEtabli () {
    const bot = this.bot
    let existant = this.etabliProche()
    if (existant) return existant
    if (!this.c.objet('crafting_table')) {
      if (this.nombrePlanches() < 4) await this.planches()
      const r = bot.recipesFor(this.mc.itemsByName.crafting_table.id, null, 1, null)
      if (!r.length) return null
      if (!await this.grille(r[0], 1, null)) return null
    }
    const pieds = this.c.pos.floored()
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1], [1, -1], [-1, 1], [2, 0], [0, 2], [-2, 0], [0, -2]]) {
      for (const dy of [0, -1, 1]) {
        const sol = this.c.bloc(pieds.offset(dx, dy - 1, dz))
        const libre = this.c.bloc(pieds.offset(dx, dy, dz))
        if (!sol || !libre || sol.boundingBox !== 'block' || libre.name !== 'air') continue
        if (await this.c.poser('crafting_table', sol, new Vec3(0, 1, 0))) {
          await pause(200)
          existant = this.etabliProche()
          if (existant) return existant
        }
      }
    }
    return null
  }

  async reprendreEtabli () {
    const etabli = this.etabliProche()
    if (!etabli) return
    await this.c.creuser(etabli)
    await this.c.ramasser(4)
  }

  /** Fabrique un objet si l'inventaire le permet (pose un établi au besoin). */
  async fabriquer (nom, quantite = 1) {
    const bot = this.bot
    const item = this.mc.itemsByName[nom]
    if (!item) return false
    let recettes = bot.recipesFor(item.id, null, 1, null)
    let etabli = null
    if (!recettes.length) {
      // Recette 3×3 : il faut un établi. On ne le pose que si la recette est faisable avec.
      etabli = this.etabliProche()
      if (!etabli) {
        const possibles = bot.recipesAll(item.id, null, true)
        if (!possibles.length) return false
        etabli = await this.poserEtabli()
        if (!etabli) return false
      }
      recettes = bot.recipesFor(item.id, null, 1, etabli)
      if (!recettes.length) return false
      if (etabli.position.distanceTo(this.c.pos) > 3.5) {
        await this.c.aller(new goals.GoalNear(etabli.position.x, etabli.position.y, etabli.position.z, 2), { delai: 6000 })
      }
    }
    const ok = await this.grille(recettes[0], quantite, etabli)
    if (process.env.SD_DEBUG) this.c.journal('fabriquer ' + nom + ' → ' + ok)
    return ok
  }

  /**
   * Fabrique tout ce qui améliore l'équipement avec ce qu'on a sur soi. Renvoie la liste de ce qui a été fait.
   * `defenseur` : ne garde pas de blocs pour monter ; `feuDeCamp` : fabrique un feu de camp si possible.
   */
  async equiper ({ feuDeCamp = false } = {}) {
    const c = this.c
    const faits = []
    const essayer = async (nom) => { if (await this.fabriquer(nom)) { faits.push(nom); return true } return false }
    const pierre = () => c.compte('cobblestone') + c.compte('cobbled_deepslate')

    if (this.nombreBuches() > 0 && this.nombrePlanches() < 12) await this.planches(feuDeCamp ? 3 : 0)

    // Outils de bois, juste de quoi passer à la pierre
    if (c.niveau('pickaxe') < 0 && this.nombrePlanches() >= 3) {
      await this.batons(2)
      await essayer('wooden_pickaxe')
    }
    // Pierre
    if (pierre() >= 3) {
      if (c.niveau('pickaxe') < 2 && await this.batons(2)) await essayer('stone_pickaxe')
      if (c.niveau('sword') < 2 && pierre() >= 2 && await this.batons(1)) await essayer('stone_sword')
      if (c.niveau('axe') < 2 && pierre() >= 3 && await this.batons(2)) await essayer('stone_axe')
    }
    // Fer : pioche, épée, puis l'armure pièce par pièce, puis le bouclier
    const fer = () => c.compte('iron_ingot')
    if (fer() >= 3 && c.niveau('pickaxe') < 4 && await this.batons(2)) await essayer('iron_pickaxe')
    if (fer() >= 2 && c.niveau('sword') < 4 && await this.batons(1)) await essayer('iron_sword')
    const armure = [['chestplate', 8], ['leggings', 7], ['helmet', 5], ['boots', 4]]
    const aPiece = (piece, matieres) => {
      const tous = [...c.objets(), ...[5, 6, 7, 8].map(s => this.bot.inventory.slots[s]).filter(Boolean)]
      return tous.some(i => matieres.some(m => i.name === m + '_' + piece))
    }
    for (const [piece, cout] of armure) {
      if (fer() >= cout && !aPiece(piece, ['iron', 'diamond', 'netherite'])) await essayer('iron_' + piece)
    }
    if (fer() >= 1 && !c.objet('shield') && !(this.bot.inventory.slots[45] && this.bot.inventory.slots[45].name === 'shield') &&
        this.nombrePlanches() >= 6) await essayer('shield')

    // Diamant : l'épée d'abord, puis l'armure
    const diamant = () => c.compte('diamond')
    if (diamant() >= 2 && c.niveau('sword') < 5 && await this.batons(1)) await essayer('diamond_sword')
    for (const [piece, cout] of armure) {
      if (diamant() >= cout && !aPiece(piece, ['diamond', 'netherite'])) await essayer('diamond_' + piece)
    }
    // Pomme dorée
    if (c.compte('gold_ingot') >= 8 && c.compte('apple') >= 1) await essayer('golden_apple')

    // Feu de camp (retour sur l'île d'un défenseur descendu au sol)
    if (feuDeCamp && !c.objet('campfire') && (c.compte('coal') + c.compte('charcoal')) >= 1 && this.nombreBuches() >= 3) {
      if (await this.batons(3)) await essayer('campfire')
    }

    if (faits.length) {
      await c.equiperArmure()
      await this.reprendreEtabli()
    }
    return faits
  }
}

module.exports = { Artisanat }
