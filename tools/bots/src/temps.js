// Temps du jeu pour un joueur simulé. Quand le spectateur accélère, ralentit ou met la partie en pause (plugin de
// test SkyDefenderTest), le serveur change sa cadence de ticks ; le bot doit suivre, sinon l'horloge de la partie
// avancerait plus vite que lui. Tout son temps passe donc par une horloge « du jeu » :
//
//   - Date.now() et performance.now() avancent à la vitesse de la partie (et s'arrêtent en pause) : les délais du
//     cerveau, le rythme des coups, le rythme des décisions du stratège et la physique de Mineflayer suivent ;
//   - setTimeout / setInterval comptent dans ce même temps : temps de minage, pauses, délais de réaction.
//
// Rien n'est modifié tant que la partie tourne à vitesse normale : l'horloge du jeu n'est installée qu'au premier
// changement de vitesse. Ce qui doit rester en temps réel (horodatage des fichiers, délai d'un appel à Claude)
// utilise `reel()` et `minuteurReel()`.
const { performance } = require('perf_hooks')
const util = require('util')

const dateReelle = Date.now.bind(Date)
const perfReelle = performance.now.bind(performance)
const poserReel = global.setTimeout
const oterReel = global.clearTimeout
const oterIntervalleReel = global.clearInterval

let facteur = 1
let enPause = false
let installe = false
// Points de raccord entre temps réel et temps du jeu, refaits à chaque changement de vitesse
let dateR = dateReelle(); let dateJ = dateR
let perfR = perfReelle(); let perfJ = perfR

const avance = () => enPause ? 0 : facteur
const dateJeu = () => dateJ + (dateReelle() - dateR) * avance()
const perfJeu = () => perfJ + (perfReelle() - perfR) * avance()

/** Minuteur compté en temps du jeu : attend plus longtemps au ralenti, moins en accéléré, indéfiniment en pause. */
class Minuteur {
  constructor (fn, delai, args, repete) {
    this.fn = fn; this.delai = Math.max(1, delai); this.args = args; this.repete = repete
    this.fini = false; this.reel = null; this.aRef = true
    this.echeance = dateJeu() + this.delai
    this.armer()
  }

  armer () {
    if (this.fini) return
    const reste = this.echeance - dateJeu()
    if (reste <= 0.5 && !enPause) {
      if (this.repete) {
        this.echeance = Math.max(this.echeance + this.delai, dateJeu())    // sans dérive d'un tour à l'autre
        this.attendre(this.echeance - dateJeu())
      } else this.fini = true
      this.fn(...this.args)
      return
    }
    this.attendre(reste)
  }

  // Jamais plus d'une seconde réelle d'un coup : un changement de vitesse est pris en compte en route
  attendre (reste) {
    this.reel = poserReel(() => this.armer(), enPause ? 150 : Math.max(1, Math.min(reste / facteur, 1000)))
    if (!this.aRef) this.reel.unref()
  }

  arreter () { this.fini = true; oterReel(this.reel) }
  ref () { this.aRef = true; if (this.reel) this.reel.ref(); return this }
  unref () { this.aRef = false; if (this.reel) this.reel.unref(); return this }
  hasRef () { return this.aRef }
  refresh () { this.echeance = dateJeu() + this.delai; return this }
}

function installer () {
  if (installe) return
  installe = true
  Date.now = () => Math.floor(dateJeu())
  performance.now = perfJeu
  const poser = (fn, delai, ...args) => {
    if (typeof fn !== 'function' || !(delai >= 1)) return poserReel(fn, delai, ...args)
    return new Minuteur(fn, delai, args, false)
  }
  poser[util.promisify.custom] = (delai, valeur) => new Promise(resolve => poser(() => resolve(valeur), delai))
  const oter = h => { if (h instanceof Minuteur) h.arreter(); else oterReel(h) }
  global.setTimeout = poser
  global.setInterval = (fn, delai, ...args) => new Minuteur(fn, delai, args, true)
  global.clearTimeout = oter
  global.clearInterval = h => { if (h instanceof Minuteur) h.arreter(); else oterIntervalleReel(h) }
}

/** Règle la vitesse du jeu (1 = normale) et la pause. */
function regler (nouveauFacteur, pause) {
  const f = Math.max(0.05, Math.min(8, +nouveauFacteur || 1))
  if (f === facteur && !!pause === enPause) return
  if (f !== 1 || pause) installer()
  dateJ = dateJeu(); dateR = dateReelle()
  perfJ = perfJeu(); perfR = perfReelle()
  facteur = f
  enPause = !!pause
}

module.exports = {
  regler,
  /** Heure réelle (ms), quelle que soit la vitesse du jeu. */
  reel: dateReelle,
  /** setTimeout en temps réel. */
  minuteurReel: (fn, delai) => poserReel(fn, delai),
  get facteur () { return facteur },
  get enPause () { return enPause }
}
