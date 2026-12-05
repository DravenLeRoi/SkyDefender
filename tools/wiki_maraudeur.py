"""Design « Carte du Maraudeur » du wiki : feuille de style, décor du HTML et script des traces de pas.

Utilisé par tools/wiki_page.py. La texture des taches (wiki/images/taches.png) se refait avec tools/wiki_texture.py.
"""
import re

FONTS = ('https://fonts.googleapis.com/css2?family=IM+Fell+English:ital@0;1&family=IM+Fell+English+SC'
         '&family=Cormorant+Garamond:wght@500;700&display=swap')


def uri(svg):
    s = svg.replace('"', "'").replace('%', '%25').replace('#', '%23').replace('<', '%3C').replace('>', '%3E')
    return f'url("data:image/svg+xml,{s}")'


INK, RED = '#3a2614', '#8a2314'
# grain fin du papier
GRAIN = uri("<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'><filter id='g'>"
            "<feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/>"
            "<feColorMatrix values='0 0 0 0 .32 0 0 0 0 .2 0 0 0 0 .07 0 0 0 .5 -.06'/></filter>"
            "<rect width='100%' height='100%' filter='url(#g)'/></svg>")
# taches et marbrures : image raccordable (tools/wiki_texture.py), un filtre SVG faisait des coutures carrées
MOTTLE = MOTTLE2 = 'url("images/taches.png")'


def foot(x, y):
    return (f"<ellipse cx='{x + 4}' cy='{y}' rx='5' ry='2.6'/><ellipse cx='{x - 4}' cy='{y}' rx='2.6' ry='2.2'/>"
            f"<circle cx='{x + 10.2}' cy='{y - 2}' r='1.1'/><circle cx='{x + 10.8}' cy='{y}' r='1.1'/>"
            f"<circle cx='{x + 10.2}' cy='{y + 2}' r='1.1'/>")


FOOT = uri(f"<svg xmlns='http://www.w3.org/2000/svg' width='18' height='10'><g fill='{INK}'>{foot(6, 5)}</g></svg>")
STEP = uri(f"<svg xmlns='http://www.w3.org/2000/svg' width='18' height='10'><g fill='{RED}'>{foot(6, 5)}</g></svg>")
ORNAMENT = uri(f"<svg xmlns='http://www.w3.org/2000/svg' width='320' height='14'>"
               f"<path d='M0 7H138M182 7H320' stroke='{INK}' stroke-width='1.4'/>"
               f"<path d='M160 1l6 6-6 6-6-6z' fill='{RED}'/><circle cx='145' cy='7' r='2' fill='{INK}'/>"
               f"<circle cx='175' cy='7' r='2' fill='{INK}'/></svg>")
COMPASS = uri(f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='-64 -64 128 128'>"
              f"<g fill='none' stroke='{INK}'><circle r='44' stroke-width='1.3'/><circle r='39' stroke-width='.7' stroke-dasharray='2 3'/>"
              f"<path d='M-31-31L31 31M31-31L-31 31' stroke-width='.6'/></g>"
              f"<g fill='{INK}'><path d='M0 40L6 6 0 0-6 6z' fill-opacity='.55'/><path d='M40 0L6 6 0 0 6-6z' fill-opacity='.55'/>"
              f"<path d='M-40 0L-6 6 0 0-6-6z' fill-opacity='.55'/><path d='M0-40L6-6 0 0z'/></g>"
              f"<path d='M0-40L-6-6 0 0z' fill='{RED}'/>"
              f"<text y='-49' text-anchor='middle' font-family='Georgia,serif' font-size='13' fill='{RED}'>N</text>"
              f"<g font-family='Georgia,serif' font-size='10' fill='{INK}' text-anchor='middle'>"
              f"<text y='59'>S</text><text x='54' y='4'>E</text><text x='-54' y='4'>O</text></g></svg>")


def fold(axis, at):
    return (f'linear-gradient({axis},transparent calc({at} - 3px),rgba(80,48,18,.2) calc({at} - 1px),'
            f'rgba(255,248,226,.45) calc({at} + 1px),transparent calc({at} + 4px))')


FOLDS = ','.join([fold('90deg', '33.33%'), fold('90deg', '66.66%'), fold('180deg', '50%')])

