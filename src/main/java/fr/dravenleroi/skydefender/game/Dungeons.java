package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.MapConfig;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.dungeons.GuardSkins;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import com.destroystokyo.paper.event.entity.EntityAddToWorldEvent;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.ShadowColor;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.BlockState;
import org.bukkit.block.data.Waterlogged;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Entity;
import org.bukkit.entity.EntityType;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Player;
import org.bukkit.entity.Zombie;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockExplodeEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.entity.CreatureSpawnEvent;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.inventory.InventoryMoveItemEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.EntityEquipment;
import org.bukkit.inventory.ItemStack;
import org.bukkit.loot.LootTable;
import org.bukkit.loot.Lootable;
import org.bukkit.plugin.Plugin;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Donjons : les coffres des structures dangereuses sont scellés. En approchant (ou en touchant le coffre), des gardiens
 * surgissent, en une vague ; le coffre ne s'ouvre qu'une fois le dernier tombé. Les coffres proches les uns des autres
 * forment une seule salle. Les gardiens n'apparaissent que dans l'espace relié au coffre : on peut toujours les
 * atteindre. Les générateurs de monstres de la carte sont retirés au départ, et les loots de tous les donjons sont mis
 * au niveau de ceux de la Chambre des Secrets. Le chef d'une salle a sa barre de vie (police skydefender:boss du pack).
 * Réglages : section « dungeons » de config.yml.
 */
public final class Dungeons implements Listener {

    /** Marque des gardiens : leurs dégâts ne sont pas ceux des monstres ordinaires. */
    public static final String TAG = "skydefender_gardien";

    private static final TextColor SEAL = TextColor.color(0xC084FC);
    /** Distance à laquelle deux coffres sont dans la même salle, et à laquelle on réveille les gardiens. */
    private static final double SAME_ROOM = 9, WAKE = 10;
    /** Les gardiens apparaissent jusqu'à REACH blocs du coffre et, si la salle le permet, à AWAY blocs ou plus des joueurs. */
    private static final double REACH = 14, AWAY = 7;
    /** Gardiens au plus dans une salle. */
    private static final int MAX_WAVE = 10;
    /** Raretés des coffres, du niveau 0 au niveau 3 ; donjon dont les loots servent de référence. */
    private static final List<String> TIERS = List.of("commun", "moyen", "rare", "tres_rare");
    private static final String MAIN = "chambre_des_secrets";
    /** Vie du chef par rapport à un gardien de sa salle ; distance à laquelle on voit sa barre de vie. */
    private static final double CHIEF_HEALTH = 1.9, BAR_RANGE = 28;
    /** L'espace d'une salle n'est reparcouru que toutes les LOOK_MS ; réveil raté (coffre muré) : on attend RETRY_MS. */
    private static final long LOOK_MS = 3_000, RETRY_MS = 5_000;
    private static final Key BAR_FONT = Key.key("skydefender", "boss");
    private static final int BAR_STEPS = 60;

    /** Monstres de chaque structure. Les structures absentes (village, gare, cabanes) gardent leurs coffres libres. */
    private static final Map<String, EntityType[]> GUARDS = Map.ofEntries(
            Map.entry("chambre_des_secrets", new EntityType[]{EntityType.SKELETON, EntityType.ZOMBIE, EntityType.CAVE_SPIDER}),
            Map.entry("repaire_d_aragog", new EntityType[]{EntityType.SPIDER, EntityType.CAVE_SPIDER}),
            Map.entry("cimetiere", new EntityType[]{EntityType.ZOMBIE, EntityType.SKELETON, EntityType.HUSK}),
            Map.entry("maison_des_gaunt", new EntityType[]{EntityType.ZOMBIE, EntityType.VINDICATOR}),
            Map.entry("mine_des_gobelins", new EntityType[]{EntityType.VINDICATOR, EntityType.PILLAGER, EntityType.ZOMBIE}),
            Map.entry("cabane_hurlante", new EntityType[]{EntityType.STRAY, EntityType.HUSK}),
            Map.entry("saule_cogneur", new EntityType[]{EntityType.SPIDER, EntityType.ZOMBIE}),
            Map.entry("clairiere_des_centaures", new EntityType[]{EntityType.BOGGED, EntityType.SKELETON}),
            Map.entry("cabanes_sur_pilotis", new EntityType[]{EntityType.DROWNED, EntityType.BOGGED}),
            Map.entry("tombeau_blanc", new EntityType[]{EntityType.SKELETON, EntityType.HUSK}),
            Map.entry("epave_de_durmstrang", new EntityType[]{EntityType.DROWNED}),
            Map.entry("village_des_etres_de_l_eau", new EntityType[]{EntityType.DROWNED, EntityType.GUARDIAN}),
            Map.entry("grotte_inondee", new EntityType[]{EntityType.DROWNED}));

