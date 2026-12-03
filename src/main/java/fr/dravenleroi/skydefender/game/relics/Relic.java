package fr.dravenleroi.skydefender.game.relics;

import fr.dravenleroi.skydefender.game.items.Wand;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Sound;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemRarity;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.components.EquippableComponent;
import org.bukkit.persistence.PersistentDataContainer;
import org.bukkit.persistence.PersistentDataType;

import java.util.ArrayList;
import java.util.List;

/**
 * Les trois Reliques de la Mort. Chaque objet porte son identifiant (clé skydefender:relic) et le jeton de la
 * partie qui l'a créé (skydefender:relic_game) : une relique d'une autre partie est détruite dès qu'on la voit.
 * Modèles du pack : skydefender:relic/... (tools/resourcepack/reliques.py, voir resourcepack/CONTRAT.md).
 */
public enum Relic {

    ELDER_WAND("elder_wand", "Baguette de Sureau", "La Baguette de Sureau", TextColor.color(0xE8DCC0)),
    RESURRECTION_STONE("resurrection_stone", "Pierre de Résurrection", "La Pierre de Résurrection", TextColor.color(0xB9A6E8)),
    INVISIBILITY_CLOAK("invisibility_cloak", "Cape d'invisibilité", "La Cape d'invisibilité", TextColor.color(0xC8D8F0));

    static final NamespacedKey KEY = new NamespacedKey("skydefender", "relic");
    static final NamespacedKey GAME_KEY = new NamespacedKey("skydefender", "relic_game");
    private static final TextColor HINT = TextColor.color(0xA0A4B8);
    private static final TextColor LORE = TextColor.color(0xD8D2C4);

    final String id;
    /** Nom seul (« Baguette de Sureau ») et nom en début de phrase (« La Baguette de Sureau »). */
    final String name, title;
    final TextColor color;

    Relic(String id, String name, String title, TextColor color) {
        this.id = id;
        this.name = name;
        this.title = title;
        this.color = color;
    }

    public String displayName() {
        return name;
    }

    /** Nouvel exemplaire de la relique, marqué du jeton de la partie. */
    ItemStack create(String gameToken) {
        ItemStack item = this == ELDER_WAND ? new Wand().get() : new ItemStack(Material.PAPER);
        ItemMeta meta = item.getItemMeta();
        meta.customName(Component.text(name, color).decorate(TextDecoration.BOLD).decoration(TextDecoration.ITALIC, false));
        meta.setItemModel(new NamespacedKey("skydefender", "relic/" + id));
        meta.setMaxStackSize(1);
        meta.setRarity(ItemRarity.EPIC);

        List<Component> lore = new ArrayList<>();
        lore.add(Component.text("Relique de la Mort", TextColor.color(0x8A8D93)).decoration(TextDecoration.ITALIC, true));
        lore.add(Component.empty());
        switch (this) {
            case ELDER_WAND -> {
                lore.add(line("La baguette la plus puissante qui soit."));
                lore.add(line("Sorts rechargés plus vite, dégâts accrus."));
                lore.add(line("Elle sert celui qui a vaincu son maître."));
                lore.add(Component.empty());
                // la baguette normale reste utilisable de la même façon
                lore.add(hint("Clic droit : lancer le sort actif"));
                lore.add(hint("Jeter (Q) : choisir le sort de la case"));
                lore.add(hint("Pour la donner : ouvrez l'inventaire et jetez-la"));
            }
            case RESURRECTION_STONE -> {
                lore.add(line("Ceux que vous tuez se relèvent en ombres"));
                lore.add(line("et combattent à vos côtés un moment,"));
                lore.add(line("seulement contre ceux que vous combattez."));
            }
            case INVISIBILITY_CLOAK -> {
                lore.add(line("Portée à la place du plastron, elle vous rend"));
                lore.add(line("totalement invisible. Sous la cape, impossible"));
                lore.add(line("de frapper un joueur ou de lancer un sort."));
                lore.add(line("Aucune créature ne vous voit."));
                EquippableComponent eq = meta.getEquippable();
                eq.setSlot(EquipmentSlot.CHEST);
                eq.setModel(new NamespacedKey("skydefender", "invisibility_cloak"));
                eq.setEquipSound(Sound.ITEM_ARMOR_EQUIP_LEATHER);
                eq.setDispensable(false);
                eq.setSwappable(true);
                eq.setDamageOnHurt(false);
                meta.setEquippable(eq);
            }
        }
        lore.add(Component.empty());
        lore.add(hint("Ne se range nulle part. Se jette et se donne."));
        meta.lore(lore);

        PersistentDataContainer pdc = meta.getPersistentDataContainer();
        pdc.set(KEY, PersistentDataType.STRING, id);
        pdc.set(GAME_KEY, PersistentDataType.STRING, gameToken);
        item.setItemMeta(meta);
        return item;
    }

    private static Component line(String s) {
        return Component.text(s, LORE).decoration(TextDecoration.ITALIC, false);
    }

    private static Component hint(String s) {
        return Component.text(s, HINT).decoration(TextDecoration.ITALIC, false);
    }

    /** Relique portée par cet objet, ou null. */
    public static Relic of(ItemStack item) {
        if (item == null || item.getType().isAir() || !item.hasItemMeta()) return null;
        String id = item.getItemMeta().getPersistentDataContainer().get(KEY, PersistentDataType.STRING);
        if (id == null) return null;
        for (Relic r : values())
            if (r.id.equals(id)) return r;
        return null;
    }

    /** Jeton de partie de l'objet (null s'il n'en a pas). */
    static String tokenOf(ItemStack item) {
        if (item == null || !item.hasItemMeta()) return null;
        return item.getItemMeta().getPersistentDataContainer().get(GAME_KEY, PersistentDataType.STRING);
    }

    private static final NamespacedKey WINGS_KEY = new NamespacedKey("skydefender", "celeritas_wings");

    /** Ailes de Celeritas (sort Speed) : elles prennent la place du plastron le temps du sort. */
    static boolean isWings(ItemStack item) {
        return item != null && item.hasItemMeta() && item.getItemMeta().getPersistentDataContainer().has(WINGS_KEY);
    }

    public static boolean isRelic(ItemStack item) {
        return of(item) != null;
    }
}
