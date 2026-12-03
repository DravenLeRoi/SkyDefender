#!/bin/sh
# PartyGames seulement : ces clics à des endroits fixes tomberaient au hasard dans les menus de SkyDefender.
echo "Script de PartyGames : à ne pas lancer sur SkyDefender."; exit 1
# Depuis le menu Jeux : sélectionne Spleef, revient, lance, passe le tutoriel, choisit une compétence.
python mc.py click 1326 617; sleep 1.2
python mc.py click 1146 725; sleep 1.2
python mc.py click 1182 725; sleep 12
python -c "import pyautogui,time; pyautogui.keyDown('shift'); time.sleep(1.8); pyautogui.keyUp('shift')"
sleep 20
python mc.py click 1218 635; sleep 2
