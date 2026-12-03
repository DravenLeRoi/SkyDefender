package fr.dravenleroi.skydefender.game.spells.system;

import org.bukkit.entity.Player;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/** Recharge de chaque sort, par joueur : instant de fin et durée totale (pour la jauge du HUD). */
public final class SpellCooldowns {

    private SpellCooldowns() {}

    private record Entry(long endsAt, long totalMillis) {}

    private static final Map<UUID, Map<String, Entry>> cooldowns = new HashMap<>();

    /** Démarre la recharge du sort (durée de config.yml, voir SpellRegistry#cooldownTicks). */
    public static void start(Player player, Spell spell) {
        // Au camp d'entraînement, toutes les recharges sont ramenées à 3 secondes
        long total = fr.dravenleroi.skydefender.lobby.Training.isIn(player)
                ? Math.min(fr.dravenleroi.skydefender.lobby.Training.COOLDOWN_MS, SpellRegistry.cooldownTicks(spell) * 50L)
                : SpellRegistry.cooldownTicks(spell) * 50L;
        // Baguette de Sureau en main : recharge réduite (relics.elder-wand.cooldown-reduction)
        total = Math.round(total * fr.dravenleroi.skydefender.game.relics.Relics.cooldownFactor(player));
        cooldowns.computeIfAbsent(player.getUniqueId(), k -> new HashMap<>())
                .put(spell.getId(), new Entry(System.currentTimeMillis() + total, total));
    }

    /** Temps restant en millisecondes (0 : sort prêt). */
    public static long remainingMillis(Player player, Spell spell) {
        Map<String, Entry> map = cooldowns.get(player.getUniqueId());
        if (map == null) return 0;
        Entry entry = map.get(spell.getId());
        if (entry == null) return 0;
        return Math.max(0, entry.endsAt() - System.currentTimeMillis());
    }

    public static boolean isReady(Player player, Spell spell) {
        return remainingMillis(player, spell) == 0;
    }

    /** Part de la recharge déjà écoulée, de 0 (vient d'être lancé) à 1 (prêt). */
    public static double progress(Player player, Spell spell) {
        Map<String, Entry> map = cooldowns.get(player.getUniqueId());
        Entry entry = map == null ? null : map.get(spell.getId());
        if (entry == null || entry.totalMillis() <= 0) return 1;
        long remaining = Math.max(0, entry.endsAt() - System.currentTimeMillis());
        return 1.0 - (double) remaining / entry.totalMillis();
    }

    /** Oublie les recharges d'un joueur (sortie du camp d'entraînement). */
    public static void clear(Player player) {
        cooldowns.remove(player.getUniqueId());
    }

    /** Remet toutes les recharges à zéro (nouvelle partie). */
    public static void reset() {
        cooldowns.clear();
    }
}
