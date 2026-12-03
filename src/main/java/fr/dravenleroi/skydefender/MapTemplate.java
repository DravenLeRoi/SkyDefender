package fr.dravenleroi.skydefender;

import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.game.ores.OreGenerator;
import net.kyori.adventure.text.Component;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.World;
import org.bukkit.WorldCreator;
import org.bukkit.entity.Item;
import org.bukkit.entity.Player;
import org.bukkit.generator.ChunkGenerator;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.logging.Level;
import java.util.stream.Stream;

/**
 * Modèle de la carte, comme le lobby de PartyGames : la partie ne se joue plus dans le monde principal du
 * serveur mais dans une copie ({@value #WORLD_NAME}), recréée depuis le dossier « map » du plugin au
 * démarrage du plugin seulement. En fin de partie la carte reste telle quelle (tout le monde passe spectateur) :
 * il faut redémarrer le serveur ou recharger le plugin pour rejouer sur une carte neuve.
 * La copie n'est jamais sauvegardée toute seule. Seuls le mode édition du lobby et l'import d'objets 3D réécrivent le
 * modèle ({@link #saveToTemplate()}), en gardant l'ancienne version dans « map_backups ».
 *
 * Premier démarrage (ou nouvelle carte installée, repérée par le numéro de version de skydefender_map.yml) :
 * le modèle est créé à partir du monde principal du serveur, là où la carte est installée.
 * Pendant les tests, « template.reset-on-load: false » : la copie existante est gardée d'un démarrage (ou
 * rechargement) à l'autre et sauvegardée ; elle n'est créée depuis le modèle que si elle n'existe pas.
 * En cas d'échec, ou avec « template.enabled: false », le plugin joue dans le monde de config.yml comme avant.
 */
public final class MapTemplate {

    private MapTemplate() {}

    public static final String WORLD_NAME = "sd_game";
    private static final String[] SUBFOLDERS = {"region", "entities", "poi"};
    private static final int BACKUPS_KEPT = 3;
    /** Dossiers du modèle pendant une réécriture : la copie qui arrive, l'ancien mis de côté, et la marque de l'échange. */
    private static final String FRESH = ".nouveau", OLD = ".ancien", SWAP_FILE = "echange_en_cours.txt";

    private static World world;
    private static boolean restoring = false;
    private static boolean rebuilt = false;
    private static boolean kept = false;

    /** Vrai si la carte est recréée depuis le modèle à chaque démarrage ; faux : elle est gardée (tests). */
    public static boolean resetOnStart() {
        // Nouveau nom de « reset-on-start » : l'ancien false des tests, resté dans le config.yml du serveur, ne compte plus
        // sans valeur de repli : elle passerait avant celle du config.yml du jar quand la clé manque dans le fichier
        return plugin().getConfig().getBoolean("template.reset-on-load");
    }

    /** La carte de la session précédente a été gardée telle quelle (pas recréée depuis le modèle). */
    public static boolean wasKept() {
        return kept;
    }

    /** Monde de jeu recréé depuis le modèle, ou null (modèle désactivé, indisponible, ou en cours de restauration). */
    public static World world() {
        return restoring ? null : world;
    }

    public static boolean isActive() {
        return world != null;
    }

    public static boolean isRestoring() {
        return restoring;
    }

    /** Le modèle vient d'être refait depuis le monde principal (premier démarrage, nouvelle carte) : les objets 3D sont à reposer. */
    public static boolean wasRebuilt() {
        return rebuilt;
    }


    // ── Dossiers ─────────────────────────────────────────────────────────────

    private static SkyDefender plugin() {
        return SkyDefender.inst;
    }

    private static Path templateDir() {
        return plugin().getDataFolder().toPath().resolve("map");
    }

    private static World primary() {
        return Bukkit.getWorlds().getFirst();
    }

    /** Dossier du monde principal qui contient region/ (Minecraft 26.1 : dimensions/minecraft/overworld). */
    private static Path primaryDimension() {
        Path root = Bukkit.getWorldContainer().toPath().resolve(primary().getName());
        Path modern = root.resolve("dimensions").resolve("minecraft").resolve("overworld");
        return Files.isDirectory(modern.resolve("region")) ? modern : root;
    }

