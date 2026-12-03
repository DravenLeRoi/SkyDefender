package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.dungeons.GuardSkins;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.GlowUtils;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Mannequin;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Player;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.scheduler.BukkitRunnable;

import java.util.ArrayList;
import java.util.List;

/**
 * Lumos : un orbe de lumière 3D (fx/lumos) s'allume au-dessus du lanceur ; pendant 5 secondes il voit en
 * surbrillance les joueurs et les créatures dans un rayon de 15 blocs. Aperçu : cercle doré de la zone éclairée au sol.
 */
public class Lumos implements Spell, Aimable {

    private static final int RADIUS = 15;
    private static final int DURATION = 20 * 5;

    @Override
    public String getName() {
        return "Lumos";
    }

    @Override
    public String getDescription() {
        return "Pendant 5 secondes, vous voyez en surbrillance les joueurs et les créatures à moins de 15 blocs, même à travers les murs.";
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 30;
    }

    @Override
    public Type getType() {
        return Type.DEFENSIVE;
    }

    @Override
    public int getUnlockLevels() {
        return 3;
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        Location feet = SafeSpot.ground(caster.getLocation(), 0.03);
        view.marker("zone", "fx/zone/or", feet, SpellFx.grounded(RADIUS, 0.1f));
    }

    private static Location orbSpot(Player p) {
        return p.getLocation().add(0, p.getHeight() + 0.9, 0);
    }

    /** Joueurs, créatures (et mannequins du camp d'entraînement) éclairés. */
    private static List<Entity> lit(Player caster) {
        List<Entity> out = new ArrayList<>();
        Location at = caster.getLocation();
        for (LivingEntity e : caster.getWorld().getNearbyLivingEntities(at, RADIUS)) {
            if (e.equals(caster) || !Targeting.within(e, at, RADIUS)) continue;
            if (e instanceof Player p) {
                if (p.getGameMode() != GameMode.SPECTATOR) out.add(p);
            } else if (e instanceof Mannequin || (e instanceof Mob && !e.isInvisible())) {
                out.add(e);
            } else if (e instanceof Mob) {
                // Gardien de donjon : le monstre est invisible, c'est son modèle 3D qui s'illumine
                for (Entity part : e.getPassengers())
                    if (part instanceof ItemDisplay && part.getScoreboardTags().contains(GuardSkins.TAG)) out.add(part);
            }
        }
        return out;
    }

    @Override
    public boolean cast(Player player) {
        SpellAim.clear(player);
        player.addPotionEffect(new PotionEffect(PotionEffectType.BLINDNESS, 20, 2, true, true));
        player.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, 6, 9, true, true));

        ItemDisplay orb = SpellFx.spawn(orbSpot(player), "fx/lumos", SpellFx.scale(0.05f));
        orb.setBillboard(Display.Billboard.CENTER);
        SpellFx.animate(orb, SpellFx.scale(1.3f), 4);
        SpellFx.animate(orb, SpellFx.scale(0.8f), 4, 6);
        SpellFx.sound(player.getLocation(), "spell.lumos");
        player.getWorld().spawnParticle(Particle.END_ROD, orbSpot(player), 40, 0.1, 0.1, 0.1, 0.25);

        // Onde de lumière qui balaie la zone éclairée
        Location feet = SafeSpot.ground(player.getLocation(), 0.04);
        ItemDisplay wave = SpellFx.spawn(feet, "fx/zone/or", SpellFx.grounded(0.5f, 0.1f));
        SpellFx.animate(wave, SpellFx.grounded(RADIUS, RADIUS, 0.1f, SpellFx.yaw(60)), 10);
        SpellFx.shrinkAndRemove(wave, 4, 14);

        List<Entity> glowing = new ArrayList<>();

        new BukkitRunnable() {
            int ticks = 0;

            @Override
            public void run() {
                boolean over = ticks >= DURATION || Targeting.gone(player);
                if (over) {
                    if (player.isOnline()) new ArrayList<>(glowing).forEach(ps -> GlowUtils.unapply(ps, player));
                    SpellFx.shrinkAndRemove(orb, 5, 1);
                    cancel();
                    return;
                }

                // Sous la Cape d'invisibilité, le sort continue mais l'orbe n'est visible que de lui
                boolean hidden = Relics.isCloaked(player);
                SpellFx.hide(orb, player, hidden);
                if (orb.isValid()) orb.teleport(orbSpot(player));
                if (ticks % 4 == 0 && !hidden)
                    player.getWorld().spawnParticle(Particle.END_ROD, orbSpot(player), 1, 0.25, 0.25, 0.25, 0.01);

                if (ticks % 5 == 0) {
                    List<Entity> targets = lit(player);

                    for (Entity ps : new ArrayList<>(glowing))
                        if (!targets.contains(ps)) {
                            glowing.remove(ps);
                            GlowUtils.unapply(ps, player);
                        }
                    for (Entity ps : targets) {
                        GlowUtils.apply(ps, player);
                        if (!glowing.contains(ps)) glowing.add(ps);
                    }
                }
                ticks++;
            }
        }.runTaskTimer(SkyDefender.inst, 0, 1);

        return true;
    }
}
