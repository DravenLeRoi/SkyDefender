package fr.dravenleroi.skydefender.game.ores;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;

import java.util.List;

/**
 * Blocs des minerais spéciaux donnés par /sd give : les blocs du Nether que le pack retexture (voir {@link OreKind}).
 * Posés, ils se minent comme ceux du générateur, jusqu'au prochain rechargement du plugin (voir OreGenerator#markGiven) ;
 * un bloc ordinaire du même type, lui, ne donne rien de spécial.
 */
public enum OreBlock {

    FLOO_ORE("minerai_cheminette", OreKind.FLOO, false, "Minerai de poudre de Cheminette"),
    FLOO_ORE_DEEP("minerai_cheminette_profond", OreKind.FLOO, true, "Minerai de poudre de Cheminette des profondeurs"),
    PATRONUS_ORE("minerai_patronus", OreKind.PATRONUS, false, "Minerai de cristal de Patronus"),
    PATRONUS_ORE_DEEP("minerai_patronus_profond", OreKind.PATRONUS, true, "Minerai de cristal de Patronus des profondeurs"),
    PHILOSOPHER_ORE("minerai_philosophale", OreKind.PHILOSOPHER, false, "Minerai de pierre philosophale"),
    PHILOSOPHER_ORE_DEEP("minerai_philosophale_profond", OreKind.PHILOSOPHER, true, "Minerai de pierre philosophale des profondeurs");

    private static final NamespacedKey KEY = new NamespacedKey("skydefender", "given_ore");

    /** Nom à taper dans /sd give. */
    public final String id;
    private final OreKind kind;
    private final boolean deep;
    private final String name;

    OreBlock(String id, OreKind kind, boolean deep, String name) {
        this.id = id;
        this.kind = kind;
        this.deep = deep;
        this.name = name;
    }

    public Material material() {
        return deep ? kind.deep : kind.stone;
    }

    public ItemStack create(int amount) {
        ItemStack item = new ItemStack(material(), amount);
        ItemMeta meta = item.getItemMeta();
        meta.customName(Component.text(name, TextColor.color(0xE0CB90)).decoration(TextDecoration.ITALIC, false));
        meta.lore(List.of(Component.text("Posé, il se mine comme un vrai minerai.", TextColor.color(0xD8D2C4))
                .decoration(TextDecoration.ITALIC, false)));
        meta.getPersistentDataContainer().set(KEY, PersistentDataType.BYTE, (byte) 1);
        item.setItemMeta(meta);
        return item;
    }

    static boolean isGiven(ItemStack item) {
        return item != null && item.hasItemMeta() && item.getItemMeta().getPersistentDataContainer().has(KEY);
    }
}
