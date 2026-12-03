#!/usr/bin/env python3
"""
Musiques de SkyDefender (instruments réels, compositions originales).

Chaîne de fabrication (reprise de PartyGames/tools/resourcepack/gen_lobby_music.py) :
  1. la partition est écrite ici en MIDI (mido), une piste par instrument ;
  2. chaque piste est jouée par FluidSynth avec la banque GeneralUser GS (usage libre dans la
     musique créée) : tools/audio/fluidsynth/.../fluidsynth.exe, tools/audio/GeneralUser-GS.sf2 ;
  3. chaque piste passe dans pedalboard (égaliseur, compression, écho), envoi dans une grande
     réverbération, puis compresseur et limiteur sur l'ensemble.

Morceaux (stéréo, « stream » : non positionnels, joués au joueur) :
  lobby    « Les Îles du Ciel »   boucle, ré lydien, harpe, cordes, célesta, flûte, chœur (≈ 101 s)
  combat   « Défendre l'île »     boucle, ré mineur, ostinato de cordes, cuivres, timbales (≈ 58 s)
  start    fanfare de début de partie (jingle)
  victory  victoire (jingle)       defeat  défaite (jingle)

Sortie : assets/skydefender/sounds/music/<nom>.ogg ; événements skydefender:music.<nom>.
Les boucles se raccordent sans coupure (la queue de réverbération est repliée sur le début) ;
leur durée exacte est renvoyée par build() pour que le plugin les relance pile à la fin.
Usage : python gen_music.py [noms...]
"""
from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

SR = 32000
RNG = np.random.default_rng(1891)
ROOT = Path(__file__).resolve().parents[2]
AUDIO = ROOT / "tools" / "audio"
SOUNDFONT = AUDIO / "GeneralUser-GS.sf2"
NS = "skydefender"
TAIL = 6.0

# Programmes General MIDI (à partir de 0)
CELESTA, GLOCKEN, HARP, STRINGS, PIZZ, CONTRABASS, CELLO = 8, 9, 46, 48, 45, 43, 42
TIMPANI, CHOIR, FLUTE, TRUMPET, HORN, BRASS, TROMBONE, OBOE = 47, 52, 73, 56, 60, 61, 57, 68
DRUMS = -1
KICK, SNARE, LOW_TOM, MID_TOM, FLOOR_TOM, CRASH, SUS_CYMBAL, TRIANGLE = 36, 38, 45, 47, 41, 49, 52, 81


# ============================================================ partition → MIDI → audio

@dataclass
class Part:
    name: str
    program: int
    pan: float = 0.0
    jitter: float = 0.006
    notes: list = field(default_factory=list)
    ccs: list = field(default_factory=list)

    def note(self, beat: float, m: int, dur: float, vel: float):
        v = int(np.clip(vel * 127 * (1 + RNG.uniform(-0.05, 0.05)), 1, 127))
        self.notes.append((beat, int(m), dur, v))

    def chord(self, beat: float, ms, dur: float, vel: float):
        for m in ms:
            self.note(beat, m, dur, vel)

    def swell(self, beat: float, beats: float, lo: float = 0.4, hi: float = 1.0, steps: int = 12):
        """Crescendo puis decrescendo d'expression (CC11) sur `beats` temps."""
        for i in range(steps + 1):
            x = i / steps
            v = lo + (hi - lo) * np.sin(np.pi * x)
            self.ccs.append((beat + beats * x, 11, int(127 * v)))

    def ramp(self, beat: float, beats: float, lo: float, hi: float, steps: int = 12):
        for i in range(steps + 1):
            x = i / steps
            self.ccs.append((beat + beats * x, 11, int(127 * (lo + (hi - lo) * x))))


