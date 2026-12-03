// Lobby : le bot passe par les vrais menus du plugin, comme un joueur (objets de la hotbar, clics dans les coffres).
const { pause, reaction, attendre, jusqua, nomObjet } = require('./util')

/** Prend en main l'objet de la hotbar dont le nom contient `nom`, et fait un clic droit. Renvoie la fenêtre ouverte. */
async function ouvrirMenu (bot, nom) {
  if (bot.currentWindow) bot.closeWindow(bot.currentWindow)
  const item = bot.inventory.items().find(i => nomObjet(i).includes(nom))
  if (!item) return null
  if (item.slot < 36 || item.slot > 44) return null   // les objets du lobby sont toujours dans la hotbar
  bot.setQuickBarSlot(item.slot - 36)
  await reaction(300)
  const ouverture = attendre(bot, 'windowOpen', 4000)
  bot.activateItem()
  const fenetre = await ouverture
  bot.deactivateItem()
  return fenetre || null
}

/** Clic dans le menu ouvert ; les menus du plugin se redessinent en rouvrant un coffre. */
async function cliquer (bot, slot, { attendreReouverture = true, droit = false } = {}) {
  await reaction(350)
  const reouverture = attendreReouverture ? attendre(bot, 'windowOpen', 3000) : null
  bot.clickWindow(slot, droit ? 1 : 0, 0).catch(() => {})
  if (reouverture) await reouverture
}

function fermer (bot) {
  if (bot.currentWindow) bot.closeWindow(bot.currentWindow)
}

/** Menu « Rejoindre une équipe » : cartes attaquants (case 1) et défenseurs (case 5). */
async function rejoindreEquipe (bot, equipe, journal) {
  for (let essai = 0; essai < 5; essai++) {
    const fenetre = await ouvrirMenu(bot, 'Rejoindre une équipe')
    if (!fenetre) { await pause(1500); continue }
    const confirme = new Promise(resolve => {
      const ecoute = msg => { if (msg.includes('Vous rejoignez les')) { bot.removeListener('messagestr', ecoute); resolve(true) } }
      bot.on('messagestr', ecoute)
      setTimeout(() => { bot.removeListener('messagestr', ecoute); resolve(false) }, 4000)
    })
    await cliquer(bot, equipe === 'defenseur' ? 5 : 1)
    const ok = await confirme
    fermer(bot)
    if (ok) { journal('a rejoint les ' + (equipe === 'defenseur' ? 'défenseurs' : 'attaquants')); return true }
    await pause(1000)
  }
  journal('n\'a pas réussi à rejoindre son équipe')
  return false
}

/** Hôte : Paramètres → Récolte → Minerais → Générer les minerais, puis attend la fin de la génération. */
async function genererMinerais (bot, journal) {
  const fenetre = await ouvrirMenu(bot, 'Paramètres de la partie')
  if (!fenetre) { journal('pas d\'objet Paramètres : le bot hôte doit être opérateur'); return false }
  const fini = new Promise(resolve => {
    const ecoute = msg => {
      if (msg.includes('Minerais générés')) { bot.removeListener('messagestr', ecoute); resolve(msg) }
    }
    bot.on('messagestr', ecoute)
    setTimeout(() => { bot.removeListener('messagestr', ecoute); resolve(null) }, 300000)
  })
  await cliquer(bot, 6)      // carte « Récolte » (colonnes 6 à 8 de la page principale)
  await cliquer(bot, 27)     // 3e carte : « Minerais »
  await cliquer(bot, 50, { attendreReouverture: false })   // 6e carte : « Générer les minerais » (ferme le menu)
  journal('génération des minerais lancée…')
  const resultat = await fini
  journal(resultat ? resultat.trim() : 'la génération des minerais n\'a pas abouti')
  return !!resultat
}

/** Hôte : applique des réglages (chemin → valeur) en écrivant dans les pages du menu n'est pas nécessaire ici :
 *  les réglages de test sont posés dans config.yml avant le démarrage du serveur (voir main.js). */

/** Hôte : bouton « Lancer la partie » de la page principale des paramètres. */
async function lancerPartie (bot, journal) {
  for (let essai = 0; essai < 3; essai++) {
    const fenetre = await ouvrirMenu(bot, 'Paramètres de la partie')
    if (!fenetre) { await pause(1500); continue }
    let refus = null
    const ecoute = msg => { if (/Il faut au moins|déjà en cours|en cours de/.test(msg)) refus = msg.trim() }
    bot.on('messagestr', ecoute)
    await cliquer(bot, 38, { attendreReouverture: false })
    const parti = await jusqua(() => refus !== null || bot.experience.level > 0, 3000)
    bot.removeListener('messagestr', ecoute)
    fermer(bot)
    if (refus) { journal('lancement refusé : ' + refus); await pause(5000); continue }
    if (parti) { journal('a lancé la partie'); return true }
    return true
  }
  return false
}

module.exports = { rejoindreEquipe, genererMinerais, lancerPartie, ouvrirMenu, cliquer, fermer }