    /** Espace relié à un coffre, valable jusqu'à cet instant. */
    private record Look(long until, Set<Block> space) {}

    /** Coffre gardé : niveau 0 commun, 1 moyen, 2 rare, 3 très rare. */
    private static final class Room {
        final String structure;
        final List<Block> chests = new ArrayList<>();
        final Set<UUID> alive = new HashSet<>();
        /** Gardiens introuvables depuis combien de secondes (morceau de carte déchargé, tombé dans le vide…). */
        final Map<UUID, Integer> missing = new HashMap<>();
        /** Dernière position connue de chaque gardien. */
        final Map<UUID, Location> seen = new HashMap<>();
        /** Derniers parcours autour de ses coffres, tant que des joueurs sont à côté et qu'elle dort. */
        final Map<Block, Look> looks = new HashMap<>();
        /** Pas de nouvel essai de réveil avant cet instant (ms). */
        long retryAt;
        int tier, wavesLeft, perWave;
        boolean awake, cleared;
        /** Chef de la salle, sa barre de vie et ceux qui la voient. */
        UUID chief;
        BossBar bar;
        final Set<UUID> viewers = new HashSet<>();

        Room(String structure) {
            this.structure = structure;
        }

        boolean near(Block b) {
            for (Block c : chests)
                if (c.getWorld().equals(b.getWorld()) && c.getLocation().distanceSquared(b.getLocation()) <= SAME_ROOM * SAME_ROOM)
                    return true;
            return false;
        }
    }

    private static final List<Room> rooms = new ArrayList<>();
    private static final Map<Block, Room> byChest = new HashMap<>();
    private static final Map<UUID, Room> byGuard = new HashMap<>();

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    private static boolean enabled() {
        return cfg().getBoolean("dungeons.enabled");
    }

    /** Dégâts des gardiens (1 = ceux de Minecraft). */
    public static double damage() {
        return Math.max(0, cfg().getDouble("dungeons.damage"));
    }

    public static boolean isGuard(Entity e) {
        return e != null && e.getScoreboardTags().contains(TAG);
    }

    /** Vrai si le donjon suit encore ce gardien, même parti avec un morceau de carte déchargé. */
    public static boolean tracked(UUID id) {
        return byGuard.containsKey(id);
    }

    public static void init(Plugin plugin) {
        Bukkit.getScheduler().runTaskTimer(plugin, Dungeons::tick, 20L, 20L);
        Bukkit.getScheduler().runTaskTimer(plugin, () -> rooms.forEach(Dungeons::updateBar), 20L, 2L);
        GuardSkins.init(plugin);   // modèles 3D des gardiens, compétences des chefs
    }

    // ── Cycle de vie ─────────────────────────────────────────────────────────

