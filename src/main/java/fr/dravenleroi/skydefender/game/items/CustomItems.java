package fr.dravenleroi.skydefender.game.items;

import java.util.HashMap;
import org.bukkit.persistence.PersistentDataType;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.RecipeChoice;
import org.bukkit.inventory.ShapedRecipe;
import org.bukkit.inventory.ShapelessRecipe;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.components.CustomModelDataComponent;
import org.bukkit.plugin.Plugin;

import java.util.List;
import java.util.Map;

public abstract class CustomItems {

    /** Identifie un item custom indépendamment de son nom ou de sa description */
    private static final NamespacedKey ID_KEY = new NamespacedKey("skydefender", "custom_item");
    private static final Map<Class<? extends CustomItems>, CustomItems> REFERENCES = new HashMap<>();

    protected ItemStack item;

    public CustomItems() {
        this.item = new ItemStack(getMaterial());
        ItemMeta meta = item.getItemMeta();

        meta.customName(getName().decoration(TextDecoration.ITALIC, false));

        List<Component> lore = getLore();
        if (lore != null) meta.lore(lore);

        List<String> models = getCustomModel();
        if (models != null)
        {
            CustomModelDataComponent cmd = meta.getCustomModelDataComponent();
            cmd.setStrings(models);
            meta.setCustomModelDataComponent(cmd);
        }

        build(meta);
        meta.getPersistentDataContainer().set(ID_KEY, PersistentDataType.STRING, idOf(getClass()));
        item.setItemMeta(meta);
    }

    protected abstract Material getMaterial();
    protected abstract Component getName();
    protected List<Component> getLore() { return null; } // optionnel
    protected List<String> getCustomModel() { return null; } // optionnel

    protected void build(ItemMeta meta) {}                // optionnel, pour customisation avancée

    public ItemStack get() { return item.clone(); }

    public static boolean is(ItemStack item, Class<? extends CustomItems> clazz) {
        if (item == null || !item.hasItemMeta()) return false;
        ItemMeta meta = item.getItemMeta();

        String id = meta.getPersistentDataContainer().get(ID_KEY, PersistentDataType.STRING);
        if (id != null) return id.equals(idOf(clazz));

        // Items créés avant l'ajout de l'identifiant : même matériau et même modèle
        CustomItems reference = reference(clazz);
        if (reference == null || item.getType() != reference.item.getType()) return false;

        List<String> models = reference.getCustomModel();
        return models != null && meta.getCustomModelDataComponent().getStrings().equals(models);
    }

    private static String idOf(Class<? extends CustomItems> clazz) {
        return clazz.getSimpleName().toLowerCase();
    }

    private static CustomItems reference(Class<? extends CustomItems> clazz) {
        return REFERENCES.computeIfAbsent(clazz, c -> {
            try {
                return c.getDeclaredConstructor().newInstance();
            } catch (ReflectiveOperationException e) {
                return null;
            }
        });
    }

    // ==========================
    //         CRAFTING
    // ==========================

    /**
     * Forme du craft (3 lignes max de 3 caractères). Retourner null = pas de craft en forme.
     * Exemple : new String[] { " D ", " D ", " S " }
     */
    protected String[] getShape() { return null; } // optionnel

    /**
     * Association caractère -> ingrédient pour un craft en forme (ShapedRecipe).
     * Utilisée seulement si getShape() n'est pas null.
     */
    protected Map<Character, RecipeChoice> getShapedIngredients() { return null; } // optionnel

    /**
     * Liste d'ingrédients pour un craft sans forme (ShapelessRecipe).
     * Utilisée seulement si getShape() est null et que cette méthode retourne non-null.
     */
    protected List<RecipeChoice> getShapelessIngredients() { return null; } // optionnel

    /**
     * Quantité produite par le craft (par défaut 1).
     */
    protected int getCraftAmount() { return 1; }

    /** Aide : ingrédient basé sur un Material vanilla. */
    protected static RecipeChoice choiceOf(Material material) {
        return new RecipeChoice.MaterialChoice(material);
    }

    /** Aide : ingrédient basé sur un autre CustomItems (matching exact via NBT/CustomModelData). */
    protected static RecipeChoice choiceOf(CustomItems customItem) {
        return new RecipeChoice.ExactChoice(customItem.get());
    }

    /**
     * Construit et enregistre la recette de cet item auprès de Bukkit, si elle est définie.
     * À appeler une fois dans onEnable() du plugin pour chaque item concerné.
     */
    public void registerRecipe(Plugin plugin) {
        String[] shape = getShape();
        NamespacedKey key = new NamespacedKey(plugin, getClass().getSimpleName().toLowerCase());

        // Évite l'IllegalStateException "Duplicate recipe ignored" lors d'un reload du plugin
        // (ex: /reload, PlugMan, etc.) : Bukkit ne vide pas les recettes entre deux onEnable().
        Bukkit.removeRecipe(key);

        ItemStack result = get();
        result.setAmount(getCraftAmount());

        if (shape != null) {
            Map<Character, RecipeChoice> ingredients = getShapedIngredients();
            if (ingredients == null) return;

            ShapedRecipe recipe = new ShapedRecipe(key, result);
            recipe.shape(shape);
            for (Map.Entry<Character, RecipeChoice> entry : ingredients.entrySet()) {
                recipe.setIngredient(entry.getKey(), entry.getValue());
            }
            Bukkit.addRecipe(recipe);
        }
        else {
            List<RecipeChoice> ingredients = getShapelessIngredients();
            if (ingredients == null) return;

            ShapelessRecipe recipe = new ShapelessRecipe(key, result);
            for (RecipeChoice choice : ingredients) {
                recipe.addIngredient(choice);
            }
            Bukkit.addRecipe(recipe);
        }
    }
}