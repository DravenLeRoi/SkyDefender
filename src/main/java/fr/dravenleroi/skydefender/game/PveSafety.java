package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.EntityEffect;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Enemy;
import org.bukkit.entity.SpawnCategory;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.entity.Tameable;
import org.bukkit.entity.TNTPrimed;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.CreatureSpawnEvent;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityDamageEvent.DamageCause;
import org.bukkit.event.entity.FoodLevelChangeEvent;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.Vector;

import java.time.Duration;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Survie moins punitive pendant toute la partie (section « pve » de config.yml) :
 * <ul>
 *   <li>Felix Felicis : la première mort PvE de chaque joueur est annulée, tant que le PvP n'est pas activé ;</li>
 *   <li>dégâts des monstres et de chute réduits, monstres gênants (creepers, volants) retirés ;</li>
 *   <li>feu et lave inoffensifs les premières minutes, faim ralentie.</li>
 * </ul>
 */
public class PveSafety implements Listener {

    private static final TextColor GOLD = TextColor.color(255, 214, 92);
    private static final TextColor SOFT = TextColor.color(240, 230, 190);

    /** Joueurs dont la chance a déjà servi cette partie. */
    private static final Set<UUID> luckUsed = new HashSet<>();
    /** Dernier point où chaque joueur se tenait sur un sol sûr. */
    private static final Map<UUID, Location> lastSafe = new HashMap<>();
    private static long gameStart = 0;

