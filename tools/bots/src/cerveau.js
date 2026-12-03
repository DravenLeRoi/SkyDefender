// Décisions d'un joueur simulé. Une boucle choisit en permanence « quoi faire maintenant » d'après la phase de la
// partie (préparation, montée, assaut / défense), le rôle (attaquant, défenseur) et les urgences (faim, bordure,
// combat). Chaque étape est courte : la situation est réévaluée entre deux étapes, et une urgence coupe l'étape en cours.
//
// Règles du jeu suivies (lues dans config.yml et skydefender_map.yml, voir regles.js) :
//  - avant le PvP : personne ne peut se blesser, les défenseurs peuvent déplacer le drapeau, tout le monde s'équipe ;
//  - bordure circulaire : rester à l'intérieur, en anticipant son resserrement ;
//  - PvP : un attaquant frappe le drapeau puis tient N secondes à moins de 4 blocs sans prendre de dégâts ;
//  - les attaquants n'ont qu'une vie, les défenseurs reviennent après un délai tant qu'il leur reste des vies ;
//  - deathmatch : tout le monde doit être au-dessus de la couche minimale, le drapeau est révélé.
const { Vec3 } = require('vec3')
const { Corps, goals } = require('./competences/corps')
const { Artisanat } = require('./competences/artisanat')
const { Recolte } = require('./competences/recolte')
const { Sorts, NOMS } = require('./competences/sorts')
const { Combat } = require('./competences/combat')
const { Escalade } = require('./competences/escalade')
const { Drapeau } = require('./competences/drapeau')
const { pause, hasard, distXZ, jusqua, nomObjet, choix } = require('./util')
const { Social } = require('./social')
const { Stratege } = require('./stratege')
const { pourquoi } = require('./raisons')

const CARACTERES = ['prudent et méthodique, tu détestes mourir bêtement', 'fonceur et impatient, tu aimes la bagarre',
  'sociable et bavard, tu cherches volontiers des alliés', 'solitaire et méfiant, tu fais rarement confiance',
  'opportuniste et malin, tu laisses les autres prendre les risques', 'compétiteur, tu veux être celui qui prend le drapeau',
  'calme et protecteur, tu penses à ton équipe avant toi', 'joueur moyen, un peu brouillon mais de bonne volonté']

const STYLES_ATTAQUE = ['duelliste', 'mage', 'eclaireur', 'foudre', 'duelliste', 'soigneur', 'mage', 'eclaireur']
const STYLES_DEFENSE = ['gardien', 'soigneur', 'mage', 'gardien']

class Cerveau {
  constructor ({ bot, params, regles, etat, savoir, partager, parler, journal }) {
    this.bot = bot
    this.params = params
    this.regles = regles
    this.etat = etat
    this.savoir = savoir
    this.partager = partager
    this.journal = journal
    this.parler = parler
    this.moi = params.nom
    this.defenseur = params.equipe === 'defenseur'
    // Les défenseurs forment une équipe. Les attaquants sont rivaux : chacun pour soi, sauf alliance conclue en jeu
    // (un groupe ne dépasse pas le nombre de défenseurs), voir social.js
    this.social = new Social({ params, etat, parler, journal, bot })
    this.intention = null                          // consigne du stratège (Claude), si le bot en a un
    this.stratege = null
    this.caractere = null
    if (params.cerveau === 'claude') {
      this.caractere = CARACTERES[(params.rang + (this.defenseur ? 5 : 0)) % CARACTERES.length]
      this.stratege = new Stratege({
        nom: params.nom,
        defenseur: this.defenseur,
        regles,
        caractere: this.caractere,
        tailleMax: Math.max(1, params.defenseurs.length),
        journal
      })
      this.social.automatique = false
      this.prochaineDecision = Date.now() + 8000 + params.rang * 4000
      this.derniereDecision = 0
      this.evenements = []
      etat.on('annonce', t => { this.evenements.push(Math.floor(etat.minutes) + ' min : ' + t); if (this.evenements.length > 8) this.evenements.shift() })
    }
    this.centre = regles.carte.centre

    const style = (this.defenseur ? STYLES_DEFENSE : STYLES_ATTAQUE)[params.rang % (this.defenseur ? 4 : 8)]
    this.c = new Corps(bot, journal)
    this.artisanat = new Artisanat(this.c)
    this.recolte = new Recolte(this.c, this.artisanat, (x, z) => this.dansZone(x, z))
    this.sorts = new Sorts(this.c, regles, style, journal)
    this.combat = new Combat(this.c, this.sorts, () => this.camps(), etat, journal)
    this.escalade = new Escalade(this.c, journal)
    this.drapeau = new Drapeau(this.c, regles, journal)

    this.jeton = { annule: false }
    this.activite = ''
    this.signature = ''
    this.interruptible = true

    // Caractère du joueur
    this.profondeurMine = Math.round(hasard(24, 40))
    this.avanceMontee = hasard(170, 260)          // secondes avant le PvP où il commence à monter
    this.porteur = this.defenseur && params.rang === 0
    this.monte = this.defenseur                    // est-il sur l'île ?
    this.colonne = null                            // où il construit sa tour
    this.aFouiller = null                          // points de l'île restant à visiter pour trouver le drapeau
    this.echecsCachette = 0
    this.poste = null
    this.posteDepuis = 0
    this.siteMine = false
    this.echecs = 0
    this.echecsGalerie = 0

    this.social.surChangement = () => {
      // Nouvel allié : on lui dit ce qu'on sait du drapeau
      if (this.savoir.drapeau) this.partager('drapeau', this.savoir.drapeau)
      this.interrompre()
    }
    etat.on('capture', () => this.interrompre())
    etat.on('pvp', () => this.interrompre())
    etat.on('deathmatch', () => this.interrompre())
    etat.on('drapeauRevele', p => { if (!this.defenseur) this.savoir.drapeau = p })
    // Les défenseurs restent sur l'île : rester 5 s sur le point de descente téléporte au sol. On le contourne.
    if (this.defenseur && regles.carte.descente) this.c.eviter(regles.carte.descente, 3.5)
    this.blesseA = 0                              // dernier dégât reçu
    this.cause = null                             // ce qui l'a causé, d'après ce que le joueur a sous les yeux
    this.hautY = null                             // point le plus haut depuis qu'il a quitté le sol (chutes)
    this.repere = null                            // dernière fois qu'il a bougé ou ramassé quelque chose
    this.bloque = false
    this.blocages = 0
    this.lieuBloque = null
    let pvAvant = bot.health || 20
    bot.on('health', () => {
      if (bot.health < pvAvant - 0.4) { this.blesseA = Date.now(); try { this.cause = this.causeDegat() } catch (e) {} }
      pvAvant = bot.health
    })
    bot.on('death', () => { this.interrompre(); this.journal('est mort (' + (this.cause || 'cause inconnue') + ')') })
    // Un attaquant éliminé passe spectateur sans « mourir » aux yeux du bot : on note quand même ce qui l'a tué
    etat.on('elimine', nom => { if (nom === this.moi) this.journal('est éliminé (' + (this.cause || 'cause inconnue') + ')') })
  }

