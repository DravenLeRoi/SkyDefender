"""python souris.py <right|left> [durée en s] : clic « matériel » (SendInput) sans déplacer la souris.

À utiliser en jeu, souris capturée (viser d'abord avec /tp ... lacet tangage) : cliquer une entité,
utiliser l'objet en main. mc.py click reste pour les menus (curseur libre).
"""
import ctypes
import sys
import time
from ctypes import wintypes

import pygetwindow as gw

ULONG_PTR = ctypes.c_size_t


class MI(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KI(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class U(ctypes.Union):
    _fields_ = [("mi", MI), ("ki", KI)]


class INP(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", U)]


def mouse(flags):
    i = INP(type=0)
    i.u.mi = MI(0, 0, 0, flags, 0, 0)
    ctypes.windll.user32.SendInput(1, ctypes.byref(i), ctypes.sizeof(i))


if __name__ == "__main__":
    button = sys.argv[1] if len(sys.argv) > 1 else "right"
    hold = float(sys.argv[2]) if len(sys.argv) > 2 else 0.18
    w = [w for w in gw.getAllWindows() if w.title.startswith("Minecraft")][0]
    if not w.isActive:
        try:
            w.activate()
        except Exception:
            pass
        time.sleep(0.6)
    down, up = (0x0008, 0x0010) if button == "right" else (0x0002, 0x0004)
    mouse(down)
    time.sleep(hold)
    mouse(up)
