package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.util.Vector;

/**
 * Portus Instantum : téléportation au point visé (12 blocs). Visée tolérante (voir {@link SafeSpot#aim}) : on
 * se pose sur le bloc visé, devant le mur visé, ou sur le bloc sûr le plus proche — jamais à travers un mur.
 * Aperçu : cercle d'arrivée au sol, croix rouge si c'est impossible.
 */
public class Teleport implements Spell, Aimable {

    private static final double RANGE = 12;
    private static final float RING = 0.8f;

    @Override
    public String getName() { return "Portus Instantum"; }

    @Override
    public String getDescription() {
        return "Vous vous téléportez à l'endroit où vous regardez.";
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 25;
    }

    @Override
    public int getUnlockLevels() {
        return 5;
    }

    @Override
    public Type getType() {
        return Type.MOBILITY;
    }

    @Override
    public boolean movesCaster() { return true; }

    private static SafeSpot.Aim destination(Player player) {
        SafeSpot.Aim aim = SafeSpot.aim(player, RANGE, 6, 1.5);
        return aim.ok() && fr.dravenleroi.skydefender.game.Shield.forbids(player, aim.spot()) ? new SafeSpot.Aim(null, aim.aimed()) : aim;
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        SafeSpot.Aim aim = destination(caster);
        if (aim.ok()) {
            view.marker("arrivee", "fx/visee_ok", SafeSpot.ground(aim.spot(), 0.03), SpellFx.grounded(RING, 0.1f));
        } else {
            view.marker("arrivee", "fx/visee_bloque", aim.aimed(), SpellFx.grounded(RING * 0.8f, 0.1f));
        }
    }

    @Override
    public boolean cast(Player player) {
        SafeSpot.Aim aim = destination(player);
        if (!aim.ok()) return false;

        Location from = player.getLocation();
        Location to = aim.spot();
        SpellAim.clear(player);

        // Départ : le cercle se referme sous le lanceur
        ItemDisplay dep = SpellFx.spawn(SafeSpot.ground(from, 0.03), "fx/portus_instantum", SpellFx.grounded(0.9f, 0.05f));
        SpellFx.animate(dep, SpellFx.grounded(0.05f, 0.05f, 0.05f, SpellFx.yaw(180)), 8);
        SpellFx.removeLater(dep, 10);
        from.getWorld().spawnParticle(Particle.REVERSE_PORTAL, from.clone().add(0, 1, 0), 40, 0.3, 0.7, 0.3, 0.08);
        from.getWorld().spawnParticle(Particle.END_ROD, from.clone().add(0, 1, 0), 10, 0.2, 0.6, 0.2, 0.02);

        // Trait de lumière entre départ et arrivée
        Vector step = to.toVector().subtract(from.toVector());
        double len = step.length();
        step.normalize().multiply(0.5);
        Location p = from.clone().add(0, 1, 0);
        for (double d = 0; d < len; d += 0.5) {
            from.getWorld().spawnParticle(Particle.END_ROD, p, 1, 0.02, 0.02, 0.02, 0);
            p.add(step);
        }

        Vector velocity = player.getVelocity();
        player.teleport(to);
        player.setVelocity(velocity.setY(Math.max(0, velocity.getY())).multiply(0.3));
        player.setFallDistance(0);

        // Arrivée : le cercle s'ouvre, tourne une seconde puis disparaît
        ItemDisplay arr = SpellFx.spawn(SafeSpot.ground(to, 0.03), "fx/portus_instantum", SpellFx.grounded(0.1f, 0.05f));
        SpellFx.animate(arr, SpellFx.grounded(1.1f, 1.1f, 0.05f, SpellFx.yaw(90)), 5);
        SpellFx.shrinkAndRemove(arr, 6, 20);
        to.getWorld().spawnParticle(Particle.END_ROD, to.clone().add(0, 1, 0), 25, 0.25, 0.7, 0.25, 0.05);
        to.getWorld().spawnParticle(Particle.SNOWFLAKE, to.clone().add(0, 0.2, 0), 20, 0.5, 0.05, 0.5, 0.02);

        SpellFx.sound(from, "spell.portus_instantum", 0.8f, 1.2f);
        SpellFx.sound(to, "spell.portus_instantum");
        return true;
    }
}
