"""Texture des taches du parchemin du wiki, raccordable sans couture (bruit construit par FFT, donc périodique).

python tools/wiki_texture.py   écrit wiki/images/taches.png (tirage fixe : même image à chaque fois)
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'wiki' / 'images' / 'taches.png'

N = 768
rng = np.random.default_rng(1793)
fy = np.fft.fftfreq(N)[:, None]
fx = np.fft.fftfreq(N)[None, :]
f = np.sqrt(fx ** 2 + fy ** 2)
f[0, 0] = 1


def field(power, cut):
    spec = (rng.normal(size=(N, N)) + 1j * rng.normal(size=(N, N))) / f ** power * np.exp(-(f / cut) ** 2)
    spec[0, 0] = 0
    v = np.fft.ifft2(spec).real
    return (v - v.mean()) / v.std()


big = field(1.6, .02)       # grandes marbrures
mid = field(1.4, .06)       # taches moyennes
fine = field(1.0, .25)      # bord irrégulier des taches
s = 0.7 * big + 0.5 * mid + 0.15 * fine
haze = np.clip((s + 2.5) / 5, 0, 1) * 0.16                 # marbrure douce partout
blot = np.clip((s - 0.35) * 0.55, 0, 1) ** 1.1 * 0.3       # taches d'eau
rim = np.exp(-((s - 0.35) / 0.07) ** 2) * 0.16              # liseré plus sombre au bord des taches
spots = np.clip((field(1.2, .12) - 2.3) * 0.9, 0, 1) * 0.35  # petites rousseurs
alpha = np.clip(haze + blot + rim + spots, 0, 0.62)

img = np.zeros((N, N, 4), np.uint8)
img[..., 0], img[..., 1], img[..., 2] = 112, 70, 26
img[..., 3] = (alpha * 255).round().astype(np.uint8)
Image.fromarray(img, 'RGBA').save(OUT, optimize=True)
print(OUT)
