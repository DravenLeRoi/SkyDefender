package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.ores.OreItem;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryCloseEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.plugin.Plugin;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.scheduler.BukkitTask;
import org.jetbrains.annotations.NotNull;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Réseau de cheminées (poudre de Cheminette). Toute cheminée 3D au modèle de celle de l'île (meuble « cheminette »)
 * posée sous l'île en fait partie : le lieu affiché est la structure de la carte la plus proche. Comme celle de l'île,
 * chacune a ses flammes vertes et un texte flottant ; elles sont incassables.
 * <ul>
 *   <li>Clic droit avec une poudre : elle est jetée, les flammes deviennent vertes 8 s et le menu des destinations
 *   s'ouvre. Une fois le lieu choisi, 3 s de tourbillon devant la cheminée, puis le voyage. Pendant ces 8 s, n'importe
 *   qui peut suivre sans poudre (clic droit sur la cheminée verte) : même destination.</li>
 *   <li>Une fois sur 10 (floo.wrong-percent), on arrive ailleurs. L'île n'est jamais une erreur avant le PvP.</li>
 *   <li>L'île : interdite aux attaquants avant le PvP ; après, 2 poudres pour un attaquant qui la choisit (1 s'il y
 *   tombe par erreur). Arrivée devant la cheminée de l'île ; les défenseurs sont prévenus 3 s avant.</li>
 *   <li>Pas de départ dans les 5 s qui suivent un coup ; un coup, un contrôle ou s'éloigner pendant le tourbillon
 *   annule le voyage (la poudre est perdue). Un seau d'eau éteint une cheminée 2 minutes. Fermé en deathmatch ; une
 *   cheminée prise par le brouillard sort du réseau.</li>
 *   <li>La cheminée de l'île ({@link Floo}, clic sur ses blocs) : une poudre aussi, mais on ne choisit pas. Pas de menu,
 *   le tourbillon part aussitôt vers une cheminée du sol tirée au hasard (on peut la suivre comme ailleurs).</li>
 * </ul>
 */
public final class FlooNetwork implements Listener {

    /** Meuble des cheminées du réseau : le modèle de la cheminée de l'île, trois cases centrées sur son point. */
    public static final Set<String> TYPES = Set.of("cheminette");

    private static final TextColor GREEN = TextColor.color(0x3DDC6A);
    private static final TextColor PALE = TextColor.color(0xA8F0BC);
    private static final Particle.DustOptions DUST = new Particle.DustOptions(Color.fromRGB(40, 220, 90), 1.4f);

    private static final long GREEN_MS = 8_000, HIT_LOCK_MS = 5_000, WET_MS = 120_000;
    private static final int WHIRL_TICKS = 60;
    private static final int ISLAND_COST = 2;
    /** Distance à laquelle une cheminée est rattachée à une structure ; au-delà, elle est « isolée ». */
    private static final double PLACE_RADIUS = 90;
    /** Distance maximale au-devant de la cheminée pendant le tourbillon. */
    private static final double REACH = 3.0;
    /** Arrivée devant la cheminée de l'île : hors de sa zone de descente (2 blocs). */
    private static final double ISLAND_FRONT = 2.6;
    private static final String ISLAND = "@ile";

    private static final Map<String, String> NAMES = Map.ofEntries(
            Map.entry("cercle_de_pierres", "Cercle de pierres"), Map.entry("cabane_de_hagrid", "Cabane de Hagrid"),
            Map.entry("saule_cogneur", "Saule Cogneur"), Map.entry("chambre_des_secrets", "Chambre des Secrets"),
            Map.entry("pre_au_lard", "Pré-au-Lard"), Map.entry("cabane_hurlante", "Cabane hurlante"),
            Map.entry("gare", "Gare de Pré-au-Lard"), Map.entry("repaire_d_aragog", "Repaire d'Aragog"),
            Map.entry("clairiere_des_centaures", "Clairière des centaures"), Map.entry("voiture_des_weasley", "Voiture des Weasley"),
            Map.entry("cabanes_sur_pilotis", "Cabanes sur pilotis"), Map.entry("epave_de_durmstrang", "Épave de Durmstrang"),
            Map.entry("village_des_etres_de_l_eau", "Êtres de l'eau"), Map.entry("tombeau_blanc", "Tombeau blanc"),
            Map.entry("grotte_inondee", "Grotte inondée"), Map.entry("cimetiere", "Cimetière"),
            Map.entry("maison_des_gaunt", "Maison des Gaunt"), Map.entry("mine_des_gobelins", "Mine des gobelins"),
            Map.entry("marais", "Marais"));

    /**
     * Lieux du réseau qui ne sont pas une structure de la carte (x, z) : une cheminée bâtie à l'écart prend ce nom au
     * lieu de celui de la structure la plus proche. Le marais : cabane de planches (maps/skydefender/cheminettes_nouvelles.py).
     */
    private static final Map<String, double[]> EXTRA = Map.of("marais", new double[]{331.5, 352.5});

    private static final Map<String, Material> ICONS = Map.of(
            "pre_au_lard", Material.BELL, "cabane_de_hagrid", Material.PUMPKIN, "maison_des_gaunt", Material.WITHER_ROSE,
            "gare", Material.RAIL, "mine_des_gobelins", Material.IRON_PICKAXE, "cimetiere", Material.SKELETON_SKULL,
            "cabane_hurlante", Material.DARK_OAK_DOOR, "cabanes_sur_pilotis", Material.OAK_BOAT, "marais", Material.LILY_PAD);

