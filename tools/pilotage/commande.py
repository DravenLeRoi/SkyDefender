"""python commande.py "commande" (sans la barre : Git Bash la transformerait en chemin) : ouvre le chat avec « / », colle la commande, Entrée."""
import sys, time, subprocess
import pyautogui, pygetwindow as gw
w = [w for w in gw.getAllWindows() if w.title.startswith("Minecraft")][0]
try: w.activate()
except Exception: pass
time.sleep(0.6)
subprocess.run("clip", input=("/" + sys.argv[1].lstrip("/")).encode("utf-16-le"), check=True)
pyautogui.write("/"); time.sleep(0.6)
pyautogui.press("end"); pyautogui.press("backspace"); time.sleep(0.2)
pyautogui.hotkey("ctrl", "v"); time.sleep(0.3)
pyautogui.press("enter")
