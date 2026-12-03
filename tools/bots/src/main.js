// Lanceur d'une partie simulée : démarre le serveur de test, connecte les joueurs simulés (un processus chacun),
// attend le signal de départ, puis suit la partie et écrit son résumé dans tools/bots/resultats/.
//
//   node src/main.js              attend qu'un joueur écrive « go » dans le chat du lobby
//   node src/main.js --auto       lance la partie seul, sans spectateur
//   node src/main.js --construire recompile le plugin avant de démarrer
const fs = require('fs')
const path = require('path')
const { fork } = require('child_process')
const serveur = require('./serveur')
const suivi = require('./suivi')
const { pause } = require('./util')

const args = process.argv.slice(2)
const config = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'config.json'), 'utf8'))
if (args.includes('--auto')) config.lancement = 'auto'
// Essais rapides : --def=1 --att=2 réduit les équipes, --attente=5 raccourcit l'attente avant le lancement
for (const a of args) {
  const m = a.match(/^--(def|att|attente)=(\d+)$/)
  if (!m) continue
  if (m[1] === 'def') config.defenseurs = config.defenseurs.slice(0, +m[2])
  if (m[1] === 'att') config.attaquants = config.attaquants.slice(0, +m[2])
  if (m[1] === 'attente') config.attenteAuto = +m[2]
}
// --regle=pvp=5 : réglage de test en plus de ceux de config.json (chemin de config.yml = valeur)
for (const a of args) {
  const m = a.match(/^--regle=([\w.-]+)=(.+)$/)
  if (m) config.reglages[m[1]] = /^-?\d+(\.\d+)?$/.test(m[2]) ? +m[2] : (m[2] === 'true' ? true : m[2] === 'false' ? false : m[2])
}

const DOSSIER_RESULTATS = path.join(__dirname, '..', 'resultats')
const debut = new Date()
const horodatage = debut.toISOString().replace(/[:T]/g, '-').slice(0, 19)
fs.mkdirSync(DOSSIER_RESULTATS, { recursive: true })
const fichierJournal = fs.createWriteStream(path.join(DOSSIER_RESULTATS, 'partie-' + horodatage + '.log'))
// Un fichier de réflexion par joueur, lu par la page de suivi (voir suivi.js)
const DOSSIER_SUIVI = path.join(DOSSIER_RESULTATS, 'reflexions-' + horodatage)
fs.mkdirSync(DOSSIER_SUIVI, { recursive: true })

function journal (qui, message) {
  const h = new Date().toTimeString().slice(0, 8)
  const ligne = '[' + h + '] ' + (qui ? qui.padEnd(10) + ' ' : '') + message
  console.log(ligne)
  fichierJournal.write(ligne + '\n')
}

const bots = new Map()           // nom → { processus, equipe, pret }
const tableaux = { defenseur: {}, attaquant: {} }   // ce que chaque équipe sait (partagé entre coéquipiers)
const partie = { lancee: false, debut: 0, fin: 0, evenements: [], vainqueur: null }

function envoyer (nom, message) {
  const b = bots.get(nom)
  if (b && b.processus.connected) b.processus.send(message)
}

function lancerBot (nom, equipe, estHote, rang) {
  const params = {
    nom, equipe, estHote, rang,
    dossierSuivi: DOSSIER_SUIVI,
    cerveau: (args.find(a => a.startsWith('--cerveau=')) || '').slice(10) || 'script',
    hote: config.serveur.hote,
    port: config.serveur.port,
    defenseurs: config.defenseurs,
    attaquants: config.attaquants
  }
  const processus = fork(path.join(__dirname, 'bot.js'), [JSON.stringify(params)], { stdio: ['ignore', 'inherit', 'inherit', 'ipc'] })
  const fiche = { processus, equipe, pret: false, estHote }
  bots.set(nom, fiche)

  processus.on('message', m => {
    if (m.type === 'journal') journal(nom, m.texte)
    else if (m.type === 'pret') { fiche.pret = true; processus.send({ type: 'temps', ...tempsJeu }) }
    else if (m.type === 'savoir') {
      // Une information apprise par un bot est partagée avec ceux qui jouent avec lui : toute l'équipe pour un
      // défenseur, ses alliés seulement pour un attaquant (les attaquants sont rivaux tant qu'ils ne s'allient pas)
      for (const autre of camarades(nom)) envoyer(autre, m)
    } else if (m.type === 'position') {
      fiche.position = m
    } else if (m.type === 'parole') {
      parole(nom, m)
    } else if (m.type === 'evenement') {
      noter(m.texte)
    } else if (m.type === 'go') {
      demandeDepart = true
    }
  })
  processus.on('exit', code => {
    if (!arret) journal(nom, 'processus terminé (code ' + code + ')')
    fiche.mort = true
  })
}

