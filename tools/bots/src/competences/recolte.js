// Récolte : bois, pierre, minerais, coffres des structures, viande. Le bot ne « voit » que ce qu'un joueur verrait :
// un minerai n'est une cible que s'il touche de l'air (paroi de grotte, ou la galerie que le bot vient de creuser).
const { Vec3 } = require('vec3')
const { pause, hasard, distXZ } = require('../util')
const { goals } = require('./corps')

// Intérêt de chaque minerai : équipement d'abord, puis expérience (sorts) et minerais spéciaux du plugin
const VALEUR = {
  diamond: 14, iron: 10, ancient_debris: 12, nether_quartz: 11, nether_gold: 8, gold: 5, coal: 4, lapis: 4, redstone: 4, copper: 1, emerald: 3
}
const DECHETS = ['diorite', 'granite', 'andesite', 'tuff', 'gravel', 'flint', 'wheat_seeds', 'rotten_flesh', 'bone',
  'string', 'spider_eye', 'raw_copper', 'copper_ingot', 'calcite', 'dripstone_block', 'pointed_dripstone', 'moss_block',
  'oak_sapling', 'spruce_sapling', 'birch_sapling', 'dark_oak_sapling', 'feather', 'leather', 'white_wool', 'egg',
  'gunpowder', 'poppy', 'dandelion', 'short_grass', 'fern', 'snowball', 'ice', 'packed_ice', 'sand', 'clay_ball', 'kelp']

function famille (nom) {
  return nom.replace('deepslate_', '').replace(/_ore$/, '')
}

class Recolte {
  /**
   * @param dansZone (x, z) → true si l'endroit est jouable (dans la bordure, avec une marge)
   */
  constructor (corps, artisanat, dansZone) {
    this.c = corps
    this.bot = corps.bot
    this.mc = corps.mc
    this.artisanat = artisanat
    this.dansZone = dansZone
    this.idsBuches = this.mc.blocksArray.filter(b => /^(?!stripped_).+_log$/.test(b.name)).map(b => b.id)
    this.idsMinerais = this.mc.blocksArray.filter(b => /_ore$/.test(b.name) || b.name === 'ancient_debris').map(b => b.id)
    this.rates = new Set()          // blocs qu'on n'a pas réussi à atteindre
    this.cap = null                 // direction de la galerie en cours
    this.coffresVus = new Set()
    this.minerais = {}              // ce que le bot a miné (pour le résumé)
    this.yMin = null                // couche sous laquelle il ne mine plus (il y a trouvé de la lave)
  }

  cle (p) { return p.x + ',' + p.y + ',' + p.z }

  // ── Bois ────────────────────────────────────────────────────────────────

  /** Va abattre l'arbre le plus proche (une bûche cassée fait tomber tout l'arbre). */
  async bois (jeton) {
    const bot = this.bot
    const c = this.c
    const positions = bot.findBlocks({ matching: this.idsBuches, maxDistance: 64, count: 200 })
      .filter(p => !this.rates.has(this.cle(p)) && this.dansZone(p.x, p.z) && Math.abs(p.y - c.pos.y) < 24)
      .sort((a, b) => a.distanceTo(c.pos) - b.distanceTo(c.pos))
    if (process.env.SD_DEBUG) this.c.journal('bois: ' + positions.length + ' bûches, pos ' + c.pos.floored() + ' zone ' + this.dansZone(c.pos.x, c.pos.z))
    if (!positions.length) return false
    // Pied de l'arbre : la bûche la plus basse de la colonne
    let pied = positions[0]
    while (this.idsBuches.includes((c.bloc(pied.offset(0, -1, 0)) || {}).type)) pied = pied.offset(0, -1, 0)

    const arrive = await c.aller(new goals.GoalNear(pied.x, pied.y, pied.z, 2), { delai: 30000, jeton })
    if (jeton.annule) return 'pris'
    const bloc = c.bloc(pied)
    if (process.env.SD_DEBUG) this.c.journal('bois: pied ' + pied + ' arrive=' + arrive + ' dist=' + pied.distanceTo(c.pos).toFixed(1))
    if (!arrive || !bloc || bloc.position.distanceTo(c.pos) > 5) { for (const q of positions.slice(0, 12)) if (Math.abs(q.x - pied.x) <= 2 && Math.abs(q.z - pied.z) <= 2) this.rates.add(this.cle(q)); this.rates.add(this.cle(pied)); return 'rate' }
    if (!this.idsBuches.includes(bloc.type)) return 'rate'
    const avant = this.artisanat.nombreBuches()
    const casse = await c.creuser(bloc)
    await pause(400)
    await c.ramasser(7, jeton)
    if (process.env.SD_DEBUG) this.c.journal('bois: cassé=' + casse + ' bûches ' + avant + ' → ' + this.artisanat.nombreBuches())
    if (this.artisanat.nombreBuches() === avant) {
      // L'arbre n'est pas tombé d'un coup (réglage « timber » coupé, ou bûches décoratives) : on monte la colonne
      for (let y = 1; y <= 4; y++) {
        const b = c.bloc(pied.offset(0, y, 0))
        if (b && this.idsBuches.includes(b.type) && b.position.distanceTo(c.pos.offset(0, 1.6, 0)) < 4.8) await c.creuser(b)
      }
      await c.ramasser(5, jeton)
      if (this.artisanat.nombreBuches() === avant) { this.rates.add(this.cle(pied)); return 'rate' }
    }
    return 'pris'
  }

