"""
Bruitages de SkyDefender (sorts, interface), synthétisés de zéro avec numpy (synth.py) :
aucun échantillon externe.

Chaque sort a une SIGNATURE commune (un petit coup de baguette : souffle bref + étincelles) puis
sa matière propre (feu, glace, foudre, ombre...). Les sons sont construits par couches :
attaque (le « punch »), corps (la matière), queue (l'espace), puis saturation douce et
normalisation (synth.master).

Sortie : assets/skydefender/sounds/<groupe>/<son>_<variante>.ogg (mono : son positionnel),
événements « skydefender:<groupe>.<son> » dans sounds.json (écrit par build_pack.py), plusieurs
variantes tirées au hasard par le client ; resourcepack/apercus/sons/ : une copie de la
première variante de chaque son et sfx_demo.ogg (tous les sons à la suite).
Utilisation : python gen_sfx.py [noms de sons...]   (appelé aussi par build_pack.py)
"""
from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np

from synth import (SR, NS, at, bell, crack, crackle, crystal, curve, debris, drive, env_ad, fade, modal,
                   formant_voice, highpass, lowpass, master, metal_ring, mix, moving_filter, n_of,
                   noise, phase, reverb, rumble, saw, shimmer, sine, square, t_axis, thump, whoosh)


# ============================================================
#  SIGNATURE COMMUNE
# ============================================================

def wand_flick(rng, bright: float = 1.0) -> np.ndarray:
    """Coup de baguette : souffle très bref qui monte, petit claquement, étincelles."""
    sw = whoosh(0.16, 900, 4200 * bright, 2500, 0.6, 0.7, rng) * 0.7
    tick = crack(0.02, 3500, 11000, 160, rng) * 0.5
    sp = shimmer(0.25, 3500 * bright, 8000, 40, rng, 8) * 0.35
    return mix(sw, tick, sp, offsets=[0, 0.1, 0.08])


def drone(freq: float, dur: float, rng, dark: float = 1.0) -> np.ndarray:
    """Nappe grave instable (ombre, malédiction)."""
    wob = curve(dur, [(0, freq * 0.97), (dur, freq * 1.02)])
    x = saw(wob, harmonics=12) + 0.6 * saw(wob * 1.005, harmonics=12)
    return lowpass(x, 900 / dark) * curve(dur, [(0, 0), (dur * 0.3, 1), (dur, 0)])


def zap(dur, f0, f1, rng) -> np.ndarray:
    """Arc électrique : carré qui grince + bruit haché."""
    f = curve(dur, [(0, f0), (dur, f1)], log=True)
    buzz = square(f * (1 + 0.04 * rng.standard_normal(n_of(dur))), harmonics=20) * 0.5
    chop = highpass(noise(dur, rng), 2500) * (rng.uniform(0, 1, n_of(dur)) > 0.6)
    return (buzz + 0.6 * chop) * env_ad(dur, 0.003, 6 / dur)


# ============================================================
#  SORTS
# ============================================================

def s_accio(rng):
    """Accio : coup de baguette puis aspiration magnétique qui ramène la cible (« zwiiip »)."""
    pull = whoosh(0.55, 4000, 1200, 300, 0.25, 0.7, rng)
    hum = sine(curve(0.6, [(0, 180), (0.6, 420)], log=True)) * curve(0.6, [(0, 0), (0.15, 0.6), (0.6, 0)])
    hum *= 1 + 0.5 * sine(np.full(n_of(0.6), 23.0))
    return master(reverb(mix(wand_flick(rng), (0.9, pull), (0.5, hum), offsets=[0, 0.12, 0.12]), 0.7, 0.25))


def s_accio_pull(rng):
    """Accio, la cible arrive : « zip » ascendant et petit choc d'arrivée."""
    zip_ = whoosh(0.35, 600, 5000, 3000, 0.85, 0.6, rng)
    land = thump(220, 90, 0.18, 30, 0.4, rng, 0.4) * 0.5
    return master(mix(zip_, land, offsets=[0, 0.3]), sat=1.4)


def s_apparition(rng):
    """Apparition : craquement de transplanage (« crac ! ») et souffle aspiré."""
    snap = crack(0.06, 1200, 9000, 60, rng)
    body = thump(260, 70, 0.25, 28, 0.8, rng, 0.7) * 0.7
    suck = whoosh(0.35, 6000, 6000, 400, 0.05, 0.9, rng)[::-1] * 0.6
    return master(reverb(mix((0.6, suck), (1.0, snap), (0.8, body), offsets=[0, 0.33, 0.33]), 0.6, 0.2), sat=1.9)


def s_apparition_mark(rng):
    """Cible marquée : cloche grave inquiétante et sifflement."""
    b = bell(392, 1.2, 0.6) + 0.6 * bell(415, 1.2, 0.5)   # seconde mineure : tension
    hiss = highpass(noise(0.8, rng), 5000) * env_ad(0.8, 0.02, 5) * 0.2
    return master(reverb(mix(b, hiss), 1.0, 0.35), sat=1.2)


def s_avada(rng):
    """Avada Kedavra : chœur maléfique qui gronde, crânes lancés dans un souffle vert."""
    dur = 1.1
    f = curve(dur, [(0, 82), (dur, 70)], log=True)
    voice = formant_voice(f, [(400, 0.5, 1.0), (800, 0.4, 0.6), (2500, 0.5, 0.3)]) * curve(dur, [(0, 0), (0.2, 1), (dur, 0)])
    rush = whoosh(0.7, 300, 1800, 500, 0.4, 0.9, rng)
    hit = thump(120, 40, 0.5, 14, 0.5, rng)
    return master(reverb(mix(wand_flick(rng, 0.7), (0.7, voice), (0.9, rush), (0.8, hit),
                             offsets=[0, 0.05, 0.12, 0.12]), 1.4, 0.35), sat=2.0)


