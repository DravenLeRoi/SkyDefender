package fr.DravenLeRoi.skyDefender.Items;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;

import java.util.List;

public abstract class CustomItems {

    protected ItemStack item;

    public CustomItems() {
        this.item = new ItemStack(getMaterial());
        ItemMeta meta = item.getItemMeta();

        meta.customName(getName().decoration(TextDecoration.ITALIC, false));

        List<Component> lore = getLore();
        if (lore != null) meta.lore(lore);

        build(meta);
        item.setItemMeta(meta);
    }

    protected abstract Material getMaterial();
    protected abstract Component getName();
    protected List<Component> getLore() { return null; } // optionnel
    protected void build(ItemMeta meta) {}                // optionnel, pour customisation avancée

    public ItemStack get() { return item.clone(); }

    public static boolean is(ItemStack item, Class<? extends CustomItems> clazz) {
        if (item == null || !item.hasItemMeta()) return false;
        try {
            CustomItems custom = clazz.getDeclaredConstructor().newInstance();
            return item.isSimilar(custom.get());
        } catch (Exception e) { return false; }
    }
}