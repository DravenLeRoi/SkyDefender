package fr.dravenleroi.skydefender.game.spells.system;

import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.Sound;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;

import java.util.*;

public class SpellBook implements Listener {

    private static final int SIZE = 54;
    private static final int CRAFT_SIZE = 27;

    // Titres : fond dessiné du pack (police skydefender:gui, en blanc), puis le texte du titre.
    //  recule de 8 px jusqu'au bord du coffre,  revient au début du titre.
    public static final Component BOOK_TITLE = guiTitle('', "Livre des Sorts");

    public static final Component CRAFT_TITLE = guiTitle('', "Apprendre un sort");

    private static Component guiTitle(char background, String text) {
        return Component.text("" + background + "")
                .font(SpellVisuals.GUI_FONT)
                .color(NamedTextColor.WHITE)
                .append(Component.text(text)
                        .font(Key.key("minecraft", "default"))
                        .color(TextColor.color(64, 40, 16)));
    }

    // Sorts affichés dans le livre principal, par joueur (pour retrouver le sort cliqué via son slot)
    public static final Map<UUID, List<Spell>> displayedSpells = new HashMap<>();
    // Sort actuellement affiché dans la vue craft, par joueur
    public static final Map<UUID, Spell> viewingCraft = new HashMap<>();

    public static final int CRAFT_CONFIRM_SLOT = 22;
    public static final int CRAFT_BACK_SLOT = 18;
    public static final int CRAFT_COST_SLOT = 13;

    // ── Ouvre le livre des sorts ─────────────────────────────────────────────

    public static void open(Player player) {
        Inventory inv = Bukkit.createInventory(null, SIZE, BOOK_TITLE);

        List<Spell> spells = SpellRegistry.getEnabled();
        displayedSpells.put(player.getUniqueId(), spells);

        for (int i = 0; i < spells.size(); i++) {
            inv.setItem(i, buildSpellItem(player, spells.get(i)));
        }

        ItemStack filler = buildFiller();
        for (int i = spells.size(); i < SIZE; i++) {
            inv.setItem(i, filler);
        }

        // Bas du livre : accès au camp d'entraînement (dans le lobby), ou retour au lobby (au camp)
        ItemStack training = trainingItem(player);
        if (training != null)
            for (int slot : TRAINING_SLOTS) inv.setItem(slot, training);

        player.openInventory(inv);
        SpellVisuals.playUi(player, "ui.menu_open", 0.8f, 1f);
    }

    // ── Camp d'entraînement ──────────────────────────────────────────────────

    private static final int[] TRAINING_SLOTS = {48, 49, 50};

    public static boolean isTrainingSlot(int slot) {
        for (int s : TRAINING_SLOTS) if (s == slot) return true;
        return false;
    }

    private static ItemStack trainingItem(Player player) {
        fr.dravenleroi.skydefender.game.GameManager game = fr.dravenleroi.skydefender.SkyDefender.game();
        if (!fr.dravenleroi.skydefender.lobby.Training.isAvailable()) return null;
        boolean inside = fr.dravenleroi.skydefender.lobby.Training.isIn(player);
        if (!inside && !game.is(fr.dravenleroi.skydefender.GameState.WAITING)) return null;

        ItemStack item = inside ? SpellVisuals.modelItem("lobby/door") : new ItemStack(Material.TARGET);
        ItemMeta meta = item.getItemMeta();
        meta.customName(Component.text(inside ? "Retour au lobby" : "Camp d'entraînement")
                .color(TextColor.color(255, 220, 100)).decoration(TextDecoration.ITALIC, false)
                .decoration(TextDecoration.BOLD, true));
        List<Component> lore = new ArrayList<>();
        if (inside) {
            lore.add(Component.text("▶ Clique pour quitter le camp", NamedTextColor.GRAY).decoration(TextDecoration.ITALIC, false));
        } else {
            lore.add(Component.text("Essayez tous les sorts sur un mannequin", NamedTextColor.GRAY).decoration(TextDecoration.ITALIC, false));
            lore.add(Component.text("à votre effigie. Recharges de 3 secondes.", NamedTextColor.GRAY).decoration(TextDecoration.ITALIC, false));
            lore.add(Component.empty());
            lore.add(Component.text("▶ Clique pour y aller", TextColor.color(255, 240, 160)).decoration(TextDecoration.ITALIC, false));
        }
        meta.lore(lore);
        item.setItemMeta(meta);
        return item;
    }

    public static void clickTraining(Player player) {
        if (!fr.dravenleroi.skydefender.lobby.Training.isAvailable()) return;
        if (fr.dravenleroi.skydefender.lobby.Training.isIn(player))
            fr.dravenleroi.skydefender.lobby.Training.leave(player);
        else if (fr.dravenleroi.skydefender.SkyDefender.game().is(fr.dravenleroi.skydefender.GameState.WAITING))
            fr.dravenleroi.skydefender.lobby.Training.enter(player);
    }

