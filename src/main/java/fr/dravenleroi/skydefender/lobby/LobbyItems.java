package fr.dravenleroi.skydefender.lobby;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.GameMode;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;

import java.util.List;

/**
 * Objets de la hotbar du lobby, en 3D (pack : skydefender:lobby/team_flag et lobby/settings).
 * Reconnus par une étiquette (PersistentDataContainer), pas par leur nom.
 */
public final class LobbyItems {

    private static final NamespacedKey TAG = new NamespacedKey("skydefender", "lobby_item");
    public static final String TEAMS = "teams";
    public static final String SETTINGS = "settings";
    public static final String BOOK = "book";
    public static final String DOOR = "door";
    /** Livre des règles (RulesBook) : au lobby et dans l'inventaire de départ de la partie. */
    public static final String RULES = "rules";

    private static final int TEAMS_SLOT = 0, RULES_SLOT = 2, BOOK_SLOT = 4, SETTINGS_SLOT = 8;

    private LobbyItems() {}

    public static void give(Player p) {
        p.getInventory().setItem(TEAMS_SLOT, teamsItem());
        p.getInventory().setItem(RULES_SLOT, rulesItem());
        p.getInventory().setItem(BOOK_SLOT, bookItem());
        if (p.isOp())
            p.getInventory().setItem(SETTINGS_SLOT, settingsItem());
    }

    /**
     * Remet la hotbar du lobby en accord avec les droits du joueur : un joueur qui vient d'être nommé
     * opérateur reçoit l'objet des paramètres, celui qui ne l'est plus le perd. Appelé une fois par seconde
     * dans le lobby. Le créatif n'est pas touché (hôte qui construit ou qui édite le kit de départ).
     */
    public static void sync(Player p) {
        if (p.getGameMode() != GameMode.SURVIVAL || Training.isIn(p) || EditMode.isEditing(p)) return;

        PlayerInventory inv = p.getInventory();
        boolean hasTeams = false, hasSettings = false, hasBook = false, hasRules = false;
        ItemStack[] contents = inv.getContents();
        for (int i = 0; i < contents.length; i++) {
            String id = idOf(contents[i]);
            if (TEAMS.equals(id)) hasTeams = true;
            if (BOOK.equals(id)) hasBook = true;
            if (RULES.equals(id)) hasRules = true;
            if (SETTINGS.equals(id)) {
                if (p.isOp()) hasSettings = true;
                else inv.setItem(i, null);
            }
        }

        if (!hasTeams) inv.setItem(TEAMS_SLOT, teamsItem());
        if (!hasBook) inv.setItem(BOOK_SLOT, bookItem());
        if (!hasRules) inv.setItem(RULES_SLOT, rulesItem());
        if (p.isOp() && !hasSettings) inv.setItem(SETTINGS_SLOT, settingsItem());
    }

    private static ItemStack teamsItem() {
        return item(TEAMS, "lobby/team_flag", "Rejoindre une équipe", TextColor.color(0xFFF0A0));
    }

    /** Livre des sorts, à feuilleter avant la partie (on n'y apprend rien dans le lobby). */
    static ItemStack bookItem() {
        return item(BOOK, "menu/spellbook", "Livre des sorts", TextColor.color(0xCFFCFF));
    }

    /** Livre des règles du jeu (modèle 3D lobby/rules_book), ouvert par RulesBook. */
    public static ItemStack rulesItem() {
        return item(RULES, "lobby/rules_book", "Règles du jeu", TextColor.color(0xFFF0A0));
    }

    /** Porte du camp d'entraînement : clic droit pour revenir au lobby. */
    static ItemStack doorItem() {
        return item(DOOR, "lobby/door", "Retour au lobby", TextColor.color(0xE0B040), "▶ Clic droit pour revenir");
    }

    private static ItemStack settingsItem() {
        return item(SETTINGS, "lobby/settings", "Paramètres de la partie", TextColor.color(0xE0B040));
    }

    private static ItemStack item(String id, String model, String name, TextColor color) {
        return item(id, model, name, color, "▶ Clic droit pour ouvrir");
    }

    private static ItemStack item(String id, String model, String name, TextColor color, String hint) {
        ItemStack it = new ItemStack(Material.PAPER);
        ItemMeta im = it.getItemMeta();
        im.setItemModel(new NamespacedKey("skydefender", model));
        im.customName(Component.text(name, color).decorate(TextDecoration.BOLD).decoration(TextDecoration.ITALIC, false));
        im.lore(List.of(Component.text(hint, NamedTextColor.GRAY).decoration(TextDecoration.ITALIC, false)));
        im.getPersistentDataContainer().set(TAG, PersistentDataType.STRING, id);
        im.setMaxStackSize(1);
        it.setItemMeta(im);
        return it;
    }

    /** Identifiant de l'objet du lobby (TEAMS, SETTINGS, BOOK, DOOR, RULES) ou null. */
    public static String idOf(ItemStack it) {
        if (it == null || !it.hasItemMeta()) return null;
        return it.getItemMeta().getPersistentDataContainer().get(TAG, PersistentDataType.STRING);
    }
}
