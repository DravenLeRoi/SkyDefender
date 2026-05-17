package fr.DravenLeRoi.skyDefender.Items;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.enchantments.Enchantment;
import org.bukkit.inventory.ItemFlag;
import org.bukkit.inventory.meta.ItemMeta;

public class Wand extends CustomItems {


    @Override
    protected Material getMaterial() {
        return Material.BREEZE_ROD;
    }

    @Override
    protected Component getName() {
        return Component.text("Baguette Magique").color(TextColor.color(209, 250, 255)).decorate(TextDecoration.BOLD);
    }


    protected void build(ItemMeta meta) {
        meta.addEnchant(Enchantment.LOYALTY, 1, true);
        meta.addItemFlags(ItemFlag.HIDE_ENCHANTS);
    }

}
