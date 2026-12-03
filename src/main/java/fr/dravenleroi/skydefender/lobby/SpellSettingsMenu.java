package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellParam;
import fr.dravenleroi.skydefender.game.spells.system.SpellRegistry;
import fr.dravenleroi.skydefender.game.spells.system.SpellVisuals;
import fr.dravenleroi.skydefender.game.spells.system.Tunable;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Player;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Pages « Sorts » du panneau de l'hôte, sur les fonds « spells » et « spell » de lobby_gui.json
 * (tools/resourcepack/lobby_menu.py : spells_page, spell_page).
 * Liste : 25 alvéoles (colonnes 2-6, rangs 0-4) ; clic = régler le sort, Maj + clic = l'autoriser / l'interdire.
 * Réglage d'un sort : icône en case 0 et nom au rang 0, puis quatre cartes comme celles des autres pages :
 * recharge (cases 9-21), coût (14-26), autorisé (27-39) et réglage propre au sort (32-44, sorts {@link Tunable} :
 * libellé écrit au rang 3, clic sur l'icône = réglage suivant). Maj + clic sur − / + : grand pas.
 * Les valeurs sont celles de config.yml (cooldowns, unlock-levels, disabled-spells, spell-settings).
 */
public class SpellSettingsMenu extends LobbyMenu {

    private static final int BACK_SLOT = 49;
    private static final int COLS = 5, ROWS = 5, FIRST_COL = 2;
    /** Carte « réglage propre » : icône en 32, libellé centré sur x = 142 au rang 3, [−] valeur [+] en 41-44. */
    private static final int PARAM_TOP = 32, PARAM_LABEL_CX = 142, PARAM_VALUE_CX = 133;
    private static final int MAX_COOLDOWN = 600, MAX_COST = 50;
    private static final TextColor WHITE = TextColor.color(0xF4F8FF);
    private static final TextColor GOLD = TextColor.color(0xFFF0A0);
    private static final TextColor YES = TextColor.color(0x7CF58A);
    private static final TextColor NO = TextColor.color(0xFF7A6A);
    private static final TextColor HINT = TextColor.color(0xA0A4B8);

    /** null : liste des sorts ; sinon réglages de ce sort. */
    private final Spell spell;

    /** Réglage propre affiché dans la carte, par hôte (indice dans {@link Tunable#params()}). */
    private static final Map<UUID, Integer> paramIndex = new HashMap<>();

    private SpellSettingsMenu(Spell spell) {
        this.spell = spell;
    }

    public static void openFor(Player p) {
        if (!p.isOp()) return;
        new SpellSettingsMenu(null).open(p);
        LobbyGui.sound(p, "ui.menu_select", 1f);
    }

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    private static int cooldownSeconds(Spell s) {
        return (int) Math.round(SpellRegistry.cooldownTicks(s) / 20.0);
    }

    private static void setEnabled(Spell s, boolean enabled) {
        List<String> disabled = new ArrayList<>(cfg().getStringList("disabled-spells"));
        disabled.remove(s.getId());
        if (!enabled) disabled.add(s.getId());
        cfg().set("disabled-spells", disabled);
    }

    private static int listSlot(int index) {
        return (index / COLS) * 9 + FIRST_COL + index % COLS;
    }

    private static List<SpellParam> params(Spell s) {
        return s instanceof Tunable t ? t.params() : List.of();
    }

    /** Réglage propre actuellement montré à ce joueur pour ce sort, ou null si le sort n'en a pas. */
    private static SpellParam shownParam(Player p, Spell s) {
        List<SpellParam> list = params(s);
        if (list.isEmpty()) return null;
        int i = Math.floorMod(paramIndex.getOrDefault(p.getUniqueId(), 0), list.size());
        return list.get(i);
    }

    private static Component state(Spell s) {
        return SpellRegistry.isEnabled(s)
                ? Component.text("Autorisé", YES)
                : Component.text("Interdit dans la partie", NO);
    }

    private static ItemStack named(ItemStack item, Component name, List<Component> lore) {
        ItemMeta meta = item.getItemMeta();
        meta.customName(LobbyGui.plain(name));
        meta.lore(lore.stream().map(LobbyGui::plain).toList());
        item.setItemMeta(meta);
        return item;
    }

    @Override
    protected Component title(Player p) {
        LobbyGui gui = LobbyGui.get();
        if (spell == null) return gui.title("spells").build();
        boolean enabled = SpellRegistry.isEnabled(spell);
        SpellParam param = shownParam(p, spell);
        return gui.title("spell")
                .centered(0, 96, spell.getName(), GOLD)
                .centered(2, 43, cooldownSeconds(spell) + " S", WHITE)
                .centered(2, 133, SpellRegistry.unlockLevels(spell) + " NIV.", WHITE)
                .centered(4, 43, enabled ? "OUI" : "NON", enabled ? YES : NO)
                .centered(3, PARAM_LABEL_CX, param == null ? "AUCUN" : param.label(), param == null ? HINT : GOLD)
                .centered(4, PARAM_VALUE_CX, param == null ? "-" : param.format(spell), param == null ? HINT : WHITE)
                .build();
    }

    @Override
    protected void fill(Player p, Inventory inv) {
        Component back = Component.text("← Retour", GOLD).decorate(TextDecoration.BOLD);

        if (spell == null) {
            List<Spell> spells = SpellRegistry.getAll();
            for (int i = 0; i < spells.size() && i < COLS * ROWS; i++) {
                Spell s = spells.get(i);
                inv.setItem(listSlot(i), named(SpellVisuals.spellIcon(s, SpellRegistry.isEnabled(s)),
                        Component.text(s.getName(), GOLD).decorate(TextDecoration.BOLD), List.of(
                                Component.text("Recharge : ", HINT).append(Component.text(cooldownSeconds(s) + " s", NamedTextColor.WHITE)),
                                Component.text("Coût : ", HINT).append(Component.text(SpellRegistry.unlockLevels(s) + " niveaux", NamedTextColor.WHITE)),
                                state(s),
                                Component.empty(),
                                Component.text("Clic : régler ce sort", HINT),
                                Component.text("Maj + clic : autoriser / interdire", HINT))));
            }
            inv.setItem(BACK_SLOT, LobbyGui.hidden(back, List.of(Component.text("Revenir au panneau principal.", HINT))));
            return;
        }

        boolean enabled = SpellRegistry.isEnabled(spell);
        inv.setItem(0, named(SpellVisuals.spellIcon(spell, enabled),
                Component.text(spell.getName(), GOLD).decorate(TextDecoration.BOLD),
                List.of(Component.text(spell.getDescription(), HINT))));

        card(inv, 9, Material.CLOCK, "Recharge", "Secondes entre deux lancers.", cooldownSeconds(spell) + " s");
        card(inv, 14, Material.EXPERIENCE_BOTTLE, "Coût d'apprentissage",
                "Niveaux d'expérience à dépenser (0 : connu de tous dès le départ).",
                SpellRegistry.unlockLevels(spell) + " niveaux");

        Component name = Component.text("Autorisé en partie", GOLD).decorate(TextDecoration.BOLD);
        List<Component> info = List.of(Component.text("Un sort interdit disparaît du livre et des baguettes.", HINT), state(spell));
        inv.setItem(27, LobbyGui.icon(enabled ? Material.LIME_DYE : Material.GRAY_DYE, name, info));
        for (int c = 1; c <= 3; c++) inv.setItem(27 + c, LobbyGui.hidden(name, info));
        inv.setItem(36, LobbyGui.hidden(Component.text("Interdire", NO), List.of()));
        inv.setItem(39, LobbyGui.hidden(Component.text("Autoriser", YES), List.of()));
        ItemStack toggle = LobbyGui.hidden(name, List.of(Component.text("Clique pour basculer", GOLD)));
        inv.setItem(37, toggle);
        inv.setItem(38, toggle);

        paramCard(p, inv);

        inv.setItem(BACK_SLOT, LobbyGui.hidden(back, List.of(Component.text("Revenir à la liste des sorts.", HINT))));
    }

    /** Carte de 4 × 2 cases dont la case en haut à gauche est {@code top} : icône + libellé, puis [−] valeur [+]. */
    private static void card(Inventory inv, int top, Material icon, String label, String description, String value) {
        Component name = Component.text(label, GOLD).decorate(TextDecoration.BOLD);
        List<Component> info = List.of(Component.text(description, HINT),
                Component.text("Valeur : ", HINT).append(Component.text(value, NamedTextColor.WHITE)));
        inv.setItem(top, LobbyGui.icon(icon, name, info));
        for (int c = 1; c <= 3; c++) inv.setItem(top + c, LobbyGui.hidden(name, info));
        int bottom = top + 9;
        inv.setItem(bottom, LobbyGui.hidden(Component.text("− 1", NO), List.of(Component.text("Maj + clic : − 5", HINT))));
        inv.setItem(bottom + 3, LobbyGui.hidden(Component.text("+ 1", YES), List.of(Component.text("Maj + clic : + 5", HINT))));
        ItemStack v = LobbyGui.hidden(name, List.of(
                Component.text("Valeur : ", HINT).append(Component.text(value, NamedTextColor.WHITE)),
                Component.text("Clic gauche : −  ·  clic droit : +", HINT)));
        inv.setItem(bottom + 1, v);
        inv.setItem(bottom + 2, v);
    }

    /** Carte du réglage propre au sort (cases 32-35 et 41-44). */
    private void paramCard(Player p, Inventory inv) {
        List<SpellParam> list = params(spell);
        SpellParam param = shownParam(p, spell);
        if (param == null) {
            Component none = Component.text("Aucun réglage propre", HINT);
            List<Component> info = List.of(Component.text("Ce sort n'a que sa recharge et son coût.", HINT));
            for (int c = 0; c <= 3; c++) {
                inv.setItem(PARAM_TOP + c, LobbyGui.hidden(none, info));
                inv.setItem(PARAM_TOP + 9 + c, LobbyGui.hidden(none, info));
            }
            return;
        }
        int index = list.indexOf(param);
        Component name = Component.text(param.name(), GOLD).decorate(TextDecoration.BOLD);
        List<Component> info = new ArrayList<>(List.of(Component.text(param.description(), HINT),
                Component.text("Valeur : ", HINT).append(Component.text(param.format(spell), NamedTextColor.WHITE))));
        if (list.size() > 1) {
            info.add(Component.text("Réglage " + (index + 1) + " sur " + list.size()
                    + " · clic sur l'icône : réglage suivant", HINT));
        }
        inv.setItem(PARAM_TOP, LobbyGui.icon(param.icon(), name, info));
        for (int c = 1; c <= 3; c++) inv.setItem(PARAM_TOP + c, LobbyGui.hidden(name, info));
        int bottom = PARAM_TOP + 9;
        inv.setItem(bottom, LobbyGui.hidden(Component.text("− " + param.formatStep(param.step()), NO),
                List.of(Component.text("Maj + clic : − " + param.formatStep(param.bigStep()), HINT))));
        inv.setItem(bottom + 3, LobbyGui.hidden(Component.text("+ " + param.formatStep(param.step()), YES),
                List.of(Component.text("Maj + clic : + " + param.formatStep(param.bigStep()), HINT))));
        ItemStack v = LobbyGui.hidden(name, List.of(
                Component.text("Valeur : ", HINT).append(Component.text(param.format(spell), NamedTextColor.WHITE)),
                Component.text("Clic gauche : −  ·  clic droit : +", HINT)));
        inv.setItem(bottom + 1, v);
        inv.setItem(bottom + 2, v);
    }

    /** Variation demandée par un clic sur la rangée [−] valeur [+] qui commence en {@code bottom}, ou 0. */
    private static int delta(InventoryClickEvent e, int bottom) {
        int dx = e.getSlot() - bottom;
        if (dx < 0 || dx > 3) return 0;
        int sign = dx == 0 ? -1 : dx == 3 ? 1 : e.isRightClick() ? 1 : -1;
        return sign * (e.isShiftClick() ? 5 : 1);
    }

    @Override
    public void click(Player p, InventoryClickEvent e) {
        if (!p.isOp()) {
            p.closeInventory();
            return;
        }
        int slot = e.getSlot();

        if (spell == null) {
            if (slot == BACK_SLOT) {
                SettingsMenu.openMain(p);
                return;
            }
            List<Spell> spells = SpellRegistry.getAll();
            for (int i = 0; i < spells.size() && i < COLS * ROWS; i++) {
                if (listSlot(i) != slot) continue;
                Spell s = spells.get(i);
                if (e.isShiftClick()) {
                    setEnabled(s, !SpellRegistry.isEnabled(s));
                    SkyDefender.inst.saveConfig();
                    LobbyGui.sound(p, "ui.menu_select", 1.2f);
                    open(p);
                } else {
                    LobbyGui.sound(p, "ui.menu_select", 1f);
                    paramIndex.remove(p.getUniqueId());
                    new SpellSettingsMenu(s).open(p);
                }
                return;
            }
            return;
        }

        if (slot == BACK_SLOT) {
            LobbyGui.sound(p, "ui.menu_select", 0.8f);
            new SpellSettingsMenu(null).open(p);
            return;
        }

        int cooldown = delta(e, 18), cost = delta(e, 23), paramDelta = delta(e, PARAM_TOP + 9);
        SpellParam param = shownParam(p, spell);
        if (param != null && slot >= PARAM_TOP && slot <= PARAM_TOP + 3) {
            // Icône ou libellé de la carte : réglage suivant
            if (params(spell).size() < 2) return;
            paramIndex.merge(p.getUniqueId(), 1, Integer::sum);
        } else if (param != null && paramDelta != 0)
            param.add(spell, Math.signum(paramDelta) * (e.isShiftClick() ? param.bigStep() : param.step()));
        else if (cooldown != 0)
            cfg().set("cooldowns." + spell.getId(), Math.max(0, Math.min(MAX_COOLDOWN, cooldownSeconds(spell) + cooldown)));
        else if (cost != 0)
            cfg().set("unlock-levels." + spell.getId(), Math.max(0, Math.min(MAX_COST, SpellRegistry.unlockLevels(spell) + cost)));
        else if (slot == 36)
            setEnabled(spell, false);
        else if (slot == 39)
            setEnabled(spell, true);
        else if (slot == 37 || slot == 38)
            setEnabled(spell, !SpellRegistry.isEnabled(spell));
        else
            return;

        SkyDefender.inst.saveConfig();
        LobbyGui.sound(p, "ui.menu_select", 1.2f);
        open(p);
    }
}