    /** Début de partie : salles gardées, loots égalisés, générateurs retirés. */
    public static void begin() {
        reset();
        if (!enabled()) return;
        for (Map.Entry<MapConfig.LootChest, Integer> entry : tiers().entrySet()) {
            MapConfig.LootChest c = entry.getKey();
            int tier = entry.getValue();
            upgrade(c, tier);
            Block b = c.location().getBlock();
            List<Room> close = rooms.stream().filter(r -> r.structure.equals(c.structure()) && r.near(b)).toList();
            Room room = close.isEmpty() ? new Room(c.structure()) : close.getFirst();
            if (close.isEmpty()) rooms.add(room);
            // Proche de plusieurs salles, ce coffre les réunit : il n'y en a plus qu'une
            for (Room other : close) {
                if (other == room) continue;
                room.chests.addAll(other.chests);
                room.tier = Math.max(room.tier, other.tier);
                other.chests.forEach(chest -> byChest.put(chest, room));
                rooms.remove(other);
            }
            room.chests.add(b);
            room.tier = Math.max(room.tier, tier);
            byChest.put(b, room);
        }
        double factor = Math.max(0, cfg().getDouble("dungeons.guards"));
        for (Room r : rooms) {
            int base = new int[]{2, 4, 5, 7}[r.tier] + r.chests.size() - 1;
            r.perWave = (int) Math.max(1, Math.round(Math.min(MAX_WAVE, base) * factor));
            r.wavesLeft = 1;
        }
        SkyDefender.map().spawners().forEach(Dungeons::removeSpawner);
        SkyDefender.inst.getLogger().info("Donjons : " + rooms.size() + " salles gardées, " + byChest.size() + " coffres scellés.");
    }

    /** Fin de partie, arrêt : plus de gardiens ni de coffre scellé. */
    public static void reset() {
        for (UUID id : byGuard.keySet()) {
            Entity e = Bukkit.getEntity(id);
            if (e != null) e.remove();
        }
        GuardSkins.clear();
        rooms.forEach(Dungeons::hideBar);
        rooms.clear();
        byChest.clear();
        byGuard.clear();
    }

    // ── Loots et générateurs ─────────────────────────────────────────────────

    /**
     * Tous les donjons valent la Chambre des Secrets : même proportion de coffres moyens, rares et très rares.
     * Dans chaque structure, les coffres gardent leur ordre : les meilleurs de la carte restent les meilleurs.
     */
    private static Map<MapConfig.LootChest, Integer> tiers() {
        Map<String, List<MapConfig.LootChest>> byStructure = new LinkedHashMap<>();
        for (MapConfig.LootChest c : SkyDefender.map().lootChests())
            if (GUARDS.containsKey(c.structure()))
                byStructure.computeIfAbsent(c.structure(), k -> new ArrayList<>()).add(c);
        List<Integer> model = byStructure.getOrDefault(MAIN, List.of()).stream()
                .map(Dungeons::mapTier).sorted(Comparator.reverseOrder()).toList();
        Map<MapConfig.LootChest, Integer> out = new LinkedHashMap<>();
        byStructure.forEach((structure, list) -> {
            List<MapConfig.LootChest> sorted = new ArrayList<>(list);
            sorted.sort(Comparator.comparing(Dungeons::mapTier).reversed());
            for (int i = 0; i < sorted.size(); i++) {
                MapConfig.LootChest c = sorted.get(i);
                int tier = mapTier(c);
                if (!structure.equals(MAIN) && !model.isEmpty())
                    tier = Math.max(tier, model.get(i * model.size() / sorted.size()));
                out.put(c, tier);
            }
        });
        return out;
    }

    private static int mapTier(MapConfig.LootChest c) {
        return Math.max(0, TIERS.indexOf(c.rarity()));
    }

    /** Remplace la table de loot d'un coffre pas encore ouvert (le loot n'est tiré qu'à l'ouverture). */
    private static void upgrade(MapConfig.LootChest c, int tier) {
        if (tier == mapTier(c)) return;
        LootTable table = Bukkit.getLootTable(new NamespacedKey("skydefender", "chests/" + TIERS.get(tier)));
        if (table == null) {
            SkyDefender.inst.getLogger().warning("Table de loot absente : skydefender:chests/" + TIERS.get(tier));
            return;
        }
        Location l = c.location();
        later(l, () -> {
            BlockState state = l.getBlock().getState();
            if (!(state instanceof Lootable lootable) || lootable.getLootTable() == null) return;
            lootable.setLootTable(table);
            state.update(true, false);
        });
    }

