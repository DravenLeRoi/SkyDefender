package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.game.GameManager;
import fr.dravenleroi.skydefender.game.Borders;
import fr.dravenleroi.skydefender.GameState;
import fr.dravenleroi.skydefender.InventorySystem;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Material;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Player;
import org.bukkit.event.inventory.ClickType;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.scheduler.BukkitTask;

import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import java.util.function.Consumer;
import java.util.function.DoubleConsumer;
import java.util.function.DoubleSupplier;
import java.util.function.Function;
import java.util.logging.Level;

/**
 * Panneau de l'hôte (opérateurs) : page principale (3 catégories, état des équipes, mode édition du lobby, Sorts,
 * Règles du jeu, lancer / annuler) et 7 pages de 6 réglages ({@link Page}) ; les sorts ont les leurs
 * ({@link SpellSettingsMenu}). Fonds : settings_main et un par page, dans lobby_gui.json ; cartes calées sur
 * lobby_menu.CARD_ORIGINS.
 * Carte de réglage (4 × 2 cases) : icône + libellé en haut, [−] valeur [+] en bas
 * (Maj + clic : grand pas), ou [✗] OUI/NON [✓], ou « MODIFIER » sur toute la rangée.
 */
public class SettingsMenu extends LobbyMenu {

    // ── Mise en page (lobby_menu.py) ─────────────────────────────────────────
    private static final int[][] CARD_ORIGINS = {{0, 0}, {5, 0}, {0, 2}, {5, 2}, {0, 4}, {5, 4}};
    private static final int BACK_SLOT = 49;
    /** Page principale, rangs 4-5 : carte « Sorts » (colonnes 0-1, icône en 36), bouton Lancer (2-6), carte « Jeu » (7-8, icône en 44). */
    private static final int SPELLS_ICON_SLOT = 36, RULES_ICON_SLOT = 44;
    private static final int LAUNCH_FIRST_COL = 2, LAUNCH_LAST_COL = 6;
    private static final int[] MAIN_CARD_COLS = {0, 3, 6};
    /** Page principale, rang 3 : ligne d'état (colonnes 0-7, texte centré sur STATUS_CX) et bouton « Éditer le lobby ». */
    private static final int LOBBY_EDIT_SLOT = 35, STATUS_CX = 77;
    private static final TextColor WHITE = TextColor.color(0xF4F8FF);
    private static final TextColor GOLD = TextColor.color(0xFFF0A0);
    private static final TextColor YES = TextColor.color(0x7CF58A);
    private static final TextColor NO = TextColor.color(0xFF7A6A);
    private static final TextColor HINT = TextColor.color(0xA0A4B8);

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    private static void save() {
        SkyDefender.inst.saveConfig();
    }

    // ── Réglages ─────────────────────────────────────────────────────────────

    enum Kind {NUMBER, TOGGLE, ACTION}

    /** Un réglage : lecture / écriture d'une valeur, bornes, pas, affichage. */
    record Setting(Kind kind, Material icon, String name, String description,
                   DoubleSupplier get, DoubleConsumer set, double min, double max, double step, double bigStep,
                   Function<Double, String> format, Consumer<Player> action) {

        static Setting number(Material icon, String name, String description, String path, double min, double max,
                              double step, double bigStep, Function<Double, String> format, boolean decimal) {
            return new Setting(Kind.NUMBER, icon, name, description,
                    () -> cfg().getDouble(path),
                    v -> cfg().set(path, decimal ? Math.round(v * 100) / 100.0 : (Object) (int) Math.round(v)),
                    min, max, step, bigStep, format, null);
        }

        static Setting toggle(Material icon, String name, String description, String path) {
            return new Setting(Kind.TOGGLE, icon, name, description,
                    () -> cfg().getBoolean(path) ? 1 : 0, v -> cfg().set(path, v > 0.5),
                    0, 1, 1, 1, v -> v > 0.5 ? "OUI" : "NON", null);
        }

        static Setting action(Material icon, String name, String description, Consumer<Player> action) {
            return new Setting(Kind.ACTION, icon, name, description, () -> 0, v -> {}, 0, 0, 0, 0, v -> "", action);
        }

        String text() {
            return format.apply(get.getAsDouble());
        }

        TextColor color() {
            if (kind == Kind.TOGGLE) return get.getAsDouble() > 0.5 ? YES : NO;
            return WHITE;
        }

        void add(double delta) {
            double v = Math.max(min, Math.min(max, get.getAsDouble() + delta));
            set.accept(v);
            save();
        }
    }

