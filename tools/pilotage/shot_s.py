"""python shot_s.py <nom> : capture la fenêtre Minecraft, écrit previews/captures/<nom>.png et une copie réduite _s."""
import sys, os, time
import pygetwindow as gw
from PIL import ImageGrab
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "previews", "captures")
os.makedirs(d, exist_ok=True)
w = [w for w in gw.getAllWindows() if w.title.startswith("Minecraft")][0]
img = ImageGrab.grab(bbox=(w.left, w.top, w.right, w.bottom), all_screens=True)
img.save(os.path.join(d, sys.argv[1] + ".png"))
f = float(sys.argv[2]) if len(sys.argv) > 2 else 2
img.resize((int(img.width / f), int(img.height / f))).save(os.path.join(d, sys.argv[1] + "_s.png"))
