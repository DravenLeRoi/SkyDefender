package fr.dravenleroi.skydefender.game.spells.system;

import java.util.List;

/**
 * Sort qui a des réglages propres, en plus de la recharge et du coût : ils apparaissent dans la carte
 * « réglage » de sa page du panneau des paramètres (Lobby/SpellSettingsMenu), un clic sur l'icône de la carte
 * passant au réglage suivant.
 */
public interface Tunable {

    /** Réglages du sort, dans l'ordre d'affichage (au moins un). */
    List<SpellParam> params();
}
