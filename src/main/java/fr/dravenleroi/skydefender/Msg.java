package fr.dravenleroi.skydefender;

import net.kyori.adventure.audience.Audience;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.ComponentLike;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;

/**
 * Habillage commun des messages du chat, avec la police {@code skydefender:chat} du pack
 * (tools/resourcepack/chat.py) :
 * <ul>
 *   <li>une pastille de catégorie ({@link Tag}) devant les messages du jeu ;</li>
 *   <li>un sceau ({@link Seal}) devant les réponses personnelles : validé, refusé, attention, astuce ;</li>
 *   <li>un filet doré au-dessus et au-dessous des grandes annonces ({@link #announce}).</li>
 * </ul>
 * Sans le pack, les pastilles deviennent un mot entre crochets et les sceaux un symbole.
 *
 * Couleurs du texte : {@link #TEXT} pour le corps, {@link #MUTED} pour le secondaire, {@link #GOLD} pour ce
 * qu'il faut remarquer (nombres, touches, noms d'objets).
 */
public final class Msg {

    private Msg() {}

    private static final Key FONT = Key.key("skydefender", "chat");
    private static final Key DEFAULT = Key.key("minecraft", "default");

    public static final TextColor TEXT = TextColor.color(0xEDE6D3);
    public static final TextColor MUTED = TextColor.color(0xA39C8A);
    public static final TextColor GOLD = TextColor.color(0xFFD75A);
    public static final TextColor GOOD = TextColor.color(0x7CF58A);
    public static final TextColor BAD = TextColor.color(0xFF6B5A);

    /** Catégorie d'un message : pastille du pack (U+E900..). */
    public enum Tag {
        INFO('', "Info", 0xE0B040),
        GAME('', "Partie", 0x6D93DC),
        ANNOUNCE('', "Annonce", 0xB97CF0),
        FLAG('', "Drapeau", 0xF2702A),
        DEATH('', "Mort", 0xB5301A),
        RELIC('', "Relique", 0xC3C5C8),
        TEAM('', "Équipe", 0x5AA88A),
        GLOBAL('', "Global", 0x3FA6D6),
        SPECTATOR('', "Spect", 0x8A8D93),
        TRAINING('', "Camp", 0x1F8A3E),
        EDIT('', "Édition", 0xA5703E);

        final char glyph;
        final String label;
        final TextColor color;

        Tag(char glyph, String label, int color) {
            this.glyph = glyph;
            this.label = label;
            this.color = TextColor.color(color);
        }
    }

    /** Sceau devant une réponse personnelle (U+E910..). */
    public enum Seal {
        OK('', "✔", GOOD),
        ERROR('', "✖", BAD),
        WARN('', "⚠", GOLD),
        TIP('', "ℹ", TextColor.color(0x3FA6D6)),
        JOIN('', "+", GOOD),
        QUIT('', "-", BAD);

        final char glyph;
        final String fallback;
        final TextColor color;

        Seal(char glyph, String fallback, TextColor color) {
            this.glyph = glyph;
            this.fallback = fallback;
            this.color = color;
        }
    }

    private static final char RULE = '';

    private static boolean pack() {
        return SkyDefender.packActive();
    }

    private static Component glyph(char c) {
        return Component.text(String.valueOf(c)).font(FONT).color(TextColor.color(0xFFFFFF))
                .decoration(TextDecoration.ITALIC, false).decoration(TextDecoration.BOLD, false);
    }

    // ── Morceaux ─────────────────────────────────────────────────────────────

    /** Pastille de catégorie suivie d'une espace. */
    public static Component tag(Tag t) {
        Component mark = pack()
                ? glyph(t.glyph)
                : Component.text("[" + t.label + "]", t.color).font(DEFAULT).decorate(TextDecoration.BOLD);
        return Component.empty().append(mark).append(Component.text(" ").font(DEFAULT));
    }

