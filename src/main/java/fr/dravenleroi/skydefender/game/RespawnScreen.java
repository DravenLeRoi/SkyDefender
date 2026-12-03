package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.ShadowColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.Player;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Écran de réapparition d'un défenseur : pendant son attente il ne voit plus rien (voile noir du pack, affiché
 * en titre plein écran), n'entend plus le chat des joueurs et ne peut plus parler (voir Chat). Seuls restent
 * l'emblème au sablier et le décompte. Sa caméra est attachée à un point fixe très haut au-dessus de l'île (voir
 * WaitCamera) : il ne peut ni bouger ni repérer qui que ce soit. À la fin, le noir se dissipe sur le point de
 * réapparition.
 *
 * Police skydefender:respawn (tools/resourcepack/extras.py). Le voile est un titre, que F1 masque : un effet de
 * cécité est donc posé dans tous les cas.
 */
public final class RespawnScreen {

    private RespawnScreen() {}

    private static final Key FONT = Key.key("skydefender", "respawn");
    private static final char BLACK = '', EMBLEM = '';
    private static final int SPACE_NEG = 0xF300, SPACE_POS = 0xF320, SPACE_COUNT = 12;
    /** Largeur des glyphes en pixels de police (voile : 4 px de texture étirés sur 1024 ; emblème : 28). */
    private static final int BLACK_WIDTH = 1024, EMBLEM_WIDTH = 28;
    /** Largeur d'un chiffre de la police vanilla, espacement compris. */
    private static final int DIGIT_WIDTH = 6;

    private static final TextColor GOLD = TextColor.color(255, 220, 100);

    /** Joueurs en attente de réapparition (lu aussi par le chat, hors du fil principal). */
    private static final Set<UUID> waiting = ConcurrentHashMap.newKeySet();
    private static final Map<UUID, ArmorStand> cameras = new ConcurrentHashMap<>();

    public static boolean isWaiting(Player p) {
        return waiting.contains(p.getUniqueId());
    }

    /** Où se tient ce joueur pendant son attente, ou null s'il n'attend pas. */
    public static Location camera(Player p) {
        ArmorStand camera = cameras.get(p.getUniqueId());
        return camera == null ? null : camera.getLocation();
    }

    // ── Titre ────────────────────────────────────────────────────────────────

    private static String space(int px) {
        StringBuilder sb = new StringBuilder();
        int base = px < 0 ? SPACE_NEG : SPACE_POS;
        int v = Math.abs(px);
        for (int k = 0; k < SPACE_COUNT && v != 0; k++, v >>= 1)
            if ((v & 1) != 0) sb.append((char) (base + k));
        return sb.toString();
    }

    /**
     * Glyphe centré sur le texte du titre (large de {@code textWidth}) sans déplacer ce texte : on recule
     * jusqu'à son bord gauche, on le dessine, puis on revient au point de départ.
     */
    private static String centered(char glyph, int width, int textWidth) {
        int move = textWidth / 2 - width / 2;
        return space(move) + glyph + space(-(move + width + 1));
    }

    private static Component overlay(boolean emblem, int textWidth) {
        String s = centered(BLACK, BLACK_WIDTH, textWidth);
        if (emblem) s += centered(EMBLEM, EMBLEM_WIDTH, textWidth);
        return Component.text(s).font(FONT).color(NamedTextColor.WHITE).shadowColor(ShadowColor.none());
    }

    private static Title countdown(int seconds, boolean first) {
        String number = String.valueOf(seconds);
        if (!SkyDefender.packActive())
            return Title.title(Component.text(number, GOLD), Component.text("Réapparition", NamedTextColor.GRAY),
                    Title.Times.times(Duration.ZERO, Duration.ofMillis(1500), Duration.ZERO));
        Component title = overlay(true, number.length() * DIGIT_WIDTH)
                .append(Component.text(number, GOLD).font(Key.key("minecraft", "default")));
        return Title.title(title, Component.text("Réapparition", TextColor.color(170, 180, 210)),
                Title.Times.times(Duration.ofMillis(first ? 250 : 0), Duration.ofMillis(1500), Duration.ZERO));
    }

