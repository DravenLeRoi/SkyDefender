"""Assemble wiki/*.md en une seule page : site/index.html (bandeau de navigation à gauche).
Le design « Carte du Maraudeur » (style, décor, traces de pas) est dans tools/wiki_maraudeur.py.

Les textes se modifient dans wiki/, puis : python tools/wiki_page.py
"""
import html
import re
import shutil
from pathlib import Path

import wiki_maraudeur as design

ROOT = Path(__file__).resolve().parent.parent
WIKI, SITE = ROOT / 'wiki', ROOT / 'site'
GROUPS = [
    ('', [('Home', 'SkyDefender')]),
    ('Règles', [('Les-camps', 'Les camps'), ('Deroule', "Déroulé d'une partie"), ('Le-drapeau', 'Le drapeau'),
                ('Le-chateau', 'Le château')]),
    ('Particularités', [('La-survie', 'La survie'), ('Les-sorts', 'Les sorts'), ('Les-tresors', 'Les trésors'),
                        ('Les-reliques', 'Les Reliques de la Mort'), ('La-carte', 'La carte')]),
    ('', [('FAQ', 'Questions fréquentes')]),
]
PAGES = [p for _, g in GROUPS for p in g]


def inline(s):
    tags = []

    def keep(m):
        tags.append(m.group(0))
        return f'\0{len(tags) - 1}\0'

    s = re.sub(r'<img [^>]*>', keep, s)
    s = html.escape(s, quote=False)
    s = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img src="\2" alt="\1">', s)
    s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="#\2">\1</a>', s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
    s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
    s = s.replace('\\_', '_')
    return re.sub('\0(\\d+)\0', lambda m: tags[int(m.group(1))], s)


