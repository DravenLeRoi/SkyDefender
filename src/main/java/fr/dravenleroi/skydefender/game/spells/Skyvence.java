package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.joml.Vector3f;

import java.time.Duration;
import java.util.Random;

/**
 * Bon anniversaire Skyvence ! : un gâteau 3D (fx/skyvence_gateau) apparaît au-dessus du lanceur, tourne et
 * fait pleuvoir des confettis.
 */
public class Skyvence implements Spell {

    private static final Random RANDOM = new Random();
    private static final Color[] CONFETTI = {
            Color.fromRGB(255, 192, 220), Color.fromRGB(224, 90, 144), Color.fromRGB(109, 147, 220),
            Color.fromRGB(255, 201, 74), Color.fromRGB(124, 245, 138), Color.fromRGB(244, 248, 255)};

    /** Distance à laquelle le titre s'affiche (blocs). */
    private static final double TITLE_RADIUS = 20;

    @Override
    public String getName() {
        return "Bon anniversaire Skyvence !";
    }

    @Override
    public String getDescription() {
        return "Vous souhaitez un joyeux anniversaire à notre Skyvence national !";
    }

    @Override
    public int getUnlockLevels() {
        return 0;
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 60;
    }

    @Override
    public Type getType() {
        return Type.SKYVENCE;
    }

    private static Location cakeSpot(Player p) {
        return p.getLocation().add(0, p.getHeight() + 1.1, 0);
    }

    @Override
    public boolean cast(Player player) {
        player.chat("!Bon anniversaire Skyvence !");
        Title title = Title.title(
                Component.text("Bon anniversaire Skyvence !").color(TextColor.color(46, 219, 174)),
                Component.text("de la part de " + player.getName()).color(TextColor.color(167, 217, 200)),
                Title.Times.times(Duration.ofMillis(500), Duration.ofSeconds(2), Duration.ofMillis(300))
        );
        // Titre plein écran pour les joueurs proches seulement, et pour personne en plein combat (PvP actif)
        if (!SkyDefender.game().isPvp())
            for (Player ps : player.getWorld().getNearbyPlayers(player.getLocation(), TITLE_RADIUS))
                ps.showTitle(title);

        SpellFx.sound(player.getLocation(), "spell.skyvence", 1.5f, 1f);

        ItemDisplay cake = SpellFx.spawn(cakeSpot(player), "fx/skyvence_gateau", SpellFx.scale(0.05f));
        cake.setTeleportDuration(2);
        SpellFx.animate(cake, SpellFx.t(new Vector3f(), SpellFx.yaw(90), new Vector3f(1.1f)), 6);

        final int[] t = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            int n = t[0]++;
            // Sous la Cape d'invisibilité, lui seul voit encore son gâteau
            boolean hidden = Relics.isCloaked(player);
            SpellFx.hide(cake, player, hidden);
            if (n >= 60 || Targeting.gone(player)) {
                Location at = cake.isValid() ? cake.getLocation() : player.getLocation();
                if (!hidden) confetti(at, 80);
                SpellFx.shrinkAndRemove(cake, 5, 1);
                task.cancel();
                return;
            }
            if (cake.isValid()) cake.teleport(cakeSpot(player).add(0, Math.sin(n * 0.25) * 0.12, 0));
            if (n > 6 && n % 6 == 0 && cake.isValid()) {
                cake.setInterpolationDelay(0);
                cake.setInterpolationDuration(6);
                cake.setTransformation(SpellFx.t(new Vector3f(), SpellFx.yaw(90 + (n / 6) * 90), new Vector3f(1.1f)));
            }
            if (n % 3 == 0 && !hidden) confetti(cakeSpot(player).add(0, 0.6, 0), 6);
        }, 1L, 1L);

        return true;
    }

    private static void confetti(Location at, int count) {
        for (int i = 0; i < count; i++) {
            Color c = CONFETTI[RANDOM.nextInt(CONFETTI.length)];
            at.getWorld().spawnParticle(Particle.DUST, at, 1, 0.9, 0.5, 0.9, 0, new Particle.DustOptions(c, 1.1f));
        }
        at.getWorld().spawnParticle(Particle.FIREWORK, at, count / 6 + 1, 0.4, 0.3, 0.4, 0.08);
    }
}