    private static String fr(double v) {
        return String.format(Locale.FRANCE, "%.2f", v);
    }

    private static String roman(double v) {
        int n = (int) Math.round(v);
        return n <= 0 ? "AUCUN" : new String[]{"I", "II", "III", "IV", "V"}[Math.min(n, 5) - 1];
    }

    public enum Page {
        TEAMS("settings_teams", "Équipes", Material.RED_BANNER),
        BORDER("settings_border", "Bordure", Material.IRON_BARS),
        HARVEST("settings_harvest", "Récolte", Material.IRON_PICKAXE),
        RULES("settings_rules", "Règles du jeu", Material.WRITABLE_BOOK),
        /** Fin de partie (prise du drapeau, deathmatch) : ouverte depuis la 5e carte des Règles du jeu. */
        ENDGAME("settings_endgame", "Fin de partie", Material.WITHER_SKELETON_SKULL),
        /** Reliques de la Mort : ouverte depuis la 6e carte des Règles du jeu (fond settings_relics). */
        RELICS("settings_relics", "Reliques de la Mort", Material.NETHER_STAR),
        /** Minerais (quantité, expérience, génération) : ouverte depuis la 3e carte de Récolte (fond settings_ores). */
        ORES("settings_ores", "Minerais", Material.DIAMOND_ORE);

        final String background;
        final String label;
        final Material icon;

        Page(String background, String label, Material icon) {
            this.background = background;
            this.label = label;
            this.icon = icon;
        }