    /** Dossier vers lequel Paper migre un monde créé par un plugin : &lt;monde principal&gt;/dimensions/minecraft/&lt;nom&gt;. */
    private static Path migratedFolder(String name) {
        return Bukkit.getWorldContainer().toPath().resolve(primary().getName())
                .resolve("dimensions").resolve("minecraft").resolve(name.toLowerCase(Locale.ROOT));
    }

    private static Path flatFolder(String name) {
        return Bukkit.getWorldContainer().toPath().resolve(name);
    }

    public static boolean deleteFolder(Path path) {
        if (path == null || !Files.exists(path)) return true;
        try (Stream<Path> paths = Files.walk(path)) {
            for (Path p : (Iterable<Path>) paths.sorted(Comparator.reverseOrder())::iterator) {
                try {
                    Files.delete(p);
                } catch (IOException e) {
                    plugin().getLogger().log(Level.WARNING, "Suppression impossible : " + p, e);
                }
            }
        } catch (IOException | UncheckedIOException e) {
            plugin().getLogger().log(Level.WARNING, "Suppression du dossier impossible : " + path, e);
        }
        return !Files.exists(path);
    }

    public static void copyFolder(Path src, Path dest) throws IOException {
        try (Stream<Path> paths = Files.walk(src)) {
            for (Path s : (Iterable<Path>) paths::iterator) {
                Path d = dest.resolve(src.relativize(s).toString());
                if (Files.isDirectory(s)) {
                    Files.createDirectories(d);
                } else {
                    Files.createDirectories(d.getParent());
                    Files.copy(s, d, StandardCopyOption.REPLACE_EXISTING);
                }
            }
        } catch (UncheckedIOException e) {
            throw e.getCause();
        }
    }

    /** Efface les deux emplacements possibles d'un monde déchargé (à plat, et migré par Paper). */
    public static void deleteWorldFolders(String name) {
        deleteFolder(flatFolder(name));
        deleteFolder(migratedFolder(name));
    }

    /** Monde vide : seuls les morceaux écrits dans les fichiers existent. */
    public static final class VoidGenerator extends ChunkGenerator {
    }

    // ── Démarrage ────────────────────────────────────────────────────────────

    /** Version de la carte installée (skydefender_map.yml du dossier du plugin), ou « 0 ». */
    private static String installedVersion() {
        Path yml = plugin().getDataFolder().toPath().resolve("skydefender_map.yml");
        if (!Files.isRegularFile(yml)) return "0";
        try {
            for (String line : Files.readAllLines(yml, StandardCharsets.UTF_8))
                if (line.startsWith("version:")) return line.substring(8).trim();
        } catch (IOException ignored) {
            // fichier illisible : version inconnue
        }
        return "0";
    }

    private static String templateVersion() {
        try {
            return Files.readString(templateDir().resolve("version.txt"), StandardCharsets.UTF_8).trim();
        } catch (IOException e) {
            return null;
        }
    }

    /** Crée le monde de jeu depuis le modèle (en créant d'abord le modèle s'il n'existe pas). */
    public static void init() {
        world = null;
        restoring = false;
        rebuilt = false;
        kept = false;
        if (!plugin().getConfig().getBoolean("template.enabled", true)) {
            plugin().getLogger().info("Modèle de carte désactivé (template.enabled) : la partie se joue dans le monde de config.yml.");
            return;
        }
        try {
            Path template = templateDir();
            finishSwap();
            String installed = installedVersion();
            if (!resetOnStart() && hasWorldFolder()) {
                if (!installed.equals("0") && !installed.equals(templateVersion()))
                    plugin().getLogger().warning("Nouvelle carte installée (version " + installed + ") mais pas reprise : "
                            + "template.reset-on-load est à false.");
                world = create();
                if (world != null) {
                    kept = true;
                    plugin().getLogger().info("Carte de jeu gardée telle quelle (template.reset-on-load: false) : monde « " + WORLD_NAME + " ».");
                } else plugin().getLogger().severe("Le monde " + WORLD_NAME + " existe mais n'a pas pu être chargé : il n'est pas touché.");
                return;
            }
            boolean missing = !Files.isDirectory(template.resolve("region"));
            boolean newMap = !missing && !installed.equals("0") && !installed.equals(templateVersion());
            if (missing || newMap) {
                if (newMap) {
                    plugin().getLogger().info("Nouvelle carte installée (version " + installed + ") : le modèle est refait.");
                    backupTemplate();
                }
                if (!createTemplateFromPrimary(installed)) return;
                pruneBackups();
                rebuilt = true;
            }
            world = load();
            if (world != null)
                plugin().getLogger().info("Carte de jeu créée depuis le modèle : monde « " + WORLD_NAME + " ».");
        } catch (IOException | RuntimeException e) {
            plugin().getLogger().log(Level.SEVERE, "Modèle de carte indisponible : la partie se joue dans le monde de config.yml.", e);
            world = null;
        }
    }

