// Combat : choisir une cible visible, s'approcher, frapper au rythme de l'épée, lancer des sorts, se replier pour manger.
const { pause, hasard } = require('../util')
const { goals } = require('./corps')

const MONSTRES = ['zombie', 'husk', 'drowned', 'skeleton', 'stray', 'bogged', 'spider', 'cave_spider', 'witch',
  'zombie_villager', 'silverfish', 'slime', 'pillager', 'vindicator', 'wither_skeleton', 'enderman']

class Combat {
  /**
   * @param ennemis fonction → { adversaires: Set des noms de l'autre camp, rivaux: Set des attaquants non alliés }
   *        Un rival (attaquant d'un autre groupe) n'est combattu que de près, s'il nous a frappés ou s'il prend le drapeau.
   * @param etat état de la partie (PvP actif, joueurs éliminés)
   */
  constructor (corps, sorts, ennemis, etat, journal) {
    this.c = corps
    this.bot = corps.bot
    this.sorts = sorts
    this.ennemis = ennemis
    this.etat = etat
    this.journal = journal
    this.dernierCoup = 0
    this.agresseur = null         // dernier joueur à nous avoir frappés
    this.agresseA = 0
    this.porteeRivaux = 7         // distance sous laquelle un attaquant rival est traité en ennemi

    // Qui vient de nous toucher ? L'ennemi le plus proche au moment où on perd de la vie
    let pvAvant = 20
    this.bot.on('health', () => {
      if (this.bot.health < pvAvant - 0.5) {
        const proche = this.ennemiProche(6, false)
        if (proche) { this.agresseur = proche.username; this.agresseA = Date.now() }
      }
      pvAvant = this.bot.health
    })
  }

  /** Ennemis en vue (ligne de vue dégagée, ou tout près), du plus proche au plus lointain. */
  ennemisVisibles (portee = 28, exigerVue = true) {
    const c = this.c
    const liste = []
    const { adversaires, rivaux } = this.ennemis()
    const hargne = nom => nom === this.etat.capture || (nom === this.agresseur && Date.now() - this.agresseA < 20000)
    for (const nom of [...adversaires, ...rivaux]) {
      if (this.etat.elimines.has(nom)) continue
      const joueur = this.bot.players[nom]
      const e = joueur && joueur.entity
      if (!e || !e.position) continue
      const d = e.position.distanceTo(c.pos)
      if (d > portee) continue
      if (rivaux.has(nom) && !hargne(nom) && d > this.porteeRivaux) continue
      if (exigerVue && d > 4 && !c.voit(e.position.offset(0, 1.5, 0))) continue
      liste.push(e)
    }
    return liste.sort((a, b) => a.position.distanceTo(c.pos) - b.position.distanceTo(c.pos))
  }

  ennemiProche (portee = 28, exigerVue = true) { return this.ennemisVisibles(portee, exigerVue)[0] || null }

  monstreProche (portee = 5, hauteur = 3) {
    const c = this.c
    return this.bot.nearestEntity(e => MONSTRES.includes(e.name) && e.position.distanceTo(c.pos) < portee &&
      Math.abs(e.position.y - c.pos.y) < hauteur) || null
  }

  /**
   * Combat contre une cible pendant `duree` ms au plus (la décision suivante relance si besoin).
   * `ancre` : { point, rayon } — ne pas s'éloigner de ce point (prise du drapeau, poste de garde).
   */
  async combattre (cible, jeton, { duree = 5000, ancre = null, capture = false } = {}) {
    const c = this.c
    const bot = this.bot
    const joueur = cible.type === 'player'
    const fin = Date.now() + duree
    bot.pathfinder.setMovements(c.mvPropre)
    let suit = false
    const lacher = () => { if (suit) { bot.pathfinder.setGoal(null); suit = false } }

    while (Date.now() < fin && !jeton.annule && c.vivant && cible.isValid) {
      const d = cible.position.distanceTo(c.pos)
      if (d > 34) break
      const tete = cible.position.offset(0, (cible.height || 1.8) * 0.85, 0)
      const vue = c.voit(tete)

      // Repli pour manger quand la vie est basse et qu'on a de quoi
      if (bot.health <= 7 && (c.objet('golden_apple') || (d > 5 && c.nourritureRestante() > 0 && bot.food < 20))) {
        lacher()
        await c.manger({ urgence: true })
        continue
      }

      // Sorts (contre les joueurs seulement, une fois le PvP actif)
      if (joueur && this.etat.pvp) {
        const id = this.sorts.choisir({ dist: d, vue, pv: bot.health, pvMax: 20, capture })
        if (id) {
          lacher()
          const visee = id === 'episkey' || id === 'protego' || id === 'protegomaxima' || id === 'freeze' || id === 'speed'
            ? c.pos.offset(0, 0.1, 0)
            : tete.offset(hasard(-0.25, 0.25), hasard(-0.3, 0.1), hasard(-0.25, 0.25))   // un joueur ne vise jamais parfaitement
          if (await this.sorts.lancer(id, visee)) await pause(hasard(120, 260))
          continue
        }
      }

      const arme = c.arme()
      if (arme && (!bot.heldItem || bot.heldItem.slot !== arme.slot)) { try { await bot.equip(arme, 'hand') } catch (e) {} }

      const loinAncre = ancre && cible.position.distanceTo(ancre.point) > ancre.rayon + 2.5
      if (d > 3.0) {
        if (loinAncre) {
          // La cible est hors de portée et on doit rester près de l'ancre : on la surveille sans la suivre
          lacher()
          await bot.lookAt(tete).catch(() => {})
          await pause(120)
          continue
        }
        if (!suit) { bot.pathfinder.setGoal(new goals.GoalFollow(cible, 2), true); suit = true }
      } else {
        lacher()
        await bot.lookAt(tete, true).catch(() => {})
        const maintenant = Date.now()
        if (maintenant - this.dernierCoup >= 640) {
          bot.attack(cible)
          this.dernierCoup = maintenant + hasard(0, 140)
          // Pas de côté entre deux coups, comme un joueur qui tourne autour de sa cible
          if (!ancre && Math.random() < 0.5) {
            const cote = Math.random() < 0.5 ? 'left' : 'right'
            bot.setControlState(cote, true)
            setTimeout(() => bot.setControlState(cote, false), hasard(150, 350))
          }
        }
      }
      await pause(50)
    }
    lacher()
    bot.clearControlStates()
  }
}

module.exports = { Combat, MONSTRES }