def s_avada_impact(rng):
    """Crâne qui explose : déflagration et âme qui s'échappe en gémissant."""
    boom = thump(140, 35, 0.9, 10, 0.9, rng, 0.8)
    deb = debris(0.6, 70, rng, 600, 5000, 5) * 0.4
    wail_f = curve(0.9, [(0, 900), (0.3, 1200), (0.9, 500)], log=True)
    wail = formant_voice(wail_f, [(700, 0.4, 1.0), (1200, 0.4, 0.6)]) * curve(0.9, [(0, 0), (0.15, 1), (0.9, 0)]) * 0.5
    return master(reverb(mix(boom, deb, wail, offsets=[0, 0.02, 0.1]), 1.2, 0.3), sat=2.2)


def s_episkey(rng):
    """Episkey : arpège de clochettes en majeur qui s'élève, scintillement doux."""
    notes = [523.25, 659.25, 783.99, 1046.5, 1318.5]
    arp = mix(*[(0.8, bell(f, 1.0, 0.6)) for f in notes], offsets=[i * 0.07 for i in range(len(notes))])
    pad = sum(sine(f, 1.2) for f in (261.6, 329.6, 392.0)) * curve(1.2, [(0, 0), (0.4, 0.25), (1.2, 0)])
    return master(reverb(mix(wand_flick(rng), arp, (0.6, pad), (0.4, shimmer(1.0, 3000, 7000, 25, rng, 2)),
                             offsets=[0, 0.08, 0.08, 0.2]), 1.6, 0.4), sat=1.2)


def s_episkey_pulse(rng):
    """Zone de soin, à chaque soin : carillon très doux."""
    return master(reverb(mix(bell(1046.5, 0.6, 0.4), (0.5, bell(1568, 0.5, 0.3))), 0.9, 0.3), sat=1.1, peak_db=-6)


def s_phenix(rng):
    """Boule du Phénix : souffle de feu qui rugit, cri d'oiseau stylisé, crépitements."""
    roar = moving_filter(noise(1.0, rng), curve(1.0, [(0, 300), (0.25, 1400), (1.0, 500)], log=True), 1.2) \
        * curve(1.0, [(0, 0), (0.12, 1), (1.0, 0)])
    cry_f = curve(0.45, [(0, 1800), (0.1, 2600), (0.45, 1400)], log=True)
    cry = (sine(cry_f) + 0.4 * sine(cry_f * 2)) * curve(0.45, [(0, 0), (0.05, 1), (0.45, 0)]) * 0.35
    return master(reverb(mix(wand_flick(rng, 0.8), roar, cry, (0.5, crackle(0.9, 70, rng)),
                             offsets=[0, 0.06, 0.1, 0.15]), 0.9, 0.25), sat=2.0)


def s_phenix_impact(rng):
    """Explosion de la boule de feu : grosse déflagration, débris, flammes qui crépitent."""
    boom = thump(110, 30, 1.2, 8, 1.0, rng, 0.9)
    blast = lowpass(noise(0.8, rng), 2500) * env_ad(0.8, 0.003, 7)
    return master(reverb(mix(boom, (0.8, blast), (0.4, debris(1.0, 50, rng)), (0.5, crackle(1.4, 50, rng)),
                             offsets=[0, 0, 0.05, 0.2]), 1.3, 0.3), sat=2.4)


def s_imobulus(rng):
    """Imobulus : la glace se forme en craquant, souffle froid, cristaux qui tintent."""
    form = mix(*[(0.5, crack(0.03, 3000, 12000, 120, rng)) for _ in range(9)],
               offsets=sorted(rng.uniform(0.05, 0.6, 9)))
    cold = whoosh(1.1, 2500, 5500, 3000, 0.3, 1.2, rng) * 0.5
    cr = mix(crystal(1800, 1.2), (0.6, crystal(2650, 1.0)), offsets=[0.1, 0.25])
    return master(reverb(mix(wand_flick(rng, 1.2), form, cold, (0.7, cr), offsets=[0, 0.05, 0.0, 0.1]), 1.2, 0.35), sat=1.5)


def s_imobulus_shatter(rng):
    """La glace se brise : éclats de verre et cristaux qui retombent."""
    snap = crack(0.08, 2000, 12000, 50, rng)
    shards = mix(*[(rng.uniform(0.3, 0.7), crystal(rng.uniform(1800, 4200), 0.5)) for _ in range(6)],
                 offsets=sorted(rng.uniform(0, 0.35, 6)))
    return master(reverb(mix(snap, shards, (0.5, debris(0.5, 90, rng, 2500, 9000, 6))), 0.8, 0.3), sat=1.7)


def s_fulgur(rng):
    """Fulgur Dumbledore : la foudre se charge en grésillant puis part en claquant."""
    charge = zap(0.45, 120, 900, rng) * curve(0.45, [(0, 0.2), (0.45, 1)])
    return master(reverb(mix(wand_flick(rng, 1.3), (0.6, charge), (1.0, crack(0.09, 1500, 12000, 45, rng)),
                             offsets=[0, 0.05, 0.48]), 0.7, 0.25), sat=2.0)


def s_fulgur_strike(rng):
    """Impact de l'éclair : claquement sec, tonnerre qui roule."""
    snap = crack(0.12, 1000, 12000, 30, rng)
    th = rumble(2.0, 160, rng, 1.6) * curve(2.0, [(0, 0.3), (0.15, 1), (2.0, 0.2)])
    return master(reverb(mix(snap, (1.0, thump(90, 30, 0.8, 8, 0.0, rng)), (0.9, th), offsets=[0, 0.01, 0.04]), 1.6, 0.3), sat=2.3)


def s_fulgur_chain(rng):
    """L'éclair rebondit sur une autre cible : arc électrique court."""
    return master(mix(zap(0.22, 600, 2200, rng), (0.7, crack(0.05, 2000, 12000, 80, rng)), offsets=[0, 0.18]), sat=1.8)