    /** Le monde de jeu existe déjà : encore chargé, ou sur le disque. */
    private static boolean hasWorldFolder() {
        return Bukkit.getWorld(WORLD_NAME) != null
                || hasRegionFiles(migratedFolder(WORLD_NAME)) || hasRegionFiles(flatFolder(WORLD_NAME));
    }

    private static boolean hasRegionFiles(Path folder) {
        Path region = folder.resolve("region");
        if (!Files.isDirectory(region)) return false;
        try (Stream<Path> files = Files.list(region)) {
            return files.anyMatch(f -> f.getFileName().toString().endsWith(".mca"));
        } catch (IOException e) {
            return true;   // dossier illisible : dans le doute, on ne l'efface pas
        }
    }

    private static boolean createTemplateFromPrimary(String version) throws IOException {
        World main = primary();
        main.save();
        Path source = primaryDimension();
        if (!Files.isDirectory(source.resolve("region"))) {
            plugin().getLogger().warning("Dossier region du monde principal introuvable : pas de modèle de carte.");
            return false;
        }
        Path template = templateDir();
        writeTemplate(source);
        for (String sub : SUBFOLDERS)
            if (!Files.isDirectory(source.resolve(sub))) deleteFolder(template.resolve(sub));
        Files.writeString(template.resolve("version.txt"), version, StandardCharsets.UTF_8);
        plugin().getLogger().info("Modèle de carte créé depuis le monde « " + main.getName() + " » dans " + template + ".");
        return true;
    }

    /** Décharge le monde de jeu s'il existe, le recopie depuis le modèle et le recharge. Fil principal. */
    private static World load() throws IOException {
        World existing = Bukkit.getWorld(WORLD_NAME);
        if (existing != null) {
            evacuate(existing);
            if (!Bukkit.unloadWorld(existing, false))
                throw new IOException("Le monde " + WORLD_NAME + " n'a pas pu être déchargé");
        }
        copyTemplate();
        return create();
    }

    private static void copyTemplate() throws IOException {
        deleteWorldFolders(WORLD_NAME);
        // Minecraft 26.1 range chaque monde dans <monde principal>/dimensions/minecraft/<nom> : c'est là que la
        // copie doit être posée. (Un dossier « à plat » sans level.dat n'est pas repris : le monde serait vide.)
        Path modern = Bukkit.getWorldContainer().toPath().resolve(primary().getName()).resolve("dimensions").resolve("minecraft");
        Path dest = Files.isDirectory(modern) ? migratedFolder(WORLD_NAME) : flatFolder(WORLD_NAME);
        Files.createDirectories(dest);
        for (String sub : SUBFOLDERS) {
            Path src = templateDir().resolve(sub);
            if (Files.isDirectory(src)) copyFolder(src, dest.resolve(sub));
        }
    }

    private static World create() {
        World w = new WorldCreator(WORLD_NAME).environment(World.Environment.NORMAL)
                .generator(new VoidGenerator()).generateStructures(false)
                .keepSpawnLoaded(net.kyori.adventure.util.TriState.FALSE).createWorld();   // pas de zone d'apparition à précharger : création en une fraction de seconde
        if (w == null) return null;
        w.setAutoSave(!resetOnStart());   // carte gardée : sauvegardée comme un monde normal
        w.setGameRule(org.bukkit.GameRules.ALLOW_ENTERING_NETHER_USING_PORTALS, false);   // pas de Nether
        w.setGameRule(org.bukkit.GameRules.NATURAL_HEALTH_REGENERATION, false);   // ultra hardcore
        w.setGameRule(org.bukkit.GameRules.LOCATOR_BAR, false);   // personne ne voit la direction des autres joueurs
        w.setTime(1000);
        w.setStorm(false);
        w.setThundering(false);
        return w;
    }

