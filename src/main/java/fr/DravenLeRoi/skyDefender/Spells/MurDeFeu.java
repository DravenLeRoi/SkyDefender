package fr.DravenLeRoi.skyDefender.Spells;

import fr.DravenLeRoi.skyDefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.Player;
import org.bukkit.util.Vector;

import java.util.ArrayList;
import java.util.List;

public class MurDeFeu implements Spell {

    private static final int WALL_WIDTH  = 5; // blocs de large
    private static final int WALL_HEIGHT = 3; // blocs de hauteur
    private static final int WALL_DISTANCE = 3; // distance devant le joueur
    private static final int DURATION_TICKS = 100; // 5 secondes

    @Override
    public String getName() { return "Protego Diabolica"; }

    @Override
    public List<Click> getSequence() {
        return List.of(Click.SHIFT_RIGHT, Click.RIGHT, Click.RIGHT);
    }

    @Override
    public int getCooldownTicks() { return 200; } // 10 secondes

    @Override
    public Type getType() { return Type.DEFENSIVE; }

    @Override
    public boolean cast(Player player) {
        Location origin = player.getLocation();

        // Direction du regard (ignoré Y pour rester horizontal)
        Vector direction = origin.getDirection().setY(0).normalize();

        // Vecteur perpendiculaire pour la largeur du mur
        Vector perpendicular = new Vector(-direction.getZ(), 0, direction.getX()).normalize();

        // Centre du mur devant le joueur
        Location wallCenter = origin.clone().add(direction.clone().multiply(WALL_DISTANCE));

        // Collecte les blocs placés pour les retirer après
        List<Location> placedBlocks = new ArrayList<>();

        // Construit le mur
        for (int w = -(WALL_WIDTH / 2); w <= WALL_WIDTH / 2; w++) {
            for (int h = 0; h < WALL_HEIGHT; h++) {
                Location blockLoc = wallCenter.clone()
                        .add(perpendicular.clone().multiply(w))
                        .add(0, h, 0);

                blockLoc.getBlock().setType(Material.FIRE);
                placedBlocks.add(blockLoc);
            }
        }

        // Particules + son
        wallCenter.getWorld().spawnParticle(Particle.FLAME, wallCenter, 60, WALL_WIDTH / 2.0, WALL_HEIGHT / 2.0, 0.1, 0.05);
        player.getWorld().playSound(origin, Sound.ITEM_FIRECHARGE_USE, 1f, 0.8f);

        player.sendActionBar(Component.text("Protego Diabolica !")
                .color(TextColor.color(255, 140, 0)));

        // Retire le mur après X secondes
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            placedBlocks.forEach(loc -> {
                if (loc.getBlock().getType() == Material.FIRE)
                    loc.getBlock().setType(Material.AIR);
            });

            player.sendActionBar(Component.text("Le mur de feu s'éteint...")
                    .color(TextColor.color(180, 80, 0)));

        }, DURATION_TICKS);

        return true;
    }
}
