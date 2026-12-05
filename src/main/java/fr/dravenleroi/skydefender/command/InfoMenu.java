package fr.dravenleroi.skydefender.command;

import fr.dravenleroi.skydefender.HudPrefs;
import fr.dravenleroi.skydefender.ScoreboardManager;
import fr.dravenleroi.skydefender.furniture.FurnitureDetail;
import fr.dravenleroi.skydefender.game.MarauderMap;
import fr.dravenleroi.skydefender.lobby.LobbyGui;
import fr.dravenleroi.skydefender.lobby.RulesBook;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.InventoryHolder;
import org.jetbrains.annotations.NotNull;

import java.util.List;

/**
 * /sd info, et clic droit avec le livre des règles : le panneau du joueur. Crafts, wiki, Carte du Maraudeur (affichée ou
 * non, taille), tableau de droite, détail des meubles 3D. Chaque réglage est personnel et gardé avec le joueur ; les
 * commandes /sd craft, /sd sidebar et /sd map font la même chose sans passer par ici.
 *
 * Fond dessiné par le pack (menu « info » de tools/resourcepack/lobby_menu.py) : petit coffre de 3 rangs, cinq icônes au
 * rang du milieu, la valeur de trois d'entre elles écrite dessous. Volontairement dépouillé (demande du 2026-12-05).
 */
public final class InfoMenu implements Listener {

    private static final TextColor NAME = TextColor.color(0xFFF0A0);
    private static final TextColor TEXT = TextColor.color(0xEDE6D3);
    private static final TextColor HINT = TextColor.color(0xA0A4B8);
    private static final TextColor WHITE = TextColor.color(0xF4F8FF);
    private static final TextColor YES = TextColor.color(0x7CF58A), NO = TextColor.color(0xFF7A6A);

    /** Cases des cinq icônes (INFO_COLS de lobby_menu.py : colonnes 0, 2, 4, 6 et 8 du rang 1). */
    private static final int CRAFTS = 9, MAP = 11, SIDEBAR = 13, FURNITURE = 15, WIKI = 17;

    private static final class View implements InventoryHolder {
        Inventory inv;

        @Override
        public @NotNull Inventory getInventory() {
            return inv;
        }
    }

    public static void open(Player p) {
        show(p);
        LobbyGui.sound(p, "ui.menu_open", 1f);
    }

    /** (Ré)ouvre le panneau : les valeurs sont écrites dans le titre, qui ne change qu'à l'ouverture. */
    private static void show(Player p) {
        boolean map = !HudPrefs.MAP.hidden(p), sidebar = !HudPrefs.SIDEBAR.hidden(p);
        MarauderMap.Size size = MarauderMap.Size.of(p);
        FurnitureDetail.Level level = FurnitureDetail.of(p);

        LobbyGui.Title title = LobbyGui.get().title("info");
        value(title, MAP, map ? size.label : "NON", map ? WHITE : NO);
        value(title, SIDEBAR, sidebar ? "OUI" : "NON", sidebar ? YES : NO);
        value(title, FURNITURE, level.label.toUpperCase(java.util.Locale.ROOT), WHITE);

        View v = new View();
        v.inv = Bukkit.createInventory(v, 27, title.build());
        icon(v.inv, CRAFTS, Material.CRAFTING_TABLE, "Crafts du jeu",
                text("Baguette, poudre de Cheminette, Souvenir heureux…"), hint("Clic : voir toutes les recettes"));
        icon(v.inv, MAP, map ? Material.FILLED_MAP : Material.MAP, "Carte du Maraudeur",
                state("Affichée", map),
                Component.text("Taille : ", TEXT).append(Component.text(size.label, NAME)),
                hint("Clic gauche : " + (map ? "masquer" : "afficher")),
                hint("Clic droit : taille " + size.next().label));
        icon(v.inv, SIDEBAR, Material.OAK_SIGN, "Tableau de droite",
                state("Affiché", sidebar), hint("Clic : " + (sidebar ? "masquer" : "afficher")));
        icon(v.inv, FURNITURE, Material.ARMOR_STAND, "Meubles 3D",
                Component.text("Détail : ", TEXT).append(Component.text(level.label + " (" + level.hint + ")", NAME)),
                text("Si le jeu rame, passez en Réduit ou en Minimal."),
                hint("Clic : passer à " + level.next().label));
        icon(v.inv, WIKI, Material.WRITABLE_BOOK, "Wiki : toutes les règles", hint("Clic : ouvrir le wiki"));
        p.openInventory(v.inv);
    }

    /** Arrêt du plugin : un panneau resté ouvert ne serait plus protégé par l'ancien écouteur. */
    public static void closeAll() {
        for (Player p : Bukkit.getOnlinePlayers())
            if (p.getOpenInventory().getTopInventory().getHolder() instanceof View) p.closeInventory();
    }

    /** Valeur écrite sous l'icône de cette case (rang 2). */
    private static void value(LobbyGui.Title title, int slot, String s, TextColor color) {
        title.centered(2, slot % 9 * 18 + 16, s, color);
    }

    private static void icon(Inventory inv, int slot, Material icon, String name, Component... lore) {
        inv.setItem(slot, LobbyGui.icon(icon, Component.text(name, NAME).decorate(TextDecoration.BOLD), List.of(lore)));
    }

    private static Component text(String s) {
        return Component.text(s, TEXT);
    }

    private static Component hint(String s) {
        return Component.text(s, HINT);
    }

    private static Component state(String label, boolean on) {
        return Component.text(label + " : ", TEXT).append(Component.text(on ? "OUI" : "NON", on ? YES : NO));
    }

    // ── Clics ────────────────────────────────────────────────────────────────

    @EventHandler
    public void onClick(InventoryClickEvent e) {
        if (!(e.getView().getTopInventory().getHolder() instanceof View v)) return;
        e.setCancelled(true);
        if (!(e.getWhoClicked() instanceof Player p) || e.getClickedInventory() != v.inv) return;

        switch (e.getSlot()) {
            case CRAFTS -> {
                CraftsMenu.open(p);
                return;
            }
            case WIKI -> {
                p.closeInventory();
                RulesBook.openWiki(p);
                return;
            }
            case MAP -> {
                if (e.isRightClick()) MarauderMap.Size.set(p, MarauderMap.Size.of(p).next());
                else HudPrefs.MAP.toggle(p);
            }
            case SIDEBAR -> {
                HudPrefs.SIDEBAR.toggle(p);
                ScoreboardManager.applyVisibility(p);
            }
            case FURNITURE -> FurnitureDetail.set(p, FurnitureDetail.of(p).next());
            default -> {
                return;
            }
        }
        LobbyGui.sound(p, "ui.menu_select", 1f);
        show(p);
    }

    @EventHandler
    public void onDrag(InventoryDragEvent e) {
        if (e.getView().getTopInventory().getHolder() instanceof View) e.setCancelled(true);
    }
}