  surSavoir (cle) { if (cle === 'drapeau') this.interrompre() }

  /** Mes alliés (moi compris) : toute l'équipe pour un défenseur, mon groupe pour un attaquant. */
  get allies () { return this.defenseur ? new Set(this.params.defenseurs) : this.social.groupe }

  /** Qui combattre : le camp adverse, et les attaquants rivaux (traités en ennemis seulement de près). */
  camps () {
    if (this.defenseur) return { adversaires: new Set(this.params.attaquants), rivaux: new Set() }
    return {
      adversaires: new Set(this.params.defenseurs),
      rivaux: new Set(this.params.attaquants.filter(n => !this.social.groupe.has(n)))
    }
  }

  interrompre () { if (this.interruptible) this.jeton.annule = true }

  dire (activite) {
    if (activite === this.activite) return
    this.activite = activite
    this.journal(activite, { pourquoi: pourquoi(activite) })
  }

  /** Zone jouable : à l'intérieur de la bordure telle qu'elle sera dans 45 s, avec une marge. */
  dansZone (x, z) {
    return distXZ({ x, z }, this.centre) < this.etat.rayonBordureDans(45) - 14
  }

  /** Rayon utile autour du centre : la bordure finale (au-delà, on perd de la vie) et l'île. */
  rayonSur () {
    const b = this.regles.bordure
    return Math.max(10, Math.min(this.regles.carte.ileRayon - 8, (b.active ? b.min : b.max) - 10))
  }

  surIle () { return this.c.pos.y >= this.regles.carte.ileMinY + 2 }

  demarrer () {
    this.surveillance = setInterval(() => { try { this.surveiller() } catch (e) {} }, 350)
    if (this.stratege) this.reflexion = setInterval(() => { this.reflechir().catch(() => {}) }, 2000)
    this.garde = setInterval(() => { try { this.verifierBlocage() } catch (e) {} }, 5000)
    this.vieSociale = setInterval(() => { try { if (this.c.vivant) this.social.tic() } catch (e) {} }, 9000)
    this.boucle().catch(e => this.journal('boucle arrêtée : ' + e.message))
  }

  async boucle () {
    await pause(hasard(500, 2500))
    while (!this.etat.finie) {
      if (!this.c.vivant || this.etat.elimines.has(this.moi)) { await pause(500); continue }
      this.jeton = { annule: false }
      this.interruptible = true
      const depart = Date.now()
      try {
        await Promise.race([this.etape(this.jeton), new Promise(resolve => { this.lacherEtape = resolve })])
        // Une étape qui n'a rien pu faire ne doit pas se répéter dix fois par seconde
        if (Date.now() - depart < 150) await pause(500)
      } catch (e) {
        this.journal('étape interrompue : ' + (e.stack || e.message).split('\n').slice(0, 2).join(' | '))
        await pause(1000)
      }
      this.c.arreter()
      await pause(80)
    }
    clearInterval(this.surveillance)
    clearInterval(this.vieSociale)
    clearInterval(this.garde)
    clearInterval(this.reflexion)
    this.c.arreter()
  }

  /** Ce qu'un joueur remarque du coin de l'œil pendant qu'il fait autre chose : cela coupe l'étape en cours. */
  surveiller () {
    this.suivreChute()
    if (!this.c.vivant || this.jeton.annule || !this.interruptible) return
    const combat = this.activite.startsWith('combat') || this.activite.startsWith('tient') || this.activite.startsWith('prend')
    if (this.bot.entity.isInLava && !this.activite.startsWith('sort de la lave')) return this.interrompre()
    if (this.surDescente() && !this.activite.startsWith('s\'éloigne')) return this.interrompre()
    if (this.etat.pvp && !combat && this.combat.ennemiProche(this.defenseur ? 20 : 12)) return this.interrompre()
    // Un monstre au contact, ou un tireur qui vient de le toucher : il lâche ce qu'il faisait
    if (!combat && !this.activite.startsWith('fuit') && !this.activite.startsWith('se met hors')) {
      const touche = Date.now() - this.blesseA < 1500
      if (this.combat.monstreProche(4) || (touche && this.combat.monstreProche(16, 6))) return this.interrompre()
    }
    if (!this.defenseur && !this.savoir.drapeau && this.surIle()) {
      const p = this.drapeau.visible()
      if (p) {
        this.partager('drapeau', { x: p.x, y: p.y, z: p.z })
        this.journal('a trouvé le drapeau en ' + p.x + ' ' + p.y + ' ' + p.z)
        if (this.social.groupe.size > 1) this.parler(null, 'drapeau en ' + p.x + ' ' + p.y + ' ' + p.z + ' !')
        this.interrompre()
      }
    }
  }

  // ── Prudence ────────────────────────────────────────────────────────────

  /** Retient de quelle hauteur le joueur tombe (pour expliquer un dégât de chute). */
  suivreChute () {
    const ent = this.bot.entity
    if (!ent) return
    if (ent.onGround || ent.isInWater) this.hautY = ent.position.y
    else this.hautY = Math.max(this.hautY == null ? ent.position.y : this.hautY, ent.position.y)
  }

  /** Ce qui vient de blesser le joueur, d'après ce qu'il a sous les yeux. */
  causeDegat () {
    const c = this.c
    const ent = this.bot.entity
    if (ent.isInLava) return 'lave'
    const pieds = c.bloc(c.pos.floored())
    if (pieds && /fire|magma|campfire/.test(pieds.name)) return 'feu'
    const joueur = this.etat.pvp && this.combat.ennemiProche(8, false)
    if (joueur) return 'joueur ' + joueur.username
    const monstre = this.combat.monstreProche(18, 8)
    if (monstre) return 'monstre : ' + monstre.name
    const chute = this.hautY == null ? 0 : this.hautY - c.pos.y
    if (chute > 3.5) return 'chute de ' + Math.round(chute) + ' blocs'
    if (distXZ(c.pos, this.centre) > this.etat.rayonBordure()) return 'bordure'
    if (this.etat.deathmatch && c.pos.y < this.regles.deathmatch.minY) return 'couche du deathmatch'
    if (this.bot.food <= 0) return 'faim'
    if (ent.isInWater && this.bot.oxygenLevel <= 1) return 'noyade'
    return 'cause inconnue, en ' + c.pos.floored()
  }

