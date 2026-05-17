package fr.DravenLeRoi.skyDefender.Spells;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Monster;
import org.bukkit.entity.Player;

import java.util.Comparator;
import java.util.List;

public class Apparition implements Spell {
    @Override
    public String getName() {
        return "Apparition";
    }

    @Override
    public List<Click> getSequence() {
        return List.of(Click.RIGHT, Click.RIGHT, Click.RIGHT);
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 1;
    }

    @Override
    public Type getType() {
        return Type.MOBILITY;
    }

    @Override
    public boolean cast(Player player) {
        var target = player.getNearbyEntities(20, 20, 20).stream()
                .filter(e -> e instanceof Monster)
                .min(Comparator.comparingDouble(e -> e.getLocation().distanceSquared(player.getLocation())));

        if (target.isEmpty())
        {
            player.sendActionBar(Component.text("Aucune cible à portée !")
                    .color(TextColor.color(255, 80, 80)));
            return false;
        }

        Entity entity = target.get();

        // Calcule la position derrière la cible
        Location behind = entity.getLocation()
                .subtract(entity.getLocation().getDirection().multiply(2));
        behind.setYaw(entity.getLocation().getYaw());

        // Particules au départ
        player.getWorld().spawnParticle(Particle.PORTAL, player.getLocation(), 30);

        player.teleport(behind);

        // Particules à l'arrivée
        player.getWorld().spawnParticle(Particle.PORTAL, behind, 30);
        player.playSound(behind, Sound.ENTITY_ENDERMAN_TELEPORT, 1f, 1.5f);

        return true;
    }
}
