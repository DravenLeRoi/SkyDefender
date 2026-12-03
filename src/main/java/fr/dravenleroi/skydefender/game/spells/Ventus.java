package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.Shield;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.block.data.BlockData;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.util.Vector;
import org.joml.Vector3f;

import java.util.ArrayList;
import java.util.List;

/**
 * Ventus : on fait se lever une tornade à l'endroit visé (jusqu'à 30 blocs). Pendant 5 secondes, les ennemis
 * à moins de 5 blocs sont aspirés vers elle, puis, à moins de 2 blocs, emportés en rond autour d'elle.
 * Visuel : double tornade 3D tournant en sens contraires, cercle de vent au sol, rafales qui orbitent,
 * poussière et débris du sol. Aperçu : cercle de la zone à l'endroit visé (rouge si impossible).
 */
public class Ventus implements Spell, Aimable {

    private static final double RANGE = 30;
    private static final double PULL_RADIUS = 5;
    /** Écart de hauteur au-delà duquel la tornade n'emporte plus. */
    private static final double PULL_HEIGHT = 4;
    private static final double ORBIT_RADIUS = 2;
    private static final int DURATION = 100;
    private static final float OUTER_SCALE = 3.4f;
    private static final float INNER_SCALE = 2.0f;

    @Override
    public String getName() { return "Ventus"; }

    @Override
    public String getDescription() {
        return "Faites se lever une tornade là où vous visez : elle aspire les ennemis et créatures proches et les fait tourner autour d'elle.";
    }

    @Override
    public int getCooldownTicks() { return 20 * 20; }

    @Override
    public int getUnlockLevels() {
        return 5;
    }

    @Override
    public Type getType() {
        return Type.CONTROL;
    }

    private static SafeSpot.Aim spot(Player player) {
        return SafeSpot.aim(player, RANGE, 12, 0);
    }

    /** Aucun sol où souffler, ou le bouclier du château entre les deux. */
    private static boolean blocked(Player player, SafeSpot.Aim aim) {
        return !aim.ok() || Shield.separates(player.getEyeLocation(), aim.spot());
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        SafeSpot.Aim aim = spot(caster);
        if (blocked(caster, aim)) {
            view.marker("zone", "fx/visee_bloque", aim.aimed(), SpellFx.grounded(0.7f, 0.1f));
            return;
        }
        Location c = SafeSpot.ground(aim.spot(), 0.04);
        view.marker("zone", "fx/zone/vent", c, SpellFx.grounded((float) PULL_RADIUS, 0.1f));
        view.marker("coeur", "fx/zone/vent", c.clone().add(0, 0.01, 0), SpellFx.grounded((float) ORBIT_RADIUS, 0.1f));
        // Seulement les cibles que le lanceur voit : l'aperçu ne révèle personne derrière un mur ni sous la Cape
        Targeting.targetsAround(caster, aim.spot(), PULL_RADIUS).stream()
                .filter(e -> Targeting.canControl(caster, e) && Targeting.canAim(caster, e) && caster.hasLineOfSight(e)
                        && Math.abs(e.getLocation().getY() - aim.spot().getY()) <= PULL_HEIGHT)
                .forEach(view::glow);
    }

