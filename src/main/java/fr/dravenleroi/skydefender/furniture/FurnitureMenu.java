package fr.dravenleroi.skydefender.furniture;

import fr.dravenleroi.skydefender.lobby.EditMode;
import fr.dravenleroi.skydefender.lobby.LobbyGui;
import fr.dravenleroi.skydefender.lobby.LobbyMenu;
import fr.dravenleroi.skydefender.Msg;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Panel « Objets 3D » du mode édition du lobby : catalogue des meubles par catégorie. Un clic met l'objet dans la
 * main de l'éditeur, qui le pose ensuite d'un clic droit (voir {@link FurnitureListener}).
 * Un meuble décliné en plusieurs couleurs n'occupe qu'une case : clic droit pour passer à la couleur suivante.
 * Rangée du haut : catégories (neuf au plus).
 * Rangée du bas : import du fichier furniture_import.yml, onglet « Ensembles » (groupes de meubles posés d'un seul
 * clic), aide, fermeture.
 */
public final class FurnitureMenu extends LobbyMenu {

    /** Case de la barre d'action qui porte le panel, à côté de la flèche de sortie du mode édition. */
    public static final int PANEL_SLOT = 7;
    private static final NamespacedKey PANEL_KEY = new NamespacedKey("skydefender", "furniture_panel");
    private static final int FIRST_ITEM = 9, ITEMS = 36, IMPORT_SLOT = 45, HELP_SLOT = 49, CLOSE_SLOT = 53, SETS_SLOT = 47;
    /** Fausse catégorie de l'onglet « Ensembles ». */
    private static final String SETS = "__sets";
    /** Couleur choisie par chaque éditeur pour chaque famille de meubles (rang dans la famille). */
    private static final Map<UUID, Map<String, Integer>> colors = new HashMap<>();
    private static final TextColor GOLD = TextColor.color(0xFFF0A0);
    private static final TextColor HINT = TextColor.color(0xA0A4B8);

    private final String category;

    private FurnitureMenu(String category) {
        this.category = category;
    }

    public static void open(Player player, String category) {
        if (FurnitureType.count() == 0) {
            Msg.error(player, "Aucun objet 3D dans ce plugin (furniture.json absent ou illisible).");
            return;
        }
        if (category == null) category = FurnitureType.categories().getFirst().id();
        new FurnitureMenu(category).open(player);
        LobbyGui.sound(player, "ui.menu_open", 1f);
    }

    // ── Objet de la barre d'action ───────────────────────────────────────────

    public static ItemStack panelItem() {
        ItemStack item = new ItemStack(Material.PAPER);
        ItemMeta meta = item.getItemMeta();
        meta.setItemModel(new NamespacedKey("skydefender", "furniture/fauteuil"));
        meta.customName(Component.text("Objets 3D", NamedTextColor.GOLD)
                .decorate(TextDecoration.BOLD).decoration(TextDecoration.ITALIC, false));
        meta.lore(List.of(LobbyGui.plain(Component.text("▶ Clic droit : ouvrir le catalogue des meubles", NamedTextColor.GRAY))));
        meta.getPersistentDataContainer().set(PANEL_KEY, PersistentDataType.BYTE, (byte) 1);
        item.setItemMeta(meta);
        return item;
    }

    public static boolean isPanelItem(ItemStack item) {
        return item != null && item.hasItemMeta()
                && item.getItemMeta().getPersistentDataContainer().has(PANEL_KEY, PersistentDataType.BYTE);
    }

    /** Le meuble d'une famille dans la couleur que cet éditeur a choisie. */
    private static FurnitureType chosen(Player p, List<FurnitureType> family) {
        int i = colors.getOrDefault(p.getUniqueId(), Map.of()).getOrDefault(family.getFirst().group(), 0);
        return family.get(Math.floorMod(i, family.size()));
    }

    /** Objet à poser : le meuble lui-même, avec son mode d'emploi. {@code variants} : nombre de couleurs de sa famille. */
    private static ItemStack placer(FurnitureType type, int variants) {
        ItemStack item = Furniture.item(type);
        ItemMeta meta = item.getItemMeta();
        meta.customName(LobbyGui.plain(Component.text(type.name(), GOLD).decorate(TextDecoration.BOLD)));
        List<Component> lore = new ArrayList<>();
        if (variants > 1)
            lore.add(Component.text("Couleur : " + type.color() + " · clic droit dans le panel pour changer (" + variants + ")", NamedTextColor.LIGHT_PURPLE));
        if (type.lie()) lore.add(Component.text("On peut s'y allonger", NamedTextColor.GREEN));
        else if (!type.seats().isEmpty())
            lore.add(Component.text(type.seats().size() > 1 ? type.seats().size() + " places assises" : "On peut s'y asseoir", NamedTextColor.GREEN));
        if (type.toggle() != null)
            lore.add(Component.text("fire".equals(type.kind()) ? "S'allume et s'éteint d'un clic droit" : "S'ouvre et se ferme d'un clic droit", NamedTextColor.GREEN));
        if (type.use() != null) lore.add(Component.text("Réagit au clic droit", NamedTextColor.GREEN));
        if (type.light() != null) lore.add(Component.text("Éclaire", NamedTextColor.YELLOW));
        if (!type.cells().isEmpty()) lore.add(Component.text("Solide (posé droit sur la grille)", NamedTextColor.AQUA));
        lore.add(Component.text(switch (type.mount()) {
            case WALL -> "▶ Clic droit sur un mur : accrocher";
            case CEILING -> "▶ Clic droit sous un plafond : suspendre";
            default -> "▶ Clic droit sur un bloc : poser face à soi";
        }, HINT));
        lore.add(Component.text("▶ Accroupi : placement fin (⅛ de bloc, 22,5°)", HINT));
        lore.add(Component.text("▶ Clic droit sur un meuble : poser dessus", HINT));
        meta.lore(lore.stream().map(LobbyGui::plain).toList());
        item.setItemMeta(meta);
        return item;
    }