    /** Une cheminée du réseau : son groupe (identifiant du meuble), sa position et son orientation. */
    record Hearth(String group, World world, double x, double y, double z, float yaw) {
        Location anchor() {
            return new Location(world, x, y, z);
        }

        /** Le feu, au milieu de l'âtre. */
        Location fire() {
            double[] o = Furniture.offset(0, 0.05, yaw);
            return new Location(world, x + o[0], y + 0.35, z + o[1]);
        }

        /** Devant l'âtre, tourné vers la pièce. */
        Location front(double distance) {
            double[] o = Furniture.offset(0, -distance, yaw);
            return new Location(world, x + o[0], y, z + o[1], yaw, 0);
        }
    }

    /** Flammes vertes d'une cheminée : jetées par {@code thrower}, destination choisie ou non. */
    private static final class Green {
        final Hearth hearth;
        final UUID thrower;
        long until;
        /** Lieu d'arrivée (déjà tiré : l'erreur éventuelle comprise), null tant que rien n'est choisi. */
        String dest;
        Hearth target;
        boolean wrong;

        Green(Hearth hearth, UUID thrower, long until) {
            this.hearth = hearth;
            this.thrower = thrower;
            this.until = until;
        }
    }

    private record Lit(Hearth hearth, long until) {}

    /** Menu des destinations. */
    private static final class View implements InventoryHolder {
        private Inventory inventory;
        private final String group;
        private final Map<Integer, String> slots = new HashMap<>();

        View(String group) {
            this.group = group;
        }

        @Override
        public @NotNull Inventory getInventory() {
            return inventory;
        }
    }

    private static final Map<String, Green> greens = new HashMap<>();
    /** Cheminées d'arrivée qui verdissent pendant le tourbillon de quelqu'un qui y va. */
    private static final Map<String, Lit> arrivals = new HashMap<>();
    private static final Map<String, Lit> wet = new HashMap<>();
    private static final Map<UUID, Long> lastHit = new HashMap<>();
    private static final Map<UUID, BukkitTask> whirls = new HashMap<>();
    /** Texte flottant de chaque cheminée (non sauvegardé, reposé tant que son morceau de carte est chargé). */
    private static final Map<String, org.bukkit.entity.TextDisplay> labels = new HashMap<>();
    private static List<Hearth> cache = List.of();
    private static int ticks;

    public static void init(Plugin plugin) {
        Bukkit.getScheduler().runTaskTimer(plugin, FlooNetwork::tick, 20L, 2L);
    }

    /** Arrêt du plugin : les textes flottants sont retirés, comme tout le reste. */
    public static void shutdown() {
        reset();
        labels.values().forEach(Entity::remove);
        labels.clear();
    }

    /** Fin de partie, nouvelle partie ou arrêt : plus de flammes vertes ni de voyage en cours. */
    public static void reset() {
        whirls.values().forEach(BukkitTask::cancel);
        whirls.clear();
        greens.clear();
        arrivals.clear();
        wet.clear();
        lastHit.clear();
        for (Player p : Bukkit.getOnlinePlayers())
            if (p.getOpenInventory().getTopInventory().getHolder() instanceof View) p.closeInventory();
    }

    private static void tick() {
        ticks += 2;
        if (ticks % 100 == 2) {
            List<Hearth> all = new ArrayList<>();
            network().values().forEach(all::addAll);
            cache = all;
        }
        if (ticks % 20 == 0) labels();
        if (ticks % 4 == 0) ambient();
        if (!SkyDefender.game().isPlaying()) {
            if (!greens.isEmpty() || !whirls.isEmpty() || !wet.isEmpty() || !arrivals.isEmpty()) reset();
            return;
        }
        long now = System.currentTimeMillis();
        greens.values().removeIf(g -> g.until < now);
        arrivals.values().removeIf(l -> l.until < now);
        wet.values().removeIf(l -> l.until < now);
        for (Green g : greens.values()) flames(g.hearth);
        for (Lit l : arrivals.values()) flames(l.hearth);
        if (ticks % 10 == 0)
            for (Lit l : wet.values()) {
                Location f = l.hearth.fire();
                if (f.isChunkLoaded())
                    f.getWorld().spawnParticle(Particle.SMOKE, f.clone().add(0, 0.3, 0), 4, 0.25, 0.2, 0.15, 0.01);
            }
    }

    /** Texte flottant au-dessus de chaque cheminée du réseau, comme sur celle de l'île. */
    private static void labels() {
        Set<String> live = new java.util.HashSet<>();
        for (Hearth h : cache) {
            live.add(h.group());
            Location at = h.anchor();
            if (!at.isChunkLoaded()) continue;
            org.bukkit.entity.TextDisplay label = labels.get(h.group());
            if (label != null && label.isValid()) continue;
            double[] o = Furniture.offset(0, -0.9, h.yaw());
            labels.put(h.group(), h.world().spawn(new Location(h.world(), h.x() + o[0], h.y() + 2.9, h.z() + o[1]),
                    org.bukkit.entity.TextDisplay.class, d -> {
                        d.setPersistent(false);
                        d.setBillboard(org.bukkit.entity.Display.Billboard.VERTICAL);
                        d.setViewRange(1.5f);
                        d.text(Component.text("Poudre de Cheminette", GREEN).decorate(TextDecoration.BOLD).append(Component.newline())
                                .append(Component.text("Clic droit avec de la poudre pour voyager", NamedTextColor.GRAY)
                                        .decoration(TextDecoration.BOLD, false)));
                    }));
        }
        labels.entrySet().removeIf(en -> {
            if (live.contains(en.getKey()) && en.getValue().isValid()) return false;
            en.getValue().remove();
            return true;
        });
    }

