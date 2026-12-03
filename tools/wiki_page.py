"""Assemble wiki/*.md en une seule page : site/index.html (bandeau de navigation à gauche).

Les textes se modifient dans wiki/, puis : python tools/wiki_page.py
"""
import html
import re
import shutil
from pathlib import Path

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
<link href="https://fonts.googleapis.com/css2?family=Grenze+Gotisch:wght@500;700&family=Grenze:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{--night:#1b2850;--ink:#14233f;--sky:#dbeaf8;--line:#a8c2de;--parch:#ead7a6;--red:#9c2413;--blue:#164f9c}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:1.5rem}
body{margin:0;background:var(--sky);color:var(--ink);font:400 1.2rem/1.5 Grenze,Georgia,serif}
aside{position:fixed;inset:0 auto 0 0;width:270px;background:var(--night);color:#e9f0ff;padding:2rem 1.2rem;overflow-y:auto}
aside .name{font:700 2.1rem/1 "Grenze Gotisch",Georgia,serif;display:block;padding:0 .8rem;margin-bottom:1.6rem;color:inherit;text-decoration:none}
aside p{margin:1.5rem 0 .3rem;padding:0 .8rem;color:var(--parch);font-weight:600}
aside ul{list-style:none;margin:0;padding:0}
aside li a{display:block;padding:.4rem .8rem;color:inherit;text-decoration:none}
aside li a:hover{background:#2a3b70}
aside li a[aria-current]{background:var(--parch);color:var(--ink);font-weight:600}
#menu{display:none}
main{margin-left:270px;padding:0 clamp(1.25rem,5vw,4.5rem)}
main>section,main>footer{max-width:880px}
section{padding:3.2rem 0;border-bottom:2px solid var(--line)}
h1,h2,h3,h4{font-family:"Grenze Gotisch",Georgia,serif;line-height:1.1;text-wrap:balance;font-weight:700}
h1{font-size:clamp(3.2rem,8vw,5.5rem);font-weight:500;margin:0 0 1.2rem}
h2{font-size:clamp(2.2rem,5vw,3.1rem);margin:0 0 1.2rem}
h3,h2.sub{font-size:1.75rem;margin:2.2rem 0 .6rem}
h4,h3.item{font-size:1.55rem;margin:2rem 0 .6rem;display:flex;align-items:center;gap:1rem}
p,li{max-width:68ch}p{margin:0 0 1rem}li{margin-bottom:.35rem}
ul,ol{margin:0 0 1rem;padding-left:1.3em}
section img{max-width:100%;height:auto}
#Home>p:first-of-type{max-width:none}#Home>p img{display:block;width:100%}
td img{image-rendering:pixelated;display:block;max-width:none!important}
h4 img,h3 img{height:60px!important}
a{color:var(--blue);text-underline-offset:.18em}
:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
aside :focus-visible{outline-color:var(--parch)}
code{font-family:inherit;font-weight:600}
.table{overflow-x:auto;margin:0 0 1.2rem}
table{border-collapse:collapse;width:100%;line-height:1.35}
th,td{text-align:left;padding:.55rem .9rem .55rem 0;border-bottom:1px solid var(--line);vertical-align:top}
#Les-sorts td{vertical-align:middle}
#La-carte>p:first-of-type img{display:block;width:100%;max-width:512px}
.clock{display:grid;grid-template-columns:minmax(0,340px) 1fr;gap:2rem;align-items:center;background:var(--parch);padding:1.5rem;margin-bottom:2rem}
.map{position:relative;aspect-ratio:1;border-radius:50%;overflow:hidden}
.map img,.map svg{position:absolute;inset:0;width:100%;height:100%}
#time{font:500 2.4rem/1.1 "Grenze Gotisch",Georgia,serif;display:block;margin-bottom:.5rem}
#phase{min-height:6em}
input[type=range]{width:100%;height:2rem;margin:0;accent-color:var(--red);cursor:pointer}
.marks{display:flex;flex-wrap:wrap;gap:.4rem;margin:.3rem 0 .8rem}
.marks button{font:600 1.05rem Grenze,serif;color:var(--ink);background:none;border:2px solid var(--ink);padding:.3rem .75rem;cursor:pointer}
.marks button[aria-pressed=true]{background:var(--ink);color:var(--parch)}
.hint{font-size:1.02rem;margin:0}
footer{padding:2rem 0 3rem;font-size:1.02rem}
@media(max-width:900px){
 html{scroll-padding-top:4.6rem}
 #menu{display:block;position:fixed;inset:0 0 auto 0;z-index:3;font:600 1.2rem Grenze,serif;background:var(--night);color:#e9f0ff;border:0;padding:.9rem 1.25rem;text-align:left;cursor:pointer}
 aside{inset:3.4rem auto 0 0;z-index:2;width:min(300px,86vw);padding-top:1.2rem;visibility:hidden;transform:translateX(-100%);transition:transform .2s,visibility .2s}
 aside.open{visibility:visible;transform:none}
 aside .name{display:none}
 main{margin-left:0;padding-top:3.4rem}
 section{padding:2.4rem 0}
 #Les-tresors th,#Les-tresors td{padding-right:.5rem}
 #Les-tresors td img{width:28px}
 #Les-tresors table{font-size:1.05rem}
 .clock{grid-template-columns:minmax(0,1fr);margin-inline:-1.25rem;padding:1.5rem 1.25rem}
 #Les-sorts .table:last-of-type thead{display:none}
 #Les-sorts .table:last-of-type tr{display:grid;grid-template-columns:46px 1fr;column-gap:.7rem;padding:.6rem 0;border-bottom:1px solid var(--line)}
 #Les-sorts .table:last-of-type td{border:0;padding:0;align-self:start}
 #Les-sorts .table:last-of-type td:first-child{grid-row:1/3}
 #Les-sorts .table:last-of-type td:nth-child(3){grid-column:2;grid-row:2}
}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}aside{transition:none!important}}
@media print{aside,#menu,.clock{display:none}main{margin:0}}
</style>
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
</script>
</body>
</html>
'''

if __name__ == '__main__':
    build()
