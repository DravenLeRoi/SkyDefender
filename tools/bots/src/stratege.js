// Stratège : un « Claude » par joueur, qui décide des grandes orientations (s'équiper encore, monter maintenant,
// s'allier, attaquer untel, quoi dire). Les gestes restent ceux du cerveau scripté ; Claude choisit entre eux.
//
// Il passe par la ligne de commande Claude Code en mode sans interface (`claude -p`), donc par la connexion
// claude.ai de l'utilisateur : chaque décision compte dans les limites d'usage de son abonnement. Un appel par
// décision, sans outils ni mémoire de session : le bot renvoie lui-même à Claude ses dernières décisions.
const { spawn } = require('child_process')
const fs = require('fs')
const path = require('path')
const temps = require('./temps')

const DOSSIER = path.join(__dirname, '..', '.stratege')   // dossier vide : aucun CLAUDE.md ni réglage de projet chargé

const INTENTIONS_ATTAQUANT = ['s_equiper', 'fouiller_coffres', 'miner_diamant', 'monter', 'chercher_drapeau', 'prendre_drapeau', 'attaquer', 'suivre', 'attendre']
const INTENTIONS_DEFENSEUR = ['s_equiper', 'miner_diamant', 'garder', 'attaquer', 'attendre']

function schema (intentions) {
  return {
    type: 'object',
    properties: {
      pensee: { type: 'string', description: 'Ton raisonnement en une phrase, à la première personne.' },
      intention: { type: 'string', enum: intentions },
      cible: { type: ['string', 'null'], description: 'Pseudo visé par « attaquer » ou « suivre », sinon null.' },
      message: {
        type: ['object', 'null'],
        description: 'Ce que tu dis à voix haute (entendu à moins de 40 blocs), ou null.',
        properties: { a: { type: ['string', 'null'] }, texte: { type: 'string' } },
        required: ['a', 'texte']
      },
      alliance: {
        type: ['object', 'null'],
        description: 'Attaquants seulement : proposer / accepter / refuser une alliance avec un joueur proche, ou rompre la tienne.',
        properties: { type: { type: 'string', enum: ['proposer', 'accepter', 'refuser', 'rompre'] }, avec: { type: ['string', 'null'] } },
        required: ['type', 'avec']
      }
    },
    required: ['pensee', 'intention', 'cible', 'message', 'alliance']
  }
}

function consigne ({ nom, defenseur, regles, caractere, tailleMax }) {
  const r = regles
  return [
    'Tu es ' + nom + ', un joueur humain de Minecraft dans une partie de « SkyDefender » (thème Harry Potter). ' +
    'Tu joues comme un vrai joueur, avec ton caractère : ' + caractere + '. Tu parles français, en langage de joueur, court et naturel.',
    '',
    'RÈGLES DE LA PARTIE',
    '- Les défenseurs gardent un drapeau sur une île dans le ciel (vers y=' + r.carte.centre.y + ') ; les attaquants partent du sol.',
    '- Avant le PvP (minute ' + r.pvpMinute + ') personne ne peut se blesser : tout le monde s\'équipe (bois, pierre, fer, diamant, coffres des structures) et gagne des niveaux pour apprendre des sorts.',
    '- Les défenseurs peuvent déplacer et cacher le drapeau avant le PvP, plus après. Ils ont ' + r.defenseurs.vies + ' vies ; un attaquant n\'en a qu\'une.',
    '- Après le PvP, un attaquant frappe le drapeau puis doit rester à moins de 4 blocs pendant ' + r.drapeau.secondes + ' s (5 s en deathmatch) sans être touché : coups, flèches, sorts, explosions, chutes, monstres, noyade, bordure ; la lave, le feu, le magma et les cactus ne comptent pas. Un seul attaquant gagne : celui qui prend le drapeau ; les autres, alliés compris, perdent. Les défenseurs gagnent quand plus aucun attaquant n\'est en vie.',
    r.bordure.active ? '- Bordure circulaire : ' + r.bordure.max + ' blocs, elle se resserre à la minute ' + r.bordure.minute + ' jusqu\'à ' + r.bordure.min + '. Dehors on perd de la vie.' : '- Bordure circulaire fixe : ' + r.bordure.max + ' blocs, elle ne se resserre pas. Dehors on perd de la vie.',
    r.deathmatch.actif ? '- Deathmatch à la minute ' + r.deathmatch.minute + ' : drapeau révélé à tous, plus de vies bonus, et sous y=' + r.deathmatch.minY + ' ou à plus de ' + r.carte.ileRayon + ' blocs du centre on meurt peu à peu.' : '',
    '- Monter sur l\'île prend 2 à 4 minutes (tour de blocs puis percer la roche) et demande beaucoup de blocs.',
    defenseur
      ? '- Tu es DÉFENSEUR : tes coéquipiers sont les autres défenseurs.'
      : '- Tu es ATTAQUANT. Les attaquants sont rivaux par défaut : ils peuvent se battre entre eux après le PvP. Deux attaquants à moins de 40 blocs peuvent se parler et décider de faire équipe ; un groupe ne peut pas dépasser ' + tailleMax + ' joueur(s). Une alliance peut être refusée ou rompue.',
    '',
    'CE QUE TU DÉCIDES',
    'Toutes les minutes environ, on te décrit ta situation et tu choisis une intention ; ton personnage exécute seul les gestes (miner, fabriquer, se battre, manger).',
    defenseur
      ? '- s_equiper : continuer à s\'équiper. miner_diamant : descendre miner en profondeur. garder : rester près du drapeau. attaquer : aller sur un joueur précis. attendre : observer.'
      : '- s_equiper : continuer à s\'équiper. fouiller_coffres : aller aux coffres des structures. miner_diamant : miner en profondeur. monter : partir vers l\'île et y monter. chercher_drapeau / prendre_drapeau : une fois sur l\'île. attaquer / suivre : un joueur précis. attendre : observer.',
    'Ne parle que si un joueur humain parlerait à ce moment-là, et seulement s\'il y a quelqu\'un à portée de voix.',
    'Réponds uniquement par l\'objet JSON demandé.'
  ].filter(l => l !== '').join('\n')
}

