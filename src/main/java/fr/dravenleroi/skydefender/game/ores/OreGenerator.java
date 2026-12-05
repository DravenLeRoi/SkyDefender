package fr.dravenleroi.skydefender.game.ores;

import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.GameState;
import fr.dravenleroi.skydefender.lobby.EditMode;
import fr.dravenleroi.skydefender.MapTemplate;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.YamlFile;
import org.bukkit.Bukkit;
import org.bukkit.Chunk;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Player;
import org.bukkit.scheduler.BukkitTask;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.BufferedReader;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Deque;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;
import java.util.logging.Level;

/**
 * Minerais de la carte, posés quand l'hôte clique « Générer » (la carte installée n'en contient aucun, sauf l'île).
 *
 * La carte fournit {@value #SITES_FILE} (maps/skydefender/generer.py) : des emplacements possibles, par couche de
 * profondeur, en paroi de grotte (exposés) ou dans la roche pleine. Le bouton « Générer » de la page Minerais des
 * Paramètres tire un nouveau plan au hasard, puis pose les veines morceau de carte par morceau de carte, chargés en
 * arrière-plan, avec une barre de chargement.
 *
 * Quantité : un multiplicateur de ×1 à ×10, où ×1 donne le pourcentage de minerais de Minecraft normal. Pour chaque
 * minerai et chaque couche : blocs = part de la roche ({@link OreKind#share}) × volume de roche × multiplicateur. Le
 * volume de roche se déduit du fichier : generer.py y écrit 3 % de la roche en paroi de grotte et 0,08 % de la roche
 * pleine. Les veines sont semées au hasard dans toute la roche, sans favoriser les parois de grotte. Les minerais
 * spéciaux représentent ensemble ores.special-percent % des blocs de diamant d'une génération à ×1 (20 % = cinq fois
 * moins) : ils ne suivent pas le multiplicateur.
 *
 * Le monde de jeu n'est jamais sauvegardé tout seul : un morceau de carte déchargé puis rechargé peut revenir à son
 * état d'origine. Chaque morceau rechargé reçoit donc à nouveau ses minerais (sauf ceux déjà minés).
 * Avant toute réécriture du modèle de carte (mode édition du lobby, import d'objets 3D), les minerais sont retirés
 * ({@link #revert}) pour que le modèle reste sans minerai.
 */
public final class OreGenerator {

    private OreGenerator() {}

    public static final String SITES_FILE = "minerais_sites.csv";
    /**
     * Minerais de Cheminette posés dans la carte de l'île (import de blocs du 5 décembre) : ils y sont à chaque partie,
     * scintillent tant qu'ils sont en place, et donnent des fragments comme ceux du générateur.
     */
    public static final String ISLAND_FILE = "minerais_ile.csv";
    private static final Particle.DustOptions SPARKLE = new Particle.DustOptions(org.bukkit.Color.fromRGB(75, 227, 106), 1.1f);
    /** Parts de la roche écrites dans le fichier par generer.py (parois de grotte, roche pleine). */
    private static final double WALL_SITE_RATE = 0.03, BURIED_SITE_RATE = 0.0008;
    /** Hauteurs de chaque couche (haut, milieu, profond), comme dans generer.py. */
    private static final int[][] LAYER_Y = {{45, 109}, {19, 44}, {4, 18}};
    /** Répartition des minerais spéciaux entre eux, en part des blocs. */
    private static final double FLOO_PART = 0.56, PATRONUS_PART = 0.42, PHILOSOPHER_PART = 0.02;
    /** Morceaux de carte demandés en même temps pendant la pose. */
    private static final int IN_FLIGHT = 16;

    private static final Set<Material> ROCK = EnumSet.of(Material.STONE, Material.DEEPSLATE, Material.ANDESITE,
            Material.GRANITE, Material.DIORITE, Material.TUFF);
    private static final Set<Material> DEEP_ROCK = EnumSet.of(Material.DEEPSLATE, Material.TUFF);
    private static final int[][] FACES = {{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}};

    enum State {IDLE, RUNNING, DONE, REVERTING}

    // ── Emplacements (minerais_sites.csv) ────────────────────────────────────

    /** Emplacements d'un groupe : couche (0 haut, 1 milieu, 2 profond) × exposé (0 roche pleine, 1 paroi de grotte). */
    private static final class Sites {
        int[] x = new int[1024], y = new int[1024], z = new int[1024];
        int n;