// ── Voix et alliances ──────────────────────────────────────────────────────
// Deux joueurs ne peuvent se parler qu'à moins de 40 blocs l'un de l'autre. Les attaquants peuvent s'allier,
// mais un groupe ne dépasse jamais le nombre de défenseurs.
const PORTEE_VOIX = 40
const alliances = new Map()      // nom d'attaquant → Set des membres de son groupe (lui compris)
const propositions = new Map()   // « de>a » → instant de la proposition

function groupe (nom) {
  if (!alliances.has(nom)) alliances.set(nom, new Set([nom]))
  return alliances.get(nom)
}

function camarades (nom) {
  const f = bots.get(nom)
  if (!f) return []
  if (f.equipe === 'defenseur') return [...bots.keys()].filter(n => n !== nom && bots.get(n).equipe === 'defenseur')
  return [...groupe(nom)].filter(n => n !== nom)
}

function distance (a, b) {
  const pa = bots.get(a) && bots.get(a).position
  const pb = bots.get(b) && bots.get(b).position
  if (!pa || !pb || !pa.vivant || !pb.vivant) return Infinity
  return Math.hypot(pa.x - pb.x, pa.y - pb.y, pa.z - pb.z)
}

function annoncerGroupe (membres) {
  for (const n of membres) envoyer(n, { type: 'alliance', membres: [...membres] })
}

function parole (de, m) {
  const destinataires = (m.a ? [m.a] : [...bots.keys()]).filter(n => n !== de && bots.has(n) && distance(de, n) <= PORTEE_VOIX)
  // Quitter son alliance ne demande l'accord de personne, même hors de portée de voix
  if (m.alliance === 'rompre' && bots.get(de).equipe === 'attaquant') {
    const ancien = groupe(de)
    if (ancien.size > 1) {
      ancien.delete(de)
      alliances.set(de, new Set([de]))
      annoncerGroupe(ancien)
      annoncerGroupe(groupe(de))
      noter(de + ' quitte son alliance')
    }
    m.alliance = null
  }
  if (!destinataires.length) return
  journal(de, '« ' + m.texte + ' »' + (m.a ? '  (à ' + m.a + ')' : ''))
  const attaquants = n => bots.get(n).equipe === 'attaquant'
  let alliance = m.alliance
  if (alliance && m.a && attaquants(de) && attaquants(m.a) && destinataires.includes(m.a)) {
    const cle = de + '>' + m.a
    const inverse = m.a + '>' + de
    if (alliance === 'proposer') propositions.set(cle, Date.now())
    else if (alliance === 'accepter') {
      const quand = propositions.get(inverse)
      propositions.delete(inverse)
      const fusion = new Set([...groupe(de), ...groupe(m.a)])
      if (!quand || Date.now() - quand > 90000) alliance = null
      else if (fusion.size > config.defenseurs.length) {
        alliance = 'complet'
        journal('', '── alliance refusée : ' + [...fusion].join(' + ') + ' dépasserait le nombre de défenseurs (' + config.defenseurs.length + ')')
      } else {
        for (const n of fusion) alliances.set(n, fusion)
        annoncerGroupe(fusion)
        noter('Alliance : ' + [...fusion].join(' + '))
      }
    } else if (alliance === 'refuser') propositions.delete(inverse)
  } else alliance = null
  for (const n of destinataires) envoyer(n, { type: 'parole', de, texte: m.texte, alliance: n === m.a ? alliance : null })
}

let demandeDepart = false

// Vitesse de la partie, réglée par le spectateur depuis son inventaire (plugin SkyDefenderTest) : le serveur l'écrit
// dans sa console, on la transmet aux joueurs simulés pour qu'ils jouent et décident au même rythme (voir temps.js)
const tempsJeu = { facteur: 1, pause: false }
function surLigneServeur (ligne) {
  const m = ligne.match(/\[SkyDefenderTest\] vitesse=([\d.]+) pause=(true|false)/)
  if (!m) return
  const facteur = +m[1]
  const pause = m[2] === 'true'
  const change = pause !== tempsJeu.pause || Math.abs(facteur - tempsJeu.facteur) > 0.3
  tempsJeu.facteur = facteur
  tempsJeu.pause = pause
  for (const nom of bots.keys()) envoyer(nom, { type: 'temps', facteur, pause })
  if (change && (partie.lancee || pause || facteur !== 1)) journal('', '── ' + (pause ? 'partie en pause' : 'vitesse x' + facteur))
}
let arret = false