    public PveSafety() {
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, PveSafety::trackSafeSpots, 20L, 10L);
    }

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    private static boolean playing() {
        return SkyDefender.game().isPlaying();
    }

    private static boolean inGame(Player p) {
        return playing() && SkyDefender.game().stats().containsKey(p.getUniqueId())
                && (p.getGameMode() == GameMode.SURVIVAL || p.getGameMode() == GameMode.ADVENTURE);
    }

    // ── Lancement de partie (GameManager.begin) ─────────────────────────────

    public static void reset() {
        luckUsed.clear();
        lastSafe.clear();
        gameStart = System.currentTimeMillis();
        // Moins de monstres sur la carte : plafond d'apparition naturelle réduit (celui du serveur × pve.mob-amount)
        double amount = Math.max(0, Math.min(1, cfg().getDouble("pve.mob-amount")));
        int limit = (int) Math.round(Bukkit.getSpawnLimit(SpawnCategory.MONSTER) * amount);
        for (World w : Bukkit.getWorlds()) w.setSpawnLimit(SpawnCategory.MONSTER, limit);
    }

    // ── Felix Felicis ────────────────────────────────────────────────────────

    /** Après toutes les protections (invulnérabilité, Protego…) : seuls les dégâts réellement mortels comptent. */
    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onLethal(EntityDamageEvent e) {
        if (!(e.getEntity() instanceof Player p) || !inGame(p)) return;
        if (!cfg().getBoolean("pve.felix-felicis.enabled", true)) return;
        if (SkyDefender.game().isPvp() || luckUsed.contains(p.getUniqueId())) return;
        if (p.getHealth() - e.getFinalDamage() > 0) return;
        if (causedByPlayer(e, p)) return;

        e.setCancelled(true);
        luckUsed.add(p.getUniqueId());
        save(p, e.getCause());
    }

    private static boolean causedByPlayer(EntityDamageEvent e, Player victim) {
        // Ce qu'on s'inflige soi-même (sa propre TNT…) n'est pas le fait d'un autre joueur
        if (e.getDamageSource().getCausingEntity() instanceof Player author && !author.equals(victim)) return true;
        if (e instanceof EntityDamageByEntityEvent ed) {
            Entity d = ed.getDamager();
            Object author = d instanceof Projectile pr ? pr.getShooter()
                    : d instanceof TNTPrimed t ? t.getSource()
                    : d instanceof Tameable t ? t.getOwner() : d;
            if (author instanceof Player p && !p.equals(victim)) return true;
        }
        Stats st = SkyDefender.game().stats().get(victim.getUniqueId());
        return st != null && st.lastHitBy != null && !st.lastHitBy.equals(victim.getUniqueId())
                && System.currentTimeMillis() - st.lastHitAt <= GamePlayerInteracts.KILL_CREDIT_MS;
    }

    private static void save(Player p, DamageCause cause) {
        Location here = p.getLocation();
        boolean unsafe = cause == DamageCause.VOID || p.isInLava() || cause == DamageCause.LAVA
                || here.getY() < here.getWorld().getMinHeight() + 1 || !hasGroundBelow(here, 48);

        double health = Math.max(1, Math.min(p.getMaxHealth(), cfg().getDouble("pve.felix-felicis.health", 8)));
        p.setHealth(health);
        p.setFireTicks(0);
        p.setFallDistance(0);
        p.setVelocity(new Vector());
        int secs = Math.max(0, cfg().getInt("pve.felix-felicis.effect-seconds", 8));
        if (secs > 0) {
            p.addPotionEffect(new PotionEffect(PotionEffectType.REGENERATION, secs * 20, 1));
            p.addPotionEffect(new PotionEffect(PotionEffectType.FIRE_RESISTANCE, secs * 20, 0));
            p.addPotionEffect(new PotionEffect(PotionEffectType.RESISTANCE, 3 * 20, 4));
        }
        if (unsafe) {
            p.teleport(safeSpot(p, here));
            p.addPotionEffect(new PotionEffect(PotionEffectType.SLOW_FALLING, 3 * 20, 0));
        }

        // Animation et son du totem d'immortalité vanilla, plus une gerbe dorée sur place
        p.playEffect(EntityEffect.PROTECTED_FROM_DEATH);
        Location at = p.getLocation().add(0, 1, 0);
        at.getWorld().spawnParticle(Particle.TOTEM_OF_UNDYING, at, 60, 0.4, 0.8, 0.4, 0.5);
        at.getWorld().spawnParticle(Particle.END_ROD, at, 20, 0.5, 0.8, 0.5, 0.05);
        at.getWorld().playSound(at, Sound.ITEM_TOTEM_USE, 0.8f, 1.1f);

        p.showTitle(Title.title(
                Component.text("Felix Felicis").color(GOLD).decorate(TextDecoration.BOLD),
                Component.text("La chance vous sauve… une seule fois.").color(SOFT),
                Title.Times.times(Duration.ofMillis(200), Duration.ofMillis(2200), Duration.ofMillis(600))));
        fr.dravenleroi.skydefender.Msg.warn(p, Component.text("Felix Felicis", GOLD).decorate(TextDecoration.BOLD)
                .append(fr.dravenleroi.skydefender.Msg.text(" vous a sauvé de la mort. La prochaine fois, ce sera la vraie.")
                        .decoration(TextDecoration.BOLD, false)));
    }

    private static boolean hasGroundBelow(Location l, int depth) {
        Block b = l.getBlock();
        for (int i = 0; i < depth && b.getY() > l.getWorld().getMinHeight(); i++, b = b.getRelative(0, -1, 0))
            if (b.getType().isSolid()) return true;
        return false;
    }

    /** Dernier sol sûr connu, à défaut l'apparition de son équipe. */
    private static Location safeSpot(Player p, Location death) {
        World w = death.getWorld();
        Location safe = lastSafe.get(p.getUniqueId());
        if (safe != null && safe.getWorld() == w && Borders.isInside(safe, 0)) return safe.clone();
        if (TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId()) || SkyDefender.map().isOnIsland(death))
            return SkyDefender.map().defenderSpawn();
        List<Location> spawns = SkyDefender.map().attackerSpawns(Borders.getRadius());
        if (!spawns.isEmpty()) return spawns.get(ThreadLocalRandom.current().nextInt(spawns.size()));
        return Borders.safeGround(death);
    }

    private static void trackSafeSpots() {
        if (!playing()) return;
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (!inGame(p) || !p.isOnGround() || p.isInLava() || p.isInWater() || p.getFireTicks() > 0) continue;
            Block below = p.getLocation().getBlock().getRelative(0, -1, 0);
            if (!below.getType().isSolid() || below.getType() == Material.MAGMA_BLOCK) continue;
            lastSafe.put(p.getUniqueId(), p.getLocation());
        }
    }

    // ── Environnement ───────────────────────────────────────────────────────

    /** Avant Protego et le reste : on ajuste le montant, les protections décident ensuite. */
    @EventHandler(priority = EventPriority.LOWEST, ignoreCancelled = true)
    public void onEnvironmentDamage(EntityDamageEvent e) {
        if (!(e.getEntity() instanceof Player p) || !inGame(p)) return;

        DamageCause cause = e.getCause();

        if (cause == DamageCause.FALL) {
            e.setDamage(e.getDamage() * Math.max(0, cfg().getDouble("pve.fall-damage", 0.5)));
            return;
        }

        if (cause == DamageCause.FIRE || cause == DamageCause.FIRE_TICK || cause == DamageCause.LAVA
                || cause == DamageCause.HOT_FLOOR) {
            long fireSafeMs = Math.max(0, cfg().getLong("pve.fire-safe-minutes", 10)) * 60_000L;
            if (System.currentTimeMillis() - gameStart < fireSafeMs) {
                e.setCancelled(true);
                if (cause == DamageCause.FIRE_TICK) p.setFireTicks(0);
            }
            return;
        }

        if (e instanceof EntityDamageByEntityEvent ed && fromMonster(ed.getDamager()))
            e.setDamage(e.getDamage() * (fromGuard(ed.getDamager()) ? Dungeons.damage()
                    : Math.max(0, cfg().getDouble("pve.mob-damage", 0.5))));
    }

    private static boolean fromGuard(Entity d) {
        return Dungeons.isGuard(d instanceof Projectile pr && pr.getShooter() instanceof Entity s ? s : d);
    }

    private static boolean fromMonster(Entity d) {
        if (d instanceof Player) return false;
        if (d instanceof Projectile pr) return pr.getShooter() instanceof Enemy;
        return d instanceof Enemy;
    }

    /** Creepers et monstres volants ne viennent pas gâcher la préparation (les sorts et commandes restent permis). */
    @EventHandler(ignoreCancelled = true)
    public void onSpawn(CreatureSpawnEvent e) {
        switch (e.getSpawnReason()) {
            case CUSTOM, COMMAND, SPAWNER_EGG -> { return; }
            default -> {}
        }
        // Les Phantoms (« fantômes ») n'apparaissent jamais d'eux-mêmes, au lobby et sur l'écran de fin non plus
        if (e.getEntityType() == org.bukkit.entity.EntityType.PHANTOM) {
            e.setCancelled(true);
            return;
        }
        if (!playing()) return;
        for (String id : cfg().getStringList("pve.blocked-mobs")) {
            if (e.getEntityType().name().equals(id.toUpperCase(Locale.ROOT))) {
                e.setCancelled(true);
                return;
            }
        }
        if (e.getEntity() instanceof Enemy && e.getSpawnReason() != CreatureSpawnEvent.SpawnReason.SPAWNER
                && underIsland(e.getLocation()))
            e.setCancelled(true);
    }

    /**
     * Zone sûre sous l'île : son ombre y ferait apparaître des monstres en plein jour. Vrai à la surface (pas dans les
     * grottes profondes) quand l'île, un îlot ou un pont est au-dessus du point ou à quelques blocs de lui.
     */
    private static boolean underIsland(Location l) {
        if (!cfg().getBoolean("pve.safe-under-island.enabled", true)) return false;
        World w = l.getWorld();
        if (w == null || !w.equals(SkyDefender.map().world())) return false;
        int top = (int) SkyDefender.map().islandMinY();
        if (l.getY() >= top || l.getY() < cfg().getDouble("pve.safe-under-island.min-y", 60)) return false;
        int m = Math.max(0, cfg().getInt("pve.safe-under-island.margin", 10));
        Location c = SkyDefender.map().center();
        double r = SkyDefender.map().islandRadius() + m, dx = l.getX() - c.getX(), dz = l.getZ() - c.getZ();
        if (dx * dx + dz * dz > r * r) return false;      // ailleurs, un sommet ou un grand arbre n'est pas l'île
        int x = l.getBlockX(), z = l.getBlockZ();
        for (int[] d : new int[][]{{0, 0}, {m, 0}, {-m, 0}, {0, m}, {0, -m}, {m, m}, {m, -m}, {-m, m}, {-m, -m}}) {
            int cx = x + d[0], cz = z + d[1];
            if (w.isChunkLoaded(cx >> 4, cz >> 4) && w.getHighestBlockYAt(cx, cz) >= top) return true;
        }
        return false;
    }

    /** Faim ralentie : une partie des baisses de la barre est ignorée (manger n'est pas touché). */
    @EventHandler(ignoreCancelled = true)
    public void onHunger(FoodLevelChangeEvent e) {
        if (!(e.getEntity() instanceof Player p) || !inGame(p)) return;
        if (e.getFoodLevel() >= p.getFoodLevel()) return;
        double rate = Math.max(0, Math.min(1, cfg().getDouble("pve.hunger-rate", 0.5)));
        if (ThreadLocalRandom.current().nextDouble() >= rate) e.setCancelled(true);
    }
}
