package fr.dravenleroi.skydefender.game.dungeons;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.Dungeons;
import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.Protego;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import io.papermc.paper.registry.RegistryAccess;
import io.papermc.paper.registry.RegistryKey;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.FluidCollisionMode;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.SoundCategory;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Display;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;
import org.joml.Matrix4f;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Compétences des chefs de donjon. Chacune s'annonce avant de frapper (marque rouge au sol, projectile qui grossit
 * dans la main du chef, message) : on l'évite en sortant de la marque ou en s'écartant de la trajectoire.
 *
 *   zone   une marque sous chaque joueur (trois au plus), puis l'effet surgit du sol ou tombe du ciel ;
 *   trait  un projectile lent, en ligne droite, visé une demi-seconde avant le tir ;
 *   ligne  une bande au sol devant le chef, puis l'effet la parcourt ;
 *   onde   un cercle autour du chef, puis la déflagration.
 *
 * Elles ne visent ni ne touchent les éliminés, les spectateurs et les joueurs en créatif, ne visent pas un joueur
 * sous la Cape d'invisibilité, ne cassent aucun bloc, et leurs dégâts passent par le chef : « dungeons.damage »
 * s'y applique comme à ses coups (PveSafety). Réglages : dungeons.skills, skill-damage, skill-cooldown.
 */
final class ChiefSkills {

    private ChiefSkills() {}

    private static final TextColor WARN = TextColor.color(0xFF7A5C);
    private static final double SIGHT = 16;

    private static final class Chief {
        final UUID id;
        final GuardData.Dungeon dungeon;
        int next, index;
        Cast cast;

        Chief(UUID id, GuardData.Dungeon dungeon, int next) {
            this.id = id;
            this.dungeon = dungeon;
            this.next = next;
            this.index = ThreadLocalRandom.current().nextInt(Math.max(1, dungeon.skills().size()));
        }
    }

    private static final Map<UUID, Chief> chiefs = new HashMap<>();
    /** Tout ce que les compétences ont affiché et pas encore retiré. */
    private static final Set<ItemDisplay> shown = new HashSet<>();

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    static void track(Mob m, GuardData.Dungeon d) {
        if (d.skills().isEmpty()) return;
        chiefs.put(m.getUniqueId(), new Chief(m.getUniqueId(), d, GuardSkins.now() + 60));
    }

    static void clear() {
        if (!chiefs.isEmpty()) GuardSkins.debug("nettoyage des compétences : " + status());
        for (Chief c : chiefs.values()) if (c.cast != null) c.cast.end();
        chiefs.clear();
        for (ItemDisplay d : shown) if (d.isValid()) d.remove();
        shown.clear();
    }

    static String status() {
        shown.removeIf(d -> !d.isValid());
        return chiefs.size() + " chefs, " + shown.size() + " effets de compétence";
    }

