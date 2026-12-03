package fr.dravenleroi.skydefender.game.ores;

import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;

/**
 * Barre de chargement en haut de l'écran, dessinée par le pack (police skydefender:loading, voir la section 18 de
 * resourcepack/CONTRAT.md) : une barre de boss blanche (rendue invisible par le pack) porte le texte, une seconde
 * porte la barre dessinée (cadre U+E900, retour U+E930, remplissage U+E901..U+E928 = k/40).
 * Sans pack : une barre de boss verte classique.
 */
final class LoadingBar {

    private static final Key FONT = Key.key("skydefender", "loading");
    private static final int STEPS = 40;
    private static final TextColor TEXT = TextColor.color(0xE4E8EE);
    private static final TextColor GOLD = TextColor.color(0xFFD75A);

    private final String label;
    private final boolean pack;
    private final BossBar text;
    private final BossBar gauge;

    LoadingBar(String label) {
        this.label = label;
        this.pack = SkyDefender.packActive();
        if (pack) {
            text = BossBar.bossBar(title("0 %"), 0f, BossBar.Color.WHITE, BossBar.Overlay.PROGRESS);
            gauge = BossBar.bossBar(glyphs(0), 0f, BossBar.Color.WHITE, BossBar.Overlay.PROGRESS);
        } else {
            text = BossBar.bossBar(title("0 %"), 0f, BossBar.Color.GREEN, BossBar.Overlay.NOTCHED_20);
            gauge = null;
        }
    }

    private Component title(String percent) {
        return Component.text(label + "  ", TEXT).decorate(TextDecoration.BOLD)
                .append(Component.text(percent, GOLD));
    }

    private static Component glyphs(int k) {
        // Cadre seul à 0 % (avec le retour mais sans remplissage, le titre ferait 0 px et le cadre serait décalé)
        String s = k <= 0 ? "" : "" + (char) (0xE900 + Math.min(STEPS, k));
        return Component.text(s).font(FONT).color(TextColor.color(0xFFFFFF))
                .shadowColor(net.kyori.adventure.text.format.ShadowColor.none())
                .decoration(TextDecoration.ITALIC, false).decoration(TextDecoration.BOLD, false);
    }

    void show() {
        for (Player p : Bukkit.getOnlinePlayers()) {
            p.showBossBar(text);
            if (gauge != null) p.showBossBar(gauge);
        }
    }

    void update(float progress, String percent) {
        progress = Math.max(0f, Math.min(1f, progress));
        text.name(title(percent));
        if (gauge != null) gauge.name(glyphs(Math.round(progress * STEPS)));
        else text.progress(progress);
        show();   // joueurs arrivés pendant la génération
    }

    void hide() {
        for (Player p : Bukkit.getOnlinePlayers()) {
            p.hideBossBar(text);
            if (gauge != null) p.hideBossBar(gauge);
        }
    }
}
