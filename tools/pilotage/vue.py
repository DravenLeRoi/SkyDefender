"""python vue.py <capture.png> <attente en s> "commande 1" ["commande 2" ...]

Envoie des commandes dans le chat (sans la barre : Git Bash la transformerait en chemin), attend,
puis capture la fenêtre et écrit aussi une version réduite (<capture>_s.png) facile à regarder.
Pratique pour inspecter une map : "gamemode spectator", "tp @s x y z lacet tangage".
"""
import subprocess
import sys
import time

import pyautogui
import pygetwindow as gw
from PIL import Image, ImageGrab

pyautogui.FAILSAFE = False
out, wait, commands = sys.argv[1], float(sys.argv[2]), sys.argv[3:]
w = [w for w in gw.getAllWindows() if w.title.startswith("Minecraft")][0]
try:
    w.activate()
except Exception:
    pass
time.sleep(0.5)
for cmd in commands:
    subprocess.run("clip", input=("/" + cmd.lstrip("/")).encode("utf-16-le"), check=True)
    pyautogui.write("/")
    time.sleep(0.5)
    pyautogui.press("end")
    pyautogui.press("backspace")
    time.sleep(0.15)
    pyautogui.hotkey("ctrl", "v")
    time.sleep(0.25)
    pyautogui.press("enter")
    time.sleep(0.5)
time.sleep(wait)
img = ImageGrab.grab(bbox=(w.left, w.top, w.right, w.bottom), all_screens=True)
img.save(out)
small = out.rsplit(".", 1)[0] + "_s.png"
img.resize((img.width // 2, img.height // 2)).save(small)
print(small)
