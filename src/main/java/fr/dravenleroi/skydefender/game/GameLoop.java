package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.end.EndGame;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.Safe;
import fr.dravenleroi.skydefender.ScoreboardManager;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Sound;
import org.bukkit.entity.Player;
import org.bukkit.scheduler.BukkitRunnable;

/** Boucle d'une partie (1 tick) : scoreboard, conditions de victoire, évènements temporels. */
public class GameLoop extends BukkitRunnable {

    public static final int INVULNERABILITY_SECONDS = 30;
    private static final int SIDEBAR_PERIOD = 5;

    private final GameManager game;

    private final boolean borderEnabled;
    private final int borderMinute;

    private int ticks = 0;
    private boolean pvpWarned = false;

    /** Boucle de la partie en cours (null hors partie), et ce que la commande /sd a demandé d'avancer. */
    private static GameLoop current;
    private boolean pvpForced, borderForced;

    public GameLoop(SkyDefender plugin, GameManager game) {
        this.game = game;
        this.borderEnabled = plugin.getConfig().getBoolean("border.activated");
        this.borderMinute = plugin.getConfig().getInt("border.time");
        Borders.setCloses(borderEnabled);
        current = this;
    }

    /** Vrai si la bordure de la partie en cours se resserre un jour (border.activated au lancement). */
    public static boolean borderEnabled() {
        return current != null && current.borderEnabled;
    }

    /** Commande /sd pvp : le PvP s'active à la prochaine seconde, comme à l'heure prévue. Faux hors partie. */
    public static boolean forcePvp() {
        if (current == null || current.isCancelled()) return false;
        current.pvpForced = true;
        return true;
    }

    /** Commande /sd bordure : la bordure commence à se réduire à la prochaine seconde. Faux hors partie ou sans bordure. */
    public static boolean forceBorder() {
        if (current == null || current.isCancelled() || !current.borderEnabled) return false;
        current.borderForced = true;
        return true;
    }

    @Override
    public void run() {

        if (!game.isPlaying()) {
            cancel();
            if (current == this) current = null;
            return;
        }

        // Compté d'abord : une panne plus bas ne doit pas arrêter le temps de la partie
        int tick = ticks++;
        int totalSeconds = tick / 20;
        int min = totalSeconds / 60;
        int sec = totalSeconds % 60;

        // La sidebar est redessinée 4 fois par seconde : assez pour la boussole, sans la recalculer à chaque tick
        boolean sidebar = tick % SIDEBAR_PERIOD == 0;

        for (Player ps : Bukkit.getOnlinePlayers()) {
            if (sidebar)
                Safe.run("tableau latéral", () -> new ScoreboardManager(ps).gameSidebar(min, sec));

            if (TeamIds.DEFENSEUR.hasPlayer(ps.getUniqueId()))
                Safe.run("feux de camp", () -> CampFire.check(ps));
        }

        if (!GameManager.playtest() && TeamIds.playersAlive(TeamIds.ATTAQUANT) < 1) {
            Safe.run("victoire des défenseurs", () -> EndGame.winner());
            return;
        }

        // Les évènements temporels sont vérifiés une fois par seconde
        if (tick % 20 == 0)
            checkEvents(totalSeconds, min);
    }

    /** Chaque évènement est marqué comme fait avant d'être annoncé : en cas de panne, il n'est pas rejoué chaque seconde. */
    private void checkEvents(int totalSeconds, int min) {
        Safe.run("joueurs déconnectés", () -> game.checkDisconnected());
        Safe.run("deathmatch", () -> Deathmatch.tick(totalSeconds));

        if (game.isInvulnerable() && totalSeconds >= INVULNERABILITY_SECONDS)
            game.setInvulnerable(false);

        if (borderEnabled && !game.isBorderShrinking() && (min >= borderMinute || borderForced)) {
            game.setBorderShrinking(true);
            Safe.run("bordure", () -> {
                Borders.reduce();
                Msg.announceAll(Msg.Tag.GAME, Component.text("La bordure commence à se réduire : le brouillard avance !", Msg.GOLD),
                        Msg.text("Il se resserre autour de l'île : ne restez pas dedans."));
                GameSounds.playAll("game.border_shrink", Sound.BLOCK_NOTE_BLOCK_PLING);
            });
        }

        // Rappel une minute avant le PvP : le temps de rentrer se préparer
        if (!game.isPvp() && !pvpWarned && game.pvpMinute() >= 2 && min >= game.pvpMinute() - 1) {
            pvpWarned = true;
            Safe.run("rappel du PvP", () -> {
                Shield.crack();
                Msg.broadcast(Msg.Tag.GAME, Msg.text("Le PvP s'active dans ").append(Msg.hl("1 minute")).append(Msg.text(" !")));
                GameSounds.playAll("game.announce", Sound.ENTITY_EXPERIENCE_ORB_PICKUP, 0.6f, 1.2f);
            });
        }

        if (!game.isPvp() && (min >= game.pvpMinute() || pvpForced)) {
            pvpWarned = true;
            boolean shielded = totalSeconds > 0 && Shield.active();
            game.setPvp(true);
            Safe.run("annonce du PvP", () -> {
                Msg.announceAll(Msg.Tag.GAME, Component.text("Le PvP est activé !", Msg.BAD).decorate(TextDecoration.BOLD),
                        Msg.text("Les défenseurs ne peuvent plus déplacer le drapeau."));
                GameSounds.playAll("game.pvp_enabled", Sound.BLOCK_NOTE_BLOCK_PLING);
            });

            for (Player ps : Bukkit.getOnlinePlayers())
                if (!ps.isDead() && ps.getGameMode() != GameMode.SPECTATOR)
                    Safe.run("soin du PvP", () -> ps.setHealth(ps.getMaxHealth()));

            if (shielded) Safe.run("bouclier brisé", () -> Shield.shatter());
        }
    }
}