    /** Objet à poser pour un ensemble : il montre son meuble principal et liste ce qu'il contient. */
    private static ItemStack setPlacer(FurnitureSet set) {
        ItemStack item = Furniture.setItem(set);
        ItemMeta meta = item.getItemMeta();
        meta.customName(LobbyGui.plain(Component.text(set.name(), GOLD).decorate(TextDecoration.BOLD)));
        List<Component> lore = new ArrayList<>();
        lore.add(Component.text("Ensemble de " + set.pieces().size() + " objets :", NamedTextColor.GREEN));
        Map<String, Integer> count = new java.util.LinkedHashMap<>();
        for (FurnitureSet.Piece piece : set.pieces()) count.merge(piece.type().name(), 1, Integer::sum);
        count.forEach((name, n) -> lore.add(Component.text("  " + (n > 1 ? n + " × " : "") + name, NamedTextColor.GRAY)));
        lore.add(Component.text("▶ Clic droit sur le sol : tout poser, face à soi", HINT));
        lore.add(Component.text("▶ L'aperçu vert montre où chaque objet tombera", HINT));
        meta.lore(lore.stream().map(LobbyGui::plain).toList());
        meta.setEnchantmentGlintOverride(true);
        item.setItemMeta(meta);
        return item;
    }

    // ── Menu ─────────────────────────────────────────────────────────────────

    @Override
    protected Component title(Player p) {
        String name = SETS.equals(category) ? "Ensembles" : FurnitureType.categories().stream().filter(c -> c.id().equals(category))
                .map(FurnitureType.Category::name).findFirst().orElse("");
        return Component.text("Objets 3D · " + name);
    }

    @Override
    protected void fill(Player p, Inventory inv) {
        List<FurnitureType.Category> cats = FurnitureType.categories();
        for (int i = 0; i < cats.size() && i < 9; i++) {
            List<List<FurnitureType>> types = FurnitureType.families(cats.get(i).id());
            if (types.isEmpty()) continue;
            ItemStack tab = Furniture.item(types.getFirst().getFirst());
            ItemMeta meta = tab.getItemMeta();
            boolean current = cats.get(i).id().equals(category);
            meta.customName(LobbyGui.plain(Component.text(cats.get(i).name(), current ? NamedTextColor.GREEN : GOLD).decorate(TextDecoration.BOLD)));
            meta.lore(List.of(LobbyGui.plain(Component.text(types.size() + " objets" + (current ? " · catégorie affichée" : " · clique pour afficher"), HINT))));
            if (current) meta.setEnchantmentGlintOverride(true);
            tab.setItemMeta(meta);
            inv.setItem(i, tab);
        }
        if (!FurnitureSet.all().isEmpty()) {
            boolean current = SETS.equals(category);
            ItemStack tab = Furniture.item(FurnitureSet.all().iterator().next().icon());
            ItemMeta meta = tab.getItemMeta();
            meta.customName(LobbyGui.plain(Component.text("Ensembles", current ? NamedTextColor.GREEN : GOLD).decorate(TextDecoration.BOLD)));
            meta.lore(List.of(LobbyGui.plain(Component.text(FurnitureSet.all().size() + " ensembles prêts à poser"
                    + (current ? " · catégorie affichée" : " · clique pour afficher"), HINT))));
            meta.setEnchantmentGlintOverride(true);
            tab.setItemMeta(meta);
            inv.setItem(SETS_SLOT, tab);
        }
        if (SETS.equals(category)) {
            int i = 0;
            for (FurnitureSet set : FurnitureSet.all()) {
                if (i >= ITEMS) break;
                inv.setItem(FIRST_ITEM + i++, setPlacer(set));
            }
        } else {
            List<List<FurnitureType>> families = FurnitureType.families(category);
            for (int i = 0; i < families.size() && i < ITEMS; i++)
                inv.setItem(FIRST_ITEM + i, placer(chosen(p, families.get(i)), families.get(i).size()));
        }

        boolean pending = Furniture.importFile().isFile();
        inv.setItem(IMPORT_SLOT, LobbyGui.icon(pending ? Material.WRITABLE_BOOK : Material.BOOK,
                Component.text("Importer un fichier", pending ? NamedTextColor.GREEN : NamedTextColor.GRAY).decorate(TextDecoration.BOLD),
                List.of(Component.text(pending ? "▶ Clique : poser les objets de " + Furniture.IMPORT_FILE
                                : "Aucun fichier " + Furniture.IMPORT_FILE + " dans le dossier du plugin.", HINT))));
        inv.setItem(HELP_SLOT, LobbyGui.icon(Material.KNOWLEDGE_BOOK, Component.text("Mode d'emploi", GOLD).decorate(TextDecoration.BOLD), List.of(
                Component.text("Clique un objet : il vient dans ta main.", HINT),
                Component.text("Clic droit sur un objet du panel : changer sa couleur.", HINT),
                Component.text("Objet en main : l'aperçu vert montre où il sera posé.", HINT),
                Component.text("Clic droit sur un bloc : le poser, face à toi.", HINT),
                Component.text("Accroupi : placement fin (⅛ de bloc, 22,5°).", HINT),
                Component.text("Clic droit sur un meuble, objet en main : poser dessus.", HINT),
                Component.text("Clic gauche sur un meuble : le retirer.", HINT),
                Component.text("Accroupi + clic droit sur un meuble : le tourner de 45°.", HINT),
                Component.text("Clic droit sur un siège : s'asseoir ; sur un lit : s'allonger.", HINT),
                Component.text("Clic droit sur une armoire, une malle, une lumière… : ouvrir, allumer.", HINT),
                Component.text(Furniture.placedCount() + " objet(s) posé(s) dans la carte.", NamedTextColor.GREEN))));
        inv.setItem(CLOSE_SLOT, LobbyGui.icon(Material.BARRIER, Component.text("Fermer", NamedTextColor.RED).decorate(TextDecoration.BOLD), List.of()));
    }

