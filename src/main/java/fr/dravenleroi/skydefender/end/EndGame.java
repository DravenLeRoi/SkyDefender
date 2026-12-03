package fr.dravenleroi.skydefender.end;

import fr.dravenleroi.skydefender.end.EndHonors.Honor;
import fr.dravenleroi.skydefender.game.Flag;
import fr.dravenleroi.skydefender.game.GameManager;
import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.Music;
import fr.dravenleroi.skydefender.Safe;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.sound.Sound;
import net.kyori.adventure.sound.SoundStop;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.text.event.HoverEvent;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.FireworkEffect;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.entity.Firework;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.inventory.meta.FireworkMeta;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.util.Vector;

import java.time.Duration;
import java.util.Map;
import java.util.UUID;

/**
 * Fin de partie, en trois temps :
 * <ol>
 *   <li>annonce (8 s) : bandeau VICTOIRE / DÉFAITE en titre, jingle, feux d'artifice aux couleurs du
 *       camp gagnant, caméra qui tourne autour du drapeau (spectateurs attachés à une ItemDisplay) ;</li>
 *   <li>tableau des scores (EndBoard) ouvert à tout le monde, titres honorifiques annoncés dans le chat ;</li>
 *   <li>après {@link #BOARD_SECONDS} s (barre de boss + horloge), tout le monde passe spectateur sur la carte
 *       laissée telle quelle : pas de retour au lobby ni de remise à neuf.</li>
 * </ol>
 */
public class EndGame {

    private static final int ANNOUNCE_TICKS = 160;
    private static final int BOARD_SECONDS = 30;
    private static final double CAMERA_RADIUS = 16, CAMERA_HEIGHT = 9;
    private static final Key FONT_DEFAULT = Key.key("minecraft", "default");

    private static ItemDisplay camera;
    private static BossBar bossBar;

    /** Un attaquant a pris le drapeau : il gagne seul, les autres attaquants perdent. */
    public static void winner(Player p) {
        end(TeamIds.ATTAQUANT, p.getLocation(), p);
    }

    /** Plus aucun attaquant en vie : les défenseurs gagnent. */
    public static void winner() {
        Location flag = Flag.getLocation();
        end(TeamIds.DEFENSEUR, flag != null ? flag.clone().add(0.5, 0, 0.5) : SkyDefender.map().center(), null);
    }

