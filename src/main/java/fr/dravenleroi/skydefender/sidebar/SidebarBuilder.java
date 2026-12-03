package fr.dravenleroi.skydefender.sidebar;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * Sidebar « parchemin du Maraudeur » : le logo SkyDefender d'origine au-dessus d'un rouleau de bois,
 * puis une feuille de parchemin découpée en tranches d'une ligne (police skydefender:sidebar,
 * tools/resourcepack/sidebar.py). Chaque ligne commence par sa tranche (slice.row.i, la i-ème de la
 * feuille : les taches se raccordent) qui recouvre le fond vanilla ; la dernière ligne porte le
 * rouleau du bas. Texte à l'encre ; thèmes lobby, att, def, spec = couleur d'encre des titres.
 * Sans police (sidebar.json absent), la même construction donne une sidebar en texte simple.
 */
public final class SidebarBuilder {

    public static final int MAX_LINES = 15;
    public static final int MAX_ROWS = MAX_LINES - 1;

    // couleurs d'encre (lisibles sur le parchemin)
    public static final TextColor LABEL = TextColor.color(0x6A4A28);
    public static final TextColor INK = TextColor.color(0x2B1A0C);
    public static final TextColor WARN = TextColor.color(0x9A5A00);
    public static final TextColor ATT = TextColor.color(0x8A1C1C);
    public static final TextColor DEF = TextColor.color(0x1C3A8A);
    public static final TextColor OK = TextColor.color(0x2A6A1A);
    public static final TextColor MUTED = TextColor.color(0x6A5A48);

    private static final int ICON_X = 7, LABEL_X = 17, MARGIN = 7, WAVE = 8;

    private final String theme;
    private final SidebarFont font;
    private final List<Component> rows = new ArrayList<>();

    private final class Line {
        final List<Component> parts = new ArrayList<>();
        int x;

        Line add(Component c, int width) {
            parts.add(c);
            x += width;
            return this;
        }

        Line text(String t, TextColor color, boolean bold) {
            return add(Component.text(t, color).decoration(TextDecoration.BOLD, bold), font.textWidth(t, bold));
        }

        Line glyph(String name) {
            return add(font.glyph(name), font.glyphWidth(name));
        }

        Line glyph(String name, TextColor tint) {
            return add(font.glyph(name).color(tint), font.glyphWidth(name));
        }

        Line move(int px) {
            if (px != 0) add(font.space(px), px);
            return this;
        }

        Line to(int target) {
            return move(target - x);
        }

        Line value(Component c) {
            return add(c, font.width(c));
        }

        Component build() {
            return Component.textOfChildren(parts.toArray(new Component[0]));
        }
    }

    public SidebarBuilder(String theme) {
        this.theme = theme;
        this.font = SidebarFont.get();
    }

    private int right() {
        return font.textWidth() - MARGIN;
    }

    private SidebarBuilder push(Component content) {
        rows.add(content);
        return this;
    }

    /** Séparateur : traces de pas à travers la feuille (une ligne). */
    public SidebarBuilder separator() {
        if (rows.isEmpty()) return this;
        if (font == null) return push(Component.empty());
        return push(new Line().to((font.textWidth() - font.glyphWidth("sep")) / 2).glyph("sep").build());
    }

    /** Ligne « icône Libellé ........ valeur » (valeur alignée à droite). */
    public SidebarBuilder row(String icon, String label, Component value) {
        if (font == null)
            return push(Component.textOfChildren(Component.text(label + " : ", LABEL), value));
        Line l = new Line().to(ICON_X).glyph("icon." + icon).to(LABEL_X).text(label, LABEL, false);
        l.to(right() - font.width(value)).value(value);
        return push(l.build());
    }

    public SidebarBuilder row(String icon, String label, String value, TextColor color) {
        String shown = font == null ? value : font.fit(value, right() - LABEL_X - font.textWidth(label, false) - 4, false);
        return row(icon, label, Component.text(shown, color));
    }

    /** Titre de section centré, à l'encre du thème, entre deux arabesques. */
    public SidebarBuilder header(String text) {
        String t = text.toUpperCase(Locale.ROOT);
        TextColor ink = font == null ? NamedTextColor.GOLD : font.header(theme);
        if (font == null) return push(Component.text(t, ink, TextDecoration.BOLD));
        int w = font.textWidth(t, true);
        int tx = font.textWidth() / 2 - w / 2;
        int length = Math.max(0, (tx - 4 - 9) / WAVE * WAVE);
        Line l = new Line().to(tx - 4 - length - 3).glyph("wave.end", ink);
        waves(l, length, ink);
        l.to(tx).text(t, ink, true).to(tx + w + 3);
        waves(l, length, ink);
        l.glyph("wave.end", ink);
        return push(l.build());
    }

    private void waves(Line l, int length, TextColor ink) {
        for (int k = 6; k >= 3; k--)
            if ((length & (1 << k)) != 0) l.glyph("wave." + (1 << k), ink);
    }

    /** Sceau de cire de l'équipe (att, def, spec, host) suivi de son nom à l'encre. */
    public Component badge(String id, String name, TextColor color) {
        if (font == null) return Component.text(name, color);
        return new Line().glyph("seal." + id).move(2).text(name, color, false).build();
    }

    public Component title() {
        if (font == null) return Component.text("✦ SkyDefender ✦", WARN, TextDecoration.BOLD);
        Line l = new Line().move(-2).glyph("slice.title").move(-font.glyphWidth("slice.title") + 2);
        int lw = font.glyphWidth("logo");
        l.move((font.textWidth() - lw) / 2).glyph("logo").to(font.textWidth());
        return l.build();
    }

    /** Lignes de la sidebar (15 au plus), tranches de parchemin et rouleau du bas compris. */
    public List<Component> lines() {
        if (font == null) return rows.size() > MAX_LINES ? rows.subList(0, MAX_LINES) : rows;
        List<Component> shown = new ArrayList<>(rows.size() > MAX_ROWS ? rows.subList(0, MAX_ROWS) : rows);
        shown.add(Component.empty());
        List<Component> out = new ArrayList<>(shown.size());
        for (int i = 0; i < shown.size(); i++) {
            String slice = i == shown.size() - 1 ? "slice.last" : "slice.row." + i;
            Line l = new Line().move(-2).glyph(slice).move(-font.glyphWidth(slice) + 2);
            l.add(shown.get(i), 0);
            out.add(l.build());
        }
        return out;
    }

    /** Préfixe d'équipe pour les pseudos (au-dessus des têtes et dans le TAB) : badge puis espace. */
    public static Component prefix(String id, Component fallback) {
        SidebarFont f = SidebarFont.get();
        if (f == null) return fallback;
        return Component.textOfChildren(f.glyph("badge." + id), f.space(3));
    }
}
