package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.WorldBorder;
import org.bukkit.block.Block;
import org.bukkit.damage.DamageSource;
import org.bukkit.damage.DamageType;
import org.bukkit.entity.Display;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.HashMap;
import java.util.Map;
import java.util.Random;
import java.util.UUID;

/**
 * Bordure de la partie : un mur de brouillard ROND centré sur le centre de la carte. On peut y entrer, mais on n'y
 * voit presque plus rien et on y perd de la vie chaque seconde, de plus en plus vite.
 *
 * Le mur est fait de grands panneaux du pack (skydefender:fx/brume). Pour qu'il se voie de loin, chaque joueur a les
 * siens : l'entité reste près de lui (sinon le serveur ne l'envoie pas) et seule sa translation place le panneau sur
 * le cercle. Immobiles, ils ne coûtent aucun paquet.
 *
 * De près, l'épaisseur vient de volutes (skydefender:fx/brume_volute_N) tournées vers le joueur et réparties en
 * profondeur entre ces panneaux : un fond en retrait et plusieurs voiles plats (fx/brume_voile_N), dont le premier
 * est exactement sur la limite. Chaque joueur n'a que les volutes qui l'entourent.
 *
 * La limite exacte, là où les dégâts commencent, est tracée par des braises orange pour les joueurs proches.
 *
 * La bordure de Minecraft (carrée) n'est qu'un garde-fou, loin derrière le brouillard.
 */
public class Borders {

    /** Période de la tâche (ticks). */
    private static final int PERIOD = 10;
    /** Hauteurs couvertes par le mur (jusque sous les grottes, qui descendent à y = 4). */
    private static final double BOTTOM = -10, TOP = 270;
    /** Recul du fond derrière le bord du brouillard : les volutes occupent cet espace. */
    private static final double BACK = 30;
    /** Voiles plats : le premier est exactement sur la limite, les autres derrière, entre les volutes. */
    private static final double[] VEIL_DEPTHS = {0, 10, 20};
    /** Décalage d'un voile à l'autre, en part de texture : leurs motifs ne se superposent pas. */
    private static final double VEIL_SHIFT = 0.34;

    /** Volutes : modèles, profondeurs (depuis le bord), pas vertical, taille en blocs, distances d'apparition. */
    private static final int PUFF_MODELS = 4, PUFF_COLUMNS = 160;
    private static final double[] PUFF_DEPTHS = {9, 16, 23};
    private static final double PUFF_STEP_Y = 20, PUFF_TOP = 210, PUFF_SIZE = 42;
    private static final double PUFF_SHOW = 95, PUFF_HIDE = 110, PUFF_BELOW = 40, PUFF_ABOVE = 80;
    private static final int PUFF_FADE = 24;
    /** Taille des volutes de devant : plus petites, pour ne pas déborder du côté du joueur et cacher la limite. */
    private static final double PUFF_FRONT = 0.6;

    /** Limite exacte : distance d'affichage, demi-longueur du trait au sol, espacement, braises dans l'air. */
    private static final double LIMIT_SHOW = 40, LIMIT_SIDE = 24, LIMIT_STEP = 0.5;
    private static final int LIMIT_EMBERS = 60;
    private static final Particle.DustOptions LIMIT_GROUND = new Particle.DustOptions(Color.fromRGB(0xFF6A2A), 1.5f);
    private static final Particle.DustOptions LIMIT_AIR = new Particle.DustOptions(Color.fromRGB(0xFFA050), 1.0f);
    /** Au-delà de cette distance, un panneau n'est pas envoyé au joueur (marge : pas de clignotement à la limite). */
    private static final double SHOW_DISTANCE = 420, HIDE_DISTANCE = 460;
    /** L'entité d'un panneau est ramenée près du joueur quand il s'en éloigne autant (suivi du serveur : 128). */
    private static final double ANCHOR_DISTANCE = 48;
    /** Le modèle du panneau et des volutes fait 3 blocs de côté à l'échelle 1. */
    private static final float MODEL_SIZE = 3f;

    private static double minRadius = 50, maxRadius = 150;
    private static double speed = 2;       // blocs par seconde
    private static double radius = 150;
    private static boolean shrinking = false;
    /** La bordure doit se resserrer pendant cette partie (réglage lu au départ). */
    private static boolean closes = false;

