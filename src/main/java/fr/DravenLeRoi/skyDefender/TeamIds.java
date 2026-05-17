package fr.DravenLeRoi.skyDefender;

import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.Player;

import java.util.*;

public enum TeamIds {

    ATTAQUANT  ("Attaquant",  TextColor.color(255, 27,  0), Material.RED_BANNER, new Location(Bukkit.getWorld("world"), 901.5, 128, 1099.5, -135, 0)),
    DEFFENSEUR   ("Deffenseur", TextColor.color(6,   124, 255),   Material.BLUE_BANNER, new Location(Bukkit.getWorld("world"), 901.5, 128, 901.5, -45, 0));

    // ── Données fixes ────────────────────────────────────────────────────────

    public final String name;
    public final TextColor color;
    public final Material banner;
    public final Location spawn;
    // ── Joueurs ──────────────────────────────────────────────────────────────

    private final List<UUID> players = new ArrayList<>();

    TeamIds(String name, TextColor color, Material banner, Location spawn) {
        this.name   = name;
        this.color  = color;
        this.banner = banner;
        this.spawn = spawn;
    }

    // ── Gestion des joueurs ──────────────────────────────────────────────────

    /** Ajoute le joueur à cette équipe (le retire de son ancienne équipe si besoin) */
    public void addPlayer(UUID uuid) {
        getTeamOf(uuid).ifPresent(old -> old.players.remove(uuid));
        if (!players.contains(uuid)) players.add(uuid);
    }

    public void removePlayer(UUID uuid) {
        players.remove(uuid);
    }

    public boolean hasPlayer(UUID uuid) {
        return players.contains(uuid);
    }

    /** Retourne une liste immuable des UUIDs de l'équipe */
    public List<UUID> getPlayers() {
        return Collections.unmodifiableList(players);
    }

    /** Retourne les joueurs actuellement en ligne dans cette équipe */
    public List<Player> getOnlinePlayers() {
        return players.stream()
                .map(Bukkit::getPlayer)
                .filter(Objects::nonNull)
                .toList();
    }

    public int getSize() {
        return players.size();
    }

    // ── Méthodes statiques ───────────────────────────────────────────────────

    /** Retrouve l'équipe d'un joueur */
    public static Optional<TeamIds> getTeamOf(UUID uuid) {
        return Arrays.stream(values())
                .filter(t -> t.hasPlayer(uuid))
                .findFirst();
    }

    /** Retrouve tous les joueurs */
    public static List<Player> getAllPlayers() {
        return Arrays.stream(values())
                .flatMap(t -> t.getOnlinePlayers().stream())
                .toList();
    }

    /** Couleur du joueur */
    public static TextColor playerColor(Player p) {
        Optional<TeamIds> t = TeamIds.getTeamOf(p.getUniqueId());
        if(t.isPresent())
            return t.get().color;
        else
            return TextColor.color(164, 164, 164);
    }

    /** Vide toutes les équipes */
    public static void clearAll() {
        Arrays.stream(values()).forEach(t -> t.players.clear());
    }
}
