package fr.dravenleroi.skydefender.game.spells.system;

import net.kyori.adventure.key.Key;
import net.kyori.adventure.sound.Sound;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.components.CustomModelDataComponent;

import java.util.List;
import java.util.Map;

/**
 * Ressources du pack liées aux sorts (voir resourcepack/CONTRAT.md) : icônes {@code item_model},
 * caractères de la police HUD, icônes des menus et sons d'interface.
 */
public final class SpellVisuals {

    private SpellVisuals() {}

    public static final String NAMESPACE = "skydefender";

    /** Police de la barre d'action (icônes de sorts, jauges, espaces). */
    public static final Key HUD_FONT = Key.key(NAMESPACE, "hud");
    /** Police des noms de sorts écrits au-dessus des jauges (majuscules, décalée vers le haut). */
    public static final Key HUD_LABEL_FONT = Key.key(NAMESPACE, "hud_label");
    /** Police des fonds de menus (dans le titre du coffre). */
    public static final Key GUI_FONT = Key.key(NAMESPACE, "gui");

    /**
     * Identifiant de l'icône de chaque sort (clé = {@link Spell#getId()}), dans l'ordre du §2 du contrat :
     * le rang sert aussi à trouver la mini-icône de la police HUD (U+E100 + rang pour les 15 premiers,
     * U+E130 + (rang − 15) ensuite : U+E10F est la case vide).
     */
    private static final List<Map.Entry<String, String>> ICONS = List.of(
            Map.entry("accio", "accio"),
            Map.entry("apparition", "apparition"),
            Map.entry("avadakedavra", "avada_kedavra"),
            Map.entry("episkey", "episkey"),
            Map.entry("fireball", "boule_du_phenix"),
            Map.entry("freeze", "imobulus"),
            Map.entry("fulgurchaine", "fulgur"),
            Map.entry("lumos", "lumos"),
            Map.entry("portals", "umbra_porta"),
            Map.entry("protegomaxima", "protego_maxima"),
            Map.entry("skyvence", "skyvence"),
            Map.entry("speed", "celeritas"),
            Map.entry("switch", "switch"),
            Map.entry("teleport", "portus_instantum"),
            Map.entry("ventus", "ventus"),
            Map.entry("expelliarmus", "expelliarmus"),
            Map.entry("stupefix", "stupefix"),
            Map.entry("protego", "protego"),
            Map.entry("reparo", "reparo"),
            Map.entry("bombarda", "bombarda")
    );

    private static int rank(Spell spell) {
        for (int i = 0; i < ICONS.size(); i++)
            if (ICONS.get(i).getKey().equals(spell.getId())) return i;
        return -1;
    }

    /** Identifiant d'icône du sort (« boule_du_phenix »…), ou l'id du sort s'il n'est pas dans le contrat. */
    public static String iconId(Spell spell) {
        int rank = rank(spell);
        return rank < 0 ? spell.getId() : ICONS.get(rank).getValue();
    }

    /** Nom affiché du sort qui porte cette icône (« boule_du_phenix » → « Boule du Phénix »). */
    public static String nameOfIcon(String iconId) {
        for (Spell spell : SpellRegistry.getAll())
            if (iconId(spell).equals(iconId)) return spell.getName();
        return iconId;
    }

    // ── Objets ───────────────────────────────────────────────────────────────

    /** Objet portant un modèle du pack ({@code skydefender:<path>}). */
    public static ItemStack modelItem(String path) {
        ItemStack item = new ItemStack(Material.PAPER);
        ItemMeta meta = item.getItemMeta();
        meta.setItemModel(new NamespacedKey(NAMESPACE, path));
        item.setItemMeta(meta);
        return item;
    }

    /** Icône d'un sort : normale, ou grisée avec un cadenas si le sort n'est pas débloqué. */
    public static ItemStack spellIcon(Spell spell, boolean unlocked) {
        return modelItem("spell/" + iconId(spell) + (unlocked ? "" : "_locked"));
    }

    /**
     * Icône d'un sort pour le menu radial : dans une ItemDisplay, le pack l'entoure d'un cadre 3D,
     * qui devient doré quand {@code highlighted} est vrai (premier drapeau de custom_model_data).
     */
    public static ItemStack radialIcon(Spell spell, boolean highlighted) {
        ItemStack item = spellIcon(spell, true);
        ItemMeta meta = item.getItemMeta();
        CustomModelDataComponent cmd = meta.getCustomModelDataComponent();
        cmd.setFlags(List.of(highlighted));
        meta.setCustomModelDataComponent(cmd);
        item.setItemMeta(meta);
        return item;
    }