# taches propres à chaque zone : cercle de tasse, pâtés d'encre, auréole
STAINS = [
    'radial-gradient(circle at 90% 12%,transparent 0 44px,rgba(125,75,25,.22) 45px 48px,rgba(125,75,25,.07) 49px 55px,transparent 57px),'
    'radial-gradient(circle at 5% 93%,rgba(35,20,8,.6) 0 7px,transparent 8px),radial-gradient(circle at 6.8% 89.5%,rgba(35,20,8,.5) 0 3px,transparent 4px),'
    'radial-gradient(circle at 3.6% 96%,rgba(35,20,8,.45) 0 2px,transparent 3px),radial-gradient(ellipse 35% 28% at 18% 22%,rgba(150,100,40,.15),transparent 70%)',
    'radial-gradient(ellipse 30% 22% at 80% 78%,rgba(120,70,25,.2),transparent 70%),'
    'radial-gradient(circle at 96% 55%,rgba(35,20,8,.5) 0 5px,transparent 6px),radial-gradient(circle at 94.6% 58%,rgba(35,20,8,.4) 0 2px,transparent 3px),'
    'radial-gradient(circle at 8% 10%,transparent 0 30px,rgba(125,75,25,.18) 31px 33px,transparent 36px)',
    'radial-gradient(circle at 12% 70%,transparent 0 52px,rgba(125,75,25,.16) 53px 57px,rgba(125,75,25,.05) 58px 64px,transparent 66px),'
    'radial-gradient(circle at 70% 6%,rgba(35,20,8,.55) 0 4px,transparent 5px),radial-gradient(circle at 72% 9%,rgba(35,20,8,.4) 0 1.5px,transparent 2.5px),'
    'radial-gradient(ellipse 40% 30% at 85% 35%,rgba(150,100,40,.13),transparent 70%)',
]

