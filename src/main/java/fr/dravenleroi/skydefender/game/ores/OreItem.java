package fr.dravenleroi.skydefender.game.ores;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.inventory.ItemRarity;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.RecipeChoice;
import org.bukkit.inventory.ShapelessRecipe;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.Plugin;

import java.util.ArrayList;
import java.util.List;

/**
 * Objets donnés par les minerais spéciaux et leurs crafts. Modèles du pack : skydefender:ore/... (section 18 de
 * resourcepack/CONTRAT.md). Chaque objet porte son identifiant (clé skydefender:ore_item).
 */
public enum OreItem {

    FLOO_FRAGMENT("floo_fragment", "Fragment de poudre de Cheminette", TextColor.color(0x6BE88A), ItemRarity.UNCOMMON, 64,
            List.of("Une poussière verte qui crépite entre les doigts.", "Clic droit : l'absorber pour de l'expérience.",
                    "2 fragments à l'établi : une poudre de Cheminette.")),
    FLOO_POWDER("floo_powder", "Poudre de Cheminette", TextColor.color(0x3DDC6A), ItemRarity.RARE, 64,
            List.of("Jetez-la dans une cheminée (clic droit) :", "les flammes deviennent vertes, choisissez où aller.",
                    "L'île en coûte 2.")),
    PATRONUS_CRYSTAL("patronus_crystal", "Cristal de Patronus", TextColor.color(0xD8E8FF), ItemRarity.UNCOMMON, 64,
            List.of("Un éclat d'argent qui frémit de joie.", "8 cristaux à l'établi : un Souvenir heureux.")),
    HAPPY_MEMORY("happy_memory", "Souvenir heureux", TextColor.color(0xEAF4FF), ItemRarity.RARE, 16,
            List.of("Clic droit : Spero Patronum !", "Votre Patronus vous protège un moment.")),
    PHILOSOPHER_SHARD("philosopher_shard", "Éclat de pierre philosophale", TextColor.color(0xE0484A), ItemRarity.RARE, 64,
            List.of("Un fragment rouge sang, chaud au toucher.", "3 éclats à l'établi : la Pierre philosophale.")),
    PHILOSOPHER_STONE("philosopher_stone", "Pierre philosophale", TextColor.color(0xFF5A4E), ItemRarity.EPIC, 1,
            List.of("Gardez-la sur vous : entre le PvP et le deathmatch,", "elle annule votre mort, puis se consume.",
                    "Défenseur : sur l'île, aussitôt.", "Attaquant : quelque part sur la carte."));

    private static final NamespacedKey KEY = new NamespacedKey("skydefender", "ore_item");
    private static final TextColor LORE = TextColor.color(0xD8D2C4);

    final String id;
    final String name;
    final TextColor color;
    final ItemRarity rarity;
    final int stack;
    final List<String> lore;

    OreItem(String id, String name, TextColor color, ItemRarity rarity, int stack, List<String> lore) {
        this.id = id;
        this.name = name;
        this.color = color;
        this.rarity = rarity;
        this.stack = stack;
        this.lore = lore;
    }

    /** Identifiant (floo_powder…), aussi le nom de son modèle dans le pack. */
    public String id() {
        return id;
    }

    public ItemStack create(int amount) {
        ItemStack item = new ItemStack(Material.PAPER, amount);
        ItemMeta meta = item.getItemMeta();
        meta.customName(Component.text(name, color).decoration(TextDecoration.ITALIC, false));
        meta.setItemModel(new NamespacedKey("skydefender", "ore/" + id));
        meta.setMaxStackSize(stack);
        meta.setRarity(rarity);
        List<Component> l = new ArrayList<>();
        for (String s : lore) l.add(Component.text(s, LORE).decoration(TextDecoration.ITALIC, false));
        meta.lore(l);
        meta.getPersistentDataContainer().set(KEY, PersistentDataType.STRING, id);
        item.setItemMeta(meta);
        return item;
    }

    public static OreItem of(ItemStack item) {
        if (item == null || item.getType() != Material.PAPER || !item.hasItemMeta()) return null;
        String id = item.getItemMeta().getPersistentDataContainer().get(KEY, PersistentDataType.STRING);
        if (id == null) return null;
        for (OreItem o : values())
            if (o.id.equals(id)) return o;
        return null;
    }

    /** Crafts : 2 fragments → poudre de Cheminette, 8 cristaux → Souvenir heureux, 3 éclats → Pierre philosophale. */
    public static void registerRecipes(Plugin plugin) {
        shapeless(plugin, "floo_powder", FLOO_POWDER, FLOO_FRAGMENT, 2);
        shapeless(plugin, "happy_memory", HAPPY_MEMORY, PATRONUS_CRYSTAL, 8);
        shapeless(plugin, "philosopher_stone", PHILOSOPHER_STONE, PHILOSOPHER_SHARD, 3);
    }

    private static void shapeless(Plugin plugin, String name, OreItem result, OreItem ingredient, int count) {
        NamespacedKey key = new NamespacedKey(plugin, name);
        Bukkit.removeRecipe(key);
        ShapelessRecipe r = new ShapelessRecipe(key, result.create(1));
        RecipeChoice choice = new RecipeChoice.ExactChoice(ingredient.create(1));
        for (int i = 0; i < count; i++) r.addIngredient(choice);
        Bukkit.addRecipe(r);
    }
}
