package fr.dravenleroi.skydefender.lobby;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.sound.Sound;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.ShadowColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Habillage des menus du lobby par le pack (tools/resourcepack/lobby_menu.py) : fonds dessinés
 * dans le titre du coffre (police skydefender:lobby), calques, et valeurs écrites en direct dans
 * les polices skydefender:lobby_row0..6. Tout vient de lobby_gui.json (embarqué dans le jar).
 */
public final class LobbyGui {

    private static final int TITLE_X = 8;
    private static LobbyGui instance;

    private final Key font;
    private final int spaceNeg, spacePos;
    private final Map<String, String> menus = new HashMap<>();
    private final Map<String, String> overlays = new HashMap<>();
    private final Map<Integer, Key> rowFonts = new HashMap<>();
    private final Map<Character, Integer> advances = new HashMap<>();

    private LobbyGui(JsonObject o) {
        font = Key.key(o.get("font").getAsString());
        spaceNeg = o.get("space_neg").getAsInt();
        spacePos = o.get("space_pos").getAsInt();
        o.getAsJsonObject("menus").entrySet().forEach(e -> menus.put(e.getKey(), e.getValue().getAsString()));
        o.getAsJsonObject("overlays").entrySet().forEach(e -> overlays.put(e.getKey(), e.getValue().getAsString()));
        JsonObject text = o.getAsJsonObject("text");
        text.getAsJsonObject("fonts").entrySet().forEach(e ->
                rowFonts.put(Integer.parseInt(e.getKey()), Key.key(e.getValue().getAsString())));
        text.getAsJsonObject("advances").entrySet().forEach(e ->
                advances.put(e.getKey().charAt(0), e.getValue().getAsInt()));
    }

    public static LobbyGui get() {
        if (instance == null) {
            try (InputStream in = SkyDefender.inst.getResource("lobby_gui.json")) {
                if (in == null) throw new IllegalStateException("lobby_gui.json absent du plugin");
                instance = new LobbyGui(JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject());
            } catch (Exception e) {
                throw new IllegalStateException("Lecture de lobby_gui.json impossible", e);
            }
        }
        return instance;
    }

    // ── Titre ────────────────────────────────────────────────────────────────

    /** Constructeur de titre : fond, calques, puis textes ; chaque morceau ramène le curseur au début. */
    public Title title(String menu) {
        return new Title(menu);
    }

    public final class Title {
        private final List<Component> parts = new ArrayList<>();

        private Title(String menu) {
            parts.add(glyphs(menus.getOrDefault(menu, "")));
        }

        public Title overlay(String name) {
            if (name != null) parts.add(glyphs(overlays.getOrDefault(name, "")));
            return this;
        }

        /** Texte centré sur cx (pixels d'écran du coffre) dans le rang de texte `row`. */
        public Title centered(int row, int cx, String s, TextColor color) {
            s = clean(s);
            return at(row, cx - (width(s) + 1) / 2, s, color);
        }

        /** Plusieurs morceaux de couleurs différentes, centrés ensemble sur cx. */
        public Title centered(int row, int cx, List<Map.Entry<String, TextColor>> pieces) {
            int total = 0;
            for (Map.Entry<String, TextColor> piece : pieces) total += width(clean(piece.getKey())) + 1;
            int x = cx - total / 2;
            for (Map.Entry<String, TextColor> piece : pieces) {
                String s = clean(piece.getKey());
                at(row, x, s, piece.getValue());
                x += width(s) + 1;
            }
            return this;
        }

        private Title at(int row, int x, String s, TextColor color) {
            Key f = rowFonts.get(row);
            if (f == null || s.isEmpty()) return this;
            int w = width(s) + 1;
            parts.add(Component.text()
                    .append(glyphs(spaces(x - TITLE_X)))
                    .append(Component.text(s).font(f).color(color))
                    .append(glyphs(spaces(-(x - TITLE_X) - w)))
                    .build());
            return this;
        }

        public Component build() {
            return Component.text().append(parts)
                    .decoration(TextDecoration.ITALIC, false)
                    .decoration(TextDecoration.BOLD, false)
                    .build();
        }
    }

    // ── Briques ──────────────────────────────────────────────────────────────

    private String spaces(int n) {
        StringBuilder sb = new StringBuilder();
        int base = n < 0 ? spaceNeg : spacePos;
        n = Math.abs(n);
        for (int k = 0; n != 0; k++, n >>= 1)
            if ((n & 1) != 0) sb.append((char) (base + k));
        return sb.toString();
    }

    private TextComponent glyphs(String s) {
        return Component.text(s).font(font).color(NamedTextColor.WHITE).shadowColor(ShadowColor.none());
    }

    /** Remplace les caractères absents de la police des valeurs. */
    public String clean(String s) {
        StringBuilder sb = new StringBuilder();
        for (char c : s.toCharArray()) sb.append(advances.containsKey(c) ? c : '?');
        return sb.toString();
    }

    public int width(String s) {
        int w = 0;
        for (char c : s.toCharArray()) w += advances.getOrDefault(c, 6);
        return Math.max(0, w - 1);
    }

    // ── Objets ───────────────────────────────────────────────────────────────

    public static final NamespacedKey INVISIBLE = new NamespacedKey("skydefender", "menu/invisible");

    /** Objet invisible qui porte une infobulle (posé sur les zones peintes du fond). */
    public static ItemStack hidden(Component name, List<Component> lore) {
        ItemStack it = new ItemStack(Material.PAPER);
        ItemMeta im = it.getItemMeta();
        im.setItemModel(INVISIBLE);
        im.customName(plain(name));
        im.lore(lore.stream().map(LobbyGui::plain).toList());
        it.setItemMeta(im);
        return it;
    }

    /** Objet vanilla avec nom et infobulle (icônes des cartes de réglages). */
    public static ItemStack icon(Material mat, Component name, List<Component> lore) {
        ItemStack it = new ItemStack(mat);
        ItemMeta im = it.getItemMeta();
        im.customName(plain(name));
        im.lore(lore.stream().map(LobbyGui::plain).toList());
        im.addItemFlags(org.bukkit.inventory.ItemFlag.values());
        it.setItemMeta(im);
        return it;
    }

    public static Component plain(Component c) {
        return c.decoration(TextDecoration.ITALIC, false);
    }

    public static void sound(Player p, String id, float pitch) {
        p.playSound(Sound.sound(Key.key("skydefender", id), Sound.Source.MASTER, 0.7f, pitch), Sound.Emitter.self());
    }
}
