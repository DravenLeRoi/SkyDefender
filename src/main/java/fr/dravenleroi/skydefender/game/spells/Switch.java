package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.joml.AxisAngle4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

/**
 * Switch : échange de place avec l'entité visée. Deux flèches 3D (fx/switch) tournent au-dessus des deux
 * protagonistes. Aperçu : cible en surbrillance, flèches au-dessus d'elle.
 */
public class Switch implements Spell, Aimable {

    private static final double RANGE = 15;
    private static final double CONE = 15;

    @Override
    public String getName() {
        return "Switch";
    }

    @Override
    public String getDescription() {
        return "Vous changez de place avec le joueur ou la créature que vous visez.";
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 40;
    }

    @Override
    public int getUnlockLevels() {
        return 6;
    }

    @Override
    public Type getType() {
        return Type.CONTROL;
    }

    @Override
    public boolean movesCaster() { return true; }

    private static LivingEntity target(Player player) {
        return SafeSpot.bestTarget(player, Targeting.inSight(player, RANGE, CONE).stream()
                .filter(e -> !fr.dravenleroi.skydefender.game.effects.ControlImmunity.isImmune(e))
                .filter(e -> !fr.dravenleroi.skydefender.game.Shield.forbids(player, e.getLocation())).toList());
    }

    private static Location above(Entity e) {
        return e.getLocation().add(0, e.getHeight() + 0.7, 0);
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        LivingEntity target = target(caster);
        if (target == null) return;
        view.glow(target);
        view.marker("fleches", "fx/switch", above(target), SpellFx.scale(0.5f), Display.Billboard.CENTER);
    }

    @Override
    public boolean cast(Player player) {
        LivingEntity target = target(player);
        if (target == null)
            return false;
        SpellAim.clear(player);

        Location a = player.getLocation();
        Location b = target.getLocation();
        a.getWorld().spawnParticle(Particle.REVERSE_PORTAL, a.clone().add(0, 1, 0), 40, 0.3, 0.7, 0.3, 0.1);
        b.getWorld().spawnParticle(Particle.REVERSE_PORTAL, b.clone().add(0, 1, 0), 40, 0.3, 0.7, 0.3, 0.1);

        target.teleport(a);
        player.teleport(b);
        if (target instanceof Player swapped) {
            GamePlayerInteracts.tag(swapped, player);
            fr.dravenleroi.skydefender.game.effects.ControlImmunity.controlled(swapped, 0);
        }
        target.setFallDistance(0);
        player.setFallDistance(0);

        SpellFx.sound(a, "spell.switch");
        SpellFx.sound(b, "spell.switch");
        spin(player);
        spin(target);
        return true;
    }

    /** Flèches qui apparaissent au-dessus de l'entité et tournent pendant une seconde en la suivant. */
    private void spin(Entity e) {
        ItemDisplay d = SpellFx.spawn(above(e), "fx/switch", SpellFx.scale(0.05f));
        d.setBillboard(Display.Billboard.CENTER);
        d.setTeleportDuration(1);
        final int[] t = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            int n = t[0]++;
            // Mort, spectateur ou passé sous la Cape d'invisibilité : les flèches ne le suivent plus
            if (e instanceof Player p && (Targeting.gone(p) || Relics.isCloaked(p))) {
                SpellFx.remove(d);
                task.cancel();
                return;
            }
            if (n > 24 || !e.isValid() || !d.isValid()) {
                SpellFx.shrinkAndRemove(d, 3, 1);
                task.cancel();
                return;
            }
            d.teleport(above(e));
            if (n % 4 == 0) {
                Quaternionf rot = new Quaternionf(new AxisAngle4f((float) Math.toRadians(-(n / 4 + 1) * 90), 0, 0, 1));
                d.setInterpolationDelay(0);
                d.setInterpolationDuration(4);
                d.setTransformation(SpellFx.t(new Vector3f(), rot, new Vector3f(0.6f)));
            }
        }, 1L, 1L);
    }
}