    // ── Vue craft d'un sort ──────────────────────────────────────────────────

    public static void openCraftView(Player player, Spell spell) {
        Inventory inv = Bukkit.createInventory(null, CRAFT_SIZE, CRAFT_TITLE);
        viewingCraft.put(player.getUniqueId(), spell);

        ItemStack filler = buildFiller();
        for (int i = 0; i < CRAFT_SIZE; i++) inv.setItem(i, filler);

        // En-tête : nom du sort
        boolean unlocked = SpellRegistry.isUnlocked(player.getUniqueId(), spell);
        int cost = SpellRegistry.unlockLevels(spell);

        ItemStack header = SpellVisuals.spellIcon(spell, unlocked);
        ItemMeta headerMeta = header.getItemMeta();
        headerMeta.displayName(Component.text(spell.getName())
                .color(TextColor.color(207, 252, 255))
                .decoration(TextDecoration.ITALIC, false)
                .decoration(TextDecoration.BOLD, true));
        header.setItemMeta(headerMeta);
        inv.setItem(4, header);

        if (unlocked) {
            inv.setItem(CRAFT_CONFIRM_SLOT, buildStatusItem(
                    "unlocked", "✔ Déjà débloqué",
                    TextColor.color(100, 255, 100)));
        } else {
            inv.setItem(CRAFT_COST_SLOT, buildCostDisplay(player, cost));

            boolean canBuy = player.getLevel() >= cost;
            inv.setItem(CRAFT_CONFIRM_SLOT, buildStatusItem(
                    canBuy ? "unlock" : "cannot_unlock",
                    canBuy ? "✔ Apprendre ce sort (" + cost + " niveaux)" : "✘ Niveaux insuffisants",
                    canBuy ? TextColor.color(100, 255, 100) : TextColor.color(255, 100, 100)));
        }

        ItemStack back = SpellVisuals.menuIcon("back");
        ItemMeta backMeta = back.getItemMeta();
        backMeta.displayName(Component.text("← Retour")
                .color(TextColor.color(200, 200, 200))
                .decoration(TextDecoration.ITALIC, false));
        back.setItemMeta(backMeta);
        inv.setItem(CRAFT_BACK_SLOT, back);

        player.openInventory(inv);
    }

    private static ItemStack buildCostDisplay(Player player, int cost) {
        ItemStack display = SpellVisuals.menuIcon("xp_cost");
        display.setAmount(Math.max(1, Math.min(cost, 64)));
        ItemMeta meta = display.getItemMeta();

        boolean enough = player.getLevel() >= cost;

        meta.displayName(Component.text("Coût : " + cost + " niveau" + (cost > 1 ? "x" : ""))
                .color(TextColor.color(180, 255, 100))
                .decoration(TextDecoration.ITALIC, false));

        List<Component> lore = new ArrayList<>();
        lore.add(Component.empty());
        lore.add(Component.text("Vos niveaux : " + player.getLevel())
                .color(enough ? TextColor.color(100, 255, 100) : TextColor.color(255, 100, 100))
                .decoration(TextDecoration.ITALIC, false));
        lore.add(Component.empty());
        lore.add(Component.text("Minez, fondez et combattez")
                .color(TextColor.color(150, 150, 150))
                .decoration(TextDecoration.ITALIC, true));
        lore.add(Component.text("pour gagner de l'expérience")
                .color(TextColor.color(150, 150, 150))
                .decoration(TextDecoration.ITALIC, true));

        meta.lore(lore);
        display.setItemMeta(meta);
        return display;
    }

    private static ItemStack buildStatusItem(String menuIcon, String text, TextColor color) {
        ItemStack item = SpellVisuals.menuIcon(menuIcon);
        ItemMeta meta = item.getItemMeta();
        meta.displayName(Component.text(text).color(color).decoration(TextDecoration.ITALIC, false));
        item.setItemMeta(meta);
        return item;
    }

    // ── Achat du sort ────────────────────────────────────────────────────────

