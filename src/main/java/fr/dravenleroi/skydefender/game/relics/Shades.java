package fr.dravenleroi.skydefender.game.relics;

import fr.dravenleroi.skydefender.game.Borders;
import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.ores.Patronus;
import fr.dravenleroi.skydefender.game.spells.system.SpellDamage;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import io.papermc.paper.datacomponent.item.ResolvableProfile;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.SoundCategory;
import org.bukkit.World;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Mannequin;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.entity.Zombie;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.event.entity.EntityTargetEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.inventory.EntityEquipment;
import org.bukkit.inventory.ItemStack;
import org.bukkit.util.Vector;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Pierre de Résurrection : les ombres des morts. Un joueur tué par le porteur de la Pierre (éliminations
 * indirectes comprises) se relève en ombre à l'endroit de sa mort et combat pour le porteur un moment.
 *
 * L'ombre ne choisit jamais seule sa cible (les attaquants s'allient en secret et peuvent se trahir) : elle attaque
 * uniquement le joueur que le porteur combat (qu'il a frappé, ou qui l'a frappé, dans les 5 dernières secondes),
 * sinon elle le suit sans toucher à personne. Ses coups sont portés au nom du porteur (crédit des éliminations).
 *
 * Corps : un mannequin au skin de la victime (avec son équipement, pour l'image). Cerveau : un zombie invisible et
 * silencieux que le mannequin suit à chaque tick. Les coups reçus par le zombie passent sur le mannequin ; les
 * coups du zombie sont remplacés par ceux de l'ombre. Elle ne casse rien, ne prend pas le drapeau, se dissout à
 * la fin de sa durée, quand elle meurt, hors de la bordure, ou si le porteur meurt ou perd la Pierre.
 * Un joueur protégé par son Patronus la tient à distance (3 blocs).
 */
public final class Shades {

    private Shades() {}

    private static final TextColor SHADE = TextColor.color(0xB9A6E8);
    private static final int FIGHT_TICKS = 100;   // 5 s

    private static final class Shade {
        final UUID holder;
        final Mannequin body;
        final Zombie driver;
        final int end;

        Shade(UUID holder, Mannequin body, Zombie driver, int end) {
            this.holder = holder;
            this.body = body;
            this.driver = driver;
            this.end = end;
        }
    }

    private record Fight(UUID target, int tick) {}

    private static final List<Shade> shades = new ArrayList<>();
    /** Dernier adversaire de chaque porteur. */
    private static final Map<UUID, Fight> fights = new HashMap<>();
    /** Mort en cours : victime → porteur de la Pierre qui l'a tuée (relevé avant le traitement de la mort). */
    private static final Map<UUID, UUID> pending = new HashMap<>();
    private static int ticks;

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    private static int durationTicks(Player holder) {
        int s = Math.max(1, cfg().getInt("relics.resurrection-stone.shade-seconds", 15));
        if (holder.equals(Relics.master())) s *= 2;   // Maître de la Mort : ombres deux fois plus longues
        return s * 20;
    }

    // ── Apparition ───────────────────────────────────────────────────────────

    static void onDeathEarly(PlayerDeathEvent e) {
        if (!Relics.active() || !SkyDefender.game().isPvp()) return;
        Player holder = Relics.stoneHolder();
        if (holder == null) return;
        Player victim = e.getPlayer();
        if (holder.equals(GamePlayerInteracts.creditedKiller(e)))
            pending.put(victim.getUniqueId(), holder.getUniqueId());
    }

    static void onDeathLate(PlayerDeathEvent e) {
        UUID holderId = pending.remove(e.getPlayer().getUniqueId());
        if (holderId == null || e.isCancelled()) return;
        Player holder = Bukkit.getPlayer(holderId);
        if (holder == null || !holder.equals(Relics.stoneHolder())) return;
        Player victim = e.getPlayer();
        Location at = victim.getLocation();
        World w = at.getWorld();
        if (at.getY() < w.getMinHeight() + 1 || at.getBlock().getType() == Material.LAVA
                || !Borders.isInside(at, 0)) return;   // mort dans le vide, la lave, hors bordure : rien ne se relève
        spawn(holder, victim, at);
    }

    private static void spawn(Player holder, Player victim, Location at) {
        int max = Math.max(1, cfg().getInt("relics.resurrection-stone.max-shades", 2));
        List<Shade> mine = new ArrayList<>();
        for (Shade s : shades) if (s.holder.equals(holder.getUniqueId())) mine.add(s);
        while (mine.size() >= max) dissolve(mine.removeFirst(), true);

        double health = Math.max(2, cfg().getDouble("relics.resurrection-stone.shade-health", 20));
        World w = at.getWorld();
        EntityEquipment eq = victim.getEquipment();
        ItemStack[] armor = eq.getArmorContents().clone();
        ItemStack hand = eq.getItemInMainHand().clone();

        Zombie driver = w.spawn(at, Zombie.class, z -> {
            z.setPersistent(false);
            z.setRemoveWhenFarAway(false);
            z.setAdult();
            z.setShouldBurnInDay(false);
            z.setSilent(true);
            z.setInvisible(true);
            z.setCanPickupItems(false);
            z.setCanBreakDoors(false);
            z.getEquipment().clear();
            AttributeInstance speed = z.getAttribute(Attribute.MOVEMENT_SPEED);
            if (speed != null) speed.setBaseValue(0.3);
            AttributeInstance follow = z.getAttribute(Attribute.FOLLOW_RANGE);
            if (follow != null) follow.setBaseValue(32);
        });
        Mannequin body = w.spawn(at, Mannequin.class, m -> {
            m.setPersistent(false);
            m.setProfile(ResolvableProfile.resolvableProfile(victim.getPlayerProfile()));
            m.customName(Component.text("Ombre de " + victim.getName(), SHADE).decorate(TextDecoration.ITALIC));
            m.setCustomNameVisible(true);
            m.setDescription(Component.text("Pierre de Résurrection", TextColor.color(0x8A8D93)));
            m.setGlowing(true);
            m.setGravity(false);
            m.setImmovable(true);
            AttributeInstance maxHp = m.getAttribute(Attribute.MAX_HEALTH);
            if (maxHp != null) maxHp.setBaseValue(health);
            m.setHealth(health);
            // Pas de setDropChance : le serveur le refuse pour un mannequin (ses objets sont retirés par onEntityDeath)
            EntityEquipment me = m.getEquipment();
            me.setArmorContents(armor);
            me.setItemInMainHand(hand);
        });
        shades.add(new Shade(holder.getUniqueId(), body, driver, ticks + durationTicks(holder)));

        Location c = at.clone().add(0, 1, 0);
        w.spawnParticle(Particle.SOUL, c, 30, 0.5, 0.8, 0.5, 0.05);
        w.spawnParticle(Particle.SCULK_SOUL, c, 15, 0.4, 0.8, 0.4, 0.04);
        w.spawnParticle(Particle.CLOUD, c, 15, 0.6, 0.5, 0.6, 0.02);
        playAt(at, "relic.resurrect", Sound.PARTICLE_SOUL_ESCAPE);
        fr.dravenleroi.skydefender.Msg.send(holder, fr.dravenleroi.skydefender.Msg.Tag.RELIC,
                Component.text("L'ombre de " + victim.getName() + " se relève et combat à vos côtés.", SHADE));
    }

    // ── Suivi (chaque tick, reliques actives) ────────────────────────────────

    static void tick(int now) {
        ticks = now;
        if (shades.isEmpty()) return;
        Player stone = Relics.stoneHolder();
        for (Iterator<Shade> it = shades.iterator(); it.hasNext(); ) {
            Shade s = it.next();
            Player holder = Bukkit.getPlayer(s.holder);
            if (holder == null || !holder.equals(stone) || ticks >= s.end || !s.body.isValid() || !s.driver.isValid()
                    || s.driver.getWorld() != holder.getWorld()
                    || !Borders.isInside(s.driver.getLocation(), 0)) {
                it.remove();
                dissolve(s, false);
                continue;
            }
            steer(s, holder);
            Location l = s.driver.getLocation();
            s.body.teleport(l);
            s.body.setFallDistance(0);
            // Jamais en feu : le porteur est un zombie (soleil), et ses flammes se verraient malgré son invisibilité
            if (s.driver.getFireTicks() > 0) s.driver.setFireTicks(0);
            if (s.body.getFireTicks() > 0) s.body.setFireTicks(0);
            World w = l.getWorld();
            if (ticks % 3 == 0) w.spawnParticle(Particle.SOUL, l.clone().add(0, 1, 0), 1, 0.25, 0.5, 0.25, 0.01);
            if (ticks % 6 == 0) w.spawnParticle(Particle.SMOKE, l.clone().add(0, 0.2, 0), 2, 0.2, 0.05, 0.2, 0.01);
        }
    }

    /** Cible = l'adversaire actuel du porteur ; sinon l'ombre le suit. Les Patronus la repoussent. */
    private static void steer(Shade s, Player holder) {
        Zombie z = s.driver;
        Player target = currentTarget(holder);
        if (target != null && !Relics.isCloaked(target) && target.getLocation().distanceSquared(z.getLocation()) < 32 * 32) {
            if (z.getTarget() != target) z.setTarget(target);
        } else {
            if (z.getTarget() != null) z.setTarget(null);
            double d = holder.getLocation().distanceSquared(z.getLocation());
            if (d > 24 * 24) z.teleport(holder.getLocation());
            else if (d > 9) z.getPathfinder().moveTo(holder, 1.2);
        }
        for (Player p : z.getWorld().getNearbyPlayers(z.getLocation(), 3)) {
            if (!Patronus.isActive(p)) continue;
            Vector away = z.getLocation().toVector().subtract(p.getLocation().toVector()).setY(0);
            if (away.lengthSquared() < 1e-4) away = new Vector(1, 0, 0);
            z.setVelocity(away.normalize().multiply(0.6).setY(0.2));
            if (z.getTarget() == p) z.setTarget(null);
        }
    }

    private static Player currentTarget(Player holder) {
        Fight f = fights.get(holder.getUniqueId());
        if (f == null || ticks - f.tick() > FIGHT_TICKS) return null;
        Player t = Bukkit.getPlayer(f.target());
        if (t == null || t.isDead() || t.getWorld() != holder.getWorld() || Patronus.isActive(t)
                || !Targeting.canAffect(holder, t)) return null;
        return t;
    }

    private static void dissolve(Shade s, boolean replaced) {
        shades.remove(s);
        if (s.body.isValid()) {
            Location c = s.body.getLocation().add(0, 1, 0);
            c.getWorld().spawnParticle(Particle.SOUL, c, 20, 0.4, 0.8, 0.4, 0.04);
            c.getWorld().spawnParticle(Particle.LARGE_SMOKE, c, 10, 0.3, 0.6, 0.3, 0.02);
            c.getWorld().playSound(c, Sound.PARTICLE_SOUL_ESCAPE, SoundCategory.HOSTILE, 1f, replaced ? 1.4f : 0.8f);
            s.body.remove();
        }
        if (s.driver.isValid()) s.driver.remove();
    }

    public static void clearAll() {
        for (Shade s : new ArrayList<>(shades)) dissolve(s, false);
        shades.clear();
        fights.clear();
        pending.clear();
    }

    // ── Évènements ───────────────────────────────────────────────────────────

    private static Shade byDriver(Entity e) {
        if (!(e instanceof Zombie)) return null;
        for (Shade s : shades) if (s.driver.equals(e)) return s;
        return null;
    }

    /** Cette entité est le porteur invisible d'une ombre. */
    static boolean isDriver(Entity e) {
        return byDriver(e) != null;
    }

    private static Shade byBody(Entity e) {
        if (!(e instanceof Mannequin)) return null;
        for (Shade s : shades) if (s.body.equals(e)) return s;
        return null;
    }

    /** Cette entité est le corps ou le porteur invisible d'une ombre. */
    static boolean isPart(Entity e) {
        return byBody(e) != null || byDriver(e) != null;
    }

    /** Cette entité (corps ou porteur invisible) est une ombre au service de ce joueur : ses sorts l'épargnent. */
    public static boolean ownedBy(Entity e, Player p) {
        Shade s = byBody(e);
        if (s == null) s = byDriver(e);
        return s != null && s.holder.equals(p.getUniqueId());
    }

    private static Player attackerOf(EntityDamageByEntityEvent e) {
        if (e.getDamager() instanceof Player p) return p;
        if (e.getDamager() instanceof Projectile pr && pr.getShooter() instanceof Player p) return p;
        return null;
    }

    static void onFight(EntityDamageByEntityEvent e) {
        if (!(e.getEntity() instanceof Player victim)) return;
        Player attacker = attackerOf(e);
        if (attacker == null || attacker.equals(victim)) return;
        // Le coup d'une ombre n'entretient pas le combat : seuls comptent ceux du porteur et ceux qu'il reçoit
        if (SpellDamage.isShade(attacker)) return;
        Player holder = Relics.stoneHolder();
        if (holder == null) return;
        if (attacker.equals(holder)) fights.put(holder.getUniqueId(), new Fight(victim.getUniqueId(), ticks));
        else if (victim.equals(holder)) fights.put(holder.getUniqueId(), new Fight(attacker.getUniqueId(), ticks));
    }

    static void onDamage(EntityDamageEvent e) {
        if (shades.isEmpty()) return;
        Entity hurt = e.getEntity();

        // Le porteur invisible ne prend rien : les coups passent sur le corps
        Shade driven = byDriver(hurt);
        if (driven != null) {
            e.setCancelled(true);
            if (e instanceof EntityDamageByEntityEvent be && driven.body.isValid()) {
                Player attacker = attackerOf(be);
                if (attacker != null && attacker.getUniqueId().equals(driven.holder)) return;
                driven.body.damage(e.getDamage(), be.getDamageSource());
            }
            return;
        }

        // Le corps ne craint que les coups (pas les chutes, l'étouffement…), et jamais ceux de son maître
        Shade body = byBody(hurt);
        if (body != null) {
            if (!(e instanceof EntityDamageByEntityEvent be)) {
                if (e.getCause() != EntityDamageEvent.DamageCause.BLOCK_EXPLOSION) e.setCancelled(true);
                return;
            }
            Player attacker = attackerOf(be);
            if (attacker != null && attacker.getUniqueId().equals(body.holder)) e.setCancelled(true);
            return;
        }

        // Coup de l'ombre : remplacé par un coup porté au nom du porteur de la Pierre
        if (e instanceof EntityDamageByEntityEvent be) {
            Shade striker = byDriver(be.getDamager());
            if (striker == null) return;
            e.setCancelled(true);
            Player holder = Bukkit.getPlayer(striker.holder);
            if (holder == null || !(hurt instanceof Player target) || !target.equals(currentTarget(holder))) return;
            double dmg = Math.max(0, cfg().getDouble("relics.resurrection-stone.shade-damage", 4));
            if (striker.body.isValid()) striker.body.swingMainHand();
            Location from = striker.driver.getLocation();
            Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
                if (target.isValid() && !target.isDead() && holder.isOnline()) SpellDamage.shade(target, dmg, holder, from);
            });
        }
    }

    /** Le zombie n'attaque que la cible voulue (jamais un autre joueur, une créature, ni son maître). */
    static void onTarget(EntityTargetEvent e) {
        Shade s = byDriver(e.getEntity());
        if (s == null) return;
        Player holder = Bukkit.getPlayer(s.holder);
        Entity want = holder == null ? null : currentTarget(holder);
        if (e.getTarget() != null && !e.getTarget().equals(want)) e.setCancelled(true);
    }

    static void onEntityDeath(EntityDeathEvent e) {
        Shade s = byBody(e.getEntity());
        if (s == null) s = byDriver(e.getEntity());
        if (s == null) return;
        e.getDrops().clear();
        e.setDroppedExp(0);
        dissolve(s, false);
    }

    private static void playAt(Location l, String event, Sound fallback) {
        if (SkyDefender.packActive())
            l.getWorld().playSound(l, "skydefender:" + event, SoundCategory.PLAYERS, 1f, 1f);
        else
            l.getWorld().playSound(l, fallback, SoundCategory.PLAYERS, 1f, 1f);
    }
}