def write_midi(part: Part, path: Path, spb: float, end_beat: float):
    import mido
    tpb = 480
    mid = mido.MidiFile(ticks_per_beat=tpb)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    ch = 9 if part.program == DRUMS else 0
    ev = [(0, mido.MetaMessage("set_tempo", tempo=int(spb * 1e6)))]
    if ch != 9:
        ev.append((0, mido.Message("program_change", channel=ch, program=part.program)))
    pan = int(np.clip(64 + part.pan * 63, 0, 127))
    for cc, val in ((7, 110), (10, pan), (11, 127), (91, 0), (93, 0)):
        ev.append((0, mido.Message("control_change", channel=ch, control=cc, value=val)))

    def tick(beat: float, jitter: bool = False) -> int:
        j = RNG.normal(0, part.jitter / spb) if jitter and part.jitter else 0.0
        return max(1, int(round((beat + j) * tpb)))

    for beat, m, dur, vel in part.notes:
        t0 = tick(beat, True)
        t1 = max(t0 + 10, tick(beat + dur))
        ev.append((t0, mido.Message("note_on", channel=ch, note=m, velocity=vel)))
        ev.append((t1, mido.Message("note_off", channel=ch, note=m, velocity=0)))
    for beat, cc, val in part.ccs:
        ev.append((tick(beat), mido.Message("control_change", channel=ch, control=cc, value=int(np.clip(val, 0, 127)))))
    ev.append((tick(end_beat + TAIL / spb), mido.Message("control_change", channel=ch, control=110, value=0)))
    ev.sort(key=lambda e: (e[0], 0 if e[1].type == "note_off" else 1))
    last = 0
    for t, msg in ev:
        tr.append(msg.copy(time=t - last))
        last = t
    mid.save(path)


def fluidsynth_exe() -> Path:
    found = sorted(AUDIO.glob("fluidsynth/*/bin/fluidsynth.exe")) + sorted(AUDIO.glob("fluidsynth/bin/fluidsynth.exe"))
    if not found:
        raise SystemExit("FluidSynth introuvable dans tools/audio/fluidsynth")
    return found[-1]


def render_part(part: Part, spb: float, end_beat: float, work: Path) -> np.ndarray:
    import soundfile as sf
    mid, wav = work / f"{part.name}.mid", work / f"{part.name}.wav"
    write_midi(part, mid, spb, end_beat)
    subprocess.run([str(fluidsynth_exe()), "-ni", "-q", "-R", "0", "-C", "0", "-g", "0.5",
                    "-r", str(SR), "-O", "float", "-T", "wav", "-F", str(wav), str(SOUNDFONT), str(mid)],
                   check=True, capture_output=True)
    audio, sr = sf.read(wav, dtype="float32", always_2d=True)
    assert sr == SR, sr
    return audio


def chain(name: str, spb: float):
    from pedalboard import (Compressor, Delay, Gain, HighShelfFilter, HighpassFilter, LowpassFilter,
                            PeakFilter, Pedalboard)
    base = name.split("_")[0]
    if base in ("celesta", "glocken"):
        return Pedalboard([HighpassFilter(400), HighShelfFilter(6000, 2.5), Delay(spb * 0.75, 0.35, 0.25)])
    if base == "harp":
        return Pedalboard([HighpassFilter(90), PeakFilter(3000, 2.0, 0.8), Compressor(-20, 2.0, 10, 150)])
    if base == "flute":
        return Pedalboard([HighpassFilter(250), PeakFilter(2400, 2.5, 0.9), Delay(spb * 1.5, 0.25, 0.12)])
    if base in ("strings", "choir"):
        return Pedalboard([HighpassFilter(120), LowpassFilter(7000), PeakFilter(400, -2.5, 0.7)])
    if base == "ostinato":
        return Pedalboard([HighpassFilter(80), PeakFilter(2500, 3.0, 0.8), Compressor(-18, 3.0, 5, 100), Gain(1.0)])
    if base in ("bass", "pizz"):
        return Pedalboard([HighpassFilter(35), LowpassFilter(3000), Compressor(-18, 3.0, 15, 200)])
    if base in ("horn", "brass", "trumpet", "trombone"):
        return Pedalboard([HighpassFilter(80), PeakFilter(1800, 2.0, 0.8), Compressor(-20, 2.5, 10, 150)])
    if base in ("timpani", "drums"):
        return Pedalboard([HighpassFilter(30), Compressor(-16, 3.0, 5, 120)])
    return Pedalboard([HighpassFilter(60)])


SENDS = {"celesta": 0.6, "glocken": 0.65, "harp": 0.4, "flute": 0.45, "strings": 0.55, "choir": 0.7,
         "ostinato": 0.2, "bass": 0.08, "pizz": 0.25, "horn": 0.35, "brass": 0.3, "trumpet": 0.3,
         "trombone": 0.25, "timpani": 0.3, "drums": 0.18, "oboe": 0.4}


