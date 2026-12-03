#!/usr/bin/env python3
"""
Musiques d'ambiance du Jump Rope : une boucle originale par thème de map, synthétisée ici
(aucun échantillon externe : libre de droits) puis encodée en OGG Vorbis mono pour le pack.

  sounds/music/jumprope/<theme>.ogg   (assets/partygames)
  événement de son : partygames:music.jumprope.<theme>   (sounds.json, écrit par build_pack.py)

Chaque boucle se raccorde sans coupure : la queue de réverbération qui dépasse la fin est
repliée sur le début. Sa durée exacte est exportée pour que le plugin la relance pile à la fin.

Pour remplacer une musique par un vrai morceau : déposer un .ogg (mono, Vorbis) à la place du
fichier généré, retirer le thème de COMPOSITIONS et indiquer sa durée dans OVERRIDES.

Dépendances : numpy, soundfile (pip install soundfile).
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

SR = 32000
RNG = np.random.default_rng(7)

# ============================================================ instruments


def midi_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n: int, a: float, d: float, s: float, r: float) -> np.ndarray:
    """ADSR (secondes) sur n échantillons ; la release est comprise dans n."""
    out = np.full(n, s, dtype=np.float64)
    ia, idd, ir = int(a * SR), int(d * SR), int(r * SR)
    ia = min(ia, n)
    out[:ia] = np.linspace(0, 1, ia, endpoint=False) if ia else out[:ia]
    end_d = min(n, ia + idd)
    if end_d > ia:
        out[ia:end_d] = np.linspace(1, s, end_d - ia, endpoint=False)
    if ir and n > ir:
        out[n - ir:] *= np.linspace(1, 0, ir)
    return out


def t_axis(dur: float) -> np.ndarray:
    return np.arange(int(dur * SR)) / SR


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    """Filtre passe-bas doux (FFT, pente progressive)."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    spec *= 1 / np.sqrt(1 + (f / cutoff) ** 4)
    return np.fft.irfft(spec, len(x))


def pluck(freq, dur, vel=1.0, bright=0.5):
    """Corde pincée (Karplus-Strong vectorisé par périodes)."""
    n = int(dur * SR)
    p = max(2, int(SR / freq))
    buf = RNG.uniform(-1, 1, p)
    buf = lowpass(np.tile(buf, 4), freq * (2 + 8 * bright))[:p]
    out = np.empty(n)
    decay = 0.996 - 0.004 * (1 - bright)
    i = 0
    while i < n:
        k = min(p, n - i)
        out[i:i + k] = buf[:k]
        buf = decay * 0.5 * (buf + np.roll(buf, -1))
        i += k
    return out * vel * env(n, 0.002, 0.05, 1.0, 0.05)


def bell(freq, dur, vel=1.0, ratio=3.5, index=2.5):
    """Cloche / boîte à musique (synthèse FM)."""
    t = t_axis(dur)
    mod_env = np.exp(-t * 3.0)
    car = np.sin(2 * np.pi * freq * t + index * mod_env * np.sin(2 * np.pi * freq * ratio * t))
    return car * vel * np.exp(-t * 2.2) * env(len(t), 0.003, 0, 1, 0.05)


def organ(freq, dur, vel=1.0, vibrato=5.5):
    """Orgue de manège (calliope) : sinus + harmoniques, vibrato."""
    t = t_axis(dur)
    ph = 2 * np.pi * freq * (t + 0.0025 * np.sin(2 * np.pi * vibrato * t) / vibrato)
    w = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph) + 0.12 * np.sin(4 * ph)
    return w * 0.45 * vel * env(len(t), 0.02, 0.05, 0.85, 0.06)


def square(freq, dur, vel=1.0, duty=0.5, a=0.005, r=0.05, cutoff=2500):
    t = t_axis(dur)
    w = np.where((t * freq) % 1 < duty, 1.0, -1.0)
    return lowpass(w, cutoff) * 0.35 * vel * env(len(t), a, 0.08, 0.7, r)


def pad(freq, dur, vel=1.0, cutoff=1400, a=0.8, r=1.2):
    """Nappe : scies désaccordées filtrées."""
    t = t_axis(dur)
    w = sum(2 * ((t * freq * d) % 1) - 1 for d in (0.996, 1.0, 1.004, 2.002 / 2))
    return lowpass(w, cutoff) * 0.18 * vel * env(len(t), a, 0.3, 0.9, r)