def s_lumos(rng):
    """Lumos : lumière qui s'allume, accord lumineux qui gonfle, étincelles."""
    dur = 1.0
    swell = sum(sine(f, dur) for f in (880, 1108.7, 1318.5, 1760)) * curve(dur, [(0, 0), (0.25, 0.5), (dur, 0)])
    ping = bell(2093, 0.8, 0.5)
    return master(reverb(mix(wand_flick(rng), (0.5, swell), (0.7, ping), (0.4, shimmer(0.8, 4000, 9000, 30, rng, 3)),
                             offsets=[0, 0.05, 0.1, 0.1]), 1.3, 0.4), sat=1.2)


def s_umbra(rng):
    """Umbra Porta : portails d'ombre qui s'ouvrent, aspiration et grondement sourd."""
    dur = 1.4
    d = drone(55, dur, rng, 1.4)
    suck = whoosh(0.9, 5000, 5000, 300, 0.05, 1.0, rng)[::-1]
    return master(reverb(mix(wand_flick(rng, 0.6), (0.9, d), (0.7, suck), (0.6, thump(70, 30, 0.7, 6, 0, rng)),
                             offsets=[0, 0.05, 0.2, 1.05]), 1.6, 0.4), sat=1.8)


def s_umbra_travel(rng):
    """Passage dans un portail : « vwoop » qui descend dans l'ombre puis remonte."""
    dur = 0.6
    f = curve(dur, [(0, 900), (0.3, 120), (dur, 1400)], log=True)
    vw = sine(f) * curve(dur, [(0, 0), (0.05, 1), (0.55, 0.8), (dur, 0)])
    return master(reverb(mix((0.8, vw), (0.6, whoosh(dur, 300, 2000, 600, 0.5, 0.8, rng))), 0.9, 0.35), sat=1.6)


def s_protego(rng):
    """Protego Maxima : bouclier qui se lève, résonance métallique et halo cristallin."""
    ring = metal_ring(330, 1.4, 0.7)
    glass = crystal(1320, 1.3) * 0.6
    swell = whoosh(0.5, 300, 2500, 1200, 0.8, 1.0, rng) * 0.5
    hum = sine(165, 1.4) * curve(1.4, [(0, 0), (0.4, 0.4), (1.4, 0)])
    return master(reverb(mix(wand_flick(rng), swell, ring, glass, hum, offsets=[0, 0.0, 0.42, 0.45, 0.4]), 1.4, 0.35), sat=1.4)


def s_protego_fade(rng):
    """Le bouclier se dissipe : verre qui se désagrège doucement."""
    shards = mix(*[(rng.uniform(0.2, 0.5), crystal(rng.uniform(1500, 3500), 0.6)) for _ in range(7)],
                 offsets=sorted(rng.uniform(0, 0.6, 7)))
    down = sine(curve(0.7, [(0, 660), (0.7, 220)], log=True)) * curve(0.7, [(0, 0.5), (0.7, 0)])
    return master(reverb(mix(shards, (0.4, down)), 1.0, 0.35), sat=1.3, peak_db=-3)


def s_skyvence(rng):
    """Joyeux anniversaire : langue de belle-mère, confettis qui éclatent, clochettes festives."""
    blow_f = curve(0.6, [(0, 330), (0.1, 440), (0.6, 430)])
    blower = lowpass(saw(blow_f, harmonics=10), 2500) * curve(0.6, [(0, 0), (0.05, 1), (0.5, 1), (0.6, 0)]) * 0.5
    pops = mix(*[(0.6, crack(0.04, 800, 6000, 80, rng)) for _ in range(5)], offsets=sorted(rng.uniform(0.55, 0.9, 5)))
    notes = [783.99, 987.77, 1174.66, 1567.98]
    bells = mix(*[(0.6, bell(f, 0.7, 0.7)) for f in notes], offsets=[0.6 + i * 0.09 for i in range(4)])
    return master(reverb(mix(blower, pops, bells, (0.4, shimmer(1.0, 3000, 8000, 35, rng, 2))), 1.0, 0.3), sat=1.3)


def s_celeritas(rng):
    """Celeritas : bourrasque de vitesse qui part vers l'avant, petit éclat d'énergie."""
    gust = whoosh(0.7, 500, 4500, 1500, 0.3, 0.7, rng)
    zipup = sine(curve(0.3, [(0, 400), (0.3, 2400)], log=True)) * curve(0.3, [(0, 0), (0.25, 1), (0.3, 0)]) * 0.4
    return master(reverb(mix(wand_flick(rng, 1.1), gust, zipup, offsets=[0, 0.05, 0.08]), 0.6, 0.2), sat=1.6)


def s_switch(rng):
    """Switch : deux sifflements croisés (l'un monte, l'autre descend), puis un « pop »."""
    dur = 0.45
    up = sine(curve(dur, [(0, 300), (dur, 1800)], log=True))
    down = sine(curve(dur, [(0, 1800), (dur, 300)], log=True))
    env = curve(dur, [(0, 0), (0.05, 1), (0.4, 0.8), (dur, 0)])
    pop = thump(500, 200, 0.12, 40, 0.6, rng, 0.3)
    return master(reverb(mix(wand_flick(rng), (0.5, up * env), (0.5, down * env), (0.6, pop), (0.4, crystal(2400, 0.5)),
                             offsets=[0, 0.08, 0.08, 0.5, 0.5]), 0.8, 0.3), sat=1.5)


def s_portus(rng):
    """Portus Instantum : téléportation, aspiration inversée, « vwoop » qui monte, éclat de cristal."""
    rev = whoosh(0.4, 500, 5000, 5000, 0.97, 0.8, rng)
    vw = sine(curve(0.35, [(0, 200), (0.35, 1800)], log=True)) * curve(0.35, [(0, 0), (0.3, 1), (0.35, 0)]) * 0.5
    c = crystal(2100, 1.1)
    sp = shimmer(0.6, 4000, 9000, 25, rng, 3)
    return master(reverb(mix((0.7, rev), (1.0, vw), (0.6, c), (0.3, sp), offsets=[0, 0.05, 0.38, 0.4]), 1.0, 0.3), sat=1.4)