    @Override
    public void click(Player p, InventoryClickEvent e) {
        if (!EditMode.isEditing(p)) {
            p.closeInventory();
            return;
        }
        int slot = e.getSlot();
        List<FurnitureType.Category> cats = FurnitureType.categories();
        if (slot == SETS_SLOT) {
            if (!SETS.equals(category) && !FurnitureSet.all().isEmpty()) {
                LobbyGui.sound(p, "ui.menu_select", 1f);
                new FurnitureMenu(SETS).open(p);
            }
            return;
        }
        if (slot < 9) {
            if (slot < cats.size() && !cats.get(slot).id().equals(category)) {
                LobbyGui.sound(p, "ui.menu_select", 1f);
                new FurnitureMenu(cats.get(slot).id()).open(p);
            }
            return;
        }
        if (slot == CLOSE_SLOT) {
            p.closeInventory();
            return;
        }
        if (slot == IMPORT_SLOT) {
            if (!Furniture.importFile().isFile()) return;
            p.closeInventory();
            Msg.send(p, Msg.Tag.EDIT, "Import de " + Furniture.IMPORT_FILE + " en cours…");
            Furniture.importFile(msg -> {
                if (p.isOnline()) Msg.send(p, Msg.Tag.EDIT, msg);
            });
            return;
        }
        if (slot < FIRST_ITEM || slot >= FIRST_ITEM + ITEMS) return;
        int index = slot - FIRST_ITEM;
        ItemStack give;
        if (SETS.equals(category)) {
            List<FurnitureSet> sets = new ArrayList<>(FurnitureSet.all());
            if (index >= sets.size()) return;
            give = setPlacer(sets.get(index));
        } else {
            List<List<FurnitureType>> families = FurnitureType.families(category);
            if (index >= families.size()) return;
            List<FurnitureType> family = families.get(index);
            if (e.isRightClick() && family.size() > 1) {            // couleur suivante
                colors.computeIfAbsent(p.getUniqueId(), k -> new HashMap<>()).merge(family.getFirst().group(), 1, Integer::sum);
                LobbyGui.sound(p, "ui.menu_select", 1f);
                inventory.setItem(slot, placer(chosen(p, family), family.size()));
                return;
            }
            give = placer(chosen(p, family), family.size());
        }
        // Dans la main si la case tenue est libre d'emploi, sinon dans la première case libre de la barre
        int held = p.getInventory().getHeldItemSlot();
        int target = -1;
        if (held < PANEL_SLOT && !e.isShiftClick()) target = held;
        else
            for (int i = 0; i < PANEL_SLOT; i++)
                if (p.getInventory().getItem(i) == null) {
                    target = i;
                    break;
                }
        if (target < 0) target = 0;
        p.getInventory().setItem(target, give);
        LobbyGui.sound(p, "ui.menu_confirm", 1f);
        if (!e.isShiftClick()) {
            p.getInventory().setHeldItemSlot(target);
            p.closeInventory();
        }
    }
}