        void add(int a, int b, int c) {
            if (n == x.length) {
                x = java.util.Arrays.copyOf(x, n * 2);
                y = java.util.Arrays.copyOf(y, n * 2);
                z = java.util.Arrays.copyOf(z, n * 2);
            }
            x[n] = a;
            y[n] = b;
            z[n] = c;
            n++;
        }
    }

    private static Sites[] groups;
    private static List<int[]> islandSites;
    private static BukkitTask sparkles;

    // ── Plan de la partie ────────────────────────────────────────────────────

    /** Veine ; {@code yMin}..{@code yMax} ≥ 0 : semée au hasard, le départ se déplace dans le morceau de carte jusqu'à trouver de la roche. */
    private record Vein(int x, int y, int z, OreKind kind, int size, long seed, int yMin, int yMax) {}

    private static final class ChunkPlan {
        final List<Vein> veins = new ArrayList<>();
        boolean applied;
        long[] pos;
        Material[] ore, orig;
    }

    private static final Map<Long, ChunkPlan> plan = new HashMap<>();
    /** Minerais spéciaux posés par le plan (reconnus comme tels au minage), et minerais du plan déjà minés. */
    private static final Set<Long> placed = new HashSet<>();
    private static final Set<Long> mined = new HashSet<>();
    private static World world;
    private static State state = State.IDLE;
    private static BukkitTask task;
    private static LoadingBar bar;
    private static int veinCount, blockCount;

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    // ── État ─────────────────────────────────────────────────────────────────

    /** Vrai une fois les minerais posés pour la partie à venir. */
    public static boolean isGenerated() {
        return state == State.DONE;
    }

    /** Pose ou retrait en cours. */
    public static boolean isBusy() {
        return state == State.RUNNING || state == State.REVERTING;
    }

    /** Vrai si des minerais du plan sont (ou peuvent être) dans le monde de jeu. */
    public static boolean hasOres() {
        return !plan.isEmpty();
    }

    /**
     * Minerai spécial du jeu : le type du bloc suffit (posé par le générateur, dans la carte ou à la main, il donne ses
     * fragments, cristaux ou éclats ; demande du 5 décembre).
     */
    static boolean isPlaced(Block b) {
        return OreKind.specialOf(b.getType()) != null
                || (world != null && b.getWorld().equals(world) && placed.contains(key(b.getX(), b.getY(), b.getZ())))
                || given.contains(givenKey(b));
    }

    /** Multiplicateur de quantité (×1 = Minecraft normal, jusqu'à ×10). */
    public static int multiplier() {
        return Math.max(1, Math.min(10, cfg().getInt("ores.multiplier", 1)));
    }

    // ── Génération ───────────────────────────────────────────────────────────

    /** Bouton « Générer » des Paramètres : nouveau tirage (les minerais déjà posés sont d'abord retirés). */
    public static void generate(Player by) {
        if (isBusy()) {
            Msg.error(by, "Les minerais sont déjà en cours de " + (state == State.RUNNING ? "génération." : "retrait."));
            return;
        }
        if (!SkyDefender.game().is(GameState.WAITING) || MapTemplate.isRestoring()) {
            Msg.error(by, "Les minerais se génèrent dans le lobby, avant le lancement de la partie.");
            return;
        }
        if (EditMode.anyEditing()) {
            Msg.error(by, "Quelqu'un édite le lobby : la carte doit être enregistrée avant de générer les minerais.");
            return;
        }
        if (EditMode.hasUnsaved()) {
            Msg.error(by, "La carte modifiée n'a pas pu être enregistrée : repassez par « Éditer le lobby » et quittez le mode.");
            return;
        }
        if (Furniture.isImporting()) {
            Msg.error(by, "Les objets 3D sont en cours de pose : réessayez dans quelques secondes.");
            return;
        }
        if (!loadSites()) {
            Msg.error(by, "Fichier " + SITES_FILE + " introuvable dans le dossier du plugin : impossible de placer les minerais.");
            return;
        }
        if (hasOres()) revert(by, () -> start(by));
        else start(by);
    }