def s_ventus(rng):
    """Ventus : cyclone qui se forme et tourne de plus en plus vite, vent qui hurle."""
    dur = 2.2
    rate = curve(dur, [(0, 2), (dur, 8)])
    center = 500 + 1100 * (0.5 + 0.5 * np.sin(phase(rate)))
    swirl = moving_filter(noise(dur, rng), center * curve(dur, [(0, 0.7), (dur, 1.5)]), 0.5, resonance=0.6)
    swirl *= curve(dur, [(0, 0), (0.3, 0.8), (1.8, 1), (dur, 0)])
    howl = sine(curve(dur, [(0, 300), (dur, 650)], log=True) * (1 + 0.03 * np.sin(phase(np.full(n_of(dur), 5.0))))) \
        * curve(dur, [(0, 0), (0.6, 0.25), (dur, 0)])
    rum = rumble(dur, 100, rng, 0.3) * curve(dur, [(0, 0.2), (dur, 0.8)])
    return master(mix(wand_flick(rng, 0.8), swirl, howl, (0.7, rum), offsets=[0, 0.05, 0.1, 0.1]), sat=1.8, tail=0.2)


def s_ventus_gust(rng):
    """Une entité repoussée par le cyclone : rafale brève."""
    return master(mix(whoosh(0.4, 400, 2600, 700, 0.4, 0.8, rng), (0.4, thump(160, 60, 0.2, 25, 0.3, rng))), sat=1.5)


# ============================================================
#  INTERFACE ET ÉTATS
# ============================================================

# ---- nouveaux sorts (Expelliarmus, Stupéfix, Protego, Reparo, Bombarda ; Expecto Patronum a été supprimé) ----

def s_expelliarmus(rng):
    """Expelliarmus : coup de baguette sec, trait écarlate qui file (« fshhh-tac »)."""
    bolt = whoosh(0.32, 1500, 6500, 2500, 0.25, 0.6, rng) * 0.8
    snap = crack(0.04, 2500, 10000, 90, rng) * 0.7
    tone = sine(curve(0.35, [(0, 880), (0.35, 1760)], log=True)) * env_ad(0.35, 0.005, 9) * 0.25
    return master(reverb(mix(wand_flick(rng, 1.2), bolt, snap, tone, offsets=[0, 0.05, 0.02, 0.05]), 0.6, 0.2), sat=1.6)


def s_expelliarmus_hit(rng):
    """Cible désarmée : choc métallique et objet qui s'envole en tournoyant."""
    clang = metal_ring(620, 0.7, 1.2) * 0.7
    hit = thump(300, 120, 0.2, 30, 0.8, rng, 0.5) * 0.6
    spin = whoosh(0.45, 2000, 3500, 1200, 0.5, 0.5, rng) * (1 + 0.6 * sine(np.full(n_of(0.45), 14.0))) * 0.4
    return master(reverb(mix(hit, clang, spin, offsets=[0, 0.01, 0.06]), 0.7, 0.25), sat=1.5)


def s_stupefix(rng):
    """Stupéfix : éclair rouge compact, bourdonnement qui siffle en partant."""
    buzz = zap(0.3, 520, 1300, rng) * 0.45
    bolt = whoosh(0.4, 900, 5000, 1800, 0.3, 0.7, rng) * 0.7
    return master(reverb(mix(wand_flick(rng), bolt, buzz, offsets=[0, 0.05, 0.04]), 0.6, 0.2), sat=1.7)


def s_stupefix_hit(rng):
    """Cible stupéfixée : impact sourd, puis tintement d'étourdissement qui tourne."""
    hit = thump(200, 60, 0.35, 20, 0.7, rng, 0.6)
    chime = mix(*[(0.5, bell(f, 0.5, 0.5)) for f in (1568, 1318.5, 1568, 1318.5)], offsets=[0, 0.12, 0.24, 0.36])
    wob = chime * (1 + 0.4 * sine(np.full(len(chime), 7.0)))
    return master(reverb(mix(hit, (0.6, wob), offsets=[0, 0.08]), 0.8, 0.3), sat=1.5)


def s_protego_simple(rng):
    """Protego : bulle cristalline qui se referme d'un coup, bref et clair."""
    glass = crystal(1760, 0.8) * 0.7
    swell = whoosh(0.25, 800, 4000, 2000, 0.7, 0.8, rng) * 0.5
    ring = metal_ring(880, 0.6, 0.8) * 0.3
    return master(reverb(mix(wand_flick(rng, 1.1), swell, glass, ring, offsets=[0, 0.02, 0.2, 0.2]), 0.9, 0.3), sat=1.3)


def s_protego_block(rng):
    """Un coup rebondit sur Protego : « ting » de verre et étincelle."""
    ting = crystal(2400, 0.5) * 0.8
    snap = crack(0.03, 3000, 11000, 120, rng) * 0.6
    return master(reverb(mix(snap, ting, offsets=[0, 0.005]), 0.5, 0.25), sat=1.3, peak_db=-2)


def s_reparo(rng):
    """Reparo : pierres qui remontent et s'emboîtent, arpège doux qui monte."""
    notes = [392.0, 523.25, 659.25, 783.99]
    arp = mix(*[(0.6, bell(f, 0.8, 0.5)) for f in notes], offsets=[i * 0.09 for i in range(len(notes))])
    stones = debris(0.8, 40, rng, 400, 2500, 4)[::-1] * 0.45
    knock = thump(260, 160, 0.12, 40, 0.9, rng, 0.4) * 0.5
    return master(reverb(mix(wand_flick(rng), stones, arp, knock, offsets=[0, 0.05, 0.1, 0.78]), 1.0, 0.3), sat=1.4)


