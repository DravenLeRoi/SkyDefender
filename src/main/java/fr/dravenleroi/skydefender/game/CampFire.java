package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.data.Lightable;
import org.bukkit.entity.Player;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.scheduler.BukkitTask;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

public class CampFire {

    private static final Map<UUID, BukkitTask> campfireTasks = new HashMap<>();

    /** Feux de camp posés par les joueurs pendant la partie : seuls ceux-là disparaissent après usage. */
    private static final Set<Block> placed = new HashSet<>();

    /** Rayon autour du centre de la carte où l'on cherche un sol pour descendre. */
    private static final int DESCENT_RADIUS = 8;

    /** Zone de descente autour de la cheminée. */
    private static final double BASE_RADIUS = 2, BASE_HEIGHT = 1.5;

    /** True si le joueur (vivant) se tient sur le point de l'île qui permet de descendre au sol. */
    public static boolean isOnBase(Player p) {
        if (p.getGameMode() == GameMode.SPECTATOR || p.isDead()) return false;

        Location base = SkyDefender.map().floo();
        if (!p.getWorld().equals(base.getWorld())) return false;

        Location loc = p.getLocation();
        double dx = loc.getX() - base.getX(), dz = loc.getZ() - base.getZ();
        return dx * dx + dz * dz <= BASE_RADIUS * BASE_RADIUS && Math.abs(loc.getY() - base.getY()) <= BASE_HEIGHT;
    }

    /** Annule sans rien dire la téléportation en cours de ce joueur. */
    public static void cancel(Player p) {
        stop(p.getUniqueId());
    }

    private static void stop(UUID uuid) {
        BukkitTask task = campfireTasks.remove(uuid);
        if (task != null) task.cancel();
    }

    /** Annule toutes les téléportations en cours (fin de partie, arrêt). */
    public static void cancelAll() {
        campfireTasks.values().forEach(BukkitTask::cancel);
        campfireTasks.clear();
        placed.clear();
    }


    public enum Zone
    {
        BASE,
        WORLD
    }

    private static boolean isCampfire(Block b) {
        return b.getType() == Material.CAMPFIRE || b.getType() == Material.SOUL_CAMPFIRE;
    }

    /** Un joueur vient de poser ce bloc. */
    public static void onPlace(Block b) {
        if (isCampfire(b)) placed.add(b);
    }

    /** Feu de camp allumé sous les pieds de ce joueur, ailleurs que sur l'île, ou null. */
    private static Block under(Player p) {
        Block b = p.getLocation().subtract(0, 0.1, 0).getBlock();
        return isCampfire(b) && b.getBlockData() instanceof Lightable l && l.isLit()
                && p.getWorld().equals(SkyDefender.map().world()) && !SkyDefender.map().isOnIsland(p.getLocation()) ? b : null;
    }

    /** Un feu de camp qui va ramener un défenseur ne le brûle pas. Sur l'île, où il ne ramène pas, il brûle normalement. */
    public static void onCampfireStep(EntityDamageEvent e)
    {
        if (!(e.getEntity() instanceof Player p)) return;
        if (e.getCause() != EntityDamageEvent.DamageCause.CAMPFIRE) return;
        if (!TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId())) return;
        if (SkyDefender.map().isOnIsland(p.getLocation())) return;

