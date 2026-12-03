package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellParam;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.game.spells.system.Tunable;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.ToolBox;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityDamageEvent;

import java.util.List;
import java.util.Set;

/**
 * Protego : une bulle bleu glacé (fx/protego) entoure le lanceur un court instant (effet SHIELDED). Pendant ce temps,
 * aucun sort hostile ne l'atteint (Targeting#canAffect l'écarte, les traits de SpellBolt ricochent sur la bulle) et
 * les coups, flèches, explosions et dégâts magiques sont annulés. Les chutes, le feu et la bordure passent toujours.
 * Si le lanceur enfile la Cape d'invisibilité, la bulle protège encore mais lui seul la voit.
 */
public class Protego implements Spell, Tunable, Listener {

    /** Le modèle de sphère fait Ø ≈ 0,9 bloc à l'échelle 1 : la bulle doit englober le joueur (≈ 2,2 blocs). */
    private static final float BUBBLE_SCALE = 2.4f;

    private static final SpellParam DURATION = new SpellParam("duration", "DURÉE", "Durée du bouclier",
            "Secondes pendant lesquelles la bulle bloque sorts hostiles, coups, projectiles et explosions (ni chute, ni feu, ni lave).",
            Material.CLOCK, 2.5, 0.5, 8, 0.5, 1, "S", true);

    /** Causes de dégâts que la bulle arrête (en plus de tout ce qui vient d'une entité). */
    private static final Set<EntityDamageEvent.DamageCause> BLOCKED = Set.of(
            EntityDamageEvent.DamageCause.BLOCK_EXPLOSION, EntityDamageEvent.DamageCause.ENTITY_EXPLOSION,
            EntityDamageEvent.DamageCause.MAGIC, EntityDamageEvent.DamageCause.LIGHTNING,
            EntityDamageEvent.DamageCause.PROJECTILE, EntityDamageEvent.DamageCause.ENTITY_ATTACK,
            EntityDamageEvent.DamageCause.ENTITY_SWEEP_ATTACK, EntityDamageEvent.DamageCause.THORNS,
            EntityDamageEvent.DamageCause.SONIC_BOOM, EntityDamageEvent.DamageCause.DRAGON_BREATH);

    @Override
    public String getName() { return "Protego"; }

    @Override
    public String getDescription() {
        return "Une bulle protectrice vous entoure un court instant : sorts hostiles, coups et projectiles s'y arrêtent.";
    }

    @Override
    public int getCooldownTicks() { return 20 * 18; }

    @Override
    public int getUnlockLevels() { return 4; }

    @Override
    public Type getType() { return Type.DEFENSIVE; }

    @Override
    public List<SpellParam> params() {
        return List.of(DURATION);
    }

    @Override
    public boolean cast(Player player) {
        int ticks = DURATION.ticks(this);
        Effect.SHIELDED.apply(player, ticks);

        World world = player.getWorld();
        ItemDisplay bubble = SpellFx.spawn(center(player), "fx/protego", SpellFx.scale(0.3f));
        bubble.setTeleportDuration(1);
        bubble.setViewRange(3f);
        SpellFx.animate(bubble, SpellFx.scale(BUBBLE_SCALE * 1.1f), 3);
        SpellFx.animate(bubble, SpellFx.scale(BUBBLE_SCALE), 3, 4);
        SpellFx.sound(player.getLocation(), "spell.protego", 1.2f, 1f);
        world.spawnParticle(Particle.END_ROD, center(player), 25, 0.6, 0.8, 0.6, 0.06);

        final int[] age = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            int t = age[0]++;
            boolean hidden = Relics.isCloaked(player), gone = Targeting.gone(player);
            SpellFx.hide(bubble, player, hidden);
            if (gone || t >= ticks || !Effect.SHIELDED.hasEffect(player)) {
                SpellFx.shrinkAndRemove(bubble, 4, 1);
                if (!gone && !hidden)
                    player.getWorld().spawnParticle(Particle.END_ROD, center(player), 15, 0.5, 0.7, 0.5, 0.04);
                task.cancel();
                return;
            }
            if (!bubble.getWorld().equals(player.getWorld())) {
                SpellFx.remove(bubble);
                task.cancel();
                return;
            }
            bubble.teleport(center(player));
            if (t % 5 == 0 && !hidden) {
                double a = Math.random() * Math.PI * 2, h = (Math.random() - 0.5) * Math.PI;
                Location p = center(player).add(Math.cos(a) * Math.cos(h) * 1.1, Math.sin(h) * 1.1, Math.sin(a) * Math.cos(h) * 1.1);
                world.spawnParticle(Particle.END_ROD, p, 1, 0, 0, 0, 0);
            }
        }, 1L, 1L);
        return true;
    }

    private static Location center(Player p) {
        return p.getLocation().add(0, p.getHeight() / 2, 0);
    }

    /** Étincelle et « ting » de verre là où un coup ou un sort heurte une bulle (Protego ou Protego Maxima). */
    public static void deflectFx(Location at) {
        World w = at.getWorld();
        w.spawnParticle(Particle.FLASH, at, 1, 0, 0, 0, 0, Color.fromRGB(170, 230, 255));
        w.spawnParticle(Particle.END_ROD, at, 10, 0.1, 0.1, 0.1, 0.12);
        w.spawnParticle(Particle.ELECTRIC_SPARK, at, 8, 0.15, 0.15, 0.15, 0.2);
        SpellFx.sound(at, "spell.protego_block", 1f, 1f);
    }

    /** Un sort hostile ricoche sur la bulle de {@code shielded}. */
    public static void deflect(Player shielded, Location at) {
        // l'impact est montré sur la paroi, du côté d'où vient le sort
        Location c = center(shielded);
        Location onWall = at.toVector().subtract(c.toVector()).lengthSquared() < 1e-4 ? c
                : c.clone().add(at.toVector().subtract(c.toVector()).normalize().multiply(1.1));
        deflectFx(onWall);
    }

    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onDamage(EntityDamageEvent e) {
        if (!(e.getEntity() instanceof Player p) || !Effect.SHIELDED.hasEffect(p)) return;
        boolean fromEntity = e instanceof EntityDamageByEntityEvent;
        if (!fromEntity && !BLOCKED.contains(e.getCause())) return;
        if (e instanceof EntityDamageByEntityEvent byEntity) {
            Entity damager = byEntity.getDamager();
            if (damager.equals(p)) return;
            if (damager instanceof Projectile proj) {
                if (proj.getShooter() instanceof Player shooter && shooter.equals(p)) return;
                deflect(p, proj.getLocation());
                ToolBox.stop(proj, proj.getLocation());
            } else {
                deflect(p, damager.getLocation().add(0, 1, 0));
            }
        } else {
            deflectFx(center(p));
        }
        e.setCancelled(true);
    }
}
