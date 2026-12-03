package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.spells.system.SpellCooldowns;
import fr.dravenleroi.skydefender.game.spells.system.SpellDeck;
import fr.dravenleroi.skydefender.GameState;
import fr.dravenleroi.skydefender.MapTemplate;
import fr.dravenleroi.skydefender.SkyDefender;
import io.papermc.paper.datacomponent.item.ResolvableProfile;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.GameRules;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.WorldCreator;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.data.Directional;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Mannequin;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.event.player.PlayerChangedWorldEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.generator.ChunkGenerator;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.UUID;
import java.util.logging.Level;
import java.util.Random;
import java.util.Set;

/**
 * Camp d'entraînement : un petit monde à part, une cour de pierre flottant dans le vide (la « Salle sur
 * Demande »), où l'on essaie tous les sorts sur un mannequin à son effigie. On y entre par le Livre des sorts
 * du lobby, on en sort par la porte de la barre d'action (ou par le livre).
 *
 * Chaque joueur a sa propre cour, posée à {@link #SPACING} blocs des autres (hors de vue) : elle est remise à neuf
 * à chaque entrée. Le nombre de cours n'est pas limité.
 *
 * Là-bas : tous les sorts sont connus, toutes les recharges tombent à {@link #COOLDOWN_MS} ms, on ne porte
 * que la baguette, le livre et la porte. Rien n'y est jamais sauvegardé : le monde est reconstruit à chaque
 * démarrage du plugin. Quand une partie se lance, tout le monde est ramené au lobby.
 */
public final class Training implements Listener {

    public static final String WORLD_NAME = "sd_training";
    /** Recharge de tous les sorts au camp d'entraînement. */
    public static final long COOLDOWN_MS = 3000;

    private static final int FLOOR_Y = 100, RADIUS = 13;
    /** Écart entre deux cours, en blocs, et nombre de cours par rangée. */
    private static final int SPACING = 512, PER_ROW = 8;
    /** Marge remise à neuf autour de la cour, et distance au centre au-delà de laquelle on y est ramené. */
    private static final int MARGIN = 6, LEASH = 48;
    private static final double DUMMY_DISTANCE = 7, DUMMY_HEALTH = 40;
    /** Durée minimale du titre « Votre camp se génère… », en ticks. */
    private static final int TITLE_TICKS = 20;
    private static final int WAND_SLOT = 0, BOOK_SLOT = 4, DOOR_SLOT = 8;

    private static World world;
    private static final Map<UUID, Mannequin> dummies = new HashMap<>();
    /** Cour de chaque joueur (numéro), gardée jusqu'à l'arrêt du plugin. */
    private static final Map<UUID, Integer> camps = new HashMap<>();
    /** Joueurs dont la cour se prépare (double clic ignoré). */
    private static final Set<UUID> entering = new HashSet<>();

    /**
     * Monde vide avec un point d'apparition fixe. Sans lui, Minecraft cherche un sol dans 121 morceaux de vide à
     * chaque création du monde : le serveur restait bloqué 6 à 8 secondes.
     */
    private static final class CampGenerator extends ChunkGenerator {
        @Override
        public Location getFixedSpawnLocation(World world, Random random) {
            return new Location(world, 0.5, FLOOR_Y + 1, 0.5);
        }
    }

    // ── Monde ────────────────────────────────────────────────────────────────

