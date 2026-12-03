package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.effects.ControlImmunity;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellBolt;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.game.spells.system.SpellParam;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.game.spells.system.Tunable;
import io.papermc.paper.event.player.PrePlayerAttackEntityEvent;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Player;
import org.bukkit.event.Event;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.entity.EntityShootBowEvent;
import org.bukkit.event.entity.ProjectileLaunchEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.util.Vector;

import java.util.List;

/**
 * Expelliarmus : un trait écarlate (fx/expelliarmus) file depuis la baguette. La première cible ennemie touchée est
 * désarmée quelques secondes (effet DISARMED) : plus de sorts, plus de coups, plus de tirs, et l'objet qu'elle tient
 * est bloqué (recharge vanilla : la pointe de sa baguette s'éteint). Ce qu'elle avait déjà lancé (sort, flèche, ombre)
 * n'est pas annulé. Aperçu : la cible visée brille.
 *
 * Le blocage des coups, des tirs et des objets vaut aussi pour Stupéfix (effet STUNNED) : voir {@link Effect#isDisarmed}.
 */
public class Expelliarmus implements Spell, Tunable, Aimable, Listener {

    private static final double SPEED = 1.8;
    private static final Color TRAIL = Color.fromRGB(255, 70, 50);

    private static final SpellParam DURATION = new SpellParam("duration", "DURÉE", "Durée du désarmement",
            "Secondes pendant lesquelles la cible ne peut plus lancer de sorts ni se servir de l'objet en main.",
            Material.CLOCK, 3, 1, 10, 0.5, 2, "S", true);
    private static final SpellParam RANGE = new SpellParam("range", "PORTÉE", "Portée",
            "Distance maximale parcourue par le trait (blocs).",
            Material.SPYGLASS, 30, 10, 60, 5, 10, "BL.", false);

    @Override
    public String getName() { return "Expelliarmus"; }

    @Override
    public String getDescription() {
        return "Un trait écarlate désarme la première cible touchée : plus de sorts, de coups ni de tirs pendant quelques secondes.";
    }

    @Override
    public int getCooldownTicks() { return 20 * 15; }

    @Override
    public int getUnlockLevels() { return 5; }

    @Override
    public Type getType() { return Type.CONTROL; }

    @Override
    public List<SpellParam> params() {
        return List.of(DURATION, RANGE);
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        LivingEntity target = Targeting.boltTarget(caster, RANGE.value(this), 6);
        if (target != null) view.glow(target);
    }

    @Override
    public boolean cast(Player player) {
        World world = player.getWorld();
        SpellFx.sound(player.getLocation(), "spell.expelliarmus", 1f, 1f);
        world.spawnParticle(Particle.DUST, player.getEyeLocation().add(player.getLocation().getDirection()), 12,
                0.1, 0.1, 0.1, 0, new Particle.DustOptions(TRAIL, 1.4f));

        int ticks = DURATION.ticks(this);
        SpellBolt.fire(player, "fx/expelliarmus", 0.45f, SPEED, RANGE.value(this), TRAIL,
                (target, at) -> hit(player, target, at, ticks),
                (at, why) -> world.spawnParticle(Particle.DUST, at, 10, 0.15, 0.15, 0.15, 0,
                        new Particle.DustOptions(TRAIL, 1f)));
        return true;
    }

    private void hit(Player caster, LivingEntity target, Location at, int ticks) {
        World w = target.getWorld();
        Location chest = target.getLocation().add(0, target.getHeight() * 0.6, 0);
        w.spawnParticle(Particle.FLASH, at, 1, 0, 0, 0, 0, Color.fromRGB(255, 120, 90));
        w.spawnParticle(Particle.DUST, chest, 25, 0.3, 0.4, 0.3, 0, new Particle.DustOptions(TRAIL, 1.3f));
        SpellFx.sound(at, "spell.expelliarmus_hit", 1.2f, 1f);

        // Immunisé aux contrôles : ni désarmé, ni poussé
        if (target instanceof Player p && ControlImmunity.isImmune(p)) {
            w.spawnParticle(Particle.END_ROD, chest, 15, 0.3, 0.4, 0.3, 0.05);
            return;
        }

        // L'objet tenu « saute » des mains (seulement visuel : il reste dans l'inventaire)
        ItemStack held = target.getEquipment() == null ? null : target.getEquipment().getItemInMainHand();
        if (held != null && !held.getType().isAir())
            w.spawnParticle(Particle.ITEM, chest, 14, 0.2, 0.3, 0.2, 0.15, held);

        Vector push = target.getLocation().toVector().subtract(caster.getLocation().toVector()).setY(0);
        if (push.lengthSquared() > 1e-4) target.setVelocity(target.getVelocity().add(push.normalize().multiply(0.35).setY(0.2)));

        if (target instanceof Player p) {
            Effect.DISARMED.apply(p, ticks);
            ControlImmunity.controlled(p, ticks);
            GamePlayerInteracts.tag(p, caster);
            // Recharge vanilla des objets tenus : clic droit impossible, la pointe de la baguette s'éteint
            ItemStack main = p.getInventory().getItemInMainHand(), off = p.getInventory().getItemInOffHand();
            if (!main.getType().isAir()) p.setCooldown(main.getType(), Math.max(p.getCooldown(main.getType()), ticks));
            if (!off.getType().isAir()) p.setCooldown(off.getType(), Math.max(p.getCooldown(off.getType()), ticks));
            if (p.isHandRaised()) p.clearActiveItem();
            SpellHud.flash(p, Component.text("Expelliarmus ! Vous êtes désarmé", TextColor.color(255, 95, 70)));
        } else if (target instanceof Mob mob) {
            mob.setTarget(null);
        }
    }

    // ── Désarmé / stupéfixé : ni coup, ni tir, ni objet ──────────────────────

    /** Aucun coup porté ; ce qui est déjà lancé (sort, flèche, ombre) blesse encore. */
    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onAttack(PrePlayerAttackEntityEvent e) {
        if (Effect.isDisarmed(e.getPlayer())) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onShoot(EntityShootBowEvent e) {
        if (e.getEntity() instanceof Player p && Effect.isDisarmed(p)) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onLaunch(ProjectileLaunchEvent e) {
        if (e.getEntity().getShooter() instanceof Player p && Effect.isDisarmed(p)) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOW)
    public void onUse(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_AIR && e.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        if (!Effect.isDisarmed(e.getPlayer())) return;
        e.setUseItemInHand(Event.Result.DENY);
    }
}
