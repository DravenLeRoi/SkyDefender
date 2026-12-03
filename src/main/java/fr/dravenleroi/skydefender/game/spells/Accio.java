package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.ToolBox;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Item;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.util.Vector;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Accio : un rayon violet 3D (fx/accio) relie le lanceur à chaque cible visée (joueurs, créatures, objets au sol)
 * et les attire vers lui. Aperçu : les cibles qui seront attirées sont en surbrillance.
 */
public class Accio implements Spell, Aimable {

    private static final double RANGE = 8;
    private static final double CONE = 30;
    private static final int PULL_TICKS = 15;
    /** Au-delà, la cible s'est échappée (téléportée, échangée…) : le rayon la lâche. */
    private static final double MAX_PULL = 16;

    @Override
    public String getName() { return "Accio"; }

    @Override
    public String getDescription() {
        return "Attire vers vous les adversaires, les créatures et les objets au sol que vous visez.";
    }

    @Override
    public int getUnlockLevels() {
        return 5;
    }

    @Override
    public int getCooldownTicks() { return 20 * 30; }

    @Override
    public Type getType() { return Type.CONTROL; }

    /** Joueurs et créatures ciblables, plus les objets au sol, visibles (pas derrière un mur). */
    private static List<Entity> targets(Player player) {
        List<Entity> targets = new ArrayList<>();
        Targeting.inSight(player, RANGE, CONE).stream()
                .filter(e -> !fr.dravenleroi.skydefender.game.effects.ControlImmunity.isImmune(e))
                .filter(player::hasLineOfSight).forEach(targets::add);
        ToolBox.findTargetsInSight(player, RANGE, CONE, Item.class::isInstance).stream()
                .filter(player::hasLineOfSight)
                .forEach(targets::add);
        targets.removeIf(e -> fr.dravenleroi.skydefender.game.Shield.separates(player.getEyeLocation(), e.getLocation()));
        return targets;
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        targets(caster).forEach(view::glow);
    }

    private static Location chest(Player p) {
        return p.getLocation().add(0, 1.1, 0);
    }

    private static Location center(Entity e) {
        return e.getLocation().add(0, e.getHeight() * 0.5, 0);
    }

    /** La cible a-t-elle échappé au rayon (retirée, morte, sous Protego, spectatrice, partie trop loin) ? */
    private static boolean escaped(Player caster, Entity target) {
        if (!target.isValid() || target.isDead() || target.getWorld() != caster.getWorld()) return true;
        if (target instanceof LivingEntity && !Targeting.canAffect(caster, target)) return true;
        return target.getLocation().distanceSquared(caster.getLocation()) > MAX_PULL * MAX_PULL;
    }

    @Override
    public boolean cast(Player player) {
        List<Entity> targets = targets(player);
        if (targets.isEmpty())
            return false;
        SpellAim.clear(player);

        player.getWorld().spawnParticle(Particle.WITCH, player.getEyeLocation(), 15, 0.2, 0.2, 0.2, 0.02);
        SpellFx.sound(player.getLocation(), "spell.accio");

        // Un rayon par cible : base sur le lanceur, axe vers la cible (fx/accio : y de 0 à 2 blocs)
        Map<Entity, ItemDisplay> beams = new HashMap<>();
        for (Entity t : targets) {
            ItemDisplay d = SpellFx.spawn(chest(player), "fx/accio", SpellFx.beam(chest(player), center(t), 0.05f, 2f, 0f));
            d.setTeleportDuration(1);
            SpellFx.animate(d, SpellFx.beam(chest(player), center(t), 0.9f, 2f, 0f), 2);
            beams.put(t, d);
        }
        Set<Entity> arrived = new HashSet<>(), lost = new HashSet<>();
        for (Entity t : targets) if (t instanceof Player p) fr.dravenleroi.skydefender.game.effects.ControlImmunity.controlled(p, PULL_TICKS);

        final int[] ticks = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            if (ticks[0] >= PULL_TICKS || Targeting.gone(player)) {
                beams.values().forEach(d -> SpellFx.shrinkAndRemove(d, 3, 1));
                task.cancel();
                return;
            }
            Location casterLoc = player.getLocation();
            for (Entity target : targets) {
                ItemDisplay beam = beams.get(target);
                if (lost.contains(target)) continue;
                if (escaped(player, target)) {
                    lost.add(target);
                    SpellFx.remove(beam);
                    continue;
                }
                Location targetLoc = target.getLocation();
                Vector direction = casterLoc.toVector().subtract(targetLoc.toVector());
                double distance = direction.length();
                if (distance > 1e-3) direction.normalize();
                target.setVelocity(distance < 1 ? new Vector() : direction.clone().multiply(0.6).setY(0.15));
                if (target instanceof Player pulled) GamePlayerInteracts.tag(pulled, player);

                if (distance < 1.8 && arrived.add(target)) SpellFx.sound(targetLoc, "spell.accio_pull", 0.8f, 1f);

                if (beam != null && beam.isValid()) {
                    Location from = chest(player);
                    beam.teleport(from);
                    beam.setInterpolationDelay(0);
                    beam.setInterpolationDuration(1);
                    beam.setTransformation(SpellFx.beam(from, center(target), 0.9f, 2f, 0f));
                }
                if (ticks[0] % 2 == 0)
                    target.getWorld().spawnParticle(Particle.PORTAL, center(target), 3, 0.25, 0.4, 0.25, 0.05);
            }
            ticks[0]++;
        }, 1L, 1L);

        return true;
    }
}
