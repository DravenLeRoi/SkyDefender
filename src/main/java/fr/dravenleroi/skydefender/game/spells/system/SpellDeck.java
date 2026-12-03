package fr.dravenleroi.skydefender.game.spells.system;

import org.bukkit.entity.Player;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Deck de sorts porté par la baguette : {@link #SIZE} cases par joueur, dont une active.
 * Clic droit lance le sort de la case active, accroupi + molette change de case,
 * et le menu radial (jeter la baguette) choisit le sort de la case active.
 */
public final class SpellDeck {

    private SpellDeck() {}

    public static final int SIZE = 4;

    /** Après un choix dans le menu radial, le clic droit qui l'a validé ne doit pas aussi lancer le sort. */
    private static final long LOCK_AFTER_PICK_MS = 300L;

    private static final class Deck {
        final Spell[] slots = new Spell[SIZE];
        int active = 0;
        long lockedUntil = 0;
    }

    private static final Map<UUID, Deck> decks = new HashMap<>();

    private static Deck deck(Player player) {
        return decks.computeIfAbsent(player.getUniqueId(), uuid -> {
            // Nouveau deck : garni des sorts disponibles d'office (coût de déblocage nul)
            Deck d = new Deck();
            int i = 0;
            for (Spell spell : SpellRegistry.getUnlocked(uuid)) {
                if (i >= SIZE) break;
                d.slots[i++] = spell;
            }
            return d;
        });
    }

    /** Sort de la case {@code slot}, ou null si elle est vide. */
    public static Spell get(Player player, int slot) {
        return deck(player).slots[slot];
    }

    public static int activeSlot(Player player) {
        return deck(player).active;
    }

    /** Sort de la case active, ou null. */
    public static Spell active(Player player) {
        Deck d = deck(player);
        return d.slots[d.active];
    }

    /** Case qui contient ce sort, ou -1. */
    public static int slotOf(Player player, Spell spell) {
        Spell[] slots = deck(player).slots;
        for (int i = 0; i < SIZE; i++) if (slots[i] == spell) return i;
        return -1;
    }

    /** Passe à la case suivante ({@code direction} = 1) ou précédente (-1). */
    public static void cycle(Player player, int direction) {
        Deck d = deck(player);
        d.active = Math.floorMod(d.active + direction, SIZE);
    }

    /**
     * Met le sort dans la case active (choix du menu radial). S'il était déjà dans une autre case,
     * les deux cases échangent leur contenu, pour qu'un sort ne soit jamais en double.
     */
    public static void pickForActiveSlot(Player player, Spell spell) {
        Deck d = deck(player);
        int previous = slotOf(player, spell);
        if (previous >= 0 && previous != d.active) d.slots[previous] = d.slots[d.active];
        d.slots[d.active] = spell;
        d.lockedUntil = System.currentTimeMillis() + LOCK_AFTER_PICK_MS;
    }

    /** Range un sort fraîchement débloqué dans la première case vide (rien si le deck est plein). */
    public static boolean addIfRoom(Player player, Spell spell) {
        Deck d = deck(player);
        if (slotOf(player, spell) >= 0) return true;
        for (int i = 0; i < SIZE; i++) {
            if (d.slots[i] == null) {
                d.slots[i] = spell;
                return true;
            }
        }
        return false;
    }

    /** True juste après un choix dans le menu radial (le clic de validation ne lance rien). */
    public static boolean isLocked(Player player) {
        return System.currentTimeMillis() < deck(player).lockedUntil;
    }

    /** Oublie le deck d'un joueur (sortie du camp d'entraînement) : il repart des sorts qu'il connaît. */
    public static void clear(Player player) {
        decks.remove(player.getUniqueId());
    }

    /** Vide tous les decks (nouvelle partie). */
    public static void clearAll() {
        decks.clear();
    }
}