        e.setCancelled(true);
    }

    /**
     * À chaque tick : un défenseur sur la cheminée de l'île, ou sur un feu de camp allumé au sol, commence ses 5 secondes.
     * Le décompte ne dépend pas de la brûlure : la Résistance au feu ou des Semelles givrantes l'empêcheraient de partir.
     */
    public static void check(Player p)
    {
        if (p.getGameMode() == GameMode.SPECTATOR || p.isDead() || campfireTasks.containsKey(p.getUniqueId())) return;

        if (isOnBase(p)) startCountdown(p, Zone.BASE);
        else if (under(p) != null) startCountdown(p, Zone.WORLD);
    }

    private static void startCountdown(Player p, Zone zone)
    {
        UUID uuid = p.getUniqueId();

        BukkitTask task = new BukkitRunnable() {
            int tick = 0;
            final int totalTicks = 100; // 5 secondes

            @Override
            public void run() {

                // Le joueur s'est déconnecté, ou est mort pendant le décompte
                if (!p.isOnline() || p.isDead() || p.getGameMode() == GameMode.SPECTATOR)
                {
                    stop(uuid);
                    return;
                }

                Block fire = zone == Zone.WORLD ? under(p) : null;
                if (zone == Zone.WORLD ? fire == null : !isOnBase(p))
                {
                    stepOff(p);
                    return;
                }

                // Titre avec le temps restant
                int secondsLeft = (int) Math.ceil((totalTicks - tick) / 20.0);
                Title t = Title.title(
                        Component.text(""),
                        Component.text(secondsLeft > 0 ? String.valueOf(secondsLeft) : "GO !")
                                .color(TextColor.color(30, 220, 80)),
                        Title.Times.times(Duration.ZERO, Duration.ofMillis(300), Duration.ZERO)
                );
                p.showTitle(t);

                // Légères particules pendant le chargement
                p.getWorld().spawnParticle(
                        Particle.DUST,
                        p.getLocation().add(0, 0.1, 0),
                        3, 0.25, 0.05, 0.25, 0,
                        new Particle.DustOptions(org.bukkit.Color.fromRGB(30, 200, 80), 1f)
                );

                tick++;

                if (tick >= totalTicks) {
                    stop(uuid);
                    if (zone == Zone.WORLD) up(p, fire);
                    else down(p);
                }
            }
        }.runTaskTimer(SkyDefender.inst, 0, 1);

        campfireTasks.put(uuid, task);
    }

    private static void stepOff(Player p) {
        stop(p.getUniqueId());

        // L'expérience du joueur n'est pas touchée : elle sert à apprendre les sorts
        p.showTitle(Title.title(Component.text(""), Component.text("")));
        SpellHud.flash(p, Component.text("Téléportation annulée").color(TextColor.color(255, 80, 80)));
    }

    /** Remontée sur l'île : le point d'arrivée est dégagé, et tous ceux qui attendent sur ce feu de camp partent ensemble. */
    private static void up(Player p, Block fire) {
        DefenderReturn.campfire(SkyDefender.map().campfireArrival());

        List<Player> riders = new ArrayList<>();
        riders.add(p);
        for (UUID id : campfireTasks.keySet()) {
            Player other = Bukkit.getPlayer(id);
            if (other != null && !other.isDead() && fire.equals(under(other))) riders.add(other);
        }
        for (Player rider : riders) {
            stop(rider.getUniqueId());
            travel(rider, SkyDefender.map().campfireArrival());
        }

        if (placed.remove(fire)) fire.setType(Material.AIR);
    }

    private static void down(Player p) {
        Location l = descent();
        if (l == null) {
            // Aucun sol sous le centre (eau, lave, vide) : on ne téléporte pas n'importe où
            SpellHud.flash(p, Component.text("Impossible de descendre ici").color(TextColor.color(255, 80, 80)));
            return;
        }
        l.setYaw(p.getYaw());
        l.setPitch(p.getPitch());
        travel(p, l);
    }

    /**
     * Point d'arrivée au sol, sous le centre de l'île. Parmi les colonnes qui l'entourent, on garde celles dont le sol
     * est à la hauteur la plus courante : une tour montée ou un trou creusé là ne servent à rien. Puis la plus proche
     * du centre. Null si aucune ne convient.
     */
    private static Location descent() {
        Location c = SkyDefender.map().center();
        List<Location> spots = new ArrayList<>();
        for (int x = -DESCENT_RADIUS; x <= DESCENT_RADIUS; x++)
            for (int z = -DESCENT_RADIUS; z <= DESCENT_RADIUS; z++) {
                if (x * x + z * z > DESCENT_RADIUS * DESCENT_RADIUS) continue;
                Location l = Borders.ground(c.clone().add(x, 0, z));
                if (l != null) spots.add(l);
            }
        if (spots.isEmpty()) return null;

        spots.sort(Comparator.comparingDouble(Location::getY));
        double usual = spots.get(spots.size() / 2).getY();
        return spots.stream().filter(l -> Math.abs(l.getY() - usual) <= 1)
                .min(Comparator.comparingDouble(l -> Math.hypot(l.getX() - c.getX(), l.getZ() - c.getZ()))).orElse(null);
    }

    private static void travel(Player p, Location to) {
        Location from = p.getLocation();
        p.teleport(to);
        p.setFallDistance(0);
        GameSounds.play(p, "game.campfire_teleport", Sound.BLOCK_CAMPFIRE_CRACKLE);

        playFlooEffect(from);
        playFlooEffect(to);
    }

    private static void playFlooEffect(Location loc) {
        World w = loc.getWorld();

        w.spawnParticle(
                Particle.DUST,
                loc.clone().add(0, 1, 0),
                80, 0.4, 0.8, 0.4, 0,
                new Particle.DustOptions(org.bukkit.Color.fromRGB(20, 200, 60), 1.5f)
        );

        w.spawnParticle(
                Particle.SOUL_FIRE_FLAME,
                loc.clone().add(0, 0.2, 0),
                40, 0.3, 0.1, 0.3, 0.02
        );

        w.spawnParticle(
                Particle.CAMPFIRE_COSY_SMOKE,
                loc.clone().add(0, 1.5, 0),
                15, 0.3, 0.5, 0.3, 0.01
        );

        new BukkitRunnable() {
            int step = 0;
            @Override
            public void run() {
                if (step >= 10) {
                    cancel();
                    return;
                }

                double y = step * 0.2;
                for (int i = 0; i < 16; i++) {
                    double angle = (2 * Math.PI / 16) * i;
                    double radius = 0.5 - (step * 0.03);
                    double x = Math.cos(angle) * radius;
                    double z = Math.sin(angle) * radius;

                    w.spawnParticle(
                            Particle.DUST,
                            loc.clone().add(x, y, z),
                            1, 0, 0, 0, 0,
                            new Particle.DustOptions(org.bukkit.Color.fromRGB(30, 220, 80), 1.2f)
                    );
                }

                step++;
            }
        }.runTaskTimer(SkyDefender.inst, 0, 1);
    }

}
