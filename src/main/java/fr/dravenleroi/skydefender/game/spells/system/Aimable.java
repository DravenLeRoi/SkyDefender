package fr.dravenleroi.skydefender.game.spells.system;

import org.bukkit.entity.Player;

/**
 * Sort qui a un aperçu de visée : tant que le joueur tient la baguette et que la case active du deck contient
 * ce sort, {@link SpellAim} appelle {@link #preview} toutes les 2 ticks. L'aperçu utilise le même calcul de
 * cible que le lancer, et n'est visible que par le lanceur.
 */
public interface Aimable {

    /** Place les marqueurs et surbrillances de l'aperçu dans {@code view} (rien de persistant ici). */
    void preview(Player caster, SpellAim.View view);
}
