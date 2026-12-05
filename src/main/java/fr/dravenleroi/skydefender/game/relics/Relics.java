package fr.dravenleroi.skydefender.game.relics;

import fr.dravenleroi.skydefender.game.Borders;
import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.RespawnScreen;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.MapConfig;
import fr.dravenleroi.skydefender.MapTemplate;
import fr.dravenleroi.skydefender.Safe;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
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
import org.bukkit.block.Block;
import org.bukkit.block.BlockState;
import org.bukkit.block.Container;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Item;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.inventory.BlockInventoryHolder;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.loot.Lootable;
import org.bukkit.plugin.Plugin;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Reliques de la Mort : à chaque partie, trois reliques uniques sont cachées dans un coffre de trois structures
 * différentes de la carte (liste « coffres » de skydefender_map.yml).
 *
 * Suivi : chaque relique est soit dans un coffre (CHEST), soit au sol (GROUND), soit chez un joueur (PLAYER).
 * Les inventaires sont relus 4 fois par seconde : c'est ce qui détecte qu'une relique a été prise dans un coffre
 * ou ramassée, et qui fait disparaître un double ou une relique d'une autre partie. Une relique qui disparaît sans
 * explication (vide, bordure, objet détruit) est recachée dans un coffre d'une structure tirée au sort.
 *
 * Réglages : section « relics » de config.yml (page « Reliques de la Mort » des paramètres du lobby).
 */
public final class Relics {

    private Relics() {}

    enum Where {NONE, CHEST, GROUND, PLAYER}

    private static final class State {
        Where where = Where.NONE;
        /** Coffre (CHEST) et structure qui le contient. */
        Location chest;
        String structure;
        /** Objet au sol (GROUND), sa dernière position connue et son halo. */
        UUID item;
        Location lastLoc;
        ItemDisplay halo;
        /** Porteur (PLAYER). */
        UUID holder;
        /** Déjà trouvée une fois (la première annonce dit « trouvée », les suivantes « ramassée »). */
        boolean found;
        /** Relevés successifs où la relique n'a pas été vue là où on l'attendait. */
        int missing;
    }

    private static final TextColor TEXT = TextColor.color(0xD8D2C4);
    private static final TextColor DARK = TextColor.color(0x8A8D93);
    private static final TextColor ERROR = TextColor.color(255, 150, 150);
    private static final NamespacedKey HALO_MODEL = new NamespacedKey("skydefender", "fx/relic_halo");

    private static final Map<Relic, State> states = new EnumMap<>(Relic.class);
    /** Coffres dont la table de loot n'a pas encore été tirée : la relique s'ajoute au loot (LootGenerateEvent). */
    private static final Map<String, Relic> pendingLoot = new HashMap<>();
    /** Jeton de la partie en cours (null : pas de reliques en jeu). */
    private static String token;
    private static UUID master;
    private static UUID lastElderHolder;

    /** Porteurs de la cape et fin du délai d'attaque après l'avoir retirée. */
    private static final Set<UUID> wearing = new HashSet<>();
    private static final Map<UUID, Long> attackBlockedUntil = new HashMap<>();
    /** Joueur qui vient de jeter la Baguette de Sureau depuis son inventaire (tick du clic). */
    private static final Map<UUID, Integer> inventoryDrop = new HashMap<>();

    private static int ticks;

    // ── Réglages ─────────────────────────────────────────────────────────────

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    public static boolean enabled() {
        return cfg().getBoolean("relics.enabled", true);
    }

    private static double elderCooldownFactor() {
        double pct = Math.max(0, Math.min(95, cfg().getDouble("relics.elder-wand.cooldown-reduction", 30)));
        return 1 - pct / 100.0;
    }

    private static double elderDamageFactor() {
        return 1 + Math.max(0, cfg().getDouble("relics.elder-wand.damage-bonus", 15)) / 100.0;
    }

    private static long cloakAttackDelayMs() {
        return (long) (1000 * Math.max(0, cfg().getDouble("relics.invisibility-cloak.attack-delay", 1)));
    }

    /** Vrai si des reliques sont en jeu (partie en cours, reliques activées à son lancement). */
    static boolean active() {
        return token != null && SkyDefender.game().isPlaying();
    }

    // ── Cycle de vie ─────────────────────────────────────────────────────────

    /** Démarrage du plugin : tâche de suivi et filtre de la cape sur les joueurs déjà connectés. */
    public static void init(Plugin plugin) {
        for (Player p : Bukkit.getOnlinePlayers()) CloakVisibility.inject(p);
        Bukkit.getScheduler().runTaskTimer(plugin, Relics::tick, 1L, 1L);
    }

    /** Arrêt du plugin. */
    public static void shutdown() {
        stop();
        for (Player p : Bukkit.getOnlinePlayers()) CloakVisibility.uninject(p);
    }

    /** Lancement d'une partie (GameManager#begin) : cache les trois reliques. */
    public static void start() {
        stop();
        if (!enabled()) return;
        token = UUID.randomUUID().toString();
        for (Relic r : Relic.values()) states.put(r, new State());
        placeAll();
    }

    /** Fin de partie, arrêt : plus aucune relique en jeu. */
    public static void stop() {
        Shades.clearAll();
        for (State s : states.values()) {
            if (s.halo != null && s.halo.isValid()) s.halo.remove();
            if (s.where == Where.GROUND && s.item != null && Bukkit.getEntity(s.item) instanceof Item it) it.remove();
        }
        // Carte gardée d'un test à l'autre : une Relique jamais trouvée ne reste pas dans son coffre
        if (!MapTemplate.resetOnStart())
            states.forEach((r, s) -> {
                if (s.where == Where.CHEST && s.chest != null) takeFromChest(r, s.chest.getBlock());
            });
        for (UUID id : wearing) {
            Player p = Bukkit.getPlayer(id);
            if (p != null) removeInvisibility(p);
        }
        Player m = master == null ? null : Bukkit.getPlayer(master);
        if (m != null) m.setGlowing(false);
        CloakVisibility.clear();
        wearing.clear();
        attackBlockedUntil.clear();
        inventoryDrop.clear();
        pendingLoot.clear();
        states.clear();
        terrified.clear();
        master = null;
        lastElderHolder = null;
        token = null;
    }