    /** Les donjons n'ont pas de générateur : seuls les gardiens les défendent. */
    private static void removeSpawner(Location l) {
        later(l, () -> {
            if (l.getBlock().getType() == Material.SPAWNER) l.getBlock().setType(Material.AIR, false);
        });
    }

    private static void later(Location l, Runnable action) {
        l.getWorld().getChunkAtAsync(l).thenAccept(chunk -> Bukkit.getScheduler().runTask(SkyDefender.inst, action));
    }

    // ── Gardiens ─────────────────────────────────────────────────────────────

    private static boolean fighter(Player p) {
        return (p.getGameMode() == GameMode.SURVIVAL || p.getGameMode() == GameMode.ADVENTURE) && !p.isDead()
                && !SkyDefender.game().isOut(p);
    }

    private static void tick() {
        if (rooms.isEmpty()) return;
        if (!SkyDefender.game().isPlaying()) {
            reset();
            return;
        }
        long now = System.currentTimeMillis();
        for (Room r : rooms) {
            if (r.cleared) continue;
            if (r.awake) {
                follow(r);
                continue;
            }
            if (now < r.retryAt) continue;
            for (Block chest : r.chests) {
                if (!loaded(chest)) continue;
                List<Player> close = chest.getWorld().getNearbyPlayers(center(chest), WAKE).stream()
                        .filter(Dungeons::fighter).toList();
                if (close.isEmpty()) {
                    r.looks.remove(chest);
                    continue;
                }
                // Parcours gardé quelques secondes : un joueur qui entre dans cet espace est vu aussitôt
                Look look = r.looks.get(chest);
                if (look == null || now >= look.until()) r.looks.put(chest, look = new Look(now + LOOK_MS, space(chest, WAKE)));
                Set<Block> space = look.space();
                if (close.stream().anyMatch(p -> space.contains(p.getLocation().getBlock())
                        || space.contains(p.getEyeLocation().getBlock()))) {
                    wake(r);
                    break;
                }
            }
        }
    }

    private static void wake(Room r) {
        if (r.awake || r.cleared || System.currentTimeMillis() < r.retryAt) return;
        r.awake = true;
        r.looks.clear();
        wave(r);
    }

    private static void wave(Room r) {
        r.wavesLeft--;
        // Un coffre muré (cachette sous un plancher, niche dans la roche) n'a pas de place : les autres prennent ses gardiens
        List<List<Block>> spots = r.chests.stream().filter(Dungeons::loaded).map(Dungeons::spots).filter(s -> !s.isEmpty()).toList();
        for (int i = 0; i < r.perWave && !spots.isEmpty(); i++) {
            // Salle rare ou très rare : un chef, le premier gardien
            spawn(r, spots.get(i % spots.size()), i == 0 && r.wavesLeft == 0 && r.tier >= 2);
        }
        if (r.alive.isEmpty()) {
            // Aucune place (coffre muré par un joueur) : le sceau tient, on réessaiera
            r.wavesLeft++;
            r.awake = false;
            r.retryAt = System.currentTimeMillis() + RETRY_MS;
            tell(r, RESISTS);
            return;
        }
        Block chest = r.chests.getFirst();
        chest.getWorld().playSound(center(chest), Sound.ENTITY_EVOKER_PREPARE_SUMMON, 1.2f, 0.7f);
        tell(r, "Les gardiens du coffre se réveillent…");
    }

