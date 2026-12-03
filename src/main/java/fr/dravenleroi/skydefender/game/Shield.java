package fr.dravenleroi.skydefender.game;

import com.destroystokyo.paper.event.entity.EntityAddToWorldEvent;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.data.Directional;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Entity;
import org.bukkit.entity.FallingBlock;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.entity.TNTPrimed;
import org.bukkit.entity.Trident;
import org.bukkit.event.Cancellable;
import org.bukkit.event.Event;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockDispenseEvent;
import org.bukkit.event.block.BlockExplodeEvent;
import org.bukkit.event.block.BlockFromToEvent;
import org.bukkit.event.block.BlockPistonExtendEvent;
import org.bukkit.event.block.BlockPistonRetractEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.entity.ProjectileLaunchEvent;
import org.bukkit.event.player.PlayerBucketEmptyEvent;
import org.bukkit.event.player.PlayerBucketFillEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerMoveEvent;
import org.bukkit.event.player.PlayerTeleportEvent;
import org.bukkit.plugin.Plugin;
import org.bukkit.util.Vector;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Predicate;

/**
 * Bouclier du château (section « shield » de config.yml) : jusqu'au PvP, l'île est enfermée dans un cylindre magique
 * (fond à shield.min-y, sans plafond) que les attaquants ne peuvent pas franchir. Ils peuvent préparer leur tour
 * dessous. Les défenseurs vont et viennent librement.
 * <ul>
 *   <li>un attaquant qui entre est reposé à son dernier point sûr, sans dégâts (jamais projeté dans le vide) ;</li>
 *   <li>il n'y pose, n'y casse et n'y ouvre rien ; ses sorts de déplacement et ses perles ne le traversent pas ;</li>
 *   <li>flèches, sorts, TNT, blocs qui tombent, liquides, pistons et explosions ne passent dans aucun sens ;</li>
 *   <li>il se fissure pendant la dernière minute et éclate à l'activation du PvP.</li>
 * </ul>
 * Rendu : des particules sur la paroi et le fond, envoyées à chaque joueur seulement autour de lui.
 */
public final class Shield implements Listener {

    private static final TextColor BLUE = TextColor.color(0x7FC4FF);
    private static final double PLAYER_HEIGHT = 1.8;
    private static final int PERIOD = 5;

    /** Distance d'affichage des particules, étendue autour du joueur, et nombre par passage tout près du bouclier. */
    private static final double SHOW_DISTANCE = 36, SPREAD = 16;
    private static final int DENSITY = 40;
    private static final Particle.DustTransition RUNE =
            new Particle.DustTransition(Color.fromRGB(0x7FC4FF), Color.fromRGB(0x2F5FD0), 1.5f);
    private static final Particle.DustTransition CRACK =
            new Particle.DustTransition(Color.fromRGB(0xE6F6FF), Color.fromRGB(0xB04A6A), 1.6f);

    /** Dernier point sûr de chaque attaquant, hors du bouclier. */
    private static final Map<UUID, Location> lastSafe = new HashMap<>();
    /** Objets volants suivis : côté du bouclier où ils sont apparus, et dernière position de ce côté. */
    private static final Map<Entity, Location> flying = new HashMap<>();
    /** Dernière onde montrée à chaque joueur repoussé (en ticks du bouclier). */
    private static final Map<UUID, Integer> lastRipple = new HashMap<>();
    private static boolean cracking = false;
    private static int ticks = 0;

    // ── Réglages et géométrie ────────────────────────────────────────────────

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    public static boolean enabled() {
        return cfg().getBoolean("shield.enabled", true);
    }

    public static double radius() {
        return Math.max(1, cfg().getDouble("shield.radius", 136));
    }

    public static double minY() {
        return cfg().getDouble("shield.min-y", 138);
    }