    /** Panneaux d'un joueur : où sont leurs entités, et pour quel rayon ils ont été placés. */
    private static final class Wall {
        final Map<Integer, ItemDisplay> panels = new HashMap<>();
        Location anchor;
        double radius;
        int count;

        final Map<Integer, Puff> puffs = new HashMap<>();

        void clear() {
            panels.values().forEach(SpellFx::remove);
            puffs.values().forEach(f -> SpellFx.remove(f.entity));
            panels.clear();
            puffs.clear();
        }
    }

    /** Une volute : son entité et sa place (angle autour du centre, profondeur, hauteur), fixes tant qu'elle existe. */
    private record Puff(ItemDisplay entity, int key, double angle, double depth, double y, float scale, float roll) {}

    private static final Map<UUID, Wall> walls = new HashMap<>();
    private static int runs = 0;

    public static void start(Plugin plugin) {
        Bukkit.getScheduler().runTaskTimer(plugin, Borders::tick, 20L, PERIOD);
    }

    /**
     * Configure la bordure.
     * @param minR rayon minimum en blocs
     * @param maxR rayon maximum en blocs
     * @param speedPerSecond vitesse de rétrécissement en blocs/seconde
     */
    public static void configure(int minR, int maxR, double speedPerSecond) {
        // Un rayon final plus grand que le rayon de départ n'a pas de sens : la bordure ne bougerait jamais
        maxRadius = Math.max(1, maxR);
        minRadius = Math.max(1, Math.min(minR, maxRadius));
        speed = speedPerSecond;

        WorldBorder vanilla = SkyDefender.map().world().getWorldBorder();
        vanilla.setCenter(SkyDefender.map().center());
        vanilla.setSize(maxRadius * 2 + 400);
        vanilla.setDamageAmount(0);
        vanilla.setWarningDistance(0);
    }

    /** Remet la bordure à son rayon de départ, immobile. */
    public static void setMax() {
        radius = maxRadius;
        shrinking = false;
        clearWalls();
    }

    /** Lance le rétrécissement jusqu'au rayon final, à la vitesse configurée. */
    public static void reduce() {
        if (speed > 0 && radius > minRadius)
            shrinking = true;
    }

    /** Rayon actuel de la bordure (en blocs) */
    public static double getRadius() {
        return radius;
    }

    /** Dit si la bordure se resserrera pendant la partie qui commence. */
    public static void setCloses(boolean on) {
        closes = on;
    }

    /** Vrai si ce point finira hors de la bordure, une fois celle-ci à son rayon final. Jamais si elle reste fixe. */
    public static boolean willEngulf(Location l) {
        Location c = SkyDefender.map().center();
        return closes && Math.hypot(l.getX() - c.getX(), l.getZ() - c.getZ()) > minRadius;
    }

    /** Rayon final de la bordure (en blocs), tel qu'il a été lu au départ */
    public static double getFinalRadius() {
        return minRadius;
    }

    /** Directions essayées de chaque côté par {@link #safeGround}. */
    private static final int GROUND_SIDES = 9;

    /** Vrai si ce point est dans le cercle de jeu, à {@code margin} blocs au moins du brouillard. */
    public static boolean isInside(Location l, double margin) {
        Location c = SkyDefender.map().center();
        if (!c.getWorld().equals(l.getWorld())) return false;
        double dx = l.getX() - c.getX(), dz = l.getZ() - c.getZ();
        double r = Math.max(0, radius - margin);
        return dx * dx + dz * dz <= r * r;
    }

    /**
     * Endroit sûr au sol, dans la bordure, au plus près de ce point : on se rapproche du centre jusqu'à trouver un sol,
     * tout droit puis de plus en plus de côté. Sous l'île, c'est le sol du dessous, jamais l'île elle-même. À défaut
     * (carte sans sol), le centre de la carte.
     */
    public static Location safeGround(Location from) {
        Location c = SkyDefender.map().center();
        double dx = from.getX() - c.getX(), dz = from.getZ() - c.getZ();
        double start = Math.min(Math.max(Math.hypot(dx, dz), 8), radius - 3), angle = Math.atan2(dz, dx);
        for (int k = 0; k <= 2 * GROUND_SIDES; k++) {
            double a = angle + (k % 2 == 0 ? 1 : -1) * ((k + 1) / 2) * Math.PI / GROUND_SIDES;
            for (double d = start; d > 0; d -= 4) {
                Location l = ground(c.clone().add(Math.cos(a) * d, 0, Math.sin(a) * d));
                if (l != null) return l;
            }
        }
        return c;
    }