def mix(parts, spb: float, length: float, end_beat: float, room: float, wet: float, loudness: float,
        loop: bool, ambience: np.ndarray | None = None) -> np.ndarray:
    from pedalboard import Compressor, HighShelfFilter, HighpassFilter, Limiter, LowpassFilter, Pedalboard, Reverb
    n = int((length + TAIL) * SR)
    dry = np.zeros((n, 2), np.float32)
    send = np.zeros((n, 2), np.float32)
    with tempfile.TemporaryDirectory() as tmp:
        for part, gain in parts:
            if not part.notes:
                continue
            audio = render_part(part, spb, end_beat, Path(tmp))
            audio = chain(part.name, spb)(audio.T.copy(), SR).T
            k = min(n, len(audio))
            dry[:k] += audio[:k] * gain
            send[:k] += audio[:k] * gain * SENDS.get(part.name.split("_")[0], 0.25)
    if ambience is not None:
        k = min(n, len(ambience))
        dry[:k] += ambience[:k]
    pre = int(0.03 * SR)
    send = np.concatenate([np.zeros((pre, 2), np.float32), send[:-pre]])
    verb = Pedalboard([Reverb(room_size=room, damping=0.4, wet_level=1.0, dry_level=0.0, width=1.0),
                       HighpassFilter(220), LowpassFilter(8000)])
    out = dry + wet * verb(send.T.copy(), SR).T
    if loop:
        n_loop = int(length * SR)
        y = out[:n_loop].copy()
        over = out[n_loop:]
        y[:len(over)] += over[:n_loop]
    else:
        y = out
        thr = 10 ** (-58 / 20) * np.max(np.abs(y))
        idx = np.where(np.max(np.abs(y), axis=1) > thr)[0]
        y = y[: idx[-1] + int(0.05 * SR)] if len(idx) else y
    y *= 10 ** (loudness / 20) / (np.sqrt(np.mean(y ** 2)) + 1e-9)
    master = Pedalboard([Compressor(-14, 2.0, 20, 250), HighShelfFilter(9000, 1.0), Limiter(-1.5, 100)])
    for _ in range(3):
        y = master(y.T.copy(), SR).T
        y *= 10 ** (loudness / 20) / (np.sqrt(np.mean(y ** 2)) + 1e-9)
    y = np.clip(y, -0.89, 0.89)
    if not loop:
        f = int(0.4 * SR)
        y[-f:] *= np.linspace(1, 0, f)[:, None]
    return y


def wind(dur: float, gain: float) -> np.ndarray:
    """Vent d'altitude très doux (stéréo), souffle filtré qui ondule lentement."""
    n = int(dur * SR)
    out = np.zeros((n, 2), np.float32)
    t = np.arange(n) / SR
    for ch in range(2):
        x = RNG.normal(0, 1, n)
        spec = np.fft.rfft(x)
        f = np.fft.rfftfreq(n, 1 / SR)
        spec *= np.exp(-0.5 * ((np.log2(np.maximum(f, 1)) - np.log2(500)) / 1.1) ** 2)
        x = np.fft.irfft(spec, n)
        x /= np.max(np.abs(x)) + 1e-9
        out[:, ch] = x * (0.55 + 0.45 * np.sin(2 * np.pi * t / (17 + 4 * ch) + ch)) * gain
    return out


# ============================================================ harmonie

PC = {"C": 0, "C#": 1, "D": 2, "Eb": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "Bb": 10, "B": 11}
CHORDS = {   # nom -> (basse, notes du triton/accord)
    "D": ("D", ["D", "F#", "A"]), "E/D": ("D", ["E", "G#", "B"]), "Bm": ("B", ["B", "D", "F#"]),
    "G": ("G", ["G", "B", "D"]), "Em": ("E", ["E", "G", "B"]), "A": ("A", ["A", "C#", "E"]),
    "F#m": ("F#", ["F#", "A", "C#"]), "C": ("C", ["C", "E", "G"]), "Dm": ("D", ["D", "F", "A"]),
    "Bb": ("Bb", ["Bb", "D", "F"]), "F": ("F", ["F", "A", "C"]), "Am": ("A", ["A", "C", "E"]),
    "Gm": ("G", ["G", "Bb", "D"]), "Asus": ("A", ["A", "D", "E"]),
}


def tones(chord: str, lo: int, count: int) -> list[int]:
    """Notes de l'accord, en montant à partir de la note MIDI `lo`."""
    pcs = {PC[n] for n in CHORDS[chord][1]}
    out, m = [], lo
    while len(out) < count:
        if m % 12 in pcs:
            out.append(m)
        m += 1
    return out


