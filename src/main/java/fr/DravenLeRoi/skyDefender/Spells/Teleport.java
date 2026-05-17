package fr.DravenLeRoi.skyDefender.Spells;

import fr.DravenLeRoi.skyDefender.Effects.Effect;
import io.papermc.paper.event.entity.EntityEffectTickEvent;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.block.Block;
import org.bukkit.entity.Player;
import org.bukkit.util.Vector;

import java.util.List;

public class Teleport implements Spell {

    @Override
    public String getName() { return "Portus Instantum"; }

    @Override
    public List<Spell.Click> getSequence() {
        return List.of(Spell.Click.RIGHT, Spell.Click.RIGHT, Spell.Click.LEFT);
    }

    @Override
    public int getCooldownTicks() {
        return 1;
    }

    @Override
    public Type getType() {
        return Type.MOBILITY;
    }

    @Override
    public boolean cast(Player player) {
        Location from = player.getLocation();

        // Direction du regard avec verticalité
        Location to = findSafeLocation(from);

        if (to == null) {
            player.sendActionBar(Component.text("Aucun endroit sûr trouvé !")
                    .color(TextColor.color(255, 80, 80)));
            return false;
        }

        // Particules au départ
        from.getWorld().spawnParticle(Particle.PORTAL, from, 30, 0.3, 0.5, 0.3, 0.1);

        // Téléportation
        player.teleport(to);

        // Particules à l'arrivée
        to.getWorld().spawnParticle(Particle.PORTAL, to, 30, 0.3, 0.5, 0.3, 0.1);

        // Son
        player.playSound(to, Sound.ENTITY_ENDERMAN_TELEPORT, 1f, 1f);

        Effect.FROZEN.apply(player, 50);
        Effect.WEAKNESS.apply(player, 200);
        Effect.SLOW.apply(player, 100);
        Effect.BLINDNESS.apply(player, 5);

        return true;
    }

    private Location findSafeLocation(Location from) {
        Vector direction = from.getDirection().normalize();
        Location target = from.clone().add(direction.multiply(10));

        // Cherche un sol solide en descendant/montant autour du point cible
        for (int dy = 0; dy >= -5; dy--) {
            Location candidate = target.clone().add(0, dy, 0);
            if (isSafe(candidate)) {
                candidate.setYaw(from.getYaw());
                candidate.setPitch(from.getPitch());
                return candidate;
            }
        }

        // Essaie vers le haut
        for (int dy = 1; dy <= 5; dy++) {
            Location candidate = target.clone().add(0, dy, 0);
            if (isSafe(candidate)) {
                candidate.setYaw(from.getYaw());
                candidate.setPitch(from.getPitch());
                return candidate;
            }
        }

        return null;
    }

    private boolean isSafe(Location loc) {
        Location feet = loc.clone();
        Location head = loc.clone().add(0, 1, 0);
        Location floor = loc.clone().add(0, -1, 0);

        // Les deux blocs pour le joueur doivent être vides
        if (!feet.getBlock().getType().isAir()) return false;
        if (!head.getBlock().getType().isAir()) return false;

        // Le sol doit être solide
        if (!floor.getBlock().getType().isSolid()) return false;

        return true;
    }
}