  /** Le point de l'île qui téléporte les défenseurs au sol quand on y reste 5 secondes. */
  presDescente (p, rayon) {
    const d = this.regles.carte.descente
    return !!d && Math.abs(p.y - d.y) < 3 && distXZ(p, d) < rayon
  }

  surDescente () { return this.defenseur && this.presDescente(this.c.pos, 2.5) }

  async quitterDescente (jeton) {
    const c = this.c
    const d = this.regles.carte.descente
    this.dire('s\'éloigne du point de descente')
    const a = Math.atan2(c.pos.z - d.z, c.pos.x - d.x) + hasard(-0.5, 0.5)
    const ok = await c.allerXZ(d.x + Math.cos(a) * 6, d.z + Math.sin(a) * 6, 2, { delai: 4000, creuser: false, jeton: { annule: false } })
    if (!ok && this.surDescente()) {
      // Trajet introuvable : on marche droit devant soi, l'important est de ne pas rester là
      await this.bot.lookAt(c.pos.offset(Math.cos(a) * 4, 1.6, Math.sin(a) * 4), true).catch(() => {})
      this.bot.setControlState('forward', true)
      this.bot.setControlState('jump', true)
      await pause(900)
      this.bot.clearControlStates()
    }
  }

  async sortirDeLaLave () {
    this.dire('sort de la lave')
    const bot = this.bot
    bot.pathfinder.setGoal(null)
    bot.setControlState('jump', true)
    bot.setControlState('forward', true)
    await jusqua(() => !bot.entity.isInLava || !this.c.vivant, 4000, 100)
    await pause(400)
    bot.clearControlStates()
    if (!this.c.vivant || bot.entity.isInLava) return
    // Leçon retenue : il ne mine plus à cette profondeur, et il se met tout de suite au-dessus du niveau de la lave
    const plancher = Math.floor(this.c.pos.y) + 6
    if (this.recolte.yMin == null || plancher > this.recolte.yMin) {
      this.recolte.yMin = plancher
      this.journal('a trouvé de la lave : ne minera plus sous y=' + plancher)
    }
    this.recolte.cap = null
    for (let i = 0; i < 4 && this.c.vivant && !bot.entity.isInLava; i++) if (!await this.escalade.unBloc()) break
  }

  /** S'éloigne d'un monstre qu'il ne peut pas affronter, puis se soigne. */
  async fuir (monstre, jeton) {
    const c = this.c
    // Avec des blocs : trois blocs sous les pieds, hors de portée, comme le fait un joueur surpris par un zombie
    if (c.nombreBlocsAPoser() >= 3) {
      this.dire('se met hors de portée d\'un monstre')
      let poses = 0
      for (let i = 0; i < 3 && c.vivant; i++) if (await this.escalade.unBloc()) poses++
      if (poses >= 2) {
        if (this.bot.health < 16 && c.nourritureRestante() > 0) await c.manger({ urgence: true })
        await this.guetter(2500)
        return
      }
    }
    // Sinon il s'éloigne, sans creuser et sans descendre : fuir au fond d'une grotte ne sauve personne
    this.dire('fuit un monstre')
    const dx = c.pos.x - monstre.position.x
    const dz = c.pos.z - monstre.position.z
    const n = Math.hypot(dx, dz) || 1
    await c.aller(new goals.GoalNear(c.pos.x + dx / n * 14, c.pos.y + 1, c.pos.z + dz / n * 14, 4), { delai: 6000, creuser: false, jeton: { annule: false } })
    if (this.bot.health < 14 && c.nourritureRestante() > 0) await c.manger({ urgence: true })
  }

  /** Garde-fou : un joueur immobile qui ne ramasse rien depuis deux minutes est bloqué, il doit changer d'endroit. */
  verifierBlocage () {
    const c = this.c
    if (!this.bot.entity) return
    const objets = this.bot.inventory.items().reduce((n, i) => n + i.count, 0)
    const normal = !c.vivant || this.etat.finie || this.etat.elimines.has(this.moi) ||
      /^(monte la garde|attend|tient|couvre|cache|combat|suit|prend|fuit|se met hors|se dégage)/.test(this.activite)
    if (normal || !this.repere || objets !== this.repere.objets || c.pos.distanceTo(this.repere.pos) > 2.5) {
      this.repere = { pos: c.pos.clone(), objets, depuis: Date.now() }
      return
    }
    const duree = Date.now() - this.repere.depuis
    if (duree < 110000) return
    // Même endroit que le blocage précédent ? Alors changer de coin n'a pas marché non plus
    this.blocages = this.lieuBloque && c.pos.distanceTo(this.lieuBloque) < 8 ? this.blocages + 1 : 1
    this.lieuBloque = c.pos.clone()
    this.bloque = true
    this.journal('bloqué depuis ' + Math.round(duree / 1000) + ' s (' + (this.activite || 'rien') + ') : abandonne et va ailleurs')
    this.repere = null
    const jeton = this.jeton
    jeton.annule = true
    // Si l'étape ne rend pas la main dans les 15 s, on l'abandonne de force
    setTimeout(() => {
      if (this.jeton !== jeton) return
      c.arreter()
      try { this.bot.stopDigging() } catch (e) {}
      if (this.lacherEtape) this.lacherEtape()
    }, 15000)
  }

  /** Coincé pour de bon (trou, eau, recoin) : il avance droit devant lui en sautant, dans une direction au hasard. */
  async seDegager () {
    const bot = this.bot
    this.dire('se dégage')
    this.blocages = 0
    for (let essai = 0; essai < 3 && this.c.vivant; essai++) {
      const depart = this.c.pos.clone()
      await bot.look(hasard(-Math.PI, Math.PI), 0, true).catch(() => {})
      bot.setControlState('forward', true)
      bot.setControlState('jump', true)
      bot.setControlState('sprint', true)
      await pause(3500)
      bot.clearControlStates()
      if (this.c.pos.distanceTo(depart) > 4) break
      // Toujours là : quelques blocs sous les pieds pour sortir du trou
      for (let i = 0; i < 3; i++) if (!await this.escalade.unBloc()) break
    }
  }