    private static void start(Player by) {
        world = SkyDefender.map().world();
        Random random = new Random();
        int mult = multiplier();

        veinCount = 0;
        blockCount = 0;
        double diamonds = 0;
        for (int layer = 0; layer < 3; layer++) {
            Sites buried = groups[layer * 2], walls = groups[layer * 2 + 1];
            double rock = walls.n / WALL_SITE_RATE + buried.n / BURIED_SITE_RATE;
            for (OreKind kind : OreKind.values()) {
                // base des minerais spéciaux : le diamant à ×1, ils ne suivent pas le multiplicateur (demande du 3 décembre)
                if (kind == OreKind.DIAMOND) diamonds += kind.share(layer) / 100 * rock;
                double veins = kind.share(layer) / 100 * rock * mult / kind.meanSize();
                scatter(buried.n > 0 ? buried : walls, (int) Math.round(veins), kind, LAYER_Y[layer], random);
            }
        }
        // Minerais spéciaux, tous ensemble special-percent % des blocs de diamant d'une génération à ×1, quel que soit le multiplicateur : fragments de Cheminette en haut (70 %) et au
        // milieu, Cristal de Patronus au milieu (70 %) et au fond, Éclats au milieu et au fond (moitié, moitié)
        double specials = diamonds * Math.max(0, cfg().getDouble("ores.special-percent", 20)) / 100;
        double patronus = specials * PATRONUS_PART;
        double floo = specials * FLOO_PART, shards = specials * PHILOSOPHER_PART;
        // une partie dans la couche voisine, où pierre et deepslate se mêlent : les deux formes se trouvent
        special(0, OreKind.FLOO, floo * 0.7, random);
        special(1, OreKind.FLOO, floo * 0.3, random);
        special(1, OreKind.PATRONUS, patronus * 0.7, random);
        special(2, OreKind.PATRONUS, patronus * 0.3, random);
        special(1, OreKind.PHILOSOPHER, shards * 0.5, random);
        special(2, OreKind.PHILOSOPHER, shards * 0.5, random);

        state = State.RUNNING;
        bar = new LoadingBar("Génération des minerais");
        bar.show();
        if (by != null && by.isOnline())
            Msg.ok(by, "Génération des minerais lancée : " + veinCount + " veines à poser.");
        run(false, () -> {
            state = State.DONE;
            saveSession();
            Msg.broadcast(Msg.Tag.GAME, Msg.text("Minerais générés : ").append(Msg.hl(veinCount + " veines"))
                    .append(Msg.text(", ")).append(Msg.hl(blockCount + " blocs")).append(Msg.text(".")));
            GameSounds.playAll("ores.generated", Sound.BLOCK_AMETHYST_BLOCK_CHIME, 1f, 1f);
        });
    }