    /** Flammes vertes permanentes dans l'âtre et un peu de fumée, comme sur celle de l'île (pas si elle est trempée). */
    private static void ambient() {
        for (Hearth h : cache) {
            if (wet.containsKey(h.group()) || greens.containsKey(h.group())) continue;
            Location f = h.fire();
            if (!f.isChunkLoaded()) continue;
            World w = f.getWorld();
            w.spawnParticle(Particle.COPPER_FIRE_FLAME, f, 4, 0.4, 0.12, 0.2, 0.012);
            w.spawnParticle(Particle.DUST, f.clone().add(0, 0.6, 0), 1, 0.35, 0.35, 0.2, 0, DUST);
            if (ticks % 20 == 0) w.spawnParticle(Particle.CAMPFIRE_COSY_SMOKE, f.clone().add(0, 1.9, 0), 1, 0.1, 0, 0.1, 0.005);
        }
    }

    private static void flames(Hearth h) {
        Location f = h.fire();
        if (!f.isChunkLoaded()) return;
        World w = f.getWorld();
        w.spawnParticle(Particle.COPPER_FIRE_FLAME, f, 6, 0.4, 0.2, 0.2, 0.02);
        w.spawnParticle(Particle.DUST, f.clone().add(0, 0.6, 0), 3, 0.35, 0.35, 0.2, 0, DUST);
        if (ticks % 20 == 0) w.playSound(f, Sound.BLOCK_FIRE_AMBIENT, 0.9f, 1.3f);
    }

    // ── Le réseau ────────────────────────────────────────────────────────────

    /** Cheminées du réseau (registre des meubles, sous l'île), rangées par lieu. */
    private static Map<String, List<Hearth>> network() {
        World w = SkyDefender.map().world();
        Map<String, Location> structures = SkyDefender.map().structures();
        Map<String, List<Hearth>> out = new LinkedHashMap<>();
        Furniture.registered(TYPES).forEach((group, o) -> {
            Hearth h = new Hearth(group, w, o.x(), o.y(), o.z(), o.yaw());
            if (SkyDefender.map().isOnIsland(h.anchor())) return;
            out.computeIfAbsent(placeOf(h.anchor(), structures), k -> new ArrayList<>()).add(h);
        });
        return out;
    }

    private static String placeOf(Location at, Map<String, Location> structures) {
        String best = null;
        double bestD = PLACE_RADIUS * PLACE_RADIUS;
        for (Map.Entry<String, Location> s : structures.entrySet()) {
            double dx = s.getValue().getX() - at.getX(), dz = s.getValue().getZ() - at.getZ();
            if (dx * dx + dz * dz < bestD) {
                bestD = dx * dx + dz * dz;
                best = s.getKey();
            }
        }
        for (Map.Entry<String, double[]> s : EXTRA.entrySet()) {
            double dx = s.getValue()[0] - at.getX(), dz = s.getValue()[1] - at.getZ();
            if (dx * dx + dz * dz < bestD) {
                bestD = dx * dx + dz * dz;
                best = s.getKey();
            }
        }
        return best != null ? best : at.getBlockX() + "," + at.getBlockZ();
    }

    private static String name(String place) {
        if (ISLAND.equals(place)) return "L'île";
        String n = NAMES.get(place);
        if (n != null) return n;
        String[] xz = place.split(",");
        return xz.length == 2 ? "Cheminée isolée (" + xz[0] + ", " + xz[1] + ")" : place;
    }

    /** En service : ni mouillée ni dans le brouillard. */
    private static boolean usable(Hearth h) {
        return !wet.containsKey(h.group()) && Borders.isInside(h.anchor(), 2);
    }

    /**
     * Toujours là (elle se casse en partie). Son morceau de carte est chargé au besoin ; tant que ses entités ne sont
     * pas encore lues, on la suppose là (vérifié de nouveau à l'arrivée).
     */
    private static boolean exists(Hearth h) {
        org.bukkit.Chunk c = h.world().getChunkAt((int) Math.floor(h.x()) >> 4, (int) Math.floor(h.z()) >> 4);
        if (!c.isEntitiesLoaded()) return true;
        for (Entity e : c.getEntities())
            if (h.group().equals(Furniture.group(e))) return true;
        return false;
    }

    /** Part des voyages qui arrivent ailleurs (floo.wrong-percent, 10 par défaut). */
    private static double wrongChance() {
        return Math.max(0, Math.min(100, SkyDefender.inst.getConfig().getDouble("floo.wrong-percent", 10))) / 100.0;
    }

    /** Lieux où l'on peut arriver (au moins une cheminée en service), sans {@code except}. */
    private static List<String> places(Map<String, List<Hearth>> net, String except) {
        List<String> out = new ArrayList<>();
        for (Map.Entry<String, List<Hearth>> en : net.entrySet())
            if (!en.getKey().equals(except) && en.getValue().stream().anyMatch(FlooNetwork::usable)) out.add(en.getKey());
        out.sort(Comparator.comparing(FlooNetwork::name));
        return out;
    }