    // ── Placement dans les coffres ───────────────────────────────────────────

    private static String key(Block b) {
        return b.getWorld().getName() + ":" + b.getX() + ":" + b.getY() + ":" + b.getZ();
    }

    private static boolean insideBorder(Location l, double margin) {
        return Borders.isInside(l, margin);
    }

    private static void placeAll() {
        for (Relic r : Relic.values()) {
            if (!hide(r, null, false)) {
                SkyDefender.inst.getLogger().warning("Reliques : aucun coffre libre pour " + r.name
                        + " (liste « coffres » de skydefender_map.yml vide ou coffres disparus).");
            }
        }
    }

    /** Structures qui contiennent déjà une relique. */
    private static Set<String> occupiedStructures(Relic except) {
        Set<String> used = new HashSet<>();
        for (Map.Entry<Relic, State> e : states.entrySet())
            if (e.getKey() != except && e.getValue().where == Where.CHEST && e.getValue().structure != null)
                used.add(e.getValue().structure);
        return used;
    }

    /**
     * Cache la relique dans un coffre d'une structure tirée au sort, différente de celles qui en contiennent
     * déjà une. Les structures dont un coffre est dans la bordure passent d'abord ; s'il n'y en a pas assez,
     * on prend aussi les autres, sauf si {@code insideOnly}. {@code avoid} : structure à éviter si possible (celle
     * d'où elle vient).
     */
    private static boolean hide(Relic r, String avoid, boolean insideOnly) {
        List<MapConfig.LootChest> chests = SkyDefender.map().lootChests();
        Map<String, List<MapConfig.LootChest>> byStructure = new LinkedHashMap<>();
        for (MapConfig.LootChest c : chests) byStructure.computeIfAbsent(c.structure(), k -> new ArrayList<>()).add(c);

        Set<String> used = occupiedStructures(r);
        List<String> structures = new ArrayList<>(byStructure.keySet());
        structures.removeAll(used);
        Collections.shuffle(structures);
        // dans la bordure d'abord, puis celle d'où vient la relique en dernier (tri stable : le hasard reste)
        structures.sort(Comparator.comparing((String s) -> byStructure.get(s).stream().noneMatch(c -> insideBorder(c.location(), 2)))
                .thenComparing(s -> s.equals(avoid)));

        for (String structure : structures) {
            List<MapConfig.LootChest> list = new ArrayList<>(byStructure.get(structure));
            Collections.shuffle(list);
            list.sort(Comparator.comparing(c -> !insideBorder(c.location(), 2)));
            for (MapConfig.LootChest c : list) {
                if (insideOnly && !insideBorder(c.location(), 2)) break;
                if (putInChest(r, c)) return true;
            }
        }
        return false;
    }

    private static boolean putInChest(Relic r, MapConfig.LootChest c) {
        Block b = c.location().getBlock();
        BlockState bs = b.getState(false);
        if (!(bs instanceof Container container)) return false;
        State s = states.get(r);

        if (bs instanceof Lootable lootable && lootable.getLootTable() != null) {
            // Loot pas encore tiré : on ne touche pas à l'inventaire (y accéder tirerait le loot tout de suite).
            // La relique s'ajoutera au loot quand le coffre sera ouvert, cassé ou vidé par un entonnoir.
            pendingLoot.put(key(b), r);
        } else {
            Inventory inv = container.getInventory();
            List<Integer> free = new ArrayList<>();
            for (int i = 0; i < inv.getSize(); i++)
                if (inv.getItem(i) == null || inv.getItem(i).getType().isAir()) free.add(i);
            if (free.isEmpty()) return false;
            inv.setItem(free.get(ThreadLocalRandom.current().nextInt(free.size())), r.create(token));
        }
        clearGround(s);
        s.where = Where.CHEST;
        s.chest = b.getLocation();
        s.structure = c.structure();
        s.holder = null;
        s.missing = 0;
        return true;
    }

    /** Le loot d'un coffre est tiré : s'il cache une relique, elle s'y ajoute (sans remplacer le loot). */
    static void onLootGenerate(org.bukkit.event.world.LootGenerateEvent e) {
        if (!(e.getInventoryHolder() instanceof BlockInventoryHolder holder)) return;
        Relic r = pendingLoot.remove(key(holder.getBlock()));
        if (r == null || !active()) return;
        State s = states.get(r);
        if (s == null || s.where != Where.CHEST) return;
        e.getLoot().add(r.create(token));
    }

    /** La relique est retirée du jeu (vide, hors bordure, disparue) : elle retourne dans un coffre. */
    private static void rehide(Relic r, boolean announce) {
        State s = states.get(r);
        String from = s.structure;
        clearGround(s);
        if (s.chest != null) pendingLoot.remove(key(s.chest.getBlock()));
        s.where = Where.NONE;
        s.holder = null;
        s.chest = null;
        s.structure = null;
        if (!hide(r, from, false)) {
            SkyDefender.inst.getLogger().warning("Reliques : impossible de recacher " + r.name + " (aucun coffre libre).");
            return;
        }
        if (announce)
            broadcast(Component.text(r.title + " s'est volatilisée… elle repose de nouveau au fond d'un coffre.", TEXT));
    }

    // ── Au sol ───────────────────────────────────────────────────────────────