    /** Sol où se tenir dans cette colonne, dans la bordure, ou null (eau, lave, vide, masse de l'île…). */
    public static Location ground(Location column) {
        Block b = column.getBlock();
        b = b.getWorld().getBlockAt(b.getX(), (int) SkyDefender.map().islandMinY(), b.getZ());
        if (b.isPassable()) {
            while (b.isPassable() && b.getY() > b.getWorld().getMinHeight()) b = b.getRelative(0, -1, 0);
        } else {
            // Montagne plus haute que la base de l'île : on remonte à sa surface
            if (SkyDefender.map().isInIslandRadius(column)) return null;
            for (int i = 0; i < 48 && !b.getRelative(0, 1, 0).isPassable(); i++) b = b.getRelative(0, 1, 0);
        }
        Block feet = b.getRelative(0, 1, 0), head = b.getRelative(0, 2, 0);
        if (!b.getType().isSolid() || hurts(b) || !free(feet) || !free(head)) return null;
        Location l = feet.getLocation().add(0.5, 0, 0.5);
        return isInside(l, 0) ? l : null;
    }

    private static boolean free(Block b) {
        return b.isPassable() && !b.isLiquid() && !hurts(b);
    }

    private static boolean hurts(Block b) {
        return switch (b.getType()) {
            case MAGMA_BLOCK, CACTUS, CAMPFIRE, SOUL_CAMPFIRE, FIRE, SOUL_FIRE, POWDER_SNOW, SWEET_BERRY_BUSH,
                 WITHER_ROSE, POINTED_DRIPSTONE -> true;
            default -> false;
        };
    }

    /** Vitesse de rétrécissement configurée (blocs/seconde) */
    public static double getSpeed() {
        return speed;
    }

    /** True si la bordure a commencé à se réduire */
    public static boolean isReducing() {
        return shrinking;
    }

    /** True si la bordure a atteint son rayon final */
    public static boolean isReduced() {
        return radius <= minRadius + 1e-6;
    }

    public static int getLeftTime(int min) {
        return SkyDefender.inst.getConfig().getInt("border.time") - min;
    }

    // ── Tâche ────────────────────────────────────────────────────────────────

    private static void tick() {
        runs++;
        GameManager game = SkyDefender.game();
        if (!game.isPlaying()) {
            clearWalls();
            return;
        }

        if (shrinking) {
            radius = Math.max(minRadius, radius - speed * PERIOD / 20.0);
            if (radius <= minRadius) shrinking = false;
        }

        Location center = SkyDefender.map().center();
        boolean second = runs % (20 / PERIOD) == 0;

        walls.entrySet().removeIf(e -> {
            Player p = Bukkit.getPlayer(e.getKey());
            if (p != null && p.getWorld().equals(center.getWorld())) return false;
            e.getValue().clear();
            return true;
        });

        for (Player p : center.getWorld().getPlayers()) {
            updateWall(p, center);
            drawLimit(p, center);
            if (!second) continue;
            Location l = p.getLocation();
            double excess = Math.hypot(l.getX() - center.getX(), l.getZ() - center.getZ()) - radius;
            if (excess > 0) choke(p, game, excess);
        }
    }

    /** Joueur dans le brouillard : il n'y voit plus, et perd de la vie (plus il est loin, plus ça fait mal). */
    private static void choke(Player p, GameManager game, double excess) {
        if (p.isDead() || p.getGameMode() == GameMode.SPECTATOR || p.getGameMode() == GameMode.CREATIVE) return;
        if (game.isOut(p)) return;

        // Assez long pour ne pas vaciller entre deux secondes, assez court pour se dissiper dès qu'on ressort
        p.addPotionEffect(new PotionEffect(PotionEffectType.BLINDNESS, 45, 0, true, false, false));
        p.spawnParticle(Particle.LARGE_SMOKE, p.getEyeLocation(), 12, 2, 1, 2, 0.01);
        SpellHud.flash(p, Component.text("Le brouillard vous ronge : revenez vers le centre !")
                .color(TextColor.color(255, 90, 90)));
        double perBlock = Math.max(0, SkyDefender.inst.getConfig().getDouble("border.damage", 0.2));
        p.damage(Math.min(20, 1 + perBlock * excess), DamageSource.builder(DamageType.OUTSIDE_BORDER).build());
    }