def s_reparo_block(rng):
    """Chaque bloc réparé : petit « toc » de pierre qui se remet en place."""
    knock = thump(420, 260, 0.08, 60, 0.9, rng, 0.3)
    tick = crack(0.02, 1500, 5000, 150, rng) * 0.4
    return master(mix(knock, tick), sat=1.2, peak_db=-6)


def s_bombarda(rng):
    """Bombarda : charge qui siffle en s'éloignant."""
    hiss = whoosh(0.5, 1200, 3800, 900, 0.2, 0.6, rng) * 0.8
    fuse = crackle(0.4, 120, rng) * 0.3
    return master(reverb(mix(wand_flick(rng, 0.9), hiss, fuse, offsets=[0, 0.04, 0.05]), 0.7, 0.2), sat=1.6)


def s_bombarda_impact(rng):
    """Explosion de Bombarda : déflagration sèche et pierres qui retombent."""
    boom = thump(110, 30, 1.0, 9, 1.0, rng, 0.9)
    deb = debris(1.1, 90, rng, 500, 5000, 3) * 0.55
    rum = rumble(1.2, 120, rng, 2.2) * 0.6
    return master(reverb(mix(boom, rum, deb, offsets=[0, 0, 0.06]), 1.2, 0.3), sat=2.4)


def s_patronus(rng):
    """Expecto Patronum : nappe argentée lumineuse, chœur doux et clochettes."""
    dur = 1.6
    f = curve(dur, [(0, 220), (dur, 233)], log=True)
    voice = formant_voice(f, [(700, 0.4, 1.0), (1150, 0.4, 0.5), (2700, 0.5, 0.2)]) * curve(dur, [(0, 0), (0.4, 0.7), (dur, 0)])
    pad = sum(sine(x, dur) for x in (440.0, 554.4, 659.3)) * curve(dur, [(0, 0), (0.5, 0.3), (dur, 0)])
    sparkle = shimmer(1.4, 3500, 9000, 30, rng, 1.5) * 0.4
    return master(reverb(mix(wand_flick(rng, 1.2), (0.5, voice), pad, sparkle, offsets=[0, 0.1, 0.1, 0.2]), 1.8, 0.45), sat=1.2)


def s_patronus_cleanse(rng):
    """Un allié est libéré : souffle clair et note qui s'éclaire."""
    air = whoosh(0.4, 3000, 7000, 4000, 0.3, 0.6, rng) * 0.4
    up = bell(1318.5, 0.6, 0.5) * 0.6
    return master(reverb(mix(air, up, offsets=[0, 0.05]), 0.9, 0.35), sat=1.1, peak_db=-4)


def s_spell_ready(rng):
    """Sort rechargé : petit « tic-ding » net et discret."""
    tick = crack(0.025, 3000, 10000, 140, rng)
    ding = mix(bell(1760, 0.45, 0.5), (0.5, bell(2637, 0.35, 0.4)), offsets=[0, 0.03])
    return master(mix((0.6, tick), (0.7, ding)), sat=1.2)


def s_spell_cooldown(rng):
    """Sort pas encore prêt : pétard mouillé (étincelle qui avorte)."""
    fizz = highpass(noise(0.25, rng), 3000) * env_ad(0.25, 0.005, 18) * 0.6
    thud = thump(200, 120, 0.12, 30, 0.2, rng, 0.2) * 0.5
    return master(mix(fizz, thud), sat=1.3, peak_db=-4)


def s_menu_open(rng):
    """Ouverture du menu des sorts / du grimoire : page qui tourne et accord feutré."""
    page = moving_filter(noise(0.3, rng), curve(0.3, [(0, 1500), (0.3, 4000)], log=True), 1.0) * env_ad(0.3, 0.05, 10)
    chord = mix(*[(0.4, bell(f, 0.9, 0.3)) for f in (587.3, 740.0, 880.0)], offsets=[0.05, 0.08, 0.11])
    return master(reverb(mix((0.6, page), chord), 0.9, 0.3), sat=1.2, peak_db=-3)


def s_menu_select(rng):
    """Survol / choix d'un sort dans le menu radial : tic cristallin."""
    return master(mix(crack(0.015, 4000, 12000, 200, rng), (0.6, crystal(2800, 0.25))), sat=1.1, peak_db=-5)


def s_menu_confirm(rng):
    """Sort équipé : deux notes montantes."""
    return master(reverb(mix(bell(1318.5, 0.4, 0.5), bell(1975.5, 0.5, 0.5), offsets=[0, 0.07]), 0.6, 0.25), sat=1.2, peak_db=-3)


def s_unlock(rng):
    """Sort débloqué : fanfare d'étincelles (arpège rapide + accord), récompense."""
    notes = [523.25, 659.25, 783.99, 1046.5, 1318.5, 1567.98]
    arp = mix(*[(0.6, bell(f, 0.8, 0.7)) for f in notes], offsets=[i * 0.05 for i in range(len(notes))])
    chord = sum(sine(f, 1.0) for f in (523.25, 659.25, 783.99)) * curve(1.0, [(0, 0), (0.35, 0.3), (1.0, 0)])
    return master(reverb(mix(arp, (0.6, chord), (0.4, shimmer(1.0, 3500, 8500, 40, rng, 2)), offsets=[0, 0.3, 0.3]), 1.4, 0.35), sat=1.3)


def s_denied(rng):
    """Action impossible (pas assez de niveaux) : double note grave étouffée."""
    a = lowpass(square(185, 0.12, 8), 1200) * env_ad(0.12, 0.003, 20)
    return master(mix(a, a, offsets=[0, 0.13]), sat=1.3, peak_db=-4)


# ============================================================
#  ÉVÉNEMENTS DE PARTIE
# ============================================================