def bass_of(chord: str, lo: int) -> int:
    pc = PC[CHORDS[chord][0]]
    m = lo
    while m % 12 != pc:
        m += 1
    return m


def melody(part: Part, start: float, bars: list, vel: float, transpose: int = 0):
    """bars : une liste par mesure de (temps, note MIDI, durée)."""
    for i, bar in enumerate(bars):
        for (b, m, d) in bar:
            part.note(start + i * 4 + b, m + transpose, d, vel)


# ============================================================ « Les Îles du Ciel » (lobby)

LOBBY_BPM = 76
LOBBY_FORM = (["D", "E/D", "D", "E/D", "Bm", "G", "Em", "A"]
              + ["G", "A", "F#m", "Bm", "G", "A", "Bm", "A"]
              + ["D", "E/D", "D", "E/D", "Bm", "G", "Em", "A"]
              + ["G", "Em", "C", "D", "G", "A", "Bm", "Asus"])

THEME_A = [
    [(0, 81, 1), (1, 78, .5), (1.5, 81, .5), (2, 86, 1.5), (3.5, 85, .5)],
    [(0, 83, 1), (1, 80, 1), (2, 76, 2)],
    [(0, 81, 1), (1, 78, .5), (1.5, 81, .5), (2, 88, 1), (3, 86, 1)],
    [(0, 80, 1.5), (1.5, 83, .5), (2, 76, 2)],
    [(0, 78, 1), (1, 74, 1), (2, 71, 1), (3, 74, 1)],
    [(0, 79, 1.5), (1.5, 78, .5), (2, 74, 2)],
    [(0, 76, 1), (1, 79, 1), (2, 83, 1), (3, 81, 1)],
    [(0, 81, 3)],
]
THEME_B = [
    [(0, 74, 1.5), (1.5, 76, .5), (2, 78, 1), (3, 79, 1)],
    [(0, 81, 2), (2, 76, 1), (3, 73, 1)],
    [(0, 78, 1.5), (1.5, 81, .5), (2, 85, 2)],
    [(0, 83, 2), (2, 81, 1), (3, 78, 1)],
    [(0, 79, 1), (1, 83, 1), (2, 86, 1.5), (3.5, 85, .5)],
    [(0, 83, 1), (1, 81, 1), (2, 76, 2)],
    [(0, 78, 1), (1, 79, 1), (2, 81, 1), (3, 83, 1)],
    [(0, 85, 1.5), (1.5, 83, .5), (2, 81, 2)],
]
THEME_C = [
    [(0, 83, 2), (2, 86, 2)],
    [(0, 88, 2), (2, 83, 2)],
    [(0, 84, 1), (1, 83, 1), (2, 79, 2)],
    [(0, 81, 4)],
    [(0, 79, 1), (1, 81, 1), (2, 83, 2)],
    [(0, 85, 2), (2, 88, 2)],
    [(0, 86, 1.5), (1.5, 85, .5), (2, 83, 2)],
    [(0, 81, 2)],
]


def compose_lobby():
    harp = Part("harp", HARP, pan=-0.3)
    strings = Part("strings", STRINGS, pan=0.1, jitter=0.01)
    pizz = Part("pizz", PIZZ, pan=0.25)
    celesta = Part("celesta", CELESTA, pan=0.35)
    flute = Part("flute", FLUTE, pan=-0.15)
    choir = Part("choir", CHOIR, pan=0.0, jitter=0.015)
    glock = Part("glocken", GLOCKEN, pan=0.5)
    for bar, ch in enumerate(LOBBY_FORM):
        b0 = bar * 4
        section = bar // 8
        # harpe : arpège montant-descendant en croches
        t = tones(ch, 50, 6)
        for k, idx in enumerate((0, 1, 2, 3, 4, 5, 4, 2)):
            harp.note(b0 + k * 0.5, t[idx], 0.9, 0.42 if k else 0.55)
        # cordes : nappe, crescendo à chaque mesure paire
        strings.chord(b0, tones(ch, 62, 3), 4.0, 0.5 if section != 3 else 0.6)
        strings.note(b0, bass_of(ch, 43), 4.0, 0.45)
        if bar % 2 == 0:
            strings.swell(b0, 8, 0.45, 0.85)
        # pizzicati de basse (pas pendant l'introduction : les 4 premières mesures respirent)
        if bar >= 4:
            pizz.note(b0, bass_of(ch, 38), 1, 0.6)
            pizz.note(b0 + 2, bass_of(ch, 38) + (7 if ch not in ("E/D",) else 0), 1, 0.45)
        # glockenspiel : une étoile qui tinte toutes les deux mesures
        if bar % 2 == 1 and section in (0, 2):
            glock.note(b0 + 3.5, tones(ch, 86, 1)[0], 1.5, 0.35)
        if section == 3:
            choir.chord(b0, tones(ch, 60, 3), 4.0, 0.5)
    melody(celesta, 0, THEME_A, 0.62)
    melody(flute, 32, THEME_B, 0.6, transpose=-12)
    melody(celesta, 64, THEME_A, 0.55)
    melody(flute, 64, THEME_A, 0.42, transpose=-12)
    melody(flute, 96, THEME_C, 0.62, transpose=-12)
    melody(celesta, 96 + 16, THEME_C[4:], 0.4)
    choir.swell(96, 32, 0.5, 1.0, steps=24)
    return [(harp, 0.9), (strings, 0.75), (pizz, 0.7), (celesta, 0.8), (flute, 0.85), (choir, 0.6), (glock, 0.5)]