    /** Où faire apparaître les gardiens d'un coffre : loin des joueurs, ou au plus loin qu'une petite salle le permet. */
    private static List<Block> spots(Block chest) {
        List<Block> all = space(chest, REACH).stream().filter(Dungeons::stand).toList();
        // Coffre au sec : ses gardiens aussi, s'il y a la place. Dans l'eau, ils ne rejoindraient pas les joueurs
        if (!wet(chest) && !wet(chest.getRelative(BlockFace.UP))) {
            List<Block> land = all.stream().filter(b -> !wet(b)).toList();
            if (land.size() >= 4) all = land;
        }
        List<Player> players = chest.getWorld().getNearbyPlayers(center(chest), REACH + AWAY).stream()
                .filter(Dungeons::fighter).toList();
        if (players.isEmpty() || all.isEmpty()) return all;
        Map<Block, Double> distance = new HashMap<>();
        for (Block b : all)
            distance.put(b, players.stream().mapToDouble(p -> p.getLocation().distance(center(b))).min().orElse(AWAY));
        List<Block> away = all.stream().filter(b -> distance.get(b) >= AWAY).toList();
        if (away.size() >= 4) return away;
        List<Block> sorted = new ArrayList<>(all);
        sorted.sort(Comparator.comparing((Block b) -> distance.get(b)).reversed());
        return sorted.subList(0, Math.max(1, sorted.size() / 4));
    }

    private static void spawn(Room r, List<Block> spots, boolean chief) {
        if (spots.isEmpty()) return;
        Block at = spots.get(ThreadLocalRandom.current().nextInt(spots.size()));

        EntityType[] kinds = GUARDS.get(r.structure);
        EntityType kind = kinds[ThreadLocalRandom.current().nextInt(kinds.length)];
        if (chief) kind = GuardSkins.chiefType(r.structure, kind);
        if (kind == EntityType.GUARDIAN && !wet(at)) kind = EntityType.DROWNED;
        EntityType look = kind;   // son modèle 3D
        // De jour, un noyé n'attaque que ce qui est dans l'eau : au sec, c'est un zombie qui prend son apparence
        if (kind == EntityType.DROWNED && !wet(at)) kind = EntityType.ZOMBIE;
        Entity e = at.getWorld().spawnEntity(at.getLocation().add(0.5, 0.05, 0.5), kind, CreatureSpawnEvent.SpawnReason.CUSTOM);
        if (!(e instanceof Mob m)) {
            e.remove();
            return;
        }
        m.addScoreboardTag(TAG);
        m.setRemoveWhenFarAway(false);
        m.setCanPickupItems(false);
        if (m instanceof Zombie z) z.setAdult();
        Entity mount = m.getVehicle();
        if (mount != null) {
            m.leaveVehicle();
            mount.remove();
        }
        m.getPassengers().forEach(Entity::remove);

        AttributeInstance health = m.getAttribute(Attribute.MAX_HEALTH);
        if (health != null) {
            double f = Math.max(0.1, cfg().getDouble("dungeons.health")) * (1 + 0.25 * r.tier) * (chief ? CHIEF_HEALTH : 1);
            health.setBaseValue(health.getBaseValue() * f);
            m.setHealth(health.getValue());
        }
        AttributeInstance range = m.getAttribute(Attribute.FOLLOW_RANGE);
        if (range != null) range.setBaseValue(32);
        equip(m, r.tier, chief);
        if (chief) {
            m.customName(Component.text("Gardien du trésor", SEAL));
            m.setCustomNameVisible(true);
            r.chief = m.getUniqueId();
        }
        GuardSkins.dress(m, r.structure, look, chief);

        at.getWorld().getNearbyPlayers(center(at), 28).stream()
                .filter(p -> fighter(p) && !fr.dravenleroi.skydefender.game.relics.Relics.isCloaked(p)).findAny().ifPresent(m::setTarget);
        at.getWorld().spawnParticle(Particle.DUST, center(at), 20, 0.3, 0.7, 0.3, 0,
                new Particle.DustOptions(Color.fromRGB(150, 70, 220), 1.4f));
        r.alive.add(m.getUniqueId());
        r.seen.put(m.getUniqueId(), m.getLocation());
        byGuard.put(m.getUniqueId(), r);
    }

