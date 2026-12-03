package fr.dravenleroi.skydefender;

import net.kyori.adventure.key.Key;
import net.kyori.adventure.sound.Sound;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;

/**
 * Sons de partie du pack ({@code skydefender:game.*}, voir resourcepack/CONTRAT.md §4), joués au joueur seul.
 * Si le pack n'est pas envoyé (resource-pack.enabled: false), le son vanilla d'origine est joué à la place.
 */
public final class GameSounds {

    private GameSounds() {}

    public static void play(Player p, String event, org.bukkit.Sound fallback, float volume, float pitch) {
        if (SkyDefender.packActive())
            p.playSound(Sound.sound(Key.key("skydefender", event), Sound.Source.MASTER, volume, pitch), Sound.Emitter.self());
        else if (fallback != null)
            p.playSound(p.getLocation(), fallback, volume, pitch);
    }

    public static void play(Player p, String event, org.bukkit.Sound fallback) {
        play(p, event, fallback, 1f, 1f);
    }

    /** Joue le son à tous les joueurs connectés, chacun à sa position. */
    public static void playAll(String event, org.bukkit.Sound fallback, float volume, float pitch) {
        for (Player p : Bukkit.getOnlinePlayers())
            play(p, event, fallback, volume, pitch);
    }

    public static void playAll(String event, org.bukkit.Sound fallback) {
        playAll(event, fallback, 1f, 1f);
    }
}
