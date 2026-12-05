package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.game.Borders;
import fr.dravenleroi.skydefender.game.GameManager;
import fr.dravenleroi.skydefender.game.RespawnScreen;
import fr.dravenleroi.skydefender.game.Shield;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.MapConfig;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.util.Vector;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Séquence de lancement, mise en scène autour de la Carte du Maraudeur :
 * <ol>
 *   <li>décompte de 10 s dans le lobby ;</li>
 *   <li>l'écran s'éteint (voile noir du pack) et le serment s'écrit lettre à lettre :
 *       « Je jure solennellement que mes intentions sont mauvaises. » ;</li>
 *   <li>sous le voile, les équipes sont placées ; le noir se dissipe sur un cercle de runes, le camp et l'objectif
 *       s'affichent, une spirale d'étincelles aux couleurs du camp monte autour de chaque joueur figé (5 s) ;</li>
 *   <li>au départ : onde de feu sous chacun, éclairs au-dessus du château, fanfare, puis GameManager#begin().</li>
 * </ol>
 * Toutes les tâches sont suivies par le GameManager, ce qui rend la séquence annulable à tout moment.
 */
public final class LaunchGame {

    private LaunchGame() {}

    private static final String OATH = "Je jure solennellement que mes intentions sont mauvaises.";
    private static final TextColor PARCHMENT = TextColor.color(232, 214, 168);
    private static final TextColor GOLD = TextColor.color(255, 220, 100);
    private static final int VEIL_TICKS = 100;

    /** Plateformes de verre posées sous les attaquants, à retirer au départ ou à l'annulation. */
    private static final List<Block> platforms = new ArrayList<>();
    /** Cercles de runes posés sous les joueurs figés. */
    private static final List<ItemDisplay> circles = new ArrayList<>();
    private static boolean teleported = false;

    /** Vrai une fois les équipes téléportées à leur position de départ (joueurs figés avant le départ). */
    public static boolean isTeleported() {
        return teleported;
    }

    /** Décompte de 10 secondes dans le lobby. */
    public static void countdown(GameManager game) {
        game.track(new BukkitRunnable() {

            int tick = 0;
            int sec = 10;

            @Override
            public void run() {

                for (Player ps : Bukkit.getOnlinePlayers()) {
                    ps.setExp(Math.clamp((float) ((sec - 1) * 10 + (10 - tick)) / 100, 0.0f, 1.0f));

                    if (tick == 0) {
                        ps.setLevel(sec);
                        if (sec > 3)
                            GameSounds.play(ps, "game.countdown", Sound.BLOCK_NOTE_BLOCK_BANJO, 0.5f, 1.3f - sec * 0.05f);
                        else if (sec > 0)
                            GameSounds.play(ps, "game.countdown_final", Sound.BLOCK_NOTE_BLOCK_BANJO, 0.6f, 1f);
                    }
                }

                if (tick == 0) {
                    if ((sec > 1 && sec <= 5) || sec == 10)
                        broadcastCountdown(sec + " secondes");
                    else if (sec == 1)
                        broadcastCountdown("1 seconde");
                    else if (sec == 0) {
                        cancel();
                        preStart(game);
                        return;
                    }
                }

                tick++;
                if (tick >= 10) {
                    tick = 0;
                    sec--;
                }
            }
        }.runTaskTimer(SkyDefender.inst, 0, 2));
    }

    private static void broadcastCountdown(String time) {
        fr.dravenleroi.skydefender.Msg.broadcast(fr.dravenleroi.skydefender.Msg.Tag.GAME,
                fr.dravenleroi.skydefender.Msg.text("Démarrage de la partie dans ")
                        .append(fr.dravenleroi.skydefender.Msg.hl(time))
                        .append(fr.dravenleroi.skydefender.Msg.text(".")));
    }