        /** Les 6 cartes de la page, dans l'ordre de CARD_ORIGINS (null : carte décorative). */
        List<Setting> settings() {
            List<Setting> l = new ArrayList<>();
            switch (this) {
                case TEAMS -> {
                    l.add(Setting.number(Material.SHIELD, "Places en défense", "Nombre maximum de défenseurs.",
                            "def.max", 1, 10, 1, 5, v -> String.valueOf((int) Math.round(v)), false));
                    l.add(Setting.toggle(Material.IRON_SWORD, "Tirs alliés", "Les défenseurs peuvent se blesser entre eux.",
                            "def.pvp"));
                    l.add(Setting.number(Material.TOTEM_OF_UNDYING, "Vies des défenseurs",
                            "Nombre de vies de chaque défenseur (les attaquants n'en ont qu'une).",
                            "def.lives", 1, 10, 1, 2, v -> String.valueOf((int) Math.round(v)), false));
                    l.add(Setting.number(Material.GOLDEN_APPLE, "Santé des joueurs",
                            "Points de vie de tous les joueurs, attaquants et défenseurs (2 PV = 1 cœur).",
                            "def.health", 10, 60, 2, 10, v -> (int) Math.round(v) + " PV", false));
                    l.add(Setting.number(Material.CLOCK, "Délai de réapparition",
                            "Secondes d'attente (écran noir) avant qu'un défenseur réapparaisse.",
                            "def.respawn-delay", 0, 120, 5, 15, v -> (int) Math.round(v) + " S", false));
                    l.add(Setting.number(Material.SHIELD, "Protection à la réapparition",
                            "Secondes de Force 1 et de Résistance 2 d'un défenseur qui revient.",
                            "def.respawn-power", 0, 15, 1, 5,
                            v -> v < 0.5 ? "AUCUNE" : (int) Math.round(v) + " S", false));
                }
                case BORDER -> {
                    l.add(Setting.toggle(Material.BARRIER, "Bordure activée",
                            "OUI : la bordure se réduit pendant la partie. NON : elle reste fixe, au rayon de départ.",
                            "border.activated"));
                    l.add(Setting.number(Material.CLOCK, "Réduction à la minute", "Minute à laquelle la bordure se réduit.",
                            "border.time", 0, 120, 1, 10, v -> (int) Math.round(v) + " MIN", false));
                    l.add(Setting.number(Material.MAP, "Rayon de départ", "Rayon de la bordure au début (blocs).",
                            "border.max", 50, 5000, 10, 100, v -> String.valueOf((int) Math.round(v)), false));
                    l.add(Setting.number(Material.FILLED_MAP, "Rayon final",
                            "Rayon de la bordure après réduction (blocs). Le drapeau ne se pose pas au-delà.",
                            "border.min", 10, 5000, 10, 100, v -> String.valueOf((int) Math.round(v)), false));
                    l.add(Setting.number(Material.FEATHER, "Vitesse", "Vitesse de réduction (blocs par seconde).",
                            "border.speed", 0.05, 10, 0.05, 0.5, SettingsMenu::fr, true));
                    l.add(Setting.number(Material.REDSTONE, "Dégâts",
                            "Points de vie perdus par seconde et par bloc dans le brouillard, plus 1 PV par seconde (20 au plus).",
                            "border.damage", 0, 10, 0.05, 0.5, SettingsMenu::fr, true));
                }
                case HARVEST -> {
                    l.add(Setting.toggle(Material.IRON_AXE, "Arbres d'un coup",
                            "Casser une bûche abat tout l'arbre (s'accroupir : un seul bloc).", "harvest.timber"));
                    l.add(Setting.toggle(Material.FURNACE, "CutClean",
                            "Minerais déjà fondus et viandes déjà cuites.", "harvest.cutclean"));
                    l.add(Setting.action(Material.DIAMOND_ORE, "Minerais",
                            "Quantité, expérience, minerais spéciaux, et génération des minerais avant la partie.",
                            p -> {
                                LobbyGui.sound(p, "ui.menu_select", 1f);
                                new SettingsMenu(Page.ORES).open(p);
                            }));
                    l.add(Setting.number(Material.APPLE, "Pommes", "Chance qu'une feuille (cassée ou qui pourrit) donne une pomme.",
                            "harvest.apple-chance", 0, 1, 0.01, 0.05, v -> Math.round(v * 100) + " %", true));
                    l.add(Setting.number(Material.GOLDEN_PICKAXE, "Outils rapides",
                            "Efficacité ajoutée d'office à tous les outils (départ et fabriqués).",
                            "tools.efficiency", 0, 5, 1, 1, SettingsMenu::roman, false));
                    l.add(Setting.number(Material.ANVIL, "Outils solides",
                            "Solidité ajoutée d'office à tous les outils (départ et fabriqués).",
                            "tools.unbreaking", 0, 3, 1, 1, SettingsMenu::roman, false));
                }
                case RULES -> {
                    l.add(Setting.number(Material.DIAMOND_SWORD, "PvP à la minute", "Minute à laquelle le combat s'active.",
                            "pvp", 0, 120, 1, 10, v -> (int) Math.round(v) + " MIN", false));
                    l.add(Setting.number(Material.CLOCK, "Retour après déconnexion",
                            "Minutes laissées à un joueur déconnecté pour revenir.",
                            "disconnect-grace", 0, 30, 1, 5,
                            v -> v < 0.5 ? "AUCUN" : (int) Math.round(v) + " MIN", false));
                    l.add(Setting.action(Material.CHEST, "Kit de départ",
                            "Modifier l'inventaire donné à l'apparition des joueurs.", SettingsMenu::editKit));
                    // 4e carte : pas de cadre dessiné dans le fond ; cliquer l'icône (ou dessous) bascule le réglage
                    boolean shield = cfg().getBoolean("shield.enabled", true);
                    l.add(Setting.action(shield ? Material.HEART_OF_THE_SEA : Material.GRAY_DYE,
                            "Bouclier du château : " + (shield ? "OUI" : "NON"),
                            "Jusqu'au PvP, les attaquants ne peuvent pas entrer sur l'île.",
                            p -> {
                                cfg().set("shield.enabled", !cfg().getBoolean("shield.enabled", true));
                                save();
                                LobbyGui.sound(p, "ui.menu_select", 1f);
                                new SettingsMenu(Page.RULES).open(p);
                            }));
                    l.add(Setting.action(Material.WITHER_SKELETON_SKULL, "Fin de partie",
                            "Prise du drapeau et deathmatch (plus de vie bonus, drapeau révélé, dégâts sous l'île).",
                            p -> {
                                LobbyGui.sound(p, "ui.menu_select", 1f);
                                new SettingsMenu(Page.ENDGAME).open(p);
                            }));
                    l.add(Setting.action(Material.NETHER_STAR, "Reliques de la Mort",
                            "Baguette de Sureau, Pierre de Résurrection et Cape d'invisibilité : activation et réglages.",
                            p -> {
                                LobbyGui.sound(p, "ui.menu_select", 1f);
                                new SettingsMenu(Page.RELICS).open(p);
                            }));
                }
                case ENDGAME -> {
                    l.add(Setting.number(Material.LIGHT_BLUE_BANNER, "Prise du drapeau",
                            "Secondes qu'un attaquant doit tenir près du drapeau sans être touché.",
                            "flag.capture-seconds", 3, 60, 1, 5, v -> (int) Math.round(v) + " S", false));
                    l.add(Setting.toggle(Material.WITHER_SKELETON_SKULL, "Deathmatch",
                            "Plus de vie bonus, drapeau révélé, dégâts sous la hauteur minimale.", "deathmatch.enabled"));
                    l.add(Setting.number(Material.CLOCK, "Deathmatch à la minute",
                            "Minute à laquelle le deathmatch commence (annonces 10, 5, 3 et 1 min avant).",
                            "deathmatch.time", 5, 240, 1, 10, v -> (int) Math.round(v) + " MIN", false));
                    l.add(Setting.number(Material.LADDER, "Hauteur minimale",
                            "Sous cette couche, ou hors du rayon de l'île, on perd de la vie pendant le deathmatch.",
                            "deathmatch.min-y", -64, 320, 1, 10, v -> String.valueOf((int) Math.round(v)), false));
                    l.add(Setting.number(Material.MAGMA_CREAM, "Montée des dégâts",
                            "Secondes passées en dessous pour atteindre les dégâts maximum (1 cœur / 5 s au début).",
                            "deathmatch.ramp-seconds", 30, 600, 10, 60, v -> (int) Math.round(v) + " S", false));
                    l.add(Setting.number(Material.REDSTONE, "Dégâts maximum",
                            "Vie perdue toutes les 2 s une fois la montée finie, en % de la vie maximale.",
                            "deathmatch.max-damage", 5, 100, 5, 25, v -> (int) Math.round(v) + " %", false));
                }
                case RELICS -> {
                    l.add(Setting.toggle(Material.NETHER_STAR, "Reliques en jeu",
                            "Trois reliques cachées dans les coffres de trois structures à chaque partie.",
                            "relics.enabled"));
                    l.add(Setting.number(Material.STICK, "Sureau : recharge",
                            "Baguette de Sureau : les sorts se rechargent plus vite (en %).",
                            "relics.elder-wand.cooldown-reduction", 0, 90, 5, 20, v -> "-" + (int) Math.round(v) + " %", false));
                    l.add(Setting.number(Material.BLAZE_POWDER, "Sureau : dégâts",
                            "Baguette de Sureau : dégâts des sorts en plus (en %).",
                            "relics.elder-wand.damage-bonus", 0, 100, 5, 20, v -> "+" + (int) Math.round(v) + " %", false));
                    l.add(Setting.number(Material.CLOCK, "Ombres : durée",
                            "Pierre de Résurrection : secondes de combat d'une ombre (doublées pour le Maître de la Mort).",
                            "relics.resurrection-stone.shade-seconds", 5, 60, 1, 5, v -> (int) Math.round(v) + " S", false));
                    l.add(Setting.number(Material.SKELETON_SKULL, "Ombres : nombre",
                            "Pierre de Résurrection : ombres en même temps au service du porteur.",
                            "relics.resurrection-stone.max-shades", 1, 5, 1, 1, v -> String.valueOf((int) Math.round(v)), false));
                    l.add(Setting.number(Material.PHANTOM_MEMBRANE, "Cape : riposte",
                            "Cape d'invisibilité : secondes après l'avoir retirée avant de pouvoir frapper ou lancer un sort.",
                            "relics.invisibility-cloak.attack-delay", 0, 5, 0.5, 1,
                            v -> v < 0.25 ? "AUCUN" : (v == Math.rint(v) ? String.valueOf(v.intValue()) : fr(v)) + " S", true));
                }
                case ORES -> {
                    // 1re carte : le multiplicateur est dessiné en jauge (voir title) ; ×1 = Minecraft normal
                    l.add(Setting.number(Material.IRON_ORE, "Quantité de minerais",
                            "Multiplicateur : ×1 = autant que dans Minecraft normal, jusqu'à ×10. Les minerais spéciaux (Cheminette, Patronus, pierre philosophale) restent à ×1. Nouveau tirage à chaque génération.",
                            "ores.multiplier", 1, 10, 1, 1, v -> "×" + (int) Math.round(v), false));
                    l.add(Setting.number(Material.EXPERIENCE_BOTTLE, "Expérience des minerais",
                            "Expérience donnée en cassant les minerais (fonte automatique comprise), en % de la normale.",
                            "ores.xp-percent", 0, 500, 10, 50, v -> (int) Math.round(v) + " %", false));
                    l.add(Setting.number(Material.DIAMOND, "Minerais bonus",
                            "Multiplicateur des diamants, or, redstone et lapis.",
                            "harvest.loot-multiplier", 1, 5, 1, 1, v -> "×" + (int) Math.round(v), false));
                    l.add(Setting.number(Material.LIME_DYE, "Fragment de Cheminette",
                            "Points d'expérience donnés par un fragment absorbé (27 = du niveau 0 au niveau 3).",
                            "ores.floo-xp", 0, 200, 1, 9, v -> (int) Math.round(v) + " XP", false));
                    l.add(Setting.number(Material.GHAST_TEAR, "Patronus : durée",
                            "Secondes de protection d'un Patronus (Souvenir heureux = 8 Cristaux de Patronus).",
                            "ores.patronus.seconds", 5, 120, 5, 15, v -> (int) Math.round(v) + " S", false));
                    l.add(Setting.action(Material.GOLDEN_PICKAXE, "Générer les minerais",
                            "Pose les minerais sur la carte (nouveau tirage) ; état : "
                                    + fr.dravenleroi.skydefender.game.ores.OreGenerator.status() + ".",
                            p -> {
                                LobbyGui.sound(p, "ui.menu_confirm", 1f);
                                p.closeInventory();
                                fr.dravenleroi.skydefender.game.ores.OreGenerator.generate(p);
                            }));
                }
            }
            return l;
        }
    }

