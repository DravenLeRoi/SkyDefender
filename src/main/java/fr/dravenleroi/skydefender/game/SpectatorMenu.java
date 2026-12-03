package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.SkullMeta;
import org.bukkit.persistence.PersistentDataType;
import org.jetbrains.annotations.NotNull;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Téléportation des spectateurs. En mode spectateur le jeu n'envoie aucun clic dans le monde, mais les clics
 * d'inventaire arrivent bien au serveur : le spectateur ouvre son inventaire, clique sur la boussole, et choisit
 * un joueur (ou le drapeau, ou l'île) dans le coffre qui s'ouvre.
 * Réservé à ceux qui ne jouent pas ou plus : un défenseur qui attend sa réapparition n'y a pas accès.
 */
public final class SpectatorMenu {

    private SpectatorMenu() {}

    private static final NamespacedKey TAG = new NamespacedKey("skydefender", "spectator_item");
    /** Milieu de l'inventaire (un spectateur ne voit pas sa barre d'action : une seule boussole suffit). */
    private static final int ITEM_SLOT = 22;
    private static final int FLAG_SLOT = 3;
    private static final TextColor GOLD = TextColor.color(255, 220, 100);

    /** Coffre de la liste : case → joueur ou lieu. */
    public static final class View implements InventoryHolder {
        private Inventory inventory;
        private final Map<Integer, UUID> players = new HashMap<>();
        private final Map<Integer, Location> places = new HashMap<>();

        @Override
        public @NotNull Inventory getInventory() {
            return inventory;
        }
    }

    private static Component plain(String s, TextColor color) {
        return Component.text(s, color).decoration(TextDecoration.ITALIC, false);
    }

    private static ItemStack item(Material material, Component name, List<Component> lore) {
        ItemStack it = new ItemStack(material);
        ItemMeta meta = it.getItemMeta();
        meta.customName(name);
        meta.lore(lore);
        it.setItemMeta(meta);
        return it;
    }

    /** Donne la boussole au joueur qui devient spectateur, avec un mot d'explication. */
    public static void hint(Player viewer) {
        if (!allowed(viewer)) return;
        ItemStack compass = item(Material.COMPASS, plain("Suivre un joueur", GOLD).decorate(TextDecoration.BOLD),
                List.of(plain("▶ Clique pour choisir qui regarder", NamedTextColor.GRAY)));
        ItemMeta meta = compass.getItemMeta();
        meta.getPersistentDataContainer().set(TAG, PersistentDataType.BOOLEAN, true);
        compass.setItemMeta(meta);
        viewer.getInventory().setItem(ITEM_SLOT, compass);
        fr.dravenleroi.skydefender.Msg.tip(viewer, fr.dravenleroi.skydefender.Msg.text("Ouvrez votre inventaire et cliquez sur la ")
                .append(fr.dravenleroi.skydefender.Msg.hl("boussole"))
                .append(fr.dravenleroi.skydefender.Msg.text(" pour suivre un joueur.")));
    }

    private static boolean isCompass(ItemStack it) {
        return it != null && it.hasItemMeta()
                && it.getItemMeta().getPersistentDataContainer().has(TAG, PersistentDataType.BOOLEAN);
    }

    /** Vrai pour un spectateur qui ne joue pas (ou plus) la partie en cours. */
    private static boolean allowed(Player viewer) {
        GameManager game = SkyDefender.game();
        return game.isPlaying() && viewer.getGameMode() == GameMode.SPECTATOR && game.isOut(viewer)
                && !RespawnScreen.isWaiting(viewer);
    }

    /**
     * Avant le PvP, un attaquant éliminé qu'on peut encore ramener ne suit pas les défenseurs : il verrait où ils emportent
     * le drapeau.
     */
    public static boolean mayFollow(Player viewer, Player target) {
        GameManager game = SkyDefender.game();
        return game.isPvp() || !TeamIds.DEFENSEUR.hasPlayer(target.getUniqueId()) || !game.mayReturn(viewer);
    }

    /** Clic d'inventaire d'un spectateur pendant la partie (l'évènement arrive déjà annulé par le serveur). */
    public static void onClick(InventoryClickEvent e) {
        if (!(e.getWhoClicked() instanceof Player viewer)) return;

        if (e.getView().getTopInventory().getHolder() instanceof View view) {
            e.setCancelled(true);
            if (e.getClickedInventory() != e.getView().getTopInventory() || !allowed(viewer)) return;
            Location where = view.places.get(e.getSlot());
            UUID id = view.players.get(e.getSlot());
            if (id != null) {
                Player target = Bukkit.getPlayer(id);
                if (target != null && mayFollow(viewer, target)) where = target.getLocation();
            }
            // Revérifié ici : le menu a pu être ouvert quand il en avait encore le droit
            if (where == null || (e.getSlot() == FLAG_SLOT && SkyDefender.game().mayReturn(viewer))) return;
            viewer.closeInventory();
            viewer.setSpectatorTarget(null);
            viewer.teleport(where);
            return;
        }

        if (isCompass(e.getCurrentItem())) {
            e.setCancelled(true);
            if (allowed(viewer)) open(viewer);
        }
    }

    private static void open(Player viewer) {
        GameManager game = SkyDefender.game();
        View view = new View();
        Inventory inv = Bukkit.createInventory(view, 54, Component.text("Suivre un joueur"));
        view.inventory = inv;

        Location flag = Flag.getLocation();
        if (flag != null && !game.mayReturn(viewer)) {
            inv.setItem(FLAG_SLOT, item(Material.LIGHT_BLUE_BANNER, plain("Le drapeau", GOLD).decorate(TextDecoration.BOLD),
                    List.of(plain("▶ Clique pour y aller", NamedTextColor.GRAY))));
            view.places.put(FLAG_SLOT, flag.clone().add(0.5, 2, 0.5));
        }
        inv.setItem(5, item(Material.GRASS_BLOCK, plain("L'île", GOLD).decorate(TextDecoration.BOLD),
                List.of(plain("▶ Clique pour y aller", NamedTextColor.GRAY))));
        view.places.put(5, SkyDefender.map().defenderSpawn());

        // Attaquants sur les rangs 1-2, défenseurs sur les rangs 3-4
        int[] firstSlot = {9, 27};
        TeamIds[] teams = {TeamIds.ATTAQUANT, TeamIds.DEFENSEUR};
        for (int t = 0; t < teams.length; t++) {
            int slot = firstSlot[t];
            for (Player target : teams[t].getOnlinePlayers()) {
                if (slot >= firstSlot[t] + 18) break;
                if (game.isOut(target) || !mayFollow(viewer, target)) continue;

                ItemStack head = new ItemStack(Material.PLAYER_HEAD);
                SkullMeta meta = (SkullMeta) head.getItemMeta();
                meta.setOwningPlayer(target);
                meta.customName(plain(target.getName(), teams[t].color).decorate(TextDecoration.BOLD));
                List<Component> lore = new ArrayList<>();
                lore.add(plain(teams[t] == TeamIds.DEFENSEUR ? "Défenseur" : "Attaquant", teams[t].color));
                if (target.getGameMode() == GameMode.SPECTATOR)
                    lore.add(plain("En attente de réapparition", NamedTextColor.DARK_GRAY));
                else
                    lore.add(plain(String.format(java.util.Locale.FRANCE, "%.0f ❤", Math.ceil(target.getHealth() / 2.0)),
                            TextColor.color(255, 153, 156)));
                lore.add(plain("▶ Clique pour le rejoindre", NamedTextColor.GRAY));
                meta.lore(lore);
                head.setItemMeta(meta);

                inv.setItem(slot, head);
                view.players.put(slot, target.getUniqueId());
                slot++;
            }
        }

        viewer.openInventory(inv);
    }
}