    // ── Mur de brouillard ────────────────────────────────────────────────────

    /** Panneaux sur le cercle entier : moins il est grand, moins il en faut (sinon la texture s'écrase en rayures). */
    private static int panelCount() {
        return radius > 300 ? 32 : radius > 120 ? 16 : 8;
    }

    private static void updateWall(Player p, Location center) {
        Location here = p.getLocation();
        Wall wall = walls.computeIfAbsent(p.getUniqueId(), id -> new Wall());

        boolean moved = wall.anchor == null || !wall.anchor.getWorld().equals(here.getWorld())
                || wall.anchor.distanceSquared(here) > ANCHOR_DISTANCE * ANCHOR_DISTANCE;
        if (moved) {
            wall.anchor = here.clone();
            wall.anchor.setYaw(0);
            wall.anchor.setPitch(0);
        }
        boolean resized = wall.radius != radius;
        wall.radius = radius;

        updatePuffs(p, wall, center, here, resized);

        int count = panelCount();
        if (wall.count != count) {
            wall.panels.values().forEach(SpellFx::remove);
            wall.panels.clear();
            wall.count = count;
        }

        updateLayer(p, wall, center, here, moved, resized, 0, BACK, count, null);
        // Deux panneaux par texture (une moitié chacun) : le voile suit mieux le cercle
        for (int v = 0; v < VEIL_DEPTHS.length; v++)
            updateLayer(p, wall, center, here, moved, resized, v + 1, VEIL_DEPTHS[v], count * 2, VEIL_SHIFT * 2 * v);
    }

    /** Un cercle de panneaux. {@code shift} nul : fond ; sinon voile, décalé d'autant de panneaux. */
    private static void updateLayer(Player p, Wall wall, Location center, Location here, boolean moved, boolean resized,
                                    int layer, double depth, int count, Double shift) {
        double r = radius + depth;
        for (int i = 0; i < count; i++) {
            int key = layer * 1000 + i;
            double angle = (i + 0.5 + (shift == null ? 0 : shift)) * 2 * Math.PI / count;
            Vector radial = new Vector(Math.cos(angle), 0, Math.sin(angle));
            double x = center.getX() + radial.getX() * r, z = center.getZ() + radial.getZ() * r;
            double distance = Math.hypot(x - here.getX(), z - here.getZ());

            ItemDisplay panel = wall.panels.get(key);
            if (panel != null && (!panel.isValid() || distance > HIDE_DISTANCE)) {
                SpellFx.remove(panel);
                wall.panels.remove(key);
                panel = null;
            }
            boolean create = panel == null && distance <= SHOW_DISTANCE;
            if (!create && (panel == null || !moved && !resized)) continue;

            double width = 2 * r * Math.tan(Math.PI / count);
            Transformation t = SpellFx.t(
                    new Vector3f((float) (x - wall.anchor.getX()), (float) ((BOTTOM + TOP) / 2 - wall.anchor.getY()),
                            (float) (z - wall.anchor.getZ())),
                    SpellFx.faceZ(radial),
                    new Vector3f((float) (width / MODEL_SIZE), (float) ((TOP - BOTTOM) / MODEL_SIZE), 1f));

            if (create) {
                panel = SpellFx.spawn(wall.anchor, shift == null ? "fx/brume" : "fx/brume_voile_" + i % 2, t, p);
                panel.setViewRange(10f);
                panel.setTeleportDuration(0);
                wall.panels.put(key, panel);
                continue;
            }
            // Entité ramenée près du joueur : d'un coup, car sa translation compense exactement le déplacement
            panel.setInterpolationDelay(0);
            panel.setInterpolationDuration(moved ? 0 : PERIOD);
            if (moved) panel.teleport(wall.anchor);
            panel.setTransformation(t);
        }
    }

    // ── Limite ───────────────────────────────────────────────────────────────

