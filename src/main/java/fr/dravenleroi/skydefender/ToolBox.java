package fr.dravenleroi.skydefender;

import org.bukkit.*;
import org.bukkit.entity.AbstractArrow;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.entity.Trident;
import org.bukkit.util.Vector;

import java.util.*;
import java.util.function.Predicate;

public class ToolBox {

    public static List<Location> getCircle(Location center, double radius, int count) {
        List<Location> locations = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            double angle = (2 * Math.PI / count) * i;
            double x = Math.cos(angle) * radius;
            double z = Math.sin(angle) * radius;
            locations.add(center.clone().add(x, 0, z));
        }
        return locations;
    }

    public static List<Location> getSphere(Location center, double radius, int points) {
        List<Location> locations = new ArrayList<>();
        double phi = Math.PI * (3 - Math.sqrt(5)); // golden angle

        for (int i = 0; i < points; i++) {
            double y = 1 - (i / (double)(points - 1)) * 2; // de -1 à 1
            double r = Math.sqrt(1 - y * y);
            double theta = phi * i;

            double x = Math.cos(theta) * r * radius;
            double z = Math.sin(theta) * r * radius;

            locations.add(center.clone().add(x, y * radius, z));
        }

        return locations;
    }

    /**
     * Entités dans le champ de vision du lanceur, de la plus proche à la plus lointaine.
     * @param range distance maximale de recherche
     * @param maxAngleDegrees angle max (en degrés) entre le regard du joueur et la direction vers la cible
     * @param keep entités à examiner (testé en premier : meubles et volutes sont nombreux, et l'aperçu tourne sans cesse)
     */
    public static List<Entity> findTargetsInSight(Player player, double range, double maxAngleDegrees, Predicate<Entity> keep) {
        org.bukkit.util.Vector lookDir = player.getLocation().getDirection().normalize();
        Location eyeLoc = player.getEyeLocation();

        List<Entity> targets = new ArrayList<>();

        for (Entity entity : player.getNearbyEntities(range, range, range))
        {
            if (!keep.test(entity)) continue;
            Entity candidate = entity;

            Vector toTarget = candidate.getLocation().clone().add(0, 1.7, 0).subtract(eyeLoc).toVector();
            double distance = toTarget.length();
            if (distance > range) continue;

            double angle = Math.toDegrees(lookDir.angle(toTarget.normalize()));
            if (angle > maxAngleDegrees) continue;

            targets.add(candidate);
        }

        targets.sort(Comparator.comparingDouble(e -> e.getLocation().distance(eyeLoc)));

        return targets;
    }

    /** Arrête net un projectile : il disparaît, sauf un trident que son lanceur pourrait ramasser, qui tombe là. */
    public static void stop(Projectile p, Location at) {
        if (p.isDead()) return;
        if (p instanceof Trident t && t.getPickupStatus() == AbstractArrow.PickupStatus.ALLOWED)
            at.getWorld().dropItem(at, t.getItemStack());
        p.remove();
    }

    public static String getArrowForAngle(double angle) {
        String[] arrows = {"⬆", "⬈", "➡", "⬊", "⬇", "⬋", "⬅", "⬉"};
        double normalized = (angle + 360) % 360;
        int index = (int) Math.round(normalized / 45.0) % 8;
        return arrows[index];
    }

    public static String round2(double value) {
        return String.format("%.2f", value);
    }

    public static String round0(double value) {
        return String.format("%.0f", value);
    }
}
