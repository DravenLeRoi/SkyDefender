package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.GameMode;
import org.bukkit.entity.Player;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.FoodLevelChangeEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.player.PlayerDropItemEvent;

public class LobbyProtections {

    public static void onBreak(BlockBreakEvent e)
    {
        if(EditMode.isEditing(e.getPlayer()))
            return;
        e.setCancelled(true);

    }

    public static void onPlace(BlockPlaceEvent e) {
        if(EditMode.isEditing(e.getPlayer()))
            return;
        e.setCancelled(true);
    }

    public static void onDrop(PlayerDropItemEvent e) {
        if(e.getPlayer().getGameMode().equals(GameMode.CREATIVE))
            return;
        e.setCancelled(true);
    }

    public static void onInventoryClick(InventoryClickEvent e) {
        if(e.getWhoClicked().getGameMode().equals(GameMode.CREATIVE))
            return;
        e.setCancelled(true);
    }

    public static void onDamage(EntityDamageEvent e) {
        Player p = (Player) e.getEntity();

        // Tombé de l'île (dans le monde de la carte seulement : le camp d'entraînement gère son propre vide)
        if(!EditMode.isEditing(p) && p.getGameMode() != GameMode.SPECTATOR && p.getWorld().equals(SkyDefender.map().world()) && !fr.dravenleroi.skydefender.MapTemplate.isRestoring()
                && p.getLocation().getY() < SkyDefender.map().islandMinY())
            p.teleport(SkyDefender.map().lobby());

        e.setCancelled(true);
    }

    public static void onFoodChange(FoodLevelChangeEvent e) {
        e.setCancelled(true);
        e.getEntity().setFoodLevel(20);
        e.getEntity().setSaturation(20);
    }
}