def choir(freq, dur, vel=1.0):
    """Chœur éthéré : sinus empilés, vibrato lent, attaque douce."""
    t = t_axis(dur)
    w = 0
    for h, amp in ((1, 1), (2, 0.35), (3, 0.15)):
        w = w + amp * np.sin(2 * np.pi * freq * h * (t + 0.003 * np.sin(2 * np.pi * 4.2 * t)))
    return w * 0.3 * vel * env(len(t), 0.6, 0.2, 0.9, 0.9)


def sub_bass(freq, dur, vel=1.0):
    t = t_axis(dur)
    w = np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(4 * np.pi * freq * t)
    return w * 0.6 * vel * env(len(t), 0.01, 0.1, 0.8, 0.08)


def kick(vel=1.0, dur=0.35):
    t = t_axis(dur)
    f = 45 + 110 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * vel


def tom(freq=90, vel=1.0, dur=0.5):
    t = t_axis(dur)
    f = freq * (1 + 0.6 * np.exp(-t * 20))
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6)
    return (body + 0.15 * RNG.uniform(-1, 1, len(t)) * np.exp(-t * 40)) * vel


def noise_hit(dur=0.08, vel=1.0, cutoff=7000, decay=45):
    t = t_axis(dur)
    n = RNG.uniform(-1, 1, len(t))
    hp = n - lowpass(n, cutoff * 0.6)  # garde les aigus
    return hp * np.exp(-t * decay) * vel


def anvil(vel=1.0, dur=0.9):
    """Coup d'enclume : partiels métalliques inharmoniques + attaque bruitée."""
    t = t_axis(dur)
    w = 0
    for f, a, d in ((1180, 1, 5), (2630, 0.6, 7), (3910, 0.4, 9), (5270, 0.25, 12)):
        w = w + a * np.sin(2 * np.pi * f * t) * np.exp(-t * d)
    w += 0.5 * RNG.uniform(-1, 1, len(t)) * np.exp(-t * 80)
    return w * 0.35 * vel


# ============================================================ mixage


class Song:
    def __init__(self, bpm: float, beats: int):
        self.spb = 60.0 / bpm
        self.length = beats * self.spb
        self.tail = 4.0
        self.buf = np.zeros(int((self.length + self.tail) * SR))

    def at(self, beat: float, sound: np.ndarray, gain: float = 1.0):
        i = int(beat * self.spb * SR)
        end = min(len(self.buf), i + len(sound))
        self.buf[i:end] += sound[:end - i] * gain

    def dur(self, beats: float) -> float:
        return beats * self.spb

    def render(self, reverb: float = 0.25, room: float = 1.8) -> np.ndarray:
        x = self.buf
        if reverb > 0:
            n = int(room * SR)
            t = np.arange(n) / SR
            ir = RNG.normal(0, 1, n) * np.exp(-t * 6.9 / room)
            ir = lowpass(ir, 5000)
            ir[0] = 0
            ir /= np.sqrt(np.sum(ir ** 2))
            size = 1 << int(np.ceil(np.log2(len(x) + n)))
            wet = np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[:len(x)]
            x = x + reverb * wet
        # boucle sans coupure : la fin qui dépasse est repliée sur le début
        n_loop = int(self.length * SR)
        out = x[:n_loop].copy()
        over = x[n_loop:]
        out[:len(over)] += over[:n_loop]
        out = np.tanh(out / (np.max(np.abs(out)) + 1e-9) * 1.3)
        return out / np.max(np.abs(out)) * 0.89


# ============================================================ compositions
# Notes en MIDI (60 = do central). Mélodies originales.

def classique() -> Song:
    """Magma, ré mineur : nappe sombre, battement de cœur, arpège inquiétant."""
    s = Song(bpm=96, beats=64)
    prog = [(50, [62, 65, 69]), (46, [58, 62, 65]), (48, [60, 64, 67]), (45, [57, 61, 64])]  # Dm Bb C A
    for bar in range(16):
        root, chord = prog[bar % 4]
        b0 = bar * 4
        s.at(b0, sub_bass(midi_hz(root - 12), s.dur(4)), 0.9)
        if bar % 2 == 0:
            for n in chord:
                s.at(b0, pad(midi_hz(n - 12), s.dur(8), cutoff=900), 0.8)
        # battement de cœur
        s.at(b0, kick(0.9)); s.at(b0 + 0.45, kick(0.6))
        s.at(b0 + 2, kick(0.8)); s.at(b0 + 2.45, kick(0.5))
        # arpège pincé à partir de la mesure 4
        if bar >= 4:
            arp = [chord[0], chord[1], chord[2], chord[1] + 12, chord[2], chord[1]]
            for k, n in enumerate(arp):
                s.at(b0 + k * 0.666, pluck(midi_hz(n), 0.9, 0.5, bright=0.3), 0.7)
        if bar >= 8 and bar % 2 == 1:
            s.at(b0 + 3.5, noise_hit(0.3, 0.25, decay=10))
    melody = [(32, 74, 2), (34, 72, 1), (35, 70, 1), (36, 69, 4), (40, 70, 2), (42, 72, 2),
              (44, 74, 3), (47, 77, 1), (48, 76, 4), (52, 74, 2), (54, 72, 2), (56, 69, 6)]
    for beat, n, d in melody:
        s.at(beat, choir(midi_hz(n), s.dur(d) + 0.4), 0.55)
    return s


