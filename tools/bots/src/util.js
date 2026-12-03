const { Vec3 } = require('vec3')

const pause = ms => new Promise(resolve => setTimeout(resolve, ms))
const hasard = (min, max) => min + Math.random() * (max - min)
const entier = (min, max) => Math.floor(hasard(min, max + 1))
const choix = liste => liste[Math.floor(Math.random() * liste.length)]

/** Délai de réaction humain : jamais deux fois le même. */
const reaction = (base = 250) => pause(base * hasard(0.6, 1.6))

/** Attend qu'une condition devienne vraie ; renvoie false si le délai est dépassé. */
async function jusqua (condition, delaiMs = 10000, pasMs = 100) {
  const fin = Date.now() + delaiMs
  while (Date.now() < fin) {
    if (condition()) return true
    await pause(pasMs)
  }
  return condition()
}

/** Attend un évènement du bot, ou null si rien n'arrive à temps. */
function attendre (emetteur, evenement, delaiMs = 5000) {
  return new Promise(resolve => {
    const minuteur = setTimeout(() => { emetteur.removeListener(evenement, recu); resolve(null) }, delaiMs)
    function recu (...args) { clearTimeout(minuteur); resolve(args.length > 1 ? args : (args[0] === undefined ? true : args[0])) }
    emetteur.once(evenement, recu)
  })
}

const distXZ = (a, b) => Math.hypot(a.x - b.x, a.z - b.z)
const vec = o => new Vec3(o.x, o.y, o.z)

/** Texte lisible d'un composant de chat (nom d'objet, titre de fenêtre…), quel que soit son format. */
function texte (c) {
  if (c == null) return ''
  if (typeof c === 'string') return c
  if (Array.isArray(c)) return c.map(texte).join('')
  if (c.type === 'compound' || c.type === 'list' || c.type === 'string') return texte(c.value)
  let s = ''
  if (c.text !== undefined) s += texte(c.text)
  if (c.translate !== undefined) s += texte(c.translate)
  if (c.extra !== undefined) s += texte(c.extra)
  if (c[''] !== undefined) s += texte(c[''])
  return s
}

/** Nom affiché d'un objet (composant custom_name), ou chaîne vide. */
function nomObjet (item) {
  if (!item || !item.components) return ''
  const c = item.components.find(x => x.type === 'custom_name' || x.type === 'item_name')
  return c ? texte(c.data) : ''
}

module.exports = { pause, hasard, entier, choix, reaction, jusqua, attendre, distXZ, vec, texte, nomObjet, Vec3 }