  // ── Stratège Claude (option --cerveau=claude) ────────────────────────────

  /** Intention en cours donnée par le stratège, ou null (aucune, ou périmée). */
  voulu () {
    if (!this.intention || Date.now() > this.intention.jusqua) return null
    return this.intention.type
  }

  /** Décrit la situation du joueur, comme il la raconterait. */
  situation () {
    const c = this.c
    const e = this.etat
    const r = this.regles
    const min = Math.floor(e.minutes)
    const lignes = ['Minute ' + min + (e.deathmatch ? ' — DEATHMATCH' : e.pvp ? ' — PvP actif' : ' — PvP dans ' + Math.max(0, Math.round(r.pvpMinute - e.minutes)) + ' min')]
    lignes.push('Bordure : rayon ' + Math.round(e.rayonBordure()) + (r.bordure.active ? '' : ' (fixe)') + ', tu es à ' + Math.round(distXZ(c.pos, this.centre)) + ' blocs du centre.')
    if (r.deathmatch.actif && !e.deathmatch) lignes.push('Deathmatch dans ' + Math.round(r.deathmatch.minute - e.minutes) + ' min.')
    const armure = [5, 6, 7, 8].map(s => this.bot.inventory.slots[s]).filter(Boolean).map(i => i.name).join(', ') || 'aucune'
    lignes.push('Toi : ' + Math.round(this.bot.health) + '/20 PV, faim ' + this.bot.food + '/20, en ' + c.pos.floored() + (this.surIle() ? ' (sur l’île)' : ' (au sol ou sous terre)') + '.')
    lignes.push('Équipement : arme ' + (c.arme() ? c.arme().name : 'aucune') + ', armure ' + armure + ', pioche ' + (c.meilleur('pickaxe') ? c.meilleur('pickaxe').name : 'aucune') +
      ', ' + c.nombreBlocsAPoser() + ' blocs de construction, ' + c.nourritureRestante() + ' portions de nourriture, niveau ' + this.bot.experience.level + '.')
    lignes.push('Sorts appris : ' + ([...this.sorts.connus].map(id => NOMS[id]).join(', ') || 'aucun') + '.')
    lignes.push('Tu es en train de : ' + (this.activite || 'rien') + '.')
    const d = this.savoir.drapeau
    lignes.push(this.defenseur
      ? 'Drapeau : ' + (this.savoir.drapeauCache && d ? 'caché en ' + d.x + ' ' + d.y + ' ' + d.z : 'encore à sa place de départ') + '.'
      : 'Drapeau : ' + (d ? 'repéré en ' + d.x + ' ' + d.y + ' ' + d.z : 'position inconnue') + '.')
    if (e.capture) lignes.push(e.capture + ' est en train de prendre le drapeau !')
    if (!this.defenseur) lignes.push('Ton groupe : ' + (this.social.groupe.size > 1 ? [...this.social.groupe].join(', ') : 'tu es seul') + ' (maximum ' + this.social.tailleMax + ').')
    const voisins = this.social.voisins()
    const lien = v => this.allies.has(v.nom) ? 'allié' : (v.attaquant ? (this.defenseur ? 'attaquant' : 'attaquant rival') : 'défenseur')
    lignes.push(voisins.length
      ? 'À portée de voix : ' + voisins.map(v => v.nom + ' (' + lien(v) + ', ' + v.distance + ' blocs)').join(', ') + '.'
      : 'Personne à portée de voix.')
    const entendu = this.social.lire()
    if (entendu.length) {
      lignes.push('Tu as entendu : ' + entendu.map(m => m.de + ' : « ' + m.texte + ' »' +
        (m.alliance === 'proposer' ? ' [il te propose une alliance]' : m.alliance === 'complet' ? ' [alliance impossible : groupe complet]' : '')).join(' ; '))
    }
    if (this.evenements.length) lignes.push('Annonces récentes : ' + this.evenements.join(' ; ') + '.')
    return lignes.join('\n')
  }

  /** Demande une décision à Claude toutes les 50 à 70 s, ou plus tôt quand quelqu'un lui parle. */
  async reflechir () {
    const s = this.stratege
    if (!s || !this.c.vivant || this.etat.finie || this.etat.elimines.has(this.moi)) return
    if (s.hors) { this.social.automatique = true; return }
    const maintenant = Date.now()
    const presse = this.social.recus.length > 0 && maintenant - this.derniereDecision > 15000
    if (maintenant < this.prochaineDecision && !presse) return
    this.prochaineDecision = maintenant + hasard(50000, 70000)
    this.derniereDecision = maintenant
    const situation = this.situation()
    const d = await s.decider(situation)
    if (!d) return
    this.journal('Claude : ' + d.pensee + ' → ' + d.intention + (d.cible ? ' ' + d.cible : ''), { situation })
    this.intention = { type: d.intention, cible: d.cible, jusqua: Date.now() + 110000 }
    if (d.alliance && !this.defenseur) {
      const defaut = d.alliance.type === 'proposer' ? 'on fait équipe ?' : d.alliance.type === 'accepter' ? 'ok' : 'non'
      this.parler(d.alliance.avec, (d.message && d.message.texte) || defaut, d.alliance.type)
    } else if (d.message && d.message.texte) {
      this.parler(d.message.a, d.message.texte)
    }
    this.interrompre()
  }

  /** Applique les intentions « attaquer », « suivre » et « attendre » du stratège. Renvoie true si l'étape est faite. */
  async suivreIntention (jeton) {
    const it = this.voulu()
    if (!it) return false
    const nom = this.intention.cible
    const cible = nom && this.bot.players[nom] && this.bot.players[nom].entity
    if (it === 'attaquer' && cible && this.etat.pvp && !this.allies.has(nom) && cible.position.distanceTo(this.c.pos) < 40) {
      this.dire('combat ' + nom)
      await this.combat.combattre(cible, jeton, { duree: 5000 })
      return true
    }
    if (it === 'suivre' && cible) {
      this.dire('suit ' + nom)
      if (cible.position.distanceTo(this.c.pos) > 5) await this.c.aller(new goals.GoalNear(cible.position.x, cible.position.y, cible.position.z, 3), { delai: 12000, jeton })
      else await this.guetter(1200)
      return true
    }
    if (it === 'attendre' && !(this.etat.pvp && this.combat.ennemiProche(12))) {
      this.dire('attend et observe')
      await this.guetter(2000)
      return true
    }
    return false
  }

  // ── Décision ────────────────────────────────────────────────────────────