CSS = r'''
/* Carte du Maraudeur : parchemin plié en volets, chaque partie est une salle cernée d'un double trait d'encre,
   titrée sur une banderole ; traces de pas entre les salles */
:root{--parch:#efdfb6;--parch2:#e4cc98;--table:#d6bb85;--ink:#3a2614;--ink2:#6b4a2b;--red:#8a2314;--line:#a3835a;
 --fell:"IM Fell English",Georgia,serif;--fellsc:"IM Fell English SC",Georgia,serif;--body:"Cormorant Garamond",Georgia,serif}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:2.5rem}
body{margin:0;color:var(--ink);font:500 1.22rem/1.55 var(--body);
 background:@GRAIN@,@MOTTLE@,@FOLDS@,radial-gradient(ellipse at 50% 40%,transparent 45%,rgba(90,55,20,.42) 100%),var(--table);
 background-size:220px,768px,100% 100%,100% 100%;background-attachment:fixed}
::selection{background:rgba(138,35,20,.25)}
h1,h2,h3{font-weight:400;line-height:1.1;text-wrap:balance;color:var(--ink)}
a{color:var(--red);text-decoration-style:dotted;text-underline-offset:.2em}
strong{font-weight:700;color:#24170b}
code{font:inherit;font-weight:700}
p,li{max-width:68ch}p{margin:0 0 1rem}li{margin-bottom:.35rem}
ul,ol{margin:0 0 1rem;padding-left:1.3em}
li::marker{color:var(--red)}
:focus-visible{outline:2px solid var(--red);outline-offset:2px}

/* les salles */
main section{position:relative;isolation:isolate;margin:3.4rem 0;padding:0 clamp(1.1rem,4vw,3.2rem) 2.4rem;
 background:@GRAIN@,@MOTTLE2@,radial-gradient(ellipse at 50% 45%,transparent 50%,rgba(110,68,22,.3) 100%),var(--parch);
 background-size:220px,768px,100% 100%;background-position:0 0,var(--tp,0 0),0 0;
 border:2px solid var(--ink2);outline:1px solid var(--ink2);outline-offset:-9px;
 box-shadow:inset 0 0 0 9px rgba(255,248,226,.25),0 1px 0 rgba(255,248,226,.5),0 18px 30px -14px rgba(60,35,10,.55)}
main section::before{content:"";position:absolute;inset:0;z-index:-1;pointer-events:none;mix-blend-mode:multiply;background:var(--stains)}
main section:nth-of-type(3n+1){--stains:@S0@;--tp:-90px -310px}
main section:nth-of-type(3n+2){--stains:@S1@;--tp:-400px -120px}
main section:nth-of-type(3n){--stains:@S2@;--tp:-230px -560px}

/* traces de pas qui se promènent entre les salles, avec le nom de leur propriétaire (script en bas) */
.trail{position:absolute;left:6%;right:6%;bottom:-2.9rem;height:28px;pointer-events:none;z-index:1}
.pas{position:absolute;width:18px;height:10px;background:@FOOT@ center/contain no-repeat;animation:pas 4.2s linear forwards}
.pas.back{transform:scaleX(-1)}
@keyframes pas{0%{opacity:0}6%{opacity:.8}50%{opacity:.7}100%{opacity:0}}
.trail .nom{position:absolute;top:-1.35rem;white-space:nowrap;font:italic 400 .95rem/1.3 var(--fell);color:var(--ink);
 padding:0 .45rem;background:var(--parch);border:1px solid var(--ink2);transition:left .6s linear}
.trail.fixe .pas{animation:none;opacity:.7}

/* notes des Maraudeurs dans la marge */
.note{float:right;clear:right;max-width:15rem;margin:.2rem 0 1rem 1.5rem;padding:.2rem 0 .2rem .9rem;transform:rotate(2deg);
 font:italic 400 1.02rem/1.3 var(--fell);color:var(--red);border-left:1.5px solid var(--red)}
.note b{font-weight:400;font-family:var(--fellsc)}
.table,.clock{clear:both}

/* banderole de titre, à cheval sur le mur du haut */
main section>h2:first-child{width:fit-content;max-width:100%;margin:0 auto .5rem;transform:translateY(-50%);
 padding:.45rem 2.6rem .4rem;text-align:center;font:400 clamp(1.7rem,4vw,2.4rem)/1.1 var(--fellsc);letter-spacing:.03em;
 background:@GRAIN@,linear-gradient(#f6ebcc,#ead6a6);background-size:220px,100% 100%;
 border-block:2px solid var(--ink2);filter:drop-shadow(0 3px 2px rgba(60,35,10,.3));
 clip-path:polygon(0 0,100% 0,calc(100% - 1.1rem) 50%,100% 100%,0 100%,1.1rem 50%)}
h3,h2.sub{font:italic 400 1.6rem/1.15 var(--fell);margin:2.1rem 0 .6rem;display:flex;align-items:center;gap:.6rem}
h3::before,h2.sub::before{content:"";width:.34em;height:.34em;flex:none;transform:rotate(45deg);background:var(--red)}
h3.item{gap:1rem}h3.item::before{display:none}
h3.item img{height:60px;width:auto;filter:sepia(.35) drop-shadow(1px 2px 0 rgba(58,38,20,.25))}

/* couverture */
#Home{padding-top:2.6rem}
.cover{text-align:center;margin-bottom:1.8rem}
.cover .by{font:italic 400 1.25rem/1.35 var(--fell);margin:0 auto .5rem;max-width:34ch;color:var(--ink2)}
#t-Home{font:400 clamp(3.4rem,10vw,6.4rem)/1 var(--fellsc);margin:0;letter-spacing:.03em;text-shadow:1px 1px 0 rgba(255,248,226,.6)}
.cover .tag{font:400 1.05rem var(--fellsc);letter-spacing:.22em;margin:.7rem auto 0;color:var(--red)}
.cover::after,footer::before{content:"";display:block;width:min(320px,80%);height:14px;margin:1.3rem auto 0;background:@ORNAMENT@ center/contain no-repeat}
#Home>p:first-of-type{max-width:none}

/* séparation des grandes zones */
.zone{display:flex;align-items:center;gap:1.1rem;margin:5rem 0 -1rem;font:400 clamp(1.5rem,4vw,2.2rem)/1 var(--fellsc);letter-spacing:.3em;color:var(--red);text-shadow:1px 1px 0 rgba(255,248,226,.5);max-width:none}
.zone::before,.zone::after{content:"";flex:1;height:5px;border-block:1.5px solid var(--ink2)}

/* images */
section img{max-width:100%;height:auto}
#Home>p:first-of-type img,#La-carte>p:first-of-type img{display:block;width:100%;filter:sepia(.6) contrast(1.06) brightness(.97);border:1.5px solid var(--ink2);padding:7px;background:var(--parch2);box-shadow:0 0 0 4px var(--parch),0 0 0 5px var(--ink2)}
#La-carte>p:first-of-type img{max-width:512px;margin-inline:auto}
td img{image-rendering:pixelated;display:block;max-width:none;mix-blend-mode:multiply}

/* tableaux */
.table{overflow-x:auto;margin:0 0 1.3rem}
table{border-collapse:collapse;width:100%;line-height:1.4}
th,td{text-align:left;vertical-align:top;padding:.5rem .9rem .5rem 0;border-bottom:1px dashed var(--line)}
th{font:400 1.12rem var(--fellsc);border-bottom:1.5px solid var(--ink2)}
#Les-sorts td{vertical-align:middle}

/* déroulé interactif */
.clock{display:grid;grid-template-columns:minmax(0,320px) minmax(0,1fr);gap:2rem;align-items:center;padding:1.5rem;margin:8px 8px 2.4rem;
 background:rgba(255,248,226,.35);border:1.5px solid var(--ink2);outline:1px solid var(--ink2);outline-offset:4px}
.panel{min-width:0}
.map{position:relative;aspect-ratio:1;border-radius:50%;overflow:hidden;max-width:100%;filter:sepia(.45);box-shadow:0 0 0 2px var(--ink2),0 0 0 6px var(--parch),0 0 0 7px var(--ink2)}
.map img,.map svg{position:absolute;inset:0;width:100%;height:100%}
#fog{fill:#3a2614;fill-opacity:.6}#ring{stroke:#8a2314}#shield{fill:#d9b25e;fill-opacity:.4;stroke:#3a2614;stroke-dasharray:18 12}
#time{display:block;margin-bottom:.5rem;font:400 2.3rem/1.1 var(--fellsc)}
#phase{min-height:6em}
input[type=range]{width:100%;height:2rem;margin:0;cursor:pointer;accent-color:var(--red)}
.marks{display:flex;flex-wrap:wrap;gap:.4rem;margin:.3rem 0 .8rem}
.marks button{cursor:pointer;background:none;border:1.5px solid var(--ink);color:var(--ink);padding:.3rem .8rem;font:400 1.05rem var(--fellsc)}
.marks button[aria-pressed=true]{background:var(--ink);color:var(--parch)}
.hint{margin:0;font-style:italic;font-size:1.05rem}

/* sommaire : volet de parchemin avec la rose des vents */
#menu{display:none}
aside{color:var(--ink);background:@GRAIN@,@MOTTLE2@,linear-gradient(90deg,transparent 80%,rgba(90,55,20,.22)),var(--parch2);background-size:220px,768px,100% 100%;
 border-right:2px solid var(--ink2);box-shadow:inset -6px 0 0 -4px rgba(255,248,226,.5),6px 0 22px rgba(60,35,10,.3)}
aside .name{display:block;text-decoration:none;color:inherit;font:400 2.1rem/1 var(--fellsc);padding:0 .8rem .3rem}
aside .name::after{content:"La carte du château";display:block;font:italic 400 1rem var(--fell);color:var(--red);margin-top:.4rem;letter-spacing:0}
aside p{margin:1.5rem 0 .35rem;padding:0 .8rem;font:italic 400 1.15rem var(--fell);color:var(--red)}
aside ul{list-style:none;margin:0;padding:0}
aside li{margin:0}
aside li a{display:block;text-decoration:none;color:inherit;padding:.3rem .8rem .3rem 2rem;position:relative}
aside li a:hover{text-decoration:underline dashed;text-underline-offset:.2em}
aside li a[aria-current]{color:var(--red);font-weight:700}
aside li a[aria-current]::before{content:"";position:absolute;left:.55rem;top:50%;width:18px;height:10px;transform:translateY(-50%) rotate(-8deg);background:@STEP@ center/contain no-repeat}
nav::after{content:"Je jure solennellement que mes intentions sont mauvaises.";display:block;margin:2rem .8rem 0;padding-top:120px;
 font:italic 400 1rem/1.35 var(--fell);color:var(--ink2);text-align:center;background:@COMPASS@ top center/108px no-repeat}
footer{padding:1rem 0 3rem;font-size:1.05rem;font-style:italic;text-align:center}
footer::before{margin:0 auto 1rem}
.mefait{display:block;margin:.8rem auto 0;font:400 1.3rem var(--fellsc);color:var(--red);letter-spacing:.05em;background:none;border:0;cursor:pointer;text-decoration:underline dotted;text-underline-offset:.25em}
/* « Méfait accompli » : l'encre s'efface jusqu'au serment */
main>section>*,main>.zone,.trail{transition:opacity 1.6s ease}
body.efface main>section>*,body.efface main>.zone,body.efface .trail{opacity:0;pointer-events:none}
#jure{position:fixed;left:50%;top:45%;transform:translate(-50%,-50%);z-index:40;width:min(30rem,88vw);padding:1.1rem 1.5rem;cursor:pointer;
 font:italic 400 1.35rem/1.35 var(--fell);color:var(--ink);background:var(--parch);border:1.5px solid var(--ink2);outline:1px solid var(--ink2);outline-offset:-6px;box-shadow:0 10px 30px rgba(60,35,10,.35)}
@media(prefers-reduced-motion:reduce){main>section>*,main>.zone,.trail{transition:none}}

@media(min-width:901px){
 aside{position:fixed;inset:0 auto 0 0;width:280px;padding:2.2rem 1rem;overflow-y:auto}
 main{margin-left:280px;padding:1rem clamp(1.5rem,5vw,4.5rem) 0}
 main>section,main>footer,main>.zone{max-width:900px}
}
@media(max-width:900px){
 html{scroll-padding-top:4.6rem}
 #menu{display:block;position:fixed;inset:0 0 auto 0;z-index:30;border:0;border-bottom:2px solid var(--ink2);padding:.9rem 1.25rem;text-align:left;cursor:pointer;background:var(--ink);color:var(--parch);font:400 1.2rem var(--fellsc)}
 aside{position:fixed;inset:3.4rem auto 0 0;z-index:29;width:min(300px,86vw);padding:1.2rem .6rem;overflow-y:auto;visibility:hidden;transform:translateX(-100%);transition:transform .2s,visibility .2s}
 aside.open{visibility:visible;transform:none}
 aside .name{display:none}
 main{padding:3.4rem max(16px,env(safe-area-inset-right,0px)) 0 max(16px,env(safe-area-inset-left,0px))}
 main section{margin:3rem 0;padding-inline:1.1rem;outline-offset:-6px}
 main section>h2:first-child{padding-inline:1.9rem}
 .note{float:none;max-width:none;margin:0 0 1.2rem;transform:rotate(-.6deg)}
 .clock{grid-template-columns:minmax(0,1fr);padding:1rem}
 .zone{letter-spacing:.18em;margin-top:4rem}
}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}aside{transition:none!important}}
@media print{aside,#menu,.clock,.trail,.mefait,#jure{display:none}main{margin:0}body{background:none}}
'''

