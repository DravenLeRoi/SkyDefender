package fr.dravenleroi.skydefender;

import fr.dravenleroi.skydefender.game.RespawnScreen;
import fr.dravenleroi.skydefender.game.Stats;
import io.papermc.paper.event.player.AsyncChatEvent;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.text.serializer.plain.PlainTextComponentSerializer;
import org.bukkit.Bukkit;
import org.bukkit.Sound;
import org.bukkit.entity.Player;

import java.util.Optional;

public class Chat {

    public static void lobbyChat(AsyncChatEvent e)
    {
        if(e.isCancelled())
            return;

        Player p = e.getPlayer();
        Optional<TeamIds> team = TeamIds.getTeamOf(p.getUniqueId());
        // Icône du rôle (épée, bouclier, couronne de l'hôte, œil) puis le pseudo à sa couleur
        Ressources icon = team.map(t -> t == TeamIds.DEFENSEUR ? Ressources.DEF : Ressources.ATT)
                .orElse(p.isOp() ? Ressources.HOST : Ressources.SPEC);
        TextColor nameColor = team.map(t -> t.color)
                .orElse(p.isOp() ? TextColor.color(255, 70, 110) : TextColor.color(190, 190, 190));

        e.renderer((_, _, message, _) -> speech(icon.asComponent(), Component.text(p.getName(), nameColor), message));
    }

    /** « [icône] Pseudo » message » : forme commune de toutes les lignes de discussion. */
    private static Component speech(Component prefix, Component name, Component message)
    {
        return Component.empty()
                .append(prefix)
                .append(Component.text(" "))
                .append(name)
                .append(Component.text(" » ", Msg.MUTED))
                .append(message.colorIfAbsent(Msg.TEXT));
    }

    /** Icône de rôle d'un participant de la partie. */
    private static Component roleIcon(TeamIds t)
    {
        return (t == TeamIds.DEFENSEUR ? Ressources.DEF : Ressources.ATT).asComponent();
    }

    /** Vrai pour quelqu'un qui ne joue pas (ou plus) la partie en cours : sans équipe, ou éliminé. */
    private static boolean isOutOfGame(Player p)
    {
        if (TeamIds.getTeamOf(p.getUniqueId()).isEmpty()) return true;
        Stats s = SkyDefender.game().stats().get(p.getUniqueId());
        return s == null || s.lives <= 0;
    }

    public static void inGameChat(AsyncChatEvent e)
    {
        if(e.isCancelled())
            return;

        Player p = e.getPlayer();
        Optional<TeamIds> team = TeamIds.getTeamOf(p.getUniqueId());

        // En attente de réapparition : ni parler, ni entendre (voir RespawnScreen)
        if (RespawnScreen.isWaiting(p))
        {
            e.setCancelled(true);
            p.sendActionBar(Component.text("Vous ne pouvez pas parler tant que vous n'avez pas réapparu.", Msg.BAD));
            return;
        }

        // Récupère le contenu brut du message
        String raw = PlainTextComponentSerializer.plainText().serialize(e.message());

        boolean isGlobal = raw.startsWith("!");
        String cleanMessage = isGlobal ? raw.substring(1).stripLeading() : raw;
        Component messageComponent = Component.text(cleanMessage);

        // Spectateur, pas d'équipe ou joueur éliminé → chat entre spectateurs uniquement :
        // un mort qui survole la carte ne doit pas pouvoir renseigner les vivants
        if (isOutOfGame(p))
        {
            e.setCancelled(true);

            Component formatted = Msg.tag(Msg.Tag.SPECTATOR)
                    .append(speech(team.map(Chat::roleIcon).orElse(Ressources.SPEC.asComponent()),
                            Component.text(p.getName(), team.map(t -> t.color).orElse(Msg.MUTED)),
                            messageComponent.color(Msg.MUTED)));

            // Envoie uniquement aux spectateurs et aux éliminés
            for (Player viewer : Bukkit.getOnlinePlayers())
                if (isOutOfGame(viewer))
                    viewer.sendMessage(formatted);
            return;
        }

        TeamIds t = team.get();
        e.setCancelled(true);

        // Message global : les attaquants n'ont pas de chat d'équipe (un seul gagne), les défenseurs écrivent « ! »
        if (isGlobal || t == TeamIds.ATTAQUANT)
        {
            Component formatted = Msg.tag(Msg.Tag.GLOBAL)
                    .append(speech(roleIcon(t), Component.text(p.getName(), t.color), messageComponent));

            for (Player viewer : Bukkit.getOnlinePlayers())
                if (!RespawnScreen.isWaiting(viewer))
                    viewer.sendMessage(formatted);
            Bukkit.getConsoleSender().sendMessage(formatted);
            return;
        }

        // Message d'équipe → uniquement aux défenseurs
        Component formatted = Msg.tag(Msg.Tag.TEAM)
                .append(speech(roleIcon(t), Component.text(p.getName(), t.color), messageComponent));

        for (Player viewer : t.getOnlinePlayers()) {
            if (!RespawnScreen.isWaiting(viewer))
                viewer.sendMessage(formatted);
        }

        // Les spectateurs et les éliminés suivent toute la partie, discussions d'équipe comprises (sauf un attaquant
        // qu'on peut encore ramener : il en profiterait à son retour)
        for (Player viewer : Bukkit.getOnlinePlayers())
            if (!t.hasPlayer(viewer.getUniqueId()) && isOutOfGame(viewer) && !SkyDefender.game().mayReturn(viewer))
                viewer.sendMessage(formatted);

    }

    public static void bcChat(AsyncChatEvent e)
    {
        if(e.isCancelled())
            return;

        Player p = e.getPlayer();
        if(!p.isOp()) return;

        String raw = PlainTextComponentSerializer.plainText().serialize(e.message());
        boolean isBc = raw.startsWith("&");
        if(!isBc) return;

        String cleanMessage = raw.substring(1).stripLeading();

        e.setCancelled(true);

        // Annonce de l'hôte : encadrée de filets, signée
        Msg.announceAll(Msg.Tag.ANNOUNCE,
                Component.text(cleanMessage, TextColor.color(0xF3DCA6)).decoration(TextDecoration.BOLD, false),
                Component.text("— " + p.getName(), Msg.MUTED).decorate(TextDecoration.ITALIC));

        GameSounds.playAll("game.announce", Sound.ENTITY_EXPERIENCE_ORB_PICKUP, 0.5f, 1.2f);
    }

}