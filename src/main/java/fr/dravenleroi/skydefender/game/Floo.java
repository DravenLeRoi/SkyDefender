package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.furniture.FurnitureType;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.TextDisplay;
import org.bukkit.inventory.ItemStack;
import org.bukkit.plugin.Plugin;
import org.bukkit.util.Transformation;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.ArrayList;
import java.util.List;

/**
 * Cheminée de Poudre de Cheminette de l'île ({@link FlooNetwork}) : clic droit avec une poudre, pas de menu, départ
 * vers une cheminée du sol tirée au hasard. Les voyageurs du réseau qui vont sur l'île arrivent devant elle.
 * C'est le modèle 3D de la cheminée, affiché par le plugin au point « map.floo » : aucun bloc de la carte n'est
 * touché, on passe à travers. L'âtre s'ouvre dans la direction « yaw » du point (180 = nord).
 */
public final class Floo {

    private Floo() {}

    private static final TextColor GREEN = TextColor.color(0x4BE36A);
    private static final Particle.DustOptions DUST = new Particle.DustOptions(Color.fromRGB(40, 220, 90), 1.4f);
    private static final int PERIOD = 4;
    /** Hauteur de la niche. */
    private static final double HEIGHT = 2;

    private static final List<Entity> parts = new ArrayList<>();
    private static int ticks;

    public static void start(Plugin plugin) {
        Bukkit.getScheduler().runTaskTimer(plugin, Floo::tick, 20L, PERIOD);
    }

    public static void shutdown() {
        parts.forEach(Entity::remove);
        parts.clear();
    }

    private static void tick() {
        ticks += PERIOD;
        Location c = SkyDefender.map().floo();
        World w = c.getWorld();
        if (!w.isChunkLoaded(c.getBlockX() >> 4, c.getBlockZ() >> 4)) return;

        // Les entités disparaissent avec leur morceau de carte : reposées dès qu'il en manque une
        if (ticks % 20 == 0 && (parts.isEmpty() || parts.stream().anyMatch(e -> !e.isValid() || !e.getWorld().equals(w)))) {
            shutdown();
            build(c);
        }
        if (parts.isEmpty()) return;

        // Flammes vertes dans l'âtre, fumée au-dessus du manteau (rien tant qu'elle est trempée)
        if (FlooNetwork.islandWet()) return;
        w.spawnParticle(Particle.COPPER_FIRE_FLAME, c.clone().add(0, 0.3, 0), 5, 0.4, 0.15, 0.25, 0.015);
        w.spawnParticle(Particle.DUST, c.clone().add(0, 0.9, 0), 2, 0.35, 0.4, 0.2, 0, DUST);
        if (ticks % 20 == 0) {
            double[] top = Furniture.offset(0, -0.2, c.getYaw());
            w.spawnParticle(Particle.CAMPFIRE_COSY_SMOKE, c.clone().add(top[0], HEIGHT + 0.6, top[1]), 1, 0.1, 0, 0.1, 0.005);
        }
    }

    /**
     * Le modèle « cheminette_ile », fait sur mesure pour la niche de la carte : trois blocs de large, deux de haut, un de
     * profondeur, à la texture du bloc d'andésite polie. Centré sur le point « map.floo », il s'ouvre dans la
     * direction « yaw » (180 = nord). Pas de luminosité forcée : il prend la lumière du lieu, comme les blocs voisins.
     */
    private static void build(Location c) {
        FurnitureType type = FurnitureType.get("cheminette_ile");
        if (type == null) return;
        ItemStack item = Furniture.item(type);
        World w = c.getWorld();
        float yaw = c.getYaw();

        // La case d'origine du modèle est celle du milieu : il est centré sur le point
        parts.add(w.spawn(new Location(w, c.getX(), c.getY(), c.getZ(), yaw, 0), ItemDisplay.class, d -> {
            d.setPersistent(false);
            d.setItemStack(item);
            d.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.NONE);
            d.setViewRange(1.5f);
            d.setTransformation(new Transformation(new Vector3f(0, 0.5f, 0), new Quaternionf(), new Vector3f(1, 1, 1), new Quaternionf()));
        }));

        double[] front = Furniture.offset(0, -0.9, yaw);
        parts.add(w.spawn(new Location(w, c.getX() + front[0], c.getY() + HEIGHT + 0.9, c.getZ() + front[1]), TextDisplay.class, d -> {
            d.setPersistent(false);
            d.setBillboard(Display.Billboard.VERTICAL);
            d.setViewRange(1.5f);
            d.text(Component.text("Poudre de Cheminette", GREEN).decorate(TextDecoration.BOLD).append(Component.newline())
                    .append(Component.text("Clic droit avec de la poudre : destination au hasard", NamedTextColor.GRAY)
                            .decoration(TextDecoration.BOLD, false)));
        }));
    }
}