    public static void init(SkyDefender plugin) {
        try {
            World existing = Bukkit.getWorld(WORLD_NAME);
            if (existing != null) {
                for (Player p : new ArrayList<>(existing.getPlayers())) p.teleport(Bukkit.getWorlds().getFirst().getSpawnLocation());
                Bukkit.unloadWorld(existing, false);
            }
            MapTemplate.deleteWorldFolders(WORLD_NAME);
            world = new WorldCreator(WORLD_NAME).environment(World.Environment.NORMAL)
                    .generator(new CampGenerator()).generateStructures(false)
                    .keepSpawnLoaded(net.kyori.adventure.util.TriState.FALSE).createWorld();
            if (world == null) return;
            world.setAutoSave(false);
            world.setGameRule(GameRules.SPAWN_MOBS, false);
            world.setGameRule(GameRules.ALLOW_ENTERING_NETHER_USING_PORTALS, false);
            world.setGameRule(GameRules.ADVANCE_TIME, false);
            world.setGameRule(GameRules.ADVANCE_WEATHER, false);
            world.setTime(13000);       // crépuscule : les lanternes et les sorts ressortent
            world.setStorm(false);
            camps.clear();
            entering.clear();
            Bukkit.getPluginManager().registerEvents(new Training(), plugin);
            Bukkit.getScheduler().runTaskTimer(plugin, Training::tick, 20L, 10L);
        } catch (RuntimeException | LinkageError e) {
            plugin.getLogger().log(Level.WARNING, "Camp d'entraînement indisponible", e);
            world = null;
        }
    }

    public static void shutdown() {
        dummies.values().forEach(d -> { if (d.isValid()) d.remove(); });
        dummies.clear();
        World w = world;
        world = null;
        camps.clear();
        entering.clear();
        if (w == null) return;
        for (Player p : new ArrayList<>(w.getPlayers())) {
            p.getInventory().clear();
            p.teleport(Bukkit.getWorlds().getFirst().getSpawnLocation());
        }
        Bukkit.unloadWorld(w, false);
    }

    private static int centerX(int camp) {
        return (camp % PER_ROW) * SPACING;
    }

    private static int centerZ(int camp) {
        return (camp / PER_ROW) * SPACING;
    }

    /** Bloc de la cour, en coordonnées relatives à son centre. */
    private static Block block(int camp, int x, int y, int z) {
        return world.getBlockAt(centerX(camp) + x, y, centerZ(camp) + z);
    }

    /** Vide la place de la cour : blocs et entités laissés par le passage précédent. */
    private static void clear(int camp) {
        int r = RADIUS + MARGIN;
        Location center = new Location(world, centerX(camp) + 0.5, FLOOR_Y, centerZ(camp) + 0.5);
        for (Entity e : world.getNearbyEntities(center, r, 32, r))
            if (!(e instanceof Player)) e.remove();
        for (int x = -r; x <= r; x++)
            for (int z = -r; z <= r; z++)
                for (int y = FLOOR_Y - 20; y <= FLOOR_Y + 20; y++) {
                    Block b = block(camp, x, y, z);
                    if (!b.getType().isAir()) b.setType(Material.AIR, false);
                }
    }

    private static void set(int camp, int x, int y, int z, Material m) {
        block(camp, x, y, z).setType(m, false);
    }