    // ── Menu ─────────────────────────────────────────────────────────────────

    /** null : page principale. */
    private final Page page;
    /** Le bouton du bas affiche « Annuler » (un autre hôte a pu lancer ou annuler depuis). */
    private boolean shownStarting;

    private SettingsMenu(Page page) {
        this.page = page;
    }

    public static void openMain(Player p) {
        if (!p.isOp()) return;
        new SettingsMenu(null).open(p);
        LobbyGui.sound(p, "ui.menu_open", 1f);
    }

    @Override
    protected Component title(Player p) {
        LobbyGui gui = LobbyGui.get();
        if (page == null) {
            FileConfiguration c = cfg();
            int max = c.getInt("def.max");
            String border = c.getBoolean("border.activated")
                    ? c.getInt("border.max") + " → " + c.getInt("border.min") : "FIXE, " + c.getInt("border.max");
            int spec = 0;
            for (Player ps : Bukkit.getOnlinePlayers())
                if (TeamIds.getTeamOf(ps.getUniqueId()).isEmpty()) spec++;
            shownStarting = SkyDefender.game().is(GameState.STARTING);
            return gui.title("settings_main")
                    .overlay(shownStarting ? "cancel" : "launch")
                    .centered(2, 34, GameManager.playtest() ? "DÉF. LIBRE" : max + " DÉF.", WHITE)
                    .centered(2, 88, border, WHITE)
                    .centered(2, 142, "BONUS ×" + c.getInt("harvest.loot-multiplier"), WHITE)
                    .centered(3, STATUS_CX, List.of(
                            Map.entry("ATT. " + TeamIds.ATTAQUANT.getSize(), TextColor.color(0xFF6B5A)),
                            Map.entry(" · ", GOLD),
                            Map.entry("DÉF. " + TeamIds.DEFENSEUR.getSize() + (GameManager.playtest() ? "" : "/" + max), TextColor.color(0x7FB8FF)),
                            Map.entry(" · ", GOLD),
                            Map.entry("SPEC. " + spec, TextColor.color(0xC3C5C8))))
                    .build();
        }
        LobbyGui.Title t = gui.title(page.background);
        List<Setting> settings = page.settings();
        for (int i = 0; i < settings.size(); i++) {
            Setting s = settings.get(i);
            if (s == null || s.kind() == Kind.ACTION) continue;
            int c0 = CARD_ORIGINS[i][0], r0 = CARD_ORIGINS[i][1];
            if (page == Page.ORES && i == 0) {
                // Jauge du multiplicateur (×1 à ×10) : barre de chargement du pack (calques ores_amount_0..10) dans le puits
                int n = Math.max(0, Math.min(10, (int) Math.round(s.get().getAsDouble())));
                t.overlay("ores_amount_" + n);
                continue;
            }
            t.centered(r0 + 1, c0 * 18 + 43, s.text(), s.color());
        }
        return t.build();
    }

