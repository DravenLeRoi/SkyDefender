#!/bin/sh
# PartyGames seulement : ces clics à des endroits fixes tomberaient au hasard dans les menus de SkyDefender.
echo "Script de PartyGames : à ne pas lancer sur SkyDefender."; exit 1
# carte.sh <x de la map> <capture> : recharge le plugin, règle la map de la manche 1, lance et capture.
python commande.py "pm reload PartyGames"; sleep 8
python mc.py key 5; sleep 0.5
python mc.py click 1288 700 right; sleep 1.5
python mc.py click 1289 653; sleep 1.5
python mc.py click 1326 617 right; sleep 1.5
python mc.py click 1218 654; sleep 1.5
python mc.py click $1 582; sleep 1.2
python mc.py click 1146 725; sleep 1.2
python mc.py click 1289 653; sleep 1.5
sh lancer.sh
python mc.py shot "$2"