    /** Le voile tombe et le serment s'écrit ; puis téléportation et décompte final joueurs figés. */
    private static void preStart(GameManager game) {
        MapConfig map = SkyDefender.map();

        for (Player ps : Bukkit.getOnlinePlayers()) {
            ps.closeInventory();
            ps.setExp(0);
            ps.setLevel(0);
            GameSounds.play(ps, "game.teleport_island", Sound.ENTITY_PLAYER_LEVELUP, 0.7f, 0.5f);
        }

        Borders.configure(
                SkyDefender.inst.getConfig().getInt("border.min"),
                SkyDefender.inst.getConfig().getInt("border.max"),
                SkyDefender.inst.getConfig().getDouble("border.speed")
        );
        Borders.setMax();

        // Serment de la Carte du Maraudeur, écrit lettre à lettre sur le voile noir
        game.track(new BukkitRunnable() {
            int tick = 0;

            @Override
            public void run() {
                if (tick >= VEIL_TICKS) {
                    cancel();
                    return;
                }
                int shown = Math.min(OATH.length(), Math.max(0, (tick - 16) * OATH.length() / 50));
                Component oath = Component.text(OATH.substring(0, shown), PARCHMENT).decorate(TextDecoration.ITALIC);
                boolean sealed = tick >= 70;
                Title title = RespawnScreen.veil(sealed ? Component.text("✦", GOLD) : Component.empty(),
                        sealed ? RespawnScreen.textWidth("✦", false) : 0, oath, tick == 0 ? 700 : 0, 600, 0);
                for (Player ps : Bukkit.getOnlinePlayers()) {
                    ps.showTitle(title);
                    if (shown > 0 && shown < OATH.length() && tick % 4 == 0)
                        ps.playSound(ps.getLocation(), Sound.ITEM_BOOK_PAGE_TURN, 0.25f, 1.6f);
                }
                tick += 2;
            }
        }.runTaskTimer(SkyDefender.inst, 0, 2));

        game.track(Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {

            teleported = true;

            // Une place pour chaque membre d'équipe, même déconnecté à cet instant : s'il revient avant le
            // départ, le décompte le ramène à sa position (et non dans le lobby, sur l'île)
            Map<UUID, Location> locs = new HashMap<>();

            for (UUID id : TeamIds.DEFENSEUR.getPlayers()) {
                Location l = map.defenderSpawn();
                locs.put(id, l);
                Player p = Bukkit.getPlayer(id);
                if (p != null) p.teleport(l);
            }

            // Attaquants : au sol, sur les points prévus par la carte ; sans ces points (autre carte, bordure
            // plus petite que la plus petite série), ils partent du ciel sur un cercle comme avant
            List<UUID> attackers = new ArrayList<>(TeamIds.ATTAQUANT.getPlayers());
            List<Location> ground = map.attackerSpawns(Borders.getRadius());
            if (!ground.isEmpty())
                locs.putAll(teleportOnGround(ground, map.center(), attackers));
            else
                locs.putAll(teleportOnCircle(map.center(), Math.max(8, Borders.getRadius() - 20), attackers));

            // Plus rien du lobby en main pendant l'attente (le kit est donné au départ, par GameManager#begin)
            for (UUID id : locs.keySet()) {
                Player p = Bukkit.getPlayer(id);
                if (p != null) clearInventory(p);
            }

            reveal(locs);
            freezeCountdown(game, locs);

        }, VEIL_TICKS));
    }

    private static void clearInventory(Player p) {
        p.closeInventory();
        p.setItemOnCursor(null);
        p.getInventory().clear();
    }

    /** Le noir se dissipe : chacun découvre sa position de départ, son camp et son objectif, sur un cercle de runes. */
    private static void reveal(Map<UUID, Location> locs) {
        for (Player ps : Bukkit.getOnlinePlayers()) {
            if (!locs.containsKey(ps.getUniqueId())) {
                ps.showTitle(RespawnScreen.veil(Component.empty(), 0, Component.empty(), 0, 100, 1200));
                continue;
            }
            boolean defender = TeamIds.DEFENSEUR.hasPlayer(ps.getUniqueId());
            TeamIds team = defender ? TeamIds.DEFENSEUR : TeamIds.ATTAQUANT;
            String role = defender ? "DÉFENSEUR" : "ATTAQUANT";
            ps.showTitle(RespawnScreen.veil(
                    Component.text(role, team.color).decorate(TextDecoration.BOLD), RespawnScreen.textWidth(role, true),
                    Component.text(defender ? "Protégez le drapeau du château" : "Prenez le château, volez le drapeau", PARCHMENT),
                    0, 200, 1300));
            ps.playSound(ps.getLocation(), Sound.BLOCK_BEACON_POWER_SELECT, 0.8f, defender ? 1.2f : 0.8f);
        }
        // Cercle de runes sous chaque position de départ (un seul pour les défenseurs, qui partagent la leur)
        List<Location> done = new ArrayList<>();
        for (Location start : locs.values()) {
            if (done.stream().anyMatch(d -> d.getWorld().equals(start.getWorld()) && d.distanceSquared(start) < 1)) continue;
            done.add(start);
            ItemDisplay circle = SpellFx.spawn(SafeSpot.ground(start, 0.04), "fx/portus_instantum", SpellFx.grounded(0.2f, 0.05f));
            circle.setViewRange(4f);
            SpellFx.animate(circle, SpellFx.grounded(2.2f, 2.2f, 0.05f, SpellFx.yaw(90)), 12);
            circles.add(circle);
        }
    }

    /**
     * Décompte de 5 secondes pendant lequel les joueurs sont maintenus à leur position de départ.
     * Les positions sont rangées par joueur (UUID) : quelqu'un qui se déconnecte et revient pendant le
     * décompte est ramené à sa place.
     */
    private static void freezeCountdown(GameManager game, Map<UUID, Location> locs) {
        game.track(new BukkitRunnable() {

            int tick = 0;
            int sec = 5;
            int total = 0;
            final int add = 4;

            private List<Player> present() {
                List<Player> online = new ArrayList<>();
                for (UUID id : locs.keySet()) {
                    Player p = Bukkit.getPlayer(id);
                    if (p != null) online.add(p);
                }
                return online;
            }

            @Override
            public void run() {

                for (Map.Entry<UUID, Location> entry : locs.entrySet()) {
                    Player p = Bukkit.getPlayer(entry.getKey());
                    Location loc = entry.getValue();
                    if (p == null) continue;
                    if (!p.getInventory().isEmpty()) clearInventory(p);   // revenu pendant le décompte

                    if (!loc.getWorld().equals(p.getWorld()) || loc.distance(p.getLocation()) > 0.01) {
                        Location newLoc = loc.clone();
                        newLoc.setYaw(p.getYaw());
                        newLoc.setPitch(p.getPitch());
                        p.teleport(newLoc);
                    }

                    // Spirale d'étincelles aux couleurs du camp, qui monte autour du joueur
                    boolean defender = TeamIds.DEFENSEUR.hasPlayer(entry.getKey());
                    Color color = defender ? Color.fromRGB(80, 160, 255) : Color.fromRGB(255, 90, 50);
                    for (int k = 0; k < 2; k++) {
                        double a = total * 0.35 + k * Math.PI;
                        double h = (total % 40) / 40.0 * 2.2;
                        loc.getWorld().spawnParticle(Particle.DUST, loc.clone().add(Math.cos(a) * 0.9, h, Math.sin(a) * 0.9),
                                1, 0, 0, 0, 0, new Particle.DustOptions(color, 1.3f));
                    }
                }
                total += add;

                if (tick >= 20 - add) {
                    Component c = sec > 0
                            ? Component.text(sec, GOLD).decorate(TextDecoration.BOLD)
                            : Component.text("Que le méfait commence !", GOLD).decorate(TextDecoration.BOLD);

                    Title t = Title.title(c, sec > 0 ? Component.text("Préparez vos baguettes", PARCHMENT) : Component.empty(),
                            Title.Times.times(Duration.ofMillis(100), Duration.ofMillis(900), Duration.ofMillis(300)));

                    float pitch = Math.clamp(2.0f - (sec / 10f), 0.5f, 2.0f);

                    for (Player p : present()) {
                        p.showTitle(t);
                        if (sec > 0)
                            GameSounds.play(p, "game.countdown_final", Sound.BLOCK_NOTE_BLOCK_BANJO, 1f, pitch);
                    }
                }

                tick += add;
                if (tick >= 20) {
                    tick = 0;
                    sec--;

                    if (sec < 0) {
                        cancel();

                        // Une équipe entière est partie pendant le lancement : la partie finirait aussitôt, ou n'aurait pas de sens
                        boolean noAttacker = TeamIds.ATTAQUANT.getOnlinePlayers().isEmpty();
                        if (!GameManager.playtest() && (noAttacker || TeamIds.DEFENSEUR.getOnlinePlayers().isEmpty())) {
                            fr.dravenleroi.skydefender.Msg.broadcast(fr.dravenleroi.skydefender.Msg.Tag.GAME,
                                    Component.text(noAttacker ? "Plus aucun attaquant en ligne." : "Plus aucun défenseur en ligne.",
                                            fr.dravenleroi.skydefender.Msg.BAD));
                            game.cancelCountdown();
                            return;
                        }

                        go(present());
                        abort(); // retire les plateformes : les attaquants tombent
                        game.begin();
                    }
                }
            }
        }.runTaskTimer(SkyDefender.inst, 30, 4));
    }

    /** Le départ : onde de feu sous chaque joueur, gerbe d'étincelles, éclairs au-dessus du château. */
    private static void go(List<Player> players) {
        for (Player p : players) {
            GameSounds.play(p, "game.go", Sound.BLOCK_BAMBOO_BREAK);
            Location feet = SafeSpot.ground(p.getLocation(), 0.05);
            ItemDisplay wave = SpellFx.spawn(feet, "fx/phenix_onde", SpellFx.grounded(0.5f, 0.1f));
            SpellFx.animate(wave, SpellFx.grounded(5f, 5f, 0.1f, SpellFx.yaw(45)), 10);
            SpellFx.shrinkAndRemove(wave, 4, 12);
            p.getWorld().spawnParticle(Particle.FIREWORK, p.getLocation().add(0, 1, 0), 60, 0.4, 0.8, 0.4, 0.18);
            p.getWorld().spawnParticle(Particle.END_ROD, p.getLocation().add(0, 1, 0), 30, 0.3, 0.8, 0.3, 0.1);
        }
        // Trois éclairs (sans dégâts) autour du donjon : le signal se voit depuis toute la carte
        Location castle = SkyDefender.map().defenderSpawn();
        for (int i = 0; i < 3; i++) {
            double a = i * Math.PI * 2 / 3;
            Location strike = castle.clone().add(Math.cos(a) * 14, 0, Math.sin(a) * 14);
            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> strike.getWorld().strikeLightningEffect(strike), 4L * i);
        }
    }

    /** Point de départ d'un attaquant qui commence en cours de partie : au sol, dans la bordure du moment, jamais sur l'île. */
    public static Location attackerPlace() {
        MapConfig map = SkyDefender.map();
        Location center = map.center(), at = null;
        List<Location> points = new ArrayList<>(map.attackerSpawns(Borders.getRadius()));
        Collections.shuffle(points);
        for (Location l : points) {
            if (!Borders.isInside(l, 10) || !SafeSpot.standable(l.getBlock())) continue;
            at = l;
            break;
        }
        if (at == null) {
            // Bordure plus petite que la plus petite série de points : un sol, d'un côté au hasard
            double a = Math.random() * 2 * Math.PI, r = Math.max(8, Borders.getRadius() - 20);
            at = Borders.safeGround(center.clone().add(Math.cos(a) * r, 0, Math.sin(a) * r));
            List<Location> all = map.attackerSpawns(map.mapRadius());
            if (map.isOnIsland(at) && !all.isEmpty()) at = all.get((int) (Math.random() * all.size()));
        }
        at = at.clone();
        at.setDirection(center.subtract(at).toVector().setY(0));
        at.setPitch(0);
        return at;
    }

    /** Répartit les attaquants sur les points d'apparition au sol, espacés le plus possible, tournés vers le centre. */
    private static Map<UUID, Location> teleportOnGround(List<Location> points, Location center, List<UUID> players) {
        Map<UUID, Location> locs = new HashMap<>();
        int n = points.size(), count = players.size();
        int offset = (int) (Math.random() * n);

        for (int i = 0; i < count; i++) {
            Location loc = points.get((offset + (int) ((long) i * n / count)) % n).clone();

            // La carte a pu changer depuis sa génération : on vérifie qu'on tient debout
            Block feet = loc.getBlock();
            boolean ok = feet.isPassable() && !feet.isLiquid() && feet.getRelative(BlockFace.UP).isPassable()
                    && feet.getRelative(BlockFace.DOWN).getType().isSolid();
            if (!ok)
                loc.setY(loc.getWorld().getHighestBlockYAt(loc.getBlockX(), loc.getBlockZ()) + 1);

            loc.setDirection(center.clone().subtract(loc).toVector().setY(0));
            loc.setPitch(0);

            UUID id = players.get(i);
            locs.put(id, loc);
            Player p = Bukkit.getPlayer(id);
            if (p != null) p.teleport(loc);
        }
        return locs;
    }

    private static Map<UUID, Location> teleportOnCircle(Location center, double radius, List<UUID> players) {
        int count = players.size();

        Map<UUID, Location> locs = new HashMap<>();

        for (int i = 0; i < count; i++) {
            double angle = (2 * Math.PI / count) * i;
            double x = Math.cos(angle) * radius;
            double z = Math.sin(angle) * radius;

            Location loc = center.clone().add(x, 0, z);
            UUID id = players.get(i);

            // Bordure plus petite que le bouclier : du ciel, il partirait dedans ; il part du sol, dessous
            boolean ground = false;
            if (Shield.covers(loc)) {
                Location under = Borders.safeGround(loc);
                ground = !Shield.covers(under);
                if (ground) loc = under;
            }

            Vector direction = center.clone().subtract(loc).toVector();
            if (ground) direction.setY(0);
            loc.setDirection(direction);
            loc.setPitch(0);

            Block feet = loc.getBlock();
            boolean free = feet.isPassable() && !feet.isLiquid()
                    && feet.getRelative(BlockFace.UP).isPassable()
                    && feet.getRelative(BlockFace.DOWN).isPassable();

            if (ground) {
                // un sol où se tenir : rien à poser
            } else if (free) {
                Block platform = feet.getRelative(BlockFace.DOWN);
                platform.setType(Material.TINTED_GLASS);
                platforms.add(platform);
            } else {
                // Relief ou construction à cette hauteur : pas de plateforme (elle remplacerait un bloc de la
                // carte), le joueur part du sommet de la colonne
                loc.setY(loc.getWorld().getHighestBlockYAt(loc.getBlockX(), loc.getBlockZ()) + 1);
            }

            locs.put(id, loc);
            Player p = Bukkit.getPlayer(id);
            if (p != null) p.teleport(loc);
        }

        return locs;
    }

    /**
     * Retire les plateformes et les cercles posés, et oublie la séquence en cours.
     * @return true si les joueurs avaient déjà été téléportés à leur position de départ
     */
    public static boolean abort() {
        boolean wasTeleported = teleported;

        for (Block b : platforms)
            if (b.getType() == Material.TINTED_GLASS)
                b.setType(Material.AIR);
        platforms.clear();

        for (ItemDisplay circle : circles) {
            if (!circle.isValid()) continue;
            if (SkyDefender.inst.isEnabled()) SpellFx.shrinkAndRemove(circle, 6, 1);
            else SpellFx.remove(circle);   // arrêt du plugin : plus de tâche possible
        }
        circles.clear();

        teleported = false;
        return wasTeleported;
    }
}
