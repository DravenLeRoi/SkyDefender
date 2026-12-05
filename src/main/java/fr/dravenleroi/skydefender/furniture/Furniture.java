package fr.dravenleroi.skydefender.furniture;

import fr.dravenleroi.skydefender.game.ores.OreGenerator;
import fr.dravenleroi.skydefender.GameState;
import fr.dravenleroi.skydefender.MapTemplate;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.YamlFile;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.data.type.Light;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Interaction;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.entity.Pose;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.util.Transformation;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.logging.Level;

/**
 * Objets 3D de décoration (meubles) posés dans la carte.
 *
 * Un meuble posé, c'est : une ItemDisplay qui porte le modèle du pack ({@code skydefender:furniture/<id>}), une ou
 * plusieurs entités Interaction (zones de clic), et parfois des blocs invisibles (cases solides) ou un bloc de
 * lumière. Toutes ces entités portent le même identifiant de groupe ; l'ItemDisplay garde aussi le type, la
 * position, l'orientation et les blocs posés, pour pouvoir tout retirer proprement. Elles sont sauvegardées avec
 * la carte : elles entrent dans le modèle ({@link MapTemplate}) quand on quitte le mode édition.
 *
 * Repère : la face avant d'un modèle regarde vers -z, et une ItemDisplay affiche son objet retourné d'un demi-tour ;
 * un meuble d'orientation {@code yaw} présente donc sa face avant dans la direction de ce yaw (0 = sud, 90 = ouest).
 *
 * Trois façons de poser : le panel « Objets 3D » du mode édition ({@link FurnitureMenu}), le fichier
 * {@code plugins/SkyDefender/furniture_import.yml} (appliqué au démarrage ou depuis le panel, voir
 * {@link #importFile}), et {@link #place} depuis le code. Le fichier {@code furniture_placed.yml} tient la liste de
 * tout ce qui est posé : elle sert à tout reposer quand le modèle de carte est refait depuis une nouvelle carte.
 */
public final class Furniture {

    private Furniture() {}

    public static final NamespacedKey GROUP = new NamespacedKey("skydefender", "furniture");
    public static final NamespacedKey DATA = new NamespacedKey("skydefender", "furniture_data");
    public static final NamespacedKey ITEM = new NamespacedKey("skydefender", "furniture_item");
    public static final NamespacedKey SET = new NamespacedKey("skydefender", "furniture_set");
    public static final String SEAT_TAG = "skydefender_seat";
    public static final String IMPORT_FILE = "furniture_import.yml";
    private static final String REGISTRY_FILE = "furniture_placed.yml";
    private static final String BLOCKS_FILE = "furniture_blocks.yml";
    /** Présent tant que le modèle de carte, refait, n'a pas été enregistré avec ses objets 3D. */
    private static final String PENDING_FILE = "meubles_a_reposer.txt";

    /** Retouche de blocs demandée par le fichier d'import (ancien meuble en blocs à retirer, par exemple). */
    record BlockEdit(int x0, int y0, int z0, int x1, int y1, int z1, String data) {
        String line() {
            return x0 + "," + y0 + "," + z0 + "," + x1 + "," + y1 + "," + z1 + ";" + data;
        }

        static BlockEdit of(String line) {
            try {
                String[] f = line.split(";", 2);
                String[] c = f[0].split(",");
                return new BlockEdit(Integer.parseInt(c[0]), Integer.parseInt(c[1]), Integer.parseInt(c[2]),
                        Integer.parseInt(c[3]), Integer.parseInt(c[4]), Integer.parseInt(c[5]), f[1]);
            } catch (RuntimeException e) {
                return null;
            }
        }
    }

    /** Un meuble posé, relu sur son ItemDisplay. */
    public record Placed(String group, FurnitureType type, World world, double x, double y, double z, float yaw,
                         List<int[]> blocks) {
        public Location anchor() {
            return new Location(world, x, y, z);
        }
    }

    /** Une pose demandée (fichier d'import, registre). */
    public record Order(String type, double x, double y, double z, float yaw) {}

    /** groupe → « type;x;y;z;yaw » de tout ce qui est posé. */
    private static final Map<String, String> registry = new LinkedHashMap<>();
    private static boolean registryHold = false;
    /** « groupe:numéro d'assise » → siège occupé. */
    private static final Map<String, Entity> seats = new HashMap<>();
    private static boolean importing = false;
    /** À faire une fois le modèle de carte enregistré avec ce qui vient d'être posé (classer le fichier d'import…). */
    private static final List<Runnable> awaitingSave = new ArrayList<>();

    // ── Démarrage / arrêt ────────────────────────────────────────────────────

    public static void init(SkyDefender plugin) {
        FurnitureType.load();
        loadRegistry();
        plugin.getServer().getPluginManager().registerEvents(new FurnitureListener(), plugin);
        // Sièges abandonnés (joueur téléporté, mort…)
        Bukkit.getScheduler().runTaskTimer(plugin, Furniture::sweepSeats, 40L, 40L);
        FurniturePreview.start(plugin);
        // Meubles des morceaux déjà chargés (rechargement à chaud) ; les autres sont réglés à leur chargement
        for (World w : Bukkit.getWorlds()) retuneAll(w.getEntities());
        Bukkit.getScheduler().runTaskTimer(plugin, Furniture::showZonesToEditors, 20L, 20L);
        Bukkit.getScheduler().runTaskTimer(plugin, FurnitureDetail::tick, 20L, 20L);
        // Après le démarrage du serveur : meubles à reposer sur un modèle refait, puis fichier d'import en attente
        if (MapTemplate.wasRebuilt()) markPending();
        Bukkit.getScheduler().runTask(plugin, () -> {
            if (MapTemplate.isActive() && pendingFile().isFile()) replay();
            else importPending();
        });
    }

    private static File pendingFile() {
        return new File(SkyDefender.inst.getDataFolder(), PENDING_FILE);
    }

    /** Gardé sur le disque : si le serveur s'arrête avant la fin, les objets sont reposés au démarrage suivant. */
    private static void markPending() {
        try {
            Files.writeString(pendingFile().toPath(), "Le modèle de carte a été refait : les objets 3D de " + REGISTRY_FILE
                    + " sont à y reposer.\nLe plugin efface ce fichier une fois la carte enregistrée avec eux.\n");
        } catch (IOException e) {
            SkyDefender.inst.getLogger().log(Level.WARNING, PENDING_FILE + " n'a pas pu être écrit", e);
        }
    }