    /** Sort les joueurs d'un monde qui va être déchargé : même endroit de la carte, dans le monde principal. */
    private static void evacuate(World leaving) {
        World main = primary();
        if (main.equals(leaving)) return;
        for (Player p : new ArrayList<>(leaving.getPlayers())) {
            // Sur l'écran de mort, un joueur ne se téléporte pas : le monde ne se déchargerait pas
            if (p.isDead()) p.spigot().respawn();
            if (!p.getWorld().equals(leaving)) continue;
            Location l = p.getLocation();
            l.setWorld(main);
            p.closeInventory();
            p.leaveVehicle();
            p.eject();
            p.teleport(l);
            if (p.getWorld().equals(leaving))
                p.kick(Component.text("La carte est remise à neuf : reconnectez-vous."));
        }
    }

    // ── Enregistrement du mode édition ───────────────────────────────────────

    private static Path backupsDir() {
        return plugin().getDataFolder().toPath().resolve("map_backups");
    }

    private static Path backupTemplate() throws IOException {
        Path template = templateDir();
        Path backup = backupsDir().resolve(LocalDateTime.now().format(DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss")));
        try {
            for (String sub : SUBFOLDERS)
                if (Files.isDirectory(template.resolve(sub))) copyFolder(template.resolve(sub), backup.resolve(sub));
        } catch (IOException e) {
            deleteFolder(backup);   // copie incomplète : elle prendrait la place d'une bonne
            throw e;
        }
        return backup;
    }

    /** Seules les dernières copies de secours sont gardées. À n'appeler qu'une fois le nouveau modèle en place. */
    private static void pruneBackups() {
        if (!Files.isDirectory(backupsDir())) return;
        try (Stream<Path> dirs = Files.list(backupsDir())) {
            List<Path> all = dirs.filter(Files::isDirectory).sorted(Comparator.reverseOrder()).toList();
            for (int i = BACKUPS_KEPT; i < all.size(); i++) deleteFolder(all.get(i));
        } catch (IOException e) {
            plugin().getLogger().log(Level.WARNING, "Anciennes copies de secours de la carte non effacées", e);
        }
    }

    /** Remplace le modèle par ces dossiers de monde : copie complète à côté, puis échange. Il n'est jamais à moitié écrit. */
    private static void writeTemplate(Path source) throws IOException {
        Path template = templateDir(), mark = template.resolve(SWAP_FILE);
        Files.createDirectories(template);
        Files.deleteIfExists(mark);   // restée d'un échange raté : une copie à moitié faite ne doit jamais être prise pour finie
        List<String> subs = new ArrayList<>();
        for (String sub : SUBFOLDERS) {
            if (!Files.isDirectory(source.resolve(sub))) continue;
            Path fresh = template.resolve(sub + FRESH);
            if (!deleteFolder(fresh)) throw new IOException("Suppression impossible : " + fresh);
            copyFolder(source.resolve(sub), fresh);
            subs.add(sub);
        }
        for (String sub : subs)
            if (!deleteFolder(template.resolve(sub + OLD))) throw new IOException("Suppression impossible : " + template.resolve(sub + OLD));

        // Échange par renommage : un fichier ouvert ailleurs (antivirus, éditeur de carte) le fait échouer sans rien effacer
        Files.writeString(mark, String.join("\n", subs), StandardCharsets.UTF_8);
        try {
            for (String sub : subs) {
                Path current = template.resolve(sub);
                if (Files.exists(current)) Files.move(current, template.resolve(sub + OLD));
                Files.move(template.resolve(sub + FRESH), current);
            }
        } catch (IOException e) {
            if (undoSwap(template, subs)) Files.deleteIfExists(mark);
            throw e;
        }
        deleteFolder(mark);   // si elle résiste : le modèle est bon quand même, le prochain démarrage l'efface
        for (String sub : subs) deleteFolder(template.resolve(sub + OLD));
    }

    /** Échange raté : remet les dossiers d'avant. @return vrai si tous sont revenus */
    private static boolean undoSwap(Path template, List<String> subs) {
        boolean all = true;
        for (String sub : subs) {
            Path current = template.resolve(sub), fresh = template.resolve(sub + FRESH), old = template.resolve(sub + OLD);
            try {
                if (Files.exists(current) && !Files.exists(fresh)) Files.move(current, fresh);   // déjà remplacé
                if (Files.exists(old)) Files.move(old, current);
            } catch (IOException e) {
                all = false;
                plugin().getLogger().log(Level.SEVERE, "Modèle de carte : « " + old + " » n'a pas pu être remis en place ; "
                        + "l'échange sera fini au prochain démarrage.", e);
            }
        }
        return all;
    }

    /** Démarrage : un arrêt a pu couper une réécriture du modèle. Les copies étaient toutes prêtes : l'échange se termine. */
    private static void finishSwap() throws IOException {
        Path template = templateDir();
        if (!Files.isDirectory(template)) return;
        Path mark = template.resolve(SWAP_FILE);
        boolean interrupted = Files.isRegularFile(mark);
        if (interrupted) plugin().getLogger().warning("Réécriture du modèle de carte interrompue par un arrêt : elle est terminée.");
        for (String sub : SUBFOLDERS) {
            Path current = template.resolve(sub), fresh = template.resolve(sub + FRESH), old = template.resolve(sub + OLD);
            if (interrupted && Files.isDirectory(fresh)) {
                if (Files.isDirectory(current) && !Files.isDirectory(old)) Files.move(current, old);
                if (!Files.isDirectory(current)) Files.move(fresh, current);
            } else if (!Files.isDirectory(current) && Files.isDirectory(old)) {
                plugin().getLogger().warning("Modèle de carte : « " + current + " » manquait, l'ancien dossier est remis en place.");
                Files.move(old, current);
            }
        }
        Files.deleteIfExists(mark);
        for (String sub : SUBFOLDERS) {
            deleteFolder(template.resolve(sub + FRESH));   // copie jamais finie
            if (Files.isDirectory(template.resolve(sub))) deleteFolder(template.resolve(sub + OLD));
        }
    }

    /** Ce qui interdit de réécrire le modèle, ou null : il ne doit contenir ni minerai posé, ni rien d'une partie. */
    private static String saveBlocker() {
        if (SkyDefender.game() == null || !SkyDefender.game().is(GameState.WAITING)) return "une partie est lancée";
        if (OreGenerator.isBusy() || OreGenerator.hasOres()) return "des minerais sont posés";
        return null;
    }

    /**
     * Réécrit le modèle avec le monde de jeu tel qu'il est (modifications du mode édition du lobby), seulement au lobby et
     * sans minerais posés. L'ancienne version est d'abord copiée dans map_backups/. Fil principal uniquement.
     * @return true si le modèle a été réécrit
     */
    public static boolean saveToTemplate() {
        if (world == null || restoring) return false;
        String blocker = saveBlocker();
        if (blocker != null) {
            plugin().getLogger().warning("Modèle de carte non réécrit : " + blocker + ".");
            return false;
        }
        Path backup = null;
        try {
            // Un objet jeté au sol reviendrait à chaque partie
            for (Item item : world.getEntitiesByClass(Item.class)) item.remove();
            world.save(true);
            Path source = migratedFolder(WORLD_NAME);
            if (!Files.isDirectory(source.resolve("region"))) source = flatFolder(WORLD_NAME);
            if (!Files.isDirectory(source.resolve("region"))) {
                plugin().getLogger().warning("Dossier du monde de jeu introuvable : modifications NON enregistrées.");
                return false;
            }
            // Carte gardée entre les tests : le modèle d'origine est mis de côté une fois pour toutes
            // (map_backups ne garde que les dernières versions, qui peuvent contenir les dégâts des parties)
            Path original = plugin().getDataFolder().toPath().resolve("map_avant_tests");
            if (!resetOnStart() && !Files.exists(original)) {
                Path partial = plugin().getDataFolder().toPath().resolve("map_avant_tests.nouveau");
                deleteFolder(partial);
                copyFolder(templateDir(), partial);
                Files.move(partial, original);
            }
            backup = backupTemplate();
            writeTemplate(source);
            pruneBackups();
            Furniture.templateSaved();
            return true;
        } catch (IOException | RuntimeException e) {
            boolean intact = !Files.exists(templateDir().resolve(SWAP_FILE));
            plugin().getLogger().log(Level.SEVERE, "Enregistrement du modèle de carte échoué"
                    + (intact ? " : le modèle garde sa version d'avant" : " (ancienne version dans map_backups)"), e);
            if (intact && backup != null) deleteFolder(backup);   // la copie de secours ferait double emploi
            return false;
        }
    }

    /** Arrêt du plugin : le monde de jeu est déchargé, sauvegardé seulement s'il est gardé (reset-on-load: false). */
    public static void shutdown() {
        World w = world;
        world = null;
        if (w == null) return;
        evacuate(w);
        boolean keep = !resetOnStart();
        if (keep) w.save(true);
        Bukkit.unloadWorld(w, keep);
    }
}
