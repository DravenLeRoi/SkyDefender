// Serveur de test local (dossier run/ du projet, ignoré par git) : construction du jar, réglages, démarrage, console.
const fs = require('fs')
const path = require('path')
const net = require('net')
const { spawn, execFileSync, execSync } = require('child_process')
const YAML = require('yaml')
const { RACINE, SERVEUR } = require('./regles')

const JAR_PLUGIN = path.join(SERVEUR, 'plugins', 'SkyDefender.jar')
const CONFIG_PLUGIN = path.join(SERVEUR, 'plugins', 'SkyDefender', 'config.yml')

function portOuvert (hote, port) {
  return new Promise(resolve => {
    const s = net.connect({ host: hote, port })
    s.once('connect', () => { s.destroy(); resolve(true) })
    s.once('error', () => resolve(false))
    s.setTimeout(1500, () => { s.destroy(); resolve(false) })
  })
}

/**
 * Compile le plugin et assemble son jar dans run/plugins, sans passer par la tâche « jar » de Gradle
 * (qui, elle, écrit dans le dossier plugins du serveur de dev).
 */
function construirePlugin (journal) {
  journal('compilation du plugin…')
  // Chemin complet : selon le terminal, cmd ne cherche pas gradlew.bat dans le dossier courant
  const gradle = '"' + path.join(RACINE, process.platform === 'win32' ? 'gradlew.bat' : 'gradlew') + '"'
  execSync(gradle + ' compileJava processResources --offline -q', { cwd: RACINE, stdio: ['ignore', 'ignore', 'inherit'] })
  const classes = path.join(RACINE, 'build', 'classes', 'java', 'main')
  if (!fs.existsSync(path.join(classes, 'fr', 'dravenleroi', 'skydefender', 'SkyDefender.class')) ||
      fs.readdirSync(path.join(classes, 'fr'))[0] !== 'dravenleroi') {
    throw new Error('build/classes contient d\'anciens dossiers en majuscules : supprimer build/classes/java/main ' +
      'puis lancer « gradlew compileJava --rerun --offline ».')
  }
  fs.mkdirSync(path.dirname(JAR_PLUGIN), { recursive: true })
  if (fs.existsSync(JAR_PLUGIN)) fs.rmSync(JAR_PLUGIN)
  const jar = process.env.JAVA_HOME ? path.join(process.env.JAVA_HOME, 'bin', 'jar') : 'jar'
  execFileSync(jar, ['--create', '--file', JAR_PLUGIN,
    '-C', classes, '.', '-C', path.join(RACINE, 'build', 'resources', 'main'), '.'], { stdio: 'inherit' })
  journal('plugin installé dans run/plugins')
}

/** Écrit des réglages de test (« pvp »: 5, « border.max »: 200…) dans le config.yml du serveur de test. */
function appliquerReglages (reglages, journal) {
  if (!reglages || !Object.keys(reglages).length) return
  if (!fs.existsSync(CONFIG_PLUGIN)) {
    // Premier démarrage : le plugin n'a pas encore écrit son config.yml, on part de celui du projet
    fs.mkdirSync(path.dirname(CONFIG_PLUGIN), { recursive: true })
    fs.copyFileSync(path.join(RACINE, 'src', 'main', 'resources', 'config.yml'), CONFIG_PLUGIN)
  }
  const doc = YAML.parseDocument(fs.readFileSync(CONFIG_PLUGIN, 'utf8'))
  for (const [chemin, valeur] of Object.entries(reglages)) {
    doc.setIn(chemin.split('.'), valeur)
    journal('réglage de test : ' + chemin + ' = ' + JSON.stringify(valeur))
  }
  fs.writeFileSync(CONFIG_PLUGIN, doc.toString())
}

const SOURCES_TEST = path.join(__dirname, '..', 'plugin-test', 'src')
const JAR_TEST = path.join(SERVEUR, 'plugins', 'SkyDefenderTest.jar')

function fichiers (dossier, suffixe) {
  const liste = []
  for (const e of fs.readdirSync(dossier, { withFileTypes: true })) {
    const p = path.join(dossier, e.name)
    if (e.isDirectory()) liste.push(...fichiers(p, suffixe))
    else if (!suffixe || e.name.endsWith(suffixe)) liste.push(p)
  }
  return liste
}

/**
 * Compile le petit plugin de test (pause et vitesse de la partie pour le spectateur) et l'installe dans run/plugins.
 * Il se compile avec l'API fournie par le serveur de test lui-même (run/libraries), sans Gradle ; il n'est refait
 * que si ses sources ont changé.
 */
