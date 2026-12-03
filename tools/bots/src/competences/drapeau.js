// Le drapeau : le voir, le frapper, le cacher (défenseurs), le prendre (attaquants).
// Avec le pack de ressources, le drapeau planté est une barrière invisible surmontée d'un modèle 3D (ItemDisplay) :
// on le frappe d'un clic gauche, comme le prévoit Flag.onLeftClick dans le plugin.
const { Vec3 } = require('vec3')
const { pause, jusqua, hasard, distXZ, entier } = require('../util')
const { goals } = require('./corps')

class Drapeau {
  constructor (corps, regles, journal) {
    this.c = corps
    this.bot = corps.bot
    this.regles = regles
    this.journal = journal
  }

  /** Position du bloc du drapeau d'après ce que le client a reçu du serveur, ou null. */
  position () {
    const c = this.c
    for (const e of Object.values(this.bot.entities)) {
      if (e.name !== 'item_display' || !e.position) continue
      const p = e.position.floored()
      const b = c.bloc(p)
      if (b && (b.name === 'barrier' || /light_blue.*banner/.test(b.name))) return p
    }
    return null
  }

  /**
   * Le bot voit-il le drapeau ? Seulement avec une ligne de vue dégagée (à moins de 40 blocs), ou à moins de
   * 6 blocs (particules et halo qui dépassent des murs) : pas de vision à travers les murs.
   */
  visible () {
    const p = this.position()
    if (!p) return null
    const centre = p.offset(0.5, 0.6, 0.5)
    const d = centre.distanceTo(this.c.pos)
    if (d <= 6 || (d <= 40 && this.c.voit(centre, 1.0))) return p
    return null
  }

  /** Clic gauche sur le drapeau. Il faut être à portée de bras. */
  async frapper (p, jeton) {
    const c = this.c
    const bot = this.bot
    const centre = p.offset(0.5, 0.5, 0.5)
    if (centre.distanceTo(c.pos.offset(0, 1.6, 0)) > 4) {
      await c.aller(new goals.GoalNear(p.x, p.y, p.z, 2), { delai: 30000, jeton })
      if (centre.distanceTo(c.pos.offset(0, 1.6, 0)) > 4.4) return false
    }
    await bot.lookAt(centre, true).catch(() => {})
    await pause(120)
    bot.swingArm('right')
    const location = { x: p.x, y: p.y, z: p.z }
    bot._client.write('block_dig', { status: 0, location, face: 1, sequence: 0 })
    await pause(60)
    bot._client.write('block_dig', { status: 1, location, face: 1, sequence: 0 })
    return true
  }

  // ── Défenseurs : cacher le drapeau ───────────────────────────────────────

  aLeDrapeau () { return this.c.objets().find(i => i.name === 'light_blue_banner') || null }

  /**
   * Cherche une cachette sur l'île : un endroit couvert, loin du départ, dans le rayon donné autour du centre
   * (pour rester dans la bordure finale : au-delà, personne ne pourrait prendre le drapeau).
   */
  trouverCachette (rayonMax) {
    const c = this.c
    const carte = this.regles.carte
    const depart = carte.drapeau
    let meilleur = null
    let note = -Infinity
    for (let essai = 0; essai < 250; essai++) {
      const a = hasard(0, Math.PI * 2)
      const r = hasard(12, rayonMax)
      const x = Math.floor(carte.centre.x + Math.cos(a) * r)
      const z = Math.floor(carte.centre.z + Math.sin(a) * r)
      // Cellule où l'on tient debout, prise au hasard dans la colonne (étages, caves, tours)
      const candidats = []
      for (let y = carte.ileMinY + 2; y < carte.centre.y + 45; y++) {
        const p = new Vec3(x, y, z)
        if (c.solide(p.offset(0, -1, 0)) && c.vide(p) && c.vide(p.offset(0, 1, 0))) candidats.push(p)
      }
      if (!candidats.length) continue
      const p = candidats[entier(0, candidats.length - 1)]
      let toit = false
      for (let dy = 2; dy <= 14; dy++) if (c.solide(p.offset(0, dy, 0))) { toit = true; break }
      let murs = 0
      for (const d of [[1, 0], [-1, 0], [0, 1], [0, -1]]) if (c.solide(p.offset(d[0], 0, d[1]))) murs++
      const n = (toit ? 30 : 0) + murs * 8 + Math.min(40, distXZ(p, depart)) * 0.5 + hasard(0, 15)
      if (n > note) { note = n; meilleur = p }
    }
    return meilleur
  }

  /**
   * Va poser le drapeau à la cachette. Avec une pioche, il est enterré trois blocs sous le sol et le puits est
   * rebouché ; sinon il est posé tel quel dans le recoin choisi.
   */
  async cacher (cachette, jeton) {
    const c = this.c
    const bot = this.bot
    if (!this.aLeDrapeau()) return null
    if (!await c.aller(new goals.GoalNear(cachette.x, cachette.y, cachette.z, 1), { delai: 90000, creuser: false, jeton })) {
      if (jeton.annule) return null
      if (!await c.aller(new goals.GoalNear(cachette.x, cachette.y, cachette.z, 1), { delai: 60000, creuser: true, jeton })) return null
    }
    await c.auSol(2000)
    let sol = c.pos.floored()
    let cellule = null

    // Enterrer : descendre de trois blocs, creuser une niche sur le côté
    const enterre = c.niveau('pickaxe') >= 0 && c.nombreBlocsAPoser() >= 3
    if (enterre) {
      let descendu = 0
      for (let i = 0; i < 3; i++) {
        const dessous = c.bloc(c.pos.floored().offset(0, -1, 0))
        const plusBas = c.bloc(c.pos.floored().offset(0, -2, 0))
        if (!dessous || !plusBas || plusBas.boundingBox !== 'block' || dessous.position.y <= this.regles.carte.ileMinY + 1) break
        if (!await c.creuser(dessous)) break
        await pause(300)
        await c.auSol(1500)
        descendu++
      }
      sol = c.pos.floored()
      if (descendu > 0) {
        for (const d of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
          const niche = sol.offset(d[0], 0, d[1])
          const b = c.bloc(niche)
          const appui = c.bloc(niche.offset(0, -1, 0))
          if (!b || !appui || appui.boundingBox !== 'block') continue
          if (b.boundingBox === 'block' && !await c.creuser(b)) continue
          cellule = niche
          break
        }
      }
    }
    if (!cellule) {
      // À même le sol, dans le coin le plus fermé à côté de soi
      for (const d of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1], [1, -1], [-1, 1]]) {
        const p = sol.offset(d[0], 0, d[1])
        if (c.vide(p) && c.solide(p.offset(0, -1, 0))) { cellule = p; break }
      }
    }
    if (!cellule || !this.aLeDrapeau()) return null

    const appui = c.bloc(cellule.offset(0, -1, 0))
    await c.poser(this.aLeDrapeau(), appui, new Vec3(0, 1, 0))
    const pose = await jusqua(() => { const b = c.bloc(cellule); return !!b && (b.name === 'barrier' || /banner/.test(b.name)) }, 2500)
    if (!pose) return null

    if (enterre) {
      // Reboucher la niche devant le drapeau n'est pas possible (il occupe la case) : on remonte en rebouchant le puits
      const Escalade = require('./escalade').Escalade
      await new Escalade(c, this.journal).monter(jeton, cachette.y)
    }
    return cellule
  }
}

module.exports = { Drapeau }