    private static void clearGround(State s) {
        if (s.halo != null && s.halo.isValid()) s.halo.remove();
        s.halo = null;
        if (s.where == Where.GROUND && s.item != null && Bukkit.getEntity(s.item) instanceof Item it && it.isValid())
            it.remove();
        s.item = null;
    }

    /** Une relique vient d'apparaître au sol (jetée, tombée d'un coffre cassé, d'un joueur mort…). */
    static void registerGround(Item item) {
        Relic r = Relic.of(item.getItemStack());
        if (r == null || !item.isValid()) return;
        if (!active() || !token.equals(Relic.tokenOf(item.getItemStack()))) {
            item.remove();
            return;
        }
        State s = states.get(r);
        if (s.where == Where.GROUND && item.getUniqueId().equals(s.item)) return;
        clearGround(s);
        if (s.chest != null) pendingLoot.remove(key(s.chest.getBlock()));
        s.where = Where.GROUND;
        s.item = item.getUniqueId();
        s.lastLoc = item.getLocation();
        s.holder = null;
        s.chest = null;
        s.structure = null;
        s.missing = 0;

        item.setInvulnerable(true);        // feu, lave, cactus, explosions
        item.setUnlimitedLifetime(true);   // jamais de disparition au bout de 5 minutes
        item.setCanMobPickup(false);
        item.setGlowing(true);
        item.setPersistent(true);
        spawnHalo(s, item);
    }

