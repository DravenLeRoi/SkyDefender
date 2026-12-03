const mineflayer = require('mineflayer')
const { pathfinder } = require('mineflayer-pathfinder')

/**
 * Connecte un joueur simulé au serveur de test (mode hors ligne : aucun compte Minecraft n'est utilisé).
 * Le pack de ressources est obligatoire sur SkyDefender : le bot répond « chargé » sans le télécharger.
 */
function connecter ({ hote, port, nom }) {
  const bot = mineflayer.createBot({
    host: hote,
    port,
    username: nom,
    auth: 'offline',
    version: '26.1',
    checkTimeoutInterval: 120000
  })

  // Mineflayer 4.39 répond avec un identifiant de pack mal encodé : le serveur attendrait 5 minutes.
  // On répond nous-mêmes : accepté, téléchargé, chargé.
  bot._client.on('add_resource_pack', data => {
    for (const result of [3, 4, 0]) bot._client.write('resource_pack_receive', { uuid: data.uuid, result })
  })

  // Le serveur calcule la boîte du joueur avec une demi-largeur en simple précision (0,3f = 0,30000001…). Avec 0,3
  // tout rond, le bot collé à un mur dépasse dans le bloc de 0,00000001 : Paper 26.1 refuse alors chaque mouvement
  // et replace le joueur en boucle. Une demi-largeur un rien plus grande garde le bot juste devant le mur.
  bot.once('login', () => { bot.physics.playerHalfWidth = 0.30001 })

  bot.loadPlugin(pathfinder)
  return bot
}

module.exports = { connecter }
