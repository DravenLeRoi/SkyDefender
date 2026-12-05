package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.Safe;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Sound;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.damage.DamageSource;
import org.bukkit.damage.DamageType;
import org.bukkit.entity.Player;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Deathmatch (section « deathmatch » de config.yml) : à la minute donnée, la partie doit se finir.
 * <ul>
 *     <li>les défenseurs n'ont plus de vie bonus : leur prochaine mort les élimine ;</li>
 *     <li>le drapeau est révélé à tous, en surbrillance à travers les murs ;</li>
 *     <li>sous la hauteur minimale, ou hors du rayon de l'île, on perd de la vie : 1 cœur toutes les 5 s pendant 30 s, puis de plus en plus
 *     vite jusqu'aux dégâts maximum (par défaut la moitié de la vie toutes les 2 s au bout de 3 minutes).</li>
 * </ul>
 * Annonces 10, 5, 3 et 1 minute avant ; à 3 et 1 minute, les joueurs hors de l'île reçoivent aussi un titre.
 * Piloté par {@link GameLoop} une fois par seconde.
 */
public final class Deathmatch {

    private Deathmatch() {}

    private static final int[] WARN_MINUTES = {10, 5, 3, 1};
    /** Premières secondes hors de la zone sûre : 1 cœur toutes les 5 s. */
    private static final int GENTLE_SECONDS = 30;
    private static final TextColor RED = TextColor.color(0xFF4A3A);

    private static boolean active = false;
    /** Commande /sd deathmatch : il commence à la prochaine seconde, sans attendre son heure. */
    private static boolean forced = false;
    /** Secondes passées hors de la zone sûre, et secondes depuis le dernier coup, par joueur. */
    private static final Map<UUID, Integer> below = new HashMap<>();
    private static final Map<UUID, Integer> sinceHit = new HashMap<>();

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    public static boolean enabled() {
        return cfg().getBoolean("deathmatch.enabled", true);
    }

    public static boolean isActive() {
        return active;
    }

    /** Commande /sd deathmatch. Faux s'il est désactivé pour la partie ou déjà commencé. */
    public static boolean force() {
        if (!enabled() || active) return false;
        forced = true;
        return true;
    }

    /** Minute de début du deathmatch. */
    public static int minute() {
        return Math.max(1, cfg().getInt("deathmatch.time", 60));
    }

    public static int minY() {
        return cfg().getInt("deathmatch.min-y", 150);
    }

    /** En sécurité pendant le deathmatch : au-dessus de la hauteur minimale ET dans le rayon de l'île. */
    private static boolean isSafe(Location l) {
        return l.getY() >= minY() && SkyDefender.map().isInIslandRadius(l);
    }

    /** Là où il faut être : « au-dessus de la couche 150, à moins de 134 blocs du centre ». */
    public static String safeZone() {
        int r = (int) SkyDefender.map().islandRadius();
        return "au-dessus de la couche " + minY() + (r > 0 ? ", à moins de " + r + " blocs du centre" : "");
    }

    /** Là où l'on perd de la vie : « sous la couche 150 ou à plus de 134 blocs du centre ». */
    public static String deadlyZone() {
        int r = (int) SkyDefender.map().islandRadius();
        return "sous la couche " + minY() + (r > 0 ? " ou à plus de " + r + " blocs du centre" : "");
    }

    /** Nouvelle partie / fin de partie : tout est remis à zéro et le drapeau n'est plus révélé. */
    public static void reset() {
        active = false;
        forced = false;
        below.clear();
        sinceHit.clear();
        Flag.setRevealed(false);
    }

    /** Appelé une fois par seconde par la boucle de jeu. */
    public static void tick(int totalSeconds) {
        if (!enabled()) return;

        if (!active) {
            int left = minute() * 60 - totalSeconds;
            for (int m : WARN_MINUTES)
                if (left == m * 60 && minute() > m) warn(m);
            if (left <= 0 || forced) start();
            return;
        }

        for (Player p : Bukkit.getOnlinePlayers())
            Safe.run("deathmatch, un joueur", () -> hurtIfBelow(p));
    }

    // ── Annonces ─────────────────────────────────────────────────────────────