    /** Repose tout ce que tient le registre sur un modèle de carte refait, qui n'a pas encore été enregistré avec. */
    private static void replay() {
        if (OreGenerator.hasOres()) {
            OreGenerator.revert(null, Furniture::replay);
            return;
        }
        List<BlockEdit> edits = loadBlockEdits();
        List<Order> again = registry.values().stream().map(Furniture::order).filter(o -> o != null).toList();
        if (again.isEmpty() && edits.isEmpty()) {
            pendingFile().delete();
            importPending();
            return;
        }
        SkyDefender.inst.getLogger().info("Modèle de carte refait : " + again.size() + " objet(s) 3D à reposer depuis " + REGISTRY_FILE
                + ", " + edits.size() + " retouche(s) de blocs à rejouer.");
        apply(edits, false, List.of(), again, msg -> SkyDefender.inst.getLogger().info(msg), () -> pendingFile().delete(),
                Furniture::importPending);
    }

    /** Le modèle de carte vient d'être enregistré, par un import ou en quittant le mode édition : ce qui l'attendait est fini. */
    public static void templateSaved() {
        List<Runnable> done = List.copyOf(awaitingSave);
        awaitingSave.clear();
        done.forEach(Runnable::run);
    }

    private static void importPending() {
        if (importFile().isFile())
            importFile(msg -> SkyDefender.inst.getLogger().info(msg));
    }

    public static void shutdown() {
        FurniturePreview.clearAll();
        FurnitureDetail.shutdown();
        // Zones de clic montrées aux éditeurs : rendues à leur état caché
        for (Map.Entry<UUID, Set<UUID>> en : shownZones.entrySet()) {
            Player p = Bukkit.getPlayer(en.getKey());
            if (p == null) continue;
            for (UUID id : en.getValue()) {
                Entity e = Bukkit.getEntity(id);
                if (e != null) p.hideEntity(SkyDefender.inst, e);
            }
        }
        shownZones.clear();
        for (Entity seat : new ArrayList<>(seats.values())) {
            for (Entity rider : seat.getPassengers())
                if (rider instanceof Player player) standUp(player);   // sinon il reste couché, plugin rechargé
            seat.remove();
        }
        seats.clear();
    }

    // ── Objets ───────────────────────────────────────────────────────────────

    /** Objet qui porte le modèle du meuble (affiché par l'ItemDisplay, ou tenu par un éditeur pour le poser). */
    public static ItemStack item(FurnitureType type) {
        ItemStack it = new ItemStack(Material.PAPER);
        ItemMeta meta = it.getItemMeta();
        meta.setItemModel(new NamespacedKey("skydefender", "furniture/" + type.id()));
        meta.getPersistentDataContainer().set(ITEM, PersistentDataType.STRING, type.id());
        it.setItemMeta(meta);
        return it;
    }

    public static FurnitureType typeOf(ItemStack item) {
        if (item == null || !item.hasItemMeta()) return null;
        return FurnitureType.get(item.getItemMeta().getPersistentDataContainer().get(ITEM, PersistentDataType.STRING));
    }

    /** Objet tenu par un éditeur pour poser un ensemble : il montre le meuble principal de l'ensemble. */
    public static ItemStack setItem(FurnitureSet set) {
        ItemStack it = new ItemStack(Material.PAPER);
        ItemMeta meta = it.getItemMeta();
        meta.setItemModel(new NamespacedKey("skydefender", "furniture/" + set.icon().id()));
        meta.getPersistentDataContainer().set(SET, PersistentDataType.STRING, set.id());
        it.setItemMeta(meta);
        return it;
    }

    public static FurnitureSet setOf(ItemStack item) {
        if (item == null || !item.hasItemMeta()) return null;
        return FurnitureSet.get(item.getItemMeta().getPersistentDataContainer().get(SET, PersistentDataType.STRING));
    }

    /** Identifiant de groupe d'une entité de meuble, ou null. */
    public static String group(Entity e) {
        return e == null ? null : e.getPersistentDataContainer().get(GROUP, PersistentDataType.STRING);
    }

    // ── Géométrie ────────────────────────────────────────────────────────────

    /** Décalage monde (x, z) d'un point du modèle (mx, mz en blocs) pour un meuble d'orientation yaw. */
    public static double[] offset(double mx, double mz, float yaw) {
        double r = Math.toRadians(yaw), c = Math.cos(r), s = Math.sin(r);
        return new double[]{-mx * c + mz * s, -mx * s - mz * c};
    }

    static float wrap(float yaw) {
        while (yaw > 180) yaw -= 360;
        while (yaw <= -180) yaw += 360;
        return yaw;
    }

    static float snap(float yaw, float step) {
        return wrap(Math.round(yaw / step) * step);
    }

    static double eighth(double v) {
        return Math.round(v * 8) / 8.0;
    }

    /**
     * Où tombe un meuble posé par un éditeur qui vise la face {@code face} du bloc {@code clicked} (point visé
     * {@code point}, facultatif) : x, y, z, yaw. Le meuble fait face au joueur ; un objet mural tourne le dos au mur.
     * Accroupi : placement fin, au huitième de bloc et par pas de 22,5°. Sert à la pose comme à l'aperçu.
     */
    public static double[] aim(Player player, FurnitureType.Mount mount, Block clicked, BlockFace face, Location point) {
        Block cell = clicked.getRelative(face);
        boolean fine = player.isSneaking();
        boolean side = face.getModY() == 0 && (face.getModX() != 0 || face.getModZ() != 0);
        double x = cell.getX() + 0.5, y = cell.getY(), z = cell.getZ() + 0.5;
        float yaw;
        if (mount == FurnitureType.Mount.WALL && side)
            yaw = (float) Math.toDegrees(Math.atan2(-face.getModX(), face.getModZ()));   // dos au mur cliqué
        else
            yaw = snap(player.getLocation().getYaw() + 180f, fine ? 22.5f : 45f);        // face au joueur
        if (fine && point != null) {
            if (!side) {                      // sol ou plafond : à l'endroit visé
                x = eighth(point.getX());
                z = eighth(point.getZ());
            } else {                          // mur : on glisse le long du mur, et en hauteur pour un objet mural
                if (face.getModX() != 0) z = eighth(point.getZ());
                else x = eighth(point.getX());
                if (mount == FurnitureType.Mount.WALL) y = eighth(point.getY() - 0.5);
            }
        }
        return new double[]{x, y, z, yaw};
    }

    private static boolean onGrid(double x, double y, double z, float yaw) {
        double quarter = Math.abs(yaw / 90.0 - Math.rint(yaw / 90.0));
        return quarter < 0.01 && Math.abs(x - Math.floor(x) - 0.5) < 0.01 && Math.abs(z - Math.floor(z) - 0.5) < 0.01
                && Math.abs(y - Math.rint(y)) < 0.01;
    }

    // ── Pose ─────────────────────────────────────────────────────────────────

