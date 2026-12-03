package fr.dravenleroi.skydefender.game.items;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.enchantments.Enchantment;
import org.bukkit.inventory.ItemFlag;
import org.bukkit.inventory.RecipeChoice;
import org.bukkit.inventory.meta.ItemMeta;

import java.util.List;
import java.util.Map;

public class Wand extends CustomItems {


    @Override
    protected Material getMaterial() {
        return Material.PAPER;
    }

    @Override
    protected Component getName() {
        return Component.text("Baguette Magique").color(TextColor.color(209, 250, 255)).decorate(TextDecoration.BOLD);
    }

    @Override
    protected List<String> getCustomModel() {
        return List.of("wand");
    }

    /**
     * Modèle 3D du pack, à la pointe lumineuse. Le pack l'éteint pendant une recharge vanilla de l'objet : le plugin n'en
     * pose que sur un joueur désarmé par Expelliarmus (les recharges des sorts sont dans la barre d'action, voir SpellHud).
     */
    @Override
    protected void build(ItemMeta meta) {
        meta.setItemModel(new NamespacedKey("skydefender", "wand"));
    }

    @Override
    protected String[] getShape() {
        return new String[] {
                "  D",
                " S ",
                "S  "
        };
    }

    @Override
    protected Map<Character, RecipeChoice> getShapedIngredients() {
        return Map.of(
                'D', choiceOf(Material.DIAMOND),
                'S', choiceOf(Material.STICK)
        );
    }

    @Override
    protected List<Component> getLore() {
        return List.of(
                Component.empty(),
                Component.text("Clic droit : ", TextColor.color(170, 170, 170))
                        .append(Component.text("Lancer le sort actif", TextColor.color(209, 250, 255))),
                Component.text("Accroupi + molette : ", TextColor.color(170, 170, 170))
                        .append(Component.text("Changer de sort (4 cases)", TextColor.color(209, 250, 255))),
                Component.text("Jeter (Q) : ", TextColor.color(170, 170, 170))
                        .append(Component.text("Choisir le sort de la case", TextColor.color(209, 250, 255)))
        );
    }

}