  async etape (jeton) {
    const c = this.c
    const e = this.etat
    if (c.pos.y < this.regles.carte.ileMinY - 5) this.monte = false

    if (c.aFaim() && !(e.pvp && this.combat.ennemiProche(6)) && await c.manger()) return

    if (this.bot.entity.isInLava) return this.sortirDeLaLave()
    if (this.surDescente()) return this.quitterDescente(jeton)
    if (this.bloque) {
      // Le joueur n'avançait plus : il va voir ailleurs plutôt que de s'entêter
      this.bloque = false
      this.recolte.cap = null
      // Deuxième blocage au même endroit : le trajet lui-même ne passe pas, il se dégage à la main
      if (this.blocages >= 2) return this.seDegager()
      if (this.defenseur && !e.pvp) return this.sEcarter(jeton)
      if (!this.defenseur && !this.monte) return this.changerDeCoin(jeton)
    }

    // Monstre au contact, ou tireur qui vient de le toucher : on se défend (et ça rapporte de l'expérience)…
    const touche = Date.now() - this.blesseA < 4000
    const monstre = this.combat.monstreProche(touche ? 16 : 4.5, touche ? 6 : 3)
    // … sauf sans arme ou mal en point : là, un joueur s'éloigne et se soigne
    const fragile = this.bot.health <= 8
    if (monstre && fragile) return this.fuir(monstre, jeton)
    if (monstre) {
      this.dire('combat un monstre')
      await this.combat.combattre(monstre, jeton, { duree: 4000 })
      await c.ramasser(4, jeton)
      return
    }

    if (!this.dansZone(c.pos.x, c.pos.z)) {
      this.dire('rentre dans la bordure')
      const r = Math.max(8, this.etat.rayonBordureDans(120) - 25)
      const d = distXZ(c.pos, this.centre)
      const k = Math.min(1, r / Math.max(1, d))
      await c.allerXZ(this.centre.x + (c.pos.x - this.centre.x) * k, this.centre.z + (c.pos.z - this.centre.z) * k, 6, { delai: 25000, jeton })
      return
    }

    if (await this.suivreIntention(jeton)) return
    if (this.defenseur) return this.etapeDefenseur(jeton)
    return this.etapeAttaquant(jeton)
  }

  // ── Attaquant ───────────────────────────────────────────────────────────

  async etapeAttaquant (jeton) {
    const c = this.c
    const e = this.etat
    const avantPvp = this.regles.pvpMinute * 60 - e.secondes

    // Deathmatch : sous la couche minimale on meurt, il faut monter quoi qu'il arrive
    let doitMonter = e.pvp || e.deathmatch || avantPvp < this.avanceMontee
    // Avec un stratège, c'est lui qui choisit le moment de partir (sauf au deathmatch, où rester en bas tue)
    const it = this.voulu()
    if (it && !e.deathmatch) doitMonter = ['monter', 'chercher_drapeau', 'prendre_drapeau'].includes(it)
    if (!this.monte) {
      // Personne ne part à l'assaut sans le minimum : une pioche de pierre (pour percer l'île) et une arme
      const equipe = c.niveau('pickaxe') >= 2 && !!c.arme()
      if (!doitMonter || (!equipe && !e.deathmatch)) return this.preparation(jeton)
      if (e.pvp) {
        const ennemi = this.combat.ennemiProche(10)
        if (ennemi) { this.dire('combat'); return this.combat.combattre(ennemi, jeton, { duree: 5000 }) }
      }
      return this.monterSurIle(jeton)
    }

    // Sur l'île
    const p = this.savoir.drapeau ? new Vec3(this.savoir.drapeau.x, this.savoir.drapeau.y, this.savoir.drapeau.z) : null
    if (e.pvp) {
      const ennemi = this.combat.ennemiProche(18)
      const presDuDrapeau = p && p.distanceTo(c.pos) < 8
      if (e.capture === this.moi) return this.tenirLeDrapeau(p, jeton)
      if (ennemi && !(presDuDrapeau && !e.capture && ennemi.position.distanceTo(c.pos) > 5)) {
        this.dire(e.capture && this.allies.has(e.capture) ? 'combat pour couvrir ' + e.capture : 'combat')
        return this.combat.combattre(ennemi, jeton, { duree: 5000 })
      }
      if (p) {
        if (e.capture && this.allies.has(e.capture)) {
          this.dire('couvre ' + e.capture)
          if (p.distanceTo(c.pos) > 7) await c.aller(new goals.GoalNear(p.x, p.y, p.z, 5), { delai: 15000, jeton })
          else await this.guetter(1200)
          return
        }
        return this.prendreLeDrapeau(p, jeton)
      }
    } else if (p) {
      // Drapeau repéré avant le PvP : on s'en approche et on attend le signal
      this.dire('attend le PvP près du drapeau')
      if (p.distanceTo(c.pos) > 6) await c.aller(new goals.GoalNear(p.x, p.y, p.z, 4), { delai: 20000, jeton })
      else await this.guetter(1500)
      return
    }
    return this.chercherLeDrapeau(jeton)
  }

