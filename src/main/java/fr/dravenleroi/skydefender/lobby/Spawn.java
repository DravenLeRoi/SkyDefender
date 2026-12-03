package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.*;
import fr.dravenleroi.skydefender.furniture.Furniture;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.entity.Player;
import org.bukkit.event.block.Action;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;

import java.time.Duration;

public class Spawn {

    static SkyDefender inst = SkyDefender.inst;

    /** Met un joueur dans l'état « lobby » : position, mode de jeu, objets, scoreboard. */
    public static void setupLobbyPlayer(Player p)
    {
        p.leaveVehicle();
        Furniture.standUp(p);
        p.setItemOnCursor(null);
        p.closeInventory();
        p.teleport(SkyDefender.map().lobby());

        p.setGameMode(GameMode.SURVIVAL);
        p.getInventory().clear();
        p.getEnderChest().clear();
        giveItems(p);

        // Rien ne doit rester d'une partie quittée en route (déconnexion pendant un sort ou l'écran de fin)
        p.setInvulnerable(false);
        p.setAllowFlight(false);
        p.clearActivePotionEffects();
        p.setFireTicks(0);
        p.setFallDistance(0);

        fr.dravenleroi.skydefender.game.Graveyard.clearPrice(p);
        fr.dravenleroi.skydefender.game.spells.AvadaKedavra.clearCurse(p);
        p.setAbsorptionAmount(0);
        p.setMaxHealth(20);
        p.setHealth(Math.min(20, p.getAttribute(org.bukkit.attribute.Attribute.MAX_HEALTH).getValue()));
        p.setFoodLevel(20);
        p.setSaturation(20);

        // Hors décompte (qui se sert de la barre d'expérience comme minuteur), pas de niveaux dans le lobby
        if (SkyDefender.game().is(GameState.WAITING)) {
            p.setExp(0);
            p.setLevel(0);
        }

        new ScoreboardManager(p).lobbySidebar();
    }

    /**
     * Tâche unique, lancée à l'activation du plugin : tant qu'on est dans le lobby,
     * ramène sur l'île les joueurs qui en tombent.
     */
    public static void startVoidGuard()
    {
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, () ->
        {
            if(!SkyDefender.game().isLobby())
                return;

            // Équipes déjà à leur position de départ (attaquants au sol ou sur leur plateforme) : plus de garde
            boolean guard = !LaunchGame.isTeleported();

            for(Player p : Bukkit.getOnlinePlayers())
            {
                // Plus opérateur : il n'édite plus la carte
                if(EditMode.isEditing(p) && !p.isOp())
                    EditMode.exit(p);

                ScoreboardManager board = new ScoreboardManager(p);
                board.lobbySidebar();
                board.refreshPrefixs();

                // Au camp d'entraînement, la barre d'action et le vide sont gérés par Training
                if(Training.isIn(p))
                    continue;

                // Hotbar tenue à jour : arrivées, changements de droits
                if(guard)
                    LobbyItems.sync(p);

                if(guard && !MapTemplate.isRestoring() && p.getLocation().getY() < SkyDefender.map().islandMinY() && p.getGameMode() != GameMode.CREATIVE && p.getGameMode() != GameMode.SPECTATOR && !EditMode.isEditing(p))
                {
                    p.teleport(SkyDefender.map().lobby());
                    p.addPotionEffect(new PotionEffect(PotionEffectType.BLINDNESS, 20 * 2, 0, true, true));
                    p.showTitle(Title.title(
                            Component.empty(),
                            Component.text("Vous vous éloignez trop !").color(TextColor.color(255, 0, 0)),
                            Title.Times.times(Duration.ofMillis(500), Duration.ofSeconds(2), Duration.ofMillis(300))
                    ));
                }
            }
        }, 0, 20);

        TeamsMenu.startRefresher();
    }

    /** Clic droit avec un objet du lobby : ouvre le menu correspondant. */
    public static void hotbarClick(PlayerInteractEvent e)
    {
        if(e.getAction() != Action.RIGHT_CLICK_AIR && e.getAction() != Action.RIGHT_CLICK_BLOCK)
            return;
        if(e.getHand() != EquipmentSlot.HAND)
            return;

        String id = LobbyItems.idOf(e.getItem());
        if(id == null)
            return;

        e.setCancelled(true);
        Player p = e.getPlayer();
        switch (id)
        {
            case LobbyItems.TEAMS -> TeamsMenu.openFor(p);
            case LobbyItems.SETTINGS -> SettingsMenu.openMain(p);
            case LobbyItems.DOOR -> Training.leave(p);
            case LobbyItems.BOOK -> fr.dravenleroi.skydefender.game.spells.system.SpellBook.open(p);
            // LobbyItems.RULES : ouvert par RulesBook (qui sert aussi en partie)
        }
    }

    /** Clics dans les menus du lobby (reconnus par leur propriétaire d'inventaire). */
    public static void invClick(InventoryClickEvent e)
    {
        LobbyMenu.handle(e);
    }

    public static void giveItems(Player p) {
        LobbyItems.give(p);
    }
}