    @Override
    protected void fill(Player p, Inventory inv) {
        if (page == null) {
            for (int k = 0; k < MAIN_CARD_COLS.length; k++) {
                Page pg = Page.values()[k];
                ItemStack it = LobbyGui.hidden(Component.text(pg.label, GOLD).decorate(TextDecoration.BOLD),
                        List.of(Component.text("Clique pour ouvrir les réglages.", HINT)));
                for (int r = 0; r < 3; r++)
                    for (int c = 0; c < 3; c++)
                        inv.setItem(9 * r + MAIN_CARD_COLS[k] + c, it);
            }
            boolean starting = SkyDefender.game().is(GameState.STARTING);
            ItemStack launch = LobbyGui.hidden(
                    starting ? Component.text("Annuler le lancement", NamedTextColor.RED).decorate(TextDecoration.BOLD)
                            : Component.text("Lancer la partie", NamedTextColor.GREEN).decorate(TextDecoration.BOLD),
                    List.of(Component.text(starting ? "Arrête le compte à rebours." : "Démarre le compte à rebours.", HINT)));
            for (int c = LAUNCH_FIRST_COL; c <= LAUNCH_LAST_COL; c++) {
                inv.setItem(36 + c, launch);
                inv.setItem(45 + c, launch);
            }
            // Cartes latérales : une icône dans l'alvéole, des objets invisibles (infobulle) sur le reste de la carte
            Component spells = Component.text("Sorts", GOLD).decorate(TextDecoration.BOLD);
            List<Component> spellsInfo = List.of(Component.text("Recharge, coût, activation et réglages propres de chaque sort.", HINT));
            inv.setItem(SPELLS_ICON_SLOT, LobbyGui.icon(Material.ENCHANTED_BOOK, spells, spellsInfo));
            for (int slot : new int[]{37, 45, 46}) inv.setItem(slot, LobbyGui.hidden(spells, spellsInfo));
            Component rules = Component.text("Règles du jeu", GOLD).decorate(TextDecoration.BOLD);
            List<Component> rulesInfo = List.of(Component.text(
                    "PvP, déconnexions, kit de départ, bouclier du château, fin de partie, Reliques de la Mort.", HINT));
            inv.setItem(RULES_ICON_SLOT, LobbyGui.icon(Material.WRITABLE_BOOK, rules, rulesInfo));
            for (int slot : new int[]{43, 52, 53}) inv.setItem(slot, LobbyGui.hidden(rules, rulesInfo));
            inv.setItem(LOBBY_EDIT_SLOT, LobbyGui.icon(Material.BRUSH,
                    Component.text("Éditer le lobby", GOLD).decorate(TextDecoration.BOLD),
                    List.of(Component.text("Passer en créatif pour modifier la carte ;", HINT),
                            Component.text("elle est enregistrée en quittant le mode.", HINT))));
            return;
        }
        List<Setting> settings = page.settings();
        for (int i = 0; i < settings.size(); i++) {
            Setting s = settings.get(i);
            if (s == null) continue;
            int c0 = CARD_ORIGINS[i][0], r0 = CARD_ORIGINS[i][1];
            int top = 9 * r0 + c0, bottom = top + 9;
            List<Component> info = new ArrayList<>();
            info.add(Component.text(s.description(), HINT));
            if (s.kind() != Kind.ACTION)
                info.add(Component.text("Valeur : ", HINT).append(Component.text(s.text(), s.color())));
            Component name = Component.text(s.name(), GOLD).decorate(TextDecoration.BOLD);
            inv.setItem(top, LobbyGui.icon(s.icon(), name, info));
            for (int c = 1; c <= 3; c++) inv.setItem(top + c, LobbyGui.hidden(name, info));
            switch (s.kind()) {
                case ACTION -> {
                    ItemStack it = LobbyGui.hidden(name, List.of(Component.text("▶ Clique pour modifier", GOLD)));
                    for (int c = 0; c <= 3; c++) inv.setItem(bottom + c, it);
                }
                case TOGGLE -> {
                    inv.setItem(bottom, LobbyGui.hidden(Component.text("Désactiver", NO), List.of()));
                    inv.setItem(bottom + 3, LobbyGui.hidden(Component.text("Activer", YES), List.of()));
                    ItemStack v = LobbyGui.hidden(name, List.of(Component.text("Clique pour basculer", GOLD)));
                    inv.setItem(bottom + 1, v);
                    inv.setItem(bottom + 2, v);
                }
                case NUMBER -> {
                    inv.setItem(bottom, LobbyGui.hidden(Component.text("− " + step(s, s.step()), NO),
                            List.of(Component.text("Maj + clic : − " + step(s, s.bigStep()), HINT))));
                    inv.setItem(bottom + 3, LobbyGui.hidden(Component.text("+ " + step(s, s.step()), YES),
                            List.of(Component.text("Maj + clic : + " + step(s, s.bigStep()), HINT))));
                    ItemStack v = LobbyGui.hidden(name, List.of(
                            Component.text("Valeur : ", HINT).append(Component.text(s.text(), WHITE)),
                            Component.text("Clic gauche : −  ·  clic droit : +", HINT)));
                    inv.setItem(bottom + 1, v);
                    inv.setItem(bottom + 2, v);
                }
            }
        }
        inv.setItem(BACK_SLOT, LobbyGui.hidden(Component.text("← Retour", GOLD).decorate(TextDecoration.BOLD),
                List.of(Component.text("Revenir au panneau principal.", HINT))));
    }