class Stratege {
  constructor ({ nom, defenseur, regles, caractere, tailleMax, journal }) {
    this.nom = nom
    this.defenseur = defenseur
    this.journal = journal
    this.systeme = consigne({ nom, defenseur, regles, caractere, tailleMax })
    this.schema = JSON.stringify(schema(defenseur ? INTENTIONS_DEFENSEUR : INTENTIONS_ATTAQUANT))
    this.enCours = false
    this.pannes = 0
    this.hors = false               // true après plusieurs échecs : le bot continue en scripté
    this.appels = 0
    this.jetons = { entree: 0, sortie: 0 }
    this.memoire = []               // dernières décisions, renvoyées à Claude
    fs.mkdirSync(DOSSIER, { recursive: true })
  }

  /** Demande une décision. Renvoie l'objet décidé, ou null (appel en cours, panne, stratège hors service). */
  decider (situation) {
    if (this.enCours || this.hors) return Promise.resolve(null)
    this.enCours = true
    const question = situation + (this.memoire.length
      ? '\n\nTES DERNIÈRES DÉCISIONS\n' + this.memoire.map(m => '- ' + m).join('\n')
      : '')
    return new Promise(resolve => {
      const env = { ...process.env }
      delete env.ANTHROPIC_API_KEY     // sinon la clé API passerait avant l'abonnement
      const proc = spawn('claude', ['-p', '--model', 'haiku', '--tools', '', '--strict-mcp-config',
        '--no-session-persistence', '--output-format', 'json', '--system-prompt', this.systeme, '--json-schema', this.schema],
      { cwd: DOSSIER, env, shell: false, windowsHide: true })
      let sortie = ''
      const limite = temps.minuteurReel(() => { try { proc.kill() } catch (e) {} }, 45000)   // temps réel, pas temps du jeu
      proc.stdout.on('data', d => { sortie += d })
      proc.on('error', () => finir(null, 'commande « claude » introuvable'))
      proc.on('close', () => {
        try {
          const r = JSON.parse(sortie)
          if (r.is_error) return finir(null, String(r.result || 'erreur').slice(0, 120))
          if (r.usage) {
            this.jetons.entree += (r.usage.input_tokens || 0) + (r.usage.cache_creation_input_tokens || 0) + (r.usage.cache_read_input_tokens || 0)
            this.jetons.sortie += r.usage.output_tokens || 0
          }
          const d = r.structured_output || JSON.parse(String(r.result).replace(/^```(json)?|```$/g, '').trim())
          finir(d, null)
        } catch (e) {
          finir(null, 'réponse illisible')
        }
      })
      const finir = (decision, erreur) => {
        clearTimeout(limite)
        if (!this.enCours) return
        this.enCours = false
        if (decision) {
          this.appels++
          this.pannes = 0
          this.memoire.push('[' + situation.split('\n')[0] + '] ' + decision.intention + (decision.cible ? ' ' + decision.cible : '') + ' — ' + decision.pensee)
          if (this.memoire.length > 6) this.memoire.shift()
        } else if (++this.pannes >= 3) {
          this.hors = true
          this.journal('stratège Claude indisponible (' + erreur + ') : le bot continue en mode scripté')
        }
        resolve(decision)
      }
      proc.stdin.end(question)
    })
  }
}

module.exports = { Stratege, INTENTIONS_ATTAQUANT, INTENTIONS_DEFENSEUR }