def war_horn(f0: float, dur: float, rng) -> np.ndarray:
    """Cor de guerre : dents de scie qui montent d'un demi-ton à l'attaque, filtre qui s'ouvre."""
    f = curve(dur, [(0, f0 * 0.94), (0.12, f0), (dur, f0 * 0.99)], log=True)
    x = saw(f, harmonics=30) + 0.5 * saw(f * 1.004, harmonics=30) + 0.4 * saw(f * 0.5, harmonics=30)
    x = moving_filter(x, curve(dur, [(0, 300), (0.25, 1400), (dur, 700)], log=True), 1.3)
    return x * curve(dur, [(0, 0), (0.1, 1), (dur - 0.3, 0.9), (dur, 0)])


def gong(base: float, dur: float) -> np.ndarray:
    ratios = [1.0, 1.52, 2.11, 2.73, 3.41, 4.18]
    return modal([base * r for r in ratios], [0.8, 1.1, 1.6, 2.2, 3.0, 4.0], [1, 0.8, 0.6, 0.45, 0.3, 0.2], dur)


def toll(base: float, dur: float) -> np.ndarray:
    """Cloche d'église lointaine (glas)."""
    ratios = [0.5, 1.0, 1.19, 1.5, 2.0, 2.5, 3.0]
    return modal([base * r for r in ratios], [0.9, 1.2, 1.6, 2.0, 2.6, 3.2, 4.0], [0.7, 1, 0.6, 0.5, 0.4, 0.25, 0.15], dur)


def cloth_flap(rng, n: int, start: float = 0.0, step: float = 0.07, center: float = 900) -> np.ndarray:
    """Claquements d'étoffe : bruits brefs filtrés autour de `center`."""
    hits = [(0.5, moving_filter(noise(0.09, rng), center, 1.0) * env_ad(0.09, 0.005, 35)) for _ in range(n)]
    return mix(*hits, offsets=[start + i * step for i in range(n)])


def s_countdown(rng):
    """Décompte du lobby (chaque seconde) : tic d'horloge et note de célesta. Le plugin peut monter le pitch."""
    tick = crack(0.02, 2500, 9000, 150, rng) * 0.6
    note = mix(bell(1174.66, 0.5, 0.6), (0.4, bell(1760, 0.4, 0.4)))
    return master(reverb(mix(tick, (0.8, note), offsets=[0, 0.005]), 0.6, 0.25), sat=1.2, peak_db=-2)


def s_countdown_final(rng):
    """Trois dernières secondes : coup de timbale et cloche plus grave, plus présents."""
    hit = thump(110, 55, 0.6, 9, 0.4, rng, 0.5)
    b = mix(bell(587.33, 0.9, 0.8), (0.5, bell(880, 0.7, 0.6)))
    return master(reverb(mix(hit, (0.8, b)), 0.9, 0.3), sat=1.5)


def s_game_go(rng):
    """Les plateformes disparaissent, la partie commence : gong, souffle qui tombe, scintillement."""
    g = gong(110, 3.0)
    fall = whoosh(1.0, 3000, 1500, 200, 0.15, 1.0, rng)
    return master(reverb(mix((1.0, g), (0.7, fall), (0.5, thump(80, 35, 0.9, 6, 0.6, rng)),
                             (0.3, shimmer(1.2, 3000, 8000, 30, rng, 2))), 1.8, 0.35), sat=1.6, tail=0.3)


def s_start_cancelled(rng):
    """Démarrage annulé : accord qui retombe et s'éteint."""
    dur = 1.1
    down = sum(sine(curve(dur, [(0, f), (dur, f * 0.7)], log=True)) for f in (523.25, 659.25, 783.99))
    down *= curve(dur, [(0, 0), (0.03, 0.5), (dur, 0)])
    return master(reverb(mix(down, (0.5, crack(0.05, 1200, 6000, 40, rng))), 0.8, 0.3), sat=1.3, peak_db=-3)


def s_teleport_island(rng):
    """Téléportation vers les îles : grand souffle aspiré et accord qui monte."""
    suck = whoosh(1.6, 5000, 5000, 300, 0.05, 1.0, rng)[::-1]
    rise = sum(sine(curve(1.6, [(0, f * 0.5), (1.6, f)], log=True)) for f in (293.66, 440, 587.33))
    rise *= curve(1.6, [(0, 0), (1.4, 0.4), (1.6, 0)])
    return master(reverb(mix((0.8, suck), (0.6, rise), (0.6, crystal(1760, 1.0)), offsets=[0, 0, 1.5]), 1.4, 0.35), sat=1.4)


def s_pvp_enabled(rng):
    """Le PvP est activé : cor de guerre et coup de timbale."""
    horn = mix(war_horn(146.83, 1.8, rng), (0.6, war_horn(220, 1.6, rng)), offsets=[0, 0.05])
    return master(reverb(mix(horn, (0.9, thump(90, 40, 1.0, 6, 0.6, rng)), (0.4, rumble(1.5, 120, rng, 2))), 1.6, 0.35),
                  sat=1.8, tail=0.2)


def s_border_shrink(rng):
    """La bordure se réduit : grondement sourd, cloche grave, souffle qui se resserre."""
    rum = rumble(2.4, 90, rng, 0.8)
    b = toll(196, 2.4) * 0.7
    squeeze = whoosh(1.8, 300, 1200, 2500, 0.8, 0.8, rng) * 0.5
    return master(reverb(mix(rum, b, squeeze, offsets=[0, 0.1, 0.4]), 1.8, 0.35), sat=1.7, tail=0.3)


def s_announce(rng):
    """Annonce dans le chat : froissement de parchemin et petit carillon."""
    page = moving_filter(noise(0.25, rng), 3000, 1.2) * env_ad(0.25, 0.02, 14) * 0.5
    chime = mix(bell(1318.5, 0.6, 0.4), (0.6, bell(1760, 0.5, 0.4)), offsets=[0, 0.08])
    return master(reverb(mix(page, chime, offsets=[0, 0.05]), 0.8, 0.3), sat=1.2, peak_db=-3)