def render_lobby():
    spb = 60 / LOBBY_BPM
    bars = len(LOBBY_FORM)
    length = bars * 4 * spb
    amb = wind(length + TAIL, 0.035)
    return mix(compose_lobby(), spb, length, bars * 4, room=0.9, wet=0.55, loudness=-18.0, loop=True,
               ambience=amb)


# ============================================================ « Défendre l'île » (combat)

COMBAT_BPM = 132
COMBAT_FORM = (["Dm", "Dm", "Bb", "Bb", "C", "C", "Am", "Am"]
               + ["Dm", "Bb", "F", "C", "Dm", "Bb", "C", "A"]
               + ["Gm", "Dm", "Bb", "A", "Gm", "Dm", "Bb", "A"]
               + ["Dm", "Bb", "F", "C", "Dm", "Bb", "A", "A"])
HERO = [
    [(0, 69, 1.5), (1.5, 74, .5), (2, 72, 1), (3, 69, 1)],
    [(0, 70, 2), (2, 65, 1), (3, 62, 1)],
    [(0, 65, 1), (1, 69, 1), (2, 72, 1.5), (3.5, 77, .5)],
    [(0, 76, 3), (3, 72, 1)],
    [(0, 74, 1.5), (1.5, 76, .5), (2, 77, 1), (3, 74, 1)],
    [(0, 70, 1), (1, 74, 1), (2, 77, 2)],
    [(0, 76, 1), (1, 74, 1), (2, 72, 1), (3, 76, 1)],
    [(0, 73, 2), (2, 69, 2)],
]
HERO_END = HERO[:6] + [[(0, 76, 1), (1, 74, 1), (2, 73, 2)], [(0, 69, 4)]]
CHOIR_LINE = [70, 69, 74, 73, 70, 69, 74, 76]