  // ── Minerais ────────────────────────────────────────────────────────────

  minable (bloc) {
    if (!bloc || !bloc.harvestTools) return true
    const outil = this.bot.pathfinder.bestHarvestTool(bloc)
    return !!outil && !!bloc.harvestTools[outil.type]
  }

  /** Minerai visible le plus intéressant autour du bot, ou null. */
  mineraiVisible (rayon = 18) {
    const c = this.c
    let meilleur = null
    let score = -Infinity
    for (const p of this.bot.findBlocks({ matching: this.idsMinerais, maxDistance: rayon, count: 120 })) {
      if (this.rates.has(this.cle(p)) || !this.dansZone(p.x, p.z)) continue
      if (this.yMin != null && p.y < this.yMin) continue
      if (!c.expose(p)) continue
      const bloc = c.bloc(p)
      if (!this.minable(bloc)) continue
      const valeur = VALEUR[famille(bloc.name)] || 2
      if (valeur <= 1 && c.compte('cobblestone') > 32) continue
      const s = valeur * 2 - p.distanceTo(c.pos) - Math.abs(p.y - c.pos.y)
      if (s > score) { score = s; meilleur = p }
    }
    return meilleur
  }

  /** De la lave touche-t-elle ce bloc ? Le casser la ferait couler sur le mineur. */
  laveAutour (p) {
    for (const d of [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]) {
      const b = this.c.bloc(p.offset(d[0], d[1], d[2]))
      if (b && /lava/.test(b.name)) return true
    }
    return false
  }

  /** Mine toute la veine à partir d'un bloc de minerai. */
  async veine (depart, jeton) {
    const c = this.c
    const premier = c.bloc(depart)
    if (!premier) return false
    const type = famille(premier.name)
    const file = [depart]
    const vus = new Set([this.cle(depart)])
    let mines = 0
    while (file.length && mines < 14 && !jeton.annule && c.vivant) {
      file.sort((a, b) => a.distanceTo(c.pos) - b.distanceTo(c.pos))
      const p = file.shift()
      let bloc = c.bloc(p)
      if (!bloc || famille(bloc.name) !== type || !this.idsMinerais.includes(bloc.type)) continue
      if (p.distanceTo(c.pos.offset(0, 1.5, 0)) > 4.2) {
        const ok = await c.aller(new goals.GoalNear(p.x, p.y, p.z, 2), { delai: 20000, jeton })
        if (jeton.annule) break
        bloc = c.bloc(p)
        if (!ok || !bloc || p.distanceTo(c.pos.offset(0, 1.5, 0)) > 5) { this.rates.add(this.cle(p)); continue }
        if (!this.idsMinerais.includes(bloc.type)) { mines++; continue }   // cassé en chemin
      }
      // Un minerai collé à de la lave se laisse : aucun joueur prudent ne le casse
      if (this.laveAutour(p) || !await c.creuser(bloc)) { this.rates.add(this.cle(p)); continue }
      mines++
      this.minerais[type] = (this.minerais[type] || 0) + 1
      for (let dx = -1; dx <= 1; dx++) {
        for (let dy = -1; dy <= 1; dy++) {
          for (let dz = -1; dz <= 1; dz++) {
            const v = p.offset(dx, dy, dz)
            const k = this.cle(v)
            if (vus.has(k)) continue
            vus.add(k)
            const b = c.bloc(v)
            if (b && this.idsMinerais.includes(b.type) && famille(b.name) === type) file.push(v)
          }
        }
      }
    }
    await pause(250)
    await c.ramasser(5, jeton)
    return mines > 0
  }