    /**
     * Pose un meuble. (x, z) : centre de la case d'origine du meuble ; y : sol ; yaw : direction de la face avant
     * (0 = sud, 90 = ouest, 180 = nord, -90 = est). Les cases solides ne sont posées que si le meuble est droit sur
     * la grille (centre de bloc, y entier, quart de tour).
     * @return l'identifiant de groupe du meuble posé
     */
    public static String place(World w, FurnitureType t, double x, double y, double z, float yaw) {
        String gid = UUID.randomUUID().toString();
        List<int[]> blocks = new ArrayList<>();
        if (!t.cells().isEmpty() && onGrid(x, y, z, yaw)) {
            for (int[] cell : t.cells()) {
                double[] o = offset(cell[0], cell[2], yaw);
                Block b = w.getBlockAt((int) Math.floor(x + o[0]), (int) Math.rint(y) + cell[1], (int) Math.floor(z + o[1]));
                if (!b.getType().isAir()) continue;
                b.setType(Material.BARRIER, false);
                blocks.add(new int[]{b.getX(), b.getY(), b.getZ()});
            }
        }
        int[] lit = light(w, t, x, y, z, yaw);
        if (lit != null) blocks.add(lit);

        String data = data(t, x, y, z, yaw, blocks);
        w.spawn(new Location(w, x, y, z, yaw, 0), ItemDisplay.class, d -> {
            d.setItemStack(item(t));
            d.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.NONE);
            // Le centre (8, 8, 8) du modèle tombe sur l'entité : on le remonte d'un demi-bloc pour poser le modèle au sol
            d.setTransformation(new Transformation(new Vector3f(0, 0.5f, 0), new Quaternionf(), new Vector3f(1, 1, 1), new Quaternionf()));
            tune(d, t);
            d.setPersistent(true);
            d.getPersistentDataContainer().set(GROUP, PersistentDataType.STRING, gid);
            d.getPersistentDataContainer().set(DATA, PersistentDataType.STRING, data);
        });
        for (double[] h : t.hitboxes()) {
            double[] o = offset(h[0], h[2], yaw);
            w.spawn(new Location(w, x + o[0], y + h[1], z + o[1]), Interaction.class, i -> {
                i.setInteractionWidth((float) h[3]);
                i.setInteractionHeight((float) h[4]);
                i.setResponsive(true);
                i.setPersistent(true);
                i.getPersistentDataContainer().set(GROUP, PersistentDataType.STRING, gid);
                zone(i, t);
            });
        }
        for (Entity e : w.getNearbyEntities(new Location(w, x, y, z), 4, 4, 4, e -> gid.equals(group(e)))) FurnitureDetail.apply(e, t);
        registry.put(gid, registryLine(t.id(), x, y, z, yaw));
        saveRegistry();
        return gid;
    }

    // ── Affichage : distance selon la taille, masquage hors champ ────────────

    /** Marge ajoutée autour des zones de clic pour être sûr de contenir tout le modèle (blocs). */
    private static final double CULL_MARGIN = 0.4;
    /** Étendue (plus grande dimension, en blocs) sous laquelle un meuble est « petit », puis « moyen ». */
    private static final double SMALL_EXTENT = 1.3, MEDIUM_EXTENT = 2.2;

    /**
     * Règle l'affichage d'un meuble côté client, d'après ses zones de clic (qui encadrent le modèle) :
     * <ul>
     *   <li>distance d'affichage selon la taille (furniture.view-distance.small / medium / large, en blocs à 100 % de
     *   « distance des entités ») : une chaise disparaît plus tôt qu'une table de banquet ;</li>
     *   <li>boîte de masquage : sans elle (largeur 0), Minecraft dessine le modèle même quand il est hors du champ de
     *   vision. La boîte part de l'entité et monte : un modèle qui descend sous son point d'ancrage (bannière,
     *   tapisserie, chaînes) n'en reçoit pas, il serait coupé à tort.</li>
     * </ul>
     */
    static void tune(ItemDisplay d, FurnitureType t) {
        double radius = 0.5, top = 1, bottom = 0;
        for (double[] h : t.hitboxes()) {
            radius = Math.max(radius, Math.hypot(Math.abs(h[0]) + h[3] / 2, Math.abs(h[2]) + h[3] / 2));
            top = Math.max(top, h[1] + h[4]);
            bottom = Math.min(bottom, h[1]);
        }
        double extent = Math.max(radius * 2 / Math.sqrt(2), top - bottom);
        String size = extent < SMALL_EXTENT ? "small" : extent < MEDIUM_EXTENT ? "medium" : "large";
        double blocks = SkyDefender.inst.getConfig().getDouble("furniture.view-distance." + size,
                size.equals("small") ? 32 : size.equals("medium") ? 48 : 64);
        float range = (float) Math.max(0.1, blocks / 64.0);
        boolean cull = bottom > -0.2 && SkyDefender.inst.getConfig().getBoolean("furniture.culling", true);
        float width = cull ? (float) ((radius + CULL_MARGIN) * 2) : 0f;
        float height = cull ? (float) (top + CULL_MARGIN) : 0f;
        // Rien n'est renvoyé aux joueurs si le meuble est déjà réglé
        if (Math.abs(d.getViewRange() - range) > 0.001f) d.setViewRange(range);
        if (Math.abs(d.getDisplayWidth() - width) > 0.001f) d.setDisplayWidth(width);
        if (Math.abs(d.getDisplayHeight() - height) > 0.001f) d.setDisplayHeight(height);
    }

    /** Remet aux réglages actuels un meuble posé par une version précédente (morceau de carte qui se charge). */
    public static void retune(Entity e) {
        if (!(e instanceof ItemDisplay d) || !d.getPersistentDataContainer().has(DATA, PersistentDataType.STRING)) return;
        Placed p = parse(d);
        if (p != null) tune(d, p.type());
    }

    /** Passe chaque pièce de meuble du lot (affichage puis zones de clic) avec le type de son meuble. */
    static void visit(java.util.Collection<? extends Entity> entities, java.util.function.BiConsumer<Entity, FurnitureType> each) {
        Map<String, FurnitureType> types = new HashMap<>();
        for (Entity e : entities) {
            if (!(e instanceof ItemDisplay d) || !d.getPersistentDataContainer().has(DATA, PersistentDataType.STRING)) continue;
            Placed p = parse(d);
            if (p == null) continue;
            types.put(p.group(), p.type());
            each.accept(d, p.type());
        }
        for (Entity e : entities) {
            if (!(e instanceof Interaction i)) continue;
            String gid = group(i);
            if (gid == null) continue;
            FurnitureType t = types.get(gid);
            if (t == null) {
                Placed p = find(i);
                t = p == null ? null : p.type();
            }
            if (t != null) each.accept(i, t);
        }
    }

    /** Réglages actuels pour tout un lot d'entités (morceau de carte) : affichage, zones de clic, niveau de chaque joueur. */
    public static void retuneAll(java.util.Collection<? extends Entity> entities) {
        visit(entities, (part, t) -> {
            if (part instanceof ItemDisplay d) tune(d, t);
            else if (part instanceof Interaction i) zone(i, t);
            FurnitureDetail.apply(part, t);
        });
    }

    /** Petit meuble (moins de 1,3 bloc dans sa plus grande dimension) : distance d'affichage courte, bibelot du niveau « Réduit ». */
    static boolean small(FurnitureType t) {
        double radius = 0.5, top = 1, bottom = 0;
        for (double[] h : t.hitboxes()) {
            radius = Math.max(radius, Math.hypot(Math.abs(h[0]) + h[3] / 2, Math.abs(h[2]) + h[3] / 2));
            top = Math.max(top, h[1] + h[4]);
            bottom = Math.min(bottom, h[1]);
        }
        return Math.max(radius * 2 / Math.sqrt(2), top - bottom) < SMALL_EXTENT;
    }

    // ── Zones de clic qui ne servent à aucun joueur ──────────────────────────

    /** Éditeur → zones de clic cachées qui lui sont montrées. */
    private static final Map<UUID, Set<UUID>> shownZones = new HashMap<>();

    /**
     * Une zone de clic sert-elle à un joueur ordinaire ? Oui s'il peut s'y asseoir ou s'y allonger, l'ouvrir, l'allumer,
     * la faire sonner, ou casser le meuble (en partie, partout sauf sur l'île). Sinon elle ne sert qu'aux éditeurs.
     */
    private static boolean useful(FurnitureType t, Location at) {
        if (!t.seats().isEmpty() || t.toggle() != null || t.use() != null) return true;
        return !(at.getWorld().equals(SkyDefender.map().world()) && SkyDefender.map().isOnIsland(at));
    }

    /**
     * Une zone de clic inutile n'est plus envoyée aux joueurs (furniture.hide-idle-zones) : elle reste sur le serveur
     * et n'est montrée qu'aux éditeurs, qui en ont besoin pour retirer ou tourner le meuble.
     */
    private static void zone(Interaction i, FurnitureType t) {
        boolean visible = useful(t, i.getLocation()) || !SkyDefender.inst.getConfig().getBoolean("furniture.hide-idle-zones", true);
        if (i.isVisibleByDefault() != visible) i.setVisibleByDefault(visible);
    }

    /** Chaque seconde : les éditeurs voient les zones cachées autour d'eux ; qui quitte le mode édition ne les voit plus. */
    private static void showZonesToEditors() {
        shownZones.keySet().removeIf(id -> Bukkit.getPlayer(id) == null);
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (!fr.dravenleroi.skydefender.lobby.EditMode.isEditing(p)) {
                Set<UUID> shown = shownZones.remove(p.getUniqueId());
                if (shown == null) continue;
                for (UUID id : shown) {
                    Entity e = Bukkit.getEntity(id);
                    if (e != null) p.hideEntity(SkyDefender.inst, e);
                }
                continue;
            }
            Set<UUID> shown = shownZones.computeIfAbsent(p.getUniqueId(), k -> new HashSet<>());
            for (Entity e : p.getNearbyEntities(64, 64, 64))
                if (e instanceof Interaction i && !i.isVisibleByDefault() && group(i) != null && shown.add(i.getUniqueId()))
                    p.showEntity(SkyDefender.inst, i);
        }
    }

    /** Pose le bloc de lumière du meuble (dans la première case d'air à partir de la source). @return le bloc posé, ou null */
    private static int[] light(World w, FurnitureType t, double x, double y, double z, float yaw) {
        if (t.light() == null) return null;
        double[] l = t.light();
        double[] o = offset(l[1], l[3], yaw);
        Block b = w.getBlockAt((int) Math.floor(x + o[0]), (int) Math.floor(y + l[2]), (int) Math.floor(z + o[1]));
        for (int i = 0; i < 3; i++, b = b.getRelative(0, 1, 0)) {
            if (!b.getType().isAir()) continue;
            Light data = (Light) Material.LIGHT.createBlockData();
            data.setLevel((int) l[0]);
            b.setBlockData(data, false);
            return new int[]{b.getX(), b.getY(), b.getZ()};
        }
        return null;
    }

    private static String data(FurnitureType t, double x, double y, double z, float yaw, List<int[]> blocks) {
        StringBuilder data = new StringBuilder(registryLine(t.id(), x, y, z, yaw)).append(';');
        for (int[] b : blocks) data.append(b[0]).append(',').append(b[1]).append(',').append(b[2]).append('|');
        return data.toString();
    }

    /** Pose toutes les pièces d'un ensemble ancré en (x, y, z) et orienté yaw. @return le nombre de meubles posés */
    public static int placeSet(World w, FurnitureSet set, double x, double y, double z, float yaw) {
        List<FurnitureSet.Spot> spots = set.spots(x, y, z, yaw);
        boolean held = registryHold;
        registryHold = true;
        try {
            for (FurnitureSet.Spot s : spots) place(w, s.type(), s.x(), s.y(), s.z(), s.yaw());
        } finally {
            registryHold = held;
        }
        saveRegistry();
        return spots.size();
    }

    /** L'affichage (ItemDisplay) du meuble auquel appartient cette entité, ou null. */
    private static ItemDisplay display(Entity part) {
        String gid = group(part);
        if (gid == null) return null;
        if (part instanceof ItemDisplay d && d.getPersistentDataContainer().has(DATA, PersistentDataType.STRING)) return d;
        for (Entity e : part.getWorld().getNearbyEntities(part.getLocation(), 6, 6, 6, e -> e instanceof ItemDisplay && gid.equals(group(e))))
            if (e.getPersistentDataContainer().has(DATA, PersistentDataType.STRING)) return (ItemDisplay) e;
        return null;
    }

    /** Le meuble auquel appartient cette entité (zone de clic ou affichage), ou null. */
    public static Placed find(Entity part) {
        ItemDisplay d = display(part);
        return d == null ? null : parse(d);
    }

    /**
     * Fait passer le meuble à son autre état (ouvert / fermé, allumé / éteint) : le modèle change sur place, la
     * lumière suit. {@code persist} : l'état devient celui du registre (un éditeur l'a choisi) ; sinon ce n'est
     * qu'un geste de joueur, perdu quand la carte est recréée.
     * @return le nouvel état, ou null si ce meuble n'en a qu'un
     */
    public static FurnitureType toggle(Entity part, boolean persist) {
        ItemDisplay d = display(part);
        Placed p = d == null ? null : parse(d);
        if (p == null || p.type().toggle() == null) return null;
        FurnitureType to = FurnitureType.get(p.type().toggle());
        if (to == null) return null;
        List<int[]> blocks = new ArrayList<>();
        for (int[] b : p.blocks()) {
            Block block = p.world().getBlockAt(b[0], b[1], b[2]);
            if (block.getType() == Material.LIGHT) block.setType(Material.AIR, false);
            else blocks.add(b);
        }
        int[] lit = light(p.world(), to, p.x(), p.y(), p.z(), p.yaw());
        if (lit != null) blocks.add(lit);
        d.setItemStack(item(to));
        tune(d, to);
        FurnitureDetail.apply(d, to);
        d.getPersistentDataContainer().set(DATA, PersistentDataType.STRING, data(to, p.x(), p.y(), p.z(), p.yaw(), blocks));
        if (persist && registry.containsKey(p.group())) {
            registry.put(p.group(), registryLine(to.id(), p.x(), p.y(), p.z(), p.yaw()));
            saveRegistry();
        }
        return to;
    }

    private static Placed parse(ItemDisplay d) {
        String raw = d.getPersistentDataContainer().get(DATA, PersistentDataType.STRING);
        if (raw == null) return null;
        try {
            String[] f = raw.split(";", -1);
            FurnitureType t = FurnitureType.get(f[0]);
            if (t == null) return null;
            List<int[]> blocks = new ArrayList<>();
            if (f.length > 5)
                for (String b : f[5].split("\\|")) {
                    if (b.isEmpty()) continue;
                    String[] c = b.split(",");
                    blocks.add(new int[]{Integer.parseInt(c[0]), Integer.parseInt(c[1]), Integer.parseInt(c[2])});
                }
            return new Placed(group(d), t, d.getWorld(), Double.parseDouble(f[1]), Double.parseDouble(f[2]),
                    Double.parseDouble(f[3]), Float.parseFloat(f[4]), blocks);
        } catch (RuntimeException e) {
            return null;
        }
    }

    /** Retire le meuble auquel appartient cette entité : affichage, zones de clic, blocs invisibles et lumière. */
    public static boolean remove(Entity part) {
        return remove(part, true);
    }

    /**
     * {@code persist} faux : le meuble est détruit dans la partie en cours seulement (un joueur l'a cassé) ; il reste
     * dans le registre et dans le modèle de carte.
     */
    public static boolean remove(Entity part, boolean persist) {
        String gid = group(part);
        if (gid == null) return false;
        Placed p = find(part);
        if (p != null) {
            for (int[] b : p.blocks()) {
                Block block = p.world().getBlockAt(b[0], b[1], b[2]);
                if (block.getType() == Material.BARRIER || block.getType() == Material.LIGHT) block.setType(Material.AIR, false);
            }
        }
        for (String key : new ArrayList<>(seats.keySet()))
            if (key.startsWith(gid + ":")) seats.remove(key).remove();
        for (Entity e : part.getWorld().getNearbyEntities(part.getLocation(), 8, 8, 8, e -> gid.equals(group(e)))) e.remove();
        if (part.isValid()) part.remove();
        if (persist) {
            registry.remove(gid);
            saveRegistry();
        }
        return true;
    }

    /** Le meuble dont ce bloc invisible (ou ce bloc de lumière) fait partie, ou null. */
    public static Entity ownerOf(Block block) {
        Location c = block.getLocation().add(0.5, 0.5, 0.5);
        for (Entity e : block.getWorld().getNearbyEntities(c, 4, 4, 4, e -> e instanceof ItemDisplay && group(e) != null)) {
            Placed p = parse((ItemDisplay) e);
            if (p == null) continue;
            for (int[] b : p.blocks())
                if (b[0] == block.getX() && b[1] == block.getY() && b[2] == block.getZ()) return e;
        }
        return null;
    }

    /** Le bloc qui porte ce meuble : le sol, le mur derrière un meuble mural, le plafond d'un meuble suspendu. */
    public static Block support(Placed p) {
        World w = p.world();
        return switch (p.type().mount()) {
            case WALL -> {
                double[] o = offset(0, 1, p.yaw());
                yield w.getBlockAt((int) Math.floor(p.x() + o[0]), (int) Math.floor(p.y() + 0.5), (int) Math.floor(p.z() + o[1]));
            }
            case CEILING -> w.getBlockAt((int) Math.floor(p.x()), (int) Math.floor(p.y() + 1.01), (int) Math.floor(p.z()));
            default -> w.getBlockAt((int) Math.floor(p.x()), (int) Math.floor(p.y() - 0.01), (int) Math.floor(p.z()));
        };
    }

    /** Les meubles (affichages) dont le point d'ancrage est dans cette boîte de blocs, élargie de {@code margin}. */
    public static List<ItemDisplay> displaysIn(World w, int x0, int y0, int z0, int x1, int y1, int z1, double margin) {
        List<ItemDisplay> out = new ArrayList<>();
        Location c = new Location(w, (x0 + x1 + 1) / 2.0, (y0 + y1 + 1) / 2.0, (z0 + z1 + 1) / 2.0);
        for (Entity e : w.getNearbyEntities(c, (x1 - x0 + 1) / 2.0 + margin, (y1 - y0 + 1) / 2.0 + margin, (z1 - z0 + 1) / 2.0 + margin,
                e -> e instanceof ItemDisplay && e.getPersistentDataContainer().has(DATA, PersistentDataType.STRING)))
            out.add((ItemDisplay) e);
        return out;
    }

    /** Les meubles posés sur celui-ci (bougie sur une table…) : ancrés au-dessus d'une de ses zones de clic, à sa hauteur. */
    public static List<ItemDisplay> restingOn(Placed base) {
        List<ItemDisplay> out = new ArrayList<>();
        for (double[] h : base.type().hitboxes()) {
            double[] o = offset(h[0], h[2], base.yaw());
            Location top = new Location(base.world(), base.x() + o[0], base.y() + h[1] + h[4], base.z() + o[1]);
            double half = h[3] / 2 + 0.05;
            for (Entity e : base.world().getNearbyEntities(top, half, 0.1, half, e -> e instanceof ItemDisplay)) {
                Placed p = parse((ItemDisplay) e);
                if (p != null && p.type().mount() == FurnitureType.Mount.FLOOR && !p.group().equals(base.group()) && !out.contains(e))
                    out.add((ItemDisplay) e);
            }
        }
        return out;
    }

    /** Le meuble de ce type (ou son autre état) déjà posé exactement là, ou null. */
    private static Placed placedAt(World w, FurnitureType t, Order o) {
        for (Entity e : w.getNearbyEntities(new Location(w, o.x(), o.y(), o.z()), 0.05, 0.05, 0.05, e -> e instanceof ItemDisplay)) {
            Placed p = parse((ItemDisplay) e);
            if (p == null || Math.abs(p.x() - o.x()) > 0.01 || Math.abs(p.y() - o.y()) > 0.01 || Math.abs(p.z() - o.z()) > 0.01
                    || Math.abs(wrap(p.yaw() - o.yaw())) > 0.1) continue;
            if (p.type() == t || p.type().id().equals(t.toggle())) return p;
        }
        return null;
    }

    /** Tourne le meuble de {@code degrees} autour de son point d'ancrage. */
    public static boolean rotate(Entity part, float degrees) {
        Placed p = find(part);
        if (p == null) return false;
        remove(part);
        place(p.world(), p.type(), p.x(), p.y(), p.z(), wrap(p.yaw() + degrees));
        return true;
    }

    // ── Sièges ───────────────────────────────────────────────────────────────

    /** Assoit le joueur sur l'assise libre la plus proche de la zone cliquée. @return false si le meuble n'a pas d'assise libre */
    public static boolean sit(Player player, Entity clicked) {
        Placed p = find(clicked);
        if (p == null || p.type().seats().isEmpty() || player.isInsideVehicle()) return false;
        // En pleine chute, s'asseoir effacerait les dégâts à l'arrivée
        if (SkyDefender.game().isPlaying() && player.getFallDistance() > 2) return false;
        // Une seule zone de clic pour plusieurs places (banquet : table et bancs d'un bloc) : la place la plus proche du joueur
        Location click = p.type().hitboxes().size() == 1 && p.type().seats().size() > 1 ? player.getLocation() : clicked.getLocation();
        int best = -1;
        double bestDist = Double.MAX_VALUE;
        Location bestLoc = null;
        for (int i = 0; i < p.type().seats().size(); i++) {
            Entity taken = seats.get(p.group() + ":" + i);
            if (taken != null && taken.isValid() && !taken.getPassengers().isEmpty()) continue;
            double[] s = p.type().seats().get(i);
            double[] o = offset(s[0], s[2], p.yaw());
            double lift = SkyDefender.inst.getConfig().getDouble("furniture.seat-offset", 0.0);
            float facing = p.type().lie() ? wrap(p.yaw() + (float) SkyDefender.inst.getConfig().getDouble("furniture.lie-yaw", 0.0)) : p.yaw();
            if (s.length > 3) facing = wrap(facing + (float) s[3]);   // place tournée autrement que le meuble (banc d'en face)
            Location loc = new Location(p.world(), p.x() + o[0], p.y() + s[1] + lift, p.z() + o[1], facing, 0);
            double d = loc.distanceSquared(click);
            if (d < bestDist) {
                bestDist = d;
                best = i;
                bestLoc = loc;
            }
        }
        if (best < 0) return false;
        String key = p.group() + ":" + best;
        Entity old = seats.remove(key);
        if (old != null) old.remove();
        ItemDisplay seat = p.world().spawn(bestLoc, ItemDisplay.class, s -> {
            s.setPersistent(false);
            s.addScoreboardTag(SEAT_TAG);
        });
        seats.put(key, seat);
        seat.addPassenger(player);
        if (p.type().lie()) player.setPose(Pose.SLEEPING, true);      // allongé tant qu'il reste sur le lit
        return true;
    }

    /** Le joueur quitte son siège : s'il était allongé, il se relève. */
    public static void standUp(Player player) {
        if (player.hasFixedPose()) player.setPose(Pose.STANDING, false);
    }

    public static boolean isSeat(Entity e) {
        return e != null && e.getScoreboardTags().contains(SEAT_TAG);
    }

    /** Assis ou allongé, un coup ou un sort reçu fait lever. */
    public static void unseat(Player player) {
        if (isSeat(player.getVehicle())) player.leaveVehicle();
    }

    /** Le joueur vient de se lever : le siège disparaît. */
    public static void releaseSeat(Entity seat) {
        seats.values().remove(seat);
        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
            if (seat.isValid()) seat.remove();
        });
    }

    private static void sweepSeats() {
        seats.values().removeIf(seat -> {
            if (seat.isValid() && !seat.getPassengers().isEmpty()) return false;
            seat.remove();
            return true;
        });
    }

    // ── Registre (furniture_placed.yml) ──────────────────────────────────────

    private static String registryLine(String type, double x, double y, double z, float yaw) {
        return String.format(Locale.ROOT, "%s;%.3f;%.3f;%.3f;%.1f", type, x, y, z, yaw);
    }

    private static Order order(String line) {
        try {
            String[] f = line.split(";");
            return new Order(f[0], Double.parseDouble(f[1]), Double.parseDouble(f[2]), Double.parseDouble(f[3]), Float.parseFloat(f[4]));
        } catch (RuntimeException e) {
            return null;
        }
    }

    private static File registryFile() {
        return new File(SkyDefender.inst.getDataFolder(), REGISTRY_FILE);
    }

    private static void loadRegistry() {
        registry.clear();
        YamlConfiguration yml = YamlConfiguration.loadConfiguration(registryFile());
        for (String line : yml.getStringList("furniture")) {
            int cut = line.indexOf(';');
            if (cut > 0) registry.put(line.substring(0, cut), line.substring(cut + 1));
        }
    }

    private static void saveRegistry() {
        if (registryHold) return;
        YamlConfiguration yml = new YamlConfiguration();
        yml.options().setHeader(List.of("Objets 3D posés dans la carte (tenu à jour par le plugin) : groupe;type;x;y;z;yaw",
                "Sert à tout reposer quand le modèle de carte est refait depuis une nouvelle carte. Ne pas modifier à la main :",
                "pour poser ou retirer des objets par fichier, écrire " + IMPORT_FILE + " (voir resourcepack/CONTRAT.md §17)."));
        yml.set("furniture", registry.entrySet().stream().map(e -> e.getKey() + ";" + e.getValue()).toList());
        try {
            YamlFile.save(yml, registryFile());
        } catch (IOException e) {
            SkyDefender.inst.getLogger().log(Level.WARNING, REGISTRY_FILE + " n'a pas pu être écrit", e);
        }
    }

    private static File blocksFile() {
        return new File(SkyDefender.inst.getDataFolder(), BLOCKS_FILE);
    }

    private static List<BlockEdit> loadBlockEdits() {
        List<BlockEdit> out = new ArrayList<>();
        for (String line : YamlConfiguration.loadConfiguration(blocksFile()).getStringList("blocks")) {
            BlockEdit e = BlockEdit.of(line);
            if (e != null) out.add(e);
        }
        return out;
    }

    /** Retient les retouches de blocs appliquées : elles sont rejouées quand le modèle de carte est refait. */
    private static void rememberBlockEdits(List<BlockEdit> edits) {
        if (edits.isEmpty()) return;
        List<String> lines = new ArrayList<>(YamlConfiguration.loadConfiguration(blocksFile()).getStringList("blocks"));
        for (BlockEdit e : edits) if (!lines.contains(e.line())) lines.add(e.line());
        YamlConfiguration yml = new YamlConfiguration();
        yml.options().setHeader(List.of("Retouches de blocs faites par " + IMPORT_FILE + " (tenu à jour par le plugin) : x0,y0,z0,x1,y1,z1;bloc",
                "Rejouées quand le modèle de carte est refait depuis une nouvelle carte."));
        yml.set("blocks", lines);
        try {
            YamlFile.save(yml, blocksFile());
        } catch (IOException e) {
            SkyDefender.inst.getLogger().log(Level.WARNING, BLOCKS_FILE + " n'a pas pu être écrit", e);
        }
    }

    /** Meubles du registre dont le type est l'un de ceux-là (positions du modèle de carte, les mêmes en partie) : groupe → pose. */
    public static Map<String, Order> registered(java.util.Collection<String> types) {
        Map<String, Order> out = new LinkedHashMap<>();
        registry.forEach((group, line) -> {
            Order o = order(line);
            if (o != null && types.contains(o.type())) out.put(group, o);
        });
        return out;
    }

    public static int placedCount() {
        return registry.size();
    }

    // ── Import par fichier ───────────────────────────────────────────────────

    public static File importFile() {
        return new File(SkyDefender.inst.getDataFolder(), IMPORT_FILE);
    }

    public static boolean isImporting() {
        return importing;
    }

    private static double num(Object o) {
        return ((Number) o).doubleValue();
    }

    /**
     * Applique furniture_import.yml puis le renomme en furniture_import.fait.yml :
     * <pre>
     * blocks:                                  # facultatif : retouches de blocs, faites en premier
     *   - {at: [10, 215, -3], set: air}
     *   - {from: [4, 215, -3], to: [6, 216, -3], set: air}
     * clear:                                   # facultatif : retire d'abord tous les objets 3D de ces zones
     *   - {from: [-20, 200, -20], to: [20, 260, 20]}
     * place:
     *   - {type: chaise, block: [10, 215, -3], yaw: 90}        # case de bloc (le meuble est centré dessus)
     *   - {type: bougeoir, pos: [10.5, 216.0, -2.5], yaw: 0}   # position exacte (centre x/z, sol y)
     *   - {set: coin_repas, block: [4, 215, -3], yaw: 180}     # ensemble prêt à poser (table et ses chaises…)
     * </pre>
     * yaw : direction de la face avant (0 = sud, 90 = ouest, 180 = nord, -90 = est), par pas libres.
     */
    public static void importFile(Consumer<String> report) {
        // L'import réécrit le modèle de carte, qui ne doit pas contenir les minerais posés par le plugin
        if (OreGenerator.isBusy()) {
            report.accept("Minerais en cours de génération : réessayez à la fin de la barre de chargement.");
            return;
        }
        if (OreGenerator.hasOres()) {
            OreGenerator.revert(null, () -> importFile(report));
            return;
        }
        File file = importFile();
        if (!file.isFile()) {
            report.accept(IMPORT_FILE + " introuvable dans le dossier du plugin.");
            return;
        }
        List<double[]> clear = new ArrayList<>();
        List<Order> orders = new ArrayList<>();
        List<BlockEdit> edits = new ArrayList<>();
        int skipped = 0;
        try {
            YamlConfiguration yml = new YamlConfiguration();
            yml.load(file);
            for (Map<?, ?> m : yml.getMapList("blocks")) {
                List<?> a = (List<?>) (m.get("at") != null ? m.get("at") : m.get("from"));
                List<?> b = (List<?>) (m.get("at") != null ? m.get("at") : m.get("to"));
                String data = String.valueOf(m.get("set"));
                Bukkit.createBlockData(data.contains(":") ? data : "minecraft:" + data);       // refuse un bloc inconnu
                edits.add(new BlockEdit((int) Math.min(num(a.get(0)), num(b.get(0))), (int) Math.min(num(a.get(1)), num(b.get(1))),
                        (int) Math.min(num(a.get(2)), num(b.get(2))), (int) Math.max(num(a.get(0)), num(b.get(0))),
                        (int) Math.max(num(a.get(1)), num(b.get(1))), (int) Math.max(num(a.get(2)), num(b.get(2))), data));
            }
            for (Map<?, ?> m : yml.getMapList("clear")) {
                List<?> a = (List<?>) m.get("from"), b = (List<?>) m.get("to");
                clear.add(new double[]{Math.min(num(a.get(0)), num(b.get(0))), Math.min(num(a.get(1)), num(b.get(1))), Math.min(num(a.get(2)), num(b.get(2))),
                        Math.max(num(a.get(0)), num(b.get(0))) + 1, Math.max(num(a.get(1)), num(b.get(1))) + 1, Math.max(num(a.get(2)), num(b.get(2))) + 1});
            }
            for (Map<?, ?> m : yml.getMapList("place")) {
                String type = String.valueOf(m.get("type"));
                FurnitureSet set = m.get("set") == null ? null : FurnitureSet.get(String.valueOf(m.get("set")));
                float yaw = m.get("yaw") == null ? 0f : (float) num(m.get("yaw"));
                if ((set == null && FurnitureType.get(type) == null) || (m.get("block") == null && m.get("pos") == null)) {
                    report.accept("Import : entrée ignorée (type ou ensemble inconnu, ou position absente) : " + m);
                    skipped++;
                    continue;
                }
                double x, y, z;
                if (m.get("block") != null) {
                    List<?> b = (List<?>) m.get("block");
                    x = Math.floor(num(b.get(0))) + 0.5;
                    y = num(b.get(1));
                    z = Math.floor(num(b.get(2))) + 0.5;
                } else {
                    List<?> p = (List<?>) m.get("pos");
                    x = num(p.get(0));
                    y = num(p.get(1));
                    z = num(p.get(2));
                }
                if (set == null) orders.add(new Order(type, x, y, z, yaw));
                else for (FurnitureSet.Spot s : set.spots(x, y, z, yaw)) orders.add(new Order(s.type().id(), s.x(), s.y(), s.z(), s.yaw()));
            }
        } catch (Exception e) {
            report.accept("Import : " + IMPORT_FILE + " illisible (" + e.getMessage() + "), rien n'a été posé.");
            SkyDefender.inst.getLogger().log(Level.WARNING, IMPORT_FILE + " illisible", e);
            return;
        }
        long read = file.lastModified();
        apply(edits, true, clear, orders, report, () -> {
            if (file.lastModified() != read) return;   // remplacé entre-temps par un autre, pas encore posé
            try {
                Files.move(file.toPath(), file.toPath().resolveSibling("furniture_import.fait.yml"), StandardCopyOption.REPLACE_EXISTING);
            } catch (IOException e) {
                SkyDefender.inst.getLogger().log(Level.WARNING, IMPORT_FILE + " n'a pas pu être renommé : il sera rejoué au prochain démarrage", e);
            }
        }, null);
    }

    /**
     * Charge les morceaux de carte concernés (entités comprises), fait les retouches de blocs {@code edits}, vide les
     * zones {@code clear} (x0, y0, z0, x1, y1, z1), pose les meubles qui n'y sont pas déjà, puis enregistre la carte dans
     * le modèle. {@code saved} est fait une fois la carte enregistrée (maintenant ou, si cela rate, par un enregistrement
     * suivant), {@code next} au tick d'après dans tous les cas.
     */
    private static void apply(List<BlockEdit> edits, boolean remember, List<double[]> clear, List<Order> orders,
                              Consumer<String> report, Runnable saved, Runnable next) {
        if (importing) {
            report.accept("Un import d'objets 3D est déjà en cours.");
            return;
        }
        World w = SkyDefender.map().world();
        Set<Long> chunks = new HashSet<>();
        for (Order o : orders)
            for (int cx = ((int) Math.floor(o.x()) - 3) >> 4; cx <= ((int) Math.floor(o.x()) + 3) >> 4; cx++)
                for (int cz = ((int) Math.floor(o.z()) - 3) >> 4; cz <= ((int) Math.floor(o.z()) + 3) >> 4; cz++)
                    chunks.add(((long) cx << 32) | (cz & 0xFFFFFFFFL));
        for (double[] c : clear)
            for (int cx = (int) Math.floor(c[0]) >> 4; cx <= (int) Math.floor(c[3]) >> 4; cx++)
                for (int cz = (int) Math.floor(c[2]) >> 4; cz <= (int) Math.floor(c[5]) >> 4; cz++)
                    chunks.add(((long) cx << 32) | (cz & 0xFFFFFFFFL));
        for (BlockEdit e : edits)
            for (int cx = e.x0() >> 4; cx <= e.x1() >> 4; cx++)
                for (int cz = e.z0() >> 4; cz <= e.z1() >> 4; cz++)
                    chunks.add(((long) cx << 32) | (cz & 0xFFFFFFFFL));
        if (chunks.size() > 1024) {
            report.accept("Import : zone trop grande (" + chunks.size() + " morceaux de carte), rien n'a été fait.");
            return;
        }
        importing = true;
        for (long c : chunks) w.addPluginChunkTicket((int) (c >> 32), (int) c, SkyDefender.inst);
        new BukkitRunnable() {
            int waited = 0;

            @Override
            public void run() {
                boolean ready = true;
                for (long c : chunks) {
                    int cx = (int) (c >> 32), cz = (int) c;
                    if (!w.isChunkLoaded(cx, cz) || !w.getChunkAt(cx, cz).isEntitiesLoaded()) {
                        ready = false;
                        break;
                    }
                }
                if (!ready && ++waited < 300) return;
                cancel();
                try {
                    // Jamais hors du lobby : la carte de la partie deviendrait le modèle
                    if (!SkyDefender.game().is(GameState.WAITING)) {
                        report.accept("Objets 3D : une partie est lancée, rien n'a été posé (nouvel essai au prochain démarrage).");
                        return;
                    }
                    int removed = 0, placed = 0, already = 0, edited = 0;
                    registryHold = true;
                    for (BlockEdit e : edits) {
                        org.bukkit.block.data.BlockData data = Bukkit.createBlockData(e.data().contains(":") ? e.data() : "minecraft:" + e.data());
                        for (int bx = e.x0(); bx <= e.x1(); bx++)
                            for (int by = e.y0(); by <= e.y1(); by++)
                                for (int bz = e.z0(); bz <= e.z1(); bz++) {
                                    w.getBlockAt(bx, by, bz).setBlockData(data, false);
                                    edited++;
                                }
                    }
                    if (remember) rememberBlockEdits(edits);
                    for (double[] c : clear) {
                        Set<String> done = new HashSet<>();
                        for (Entity e : new ArrayList<>(w.getEntities())) {
                            String gid = group(e);
                            Location l = e.getLocation();
                            if (gid == null || !e.isValid() || done.contains(gid)) continue;
                            if (l.getX() < c[0] || l.getX() >= c[3] || l.getY() < c[1] || l.getY() >= c[4] || l.getZ() < c[2] || l.getZ() >= c[5]) continue;
                            done.add(gid);
                            if (remove(e)) removed++;
                        }
                    }
                    for (Order o : orders) {
                        FurnitureType t = FurnitureType.get(o.type());
                        if (t == null) continue;
                        // Import rejoué : un meuble déjà là n'est pas posé une seconde fois dans l'autre
                        Placed there = placedAt(w, t, o);
                        String line = registryLine(t.id(), o.x(), o.y(), o.z(), o.yaw());
                        registry.values().removeIf(line::equals);   // la sienne, ou celle d'un meuble qui n'est plus là
                        if (there == null) {
                            place(w, t, o.x(), o.y(), o.z(), o.yaw());
                            placed++;
                        } else {
                            registry.put(there.group(), registryLine(there.type().id(), there.x(), there.y(), there.z(), there.yaw()));
                            already++;
                        }
                    }
                    registryHold = false;
                    saveRegistry();
                    awaitingSave.add(saved);
                    boolean ok = true;
                    if (MapTemplate.isActive()) ok = MapTemplate.saveToTemplate();
                    else {
                        w.save();
                        templateSaved();
                    }
                    report.accept("Objets 3D : " + placed + " posé(s), " + removed + " retiré(s)"
                            + (already > 0 ? ", " + already + " déjà en place" : "")
                            + (edited > 0 ? ", " + edited + " bloc(s) retouché(s)" : "")
                            + (ready ? "" : " (certains morceaux de carte n'étaient pas chargés)")
                            + (ok ? ", carte enregistrée." : ", mais la carte n'a PAS pu être enregistrée (voir la console)."));
                    if (next != null) Bukkit.getScheduler().runTask(SkyDefender.inst, next);   // une fois l'import refermé
                } finally {
                    registryHold = false;
                    importing = false;
                    for (long c : chunks) w.removePluginChunkTicket((int) (c >> 32), (int) c, SkyDefender.inst);
                }
            }
        }.runTaskTimer(SkyDefender.inst, 1L, 2L);
    }
}