    /** @param solo attaquant seul vainqueur, ou null si les défenseurs gagnent ensemble */
    private static void end(TeamIds win, Location focus, Player solo) {
        GameManager game = SkyDefender.game();
        if (!game.isPlaying()) return;

        Map<UUID, Stats> stats = Map.copyOf(game.stats());
        Map<Honor, UUID> honors = EndHonors.compute(stats.values());

        game.finish();     // ENDING : tâches de partie coupées, tout le monde spectateur, inventaires vidés

        EndBoard board = EndBoard.start(win, solo == null ? null : solo.getUniqueId(), stats, honors, BOARD_SECONDS);
        Safe.each("annonce de fin",
                () -> announce(win, solo),
                () -> startCamera(focus),
                () -> fireworks(focus, win));

        game.track(Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> announceHonors(board), 60L));
        game.track(Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> showBoard(board), ANNOUNCE_TICKS));
    }

    // ── 1. Annonce ───────────────────────────────────────────────────────────

    private static void announce(TeamIds win, Player solo) {
        Component reason = win == TeamIds.DEFENSEUR
                ? Component.text("Les Défenseurs ont protégé le drapeau !")
                : Component.text(solo.getName() + " a pris le drapeau et gagne seul !");
        reason = reason.color(win.color).decorate(TextDecoration.BOLD).font(FONT_DEFAULT);

        Msg.announceAll(Msg.Tag.GAME, Component.text("Fin de la partie : ", Msg.TEXT).append(reason));

        Title.Times times = Title.Times.times(Duration.ofMillis(400), Duration.ofMillis(6000), Duration.ofMillis(1000));
        Sound victory = Sound.sound(Key.key("skydefender", "music.victory"), Sound.Source.MUSIC, Music.volume(), 1f);
        Sound defeat = Sound.sound(Key.key("skydefender", "music.defeat"), Sound.Source.MUSIC, Music.volume(), 1f);

        for (Player p : Bukkit.getOnlinePlayers()) {
            TeamIds team = TeamIds.getTeamOf(p.getUniqueId()).orElse(win);
            // Un attaquant gagne seul : les autres attaquants, même alliés à lui, ont perdu
            boolean won = team == win && (solo == null || team != TeamIds.ATTAQUANT || p.equals(solo)
                    || TeamIds.getTeamOf(p.getUniqueId()).isEmpty());
            String key = team == TeamIds.DEFENSEUR ? "def" : "att";
            p.showTitle(Title.title(EndGui.get().announce(key, won), reason, times));
            p.stopSound(SoundStop.source(Sound.Source.MUSIC));
            p.playSound(won ? victory : defeat, Sound.Emitter.self());
        }
    }

    private static void startCamera(Location focus) {
        removeCamera();
        if (focus == null || focus.getWorld() == null) return;
        Location start = cameraAt(focus, 0);
        camera = focus.getWorld().spawn(start, ItemDisplay.class, d -> {
            d.setPersistent(false);
            d.setTeleportDuration(2);
        });

        SkyDefender.game().track(new BukkitRunnable() {
            int t = 0;

            @Override
            public void run() {
                if (camera == null || !camera.isValid() || t >= ANNOUNCE_TICKS) {
                    cancel();
                    return;
                }
                if (t % 2 == 0)
                    camera.teleport(cameraAt(focus, t / (double) ANNOUNCE_TICKS * Math.PI * 0.9));
                for (Player p : Bukkit.getOnlinePlayers()) {
                    if (p.getGameMode() != GameMode.SPECTATOR) p.setGameMode(GameMode.SPECTATOR);
                    if (p.getSpectatorTarget() != camera) {
                        if (p.getWorld() != camera.getWorld() || p.getLocation().distanceSquared(camera.getLocation()) > 4)
                            p.teleport(camera.getLocation());
                        // Pas avant que la caméra lui ait été envoyée : son jeu ignorerait l'accroche, donnée une seule fois
                        if (camera.isTrackedBy(p)) p.setSpectatorTarget(camera);
                    }
                }
                t++;
            }
        }.runTaskTimer(SkyDefender.inst, 1L, 1L));
    }

    /** Position de la caméra sur son cercle, tournée vers le drapeau. */
    private static Location cameraAt(Location focus, double angle) {
        Location eye = focus.clone().add(Math.cos(angle) * CAMERA_RADIUS, CAMERA_HEIGHT, Math.sin(angle) * CAMERA_RADIUS);
        Vector look = focus.clone().add(0, 1.5, 0).toVector().subtract(eye.toVector());
        eye.setDirection(look);
        return eye;
    }

    private static void fireworks(Location focus, TeamIds win) {
        if (focus == null || focus.getWorld() == null) return;
        Color main = Color.fromRGB(win.color.red(), win.color.green(), win.color.blue());
        SkyDefender.game().track(new BukkitRunnable() {
            int count = 0;

            @Override
            public void run() {
                if (count++ >= 12) {
                    cancel();
                    return;
                }
                for (int i = 0; i < 2; i++) {
                    double a = Math.random() * Math.PI * 2, r = 4 + Math.random() * 6;
                    Location loc = focus.clone().add(Math.cos(a) * r, 1 + Math.random() * 3, Math.sin(a) * r);
                    focus.getWorld().spawn(loc, Firework.class, fw -> {
                        FireworkMeta meta = fw.getFireworkMeta();
                        meta.addEffect(FireworkEffect.builder()
                                .withColor(main, Color.WHITE)
                                .withFade(Color.fromRGB(255, 215, 90))
                                .with(Math.random() < 0.3 ? FireworkEffect.Type.STAR : FireworkEffect.Type.BALL_LARGE)
                                .trail(true).flicker(true).build());
                        meta.setPower(1);
                        fw.setFireworkMeta(meta);
                    });
                }
            }
        }.runTaskTimer(SkyDefender.inst, 5L, 10L));
    }

    // ── 2. Titres et tableau ─────────────────────────────────────────────────

    private static void announceHonors(EndBoard board) {
        Map<Honor, UUID> honors = board.honors();
        if (honors.isEmpty()) return;
        java.util.List<Component> lines = new java.util.ArrayList<>();
        for (Honor h : Honor.values()) {
            UUID u = honors.get(h);
            if (u == null) continue;
            Stats s = board.statsOf(u);
            lines.add(Component.text(h.title, Msg.GOLD).decorate(TextDecoration.BOLD)
                    .append(Component.text(" : ", Msg.MUTED).decoration(TextDecoration.BOLD, false))
                    .append(Component.text(board.nameOf(u), Msg.TEXT).decoration(TextDecoration.BOLD, false))
                    .append(Component.text(" (" + EndBoard.honorValue(h, s) + ")", Msg.MUTED).decoration(TextDecoration.BOLD, false))
                    .hoverEvent(HoverEvent.showText(Component.text(h.reason, Msg.MUTED))));
        }
        Msg.announceAll(Msg.Tag.INFO, Component.text("Titres de la partie", Msg.GOLD).decorate(TextDecoration.BOLD),
                lines.toArray(new Component[0]));
    }

    private static void showBoard(EndBoard board) {
        removeCamera();
        for (Player p : Bukkit.getOnlinePlayers())
            Safe.run("tableau des scores, un joueur", () -> prepare(p, board));

        bossBar = BossBar.bossBar(bossText(BOARD_SECONDS), 1f, BossBar.Color.YELLOW, BossBar.Overlay.NOTCHED_10);
        for (Player p : Bukkit.getOnlinePlayers()) p.showBossBar(bossBar);

        SkyDefender.game().track(new BukkitRunnable() {
            int left = BOARD_SECONDS;

            @Override
            public void run() {
                left--;
                if (left <= 0) {
                    cancel();
                    freeze();
                    return;
                }
                if (bossBar != null) {
                    bossBar.name(bossText(left));
                    bossBar.progress(Math.max(0f, left / (float) BOARD_SECONDS));
                    for (Player p : Bukkit.getOnlinePlayers()) p.showBossBar(bossBar);
                }
                board.tick(left);
                if (left <= 3)
                    for (Player p : Bukkit.getOnlinePlayers())
                        p.playSound(Sound.sound(Key.key("skydefender", "game.countdown_final"), Sound.Source.MASTER, 0.8f, 1f), Sound.Emitter.self());
            }
        }.runTaskTimer(SkyDefender.inst, 20L, 20L));
    }

    /** Met le joueur en état « écran de fin » (aventure en vol, invulnérable) et lui ouvre le tableau. */
    static void prepare(Player p, EndBoard board) {
        if (p.getGameMode() == GameMode.SPECTATOR) p.setSpectatorTarget(null);
        p.setGameMode(GameMode.ADVENTURE);
        p.setAllowFlight(true);
        p.setFlying(true);
        p.setInvulnerable(true);
        p.setFireTicks(0);
        board.open(p);
    }

    private static Component bossText(int seconds) {
        return Component.text("Fin du tableau des scores dans ", NamedTextColor.WHITE)
                .append(Component.text(seconds + " s", TextColor.color(255, 215, 90)).decorate(TextDecoration.BOLD));
    }

    /** Vrai pendant l'annonce (caméra active). */
    static boolean inAnnounce() {
        return camera != null;
    }

    // ── 3. Nettoyage (fin du tableau, arrêt du plugin) ───────────────────────

    private static void removeCamera() {
        if (camera != null) {
            for (Player p : Bukkit.getOnlinePlayers())
                if (p.getSpectatorTarget() == camera) p.setSpectatorTarget(null);
            camera.remove();
            camera = null;
        }
    }

    /**
     * Fin du tableau des scores : la carte reste telle que la partie l'a laissée et tout le monde passe
     * spectateur. On reste dans l'état ENDING (pas de retour au lobby) jusqu'au redémarrage du plugin, qui
     * recrée la carte depuis le modèle.
     */
    private static void freeze() {
        cleanup();
        for (Player p : Bukkit.getOnlinePlayers()) {
            p.closeInventory();
            p.getInventory().clear();
            p.setGameMode(GameMode.SPECTATOR);
        }
        Msg.broadcast(Msg.Tag.GAME, Msg.muted("La partie est terminée : vous êtes spectateurs."));
    }

    public static void cleanup() {
        removeCamera();
        if (bossBar != null) {
            for (Player p : Bukkit.getOnlinePlayers()) p.hideBossBar(bossBar);
            bossBar = null;
        }
        boolean wasEnding = EndBoard.current() != null;
        EndBoard.stop();
        if (wasEnding)
            for (Player p : Bukkit.getOnlinePlayers()) {
                p.setInvulnerable(false);
                p.setFlying(false);
                p.setAllowFlight(false);
                p.clearTitle();
            }
    }
}
