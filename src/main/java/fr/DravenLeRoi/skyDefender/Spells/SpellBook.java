package fr.DravenLeRoi.skyDefender.Spells;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;

import java.util.List;

public class SpellBook implements Listener {

    private static final int SIZE = 54;
    private static final Material SPELL_ICON = Material.ENCHANTED_BOOK;
    private static final Material EMPTY_ICON = Material.GRAY_STAINED_GLASS_PANE;

    // ── Ouvre le livre des sorts ─────────────────────────────────────────────

    public static void open(Player player)
    {
        Inventory inv = Bukkit.createInventory(null, SIZE,
                Component.text("✨ Livre des Sorts").color(TextColor.color(255, 215, 0)));

        List<Spell> spells = SpellRegistry.getAll();

        for (int i = 0; i < spells.size(); i++) {
            inv.setItem(i, buildSpellItem(spells.get(i)));
        }

        // Rempli les cases vides avec du verre
        ItemStack filler = buildFiller();
        for (int i = spells.size(); i < SIZE; i++) {
            inv.setItem(i, filler);
        }

        player.openInventory(inv);
    }

    // ── Construction d'un item sort ──────────────────────────────────────────

    private static ItemStack buildSpellItem(Spell spell) {
        ItemStack item = new ItemStack(SPELL_ICON);
        ItemMeta meta = item.getItemMeta();

        // Nom du sort
        meta.displayName(Component.text(spell.getName())
                .color(TextColor.color(207, 252, 255))
                .decoration(TextDecoration.ITALIC, false)
                .decoration(TextDecoration.BOLD, true));

        // Séquence en lore
        String sequence = spell.getSequence().stream()
                .map(c -> switch (c) {
                    case LEFT         -> "§9L§r";
                    case RIGHT        -> "§cR§r";
                    case SHIFT_LEFT   -> "§1⇧L§r";
                    case SHIFT_RIGHT  -> "§4⇧R§r";
                    case DOUBLE_LEFT  -> "§bLL§r";
                    case DOUBLE_RIGHT -> "§cRR§r";
                })
                .reduce((a, b) -> a + " - " + b)
                .orElse("?");

        // Cooldown en secondes
        double cooldownSeconds = spell.getCooldownTicks() / 20.0;

        meta.lore(List.of(
                Component.empty(),
                Component.text(typeLabel(spell.getType()))
                        .color(typeColor(spell.getType()))
                        .decoration(TextDecoration.ITALIC, false),
                Component.empty(),
                Component.text("Séquence : ").color(TextColor.color(180, 180, 180))
                        .decoration(TextDecoration.ITALIC, false)
                        .append(Component.text(sequence)),
                Component.text("Cooldown : ").color(TextColor.color(180, 180, 180))
                        .decoration(TextDecoration.ITALIC, false)
                        .append(Component.text(cooldownSeconds + "s")
                                .color(TextColor.color(255, 180, 50))),
                Component.empty(),
                Component.text("Cliquez pour plus d'infos")
                        .color(TextColor.color(100, 100, 100))
                        .decoration(TextDecoration.ITALIC, true)
        ));

        item.setItemMeta(meta);
        return item;
    }

    private static TextColor typeColor(Spell.Type type) {
        return switch (type) {
            case OFFENSIVE -> TextColor.color(255, 80,  80);  // rouge
            case DEFENSIVE -> TextColor.color(80,  180, 255); // bleu
            case CONTROL   -> TextColor.color(180, 80,  255); // violet
            case MOBILITY  -> TextColor.color(80,  255, 150); // vert
            case SKYVENCE  -> TextColor.color(0,  255, 0); // vert
        };
    }

    private static String typeLabel(Spell.Type type) {
        return switch (type) {
            case OFFENSIVE -> "⚔ Offensif";
            case DEFENSIVE -> "🛡 Défensif";
            case CONTROL   -> "🌀 Contrôle";
            case MOBILITY  -> "🏃 Mobilité";
            case SKYVENCE   -> "8===D SKYVENCE";
        };
    }

    // ── Filler ───────────────────────────────────────────────────────────────

    private static ItemStack buildFiller() {
        ItemStack item = new ItemStack(EMPTY_ICON);
        ItemMeta meta = item.getItemMeta();
        meta.displayName(Component.empty());
        item.setItemMeta(meta);
        return item;
    }
}