    /** Le bouclier est levé : partie en cours, avant le PvP. */
    public static boolean active() {
        return SkyDefender.inst.isEnabled() && SkyDefender.game().isPlaying() && !SkyDefender.game().isPvp() && enabled();
    }

    /** Point dans le volume du bouclier (qu'il soit levé ou non). */
    private static boolean in(Location l) {
        return in(l, 0);
    }

    private static boolean in(Location l, double height) {
        Location c = SkyDefender.map().center();
        if (l == null || !c.getWorld().equals(l.getWorld()) || l.getY() + height < minY()) return false;
        double dx = l.getX() - c.getX(), dz = l.getZ() - c.getZ();
        return dx * dx + dz * dz <= radius() * radius();
    }

    private static boolean in(Block b) {
        return in(b.getLocation().add(0.5, 0.5, 0.5));
    }

    /** Un attaquant placé là au lancement serait dans le bouclier. */
    public static boolean covers(Location l) {
        return enabled() && in(l, PLAYER_HEIGHT);
    }

    /** Le bouclier sépare ces deux points : rien de magique ni de lancé ne passe de l'un à l'autre. */
    public static boolean separates(Location a, Location b) {
        return active() && in(a) != in(b);
    }

    /**
     * Filtre des blocs situés du même côté du bouclier que ce point (tous s'il n'est pas levé). Les réglages sont lus une
     * seule fois : il peut servir sur des milliers de blocs.
     */
    public static Predicate<Block> sameSide(Location from) {
        if (!active()) return b -> true;
        Location c = SkyDefender.map().center();
        double r = radius(), bottom = minY();
        boolean side = in(from);
        return b -> {
            double dx = b.getX() + 0.5 - c.getX(), dz = b.getZ() + 0.5 - c.getZ();
            return (b.getY() + 0.5 >= bottom && dx * dx + dz * dz <= r * r) == side;
        };
    }

