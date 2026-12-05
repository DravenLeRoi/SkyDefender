package fr.dravenleroi.skydefender.command;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.lobby.LobbyGui;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.text.serializer.plain.PlainTextComponentSerializer;
import org.bukkit.Bukkit;
import org.bukkit.Keyed;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.Recipe;
import org.bukkit.inventory.RecipeChoice;
import org.bukkit.inventory.ShapedRecipe;
import org.bukkit.inventory.ShapelessRecipe;
import org.bukkit.inventory.meta.ItemMeta;
import org.jetbrains.annotations.NotNull;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

/**
 * /sd craft : les crafts ajoutés par le plugin (toutes ses recettes enregistrées, baguette, poudre de Cheminette…).
 * Une page de résultats, puis la grille 3 × 3 de celui qu'on clique. Rien ne se prend ni ne se pose. Retour : de la
 * recette à la liste, de la liste au panneau du joueur (InfoMenu).
 */
public final class CraftsMenu implements Listener {

    private static final TextColor NAME = TextColor.color(0xFFF0A0);
    private static final TextColor HINT = TextColor.color(0xA0A4B8);
    /**
     * Fonds dessinés par le pack (menus « crafts » et « recipe » de tools/resourcepack/lobby_menu.py), coffres de 6
     * rangs. Liste : 25 alvéoles, colonnes 2 à 6 des rangs 0 à 4. Recette : grille 3 × 3 en colonnes 1 à 3 des rangs 1
     * à 3, résultat en case 25. Retour en case 49 sur les deux pages.
     */
    private static final int LIST_COL = 2, LIST_COLS = 5, LIST_ROWS = 5;
    private static final int[] GRID = {10, 11, 12, 19, 20, 21, 28, 29, 30};
    private static final int RESULT = 25, BACK = 49;

    private static final class View implements InventoryHolder {
        final List<Recipe> recipes;
        /** -1 : la liste ; sinon la recette affichée. */
        final int shown;
        Inventory inv;

        View(List<Recipe> recipes, int shown) {
            this.recipes = recipes;
            this.shown = shown;
        }

        @Override
        public @NotNull Inventory getInventory() {
            return inv;
        }
    }

    public static void open(Player p) {
        list(p, recipes());
        LobbyGui.sound(p, "ui.menu_open", 1f);
    }

    /** Arrêt du plugin : un menu resté ouvert ne serait plus protégé par l'ancien écouteur. */
    public static void closeAll() {
        for (Player p : Bukkit.getOnlinePlayers())
            if (p.getOpenInventory().getTopInventory().getHolder() instanceof View) p.closeInventory();
    }

    /** Recettes du plugin (espace de noms skydefender), dans l'ordre où elles ont été enregistrées. */
    private static List<Recipe> recipes() {
        String ns = SkyDefender.inst.getName().toLowerCase();
        List<Recipe> out = new ArrayList<>();
        for (Iterator<Recipe> it = Bukkit.recipeIterator(); it.hasNext(); ) {
            Recipe r = it.next();
            if (r instanceof Keyed k && k.getKey().getNamespace().equals(ns)
                    && (r instanceof ShapedRecipe || r instanceof ShapelessRecipe))
                out.add(r);
        }
        return out;
    }

    private static void list(Player p, List<Recipe> recipes) {
        View v = new View(recipes, -1);
        Inventory inv = Bukkit.createInventory(v, 54, LobbyGui.get().title("crafts").build());
        v.inv = inv;
        for (int i = 0; i < recipes.size() && i < LIST_COLS * LIST_ROWS; i++) {
            ItemStack shown = recipes.get(i).getResult().clone();
            ItemMeta meta = shown.getItemMeta();
            List<Component> lore = meta.hasLore() ? new ArrayList<>(meta.lore()) : new ArrayList<>();
            lore.add(Component.empty());
            lore.add(Component.text("Clic : voir la recette", HINT).decoration(TextDecoration.ITALIC, false));
            meta.lore(lore);
            shown.setItemMeta(meta);
            inv.setItem(LIST_COL + i % LIST_COLS + 9 * (i / LIST_COLS), shown);
        }
        inv.setItem(BACK, LobbyGui.hidden(Component.text("Retour au panneau", NAME), List.of()));
        p.openInventory(inv);
    }

    private static void recipe(Player p, List<Recipe> recipes, int index) {
        Recipe r = recipes.get(index);
        View v = new View(recipes, index);
        // Nom du résultat, écrit dans le bandeau du haut s'il y tient
        LobbyGui gui = LobbyGui.get();
        LobbyGui.Title title = gui.title("recipe");
        Component custom = r.getResult().hasItemMeta() ? r.getResult().getItemMeta().customName() : null;
        if (custom != null) {
            String name = PlainTextComponentSerializer.plainText().serialize(custom).toUpperCase(java.util.Locale.ROOT);
            if (gui.width(gui.clean(name)) <= 158) title.centered(0, 88, name, NAME);
        }
        Inventory inv = Bukkit.createInventory(v, 54, title.build());
        v.inv = inv;

        if (r instanceof ShapedRecipe s) {
            String[] shape = s.getShape();
            Map<Character, RecipeChoice> choices = s.getChoiceMap();
            for (int row = 0; row < shape.length; row++)
                for (int col = 0; col < shape[row].length(); col++)
                    inv.setItem(GRID[row * 3 + col], shown(choices.get(shape[row].charAt(col))));
        } else if (r instanceof ShapelessRecipe s) {
            List<RecipeChoice> choices = s.getChoiceList();
            for (int i = 0; i < choices.size() && i < GRID.length; i++)
                inv.setItem(GRID[i], shown(choices.get(i)));
        }
        inv.setItem(RESULT, r.getResult().clone());
        inv.setItem(BACK, LobbyGui.hidden(Component.text("Retour aux crafts", NAME), List.of()));
        p.openInventory(inv);
    }

    private static ItemStack shown(RecipeChoice c) {
        if (c instanceof RecipeChoice.ExactChoice e && !e.getChoices().isEmpty()) return e.getChoices().get(0).clone();
        if (c instanceof RecipeChoice.MaterialChoice m && !m.getChoices().isEmpty()) return new ItemStack(m.getChoices().get(0));
        return c == null ? null : c.getItemStack();
    }

    // ── Clics ────────────────────────────────────────────────────────────────

    @EventHandler
    public void onClick(InventoryClickEvent e) {
        if (!(e.getView().getTopInventory().getHolder() instanceof View v)) return;
        e.setCancelled(true);
        if (!(e.getWhoClicked() instanceof Player p) || e.getClickedInventory() != e.getView().getTopInventory()) return;

        int slot = e.getSlot();
        if (slot == BACK) {
            LobbyGui.sound(p, "ui.menu_select", 0.8f);
            if (v.shown < 0) InfoMenu.open(p);
            else list(p, v.recipes);
        } else if (v.shown < 0) {
            int row = slot / 9, col = slot % 9 - LIST_COL;
            if (row >= LIST_ROWS || col < 0 || col >= LIST_COLS) return;
            int index = row * LIST_COLS + col;
            if (index >= v.recipes.size()) return;
            LobbyGui.sound(p, "ui.menu_select", 1f);
            recipe(p, v.recipes, index);
        }
    }

    @EventHandler
    public void onDrag(InventoryDragEvent e) {
        if (e.getView().getTopInventory().getHolder() instanceof View) e.setCancelled(true);
    }
}