  /** Va au pied de sa colonne, puis monte en tour jusqu'à l'île en perçant la roche par en dessous. */
  async monterSurIle (jeton) {
    const c = this.c
    const carte = this.regles.carte
    // Une tour demande un bloc par niveau jusqu'au-dessous de l'île (ensuite la roche percée en redonne)
    const besoin = Math.max(0, carte.ileMinY - c.pos.y) + 12
    const enTour = this.yPied !== undefined && c.pos.y > this.yPied + 2
    if (!enTour && c.pos.y < carte.ileMinY - 5 && c.nombreBlocsAPoser() < besoin) {
      this.dire('mine des blocs pour monter (' + c.nombreBlocsAPoser() + ' / ' + Math.round(besoin) + ')')
      if (!await this.recolte.pierre(jeton)) await this.recolte.galerie(jeton, c.pos.y - 3, this.centre)
      return
    }
    if (!this.colonne) {
      const a = hasard(0, Math.PI * 2)
      const r = hasard(8, Math.max(10, Math.min(this.rayonSur() - 4, 36)))
      this.colonne = { x: Math.floor(this.centre.x + Math.cos(a) * r), z: Math.floor(this.centre.z + Math.sin(a) * r) }
    }
    if (distXZ(c.pos, this.colonne) > 3) {
      this.dire('va au pied de l\'île')
      const ok = await c.allerXZ(this.colonne.x + 0.5, this.colonne.z + 0.5, 1, { delai: 45000, jeton })
      if (!ok && !jeton.annule && distXZ(c.pos, this.colonne) < 12) this.colonne = { x: Math.floor(c.pos.x), z: Math.floor(c.pos.z) }
      return
    }
    this.dire('monte sur l\'île (tour de blocs)')
    if (this.yPied === undefined || c.pos.y < this.yPied) this.yPied = c.pos.y
    const yCible = carte.centre.y
    const resultat = await this.escalade.monter(jeton, yCible)
    if (resultat === 'arrive') {
      this.monte = true
      this.journal('est arrivé sur l\'île')
    } else if (resultat === 'blocs') {
      if (this.surIle()) { this.monte = true; return }
      // Plus de blocs en pleine tour : on redescend en démontant la tour (ce qui rend les blocs), puis on en mine d'autres
      this.dire('redescend de sa tour, à court de blocs')
      while (c.pos.y > this.yPied + 0.5 && c.vivant && !jeton.annule) {
        const dessous = c.bloc(c.pos.floored().offset(0, -1, 0))
        if (!dessous || !await c.creuser(dessous)) break
        await pause(250)
        await c.auSol(1500)
      }
      await c.ramasser(4, jeton)
      this.yPied = undefined
    } else if (resultat === 'bloque') {
      // Obstacle impossible à creuser : on décale la colonne
      this.colonne = { x: Math.floor(c.pos.x) + choix([-2, 2]), z: Math.floor(c.pos.z) + choix([-2, 2]) }
      if (this.surIle()) this.monte = true
    }
  }

  /** Fouille l'île : parcourt une grille de points, étage par étage, jusqu'à apercevoir le drapeau. */
  async chercherLeDrapeau (jeton) {
    const c = this.c
    const carte = this.regles.carte
    if (!this.aFouiller || !this.aFouiller.length) {
      this.aFouiller = []
      const r = this.rayonSur() + 6
      // Un passage par étage : le niveau du sol en premier, puis au-dessus et en dessous (tours, caves)
      for (const y of [null, carte.centre.y + 12, carte.centre.y - 10, carte.centre.y + 24, carte.centre.y - 22]) {
        for (let x = -r; x <= r; x += 18) {
          for (let z = -r; z <= r; z += 18) {
            if (Math.hypot(x, z) <= r) this.aFouiller.push({ x: Math.round(carte.centre.x + x), y, z: Math.round(carte.centre.z + z), tour: y })
          }
        }
      }
    }
    // Un défenseur en vue est le meilleur indice : ils montent la garde près du drapeau
    const garde = this.combat.ennemisVisibles(40).find(e => this.params.defenseurs.includes(e.username))
    if (garde && garde.position.distanceTo(c.pos) > 8) {
      this.dire('se rapproche du défenseur aperçu (le drapeau ne doit pas être loin)')
      await c.aller(new goals.GoalNear(garde.position.x, garde.position.y, garde.position.z, 6), { delai: 20000, jeton })
      return
    }
    this.dire('cherche le drapeau')
    // Le point le plus proche du premier passage encore à faire
    const tour = this.aFouiller[0].tour
    const candidats = this.aFouiller.filter(p => p.tour === tour)
    candidats.sort((a, b) => distXZ(a, c.pos) - distXZ(b, c.pos))
    const p = candidats[Math.floor(Math.random() * Math.min(2, candidats.length))]
    this.aFouiller.splice(this.aFouiller.indexOf(p), 1)
    if (p.y === null) await c.allerXZ(p.x, p.z, 4, { delai: 22000, jeton })
    else await c.aller(new goals.GoalNear(p.x, p.y, p.z, 4), { delai: 25000, jeton })
    await this.guetter(600)
  }

  async prendreLeDrapeau (p, jeton) {
    const c = this.c
    this.dire('prend le drapeau')
    // Le drapeau n'est plus là où on le croyait (déplacé avant le PvP) : on reprend la fouille
    if (p.distanceTo(c.pos) < 6) {
      const reel = this.drapeau.position()
      if (!reel || reel.distanceTo(p) > 1) {
        this.partager('drapeau', reel ? { x: reel.x, y: reel.y, z: reel.z } : null)
        return
      }
    }
    if (!await this.drapeau.frapper(p, jeton)) return
    await jusqua(() => !!this.etat.capture, 1500)
  }

  /** Prise en cours : rester à moins de 4 blocs du drapeau, sans prendre de dégâts, pendant toute la durée. */
  async tenirLeDrapeau (p, jeton) {
    const c = this.c
    this.dire('tient le drapeau')
    this.interruptible = false
    const centre = p ? p.offset(0.5, 0.5, 0.5) : c.pos.clone()
    if (centre.distanceTo(c.pos) > 2.8) {
      await c.aller(new goals.GoalNear(p.x, p.y, p.z, 1), { delai: 2500, creuser: false })
      return
    }
    const ennemi = this.combat.ennemiProche(9)
    if (ennemi) return this.combat.combattre(ennemi, jeton, { duree: 2500, ancre: { point: centre, rayon: 2.5 }, capture: true })
    await this.guetter(400)
  }

  // ── Défenseur ───────────────────────────────────────────────────────────

  positionDrapeau () {
    const d = this.savoir.drapeau || this.regles.carte.drapeau
    return new Vec3(d.x, d.y, d.z)
  }

  async etapeDefenseur (jeton) {
    const c = this.c
    const e = this.etat
    const avantPvp = this.regles.pvpMinute * 60 - e.secondes

    if (!this.surIle() && !this.monte) {
      // Tombé ou descendu : il faut remonter comme un attaquant
      return this.monterSurIle(jeton)
    }

    if (e.pvp && !((this.voulu() === 's_equiper' || this.voulu() === 'miner_diamant') && !this.combat.ennemiProche(30))) return this.garder(jeton)

    // Le porteur cache le drapeau dès qu'il a une pioche de pierre, et de toute façon avant la fin de la préparation
    if (this.porteur && !this.savoir.drapeauCache && this.echecsCachette < 4 &&
        (c.niveau('pickaxe') >= 2 || avantPvp < 360) && avantPvp > 25) {
      return this.cacherLeDrapeau(jeton)
    }
    const it = this.voulu()
    if (it === 'garder') return this.garder(jeton)
    if (avantPvp < 75 && !(it === 's_equiper' || it === 'miner_diamant')) return this.garder(jeton)
    return this.preparation(jeton)
  }

