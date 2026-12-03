package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/**
 * Umbra Porta : sème la pagaille. Jusqu'à dix portails d'ombre s'ouvrent dans un rayon de 30 blocs autour du lanceur
 * (le premier juste devant lui), reliés deux à deux (5 paires au plus, chaque paire a sa couleur d'étincelles).
 * N'importe quel joueur qui entre dans un portail ressort devant son jumeau, tourné vers l'extérieur, et ne
 * peut en reprendre un aussitôt (la sortie est hors du portail jumeau : pas d'aller-retour involontaire). 20 secondes.
 */
public class Portals implements Spell {

    private static final int PAIRS = 5;
    private static final double RADIUS = 30;
    private static final double MIN_SPACING = 5;
    private static final int LIFETIME_TICKS = 20 * 20;
    private static final double ENTER_RADIUS = 0.85;
    private static final double EXIT_DISTANCE = 1.8;
    private static final float SCALE = 1.25f;
    /** Bas de l'ovale dans le modèle (unités de 1/16) : le portail est posé dessus. */
    private static final float MODEL_BOTTOM = -1.2f;

    private static final Color[] PAIR_COLORS = {
            Color.fromRGB(185, 124, 240), Color.fromRGB(63, 166, 214), Color.fromRGB(242, 112, 42),
            Color.fromRGB(124, 245, 138), Color.fromRGB(255, 192, 220)};

    private static final Random RANDOM = new Random();

    @Override
    public String getName() { return "Umbra Porta"; }

    @Override
    public String getDescription() {
        return "Ouvre jusqu'à dix portails d'ombre autour de vous, reliés deux à deux. N'importe qui peut les emprunter : semez la pagaille !";
    }

    @Override
    public int getCooldownTicks() { return 20 * 90; }

    @Override
    public int getUnlockLevels() {
        return 8;
    }

    @Override
    public Type getType() { return Type.MOBILITY; }

    @Override
    public boolean movesCaster() { return true; }

    /** Un portail : position (pieds), sens de sortie, point de sortie sûr devant lui, couleur de sa paire. */
    private record Portal(Location loc, Vector facing, Location exit, Color color) {}

    // ── Placement ────────────────────────────────────────────────────────────

    private static List<Portal> place(Player caster) {
        List<Portal> out = new ArrayList<>();
        Location origin = caster.getLocation();
        int total = PAIRS * 2;

        // Le premier juste devant le lanceur
        Vector look = origin.getDirection().setY(0);
        if (look.lengthSquared() < 1e-4) look = new Vector(0, 0, 1);
        look.normalize();
        Portal first = tryPortal(origin.clone().add(look.clone().multiply(3)), look, origin, out, 0);
        if (first != null) out.add(first);

        for (int attempt = 0; attempt < 250 && out.size() < total; attempt++) {
            double a = RANDOM.nextDouble() * Math.PI * 2;
            double d = 5 + Math.sqrt(RANDOM.nextDouble()) * (RADIUS - 5);
            Location c = origin.clone().add(Math.cos(a) * d, 0, Math.sin(a) * d);
            Vector outward = new Vector(Math.cos(a), 0, Math.sin(a));
            Portal p = tryPortal(c, outward, origin, out, out.size() / 2);
            if (p != null) out.add(p);
        }
        if (out.size() % 2 == 1) out.removeLast();
        return out;
    }

    private static Portal tryPortal(Location around, Vector preferred, Location origin, List<Portal> placed, int pair) {
        Block feet = groundNear(around, origin.getBlockY());
        if (feet == null) return null;
        // place pour le portail (≈ 2,5 blocs de haut)
        if (!feet.getRelative(0, 2, 0).isPassable()) return null;
        Location loc = feet.getLocation().add(0.5, 0, 0.5);
        for (Portal p : placed)
            if (p.loc().getWorld() == loc.getWorld() && p.loc().distance(loc) < MIN_SPACING) return null;

        // sens de sortie : de préférence vers l'extérieur, sinon un autre côté dégagé
        Vector[] dirs = {preferred.clone(), rot90(preferred), rot90(rot90(preferred)), rot90(rot90(rot90(preferred)))};
        for (Vector dir : dirs) {
            Location exit = loc.clone().add(dir.clone().multiply(EXIT_DISTANCE));
            Block eb = SafeSpot.dropToGround(exit.getBlock().getRelative(0, 1, 0), 2);
            if (eb == null) continue;
            Location exitLoc = exit.clone();
            exitLoc.setY(eb.getY());
            if (!SafeSpot.clearPath(loc.clone().add(0, 1, 0), exitLoc.clone().add(0, 1, 0))) continue;
            exitLoc.setDirection(dir);
            exitLoc.setPitch(0);
            return new Portal(loc, dir.clone(), exitLoc, PAIR_COLORS[pair % PAIR_COLORS.length]);
        }
        return null;
    }

    private static Vector rot90(Vector v) {
        return new Vector(-v.getZ(), 0, v.getX());
    }

    /** Sol où se tenir dans la colonne, au plus près de la hauteur du lanceur. */
    private static Block groundNear(Location around, int refY) {
        World w = around.getWorld();
        int x = around.getBlockX(), z = around.getBlockZ();
        for (int dy = 0; dy <= 14; dy++) {
            for (int sign : new int[]{1, -1}) {
                int y = refY + dy * sign;
                if (y <= w.getMinHeight() || y >= w.getMaxHeight() - 3) continue;
                Block b = w.getBlockAt(x, y, z);
                if (SafeSpot.standable(b)) return b;
            }
        }
        return null;
    }

    private static Transformation shape(Vector facing, float sxz, float sy) {
        Quaternionf rot = SpellFx.faceZ(facing);
        return SpellFx.grounded(sxz, sy, MODEL_BOTTOM, rot);
    }