def compose_combat():
    ost = Part("ostinato", STRINGS, pan=-0.2, jitter=0.003)
    bass = Part("bass", CONTRABASS, pan=0.0, jitter=0.003)
    timp = Part("timpani", TIMPANI, pan=0.1, jitter=0.002)
    brass = Part("brass", BRASS, pan=0.2)
    horn = Part("horn", HORN, pan=-0.1)
    trumpet = Part("trumpet", TRUMPET, pan=0.3)
    choir = Part("choir", CHOIR, jitter=0.012)
    drums = Part("drums", DRUMS, jitter=0.003)
    for bar, ch in enumerate(COMBAT_FORM):
        b0 = bar * 4
        section = bar // 8
        r = bass_of(ch, 50)
        # ostinato 3-3-2 en croches : accents sur 1, 2.5 et 4
        for k, iv in enumerate((0, 12, 7, 0, 12, 7, 0, 10 if ch in ("Dm", "Gm", "Am") else 12)):
            accent = k in (0, 3, 6)
            ost.note(b0 + k * 0.5, r + iv, 0.38, 0.85 if accent else 0.55)
        for b in (0, 1.5, 3):
            bass.note(b0 + b, bass_of(ch, 26), 0.9, 0.8)
            timp.note(b0 + b, bass_of(ch, 38), 0.5, 0.75 if b == 0 else 0.55)
        if section == 0:
            if bar % 2 == 0:
                brass.chord(b0, tones(ch, 55, 3), 1.2, 0.7)
                brass.chord(b0 + 1.5, tones(ch, 55, 3), 0.8, 0.55)
        elif section == 2:
            choir.chord(b0, tones(ch, 57, 3), 4.0, 0.6)
            choir.note(b0, CHOIR_LINE[bar % 8], 4.0, 0.7)
            brass.chord(b0, tones(ch, 50, 3), 4.0, 0.5)
            brass.swell(b0, 4, 0.5, 0.9, steps=6)
        # batterie : grosses caisses et toms façon taiko, caisse claire à partir de la section 3
        for b in (0, 1.5, 3):
            drums.note(b0 + b, KICK, 0.3, 0.85)
        drums.note(b0 + 3.5, FLOOR_TOM, 0.3, 0.6)
        if section >= 2:
            drums.note(b0 + 1, SNARE, 0.2, 0.55)
            drums.note(b0 + 3, SNARE, 0.2, 0.65)
        if bar % 8 == 0:
            drums.note(b0, CRASH, 2, 0.75)
        if bar % 8 == 7:
            for k in range(4):
                drums.note(b0 + 2 + k * 0.5, LOW_TOM if k < 2 else MID_TOM, 0.3, 0.6 + 0.08 * k)
    melody(horn, 32, HERO, 0.78)
    melody(horn, 96, HERO_END, 0.85)
    melody(trumpet, 96, HERO_END, 0.6, transpose=12)
    return [(ost, 0.8), (bass, 0.75), (timp, 0.8), (brass, 0.6), (horn, 0.85), (trumpet, 0.45),
            (choir, 0.6), (drums, 0.7)]


def render_combat():
    spb = 60 / COMBAT_BPM
    bars = len(COMBAT_FORM)
    return mix(compose_combat(), spb, bars * 4 * spb, bars * 4, room=0.8, wet=0.35, loudness=-16.5, loop=True)


# ============================================================ jingles

def compose_start():
    timp = Part("timpani", TIMPANI)
    brass = Part("brass", BRASS, pan=0.15)
    trumpet = Part("trumpet", TRUMPET, pan=0.3)
    strings = Part("strings", STRINGS)
    choir = Part("choir", CHOIR)
    drums = Part("drums", DRUMS)
    for k in range(16):                                 # roulement de timbales en crescendo
        timp.note(k * 0.25, 38, 0.25, 0.35 + 0.04 * k)
    drums.note(0, SUS_CYMBAL, 4, 0.5)
    fan = [(4, 62, .33), (4.33, 66, .33), (4.67, 69, .33), (5, 74, 1), (6, 69, .5), (6.5, 74, .5), (7, 78, 1)]
    for b, m, d in fan:
        trumpet.note(b, m, d, 0.8)
        brass.note(b, m - 12, d, 0.6)
    final = tones("D", 50, 6)
    brass.chord(8, final, 4, 0.85)
    strings.chord(8, tones("D", 50, 7), 4, 0.8)
    choir.chord(8, tones("D", 62, 3), 4, 0.7)
    timp.note(8, 38, 1, 0.95)
    drums.note(8, CRASH, 3, 0.9)
    drums.note(8, KICK, 0.5, 0.9)
    return [(timp, 0.9), (brass, 0.75), (trumpet, 0.7), (strings, 0.6), (choir, 0.55), (drums, 0.7)]


def compose_victory():
    trumpet = Part("trumpet", TRUMPET, pan=0.25)
    horn = Part("horn", HORN, pan=-0.2)
    strings = Part("strings", STRINGS)
    choir = Part("choir", CHOIR)
    celesta = Part("celesta", CELESTA, pan=0.4)
    harp = Part("harp", HARP, pan=-0.35)
    timp = Part("timpani", TIMPANI)
    drums = Part("drums", DRUMS)
    line = [(0, 69, .5), (0.5, 74, .5), (1, 78, 1), (2, 79, 1), (3, 81, 1), (4, 83, 1.5), (5.5, 81, .5),
            (6, 79, .67), (6.67, 81, .67), (7.33, 83, .67), (8, 86, 4)]
    for b, m, d in line:
        trumpet.note(b, m, d, 0.85)
        horn.note(b, m - 12, d, 0.65)
    for b, ch in ((0, "D"), (2, "G"), (4, "Em"), (6, "A"), (8, "D")):
        dur = 2 if b < 8 else 4
        strings.chord(b, tones(ch, 50, 6), dur, 0.7)
        timp.note(b, bass_of(ch, 38), 0.6, 0.75)
    choir.chord(8, tones("D", 62, 4), 4, 0.75)
    for k in range(12):                                 # glissando de harpe et pluie de célesta
        harp.note(8 + k * 0.08, tones("D", 50, 14)[k], 2, 0.55)
        celesta.note(8 + k * 0.17, tones("D", 74, 12)[k], 1.5, 0.45)
    drums.note(8, CRASH, 3, 0.85)
    drums.note(8, TRIANGLE, 3, 0.5)
    return [(trumpet, 0.75), (horn, 0.6), (strings, 0.65), (choir, 0.6), (celesta, 0.6), (harp, 0.6),
            (timp, 0.8), (drums, 0.55)]


