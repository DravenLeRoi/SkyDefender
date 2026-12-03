package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Projectile;
import org.bukkit.entity.Player;
import org.bukkit.event.Cancellable;
import org.bukkit.event.Event;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.block.Action;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityPickupItemEvent;
import org.bukkit.event.hanging.HangingBreakByEntityEvent;
import org.bukkit.event.hanging.HangingBreakEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerArmorStandManipulateEvent;
import org.bukkit.event.player.PlayerBucketEmptyEvent;
import org.bukkit.event.player.PlayerBucketFillEvent;
import org.bukkit.event.player.PlayerInteractAtEntityEvent;
import org.bukkit.event.player.PlayerInteractEntityEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.vehicle.VehicleDamageEvent;
import org.bukkit.event.vehicle.VehicleDestroyEvent;

/**
 * Tout ce qui s'applique hors partie.
 * Les protections valent pour le lobby ET l'écran de fin ; les menus (équipes, options) pour le lobby seul.
 */
public class LobbyListener implements Listener {

    private static boolean playing() {
        return SkyDefender.game().isPlaying();
    }

    private static boolean lobby() {
        return SkyDefender.game().isLobby();
    }

    // ── Protections (lobby + fin de partie) ──────────────────────────────────

    /** Tableaux et cadres : seuls les éditeurs les décrochent. */
    @EventHandler
    public void onHangingBreak(HangingBreakEvent e)
    {
        if(playing())
        {
            // Posé à travers la roche (petite salle sous le lobby) : Minecraft le ferait tomber dès le départ
            if(e.getCause() == HangingBreakEvent.RemoveCause.OBSTRUCTION) e.setCancelled(true);
            return;
        }
        if(e instanceof HangingBreakByEntityEvent by && by.getRemover() instanceof Player p && EditMode.isEditing(p)) return;
        e.setCancelled(true);
    }

    /** Clic droit sur une porte (pas une trappe ni un portillon). */
    private static boolean doorClick(PlayerInteractEvent e)
    {
        return e.getAction() == Action.RIGHT_CLICK_BLOCK && e.getClickedBlock() != null
                && org.bukkit.Tag.DOORS.isTagged(e.getClickedBlock().getType());
    }

    /**
     * Hors partie, personne n'actionne ni ne piétine rien (coffres, leviers, trappes, cultures…), sauf en mode édition.
     * Seule exception : au lobby, les portes s'ouvrent et se ferment.
     */
    @EventHandler(priority = EventPriority.LOW)
    public void onBlockUse(PlayerInteractEvent e)
    {
        if(playing() || EditMode.isEditing(e.getPlayer())) return;
        if(lobby() && doorClick(e)) return;
        if(e.getAction() == Action.RIGHT_CLICK_BLOCK || e.getAction() == Action.LEFT_CLICK_BLOCK || e.getAction() == Action.PHYSICAL)
            e.setUseInteractedBlock(Event.Result.DENY);
    }

    @EventHandler
    public void onEntityUse(PlayerInteractEntityEvent e)
    {
        if(!playing() && !EditMode.isEditing(e.getPlayer()))
            e.setCancelled(true);
    }

    @EventHandler
    public void onArmorStand(PlayerArmorStandManipulateEvent e)
    {
        if(!playing() && !EditMode.isEditing(e.getPlayer()))
            e.setCancelled(true);
    }

    @EventHandler
    public void onBucketEmpty(PlayerBucketEmptyEvent e)
    {
        if(!playing() && !EditMode.isEditing(e.getPlayer()))
            e.setCancelled(true);
    }

    @EventHandler
    public void onBucketFill(PlayerBucketFillEvent e)
    {
        if(!playing() && !EditMode.isEditing(e.getPlayer()))
            e.setCancelled(true);
    }

    /** Décor vivant du lobby (cadres, porte-armures, animaux) : intouchable. Les mannequins du camp d'entraînement, eux, se frappent. */
    @EventHandler
    public void onEntityHit(EntityDamageByEntityEvent e)
    {
        if(playing() || e.getEntity() instanceof Player) return;
        Player p = e.getDamager() instanceof Player d ? d
                : e.getDamager() instanceof Projectile pr && pr.getShooter() instanceof Player s ? s : null;
        if(p == null || EditMode.isEditing(p)) return;
        if(Training.isIn(p)) return;
        e.setCancelled(true);
    }

    @EventHandler
    public void onBreak(BlockBreakEvent e)
    {
        if(!playing())
            LobbyProtections.onBreak(e);
    }

    @EventHandler
    public void onPlace(BlockPlaceEvent e)
    {
        if(!playing())
            LobbyProtections.onPlace(e);
    }

    @EventHandler
    public void onDrop(PlayerDropItemEvent e)
    {
        if(!playing())
            LobbyProtections.onDrop(e);
    }

    @EventHandler
    public void onDamage(EntityDamageEvent e)
    {
        if(playing()) return;
        if(e.getEntity() instanceof Player)
            LobbyProtections.onDamage(e);
    }

    @EventHandler
    public void onInteractAt(PlayerInteractAtEntityEvent e)
    {
        if(playing() || EditMode.isEditing(e.getPlayer())) return;
        if(e.getRightClicked() instanceof ArmorStand)
            e.setCancelled(true);
    }

    /** Barques et wagonnets du décor : seuls les éditeurs les abîment. */
    @EventHandler
    public void onVehicleDamage(VehicleDamageEvent e)
    {
        protectVehicle(e.getAttacker(), e);
    }

    @EventHandler
    public void onVehicleDestroy(VehicleDestroyEvent e)
    {
        protectVehicle(e.getAttacker(), e);
    }

    private static void protectVehicle(Entity attacker, Cancellable e)
    {
        if(!playing() && !(attacker instanceof Player p && EditMode.isEditing(p)))
            e.setCancelled(true);
    }

    /** Un objet jeté par un opérateur en créatif ne se ramasse pas : il passerait dans la partie. */
    @EventHandler
    public void onPickup(EntityPickupItemEvent e)
    {
        if(!playing() && !(e.getEntity() instanceof Player p && EditMode.isEditing(p)))
            e.setCancelled(true);
    }

    // ── Menus du lobby ───────────────────────────────────────────────────────

    @EventHandler
    public void onInventoryClick(InventoryClickEvent e)
    {
        if(!(e.getWhoClicked() instanceof Player)) return;

        if(!playing())
            LobbyProtections.onInventoryClick(e);

        // Menu du lobby resté ouvert hors du lobby : ses icônes, de vrais objets, ne se prennent pas
        if(lobby())
            Spawn.invClick(e);
        else if(e.getView().getTopInventory().getHolder() instanceof LobbyMenu)
            e.setCancelled(true);
    }

    @EventHandler
    public void onDrag(InventoryDragEvent e)
    {
        if(e.getView().getTopInventory().getHolder() instanceof LobbyMenu)
            e.setCancelled(true);
    }

    @EventHandler
    public void onInteract(PlayerInteractEvent e)
    {
        // Une porte passe avant l'objet tenu en main : sinon elle ne s'ouvrirait jamais avec un objet du lobby
        if(lobby() && !doorClick(e))
            Spawn.hotbarClick(e);
    }
}