    private static boolean loadIslandSites() {
        if (islandSites != null) return !islandSites.isEmpty();
        List<int[]> out = new ArrayList<>();
        Path file = SkyDefender.inst.getDataFolder().toPath().resolve(ISLAND_FILE);
        try (InputStream in = Files.isRegularFile(file) ? Files.newInputStream(file) : SkyDefender.inst.getResource(ISLAND_FILE)) {
            if (in != null)
                try (BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = r.readLine()) != null) {
                        if (line.isEmpty() || line.charAt(0) == '#') continue;
                        String[] f = line.split(",");
                        if (f.length < 3) continue;
                        out.add(new int[]{Integer.parseInt(f[0].trim()), Integer.parseInt(f[1].trim()), Integer.parseInt(f[2].trim())});
                    }
                }
        } catch (IOException | RuntimeException e) {
            SkyDefender.inst.getLogger().log(Level.WARNING, ISLAND_FILE + " illisible", e);
        }
        islandSites = out;
        return !out.isEmpty();
    }

    /** Démarrage : les minerais de Cheminette de l'île scintillent (toutes les 1,5 s). */
    public static void startSparkles() {
        if (sparkles == null && loadIslandSites())
            sparkles = Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, OreGenerator::sparkle, 40L, 30L);
    }

    /** Petites étincelles vertes sur les minerais de Cheminette de l'île encore en place, pour qu'on les repère de loin. */
    private static void sparkle() {
        World w = SkyDefender.map().world();
        if (w == null) return;
        for (int[] s : islandSites) {
            if (!w.isChunkLoaded(s[0] >> 4, s[2] >> 4)) continue;
            Block b = w.getBlockAt(s[0], s[1], s[2]);
            if (OreKind.specialOf(b.getType()) != OreKind.FLOO) continue;
            Location c = b.getLocation().add(0.5, 0.5, 0.5);
            w.spawnParticle(Particle.DUST, c, 3, 0.45, 0.45, 0.45, 0, SPARKLE);
            if (ThreadLocalRandom.current().nextInt(4) == 0) w.spawnParticle(Particle.HAPPY_VILLAGER, c, 1, 0.5, 0.5, 0.5, 0);
        }
    }

    /** Minerai spécial : {@code blocks} blocs semés dans toute la roche de la couche, comme les autres minerais. */
    private static void special(int layer, OreKind kind, double blocks, Random random) {
        Sites buried = groups[layer * 2], walls = groups[layer * 2 + 1];
        scatter(buried.n > 0 ? buried : walls, (int) Math.round(blocks / kind.meanSize()), kind, LAYER_Y[layer], random);
    }

    /**
     * Sème {@code count} veines dans la roche pleine de la couche : le morceau de carte est tiré parmi ceux des
     * emplacements du groupe (donc en proportion de leur roche), la position exacte au hasard dans ce morceau.
     */
    private static void scatter(Sites s, int count, OreKind kind, int[] ys, Random random) {
        if (s == null || s.n == 0 || count <= 0) return;
        for (int i = 0; i < count; i++) {
            int site = random.nextInt(s.n);
            int x = (s.x[site] & ~15) + random.nextInt(16), z = (s.z[site] & ~15) + random.nextInt(16);
            int y = ys[0] + random.nextInt(ys[1] - ys[0] + 1);
            addVein(x, y, z, kind, random, ys[0], ys[1]);
        }
    }

    private static void addVein(int x, int y, int z, OreKind kind, Random random, int yMin, int yMax) {
        int size = kind.minSize + random.nextInt(kind.maxSize - kind.minSize + 1);
        plan.computeIfAbsent(chunkKey(x >> 4, z >> 4), k -> new ChunkPlan())
                .veins.add(new Vein(x, y, z, kind, size, random.nextLong(), yMin, yMax));
        veinCount++;
    }

    // ── Retrait ──────────────────────────────────────────────────────────────

    /**
     * Retire tous les minerais posés (rend la roche d'origine), puis lance {@code after}. Sert avant d'enregistrer
     * le modèle de carte, ou avant un nouveau tirage.
     */
    public static void revert(Player by, Runnable after) {
        if (state == State.REVERTING) {
            if (by != null) Msg.error(by, "Les minerais sont déjà en cours de retrait.");
            return;
        }
        if (state == State.RUNNING) {
            if (by != null) Msg.error(by, "Attendez la fin de la génération des minerais.");
            return;
        }
        if (!hasOres() || world == null) {
            clear();
            if (after != null) after.run();
            return;
        }
        state = State.REVERTING;
        bar = new LoadingBar("Retrait des minerais");
        bar.show();
        if (by != null && by.isOnline())
            Msg.send(by, Msg.Tag.GAME, "Retrait des minerais posés (la carte enregistrée n'en contient jamais)…");
        run(true, () -> {
            clear();
            sessionFile().toFile().delete();
            if (after != null) after.run();
        });
    }

    private static void clear() {
        plan.clear();
        placed.clear();
        mined.clear();
        state = State.IDLE;
    }

    // ── Carte gardée d'un démarrage à l'autre (template.reset-on-load: false) ─

    private static Path sessionFile() {
        return SkyDefender.inst.getDataFolder().toPath().resolve("minerais_poses.dat");
    }

    /**
     * Carte gardée : retient les minerais posés, pour pouvoir les retirer après un rechargement (nouveau tirage,
     * mode édition) et reconnaître les minerais spéciaux.
     */
    private static void saveSession() {
        if (MapTemplate.resetOnStart() || plan.isEmpty()) return;
        List<Map.Entry<Long, ChunkPlan>> done = plan.entrySet().stream().filter(e -> e.getValue().applied).toList();
        if (done.isEmpty()) return;
        Path tmp = sessionFile().resolveSibling("minerais_poses.dat.nouveau");
        try (DataOutputStream out = new DataOutputStream(new BufferedOutputStream(Files.newOutputStream(tmp)))) {
            out.writeInt(veinCount);
            out.writeInt(blockCount);
            out.writeInt(done.size());
            for (Map.Entry<Long, ChunkPlan> e : done) {
                ChunkPlan cp = e.getValue();
                out.writeLong(e.getKey());
                out.writeInt(cp.pos.length);
                for (int i = 0; i < cp.pos.length; i++) {
                    out.writeLong(cp.pos[i]);
                    out.writeUTF(cp.ore[i].name());
                    out.writeUTF(cp.orig[i].name());
                }
            }
            for (Set<Long> set : List.of(placed, mined)) {
                out.writeInt(set.size());
                for (long k : set) out.writeLong(k);
            }
        } catch (IOException e) {
            SkyDefender.inst.getLogger().log(Level.WARNING, "Minerais posés non enregistrés", e);
            return;
        }
        try {
            YamlFile.replace(tmp, sessionFile());
        } catch (IOException e) {
            SkyDefender.inst.getLogger().log(Level.WARNING, "Minerais posés non enregistrés", e);
        }
    }

    /** Démarrage : reprend les minerais de la carte gardée ; carte recréée : l'ancien fichier ne vaut plus rien. */
    public static void restoreSession() {
        Path file = sessionFile();
        if (!Files.isRegularFile(file)) return;
        if (!MapTemplate.isActive()) return;
        if (!MapTemplate.wasKept()) {
            file.toFile().delete();
            return;
        }
        clear();
        try (DataInputStream in = new DataInputStream(new BufferedInputStream(Files.newInputStream(file)))) {
            veinCount = in.readInt();
            blockCount = in.readInt();
            int chunks = in.readInt();
            for (int c = 0; c < chunks; c++) {
                ChunkPlan cp = new ChunkPlan();
                long k = in.readLong();
                int n = in.readInt();
                cp.pos = new long[n];
                cp.ore = new Material[n];
                cp.orig = new Material[n];
                for (int i = 0; i < n; i++) {
                    cp.pos[i] = in.readLong();
                    cp.ore[i] = Material.valueOf(in.readUTF());
                    cp.orig[i] = Material.valueOf(in.readUTF());
                }
                cp.applied = true;
                plan.put(k, cp);
            }
            for (Set<Long> set : List.of(placed, mined)) {
                int n = in.readInt();
                for (int i = 0; i < n; i++) set.add(in.readLong());
            }
            world = MapTemplate.world();
            state = State.DONE;
        } catch (IOException | RuntimeException e) {
            clear();
            SkyDefender.inst.getLogger().log(Level.WARNING, "Minerais de la carte gardée illisibles", e);
        }
    }

    /** Arrêt du plugin : monde non sauvegardé, rien à retirer ; carte gardée : les minerais posés sont retenus. */
    public static void shutdown() {
        saveSession();
        if (sparkles != null) sparkles.cancel();
        sparkles = null;
        if (task != null) task.cancel();
        task = null;
        if (bar != null) bar.hide();
        bar = null;
        clear();
        world = null;
    }

    // ── Parcours des morceaux de carte ───────────────────────────────────────

    private static void run(boolean reverting, Runnable done) {
        List<Long> keys = new ArrayList<>(plan.keySet());
        int total = keys.size();
        int[] next = {0}, inFlight = {0}, finished = {0};
        World w = world;
        if (task != null) task.cancel();
        task = Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, () -> {
            while (inFlight[0] < IN_FLIGHT && next[0] < total) {
                long k = keys.get(next[0]++);
                inFlight[0]++;
                w.getChunkAtAsync((int) (k >> 32), (int) k, false).whenComplete((chunk, err) ->
                        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
                            inFlight[0]--;
                            finished[0]++;
                            ChunkPlan cp = plan.get(k);
                            if (chunk != null && cp != null) {
                                if (reverting) restore(chunk, cp);
                                else apply(chunk, cp);
                            }
                        }));
            }
            float progress = total == 0 ? 1f : finished[0] / (float) total;
            if (bar != null) bar.update(progress, (int) Math.floor(progress * 100) + " %");
            if (finished[0] >= total) {
                task.cancel();
                task = null;
                if (bar != null) bar.hide();
                bar = null;
                done.run();
            }
        }, 1L, 1L);
    }

    /** Pose les veines d'un morceau de carte (la première fois), ou les remet (morceau rechargé). */
    private static void apply(Chunk chunk, ChunkPlan cp) {
        World w = chunk.getWorld();
        if (cp.applied) {
            for (int i = 0; i < cp.pos.length; i++) {
                if (mined.contains(cp.pos[i])) continue;
                Block b = blockAt(w, cp.pos[i]);
                if (b.getType() == cp.orig[i]) b.setType(cp.ore[i], false);
            }
            return;
        }
        List<Long> pos = new ArrayList<>();
        List<Material> ore = new ArrayList<>(), orig = new ArrayList<>();
        int cx = chunk.getX(), cz = chunk.getZ();
        for (Vein v : cp.veins) {
            Random r = new Random(v.seed());
            int sx = v.x(), sy = v.y(), sz = v.z();
            if (v.yMin() >= 0) {
                // veine semée : jusqu'à 8 essais dans le morceau de carte pour partir de la roche, sinon abandonnée
                boolean found = false;
                for (int tries = 0; tries < 8 && !found; tries++) {
                    if (tries > 0) {
                        sx = (cx << 4) + r.nextInt(16);
                        sz = (cz << 4) + r.nextInt(16);
                        sy = v.yMin() + r.nextInt(v.yMax() - v.yMin() + 1);
                    }
                    found = ROCK.contains(w.getBlockAt(sx, sy, sz).getType());
                }
                if (!found) continue;
            }
            Deque<int[]> queue = new ArrayDeque<>();
            Set<Long> seen = new HashSet<>();
            queue.add(new int[]{sx, sy, sz});
            seen.add(key(sx, sy, sz));
            int count = 0;
            while (!queue.isEmpty() && count < v.size()) {
                int[] p = queue.poll();
                if (p[0] >> 4 != cx || p[2] >> 4 != cz) continue;          // la veine reste dans son morceau de carte
                if (p[1] <= w.getMinHeight() || p[1] >= w.getMaxHeight()) continue;
                Block b = w.getBlockAt(p[0], p[1], p[2]);
                Material m = b.getType();
                if (!ROCK.contains(m)) continue;
                double discard = v.kind().exposedDiscard();
                if (discard > 0 && exposed(b) && r.nextDouble() < discard) continue;
                Material o = DEEP_ROCK.contains(m) ? v.kind().deep : v.kind().stone;
                b.setType(o, false);
                long k = key(p[0], p[1], p[2]);
                pos.add(k);
                ore.add(o);
                orig.add(m);
                if (v.kind().special()) placed.add(k);
                count++;
                List<int[]> around = new ArrayList<>(6);
                for (int[] f : FACES) around.add(new int[]{p[0] + f[0], p[1] + f[1], p[2] + f[2]});
                Collections.shuffle(around, r);
                for (int[] n : around)
                    if (seen.add(key(n[0], n[1], n[2]))) queue.add(n);
            }
            blockCount += count;
        }
        cp.pos = pos.stream().mapToLong(Long::longValue).toArray();
        cp.ore = ore.toArray(new Material[0]);
        cp.orig = orig.toArray(new Material[0]);
        cp.applied = true;
        cp.veins.clear();
    }

    /** Le bloc touche-t-il l'air ou un liquide ? (sans charger les morceaux de carte voisins) */
    private static boolean exposed(Block b) {
        World w = b.getWorld();
        for (int[] f : FACES) {
            int x = b.getX() + f[0], z = b.getZ() + f[2];
            if (!w.isChunkLoaded(x >> 4, z >> 4)) continue;
            Block n = w.getBlockAt(x, b.getY() + f[1], z);
            if (n.getType().isAir() || n.isLiquid()) return true;
        }
        return false;
    }

    /** Rend la roche d'origine à la place des minerais encore présents. */
    private static void restore(Chunk chunk, ChunkPlan cp) {
        if (!cp.applied) return;
        World w = chunk.getWorld();
        for (int i = 0; i < cp.pos.length; i++) {
            Block b = blockAt(w, cp.pos[i]);
            if (b.getType() == cp.ore[i]) b.setType(cp.orig[i], false);
        }
    }

    // ── Évènements ───────────────────────────────────────────────────────────

    /** Morceau de carte chargé : il reçoit (à nouveau) ses minerais. */
    static void onChunkLoad(Chunk chunk) {
        if (world == null || (state != State.RUNNING && state != State.DONE) || !chunk.getWorld().equals(world)) return;
        ChunkPlan cp = plan.get(chunkKey(chunk.getX(), chunk.getZ()));
        if (cp != null) apply(chunk, cp);
    }

    /** Minerai cassé ou détruit : un minerai du plan ne repousse pas au rechargement du morceau de carte. */
    static void onRemoved(Block b) {
        if (world == null || plan.isEmpty() || !b.getWorld().equals(world)) return;
        mined.add(key(b.getX(), b.getY(), b.getZ()));
    }

    /**
     * Bloc qu'un sort va détruire : un minerai est noté comme miné.
     * @return vrai si c'est un minerai spécial posé par le plugin (soufflé, il ne donne rien)
     */
    public static boolean destroyed(Block b) {
        if (!OreListener.isOre(b.getType())) return false;
        boolean special = OreKind.specialOf(b.getType()) != null && isPlaced(b);
        onRemoved(b);
        if (special) forget(b);
        return special;
    }

    /** Un minerai du plan déjà miné ne compte plus comme « posé » (évite de le recompter s'il est reposé à la main). */
    static void forget(Block b) {
        given.remove(givenKey(b));
        if (world == null || !b.getWorld().equals(world)) return;
        placed.remove(key(b.getX(), b.getY(), b.getZ()));
    }

    /** Minerais spéciaux posés depuis un bloc donné par /sd give : ils se minent comme ceux du plan (jusqu'au rechargement). */
    private static final Set<String> given = new HashSet<>();

    private static String givenKey(Block b) {
        return b.getWorld().getUID() + ":" + b.getX() + ":" + b.getY() + ":" + b.getZ();
    }

    static void markGiven(Block b) {
        given.add(givenKey(b));
    }

    // ── Fichier des emplacements ─────────────────────────────────────────────

    private static boolean loadSites() {
        if (groups != null) return true;
        Path file = SkyDefender.inst.getDataFolder().toPath().resolve(SITES_FILE);
        try (InputStream in = Files.isRegularFile(file) ? Files.newInputStream(file) : SkyDefender.inst.getResource(SITES_FILE)) {
            if (in == null) return false;
            Sites[] g = new Sites[6];
            for (int i = 0; i < 6; i++) g[i] = new Sites();
            try (BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
                String line;
                while ((line = r.readLine()) != null) {
                    if (line.isEmpty() || line.charAt(0) == '#') continue;
                    String[] f = line.split(",");
                    if (f.length < 5) continue;
                    int layer = switch (f[3].trim()) {
                        case "haut" -> 0;
                        case "milieu" -> 1;
                        default -> 2;
                    };
                    int exposed = f[4].trim().equals("1") ? 1 : 0;
                    g[layer * 2 + exposed].add(Integer.parseInt(f[0].trim()), Integer.parseInt(f[1].trim()),
                            Integer.parseInt(f[2].trim()));
                }
            }
            groups = g;
            int n = 0;
            for (Sites s : g) n += s.n;
            SkyDefender.inst.getLogger().info(SITES_FILE + " : " + n + " emplacements de minerais.");
            return n > 0;
        } catch (IOException | RuntimeException e) {
            SkyDefender.inst.getLogger().log(Level.WARNING, SITES_FILE + " illisible", e);
            return false;
        }
    }

    // ── Clés ─────────────────────────────────────────────────────────────────

    private static long chunkKey(int cx, int cz) {
        return ((long) cx << 32) | (cz & 0xFFFFFFFFL);
    }

    private static long key(int x, int y, int z) {
        return ((long) (x & 0x3FFFFFF) << 38) | ((long) (z & 0x3FFFFFF) << 12) | (y & 0xFFF);
    }

    private static Block blockAt(World w, long k) {
        int x = (int) (k >> 38), z = (int) ((k >> 12) & 0x3FFFFFF), y = (int) (k & 0xFFF);
        if ((x & 0x2000000) != 0) x |= ~0x3FFFFFF;
        if ((z & 0x2000000) != 0) z |= ~0x3FFFFFF;
        if ((y & 0x800) != 0) y |= ~0xFFF;
        return w.getBlockAt(x, y, z);
    }

    /** Texte de l'état pour la page Minerais. */
    public static String status() {
        return switch (state) {
            case IDLE -> "pas encore générés";
            case RUNNING -> "génération en cours…";
            case REVERTING -> "retrait en cours…";
            case DONE -> "générés (" + veinCount + " veines, " + blockCount + " blocs)";
        };
    }
}