  /**
   * Creuse quelques pas de galerie, à la main, comme un mineur : un escalier qui descend jusqu'à la couche voulue,
   * puis un couloir de 1×2 tout droit. S'arrête dès qu'un minerai apparaît dans les parois.
   */
  async galerie (jeton, profondeur, centre, { interdit = null, solSur = false } = {}) {
    const c = this.c
    const bot = this.bot
    if (c.niveau('pickaxe') < 0) return false      // pas de mine sans pioche
    if (!this.cap) {
      const dirs = [{ x: 1, z: 0 }, { x: -1, z: 0 }, { x: 0, z: 1 }, { x: 0, z: -1 }]
      this.cap = dirs[Math.floor(Math.random() * 4)]
    }
    const tourner = () => { this.cap = Math.random() < 0.5 ? { x: -this.cap.z, z: this.cap.x } : { x: this.cap.z, z: -this.cap.x } }
    let avance = 0
    for (let pas = 0; pas < 8 && !jeton.annule && c.vivant; pas++) {
      await c.auSol(2000)
      const p = c.pos.floored()
      // Sous la couche où il a trouvé de la lave, il remonte en escalier avant de reprendre sa galerie
      const remonte = this.yMin != null && p.y < this.yMin
      const descend = !remonte && p.y > profondeur
      const cible = p.offset(this.cap.x, remonte ? 1 : descend ? -1 : 0, this.cap.z)
      if (!this.dansZone(cible.x + this.cap.x * 6, cible.z + this.cap.z * 6)) {
        // On sortirait de la zone jouable : cap vers le centre de la carte
        const dx = centre.x - p.x; const dz = centre.z - p.z
        const vers = Math.abs(dx) > Math.abs(dz) ? { x: Math.sign(dx), z: 0 } : { x: 0, z: Math.sign(dz) }
        if (vers.x === this.cap.x && vers.z === this.cap.z) return avance > 0
        this.cap = vers
        continue
      }
      const cellules = [cible.offset(0, 1, 0), cible]
      if (descend) cellules.unshift(cible.offset(0, 2, 0))
      if (remonte) cellules.unshift(p.offset(0, 2, 0))
      // Lave ou eau derrière la paroi, ou vide sous les pieds : on change de direction
      let danger = false
      for (const cel of cellules) {
        for (const d of [[0, 0, 0], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, 0, 1], [0, 0, -1]]) {
          const b = c.bloc(cel.offset(d[0], d[1], d[2]))
          if (!b || /lava|water/.test(b.name)) danger = true
        }
      }
      let appui = false
      for (let dy = 1; dy <= 3; dy++) if (c.solide(cible.offset(0, -dy, 0))) { appui = true; break }
      // Sol sûr (défenseurs sur l'île) : deux blocs pleins sous les pieds, pour ne jamais percer le dessous de l'île
      if (remonte) appui = c.solide(cible.offset(0, -1, 0))
      if (solSur) appui = c.solide(cible.offset(0, -1, 0)) && c.solide(cible.offset(0, -2, 0))
      if (danger || !appui || (interdit && interdit(cible))) { tourner(); continue }

      let bloque = false
      for (const cel of cellules) {
        for (let essai = 0; essai < 5; essai++) {       // le gravier et le sable retombent
          const b = c.bloc(cel)
          if (!b || b.boundingBox !== 'block') break
          if (!await c.creuser(b)) { bloque = true; break }
          await pause(120)
        }
        if (bloque || jeton.annule) break
      }
      if (bloque) { tourner(); continue }
      if (jeton.annule) break
      if (!await c.aller(new goals.GoalBlock(cible.x, cible.y, cible.z), { delai: 4000, jeton })) {
        await bot.lookAt(cible.offset(0.5, 0.5, 0.5), true).catch(() => {})
        bot.setControlState('forward', true)
        await pause(450)
        bot.setControlState('forward', false)
      }
      avance++
      if (this.mineraiVisible(5)) return true
    }
    return avance > 0
  }

  /** Casse de la pierre apparente près de soi (falaise, affleurement) : le moyen le plus simple d'avoir ses premiers blocs. */
  async pierre (jeton) {
    const c = this.c
    if (c.niveau('pickaxe') < 0) return false
    const ids = ['stone', 'cobblestone', 'andesite', 'diorite', 'granite', 'deepslate', 'tuff', 'mossy_cobblestone', 'blackstone']
      .map(n => this.mc.blocksByName[n]).filter(Boolean).map(b => b.id)
    const cibles = this.bot.findBlocks({ matching: ids, maxDistance: 24, count: 400 })
      .filter(p => !this.rates.has(this.cle(p)) && this.dansZone(p.x, p.z) && c.expose(p))
      .sort((a, b) => a.distanceTo(c.pos) - b.distanceTo(c.pos))
    if (!cibles.length) return false
    const p = cibles[0]
    if (p.distanceTo(c.pos.offset(0, 1.5, 0)) > 4.2) {
      const ok = await c.aller(new goals.GoalNear(p.x, p.y, p.z, 2), { delai: 20000, jeton })
      if (!ok || p.distanceTo(c.pos.offset(0, 1.5, 0)) > 5) { this.rates.add(this.cle(p)); return true }
    }
    let pris = 0
    for (const q of cibles.filter(q => q.distanceTo(c.pos.offset(0, 1.5, 0)) < 4.3).slice(0, 5)) {
      if (jeton.annule) break
      if (await c.creuser(c.bloc(q))) pris++
      else this.rates.add(this.cle(q))
    }
    await pause(200)
    await c.ramasser(5, jeton)
    return true
  }

  // ── Coffres des structures ──────────────────────────────────────────────

  /** Coffre de structure le plus proche pas encore fouillé, dans la zone jouable. */
  coffreProche (coffres, rayon) {
    const c = this.c
    return coffres
      .filter(k => !this.coffresVus.has(this.cle(k)) && this.dansZone(k.x, k.z) && distXZ(k, c.pos) < rayon)
      .sort((a, b) => distXZ(a, c.pos) - distXZ(b, c.pos))[0] || null
  }

  async fouiller (coffre, jeton) {
    const c = this.c
    const bot = this.bot
    this.coffresVus.add(this.cle(coffre))
    const ok = await c.aller(new goals.GoalNear(coffre.x, coffre.y, coffre.z, 2), { delai: 60000, jeton })
    if (!ok || jeton.annule) { if (jeton.annule) this.coffresVus.delete(this.cle(coffre)); return [] }
    const bloc = c.bloc(new Vec3(coffre.x, coffre.y, coffre.z))
    if (!bloc || !/chest|barrel/.test(bloc.name)) return []
    const pris = []
    try {
      const fenetre = await bot.openContainer(bloc)
      await pause(hasard(400, 900))
      for (const item of fenetre.containerItems()) {
        try { await fenetre.withdraw(item.type, null, item.count); pris.push(item.name + '×' + item.count) } catch (e) { break }
        await pause(hasard(120, 300))
      }
      fenetre.close()
    } catch (e) {}
    return pris
  }

  // ── Viande ──────────────────────────────────────────────────────────────

  async chasser (jeton) {
    const c = this.c
    const bot = this.bot
    const proie = bot.nearestEntity(e => ['cow', 'pig', 'sheep', 'chicken'].includes(e.name) &&
      e.position.distanceTo(c.pos) < 28 && this.dansZone(e.position.x, e.position.z))
    if (!proie) return false
    const arme = c.arme()
    if (arme) await bot.equip(arme, 'hand').catch(() => {})
    const fin = Date.now() + 20000
    while (proie.isValid && Date.now() < fin && !jeton.annule && c.vivant) {
      if (proie.position.distanceTo(c.pos) > 3) {
        await c.aller(new goals.GoalNear(proie.position.x, proie.position.y, proie.position.z, 2), { delai: 4000, jeton })
      } else {
        await bot.lookAt(proie.position.offset(0, proie.height * 0.6, 0), true)
        bot.attack(proie)
        await pause(hasard(600, 750))
      }
    }
    await pause(300)
    await c.ramasser(6, jeton)
    return true
  }

  // ── Inventaire ──────────────────────────────────────────────────────────

  /** Jette ce qui ne sert à rien quand l'inventaire est presque plein. */
  async menage () {
    const bot = this.bot
    if (bot.inventory.emptySlotCount() > 4) return
    for (const item of this.c.objets()) {
      if (DECHETS.includes(item.name)) { try { await bot.tossStack(item) } catch (e) {} }
    }
    // Trop de terre ou de pierre : on garde de quoi monter sur l'île
    for (const nom of ['dirt', 'cobbled_deepslate', 'cobblestone', 'netherrack']) {
      const piles = this.c.objets().filter(i => i.name === nom)
      const limite = nom === 'cobblestone' ? 4 : 1
      for (const pile of piles.slice(limite)) { try { await bot.tossStack(pile) } catch (e) {} }
    }
  }
}

module.exports = { Recolte, famille }
