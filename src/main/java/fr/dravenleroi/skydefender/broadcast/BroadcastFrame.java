package fr.dravenleroi.skydefender.broadcast;

import fr.dravenleroi.skydefender.sidebar.SidebarFont;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.ShadowColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.object.ObjectContents;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.scheduler.BukkitTask;

import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.logging.Level;

/**
 * Bandeau « parole à tous » (repris du cadre « en direct » de PartyGames) : tant qu'un administrateur parle à
 * tout le monde par Simple Voice Chat (groupe « broadcast », voir {@link VoiceBroadcast}), chaque joueur voit en
 * haut de l'écran une bande de parchemin façon Carte du Maraudeur, avec sa tête, son pseudo à l'encre,
 * « PAROLE À TOUS » et des ondes de voix qui bougent quand il parle. Apparition et disparition en fondu.
 *
 * C'est le titre d'une barre de boss blanche (barre rendue invisible par le pack), dessiné par la police
 * skydefender:broadcast (tools/resourcepack/extras.py). Une barre par diffuseur : plusieurs s'empilent.
 * Sans Simple Voice Chat sur le serveur, rien n'est démarré.
 */
public final class BroadcastFrame {

    private static final Key FONT = Key.key("skydefender", "broadcast");
    // Mesures du dessin (extras.py : BC_*)
    private static final int W = 170, RING_X = 4, RING_W = 10, HEAD_X = 5, HEAD_ADVANCE = 9;
    private static final int NAME_X = 18, LABEL_X = 18, LABEL_W = 55, EQ_W = 34, EQ_X = W - EQ_W - 6;
    private static final char PLATE = '', RING_IDLE = '', RING_TALK = '';
    private static final char LABEL_ON = '', LABEL_OFF = '', EQ = '', EQ_IDLE = '';
    private static final int EQ_FRAMES = 8, FADE_STEPS = 4;
    private static final int PERIOD = 2;
    private static final TextColor INK = TextColor.color(58, 34, 14);

    private static BroadcastFrame instance;

    private final VoiceBroadcast voice;
    private final Map<UUID, Speaker> speakers = new LinkedHashMap<>();
    private BukkitTask task;
    private int tick;

    /** Un diffuseur et sa barre. fade : 0 (invisible) à FADE_STEPS (bandeau opaque). */
    private static final class Speaker {
        final UUID id;
        String name;
        final BossBar bar = BossBar.bossBar(Component.empty(), 0f, BossBar.Color.WHITE, BossBar.Overlay.PROGRESS);
        final Set<UUID> viewers = new HashSet<>();
        int fade;
        boolean live = true;

        Speaker(UUID id, String name) {
            this.id = id;
            this.name = name;
        }
    }

    private BroadcastFrame(VoiceBroadcast voice) {
        this.voice = voice;
    }

    /** Démarre le bandeau si Simple Voice Chat est là (sinon ne fait rien). */
    public static void start(SkyDefender plugin) {
        stop();
        if (!Bukkit.getPluginManager().isPluginEnabled("voicechat")) return;
        try {
            VoiceBroadcast voice = VoiceBroadcast.register(plugin);
            if (voice == null) {
                plugin.getLogger().info("Simple Voice Chat sans API : pas de bandeau de broadcast.");
                return;
            }
            BroadcastFrame frame = new BroadcastFrame(voice);
            frame.task = Bukkit.getScheduler().runTaskTimer(plugin, frame::update, PERIOD, PERIOD);
            instance = frame;
            plugin.getLogger().info("Bandeau de broadcast actif (Simple Voice Chat, groupe « broadcast »).");
        } catch (LinkageError | RuntimeException e) {
            plugin.getLogger().log(Level.WARNING, "Bandeau de broadcast indisponible", e);
        }
    }

    /** Retire tous les bandeaux (arrêt ou rechargement du plugin). */
    public static void stop() {
        BroadcastFrame f = instance;
        instance = null;
        if (f == null) return;
        if (f.task != null) f.task.cancel();
        for (Speaker s : f.speakers.values()) f.hideAll(s);
        f.speakers.clear();
        try {
            f.voice.unregister(fr.dravenleroi.skydefender.SkyDefender.inst);
        } catch (LinkageError | RuntimeException e) {
            fr.dravenleroi.skydefender.SkyDefender.inst.getLogger().log(Level.INFO, "Pont Simple Voice Chat non retiré", e);
        }
    }