  async cacherLeDrapeau (jeton) {
    const c = this.c
    this.interruptible = false
    if (!this.drapeau.aLeDrapeau()) {
      this.dire('va chercher le drapeau pour le cacher')
      const p = this.positionDrapeau()
      if (!await this.drapeau.frapper(p, jeton)) { this.echecsCachette++; return }
      if (!await jusqua(() => !!this.drapeau.aLeDrapeau(), 2500)) { this.echecsCachette++; return }
    }
    const cachette = this.drapeau.trouverCachette(this.rayonSur())
    if (!cachette) { this.echecsCachette++; return }
    this.dire('cache le drapeau')
    const pose = await this.drapeau.cacher(cachette, jeton)
    if (!pose) { this.echecsCachette++; return }
    this.partager('drapeau', { x: pose.x, y: pose.y, z: pose.z })
    this.partager('drapeauCache', true)
    this.journal('a caché le drapeau en ' + pose.x + ' ' + pose.y + ' ' + pose.z)
    this.bot.chat('drapeau caché en ' + pose.x + ' ' + pose.y + ' ' + pose.z)
    await c.equiperArmure()
  }

  /** Défense : foncer sur celui qui prend le drapeau, combattre les attaquants en vue, sinon tenir son poste. */
  async garder (jeton) {
    const c = this.c
    const e = this.etat
    const p = this.positionDrapeau()
    const centre = p.offset(0.5, 0.5, 0.5)

    if (e.pvp && e.capture && !this.allies.has(e.capture)) {
      const joueur = this.bot.players[e.capture]
      this.dire('combat : fonce sur ' + e.capture + ' qui prend le drapeau')
      if (joueur && joueur.entity) return this.combat.combattre(joueur.entity, jeton, { duree: 4000 })
      await c.aller(new goals.GoalNear(p.x, p.y, p.z, 3), { delai: 8000, jeton })
      return
    }
    if (e.pvp) {
      const ennemi = this.combat.ennemisVisibles(24).find(x => x.position.y >= this.regles.carte.ileMinY - 2)
      if (ennemi) {
        this.dire('combat')
        return this.combat.combattre(ennemi, jeton, { duree: 5000, ancre: { point: centre, rayon: 30 } })
      }
    }
    // Poste de garde : à quelques blocs du drapeau, en changeant de place de temps en temps
    if (!this.poste || Date.now() - this.posteDepuis > 25000 || this.poste.distanceTo(centre) > 14) {
      const a = hasard(0, Math.PI * 2)
      const r = hasard(4, 9)
      this.poste = centre.offset(Math.cos(a) * r, 0, Math.sin(a) * r)
      this.posteDepuis = Date.now()
    }
    this.dire('monte la garde près du drapeau')
    if (distXZ(c.pos, this.poste) > 3 || Math.abs(c.pos.y - this.poste.y) > 6) {
      const ok = await c.aller(new goals.GoalNear(this.poste.x, this.poste.y, this.poste.z, 3), { delai: 20000, creuser: false, jeton })
      if (!ok && !jeton.annule) {
        // Poste inaccessible sans creuser (drapeau enterré) : on s'en approche autrement
        await c.allerXZ(this.poste.x, this.poste.z, 3, { delai: 15000, creuser: false, jeton })
        this.posteDepuis = Date.now() - 15000
      }
      return
    }
    await this.guetter(1500)
  }

  // ── Commun ──────────────────────────────────────────────────────────────

  /** Regarde autour de soi un instant, comme un joueur aux aguets. */
  async guetter (ms) {
    const bot = this.bot
    await bot.look(bot.entity.yaw + hasard(-1.4, 1.4), hasard(-0.25, 0.2), false).catch(() => {})
    await pause(ms)
  }

  /** Pierre de lune (minerai spécial) : clic droit, des niveaux d'expérience en plus. */
  async pierresDeLune () {
    const bot = this.bot
    const item = this.c.objets().find(i => i.name === 'paper' && nomObjet(i).includes('Pierre de lune'))
    if (!item) return false
    try {
      await bot.equip(item, 'hand')
      await pause(150)
      bot.activateItem()
      await pause(250)
      bot.deactivateItem()
    } catch (e) {}
    return true
  }

