package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LargeFireball;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.ExplosionPrimeEvent;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Boule du Phénix : une boule de feu 3D (fx/boule_du_phenix) file tout droit en laissant une traînée de braises,
 * puis explose (sphère de feu fx/phenix_explosion, onde de choc fx/phenix_onde au sol).
 *
 * Le projectile vanilla (LargeFireball) reste là pour la physique et les collisions, mais il est caché à tous
 * les joueurs ; son explosion vanilla est remplacée par la nôtre, qui ne casse aucun bloc et n'allume aucun
 * feu tant que le PvP n'est pas actif.
 */
public class Fireball implements Spell, Listener {

    private static final NamespacedKey KEY = new NamespacedKey(SkyDefender.inst, "phenix_fireball");
    private static final float POWER = 3f;
    private static final int MAX_LIFE_TICKS = 20 * 8;

    /** Boule visible qui suit chaque projectile */
    private static final Map<UUID, ItemDisplay> visuals = new HashMap<>();

    /** Arrêt du plugin (les boules elles-mêmes sont retirées par SpellFx). */
    public static void reset() {
        visuals.clear();
    }

    @Override
    public String getName() { return "Boule du Phénix"; }

    @Override
    public String getDescription() {
        return "Lance une puissante boule de feu qui explose à l'impact et embrase la zone environnante.";
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 12;
    }

    @Override
    public int getUnlockLevels() {
        return 6;
    }

    @Override
    public Type getType() {
        return Type.OFFENSIVE;
    }

    @Override
    public boolean cast(Player player) {
        Vector dir = player.getLocation().getDirection().normalize();
        World world = player.getWorld();

        LargeFireball fireball = player.launchProjectile(LargeFireball.class, dir.clone().multiply(2));
        fireball.setDirection(dir.clone().multiply(2));
        fireball.setYield(POWER);
        fireball.setIsIncendiary(true);
        fireball.setShooter(player);
        fireball.setGravity(false);
        fireball.setVisibleByDefault(false);  // on ne voit que notre modèle 3D
        fireball.getPersistentDataContainer().set(KEY, PersistentDataType.BOOLEAN, true);

        // Modèle 3D : traînée (+z du modèle) à l'opposé du vol
        Location start = fireball.getLocation();
        Quaternionf rot = SpellFx.faceZ(dir.clone().multiply(-1));
        ItemDisplay ball = SpellFx.spawn(start, "fx/boule_du_phenix",
                SpellFx.t(new Vector3f(), rot, new Vector3f(0.3f)));
        ball.setTeleportDuration(1);
        SpellFx.animate(ball, SpellFx.t(new Vector3f(), rot, new Vector3f(1.6f)), 4);
        visuals.put(fireball.getUniqueId(), ball);

        SpellFx.sound(player.getLocation(), "spell.boule_du_phenix", 1f, 1f);
        world.spawnParticle(Particle.FLAME, player.getEyeLocation().add(dir), 25, 0.15, 0.15, 0.15, 0.08);
        world.spawnParticle(Particle.LAVA, player.getEyeLocation().add(dir), 4, 0.1, 0.1, 0.1, 0);

        final int[] age = {0};
        SkyDefender.inst.getServer().getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            if (!fireball.isValid() || age[0]++ > MAX_LIFE_TICKS) {
                if (fireball.isValid()) fireball.remove();
                ItemDisplay v = visuals.remove(fireball.getUniqueId());
                if (v != null) SpellFx.remove(v);
                task.cancel();
                return;
            }
            Location at = fireball.getLocation();
            ball.teleport(at);
            // Traînée : braises et fumée derrière la boule
            Location behind = at.clone().subtract(dir.clone().multiply(0.6));
            world.spawnParticle(Particle.FLAME, behind, 6, 0.18, 0.18, 0.18, 0.02);
            world.spawnParticle(Particle.SMALL_FLAME, behind, 4, 0.25, 0.25, 0.25, 0.01);
            world.spawnParticle(Particle.LARGE_SMOKE, behind.clone().subtract(dir), 2, 0.15, 0.15, 0.15, 0.01);
            if (age[0] % 3 == 0) world.spawnParticle(Particle.LAVA, behind, 1, 0.1, 0.1, 0.1, 0);
        }, 1L, 1L);

        return true;
    }

    /** Remplace l'explosion vanilla de nos boules de feu. */
    @EventHandler
    public void onPrime(ExplosionPrimeEvent e) {
        Entity entity = e.getEntity();
        if (!(entity instanceof LargeFireball fireball)) return;
        if (!fireball.getPersistentDataContainer().has(KEY, PersistentDataType.BOOLEAN)) return;

        e.setCancelled(true);
        Location loc = fireball.getLocation();
        Player caster = fireball.getShooter() instanceof Player p ? p : null;
        boolean stopped = fireball.isDead();   // déjà arrêtée, par une bulle de Protego
        fireball.remove();
        ItemDisplay v = visuals.remove(fireball.getUniqueId());
        if (v != null) SpellFx.remove(v);
        if (stopped) return;

        // Pas de dégâts au terrain avant le PvP (le créatif hors partie sert aux tests : terrain protégé aussi)
        boolean terrain = SkyDefender.game().isPlaying() && SkyDefender.game().isPvp()
                && (caster == null || caster.getGameMode() != GameMode.CREATIVE);
        loc.getWorld().createExplosion(loc, POWER, terrain, terrain, caster);

        impactVisual(loc);
    }

    private void impactVisual(Location loc) {
        World w = loc.getWorld();

        // Sphère de feu qui gonfle puis s'éteint
        ItemDisplay burst = SpellFx.spawn(loc, "fx/phenix_explosion", SpellFx.scale(0.4f));
        SpellFx.animate(burst, SpellFx.t(new Vector3f(), SpellFx.yaw(90), new Vector3f(4.2f)), 5);
        SpellFx.shrinkAndRemove(burst, 5, 8);

        // Onde de choc au sol (ou à hauteur de l'impact si on touche un mur en l'air)
        Location ground = SafeSpot.ground(loc, 0.04);
        Transformation small = SpellFx.grounded(0.5f, 0.1f);
        ItemDisplay wave = SpellFx.spawn(ground, "fx/phenix_onde", small);
        SpellFx.animate(wave, SpellFx.grounded(6.5f, 6.5f, 0.1f, SpellFx.yaw(45)), 10);
        SpellFx.shrinkAndRemove(wave, 4, 12);

        w.spawnParticle(Particle.EXPLOSION_EMITTER, loc, 1, 0, 0, 0, 0);
        w.spawnParticle(Particle.FLAME, loc, 120, 0.6, 0.6, 0.6, 0.35);
        w.spawnParticle(Particle.LAVA, loc, 20, 1.2, 0.8, 1.2, 0);
        w.spawnParticle(Particle.LARGE_SMOKE, loc, 40, 1.2, 1, 1.2, 0.08);
        SpellFx.sound(loc, "spell.boule_du_phenix_impact", 2f, 1f);
    }
}