    /** Une cheminée en service de ce lieu, au hasard, ou null. */
    private static Hearth pick(String place) {
        List<Hearth> all = new ArrayList<>(network().getOrDefault(place, List.of()));
        all.removeIf(h -> !usable(h) || !exists(h));
        return all.isEmpty() ? null : all.get(ThreadLocalRandom.current().nextInt(all.size()));
    }

    /** Où l'on se tient en sortant de la cheminée : devant elle, ou au sol le plus proche si c'est bouché. */
    private static Location arrivalSpot(Hearth h) {
        for (double d : new double[]{1.05, 1.6, 2.2}) {
            Location l = h.front(d);
            Block feet = l.getBlock();
            if (feet.isPassable() && feet.getRelative(0, 1, 0).isPassable() && !feet.isLiquid()
                    && feet.getRelative(0, -1, 0).getType().isSolid())
                return l;
        }
        Location ground = Borders.safeGround(h.front(1.05));
        ground.setYaw(h.yaw());
        return ground;
    }

    private static Location islandSpot() {
        Location f = SkyDefender.map().floo();
        double[] o = Furniture.offset(0, -ISLAND_FRONT, f.getYaw());
        return new Location(f.getWorld(), f.getX() + o[0], f.getY(), f.getZ() + o[1], f.getYaw(), 0);
    }

    /** La cheminée de l'île (point « map.floo », hors registre des meubles) : elle marche comme les autres. */
    private static Hearth island() {
        Location f = SkyDefender.map().floo();
        return new Hearth(ISLAND, f.getWorld(), f.getX(), f.getY(), f.getZ(), f.getYaw());
    }

    /** Vrai tant que la cheminée de l'île est trempée (seau d'eau) : {@link Floo} n'y fait plus de flammes. */
    static boolean islandWet() {
        return wet.containsKey(ISLAND);
    }

    /** Le lieu d'une cheminée : l'île, ou la structure la plus proche. */
    private static String placeOf(Hearth h) {
        return ISLAND.equals(h.group()) ? ISLAND : placeOf(h.anchor(), SkyDefender.map().structures());
    }

    /** Un bloc de la cheminée de l'île (âtre, jambages, grille, manteau). */
    private static boolean islandBlock(Block b) {
        Location f = SkyDefender.map().floo();
        if (!b.getWorld().equals(f.getWorld())) return false;
        double dx = b.getX() + 0.5 - f.getX(), dz = b.getZ() + 0.5 - f.getZ(), dy = b.getY() - f.getBlockY();
        return Math.abs(dx) <= 1.6 && Math.abs(dz) <= 1.6 && dy >= -1 && dy <= 2;
    }

    // ── Clics ────────────────────────────────────────────────────────────────

    /**
     * Clic droit sur un meuble en partie (après la baguette et les contrôles). Vrai si c'est une cheminée du réseau et
     * que le clic la concerne : poudre, seau d'eau, ou flammes vertes à suivre. Sinon le meuble répond comme d'habitude.
     */
    public static boolean onHearthClick(Player p, Entity part) {
        if (!SkyDefender.game().isPlaying() || p.getGameMode() != GameMode.SURVIVAL) return false;
        Furniture.Placed placed = Furniture.find(part);
        if (placed == null || !TYPES.contains(placed.type().id())) return false;
        Hearth h = new Hearth(placed.group(), placed.world(), placed.x(), placed.y(), placed.z(), placed.yaw());
        if (SkyDefender.map().isOnIsland(h.anchor())) return false;
        return use(p, h);
    }

