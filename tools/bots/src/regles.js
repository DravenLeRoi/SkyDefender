// Ce qu'un joueur sait avant de jouer : les règles (Livre des règles = config.yml du serveur) et la carte
// (skydefender_map.yml). Les bots lisent ces deux fichiers au lieu de valeurs recopiées à la main : changer un
// réglage dans le menu « Paramètres » du serveur de test change aussi leur comportement.
const fs = require('fs')
const path = require('path')
const YAML = require('yaml')

const RACINE = path.resolve(__dirname, '..', '..', '..')
const SERVEUR = path.join(RACINE, 'run')

function lireYaml (...candidats) {
  for (const f of candidats) {
    if (fs.existsSync(f)) return YAML.parse(fs.readFileSync(f, 'utf8'))
  }
  throw new Error('Fichier introuvable : ' + candidats.join(' ou '))
}

function charger () {
  const cfg = lireYaml(
    path.join(SERVEUR, 'plugins', 'SkyDefender', 'config.yml'),
    path.join(RACINE, 'src', 'main', 'resources', 'config.yml'))
  const carte = lireYaml(
    path.join(SERVEUR, 'plugins', 'SkyDefender', 'skydefender_map.yml'),
    path.join(RACINE, 'maps', 'skydefender', 'sortie', 'skydefender_map.yml'))

  const m = carte.map || cfg.map
  const pos = o => ({ x: o.x, y: o.y, z: o.z })
  const tri = a => ({ x: a[0], y: a[1], z: a[2] })

  return {
    pvpMinute: cfg.pvp,
    invulnerabilite: 30,
    bordure: {
      active: cfg.border.activated,
      minute: cfg.border.time,
      max: cfg.border.max,
      min: cfg.border.min,
      vitesse: cfg.border.speed
    },
    deathmatch: {
      actif: cfg.deathmatch.enabled,
      minute: cfg.deathmatch.time,
      minY: cfg.deathmatch['min-y']
    },
    drapeau: { secondes: cfg.flag['capture-seconds'], rayon: 4 },
    defenseurs: {
      max: cfg.def.max,
      vies: cfg.def.lives,
      reapparition: cfg.def['respawn-delay']
    },
    sorts: {
      recharge: cfg.cooldowns || {},
      cout: cfg['unlock-levels'] || {},
      retires: cfg['disabled-spells'] || []
    },
    carte: {
      centre: pos(m.center),
      lobby: pos(m.lobby),
      departDefenseurs: pos(m['defender-spawn']),
      drapeau: pos(m.flag),
      descente: pos((cfg.map && cfg.map.floo) || { x: -5.5, y: 192, z: -32.5 }),
      ileMinY: m['island-min-y'],
      ileRayon: (cfg.map && cfg.map['island-radius']) || 134,
      ile: carte.island ? { min: tri(carte.island.min), max: tri(carte.island.max) } : null,
      bords: carte.chateau && carte.chateau.portes
        ? Object.fromEntries(Object.entries(carte.chateau.portes).map(([k, v]) => [k, tri(v)]))
        : {},
      ilots: carte.chateau && carte.chateau.ilots
        ? Object.fromEntries(Object.entries(carte.chateau.ilots).map(([k, v]) => [k, tri(v)]))
        : {},
      coffres: (carte.coffres || []).map(c => ({ x: c[0], y: c[1], z: c[2], rarete: c[3], structure: c[4] })),
      eauY: carte['water-y'] || 66
    }
  }
}

module.exports = { charger, RACINE, SERVEUR }
