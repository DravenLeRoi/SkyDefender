package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.Shield;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.*;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.entity.WitherSkull;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.ExplosionPrimeEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

public class AvadaKedavra implements Spell, Listener {

    private static final NamespacedKey AVADA_KEY =
            new NamespacedKey(SkyDefender.inst, "avada_skull");

    private static final NamespacedKey CURSE_KEY =
            new NamespacedKey(SkyDefender.inst, "avada_curse");

    /** Rayon de la malédiction autour de l'impact (blocs). */
    private static final double IMPACT_RADIUS = 5;

    /** Crânes en vol : de quoi arrêter le sort dont chacun fait partie. */
    private static final Map<UUID, Runnable> flying = new HashMap<>();

    /** Vie maximale actuellement retirée à chaque joueur maudit */
    private static final Map<UUID, Double> cursed = new HashMap<>();

    /** Nombre de passages (toutes les 5 ticks) entre deux regains d'un cœur : 5 secondes */
    private static final int REGEN_STEPS = 20;

    @Override
    public String getName() { return "Avada Kedavra"; }

    @Override
    public String getDescription() { return "Lance trois crânes de Wither qui tournoient avant d'exploser au premier impact. Les ennemis touchés subissent une malédiction réduisant leur santé maximale de 25 %. Elle revient lentement, mais les cœurs perdus restent vides."; }

    @Override
    public int getCooldownTicks() { return 20 * 35; }

    @Override
    public int getUnlockLevels() {
        return 12;
    }

    @Override
    public Type getType() { return Type.OFFENSIVE; }

    @Override
    public boolean cast(Player player) {
        Location loc = player.getEyeLocation();
        World world = player.getWorld();

        SpellFx.sound(loc, "spell.avada_kedavra", 1.2f, 1f);
        world.spawnParticle(Particle.SOUL_FIRE_FLAME, loc.clone().add(loc.getDirection()), 20, 0.15, 0.15, 0.15, 0.06);

        Vector dir    = player.getLocation().getDirection().normalize().clone();
        Vector perp1  = dir.getCrossProduct(new Vector(0, 1, 0)).normalize().clone();
        Vector perp2  = dir.getCrossProduct(perp1).normalize().clone();
        Location origin = player.getEyeLocation().clone();

        List<WitherSkull> skulls = new ArrayList<>();
        // Crânes 3D du pack (fx/avada_kedavra) : les crânes de Wither restent pour les collisions mais sont cachés
        List<ItemDisplay> faces = new ArrayList<>();
        for (int i = 0; i < 3; i++) {
            WitherSkull skull = world.spawn(loc, WitherSkull.class, s -> {
                s.setShooter(player);
                s.setVisibleByDefault(false);
                s.setCharged(false);
                s.setYield(0);
                s.setVelocity(dir.clone());
                s.getPersistentDataContainer().set(AVADA_KEY, PersistentDataType.BOOLEAN, true);
            });
            skulls.add(skull);
            ItemDisplay face = SpellFx.spawn(loc, "fx/avada_kedavra",
                    SpellFx.t(new org.joml.Vector3f(), SpellFx.faceZ(dir), new org.joml.Vector3f(0.05f)));
            face.setTeleportDuration(1);
            SpellFx.animate(face, SpellFx.t(new org.joml.Vector3f(), SpellFx.faceZ(dir), new org.joml.Vector3f(0.85f)), 3);
            faces.add(face);
        }

        // Le premier impact, quel qu'il soit, emporte les trois crânes
        Runnable stop = () -> {
            for (WitherSkull s : skulls) {
                flying.remove(s.getUniqueId());
                if (!s.isDead()) s.remove();
            }
            faces.forEach(SpellFx::remove);
        };
        skulls.forEach(s -> flying.put(s.getUniqueId(), stop));

        new BukkitRunnable() {

            int ticks = 0;
            Location prevCenter = origin.clone();

            private void end() {
                stop.run();
                cancel();
            }

            @Override
            public void run() {
                if (!player.isOnline() || skulls.stream().anyMatch(WitherSkull::isDead)) {
                    end();
                    return;
                }

                double radius   = 0.8;
                double rotSpeed = 0.25;
                double speed    = 1;

                Location center = origin.clone().add(dir.clone().multiply(3 + ticks * speed));

                Vector step = center.toVector().subtract(prevCenter.toVector());
                double stepLength = step.length();

                if (stepLength > 0) {
                    RayTraceResult ray = world.rayTraceBlocks(
                            prevCenter,
                            step.clone().normalize(),
                            stepLength,
                            FluidCollisionMode.NEVER,
                            true
                    );
                    Location hitLoc = ray != null && ray.getHitBlock() != null ? ray.getHitPosition().toLocation(world) : null;

                    // Paroi d'un dôme de Protego Maxima, ou bouclier du château : le sort s'y brise, sans maudire personne
                    Location reached = hitLoc != null ? hitLoc : center;
                    if (ProtegoMaxima.crosses(prevCenter, reached) || Shield.separates(prevCenter, reached)) {
                        explode(prevCenter);
                        end();
                        return;
                    }

                    if (hitLoc != null) {
                        impact(player, hitLoc);
                        end();
                        return;
                    }
                }

                prevCenter = center.clone();

                for (int i = 0; i < skulls.size(); i++) {
                    WitherSkull skull = skulls.get(i);

                    double angle = ticks * rotSpeed + (2 * Math.PI / 3) * i;

                    Location target = center.clone()
                            .add(perp1.clone().multiply(Math.cos(angle) * radius))
                            .add(perp2.clone().multiply(Math.sin(angle) * radius));

                    Vector velocity = target.toVector()
                            .subtract(skull.getLocation().toVector())
                            .multiply(0.5)
                            .add(dir.clone().multiply(0.3));

                    skull.setVelocity(velocity);

                    if (i < faces.size() && faces.get(i).isValid()) faces.get(i).teleport(skull.getLocation());
                    world.spawnParticle(Particle.SOUL,  skull.getLocation(), 2, 0.1, 0.1, 0.1, 0);
                    world.spawnParticle(Particle.DUST, skull.getLocation(), 2, 0.12, 0.12, 0.12, 0,
                            new Particle.DustOptions(Color.fromRGB(124, 245, 138), 1.1f));
                    world.spawnParticle(Particle.SMOKE, skull.getLocation(), 1, 0,   0,   0,   0);
                }

                ticks++;
                if (ticks >= 80) {
                    explode(center);
                    end();
                }
            }
        }.runTaskTimer(SkyDefender.inst, 0, 1);

        return true;
    }