    // ── Lancer ───────────────────────────────────────────────────────────────

    @Override
    public boolean cast(Player player) {
        List<Portal> portals = place(player);
        if (portals.size() < 2) return false;

        List<ItemDisplay> displays = new ArrayList<>();
        for (int i = 0; i < portals.size(); i++) {
            Portal p = portals.get(i);
            ItemDisplay d = SpellFx.spawn(SafeSpot.ground(p.loc(), 0.0), "fx/umbra_porta", shape(p.facing(), 0.05f, 0.05f));
            d.setViewRange(4f);
            long delay = 1 + i * 2L;  // ils s'ouvrent les uns après les autres
            SpellFx.animate(d, shape(p.facing(), 0.25f, SCALE), 4, delay);
            SpellFx.animate(d, shape(p.facing(), SCALE, SCALE), 4, delay + 5);
            displays.add(d);
            final Location at = p.loc();
            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
                at.getWorld().spawnParticle(Particle.REVERSE_PORTAL, at.clone().add(0, 1.2, 0), 50, 0.3, 0.9, 0.3, 0.12);
                SpellFx.sound(at, "spell.umbra_porta", 0.9f, 0.9f + RANDOM.nextFloat() * 0.3f);
            }, delay);
        }
        player.getWorld().spawnParticle(Particle.SQUID_INK, player.getLocation().add(0, 1, 0), 40, 0.6, 0.8, 0.6, 0.05);

        final int[] ticks = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            int t = ticks[0]++;
            if (t >= LIFETIME_TICKS) {
                for (int i = 0; i < portals.size(); i++) close(displays.get(i), portals.get(i));
                task.cancel();
                return;
            }

            for (int i = 0; i < portals.size(); i++) {
                Portal p = portals.get(i);
                ambient(p, t + i * 3);
                if (t < 12 + i * 2) continue; // pas encore ouvert

                for (Player traveler : p.loc().getWorld().getPlayers()) {
                    if (traveler.getGameMode() == GameMode.SPECTATOR || traveler.isDead()) continue;
                    Location f = traveler.getLocation();
                    double dx = f.getX() - p.loc().getX(), dz = f.getZ() - p.loc().getZ();
                    double dy = f.getY() - p.loc().getY();
                    if (dx * dx + dz * dz > ENTER_RADIUS * ENTER_RADIUS || dy < -0.6 || dy > 2) continue;

                    Portal twin = portals.get(i ^ 1);
                    travel(traveler, p, twin);
                }
            }
        }, 1L, 1L);

        return true;
    }

    private void ambient(Portal p, int tick) {
        World w = p.loc().getWorld();
        if (tick % 3 == 0) {
            double a = tick * 0.4;
            Vector side = rot90(p.facing()).multiply(Math.cos(a) * 0.7);
            Location at = p.loc().clone().add(side).add(0, 1.2 + Math.sin(a) * 1.0, 0);
            w.spawnParticle(Particle.DUST, at, 1, 0, 0, 0, 0, new Particle.DustOptions(p.color(), 1.3f));
        }
        if (tick % 5 == 0)
            w.spawnParticle(Particle.REVERSE_PORTAL, p.loc().clone().add(0, 1.2, 0), 2, 0.3, 0.8, 0.3, 0.02);
    }

    private void close(ItemDisplay d, Portal p) {
        if (d == null || !d.isValid()) return;
        d.setInterpolationDelay(0);
        d.setInterpolationDuration(4);
        d.setTransformation(shape(p.facing(), 0.2f, SCALE));
        SpellFx.shrinkAndRemove(d, 4, 5);
        p.loc().getWorld().spawnParticle(Particle.SQUID_INK, p.loc().clone().add(0, 1, 0), 20, 0.3, 0.7, 0.3, 0.03);
    }

    private void travel(Player player, Portal from, Portal to) {
        // La sortie a pu être bouchée entre-temps : on revérifie
        Location dest = to.exit().clone();
        if (!SafeSpot.standable(dest.getBlock())) {
            Block alt = SafeSpot.dropToGround(dest.getBlock().getRelative(0, 1, 0), 3);
            if (alt == null) return;
            dest.setY(alt.getY());
        }
        dest.setPitch(player.getLocation().getPitch());

        if (fr.dravenleroi.skydefender.game.Shield.forbids(player, dest)) return;

        SpellFx.sound(from.loc(), "spell.umbra_porta_travel");
        from.loc().getWorld().spawnParticle(Particle.REVERSE_PORTAL, from.loc().clone().add(0, 1, 0), 40, 0.3, 0.8, 0.3, 0.3);
        player.teleport(dest);
        player.setVelocity(to.facing().clone().multiply(0.3).setY(0.1));
        player.setFallDistance(0);
        SpellFx.sound(dest, "spell.umbra_porta_travel", 1f, 1.2f);
        dest.getWorld().spawnParticle(Particle.PORTAL, dest.clone().add(0, 1, 0), 50, 0.3, 0.8, 0.3, 0.6);
        dest.getWorld().spawnParticle(Particle.DUST, to.loc().clone().add(0, 1.2, 0), 20, 0.4, 0.8, 0.4, 0,
                new Particle.DustOptions(to.color(), 1.5f));

        ItemDisplay smoke = SpellFx.spawn(dest.clone().add(0, 1, 0), "fx/apparition_fumee", SpellFx.scale(1.4f));
        SpellFx.animate(smoke, SpellFx.t(new Vector3f(), SpellFx.yaw(120), new Vector3f(0.2f)), 8);
        SpellFx.removeLater(smoke, 10);
    }
}
