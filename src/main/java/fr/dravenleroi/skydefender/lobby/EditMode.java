package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.furniture.FurnitureMenu;
import fr.dravenleroi.skydefender.GameState;
import fr.dravenleroi.skydefender.MapTemplate;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Sound;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.player.PlayerChangedWorldEvent;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerSwapHandItemsEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

/**
 * Mode édition du lobby (repris de PartyGames), réservé aux opérateurs : ouvert depuis la page principale des Paramètres
 * (« Éditer le lobby », le pinceau), il vide l'inventaire, passe le joueur en créatif et lève pour lui les protections du
 * lobby (blocs, décor, entités). Tous les autres, opérateurs en créatif compris, ne peuvent rien toucher.
 * L'avant-dernière case de la barre d'action porte le panel « Objets 3D » (meubles à poser, voir
 * {@link FurnitureMenu}) ; la dernière, une flèche « Quitter le mode édition » : en sortant, la carte
 * modifiée est enregistrée dans le modèle ({@link MapTemplate#saveToTemplate()}), recopié au prochain démarrage du plugin.
 *
 * Le mode est quitté automatiquement au lancement d'une partie, en changeant de monde et à la déconnexion.
 */
public final class EditMode implements Listener {

    private static final int EXIT_SLOT = 8;
    private static final NamespacedKey EXIT_KEY = new NamespacedKey("skydefender", "lobby_edit_exit");

    private static final Set<UUID> editors = new HashSet<>();
    /** Le lobby a été édité depuis le dernier enregistrement dans le modèle. */
    private static boolean unsaved = false;

    public static boolean isEditing(Player player) {
        return player != null && editors.contains(player.getUniqueId());
    }

    /** Au moins un opérateur est en mode édition. */
    public static boolean anyEditing() {
        return !editors.isEmpty();
    }

    /** Des modifications du lobby attendent encore d'être enregistrées dans le modèle. */
    public static boolean hasUnsaved() {
        return unsaved && MapTemplate.isActive();
    }

    public static void enter(Player player) {
        if (!player.isOp()) return;
        if (!SkyDefender.game().is(GameState.WAITING) || MapTemplate.isRestoring()) {
            Msg.error(player, "Le lobby ne s'édite qu'en attente, hors lancement de partie.");
            return;
        }
        // Le modèle de carte ne doit jamais contenir les minerais posés par le plugin : ils sont retirés d'abord
        if (fr.dravenleroi.skydefender.game.ores.OreGenerator.isBusy()) {
            Msg.error(player, "Attendez la fin de la barre de chargement des minerais.");
            return;
        }
        if (Furniture.isImporting()) {
            Msg.error(player, "Les objets 3D sont en cours de pose : réessayez dans quelques secondes.");
            return;
        }
        if (fr.dravenleroi.skydefender.game.ores.OreGenerator.hasOres()) {
            player.closeInventory();
            fr.dravenleroi.skydefender.game.ores.OreGenerator.revert(player, () -> {
                if (player.isOnline()) enter(player);
            });
            return;
        }
        if (Training.isIn(player)) Training.leave(player);
        if (!editors.add(player.getUniqueId())) return;
        unsaved = true;

        player.closeInventory();
        player.setItemOnCursor(null);
        player.getInventory().clear();
        player.setGameMode(GameMode.CREATIVE);
        player.getInventory().setItem(FurnitureMenu.PANEL_SLOT, FurnitureMenu.panelItem());
        player.getInventory().setItem(EXIT_SLOT, exitItem());
        player.getInventory().setHeldItemSlot(0);

        player.playSound(player.getLocation(), Sound.BLOCK_BEACON_ACTIVATE, 0.7f, 1.4f);
        Msg.send(player, Msg.Tag.EDIT, Component.text("Mode édition du lobby activé. ", Msg.GOLD)
                .append(Msg.text("La "))
                .append(Msg.hl("flèche"))
                .append(Msg.text(" de la dernière case enregistre la carte et vous rend joueur ; le "))
                .append(Msg.hl("fauteuil"))
                .append(Msg.text(" à côté ouvre les objets 3D (meubles).")));
        if (!MapTemplate.isActive())
            Msg.warn(player, "Le modèle de carte est désactivé : vos modifications restent dans le monde, "
                    + "mais la carte n'est pas recréée au prochain démarrage.");
    }

    public static void exit(Player player) {
        if (!editors.remove(player.getUniqueId())) return;
        leave(player);
        saveNow(player);
    }

    private static void leave(Player player) {
        restore(player);
        player.playSound(player.getLocation(), Sound.BLOCK_BEACON_DEACTIVATE, 0.7f, 1.4f);
        Msg.send(player, Msg.Tag.EDIT, "Mode édition quitté.");
    }

    /**
     * Fait sortir tous les éditeurs (lancement d'une partie) et enregistre la carte.
     * @return faux si la carte modifiée n'a pas pu être enregistrée : ces modifications ne le seront plus (la carte d'une
     * partie ne doit jamais devenir le modèle)
     */
    public static boolean exitAll() {
        for (UUID id : new ArrayList<>(editors)) {
            editors.remove(id);
            Player player = Bukkit.getPlayer(id);
            if (player != null) leave(player);
        }
        if (saveNow(null)) return true;
        unsaved = false;
        return false;
    }

    /** Arrêt du plugin : la carte éditée pendant la session est enregistrée. */
    public static void saveOnShutdown() {
        for (UUID id : new ArrayList<>(editors)) {
            Player player = Bukkit.getPlayer(id);
            if (player != null) restore(player);
        }
        editors.clear();
        saveNow(null);
    }