    /** Impact sur le décor ou une créature : les ennemis proches sont maudits (pas si le lanceur a mis la Cape entre-temps). */
    private void impact(Player caster, Location at) {
        explode(at);
        if (Relics.attackBlocked(caster)) return;
        for (Player p : at.getWorld().getNearbyPlayers(at, IMPACT_RADIUS)) {
            if (!Targeting.within(p, at, IMPACT_RADIUS) || !Targeting.canAffect(caster, p)) continue;
            GamePlayerInteracts.tag(p, caster);
            bleed(p);
        }
    }

    private static boolean isSkull(org.bukkit.entity.Entity e) {
        return e instanceof WitherSkull s && s.getPersistentDataContainer().has(AVADA_KEY, PersistentDataType.BOOLEAN);
    }

    private static void stop(WitherSkull skull) {
        Runnable stop = flying.get(skull.getUniqueId());
        if (stop != null) stop.run();
        else if (!skull.isDead()) skull.remove();
    }

    /**
     * Intercepte les dégâts vanilla causés par une tête de wither du sort, et applique la malédiction à la place. Une
     * créature (ou un cadre…) ne prend rien : le sort s'arrête sur elle comme sur un mur (voir onSkullBlast).
     */
    @EventHandler
    public void onSkullHit(EntityDamageByEntityEvent e) {
        if (!isSkull(e.getDamager())) return;
        WitherSkull skull = (WitherSkull) e.getDamager();
        e.setCancelled(true);
        if (!(e.getEntity() instanceof Player target)) return;

        stop(skull);

        // Allié ou cible protégée (PvP inactif, spectateur…), lanceur passé sous la Cape : le crâne se dissipe sans effet
        if (skull.getShooter() instanceof Player shooter
                && (!Targeting.canAffect(shooter, target) || Relics.attackBlocked(shooter))) return;

        explode(target.getLocation());
        if (skull.getShooter() instanceof Player shooter) GamePlayerInteracts.tag(target, shooter);
        bleed(target);
    }

    /** Un crâne touche autre chose qu'un joueur : jamais d'explosion de Minecraft (elle casse le décor), l'impact du sort. */
    @EventHandler
    public void onSkullBlast(ExplosionPrimeEvent e) {
        if (!isSkull(e.getEntity())) return;
        WitherSkull skull = (WitherSkull) e.getEntity();
        e.setCancelled(true);
        if (skull.isDead()) return;   // joueur touché, ou crâne arrêté par une protection
        Location at = skull.getLocation();
        if (skull.getShooter() instanceof Player caster) impact(caster, at);
        else explode(at);
        stop(skull);
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        clearCurse(e.getPlayer());
    }

    /** La malédiction ne survit pas à la mort : ni saignement de spectateur, ni vie maximale amputée au retour. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDeath(PlayerDeathEvent e) {
        clearCurse(e.getPlayer());
    }

    /** Sécurité : retire une malédiction restée sur le joueur après un arrêt brutal du serveur */
    @EventHandler
    public void onJoin(PlayerJoinEvent e) {
        removeCurseModifier(e.getPlayer());
    }

