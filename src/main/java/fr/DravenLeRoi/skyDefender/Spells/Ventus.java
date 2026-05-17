package fr.DravenLeRoi.skyDefender.Spells;

import fr.DravenLeRoi.skyDefender.SkyDefender;
import fr.DravenLeRoi.skyDefender.ToolBox;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Monster;
import org.bukkit.entity.Player;
import org.bukkit.util.Vector;

import java.util.List;

public class Ventus implements Spell {

    @Override
    public String getName() { return "Ventus"; }

    @Override
    public List<Spell.Click> getSequence() {
        return List.of(Spell.Click.LEFT, Spell.Click.LEFT, Spell.Click.LEFT);
    }

    @Override
    public int getCooldownTicks() { return 80; } // 4 secondes

    @Override
    public Type getType() {
        return Type.CONTROL;
    }

    @Override
    public boolean cast(Player player) {
        List<Entity> enemies = player.getNearbyEntities(10, 10, 10).stream()
                .filter(e -> e instanceof Monster)
                .toList();

        if (enemies.isEmpty()) {
            player.sendActionBar(Component.text("Aucune cible à portée !")
                    .color(TextColor.color(255, 80, 80)));
            return false;
        }

        // Particules de vent autour du joueur
        spawnVortex(player.getLocation());

        // Son de vent
        player.getWorld().playSound(player.getLocation(), Sound.ENTITY_PHANTOM_FLAP, 2f, 0.5f);

        enemies.forEach(entity -> {
            // Calcule la direction depuis le joueur vers l'ennemi
            Vector direction = entity.getLocation()
                    .subtract(player.getLocation())
                    .toVector()
                    .normalize();

            // Propulse l'ennemi dans cette direction + vers le haut
            entity.setVelocity(direction.multiply(2.5).setY(1.2));

            // Particules sur chaque ennemi touché
            entity.getWorld().spawnParticle(
                    Particle.CLOUD,
                    entity.getLocation(),
                    20, 0.3, 0.3, 0.3, 0.1
            );
        });

        // Feedback au joueur
        player.sendMessage(Component.text("Ventus — ")
                .color(TextColor.color(180, 220, 255))
                .append(Component.text(enemies.size() + " ennemi(s) projeté(s) !")
                        .color(TextColor.color(255, 255, 255))));

        return true;
    }

    private void spawnVortex(Location loc)
    {

        // Tourne pendant 2 secondes (40 ticks) — 1 tick = 1 frame
        for (int tick = 0; tick < 20; tick++) {
            int finalTick = tick;
            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {

                // 3 spirales décalées de 120°
                for (int spiral = 0; spiral < 3; spiral++) {
                    double angleOffset = Math.toRadians(120 * spiral);

                    // Chaque spirale monte progressivement
                    for (int point = 0; point < 8; point++) {
                        double progress = point / 8.0;
                        double angle = (finalTick * 0.4) + (progress * Math.PI * 2) + angleOffset;
                        double radius = 3 * (progress * 0.5 + 0.5); // grandit en montant
                        double height = progress * 8; // monte jusqu'à 4 blocs

                        double x = Math.cos(angle) * radius;
                        double z = Math.sin(angle) * radius;

                        loc.getWorld().spawnParticle(
                                Particle.LARGE_SMOKE,
                                loc.clone().add(x, height, z),
                                1, 0, 0, 0, 0
                        );
                    }
                }

            }, tick);
        }
    }
}