def forge() -> Song:
    """Forge, mi phrygien : enclume, percussions lourdes, ostinato de cuivres."""
    s = Song(bpm=118, beats=64)
    ost = [40, 40, 41, 40, 43, 41, 40, 38]
    for bar in range(16):
        b0 = bar * 4
        for k, n in enumerate(ost):
            s.at(b0 + k * 0.5, square(midi_hz(n), s.dur(0.45), 0.8, duty=0.3, cutoff=900), 0.8)
        s.at(b0, tom(70, 1.0)); s.at(b0 + 1.5, tom(70, 0.7)); s.at(b0 + 2, tom(90, 0.9))
        s.at(b0 + 3.5, tom(110, 0.6)); s.at(b0 + 3.75, tom(110, 0.5))
        s.at(b0 + 1, anvil(0.9)); s.at(b0 + 3, anvil(0.8))
        for k in range(8):
            s.at(b0 + k * 0.5, noise_hit(0.05, 0.25 if k % 2 else 0.4))
    theme = [(16, 64, 1.5), (17.5, 65, 0.5), (18, 67, 2), (20, 65, 1), (21, 64, 1), (22, 62, 2),
             (24, 64, 1.5), (25.5, 65, 0.5), (26, 67, 1), (27, 70, 1), (28, 69, 2), (30, 67, 2),
             (32, 71, 2), (34, 72, 1), (35, 71, 1), (36, 69, 2), (38, 67, 2),
             (40, 65, 1), (41, 67, 1), (42, 65, 1), (43, 64, 1), (44, 64, 4)]
    for rep in (0, 24):
        for beat, n, d in theme:
            if beat + rep < 64:
                s.at(beat + rep, square(midi_hz(n), s.dur(d), 0.9, duty=0.5, a=0.03, cutoff=1800), 0.75)
                s.at(beat + rep, square(midi_hz(n - 12), s.dur(d), 0.6, duty=0.5, a=0.03, cutoff=1200), 0.5)
    return s


def banquise() -> Song:
    """Banquise, la majeur lydien : boîte à musique, nappe douce, paillettes."""
    s = Song(bpm=80, beats=64)
    prog = [(57, [69, 73, 76, 80]), (59, [71, 75, 78, 81]), (54, [66, 69, 73, 76]), (50, [62, 66, 69, 74])]
    for bar in range(16):
        root, chord = prog[bar % 4]
        b0 = bar * 4
        s.at(b0, pad(midi_hz(root), s.dur(4) + 0.6, cutoff=2200), 0.7)
        s.at(b0, pad(midi_hz(chord[1] - 12), s.dur(4) + 0.6, cutoff=2200), 0.5)
        pattern = [0, 1, 2, 3, 2, 1, 2, 3]
        for k, idx in enumerate(pattern):
            s.at(b0 + k * 0.5, bell(midi_hz(chord[idx] + 12), 1.6, 0.6, ratio=3.0, index=1.5), 0.5)
        if bar >= 4:
            for k in range(4):
                s.at(b0 + k + 0.75, noise_hit(0.04, 0.12, cutoff=9000, decay=70))
    melody = [(16, 88, 2), (18, 85, 1), (19, 83, 1), (20, 85, 4), (24, 83, 2), (26, 81, 2), (28, 78, 4),
              (32, 81, 1), (33, 83, 1), (34, 85, 2), (36, 87, 2), (38, 88, 2), (40, 90, 4),
              (44, 88, 2), (46, 85, 2), (48, 83, 3), (51, 81, 1), (52, 81, 4)]
    for beat, n, d in melody:
        s.at(beat, bell(midi_hz(n), 2.5, 0.9, ratio=2.0, index=1.2), 0.6)
    return s