    static void tick(int now) {
        if (chiefs.isEmpty()) return;
        for (Iterator<Chief> it = chiefs.values().iterator(); it.hasNext(); ) {
            Chief c = it.next();
            if (!(Bukkit.getEntity(c.id) instanceof Mob m) || !m.isValid() || m.isDead()) {
                if (c.cast != null) c.cast.end();
                c.cast = null;
                // Parti avec un morceau de carte déchargé, il retrouvera ses compétences à son retour
                if (!Dungeons.tracked(c.id)) it.remove();
                continue;
            }
            if (c.cast != null) {
                if (c.cast.tick(m)) continue;
                c.cast.end();
                c.cast = null;
                double pause = Math.max(2, cfg().getDouble("dungeons.skill-cooldown"));
                c.next = now + (int) ((pause + ThreadLocalRandom.current().nextDouble(-1, 1.5)) * 20);
                continue;
            }
            if (now < c.next) continue;
            c.next = now + 20;
            if (!cfg().getBoolean("dungeons.skills")) continue;
            List<Player> targets = targets(m);
            if (targets.isEmpty()) continue;
            GuardData.Skill s = c.dungeon.skills().get(c.index++ % c.dungeon.skills().size());
            if (!GuardData.creatures.containsKey(s.model())) continue;
            c.cast = switch (s.type()) {
                case "zone" -> new Zone(s, m, targets);
                case "trait" -> new Bolt(s, m, targets.getFirst());
                case "ligne" -> new Line(s, m, targets.getFirst());
                default -> new Wave(s, m);
            };
            m.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, s.warn(), 5, true, false, false));
            GuardSkins.casting(m, s.warn());
            GuardSkins.debug(c.dungeon.name() + " lance " + s.name() + " (" + s.type() + ") sur " + targets.size() + " joueur(s)");
            sound(m.getLocation(), Sound.ENTITY_EVOKER_PREPARE_ATTACK, 1.2f, 0.8f);
            Component text = Component.text(c.dungeon.name() + " : " + s.name() + " !", WARN);
            for (Player p : m.getWorld().getNearbyPlayers(m.getLocation(), 24)) if (fighter(p)) SpellHud.flash(p, text);
        }
    }

    // ── Joueurs ──────────────────────────────────────────────────────────────

    /** Seuls les joueurs en jeu sont concernés : ni éliminés, ni spectateurs, ni créatif. */
    private static boolean fighter(Player p) {
        return (p.getGameMode() == GameMode.SURVIVAL || p.getGameMode() == GameMode.ADVENTURE) && !p.isDead()
                && !SkyDefender.game().isOut(p);
    }

    /** Joueur que ce gardien peut continuer à poursuivre : en jeu, pas sous la Cape, pas trop loin. */
    static boolean prey(Mob m, Player p) {
        return p.isOnline() && fighter(p) && !Relics.isCloaked(p) && p.getWorld() == m.getWorld()
                && p.getLocation().distanceSquared(m.getLocation()) < 32 * 32;
    }

    /** Joueurs que le gardien peut viser : en vue, proches, pas sous la Cape. Le plus proche d'abord. */
    static List<Player> targets(Mob m) {
        List<Player> out = new ArrayList<>();
        for (Player p : m.getWorld().getNearbyPlayers(m.getLocation(), SIGHT))
            if (fighter(p) && !Relics.isCloaked(p) && m.hasLineOfSight(p)) out.add(p);
        out.sort(Comparator.comparingDouble(p -> p.getLocation().distanceSquared(m.getLocation())));
        return out;
    }

    /**
     * Joueurs en jeu à « radius » blocs de « at » à l'horizontale, et à moins de « height » en hauteur. Un mur protège :
     * derrière lui, la marque ne se voit pas.
     */
    private static List<Player> around(Location at, double radius, double height) {
        List<Player> out = new ArrayList<>();
        for (Player p : at.getWorld().getPlayers()) {
            if (!fighter(p)) continue;
            Location l = p.getLocation();
            double dx = l.getX() - at.getX(), dz = l.getZ() - at.getZ();
            if (dx * dx + dz * dz <= radius * radius && Math.abs(l.getY() - at.getY()) <= height && !walled(at, p)) out.add(p);
        }
        return out;
    }

    /** Un mur sépare ce point du joueur. */
    private static boolean walled(Location at, Player p) {
        Location from = at.clone().add(0, 0.8, 0);
        if (!from.getBlock().isPassable()) from.add(0, 1, 0);   // marche d'un sol inégal
        Vector to = p.getEyeLocation().toVector().subtract(from.toVector());
        double far = to.length();
        return far > 0.01 && at.getWorld().rayTraceBlocks(from, to, far, FluidCollisionMode.NEVER, true) != null;
    }

    private static void hit(Player p, Mob chief, GuardData.Skill s, Location from) {
        // Bulle de Protego, ou joueur que rien n'atteint (début de partie, retour, Apparition) : ni dégâts, ni effet, ni recul
        if (Effect.SHIELDED.hasEffect(p)) {
            Protego.deflect(p, chief.getEyeLocation());
            return;
        }
        Stats stats = SkyDefender.game().stats().get(p.getUniqueId());
        if (SkyDefender.game().isInvulnerable() || p.isInvulnerable() || stats != null && stats.justReturned()) return;
        double damage = s.damage() * Math.max(0, cfg().getDouble("dungeons.skill-damage"));
        double before = p.getHealth() + p.getAbsorptionAmount();
        // Annoncée et évitable, la compétence porte toujours : le coup d'un autre gardien juste avant ne l'annule pas
        p.setNoDamageTicks(0);
        if (damage > 0) p.damage(damage, chief);
        GuardSkins.debug(s.name() + " touche " + p.getName() + " : vie " + before + " -> " + (p.getHealth() + p.getAbsorptionAmount())
                + " (dernier coup " + p.getLastDamage() + ", invulnérable " + p.getNoDamageTicks() + " ticks)");
        if (s.effect() != null) {
            PotionEffectType type = RegistryAccess.registryAccess().getRegistry(RegistryKey.MOB_EFFECT)
                    .get(NamespacedKey.minecraft(s.effect().toLowerCase(Locale.ROOT)));
            if (type != null) p.addPotionEffect(new PotionEffect(type, s.effectTicks(), s.effectLevel()));
        }
        if (s.knockback() > 0) {
            Vector away = p.getLocation().toVector().subtract(from.toVector()).setY(0);
            if (away.lengthSquared() < 1e-4) away = new Vector(1, 0, 0);
            p.setVelocity(away.normalize().multiply(s.knockback()).setY(0.35));
        }
    }

    // ── Affichage ────────────────────────────────────────────────────────────

    private static ItemDisplay show(Location at, String model, float yaw, float pitch, Matrix4f first) {
        GuardData.Part part = GuardData.creatures.get(model).parts().get("fx");
        Location l = at.clone();
        l.setYaw(yaw);
        l.setPitch(pitch);
        ItemDisplay d = l.getWorld().spawn(l, ItemDisplay.class, e -> {
            e.setPersistent(false);
            e.addScoreboardTag(GuardSkins.TAG);
            ItemStack it = new ItemStack(Material.PAPER);
            it.editMeta(meta -> meta.setItemModel(part.model()));
            e.setItemStack(it);
            e.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.FIXED);
            e.setBrightness(new Display.Brightness(15, 15));
            e.setTransformationMatrix(first);
            e.setTeleportDuration(1);
        });
        shown.add(d);
        return d;
    }

    private static Matrix4f shape(double sx, double sy, double sz, double lift) {
        return new Matrix4f().translate(0, (float) lift, 0).scale((float) sx, (float) sy, (float) sz);
    }

    private static void morph(ItemDisplay d, Matrix4f to, int ticks) {
        if (!d.isValid()) return;
        d.setInterpolationDelay(0);
        d.setInterpolationDuration(ticks);
        d.setTransformationMatrix(to);
    }

    private static void drop(ItemDisplay d) {
        if (d == null) return;
        d.remove();   // même dans un morceau de carte déchargé, où elle n'est plus « valide »
        shown.remove(d);
    }

    /** Le sol sous ce point (six blocs plus bas au plus) : les marques s'y posent. */
    private static Location ground(Location l) {
        Block b = l.getBlock();
        for (int i = 0; i < 3 && !b.isPassable(); i++) b = b.getRelative(0, 1, 0);
        for (int i = 0; i < 6 && b.getRelative(0, -1, 0).isPassable(); i++) b = b.getRelative(0, -1, 0);
        return new Location(l.getWorld(), l.getX(), b.getY() + 0.02, l.getZ());
    }

    private static float yawOf(Vector dir) {
        return (float) Math.toDegrees(Math.atan2(-dir.getX(), dir.getZ()));
    }

    private static void sound(Location l, Sound sound, float volume, float pitch) {
        l.getWorld().playSound(l, sound, SoundCategory.HOSTILE, volume, pitch);
    }

    private static void burst(Location l, double spread) {
        World w = l.getWorld();
        w.spawnParticle(Particle.DUST, l, 24, spread, 0.4, spread, 0, new Particle.DustOptions(Color.fromRGB(192, 132, 252), 1.5f));
        w.spawnParticle(Particle.CRIT, l, 12, spread, 0.3, spread, 0.1);
    }

    // ── Compétences ──────────────────────────────────────────────────────────

    private abstract static class Cast {
        final GuardData.Skill skill;
        final List<ItemDisplay> displays = new ArrayList<>();
        int age = -1;

        Cast(GuardData.Skill skill) {
            this.skill = skill;
        }

        /** Un tick de plus ; faux quand la compétence est finie. */
        final boolean tick(Mob chief) {
            age++;
            return step(chief);
        }

        abstract boolean step(Mob chief);

        ItemDisplay add(ItemDisplay d) {
            displays.add(d);
            return d;
        }

        void end() {
            displays.forEach(ChiefSkills::drop);
            displays.clear();
        }
    }

    /** Marque sous chaque joueur, puis l'effet surgit du sol (ou tombe du ciel). */
    private static final class Zone extends Cast {
        final List<Location> points = new ArrayList<>();
        final List<ItemDisplay> marks = new ArrayList<>(), effects = new ArrayList<>();
        /** Joueurs déjà frappés : deux marques qui se recouvrent ne comptent qu'une fois. */
        final Set<UUID> struck = new HashSet<>();
        final int land;

        Zone(GuardData.Skill s, Mob chief, List<Player> targets) {
            super(s);
            land = s.warn() + (s.fromAbove() ? 5 : 4);
            for (Player p : targets.subList(0, Math.min(3, targets.size()))) {
                Location at = ground(p.getLocation());
                points.add(at);
                marks.add(add(show(at, "marque_cercle", 0, 0, shape(0.3, 1, 0.3, 0))));
            }
        }

        @Override
        boolean step(Mob chief) {
            GuardData.Skill s = skill;
            double size = s.size(), ring = s.radius() * 2;
            if (age == 1) for (ItemDisplay d : marks) morph(d, shape(ring, 1, ring, 0), s.warn() - 2);
            if (age == s.warn()) {
                marks.forEach(ChiefSkills::drop);
                for (Location at : points)
                    effects.add(add(show(at, s.model(), ThreadLocalRandom.current().nextInt(360), 0,
                            shape(size, size, size, s.fromAbove() ? 8 : -1.5 * size))));
            }
            if (age == s.warn() + 1) for (ItemDisplay d : effects) morph(d, shape(size, size, size, 0), land - age);
            if (age == land) {
                for (Location at : points) {
                    for (Player p : around(at, s.radius(), 2.5)) if (struck.add(p.getUniqueId())) hit(p, chief, s, at);
                    burst(at.clone().add(0, 0.6, 0), s.radius() * 0.5);
                    sound(at, s.fromAbove() ? Sound.BLOCK_ANVIL_LAND : Sound.ENTITY_EVOKER_FANGS_ATTACK, 1f, 0.8f);
                }
            }
            if (age == land + 16) for (ItemDisplay d : effects) morph(d, shape(size * 0.2, size * 0.2, size * 0.2, -0.4), 5);
            return age < land + 22;
        }
    }

    /** Projectile qui grossit devant le chef, puis file en ligne droite. */
    private static final class Bolt extends Cast {
        final UUID target;
        ItemDisplay bolt, aim;
        Location pos;
        Vector dir;
        double flown;

        Bolt(GuardData.Skill s, Mob chief, Player target) {
            super(s);
            this.target = target.getUniqueId();
            dir = aim(chief);
            bolt = add(show(hand(chief), s.model(), yawOf(dir), 0, shape(0.2, 0.2, 0.2, 0)));
        }

        Location hand(Mob chief) {
            return chief.getEyeLocation().add(dir.clone().setY(0).normalize().multiply(0.9)).add(0, 0.1, 0);
        }

        Vector aim(Mob chief) {
            Player p = Bukkit.getPlayer(target);
            Vector to = p == null || p.getWorld() != chief.getWorld() ? chief.getLocation().getDirection()
                    : p.getLocation().add(0, 0.9, 0).toVector().subtract(chief.getEyeLocation().toVector());
            return to.lengthSquared() < 1e-4 ? new Vector(0, 0, 1) : to.normalize();
        }

        @Override
        boolean step(Mob chief) {
            GuardData.Skill s = skill;
            int lock = Math.max(1, s.warn() - 10);
            if (age == 1) morph(bolt, shape(s.size(), s.size(), s.size(), 0), s.warn() - 2);
            if (age < s.warn()) {
                if (age <= lock) dir = aim(chief);
                Location h = hand(chief);
                if (age == lock) {
                    // La trajectoire est arrêtée : on la montre au sol, il reste une demi-seconde pour s'en écarter
                    Vector flat = dir.clone().setY(0);
                    if (flat.lengthSquared() > 1e-4)
                        aim = add(show(ground(chief.getLocation()), "marque_ligne", yawOf(flat), 0, shape(s.radius() * 1.4, 1, 0.5, 0)));
                } else if (age == lock + 1 && aim != null) morph(aim, shape(s.radius() * 1.4, 1, Math.min(s.range(), 12), 0), 6);
                h.setYaw(yawOf(dir));
                h.setPitch((float) -Math.toDegrees(Math.asin(dir.getY())));
                bolt.teleport(h);
                return true;
            }
            if (age == s.warn()) {
                drop(aim);
                pos = bolt.getLocation();
                sound(pos, Sound.ENTITY_BLAZE_SHOOT, 1f, 0.7f);
            }
            World w = pos.getWorld();
            RayTraceResult wall = w.rayTraceBlocks(pos, dir, s.speed(), FluidCollisionMode.NEVER, true);
            double move = wall == null ? s.speed() : Math.max(0, wall.getHitPosition().distance(pos.toVector()) - 0.1);
            pos.add(dir.clone().multiply(move));
            flown += move;
            bolt.teleport(pos);
            w.spawnParticle(Particle.DUST, pos, 2, 0.1, 0.1, 0.1, 0, new Particle.DustOptions(Color.fromRGB(192, 132, 252), 1f));
            boolean done = wall != null || flown >= s.range();
            for (Player p : w.getPlayers()) {
                if (!fighter(p) || p.getLocation().add(0, 0.9, 0).distanceSquared(pos) > (s.radius() + 0.4) * (s.radius() + 0.4)) continue;
                hit(p, chief, s, pos);
                done = true;
            }
            if (done) {
                burst(pos, 0.4);
                sound(pos, Sound.ENTITY_GENERIC_EXPLODE, 0.6f, 1.5f);
            }
            return !done;
        }
    }

    /** Bande au sol devant le chef, puis l'effet la parcourt. */
    private static final class Line extends Cast {
        final Location origin;
        final Vector dir;
        final double length;
        final Set<UUID> struck = new HashSet<>();
        final ItemDisplay mark;
        ItemDisplay runner;

        Line(GuardData.Skill s, Mob chief, Player target) {
            super(s);
            origin = ground(chief.getLocation());
            Vector to = target.getLocation().toVector().subtract(chief.getLocation().toVector()).setY(0);
            dir = to.lengthSquared() < 1e-4 ? new Vector(0, 0, 1) : to.normalize();
            RayTraceResult wall = origin.getWorld().rayTraceBlocks(origin.clone().add(0, 1, 0), dir, s.range(), FluidCollisionMode.NEVER, true);
            length = Math.max(0.5, wall == null ? s.range() : wall.getHitPosition().distance(origin.clone().add(0, 1, 0).toVector()) - 0.5);
            mark = add(show(origin, "marque_ligne", yawOf(dir), 0, shape(s.radius() * 2, 1, 0.5, 0)));
        }

        @Override
        boolean step(Mob chief) {
            GuardData.Skill s = skill;
            if (age == 1) morph(mark, shape(s.radius() * 2, 1, length, 0), 8);
            if (age < s.warn()) return true;
            if (age == s.warn()) {
                drop(mark);
                runner = add(show(origin, s.model(), yawOf(dir), 0, shape(s.size(), s.size(), s.size(), 0)));
                sound(origin, Sound.ENTITY_IRON_GOLEM_ATTACK, 1.2f, 0.7f);
            }
            double done = Math.min(length, (age - s.warn()) * s.speed());
            Location at = origin.clone().add(dir.clone().multiply(done));
            at.setYaw(yawOf(dir));
            runner.teleport(at);
            for (Player p : around(at, s.radius(), 2.5))
                if (struck.add(p.getUniqueId())) {
                    hit(p, chief, s, origin);
                    burst(p.getLocation().add(0, 1, 0), 0.3);
                }
            return done < length;
        }
    }

    /** Cercle autour du chef, puis la déflagration. */
    private static final class Wave extends Cast {
        final Location center;
        final ItemDisplay mark;
        ItemDisplay blast;

        Wave(GuardData.Skill s, Mob chief) {
            super(s);
            center = ground(chief.getLocation());
            mark = add(show(center, "marque_cercle", 0, 0, shape(0.5, 1, 0.5, 0)));
        }

        @Override
        boolean step(Mob chief) {
            GuardData.Skill s = skill;
            double wide = s.radius() * 2, high = Math.min(wide, 2.5) * s.size();
            if (age == 1) morph(mark, shape(wide, 1, wide, 0), 6);
            if (age == s.warn()) {
                drop(mark);
                blast = add(show(center, s.model(), chief.getBodyYaw(), 0, shape(wide * 0.2, high * 0.3, wide * 0.2, 0)));
            }
            if (age == s.warn() + 1) morph(blast, shape(wide, high, wide, 0), 4);
            if (age == s.warn() + 3) {
                for (Player p : around(center, s.radius(), 3)) hit(p, chief, s, center);
                burst(center.clone().add(0, 0.8, 0), s.radius() * 0.6);
                sound(center, Sound.ENTITY_GENERIC_EXPLODE, 0.7f, 1.3f);
            }
            if (age == s.warn() + 10) morph(blast, shape(wide * 1.15, 0.05, wide * 1.15, 0), 4);
            return age < s.warn() + 14;
        }
    }
}
