package fr.dravenleroi.skydefender.lobby;

import net.kyori.adventure.text.Component;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.InventoryHolder;
import org.jetbrains.annotations.NotNull;

/**
 * Menu du lobby reconnu par son propriétaire d'inventaire (pas par son titre, qui change avec les
 * valeurs affichées). Redessiner = rouvrir un coffre avec le nouveau titre : le curseur ne bouge pas.
 */
public abstract class LobbyMenu implements InventoryHolder {

    protected Inventory inventory;

    @Override
    public @NotNull Inventory getInventory() {
        return inventory;
    }

    /** Titre (fond + valeurs) du menu dans son état actuel. */
    protected abstract Component title(Player p);

    /** Remplit les cases (objets invisibles porteurs d'infobulles, icônes). */
    protected abstract void fill(Player p, Inventory inv);

    /** Clic dans le coffre (l'événement est déjà annulé). */
    public abstract void click(Player p, InventoryClickEvent e);

    public void open(Player p) {
        Inventory inv = Bukkit.createInventory(this, 54, title(p));
        fill(p, inv);
        inventory = inv;
        p.openInventory(inv);
    }

    /** Point d'entrée commun des clics dans un menu du lobby. */
    public static boolean handle(InventoryClickEvent e) {
        if (!(e.getView().getTopInventory().getHolder() instanceof LobbyMenu menu)) return false;
        e.setCancelled(true);
        if (!(e.getWhoClicked() instanceof Player p)) return true;
        if (e.getClickedInventory() == null || e.getClickedInventory() != e.getView().getTopInventory()) return true;
        menu.click(p, e);
        return true;
    }
}
