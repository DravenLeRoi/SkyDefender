package fr.dravenleroi.skydefender;

import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;
import org.bukkit.persistence.PersistentDataType;

/**
 * Éléments de l'écran qu'un joueur a masqués (/sd sidebar, /sd map). Gardé sur le joueur : son choix tient après une
 * reconnexion, un rechargement du plugin ou un redémarrage du serveur.
 */
public enum HudPrefs {

    SIDEBAR("hide_sidebar"),
    MAP("hide_map");

    private final NamespacedKey key;

    HudPrefs(String key) {
        this.key = new NamespacedKey("skydefender", key);
    }

    public boolean hidden(Player p) {
        return p.getPersistentDataContainer().has(key);
    }

    /** Inverse le choix ; renvoie vrai si l'élément est maintenant affiché. */
    public boolean toggle(Player p) {
        if (hidden(p)) {
            p.getPersistentDataContainer().remove(key);
            return true;
        }
        p.getPersistentDataContainer().set(key, PersistentDataType.BYTE, (byte) 1);
        return false;
    }
}