    private static String step(Setting s, double v) {
        return v == Math.rint(v) ? String.valueOf((long) v) : fr(v);
    }

    @Override
    public void click(Player p, InventoryClickEvent e) {
        if (!p.isOp()) {
            p.closeInventory();
            return;
        }
        int slot = e.getSlot();
        int col = slot % 9, row = slot / 9;
        if (page == null) {
            if (slot == LOBBY_EDIT_SLOT) {
                EditMode.enter(p);
                return;
            }
            if (row >= 4 && col < LAUNCH_FIRST_COL) {
                SpellSettingsMenu.openFor(p);
                return;
            }
            if (row >= 4 && col > LAUNCH_LAST_COL) {
                LobbyGui.sound(p, "ui.menu_select", 1f);
                new SettingsMenu(Page.RULES).open(p);
                return;
            }
            if (row <= 2) {
                Page pg = Page.values()[col / 3];
                LobbyGui.sound(p, "ui.menu_select", 1f);
                new SettingsMenu(pg).open(p);
            } else if (row >= 4) {
                // Le bouton affiché n'est plus le bon : un autre hôte vient de lancer, ou d'annuler
                if (shownStarting != SkyDefender.game().is(GameState.STARTING)) {
                    open(p);
                    return;
                }
                if (SkyDefender.game().is(GameState.WAITING)) {
                    String blocker = SkyDefender.game().startCountdown();
                    if (blocker != null) {
                        fr.dravenleroi.skydefender.Msg.error(p, blocker);
                        LobbyGui.sound(p, "ui.denied", 1f);
                        p.closeInventory();
                        return;
                    }
                    if (TeamIds.DEFENSEUR.getOnlinePlayers().isEmpty())
                        fr.dravenleroi.skydefender.Msg.warn(p, "Aucun défenseur : les attaquants pourront prendre "
                                + "le drapeau dès l'activation du PvP.");
                    LobbyGui.sound(p, "ui.menu_confirm", 1f);
                } else if (SkyDefender.game().is(GameState.STARTING)) {
                    SkyDefender.game().cancelCountdown();
                }
                p.closeInventory();
            }
            return;
        }
        if (slot == BACK_SLOT) {
            LobbyGui.sound(p, "ui.menu_select", 0.8f);
            new SettingsMenu(page == Page.RELICS || page == Page.ENDGAME ? Page.RULES
                    : page == Page.ORES ? Page.HARVEST : null).open(p);
            return;
        }
        List<Setting> settings = page.settings();
        for (int i = 0; i < settings.size(); i++) {
            int c0 = CARD_ORIGINS[i][0], r0 = CARD_ORIGINS[i][1];
            if (col < c0 || col > c0 + 3 || row < r0 || row > r0 + 1) continue;
            Setting s = settings.get(i);
            // Rangée de l'icône : elle ne répond que sur une carte à un seul bouton
            if (s == null || row == r0 && s.kind() != Kind.ACTION) return;
            int dx = col - c0;
            boolean shift = e.getClick() == ClickType.SHIFT_LEFT || e.getClick() == ClickType.SHIFT_RIGHT;
            switch (s.kind()) {
                case ACTION -> {
                    s.action().accept(p);
                    return;
                }
                case TOGGLE -> {
                    double v = dx == 0 ? 0 : dx == 3 ? 1 : 1 - s.get().getAsDouble();
                    s.set().accept(v);
                    save();
                }
                case NUMBER -> {
                    double d = shift ? s.bigStep() : s.step();
                    int sign;
                    if (dx == 0) sign = -1;
                    else if (dx == 3) sign = 1;
                    else sign = e.isRightClick() ? 1 : -1;
                    s.add(sign * d);
                }
            }
            LobbyGui.sound(p, "ui.menu_select", 1.2f);
            open(p);
            return;
        }
    }

