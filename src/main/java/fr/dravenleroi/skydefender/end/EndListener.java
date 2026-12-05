package fr.dravenleroi.skydefender.end;

import fr.dravenleroi.skydefender.game.Flag;
import io.papermc.paper.event.player.PrePlayerAttackEntityEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.player.PlayerInteractEntityEvent;
import org.bukkit.event.player.PlayerRespawnEvent;
import fr.dravenleroi.skydefender.game.GameManager;
import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.GameState;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.event.inventory.InventoryOpenEvent;
import org.bukkit.event.inventory.InventoryType;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerSwapHandItemsEvent;
import org.bukkit.inventory.PlayerInventory;

import java.util.Set;

/**
 * Écran de fin (état ENDING) : navigation dans le tableau des scores, objets figés.
 * Pendant la partie : compteurs de l'écran de fin (coffres ouverts, temps près du drapeau).
 */
public class EndListener implements Listener {

    /** Distance au drapeau (blocs) comptée comme « près du drapeau ». */
    public static final double FLAG_RADIUS = 8;
    private static final Set<InventoryType> CONTAINERS = Set.of(InventoryType.CHEST, InventoryType.BARREL,
            InventoryType.SHULKER_BOX, InventoryType.HOPPER, InventoryType.DISPENSER, InventoryType.DROPPER);

    public EndListener() {
        // Temps près du drapeau : une fois par seconde, pendant la partie
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, EndListener::countNearFlag, 20L, 20L);
    }

    private static boolean ending() {
        return SkyDefender.game().is(GameState.ENDING);
    }

    // ── Compteurs pendant la partie ─────────────────────────────────────────

    private static void countNearFlag() {
        GameManager game = SkyDefender.game();
        if (!game.isPlaying()) return;
        Location flag = Flag.getLocation();
        if (flag == null || flag.getWorld() == null) return;
        Location center = flag.clone().add(0.5, 0.5, 0.5);
        double r2 = FLAG_RADIUS * FLAG_RADIUS;
        for (Player p : flag.getWorld().getPlayers()) {
            if (p.getGameMode() == GameMode.SPECTATOR || p.isDead()) continue;
            if (p.getLocation().distanceSquared(center) > r2) continue;
            Stats s = game.stats().get(p.getUniqueId());
            if (s != null && s.lives > 0) s.secondsNearFlag++;
        }
    }

    @EventHandler(ignoreCancelled = true, priority = EventPriority.MONITOR)
    public void onContainerOpen(InventoryOpenEvent e) {
        if (!SkyDefender.game().isPlaying()) return;
        if (!(e.getPlayer() instanceof Player p)) return;
        if (!CONTAINERS.contains(e.getInventory().getType())) return;
        Location loc = e.getInventory().getLocation();
        if (loc == null || loc.getWorld() == null) return;
        Stats s = SkyDefender.game().stats().get(p.getUniqueId());
        if (s != null && s.lives > 0 && p.getGameMode() != GameMode.SPECTATOR)
            s.recordContainer(loc.getWorld().getName() + ":" + loc.getBlockX() + ":" + loc.getBlockY() + ":" + loc.getBlockZ());
    }

    // ── Écran de fin ─────────────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.HIGH)
    public void onInventoryClick(InventoryClickEvent e) {
        if (!ending()) return;
        e.setCancelled(true);
        if (!(e.getWhoClicked() instanceof Player p)) return;
        EndBoard board = EndBoard.current();
        if (board == null) return;
        if (e.getClickedInventory() instanceof PlayerInventory) {
            if (e.getSlot() == EndBoard.SLOT_PREV) board.changePage(p, -1);
            else if (e.getSlot() == EndBoard.SLOT_NEXT) board.changePage(p, 1);
        }
    }

    @EventHandler(priority = EventPriority.HIGH)
    public void onInventoryDrag(InventoryDragEvent e) {
        if (ending()) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.HIGH)
    public void onInteract(PlayerInteractEvent e) {
        if (!ending()) return;
        e.setCancelled(true);
        if (e.getAction() == Action.PHYSICAL) return;
        EndBoard board = EndBoard.current();
        if (board == null || e.getPlayer().getGameMode() == GameMode.SPECTATOR) return;
        int held = e.getPlayer().getInventory().getHeldItemSlot();
        if (held == EndBoard.SLOT_PREV) board.changePage(e.getPlayer(), -1);
        else if (held == EndBoard.SLOT_NEXT) board.changePage(e.getPlayer(), 1);
        else board.open(e.getPlayer());
    }

    @EventHandler
    public void onDrop(PlayerDropItemEvent e) {
        if (ending()) e.setCancelled(true);
    }

    @EventHandler
    public void onSwap(PlayerSwapHandItemsEvent e) {
        if (ending()) e.setCancelled(true);
    }

    /** La partie est finie : on ne frappe ni ne manipule plus rien (cadres, meubles…). */
    @EventHandler(priority = EventPriority.LOW)
    public void onAttack(PrePlayerAttackEntityEvent e) {
        if (ending()) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOW)
    public void onInteractEntity(PlayerInteractEntityEvent e) {
        if (ending()) e.setCancelled(true);
    }

    /** Chute dans le vide (elle passe l'invulnérabilité) : rien ne tombe au sol. */
    @EventHandler
    public void onDeath(PlayerDeathEvent e) {
        if (ending()) e.getDrops().clear();
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onRespawn(PlayerRespawnEvent e) {
        showAgain(e.getPlayer());
    }

    /** Arrivée pendant le tableau des scores : on le lui montre aussi. */
    @EventHandler(priority = EventPriority.MONITOR)
    public void onJoin(PlayerJoinEvent e) {
        showAgain(e.getPlayer());
    }

    private static void showAgain(Player p) {
        if (!ending()) return;
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            EndBoard board = EndBoard.current();
            if (board != null && p.isOnline() && ending() && !EndGame.inAnnounce())
                EndGame.prepare(p, board);
        }, 5L);
    }
}
