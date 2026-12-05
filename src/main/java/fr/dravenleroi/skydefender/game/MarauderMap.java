package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.ShadowColor;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.World;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;
import org.bukkit.scheduler.BukkitTask;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Carte du Maraudeur, <b>fixe en haut à gauche de l'écran</b> au lobby et pendant la partie (aucun objet en main), sur le
 * modèle de la carte du Dungeon Escape de PartyGames : disque de parchemin vu de dessus couvrant la bordure
 * courante (structures déjà dessinées), château, coéquipiers et flèche du joueur tournée selon son regard.
 * Le drapeau n'y figure pas : on ne doit pas pouvoir le localiser (demande de l'utilisateur, 2026-11-23).
 *
 * <p>Affichage : titres de deux barres de boss blanches (rendues invisibles par le pack), faits de glyphes de
 * la police {@code skydefender:maraudeur} posés au texel près par des espaces.</p>
 * <ul>
 *   <li>la 1<sup>re</sup> barre porte le <b>fond</b> (parchemin de la bordure, château) : renvoyée seulement
 *       quand il change (bordure qui passe sous 350 ou 200) ;</li>
 *   <li>la 2<sup>e</sup>, dessinée par-dessus, porte les <b>icônes</b> : renvoyée seulement quand une icône
 *       bouge ou tourne (pas de clignotement : le fond n'est jamais renvoyé pour un déplacement).</li>
 * </ul>
 * <p>Le shader de texte du pack déplace ces titres (couleur exacte {@link #MARK}) en haut à gauche de l'écran
 * et les met à l'échelle de sa hauteur. Les deux barres doivent être les deux premières de l'écran (leur
 * ligne est fixée dans la police) : à l'affichage, les barres déjà présentes sont remises après elles.
 * Géométrie, ordre des sprites et codes : {@code tools/resourcepack/maraudeur.py} (doivent rester identiques).</p>
 *
 * <p>Qui voit quoi : chacun voit sa propre flèche ; seul un défenseur en jeu voit aussi les autres défenseurs
 * en vie (point bleu). Tout le monde voit le Maître de la Mort (porteur des 3 reliques, point doré). Les attaquants, éliminés et spectateurs ne voient aucun autre joueur. Tout le monde voit
 * le château.</p>
 */
public final class MarauderMap {

    // ------------------------------------------------------------------ géométrie (= maraudeur.py)
    /** Côté du panneau (texels) ; le fond est fait de 4 tuiles de TILE x TILE. */
    private static final int PANEL = 256, TILE = PANEL / 2;
    private static final int CASTLE = 15, ALLY = 9, ARROW = 15;
    /**
     * Marge autour du disque du fond, et côté du disque (= EDGE et INNER de maraudeur.py). À la bordure, le centre de
     * l'icône est sur le bord du disque : sans cette marge, la flèche s'arrêtait une trentaine de blocs avant le brouillard.
     */
    private static final int EDGE = 8, INNER = PANEL - 2 * EDGE;
    /**
     * Bordures pour lesquelles le pack a un fond, et emprise en blocs de chaque image (x et z, bornes incluses) :
     * le fond est un disque de rayon = bordure inscrit dans l'image.
     */
    private static final int[] BORDERS = {200, 350, 500};
    private static final int[][] EMPRISES = {{-200, 199}, {-350, 349}, {-500, 499}};
    private static final int CODE_BASE = 0xF0000, STRIDE = 512, SPACE_BASE = 0xF800;
    private static final Key FONT = Key.key("skydefender", "maraudeur");
    /** Couleur reconnue par le shader du pack (placement en haut à gauche). */
    private static final TextColor MARK = TextColor.color(0xFFFEFD);
    private static final long PERIOD = 2L;

    // ------------------------------------------------------------------ sprites (ordre de SPRITES, maraudeur.py)
    private static int background(int border, int tile) {
        return 4 * border + tile;
    }

    private static final int S_CASTLE = 12, S_ALLY_DEF = 13, S_ME = 15;
    /** Point doré du Maître de la Mort (porteur des 3 reliques, taille ALLY, barre 2), visible de tous. */
    private static final int S_RELICS = 14;

    /**
     * Taille de la carte, au choix de chaque joueur (/sd info), gardée avec lui. Le shader du pack la lit dans le bleu
     * de la couleur du texte : {@link #MARK} = ×1, puis en descendant de 1 : ×0,5, ×1,5, ×0,75, ×1,25 (maraudeur.py).
     */
    public enum Size {
        SMALL("×0,5", 0xFFFEFC), SMALLER("×0,75", 0xFFFEFA), NORMAL("×1", 0xFFFEFD), LARGER("×1,25", 0xFFFEF9),
        LARGE("×1,5", 0xFFFEFB);

        private static final org.bukkit.NamespacedKey KEY = new org.bukkit.NamespacedKey("skydefender", "map_size");
        public final String label;
        private final TextColor mark;

        Size(String label, int mark) {
            this.label = label;
            this.mark = TextColor.color(mark);
        }

        public Size next() {
            return values()[(ordinal() + 1) % values().length];
        }

        public static Size of(Player p) {
            String raw = p.getPersistentDataContainer().get(KEY, org.bukkit.persistence.PersistentDataType.STRING);
            if (raw != null)
                for (Size s : values()) if (s.name().equals(raw)) return s;
            return NORMAL;
        }

        /** Change la taille ; la carte affichée est refaite au prochain passage (2 ticks). */
        public static void set(Player p, Size size) {
            if (size == NORMAL) p.getPersistentDataContainer().remove(KEY);
            else p.getPersistentDataContainer().set(KEY, org.bukkit.persistence.PersistentDataType.STRING, size.name());
            Bars b = bars.remove(p.getUniqueId());
            if (b != null) hide(p.getUniqueId(), b);
        }
    }

    /** Les deux barres d'un joueur et ce qu'elles affichent. */
    private static final class Bars {
        final BossBar base, top;
        final TextColor mark;
        String baseText, topText;

        Bars(String baseText, String topText, TextColor mark) {
            this.mark = mark;
            this.base = bar(baseText, mark);
            this.top = bar(topText, mark);
            this.baseText = baseText;
            this.topText = topText;
        }
    }

    private static final Map<UUID, Bars> bars = new HashMap<>();
    private static BukkitTask task;

    private MarauderMap() {
    }

    public static void start(Plugin plugin) {
        stop();
        task = Bukkit.getScheduler().runTaskTimer(plugin, MarauderMap::refresh, 20L, PERIOD);
    }

    /** Arrêt du plugin : plus de carte. */
    public static void stop() {
        if (task != null) task.cancel();
        task = null;
        hideAll();
    }

    private static void hideAll() {
        for (Map.Entry<UUID, Bars> e : bars.entrySet()) hide(e.getKey(), e.getValue());
        bars.clear();
    }

    private static void hide(UUID id, Bars b) {
        Player p = Bukkit.getPlayer(id);
        if (p == null) return;
        p.hideBossBar(b.top);
        p.hideBossBar(b.base);
    }

    private static void refresh() {
        // Au lobby aussi (demandé le 2026-12-05) ; pas pendant le lancement ni sur l'écran de fin
        if (!SkyDefender.game().isPlaying() && !SkyDefender.game().is(fr.dravenleroi.skydefender.GameState.WAITING)) {
            if (!bars.isEmpty()) hideAll();
            return;
        }
        World world;
        try {
            world = SkyDefender.map().world();
        } catch (IllegalStateException e) {
            hideAll();
            return;
        }

        int border = borderIndex(Borders.getRadius());
        String base = drawBase(border);

        Set<UUID> present = new HashSet<>();
        for (Player viewer : world.getPlayers()) {
            if (fr.dravenleroi.skydefender.HudPrefs.MAP.hidden(viewer)) continue;   // /sd map : retirée plus bas
            present.add(viewer.getUniqueId());
            String top = drawTop(viewer, world, border);
            Bars b = bars.get(viewer.getUniqueId());
            if (b == null) {
                b = new Bars(base, top, Size.of(viewer).mark);
                bars.put(viewer.getUniqueId(), b);
                showFirst(viewer, b);
                continue;
            }
            if (!base.equals(b.baseText)) {
                b.baseText = base;
                b.base.name(name(base, b.mark));
            }
            if (!top.equals(b.topText)) {
                b.topText = top;
                b.top.name(name(top, b.mark));
            }
        }
        // Partis du monde de la partie (ou déconnectés) : plus de carte
        for (Iterator<Map.Entry<UUID, Bars>> it = bars.entrySet().iterator(); it.hasNext(); ) {
            Map.Entry<UUID, Bars> e = it.next();
            if (present.contains(e.getKey())) continue;
            hide(e.getKey(), e.getValue());
            it.remove();
        }
    }

    /**
     * Montre les deux barres de la carte en tête de liste : le client empile les barres dans l'ordre où il les
     * reçoit, et la police place la carte d'après la ligne des deux premières. Les autres barres déjà affichées
     * (bandeau de parole, prise du drapeau) sont retirées puis remises après.
     */
    private static void showFirst(Player viewer, Bars b) {
        List<BossBar> others = new ArrayList<>();
        for (BossBar other : viewer.activeBossBars()) others.add(other);
        others.forEach(viewer::hideBossBar);
        // Le fond d'abord : la barre suivante (les icônes) est dessinée par-dessus
        viewer.showBossBar(b.base);
        viewer.showBossBar(b.top);
        others.forEach(viewer::showBossBar);
    }

    private static Component name(String text, TextColor mark) {
        return Component.text(text).font(FONT).color(mark).shadowColor(ShadowColor.none());
    }

    private static BossBar bar(String text, TextColor mark) {
        return BossBar.bossBar(name(text, mark), 0f, BossBar.Color.WHITE, BossBar.Overlay.PROGRESS);
    }

    /** Plus petit fond qui contient toute la bordure (le plus grand au-delà de 500). */
    private static int borderIndex(double radius) {
        for (int i = 0; i < BORDERS.length; i++)
            if (radius <= BORDERS[i] + 0.5) return i;
        return BORDERS.length - 1;
    }

    // ================================================================== barre 1 : le fond

    private static String drawBase(int border) {
        Line line = new Line();
        for (int k = 0; k < 4; k++)
            line.put(background(border, k), TILE, (k % 2) * TILE, (k / 2) * TILE);
        Location castle = SkyDefender.map().castle();
        icon(line, S_CASTLE, CASTLE, border, castle.getX(), castle.getZ());
        return line.finish();
    }

    // ================================================================== barre 2 : icônes

    private static String drawTop(Player viewer, World world, int border) {
        Line line = new Line();

        // Seul un défenseur en jeu voit les autres défenseurs en vie (point bleu) ; personne d'autre ne voit
        // les autres joueurs (demande de l'utilisateur, 2026-11-22)
        GameManager game = SkyDefender.game();
        if (TeamIds.DEFENSEUR.hasPlayer(viewer.getUniqueId()) && !game.isOut(viewer)) {
            for (Player p : world.getPlayers()) {
                if (p.equals(viewer) || p.isDead() || game.isOut(p)) continue;
                if (!TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId())) continue;
                Location l = p.getLocation();
                icon(line, S_ALLY_DEF, ALLY, border, l.getX(), l.getZ());
            }
        }
        // Maître de la Mort (les 3 reliques) : point doré visible de tous, pour pouvoir le traquer
        Player master = Relics.master();
        if (master != null && !master.equals(viewer) && master.getWorld().equals(world)
                && !master.isDead() && !game.isOut(master)) {
            Location l = master.getLocation();
            icon(line, S_RELICS, ALLY, border, l.getX(), l.getZ());
        }
        // Soi-même au-dessus de tout
        Location me = viewer.getLocation();
        icon(line, S_ME + direction(me.getYaw()), ARROW, border, me.getX(), me.getZ());
        return line.finish();
    }

    /** Icône centrée sur la position (x, z) en blocs ; hors du disque, son centre reste sur le bord. */
    private static void icon(Line line, int sprite, int size, int border, double x, double z) {
        int lo = EMPRISES[border][0];
        double blocks = EMPRISES[border][1] - lo + 1;
        double px = EDGE + (x - lo) * INNER / blocks, py = EDGE + (z - lo) * INNER / blocks;
        double c = PANEL / 2.0, lim = INNER / 2.0, d = Math.hypot(px - c, py - c);
        if (d > lim) {
            px = c + (px - c) * lim / d;
            py = c + (py - c) * lim / d;
        }
        int ix = (int) Math.round(px - size / 2.0), iy = (int) Math.round(py - size / 2.0);
        line.put(sprite, size, Math.clamp(ix, 0, PANEL - size), Math.clamp(iy, 0, PANEL - size));
    }

    /** Regard → flèche (0 à 15, 0 = sud comme le yaw vanilla, sens horaire ; nord en haut de la carte). */
    private static int direction(float yaw) {
        float normalized = yaw % 360f;
        if (normalized < 0f) normalized += 360f;
        return Math.round(normalized / 360f * 16f) % 16;
    }

    // ================================================================== mise en page

    /**
     * Une ligne de texte dont chaque glyphe est posé en (x, y) texels : x par des espaces (avance d'un glyphe =
     * sa largeur + 1), y par le choix de l'exemplaire du glyphe.
     */
    private static final class Line {
        private final StringBuilder text = new StringBuilder(256);
        private int cursor;

        void put(int sprite, int width, int x, int y) {
            move(x - cursor);
            text.appendCodePoint(CODE_BASE + STRIDE * sprite + y);
            cursor = x + width + 1;
        }

        private void move(int dx) {
            while (dx != 0) {
                int step = Math.min(256, Integer.highestOneBit(Math.abs(dx)));
                int k = Integer.numberOfTrailingZeros(step);
                text.append((char) (SPACE_BASE + (dx > 0 ? k : 16 + k)));
                dx -= dx > 0 ? step : -step;
            }
        }

        /** Largeur totale fixe (panneau + 1) : la barre de boss centre toujours la carte au même endroit. */
        String finish() {
            move(PANEL + 1 - cursor);
            return text.toString();
        }
    }
}