    /** Sceau suivi d'une espace. */
    public static Component seal(Seal s) {
        Component mark = pack() ? glyph(s.glyph) : Component.text(s.fallback, s.color).font(DEFAULT);
        return Component.empty().append(mark).append(Component.text(" ").font(DEFAULT));
    }

    /** Filet doré qui encadre une annonce (ligne de tirets sans le pack). */
    public static Component rule() {
        return pack() ? glyph(RULE) : Component.text("✦ ─────────────── ✦", GOLD).font(DEFAULT);
    }

    /** Mot ou nombre mis en avant (or). */
    public static Component hl(Object text) {
        return Component.text(String.valueOf(text), GOLD);
    }

    /** Texte du corps (blanc chaud). */
    public static Component text(String text) {
        return Component.text(text, TEXT);
    }

    /** Texte secondaire (gris chaud). */
    public static Component muted(String text) {
        return Component.text(text, MUTED);
    }

    /** Nom d'un joueur à la couleur de son équipe. */
    public static Component name(Player p) {
        return Component.text(p.getName(), TeamIds.playerColor(p));
    }

    // ── Lignes complètes ─────────────────────────────────────────────────────

    public static Component line(Tag t, ComponentLike body) {
        return Component.empty().font(DEFAULT).append(tag(t)).append(colored(body));
    }

    public static Component line(Tag t, String body) {
        return line(t, text(body));
    }

    public static Component line(Seal s, ComponentLike body) {
        return Component.empty().font(DEFAULT).append(seal(s)).append(colored(body));
    }

    public static Component line(Seal s, String body) {
        return line(s, text(body));
    }

    /** Le corps garde ses couleurs ; ce qui n'en a pas prend la couleur du texte. */
    private static Component colored(ComponentLike body) {
        return body.asComponent().colorIfAbsent(TEXT);
    }

    // ── Envois ───────────────────────────────────────────────────────────────

    public static void send(Audience to, Tag t, ComponentLike body) {
        to.sendMessage(line(t, body));
    }

    public static void send(Audience to, Tag t, String body) {
        to.sendMessage(line(t, body));
    }

    public static void broadcast(Tag t, ComponentLike body) {
        Bukkit.broadcast(line(t, body));
    }

    public static void broadcast(Tag t, String body) {
        Bukkit.broadcast(line(t, body));
    }

    public static void ok(Audience to, ComponentLike body) {
        to.sendMessage(line(Seal.OK, body));
    }

    public static void ok(Audience to, String body) {
        to.sendMessage(line(Seal.OK, body));
    }

    public static void error(Audience to, ComponentLike body) {
        to.sendMessage(line(Seal.ERROR, body));
    }

    public static void error(Audience to, String body) {
        to.sendMessage(line(Seal.ERROR, body));
    }

    public static void warn(Audience to, ComponentLike body) {
        to.sendMessage(line(Seal.WARN, body));
    }

    public static void warn(Audience to, String body) {
        to.sendMessage(line(Seal.WARN, body));
    }

    public static void tip(Audience to, ComponentLike body) {
        to.sendMessage(line(Seal.TIP, body));
    }

    public static void tip(Audience to, String body) {
        to.sendMessage(line(Seal.TIP, body));
    }

    /** Grande annonce encadrée de deux filets : la première ligne porte la pastille, les suivantes sont décalées. */
    public static void announce(Audience to, Tag t, ComponentLike first, ComponentLike... more) {
        to.sendMessage(rule());
        to.sendMessage(line(t, first));
        for (ComponentLike l : more) to.sendMessage(indent(l));
        to.sendMessage(rule());
    }

    /** Même chose pour tout le serveur (console comprise). */
    public static void announceAll(Tag t, ComponentLike first, ComponentLike... more) {
        announce(Bukkit.getServer(), t, first, more);
    }

    /** Ligne de détail sous une annonce : puce dorée, texte décalé. */
    public static Component indent(ComponentLike body) {
        return Component.empty().font(DEFAULT)
                .append(Component.text("   ✦ ", GOLD))
                .append(colored(body));
    }

    public static Component indent(String body) {
        return indent(text(body));
    }
}