    public void explode(Location loc) {
        World world = loc.getWorld();

        world.spawnParticle(Particle.EXPLOSION,  loc, 5,  0.5, 0.5, 0.5, 0);
        world.spawnParticle(Particle.SOUL,        loc, 40, 1.5, 1.5, 1.5, 0.05);
        world.spawnParticle(Particle.SMOKE,       loc, 30, 0.8, 0.8, 0.8, 0.05);
        world.spawnParticle(Particle.EXPLOSION_EMITTER, loc, 1, 0, 0, 0, 0);

        SpellFx.sound(loc, "spell.avada_kedavra_impact", 1.5f, 1f);
        // Éclat vert qui gonfle puis s'éteint
        ItemDisplay flash = SpellFx.spawn(loc, "fx/avada_eclat", SpellFx.scale(0.3f));
        SpellFx.animate(flash, SpellFx.t(new org.joml.Vector3f(), SpellFx.yaw(90), new org.joml.Vector3f(3.2f)), 4);
        SpellFx.shrinkAndRemove(flash, 5, 6);
    }

    /**
     * Malédiction : retire 25 % de la vie maximale, qui revient ensuite d'un cœur toutes les 5 secondes.
     * La vie perdue, elle, ne revient pas (voulu : pas de régénération naturelle).
     */
    public void bleed(Player p) {
        UUID uuid = p.getUniqueId();
        // Preneur du drapeau brûlé par le décor : sans ça, le délai d'invulnérabilité avalerait ce petit coup
        if (fr.dravenleroi.skydefender.game.Flag.isCapturing(p)) p.setNoDamageTicks(0);
        p.damage(0.001);

        // Déjà maudit : pas de cumul
        if (cursed.containsKey(uuid)) return;

        AttributeInstance maxHealth = p.getAttribute(Attribute.MAX_HEALTH);
        if (maxHealth == null) return;

        setCurse(p, maxHealth.getValue() * 0.25);
        if (p.getHealth() > maxHealth.getValue()) p.setHealth(maxHealth.getValue());

        new BukkitRunnable() {
            int tick = 0;

            @Override
            public void run() {
                Double missing = cursed.get(uuid);

                // Malédiction déjà levée ailleurs (déconnexion, mort, fin de partie)
                if (missing == null || !p.isOnline()) {
                    cancel();
                    return;
                }

                if (p.isDead() || p.getGameMode() == GameMode.SPECTATOR) {
                    clearCurse(p);
                    cancel();
                    return;
                }

                tick++;
                if (tick >= REGEN_STEPS) {
                    tick = 0;

                    if (missing - 2 <= 0) {
                        clearCurse(p);
                        cancel();
                        return;
                    }

                    setCurse(p, missing - 2);
                }

                // Sous la Cape d'invisibilité, le sang ne trahit pas sa place
                if (Relics.isCloaked(p)) return;

                p.getWorld().spawnParticle(Particle.DUST,
                        p.getLocation().add(0, 1, 0), 5, 0.3, 0.5, 0.3, 0,
                        new Particle.DustOptions(Color.fromRGB(180, 0, 0), 1f));

                p.getWorld().spawnParticle(Particle.DAMAGE_INDICATOR,
                        p.getLocation().add(0, 1, 0), 3, 0.3, 0.5, 0.3, 0.05);

                p.getWorld().spawnParticle(Particle.BLOCK,
                        p.getLocation().add(0, 1, 0), 5, 0.3, 0.5, 0.3, 0.1,
                        Material.REDSTONE_BLOCK.createBlockData());

                p.getWorld().spawnParticle(Particle.BLOCK,
                        p.getLocation().add(0, 1, 0), 5, 0.3, 0.5, 0.3, 0.1,
                        Material.BONE_BLOCK.createBlockData());
            }
        }.runTaskTimer(SkyDefender.inst, 0, 5);
    }

    // ── Malédiction : un modificateur d'attribut, retirable proprement à tout moment ──

    private static void setCurse(Player p, double missing) {
        removeCurseModifier(p);

        AttributeInstance maxHealth = p.getAttribute(Attribute.MAX_HEALTH);
        if (maxHealth != null)
            maxHealth.addModifier(new AttributeModifier(CURSE_KEY, -missing, AttributeModifier.Operation.ADD_NUMBER));

        cursed.put(p.getUniqueId(), missing);
    }

    /** Lève la malédiction de ce joueur (mort, retour par la Pierre philosophale, lobby). */
    public static void clearCurse(Player p) {
        removeCurseModifier(p);
        cursed.remove(p.getUniqueId());
    }

    private static void removeCurseModifier(Player p) {
        AttributeInstance maxHealth = p.getAttribute(Attribute.MAX_HEALTH);
        if (maxHealth == null) return;

        maxHealth.getModifiers().stream()
                .filter(m -> m.getKey().equals(CURSE_KEY))
                .findFirst()
                .ifPresent(maxHealth::removeModifier);
    }

    /** Lève toutes les malédictions (début et fin de partie, arrêt) */
    public static void resetAll() {
        for (Player p : Bukkit.getOnlinePlayers())
            removeCurseModifier(p);
        cursed.clear();
    }
}