    /** Cour circulaire flottante : dallage à motif, cercle de runes lumineux, muret, huit piliers à lanternes. */
    private static void build(int camp) {
        for (int x = -RADIUS; x <= RADIUS; x++) {
            for (int z = -RADIUS; z <= RADIUS; z++) {
                double d = Math.sqrt(x * x + z * z);
                if (d > RADIUS + 0.5) continue;

                // Dessous : roche qui s'amincit vers le centre, comme une île arrachée au sol
                int depth = (int) Math.round((RADIUS - d) * 0.9) + 1;
                for (int k = 1; k <= depth; k++)
                    set(camp, x, FLOOR_Y - k, z, k > depth - 1 && (x + z) % 3 == 0 ? Material.COBBLED_DEEPSLATE : Material.DEEPSLATE);

                Material floor;
                if (d > RADIUS - 1.5) floor = Material.POLISHED_DEEPSLATE;
                else if (Math.abs(d - 9) < 0.6) floor = Material.SEA_LANTERN;                 // grand cercle de runes
                else if (Math.abs(d - 4) < 0.6) floor = Material.LIGHT_BLUE_STAINED_GLASS;    // petit cercle
                else if (x == 0 || z == 0 || Math.abs(x) == Math.abs(z)) floor = Material.POLISHED_ANDESITE;
                else floor = (x + z) % 2 == 0 ? Material.STONE_BRICKS : Material.CRACKED_STONE_BRICKS;
                set(camp, x, FLOOR_Y, z, floor);
                if (floor == Material.LIGHT_BLUE_STAINED_GLASS) set(camp, x, FLOOR_Y - 1, z, Material.SEA_LANTERN);

                if (d > RADIUS - 0.5) set(camp, x, FLOOR_Y + 1, z, Material.STONE_BRICK_WALL);       // muret
            }
        }
        // Huit piliers, lanterne d'âme au sommet, bannière sur ceux des axes
        for (int i = 0; i < 8; i++) {
            double a = i * Math.PI / 4;
            int x = (int) Math.round(Math.cos(a) * (RADIUS - 0.5)), z = (int) Math.round(Math.sin(a) * (RADIUS - 0.5));
            for (int y = 1; y <= 5; y++) set(camp, x, FLOOR_Y + y, z, y == 5 ? Material.CHISELED_STONE_BRICKS : Material.STONE_BRICKS);
            set(camp, x, FLOOR_Y + 6, z, Material.SOUL_LANTERN);
            if (i % 2 == 0) {
                BlockFace inward = i == 0 ? BlockFace.WEST : i == 2 ? BlockFace.NORTH : i == 4 ? BlockFace.EAST : BlockFace.SOUTH;
                int bx = x + inward.getModX(), bz = z + inward.getModZ();
                Material banner = i % 4 == 0 ? Material.RED_WALL_BANNER : Material.BLUE_WALL_BANNER;
                block(camp, bx, FLOOR_Y + 4, bz).setType(banner, false);
                if (block(camp, bx, FLOOR_Y + 4, bz).getBlockData() instanceof Directional dir) {
                    dir.setFacing(inward);
                    block(camp, bx, FLOOR_Y + 4, bz).setBlockData(dir, false);
                }
            }
        }
        set(camp, 0, FLOOR_Y, 0, Material.LODESTONE);
    }

    private static Location spawn(int camp) {
        return new Location(world, centerX(camp) + 0.5, FLOOR_Y + 1, centerZ(camp) - 5.5, 0, 0);
    }

    // ── Entrée / sortie ──────────────────────────────────────────────────────

    public static boolean isAvailable() {
        return world != null;
    }

    public static boolean isIn(Player p) {
        return world != null && p != null && p.getWorld().equals(world);
    }