    /** Largeur d'un texte de la police vanilla, en pixels (pour centrer le voile dessus). */
    public static int textWidth(String text, boolean bold) {
        fr.dravenleroi.skydefender.sidebar.SidebarFont font = fr.dravenleroi.skydefender.sidebar.SidebarFont.get();
        return font != null ? font.textWidth(text, bold) : text.length() * DIGIT_WIDTH;
    }

    /**
     * Titre sur voile noir plein écran (lancement de partie) : {@code title} large de {@code titleWidth} pixels,
     * sous-titre libre, durées en millisecondes. Sans pack, le titre s'affiche sans voile.
     */
    public static Title veil(Component title, int titleWidth, Component subtitle, int fadeInMs, int stayMs, int fadeOutMs) {
        Title.Times times = Title.Times.times(Duration.ofMillis(fadeInMs), Duration.ofMillis(stayMs), Duration.ofMillis(fadeOutMs));
        if (!SkyDefender.packActive()) return Title.title(title, subtitle, times);
        Component full = overlay(false, titleWidth).append(Component.empty().font(Key.key("minecraft", "default")).append(title));
        return Title.title(full, subtitle, times);
    }

    // ── Cycle ────────────────────────────────────────────────────────────────

    /** Début de l'attente : le joueur est attaché à une caméra fixe au-dessus du point de réapparition. */
    public static void begin(Player p, Location respawn) {
        end(p, false);
        waiting.add(p.getUniqueId());

        ArmorStand camera = WaitCamera.spawn(WaitCamera.above(respawn));
        cameras.put(p.getUniqueId(), camera);

        p.closeInventory();
        p.setGameMode(GameMode.SPECTATOR);
        p.teleport(camera.getLocation());
        p.addPotionEffect(new PotionEffect(PotionEffectType.BLINDNESS, 20 * 600, 0, false, false, false));
        hold(p);
    }

    /** Chaque tick : le joueur reste spectateur, attaché à sa caméra (reposée si son morceau de carte s'est déchargé). */
    public static void hold(Player p) {
        ArmorStand camera = cameras.get(p.getUniqueId());
        if (camera == null) return;
        if (!camera.isValid()) {
            camera = WaitCamera.spawn(camera.getLocation());
            cameras.put(p.getUniqueId(), camera);
        }
        WaitCamera.hold(p, camera);
    }

    /** Une seconde de plus : affiche le décompte. */
    public static void show(Player p, int seconds, boolean first) {
        p.showTitle(countdown(seconds, first));
    }

    /** Fin de l'attente. Avec {@code reveal}, le noir se dissipe en une seconde ; sinon l'écran est rendu aussitôt. */
    public static void end(Player p, boolean reveal) {
        boolean was = waiting.remove(p.getUniqueId());
        ArmorStand camera = cameras.remove(p.getUniqueId());
        WaitCamera.release(p, camera);
        if (p.isOnline()) {
            if (was) {
                p.removePotionEffect(PotionEffectType.BLINDNESS);
                if (reveal && SkyDefender.packActive())
                    p.showTitle(Title.title(overlay(false, 0), Component.empty(),
                            Title.Times.times(Duration.ZERO, Duration.ofMillis(150), Duration.ofMillis(1000))));
                else
                    p.clearTitle();
            }
        }
    }

    /** Fin de partie, arrêt du plugin : plus personne n'attend. */
    public static void clearAll() {
        for (UUID id : new ArrayList<>(waiting)) {
            Player p = Bukkit.getPlayer(id);
            if (p != null) end(p, false);
        }
        waiting.clear();
        cameras.values().forEach(c -> { if (c.isValid()) c.remove(); });
        cameras.clear();
    }
}