/** Évènements de la partie relevés dans le chat par le bot hôte (une seule fois chacun). */
function noter (texte) {
  const t = partie.debut ? Math.round((Date.now() - partie.debut) / 1000) : 0
  partie.evenements.push({ t, texte })
  try { fs.appendFileSync(path.join(DOSSIER_SUIVI, '_partie.jsonl'), JSON.stringify({ t: Date.now(), type: 'annonce', texte, etat: { minute: Math.round(t / 6) / 10 } }) + '\n') } catch (e) {}
  journal('', '── ' + texte + (partie.debut ? '  (' + Math.floor(t / 60) + ' min ' + (t % 60) + ' s)' : ''))
  if (texte.includes('La partie commence')) {
    if (!partie.debut) partie.debut = Date.now()
  }
  if (texte.includes('Fin de la partie')) {
    partie.fin = Date.now()
    partie.vainqueur = texte
    ecrireResume()
  }
}

function ecrireResume () {
  const resume = {
    date: debut.toISOString(),
    dureeSecondes: partie.debut ? Math.round((partie.fin - partie.debut) / 1000) : null,
    resultat: partie.vainqueur,
    defenseurs: config.defenseurs,
    attaquants: config.attaquants,
    reglagesDeTest: config.reglages,
    evenements: partie.evenements
  }
  const f = path.join(DOSSIER_RESULTATS, 'partie-' + horodatage + '.json')
  fs.writeFileSync(f, JSON.stringify(resume, null, 2))
  journal('', 'résumé de la partie écrit dans ' + path.relative(process.cwd(), f))
}

async function main () {
  const j = m => journal('', m)
  if (args.includes('--construire') || !fs.existsSync(serveur.JAR_PLUGIN)) serveur.construirePlugin(j)
  serveur.construirePluginTest(j, config.operateurs || [])
  serveur.appliquerReglages(config.reglages, j)

  const srv = await serveur.demarrer(config.serveur, j)
  srv.surLigne(surLigneServeur)
  suivi.demarrer(DOSSIER_SUIVI, (config.suivi && config.suivi.port) || 8765, j)
  const hote = config.defenseurs[0] || config.attaquants[0]
  for (const nom of [hote, ...(config.operateurs || [])]) srv.commande('op ' + nom)

  const fermer = async () => {
    if (arret) return
    arret = true
    j('arrêt des bots et du serveur…')
    for (const b of bots.values()) { try { b.processus.kill() } catch (e) {} }
    await srv.arreter()
    process.exit(0)
  }
  process.on('SIGINT', fermer)
  process.on('SIGTERM', fermer)

  // Arrivées échelonnées, comme des joueurs qui se connectent les uns après les autres
  let rang = 0
  for (const nom of config.defenseurs) { lancerBot(nom, 'defenseur', nom === hote, rang++); await pause(1500) }
  rang = 0
  for (const nom of config.attaquants) { lancerBot(nom, 'attaquant', nom === hote, rang++); await pause(1500) }

  // Tous dans leur équipe ?
  const limite = Date.now() + 120000
  while (Date.now() < limite && [...bots.values()].some(b => !b.pret && !b.mort)) await pause(500)
  const prets = [...bots.values()].filter(b => b.pret).length
  j(prets + ' / ' + bots.size + ' joueurs simulés dans leur équipe')

  envoyer(hote, { type: 'ordre', ordre: 'minerais' })

  if (config.lancement === 'auto') {
    j('lancement automatique dans ' + config.attenteAuto + ' s')
    await pause(config.attenteAuto * 1000)
  } else {
    j('')
    j('>>> Connectez-vous à ' + config.serveur.hote + ':' + config.serveur.port + ' (Minecraft 26.1.2), restez sans équipe')
    j('>>> pour être spectateur, puis écrivez  go  dans le chat pour lancer la partie.')
    j('')
    while (!demandeDepart) await pause(500)
  }
  partie.lancee = true
  envoyer(hote, { type: 'ordre', ordre: 'lancer' })
  // Mise au point : --apres=60:"commande console" exécute une commande du serveur N secondes après le lancement
  for (const a of args) {
    const m = a.match(/^--apres=(\d+):(.+)$/)
    if (m) setTimeout(() => { j('commande de test : ' + m[2]); srv.commande(m[2]) }, (+m[1] + 25) * 1000)
  }

  // La partie tourne ; après la fin, le serveur reste ouvert pour regarder le tableau des scores
  while (!partie.fin) await pause(1000)
  if (args.includes('--auto')) {
    await pause(20000)
    await fermer()
  } else {
    j('partie terminée : Ctrl+C pour arrêter les bots et le serveur.')
  }
}

main().catch(e => {
  console.error('ERREUR : ' + e.message)
  for (const b of bots.values()) { try { b.processus.kill() } catch (x) {} }
  process.exit(1)
})
