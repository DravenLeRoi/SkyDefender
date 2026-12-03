// Un joueur simulé (un processus par joueur). Lancé par main.js.
const temps = require('./temps')     // en premier : l'horloge du jeu (pause, ralenti, accéléré)
const { connecter } = require('./connexion')
const { charger } = require('./regles')
const { Etat } = require('./etat')
const lobby = require('./lobby')
const { pause, hasard } = require('./util')
const { Cerveau } = require('./cerveau')
const fs = require('fs')
const path = require('path')

const params = JSON.parse(process.argv[2])
let dernier = ''
let dernierA = 0
let cerveau = null

// Suivi : chaque joueur écrit dans son propre fichier ce qu'il fait, pourquoi, ce qu'il dit et entend, avec son état
// du moment (<nom>.jsonl), et son état courant toutes les 2 s (<nom>.json). La page web de suivi.js les lit.
const fichierReflexion = params.dossierSuivi ? path.join(params.dossierSuivi, params.nom + '.jsonl') : null
const fichierEtat = params.dossierSuivi ? path.join(params.dossierSuivi, params.nom + '.json') : null
function instantane () {
  try { return cerveau ? cerveau.instantane() : null } catch (e) { return null }
}
function consigner (type, texte, extra) {
  if (!fichierReflexion) return
  const ligne = { t: temps.reel(), type, texte, ...(extra || {}), etat: instantane() }
  try { fs.appendFileSync(fichierReflexion, JSON.stringify(ligne) + '\n') } catch (e) {}
}

const journal = (texte, extra) => {
  // Pas deux fois la même ligne coup sur coup
  if (texte === dernier && Date.now() - dernierA < 30000) return
  dernier = texte
  dernierA = Date.now()
  consigner(texte.startsWith('Claude : ') ? 'pensee' : /^(exception|rejet|erreur|étape interrompue|boucle arrêtée)/.test(texte) ? 'erreur' : 'action', texte, extra)
  if (process.connected) process.send({ type: 'journal', texte })
}

const regles = charger()
const bot = connecter(params)
const etat = new Etat(bot, regles)
const savoir = {}          // ce que l'équipe sait (partagé par main.js entre coéquipiers)
const ordres = []

process.on('message', m => {
  if (m.type === 'savoir') { savoir[m.cle] = m.valeur; if (cerveau) cerveau.surSavoir(m.cle, m.valeur) } else if (m.type === 'ordre') ordres.push(m.ordre)
  else if (m.type === 'parole' && cerveau) {
    consigner('entendu', m.de + ' : « ' + m.texte + ' »' + (m.alliance ? '  [alliance : ' + m.alliance + ']' : ''))
    cerveau.social.entendre(m.de, m.texte, m.alliance)
  }
  else if (m.type === 'alliance' && cerveau) cerveau.social.surAlliance(m.membres)
  else if (m.type === 'temps') temps.regler(m.facteur, m.pause)
})
process.on('disconnect', () => process.exit(0))

/** Parle à un joueur (ou à tous ceux qui sont à portée de voix si `a` est null) : le lanceur ne transmet qu'à moins de 40 blocs. */
function parler (a, texte, alliance) {
  consigner('dit', '« ' + texte + ' »' + (a ? '  (à ' + a + ')' : '') + (alliance ? '  [alliance : ' + alliance + ']' : ''))
  if (process.connected) process.send({ type: 'parole', a, texte, alliance: alliance || null })
}

setInterval(() => {
  if (!bot.entity || !process.connected) return
  const p = bot.entity.position
  process.send({ type: 'position', x: p.x, y: p.y, z: p.z, vivant: bot.health > 0 && bot.game.gameMode === 'survival' })
  if (fichierEtat) {
    const fiche = { nom: params.nom, equipe: params.equipe, cerveau: params.cerveau, maj: temps.reel(), vitesse: temps.facteur, pause: temps.enPause, ...(instantane() || { phase: 'lobby' }) }
    fs.writeFile(fichierEtat, JSON.stringify(fiche), () => {})
  }
}, 2000)

function partager (cle, valeur) {
  savoir[cle] = valeur
  if (process.connected) process.send({ type: 'savoir', cle, valeur })
}

bot.on('kicked', raison => journal('expulsé : ' + JSON.stringify(raison).slice(0, 200)))
bot.on('error', e => journal('erreur réseau : ' + e.message))
bot.on('end', raison => { journal('déconnecté (' + raison + ')'); setTimeout(() => process.exit(1), 200) })
process.on('uncaughtException', e => journal('exception : ' + (e.stack || e.message).split('\n').slice(0, 3).join(' | ')))
process.on('unhandledRejection', e => journal('rejet : ' + ((e && (e.stack || e.message)) || e).toString().split('\n').slice(0, 3).join(' | ')))

// L'hôte relaie les annonces de la partie au lanceur (pour le résumé), et le « go » du spectateur
if (params.estHote) {
  etat.on('annonce', texte => process.send({ type: 'evenement', texte }))
  const tous = new Set([...params.defenseurs, ...params.attaquants])
  bot.on('messagestr', (msg, position) => {
    if (position === 'game_info' || etat.enPartie) return
    const propre = msg.replace(/\s+/g, ' ').trim()
    if (!/(^|[\s:>»›])(go|start|lancer)[ !.]*$/i.test(propre)) return
    for (const nom of tous) if (propre.includes(nom)) return
    process.send({ type: 'go' })
  })
}

bot.once('spawn', async () => {
  await pause(hasard(1500, 3000))
  await lobby.rejoindreEquipe(bot, params.equipe, journal)
  process.send({ type: 'pret' })

  // Lobby : l'hôte exécute les ordres du lanceur ; les autres attendent en regardant autour d'eux
  while (!etat.enPartie && !etat.finie) {
    const ordre = ordres.shift()
    if (ordre === 'minerais') await lobby.genererMinerais(bot, journal)
    else if (ordre === 'lancer') await lobby.lancerPartie(bot, journal)
    else {
      if (Math.random() < 0.15) bot.look(hasard(-Math.PI, Math.PI), hasard(-0.3, 0.3), false).catch(() => {})
      await pause(500)
    }
  }
  if (etat.finie) return

  cerveau = new Cerveau({ bot, params, regles, etat, savoir, partager, parler, journal })
  // Bilan d'équipement au moment où les combats commencent, puis à la fin : c'est ce qui sert à régler la partie
  etat.on('pvp', () => journal('bilan au PvP : ' + cerveau.bilan()))
  etat.on('fin', () => journal('bilan final : ' + cerveau.bilan()))
  cerveau.demarrer()
})