    private void update() {
        tick += PERIOD;
        Set<UUID> live = new HashSet<>();
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (!voice.isBroadcasting(p)) continue;
            live.add(p.getUniqueId());
            Speaker s = speakers.get(p.getUniqueId());
            if (s == null) speakers.put(p.getUniqueId(), new Speaker(p.getUniqueId(), p.getName()));
            else { s.live = true; s.name = p.getName(); }
        }
        boolean fancy = SkyDefender.packActive() && SidebarFont.get() != null;
        for (Iterator<Speaker> it = speakers.values().iterator(); it.hasNext(); ) {
            Speaker s = it.next();
            if (!live.contains(s.id)) s.live = false;
            s.fade = Math.max(0, Math.min(FADE_STEPS, s.fade + (s.live ? 1 : -1)));
            if (s.fade == 0 && !s.live) {
                hideAll(s);
                voice.forget(s.id);
                it.remove();
                continue;
            }
            s.bar.name(fancy ? frame(s) : plain(s));
            // Tout le monde le voit, où qu'il soit (lobby, partie, camp d'entraînement)
            Set<UUID> now = new HashSet<>();
            for (Player p : Bukkit.getOnlinePlayers()) {
                now.add(p.getUniqueId());
                if (s.viewers.add(p.getUniqueId())) p.showBossBar(s.bar);
            }
            s.viewers.retainAll(now);
        }
    }

    private void hideAll(Speaker s) {
        for (UUID id : s.viewers) {
            Player p = Bukkit.getPlayer(id);
            if (p != null) p.hideBossBar(s.bar);
        }
        s.viewers.clear();
    }

    // ── Dessin ───────────────────────────────────────────────────────────────

    /** Le bandeau : parchemin (en fondu), puis, une fois opaque, anneau, tête, pseudo, « PAROLE À TOUS », ondes. */
    private Component frame(Speaker s) {
        SidebarFont font = SidebarFont.get();
        Line l = new Line(font);
        l.glyph((char) (PLATE + s.fade - 1), W);
        if (s.fade == FADE_STEPS) {
            boolean talking = voice.isSpeaking(s.id);
            l.moveTo(RING_X);
            l.glyph(talking ? (char) (RING_TALK + (tick / 4) % 2) : RING_IDLE, RING_W);
            l.moveTo(LABEL_X);
            l.glyph((tick / 10) % 2 == 0 ? LABEL_ON : LABEL_OFF, LABEL_W);
            l.moveTo(EQ_X);
            l.glyph(talking ? (char) (EQ + (tick / PERIOD) % EQ_FRAMES) : EQ_IDLE, EQ_W);
            String name = font.fit(s.name, EQ_X - 4 - NAME_X, false);
            l.moveTo(NAME_X);
            l.b.append(Component.text(name, INK).shadowColor(ShadowColor.none()));
            l.cursor += font.textWidth(name, false);
            l.moveTo(HEAD_X);
            l.b.append(Component.object(ObjectContents.playerHead(s.id)));
            l.cursor += HEAD_ADVANCE;
        }
        l.moveTo(W);
        return l.b.build();
    }

    /** Sans pack : une simple ligne de texte. */
    private Component plain(Speaker s) {
        if (s.fade < FADE_STEPS) return Component.empty();
        return Component.textOfChildren(
                Component.text((tick / 10) % 2 == 0 ? "● " : "○ ", NamedTextColor.RED),
                Component.text(s.name, NamedTextColor.WHITE),
                Component.text(" parle à tout le monde", NamedTextColor.GRAY));
    }

    /** Ligne construite au pixel près : un curseur et des espaces de la police de la sidebar. */
    private static final class Line {
        final TextComponent.Builder b = Component.text();
        final SidebarFont font;
        int cursor;

        Line(SidebarFont font) {
            this.font = font;
        }

        void moveTo(int x) {
            if (x != cursor) b.append(font.space(x - cursor));
            cursor = x;
        }

        /** Glyphe de la police du bandeau (avance = largeur + 1). */
        void glyph(char c, int width) {
            b.append(Component.text(String.valueOf(c)).font(FONT).color(TextColor.color(0xFFFFFF))
                    .shadowColor(ShadowColor.none()));
            cursor += width + 1;
        }
    }
}