def s_death(rng):
    """Un joueur meurt (il lui reste des vies) : glas lointain."""
    return master(reverb(mix(toll(261.63, 2.5), (0.4, thump(100, 45, 0.5, 8, 0.2, rng))), 1.6, 0.35), sat=1.3, tail=0.3)


def s_eliminated(rng):
    """Joueur éliminé : glas plus grave, chœur sombre qui retombe."""
    dur = 2.6
    voice = formant_voice(curve(dur, [(0, 130.8), (dur, 98)], log=True), [(500, 0.5, 1.0), (900, 0.4, 0.5)])
    voice *= curve(dur, [(0, 0), (0.3, 0.8), (dur, 0)])
    return master(reverb(mix(toll(174.61, 3.0), (0.5, voice), (0.6, gong(65, 2.5))), 2.0, 0.4), sat=1.5, tail=0.4)


def s_respawn_tick(rng):
    """Attente avant la réapparition (chaque seconde) : battement feutré."""
    return master(mix(thump(160, 90, 0.18, 30, 0.1, rng, 0.2), (0.3, bell(880, 0.25, 0.3))), sat=1.2, peak_db=-6)


def s_respawn(rng):
    """Réapparition : souffle qui monte, accord majeur lumineux."""
    up = whoosh(0.6, 400, 4000, 3000, 0.9, 0.7, rng)
    chord = mix(*[(0.5, bell(f, 1.0, 0.5)) for f in (587.33, 739.99, 880, 1174.66)], offsets=[0.45, 0.48, 0.51, 0.54])
    return master(reverb(mix((0.7, up), chord), 1.2, 0.35), sat=1.3)


def s_flag_taken(rng):
    """Drapeau récupéré : claquement de tissu et fanfare courte de cor."""
    fan = mix(*[(0.6, war_horn(f, 0.35 if i < 2 else 0.9, rng)) for i, f in enumerate((293.66, 369.99, 440))],
              offsets=[0.2, 0.38, 0.56])
    return master(reverb(mix(cloth_flap(rng, 4), (0.6, fan)), 1.0, 0.3), sat=1.6)


def s_flag_placed(rng):
    """Drapeau planté ailleurs : mât qui frappe le sol et étoffe qui se déploie."""
    hit = thump(180, 70, 0.3, 20, 0.6, rng, 0.6)
    return master(reverb(mix(hit, cloth_flap(rng, 3, 0.1, 0.11, 1100), (0.4, bell(880, 0.6, 0.5)), offsets=[0, 0, 0.1]),
                         0.9, 0.3), sat=1.5)


def s_campfire_teleport(rng):
    """Téléportation par le feu de camp : braises qui crépitent puis souffle de flammes."""
    cr = crackle(1.0, 80, rng)
    flame = moving_filter(noise(0.9, rng), curve(0.9, [(0, 400), (0.9, 2500)], log=True), 1.2) \
        * curve(0.9, [(0, 0), (0.7, 1), (0.9, 0)])
    return master(reverb(mix((0.6, cr), flame, (0.5, crystal(1400, 0.8)), offsets=[0, 0.2, 1.0]), 1.0, 0.3), sat=1.5)


def s_team_join(rng):
    """Choix d'une équipe : petit cuivre clair et clochette."""
    return master(reverb(mix(war_horn(392, 0.35, rng), (0.5, bell(1567.98, 0.6, 0.5)), offsets=[0, 0.05]), 0.8, 0.25),
                  sat=1.4, peak_db=-2)