    /** @return faux si l'enregistrement a été tenté et a raté */
    private static boolean saveNow(Player notify) {
        if (!unsaved || !MapTemplate.isActive()) return true;
        // Jamais hors du lobby : la carte de la partie deviendrait le modèle
        if (!SkyDefender.game().is(GameState.WAITING)) {
            unsaved = false;
            return true;
        }
        boolean ok = MapTemplate.saveToTemplate();
        if (ok && editors.isEmpty()) unsaved = false;
        if (notify != null && notify.isOnline()) {
            if (ok) Msg.ok(notify, "Carte enregistrée dans le modèle : elle sera remise ainsi au prochain démarrage.");
            else Msg.error(notify, "La carte n'a pas pu être enregistrée (voir la console du serveur) : "
                    + "repassez par « Éditer le lobby » et quittez le mode pour réessayer.");
        }
        return ok;
    }

    private static void restore(Player player) {
        player.closeInventory();
        player.setItemOnCursor(null);
        player.getInventory().clear();
        player.setGameMode(GameMode.SURVIVAL);
        player.setFallDistance(0);
        player.clearActivePotionEffects();   // potions bues en construisant
        player.setAbsorptionAmount(0);
        if (SkyDefender.game().isLobby()) LobbyItems.give(player);
    }

    // ── Flèche de sortie ─────────────────────────────────────────────────────

    private static ItemStack exitItem() {
        ItemStack item = new ItemStack(Material.ARROW);
        ItemMeta meta = item.getItemMeta();
        meta.customName(Component.text("Quitter le mode édition", NamedTextColor.RED)
                .decorate(TextDecoration.BOLD).decoration(TextDecoration.ITALIC, false));
        meta.lore(List.of(Component.text("▶ Clic droit : enregistrer la carte et revenir en joueur", NamedTextColor.GRAY)
                .decoration(TextDecoration.ITALIC, false)));
        meta.getPersistentDataContainer().set(EXIT_KEY, PersistentDataType.BYTE, (byte) 1);
        item.setItemMeta(meta);
        return item;
    }

    private static boolean isExitItem(ItemStack item) {
        return item != null && item.hasItemMeta()
                && item.getItemMeta().getPersistentDataContainer().has(EXIT_KEY, PersistentDataType.BYTE);
    }

    /** Objets fixes de la barre d'action : flèche de sortie et panel des objets 3D. */
    private static boolean isFixed(ItemStack item) {
        return isExitItem(item) || FurnitureMenu.isPanelItem(item);
    }

    private static void purgeArrows(Player player) {
        ItemStack[] contents = player.getInventory().getContents();
        for (int i = 0; i < contents.length; i++)
            if (isFixed(contents[i])) player.getInventory().setItem(i, null);
    }

    @EventHandler(priority = EventPriority.LOW)
    public void onUse(PlayerInteractEvent event) {
        if (event.getHand() != EquipmentSlot.HAND || !isExitItem(event.getItem())) return;
        event.setCancelled(true);
        if (event.getAction() == Action.PHYSICAL) return;
        Player player = event.getPlayer();
        if (editors.contains(player.getUniqueId())) exit(player);
        else player.getInventory().setItemInMainHand(null);   // flèche restée hors du mode
    }

    /** La flèche et le panel ne bougent pas de leur case (inventaire créatif compris). */
    @EventHandler(priority = EventPriority.LOW)
    public void onInventoryClick(InventoryClickEvent event) {
        if (!(event.getWhoClicked() instanceof Player player) || !editors.contains(player.getUniqueId())) return;
        if (isFixed(event.getCurrentItem()) || isFixed(event.getCursor()) || event.getHotbarButton() == EXIT_SLOT
                || event.getHotbarButton() == FurnitureMenu.PANEL_SLOT) {
            event.setCancelled(true);
            // Le client créatif a pu déplacer la flèche de son côté : on la remet
            Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
                if (!editors.contains(player.getUniqueId())) return;
                player.setItemOnCursor(null);
                purgeArrows(player);
                player.getInventory().setItem(FurnitureMenu.PANEL_SLOT, FurnitureMenu.panelItem());
                player.getInventory().setItem(EXIT_SLOT, exitItem());
            });
        }
    }

    @EventHandler(priority = EventPriority.LOW)
    public void onDrop(PlayerDropItemEvent event) {
        if (isFixed(event.getItemDrop().getItemStack())) event.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOW)
    public void onSwap(PlayerSwapHandItemsEvent event) {
        if (isFixed(event.getMainHandItem()) || isFixed(event.getOffHandItem())) event.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOW)
    public void onPlace(BlockPlaceEvent event) {
        if (isExitItem(event.getItemInHand())) event.setCancelled(true);
    }

    /** Sorti du monde de jeu (téléportation) : il redevient joueur. */
    @EventHandler(priority = EventPriority.MONITOR)
    public void onWorldChange(PlayerChangedWorldEvent event) {
        Player player = event.getPlayer();
        if (!editors.remove(player.getUniqueId())) return;
        purgeArrows(player);
        if (player.getGameMode() == GameMode.CREATIVE) player.setGameMode(GameMode.SURVIVAL);
        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> saveNow(null));
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onQuit(PlayerQuitEvent event) {
        Player player = event.getPlayer();
        if (!editors.remove(player.getUniqueId())) return;
        // Ne pas le laisser se reconnecter en créatif avec la flèche
        player.leaveVehicle();   // une barque du décor partirait avec lui, donc du modèle
        player.getInventory().clear();
        player.setGameMode(GameMode.SURVIVAL);
        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> saveNow(null));
    }
}
