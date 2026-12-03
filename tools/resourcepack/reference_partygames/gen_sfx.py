"""
Bruitages du Smash Bros, synthétisés de zéro (numpy) : aucun échantillon externe.

Chaque son est construit par couches, comme en sound design de jeu :
  - une ATTAQUE (clic, craquement, choc) qui donne le « punch » ;
  - un CORPS (grave qui tombe, résonance métallique, corde, cloche...) qui donne la matière ;
  - une QUEUE (souffle, réverbération courte, scintillement) qui donne l'espace.
Puis saturation douce (tanh) et normalisation : des sons denses, qui claquent même à faible volume.

Sortie : assets/partygames/sounds/smash/<son>_<variante>.ogg (mono : son positionnel en jeu),
événements « partygames:smash.<son> » (plusieurs variantes tirées au hasard par le client),
et previews/sfx_demo.ogg : tous les sons à la suite, pour les écouter d'un coup.

Utilisation : python gen_sfx.py [dossier_du_pack]   (appelé aussi par build_pack.py)
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

SR = 44100
NS = "partygames"


# ============================================================
#  BRIQUES DE SYNTHÈSE
# ============================================================

def n_of(dur: float) -> int:
    return max(1, int(dur * SR))


def t_axis(dur: float) -> np.ndarray:
    return np.arange(n_of(dur)) / SR


def curve(dur: float, points: list[tuple[float, float]], log: bool = False) -> np.ndarray:
    """Courbe par points (temps en s, valeur), interpolée (en log pour les fréquences)."""
    t = t_axis(dur)
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    if log:
        return np.exp(np.interp(t, xs, np.log(ys)))
    return np.interp(t, xs, ys)


def env_ad(dur: float, attack: float, decay_rate: float) -> np.ndarray:
    """Attaque linéaire puis décroissance exponentielle (decay_rate en 1/s)."""
    t = t_axis(dur)
    a = np.clip(t / max(attack, 1e-5), 0, 1)
    return a * np.exp(-np.maximum(t - attack, 0) * decay_rate)


def fade(x: np.ndarray, fin: float = 0.002, fout: float = 0.02) -> np.ndarray:
    """Petits fondus pour éviter les clics de début et de fin."""
    x = x.copy()
    a, b = min(len(x), n_of(fin)), min(len(x), n_of(fout))
    x[:a] *= np.linspace(0, 1, a)
    x[len(x) - b:] *= np.linspace(1, 0, b)
    return x


def phase(freq) -> np.ndarray:
    return 2 * np.pi * np.cumsum(freq) / SR


def sine(freq, dur: float | None = None) -> np.ndarray:
    if np.isscalar(freq):
        freq = np.full(n_of(dur), float(freq))
    return np.sin(phase(freq))


def saw(freq, dur: float | None = None, harmonics: int = 24) -> np.ndarray:
    """Dent de scie à bande limitée (somme d'harmoniques, sans repliement)."""
    if np.isscalar(freq):
        freq = np.full(n_of(dur), float(freq))
    ph = phase(freq)
    out = np.zeros_like(ph)
    for k in range(1, harmonics + 1):
        mask = (freq * k) < SR * 0.45
        out += mask * np.sin(k * ph) / k
    return out * 0.6


def square(freq, dur: float | None = None, harmonics: int = 15) -> np.ndarray:
    if np.isscalar(freq):
        freq = np.full(n_of(dur), float(freq))
    ph = phase(freq)
    out = np.zeros_like(ph)
    for k in range(1, 2 * harmonics, 2):
        mask = (freq * k) < SR * 0.45
        out += mask * np.sin(k * ph) / k
    return out * 0.8


def noise(dur: float, rng: np.random.Generator) -> np.ndarray:
    return rng.uniform(-1, 1, n_of(dur))


def spectral(x: np.ndarray, gain_fn) -> np.ndarray:
    """Filtre statique : gain_fn(fréquences) appliqué dans le domaine fréquentiel."""
    # marge de zéros : le filtrage par FFT est circulaire, la fin ne doit pas déborder sur le début
    n = len(x)
    size = n + 4096
    X = np.fft.rfft(x, size)
    f = np.fft.rfftfreq(size, 1 / SR)
    return np.fft.irfft(X * gain_fn(f), size)[:n]


def lowpass(x, cutoff, order=2):
    return spectral(x, lambda f: 1 / np.sqrt(1 + (f / cutoff) ** (2 * order)))


def highpass(x, cutoff, order=2):
    return spectral(x, lambda f: 1 / np.sqrt(1 + (cutoff / np.maximum(f, 1e-3)) ** (2 * order)))


def bandpass(x, lo, hi, order=2):
    return highpass(lowpass(x, hi, order), lo, order)


def moving_filter(x: np.ndarray, center, width_oct: float | np.ndarray = 1.0,
                  resonance: float = 0.0, floor: float = 0.0) -> np.ndarray:
    """
    Filtre passe-bande MOBILE (souffles, « wah », tourbillons) : STFT, masque gaussien en octaves
    centré sur center[t], recomposé par recouvrement. center/width : scalaires ou courbes.
    """
    win, hop = 1024, 256
    n = len(x)
    center = np.broadcast_to(np.asarray(center, dtype=float), (n,))
    width = np.broadcast_to(np.asarray(width_oct, dtype=float), (n,))
    pad = np.concatenate([np.zeros(win), x, np.zeros(win)])
    out = np.zeros_like(pad)
    norm = np.zeros_like(pad)
    w = np.hanning(win)
    freqs = np.fft.rfftfreq(win, 1 / SR)
    lf = np.log2(np.maximum(freqs, 1.0))
    for start in range(0, len(pad) - win, hop):
        i = min(n - 1, max(0, start + win // 2 - win))
        c = math.log2(max(20.0, center[i]))
        wd = max(0.05, width[i])
        mask = np.exp(-0.5 * ((lf - c) / wd) ** 2)
        if resonance:
            mask = mask + resonance * np.exp(-0.5 * ((lf - c) / (wd * 0.15)) ** 2)
        mask = floor + (1 - floor) * mask
        seg = np.fft.irfft(np.fft.rfft(pad[start:start + win] * w) * mask, win)
        out[start:start + win] += seg * w
        norm[start:start + win] += w * w
    out = out / np.maximum(norm, 1e-6)
    return out[win:win + n]


def drive(x: np.ndarray, amount: float) -> np.ndarray:
    """Saturation douce : épaissit et fait « claquer »."""
    return np.tanh(x * amount) / np.tanh(amount)


def reverb(x: np.ndarray, room: float = 0.8, mix: float = 0.25, bright: float = 5000,
           seed: int = 7) -> np.ndarray:
    """Réverbération par convolution avec un bruit à décroissance exponentielle."""
    rng = np.random.default_rng(seed)
    n = n_of(room)
    t = np.arange(n) / SR
    ir = rng.normal(0, 1, n) * np.exp(-t * 6.9 / room)
    ir = lowpass(ir, bright)
    ir[: n_of(0.008)] *= np.linspace(0, 1, n_of(0.008))
    ir /= np.sqrt(np.sum(ir ** 2)) + 1e-9
    size = len(x) + n
    wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)
    dry = np.concatenate([x, np.zeros(n)])
    return dry * (1 - mix * 0.5) + wet * mix


def mix(*layers: tuple[float, np.ndarray] | np.ndarray, offsets: list[float] | None = None) -> np.ndarray:
    """Superpose des couches (gain, signal) avec un décalage optionnel (s) pour chacune."""
    items = [(1.0, l) if isinstance(l, np.ndarray) else l for l in layers]
    offsets = offsets or [0.0] * len(items)
    length = max(n_of(o) + len(s) for o, (_, s) in zip(offsets, items))
    out = np.zeros(length)
    for o, (g, s) in zip(offsets, items):
        i = n_of(o) if o > 0 else 0
        out[i:i + len(s)] += g * s
    return out


def at(sound: np.ndarray, offset: float) -> tuple[float, np.ndarray]:
    return 1.0, np.concatenate([np.zeros(n_of(offset)), sound])


# ---------------------------------------------------------------- éléments sonores

def thump(f0=150.0, f1=42.0, dur=0.45, drop=18.0, click=0.6, rng=None, mid=0.55) -> np.ndarray:
    """
    Coup sourd : sinus dont la hauteur chute vite (le « boum » d'un coup de poing), doublé d'une
    couche médium plus courte (le « toc ») pour rester percutant sur de petits haut-parleurs.
    """
    t = t_axis(dur)
    f = f1 + (f0 - f1) * np.exp(-t * drop)
    body = np.sin(phase(f)) * np.exp(-t * (4.5 / dur))
    body += mid * drive(np.sin(phase(f * 2.4)), 2.0) * np.exp(-t * (14 / dur))
    c = np.zeros_like(body)
    if click:
        rng = rng or np.random.default_rng(1)
        k = n_of(0.006)
        c[:k] = rng.uniform(-1, 1, k) * np.linspace(1, 0, k) * click
    return fade(body + highpass(c, 1500), 0.0005, 0.03)


def crack(dur=0.12, lo=1800, hi=9000, decay=40, rng=None) -> np.ndarray:
    """Claquement sec (fouet, éclat) : bruit filtré à décroissance très rapide."""
    rng = rng or np.random.default_rng(2)
    return fade(bandpass(noise(dur, rng), lo, hi) * env_ad(dur, 0.0005, decay), 0.0002, 0.01)


def whoosh(dur=0.45, f_start=400, f_peak=2200, f_end=600, peak_at=0.45, width=0.9,
           rng=None, rotate=0.0) -> np.ndarray:
    """Souffle d'objet qui fend l'air : bruit dans un passe-bande mobile, enveloppe en cloche."""
    rng = rng or np.random.default_rng(3)
    n = noise(dur, rng)
    c = curve(dur, [(0, f_start), (dur * peak_at, f_peak), (dur, f_end)], log=True)
    amp = curve(dur, [(0, 0), (dur * peak_at, 1), (dur, 0)]) ** 1.5
    if rotate:  # objet qui tourne : battement d'amplitude
        amp = amp * (0.55 + 0.45 * np.sin(2 * np.pi * rotate * t_axis(dur)) ** 2)
    return moving_filter(n, c, width) * amp


def rumble(dur=1.2, cutoff=140, rng=None, decay=2.5) -> np.ndarray:
    """Grondement de terrain."""
    rng = rng or np.random.default_rng(4)
    r = lowpass(noise(dur, rng), cutoff, 3)
    r /= np.max(np.abs(r)) + 1e-9
    return r * env_ad(dur, 0.01, decay)


def debris(dur=0.9, density=60, rng=None, lo=900, hi=6000, decay=3.5) -> np.ndarray:
    """Cailloux qui retombent : petits clics aléatoires de plus en plus rares."""
    rng = rng or np.random.default_rng(5)
    out = np.zeros(n_of(dur))
    count = int(density * dur)
    times = np.sort(rng.exponential(dur / 3.5, count))
    for tm in times[times < dur - 0.02]:
        i = n_of(tm)
        k = n_of(rng.uniform(0.003, 0.012))
        g = rng.uniform(0.3, 1.0) * math.exp(-tm * decay)
        out[i:i + k] += rng.uniform(-1, 1, k) * np.linspace(1, 0, k) * g
    return bandpass(out, lo, hi)


def crackle(dur=0.6, density=90, rng=None) -> np.ndarray:
    """Crépitement de feu."""
    rng = rng or np.random.default_rng(6)
    out = np.zeros(n_of(dur))
    for _ in range(int(density * dur)):
        i = rng.integers(0, len(out) - 200)
        k = rng.integers(20, 120)
        out[i:i + k] += rng.uniform(-1, 1, k) * np.exp(-np.arange(k) / (k / 4)) * rng.uniform(0.2, 1)
    hiss = bandpass(noise(dur, rng), 1500, 6000) * 0.15
    return highpass(out, 1200) + hiss


def modal(freqs: list[float], decays: list[float], gains: list[float], dur: float,
          strike: float = 0.002) -> np.ndarray:
    """Résonateur modal (métal, cristal, cloche) : partiels inharmoniques à décroissance propre."""
    t = t_axis(dur)
    out = np.zeros_like(t)
    for f, d, g in zip(freqs, decays, gains):
        if f < SR * 0.45:
            out += g * np.sin(2 * np.pi * f * t + f) * np.exp(-t * d)
    out *= np.clip(t / strike, 0, 1)
    return out


def metal_ring(base=520.0, dur=1.0, bright=1.0) -> np.ndarray:
    ratios = [1.0, 2.32, 3.86, 5.41, 6.97, 8.83]
    return modal([base * r for r in ratios], [6, 9, 13, 18, 24, 30],
                 [1, 0.7 * bright, 0.5 * bright, 0.35 * bright, 0.25 * bright, 0.15 * bright], dur)


def crystal(base=1400.0, dur=1.2) -> np.ndarray:
    ratios = [1.0, 2.76, 5.40, 8.93]
    return modal([base * r for r in ratios], [3.5, 5, 8, 12], [1, 0.55, 0.35, 0.2], dur)


def bell(freq: float, dur: float = 1.0, bright: float = 1.0) -> np.ndarray:
    """Cloche FM douce (boîte à musique, carillon)."""
    t = t_axis(dur)
    idx = 2.2 * bright * np.exp(-t * 4)
    mod = np.sin(2 * np.pi * freq * 3.5 * t) * idx
    return np.sin(2 * np.pi * freq * t + mod) * np.exp(-t * (3.2 / dur) * 1.2) * np.clip(t / 0.002, 0, 1)


def pluck(freq: float, dur: float = 0.8, bright: float = 0.6, rng=None) -> np.ndarray:
    """Corde pincée (Karplus-Strong) : les fils du Marionnettiste."""
    rng = rng or np.random.default_rng(8)
    n = n_of(dur)
    p = max(2, int(SR / freq))
    buf = rng.uniform(-1, 1, p)
    buf = lowpass(buf, 2000 + 9000 * bright) if p > 8 else buf
    out = np.zeros(n)
    damp = 0.996
    for i in range(n):
        j = i % p
        out[i] = buf[j]
        buf[j] = damp * 0.5 * (buf[j] + buf[(j + 1) % p])
    return out


def chirp_bubble(f0: float, dur: float, rise: float = 2.5) -> np.ndarray:
    """Bulle : sinus bref dont la fréquence remonte (eau, peinture)."""
    t = t_axis(dur)
    f = f0 * (1 + rise * t / dur)
    return np.sin(phase(f)) * np.exp(-t * (6 / dur))


def bubbles(dur=1.0, rate=40, lo=300, hi=1400, rng=None) -> np.ndarray:
    rng = rng or np.random.default_rng(9)
    out = np.zeros(n_of(dur) + n_of(0.08))
    for _ in range(int(rate * dur)):
        i = rng.integers(0, n_of(dur))
        b = chirp_bubble(rng.uniform(lo, hi), rng.uniform(0.02, 0.06))
        out[i:i + len(b)] += b * rng.uniform(0.2, 1)
    return out


def shimmer(dur=1.0, lo=2500, hi=7000, rate=30, rng=None, decay=2.0) -> np.ndarray:
    """Scintillement : pluie de petites notes aiguës (étoiles, magie)."""
    rng = rng or np.random.default_rng(10)
    out = np.zeros(n_of(dur) + n_of(0.3))
    for _ in range(int(rate * dur)):
        tm = rng.uniform(0, dur)
        b = bell(rng.uniform(lo, hi), 0.25, 0.4) * math.exp(-tm * decay)
        i = n_of(tm)
        out[i:i + len(b)] += b * rng.uniform(0.2, 0.7)
    return out


def formant_voice(freq_curve: np.ndarray, vowels: list[tuple[float, float, float]],
                  detune=(-0.06, 0.0, 0.05)) -> np.ndarray:
    """Chœur spectral : dents de scie désaccordées passées dans des formants (voix d'outre-tombe)."""
    src = sum(saw(freq_curve * (2 ** (d / 12))) for d in detune) / len(detune)
    out = np.zeros_like(src)
    for f, w, g in vowels:
        out += g * moving_filter(src, f, w, resonance=0.8)
    return out


def ensure_len(x: np.ndarray, dur: float) -> np.ndarray:
    n = n_of(dur)
    return x[:n] if len(x) >= n else np.concatenate([x, np.zeros(n - len(x))])


def master(x: np.ndarray, sat: float = 1.6, peak_db: float = -0.8, tail: float = 0.04) -> np.ndarray:
    """Coupe le sous-grave inaudible, sature légèrement, normalise, fond de fin."""
    x = highpass(x, 38, 2)
    x = x / (np.max(np.abs(x)) + 1e-9)
    x = drive(x, sat)
    # retire le silence final
    thr = 10 ** (-60 / 20)
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx):
        x = x[: min(len(x), idx[-1] + n_of(0.01))]
    x = x / (np.max(np.abs(x)) + 1e-9) * 10 ** (peak_db / 20)
    return fade(x, 0.0008, tail)


# ============================================================
#  SONS — COMMUNS
# ============================================================

def s_hit_light(rng):
    """Coup léger : claque sèche + petit boum."""
    body = thump(rng.uniform(170, 200), 70, 0.22, drop=30, click=0.9, rng=rng)
    slap = crack(0.06, 1200, 7000, 70, rng)
    snap = crack(0.03, 4000, 12000, 120, rng)
    return master(mix((1.0, body), (0.8, slap), (0.4, snap)), sat=2.2)


def s_hit_heavy(rng):
    """Coup lourd : impact grave, craquement, petite queue d'air."""
    body = thump(rng.uniform(140, 165), 58, 0.42, drop=20, click=1.0, rng=rng)
    slap = crack(0.10, 900, 6000, 38, rng)
    air = whoosh(0.25, 2500, 1500, 400, 0.05, 1.2, rng)
    return master(reverb(mix((1.0, body), (0.9, slap), (0.35, air)), 0.35, 0.18), sat=2.6)


def s_hit_smash(rng):
    """Coup critique (haut %) : impact massif + « ting » brillant qui annonce l'éjection."""
    body = thump(130, 38, 0.7, drop=14, click=1.0, rng=rng)
    slap = crack(0.14, 700, 8000, 26, rng)
    ting = metal_ring(rng.uniform(1300, 1450), 0.9, 0.8) * 0.5
    zing = sine(curve(0.5, [(0, 2400), (0.5, 5200)], log=True)) * env_ad(0.5, 0.005, 9) * 0.25
    x = mix((1.0, body), (0.9, slap), (0.6, ting), (1.0, zing))
    return master(reverb(x, 0.6, 0.22), sat=2.8)


def s_launch(rng):
    """Éjection : souffle qui s'éloigne en descendant (effet Doppler)."""
    w = whoosh(0.7, 3500, 2600, 300, 0.12, 0.8, rng)
    tone = sine(curve(0.7, [(0, 900), (0.7, 300)], log=True)) * env_ad(0.7, 0.02, 5) * 0.15
    return master(mix((1.0, w), (1.0, tone)), sat=1.4)


def s_ko(rng):
    """KO : explosion lointaine, souffle qui monte vers le ciel, étoile qui scintille."""
    boom = thump(110, 30, 1.4, drop=8, click=1.0, rng=rng)
    blast = lowpass(noise(1.2, rng), 2200) * env_ad(1.2, 0.002, 5)
    rise = whoosh(1.1, 300, 4500, 6000, 0.85, 0.7, rng)
    star = mix(bell(1568, 1.4), (0.7, bell(2093, 1.4)), (0.5, bell(3136, 1.2)), offsets=[0, 0.05, 0.1])
    sparkle = shimmer(1.0, 3000, 8000, 35, rng, 1.5)
    x = mix((1.0, boom), (0.7, blast), (0.6, rise), (0.45, star), (0.3, sparkle), offsets=[0, 0, 0.1, 0.75, 0.8])
    return master(reverb(x, 1.6, 0.3), sat=2.0)


def s_ultimate_ready(rng):
    """Ultime prêt : arpège montant de cloches dorées sur un accord tenu, avec scintillement."""
    notes = [523.25, 659.25, 783.99, 1046.5, 1318.5]
    arp = mix(*[(1.0 - i * 0.08, bell(f, 1.2, 0.8)) for i, f in enumerate(notes)],
              offsets=[i * 0.07 for i in range(len(notes))])
    pad_f = 261.63
    pad = (saw(pad_f, 1.4, 12) + saw(pad_f * 1.5, 1.4, 12) * 0.7 + saw(pad_f * 2.0, 1.4, 12) * 0.5)
    pad = lowpass(pad, 2500) * curve(1.4, [(0, 0), (0.15, 1), (1.4, 0)]) * 0.25
    sparkle = shimmer(1.0, 3500, 8000, 30, rng, 2.0)
    return master(reverb(mix((0.8, arp), (1.0, pad), (0.3, sparkle), offsets=[0, 0, 0.3]), 1.2, 0.3), sat=1.3)


def s_double_jump(rng):
    """Double saut : petit souffle d'air vers le haut."""
    w = whoosh(0.28, 600, 2800, 1800, 0.35, 0.9, rng)
    pop = sine(curve(0.12, [(0, 300), (0.12, 900)], log=True)) * env_ad(0.12, 0.003, 30) * 0.4
    return master(mix((1.0, w), (1.0, pop)), sat=1.4)


# ============================================================
#  BERSERKER — acier, feu, fureur
# ============================================================

def s_axe_throw(rng):
    """Hache lancée : tourbillon d'air (battement) + son métallique de départ."""
    w = whoosh(0.6, 700, 1600, 900, 0.3, 0.6, rng, rotate=11)
    ring = metal_ring(rng.uniform(600, 700), 0.4, 0.5) * 0.25
    return master(mix((1.0, w), (1.0, ring)), sat=1.6)


def s_axe_hit(rng):
    """Hache qui frappe : tranchant (craquement) + choc sourd + acier qui vibre."""
    chop = crack(0.08, 1500, 9000, 50, rng)
    body = thump(180, 60, 0.3, drop=25, click=1.0, rng=rng)
    ring = metal_ring(rng.uniform(780, 880), 0.9, 1.0)
    return master(reverb(mix((1.0, chop), (1.0, body), (0.45, ring)), 0.4, 0.15), sat=2.4)


def s_leap(rng):
    """Saut du Guerrier : décollage puissant, poussière et souffle qui monte."""
    push = thump(120, 50, 0.3, drop=20, click=0.4, rng=rng)
    w = whoosh(0.55, 300, 1800, 900, 0.4, 0.8, rng)
    dust = debris(0.4, 40, rng, 500, 3000, 6)
    return master(mix((0.8, push), (1.0, w), (0.3, dust)), sat=1.8)


def s_leap_land(rng):
    """Atterrissage : énorme impact au sol, grondement, cailloux qui retombent."""
    boom = thump(120, 32, 1.0, drop=12, click=1.0, rng=rng)
    slam = crack(0.2, 300, 4000, 18, rng)
    rum = rumble(1.3, 120, rng, 2.8)
    rocks = debris(1.1, 70, rng, 700, 5000, 2.6)
    x = mix((1.0, boom), (0.8, slam), (0.7, rum), (0.5, rocks), offsets=[0, 0, 0.01, 0.06])
    return master(reverb(x, 0.9, 0.2), sat=2.6)


def s_rage(rng):
    """Rage : rugissement (accord saturé qui monte), embrasement, coup de tambour de guerre."""
    dur = 1.8
    f = curve(dur, [(0, 55), (0.25, 82), (dur, 73)], log=True)
    roar = saw(f, None, 30) + saw(f * 1.5, None, 30) * 0.8 + saw(f * 1.007, None, 30)
    roar = moving_filter(roar, curve(dur, [(0, 300), (0.3, 1500), (dur, 500)], log=True), 1.2, resonance=0.6)
    roar = drive(roar / (np.max(np.abs(roar)) + 1e-9), 4) * curve(dur, [(0, 0), (0.12, 1), (1.2, 0.7), (dur, 0)])
    fire = whoosh(1.4, 200, 1800, 500, 0.25, 1.4, rng) + crackle(1.4, 60, rng) * 0.4
    drum = thump(90, 40, 0.8, drop=10, click=1.0, rng=rng)
    x = mix((0.7, roar), (0.6, fire), (1.0, drum), offsets=[0, 0.05, 0])
    return master(reverb(x, 1.2, 0.25), sat=2.2)


def s_rage_crackle(rng):
    """Flammes de la Rage : bouffée de feu crépitante."""
    c = crackle(0.5, 80, rng)
    w = whoosh(0.5, 200, 900, 300, 0.3, 1.2, rng)
    return master(mix((0.7, c), (1.0, w)), sat=1.5)


def s_rage_end(rng):
    """Fin de rage : le feu s'éteint en sifflant."""
    hiss = moving_filter(noise(1.0, rng), curve(1.0, [(0, 4000), (1.0, 1200)], log=True), 0.7)
    hiss *= curve(1.0, [(0, 0), (0.05, 1), (1.0, 0)])
    sigh = saw(curve(1.0, [(0, 110), (1.0, 60)], log=True), None, 12)
    sigh = lowpass(sigh, 600) * env_ad(1.0, 0.05, 3) * 0.4
    return master(mix((1.0, hiss), (1.0, sigh)), sat=1.3)


# ============================================================
#  FAUCHEUR — vent spectral, cristal, outre-tombe
# ============================================================

def s_scythe(rng):
    """Coup de faux (ruée de la Moisson) : large coup de vent tranchant + plainte spectrale."""
    w = whoosh(0.5, 900, 3200, 1200, 0.35, 0.55, rng)
    ghost = sine(curve(0.7, [(0, 880), (0.2, 1320), (0.7, 990)], log=True))
    ghost = ghost * (1 + 0.3 * sine(6.0, 0.7)) * env_ad(0.7, 0.04, 4) * 0.25
    ghost2 = sine(curve(0.7, [(0, 885), (0.2, 1330), (0.7, 1000)], log=True)) * env_ad(0.7, 0.04, 4) * 0.2
    return master(reverb(mix((1.0, w), (1.0, ghost), (1.0, ghost2)), 0.9, 0.3), sat=1.5)


def s_crystal_throw(rng):
    """Faux de cristal lancée : souffle vitreux + tintement de cristal."""
    w = whoosh(0.5, 1500, 4500, 2000, 0.25, 0.5, rng, rotate=9)
    c = crystal(rng.uniform(1700, 1900), 0.9) * 0.5
    return master(reverb(mix((0.8, w), (1.0, c)), 0.8, 0.3), sat=1.3)


def s_crystal_teleport(rng):
    """Téléportation : aspiration inversée, « vwoop » qui monte, éclat de cristal."""
    rev = whoosh(0.4, 500, 5000, 5000, 0.97, 0.8, rng)
    vw = sine(curve(0.35, [(0, 200), (0.35, 1800)], log=True)) * curve(0.35, [(0, 0), (0.3, 1), (0.35, 0)]) * 0.5
    c = crystal(2100, 1.1)
    sp = shimmer(0.6, 4000, 9000, 25, rng, 3)
    x = mix((0.7, rev), (1.0, vw), (0.6, c), (0.3, sp), offsets=[0, 0.05, 0.38, 0.4])
    return master(reverb(x, 1.0, 0.3), sat=1.4)


def s_dimension_enter(rng):
    """Entrée dans la dimension : souffle inversé qui aspire, chœur d'outre-tombe, coup sourd."""
    dur = 2.6
    suck = whoosh(1.0, 300, 3000, 3000, 0.98, 1.0, rng)
    f = curve(dur, [(0, 110), (1.0, 98), (dur, 92)], log=True)
    choir = formant_voice(f, [(600, 0.25, 1.0), (1000, 0.25, 0.6), (2500, 0.3, 0.3)])
    choir += formant_voice(f * 1.5, [(400, 0.25, 0.8), (800, 0.25, 0.5)]) * 0.6
    choir = choir / (np.max(np.abs(choir)) + 1e-9) * curve(dur, [(0, 0), (1.0, 0), (1.3, 1), (dur, 0)])
    drop = thump(80, 28, 1.4, drop=6, click=0.6, rng=rng)
    sub = sine(curve(dur, [(0, 50), (dur, 38)])) * curve(dur, [(0, 0), (1.0, 0), (1.1, 1), (dur, 0)]) * 0.5
    x = mix((0.8, suck), (0.6, choir), (1.0, drop), (1.0, sub), offsets=[0, 0, 1.0, 0])
    return master(reverb(x, 2.0, 0.4, 3500), sat=1.6)


def s_dimension_exit(rng):
    """Sortie de dimension : éclatement (verre spectral), souffle, coup grave."""
    shatter = debris(0.9, 140, rng, 3000, 12000, 4) * 1.4
    c = mix(crystal(1250, 1.2), (0.6, crystal(1870, 1.0)))
    burst = whoosh(0.6, 4000, 1500, 400, 0.05, 1.0, rng)
    boom = thump(110, 35, 0.8, drop=12, click=1.0, rng=rng)
    x = mix((0.7, shatter), (0.5, c), (0.8, burst), (1.0, boom))
    return master(reverb(x, 1.3, 0.3), sat=2.0)


def s_soul_mark(rng):
    """Marque d'âme : glas cristallin en triton, chuchotement qui descend, scintillement."""
    toll = mix(bell(622, 1.3, 0.5), (0.8, bell(880, 1.3, 0.5)), (0.5, crystal(1750, 1.0)))
    f = curve(0.9, [(0, 330), (0.9, 220)], log=True)
    whisper = moving_filter(noise(0.9, rng), curve(0.9, [(0, 2600), (0.9, 900)], log=True), 0.6)
    whisper = whisper * curve(0.9, [(0, 0), (0.08, 1), (0.9, 0)]) ** 1.3
    voice = formant_voice(f, [(700, 0.3, 1.0), (1100, 0.3, 0.6)]) * curve(0.9, [(0, 0), (0.1, 1), (0.9, 0)])
    voice = voice / (np.max(np.abs(voice)) + 1e-9)
    sp = shimmer(0.8, 4000, 9000, 20, rng, 3)
    x = mix((1.0, toll), (0.45, whisper), (0.25, voice), (0.3, sp), offsets=[0, 0.02, 0.03, 0.05])
    return master(reverb(x, 1.4, 0.35), sat=1.3)


def s_scythe_return(rng):
    """Demi-tour de la Faux Spectrale : souffle tournoyant qui s'inverse, plainte qui remonte."""
    w = whoosh(0.7, 2400, 700, 2600, 0.45, 0.6, rng, rotate=11)
    ghost = sine(curve(0.7, [(0, 1100), (0.35, 700), (0.7, 1250)], log=True)) * env_ad(0.7, 0.05, 3.5) * 0.3
    ghost2 = sine(curve(0.7, [(0, 1108), (0.35, 706), (0.7, 1262)], log=True)) * env_ad(0.7, 0.05, 3.5) * 0.25
    return master(reverb(mix((1.0, w), (1.0, ghost), (1.0, ghost2)), 0.9, 0.3), sat=1.4)


def s_harvest(rng):
    """Moisson : aspiration éclair (disparition), puis double taille de faux et lame qui chante."""
    blink = whoosh(0.22, 600, 6000, 6000, 0.95, 0.8, rng)
    vw = sine(curve(0.2, [(0, 1600), (0.2, 300)], log=True)) * curve(0.2, [(0, 0), (0.05, 1), (0.2, 0)]) * 0.5
    slash1 = whoosh(0.32, 900, 4200, 1300, 0.3, 0.5, rng)
    slash2 = whoosh(0.32, 800, 3800, 1100, 0.3, 0.5, rng)
    blade = metal_ring(980, 1.1, 0.8) * 0.6
    boom = thump(120, 40, 0.5, drop=14, click=0.8, rng=rng)
    x = mix((0.8, blink), (0.7, vw), (1.0, slash1), (0.8, slash2), (0.5, blade), (0.9, boom),
            offsets=[0, 0, 0.16, 0.26, 0.2, 0.2])
    return master(reverb(x, 1.1, 0.3), sat=1.9)


def s_coup_de_grace(rng):
    """
    Coup de grâce (calé sur la cible figée 0,6 s) : glas grave, chœur qui monte en aspirant,
    puis à 0,6 s la faux géante : taille énorme, détonation, verre d'âme qui éclate.
    """
    strike = 0.6
    toll = modal([98 * r for r in (1.0, 2.0, 2.4, 3.0, 4.2, 5.4)], [1.2, 1.6, 2.0, 2.6, 3.4, 4.5],
                 [1, 0.6, 0.55, 0.4, 0.3, 0.2], 2.6)
    f = curve(strike, [(0, 92), (strike, 138)], log=True)
    choir = formant_voice(f, [(600, 0.25, 1.0), (1000, 0.25, 0.6), (2500, 0.3, 0.3)])
    choir = choir / (np.max(np.abs(choir)) + 1e-9) * curve(strike, [(0, 0.1), (strike, 1)]) ** 1.5
    suck = whoosh(strike, 300, 5000, 5000, 0.98, 0.9, rng)
    slash = whoosh(0.5, 700, 5200, 900, 0.2, 0.45, rng)
    boom = thump(100, 28, 1.3, drop=8, click=1.0, rng=rng)
    shatter = debris(0.9, 160, rng, 3000, 12000, 4)
    glass = mix(crystal(1250, 1.4), (0.6, crystal(1870, 1.2)))
    x = mix((0.9, toll), (0.55, choir), (0.6, suck), (1.0, slash), (1.0, boom), (0.6, shatter), (0.45, glass),
            offsets=[0, 0, 0, strike - 0.05, strike, strike, strike])
    return master(reverb(x, 2.0, 0.35, 4000), sat=2.2)


def s_soul_burst(rng):
    """Explosion d'âmes : coup sourd, souffle qui s'étend, cri d'âmes qui s'échappent."""
    boom = thump(105, 32, 1.0, drop=10, click=0.9, rng=rng)
    wave = whoosh(0.9, 3500, 1200, 300, 0.08, 1.0, rng)
    f = curve(1.0, [(0, 180), (1.0, 120)], log=True)
    wail = formant_voice(f, [(800, 0.3, 1.0), (1200, 0.3, 0.6)])
    wail = wail / (np.max(np.abs(wail)) + 1e-9) * env_ad(1.0, 0.03, 3.5)
    sp = shimmer(1.0, 3000, 8000, 30, rng, 2)
    x = mix((1.0, boom), (0.8, wave), (0.35, wail), (0.3, sp), offsets=[0, 0, 0.02, 0.05])
    return master(reverb(x, 1.6, 0.35), sat=1.9)


def s_heartbeat(rng):
    """Battement de cœur (dimension des âmes) : « boum-boum » grave et étouffé."""
    lub = lowpass(thump(70, 38, 0.35, drop=10, click=0.0, mid=0.3), 300)
    dub = lowpass(thump(80, 42, 0.3, drop=12, click=0.0, mid=0.3), 300)
    x = mix((1.0, lub), (0.75, dub), offsets=[0, 0.2])
    return master(reverb(x, 0.6, 0.15, 1500), sat=1.2)


# ============================================================
#  COLOSSE — pierre, séisme, poids
# ============================================================

def s_stomp_up(rng):
    """Bond du Piétinement : effort lourd, souffle grave qui monte."""
    w = whoosh(0.6, 150, 900, 600, 0.6, 1.0, rng)
    push = thump(100, 40, 0.35, drop=15, click=0.3, rng=rng)
    return master(mix((1.0, w), (0.8, push)), sat=1.8)


def s_stomp_land(rng):
    """Impact du Piétinement : sol qui éclate, roche, grondement."""
    boom = thump(105, 28, 1.2, drop=10, click=1.0, rng=rng)
    smash = crack(0.25, 200, 3500, 14, rng)
    rocks = debris(1.2, 90, rng, 500, 4500, 2.4)
    rum = rumble(1.5, 100, rng, 2.2)
    x = mix((1.0, boom), (0.9, smash), (0.6, rocks), (0.8, rum), offsets=[0, 0, 0.05, 0.02])
    return master(reverb(x, 1.0, 0.2, 3000), sat=2.8)


def s_cyclone(rng):
    """Cyclone de Pierre : vortex qui tourne de plus en plus vite, roches qui raclent."""
    dur = 1.9
    rate = curve(dur, [(0, 2.5), (dur, 9)])
    swirl_c = 500 + 900 * (0.5 + 0.5 * np.sin(phase(rate)))
    swirl = moving_filter(noise(dur, rng), swirl_c * curve(dur, [(0, 0.7), (dur, 1.4)]), 0.6, resonance=0.5)
    swirl *= curve(dur, [(0, 0), (0.25, 0.8), (1.6, 1), (dur, 0.6)])
    grind = debris(dur, 120, rng, 400, 3000, 0.3) * 0.6
    rum = rumble(dur, 90, rng, 0.2) * curve(dur, [(0, 0.2), (dur, 1)])
    return master(mix((1.0, swirl), (0.6, grind), (0.8, rum)), sat=1.8, tail=0.15)


def s_cyclone_end(rng):
    """Fin du Cyclone : explosion de roche projetée."""
    boom = thump(120, 32, 1.0, drop=12, click=1.0, rng=rng)
    blast = lowpass(noise(0.8, rng), 3000) * env_ad(0.8, 0.002, 6)
    rocks = debris(1.3, 120, rng, 600, 6000, 2.2)
    x = mix((1.0, boom), (0.8, blast), (0.7, rocks), offsets=[0, 0, 0.08])
    return master(reverb(x, 1.0, 0.22), sat=2.6)


def s_seisme(rng):
    """Séisme : sifflement d'un poing géant qui tombe du ciel puis s'écrase."""
    fall = sine(curve(0.4, [(0, 1600), (0.4, 300)], log=True)) * curve(0.4, [(0, 0), (0.3, 1), (0.4, 0)]) * 0.35
    air = whoosh(0.4, 3000, 1200, 300, 0.85, 0.8, rng)
    boom = thump(95, 26, 1.6, drop=8, click=1.0, rng=rng)
    smash = crack(0.3, 150, 3000, 12, rng)
    rum = rumble(1.8, 90, rng, 1.6)
    x = mix((1.0, fall), (0.8, air), (1.0, boom), (0.9, smash), (0.9, rum), offsets=[0, 0, 0.2, 0.2, 0.22])
    return master(reverb(x, 1.4, 0.25, 2500), sat=3.0)


def s_seisme_wave(rng):
    """Vague du Séisme : la terre se soulève (grondement montant + craquement)."""
    rum = rumble(1.0, 110, rng, 2.5)
    lift = moving_filter(noise(0.6, rng), curve(0.6, [(0, 120), (0.6, 600)], log=True), 0.8)
    lift *= curve(0.6, [(0, 0), (0.15, 1), (0.6, 0)])
    boom = thump(90, 30, 0.8, drop=12, click=0.8, rng=rng)
    rocks = debris(0.8, 60, rng, 600, 4000, 3)
    return master(mix((0.9, rum), (0.7, lift), (1.0, boom), (0.5, rocks)), sat=2.6)


def s_seisme_final(rng):
    """Vague finale : énorme déflagration tellurique."""
    boom = thump(85, 24, 2.0, drop=6, click=1.0, rng=rng)
    blast = lowpass(noise(1.4, rng), 2500) * env_ad(1.4, 0.003, 3.5)
    rocks = debris(1.8, 130, rng, 500, 6000, 1.8)
    rum = rumble(2.2, 80, rng, 1.3)
    x = mix((1.0, boom), (0.8, blast), (0.6, rocks), (1.0, rum), offsets=[0, 0, 0.1, 0])
    return master(reverb(x, 1.8, 0.28, 2500), sat=3.0)


# ============================================================
#  MARIONNETTISTE — bois, fils, théâtre
# ============================================================

def wood_knock(f=520.0, rng=None) -> np.ndarray:
    """Claquement de bois (pantin)."""
    m = modal([f, f * 2.6, f * 4.1], [40, 60, 90], [1, 0.5, 0.25], 0.18, 0.0008)
    return mix(m, (0.6, crack(0.02, 1500, 6000, 150, rng)))


def s_puppet_throw(rng):
    """Pantin lancé : fil qui se déroule (corde qui glisse) + claquement de bois."""
    zip_ = moving_filter(noise(0.4, rng), curve(0.4, [(0, 1500), (0.4, 4000)], log=True), 0.35, resonance=1.0)
    zip_ *= env_ad(0.4, 0.01, 5)
    twang = pluck(rng.uniform(190, 215), 0.8, 0.7, rng)
    knock = wood_knock(rng.uniform(480, 560), rng)
    x = mix((0.5, zip_), (0.7, twang), (1.0, knock), offsets=[0, 0.02, 0])
    return master(reverb(x, 0.6, 0.2), sat=1.6)


def s_puppet_recall(rng):
    """Rappel : fil qui se rembobine (glissando montant) puis le pantin claque dans la main."""
    f = curve(0.45, [(0, 150), (0.45, 600)], log=True)
    reel = saw(f, None, 10) * (0.5 + 0.5 * square(curve(0.45, [(0, 25), (0.45, 60)]))) * 0.25
    reel = bandpass(reel, 300, 4000) * curve(0.45, [(0, 0), (0.05, 1), (0.45, 0.6)])
    knock = wood_knock(600, rng)
    x = mix((1.0, reel), (1.0, knock), offsets=[0, 0.42])
    return master(x, sat=1.6)


def s_puppet_land(rng):
    """Pantin posé : deux claquements de bois."""
    x = mix((1.0, wood_knock(rng.uniform(450, 520), rng)), (0.6, wood_knock(rng.uniform(560, 640), rng)),
            offsets=[0, 0.07])
    return master(x, sat=1.4)


def s_swap(rng):
    """Permutation : tour de magie — bouffée de fumée, pizzicato de fils, étoiles."""
    poof = lowpass(noise(0.4, rng), 2500) * env_ad(0.4, 0.004, 12)
    vw = sine(curve(0.25, [(0, 300), (0.12, 1400), (0.25, 500)], log=True)) * env_ad(0.25, 0.01, 10) * 0.4
    p1 = pluck(392, 0.6, 0.8, rng)
    p2 = pluck(587.3, 0.6, 0.8, rng)
    sp = shimmer(0.6, 3000, 8000, 30, rng, 3)
    x = mix((1.0, poof), (1.0, vw), (0.6, p1), (0.6, p2), (0.35, sp), offsets=[0, 0, 0.03, 0.1, 0.08])
    return master(reverb(x, 0.9, 0.3), sat=1.8)


def s_guignol(rng):
    """Grand Guignol : rideau qui s'ouvre, boîte à musique inquiétante, roulement de tambour."""
    curtain = whoosh(0.7, 300, 1400, 400, 0.4, 1.2, rng)
    # boîte à musique en mineur, qui ralentit
    melody = [(0.00, 987.8), (0.18, 1174.7), (0.36, 1318.5), (0.54, 1244.5), (0.78, 987.8),
              (1.02, 880.0), (1.30, 739.99), (1.62, 659.25)]
    box = mix(*[(0.8, bell(f, 1.0, 1.4)) for _, f in melody], offsets=[o for o, _ in melody])
    # roulement de caisse claire qui enfle
    roll_dur = 2.0
    roll = np.zeros(n_of(roll_dur) + n_of(0.1))
    tm = 0.0
    while tm < roll_dur:
        k = crack(0.05, 1500, 7000, 60, rng) * (0.2 + 0.8 * tm / roll_dur)
        i = n_of(tm)
        roll[i:i + len(k)] += k
        tm += 0.045
    hit = thump(110, 40, 0.6, drop=14, click=1.0, rng=rng)
    x = mix((0.8, curtain), (0.55, box), (0.35, roll), (1.0, hit), offsets=[0, 0.25, 0.4, 2.4])
    return master(reverb(x, 1.5, 0.3), sat=1.6)


def s_guignol_boom(rng):
    """Explosion du Grand Guignol : grosse détonation festive, confettis, sifflets et pétards."""
    boom = thump(115, 30, 1.2, drop=10, click=1.0, rng=rng)
    blast = lowpass(noise(0.8, rng), 3500) * env_ad(0.8, 0.002, 6)
    pops = np.zeros(n_of(1.3))
    for _ in range(14):
        tm = rng.uniform(0.15, 1.0)
        k = crack(0.04, 2000, 9000, 90, rng)
        i = n_of(tm)
        pops[i:i + len(k)] += k * rng.uniform(0.3, 0.8)
    whistle = sine(curve(0.8, [(0, 2600), (0.8, 1100)], log=True)) * env_ad(0.8, 0.02, 3) * 0.2
    sp = shimmer(1.2, 2500, 7000, 40, rng, 1.2)
    x = mix((1.0, boom), (0.7, blast), (0.6, pops), (1.0, whistle), (0.35, sp), offsets=[0, 0, 0, 0.1, 0.2])
    return master(reverb(x, 1.4, 0.28), sat=2.4)


def s_string_hit(rng):
    """Le fil fouette une cible : corde tendue qui claque."""
    p = pluck(rng.uniform(140, 170), 0.5, 1.0, rng)
    snap = crack(0.04, 2000, 9000, 90, rng)
    return master(mix((1.0, p), (0.7, snap)), sat=2.0)


def s_grapple(rng):
    """Saut de Pantin : le fil se tend d'un coup (corde grave qui vibre), sifflement qui file vers l'avant."""
    twang = mix(pluck(98, 0.9, 0.55, rng), (0.6, pluck(147, 0.8, 0.5, rng)))
    snap = crack(0.04, 1200, 4500, 90, rng)
    zip_ = moving_filter(noise(0.55, rng), curve(0.55, [(0, 700), (0.55, 2600)], log=True), 0.35, resonance=1.2)
    zip_ *= curve(0.55, [(0, 0), (0.1, 1), (0.55, 0)])
    whoosh_ = whoosh(0.5, 500, 2600, 1200, 0.5, 0.7, rng)
    x = mix((1.0, twang), (0.8, snap), (0.7, zip_), (0.6, whoosh_), offsets=[0, 0, 0.03, 0.08])
    return master(reverb(x, 0.8, 0.22), sat=1.8)


def s_puppet_slam(rng):
    """Atterrissage près du pantin : gros choc de bois sur la scène, poussière, petit « ta-da »."""
    boom = thump(130, 45, 0.6, drop=16, click=0.6, rng=rng)
    knock = mix(wood_knock(300, rng), (0.7, wood_knock(410, rng)), offsets=[0, 0.03])
    dust = lowpass(noise(0.6, rng), 1800) * env_ad(0.6, 0.004, 7) * 0.6
    tada = mix(bell(784, 0.8, 0.5), (0.8, bell(1175, 0.9, 0.5)), offsets=[0, 0.09])
    x = mix((1.0, boom), (1.0, knock), (0.7, dust), (0.35, tada), offsets=[0, 0, 0.01, 0.12])
    return master(reverb(x, 1.0, 0.25), sat=2.0)


def s_collision(rng):
    """Collision en plein vol : fracas de bois, coup énorme, cymbale, étoiles qui tintent."""
    boom = thump(115, 32, 1.0, drop=10, click=1.0, rng=rng)
    splinter = debris(0.7, 120, rng, 1200, 6000, 6)
    knocks = mix(wood_knock(260, rng), (0.8, wood_knock(350, rng)), (0.6, wood_knock(470, rng)), offsets=[0, 0.02, 0.05])
    cym = cymbal(1.2, rng, 3.0) * 0.5
    stars = mix(bell(1568, 1.0, 0.6), (0.7, bell(2093, 1.0, 0.6)), (0.5, bell(2637, 0.9, 0.6)), offsets=[0, 0.06, 0.12])
    x = mix((1.0, boom), (0.9, splinter), (1.0, knocks), (0.6, cym), (0.4, stars), offsets=[0, 0, 0, 0.01, 0.2])
    return master(reverb(x, 1.3, 0.28), sat=2.3)


def _brass(freq, dur, rng):
    """Note de cuivre : dent de scie filtrée qui s'ouvre, léger vibrato, attaque soufflée."""
    vib = freq * (1 + 0.006 * np.sin(2 * np.pi * 5.5 * t_axis(dur)) * np.clip(t_axis(dur) / 0.25, 0, 1))
    tone = saw(vib, None, 18)
    bright = lowpass(tone, 2600) * 0.7 + lowpass(tone, 900) * 0.5
    env = np.minimum(1, t_axis(dur) / 0.03) * np.exp(-t_axis(dur) * 1.2)
    env *= np.clip((dur - t_axis(dur)) / 0.08, 0, 1)
    breath = lowpass(noise(dur, rng), 3000) * env_ad(dur, 0.005, 40) * 0.15
    return bright * env + breath


def s_announce(rng):
    """Annonce de l'organisation : petite fanfare de cuivres (do-mi-sol-do) et éclat de cloches."""
    notes = [(0.00, 392.0, 0.14), (0.13, 523.25, 0.14), (0.26, 659.25, 0.14), (0.39, 783.99, 0.9)]
    lead = mix(*[(1.0, _brass(f, d, rng)) for _, f, d in notes], offsets=[o for o, _, _ in notes])
    harmony = mix((0.6, _brass(523.25, 0.9, rng)), (0.5, _brass(659.25, 0.9, rng)), offsets=[0, 0])
    bells = mix(bell(1567.98, 1.2, 1.0), (0.7, bell(2093.0, 1.2, 1.0)), offsets=[0, 0.04])
    sp = shimmer(1.0, 3000, 8000, 30, rng, 2.0)
    x = mix((1.0, lead), (0.7, harmony), (0.35, bells), (0.25, sp), offsets=[0, 0.39, 0.39, 0.42])
    return master(reverb(x, 1.2, 0.28), sat=1.5)


def s_ballet_start(rng):
    """Ballet des pantins : rideau qui s'ouvre, valse de boîte à musique, trois claquements de bois."""
    curtain = whoosh(0.6, 300, 1300, 450, 0.4, 1.1, rng)
    # petite valse en majeur : un-deux-trois, qui monte
    melody = [(0.00, 783.99), (0.16, 987.77), (0.32, 1174.66), (0.52, 1567.98), (0.68, 1318.51), (0.84, 1174.66)]
    box = mix(*[(0.8, bell(f, 0.9, 1.2)) for _, f in melody], offsets=[o for o, _ in melody])
    knocks = mix(wood_knock(520, rng), (0.9, wood_knock(600, rng)), (0.8, wood_knock(690, rng)),
                 offsets=[0.0, 0.16, 0.32])
    sp = shimmer(1.0, 3000, 8000, 28, rng, 2.2)
    x = mix((0.7, curtain), (0.55, box), (0.8, knocks), (0.3, sp), offsets=[0, 0.12, 0.1, 0.3])
    return master(reverb(x, 1.3, 0.3), sat=1.6)


def s_puppet_pounce(rng):
    """Un pantin bondit : grincement d'articulation en bois puis fil qui file."""
    creak = saw(curve(0.18, [(0, rng.uniform(170, 200)), (0.18, rng.uniform(260, 300))]), None, 8)
    creak = bandpass(creak, 400, 3000) * (0.5 + 0.5 * square(curve(0.18, [(0, 45), (0.18, 70)]))) * env_ad(0.18, 0.01, 8) * 0.35
    zip_ = moving_filter(noise(0.35, rng), curve(0.35, [(0, 900), (0.35, 3000)], log=True), 0.35, resonance=1.0)
    zip_ *= curve(0.35, [(0, 0), (0.08, 1), (0.35, 0)])
    knock = wood_knock(rng.uniform(560, 640), rng)
    x = mix((1.0, creak), (0.6, zip_), (0.7, knock), offsets=[0, 0.08, 0])
    return master(reverb(x, 0.6, 0.18), sat=1.6)


def s_puppet_bind(rng):
    """Un pantin attrape sa cible : choc de bois puis fil qui se tend (corde grave qui vibre)."""
    hitk = mix(wood_knock(rng.uniform(380, 430), rng), (0.7, thump(150, 60, 0.25, drop=20, click=0.5, rng=rng)))
    twang = mix(pluck(rng.uniform(110, 125), 0.9, 0.6, rng), (0.5, pluck(rng.uniform(165, 185), 0.8, 0.5, rng)))
    snap = crack(0.03, 1200, 4500, 100, rng)
    x = mix((1.0, hitk), (0.9, twang), (0.5, snap), offsets=[0, 0.05, 0.05])
    return master(reverb(x, 0.7, 0.2), sat=1.8)


def s_puppet_pop(rng):
    """Pantin en garde qui explose : pétard sec, éclats de bois, confettis et petit grelot."""
    boom = thump(160, 55, 0.5, drop=16, click=0.9, rng=rng)
    splinter = debris(0.45, 90, rng, 1200, 5000, 7)
    pops = np.zeros(n_of(0.8))
    for _ in range(8):
        tm = rng.uniform(0.05, 0.5)
        k = crack(0.03, 1500, 6000, 100, rng)
        i = n_of(tm)
        pops[i:i + len(k)] += k * rng.uniform(0.25, 0.6)
    jingle = mix(bell(1318.5, 0.7, 0.6), (0.7, bell(1760, 0.6, 0.6)), offsets=[0, 0.05])
    x = mix((1.0, boom), (0.7, splinter), (0.5, pops), (0.35, jingle), offsets=[0, 0, 0.02, 0.08])
    return master(reverb(x, 1.0, 0.25), sat=2.1)


# ============================================================
#  PEINTRE — liquide, éclaboussures, pétillement
# ============================================================

def s_brush(rng):
    """Coup de pinceau : flic mouillé + petit sifflement."""
    flick = bandpass(noise(0.15, rng), 800, 5000) * env_ad(0.15, 0.002, 30)
    w = whoosh(0.3, 1200, 3000, 1500, 0.2, 0.6, rng)
    blip = chirp_bubble(rng.uniform(500, 650), 0.08, 3) * 0.5
    return master(mix((0.8, flick), (0.6, w), (1.0, blip)), sat=1.6)


def s_splat(rng):
    """Éclaboussure : impact mou et mouillé, gouttes qui retombent."""
    body = lowpass(noise(0.3, rng), 1400) * env_ad(0.3, 0.002, 14)
    squelch = moving_filter(noise(0.25, rng), curve(0.25, [(0, 400), (0.25, 1800)], log=True), 0.4, resonance=1.5)
    squelch *= env_ad(0.25, 0.005, 12)
    drops = bubbles(0.5, 40, 600, 1800, rng)
    thud = thump(120, 60, 0.2, drop=25, click=0.2, rng=rng)
    x = mix((1.0, body), (0.6, squelch), (0.35, drops), (0.8, thud), offsets=[0, 0, 0.05, 0])
    return master(x, sat=1.9)


def s_surf(rng):
    """Surf : déferlante qui roule (vague + écume pétillante)."""
    dur = 2.2
    wave = moving_filter(noise(dur, rng), curve(dur, [(0, 400), (0.4, 900), (dur, 600)], log=True), 1.0)
    wave *= (0.75 + 0.25 * np.sin(2 * np.pi * 1.7 * t_axis(dur))) * curve(dur, [(0, 0), (0.15, 1), (1.8, 0.9), (dur, 0)])
    foam = bandpass(noise(dur, rng), 3000, 8000) * 0.05 * curve(dur, [(0, 0), (0.2, 1), (dur, 0)])
    body = rumble(dur, 220, rng, 0.4) * curve(dur, [(0, 0), (0.2, 1), (dur, 0)]) * 0.6
    bub = bubbles(dur, 30, 400, 1200, rng) * 0.3
    return master(mix((1.0, wave), (1.0, foam), (1.0, bub), (1.0, body)), sat=1.5, tail=0.2)


def s_vaporize(rng):
    """Vaporisation : la peinture se met à bouillir et monte en sifflant."""
    dur = 1.4
    boil = bubbles(dur, 90, 300, 1600, rng)
    shape = curve(dur + 0.08, [(0, 0.3), (dur, 1), (dur + 0.08, 0)])
    boil *= np.pad(shape, (0, max(0, len(boil) - len(shape))))[: len(boil)]
    steam = moving_filter(noise(dur, rng), curve(dur, [(0, 1500), (dur, 6000)], log=True), 0.8)
    steam *= curve(dur, [(0, 0), (dur * 0.8, 1), (dur, 0.6)]) * 0.6
    rise = sine(curve(dur, [(0, 200), (dur, 900)], log=True)) * curve(dur, [(0, 0), (dur, 0.3)]) * 0.4
    return master(mix((1.0, boil), (1.0, steam), (1.0, rise)), sat=1.6)


def s_vaporize_burst(rng):
    """La vapeur éclate : explosion mouillée + pluie de gouttes."""
    boom = thump(120, 35, 0.9, drop=12, click=1.0, rng=rng)
    blast = lowpass(noise(0.6, rng), 2500) * env_ad(0.6, 0.002, 8)
    hiss = highpass(noise(1.0, rng), 3000) * env_ad(1.0, 0.01, 4) * 0.4
    rain = bubbles(1.0, 70, 700, 2200, rng) * 0.5
    x = mix((1.0, boom), (0.8, blast), (1.0, hiss), (1.0, rain), offsets=[0, 0, 0, 0.1])
    return master(reverb(x, 1.0, 0.22), sat=2.4)


def s_coup_de_maitre(rng):
    """Coup de Maître : claquement sec du pinceau (fouet), accord bref qui monte, frémissement."""
    snap = crack(0.08, 1800, 7000, 70, rng) * 1.1
    whip = whoosh(0.18, 700, 3800, 2200, 0.75, 0.5, rng)
    body = thump(170, 80, 0.25, drop=20, click=0.0, rng=rng, mid=0.4)
    chord = mix(bell(784, 0.9, 0.6), (0.8, bell(988, 0.9, 0.6)), (0.7, bell(1175, 0.9, 0.6)), offsets=[0, 0.03, 0.06])
    trem = bubbles(0.5, 50, 900, 2200, rng) * 0.4
    x = mix((0.8, whip), (1.0, snap), (0.6, body), (0.45, chord), (0.5, trem), offsets=[0, 0.14, 0.14, 0.15, 0.16])
    return master(reverb(x, 0.9, 0.25), sat=1.8)


def s_paint_implode(rng):
    """Implosion verte : aspiration gluante (souffle inversé + glouglou), « ploc » sourd au centre."""
    dur = 0.6
    suck = whoosh(dur, 400, 2600, 2600, 0.95, 0.7, rng)
    gloop = moving_filter(noise(dur, rng), curve(dur, [(0, 1800), (dur, 300)], log=True), 0.35, resonance=1.6)
    gloop *= curve(dur, [(0, 0), (0.1, 1), (dur, 0.3)])
    bub = bubbles(dur, 60, 300, 900, rng) * 0.5
    plop = mix(thump(140, 55, 0.4, drop=18, click=0.3, rng=rng), (0.6, chirp_bubble(260, 0.12, 3)))
    x = mix((0.8, suck), (0.7, gloop), (0.6, bub), (1.0, plop), offsets=[0, 0, 0, dur - 0.04])
    return master(reverb(x, 0.8, 0.2), sat=1.8)


def s_paint_flash(rng):
    """Flash blanc : éclair d'appareil photo (sifflement aigu qui monte), « pop » lumineux, scintillement."""
    whine = sine(curve(0.35, [(0, 1800), (0.35, 5200)], log=True)) * curve(0.35, [(0, 0), (0.3, 0.6), (0.35, 0)])
    pop = crack(0.06, 2200, 8000, 60, rng)
    burst = whoosh(0.5, 6000, 3000, 1500, 0.05, 0.9, rng)
    glow = mix(bell(1568, 1.2, 0.4), (0.7, bell(2349, 1.0, 0.4)))
    sp = shimmer(1.0, 3500, 8000, 30, rng, 2)
    x = mix((0.35, whine), (1.0, pop), (0.5, burst), (0.7, glow), (0.25, sp), offsets=[0, 0.33, 0.33, 0.34, 0.36])
    return master(reverb(x, 1.3, 0.3), sat=1.5)


def s_paint_blast(rng):
    """Explosion rouge : détonation mouillée, gerbe qui gicle, pluie de gouttes."""
    boom = thump(120, 32, 1.0, drop=11, click=1.0, rng=rng)
    wet = lowpass(noise(0.5, rng), 2200) * env_ad(0.5, 0.002, 9)
    squirt = moving_filter(noise(0.4, rng), curve(0.4, [(0, 600), (0.4, 2400)], log=True), 0.5, resonance=1.4)
    squirt *= env_ad(0.4, 0.004, 7)
    rain = bubbles(1.0, 80, 600, 2000, rng) * 0.55
    x = mix((1.0, boom), (0.8, wet), (0.6, squirt), (1.0, rain), offsets=[0, 0, 0.01, 0.12])
    return master(reverb(x, 1.1, 0.24), sat=2.4)


def s_tidal_wave(rng):
    """Raz-de-marée : grondement de vague géante qui enfle et roule (~2 s), écume, bulles."""
    dur = 2.2
    t = t_axis(dur)
    swell = curve(dur, [(0, 0), (0.5, 1), (1.8, 1), (dur, 0)])
    wave = moving_filter(noise(dur, rng), curve(dur, [(0, 300), (0.6, 1100), (dur, 700)], log=True), 1.1)
    wave *= (0.7 + 0.3 * np.sin(2 * np.pi * 1.3 * t)) * swell
    roar = rumble(dur, 160, rng, 0.3) * swell
    foam = bandpass(noise(dur, rng), 2500, 7000) * 0.08 * swell
    bub = bubbles(dur, 40, 350, 1100, rng) * 0.35
    return master(mix((1.0, wave), (0.9, roar), (1.0, foam), (1.0, bub)), sat=1.7, tail=0.25)


def s_wave_crash(rng):
    """La vague se brise : énorme éclaboussure, coup sourd, ressac qui se retire."""
    boom = thump(100, 30, 1.2, drop=9, click=0.8, rng=rng)
    splash = lowpass(noise(1.2, rng), 3500) * env_ad(1.2, 0.003, 4)
    spray = bandpass(noise(1.0, rng), 3000, 9000) * env_ad(1.0, 0.01, 5) * 0.4
    back = moving_filter(noise(1.4, rng), curve(1.4, [(0, 1500), (1.4, 400)], log=True), 0.9)
    back *= curve(1.4, [(0, 0), (0.4, 0.6), (1.4, 0)])
    rain = bubbles(1.2, 70, 500, 1800, rng) * 0.5
    x = mix((1.0, boom), (1.0, splash), (0.8, spray), (0.6, back), (0.8, rain), offsets=[0, 0, 0.02, 0.3, 0.15])
    return master(reverb(x, 1.4, 0.3), sat=2.2)


# ============================================================
#  ANNONCEUR ET HUD — jingles de cuivres, tambours, cymbales
# ============================================================

def brass(freq: float, dur: float, bright: float = 1.0, attack: float = 0.03, vib: float = 0.0) -> np.ndarray:
    """Cuivre synthétique : scies désaccordées, filtre qui s'ouvre à l'attaque (le « blat » du cuivre)."""
    t = t_axis(dur)
    f = freq * (1 + vib * 0.006 * np.sin(2 * np.pi * 5.5 * t) * np.clip(t / 0.3, 0, 1))
    w = saw(f, None, 30) + saw(f * 1.004, None, 30) + saw(f * 0.996, None, 30)
    cutoff = freq * (1.5 + 5 * bright * (1 - np.exp(-t / 0.05)) * (0.6 + 0.4 * np.exp(-t * 2)))
    w = moving_filter(w, cutoff * 1.6, 1.6)
    amp = np.clip(t / attack, 0, 1) * (0.75 + 0.25 * np.exp(-t * 6))
    return fade(w * amp / 3, 0.001, min(0.12, dur / 3))


def chord_brass(freqs: list[float], dur: float, bright=1.0, attack=0.03, vib=0.3) -> np.ndarray:
    return sum(brass(f, dur, bright, attack, vib) for f in freqs) / len(freqs) ** 0.6


def cymbal(dur=1.6, rng=None, decay=2.2) -> np.ndarray:
    rng = rng or np.random.default_rng(11)
    n = bandpass(noise(dur, rng), 3500, 10000) * 0.55
    ring = modal([3520, 4870, 6230, 7710], [3, 3.5, 4, 5], [0.3, 0.25, 0.2, 0.15], dur)
    return (n + ring) * env_ad(dur, 0.001, decay)


def timpani(f=65.0, dur=1.2, rng=None) -> np.ndarray:
    return mix(thump(f * 1.4, f, dur, drop=12, click=0.5, rng=rng, mid=0.3),
               (0.3, lowpass(noise(dur, rng or np.random.default_rng(12)), 400) * env_ad(dur, 0.002, 6)))


def s_countdown(rng):
    """3… 2… 1… : coup de timbale + accord de cuivres bref (le plugin monte la hauteur à chaque chiffre)."""
    hit = timpani(73, 0.7, rng)
    stab = chord_brass([293.66, 369.99, 440.0], 0.35, 0.9, 0.01)
    tick = crack(0.04, 3000, 9000, 80, rng)
    return master(reverb(mix((1.0, hit), (0.9, stab), (0.5, tick)), 0.9, 0.25), sat=1.8)


def s_go(rng):
    """GO ! : montée de cymbale inversée, puis gros accord majeur de cuivres, grosse caisse et crash."""
    rise = cymbal(0.5, rng, 0.1)[::-1] * np.linspace(0, 1, n_of(0.5)) ** 2
    chord = chord_brass([293.66, 369.99, 440.0, 587.33, 739.99], 1.4, 1.2, 0.02, 0.6)
    low = brass(146.83, 1.4, 0.8, 0.02) * 0.8
    kick = thump(120, 45, 0.6, drop=18, click=1.0, rng=rng)
    crash = cymbal(1.8, rng, 1.8)
    x = mix((0.5, rise), (1.0, chord), (0.7, low), (1.0, kick), (0.25, crash), offsets=[0, 0.5, 0.5, 0.5, 0.5])
    return master(reverb(x, 1.6, 0.3), sat=2.0)


def s_game_end(rng):
    """Fin de manche : coup massif, accord qui retombe (suspendu → résolu), crash."""
    hit = mix(thump(110, 38, 1.0, drop=12, click=1.0, rng=rng), (0.7, timpani(55, 1.2, rng)))
    c1 = chord_brass([392.0, 523.25, 587.33], 0.5, 1.1, 0.01)
    c2 = chord_brass([392.0, 493.88, 587.33, 783.99], 1.5, 1.0, 0.02, 0.6)
    crash = cymbal(2.0, rng, 1.5)
    x = mix((1.0, hit), (0.9, c1), (1.0, c2), (0.25, crash), offsets=[0, 0, 0.45, 0])
    return master(reverb(x, 1.8, 0.3), sat=1.9)


def s_victory(rng):
    """Victoire : fanfare (arpège de cuivres montant, accord final tenu), roulement de timbales, étoiles."""
    notes = [(0.00, 261.63, 0.18), (0.18, 329.63, 0.18), (0.36, 392.0, 0.18), (0.54, 523.25, 0.5),
             (1.10, 392.0, 0.16), (1.26, 523.25, 0.16)]
    fan = mix(*[(0.9, brass(f, d + 0.1, 1.0, 0.01, 0.2)) for _, f, d in notes], offsets=[o for o, _, _ in notes])
    final = chord_brass([261.63, 329.63, 392.0, 523.25, 659.25], 2.4, 1.2, 0.04, 0.8)
    bass = brass(130.81, 2.4, 0.7, 0.04)
    roll = np.zeros(n_of(1.4))
    tm = 0.0
    while tm < 1.3:
        k = timpani(65, 0.25, rng) * (0.3 + 0.5 * tm / 1.3)
        i = n_of(tm)
        roll[i:i + len(k)] += k[: len(roll) - i]
        tm += 0.06
    boom = timpani(55, 1.6, rng)
    crash = cymbal(2.4, rng, 1.2)
    sp = shimmer(1.6, 3000, 8000, 30, rng, 1.2)
    x = mix((0.9, fan), (0.5, roll), (1.0, final), (0.7, bass), (1.0, boom), (0.25, crash), (0.25, sp),
            offsets=[0, 0, 1.42, 1.42, 1.42, 1.42, 1.5])
    return master(reverb(x, 2.0, 0.32), sat=1.8)


def s_duel(rng):
    """Duel final : deux coups de taiko, cuivres graves dissonants qui enflent, battement de cœur."""
    t1 = thump(90, 40, 0.9, drop=10, click=1.0, rng=rng)
    t2 = thump(80, 36, 1.0, drop=10, click=1.0, rng=rng)
    dur = 1.8
    swell = chord_brass([110.0, 116.54, 164.81], dur, 0.9, 0.9, 0.4)
    swell *= curve(dur, [(0, 0), (1.4, 1), (dur, 0)])
    heart = mix(thump(70, 40, 0.25, drop=20, click=0.2, rng=rng), (0.7, thump(65, 38, 0.25, drop=20, click=0.2, rng=rng)),
                offsets=[0, 0.22])
    x = mix((1.0, t1), (1.0, t2), (0.8, swell), (0.8, heart), (0.8, heart), offsets=[0, 0.35, 0.3, 1.1, 1.75])
    return master(reverb(x, 1.6, 0.3, 3000), sat=2.2)


def s_life_lost(rng):
    """Vie perdue : trois notes qui descendent (mineur), coup sourd en dessous."""
    notes = [(0.0, 659.25), (0.12, 523.25), (0.24, 415.30)]
    mel = mix(*[(1.0, bell(f, 0.8, 0.6)) for _, f in notes], offsets=[o for o, _ in notes])
    low = thump(90, 40, 0.6, drop=10, click=0.4, rng=rng)
    x = mix((0.8, mel), (0.9, low), offsets=[0, 0.24])
    return master(reverb(x, 1.0, 0.25), sat=1.4)


def s_spell_ready(rng):
    """Sort rechargé : petit « tic-ding » net et discret."""
    tick = crack(0.025, 3000, 10000, 140, rng)
    ding = mix(bell(1760, 0.45, 0.5), (0.5, bell(2637, 0.35, 0.4)), offsets=[0, 0.03])
    return master(mix((0.6, tick), (0.7, ding)), sat=1.2)


# ============================================================
#  MÊLÉE (une couche propre à chaque arme, par-dessus le coup générique)
# ============================================================

def s_melee_axe(rng):
    """Hache en mêlée : tranchant métallique court."""
    chop = crack(0.05, 2000, 10000, 70, rng)
    ring = metal_ring(rng.uniform(900, 1050), 0.4, 0.8)
    air = whoosh(0.15, 1500, 3500, 1500, 0.6, 0.6, rng)
    return master(mix((0.6, air), (1.0, chop), (0.35, ring), offsets=[0, 0.1, 0.1]), sat=2.0)


def s_melee_scythe(rng):
    """Faux en mêlée : sifflement spectral et entaille."""
    swish = whoosh(0.22, 1800, 5000, 2500, 0.55, 0.45, rng)
    cut = crack(0.04, 3000, 11000, 90, rng)
    ghost = sine(curve(0.3, [(0, 1400), (0.3, 1100)], log=True)) * env_ad(0.3, 0.005, 12) * 0.25
    return master(mix((0.8, swish), (1.0, cut), (1.0, ghost), offsets=[0, 0.12, 0.12]), sat=1.6)


def s_melee_fist(rng):
    """Gantelet du Colosse : coup de poing de pierre, lourd et sec."""
    body = thump(rng.uniform(95, 110), 45, 0.3, drop=24, click=1.0, rng=rng, mid=0.8)
    grit = debris(0.25, 80, rng, 800, 5000, 10) * 0.8
    return master(mix((1.0, body), (0.6, grit)), sat=2.6)


def s_melee_cross(rng):
    """Croix du Marionnettiste : claquement de bois et fil qui vibre."""
    knock = wood_knock(rng.uniform(560, 680), rng)
    twang = pluck(rng.uniform(260, 320), 0.4, 0.9, rng)
    return master(mix((1.0, knock), (0.5, twang), offsets=[0, 0.01]), sat=1.6)


def s_melee_brush(rng):
    """Pinceau du Peintre : claque mouillée."""
    slap = lowpass(noise(0.12, rng), 2500) * env_ad(0.12, 0.001, 30)
    drop = chirp_bubble(rng.uniform(450, 600), 0.07, 3)
    flick = crack(0.03, 2000, 8000, 100, rng)
    return master(mix((1.0, slap), (0.6, drop), (0.5, flick)), sat=1.8)


# ============================================================
#  CINÉMATIQUES
# ============================================================

def s_intro(rng):
    """Présentation d'un combattant : souffle qui arrive, gros coup, accord de cuivres bref."""
    rush = whoosh(0.45, 300, 3000, 3000, 0.95, 0.9, rng)
    hit = mix(thump(105, 40, 0.8, drop=12, click=1.0, rng=rng), (0.6, timpani(60, 1.0, rng)))
    stab = chord_brass([220.0, 277.18, 329.63, 440.0], 0.6, 1.1, 0.01, 0.4)
    x = mix((0.7, rush), (1.0, hit), (0.8, stab), offsets=[0, 0.42, 0.42])
    return master(reverb(x, 1.3, 0.3), sat=2.0)


def s_slowmo(rng):
    """Ralenti du dernier KO : le son s'étire et tombe, grave qui gronde, battement de cœur lent."""
    dur = 2.4
    f = curve(dur, [(0, 220), (dur, 55)], log=True)
    groan = saw(f, None, 20) + saw(f * 1.5, None, 20) * 0.6
    groan = lowpass(groan, 1200) * curve(dur, [(0, 0), (0.1, 1), (dur, 0)]) * 0.6
    air = moving_filter(noise(dur, rng), curve(dur, [(0, 5000), (dur, 300)], log=True), 1.0)
    air *= curve(dur, [(0, 1), (dur, 0)]) * 0.5
    beat = thump(60, 35, 0.5, drop=12, click=0.2, rng=rng)
    x = mix((1.0, groan), (1.0, air), (1.0, beat), (0.8, beat), offsets=[0, 0, 0.6, 1.5])
    return master(reverb(x, 2.0, 0.4, 2500), sat=1.6)


# ============================================================
#  CATALOGUE
# ============================================================

# id -> (fonction, nombre de variantes, sous-titre FR, sous-titre EN)
SOUNDS: dict[str, tuple] = {
    "hit_light":         (s_hit_light, 4, "Coup", "Hit"),
    "hit_heavy":         (s_hit_heavy, 3, "Coup puissant", "Heavy hit"),
    "hit_smash":         (s_hit_smash, 2, "Coup critique", "Smash hit"),
    "launch":            (s_launch, 3, "Éjection", "Launched"),
    "ko":                (s_ko, 2, "KO !", "KO!"),
    "ultimate_ready":    (s_ultimate_ready, 1, "Ultime prêt", "Ultimate ready"),
    "double_jump":       (s_double_jump, 3, "Double saut", "Double jump"),
    "axe_throw":         (s_axe_throw, 3, "Hache lancée", "Axe thrown"),
    "axe_hit":           (s_axe_hit, 3, "Coup de hache", "Axe hit"),
    "leap":              (s_leap, 2, "Saut du Guerrier", "Warrior leap"),
    "leap_land":         (s_leap_land, 2, "Atterrissage", "Leap landing"),
    "rage":              (s_rage, 1, "Rage du Berserker", "Berserker rage"),
    "rage_crackle":      (s_rage_crackle, 3, "Flammes", "Flames"),
    "rage_end":          (s_rage_end, 1, "La rage s'éteint", "Rage fades"),
    "scythe":            (s_scythe, 3, "Coup de faux", "Scythe sweep"),
    "crystal_throw":     (s_crystal_throw, 2, "Faux de cristal", "Crystal scythe"),
    "crystal_teleport":  (s_crystal_teleport, 2, "Téléportation", "Teleport"),
    "dimension_enter":   (s_dimension_enter, 1, "Dimension des Âmes", "Soul dimension"),
    "dimension_exit":    (s_dimension_exit, 1, "Retour des Âmes", "Soul dimension ends"),
    "soul_mark":         (s_soul_mark, 2, "Marque d'âme", "Soul mark"),
    "scythe_return":     (s_scythe_return, 2, "La faux revient", "Scythe returns"),
    "harvest":           (s_harvest, 2, "Moisson", "Harvest"),
    "coup_de_grace":     (s_coup_de_grace, 1, "Coup de grâce", "Coup de grâce"),
    "soul_burst":        (s_soul_burst, 1, "Explosion d'âmes", "Soul burst"),
    "heartbeat":         (s_heartbeat, 1, "Battement de cœur", "Heartbeat"),
    "stomp_up":          (s_stomp_up, 2, "Bond", "Stomp jump"),
    "stomp_land":        (s_stomp_land, 2, "Piétinement", "Stomp"),
    "cyclone":           (s_cyclone, 1, "Cyclone de Pierre", "Stone cyclone"),
    "cyclone_end":       (s_cyclone_end, 2, "Éruption de roche", "Rock burst"),
    "seisme":            (s_seisme, 1, "Séisme", "Earthquake"),
    "seisme_wave":       (s_seisme_wave, 2, "Onde sismique", "Seismic wave"),
    "seisme_final":      (s_seisme_final, 1, "Déflagration", "Final shockwave"),
    "puppet_throw":      (s_puppet_throw, 3, "Pantin lancé", "Puppet thrown"),
    "puppet_recall":     (s_puppet_recall, 2, "Pantin rappelé", "Puppet recalled"),
    "puppet_land":       (s_puppet_land, 3, "Pantin posé", "Puppet lands"),
    "string_hit":        (s_string_hit, 3, "Coup de fil", "String hit"),
    "swap":              (s_swap, 2, "Permutation", "Swap"),
    "grapple":           (s_grapple, 2, "Saut de Pantin", "Puppet leap"),
    "puppet_slam":       (s_puppet_slam, 2, "Atterrissage du Marionnettiste", "Puppeteer lands"),
    "collision":         (s_collision, 1, "Collision !", "Collision!"),
    "ballet_start":      (s_ballet_start, 1, "Ballet des pantins", "Puppet ballet"),
    "announce":          (s_announce, 1, "Annonce", "Announcement"),
    "puppet_pounce":     (s_puppet_pounce, 3, "Un pantin bondit", "Puppet pounces"),
    "puppet_bind":       (s_puppet_bind, 3, "Ennemi lié", "Enemy bound"),
    "puppet_pop":        (s_puppet_pop, 2, "Un pantin explose", "Puppet bursts"),
    "guignol":           (s_guignol, 1, "Grand Guignol", "Grand Guignol"),
    "guignol_boom":      (s_guignol_boom, 1, "Explosion du Guignol", "Guignol blast"),
    "brush":             (s_brush, 3, "Coup de pinceau", "Brush stroke"),
    "splat":             (s_splat, 4, "Éclaboussure", "Paint splat"),
    "surf":              (s_surf, 1, "Surf", "Surf"),
    "vaporize":          (s_vaporize, 1, "Vaporisation", "Vaporize"),
    "vaporize_burst":    (s_vaporize_burst, 1, "Explosion de vapeur", "Steam burst"),
    "coup_de_maitre":    (s_coup_de_maitre, 2, "Coup de Maître", "Master stroke"),
    "paint_implode":     (s_paint_implode, 2, "Implosion de peinture", "Paint implosion"),
    "paint_flash":       (s_paint_flash, 2, "Flash blanc", "White flash"),
    "paint_blast":       (s_paint_blast, 2, "Explosion de peinture", "Paint blast"),
    "tidal_wave":        (s_tidal_wave, 1, "Raz-de-marée", "Tidal wave"),
    "wave_crash":        (s_wave_crash, 1, "La vague se brise", "Wave crashes"),
    "countdown":         (s_countdown, 1, "Compte à rebours", "Countdown"),
    "go":                (s_go, 1, "C'est parti !", "Go!"),
    "game_end":          (s_game_end, 1, "Fin de la manche", "Round over"),
    "victory":           (s_victory, 1, "Victoire !", "Victory!"),
    "duel":              (s_duel, 1, "Duel final", "Final duel"),
    "life_lost":         (s_life_lost, 1, "Vie perdue", "Life lost"),
    "spell_ready":       (s_spell_ready, 2, "Sort rechargé", "Spell ready"),
    "melee_axe":         (s_melee_axe, 3, "Coup de hache", "Axe strike"),
    "melee_scythe":      (s_melee_scythe, 3, "Coup de faux", "Scythe strike"),
    "melee_fist":        (s_melee_fist, 3, "Coup de poing", "Fist strike"),
    "melee_cross":       (s_melee_cross, 3, "Coup de croix", "Cross strike"),
    "melee_brush":       (s_melee_brush, 3, "Coup de pinceau", "Brush strike"),
    "intro":             (s_intro, 2, "Présentation", "Fighter intro"),
    "slowmo":            (s_slowmo, 1, "Ralenti", "Slow motion"),
}


def write_ogg(path: Path, audio: np.ndarray) -> None:
    import soundfile as sf
    data = audio.astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Écriture par petits blocs : un seul gros bloc Vorbis fait planter libsndfile sous Windows
    with sf.SoundFile(path, "w", SR, 1, format="OGG", subtype="VORBIS") as f:
        for i in range(0, len(data), 4096):
            f.write(data[i:i + 4096])


def build(pack: Path, demo: Path | None = None, only: set[str] | None = None):
    """
    Écrit les .ogg et retourne (événements sounds.json, sous-titres FR, sous-titres EN).
    """
    out = pack / "assets" / NS / "sounds" / "smash"
    events, fr, en = {}, {}, {}
    demo_parts = []
    for sid, (fn, variants, sub_fr, sub_en) in SOUNDS.items():
        files = []
        for v in range(variants):
            name = f"{sid}_{v + 1}"
            path = out / f"{name}.ogg"
            if only is None or sid in only or not path.exists():
                seed = sum(ord(c) * (i + 1) for i, c in enumerate(sid)) * 101 + v * 7919
                audio = fn(np.random.default_rng(seed))
                write_ogg(path, audio)
                if v == 0:
                    demo_parts.append(audio)
            files.append({"name": f"{NS}:smash/{name}"})
        key = f"subtitles.{NS}.smash.{sid}"
        events[f"smash.{sid}"] = {"sounds": files, "subtitle": key}
        fr[key] = sub_fr
        en[key] = sub_en
    if demo is not None and demo_parts:
        gap = np.zeros(n_of(0.45))
        write_ogg(demo, np.concatenate([np.concatenate([p, gap]) for p in demo_parts]))
    return events, fr, en


if __name__ == "__main__":
    import sys
    import time
    here = Path(__file__).resolve().parent
    # arguments : noms de sons à régénérer (sinon tous), et/ou un dossier de pack
    only = {a for a in sys.argv[1:] if a in SOUNDS} or None
    others = [a for a in sys.argv[1:] if a not in SOUNDS]
    pack = Path(others[0]) if others else here.parents[1] / "resourcepack"
    t0 = time.time()
    ev, _, _ = build(pack, here / "previews" / "sfx_demo.ogg", only)
    print(f"{len(ev)} sons ({sum(len(e['sounds']) for e in ev.values())} fichiers) en {time.time() - t0:.1f} s")
