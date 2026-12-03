package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.spells.Protego;
import fr.dravenleroi.skydefender.game.spells.ProtegoMaxima;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Color;
import org.bukkit.FluidCollisionMode;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;

import java.util.function.BiConsumer;

/**
 * Trait magique (Expelliarmus, Stupéfix, Bombarda) : une sphère lumineuse (ItemDisplay) file tout droit depuis la
 * baguette, en ligne droite et sans gravité, en laissant une traînée colorée. Ce n'est pas un projectile vanilla :
 * il traverse les alliés, s'arrête sur le premier bloc solide, sur la première cible ennemie, sur un joueur
 * protégé par Protego (il ricoche sur sa bulle) ou sur la paroi d'un dôme de Protego Maxima.
 */
public final class SpellBolt {

    private SpellBolt() {}

    /** Longueur d'un pas de détection (blocs). */
    private static final double STEP = 0.4;
    /** Marge ajoutée aux boîtes de collision des cibles (le trait a une épaisseur). */
    private static final double HIT_MARGIN = 0.3;

    /** Pourquoi le trait s'est arrêté sans toucher de cible. */
    public enum Stop { BLOCK, RANGE, SHIELD }

    /**
     * @param caster   lanceur
     * @param model    modèle de la sphère (« fx/stupefix »…)
     * @param scale    échelle de la sphère
     * @param speed    vitesse (blocs par tick)
     * @param range    portée (blocs)
     * @param trail    couleur de la traînée
     * @param onHit    cible ennemie touchée (cible, point d'impact)
     * @param onStop   arrêt sans cible (point d'arrêt, raison) ; peut être null
     */
    public static void fire(Player caster, String model, float scale, double speed, double range, Color trail,
                            BiConsumer<LivingEntity, Location> onHit, BiConsumer<Location, Stop> onStop) {
        World world = caster.getWorld();
        Vector dir = caster.getLocation().getDirection().normalize();
        final Location pos = start(caster, dir);

        ItemDisplay ball = SpellFx.spawn(pos, model, SpellFx.scale(scale * 0.4f));
        ball.setTeleportDuration(1);
        SpellFx.animate(ball, SpellFx.scale(scale), 3);
        Particle.DustOptions dust = new Particle.DustOptions(trail, 1.2f);

        final double[] travelled = {0};
        SkyDefender.inst.getServer().getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            if (!ball.isValid() || !caster.isOnline()) {
                SpellFx.remove(ball);
                task.cancel();
                return;
            }
            double moved = 0;
            while (moved < speed) {
                // Bloc solide sur le pas
                RayTraceResult r = world.rayTraceBlocks(pos, dir, STEP, FluidCollisionMode.NEVER, true);
                if (r != null) {
                    Location at = r.getHitPosition().toLocation(world);
                    end(ball, task);
                    if (onStop != null) onStop.accept(at, Stop.BLOCK);
                    return;
                }
                Location next = pos.clone().add(dir.clone().multiply(STEP));

                // Paroi d'un dôme de Protego Maxima
                if (ProtegoMaxima.blocks(pos, next)) {
                    end(ball, task);
                    Protego.deflectFx(next);
                    if (onStop != null) onStop.accept(next, Stop.SHIELD);
                    return;
                }

                // Bouclier du château, avant le PvP
                if (fr.dravenleroi.skydefender.game.Shield.separates(pos, next)) {
                    end(ball, task);
                    Protego.deflectFx(next);
                    if (onStop != null) onStop.accept(pos.clone(), Stop.SHIELD);
                    return;
                }

                // Cibles
                for (Entity e : world.getNearbyEntities(next, 1.6, 2.2, 1.6)) {
                    if (!(e instanceof LivingEntity le) || e.equals(caster) || e instanceof ArmorStand) continue;
                    if (!le.isValid() || le.isDead()) continue;
                    if (le instanceof Player p && p.getGameMode() == GameMode.SPECTATOR) continue;
                    if (!le.getBoundingBox().expand(HIT_MARGIN).contains(next.toVector())) continue;

                    if (le instanceof Player p && Effect.SHIELDED.hasEffect(p)) {
                        end(ball, task);
                        Protego.deflect(p, next);
                        if (onStop != null) onStop.accept(next, Stop.SHIELD);
                        return;
                    }
                    if (Targeting.canAffect(caster, le)) {
                        end(ball, task);
                        onHit.accept(le, next);
                        return;
                    }
                    // allié (ou cible protégée par les règles) : le trait passe à travers
                }

                pos.add(dir.clone().multiply(STEP));
                moved += STEP;
                travelled[0] += STEP;
                if (travelled[0] >= range) {
                    end(ball, task);
                    if (onStop != null) onStop.accept(pos.clone(), Stop.RANGE);
                    return;
                }
            }
            ball.teleport(pos);
            world.spawnParticle(Particle.DUST, pos, 4, 0.08, 0.08, 0.08, 0, dust);
            world.spawnParticle(Particle.END_ROD, pos, 1, 0.05, 0.05, 0.05, 0.01);
        }, 1L, 1L);
    }

    /**
     * Départ du trait : un demi-bloc devant les yeux, un peu plus bas. Si quelque chose les sépare déjà (porte, vitre,
     * paroi d'un dôme ou du bouclier contre laquelle le lanceur est collé), il part des yeux, et s'y arrête.
     */
    private static Location start(Player caster, Vector dir) {
        Location eye = caster.getEyeLocation();
        Location ahead = eye.clone().add(dir.clone().multiply(0.5));
        Location start = ahead.clone().subtract(0, 0.15, 0);
        boolean free = SafeSpot.clearPath(eye, ahead) && SafeSpot.clearPath(eye, start)
                && !ProtegoMaxima.blocks(eye, start)
                && !fr.dravenleroi.skydefender.game.Shield.separates(eye, start);
        return free ? start : eye;
    }

    private static void end(ItemDisplay ball, org.bukkit.scheduler.BukkitTask task) {
        task.cancel();
        SpellFx.remove(ball);
    }
}
