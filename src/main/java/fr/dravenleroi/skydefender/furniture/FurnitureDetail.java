package fr.dravenleroi.skydefender.furniture;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.lobby.EditMode;
import org.bukkit.Bukkit;
import org.bukkit.NamespacedKey;
import org.bukkit.World;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Interaction;
import org.bukkit.entity.Player;
import org.bukkit.persistence.PersistentDataType;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Affichage des meubles 3D, au choix de chaque joueur (PC modeste) : le serveur n'envoie plus au joueur les meubles
 * que son niveau écarte, ni leurs zones de clic. Le choix est gardé avec le joueur, d'une connexion à l'autre.
 * <ul>
 *   <li>Normal : tout ;</li>
 *   <li>Réduit : sans les bibelots (petits objets sur lesquels on ne bute pas et où l'on ne s'assoit pas) ;</li>
 *   <li>Minimal : seulement les meubles qui ont une case solide.</li>
 * </ul>
 * Un meuble à case solide n'est jamais caché : le joueur buterait contre du vide. Les lumières sont des blocs à part,
 * elles ne changent pas. En mode édition tout est montré.
 */
public final class FurnitureDetail {

    private FurnitureDetail() {}

    public enum Level {
        NORMAL("Normal", "tous les meubles"),
        REDUCED("Réduit", "sans les bibelots"),
        MINIMAL("Minimal", "seulement les meubles contre lesquels on bute");

        public final String label, hint;

        Level(String label, String hint) {
            this.label = label;
            this.hint = hint;
        }

        public Level next() {
            return values()[(ordinal() + 1) % values().length];
        }
    }

    private static final NamespacedKey KEY = new NamespacedKey("skydefender", "furniture_detail");
    /** Niveau réellement appliqué à chaque joueur connecté (mode édition : Normal). */
    private static final Map<UUID, Level> applied = new HashMap<>();

    /** Le niveau choisi par le joueur. */
    public static Level of(Player p) {
        String raw = p.getPersistentDataContainer().get(KEY, PersistentDataType.STRING);
        if (raw != null)
            for (Level l : Level.values()) if (l.name().equals(raw)) return l;
        return Level.NORMAL;
    }

    public static void set(Player p, Level level) {
        if (level == Level.NORMAL) p.getPersistentDataContainer().remove(KEY);
        else p.getPersistentDataContainer().set(KEY, PersistentDataType.STRING, level.name());
        sync(p);
    }

    private static Level effective(Player p) {
        return EditMode.isEditing(p) ? Level.NORMAL : of(p);
    }

    /** Ce meuble est-il affiché à ce niveau ? */
    static boolean shown(FurnitureType t, Level level) {
        if (level == Level.NORMAL || !t.cells().isEmpty()) return true;
        if (level == Level.MINIMAL) return false;
        return !t.seats().isEmpty() || !Furniture.small(t);
    }

    private static void apply(Player p, Level level, Entity part, FurnitureType t) {
        // Zone de clic déjà cachée à tous (inutile aux joueurs) : celle-là n'est montrée qu'aux éditeurs, par Furniture
        if (part instanceof Interaction i && !i.isVisibleByDefault()) return;
        if (shown(t, level)) p.showEntity(SkyDefender.inst, part);
        else p.hideEntity(SkyDefender.inst, part);
    }

    /** Un meuble vient d'être posé, de changer d'état ou d'être chargé : chaque joueur le voit selon son niveau. */
    static void apply(Entity part, FurnitureType t) {
        for (Player p : Bukkit.getOnlinePlayers()) {
            Level level = applied.getOrDefault(p.getUniqueId(), Level.NORMAL);
            if (level != Level.NORMAL || !shown(t, Level.MINIMAL)) apply(p, level, part, t);
        }
    }

    /** Remet tous les meubles chargés au niveau du joueur (connexion, changement de niveau, mode édition). */
    private static void sync(Player p) {
        Level level = effective(p);
        Level before = applied.put(p.getUniqueId(), level);
        if (level == Level.NORMAL && before == null) return;      // rien ne lui a encore été caché
        for (World w : Bukkit.getWorlds())
            Furniture.visit(w.getEntities(), (part, t) -> apply(p, level, part, t));
    }

    /** Arrêt du plugin : tout est remontré (ce qui a été caché l'a été au nom de cette version du plugin). */
    static void shutdown() {
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (applied.getOrDefault(p.getUniqueId(), Level.NORMAL) == Level.NORMAL) continue;
            for (World w : Bukkit.getWorlds())
                Furniture.visit(w.getEntities(), (part, t) -> apply(p, Level.NORMAL, part, t));
        }
        applied.clear();
    }

    /** Chaque seconde : joueurs qui arrivent, qui changent de niveau, ou qui entrent en mode édition ou en sortent. */
    static void tick() {
        applied.keySet().removeIf(id -> Bukkit.getPlayer(id) == null);
        for (Player p : Bukkit.getOnlinePlayers())
            if (effective(p) != applied.get(p.getUniqueId())) sync(p);
    }
}
