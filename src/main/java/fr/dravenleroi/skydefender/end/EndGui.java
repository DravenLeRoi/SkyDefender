package fr.dravenleroi.skydefender.end;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Dessin de l'écran de fin dans le titre d'un coffre (police skydefender:end du pack).
 * Toutes les chaînes et positions viennent de end_gui.json, écrit par tools/resourcepack/end_menu.py.
 */
public final class EndGui {

    private static final int TITLE_X = 8;
    private static EndGui instance;

    private final Key font;
    private final int spaceNeg, spacePos;
    private final Map<String, String> backgrounds = new HashMap<>();
    private final Map<String, String> announce = new HashMap<>();
    private final Map<String, List<String>> tags = new HashMap<>();
    private final List<Key> lineFonts = new ArrayList<>();
    private final Map<Character, Integer> advances = new HashMap<>();
    public final int nameX, nameMaxX, tagAdvance;
    public final int[] statCenters;

    private EndGui(JsonObject o) {
        font = Key.key(o.get("font").getAsString());
        spaceNeg = o.get("space_neg").getAsInt();
        spacePos = o.get("space_pos").getAsInt();
        o.getAsJsonObject("backgrounds").entrySet().forEach(e -> backgrounds.put(e.getKey(), e.getValue().getAsString()));
        o.getAsJsonObject("announce").entrySet().forEach(e -> announce.put(e.getKey(), e.getValue().getAsString()));
        o.getAsJsonObject("tags").entrySet().forEach(e -> {
            List<String> l = new ArrayList<>();
            e.getValue().getAsJsonArray().forEach(x -> l.add(x.getAsString()));
            tags.put(e.getKey(), l);
        });
        o.getAsJsonArray("line_fonts").forEach(x -> lineFonts.add(Key.key(x.getAsString())));
        o.getAsJsonObject("advances").entrySet().forEach(e -> advances.put(e.getKey().charAt(0), e.getValue().getAsInt()));
        nameX = o.get("name_x").getAsInt();
        nameMaxX = o.get("name_max_x").getAsInt();
        tagAdvance = o.get("tag_advance").getAsInt();
        JsonArray sc = o.getAsJsonArray("stat_centers");
        statCenters = new int[sc.size()];
        for (int i = 0; i < sc.size(); i++) statCenters[i] = sc.get(i).getAsInt();
    }

    public static EndGui get() {
        if (instance == null) {
            try (InputStream in = SkyDefender.inst.getResource("end_gui.json")) {
                if (in == null) throw new IllegalStateException("end_gui.json absent du plugin");
                instance = new EndGui(JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject());
            } catch (Exception e) {
                throw new IllegalStateException("Lecture de end_gui.json impossible", e);
            }
        }
        return instance;
    }

    public int lines() {
        return lineFonts.size();
    }

    // ── Briques ──────────────────────────────────────────────────────────────

    /** Déplacement du curseur de n px (espaces de la police end). */
    private String spaces(int n) {
        StringBuilder sb = new StringBuilder();
        int base = n < 0 ? spaceNeg : spacePos;
        n = Math.abs(n);
        for (int k = 0; n != 0; k++, n >>= 1)
            if ((n & 1) != 0) sb.append((char) (base + k));
        return sb.toString();
    }

    private TextComponent glyphs(String s) {
        return Component.text(s).font(font).color(NamedTextColor.WHITE);
    }

    /** Remplace les caractères absents de la police de texte. */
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

    /** Coupe le texte avec « … » pour qu'il tienne en maxWidth px. */
    public String fit(String s, int maxWidth) {
        s = clean(s);
        if (width(s) <= maxWidth) return s;
        while (!s.isEmpty() && width(s + "…") > maxWidth) s = s.substring(0, s.length() - 1);
        return s + "…";
    }

    /** Texte posé à x (écran du coffre) sur la ligne de joueur `line`, puis retour au début du titre. */
    public Component text(int line, int x, String s, TextColor color) {
        s = clean(s);
        int w = width(s) + 1;
        return Component.text()
                .append(glyphs(spaces(x - TITLE_X)))
                .append(Component.text(s).font(lineFonts.get(line)).color(color))
                .append(glyphs(spaces(-(x - TITLE_X) - w)))
                .build();
    }

    public Component centered(int line, int cx, String s, TextColor color) {
        return text(line, cx - (width(clean(s)) + 1) / 2, s, color);
    }

    /** Badge d'un titre honorifique sur la ligne `line`, posé à x. */
    public Component tag(String honor, int line, int x) {
        List<String> l = tags.get(honor);
        if (l == null || line >= l.size()) return Component.empty();
        return glyphs(spaces(x - TITLE_X) + l.get(line) + spaces(-1 - 8) + spaces(-(x - TITLE_X)));
    }

    /** Fond complet d'une page : camp affiché (att/def) × résultat (win/lose). */
    public Component background(String team, boolean win) {
        return glyphs(backgrounds.getOrDefault(team + "_" + (win ? "win" : "lose"), ""));
    }

    /** Bandeau VICTOIRE / DÉFAITE à afficher en titre plein écran. */
    public Component announce(String team, boolean win) {
        return glyphs(announce.getOrDefault(team + "_" + (win ? "win" : "lose"), ""));
    }
}