    /** Participant arrêté par le bouclier : un attaquant en jeu. */
    private static boolean isBlocked(Player p) {
        return active() && p.getGameMode() == GameMode.SURVIVAL && !TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId())
                && !SkyDefender.game().isOut(p);
    }

    /** Ce joueur ne peut pas se retrouver là : bouclier levé, et il est attaquant. */
    public static boolean forbids(Player p, Location to) {
        return isBlocked(p) && in(to, PLAYER_HEIGHT);
    }

    // ── Cycle de vie ─────────────────────────────────────────────────────────

    public static void start(Plugin plugin) {
        Bukkit.getPluginManager().registerEvents(new Shield(), plugin);
        Bukkit.getScheduler().runTaskTimer(plugin, Shield::tick, 20L, 1L);
    }

    /** Nouvelle partie : plus rien de la précédente. */
    public static void reset() {
        lastSafe.clear();
        flying.clear();
        lastRipple.clear();
        cracking = false;
    }

    /** Dernière minute avant le PvP. */
    static void crack() {
        if (!active()) return;
        cracking = true;
        Msg.broadcast(Msg.Tag.GAME, Component.text("Le bouclier du château se fissure…", BLUE));
        for (Player p : Bukkit.getOnlinePlayers()) p.playSound(p.getLocation(), Sound.BLOCK_GLASS_BREAK, 0.7f, 0.5f);
    }

    /** Activation du PvP : le bouclier éclate. À appeler quand le PvP est activé, si le bouclier était levé. */
    static void shatter() {
        Location c = SkyDefender.map().center();
        World w = c.getWorld();
        for (Player p : w.getPlayers())
            for (Location at : points(p, 150)) p.spawnParticle(Particle.FIREWORK, at, 1, 0.3, 0.3, 0.3, 0.15, null, true);

        // Visible de toute la carte : anneaux d'étincelles (affichage forcé) et éclairs sans dégâts sur le pourtour
        double r = radius();
        for (int k = 0; k < 96; k++) {
            double a = k * Math.PI * 2 / 96;
            for (double y = minY(); y < minY() + 110; y += 22)
                w.spawnParticle(Particle.FIREWORK, c.getX() + Math.cos(a) * r, y, c.getZ() + Math.sin(a) * r,
                        3, 2, 4, 2, 0.12, null, true);
        }
        for (int k = 0; k < 6; k++) {
            double a = k * Math.PI / 3;
            Location at = new Location(w, c.getX() + Math.cos(a) * r, minY(), c.getZ() + Math.sin(a) * r);
            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> w.strikeLightningEffect(at), 1L + k * 3L);
        }
        for (Player p : Bukkit.getOnlinePlayers()) {
            p.playSound(p.getLocation(), Sound.BLOCK_GLASS_BREAK, 1f, 0.5f);
            p.playSound(p.getLocation(), Sound.ENTITY_LIGHTNING_BOLT_THUNDER, 0.6f, 1.2f);
        }
        Msg.broadcast(Msg.Tag.GAME, Component.text("Le bouclier du château a éclaté : l'île est ouverte !", BLUE));
        lastSafe.clear();
        flying.clear();
        cracking = false;
    }

    // ── Tâche ────────────────────────────────────────────────────────────────

    private static void tick() {
        ticks++;
        if (!active()) {
            if (!flying.isEmpty() || !lastSafe.isEmpty()) {
                flying.clear();
                lastSafe.clear();
            }
            return;
        }
        tickFlying();
        if (ticks % PERIOD != 0) return;

        for (Player p : Bukkit.getOnlinePlayers()) {
            if (!isBlocked(p)) continue;
            // Filet : entré autrement qu'en marchant (véhicule, départ depuis le ciel, bouclier activé en cours de partie)
            if (forbids(p, p.getLocation())) {
                p.leaveVehicle();
                p.teleport(outside(p));
                calm(p);
                warn(p);
            } else if (SafeSpot.standable(p.getLocation().getBlock()) && Borders.isInside(p.getLocation(), 0)) {
                lastSafe.put(p.getUniqueId(), p.getLocation());
            }
        }
        for (Player p : SkyDefender.map().world().getPlayers()) drawNear(p);
    }

    /** Dernier point sûr s'il l'est encore, sinon le sol le plus proche, sinon un point de départ des attaquants. */
    private static Location outside(Player p) {
        Location safe = lastSafe.get(p.getUniqueId());
        if (usable(safe) && SafeSpot.standable(safe.getBlock())) return look(safe, p);
        // Sous le bouclier, dans la même colonne : Borders.safeGround pourrait s'arrêter dans le bouclier
        Location here = p.getLocation();
        World w = here.getWorld();
        for (int y = (int) Math.floor(minY()) - 3; y > w.getMinHeight(); y--) {
            Block b = w.getBlockAt(here.getBlockX(), y, here.getBlockZ());
            if (!SafeSpot.standable(b)) continue;
            Location l = b.getLocation().add(0.5, 0, 0.5);
            if (usable(l)) return look(l, p);
        }
        Location ground = Borders.safeGround(here);
        if (usable(ground)) return look(ground, p);
        Location best = null;
        for (double r : new double[]{200, 350, 500})
            for (Location l : SkyDefender.map().attackerSpawns(r))
                if (usable(l) && (best == null || l.distanceSquared(here) < best.distanceSquared(here))) best = l;
        if (best != null) return look(best, p);
        // Rien de sûr (autre carte, sans sol) : juste hors du cylindre
        Location c = SkyDefender.map().center();
        Location edge = c.clone().add(radius() + 2, 0, 0);
        return look(w.getHighestBlockAt(edge).getLocation().add(0.5, 1, 0.5), p);
    }

    private static boolean usable(Location l) {
        return l != null && l.getWorld().equals(SkyDefender.map().world()) && !in(l, PLAYER_HEIGHT) && Borders.isInside(l, 0);
    }

    private static Location look(Location at, Player p) {
        Location l = at.clone();
        l.setYaw(p.getYaw());
        l.setPitch(p.getPitch());
        return l;
    }

    private static void calm(Player p) {
        p.setFallDistance(0);
        p.setVelocity(new Vector());
    }

    private static void warn(Player p) {
        SpellHud.flash(p, Component.text("Le bouclier protège le château jusqu'au PvP", BLUE));
        p.playSound(p.getLocation(), Sound.BLOCK_AMETHYST_BLOCK_HIT, 0.8f, 0.7f);
        ripple(p);
    }

    private static void spark(Location at) {
        at.getWorld().spawnParticle(Particle.END_ROD, at, 8, 0.2, 0.2, 0.2, 0.06);
        at.getWorld().playSound(at, Sound.BLOCK_AMETHYST_BLOCK_HIT, 0.8f, 1.4f);
    }

    // ── Joueurs ──────────────────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onMove(PlayerMoveEvent e) {
        Location f = e.getFrom(), to = e.getTo();
        if (f.getX() == to.getX() && f.getY() == to.getY() && f.getZ() == to.getZ()) return;
        Player p = e.getPlayer();
        if (!forbids(p, to)) return;
        e.setTo(outside(p));
        calm(p);
        warn(p);
    }

    /** Perles et téléportations : refusées, le joueur reste où il est (le filet de {@link #tick} s'occupe du reste). */
    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onTeleport(PlayerTeleportEvent e) {
        if (!forbids(e.getPlayer(), e.getTo())) return;
        e.setCancelled(true);
        warn(e.getPlayer());
    }

    // ── Blocs ────────────────────────────────────────────────────────────────

    private static void protect(Player p, Block b, Cancellable e) {
        if (!isBlocked(p) || !in(b)) return;
        e.setCancelled(true);
        warn(p);
    }

    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onBreak(BlockBreakEvent e) {
        protect(e.getPlayer(), e.getBlock(), e);
    }

    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onPlace(BlockPlaceEvent e) {
        protect(e.getPlayer(), e.getBlockPlaced(), e);
        // La gravité ou la TNT ne doivent pas être posées à travers le fond par un défenseur
        Material m = e.getBlockPlaced().getType();
        if (!e.isCancelled() && (m.hasGravity() || m == Material.TNT)
                && separates(e.getPlayer().getEyeLocation(), e.getBlockPlaced().getLocation().add(0.5, 0.5, 0.5))) {
            e.setCancelled(true);
            warn(e.getPlayer());
        }
    }

    /** Un seau ne se vide pas à travers le bouclier, même par un défenseur (pas de lave sur les tours). */
    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onEmpty(PlayerBucketEmptyEvent e) {
        protect(e.getPlayer(), e.getBlock(), e);
        if (!e.isCancelled()
                && separates(e.getPlayer().getEyeLocation(), e.getBlock().getLocation().add(0.5, 0.5, 0.5))) {
            e.setCancelled(true);
            warn(e.getPlayer());
        }
    }

    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onFill(PlayerBucketFillEvent e) {
        protect(e.getPlayer(), e.getBlock(), e);
    }

    /** Coffres, portes, leviers… ; l'objet en main reste utilisable (nourriture, baguette). */
    @EventHandler(priority = EventPriority.LOW)
    public void onUse(PlayerInteractEvent e) {
        if (e.getClickedBlock() != null && isBlocked(e.getPlayer()) && in(e.getClickedBlock()))
            e.setUseInteractedBlock(Event.Result.DENY);
    }

    @EventHandler(ignoreCancelled = true)
    public void onFlow(BlockFromToEvent e) {
        if (active() && in(e.getBlock()) != in(e.getToBlock())) e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onPistonExtend(BlockPistonExtendEvent e) {
        if (active() && crosses(e.getBlock(), e.getBlocks(), e.getDirection())) e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onPistonRetract(BlockPistonRetractEvent e) {
        if (active() && crosses(e.getBlock(), e.getBlocks(), e.getDirection())) e.setCancelled(true);
    }

    private static boolean crosses(Block piston, List<Block> moved, BlockFace dir) {
        boolean side = in(piston);
        for (Block b : moved)
            if (in(b) != side || in(b.getRelative(dir)) != side) return true;
        return false;
    }

    /** Un distributeur collé au bouclier ferait apparaître ses flèches, sa lave ou sa TNT déjà de l'autre côté. */
    @EventHandler(ignoreCancelled = true)
    public void onDispense(BlockDispenseEvent e) {
        if (active() && e.getBlock().getBlockData() instanceof Directional d
                && in(e.getBlock()) != in(e.getBlock().getRelative(d.getFacing()))) e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onEntityExplode(EntityExplodeEvent e) {
        if (!active()) return;
        boolean side = in(e.getLocation());
        e.blockList().removeIf(b -> in(b) != side);
    }

    @EventHandler(ignoreCancelled = true)
    public void onBlockExplode(BlockExplodeEvent e) {
        if (!active()) return;
        boolean side = in(e.getBlock());
        e.blockList().removeIf(b -> in(b) != side);
    }

    // ── Projectiles, TNT, blocs qui tombent ──────────────────────────────────

    /** Un tir part de l'œil du tireur : une flèche rapide peut déjà avoir traversé quand elle apparaît. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onLaunch(ProjectileLaunchEvent e) {
        if (!active()) return;
        Location from = e.getEntity().getShooter() instanceof org.bukkit.entity.LivingEntity s
                ? s.getEyeLocation() : e.getEntity().getLocation();
        flying.put(e.getEntity(), from);
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onAdd(EntityAddToWorldEvent e) {
        Entity x = e.getEntity();
        if (!(x instanceof Projectile || x instanceof TNTPrimed || x instanceof FallingBlock) || !active()) return;
        // Les crânes d'Avada n'ont pas d'évènement de tir : on part aussi du tireur
        Location from = x instanceof Projectile pr && pr.getShooter() instanceof org.bukkit.entity.LivingEntity s
                ? s.getEyeLocation() : x.getLocation();
        flying.putIfAbsent(x, from);
    }

    private static void tickFlying() {
        for (Iterator<Map.Entry<Entity, Location>> it = flying.entrySet().iterator(); it.hasNext(); ) {
            Map.Entry<Entity, Location> e = it.next();
            Entity x = e.getKey();
            if (!x.isValid()) {
                it.remove();
                continue;
            }
            Location now = x.getLocation();
            if (in(now) == in(e.getValue())) {
                e.setValue(now);
                continue;
            }
            it.remove();
            spark(e.getValue());
            // Rien de précieux ne se perd : le trident et le bloc retombent du côté d'où ils viennent
            if (x instanceof Trident t && t.getPickupStatus() == org.bukkit.entity.AbstractArrow.PickupStatus.ALLOWED)
                now.getWorld().dropItem(e.getValue(), t.getItemStack());
            else if (x instanceof FallingBlock fb && fb.getDropItem() && fb.getBlockData().getMaterial().isItem())
                now.getWorld().dropItem(e.getValue(), new org.bukkit.inventory.ItemStack(fb.getBlockData().getMaterial()));
            x.remove();
        }
    }

    // ── Particules ───────────────────────────────────────────────────────────

    private static double random(double spread) {
        return (ThreadLocalRandom.current().nextDouble() - 0.5) * 2 * spread;
    }

    /** Combien de particules à cette distance de la surface : de plus en plus quand on s'approche. */
    private static int amount(double distance, int max) {
        double near = 1 - distance / SHOW_DISTANCE;
        return near <= 0 ? 0 : (int) Math.ceil(max * near * near);
    }

    /** Points au hasard sur la paroi et sur le fond, autour du joueur, plus serrés tout près de lui. */
    private static List<Location> points(Player p, int max) {
        List<Location> out = new ArrayList<>();
        Location c = SkyDefender.map().center(), l = p.getLocation();
        if (!c.getWorld().equals(l.getWorld())) return out;
        double dx = l.getX() - c.getX(), dz = l.getZ() - c.getZ(), dist = Math.hypot(dx, dz);
        double r = radius(), bottom = minY(), angle = Math.atan2(dz, dx);

        double wall = Math.hypot(dist - r, Math.max(0, bottom - l.getY()));
        for (int k = amount(wall, max); k > 0; k--) {
            double a = angle + random(SPREAD) * Math.random() / r;
            double y = Math.max(l.getY() + 1, bottom) + random(SPREAD) * Math.random();
            if (y >= bottom) out.add(new Location(c.getWorld(), c.getX() + Math.cos(a) * r, y, c.getZ() + Math.sin(a) * r));
        }

        double floor = Math.hypot(l.getY() - bottom, Math.max(0, dist - r));
        for (int k = amount(floor, max); k > 0; k--) {
            double x = dx + random(SPREAD) * Math.random(), z = dz + random(SPREAD) * Math.random();
            if (x * x + z * z <= r * r) out.add(new Location(c.getWorld(), c.getX() + x, bottom, c.getZ() + z));
        }
        return out;
    }

    private static void drawNear(Player p) {
        ThreadLocalRandom random = ThreadLocalRandom.current();
        for (Location at : points(p, DENSITY)) {
            int kind = random.nextInt(10);
            if (cracking && kind < 3)
                p.spawnParticle(Particle.ELECTRIC_SPARK, at, 2, 0.3, 0.3, 0.3, 0.1, null, true);
            else if (cracking && kind < 6)
                p.spawnParticle(Particle.DUST_COLOR_TRANSITION, at, 1, 0, 0, 0, 0, CRACK, true);
            else if (kind == 9)
                // Étincelle qui monte lentement (nombre 0 : le décalage est une direction)
                p.spawnParticle(Particle.END_ROD, at, 0, 0, 1, 0, 0.02, null, true);
            else
                p.spawnParticle(Particle.DUST_COLOR_TRANSITION, at, 1, 0, 0, 0, 0, RUNE, true);
        }
    }

    /** Joueur repoussé : une onde s'ouvre sur le bouclier, là où il l'a touché. */
    private static void ripple(Player p) {
        Location c = SkyDefender.map().center(), l = p.getLocation();
        if (!c.getWorld().equals(l.getWorld())) return;
        Integer last = lastRipple.get(p.getUniqueId());
        if (last != null && ticks - last < 10) return;

        double dx = l.getX() - c.getX(), dz = l.getZ() - c.getZ(), dist = Math.hypot(dx, dz);
        boolean wall = dist > radius() - 1.5;
        if (wall ? dist > radius() + 6 : Math.abs(l.getY() + PLAYER_HEIGHT - minY()) > 6) return;
        lastRipple.put(p.getUniqueId(), ticks);

        Vector u, v;
        Location at;
        if (wall) {
            Vector radial = new Vector(dx / dist, 0, dz / dist);
            at = c.clone().add(radial.clone().multiply(radius()));
            at.setY(Math.max(minY(), l.getY() + 1));
            u = new Vector(-radial.getZ(), 0, radial.getX());
            v = new Vector(0, 1, 0);
        } else {
            at = l.clone();
            at.setY(minY());
            u = new Vector(1, 0, 0);
            v = new Vector(0, 0, 1);
        }
        for (int k = 0; k < 28; k++) {
            double a = k * Math.PI * 2 / 28;
            Vector dir = u.clone().multiply(Math.cos(a)).add(v.clone().multiply(Math.sin(a)));
            Location from = at.clone().add(dir.clone().multiply(0.4));
            at.getWorld().spawnParticle(Particle.END_ROD, from, 0, dir.getX(), dir.getY(), dir.getZ(), 0.16);
        }
    }
}
