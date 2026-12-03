"""Pilote le client Minecraft : python mc.py <action> [args]
  shot <fichier>         capture de la fenêtre
  chat <texte>           ouvre le chat (t), colle le texte, Entrée
  key <touche> [n]       appuie sur une touche
  click <x> <y> [right]  clic (coordonnées dans la fenêtre)
  move <x> <y>           déplace la souris
"""
import sys, time, subprocess
import pyautogui, pygetwindow as gw
from PIL import ImageGrab
pyautogui.FAILSAFE = False

def win():
    w = [w for w in gw.getAllWindows() if w.title.startswith("Minecraft")][0]
    if not w.isActive:
        try: w.activate()
        except Exception: pass
        time.sleep(0.6)
    return w

a = sys.argv[1]
w = win()
if a == "shot":
    img = ImageGrab.grab(bbox=(w.left, w.top, w.right, w.bottom), all_screens=True)
    img.save(sys.argv[2]); print(w.left, w.top, w.width, w.height)
elif a == "chat":
    subprocess.run("clip", input=sys.argv[2].encode("utf-16-le"), check=True)
    pyautogui.press("t"); time.sleep(0.5)
    pyautogui.hotkey("ctrl", "v"); time.sleep(0.3)
    pyautogui.press("enter")
elif a == "key":
    for _ in range(int(sys.argv[3]) if len(sys.argv) > 3 else 1):
        pyautogui.keyDown(sys.argv[2]); time.sleep(0.1); pyautogui.keyUp(sys.argv[2]); time.sleep(0.15)
elif a == "click":
    b = "right" if len(sys.argv) > 4 else "left"
    pyautogui.moveTo(w.left + int(sys.argv[2]), w.top + int(sys.argv[3]), duration=0.2)
    time.sleep(0.15); pyautogui.mouseDown(button=b); time.sleep(0.12); pyautogui.mouseUp(button=b)
elif a == "move":
    pyautogui.moveTo(w.left + int(sys.argv[2]), w.top + int(sys.argv[3]))
