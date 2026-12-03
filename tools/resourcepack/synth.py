"""
Briques de synthèse audio (numpy) pour les bruitages SkyDefender, reprises de
reference_partygames/gen_sfx.py : oscillateurs, bruits, filtres, réverbération, enveloppes,
sons de base (choc, craquement, souffle, cloche, cristal, scintillement...) et mastering.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

SR = 44100
NS = "skydefender"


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