    private static void spawnHalo(State s, Item item) {
        if (s.halo != null && s.halo.isValid()) return;
        ItemStack model = new ItemStack(Material.PAPER);
        ItemMeta meta = model.getItemMeta();
        meta.setItemModel(HALO_MODEL);
        model.setItemMeta(meta);
        s.halo = item.getWorld().spawn(haloSpot(item), ItemDisplay.class, d -> {
            d.setPersistent(false);
            d.setItemStack(model);
            d.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.NONE);
            d.setBrightness(new Display.Brightness(15, 15));
            d.setTeleportDuration(2);
            d.setViewRange(1.5f);
        });
    }

    /** Le modèle du halo est centré sur l'entité : son anneau (bas du modèle) se pose au niveau de l'objet. */
    private static Location haloSpot(Item item) {
        Location l = item.getLocation();
        l.setYaw(0);
        l.setPitch(0);
        return l.add(0, 0.49, 0);
    }

    // ── Suivi (chaque tick) ──────────────────────────────────────────────────

    private static void tick() {
        ticks++;
        for (Player p : Bukkit.getOnlinePlayers())
            Safe.run("Cape, vue d'un joueur", () -> CloakVisibility.updateViewer(p, seesTruth(p)));

        if (token != null && !SkyDefender.game().isPlaying()) {
            stop();
            return;
        }
        if (!active()) return;

        Safe.run("ombres", () -> Shades.tick(ticks));
        Safe.run("Cape", () -> tickCloaks());
        Safe.run("halos des Reliques", () -> tickHalos());
        if (ticks % 5 == 0) {
            Safe.run("porteurs des Reliques", () -> scanHolders());
            Safe.run("particules des Reliques", () -> groundParticles());
            Safe.run("Reliques au sol", () -> checkGround());
        }
        if (ticks % 40 == 0) Safe.run("coffres des Reliques", () -> checkChests());
        Safe.run("aura du Maître de la Mort", () -> tickTerror());
    }

    // ── Aura de terreur du Maître de la Mort ─────────────────────────────────

    /** Ennemis pris dans l'aura : fin de l'effet (tick du serveur). Ils ne régénèrent plus jusque-là. */
    private static final Map<UUID, Integer> terrified = new HashMap<>();

    private static double terrorRadius() {
        return Math.max(1, cfg().getDouble("relics.master.terror-radius", 8));
    }

    /** Toutes les 0,5 s : ralentit les ennemis proches du Maître et coupe leur régénération ; particules autour de lui. */
    private static void tickTerror() {
        terrified.values().removeIf(end -> end < ticks);
        Player m = master();
        if (m == null || m.getGameMode() != GameMode.SURVIVAL || m.isDead()) return;

        World w = m.getWorld();
        double r = terrorRadius();
        // Cercle d'âmes au sol, qui tourne lentement
        if (ticks % 4 == 0) {
            for (int i = 0; i < 16; i++) {
                double a = ticks * 0.03 + i * Math.PI / 8;
                w.spawnParticle(Particle.SOUL, m.getLocation().add(Math.cos(a) * r, 0.15, Math.sin(a) * r), 1, 0, 0, 0, 0);
            }
        }
        if (ticks % 10 != 0) return;

        int level = Math.max(0, cfg().getInt("relics.master.terror-slowness", 1) - 1);
        boolean defender = TeamIds.DEFENSEUR.hasPlayer(m.getUniqueId());
        for (Player p : w.getPlayers()) {
            if (p.getGameMode() != GameMode.SURVIVAL || SkyDefender.game().isOut(p)) continue;
            // Tous les autres la craignent, sauf les alliés d'un défenseur (les attaquants, eux, ne sont pas alliés)
            if (defender && TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId())) continue;
            if (!Targeting.canAffect(m, p)) continue;                                // PvP inactif, Protego, tout juste revenu
            if (fr.dravenleroi.skydefender.game.ores.Patronus.isActive(p)) continue; // le Patronus repousse la terreur
            if (p.getLocation().distanceSquared(m.getLocation()) > r * r) continue;

            p.addPotionEffect(new org.bukkit.potion.PotionEffect(org.bukkit.potion.PotionEffectType.SLOWNESS,
                    30, level, false, false, true));
            boolean fresh = !terrified.containsKey(p.getUniqueId());
            terrified.put(p.getUniqueId(), ticks + 30);
            if (fresh) {
                SpellHud.flash(p, Component.text("L'aura du Maître de la Mort vous glace : ralenti, plus de régénération", ERROR));
                p.playSound(p.getLocation(), Sound.PARTICLE_SOUL_ESCAPE, 1f, 0.6f);
            }
        }
    }

    /** Vrai si ce joueur est dans l'aura du Maître de la Mort : sa vie ne remonte plus. */
    public static boolean isTerrified(Player p) {
        Integer end = terrified.get(p.getUniqueId());
        return end != null && end >= ticks && active();
    }

    /** Spectateurs, éliminés, hôtes hors partie : ils voient le porteur de la cape (translucide). */
    private static boolean seesTruth(Player p) {
        if (!SkyDefender.game().isPlaying()) return true;
        if (fr.dravenleroi.skydefender.game.ores.PhilosopherStone.isReviving(p)) return false;   // il va revenir en jeu
        GameMode gm = p.getGameMode();
        return gm == GameMode.SPECTATOR || gm == GameMode.CREATIVE || SkyDefender.game().isOut(p)
                || RespawnScreen.isWaiting(p);
    }

    private static void tickHalos() {
        for (State s : states.values()) {
            if (s.where != Where.GROUND || s.item == null) continue;
            if (!(Bukkit.getEntity(s.item) instanceof Item it) || !it.isValid()) continue;
            if (s.halo == null || !s.halo.isValid()) {
                s.halo = null;
                spawnHalo(s, it);
                continue;
            }
            Location want = haloSpot(it);
            if (s.halo.getWorld() != want.getWorld() || s.halo.getLocation().distanceSquared(want) > 0.0004)
                s.halo.teleport(want);
        }
    }

    private static void groundParticles() {
        Particle.DustOptions gold = new Particle.DustOptions(Color.fromRGB(255, 214, 120), 1.1f);
        for (State s : states.values()) {
            if (s.where != Where.GROUND || s.item == null) continue;
            if (!(Bukkit.getEntity(s.item) instanceof Item it) || !it.isValid()) continue;
            Location l = it.getLocation().add(0, 0.35, 0);
            World w = l.getWorld();
            w.spawnParticle(Particle.END_ROD, l, 1, 0.25, 0.3, 0.25, 0.01);
            w.spawnParticle(Particle.DUST, l, 2, 0.3, 0.25, 0.3, 0, gold);
            w.spawnParticle(Particle.ENCHANT, l.clone().add(0, 0.6, 0), 3, 0.3, 0.3, 0.3, 0.4);
        }
    }

    private static void checkGround() {
        for (Map.Entry<Relic, State> e : states.entrySet()) {
            State s = e.getValue();
            if (s.where != Where.GROUND) continue;
            Entity ent = s.item == null ? null : Bukkit.getEntity(s.item);
            if (ent instanceof Item it && it.isValid()) {
                s.missing = 0;
                s.lastLoc = it.getLocation();
                World w = it.getWorld();
                // dans le vide, ou hors de la bordure : la relique retourne se cacher
                if (it.getY() < w.getMinHeight() || !insideBorder(it.getLocation(), 0))
                    rehide(e.getKey(), true);
                continue;
            }
            Location last = s.lastLoc;
            boolean loaded = last != null && last.getWorld() != null
                    && last.getWorld().isChunkLoaded(last.getBlockX() >> 4, last.getBlockZ() >> 4);
            if (last != null && last.getY() < last.getWorld().getMinHeight() + 2) {
                rehide(e.getKey(), true);   // tombée dans le vide entre deux relevés
            } else if (loaded && ++s.missing >= 3) {
                rehide(e.getKey(), true);   // objet détruit d'une façon ou d'une autre
            }
        }
    }

    /** Coffres : relique toujours là, coffre toujours debout, et dans la bordure (sinon elle change de coffre). */
    private static void checkChests() {
        for (Map.Entry<Relic, State> e : states.entrySet()) {
            State s = e.getValue();
            if (s.where != Where.CHEST || s.chest == null) continue;
            World w = s.chest.getWorld();
            if (w == null) continue;
            if (!w.isChunkLoaded(s.chest.getBlockX() >> 4, s.chest.getBlockZ() >> 4)) {
                if (!insideBorder(s.chest, 0)) moveInside(e.getKey(), s);
                continue;
            }
            Block b = s.chest.getBlock();
            BlockState bs = b.getState(false);
            boolean there;
            if (!(bs instanceof Container c)) there = false;
            else if (pendingLoot.containsKey(key(b)) && bs instanceof Lootable l && l.getLootTable() != null) there = true;
            else there = contains(c.getInventory(), e.getKey());
            if (!there) {
                // prise par un joueur : le relevé des inventaires l'a déjà vue (ou la verra) ; sinon elle est perdue
                if (++s.missing >= 2) rehide(e.getKey(), false);
                continue;
            }
            s.missing = 0;
            if (!insideBorder(s.chest, 0)) moveInside(e.getKey(), s);
        }
    }

    /**
     * La bordure s'est refermée sur le coffre : la relique passe dans un coffre resté dedans, et l'ancien n'en garde pas
     * d'exemplaire. Plus aucun coffre libre dans la bordure : elle reste où elle est.
     */
    private static void moveInside(Relic r, State s) {
        Block old = s.chest.getBlock();
        if (!hide(r, s.structure, true)) return;
        takeFromChest(r, old);
    }

    /** Retire la relique de ce coffre (loot pas encore tiré : elle n'y est pas encore, il n'y a rien à toucher). */
    private static void takeFromChest(Relic r, Block chest) {
        if (pendingLoot.remove(key(chest), r) || !(chest.getState(false) instanceof Container c)) return;
        for (int i = 0; i < c.getInventory().getSize(); i++)
            if (Relic.of(c.getInventory().getItem(i)) == r) c.getInventory().setItem(i, null);
    }

    private static boolean contains(Inventory inv, Relic r) {
        for (ItemStack it : inv.getContents())
            if (Relic.of(it) == r) return true;
        return false;
    }

    // ── Relevé des inventaires ───────────────────────────────────────────────

    private record Found(Player player, int slot) {}   // slot -1 : au curseur

    private static void scanHolders() {
        Map<Relic, List<Found>> found = new EnumMap<>(Relic.class);
        for (Player p : Bukkit.getOnlinePlayers()) {
            PlayerInventory inv = p.getInventory();
            ItemStack[] contents = inv.getContents();
            for (int i = 0; i < contents.length; i++) {
                Relic r = Relic.of(contents[i]);
                if (r == null) continue;
                if (!valid(contents[i], r)) inv.setItem(i, null);
                else found.computeIfAbsent(r, k -> new ArrayList<>()).add(new Found(p, i));
            }
            Relic r = Relic.of(p.getItemOnCursor());
            if (r != null) {
                if (!valid(p.getItemOnCursor(), r)) p.setItemOnCursor(null);
                else found.computeIfAbsent(r, k -> new ArrayList<>()).add(new Found(p, -1));
            }
        }

        for (Relic r : Relic.values()) {
            State s = states.get(r);
            List<Found> list = found.get(r);
            if (list != null && !list.isEmpty()) {
                // un seul exemplaire : on garde celui du porteur connu, sinon le premier vu
                Found keep = list.getFirst();
                for (Found f : list)
                    if (f.player().getUniqueId().equals(s.holder)) keep = f;
                for (Found f : list)
                    if (f != keep) {
                        if (f.slot() < 0) f.player().setItemOnCursor(null);
                        else f.player().getInventory().setItem(f.slot(), null);
                    }
                onHeld(r, keep.player());
            } else if (s.where == Where.PLAYER && ++s.missing >= 3) {
                rehide(r, true);   // disparue de chez son porteur sans passer par le sol
            }
        }

        // Ancien porteur de la Baguette de Sureau : il retrouve la baguette qu'il avait avant
        State elder = states.get(Relic.ELDER_WAND);
        UUID holder = elder.where == Where.PLAYER ? elder.holder : null;
        if (lastElderHolder != null && !lastElderHolder.equals(holder)) {
            Player old = Bukkit.getPlayer(lastElderHolder);
            if (old != null) giveWandBack(old);
        }
        lastElderHolder = holder;
        if (holder != null && Bukkit.getPlayer(holder) instanceof Player h) equipElder(h);

        updateMaster();
    }

    /**
     * Commande d'opérateur (/sd give) : la relique, toujours unique, passe chez ce joueur d'où qu'elle soit (coffre, sol,
     * autre joueur). Annoncée comme une relique trouvée ou ramassée.
     * @return ce qui l'empêche, ou null si elle est donnée
     */
    public static String give(Relic r, Player p) {
        State s = active() ? states.get(r) : null;
        if (s == null) return "Les Reliques de la Mort n'existent que pendant une partie, et si elles sont activées.";
        if (s.where == Where.PLAYER && p.getUniqueId().equals(s.holder)) return p.getName() + " tient déjà " + lower(r.title) + ".";
        if (p.getInventory().firstEmpty() < 0) return "L'inventaire de " + p.getName() + " est plein.";
        if (s.where == Where.CHEST && s.chest != null) takeFromChest(r, s.chest.getBlock());
        if (s.where == Where.PLAYER && s.holder != null && Bukkit.getPlayer(s.holder) instanceof Player old) {
            PlayerInventory inv = old.getInventory();
            for (int i = 0; i < inv.getSize(); i++)
                if (Relic.of(inv.getItem(i)) == r) inv.setItem(i, null);
            if (Relic.of(old.getItemOnCursor()) == r) old.setItemOnCursor(null);
        }
        p.getInventory().addItem(r.create(token));
        onHeld(r, p);   // retire aussi l'exemplaire au sol et son halo
        return null;
    }

    /** Relique de cette partie (sinon : à détruire). */
    private static boolean valid(ItemStack item, Relic r) {
        return token.equals(Relic.tokenOf(item)) && states.get(r) != null;
    }

    private static void onHeld(Relic r, Player p) {
        State s = states.get(r);
        s.missing = 0;
        if (s.where == Where.PLAYER && p.getUniqueId().equals(s.holder)) return;
        Where before = s.where;
        clearGround(s);
        if (s.chest != null) pendingLoot.remove(key(s.chest.getBlock()));
        s.where = Where.PLAYER;
        s.holder = p.getUniqueId();
        s.chest = null;
        s.structure = null;
        if (before == Where.PLAYER) return;   // changement de main annoncé ailleurs (allégeance)

        // Annonce à tout le serveur : jamais qui, jamais où
        broadcast(Component.text(r.title + (s.found ? " a été ramassée…" : " a été trouvée…"), TEXT));
        s.found = true;
        GameSounds.playAll("relic.pickup", Sound.BLOCK_BEACON_ACTIVATE, 0.8f, 1f);
        tell(p, Component.text("Vous tenez " + lower(r.title) + ". ", r.color).decorate(TextDecoration.BOLD)
                .append(Component.text(tip(r), TEXT).decoration(TextDecoration.BOLD, false)));
    }

    private static String lower(String title) {
        return Character.toLowerCase(title.charAt(0)) + title.substring(1);
    }

    private static String tip(Relic r) {
        return switch (r) {
            case ELDER_WAND -> "Elle remplace votre baguette : sorts plus rapides et plus forts. "
                    + "Celui qui vous tuera la recevra.";
            case RESURRECTION_STONE -> "Ceux que vous tuez se relèvent en ombres et combattent à vos côtés "
                    + "(seulement contre ceux que vous combattez).";
            case INVISIBILITY_CLOAK -> "Portez-la à la place du plastron pour devenir invisible "
                    + "(ni coups ni sorts sous la cape).";
        };
    }

    private static void broadcast(Component text) {
        fr.dravenleroi.skydefender.Msg.broadcast(fr.dravenleroi.skydefender.Msg.Tag.RELIC, text.decorate(TextDecoration.ITALIC));
    }

    /** Message personnel au porteur d'une relique : pastille RELIQUE, à la couleur de la relique. */
    private static void tell(Player p, Component text) {
        fr.dravenleroi.skydefender.Msg.send(p, fr.dravenleroi.skydefender.Msg.Tag.RELIC, text);
    }

    // ── Baguette de Sureau ───────────────────────────────────────────────────

    /** La Baguette de Sureau prend la place de la baguette normale ; les autres baguettes disparaissent. */
    private static void equipElder(Player p) {
        PlayerInventory inv = p.getInventory();
        int elderSlot = -1;
        for (int i = 0; i < inv.getSize(); i++)
            if (Relic.of(inv.getItem(i)) == Relic.ELDER_WAND) elderSlot = i;
        if (elderSlot < 0) return;   // au curseur : on attend qu'elle soit posée
        int wandSlot = -1;
        for (int i = 0; i < inv.getSize(); i++) {
            ItemStack it = inv.getItem(i);
            if (i == elderSlot || !CustomItems.is(it, Wand.class) || Relic.of(it) != null) continue;
            if (wandSlot < 0) wandSlot = i;
            else inv.setItem(i, null);
        }
        if (wandSlot >= 0) {
            rememberSwallowed(p);
            ItemStack elder = inv.getItem(elderSlot);
            inv.setItem(elderSlot, null);
            inv.setItem(wandSlot, elder);
        }
    }

    /** La Baguette de Sureau a pris la place d'une baguette fabriquée par ce joueur : elle lui sera rendue. */
    private static void rememberSwallowed(Player p) {
        if (token != null) p.getPersistentDataContainer().set(swallowedKey(), PersistentDataType.STRING, token);
    }

    /** Vrai (une seule fois) si ce joueur doit retrouver la baguette remplacée par la Baguette de Sureau. */
    private static boolean takeSwallowed(Player p) {
        String saved = p.getPersistentDataContainer().get(swallowedKey(), PersistentDataType.STRING);
        p.getPersistentDataContainer().remove(swallowedKey());
        return token != null && token.equals(saved);
    }

    private static NamespacedKey swallowedKey() {
        return new NamespacedKey(SkyDefender.inst, "elder_swallowed_wand");
    }

    /** Rend sa baguette à l'ancien porteur de la Baguette de Sureau, s'il en avait une avant elle. */
    private static void giveWandBack(Player p) {
        if (!SkyDefender.game().isPlaying() || SkyDefender.game().isOut(p) || !takeSwallowed(p)) return;
        for (ItemStack it : p.getInventory().getContents())
            if (CustomItems.is(it, Wand.class)) return;
        if (CustomItems.is(p.getItemOnCursor(), Wand.class)) return;
        Map<Integer, ItemStack> left = p.getInventory().addItem(new Wand().get());
        left.values().forEach(it -> p.getWorld().dropItem(p.getLocation(), it));
    }

    /** La Baguette de Sureau dans la main principale : recharge des sorts réduite (SpellCooldowns). */
    public static double cooldownFactor(Player p) {
        if (!active()) return 1;
        return Relic.of(p.getInventory().getItemInMainHand()) == Relic.ELDER_WAND ? elderCooldownFactor() : 1;
    }

    /** Bonus de dégâts des sorts du porteur de la Baguette de Sureau. */
    static double damageFactor(Player attacker) {
        if (!active()) return 1;
        State s = states.get(Relic.ELDER_WAND);
        return s != null && s.where == Where.PLAYER && attacker.getUniqueId().equals(s.holder) ? elderDamageFactor() : 1;
    }

    /** Jeter la Baguette de Sureau depuis l'inventaire ouvert (Q sur la case, ou hors de la fenêtre). */
    static void markInventoryDrop(Player p) {
        inventoryDrop.put(p.getUniqueId(), Bukkit.getCurrentTick());
    }

    /**
     * Vrai si la baguette jetée est la Baguette de Sureau lâchée depuis l'inventaire : elle tombe au sol au lieu
     * d'ouvrir le menu des sorts (appelé par SpellListener).
     */
    public static boolean allowWandDrop(Player p, ItemStack dropped) {
        if (!active() || Relic.of(dropped) != Relic.ELDER_WAND) return false;
        Integer tick = inventoryDrop.get(p.getUniqueId());
        return tick != null && Bukkit.getCurrentTick() - tick <= 1;
    }

    static void onElderDropped(Player p) {
        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
            if (p.isOnline()) giveWandBack(p);
        });
    }

    /** Ramassage de la Baguette de Sureau : elle prend directement la place de la baguette du joueur. */
    static boolean pickupElder(Player p, Item item) {
        PlayerInventory inv = p.getInventory();
        for (int i = 0; i < inv.getSize(); i++) {
            ItemStack it = inv.getItem(i);
            if (CustomItems.is(it, Wand.class) && Relic.of(it) == null) {
                inv.setItem(i, item.getItemStack());
                item.remove();
                onHeld(Relic.ELDER_WAND, p);
                rememberSwallowed(p);
                equipElder(p);
                p.playSound(p.getLocation(), Sound.ENTITY_ITEM_PICKUP, 0.6f, 1f);
                return true;
            }
        }
        return false;   // pas de baguette : ramassage normal
    }

    // ── Cape d'invisibilité ──────────────────────────────────────────────────

    private static void tickCloaks() {
        long now = System.currentTimeMillis();
        for (Player p : Bukkit.getOnlinePlayers()) {
            GameMode gm = p.getGameMode();
            ItemStack chest = p.getInventory().getChestplate();
            boolean wear = Relic.of(chest) == Relic.INVISIBILITY_CLOAK && !Relic.isWings(chest)
                    && (gm == GameMode.SURVIVAL || gm == GameMode.ADVENTURE);
            if (wear) {
                if (wearing.add(p.getUniqueId())) {
                    CloakVisibility.cloak(p);
                    GameSounds.play(p, "relic.cloak_on", Sound.ITEM_ARMOR_EQUIP_ELYTRA, 0.8f, 1f);
                    SpellHud.flash(p, Component.text("Invisible — sous la cape, ni coups ni sorts", Relic.INVISIBILITY_CLOAK.color));
                }
                loseMobs(p);
                PotionEffect inv = p.getPotionEffect(PotionEffectType.INVISIBILITY);
                if (inv == null || !inv.isInfinite() || inv.hasParticles())
                    p.addPotionEffect(new PotionEffect(PotionEffectType.INVISIBILITY, PotionEffect.INFINITE_DURATION,
                            0, false, false, false));
            } else if (wearing.remove(p.getUniqueId())) {
                removeInvisibility(p);
                attackBlockedUntil.put(p.getUniqueId(), now + cloakAttackDelayMs());
            }
        }
    }

    /** Les créatures qui poursuivaient déjà le porteur de la Cape le perdent de vue. */
    private static void loseMobs(Player p) {
        for (org.bukkit.entity.Mob mob : p.getWorld().getNearbyEntitiesByType(org.bukkit.entity.Mob.class, p.getLocation(), 64)) {
            if (mob instanceof org.bukkit.entity.Warden w && w.getAnger(p) > 0) w.clearAnger(p);
            if (p.equals(mob.getTarget())) {
                mob.setTarget(null);
                mob.getPathfinder().stopPathfinding();
            }
        }
    }

    private static void removeInvisibility(Player p) {
        PotionEffect inv = p.getPotionEffect(PotionEffectType.INVISIBILITY);
        if (inv != null && inv.isInfinite()) p.removePotionEffect(PotionEffectType.INVISIBILITY);
        CloakVisibility.uncloak(p);
    }

    /** Vrai si ce joueur porte la Cape d'invisibilité (il ne peut pas prendre le drapeau). */
    public static boolean isCloaked(Player p) {
        return active() && wearing.contains(p.getUniqueId());
    }

    /** Sous la cape (ou juste après l'avoir retirée) : pas de coup porté à un joueur, pas de sort. */
    public static boolean attackBlocked(Player p) {
        if (!active()) return false;
        if (wearing.contains(p.getUniqueId())) return true;
        Long until = attackBlockedUntil.get(p.getUniqueId());
        return until != null && System.currentTimeMillis() < until;
    }

    /** Appelé avant chaque lancer de sort (SpellListener) : vrai si le sort est refusé. */
    public static boolean blockCast(Player p) {
        if (!attackBlocked(p)) return false;
        SpellHud.flash(p, Component.text(wearing.contains(p.getUniqueId())
                ? "Impossible de lancer un sort sous la Cape d'invisibilité" : "Vous venez de retirer la cape…", ERROR));
        return true;
    }

    static void flashNoAttack(Player p) {
        SpellHud.flash(p, Component.text(wearing.contains(p.getUniqueId())
                ? "Impossible de frapper sous la Cape d'invisibilité" : "Vous venez de retirer la cape…", ERROR));
    }

    // ── Maître de la Mort ────────────────────────────────────────────────────

    private static void updateMaster() {
        UUID m = null;
        State first = states.get(Relic.ELDER_WAND);
        if (first.where == Where.PLAYER && first.holder != null) {
            m = first.holder;
            for (State s : states.values())
                if (s.where != Where.PLAYER || !first.holder.equals(s.holder)) {
                    m = null;
                    break;
                }
        }
        if (m != null && m.equals(master)) {
            Player p = Bukkit.getPlayer(m);
            if (p != null && !p.isGlowing()) p.setGlowing(true);   // surbrillance en continu
            return;
        }
        if (master != null) {
            Player old = Bukkit.getPlayer(master);
            if (old != null) {
                old.setGlowing(false);
                CloakVisibility.setGlowAllowed(old, false);
            }
        }
        master = m;
        if (m == null) return;
        Player p = Bukkit.getPlayer(m);
        if (p == null) return;
        p.setGlowing(true);
        CloakVisibility.setGlowAllowed(p, true);   // sa lueur se voit même sous la cape
        broadcast(Component.text("Les trois Reliques sont réunies : un sorcier est devenu le Maître de la Mort…", Relic.ELDER_WAND.color));
        GameSounds.playAll("relic.master", Sound.ENTITY_WITHER_SPAWN, 0.8f, 0.8f);
        tell(p, Component.text("Vous êtes le Maître de la Mort. Tous vous voient briller tant que vous gardez les trois Reliques.",
                Relic.ELDER_WAND.color));
        tell(p, Component.text("Aura de terreur : à moins de " + (int) Math.round(terrorRadius())
                + " blocs, vos ennemis sont ralentis et ne régénèrent plus.", Relic.ELDER_WAND.color));
    }

    /** Maître de la Mort actuel (porteur des trois reliques), ou null. */
    public static Player master() {
        return master == null ? null : Bukkit.getPlayer(master);
    }

    /** Porteur actuel de la Pierre de Résurrection (connecté, en jeu), ou null. */
    static Player stoneHolder() {
        if (!active()) return null;
        State s = states.get(Relic.RESURRECTION_STONE);
        if (s == null || s.where != Where.PLAYER || s.holder == null) return null;
        Player p = Bukkit.getPlayer(s.holder);
        return p != null && p.getGameMode() == GameMode.SURVIVAL && !p.isDead() ? p : null;
    }

    // ── Mort ─────────────────────────────────────────────────────────────────

    /**
     * Mort d'un porteur : la Baguette de Sureau passe au joueur crédité du kill (kills
     * indirects compris), sinon tombe au sol ; la cape tombe au sol. Le mort retrouve la baguette qu'il avait avant.
     */
    static void onDeathDrops(PlayerDeathEvent e) {
        if (!active()) return;
        Player p = e.getPlayer();
        Location death = p.getLocation();
        e.getDrops().removeIf(Relic::isRelic);

        List<ItemStack> lost = new ArrayList<>();
        PlayerInventory inv = p.getInventory();
        for (int i = 0; i < inv.getSize(); i++) {
            ItemStack it = inv.getItem(i);
            Relic r = Relic.of(it);
            if (r == null) continue;
            inv.setItem(i, r == Relic.ELDER_WAND && takeSwallowed(p) ? new Wand().get() : null);
            if (valid(it, r)) lost.add(it);
        }
        ItemStack cursor = p.getItemOnCursor();
        if (Relic.of(cursor) != null) {
            p.setItemOnCursor(null);
            if (valid(cursor, Relic.of(cursor))) lost.add(cursor);
        }
        if (lost.isEmpty()) return;

        Player killer = GamePlayerInteracts.creditedKiller(e);
        for (ItemStack it : lost) {
            Relic r = Relic.of(it);
            if (r == Relic.ELDER_WAND && killer != null && killer.isOnline() && !SkyDefender.game().isOut(killer)) {
                giveElder(killer, it);
                continue;
            }
            dropAt(r, it, death);
        }
    }

    /** Allégeance : la Baguette de Sureau va directement au vainqueur, à la place de sa baguette. */
    private static void giveElder(Player killer, ItemStack elder) {
        State s = states.get(Relic.ELDER_WAND);
        clearGround(s);
        s.where = Where.PLAYER;
        s.holder = killer.getUniqueId();
        s.missing = 0;
        s.found = true;
        PlayerInventory inv = killer.getInventory();
        boolean placed = false;
        for (int i = 0; i < inv.getSize() && !placed; i++) {
            ItemStack it = inv.getItem(i);
            if (CustomItems.is(it, Wand.class) && Relic.of(it) == null) {
                inv.setItem(i, elder);
                rememberSwallowed(killer);
                placed = true;
            }
        }
        if (!placed && !inv.addItem(elder).isEmpty()) {
            dropAt(Relic.ELDER_WAND, elder, killer.getLocation());
            return;
        }
        equipElder(killer);
        broadcast(Component.text(Relic.ELDER_WAND.title + " a changé d'allégeance…", Relic.ELDER_WAND.color));
        GameSounds.play(killer, "relic.pickup", Sound.BLOCK_BEACON_ACTIVATE, 0.8f, 1.2f);
        tell(killer, Component.text("La Baguette de Sureau vous reconnaît pour maître : elle remplace votre baguette.",
                Relic.ELDER_WAND.color));
    }

    /** Pose la relique au sol (ou la recache aussitôt si l'endroit est dans le vide ou hors de la bordure). */
    private static void dropAt(Relic r, ItemStack it, Location l) {
        State s = states.get(r);
        if (l.getY() < l.getWorld().getMinHeight() + 1 || !insideBorder(l, 0)) {
            s.where = Where.NONE;
            rehide(r, true);
            return;
        }
        Item item = l.getWorld().dropItemNaturally(l, it);
        registerGround(item);
    }

    // ── Connexions ───────────────────────────────────────────────────────────

    static void onJoin(Player p) {
        CloakVisibility.inject(p);
    }

    /** Un joueur part : ses reliques restent en jeu (posées à ses pieds) et il quitte la cape. */
    static void onQuit(Player p) {
        if (wearing.remove(p.getUniqueId())) removeInvisibility(p);
        CloakVisibility.forget(p);
        if (!active()) return;
        // Pendant le retour de sa Pierre philosophale, il est attaché haut dans le ciel : ses Reliques tombent là où il est mort
        Location at = fr.dravenleroi.skydefender.game.ores.PhilosopherStone.deathPlace(p);
        if (at == null) at = p.getLocation();
        PlayerInventory inv = p.getInventory();
        for (int i = 0; i < inv.getSize(); i++) {
            ItemStack it = inv.getItem(i);
            Relic r = Relic.of(it);
            if (r == null) continue;
            inv.setItem(i, r == Relic.ELDER_WAND && takeSwallowed(p) ? new Wand().get() : null);
            if (valid(it, r)) dropAt(r, it, at);
        }
        ItemStack cursor = p.getItemOnCursor();
        if (Relic.of(cursor) != null) {
            p.setItemOnCursor(null);
            if (valid(cursor, Relic.of(cursor))) dropAt(Relic.of(cursor), cursor, at);
        }
        if (p.getUniqueId().equals(master)) {
            p.setGlowing(false);
            master = null;
        }
    }

    /** Une relique peut-elle être ramassée par ce joueur ? (pas par un spectateur ni pendant son retour) */
    static boolean canPickup(Player p) {
        GameMode gm = p.getGameMode();
        return active() && (gm == GameMode.SURVIVAL || gm == GameMode.ADVENTURE) && !SkyDefender.game().isOut(p);
    }

    static void onPickedUp(Player p, Relic r) {
        if (active()) onHeld(r, p);
    }
}
