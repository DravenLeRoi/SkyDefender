// Monter sur l'île : aucune aide n'est prévue par la carte, il faut se construire une tour bloc par bloc (saut + pose
// sous les pieds), puis percer la roche de l'île par en dessous.
const { Vec3 } = require('vec3')
const { pause, jusqua } = require('../util')

class Escalade {
  constructor (corps, journal) {
    this.c = corps
    this.bot = corps.bot
    this.journal = journal
  }

  /** Monte d'un bloc : saute et pose un bloc sous ses pieds. */
  async unBloc () {
    const c = this.c
    const bot = this.bot
    await c.auSol(1500)
    const pieds = c.pos.floored()
    const appui = c.bloc(pieds.offset(0, -1, 0))
    if (!appui || appui.boundingBox !== 'block') return false
    // De la place pour sauter : deux blocs libres au-dessus de la tête
    for (const dy of [2, 3]) {
      const b = c.bloc(pieds.offset(0, dy, 0))
      if (b && b.boundingBox === 'block') {
        if (!await c.creuser(b)) return false
        await pause(100)
        // Gravier ou sable qui retombe
        for (let i = 0; i < 4; i++) {
          const encore = c.bloc(pieds.offset(0, dy, 0))
          if (!encore || encore.boundingBox !== 'block') break
          await c.creuser(encore)
        }
      }
    }
    const item = c.blocAPoser()
    if (!item) return false
    try { await bot.equip(item, 'hand') } catch (e) { return false }
    await bot.look(bot.entity.yaw, -Math.PI / 2, true).catch(() => {})
    const yDepart = c.pos.y
    bot.setControlState('jump', true)
    const haut = await jusqua(() => c.pos.y >= yDepart + 1.05, 900, 10)
    bot.setControlState('jump', false)
    if (!haut) return false
    await Promise.race([bot.placeBlock(appui, new Vec3(0, 1, 0)).catch(() => {}), pause(700)])
    await c.auSol(1200)
    return c.pos.y >= yDepart + 0.9
  }

  /**
   * Monte en tour depuis l'endroit où l'on se tient jusqu'à la hauteur voulue.
   * Renvoie « arrive », « blocs » (plus rien à poser), « bloque » ou « interrompu ».
   */
  async monter (jeton, yCible) {
    const c = this.c
    let ratés = 0
    while (c.pos.y < yCible && c.vivant) {
      if (jeton.annule) return 'interrompu'
      if (c.nombreBlocsAPoser() === 0) return 'blocs'
      if (await this.unBloc()) ratés = 0
      else if (++ratés >= 5) return 'bloque'
      else await pause(250)
    }
    return c.pos.y >= yCible ? 'arrive' : 'interrompu'
  }
}

module.exports = { Escalade }
