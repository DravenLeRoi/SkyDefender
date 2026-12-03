package fr.dravenleroi.skydefender.game.spells;

import com.destroystokyo.paper.event.player.PlayerJumpEvent;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.effects.NoJump;
import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellBolt;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.game.spells.system.SpellParam;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.game.spells.system.Tunable;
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
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerMoveEvent;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;

import java.util.List;

/**
 * Stupéfix : un trait rouge (fx/stupefix) étourdit la première cible ennemie touchée. Un joueur stupéfixé (effet
 * STUNNED) ne peut plus se déplacer (il peut tourner la tête et tomber), ni sauter, ni lancer de sorts, frapper ou
 * tirer ; des étoiles tournent au-dessus de sa tête. Aperçu : la cible visée brille.
 */
public class Stupefix implements Spell, Tunable, Aimable, Listener {

    private static final double SPEED = 1.6;
    private static final Color TRAIL = Color.fromRGB(255, 60, 110);

    private static final SpellParam DURATION = new SpellParam("duration", "DURÉE", "Durée de l'étourdissement",
            "Secondes pendant lesquelles la cible reste immobilisée, sans pouvoir lancer de sorts ni frapper.",
            Material.CLOCK, 2, 0.5, 6, 0.5, 1, "S", true);
    private static final SpellParam RANGE = new SpellParam("range", "PORTÉE", "Portée",
            "Distance maximale parcourue par le trait (blocs).",
            Material.SPYGLASS, 30, 10, 60, 5, 10, "BL.", false);

    @Override
    public String getName() { return "Stupéfix"; }

    @Override
    public String getDescription() {
        return "Un trait rouge étourdit la première cible touchée : immobilisée, sans sorts ni coups pendant un court instant.";
    }

    @Override
    public int getCooldownTicks() { return 20 * 20; }

    @Override
    public int getUnlockLevels() { return 6; }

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
        SpellFx.sound(player.getLocation(), "spell.stupefix", 1f, 1f);
        world.spawnParticle(Particle.DUST, player.getEyeLocation().add(player.getLocation().getDirection()), 12,
                0.1, 0.1, 0.1, 0, new Particle.DustOptions(TRAIL, 1.4f));

        int ticks = DURATION.ticks(this);
        SpellBolt.fire(player, "fx/stupefix", 0.45f, SPEED, RANGE.value(this), TRAIL,
                (target, at) -> hit(player, target, at, ticks),
                (at, why) -> world.spawnParticle(Particle.DUST, at, 10, 0.15, 0.15, 0.15, 0,
                        new Particle.DustOptions(TRAIL, 1f)));
        return true;
    }

    private void hit(Player caster, LivingEntity target, Location at, int ticks) {
        World w = target.getWorld();
        w.spawnParticle(Particle.FLASH, at, 1, 0, 0, 0, 0, Color.fromRGB(255, 90, 140));
        w.spawnParticle(Particle.DUST, at, 30, 0.3, 0.4, 0.3, 0, new Particle.DustOptions(TRAIL, 1.4f));
        SpellFx.sound(at, "spell.stupefix_hit", 1.2f, 1f);

        if (target instanceof Player p) {
            if (fr.dravenleroi.skydefender.game.effects.ControlImmunity.isImmune(p)) {
                w.spawnParticle(Particle.END_ROD, at, 15, 0.3, 0.4, 0.3, 0.05);
                return;
            }
            Effect.STUNNED.apply(p, ticks);
            fr.dravenleroi.skydefender.game.effects.ControlImmunity.controlled(p, ticks);
            GamePlayerInteracts.tag(p, caster);
            if (p.isHandRaised()) p.clearActiveItem();
            SpellHud.flash(p, Component.text("Stupéfix ! Vous êtes étourdi", TextColor.color(255, 70, 120)));
        } else if (target instanceof Mob mob) {
            mob.setTarget(null);
        }
        // Même immobilisation que la glace d'Imobulus (sans saut), y compris pour les mannequins et les créatures
        // (chez un joueur, c'est l'effet STUNNED qui empêche de sauter)
        target.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, ticks, 10, false, false));
        if (!(target instanceof Player)) NoJump.hold(target, ticks);
        target.setVelocity(target.getVelocity().setX(0).setZ(0));

        // Étoiles qui tournent au-dessus de la tête
        SpellFx.repeat(ticks, 2, t -> {
            if (!target.isValid() || target.isDead()) return;
            if (target instanceof Player p && (!Effect.STUNNED.hasEffect(p) || Relics.isCloaked(p))) return;
            double a = t * 0.35;
            Location head = target.getLocation().add(0, target.getHeight() + 0.35, 0);
            for (int k = 0; k < 3; k++) {
                double ak = a + k * Math.PI * 2 / 3;
                w.spawnParticle(Particle.WAX_ON, head.clone().add(Math.cos(ak) * 0.45, 0, Math.sin(ak) * 0.45), 1, 0, 0, 0, 0);
            }
        });
    }

    /** Gelé ou stupéfixé : pas de saut, même si le client l'envoie. */
    @EventHandler(ignoreCancelled = true)
    public void onJump(PlayerJumpEvent e) {
        if (Effect.FROZEN.hasEffect(e.getPlayer()) || Effect.STUNNED.hasEffect(e.getPlayer())) e.setCancelled(true);
    }

    /** Stupéfixé : il peut tourner la tête et tomber, mais ni avancer ni monter. */
    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onMove(PlayerMoveEvent e) {
        if (!Effect.STUNNED.hasEffect(e.getPlayer())) return;
        Location from = e.getFrom(), to = e.getTo();
        if (from.getX() == to.getX() && from.getZ() == to.getZ() && to.getY() <= from.getY()) return;
        Location stay = from.clone();
        stay.setY(Math.min(from.getY(), to.getY()));
        stay.setYaw(to.getYaw());
        stay.setPitch(to.getPitch());
        e.setTo(stay);
    }
}