    private static void warn(int minutes) {
        String when = minutes + (minutes > 1 ? " minutes" : " minute");
        Msg.announceAll(Msg.Tag.GAME,
                Component.text("Deathmatch dans " + when + " !", RED).decorate(TextDecoration.BOLD),
                Msg.text("Montez sur l'île : ").append(Msg.hl(deadlyZone()))
                        .append(Msg.text(", vous perdrez de la vie, de plus en plus vite, jusqu'à la mort.")),
                Msg.text("Les défenseurs n'auront plus de vie bonus : ").append(Msg.hl("une mort sera définitive"))
                        .append(Msg.text(".")),
                Msg.text("Le drapeau sera révélé à tous et se prendra en ").append(Msg.hl(Flag.deathmatchCaptureSeconds() + " s"))
                        .append(Msg.text(".")));
        GameSounds.playAll("game.announce", Sound.ENTITY_EXPERIENCE_ORB_PICKUP, 0.8f, minutes <= 1 ? 0.7f : 1f);

        // Joueurs encore en bas : prévenus en plein écran à 3 minutes et à 1 minute
        if (minutes > 3) return;
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (!inPlay(p) || isSafe(p.getLocation())) continue;
            p.showTitle(Title.title(
                    Component.text("Montez sur l'île !", RED).decorate(TextDecoration.BOLD),
                    Msg.text("Deathmatch dans " + when + " : hors de l'île, vous mourrez."),
                    Title.Times.times(Duration.ofMillis(300), Duration.ofSeconds(4), Duration.ofMillis(800))));
            GameSounds.play(p, "game.border_shrink", Sound.BLOCK_NOTE_BLOCK_PLING, 1f, 0.6f);
        }
    }

    private static void start() {
        active = true;

        // Plus de vie bonus (déconnectés compris) : la prochaine mort d'un défenseur l'élimine
        for (Stats s : SkyDefender.game().stats().values())
            if (s.lives > 1) s.lives = 1;

        Flag.setRevealed(true);
        Flag.refreshSight();   // on ne ramène plus personne : plus rien à cacher aux éliminés
        Location f = Flag.getLocation();
        Component where = f == null ? Msg.text("Le drapeau est révélé à tous.")
                : Msg.text("Le drapeau est révélé : ").append(Msg.hl(f.getBlockX() + " " + f.getBlockY() + " " + f.getBlockZ()))
                        .append(Msg.text(", en surbrillance à travers les murs."));

        Msg.announceAll(Msg.Tag.GAME,
                Component.text("DEATHMATCH !", RED).decorate(TextDecoration.BOLD),
                Msg.text("Plus de vie bonus : ").append(Msg.hl("une mort = éliminé")).append(Msg.text(".")),
                where,
                Msg.text("Prise du drapeau : ").append(Msg.hl(Flag.deathmatchCaptureSeconds() + " s")).append(Msg.text(".")),
                Msg.hl("S" + deadlyZone().substring(1))
                        .append(Msg.text(", vous perdez de la vie, de plus en plus vite. Montez sur l'île !")));
        GameSounds.playAll("game.pvp_enabled", Sound.ENTITY_WITHER_SPAWN, 1f, 0.8f);

        for (Player p : Bukkit.getOnlinePlayers())
            if (inPlay(p))
                p.showTitle(Title.title(
                        Component.text("DEATHMATCH", RED).decorate(TextDecoration.BOLD),
                        Msg.text("Une mort = éliminé. Montez sur l'île !"),
                        Title.Times.times(Duration.ofMillis(300), Duration.ofSeconds(3), Duration.ofMillis(800))));
    }

    // ── Dégâts hors de l'île  ────────────────────────────────────────────────

    /** Joueur encore en jeu, présent physiquement sur la carte (ni éliminé, ni en attente de réapparition). */
    private static boolean inPlay(Player p) {
        Stats s = SkyDefender.game().stats().get(p.getUniqueId());
        return s != null && s.lives > 0 && !p.isDead()
                && p.getGameMode() == GameMode.SURVIVAL && !RespawnScreen.isWaiting(p);
    }

    private static void hurtIfBelow(Player p) {
        UUID id = p.getUniqueId();
        if (!inPlay(p) || !p.getWorld().equals(SkyDefender.map().world()) || isSafe(p.getLocation())) {
            below.remove(id);
            sinceHit.remove(id);
            return;
        }

        // Pendant la prise du drapeau, les dégâts et leur montée sont en pause : un drapeau posé bas reste prenable
        if (Flag.isCapturing(p)) return;

        int t = below.merge(id, 1, Integer::sum);
        int since = sinceHit.merge(id, 1, Integer::sum);

        double max = p.getMaxHealth() * Math.max(0.01, cfg().getDouble("deathmatch.max-damage", 50) / 100.0);
        double ramp = Math.max(GENTLE_SECONDS + 1, cfg().getInt("deathmatch.ramp-seconds", 180));
        // 0 pendant les 30 premières secondes, 1 une fois la montée finie
        double k = Math.max(0, Math.min(1, (t - GENTLE_SECONDS) / (ramp - GENTLE_SECONDS)));
        int interval = (int) Math.round(5 - 3 * k);            // 5 s → 2 s
        double amount = 2 + Math.max(0, max - 2) * k;           // 1 cœur → dégâts maximum

        if (since >= interval) {
            sinceHit.put(id, 0);
            // Ignore l'armure : seule la remontée sauve
            p.damage(amount, DamageSource.builder(DamageType.OUTSIDE_BORDER).build());
        }

        boolean low = p.getLocation().getY() < minY();
        SpellHud.flash(p, Component.text(low
                ? "Deathmatch : remontez sur l'île, au-dessus de la couche " + minY()
                        + " ! (vous êtes en " + p.getLocation().getBlockY() + ")"
                : "Deathmatch : rejoignez l'île, à moins de " + (int) SkyDefender.map().islandRadius()
                        + " blocs du centre !", RED));
    }
}