function construirePluginTest (journal, humains = []) {
  // Seuls les humains ont les boutons : un bot qui fabrique clique dans son inventaire et les actionnerait
  const donnees = path.join(SERVEUR, 'plugins', 'SkyDefenderTest')
  fs.mkdirSync(donnees, { recursive: true })
  fs.writeFileSync(path.join(donnees, 'operateurs.txt'), humains.join('\n') + '\n')
  const sources = fichiers(SOURCES_TEST)
  const recent = Math.max(...sources.map(f => fs.statSync(f).mtimeMs))
  if (fs.existsSync(JAR_TEST) && fs.statSync(JAR_TEST).mtimeMs >= recent) return
  const bibliotheques = path.join(SERVEUR, 'libraries')
  if (!fs.existsSync(bibliotheques)) {
    journal('plugin de test non compilé : le serveur de test doit avoir démarré une première fois (run/libraries absent)')
    return
  }
  journal('compilation du plugin de test (pause et vitesse)…')
  const classes = path.join(__dirname, '..', 'plugin-test', 'build')
  fs.rmSync(classes, { recursive: true, force: true })
  fs.mkdirSync(classes, { recursive: true })
  const outils = process.env.JAVA_HOME ? path.join(process.env.JAVA_HOME, 'bin') + path.sep : ''
  // Les options passent par un fichier : la liste des bibliothèques dépasse la longueur d'une ligne de commande
  const options = path.join(classes, 'javac.txt')
  const guillemets = p => '"' + p.replace(/\\/g, '/') + '"'
  fs.writeFileSync(options, ['-nowarn', '-d', guillemets(classes), '-cp', guillemets(fichiers(bibliotheques, '.jar').join(path.delimiter)),
    ...sources.filter(f => f.endsWith('.java')).map(guillemets)].join('\n'))
  execFileSync(outils + 'javac', ['@' + options], { stdio: 'inherit' })
  fs.rmSync(options)
  fs.copyFileSync(path.join(SOURCES_TEST, 'plugin.yml'), path.join(classes, 'plugin.yml'))
  execFileSync(outils + 'jar', ['--create', '--file', JAR_TEST, '-C', classes, '.'], { stdio: 'inherit' })
  journal('plugin de test installé dans run/plugins')
}

/** Démarre le serveur et attend qu'il soit prêt. Renvoie { commande, arreter, surLigne }. */
async function demarrer ({ hote, port, memoire }, journal) {
  if (await portOuvert(hote, port)) {
    throw new Error('Un serveur écoute déjà sur ' + hote + ':' + port + ' : arrêtez-le avant de lancer une simulation.')
  }
  if (!fs.existsSync(path.join(SERVEUR, 'server.jar'))) {
    throw new Error('Serveur de test absent : ' + SERVEUR + ' (voir tools/bots/README.md).')
  }
  const sortie = fs.createWriteStream(path.join(SERVEUR, 'console.log'))
  const java = spawn('java', ['-Xms1G', '-Xmx' + (memoire || '3G'), '-jar', 'server.jar', '--nogui'],
    { cwd: SERVEUR, stdio: ['pipe', 'pipe', 'pipe'] })
  const ecouteurs = []
  let pret = false
  let tampon = ''
  const prete = new Promise((resolve, reject) => {
    java.stdout.on('data', d => {
      sortie.write(d)
      tampon += d.toString()
      let i
      while ((i = tampon.indexOf('\n')) >= 0) {
        const ligne = tampon.slice(0, i).replace(/\r$/, '')
        tampon = tampon.slice(i + 1)
        if (!pret && ligne.includes('Done (')) { pret = true; resolve() }
        for (const f of ecouteurs) f(ligne)
      }
    })
    java.stderr.on('data', d => sortie.write(d))
    java.once('exit', code => { if (!pret) reject(new Error('Le serveur s\'est arrêté pendant son démarrage (code ' + code + '), voir run/console.log')) })
  })
  journal('démarrage du serveur de test…')
  await prete
  journal('serveur prêt sur ' + hote + ':' + port)
  return {
    commande: c => java.stdin.write(c + '\n'),
    surLigne: f => ecouteurs.push(f),
    arreter: () => new Promise(resolve => {
      if (java.exitCode !== null) return resolve()
      java.once('exit', resolve)
      java.stdin.write('stop\n')
      setTimeout(() => { try { java.kill() } catch (e) {} }, 20000)
    })
  }
}

module.exports = { construirePlugin, construirePluginTest, appliquerReglages, demarrer, portOuvert, JAR_PLUGIN }
