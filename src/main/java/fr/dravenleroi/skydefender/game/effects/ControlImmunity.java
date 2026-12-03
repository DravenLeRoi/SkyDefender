package fr.dravenleroi.skydefender.game.effects;

import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Particle;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Immunité aux contrôles : un joueur qui subit deux sorts de contrôle d'affilée (Expelliarmus, Stupéfix,
 * Imobulus, Ventus, Accio, Switch) devient insensible aux contrôles pendant le second, puis 5 secondes après.
 * « D'affilée » : le second arrive moins de 5 secondes après la fin du premier.
 * Pendant l'immunité, les sorts de contrôle ne le ciblent plus (pas d'aperçu sur lui, et un sort qui n'a
 * aucune autre cible ne part pas, sans consommer sa recharge).
 */
public final class ControlImmunity {

    private ControlImmunity() {}

    /** Délai après la fin d'un contrôle pendant lequel un nouveau contrôle compte comme « d'affilée ». */
    private static final long CHAIN_WINDOW_MS = 5_000;
    /** Immunité après la fin du second contrôle. */
    private static final int IMMUNITY_TICKS = 20 * 5;

    /** Instant de fin du dernier contrôle subi, par joueur. */
    private static final Map<UUID, Long> lastControlEnd = new HashMap<>();

    /** Le joueur est-il insensible aux contrôles ? (toujours faux pour une créature ou un mannequin) */
    public static boolean isImmune(Entity e) {
        return e instanceof Player p && Effect.IMMUNE.hasEffect(p);
    }

    /**
     * À appeler quand un contrôle prend sur ce joueur, après l'avoir appliqué.
     * @param controlTicks durée du contrôle (0 pour un contrôle instantané comme Switch)
     */
    public static void controlled(Player p, int controlTicks) {
        if (isImmune(p)) return;
        long now = System.currentTimeMillis();
        long end = now + Math.max(0, controlTicks) * 50L;
        Long previous = lastControlEnd.get(p.getUniqueId());
        if (previous == null || now > previous + CHAIN_WINDOW_MS) {
            lastControlEnd.put(p.getUniqueId(), end);
            return;
        }
        // Second contrôle d'affilée : immunisé jusqu'à 5 s après sa fin
        lastControlEnd.remove(p.getUniqueId());
        Effect.IMMUNE.apply(p, Math.max(0, controlTicks) + IMMUNITY_TICKS);
        SpellHud.flash(p, Component.text("Immunisé aux contrôles", TextColor.color(255, 225, 120)));
        p.getWorld().spawnParticle(Particle.END_ROD, p.getLocation().add(0, 1, 0), 20, 0.35, 0.6, 0.35, 0.04);
        SpellFx.sound(p.getLocation(), "spell.protego_block", 0.8f, 1.4f);
    }

    /** Nouvelle partie : on oublie les contrôles passés. */
    public static void reset() {
        lastControlEnd.clear();
    }
}