    /** Icône de menu ({@code skydefender:menu/<id>} : spellbook, empty, back, xp_cost, unlock…). */
    public static ItemStack menuIcon(String id) {
        return modelItem("menu/" + id);
    }

    // ── Police HUD ───────────────────────────────────────────────────────────

    /** Mini-icône du sort dans la police HUD (16 px de haut), ou null si le pack ne l'a pas. */
    public static String hudIcon(Spell spell) {
        int rank = rank(spell);
        if (rank < 0) return null;
        return String.valueOf((char) (rank < 15 ? 0xE100 + rank : 0xE130 + rank - 15));
    }

    /** Jauge de recharge (42×8 px) : {@code filled} crans sur 10, ou la jauge dorée si le sort est prêt. */
    public static String hudGauge(int filled, boolean ready) {
        if (ready) return "\uE12B";
        return String.valueOf((char) (0xE120 + Math.max(0, Math.min(10, filled))));
    }

    /** Case vide du deck : médaillon éteint marqué d'un « ? ». */
    public static final String HUD_EMPTY_ICON = "\uE10F";

    /** Nom court du sort pour la barre (lettres de la police hud_label : A-Z, É, È, !, ', espace). */
    public static String hudLabel(Spell spell) {
        return switch (spell.getId()) {
            case "avadakedavra" -> "AVADA";
            case "fireball" -> "PHÉNIX";
            case "freeze" -> "IMOBULUS";
            case "fulgurchaine" -> "FULGUR";
            case "portals" -> "UMBRA";
            case "protegomaxima" -> "P. MAXIMA";
            case "stupefix" -> "STUPÉFIX";
            case "skyvence" -> "SKYVENCE";
            case "speed" -> "CELERITAS";
            case "teleport" -> "PORTUS";
            default -> spell.getName().toUpperCase(java.util.Locale.ROOT);
        };
    }

    /** Largeur en pixels d'un texte de la police hud_label (avance de chaque caractère comprise). */
    public static int hudLabelWidth(String text) {
        int width = 0;
        for (char c : text.toCharArray()) {
            width += switch (c) {
                case ' ' -> 3;
                case 'I' -> 4;
                case '!', '\'', '.' -> 2;
                default -> 6;
            };
        }
        return width;
    }

    /** Déplacement horizontal de {@code px} pixels (négatif : vers la gauche), en espaces de la police HUD. */
    public static String hudShift(int px) {
        if (px >= 0) return hudSpace(px);
        StringBuilder sb = new StringBuilder();
        int left = -px;
        int[] sizes = {128, 64, 32, 16, 8, 4, 3, 2, 1};
        char[] chars = {'\uF880', '\uF840', '\uF820', '\uF810', '\uF808', '\uF804', '\uF803', '\uF802', '\uF801'};
        for (int i = 0; i < sizes.length; i++) {
            while (left >= sizes[i]) {
                sb.append(chars[i]);
                left -= sizes[i];
            }
        }
        return sb.toString();
    }

    /** Espace positif de {@code px} pixels (somme des espaces +1/+2/+4/+8/+16 de la police HUD). */
    public static String hudSpace(int px) {
        StringBuilder sb = new StringBuilder();
        int[] sizes = {16, 8, 4, 2, 1};
        char[] chars = {'\uF830', '\uF828', '\uF824', '\uF822', '\uF821'};
        for (int i = 0; i < sizes.length; i++) {
            while (px >= sizes[i]) {
                sb.append(chars[i]);
                px -= sizes[i];
            }
        }
        return sb.toString();
    }

    // ── Sons ─────────────────────────────────────────────────────────────────

    /** Joue un son du pack au joueur seul (ui.spell_ready, ui.menu_open…). */
    public static void playUi(Player player, String event, float volume, float pitch) {
        player.playSound(Sound.sound(Key.key(NAMESPACE, event), Sound.Source.PLAYER, volume, pitch),
                Sound.Emitter.self());
    }

    public static void playUi(Player player, String event) {
        playUi(player, event, 1f, 1f);
    }
}