    /** Près du brouillard, un trait de braises au sol et dans l'air montre exactement où il commence à blesser. */
    private static void drawLimit(Player p, Location center) {
        Location here = p.getLocation();
        double dx = here.getX() - center.getX(), dz = here.getZ() - center.getZ();
        double distance = Math.abs(Math.hypot(dx, dz) - radius);
        if (distance > LIMIT_SHOW) return;

        double angle = Math.atan2(dz, dx);
        double side = Math.min(LIMIT_SIDE, Math.PI * radius);
        for (double s = -side; s < side; s += LIMIT_STEP) {
            Location at = limitPoint(center, angle + (s + Math.random() * LIMIT_STEP) / radius, here.getY());
            if (groundNear(at)) p.spawnParticle(Particle.DUST, at, 1, 0, 0, 0, 0, LIMIT_GROUND, true);
        }

        // En vol ou sous terre, le trait au sol ne suffit pas : un voile de braises à hauteur du joueur
        double near = 1 - distance / LIMIT_SHOW;
        int embers = (int) Math.ceil(LIMIT_EMBERS * near * near);
        for (int i = 0; i < embers; i++) {
            double s = (Math.random() - 0.5) * side;
            Location at = limitPoint(center, angle + s / radius, here.getY() - 2 + Math.random() * 7);
            if (at.getWorld().isChunkLoaded(at.getBlockX() >> 4, at.getBlockZ() >> 4) && at.getBlock().isPassable())
                p.spawnParticle(Particle.DUST, at, 1, 0, 0, 0, 0, LIMIT_AIR, true);
        }
    }

    private static Location limitPoint(Location center, double angle, double y) {
        return new Location(center.getWorld(), center.getX() + Math.cos(angle) * radius, y,
                center.getZ() + Math.sin(angle) * radius);
    }

    /** Pose ce point sur le sol (ou l'eau) le plus proche de sa hauteur ; faux s'il n'y en a pas tout près. */
    private static boolean groundNear(Location at) {
        if (!at.getWorld().isChunkLoaded(at.getBlockX() >> 4, at.getBlockZ() >> 4)) return false;
        int x = at.getBlockX(), y = at.getBlockY(), z = at.getBlockZ();
        for (int d = 0; d <= 24; d++) {
            if (d <= 10 && isSurface(at.getWorld().getBlockAt(x, y + d, z))) {
                at.setY(y + d + 1.15);
                return true;
            }
            if (d > 0 && isSurface(at.getWorld().getBlockAt(x, y - d, z))) {
                at.setY(y - d + 1.15);
                return true;
            }
        }
        return false;
    }

    private static boolean isSurface(Block b) {
        if (b.isPassable() && !b.isLiquid()) return false;
        Block above = b.getRelative(0, 1, 0);
        return above.isPassable() && !above.isLiquid();
    }

    // ── Volutes ──────────────────────────────────────────────────────────────

    /** Une colonne sur combien est occupée : moins le cercle est grand, moins il en faut. */
    private static int puffSkip() {
        return radius > 320 ? 1 : radius > 160 ? 2 : radius > 80 ? 4 : 8;
    }

