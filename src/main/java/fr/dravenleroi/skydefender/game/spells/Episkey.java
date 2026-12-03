package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;

/**
 * Episkey : un cercle runique 3D (fx/episkey) se pose au sol et soigne d'un cœur par seconde, pendant
 * 5 secondes, les joueurs qui s'y tiennent. Aperçu : cercle rose de la zone de soin.
 */
public class Episkey implements Spell, Aimable {

    private static final double RADIUS = 3;
    private static final int DURATION = 100;

    @Override
    public String getName() { return "Episkey"; }

    @Override
    public String getDescription() {
        return "Crée une zone de soin qui restaure progressivement la santé de tous les joueurs présents à l'intérieur, ennemis compris.";
    }

    @Override
    public int getCooldownTicks() { return 20 * 40; }

    @Override
    public int getUnlockLevels() {
        return 8;
    }

    @Override
    public Type getType() { return Type.DEFENSIVE; }

    private static Location ground(Player p) {
        return SafeSpot.ground(p.getLocation(), 0.03);
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        view.marker("zone", "fx/zone/rose", ground(caster), SpellFx.grounded((float) RADIUS, 0.1f));
    }

    @Override
    public boolean cast(Player player) {
        // Zone posée au sol, même si l'on saute au moment du lancer
        Location center = ground(player);
        World world = player.getWorld();
        SpellAim.clear(player);

        // Cercle runique qui s'ouvre au sol (la texture tourne toute seule)
        ItemDisplay circle = SpellFx.spawn(ground(player).add(0, 0.01, 0), "fx/episkey", SpellFx.grounded(0.2f, 0.05f));
        SpellFx.animate(circle, SpellFx.grounded((float) RADIUS, (float) RADIUS, 0.05f, SpellFx.yaw(90)), 8);

        world.spawnParticle(Particle.TOTEM_OF_UNDYING, center, 60, 1.5, 1, 1.5, 0.15);
        world.spawnParticle(Particle.END_ROD, center.clone().add(0, 0.2, 0), 30, 2, 0.1, 2, 0.03);
        SpellFx.sound(center, "spell.episkey", 1.2f, 1f);

        final int[] ticks = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            int t = ticks[0]++;
            if (t >= DURATION) {
                SpellFx.shrinkAndRemove(circle, 8, 1);
                world.spawnParticle(Particle.TOTEM_OF_UNDYING, center, 40, 1.5, 0.5, 1.5, 0.08);
                for (int h = 0; h < 6; h++) {
                    int fh = h;
                    Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () ->
                            world.spawnParticle(Particle.END_ROD, center.clone().add(0, fh * 0.5, 0), 5, 0.3, 0.1, 0.3, 0.01), h);
                }
                task.cancel();
                return;
            }

            // Lucioles roses qui montent de la zone
            if (t % 3 == 0) {
                double a = Math.random() * Math.PI * 2, r = Math.random() * RADIUS;
                world.spawnParticle(Particle.END_ROD, center.clone().add(Math.cos(a) * r, 0.1, Math.sin(a) * r), 0, 0, 0.08, 0, 1);
            }
            if (t % 10 == 0) {
                double a = Math.random() * Math.PI * 2, r = Math.random() * RADIUS;
                world.spawnParticle(Particle.HEART, center.clone().add(Math.cos(a) * r, 0.6 + Math.random(), Math.sin(a) * r), 1, 0, 0, 0, 0);
            }

            // Soin d'un cœur par seconde
            if (t % 20 != 0) return;
            boolean healed = false;
            for (Player p : world.getNearbyPlayers(center, RADIUS)) {
                // Ni les morts (en attente de réapparition), ni les spectateurs
                if (p.isDead() || p.getGameMode() == GameMode.SPECTATOR || !Targeting.inCircle(p, center, RADIUS)) continue;
                // Aura de terreur du Maître de la Mort : aucune régénération
                if (Relics.isTerrified(p)) continue;
                AttributeInstance max = p.getAttribute(Attribute.MAX_HEALTH);
                if (max == null || p.getHealth() >= max.getValue()) continue;
                p.setHealth(Math.min(p.getHealth() + 2.0, max.getValue()));
                p.spawnParticle(Particle.HEART, p.getLocation().add(0, 1.5, 0), 3, 0.3, 0.3, 0.3, 0);
                if (!Relics.isCloaked(p))
                    world.spawnParticle(Particle.END_ROD, p.getLocation().add(0, 0.1, 0), 8, 0.4, 0.05, 0.4, 0.02);
                healed = true;
            }
            SpellFx.sound(center, "spell.episkey_pulse", healed ? 0.8f : 0.4f, 1f);
        }, 0L, 1L);

        return true;
    }
}
