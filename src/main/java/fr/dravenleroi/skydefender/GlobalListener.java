package fr.dravenleroi.skydefender;

import com.destroystokyo.paper.event.server.PaperServerListPingEvent;
import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.game.GameManager;
import fr.dravenleroi.skydefender.lobby.Spawn;
import io.papermc.paper.event.player.AsyncChatEvent;
import io.papermc.paper.event.server.ServerResourcesReloadedEvent;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.FoodLevelChangeEvent;
import org.bukkit.event.player.PlayerCommandPreprocessEvent;
import org.bukkit.event.player.PlayerCommandSendEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.inventory.InventoryHolder;

import java.util.Locale;
import java.util.Set;

/** Évènements indépendants de la phase de jeu : connexions, chat, liste des serveurs. */
public class GlobalListener implements Listener {

    @EventHandler
    public void onJoin(PlayerJoinEvent e)
    {
        Player p = e.getPlayer();
        GameManager game = SkyDefender.game();

        e.joinMessage(Msg.line(Msg.Seal.JOIN, Msg.name(p).append(Msg.muted(" a rejoint le château."))));
        SkyDefender.warnAboutConfig(p);

        for(Player ps : Bukkit.getOnlinePlayers())
            new ScoreboardManager(ps).refreshPrefixs();

        if(game.isLobby())
        {
            Spawn.setupLobbyPlayer(p);
            forgetVehicle(p);
        }
        else if(game.isPlaying() && game.stats().containsKey(p.getUniqueId()))
            game.onRejoin(p);
        else
        {
            forgetVehicle(p);
            // Arrivée en cours de partie sans y participer, ou sur l'écran de fin : spectateur,
            // sans rien garder d'une partie précédente (objets, effets, invulnérabilité)
            p.setInvulnerable(false);
            p.getInventory().clear();
            p.clearActivePotionEffects();
            p.setGameMode(GameMode.SPECTATOR);
            p.teleport(SkyDefender.map().lobby());

            if(game.isPlaying())
            {
                Msg.send(p, Msg.Tag.SPECTATOR, "Une partie est en cours : vous la regardez en spectateur.");
                fr.dravenleroi.skydefender.game.SpectatorMenu.hint(p);
            }
        }
    }

    private static void forgetVehicle(Player p)
    {
        Bukkit.getScheduler().runTask(SkyDefender.inst, () ->
        {
            if(p.isOnline() && dropVehicle(p))
                p.teleport(SkyDefender.map().lobby());
        });
    }

    /**
     * Il s'était déconnecté dans une barque à coffre, sur une mule… : Minecraft les recrée avec lui, contenu compris, sur
     * la carte neuve. Rien ne passe d'une partie à l'autre. À appeler un tick après sa connexion : elles arrivent après
     * l'évènement.
     * @return vrai s'il était dans un véhicule
     */
    public static boolean dropVehicle(Player p)
    {
        p.getEnderPearls().forEach(Entity::remove);

        Entity vehicle = p.getVehicle();
        if(vehicle == null || Furniture.isSeat(vehicle)) return false;

        p.leaveVehicle();
        while(vehicle.getVehicle() != null) vehicle = vehicle.getVehicle();
        discard(vehicle);
        return true;
    }

    private static void discard(Entity e)
    {
        for(Entity rider : e.getPassengers())
            if(!(rider instanceof Player)) discard(rider);
        // Vidé d'abord : un coffre embarqué répandrait son contenu
        if(e instanceof InventoryHolder holder) holder.getInventory().clear();
        e.remove();
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e)
    {
        e.quitMessage(Msg.line(Msg.Seal.QUIT, Msg.name(e.getPlayer()).append(Msg.muted(" a quitté le château."))));

        SkyDefender.game().onQuit(e.getPlayer());

        // En attente dans le lobby : la place du joueur dans son équipe est libérée (les compteurs du menu
        // des équipes et la limite de défenseurs ne comptent que des joueurs présents)
        if(SkyDefender.game().is(GameState.WAITING))
            TeamIds.getTeamOf(e.getPlayer().getUniqueId())
                    .ifPresent(team -> team.removePlayer(e.getPlayer().getUniqueId()));
    }

    @EventHandler
    public void onChat(AsyncChatEvent e)
    {
        Chat.bcChat(e);

        if(SkyDefender.game().isPlaying())
            Chat.inGameChat(e);
        else
            Chat.lobbyChat(e);
    }

    // ── Messages privés : coupés pour tous pendant la partie (chat d'équipe et chat des éliminés contournés, sinon) ──

    private static final Set<String> PRIVATE_COMMANDS = Set.of("msg", "tell", "w", "me", "teammsg", "tm");

    /** « msg », ou « minecraft:msg ». */
    private static boolean isPrivate(String command)
    {
        return PRIVATE_COMMANDS.contains(command.substring(command.indexOf(':') + 1).toLowerCase(Locale.ROOT));
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onCommand(PlayerCommandPreprocessEvent e)
    {
        if(!SkyDefender.game().isPlaying() || !isPrivate(e.getMessage().substring(1).split(" ", 2)[0])) return;

        e.setCancelled(true);
        Msg.error(e.getPlayer(), "Les messages privés et /me sont coupés pendant la partie.");
    }

    /** Retirés aussi de la liste des commandes (renvoyée à chacun au départ et à la fin : voir GameManager). */
    @EventHandler
    public void onCommandList(PlayerCommandSendEvent e)
    {
        if(SkyDefender.game().isPlaying())
            e.getCommands().removeIf(GlobalListener::isPrivate);
    }

    @EventHandler
    public void onResourcesReloaded(ServerResourcesReloadedEvent e)
    {
        SkyDefender.inst.registerRecipes();
    }

    /** Pas de faim dans le lobby ni sur l'écran de fin ; faim normale en partie. */
    @EventHandler
    public void onFoodChange(FoodLevelChangeEvent e)
    {
        if(SkyDefender.game().isPlaying()) return;

        e.setCancelled(true);
        e.getEntity().setFoodLevel(20);
        e.getEntity().setSaturation(20);
    }

    private static final Component LINE_1 = Component.text()
            .append(Component.text("✦ ").color(TextColor.color(224, 203, 144)).decorate(TextDecoration.BOLD))
            .append(Component.text("SkyDefender ").color(TextColor.color(168, 255, 253)).decorate(TextDecoration.BOLD))
            .append(Component.text("x ").color(NamedTextColor.GRAY))
            .append(Component.text("Harry Potter ").color(TextColor.color(255, 249, 133)).decorate(TextDecoration.BOLD))
            .append(Component.text("✦").color(TextColor.color(224, 203, 144)).decorate(TextDecoration.BOLD))
            .build();

    private static final Component LINE_2 = Component.text()
            .append(Component.text("par ").color(NamedTextColor.GRAY))
            .append(Component.text("_Pqin ").color(NamedTextColor.DARK_AQUA))
            .append(Component.text(", ").color(NamedTextColor.GRAY))
            .append(Component.text("FFManchot ").color(NamedTextColor.GREEN))
            .append(Component.text("& ").color(NamedTextColor.GRAY))
            .append(Component.text("Kearraa").color(NamedTextColor.LIGHT_PURPLE))
            .build();

    @EventHandler
    public void onServerListPing(PaperServerListPingEvent e) {
        e.motd(LINE_1.append(Component.newline()).append(LINE_2));
    }
}