    /**
     * Clic droit sur une case pleine (barrière) d'une cheminée : même chose qu'un clic sur le meuble. Sur un bloc de la
     * cheminée de l'île : la même chose qu'ailleurs (poudre, seau, flammes à suivre).
     */
    @EventHandler(priority = EventPriority.LOW)
    public void onBlockClick(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_BLOCK || e.getHand() != EquipmentSlot.HAND) return;
        Block b = e.getClickedBlock();
        if (b == null || !SkyDefender.game().isPlaying()) return;
        boolean isle = islandBlock(b);
        if (b.getType() != Material.BARRIER && !isle) return;
        Player p = e.getPlayer();
        if (CustomItems.is(p.getInventory().getItemInMainHand(), Wand.class) || Effect.isControlled(p)) return;
        if (isle) {
            if (p.getGameMode() == GameMode.SURVIVAL && use(p, island())) e.setCancelled(true);
            return;
        }
        Entity owner = Furniture.ownerOf(b);
        if (owner != null && onHearthClick(p, owner)) e.setCancelled(true);
    }

    private static boolean use(Player p, Hearth h) {
        ItemStack hand = p.getInventory().getItemInMainHand();
        boolean powder = OreItem.of(hand) == OreItem.FLOO_POWDER;
        boolean bucket = hand.getType() == Material.WATER_BUCKET;
        Green g = greens.get(h.group());
        if (!powder && !bucket && g == null) return false;   // simple clic : la cheminée s'allume ou s'éteint, comme avant
        if (Deathmatch.isActive()) {
            refuse(p, "Le réseau de cheminées est fermé pendant le deathmatch.");
            return true;
        }
        if (bucket) {
            douse(p, h);
            return true;
        }
        Lit w = wet.get(h.group());
        if (w != null) {
            refuse(p, "Cheminée trempée : elle ne prendra pas avant " + seconds(w.until - System.currentTimeMillis()) + " s.");
            return true;
        }
        if (whirls.containsKey(p.getUniqueId())) return true;
        if (g != null) {
            follow(p, g);
            return true;
        }
        if (!Borders.isInside(h.anchor(), 2)) {
            refuse(p, "Le brouillard a éteint cette cheminée.");
            return true;
        }
        long calm = calmLeft(p);
        if (calm > 0) {
            refuse(p, "Trop agité pour voyager : encore " + seconds(calm) + " s sans être touché.");
            return true;
        }
        // Depuis l'île, on ne choisit pas : une cheminée du sol au hasard (tirée avant de prendre la poudre)
        boolean fromIsland = ISLAND.equals(h.group());
        String randomPlace = null;
        Hearth randomTarget = null;
        if (fromIsland) {
            if (!near(p, h)) {
                refuse(p, "Approchez-vous de la cheminée pour partir.");
                return true;
            }
            List<String> places = places(network(), ISLAND);
            java.util.Collections.shuffle(places);
            for (String place : places) {
                randomTarget = pick(place);
                if (randomTarget != null) {
                    randomPlace = place;
                    break;
                }
            }
            if (randomTarget == null) {
                refuse(p, "Aucune cheminée du sol ne répond.");
                return true;
            }
        }
        consume(p, 1);
        g = new Green(h, p.getUniqueId(), System.currentTimeMillis() + GREEN_MS);
        greens.put(h.group(), g);
        Location f = h.fire();
        f.getWorld().spawnParticle(Particle.COPPER_FIRE_FLAME, f, 60, 0.5, 0.6, 0.3, 0.08);
        f.getWorld().spawnParticle(Particle.DUST, f.clone().add(0, 0.8, 0), 40, 0.5, 0.6, 0.3, 0, DUST);
        f.getWorld().playSound(f, Sound.ITEM_FIRECHARGE_USE, 1f, 0.7f);
        f.getWorld().playSound(f, Sound.ENTITY_BLAZE_SHOOT, 0.6f, 1.4f);
        if (fromIsland) {
            g.dest = randomPlace;
            g.target = randomTarget;
            p.sendActionBar(Component.text("Les flammes vous emportent au hasard…", PALE));
            whirl(p, g, true);
        } else open(p, g);
        return true;
    }

    /** Seau d'eau : la cheminée ne sert plus pendant 2 minutes (flammes vertes et départs en cours éteints). */
    private static void douse(Player p, Hearth h) {
        wet.put(h.group(), new Lit(h, System.currentTimeMillis() + WET_MS));
        greens.remove(h.group());
        if (p.getGameMode() == GameMode.SURVIVAL) p.getInventory().setItemInMainHand(new ItemStack(Material.BUCKET));
        Location f = h.fire();
        f.getWorld().playSound(f, Sound.BLOCK_FIRE_EXTINGUISH, 1f, 0.9f);
        f.getWorld().spawnParticle(Particle.CLOUD, f.clone().add(0, 0.4, 0), 25, 0.4, 0.4, 0.2, 0.02);
        SpellHud.flash(p, Component.text("Cheminée éteinte pour 2 minutes.", PALE));
    }

    // ── Menu ─────────────────────────────────────────────────────────────────

    private static Component plain(String s, TextColor color) {
        return Component.text(s, color).decoration(TextDecoration.ITALIC, false);
    }

    private static ItemStack icon(Material m, Component name, List<Component> lore) {
        ItemStack it = new ItemStack(m);
        ItemMeta meta = it.getItemMeta();
        meta.customName(name);
        meta.lore(lore);
        it.setItemMeta(meta);
        return it;
    }

    private static void open(Player p, Green g) {
        Map<String, List<Hearth>> net = network();
        String here = placeOf(g.hearth);
        List<String> places = places(net, here);
        boolean fromIsland = ISLAND.equals(here);
        boolean attacker = TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId());
        boolean barred = attacker && !SkyDefender.game().isPvp();

        int size = Math.min(54, Math.max(27, 9 * (2 + (places.size() + 8) / 9)));
        View view = new View(g.hearth.group());
        Inventory inv = Bukkit.createInventory(view, size, Component.text("Poudre de Cheminette : où aller ?"));
        view.inventory = inv;

        List<Component> islandLore = new ArrayList<>();
        Component islandName;
        Material islandIcon;
        if (barred) {
            islandIcon = Material.BARRIER;
            islandName = plain("L'île", NamedTextColor.RED).decorate(TextDecoration.STRIKETHROUGH, TextDecoration.BOLD);
            islandLore.add(plain("Interdite aux attaquants avant le PvP.", NamedTextColor.GRAY));
        } else {
            islandIcon = Material.GRASS_BLOCK;
            islandName = plain("L'île", GREEN).decorate(TextDecoration.BOLD);
            islandLore.add(plain("Cheminée du château. Les défenseurs sont prévenus.", NamedTextColor.GRAY));
            islandLore.add(plain(attacker ? "Coût : " + ISLAND_COST + " poudres (une de plus)." : "Coût : la poudre jetée.", PALE));
            islandLore.add(plain("▶ Clic : y aller", NamedTextColor.GRAY));
        }
        if (!fromIsland) {   // depuis l'île : toutes les cheminées du sol, au choix
            inv.setItem(4, icon(islandIcon, islandName, islandLore));
            view.slots.put(4, ISLAND);
        }

        int slot = 9;
        for (String place : places) {
            if (slot >= size) break;
            inv.setItem(slot, icon(ICONS.getOrDefault(place, Material.LANTERN), plain(name(place), GREEN).decorate(TextDecoration.BOLD),
                    List.of(plain("▶ Clic : y aller", NamedTextColor.GRAY))));
            view.slots.put(slot++, place);
        }
        if (places.isEmpty())
            inv.setItem(13, icon(Material.GRAY_DYE, plain("Aucune autre cheminée en service", NamedTextColor.GRAY), List.of()));
        p.openInventory(inv);
        p.sendActionBar(Component.text("Choisissez votre destination (une chance sur 10 de mal articuler)", PALE));
    }

    @EventHandler
    public void onMenuClick(InventoryClickEvent e) {
        if (!(e.getView().getTopInventory().getHolder() instanceof View view)) return;
        e.setCancelled(true);
        if (!(e.getWhoClicked() instanceof Player p) || e.getClickedInventory() != e.getView().getTopInventory()) return;
        String dest = view.slots.get(e.getSlot());
        if (dest == null) return;
        Green g = greens.get(view.group);
        if (g == null || g.dest != null || !g.thrower.equals(p.getUniqueId()) || !SkyDefender.game().isPlaying()) {
            p.closeInventory();
            return;
        }
        choose(p, g, dest);
    }

    @EventHandler
    public void onMenuDrag(InventoryDragEvent e) {
        if (e.getView().getTopInventory().getHolder() instanceof View) e.setCancelled(true);
    }

    @EventHandler
    public void onMenuClose(InventoryCloseEvent e) {
        if (!(e.getInventory().getHolder() instanceof View view) || !(e.getPlayer() instanceof Player p)) return;
        Green g = greens.get(view.group);
        if (g != null && g.dest == null && g.thrower.equals(p.getUniqueId()))
            p.sendActionBar(Component.text("Flammes vertes encore " + seconds(g.until - System.currentTimeMillis())
                    + " s : clic droit sur la cheminée pour choisir.", PALE));
    }

    private static void choose(Player p, Green g, String dest) {
        boolean attacker = TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId());
        boolean pvp = SkyDefender.game().isPvp();
        if (!near(p, g.hearth)) {
            p.closeInventory();
            refuse(p, "Restez devant la cheminée pour partir.");
            return;
        }
        if (ISLAND.equals(dest)) {
            if (attacker && !pvp) {
                p.playSound(p.getLocation(), Sound.BLOCK_NOTE_BLOCK_BASS, 1f, 0.6f);
                return;
            }
            if (attacker) {
                if (count(p) < ISLAND_COST - 1) {
                    p.closeInventory();
                    refuse(p, "L'île coûte " + ISLAND_COST + " poudres : il vous en manque une.");
                    return;
                }
                consume(p, ISLAND_COST - 1);
            }
        }

        String fin = dest;
        boolean wrong = false;
        if (ThreadLocalRandom.current().nextDouble() < wrongChance()) {
            String here = placeOf(g.hearth);
            List<String> others = places(network(), here);
            others.remove(dest);
            // jamais l'île par erreur avant le PvP, ni quand on en part
            if (pvp && !ISLAND.equals(dest) && !ISLAND.equals(here)) others.add(ISLAND);
            if (!others.isEmpty()) {
                fin = others.get(ThreadLocalRandom.current().nextInt(others.size()));
                wrong = true;
            }
        }
        Hearth target = ISLAND.equals(fin) ? null : pick(fin);
        if (!ISLAND.equals(fin) && target == null) {
            p.closeInventory();
            refuse(p, "Aucune cheminée ne répond à " + name(fin) + " : la poudre vous est rendue.");
            give(p, ISLAND.equals(dest) && attacker ? ISLAND_COST : 1);
            greens.remove(g.hearth.group());
            return;
        }
        g.dest = fin;
        g.target = target;
        g.wrong = wrong;
        g.until = System.currentTimeMillis() + GREEN_MS;   // 8 s pour le suivre
        p.closeInventory();
        whirl(p, g, true);
    }

    // ── Voyage ───────────────────────────────────────────────────────────────

    private static void follow(Player p, Green g) {
        if (g.dest == null) {
            if (g.thrower.equals(p.getUniqueId())) open(p, g);
            else {
                Player t = Bukkit.getPlayer(g.thrower);
                refuse(p, "Attendez que " + (t != null ? t.getName() : "le lanceur") + " choisisse sa destination.");
            }
            return;
        }
        long calm = calmLeft(p);
        if (calm > 0) {
            refuse(p, "Trop agité pour voyager : encore " + seconds(calm) + " s sans être touché.");
            return;
        }
        if (ISLAND.equals(g.dest) && TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId()) && !SkyDefender.game().isPvp()) {
            refuse(p, "Ces flammes mènent à l'île : interdite aux attaquants avant le PvP.");
            return;
        }
        whirl(p, g, false);
    }

    private static boolean near(Player p, Hearth h) {
        Location l = p.getLocation(), f = h.front(1.05);
        if (!l.getWorld().equals(f.getWorld()) || Math.abs(l.getY() - f.getY()) > 2) return false;
        double dx = l.getX() - f.getX(), dz = l.getZ() - f.getZ();
        return dx * dx + dz * dz <= REACH * REACH;
    }

    /**
     * Cercle de flammes vertes au sol pendant le tourbillon, comme à la prise du drapeau : la limite à ne pas franchir
     * (même centre et même rayon que {@link #near}). Rien dans les murs.
     */
    private static void drawLimit(Hearth h) {
        Location c = h.front(1.05);
        World w = c.getWorld();
        int points = 36;
        for (int i = 0; i < points; i++) {
            double a = 2 * Math.PI * i / points;
            Location at = c.clone().add(Math.cos(a) * REACH, 0.15, Math.sin(a) * REACH);
            if (!at.getBlock().isPassable()) continue;
            w.spawnParticle(Particle.COPPER_FIRE_FLAME, at, 1, 0, 0, 0, 0);
        }
    }

    /** 3 s de tourbillon devant la cheminée, puis le voyage. L'arrivée verdit (ou les défenseurs sont prévenus). */
    private static void whirl(Player p, Green g, boolean thrower) {
        UUID id = p.getUniqueId();
        Hearth from = g.hearth;
        String dest = g.dest;
        Hearth target = g.target;
        boolean wrong = g.wrong;
        if (ISLAND.equals(dest)) alertDefenders(p);
        else {
            arrivals.put(target.group(), new Lit(target, System.currentTimeMillis() + WHIRL_TICKS * 50L + 500));
            // l'arrivée reste chargée le temps du tourbillon : ses entités sont lues avant le voyage
            org.bukkit.Chunk c = target.world().getChunkAt((int) Math.floor(target.x()) >> 4, (int) Math.floor(target.z()) >> 4);
            c.addPluginChunkTicket(SkyDefender.inst);
            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> c.removePluginChunkTicket(SkyDefender.inst), WHIRL_TICKS + 100L);
        }

        p.playSound(p.getLocation(), Sound.ENTITY_BLAZE_SHOOT, 0.7f, 0.6f);
        if (!thrower) {
            Player t = Bukkit.getPlayer(g.thrower);
            p.sendActionBar(Component.text("Vous suivez " + (t != null ? t.getName() : "les flammes") + "…", PALE));
        }
        BukkitTask task = new BukkitRunnable() {
            int t = 0;

            @Override
            public void run() {
                if (!p.isOnline() || p.isDead() || p.getGameMode() != GameMode.SURVIVAL || !SkyDefender.game().isPlaying()
                        || Deathmatch.isActive()) {
                    stop(id);
                    return;
                }
                if (Effect.isControlled(p)) {
                    abort(p, "Voyage interrompu : la poudre est perdue.");
                    return;
                }
                if (!near(p, from)) {
                    abort(p, "Vous avez quitté les flammes : voyage annulé.");
                    return;
                }
                if (wet.containsKey(from.group())) {
                    abort(p, "Les flammes ont été éteintes : voyage annulé.");
                    return;
                }
                // Tourbillon vert qui monte autour du voyageur
                Location at = p.getLocation();
                double a = t * 0.45, r = 0.7 - t * 0.006;
                for (int k = 0; k < 3; k++) {
                    double ang = a + k * 2 * Math.PI / 3;
                    p.getWorld().spawnParticle(Particle.DUST, at.clone().add(Math.cos(ang) * r, (t % 20) * 0.1, Math.sin(ang) * r),
                            1, 0, 0, 0, 0, DUST);
                }
                if (t % 4 == 0) p.getWorld().spawnParticle(Particle.COPPER_FIRE_FLAME, at.clone().add(0, 0.2, 0), 3, 0.3, 0.1, 0.3, 0.01);
                if (t % 4 == 0) drawLimit(from);
                if (t % 20 == 0) {
                    p.showTitle(Title.title(Component.empty(), Component.text(String.valueOf(3 - t / 20), GREEN),
                            Title.Times.times(Duration.ZERO, Duration.ofMillis(1100), Duration.ZERO)));
                    p.getWorld().playSound(at, Sound.ITEM_FIRECHARGE_USE, 0.5f, 1.2f + t / 60f);
                }
                if (++t >= WHIRL_TICKS) {
                    stop(id);
                    arrive(p, dest, target, wrong && thrower);
                }
            }
        }.runTaskTimer(SkyDefender.inst, 0L, 1L);
        whirls.put(id, task);
    }

    private static void arrive(Player p, String dest, Hearth target, boolean announceWrong) {
        Location to;
        if (ISLAND.equals(dest)) to = islandSpot();
        else {
            if (target == null || !exists(target) || !usable(target)) target = pick(dest);
            if (target == null) {
                refuse(p, "La cheminée d'arrivée ne répond plus : vous restez ici.");
                return;
            }
            to = arrivalSpot(target);
        }
        Location from = p.getLocation();
        p.teleport(to);
        p.setFallDistance(0);
        CampFire.playFlooEffect(from);
        CampFire.playFlooEffect(to);
        landed(p, dest);
        if (announceWrong)
            Msg.broadcast(Msg.Tag.GAME, Msg.name(p).append(Msg.text(" a mal articulé sa destination… ")).append(Msg.muted("(poudre de Cheminette)")));
    }

    /** Arrivée par la cheminée : suie, toux, un peu le tournis, et le nom du lieu. */
    private static void landed(Player p, String place) {
        Location at = p.getLocation();
        World w = at.getWorld();
        w.spawnParticle(Particle.LARGE_SMOKE, at.clone().add(0, 1, 0), 18, 0.4, 0.6, 0.4, 0.02);
        w.spawnParticle(Particle.ASH, at.clone().add(0, 1, 0), 40, 0.6, 0.8, 0.6, 0.02);
        w.playSound(at, Sound.ENTITY_PANDA_SNEEZE, 0.7f, 0.8f);
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            if (p.isOnline()) p.getWorld().playSound(p.getLocation(), Sound.ENTITY_PANDA_SNEEZE, 0.6f, 0.7f);
        }, 12L);
        p.addPotionEffect(new PotionEffect(PotionEffectType.NAUSEA, 70, 0, false, false, true));
        p.showTitle(Title.title(Component.empty(), Component.text(name(place), GREEN),
                Title.Times.times(Duration.ofMillis(150), Duration.ofMillis(1500), Duration.ofMillis(400))));
    }

    /** Les défenseurs sont prévenus 3 s avant une arrivée par la cheminée de l'île. */
    private static void alertDefenders(Player traveller) {
        boolean defender = TeamIds.DEFENSEUR.hasPlayer(traveller.getUniqueId());
        Component msg = defender
                ? Msg.name(traveller).append(Msg.text(" arrive par la cheminée de l'île dans ")).append(Msg.hl("3 s")).append(Msg.text("."))
                : Component.text("Alerte : un attaquant arrive par la cheminée de l'île dans ", NamedTextColor.RED)
                        .append(Msg.hl("3 s")).append(Component.text(" !", NamedTextColor.RED));
        for (Player d : TeamIds.DEFENSEUR.getOnlinePlayers()) {
            if (d.equals(traveller)) continue;
            Msg.send(d, Msg.Tag.TEAM, msg);
            d.playSound(d.getLocation(), Sound.BLOCK_NOTE_BLOCK_CHIME, 1f, 0.8f);
            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> d.playSound(d.getLocation(), Sound.BLOCK_NOTE_BLOCK_CHIME, 1f, 1.1f), 4L);
        }
    }

    private static void stop(UUID id) {
        BukkitTask t = whirls.remove(id);
        if (t != null) t.cancel();
    }

    private static void abort(Player p, String why) {
        stop(p.getUniqueId());
        p.clearTitle();
        refuse(p, why);
    }

    // ── Coups, départs, morts ────────────────────────────────────────────────

    private static long calmLeft(Player p) {
        Long at = lastHit.get(p.getUniqueId());
        return at == null ? 0 : Math.max(0, at + HIT_LOCK_MS - System.currentTimeMillis());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDamage(EntityDamageEvent e) {
        if (!(e.getEntity() instanceof Player p) || e.getFinalDamage() <= 0 || !SkyDefender.game().isPlaying()) return;
        lastHit.put(p.getUniqueId(), System.currentTimeMillis());
        if (whirls.containsKey(p.getUniqueId())) abort(p, "Touché : le voyage est interrompu, la poudre est perdue.");
    }

    @EventHandler
    public void onDeath(PlayerDeathEvent e) {
        stop(e.getEntity().getUniqueId());
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        stop(e.getPlayer().getUniqueId());
        lastHit.remove(e.getPlayer().getUniqueId());
    }

    // ── Poudre ───────────────────────────────────────────────────────────────

    private static int count(Player p) {
        if (p.getGameMode() == GameMode.CREATIVE) return 64;
        int n = 0;
        for (ItemStack it : p.getInventory().getContents())
            if (OreItem.of(it) == OreItem.FLOO_POWDER) n += it.getAmount();
        return n;
    }

    private static void consume(Player p, int amount) {
        if (p.getGameMode() == GameMode.CREATIVE) return;
        ItemStack hand = p.getInventory().getItemInMainHand();
        if (OreItem.of(hand) == OreItem.FLOO_POWDER) {
            int take = Math.min(amount, hand.getAmount());
            hand.setAmount(hand.getAmount() - take);
            p.getInventory().setItemInMainHand(hand.getAmount() <= 0 ? null : hand);
            amount -= take;
        }
        ItemStack[] content = p.getInventory().getContents();
        for (int i = 0; i < content.length && amount > 0; i++) {
            ItemStack it = content[i];
            if (OreItem.of(it) != OreItem.FLOO_POWDER) continue;
            int take = Math.min(amount, it.getAmount());
            it.setAmount(it.getAmount() - take);
            p.getInventory().setItem(i, it.getAmount() <= 0 ? null : it);
            amount -= take;
        }
    }

    private static void give(Player p, int amount) {
        if (p.getGameMode() == GameMode.CREATIVE) return;
        p.getInventory().addItem(OreItem.FLOO_POWDER.create(amount)).values()
                .forEach(left -> p.getWorld().dropItem(p.getLocation(), left));
    }

    private static void refuse(Player p, String why) {
        SpellHud.flash(p, Component.text(why, TextColor.color(255, 110, 90)));
        p.playSound(p.getLocation(), Sound.BLOCK_FIRE_EXTINGUISH, 0.5f, 1.4f);
    }

    private static long seconds(long ms) {
        return Math.max(1, (ms + 999) / 1000);
    }
}
