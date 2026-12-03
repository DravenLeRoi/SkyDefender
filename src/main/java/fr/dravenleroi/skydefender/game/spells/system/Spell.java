package fr.dravenleroi.skydefender.game.spells.system;

import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;

import java.util.List;

public interface Spell {

    enum Click { LEFT, RIGHT }
    enum Type { OFFENSIVE, DEFENSIVE, CONTROL, MOBILITY, SKYVENCE }

    String getName();
    String getDescription();
    /** Cooldown par défaut, en ticks. La valeur réellement appliquée vient de SpellRegistry#cooldownTicks. */
    int getCooldownTicks();
    Type getType();

    /** Identifiant stable du sort (clé de config) : nom de la classe en minuscules. */
    default String getId() {
        return getClass().getSimpleName().toLowerCase();
    }

    boolean cast(Player player);

    /** Sort qui déplace son lanceur : refusé, sans rien coûter, à un joueur pris dans les glaces d'Imobulus. */
    default boolean movesCaster() {
        return false;
    }

    /**
     * Coût de déblocage par défaut, en niveaux d'expérience (0 = disponible d'office).
     * La valeur réellement appliquée vient de SpellRegistry#unlockLevels.
     */
    default int getUnlockLevels() {
        return 0;
    }
}