    /** Armure selon le niveau de la salle (au moins un casque : sinon les morts-vivants brûlent au soleil). */
    private static void equip(Mob m, int tier, boolean chief) {
        EntityEquipment eq = m.getEquipment();
        if (eq == null) return;
        String set = chief ? "DIAMOND" : tier >= 2 ? "IRON" : tier == 1 ? "CHAINMAIL" : "LEATHER";
        eq.setHelmet(new ItemStack(Material.valueOf(set + "_HELMET")));
        if (tier >= 1) eq.setChestplate(new ItemStack(Material.valueOf(set + "_CHESTPLATE")));
        if (tier >= 2) {
            eq.setLeggings(new ItemStack(Material.valueOf(set + "_LEGGINGS")));
            eq.setBoots(new ItemStack(Material.valueOf(set + "_BOOTS")));
        }
        // Les zombies sont armés ; squelettes, vindicateurs et pillards gardent leur arme
        if (m instanceof Zombie) eq.setItemInMainHand(new ItemStack(tier >= 2 ? Material.IRON_SWORD : Material.STONE_SWORD));
        eq.setHelmetDropChance(0);
        eq.setChestplateDropChance(0);
        eq.setLeggingsDropChance(0);
        eq.setBootsDropChance(0);
        eq.setItemInMainHandDropChance(0);
        eq.setItemInOffHandDropChance(0);
    }

    /** Suit les gardiens réveillés : ramène ceux qui s'égarent, oublie ceux qui ont disparu pour de bon. */
    private static void follow(Room r) {
        Block home = r.chests.getFirst();
        if (!loaded(home)) return;
        for (Iterator<UUID> it = r.alive.iterator(); it.hasNext(); ) {
            UUID id = it.next();
            Entity e = Bukkit.getEntity(id);
            if (e == null || e.isDead()) {
                // Parti avec un morceau de carte déchargé : il existe toujours, et reviendra avec lui
                if (unloaded(r.seen.get(id))) continue;
                // Son morceau de carte se charge peut-être encore : on lui laisse le temps de revenir
                if (r.missing.merge(id, 1, Integer::sum) < 15) continue;
                it.remove();
                r.seen.remove(id);
                byGuard.remove(id);
                continue;
            }
            r.missing.remove(id);
            r.seen.put(id, e.getLocation());
            if (!e.getWorld().equals(home.getWorld()) || e.getLocation().distanceSquared(center(home)) > 28 * 28) {
                Block spot = space(home, WAKE).stream().filter(Dungeons::stand).findAny().orElse(null);
                if (spot != null) e.teleport(spot.getLocation().add(0.5, 0.05, 0.5));
            }
        }
        if (r.alive.isEmpty()) advance(r);
    }

    private static void advance(Room r) {
        if (r.cleared) return;
        if (r.wavesLeft > 0) {
            wave(r);
            return;
        }
        r.cleared = true;
        for (Block chest : r.chests) {
            chest.getWorld().spawnParticle(Particle.END_ROD, center(chest), 30, 0.4, 0.4, 0.4, 0.05);
            chest.getWorld().playSound(center(chest), Sound.BLOCK_VAULT_OPEN_SHUTTER, 1f, 1f);
        }
        tell(r, "Le sceau se brise : le coffre est libre.");
    }

