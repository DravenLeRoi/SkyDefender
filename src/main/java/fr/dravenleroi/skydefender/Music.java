package fr.dravenleroi.skydefender;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import fr.dravenleroi.skydefender.game.GameManager;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.sound.Sound;
import net.kyori.adventure.sound.SoundStop;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Musiques du pack (resourcepack/CONTRAT.md §7) : boucle du lobby tant qu'on attend, fanfare au départ,
 * boucle de combat à partir de l'activation du PvP. Les jingles de victoire / défaite sont joués par EndGame.
 *
 * Le client ne sait pas boucler un son : chaque boucle est relancée pile à la fin du morceau. Les durées
 * viennent de durees_musiques.json (écrit par build_pack.py, embarqué dans le jar), sinon des valeurs du contrat.
 * Réglages : section « music » de config.yml.
 */
public final class Music {

    private Music() {}

    public enum Track {
        LOBBY("music.lobby", "lobby", 101.053),
        COMBAT("music.combat", "combat", 58.182);

        final Key key;
        final String id;
        long durationMs;

        Track(String event, String id, double seconds) {
            this.key = Key.key("skydefender", event);
            this.id = id;
            this.durationMs = Math.round(seconds * 1000);
        }
    }

    private record Playing(Track track, long startedAt) {}

    /** Délai après la connexion avant de lancer une musique : le client finit de charger le monde. */
    private static final long JOIN_DELAY_MS = 3000;

    private static final Map<UUID, Playing> playing = new HashMap<>();
    private static final Map<UUID, Long> firstSeen = new HashMap<>();

    public static void start(SkyDefender plugin) {
        loadDurations(plugin);
        Bukkit.getScheduler().runTaskTimer(plugin, Music::tick, 20L, 1L);
    }

    private static void loadDurations(SkyDefender plugin) {
        try (InputStream in = plugin.getResource("durees_musiques.json")) {
            if (in == null) return;
            JsonObject o = JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
            for (Track t : Track.values())
                if (o.has(t.id)) t.durationMs = Math.round(o.get(t.id).getAsDouble() * 1000);
        } catch (Exception e) {
            plugin.getLogger().warning("durees_musiques.json illisible : durées par défaut des musiques (" + e + ")");
        }
    }

    private static boolean enabled(String track) {
        return SkyDefender.packActive() && SkyDefender.inst.getConfig().getBoolean("music." + track, true);
    }

    public static float volume() {
        return (float) Math.max(0, Math.min(1, SkyDefender.inst.getConfig().getDouble("music.volume", 1.0)));
    }

    /** Morceau qui doit tourner en ce moment (le même pour tout le monde), ou null. */
    private static Track wanted() {
        GameManager game = SkyDefender.game();
        if (game.isLobby()) return enabled("lobby") ? Track.LOBBY : null;
        if (game.isPlaying() && game.isPvp()) return enabled("combat") ? Track.COMBAT : null;
        return null;
    }

    private static void tick() {
        Track wanted = wanted();
        long now = System.currentTimeMillis();

        for (Player p : Bukkit.getOnlinePlayers()) {
            UUID id = p.getUniqueId();
            Playing current = playing.get(id);
            long seen = firstSeen.computeIfAbsent(id, u -> now);

            if (wanted == null) {
                if (current != null) {
                    p.stopSound(SoundStop.named(current.track().key));
                    playing.remove(id);
                }
                continue;
            }

            if (now - seen < JOIN_DELAY_MS) continue;

            if (current == null || current.track() != wanted) {
                // Changement de morceau : on coupe tout ce qui joue dans la catégorie Musique (vanilla comprise)
                p.stopSound(SoundStop.source(Sound.Source.MUSIC));
                play(p, wanted, now);
            } else if (now - current.startedAt() >= wanted.durationMs) {
                play(p, wanted, now);   // boucle
            }
        }

        playing.keySet().removeIf(u -> Bukkit.getPlayer(u) == null);
        firstSeen.keySet().removeIf(u -> Bukkit.getPlayer(u) == null);
    }

    private static void play(Player p, Track track, long now) {
        p.playSound(Sound.sound(track.key, Sound.Source.MUSIC, volume(), 1f), Sound.Emitter.self());
        playing.put(p.getUniqueId(), new Playing(track, now));
    }

    /** Jingle joué une fois à tout le monde (ex. « music.start » au début de la partie). */
    public static void jingle(String event) {
        if (!enabled("jingles")) return;
        Sound sound = Sound.sound(Key.key("skydefender", event), Sound.Source.MUSIC, volume(), 1f);
        for (Player p : Bukkit.getOnlinePlayers()) {
            p.stopSound(SoundStop.source(Sound.Source.MUSIC));
            p.playSound(sound, Sound.Emitter.self());
        }
        playing.clear();
    }

    /**
     * Le pack vient de finir de se charger chez ce joueur (pack envoyé en jeu, ou rechargé) : une boucle lancée
     * avant était muette, on la relance une seconde plus tard.
     */
    public static void restart(Player p) {
        Playing current = playing.remove(p.getUniqueId());
        if (current != null) p.stopSound(SoundStop.named(current.track().key));
        firstSeen.put(p.getUniqueId(), System.currentTimeMillis() - JOIN_DELAY_MS + 1000);
    }

    /** Arrêt du plugin : coupe les boucles en cours (un rechargement à chaud les relancerait par-dessus). */
    public static void stopAll() {
        for (Player p : Bukkit.getOnlinePlayers()) {
            Playing current = playing.get(p.getUniqueId());
            if (current != null) p.stopSound(SoundStop.named(current.track().key));
        }
        playing.clear();
        firstSeen.clear();
    }
}
