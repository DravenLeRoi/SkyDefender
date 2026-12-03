package fr.dravenleroi.skydefender.sidebar;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.ShadowColor;
import net.kyori.adventure.text.format.Style;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.logging.Level;

/**
 * Police de la sidebar et des badges d'équipe (skydefender:sidebar, tools/resourcepack/sidebar.py),
 * reprise de PartyGames. Lit sidebar.json : glyphes nommés (texte + largeur exacte), avance de
 * chaque caractère de la police, largeurs de la police vanilla (alignement à droite).
 */
public final class SidebarFont {

    private static SidebarFont instance;
    private static boolean failed;

    private final Key font;
    private final int textWidth;
    private final int spaceNeg, spacePos, spaceCount;
    private final Map<String, String> glyphText = new HashMap<>();
    private final Map<String, Integer> glyphWidth = new HashMap<>();
    private final Map<String, TextColor> headers = new HashMap<>();
    private final Map<Integer, Integer> advances = new HashMap<>();
    private final Map<Integer, Integer> vanilla = new HashMap<>();
    private final int vanillaDefault, vanillaSpace;

    private SidebarFont(JsonObject root) {
        font = Key.key(root.get("font").getAsString());
        textWidth = root.get("textWidth").getAsInt();
        JsonObject spaces = root.getAsJsonObject("spaces");
        spaceNeg = spaces.get("negative").getAsInt();
        spacePos = spaces.get("positive").getAsInt();
        spaceCount = spaces.get("count").getAsInt();
        for (Map.Entry<String, JsonElement> e : root.getAsJsonObject("glyphs").entrySet()) {
            JsonObject g = e.getValue().getAsJsonObject();
            glyphText.put(e.getKey(), g.get("text").getAsString());
            glyphWidth.put(e.getKey(), g.get("width").getAsInt());
        }
        for (Map.Entry<String, JsonElement> e : root.getAsJsonObject("headers").entrySet()) {
            TextColor c = TextColor.fromHexString(e.getValue().getAsString());
            if (c != null) headers.put(e.getKey(), c);
        }
        for (Map.Entry<String, JsonElement> e : root.getAsJsonObject("advances").entrySet())
            advances.put(e.getKey().codePointAt(0), e.getValue().getAsInt());
        JsonObject v = root.getAsJsonObject("vanilla");
        vanillaDefault = v.get("default").getAsInt();
        vanillaSpace = v.get("space").getAsInt();
        for (Map.Entry<String, JsonElement> e : v.getAsJsonObject("widths").entrySet()) {
            int w = Integer.parseInt(e.getKey());
            e.getValue().getAsString().codePoints().forEach(cp -> vanilla.put(cp, w));
        }
    }

    /** Police chargée (null si sidebar.json est absent ou illisible : sidebar en texte simple). */
    public static synchronized SidebarFont get() {
        if (instance != null || failed) return instance;
        try (InputStream in = SkyDefender.inst.getResource("sidebar.json")) {
            if (in == null) throw new IllegalStateException("sidebar.json absent du jar");
            instance = new SidebarFont(JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject());
        } catch (Exception e) {
            failed = true;
            SkyDefender.inst.getLogger().log(Level.WARNING, "Police de la sidebar indisponible", e);
        }
        return instance;
    }

    public int textWidth() { return textWidth; }

    public int glyphWidth(String name) { return glyphWidth.getOrDefault(name, 0); }

    public TextColor header(String theme) { return headers.getOrDefault(theme, NamedTextColor.GOLD); }

    /** Glyphe nommé, blanc et sans ombre (le TAB et les pseudos ombrent le texte). */
    public Component glyph(String name) {
        String text = glyphText.get(name);
        if (text == null) return Component.empty();
        return Component.text(text, Style.style(NamedTextColor.WHITE).font(font)
                .decoration(TextDecoration.BOLD, false).decoration(TextDecoration.ITALIC, false)
                .shadowColor(ShadowColor.none()));
    }

    /** Espace de px pixels d'interface (négative pour reculer). */
    public Component space(int px) {
        if (px == 0) return Component.empty();
        StringBuilder sb = new StringBuilder();
        int base = px < 0 ? spaceNeg : spacePos;
        int v = Math.abs(px);
        int biggest = 1 << (spaceCount - 1);
        while (v >= 2 * biggest) {
            sb.appendCodePoint(base + spaceCount - 1);
            v -= biggest;
        }
        for (int k = 0; v != 0; k++, v >>= 1)
            if ((v & 1) != 0) sb.appendCodePoint(base + k);
        return Component.text(sb.toString(), Style.style().font(font).build());
    }

    /** Largeur d'un texte de la police vanilla. */
    public int textWidth(String text, boolean bold) {
        int w = 0;
        for (int i = 0; i < text.length(); ) {
            int cp = text.codePointAt(i);
            i += Character.charCount(cp);
            w += (cp == ' ' ? vanillaSpace : vanilla.getOrDefault(cp, vanillaDefault)) + (bold ? 1 : 0);
        }
        return w;
    }

    /** Texte raccourci (terminé par « . ») pour tenir dans maxWidth pixels. */
    public String fit(String text, int maxWidth, boolean bold) {
        if (textWidth(text, bold) <= maxWidth) return text;
        String t = text;
        while (!t.isEmpty() && textWidth(t + ".", bold) > maxWidth) t = t.substring(0, t.length() - 1);
        return t + ".";
    }

    /** Largeur d'un composant tel que le client la calculera (polices vanilla et sidebar). */
    public int width(Component component) {
        return width(component, false, false);
    }

    private int width(Component c, boolean parentBold, boolean parentSidebar) {
        TextDecoration.State b = c.style().decoration(TextDecoration.BOLD);
        boolean bold = b == TextDecoration.State.NOT_SET ? parentBold : b == TextDecoration.State.TRUE;
        Key f = c.style().font();
        boolean sidebar = f == null ? parentSidebar : f.equals(font);
        int w = 0;
        if (c instanceof TextComponent t) {
            String content = t.content();
            if (sidebar) {
                for (int i = 0; i < content.length(); ) {
                    int cp = content.codePointAt(i);
                    i += Character.charCount(cp);
                    w += advances.getOrDefault(cp, 0);
                }
            } else {
                w += textWidth(content, bold);
            }
        }
        for (Component child : c.children()) w += width(child, bold, sidebar);
        return w;
    }
}
