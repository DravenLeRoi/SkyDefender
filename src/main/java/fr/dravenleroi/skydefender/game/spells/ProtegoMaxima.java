package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.ToolBox;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.util.Vector;

/**
 * Protego Maxima : un dôme doré 3D (fx/protego_maxima) se dresse autour du lanceur pendant 8 secondes.
 * Aucun projectile venu de l'extérieur ne peut y entrer (flèches, tridents, boules de feu, crânes, boules
 * de neige…) : il se désintègre sur la paroi. Les projectiles tirés depuis l'intérieur sortent normalement.
 * Aperçu : cercle doré de la zone au sol.
 */
public class ProtegoMaxima implements Spell, Aimable {

    private static final double RADIUS = 4.5;
    private static final int DURATION = 20 * 8;
    /** Le modèle fait Ø ≈ 1,9 bloc à l'échelle 1 */
    private static final float DOME_SCALE = (float) (RADIUS / 0.95);

    @Override
    public String getName() {
        return "Protego Maxima";
    }

    @Override
    public String getDescription() {
        return "Dressez un dôme protecteur autour de vous : aucun projectile ne peut y entrer.";
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 45;
    }

    @Override
    public int getUnlockLevels() {
        return 10;
    }

    @Override
    public Type getType() {
        return Type.DEFENSIVE;
    }

    private static Location ground(Player p) {
        return SafeSpot.ground(p.getLocation(), 0.03);
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        view.marker("zone", "fx/zone/or", ground(caster), SpellFx.grounded((float) RADIUS, 0.1f));
    }

    @Override
    public boolean cast(Player player) {
        Location center = ground(player);
        World world = center.getWorld();
        SpellAim.clear(player);

        // Le dôme jaillit du sol, dépasse un peu, puis se stabilise
        ItemDisplay dome = SpellFx.spawn(center, "fx/protego_maxima", SpellFx.grounded(0.3f, 0f));
        dome.setViewRange(4f);
        SpellFx.animate(dome, SpellFx.grounded(DOME_SCALE * 1.08f, 0f), 5);
        SpellFx.animate(dome, SpellFx.grounded(DOME_SCALE, 0f), 4, 6);
        ItemDisplay ring = SpellFx.spawn(center.clone().add(0, 0.01, 0), "fx/zone/or", SpellFx.grounded(0.3f, 0.1f));
        SpellFx.animate(ring, SpellFx.grounded((float) RADIUS, (float) RADIUS, 0.1f, SpellFx.yaw(45)), 5);

        world.spawnParticle(Particle.TOTEM_OF_UNDYING, center.clone().add(0, 1, 0), 80, 1, 1, 1, 0.4);
        world.spawnParticle(Particle.END_ROD, center.clone().add(0, 1, 0), 40, RADIUS * 0.5, 1, RADIUS * 0.5, 0.05);
        SpellFx.sound(center, "spell.protego_maxima", 1.5f, 1f);

        // Centre de la sphère de protection : le dôme est une demi-sphère posée au sol
        Location sphere = center.clone();
        DOMES.add(sphere);

        final int[] ticks = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            int t = ticks[0]++;
            if (t >= DURATION) {
                SpellFx.shrinkAndRemove(dome, 6, 1);
                SpellFx.shrinkAndRemove(ring, 6, 1);
                world.spawnParticle(Particle.END_ROD, center.clone().add(0, 1.5, 0), 40, RADIUS * 0.5, 1.2, RADIUS * 0.5, 0.06);
                SpellFx.sound(center, "spell.protego_maxima_fade", 1.2f, 1f);
                DOMES.remove(sphere);
                task.cancel();
                return;
            }

            // Scintillement sur la paroi
            if (t % 4 == 0) {
                double a = Math.random() * Math.PI * 2, h = Math.random() * Math.PI / 2;
                Location p = sphere.clone().add(Math.cos(a) * Math.cos(h) * RADIUS, Math.sin(h) * RADIUS, Math.sin(a) * Math.cos(h) * RADIUS);
                world.spawnParticle(Particle.END_ROD, p, 1, 0, 0, 0, 0);
            }

            // Bloque tout projectile qui entrerait dans la sphère d'ici le prochain tick
            for (Entity e : world.getNearbyEntities(sphere, RADIUS + 6, RADIUS + 6, RADIUS + 6)) {
                if (!(e instanceof Projectile proj) || !proj.isValid()) continue;
                Vector pos = proj.getLocation().toVector();
                Vector vel = proj.getVelocity();
                if (pos.distance(sphere.toVector()) <= RADIUS) continue; // déjà dedans (tiré de l'intérieur)
                Vector hit = entryPoint(pos, vel, sphere.toVector(), RADIUS);
                if (hit == null) continue;
                block(proj, hit.toLocation(world));
            }
        }, 1L, 1L);

        return true;
    }

    /** Centres des dômes en place (les traits magiques de SpellBolt s'arrêtent sur leur paroi). */
    private static final java.util.Set<Location> DOMES = new java.util.HashSet<>();

    /**
     * Vrai si le pas [from, to] d'un trait magique (Expelliarmus, Stupéfix, Bombarda) entre dans un dôme en place :
     * venu de l'extérieur, il s'écrase sur la paroi ; tiré de l'intérieur, il sort normalement.
     */
    public static boolean blocks(Location from, Location to) {
        for (Location c : DOMES) {
            if (!c.getWorld().equals(to.getWorld())) continue;
            if (to.getY() < c.getY() - 0.5) continue;
            if (from.distanceSquared(c) > RADIUS * RADIUS && to.distanceSquared(c) <= RADIUS * RADIUS) return true;
        }
        return false;
    }

    /** Même chose pour un long trajet (Avada Kedavra) : suivi par petits pas, pour ne pas sauter le bord d'un dôme. */
    public static boolean crosses(Location from, Location to) {
        if (DOMES.isEmpty()) return false;
        Vector step = to.toVector().subtract(from.toVector());
        int n = Math.max(1, (int) Math.ceil(step.length() / 0.4));
        step.multiply(1.0 / n);
        Location a = from.clone();
        for (int i = 0; i < n; i++) {
            Location b = a.clone().add(step);
            if (blocks(a, b)) return true;
            a = b;
        }
        return false;
    }

    /** Point où le segment [pos, pos + vel] entre dans la sphère, ou null. */
    private static Vector entryPoint(Vector pos, Vector vel, Vector c, double r) {
        Vector d = vel.clone();
        Vector f = pos.clone().subtract(c);
        double a = d.dot(d);
        if (a < 1e-6) return null;
        double b = 2 * f.dot(d);
        double cc = f.dot(f) - r * r;
        double disc = b * b - 4 * a * cc;
        if (disc < 0) return null;
        double tHit = (-b - Math.sqrt(disc)) / (2 * a);
        if (tHit < 0 || tHit > 1.0) return null;
        Vector p = pos.clone().add(d.multiply(tHit));
        // seule la demi-sphère au-dessus du sol protège
        if (p.getY() < c.getY() - 0.5) return null;
        return p;
    }

    private void block(Projectile proj, Location at) {
        ToolBox.stop(proj, at);
        World w = at.getWorld();
        w.spawnParticle(Particle.END_ROD, at, 12, 0.1, 0.1, 0.1, 0.12);
        w.spawnParticle(Particle.TOTEM_OF_UNDYING, at, 8, 0.1, 0.1, 0.1, 0.2);
        w.spawnParticle(Particle.FLASH, at, 1, 0, 0, 0, 0, org.bukkit.Color.fromRGB(255, 240, 160));
        SpellFx.sound(at, "spell.protego_maxima", 0.6f, 1.6f);
    }
}