for k, v in {'@GRAIN@': GRAIN, '@MOTTLE2@': MOTTLE2, '@MOTTLE@': MOTTLE, '@FOLDS@': FOLDS, '@FOOT@': FOOT,
             '@STEP@': STEP, '@ORNAMENT@': ORNAMENT, '@COMPASS@': COMPASS,
             '@S0@': STAINS[0], '@S1@': STAINS[1], '@S2@': STAINS[2]}.items():
    CSS = CSS.replace(k, v)

# notes des Maraudeurs, fidèles aux règles du wiki
NOTES = {
    'Les-camps': ('M. Queudver', "conseille aux attaquants de ne jamais tourner le dos à un allié : un seul gagnera."),
    'Deroule': ('M. Patmol', "déconseille de s'attarder dans le brouillard."),
    'Le-drapeau': ('M. Cornedrue', "rappelle qu'entourer le drapeau de lave ne suffit pas : il faut toucher le preneur."),
    'Le-chateau': ('M. Lunard', "signale qu'aucun balai n'est autorisé. Il faudra construire."),
    'La-survie': ('M. Patmol', "rappelle que la vie ne remonte jamais toute seule."),
    'Les-sorts': ('M. Lunard', "précise qu'ici, Avada Kedavra ne tue pas d'un coup."),
    'Les-tresors': ('M. Queudver', "conseille de se méfier de ceux qui vous suivent dans la cheminée."),
    'Les-reliques': ('M. Cornedrue', "rappelle que la Pierre de Résurrection ne ressuscite pas son porteur."),
    'La-carte': ('M. Patmol', "regrette que la carte n'affiche ni le drapeau ni les reliques."),
    'FAQ': ('Messieurs les Maraudeurs', "déclinent toute responsabilité en cas de drapeau perdu."),
}