    private static void updatePuffs(Player p, Wall wall, Location center, Location here, boolean resized) {
        double fromCenter = Math.hypot(here.getX() - center.getX(), here.getZ() - center.getZ());
        int skip = puffSkip();

        wall.puffs.values().removeIf(f -> {
            if (!f.entity.isValid()) {
                SpellFx.remove(f.entity);
                return true;
            }
            double dy = f.y - here.getY();
            Location at = place(f, center);
            boolean keep = f.key / 100 % skip == 0 && dy > -PUFF_BELOW - PUFF_STEP_Y && dy < PUFF_ABOVE + PUFF_STEP_Y
                    && Math.hypot(at.getX() - here.getX(), at.getZ() - here.getZ()) <= PUFF_HIDE;
            if (!keep) SpellFx.shrinkAndRemove(f.entity, PUFF_FADE, 1);
            return !keep;
        });

        for (Puff f : wall.puffs.values()) {
            if (resized) f.entity.teleport(place(f, center));
            // Chaque volute change doucement d'inclinaison et de place, à son tour
            if ((runs + f.key) % 8 != 0) continue;
            f.entity.setInterpolationDelay(0);
            f.entity.setInterpolationDuration(8 * PERIOD);
            f.entity.setTransformation(puffShape(f));
        }

        if (Math.abs(fromCenter - radius) > PUFF_SHOW + PUFF_DEPTHS[PUFF_DEPTHS.length - 1]) return;
        int rows = (int) Math.ceil((PUFF_TOP - BOTTOM) / PUFF_STEP_Y);
        for (int column = 0; column < PUFF_COLUMNS; column += skip) {
            double base = 2 * Math.PI * column / PUFF_COLUMNS;
            double bx = center.getX() + Math.cos(base) * radius - here.getX();
            double bz = center.getZ() + Math.sin(base) * radius - here.getZ();
            if (Math.hypot(bx, bz) > PUFF_SHOW + 40) continue;
            for (int row = 0; row < rows; row++) {
                double y = BOTTOM + row * PUFF_STEP_Y;
                if (y < here.getY() - PUFF_BELOW || y > here.getY() + PUFF_ABOVE) continue;
                for (int layer = 0; layer < PUFF_DEPTHS.length; layer++) {
                    if ((column / skip + row + layer) % 2 != 0) continue;       // quinconce
                    int key = column * 100 + row * PUFF_DEPTHS.length + layer;
                    if (!wall.puffs.containsKey(key)) spawnPuff(p, wall, center, here, key, skip, base, y, layer);
                }
            }
        }
    }

    private static void spawnPuff(Player p, Wall wall, Location center, Location here, int key, int skip, double base,
                                  double y, int layer) {
        Random random = new Random(key * 7919L + 17);       // toujours la même volute à la même place
        double angle = base + (random.nextDouble() - 0.5) * 2 * Math.PI / PUFF_COLUMNS * skip * 0.7;
        double depth = PUFF_DEPTHS[layer] + (random.nextDouble() - 0.5) * 5;
        y += (random.nextDouble() - 0.5) * 12;
        // Le haut s'effiloche comme le fond
        double thin = y <= 120 ? 1 : 1 - 0.55 * Math.min(1, (y - 120) / (PUFF_TOP - 120));
        if (random.nextDouble() > thin + 0.15) return;
        float scale = (float) (PUFF_SIZE * (0.8 + 0.4 * random.nextDouble()) * thin
                * (layer == 0 ? PUFF_FRONT : 1) / MODEL_SIZE);
        float roll = (float) (random.nextDouble() * 2 * Math.PI);
        int model = random.nextInt(PUFF_MODELS);

        Location at = place(new Puff(null, key, angle, depth, y, scale, roll), center);
        if (Math.hypot(at.getX() - here.getX(), at.getZ() - here.getZ()) > PUFF_SHOW) return;
        // Jamais de chargement de terrain pour un effet
        if (!at.getWorld().isChunkLoaded(at.getBlockX() >> 4, at.getBlockZ() >> 4)) return;

        // Apparaît en gonflant
        ItemDisplay d = SpellFx.spawn(at, "fx/brume_volute_" + model, SpellFx.scale(0.01f), p);
        d.setBillboard(Display.Billboard.CENTER);
        d.setViewRange(4f);
        d.setTeleportDuration(PERIOD);
        Puff f = new Puff(d, key, angle, depth, y, scale, roll);
        wall.puffs.put(key, f);
        SpellFx.animate(d, puffShape(f), PUFF_FADE, 2);
    }

    private static Location place(Puff f, Location center) {
        double r = radius + f.depth;
        return new Location(center.getWorld(), center.getX() + Math.cos(f.angle) * r, f.y,
                center.getZ() + Math.sin(f.angle) * r);
    }

    private static Transformation puffShape(Puff f) {
        double t = runs * 0.06 + f.key;
        return SpellFx.t(new Vector3f((float) (2 * Math.sin(t)), (float) (1.2 * Math.cos(t * 0.8)), 0),
                new Quaternionf().rotationZ(f.roll + 0.3f * (float) Math.sin(t * 0.5)),
                new Vector3f(f.scale, f.scale, 1f));
    }

    /** Arrêt du plugin : le brouillard est retiré. */
    public static void shutdown() {
        clearWalls();
    }

    private static void clearWalls() {
        if (walls.isEmpty()) return;
        walls.values().forEach(Wall::clear);
        walls.clear();
    }
}