# id -> (fonction, variantes, sous-titre FR, sous-titre EN)
SOUNDS = {
    "spell.accio": (s_accio, 2, "Accio", "Accio"),
    "spell.accio_pull": (s_accio_pull, 2, "Cible attirée", "Target pulled"),
    "spell.apparition": (s_apparition, 2, "Transplanage", "Apparition"),
    "spell.apparition_mark": (s_apparition_mark, 1, "Cible marquée", "Target marked"),
    "spell.avada_kedavra": (s_avada, 2, "Avada Kedavra", "Avada Kedavra"),
    "spell.avada_kedavra_impact": (s_avada_impact, 2, "Le crâne explose", "Skull bursts"),
    "spell.episkey": (s_episkey, 2, "Episkey", "Episkey"),
    "spell.episkey_pulse": (s_episkey_pulse, 2, "Soin", "Healing"),
    "spell.boule_du_phenix": (s_phenix, 2, "Boule du Phénix", "Phoenix fireball"),
    "spell.boule_du_phenix_impact": (s_phenix_impact, 2, "Explosion de feu", "Fire explosion"),
    "spell.imobulus": (s_imobulus, 2, "Imobulus", "Imobulus"),
    "spell.imobulus_shatter": (s_imobulus_shatter, 2, "La glace se brise", "Ice shatters"),
    "spell.fulgur": (s_fulgur, 2, "Fulgur Dumbledore", "Fulgur"),
    "spell.fulgur_strike": (s_fulgur_strike, 2, "Coup de foudre", "Lightning strike"),
    "spell.fulgur_chain": (s_fulgur_chain, 3, "La foudre rebondit", "Lightning chains"),
    "spell.lumos": (s_lumos, 2, "Lumos", "Lumos"),
    "spell.umbra_porta": (s_umbra, 2, "Portails d'ombre", "Shadow portals"),
    "spell.umbra_porta_travel": (s_umbra_travel, 2, "Passage dans l'ombre", "Shadow travel"),
    "spell.protego_maxima": (s_protego, 2, "Protego Maxima", "Protego Maxima"),
    "spell.protego_maxima_fade": (s_protego_fade, 1, "Le bouclier se dissipe", "Shield fades"),
    "spell.skyvence": (s_skyvence, 1, "Joyeux anniversaire !", "Happy birthday!"),
    "spell.celeritas": (s_celeritas, 2, "Celeritas", "Celeritas"),
    "spell.switch": (s_switch, 2, "Échange de place", "Swap"),
    "spell.portus_instantum": (s_portus, 2, "Portus Instantum", "Teleport"),
    "spell.ventus": (s_ventus, 1, "Cyclone", "Cyclone"),
    "spell.ventus_gust": (s_ventus_gust, 3, "Rafale", "Gust"),
    "spell.expelliarmus": (s_expelliarmus, 2, "Expelliarmus", "Expelliarmus"),
    "spell.expelliarmus_hit": (s_expelliarmus_hit, 2, "Cible désarmée", "Target disarmed"),
    "spell.stupefix": (s_stupefix, 2, "Stupéfix", "Stupefy"),
    "spell.stupefix_hit": (s_stupefix_hit, 2, "Cible stupéfixée", "Target stunned"),
    "spell.protego": (s_protego_simple, 2, "Protego", "Protego"),
    "spell.protego_block": (s_protego_block, 3, "Choc magique", "Magical impact"),
    "spell.reparo": (s_reparo, 2, "Reparo", "Reparo"),
    "spell.reparo_block": (s_reparo_block, 3, "Bloc réparé", "Block repaired"),
    "spell.bombarda": (s_bombarda, 2, "Bombarda", "Bombarda"),
    "spell.bombarda_impact": (s_bombarda_impact, 2, "Explosion", "Explosion"),
    "game.countdown": (s_countdown, 1, "Décompte", "Countdown"),
    "game.countdown_final": (s_countdown_final, 1, "Décompte", "Countdown"),
    "game.go": (s_game_go, 1, "La partie commence", "Game starts"),
    "game.start_cancelled": (s_start_cancelled, 1, "Démarrage annulé", "Start cancelled"),
    "game.teleport_island": (s_teleport_island, 1, "Téléportation", "Teleport"),
    "game.pvp_enabled": (s_pvp_enabled, 1, "Cor de guerre", "War horn"),
    "game.border_shrink": (s_border_shrink, 1, "Grondement au loin", "Distant rumble"),
    "game.announce": (s_announce, 1, "Annonce", "Announcement"),
    "game.death": (s_death, 1, "Un joueur est mort", "Player died"),
    "game.eliminated": (s_eliminated, 1, "Joueur éliminé", "Player eliminated"),
    "game.respawn_tick": (s_respawn_tick, 1, "Réapparition…", "Respawning…"),
    "game.respawn": (s_respawn, 1, "Réapparition", "Respawned"),
    "game.flag_taken": (s_flag_taken, 1, "Alerte : drapeau", "Flag alert"),
    "game.flag_placed": (s_flag_placed, 1, "Drapeau en place", "Flag in place"),
    "game.campfire_teleport": (s_campfire_teleport, 1, "Téléportation par le feu", "Campfire teleport"),
    "game.team_join": (s_team_join, 1, "Équipe rejointe", "Team joined"),
    "ui.spell_ready": (s_spell_ready, 1, "Sort rechargé", "Spell ready"),
    "ui.spell_cooldown": (s_spell_cooldown, 1, "Sort pas prêt", "Spell not ready"),
    "ui.menu_open": (s_menu_open, 1, "Menu", "Menu"),
    "ui.menu_select": (s_menu_select, 1, "Sélection", "Select"),
    "ui.menu_confirm": (s_menu_confirm, 1, "Validé", "Confirmed"),
    "ui.unlock": (s_unlock, 1, "Sort débloqué", "Spell unlocked"),
    "ui.denied": (s_denied, 1, "Impossible", "Denied"),
}


def write_ogg(path: Path, audio: np.ndarray) -> None:
    import soundfile as sf
    data = (audio * 0.8).astype(np.float32)   # marge : l encodage Vorbis dépasse un peu le pic
    path.parent.mkdir(parents=True, exist_ok=True)
    # Écriture par petits blocs : un seul gros bloc Vorbis fait planter libsndfile sous Windows
    with sf.SoundFile(path, "w", SR, 1, format="OGG", subtype="VORBIS") as f:
        for i in range(0, len(data), 4096):
            f.write(data[i:i + 4096])


def sound_path(pack: Path, sid: str, v: int) -> tuple[Path, str]:
    group, name = sid.split(".", 1)
    rel = f"{group}/{name}_{v + 1}"
    return pack / "assets" / NS / "sounds" / f"{rel}.ogg", f"{NS}:{rel}"


def build(pack: Path, previews: Path | None = None, only: set[str] | None = None):
    """Écrit les .ogg ; retourne (événements sounds.json, sous-titres FR, sous-titres EN)."""
    events, fr, en = {}, {}, {}
    demo = []
    for sid, (fn, variants, sub_fr, sub_en) in SOUNDS.items():
        files = []
        for v in range(variants):
            path, ref = sound_path(pack, sid, v)
            if only is None or sid in only or not path.exists():
                seed = sum(ord(ch) * (i + 1) for i, ch in enumerate(sid)) * 101 + v * 7919
                audio = fn(np.random.default_rng(seed))
                write_ogg(path, audio)
                if v == 0:
                    demo.append(audio)
            if v == 0 and previews is not None:
                previews.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, previews / f"{sid}.ogg")
            files.append({"name": ref})
        key = f"subtitles.{NS}.{sid}"
        events[sid] = {"sounds": files, "subtitle": key}
        fr[key] = sub_fr
        en[key] = sub_en
    if previews is not None and demo:
        gap = np.zeros(n_of(0.5))
        write_ogg(previews / "sfx_demo.ogg", np.concatenate([np.concatenate([a, gap]) for a in demo]))
    return events, fr, en


if __name__ == "__main__":
    import sys
    import time
    root = Path(__file__).resolve().parents[2]
    only = {a for a in sys.argv[1:] if a in SOUNDS} or None
    t0 = time.time()
    ev, _, _ = build(root / "resourcepack", root / "resourcepack" / "apercus" / "sons", only)
    print(f"{len(ev)} sons ({sum(len(e['sounds']) for e in ev.values())} fichiers) en {time.time() - t0:.1f} s")
