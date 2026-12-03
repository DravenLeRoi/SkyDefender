package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.SkyDefender;

import java.util.*;

public class SpellRegistry {

    private static final List<Spell> spells = new ArrayList<>();

    // Sorts débloqués par joueur — en mémoire, non persisté
    private static final Map<UUID, Set<Spell>> unlockedSpells = new HashMap<>();

    public static void register(Spell spell) {
        spells.add(spell);
    }

    public static List<Spell> getAll() {
        return Collections.unmodifiableList(spells);
    }

    /**
     * Cooldown effectif d'un sort, en ticks : la valeur « cooldowns.<id> » de config.yml (en secondes),
     * sinon la valeur par défaut du sort.
     */
    public static int cooldownTicks(Spell spell) {
        double seconds = SkyDefender.inst.getConfig()
                .getDouble("cooldowns." + spell.getId(), spell.getCooldownTicks() / 20.0);
        return (int) Math.round(Math.max(0, seconds) * 20);
    }

    /**
     * Coût de déblocage effectif, en niveaux d'expérience : la valeur « unlock-levels.<id> » de config.yml,
     * sinon la valeur par défaut du sort.
     */
    public static int unlockLevels(Spell spell) {
        return Math.max(0, SkyDefender.inst.getConfig()
                .getInt("unlock-levels." + spell.getId(), spell.getUnlockLevels()));
    }

    /** Faux si l'hôte a retiré ce sort de la partie (liste « disabled-spells » de config.yml). */
    public static boolean isEnabled(Spell spell) {
        return !SkyDefender.inst.getConfig().getStringList("disabled-spells").contains(spell.getId());
    }

    /** Sorts autorisés dans la partie, dans l'ordre d'enregistrement. */
    public static List<Spell> getEnabled() {
        List<Spell> result = new ArrayList<>();
        for (Spell spell : spells) if (isEnabled(spell)) result.add(spell);
        return result;
    }

    // ── Craft / déblocage ────────────────────────────────────────────────────

    /** Débloque un sort pour un joueur donné */
    public static void unlock(UUID uuid, Spell spell) {
        unlockedSpells.computeIfAbsent(uuid, k -> new HashSet<>()).add(spell);
    }

    /** Oublie tous les sorts débloqués (nouvelle partie) */
    public static void resetUnlocks() {
        unlockedSpells.clear();
    }

    /** Bloque un sort pour un joueur donné */
    public static void lock(UUID uuid, Spell spell) {
        unlockedSpells.computeIfAbsent(uuid, k -> new HashSet<>()).remove(spell);
    }

    /**
     * Un sort est débloqué si :
     * - il ne coûte aucun niveau (donc disponible par défaut), OU
     * - le joueur l'a explicitement acheté.
     */
    public static boolean isUnlocked(UUID uuid, Spell spell) {
        if (!isEnabled(spell)) return false;
        // Au camp d'entraînement, tous les sorts de la partie sont connus
        org.bukkit.entity.Player player = org.bukkit.Bukkit.getPlayer(uuid);
        if (player != null && fr.dravenleroi.skydefender.lobby.Training.isIn(player)) return true;
        if (unlockLevels(spell) == 0) return true;
        Set<Spell> unlocked = unlockedSpells.get(uuid);
        return unlocked != null && unlocked.contains(spell);
    }

    /** Sorts actuellement utilisables par le joueur (par défaut + craftés) */
    public static List<Spell> getUnlocked(UUID uuid) {
        List<Spell> result = new ArrayList<>();
        for (Spell spell : spells) {
            if (isUnlocked(uuid, spell)) result.add(spell);
        }
        return result;
    }
}