def decorate(body):
    """Couverture, intitulés des zones, notes dans la marge et bouton « Méfait accompli »."""
    # couverture et séparateurs de zones
    body = body.replace('<h1 id="t-Home">SkyDefender</h1>',
                        '<header class="cover"><p class="by">Messieurs DravenLeRoi et FFManchot présentent</p>'
                        '<h1 id="t-Home">SkyDefender</h1><p class="tag">Règles et secrets du château</p></header>')
    for sid, name in [('Les-camps', 'Règles'), ('La-survie', 'Particularités'), ('FAQ', 'Questions')]:
        body = body.replace(f'<section id="{sid}"', f'<p class="zone" aria-hidden="true">{name}</p>\n<section id="{sid}"', 1)

    # notes des Maraudeurs, sous le titre de chaque partie
    for sid, (who, what) in NOTES.items():
        note = f'\n<p class="note"><b>{who}</b> {what}</p>'
        body, n = re.subn(rf'(<h2 id="t-{sid}">.*?</h2>)', lambda m: m.group(1) + note, body, count=1)
        assert n, f'partie introuvable pour la note : {sid}'
    body = body.replace('</footer>', '<button class="mefait" type="button">Méfait accompli.</button></footer>')
    return body + '\n<button id="jure" type="button" hidden>Je jure solennellement que mes intentions sont mauvaises.</button>'