def cirque() -> Song:
    """Cirque, do majeur, valse : oom-pah-pah et orgue de manège (mélodie originale)."""
    s = Song(bpm=168, beats=96)  # 32 mesures à 3 temps
    prog = [(48, [64, 67, 72]), (48, [64, 67, 72]), (43, [62, 65, 71]), (43, [62, 65, 71]),
            (43, [62, 65, 71]), (43, [62, 65, 71]), (48, [64, 67, 72]), (48, [64, 67, 72]),
            (41, [65, 69, 72]), (41, [65, 69, 72]), (48, [64, 67, 72]), (45, [64, 69, 72]),
            (50, [65, 69, 74]), (43, [62, 65, 71]), (48, [64, 67, 72]), (48, [64, 67, 72])]
    for bar in range(32):
        root, chord = prog[bar % 16]
        b0 = bar * 3
        bass = root if bar % 2 == 0 else root + 7
        s.at(b0, square(midi_hz(bass - 12), s.dur(0.9), 1.0, duty=0.5, cutoff=700), 0.9)
        for beat in (1, 2):
            for n in chord:
                s.at(b0 + beat, organ(midi_hz(n), s.dur(0.6), 0.5), 0.45)
            s.at(b0 + beat, noise_hit(0.06, 0.2))
        s.at(b0, kick(0.5))
    mel = [76, None, 77, 79, None, 76, 72, None, 74, 76, 74, 72,
           71, None, 72, 74, None, 71, 67, None, 69, 71, 72, 74,
           76, None, 77, 79, 81, 79, 77, None, 76, 74, None, 72,
           72, 74, 72, 71, None, 69, 67, None, None, 72, None, None]
    for rep in (0, 48):
        for k, n in enumerate(mel):
            if n is not None:
                s.at(rep + k, organ(midi_hz(n + 12), s.dur(0.95), 0.9, vibrato=6.5), 0.8)
    return s


def celeste() -> Song:
    """Temple céleste, fa majeur : harpe, chœurs, carillons."""
    s = Song(bpm=70, beats=48)
    prog = [(53, [65, 69, 72, 77]), (50, [62, 65, 69, 74]), (58, [70, 74, 77, 82]), (48, [64, 67, 72, 76])]
    for bar in range(12):
        root, chord = prog[bar % 4]
        b0 = bar * 4
        for n in chord[:3]:
            s.at(b0, choir(midi_hz(n), s.dur(4) + 0.8), 0.5)
        s.at(b0, sub_bass(midi_hz(root - 12), s.dur(4)), 0.4)
        harp = chord + [chord[1] + 12, chord[2] + 12, chord[3] + 12, chord[2] + 12]
        for k, n in enumerate(harp):
            s.at(b0 + k * 0.5, pluck(midi_hz(n), 2.0, 0.6, bright=0.7), 0.55)
        if bar % 2 == 1:
            s.at(b0 + 3, bell(midi_hz(chord[3] + 24), 3.0, 0.5, ratio=1.41, index=2.0), 0.4)
    melody = [(16, 81, 2), (18, 79, 1), (19, 77, 1), (20, 74, 4), (24, 77, 2), (26, 79, 2), (28, 81, 4),
              (32, 84, 3), (35, 82, 1), (36, 81, 2), (38, 79, 2), (40, 77, 8)]
    for beat, n, d in melody:
        s.at(beat, bell(midi_hz(n), s.dur(d) + 1.0, 0.8, ratio=1.0, index=0.8), 0.55)
    return s


COMPOSITIONS = {
    "classique": (classique, 0.25),
    "forge": (forge, 0.18),
    "banquise": (banquise, 0.45),
    "cirque": (cirque, 0.15),
    "celeste": (celeste, 0.55),
}
# Morceaux remplacés à la main : thème -> durée exacte en secondes
OVERRIDES: dict[str, float] = {}


def main_into(pack: Path) -> dict[str, float]:
    """Écrit les .ogg et retourne la durée de chaque boucle (secondes)."""
    import soundfile as sf
    out = pack / "assets" / "partygames" / "sounds" / "music" / "jumprope"
    out.mkdir(parents=True, exist_ok=True)
    durations = dict(OVERRIDES)
    for name, (compose, reverb) in COMPOSITIONS.items():
        song = compose()
        audio = song.render(reverb=reverb, room=2.2 if reverb > 0.3 else 1.4)
        # Écriture par petits blocs : un seul gros bloc Vorbis fait planter libsndfile sous Windows
        data = audio.astype(np.float32)
        with sf.SoundFile(out / f"{name}.ogg", "w", SR, 1, format="OGG", subtype="VORBIS") as f:
            for i in range(0, len(data), 4096):
                f.write(data[i:i + 4096])
        durations[name] = round(len(audio) / SR, 3)
    return durations


if __name__ == "__main__":
    import sys
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "resourcepack"
    for k, v in main_into(root).items():
        print(f"  {k}: {v:.1f} s")