    public static void attemptCraft(Player player, Spell spell) {
        if (SpellRegistry.isUnlocked(player.getUniqueId(), spell)) return;

        // Dans le lobby, le livre se consulte seulement
        if (!fr.dravenleroi.skydefender.SkyDefender.game().isPlaying()
                && player.getGameMode() != org.bukkit.GameMode.CREATIVE) {
            SpellHud.flash(player, Component.text("Les sorts s'apprennent pendant la partie")
                    .color(TextColor.color(255, 100, 100)));
            SpellVisuals.playUi(player, "ui.denied");
            return;
        }

        int cost = SpellRegistry.unlockLevels(spell);
        if (player.getLevel() < cost) {
            SpellHud.flash(player, Component.text("Il vous faut " + cost + " niveaux d'expérience")
                    .color(TextColor.color(255, 100, 100)));
            SpellVisuals.playUi(player, "ui.denied");
            return;
        }

        player.setLevel(player.getLevel() - cost);
        SpellRegistry.unlock(player.getUniqueId(), spell);
        boolean inDeck = SpellDeck.addIfRoom(player, spell);

        SpellHud.flash(player, Component.text("Sort débloqué : ")
                .color(TextColor.color(200, 255, 198))
                .append(Component.text(spell.getName()).color(TextColor.color(207, 252, 255)))
                .append(Component.text(inDeck
                                ? " — ajouté au deck (case " + (SpellDeck.slotOf(player, spell) + 1) + ")"
                                : " — deck plein : jette la baguette (Q) pour l'équiper")
                        .color(TextColor.color(180, 180, 180))));
        SpellVisuals.playUi(player, "ui.unlock");
    }

    // ── Construction d'un item sort ──────────────────────────────────────────

    private static ItemStack buildSpellItem(Player player, Spell spell) {
        boolean unlocked = SpellRegistry.isUnlocked(player.getUniqueId(), spell);

        ItemStack item = SpellVisuals.spellIcon(spell, unlocked);
        ItemMeta meta = item.getItemMeta();

        meta.displayName(Component.text((unlocked ? "" : "🔒 ") + spell.getName())
                .color(unlocked ? TextColor.color(207, 252, 255) : TextColor.color(150, 150, 150))
                .decoration(TextDecoration.ITALIC, false)
                .decoration(TextDecoration.BOLD, true));

        double cooldownSeconds = SpellRegistry.cooldownTicks(spell) / 20.0;
        String cooldownLabel = cooldownSeconds % 1 == 0
                ? String.valueOf((int) cooldownSeconds)
                : String.valueOf(cooldownSeconds);

        List<Component> lore = new ArrayList<>();
        lore.add(Component.empty());

        lore.add(Component.text(typeLabel(spell.getType()))
                .color(typeColor(spell.getType()))
                .decoration(TextDecoration.ITALIC, false));
        lore.add(Component.empty());

        lore.addAll(wrapText(spell.getDescription(), 30));
        lore.add(Component.empty());

        lore.add(Component.text("Cooldown : ").color(TextColor.color(180, 180, 180))
                .decoration(TextDecoration.ITALIC, false)
                .append(Component.text(cooldownLabel + "s")
                        .color(TextColor.color(255, 180, 50))));
        lore.add(Component.empty());

        if (!unlocked) {
            int cost = SpellRegistry.unlockLevels(spell);
            lore.add(Component.text("🔒 Non débloqué — " + cost + " niveaux")
                    .color(TextColor.color(255, 120, 120))
                    .decoration(TextDecoration.ITALIC, false));
            lore.add(Component.text("Cliquez pour l'apprendre")
                    .color(TextColor.color(100, 100, 100))
                    .decoration(TextDecoration.ITALIC, true));
        } else {
            lore.add(Component.text("Cliquez pour plus d'infos")
                    .color(TextColor.color(100, 100, 100))
                    .decoration(TextDecoration.ITALIC, true));
        }

        meta.lore(lore);
        item.setItemMeta(meta);
        return item;
    }

    private static List<Component> wrapText(String text, int maxChars) {
        List<Component> lines = new ArrayList<>();
        String[] words = text.split(" ");
        StringBuilder current = new StringBuilder();

        for (String word : words) {
            if (current.length() + word.length() + 1 > maxChars) {
                lines.add(Component.text(current.toString().trim())
                        .color(TextColor.color(200, 200, 200))
                        .decoration(TextDecoration.ITALIC, false));
                current = new StringBuilder();
            }
            current.append(word).append(" ");
        }
        if (!current.isEmpty()) {
            lines.add(Component.text(current.toString().trim())
                    .color(TextColor.color(200, 200, 200))
                    .decoration(TextDecoration.ITALIC, false));
        }
        return lines;
    }

    private static TextColor typeColor(Spell.Type type) {
        return switch (type) {
            case OFFENSIVE -> TextColor.color(255, 80,  80);
            case DEFENSIVE -> TextColor.color(80,  180, 255);
            case CONTROL   -> TextColor.color(180, 80,  255);
            case MOBILITY  -> TextColor.color(80,  255, 150);
            case SKYVENCE  -> TextColor.color(0,  255, 0);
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
        ItemStack item = SpellVisuals.menuIcon("invisible");
        ItemMeta meta = item.getItemMeta();
        meta.displayName(Component.empty());
        meta.setHideTooltip(true);
        item.setItemMeta(meta);
        return item;
    }
}