    @Override
    public boolean cast(Player player) {
        SafeSpot.Aim aim = spot(player);
        if (blocked(player, aim)) return false;
        SpellAim.clear(player);

        Location center = SafeSpot.ground(aim.spot(), 0.0);
        center.setYaw(0);
        center.setPitch(0);
        World world = center.getWorld();
        BlockData groundData = center.clone().subtract(0, 0.1, 0).getBlock().getBlockData();
        if (groundData.getMaterial().isAir()) groundData = Material.DIRT.createBlockData();
        final BlockData debris = groundData;

        // Fil de vent du lanceur vers le point visé
        Vector line = center.toVector().subtract(player.getEyeLocation().toVector());
        double len = line.length();
        line.normalize();
        for (double d = 1; d < len; d += 0.8)
            world.spawnParticle(Particle.CLOUD, player.getEyeLocation().add(line.clone().multiply(d)), 1, 0.05, 0.05, 0.05, 0);

        // Deux tornades imbriquées, qui tournent en sens contraires
        ItemDisplay outer = SpellFx.spawn(center, "fx/ventus", SpellFx.grounded(0.4f, 0.1f, 0f, SpellFx.yaw(0)));
        ItemDisplay inner = SpellFx.spawn(center, "fx/ventus", SpellFx.grounded(0.3f, 0.1f, 0f, SpellFx.yaw(45)));
        outer.setViewRange(4f);
        inner.setViewRange(4f);
        SpellFx.animate(outer, SpellFx.grounded(OUTER_SCALE, OUTER_SCALE, 0f, SpellFx.yaw(90)), 8);
        SpellFx.animate(inner, SpellFx.grounded(INNER_SCALE, INNER_SCALE * 1.4f, 0f, SpellFx.yaw(-45)), 8);

        // Cercles de vent au sol (zone d'aspiration et cœur)
        Location ground = center.clone().add(0, 0.05, 0);
        ItemDisplay ring = SpellFx.spawn(ground, "fx/zone/vent", SpellFx.grounded(0.5f, 0.1f));
        ItemDisplay core = SpellFx.spawn(ground.clone().add(0, 0.01, 0), "fx/zone/vent", SpellFx.grounded(0.3f, 0.1f));
        SpellFx.animate(ring, SpellFx.grounded((float) PULL_RADIUS, (float) PULL_RADIUS, 0.1f, SpellFx.yaw(30)), 8);
        SpellFx.animate(core, SpellFx.grounded((float) ORBIT_RADIUS, (float) ORBIT_RADIUS, 0.1f, SpellFx.yaw(-30)), 8);

        // Rafales qui orbitent autour de la tornade
        List<ItemDisplay> gusts = new ArrayList<>();
        for (int i = 0; i < 4; i++) {
            ItemDisplay g = SpellFx.spawn(orbit(center, i, 0), "fx/ventus_rafale", SpellFx.scale(0.05f));
            g.setTeleportDuration(2);
            gusts.add(g);
        }

        SpellFx.sound(center, "spell.ventus", 2f, 0.9f);
        world.spawnParticle(Particle.GUST_EMITTER_LARGE, center.clone().add(0, 0.5, 0), 1, 0, 0, 0, 0);
        world.spawnParticle(Particle.BLOCK, center.clone().add(0, 0.3, 0), 60, 1.5, 0.2, 1.5, 0.2, debris);

        java.util.Set<java.util.UUID> caught = new java.util.HashSet<>();
        final int[] tick = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            int t = tick[0]++;
            if (t >= DURATION) {
                SpellFx.animate(outer, SpellFx.grounded(0.4f, 0.1f, 0f, SpellFx.yaw(0)), 6, 1);
                SpellFx.animate(inner, SpellFx.grounded(0.3f, 0.1f, 0f, SpellFx.yaw(0)), 6, 1);
                SpellFx.removeLater(outer, 8);
                SpellFx.removeLater(inner, 8);
                SpellFx.shrinkAndRemove(ring, 6, 1);
                SpellFx.shrinkAndRemove(core, 6, 1);
                gusts.forEach(g -> SpellFx.shrinkAndRemove(g, 3, 1));
                world.spawnParticle(Particle.CLOUD, center.clone().add(0, 2, 0), 60, 2, 2, 2, 0.08);
                world.spawnParticle(Particle.GUST_EMITTER_SMALL, center.clone().add(0, 1, 0), 1, 0, 0, 0, 0);
                task.cancel();
                return;
            }

            // Rotation des tornades (interpolée côté client)
            if (t > 8 && t % 5 == 0) {
                int q = t / 5;
                if (outer.isValid()) {
                    outer.setInterpolationDelay(0);
                    outer.setInterpolationDuration(5);
                    outer.setTransformation(SpellFx.grounded(OUTER_SCALE, OUTER_SCALE, 0f, SpellFx.yaw(90 + q * 90)));
                }
                if (inner.isValid()) {
                    inner.setInterpolationDelay(0);
                    inner.setInterpolationDuration(5);
                    inner.setTransformation(SpellFx.grounded(INNER_SCALE, INNER_SCALE * 1.4f, 0f, SpellFx.yaw(-45 - q * 90)));
                }
            }

            // Rafales en orbite, toujours tournées dans le sens du vent
            if (t % 2 == 0) {
                for (int i = 0; i < gusts.size(); i++) {
                    ItemDisplay g = gusts.get(i);
                    if (!g.isValid()) continue;
                    double a = angle(i, t);
                    g.teleport(orbit(center, i, t));
                    Vector tangent = new Vector(-Math.sin(a), 0, Math.cos(a));
                    g.setInterpolationDelay(0);
                    g.setInterpolationDuration(2);
                    g.setTransformation(SpellFx.t(new Vector3f(), SpellFx.faceZ(tangent), new Vector3f(1.3f, 1.6f, 1.0f)));
                }
            }

            // Poussière, débris arrachés au sol, nuages qui montent en spirale
            double a0 = t * 0.45;
            for (int k = 0; k < 3; k++) {
                double a = a0 + k * 2.094;
                double r = 0.8 + (t % 12) * 0.25;
                double h = (t % 20) * 0.3;
                world.spawnParticle(Particle.CLOUD, center.clone().add(Math.cos(a) * r, 0.2 + h, Math.sin(a) * r), 1, 0, 0.05, 0, 0.01);
            }
            if (t % 2 == 0)
                world.spawnParticle(Particle.BLOCK, center.clone().add(0, 0.2, 0), 4, PULL_RADIUS * 0.5, 0.1, PULL_RADIUS * 0.5, 0.1, debris);
            if (t % 3 == 0)
                world.spawnParticle(Particle.FALLING_DUST, center.clone().add(0, 3, 0), 3, 1.5, 2.5, 1.5, 0, debris);
            if (t % 10 == 0)
                world.spawnParticle(Particle.GUST, center.clone().add(Math.cos(a0) * 2.5, 1 + Math.random() * 3, Math.sin(a0) * 2.5), 1, 0, 0, 0, 0);
            if (t % 20 == 0) SpellFx.sound(center, "spell.ventus", 1.2f, 1f + (t / 100f) * 0.3f);

            // Aspiration et rotation des ennemis, des créatures et des mannequins du camp d'entraînement
            for (LivingEntity p : Targeting.targetsAround(player, center, PULL_RADIUS + 1.5)) {
                Vector rel = p.getLocation().toVector().subtract(center.toVector());
                double dist = Math.hypot(rel.getX(), rel.getZ());
                if (dist > PULL_RADIUS || Math.abs(rel.getY()) > PULL_HEIGHT) continue;
                if (Shield.separates(center, p.getLocation())) continue;
                if (!caught.contains(p.getUniqueId())) {
                    if (fr.dravenleroi.skydefender.game.effects.ControlImmunity.isImmune(p)) continue;
                    caught.add(p.getUniqueId());
                    if (p instanceof Player victim) fr.dravenleroi.skydefender.game.effects.ControlImmunity.controlled(victim, DURATION - t);
                }
                Vector radial = dist > 1e-3 ? new Vector(rel.getX() / dist, 0, rel.getZ() / dist) : new Vector(1, 0, 0);
                Vector v;
                if (dist > ORBIT_RADIUS) {
                    // aspiré vers le cœur, avec déjà un peu de rotation
                    Vector tangent = new Vector(-radial.getZ(), 0, radial.getX());
                    v = radial.clone().multiply(-0.5).add(tangent.multiply(0.15));
                    v.setY(Math.max(p.getVelocity().getY(), rel.getY() < 0.5 ? 0.12 : 0.0));
                } else {
                    // tourne autour de la tornade, à ≈ 1,6 bloc, en flottant un peu
                    Vector tangent = new Vector(-radial.getZ(), 0, radial.getX());
                    v = tangent.multiply(0.6).add(radial.clone().multiply((1.6 - dist) * 0.35));
                    v.setY(rel.getY() < 1.5 ? 0.12 : -0.02);
                }
                p.setVelocity(v);
                p.setFallDistance(0);
                if (p instanceof Player victim) GamePlayerInteracts.tag(victim, player);
                if (t % 6 == 0) world.spawnParticle(Particle.CLOUD, p.getLocation().add(0, 0.5, 0), 3, 0.2, 0.3, 0.2, 0.02);
                if (t % 20 == 0) SpellFx.sound(p.getLocation(), "spell.ventus_gust", 0.7f, 1.1f);
            }
        }, 1L, 1L);

        return true;
    }

    private static double angle(int i, int t) {
        return i * Math.PI / 2 + t * 0.22;
    }

    private static Location orbit(Location center, int i, int t) {
        double a = angle(i, t);
        double r = 2.6 + (i % 2) * 0.8;
        double h = 0.8 + (i % 2) * 2.2 + Math.sin(t * 0.15 + i) * 0.4;
        return center.clone().add(Math.cos(a) * r, h, Math.sin(a) * r);
    }
}
