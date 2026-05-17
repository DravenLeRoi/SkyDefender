package fr.DravenLeRoi.skyDefender.Spells;

import org.bukkit.entity.LargeFireball;
import org.bukkit.entity.Player;

import java.util.List;

public class Fireball implements Spell {

    @Override
    public String getName() { return "Boule du Phénix"; }

    @Override
    public List<Click> getSequence() {
        return List.of(Click.LEFT, Click.LEFT, Click.RIGHT);
    }

    @Override
    public int getCooldownTicks() {
        return 1;
    }

    @Override
    public Type getType() {
        return Type.OFFENSIVE;
    }

    @Override
    public boolean cast(Player player) {
        LargeFireball fireball = player.launchProjectile(LargeFireball.class);

// ── Direction / Vitesse ───────────────────────────────────────────────────
        fireball.setDirection(player.getLocation().getDirection().multiply(2)); // vitesse x2
        fireball.setVelocity(player.getLocation().getDirection().multiply(2));  // alternative

// ── Dégâts ────────────────────────────────────────────────────────────────
        fireball.setYield(3f);        // rayon de l'explosion (défaut: 1)
        fireball.setIsIncendiary(true); // met le feu autour de l'explosion

// ── Shooter ───────────────────────────────────────────────────────────────
        fireball.setShooter(player); // définit le joueur comme tireur

// ── Gravité ───────────────────────────────────────────────────────────────
        fireball.setGravity(false); // désactive la gravité → va en ligne droite

        return true;
    }
}