    /** Gardien que plus aucune salle ne suit (partie finie, salle libérée) : il s'en va dès qu'il revient avec sa carte. */
    @EventHandler
    public void onReturn(EntityAddToWorldEvent e) {
        Entity g = e.getEntity();
        if (!isGuard(g)) return;
        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
            if (!tracked(g.getUniqueId()) && g.isValid() && !g.isDead()) g.remove();
        });
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onDeath(EntityDeathEvent e) {
        Room r = byGuard.remove(e.getEntity().getUniqueId());
        if (r == null) return;
        r.alive.remove(e.getEntity().getUniqueId());
        r.seen.remove(e.getEntity().getUniqueId());
        // L'ouverture vient à la seconde suivante, par follow()
        if (!r.alive.isEmpty()) tell(r, left(r));
    }

    private static final String RESISTS = "Le sceau résiste : dégagez les abords du coffre.";

    private static String left(Room r) {
        int n = r.alive.size();
        return n + (n > 1 ? " gardiens restants." : " gardien restant.");
    }

    private static void tell(Room r, String text) {
        Block chest = r.chests.getFirst();
        for (Player p : chest.getWorld().getNearbyPlayers(center(chest), 24))
            if (fighter(p)) SpellHud.flash(p, Component.text(text, SEAL));
    }

    // ── Barre de vie du chef ─────────────────────────────────────────────────

    private static void updateBar(Room r) {
        if (r.chief == null) return;
        if (!r.alive.contains(r.chief)) {
            hideBar(r);
            return;
        }
        if (!(Bukkit.getEntity(r.chief) instanceof Mob m) || m.isDead()) return;
        boolean pack = SkyDefender.packActive();
        AttributeInstance max = m.getAttribute(Attribute.MAX_HEALTH);
        float part = max == null ? 1f : (float) Math.clamp(m.getHealth() / max.getValue(), 0.0, 1.0);
        if (r.bar == null)
            r.bar = BossBar.bossBar(Component.empty(), 0f, pack ? BossBar.Color.WHITE : BossBar.Color.RED, BossBar.Overlay.PROGRESS);
        if (pack) r.bar.name(barGlyphs(part));
        else {
            r.bar.name(Component.text("Gardien du trésor", SEAL));
            r.bar.progress(part);
        }
        Set<UUID> near = new HashSet<>();
        for (Player p : m.getWorld().getNearbyPlayers(m.getLocation(), BAR_RANGE)) {
            near.add(p.getUniqueId());
            if (r.viewers.add(p.getUniqueId())) p.showBossBar(r.bar);
        }
        for (Iterator<UUID> it = r.viewers.iterator(); it.hasNext(); ) {
            UUID id = it.next();
            if (near.contains(id)) continue;
            Player p = Bukkit.getPlayer(id);
            if (p != null) p.hideBossBar(r.bar);
            it.remove();
        }
    }

    /** Cadre U+E900, retour U+E960, vie restante U+E900 + k (1 au moins tant qu'il vit). */
    private static Component barGlyphs(float part) {
        int k = Math.clamp((int) Math.ceil(part * BAR_STEPS), 1, BAR_STEPS);
        return Component.text("" + (char) 0xE900 + (char) 0xE960 + (char) (0xE900 + k)).font(BAR_FONT)
                .color(TextColor.color(0xFFFFFF)).shadowColor(ShadowColor.none());
    }

    private static void hideBar(Room r) {
        if (r.bar != null)
            for (UUID id : r.viewers) {
                Player p = Bukkit.getPlayer(id);
                if (p != null) p.hideBossBar(r.bar);
            }
        r.viewers.clear();
        r.chief = null;
    }

    // ── Espace autour d'un coffre ────────────────────────────────────────────

    private static boolean loaded(Block b) {
        return b.getWorld().isChunkLoaded(b.getX() >> 4, b.getZ() >> 4);
    }

    /** Le morceau de carte de ce point, ou un voisin tout proche, n'est pas chargé : ce qui s'y trouvait existe encore. */
    private static boolean unloaded(Location l) {
        if (l == null || l.getWorld() == null) return false;
        for (int dx = -8; dx <= 8; dx += 8)
            for (int dz = -8; dz <= 8; dz += 8)
                if (!l.getWorld().isChunkLoaded((l.getBlockX() + dx) >> 4, (l.getBlockZ() + dz) >> 4)) return true;
        return false;
    }

    private static Location center(Block b) {
        return b.getLocation().add(0.5, 0.5, 0.5);
    }

    /** Blocs franchissables reliés au coffre, à « radius » blocs au plus : on n'y passe pas à travers les murs. */
    private static Set<Block> space(Block chest, double radius) {
        Set<Block> seen = new HashSet<>();
        Deque<Block> queue = new ArrayDeque<>();
        queue.add(chest);
        while (!queue.isEmpty() && seen.size() < 8000) {
            Block b = queue.poll();
            for (BlockFace f : List.of(BlockFace.UP, BlockFace.DOWN, BlockFace.NORTH, BlockFace.SOUTH, BlockFace.EAST, BlockFace.WEST)) {
                Block n = b.getRelative(f);
                if (seen.contains(n) || !loaded(n) || !n.isPassable()
                        || n.getLocation().distanceSquared(chest.getLocation()) > radius * radius) continue;
                seen.add(n);
                queue.add(n);
            }
        }
        return seen;
    }

    /** Case sous l'eau, plantes et blocs inondés compris. */
    private static boolean wet(Block b) {
        return switch (b.getType()) {
            case WATER, BUBBLE_COLUMN, SEAGRASS, TALL_SEAGRASS, KELP, KELP_PLANT -> true;
            default -> b.getBlockData() instanceof Waterlogged w && w.isWaterlogged();
        };
    }

    /** Un gardien tient-il ici ? Deux blocs de haut, sur un sol ou dans l'eau. */
    private static boolean stand(Block b) {
        Block up = b.getRelative(BlockFace.UP), down = b.getRelative(BlockFace.DOWN);
        return b.isPassable() && up.isPassable() && b.getType() != Material.LAVA && b.getType() != Material.COBWEB
                && (down.getType().isSolid() || b.getType() == Material.WATER);
    }

    // ── Coffres scellés ──────────────────────────────────────────────────────

    private static Room sealed(Block b) {
        Room r = byChest.get(b);
        return r == null || r.cleared ? null : r;
    }

    @EventHandler(priority = EventPriority.LOW)
    public void onOpen(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_BLOCK || e.getClickedBlock() == null) return;
        Room r = sealed(e.getClickedBlock());
        if (r == null || e.getPlayer().getGameMode() == GameMode.CREATIVE) return;
        e.setCancelled(true);
        refuse(r, e.getPlayer());
    }

    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onBreak(BlockBreakEvent e) {
        Room r = sealed(e.getBlock());
        if (r == null || e.getPlayer().getGameMode() == GameMode.CREATIVE) return;
        e.setCancelled(true);
        refuse(r, e.getPlayer());
    }

    private static void refuse(Room r, Player p) {
        if (fighter(p)) wake(r);
        if (r.cleared) return;
        // Personne à combattre : les gardiens n'ont pas pu apparaître, ou le dernier vient de tomber
        SpellHud.flash(p, Component.text(!r.alive.isEmpty() ? "Coffre scellé : " + left(r)
                : r.awake ? "Le sceau se brise…" : RESISTS, SEAL));
    }

    /** Un coffre collé au coffre scellé formerait un grand coffre, qui s'ouvrirait par l'autre moitié. */
    @EventHandler(ignoreCancelled = true)
    public void onPlace(BlockPlaceEvent e) {
        if (!e.getBlockPlaced().getType().name().endsWith("CHEST")) return;
        for (BlockFace f : List.of(BlockFace.NORTH, BlockFace.SOUTH, BlockFace.EAST, BlockFace.WEST))
            if (sealed(e.getBlockPlaced().getRelative(f)) != null) e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onHopper(InventoryMoveItemEvent e) {
        if (byChest.isEmpty()) return;
        Location l = e.getSource().getLocation();
        if (l != null && sealed(l.getBlock()) != null) e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onEntityExplode(EntityExplodeEvent e) {
        e.blockList().removeIf(b -> sealed(b) != null);
    }

    @EventHandler(ignoreCancelled = true)
    public void onBlockExplode(BlockExplodeEvent e) {
        e.blockList().removeIf(b -> sealed(b) != null);
    }
}