    public static void enter(Player p) {
        if (world == null) {
            fr.dravenleroi.skydefender.Msg.error(p, "Le camp d'entraînement est indisponible.");
            return;
        }
        if (!SkyDefender.game().is(GameState.WAITING)) {
            fr.dravenleroi.skydefender.Msg.error(p, "Le camp d'entraînement est fermé pendant une partie.");
            return;
        }
        if (isIn(p) || !entering.add(p.getUniqueId())) return;

        // Les morceaux de la cour se préparent en arrière-plan : le serveur ne se fige pas
        boolean first = !camps.containsKey(p.getUniqueId());
        int camp = camps.computeIfAbsent(p.getUniqueId(), id -> camps.size());
        p.closeInventory();
        if (first) p.showTitle(Title.title(
                Component.text("Camp d'entraînement", fr.dravenleroi.skydefender.Msg.GOLD),
                fr.dravenleroi.skydefender.Msg.text("Votre camp se génère…"),
                Title.Times.times(Duration.ZERO, Duration.ofSeconds(10), Duration.ofMillis(300))));
        int shownAt = Bukkit.getCurrentTick();
        int r = RADIUS + MARGIN;
        World w = world;
        w.getChunksAtAsync((centerX(camp) - r) >> 4, (centerZ(camp) - r) >> 4,
                (centerX(camp) + r) >> 4, (centerZ(camp) + r) >> 4, true, () -> {
                    if (world != w) return;   // plugin arrêté entre-temps
                    // Première entrée : le titre reste lisible au moins une seconde, même si la cour est vite prête
                    long wait = first ? TITLE_TICKS - (Bukkit.getCurrentTick() - shownAt) : 0;
                    if (wait > 0) Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> arrive(p, camp, first), wait);
                    else arrive(p, camp, first);
                });
    }

    private static void arrive(Player p, int camp, boolean first) {
        entering.remove(p.getUniqueId());
        // Une partie se lance : son propre titre remplace celui du camp, on n'y touche pas
        if (world == null || !p.isOnline() || isIn(p) || !SkyDefender.game().is(GameState.WAITING)) return;
        if (first) p.clearTitle();
        welcome(p, camp);
    }

    /** La cour est prête : remise à neuf, puis le joueur y arrive. */
    private static void welcome(Player p, int camp) {
        clear(camp);
        build(camp);
        if (EditMode.isEditing(p)) EditMode.exit(p);

        p.closeInventory();
        p.setGameMode(GameMode.SURVIVAL);
        p.teleport(spawn(camp));
        kit(p);
        p.playSound(p.getLocation(), Sound.BLOCK_ENCHANTMENT_TABLE_USE, 1f, 0.8f);
        fr.dravenleroi.skydefender.Msg.announce(p, fr.dravenleroi.skydefender.Msg.Tag.TRAINING,
                Component.text("Bienvenue au camp d'entraînement", fr.dravenleroi.skydefender.Msg.GOLD)
                        .decorate(net.kyori.adventure.text.format.TextDecoration.BOLD),
                fr.dravenleroi.skydefender.Msg.text("Tous les sorts sont connus, recharge de ")
                        .append(fr.dravenleroi.skydefender.Msg.hl("3 s"))
                        .append(fr.dravenleroi.skydefender.Msg.text(" : jetez la baguette "))
                        .append(fr.dravenleroi.skydefender.Msg.hl("(Q)"))
                        .append(fr.dravenleroi.skydefender.Msg.text(" pour en changer.")),
                fr.dravenleroi.skydefender.Msg.text("Entraînez-vous sur votre mannequin ; la ")
                        .append(fr.dravenleroi.skydefender.Msg.hl("porte"))
                        .append(fr.dravenleroi.skydefender.Msg.text(" (dernière case) ramène au lobby.")));
    }

    private static void kit(Player p) {
        p.getInventory().clear();
        p.getInventory().setItem(WAND_SLOT, new Wand().get());
        p.getInventory().setItem(BOOK_SLOT, LobbyItems.bookItem());
        p.getInventory().setItem(DOOR_SLOT, LobbyItems.doorItem());
        p.getInventory().setHeldItemSlot(WAND_SLOT);
    }

    /** Ramène le joueur au lobby, avec ses objets du lobby. */
    public static void leave(Player p) {
        removeDummy(p.getUniqueId());
        SpellCooldowns.clear(p);
        if (!isIn(p)) return;
        p.closeInventory();
        Spawn.setupLobbyPlayer(p);
        p.playSound(p.getLocation(), Sound.BLOCK_WOODEN_DOOR_CLOSE, 1f, 0.9f);
    }

    /** Une partie se lance : tout le monde revient au lobby. */
    public static void exitAll() {
        if (world == null) return;
        for (Player p : new ArrayList<>(world.getPlayers())) {
            fr.dravenleroi.skydefender.Msg.send(p, fr.dravenleroi.skydefender.Msg.Tag.TRAINING,
                    "Une partie se lance : retour au lobby.");
            leave(p);
        }
    }

    // ── Mannequins ───────────────────────────────────────────────────────────

    private static void removeDummy(UUID owner) {
        Mannequin d = dummies.remove(owner);
        if (d != null && d.isValid()) d.remove();
    }

    private static Mannequin spawnDummy(Player owner, int camp) {
        // Au fond de la cour, face à l'arrivée
        Location at = new Location(world, centerX(camp) + 0.5, FLOOR_Y + 1, centerZ(camp) + 0.5 + DUMMY_DISTANCE);
        at.setDirection(spawn(camp).toVector().subtract(at.toVector()).setY(0));
        return world.spawn(at, Mannequin.class, m -> {
            m.setProfile(ResolvableProfile.resolvableProfile(owner.getPlayerProfile()));
            m.setPersistent(false);
            m.setImmovable(false);
            m.setDescription(Component.text("Mannequin d'entraînement", NamedTextColor.GRAY));
            m.customName(Component.text("Mannequin de " + owner.getName(), TextColor.color(255, 220, 100)));
            m.setCustomNameVisible(true);
            AttributeInstance max = m.getAttribute(Attribute.MAX_HEALTH);
            if (max != null) max.setBaseValue(DUMMY_HEALTH);
            m.setHealth(DUMMY_HEALTH);
        });
    }

    private static void tick() {
        if (world == null) return;
        for (Player p : world.getPlayers()) {
            Integer camp = camps.get(p.getUniqueId());
            if (camp == null) continue;   // administrateur venu par commande : pas de cour à lui
            // Tombé de la cour, ou éloigné d'elle : retour à l'arrivée
            Location l = p.getLocation();
            boolean away = Math.abs(l.getX() - centerX(camp)) > LEASH || Math.abs(l.getZ() - centerZ(camp)) > LEASH;
            if (l.getY() < FLOOR_Y - 12 || (away && p.getGameMode() == GameMode.SURVIVAL)) {
                p.setFallDistance(0);
                p.teleport(spawn(camp));
            }
            // Barre d'action du camp : baguette, livre, porte
            if (p.getGameMode() == GameMode.SURVIVAL && LobbyItems.idOf(p.getInventory().getItem(DOOR_SLOT)) == null) kit(p);
            p.setFoodLevel(20);

            Mannequin d = dummies.get(p.getUniqueId());
            if (d == null || !d.isValid() || d.isDead() || d.getLocation().getY() < FLOOR_Y - 12) {
                if (d != null && d.isValid()) d.remove();
                d = spawnDummy(p, camp);
                dummies.put(p.getUniqueId(), d);
                world.spawnParticle(Particle.POOF, d.getLocation().add(0, 1, 0), 15, 0.3, 0.6, 0.3, 0.02);
            } else {
                // Il se soigne tout seul, et affiche sa vie
                AttributeInstance max = d.getAttribute(Attribute.MAX_HEALTH);
                double top = max == null ? DUMMY_HEALTH : max.getValue();
                d.setHealth(Math.min(top, d.getHealth() + 1));
                d.customName(Component.text("Mannequin de " + p.getName() + "  ", TextColor.color(255, 220, 100))
                        .append(Component.text(String.format(java.util.Locale.FRANCE, "%.0f ❤", Math.ceil(d.getHealth() / 2)),
                                TextColor.color(255, 120, 120))));
            }
        }
        // Mannequins dont le propriétaire est parti
        dummies.entrySet().removeIf(e -> {
            Player owner = Bukkit.getPlayer(e.getKey());
            if (owner != null && isIn(owner)) return false;
            if (e.getValue().isValid()) e.getValue().remove();
            return true;
        });
    }

    // ── Évènements ───────────────────────────────────────────────────────────

    /** Un mannequin ne laisse rien tomber. */
    @EventHandler
    public void onDummyDeath(EntityDeathEvent e) {
        if (!(e.getEntity() instanceof Mannequin) || world == null || !e.getEntity().getWorld().equals(world)) return;
        e.getDrops().clear();
        e.setDroppedExp(0);
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        entering.remove(e.getPlayer().getUniqueId());
        removeDummy(e.getPlayer().getUniqueId());
        if (!isIn(e.getPlayer())) return;
        e.getPlayer().getInventory().clear();
        SpellDeck.clear(e.getPlayer());
    }

    @EventHandler
    public void onWorldChange(PlayerChangedWorldEvent e) {
        if (world != null && e.getFrom().equals(world)) {
            removeDummy(e.getPlayer().getUniqueId());
            SpellCooldowns.clear(e.getPlayer());
            SpellDeck.clear(e.getPlayer());   // les sorts du camp ne restent pas dans ses cases
        }
    }
}