  /** Avant le PvP : s'équiper. Bois → outils de pierre → fer → armure, en apprenant des sorts au passage. */
  async preparation (jeton) {
    const c = this.c
    const a = this.artisanat
    const r = this.recolte

    // Fabriquer dès que l'inventaire a changé
    const signature = ['iron_ingot', 'diamond', 'cobblestone', 'cobbled_deepslate', 'gold_ingot', 'coal'].map(n => c.compte(n)).join('/') +
      '/' + a.nombreBuches() + '/' + a.nombrePlanches()
    if (signature !== this.signature) {
      this.signature = signature
      const faits = await a.equiper({})
      if (faits.length) this.journal('fabrique : ' + faits.join(', '))
    }
    await r.menage()

    if (await this.pierresDeLune()) return
    const sort = this.sorts.aApprendre()
    if (sort && c.bot.entity.onGround) {
      this.dire('ouvre le Livre des sorts')
      if (await this.sorts.apprendre(sort)) return
    }

    // 1. Du bois : assez pour l'établi, la première pioche et les manches des outils de pierre
    const bois = a.nombreBuches() + a.nombrePlanches() / 4 + c.compte('stick') / 8
    const manque = c.niveau('pickaxe') < 0 ? bois < 5 : (c.niveau('sword') < 4 && bois < 2)
    if (manque) {
      this.dire('cherche du bois')
      const resultat = await r.bois(jeton)
      if (resultat === 'pris') { this.echecs = 0; return }
      // Aucun arbre accessible ici : après quelques essais, on change de coin
      if (!resultat || ++this.echecs >= 3) return this.changerDeCoin(jeton)
      return
    }
    if (c.niveau('pickaxe') < 0) {
      // Du bois mais pas de pioche : la fabrication a échoué, on réessaie au tour suivant
      this.signature = ''
      await pause(500)
      return
    }
    // 2. De la pierre pour passer aux outils de pierre : on descend en escalier juste sous la surface
    if (c.niveau('pickaxe') < 2) {
      // Les défenseurs ne cassent pas les murs du château : ils s'écartent et creusent le sol de l'île
      if (this.defenseur && !this.siteMine) return this.sEcarter(jeton)
      this.dire('cherche de la pierre')
      const avant = c.compte('cobblestone') + c.compte('cobbled_deepslate')
      if (this.defenseur || !await r.pierre(jeton)) {
        await r.galerie(jeton, c.pos.y - 6, this.centre, this.defenseur ? { solSur: true, interdit: p => this.presDescente(p, 3.5) } : {})
      }
      if (c.compte('cobblestone') + c.compte('cobbled_deepslate') > avant) this.echecs = 0
      else if (++this.echecs >= 4) return this.changerDeCoin(jeton)
      return
    }

    if (c.nourritureRestante() < 3 && await r.chasser(jeton)) return

    if (!this.defenseur && c.niveau('pickaxe') >= 2) {
      const coffre = r.coffreProche(this.regles.carte.coffres, this.voulu() === 'fouiller_coffres' ? 220 : 55)
      if (coffre) {
        this.dire('va fouiller un coffre (' + coffre.structure + ')')
        const pris = await r.fouiller(coffre, jeton)
        if (pris.length) { this.journal('coffre : ' + pris.join(', ')); await c.equiperArmure() }
        return
      }
    }

    const minerai = r.mineraiVisible(16)
    if (minerai) {
      this.dire('mine')
      await r.veine(minerai, jeton)
      return
    }
    // Les défenseurs ne creusent pas au milieu du château : ils s'écartent d'abord
    if (this.defenseur && !this.siteMine) return this.sEcarter(jeton)
    // 3. Le fer se trouve à mi-profondeur ; une fois en fer (pioche et plastron), on descend chercher le diamant.
    //    Un défenseur ne quitte pas l'île : il creuse dans sa roche, jamais « en profondeur ».
    const enFer = c.niveau('pickaxe') >= 4 && (c.pointsArmure() >= 6 || this.voulu() === 'miner_diamant')
    this.dire(this.defenseur ? 'mine dans la roche de l\'île' : enFer ? 'mine en profondeur (diamant)' : 'mine')
    const avance = await r.galerie(jeton, this.defenseur ? this.regles.carte.ileMinY + 12 : Math.max(enFer ? 12 : this.profondeurMine, r.yMin == null ? -64 : r.yMin), this.centre,
      this.defenseur ? { solSur: true, interdit: p => this.presDescente(p, 3.5) } : {})
    if (avance) { this.echecsGalerie = 0; return }
    if (jeton.annule) return
    // Impossible de creuser ici (vide, eau ou lave tout autour) : après quelques essais, on va creuser ailleurs
    if (++this.echecsGalerie < 3) { await pause(1500); return }
    this.echecsGalerie = 0
    this.recolte.cap = null
    if (this.defenseur) {
      // Trop près du dessous de l'île pour creuser sans risque : il mine plus haut, là où la roche est épaisse
      r.yMin = Math.min(this.centre.y - 12, Math.max(r.yMin == null ? -64 : r.yMin, Math.floor(c.pos.y) + 5))
      this.dire('remonte miner plus haut dans l\'île')
      return this.sEcarter(jeton)
    }
    this.dire('ne peut pas creuser ici : va miner ailleurs')
    return this.changerDeCoin(jeton)
  }

  async sEcarter (jeton) {
    const c = this.c
    this.siteMine = true
    const ang = hasard(0, Math.PI * 2)
    const ray = hasard(18, Math.max(20, this.rayonSur() - 6))
    this.dire('s\'écarte du château pour miner')
    await c.allerXZ(this.centre.x + Math.cos(ang) * ray, this.centre.z + Math.sin(ang) * ray, 4, { delai: 30000, creuser: false, jeton })
  }

  /** Rien à faire ici (pas d'arbre accessible, marais, eau…) : on avance d'une cinquantaine de blocs vers le centre. */
  async changerDeCoin (jeton) {
    const c = this.c
    this.echecs = 0
    this.dire('change de coin')
    const d = Math.max(1, distXZ(c.pos, this.centre))
    const pas = Math.min(50, d)
    const a = Math.atan2(this.centre.z - c.pos.z, this.centre.x - c.pos.x) + hasard(-0.7, 0.7)
    await c.allerXZ(c.pos.x + Math.cos(a) * pas, c.pos.z + Math.sin(a) * pas, 8, { delai: 40000, jeton })
    this.recolte.cap = null
  }

  /** Où en est le joueur à cet instant (pour le suivi : fichiers de réflexion et page web). */
  instantane () {
    const c = this.c
    const e = this.etat
    const bot = this.bot
    if (!bot.entity) return null
    const p = c.pos.floored()
    const s = this.stratege
    const d = this.savoir.drapeau
    return {
      minute: Math.round(e.minutes * 10) / 10,
      phase: e.finie ? 'fin' : e.deathmatch ? 'deathmatch' : e.pvp ? 'pvp' : 'préparation',
      pvpDans: e.pvp ? 0 : Math.max(0, Math.round(this.regles.pvpMinute - e.minutes)),
      vivant: c.vivant,
      elimine: e.elimines.has(this.moi),
      pv: Math.round(bot.health),
      faim: bot.food,
      pos: [p.x, p.y, p.z],
      surIle: this.surIle(),
      activite: this.activite || '',
      intention: this.voulu() ? this.voulu() + (this.intention.cible ? ' ' + this.intention.cible : '') : null,
      arme: c.arme() ? c.arme().name : null,
      armure: [5, 6, 7, 8].map(i => bot.inventory.slots[i]).filter(Boolean).map(i => i.name),
      pioche: c.meilleur('pickaxe') ? c.meilleur('pickaxe').name : null,
      blocs: c.nombreBlocsAPoser(),
      nourriture: c.nourritureRestante(),
      niveau: bot.experience.level,
      sorts: [...this.sorts.connus].map(id => NOMS[id]),
      groupe: this.defenseur ? null : [...this.social.groupe].filter(n => n !== this.moi),
      drapeau: d ? [d.x, d.y, d.z] : null,
      caractere: this.caractere,
      stratege: s ? { appels: s.appels, hors: s.hors, jetons: s.jetons } : null
    }
  }

  /** Résumé de l'équipement (pour le journal de fin de partie). */
  bilan () {
    const c = this.c
    const armure = [5, 6, 7, 8].map(s => this.bot.inventory.slots[s]).filter(Boolean).map(i => i.name).join(', ') || 'aucune'
    return 'arme ' + (c.arme() ? c.arme().name : 'aucune') + ' · armure ' + armure + ' · sorts ' +
      ([...this.sorts.connus].map(id => NOMS[id]).join(', ') || 'aucun') + ' · niveau ' + this.bot.experience.level +
      ' · minerais ' + JSON.stringify(this.recolte.minerais)
  }
}

module.exports = { Cerveau }
