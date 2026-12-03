package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.Flag;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellDamage;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.entity.Display;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * Fulgur Dumbledore : un éclair 3D (fx/fulgur) tombe sur l'ennemi visé, puis rebondit jusqu'à 4 cibles ;
 * des arcs électriques 3D relient chaque rebond. Aperçu : toute la chaîne qui sera touchée est en
 * surbrillance, avec un petit éclair au-dessus de chaque cible.
 */
public class FulgurChaine implements Spell, Aimable {

    private static final int MAX_TARGETS = 4;
    private static final double RANGE = 10;
    private static final double CONE = 30;
    private static final double CHAIN_RANGE = 8;
    private static final float BOLT_HEIGHT = 14f;

    @Override
    public String getName() { return "Fulgur Dumbledore"; }

    @Override
    public String getDescription() {
        return "Vous faites tomber la foudre sur un ennemi ; elle rebondit ensuite sur les ennemis proches, jusqu'à quatre cibles en tout.";
    }

    @Override
    public int getCooldownTicks() { return 20 * 60; }

    @Override
    public int getUnlockLevels() {
        return 8;
    }

    @Override
    public Type getType() { return Type.OFFENSIVE; }

    // ── Chaîne (partagée par l'aperçu et le lancer) ──────────────────────────

    private static List<LivingEntity> chain(Player caster) {
        LivingEntity first = SafeSpot.bestTarget(caster, Targeting.duelTargetsInSight(caster, RANGE, CONE));
        List<LivingEntity> chain = new ArrayList<>();
        if (first == null) return chain;
        chain.add(first);
        LivingEntity current = first;
        while (chain.size() < MAX_TARGETS) {
            final LivingEntity from = current;
            LivingEntity next = from.getNearbyEntities(CHAIN_RANGE, CHAIN_RANGE, CHAIN_RANGE).stream()
                    .filter(Targeting::isDuelTarget)
                    .map(LivingEntity.class::cast)
                    .filter(p -> Targeting.canAim(caster, p))
                    .filter(p -> !chain.contains(p))
                    .filter(from::hasLineOfSight)
                    .min(Comparator.comparingDouble(p -> p.getLocation().distanceSquared(from.getLocation())))
                    .orElse(null);
            if (next == null) break;
            chain.add(next);
            current = next;
        }
        return chain;
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        List<LivingEntity> chain = chain(caster);
        for (int i = 0; i < chain.size(); i++) {
            LivingEntity p = chain.get(i);
            view.glow(p);
            float s = i == 0 ? 0.28f : 0.2f;
            view.marker("eclair" + i, "fx/fulgur", p.getLocation().add(0, p.getHeight() + 0.75, 0),
                    SpellFx.scale(s), Display.Billboard.VERTICAL);
        }
    }

    // ── Lancer ───────────────────────────────────────────────────────────────

    @Override
    public boolean cast(Player player) {
        List<LivingEntity> chain = chain(player);
        if (chain.isEmpty()) return false;
        SpellAim.clear(player);

        Location tip = wandTip(player);
        tip.getWorld().spawnParticle(Particle.ELECTRIC_SPARK, tip, 30, 0.2, 0.2, 0.2, 0.3);
        tip.getWorld().spawnParticle(Particle.DUST, tip, 15, 0.15, 0.15, 0.15, 0,
                new Particle.DustOptions(Color.fromRGB(170, 230, 255), 1.4f));
        SpellFx.sound(tip, "spell.fulgur");

        // Arc de la baguette vers la première cible
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            if (!Targeting.gone(player) && !Targeting.gone(chain.get(0))) arc(wandTip(player), chest(chain.get(0)));
        }, 3L);

        for (int i = 0; i < chain.size(); i++) {
            final int index = i;
            final LivingEntity target = chain.get(i);
            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
                if (Targeting.gone(target)) return;
                strike(player, target, index);
                if (index + 1 < chain.size() && !Targeting.gone(chain.get(index + 1)))
                    arc(chest(target), chest(chain.get(index + 1)));
            }, 6L + index * 7L);
        }
        return true;
    }

    private static Location wandTip(Player p) {
        Location eye = p.getEyeLocation();
        Vector dir = eye.getDirection();
        Vector right = new Vector(-dir.getZ(), 0, dir.getX()).normalize();
        return eye.add(dir.multiply(0.8)).add(right.multiply(0.35)).subtract(0, 0.3, 0);
    }

    private static Location chest(LivingEntity p) {
        return p.getLocation().add(0, p.getHeight() * 0.6, 0);
    }

    /** Éclair 3D qui tombe du ciel sur la cible, et ne blesse qu'elle. */
    private void strike(Player caster, LivingEntity target, int index) {
        Location loc = target.getLocation();

        // fx/fulgur : base y = 0, 2 blocs de haut à l'échelle 1 → étiré en hauteur
        float sy = BOLT_HEIGHT / 2f;
        Transformation tall = SpellFx.grounded(1.6f, sy, 0f, new Quaternionf());
        ItemDisplay bolt = SpellFx.spawn(loc, "fx/fulgur", SpellFx.grounded(1.6f, 0.01f, 0f, new Quaternionf()));
        bolt.setBillboard(Display.Billboard.VERTICAL);
        bolt.setViewRange(5f);
        // l'éclair « descend » (il pousse du sol vers le haut, ancré au sol) puis vacille et s'éteint
        SpellFx.animate(bolt, tall, 2);
        SpellFx.animate(bolt, SpellFx.grounded(0.9f, sy, 0f, new Quaternionf()), 2, 4);
        SpellFx.animate(bolt, SpellFx.grounded(1.8f, sy, 0f, new Quaternionf()), 2, 6);
        SpellFx.shrinkAndRemove(bolt, 3, 9);

        double damage = Math.max(8.0 - index, 4.0); // dégâts qui diminuent légèrement à chaque rebond
        if (Targeting.canAffect(caster, target)) {
            if (target instanceof Player p) Flag.wake(p);
            SpellDamage.spell(target, damage, caster);
        }

        SpellFx.sound(loc, index == 0 ? "spell.fulgur_strike" : "spell.fulgur_chain", 1.6f, 1f);
        loc.getWorld().spawnParticle(Particle.ELECTRIC_SPARK, loc.clone().add(0, 1, 0), 60, 0.4, 1, 0.4, 0.15);
        loc.getWorld().spawnParticle(Particle.FLASH, loc.clone().add(0, 1, 0), 1, 0, 0, 0, 0, Color.fromRGB(200, 235, 255));
        loc.getWorld().spawnParticle(Particle.DUST, loc.clone().add(0, 0.2, 0), 30, 0.8, 0.05, 0.8, 0,
                new Particle.DustOptions(Color.fromRGB(120, 200, 255), 1.3f));
    }

    /** Arc électrique 3D (le même éclair, orienté et étiré) entre deux points. */
    private void arc(Location from, Location to) {
        if (from.getWorld() != to.getWorld()) return;
        ItemDisplay d = SpellFx.spawn(from, "fx/fulgur", SpellFx.beam(from, to, 0.9f, 2f, 0f));
        SpellFx.animate(d, SpellFx.beam(from, to, 0.5f, 2f, 0f), 2, 3);
        SpellFx.removeLater(d, 7);
        Vector step = to.toVector().subtract(from.toVector());
        double len = step.length();
        step.normalize().multiply(0.4);
        Location p = from.clone();
        for (double t = 0; t < len; t += 0.4) {
            from.getWorld().spawnParticle(Particle.ELECTRIC_SPARK, p, 1, 0.05, 0.05, 0.05, 0);
            p.add(step);
        }
    }
}
