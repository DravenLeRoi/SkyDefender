package fr.dravenleroi.skydefender;

import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.entity.Player;

import java.util.*;

public enum TeamIds {

    ATTAQUANT  ("Attaquant",  TextColor.color(255, 27,  0), Material.RED_BANNER, Ressources.ATT.asComponent().append(Component.text(" Attaquant ")
            .font(Key.key("minecraft", "default"))
            .color(TextColor.color(255, 27, 0)))),
    DEFENSEUR ("Defenseur", TextColor.color(6,   124, 255),   Material.BLUE_BANNER, Ressources.DEF.asComponent().append(Component.text(" Défenseur ")
            .font(Key.key("minecraft", "default"))
            .color(TextColor.color(6,   124, 255))));

    // ── Données fixes ────────────────────────────────────────────────────────

    public final String name;
    public final TextColor color;
    public final Material banner;
    public final Component display;
    // ── Joueurs ──────────────────────────────────────────────────────────────

    private final List<UUID> players = new ArrayList<>();

    TeamIds(String name, TextColor color, Material banner, Component display) {
        this.name   = name;
        this.color  = color;
        this.banner = banner;
        this.display = display;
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


    public static Component noTeamDisplay()
    {
        return Ressources.SPEC.asComponent().append(Component.text(" Spectateur ")
                .font(Key.key("minecraft", "default"))
                .color(TextColor.color(156, 156, 156)));
    }

    public static Component HostDisplay()
    {
        return Ressources.HOST.asComponent().append(Component.text(" Hôte ")
                .font(Key.key("minecraft", "default"))
                .color(TextColor.color(255, 0, 70))
                .decorate(TextDecoration.BOLD));
    }

    public static int playersAlive(TeamIds id) {
        return (int) SkyDefender.game().stats().entrySet().stream()
                .filter(entry -> id.hasPlayer(entry.getKey()))
                .filter(entry -> entry.getValue().lives > 0)
                .count();
    }

    public static int playersAlive() {
        return (int) SkyDefender.game().stats().entrySet().stream()
                .filter(entry -> entry.getValue().lives > 0)
                .count();
    }

}
