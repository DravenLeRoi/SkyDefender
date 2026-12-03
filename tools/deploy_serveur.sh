#!/usr/bin/env bash
# Envoie le plugin SkyDefender sur le serveur Pterodactyl « SkyDefender »
# puis le recharge à chaud avec « pm reload SkyDefender » (pas de redémarrage).
#
# Le jar est assemblé ici à partir de ./gradlew classes (sans passer par la tâche jar, qui écrit
# dans le dossier plugins du serveur de dev local).
# Usage : bash tools/deploy_serveur.sh
#
# Attention : recharge même en pleine partie (la partie est perdue). Remplace le jar en ligne sans sauvegarde : le copier
# et le comparer d'abord. N'envoie ni la carte, ni config.yml ; n'exécute ni build_pack.py ni generer.py. Lire les lignes
# affichées : le script finit en succès même si le rechargement a échoué.
set -euo pipefail
cd "$(dirname "$0")/.."

# Adresse, dossier et identifiant du serveur : dans un fichier local, jamais dans le dépôt (il est public)
CONF="tools/deploy_serveur.env"
[ -f "$CONF" ] || { echo "Il manque $CONF (HOST, VOLUME et SERVER_ID du serveur)."; exit 1; }
. "$CONF"
: "${HOST:?manque dans $CONF}" "${VOLUME:?manque dans $CONF}" "${SERVER_ID:?manque dans $CONF}"

./gradlew classes -q
STAGE="build/deploy/stage"; JAR="build/deploy/SkyDefender.jar"
rm -rf build/deploy; mkdir -p "$STAGE"
cp -r build/classes/java/main/. build/resources/main/. "$STAGE/"
(cd "$STAGE" && jar cf ../SkyDefender.jar .)
echo "Jar local : $(sha1sum "$JAR" | cut -d' ' -f1)"

ssh -o BatchMode=yes "$HOST" "
set -e
tmp=\$(mktemp)
cat > \"\$tmp\"
sudo -n install -o pterodactyl -g pterodactyl -m 644 \"\$tmp\" $VOLUME/plugins/SkyDefender.jar
rm -f \"\$tmp\"
if ! sudo -n docker ps --format '{{.Names}}' | grep -q ${VOLUME##*/}; then echo 'Serveur arrêté : jar copié, il sera chargé au prochain démarrage.'; exit 0; fi
cd /var/www/pterodactyl
echo 'app(Pterodactyl\Repositories\Wings\DaemonCommandRepository::class)->setServer(Pterodactyl\Models\Server::find($SERVER_ID))->send(\"pm reload SkyDefender\"); echo \"COMMANDE ENVOYEE\";' \
  | sudo -n -u www-data env HOME=/tmp TERM=dumb php artisan tinker 2>&1 | grep -E 'COMMANDE ENVOYEE|Exception|Error'
sleep 12
sudo -n docker logs --since 20s ${VOLUME##*/} 2>&1 | grep -aE 'SkyDefender|has been reloaded|SEVERE|Exception|ERROR' | head -20
" < "$JAR"