def convert(text):
    out = []
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = block.split('\n')
        first = lines[0]
        if m := re.match(r'(#{2,3}) (.*)', first):
            n = len(m.group(1)) + 1
            out.append(f'<h{n}>{inline(m.group(2))}</h{n}>')
            if lines[1:]:
                out.append(convert('\n'.join(lines[1:])))
        elif first.startswith('|'):
            rows = [[inline(c.strip()) for c in re.split(r'(?<!\\)\|', ln.strip().strip('|'))] for ln in lines]
            head, body = rows[0], rows[2:]
            t = '<div class="table"><table><thead><tr>' + ''.join(f'<th scope="col">{c}</th>' for c in head)
            t += '</tr></thead><tbody>' + ''.join(
                '<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in body)
            out.append(t + '</tbody></table></div>')
        elif re.match(r'- ', first):
            out.append('<ul>' + ''.join(f'<li>{inline(ln[2:])}</li>' for ln in lines) + '</ul>')
        elif re.match(r'\d+\. ', first):
            out.append('<ol>' + ''.join('<li>' + inline(re.sub(r'^\d+\. ', '', ln)) + '</li>' for ln in lines) + '</ol>')
        else:
            out.append('<p>' + '<br>'.join(inline(ln) for ln in lines) + '</p>')
    return '\n'.join(out)


def split_home(text):
    """L'accueil de la page unique n'a pas besoin du tableau des pages : le bandeau le remplace."""
    return re.sub(r'## Les pages\n.*?(?=\n## )', '', text, flags=re.S)


def build():
    nav, body = [], []
    for title, group in GROUPS:
        nav.append((f'<p>{title}</p>' if title else '')
                   + '<ul>' + ''.join(f'<li><a href="#{k}">{"Accueil" if k == "Home" else html.escape(t)}</a></li>'
                                      for k, t in group) + '</ul>')
    for key, title in PAGES:
        text = (WIKI / f'{key}.md').read_text(encoding='utf8')
        if key == 'Home':
            text = split_home(text)
        content = convert(text)
        # pas de niveau de titre sauté sous le titre de la partie
        if key == 'Home':
            content = content.replace('<h3>', '<h2 class="sub">').replace('</h3>', '</h2>')
        elif '<h4>' in content.split('<h3>')[0]:
            content = content.replace('<h4>', '<h3 class="item">').replace('</h4>', '</h3>')
        if key == 'Deroule':
            content = CLOCK + content
        tag = 'h1' if key == 'Home' else 'h2'
        body.append(f'<section id="{key}" aria-labelledby="t-{key}"><{tag} id="t-{key}">{html.escape(title)}</{tag}>\n'
                    f'{content}</section>')
    foot = inline((WIKI / '_Footer.md').read_text(encoding='utf8').strip())
    page = TEMPLATE.replace('@NAV@', '\n'.join(nav)).replace('@BODY@', '\n'.join(body)).replace('@FOOT@', foot)
    page = page.replace('@FONTS@', design.FONTS).replace('@CSS@', design.CSS).replace('@JS@', design.EXTRA)
    head, rest = page.split('<main>', 1)
    main, tail = rest.split('</main>', 1)
    page = head + '<main>' + design.decorate(main + '</main>') + tail

    ids = set(re.findall(r'id="([^"]+)"', page))
    for a in re.findall(r'href="#([^"]+)"', page):
        assert a in ids, f'lien sans cible : {a}'
    (SITE / 'images').mkdir(parents=True, exist_ok=True)
    for i in set(re.findall(r'images/[\w.]+', page)):
        shutil.copy(WIKI / i, SITE / i)
    (SITE / 'index.html').write_text(page, encoding='utf8', newline='\n')
    print('site/index.html :', len(PAGES), 'parties')


CLOCK = '''<div class="clock"><div class="map"><img src="images/carte.jpg" width="512" height="512" alt="Carte vue de dessus">
<svg viewBox="-512 -512 1024 1024" aria-hidden="true"><path id="fog" fill="#3a4257" fill-opacity=".82" fill-rule="evenodd"/><circle id="ring" fill="none" stroke="#14233f" stroke-width="7"/><circle id="shield" r="136" fill="#4a90e8" fill-opacity=".35" stroke="#164f9c" stroke-width="7"/></svg></div>
<div class="panel"><output id="time" for="min">0 min</output><p id="phase" aria-live="polite"></p>
<input id="min" type="range" min="0" max="5" value="0" aria-label="Étape de la partie">
<div class="marks"><button type="button" data-m="0">Départ</button><button type="button" data-m="2">PvP</button><button type="button" data-m="3">Brouillard</button><button type="button" data-m="5">Deathmatch</button></div>
<p class="hint">Faites glisser pour voir la partie avancer. Les minutes (X) et les rayons sont réglés par l'hôte : la carte est indicative.</p></div></div>
'''

TEMPLATE = '''<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Wiki SkyDefender</title>
<meta name="description" content="Les règles et les particularités de SkyDefender, mode de jeu Minecraft en event.">
<meta name="robots" content="noindex">
<link rel="icon" href="images/lumos.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="@FONTS@" rel="stylesheet">
<style>@CSS@</style>
</head>
<body>
<button id="menu" type="button" aria-expanded="false" aria-controls="nav">☰ Sommaire</button>
<aside id="nav"><a class="name" href="#Home">SkyDefender</a><nav aria-label="Sommaire">
@NAV@
</nav></aside>
<main>
@BODY@
<footer>@FOOT@</footer>
</main>
<script>
const $ = id => document.getElementById(id);
// Bandeau : partie en cours de lecture
const links = [...document.querySelectorAll("#nav li a")];
const parts = links.map(a => $(a.hash.slice(1)));
function spy() {
 let k = 0;
 parts.forEach((s, i) => { if (s.getBoundingClientRect().top <= innerHeight * .3) k = i; });
 if (innerHeight + scrollY >= document.documentElement.scrollHeight - 4) k = parts.length - 1;
 links.forEach((a, i) => i === k ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"));
}
addEventListener("scroll", spy, {passive: true});
addEventListener("resize", spy);
spy();
// Menu mobile
function toggle(open) { $("nav").classList.toggle("open", open); $("menu").setAttribute("aria-expanded", open); }
$("menu").addEventListener("click", () => toggle(!$("nav").classList.contains("open")));
$("nav").addEventListener("click", e => { if (e.target.closest("a")) toggle(false); });
document.querySelector("main").addEventListener("click", () => toggle(false));
addEventListener("keydown", e => { if (e.key === "Escape" && $("nav").classList.contains("open")) { toggle(false); $("menu").focus(); } });
// Carte de la partie
const PHASES = [
 ["Départ", "Préparation : pas de PvP. Le bouclier ferme le château aux attaquants, les défenseurs peuvent cacher le drapeau.", 500],
 ["PvP − 1 min", "Le bouclier se fissure : plus qu'une minute avant le PvP.", 500],
 ["X min : PvP", "PvP activé : tout le monde est soigné, le bouclier éclate et le drapeau ne bouge plus.", 500],
 ["X min : brouillard", "Le brouillard avance vers le château, à X bloc par seconde.", 330],
 ["Rayon final", "Le brouillard s'arrête à son rayon final. Le deathmatch approche.", 160],
 ["X min : deathmatch", "Deathmatch : une mort élimine, le drapeau est révélé, et il faut être sur l'île pour ne pas perdre de vie.", 160]
];
function draw() {
 const m = +$("min").value, r = PHASES[m][2];
 $("time").textContent = PHASES[m][0];
 const t = PHASES[m][1];
 if ($("phase").textContent !== t) $("phase").textContent = t;
 $("fog").setAttribute("d", `M-512-512H512V512H-512ZM${-r} 0a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`);
 $("ring").setAttribute("r", r);
 $("shield").style.display = m < 2 ? "" : "none";
 document.querySelectorAll(".marks button").forEach(b => b.setAttribute("aria-pressed", +b.dataset.m === m));
}
$("min").addEventListener("input", draw);
document.querySelectorAll(".marks button").forEach(b => b.addEventListener("click", () => { $("min").value = b.dataset.m; draw(); }));
draw();
@JS@</script>
</body>
</html>
'''

if __name__ == '__main__':
    build()
