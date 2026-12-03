// Page web de suivi : la liste des joueurs simulés, et pour chacun où il en est et tout le fil de sa réflexion.
// Lit les fichiers écrits par les bots dans resultats/reflexions-<date>/ (<nom>.json : état courant,
// <nom>.jsonl : une ligne par action, pensée ou parole). Lancée par main.js ; seule, elle rouvre la dernière partie :
//
//   node src/suivi.js            dernière partie enregistrée
//   node src/suivi.js <dossier>  une partie précise
const fs = require('fs')
const path = require('path')
const http = require('http')

const PAGE = path.join(__dirname, 'suivi.html')

function json (res, objet) {
  res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' })
  res.end(JSON.stringify(objet))
}

function lignes (fichier, depuis) {
  let texte = ''
  try { texte = fs.readFileSync(fichier, 'utf8') } catch (e) { return { total: 0, lignes: [] } }
  const toutes = texte.split('\n').filter(Boolean)
  const liste = []
  for (const l of toutes.slice(depuis)) { try { liste.push(JSON.parse(l)) } catch (e) {} }
  return { total: toutes.length, lignes: liste }
}

function demarrer (dossier, port, journal = console.log) {
  const serveur = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://x')
    if (url.pathname === '/api/etat') {
      const joueurs = []
      let fichiers = []
      try { fichiers = fs.readdirSync(dossier) } catch (e) {}
      for (const f of fichiers) {
        if (!f.endsWith('.json')) continue
        try { joueurs.push(JSON.parse(fs.readFileSync(path.join(dossier, f), 'utf8'))) } catch (e) {}
      }
      return json(res, { partie: path.basename(dossier), maintenant: Date.now(), joueurs })
    }
    if (url.pathname === '/api/journal') {
      const nom = url.searchParams.get('nom') || ''
      if (!/^\w{1,32}$/.test(nom)) { res.writeHead(400); return res.end() }
      return json(res, lignes(path.join(dossier, nom + '.jsonl'), Math.max(0, +url.searchParams.get('depuis') || 0)))
    }
    if (url.pathname === '/') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' })
      return res.end(fs.readFileSync(PAGE))
    }
    res.writeHead(404)
    res.end()
  })
  serveur.on('error', e => journal('page de suivi indisponible (' + (e.code === 'EADDRINUSE' ? 'port ' + port + ' déjà pris' : e.message) + ')'))
  // 127.0.0.1 seulement : la page n'est visible que depuis ce PC
  serveur.listen(port, '127.0.0.1', () => journal('>>> Suivi des joueurs : http://127.0.0.1:' + port))
  return serveur
}

if (require.main === module) {
  const resultats = path.join(__dirname, '..', 'resultats')
  let dossier = process.argv[2]
  if (!dossier) {
    const parties = fs.existsSync(resultats) ? fs.readdirSync(resultats).filter(f => f.startsWith('reflexions-')).sort() : []
    if (!parties.length) { console.error('Aucune partie enregistrée dans ' + resultats); process.exit(1) }
    dossier = path.join(resultats, parties[parties.length - 1])
  }
  console.log('Partie : ' + dossier)
  demarrer(path.resolve(dossier), 8765)
}

module.exports = { demarrer }