    // ── Kit de départ (repris de l'ancien Options) ───────────────────────────

    /** Un hôte qui modifie le kit : sa tâche, et le mode de jeu à lui rendre. */
    private static final class KitEdit {
        BukkitTask task;
        GameMode before;
        /** Enregistrement raté : il faut se relever, puis s'accroupir de nouveau, pour réessayer. */
        boolean failed;
    }

    private static final Map<UUID, KitEdit> kitEdits = new HashMap<>();

    private static void editKit(Player p) {
        if (!SkyDefender.game().is(GameState.WAITING) || kitEdits.containsKey(p.getUniqueId())) return;
        KitEdit edit = new KitEdit();
        edit.before = p.getGameMode();
        p.setGameMode(GameMode.CREATIVE);
        p.closeInventory();
        try {
            SkyDefender.invSystem.giveInventory(p);
        } catch (Exception ex) {
            SkyDefender.inst.getLogger().log(Level.WARNING, "Kit de départ illisible", ex);
            p.getInventory().clear();
            fr.dravenleroi.skydefender.Msg.warn(p, "Le kit enregistré est illisible : vous partez d'un kit vide.");
        }
        kitEdits.put(p.getUniqueId(), edit);
        edit.task = Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, () -> tickKit(p, edit), 1, 5);
    }

    /** Enregistre le kit quand l'hôte s'accroupit. Dès qu'il n'est plus au lobby pour ça, l'édition s'arrête sans enregistrer. */
    private static void tickKit(Player p, KitEdit edit) {
        if (!p.isConnected() || !p.isOp() || !SkyDefender.game().is(GameState.WAITING) || Training.isIn(p)
                || EditMode.isEditing(p) || p.getGameMode() != GameMode.CREATIVE) {
            stopKit(p, edit);
            return;
        }
        p.sendActionBar(Component.text("Accroupis-toi pour sauvegarder l'inventaire").color(TextColor.color(0, 152, 255)));
        if (!p.isSneaking()) {
            edit.failed = false;
            return;
        }
        if (edit.failed) return;
        try {
            SkyDefender.invSystem.saveInventory(p);
        } catch (IOException | RuntimeException ex) {
            edit.failed = true;
            SkyDefender.inst.getLogger().log(Level.SEVERE, "Kit de départ non enregistré", ex);
            fr.dravenleroi.skydefender.Msg.error(p, "Le kit n'a pas pu être enregistré (voir la console du serveur).");
            return;
        }
        stopKit(p, edit);
        p.sendActionBar(Component.text("Inventaire sauvegardé !").color(TextColor.color(206, 255, 174)));
        new SettingsMenu(Page.RULES).open(p);
    }

    /** L'hôte ne modifie plus le kit : s'il est encore au lobby, il retrouve son mode de jeu et les objets du lobby. */
    private static void stopKit(Player p, KitEdit edit) {
        edit.task.cancel();
        kitEdits.remove(p.getUniqueId());
        if (!p.isConnected() || !SkyDefender.game().is(GameState.WAITING) || Training.isIn(p) || EditMode.isEditing(p)) return;
        p.setItemOnCursor(null);
        p.closeInventory();
        p.getInventory().clear();
        if (p.getGameMode() == GameMode.CREATIVE) p.setGameMode(p.isOp() ? edit.before : GameMode.SURVIVAL);
        LobbyItems.give(p);
    }

    /** Une partie se lance : les kits en cours de modification sont abandonnés, sans rien enregistrer. */
    public static void cancelKitEdits() {
        for (Map.Entry<UUID, KitEdit> e : new ArrayList<>(kitEdits.entrySet())) {
            Player p = Bukkit.getPlayer(e.getKey());
            if (p == null) {
                e.getValue().task.cancel();
                kitEdits.remove(e.getKey());
                continue;
            }
            stopKit(p, e.getValue());
            fr.dravenleroi.skydefender.Msg.warn(p, "Une partie se lance : vos changements du kit ne sont pas enregistrés.");
        }
    }
}