EXTRA = r'''
// Traces de pas qui se promènent entre les salles
const NOMS = ["Argus Rusard", "Miss Teigne", "Peeves", "Albus Dumbledore", "Minerva McGonagall", "Severus Rogue",
 "Rubeus Hagrid", "Patmol", "Lunard", "Cornedrue", "Queudver"];
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
const marcheurs = [...document.querySelectorAll("main section:not(:last-of-type)")].map((s, i) => {
 const t = document.createElement("div"), nom = document.createElement("span");
 t.className = "trail"; t.setAttribute("aria-hidden", "true");
 nom.className = "nom"; nom.textContent = NOMS[i % NOMS.length];
 t.append(nom); s.append(t);
 return {t, nom, x: .1 + Math.random() * .7, dir: Math.random() < .5 ? 1 : -1, k: 0, pause: 0, vu: false};
});
function pas(w) {
 const W = w.t.clientWidth; if (!W) return;
 const px = w.x * W, p = document.createElement("i");
 p.className = "pas" + (w.dir < 0 ? " back" : "");
 p.style.left = px + "px"; p.style.top = (w.k % 2 ? 17 : 5) + "px";
 p.addEventListener("animationend", () => p.remove());
 w.t.append(p);
 w.nom.style.left = Math.min(Math.max(px - w.nom.offsetWidth / 2, 0), W - w.nom.offsetWidth) + "px";
 w.k++; w.x += w.dir * 15 / W;
 if (w.x > .97 || w.x < .03) { w.dir = -w.dir; w.x = Math.min(Math.max(w.x, .03), .97); w.pause = 3; }
 else if (Math.random() < .03) w.pause = 4 + Math.floor(Math.random() * 6);
}
if (calme) {
 marcheurs.forEach(w => { for (let i = 0; i < 7; i++) pas(w); w.t.classList.add("fixe"); });
} else {
 const io = new IntersectionObserver(es => es.forEach(e => { marcheurs.find(w => w.t === e.target).vu = e.isIntersecting; }));
 marcheurs.forEach(w => io.observe(w.t));
 setInterval(() => marcheurs.forEach(w => { if (!w.vu) return; if (w.pause > 0) w.pause--; else pas(w); }), 480);
}
// Méfait accompli
const jure = $("jure");
document.querySelector(".mefait").addEventListener("click", () => { document.body.classList.add("efface"); jure.hidden = false; jure.focus(); });
jure.addEventListener("click", () => { document.body.classList.remove("efface"); jure.hidden = true; });
'''