def compose_defeat():
    strings = Part("strings", STRINGS, jitter=0.01)
    horn = Part("horn", HORN, pan=-0.15)
    cello = Part("bass", CELLO)
    harp = Part("harp", HARP, pan=0.3)
    timp = Part("timpani", TIMPANI)
    for b, ch, d in ((0, "Dm", 2), (2, "Bb", 2), (4, "Gm", 2), (6, "A", 4)):
        strings.chord(b, tones(ch, 57, 3), d, 0.6)
        cello.note(b, bass_of(ch, 38), d, 0.7)
    strings.ramp(0, 10, 0.9, 0.35)
    for b, m, d in ((0, 69, 1), (1, 67, 1), (2, 65, 1.5), (3.5, 64, .5), (4, 62, 2), (6, 61, 4)):
        horn.note(b, m, d, 0.6)
    timp.note(6, 33, 2, 0.5)
    harp.note(8.5, 62, 3, 0.4)
    return [(strings, 0.75), (horn, 0.8), (cello, 0.7), (harp, 0.5), (timp, 0.6)]


def render_jingle(compose, bpm: float, beats: float, room=0.85, wet=0.5, loudness=-15.0):
    spb = 60 / bpm
    return mix(compose(), spb, beats * spb, beats, room=room, wet=wet, loudness=loudness, loop=False)


# nom -> (rendu, boucle ?, sous-titre FR, sous-titre EN)
MUSIC = {
    "lobby": (render_lobby, True, "Musique : Les Îles du Ciel", "Music: Sky Islands"),
    "combat": (render_combat, True, "Musique : Défendre l'île", "Music: Defend the Island"),
    "start": (lambda: render_jingle(compose_start, 100, 12), False, "Fanfare de début", "Opening fanfare"),
    "victory": (lambda: render_jingle(compose_victory, 96, 12), False, "Victoire !", "Victory!"),
    "defeat": (lambda: render_jingle(compose_defeat, 60, 10, wet=0.6, loudness=-17.0), False, "Défaite", "Defeat"),
}


def write_ogg(path: Path, audio: np.ndarray):
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    data = audio.astype(np.float32)
    with sf.SoundFile(path, "w", SR, 2, format="OGG", subtype="VORBIS") as f:
        for i in range(0, len(data), 4096):
            f.write(data[i:i + 4096])


def build(pack: Path, previews: Path | None = None, only: set[str] | None = None):
    """Écrit les .ogg ; retourne (événements, sous-titres FR, EN, durées en secondes)."""
    import shutil
    events, fr, en, durations = {}, {}, {}, {}
    for name, (render, loop, sub_fr, sub_en) in MUSIC.items():
        path = pack / "assets" / NS / "sounds" / "music" / f"{name}.ogg"
        if only is None or name in only or not path.exists():
            write_ogg(path, render())
        import soundfile as sf
        durations[name] = round(sf.info(path).duration, 3)
        if previews is not None:
            previews.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, previews / f"music.{name}.ogg")
        key = f"subtitles.{NS}.music.{name}"
        events[f"music.{name}"] = {"sounds": [{"name": f"{NS}:music/{name}", "stream": True}], "subtitle": key}
        fr[key], en[key] = sub_fr, sub_en
    return events, fr, en, durations


if __name__ == "__main__":
    import sys
    only = {a for a in sys.argv[1:] if a in MUSIC} or None
    ev, _, _, d = build(ROOT / "resourcepack", ROOT / "resourcepack" / "apercus" / "sons", only)
    for k, v in d.items():
        print(f"  {k}: {v:.1f} s")
