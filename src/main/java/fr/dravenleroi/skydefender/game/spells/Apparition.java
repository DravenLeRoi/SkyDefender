package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.GlowUtils;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.entity.Display;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerChangedWorldEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.Vector3f;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Apparition : on vise un joueur (visée assistée : le plus proche du centre du regard, 20 blocs), on disparaît
 * dans une volute d'ombre, puis on réapparaît une seconde plus tard dans son dos. La cible est marquée
 * (dégâts reçus augmentés) pendant 5 secondes. Si elle s'est mise hors d'atteinte entre-temps (Protego, mort, partie à
 * plus de {@value #MAX_FOLLOW} blocs de là où elle était), on revient à son point de départ et elle n'est pas marquée.
 * Aperçu : marque 3D au-dessus de la cible et surbrillance, visibles par le lanceur seul.
 */
public class Apparition implements Spell, Aimable, Listener {

    private static final double RANGE = 20;
    private static final double CONE = 22;
    private static final long VANISH_TICKS = 20;
    private static final int MARK_TICKS = 100;
    /** Distance parcourue par la cible pendant la disparition au-delà de laquelle on ne la suit pas. */
    private static final double MAX_FOLLOW = 20;

    /** Joueurs en train de disparaître : étaient-ils invulnérables avant ? */
    private static final Map<UUID, Boolean> vanished = new HashMap<>();

    @Override
    public String getName() {
        return "Apparition";
    }

    @Override
    public String getDescription() {
        return "Téléportez-vous derrière un ennemi dans votre champ de vision, puis marquez-le pour en faire une cible vulnérable.";
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 50;
    }

    @Override
    public int getUnlockLevels() {
        return 10;
    }

    @Override
    public Type getType() {
        return Type.OFFENSIVE;
    }

    @Override
    public boolean movesCaster() { return true; }

    private static LivingEntity target(Player caster) {
        return SafeSpot.bestTarget(caster, Targeting.duelTargetsInSight(caster, RANGE, CONE));
    }

    // ── Disparition ──────────────────────────────────────────────────────────

    private static void vanish(Player p) {
        vanished.put(p.getUniqueId(), p.isInvulnerable());
        p.setInvulnerable(true);
        for (Player other : Bukkit.getOnlinePlayers())
            if (!other.equals(p)) other.hidePlayer(SkyDefender.inst, p);
    }

    /** Rend le joueur visible et vulnérable (sans effet s'il ne disparaissait pas, ou plus). */
    private static void unvanish(Player p) {
        Boolean invulnerable = vanished.remove(p.getUniqueId());
        if (invulnerable == null) return;
        p.setInvulnerable(invulnerable);
        for (Player other : Bukkit.getOnlinePlayers())
            if (!other.equals(p)) other.showPlayer(SkyDefender.inst, p);
    }

    /** Début ou fin de partie, arrêt du plugin : les disparitions en cours sont abandonnées. */
    public static void restoreAll() {
        for (UUID id : new ArrayList<>(vanished.keySet())) {
            Player p = Bukkit.getPlayer(id);
            if (p != null) unvanish(p);
        }
        vanished.clear();
    }

    /** Déconnecté pendant la disparition : il est rendu visible tant qu'il est encore là. */
    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        unvanish(e.getPlayer());
    }

    /** Changement de monde (sortie du camp d'entraînement, lancement de la partie) : le sort est abandonné. */
    @EventHandler
    public void onWorldChange(PlayerChangedWorldEvent e) {
        unvanish(e.getPlayer());
    }

    /** Marque au-dessus de la tête : billboard, centrée à 0,6 bloc au-dessus du crâne. */
    private static Location markSpot(LivingEntity target) {
        return target.getLocation().add(0, target.getHeight() + 0.7, 0);
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        LivingEntity target = target(caster);
        if (target == null) return;
        float pulse = 0.5f + 0.06f * (float) Math.sin(caster.getTicksLived() * 0.4);
        view.marker("marque", "fx/apparition", markSpot(target), SpellFx.scale(pulse), Display.Billboard.CENTER);
        view.glow(target);
    }

    /** Point d'arrivée dans le dos de la cible (1,6 bloc), sûr ; sinon sur ses côtés, sinon null. */
    private static Location behind(LivingEntity target) {
        Location t = target.getLocation();
        Vector back = t.getDirection().setY(0);
        if (back.lengthSquared() < 1e-4) back = new Vector(0, 0, 1);
        back.normalize().multiply(-1);
        Vector side = new Vector(-back.getZ(), 0, back.getX());
        Vector[] tries = {back.clone().multiply(1.6), back.clone().multiply(1.0),
                back.clone().multiply(1.2).add(side.clone().multiply(0.8)),
                back.clone().multiply(1.2).subtract(side.clone().multiply(0.8)),
                side.clone().multiply(1.2), side.clone().multiply(-1.2)};
        for (Vector off : tries) {
            Location c = t.clone().add(off);
            Block g = SafeSpot.dropToGround(c.getBlock().getRelative(0, 1, 0), 3);
            if (g == null) continue;
            Location spot = c.clone();
            spot.setY(g.getY());
            if (!SafeSpot.clearPath(t.clone().add(0, 1, 0), spot.clone().add(0, 1, 0))) continue;
            // regarde la cible (dans son dos)
            Vector look = t.toVector().subtract(spot.toVector()).setY(0);
            spot.setDirection(look.lengthSquared() > 1e-4 ? look : back.clone().multiply(-1));
            spot.setPitch(8);
            return spot;
        }
        return null;
    }

    @Override
    public boolean cast(Player player) {
        LivingEntity target = target(player);
        if (target == null) return false;

        Location origin = player.getLocation(), aimed = target.getLocation();
        SpellAim.clear(player);

        // Départ : volute d'ombre qui avale le lanceur, qui disparaît aux yeux de tous
        smoke(origin.clone().add(0, 1, 0), true);
        SpellFx.sound(origin, "spell.apparition", 1f, 0.9f);
        World w = origin.getWorld();
        w.spawnParticle(Particle.REVERSE_PORTAL, origin.clone().add(0, 1, 0), 60, 0.3, 0.8, 0.3, 0.1);
        w.spawnParticle(Particle.SQUID_INK, origin.clone().add(0, 0.5, 0), 25, 0.4, 0.5, 0.4, 0.03);

        vanish(player);
        player.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, (int) VANISH_TICKS, 6, false, false, false));

        // La cible est prévenue et marquée
        if (target instanceof Player victim) victim.showTitle(Title.title(
                Component.text("☠").color(TextColor.color(255, 120, 40)).decorate(TextDecoration.BOLD),
                Component.text("Vous avez été ciblé !").color(TextColor.color(255, 180, 140))
                        .decoration(TextDecoration.ITALIC, false),
                Title.Times.times(Duration.ofMillis(200), Duration.ofMillis(1200), Duration.ofMillis(400))));
        SpellFx.sound(target.getLocation(), "spell.apparition_mark");
        ItemDisplay mark = SpellFx.spawn(markSpot(target), "fx/apparition", SpellFx.scale(0.05f));
        mark.setBillboard(Display.Billboard.CENTER);
        mark.setTeleportDuration(1);
        SpellFx.animate(mark, SpellFx.scale(0.75f), 4);
        SpellFx.animate(mark, SpellFx.scale(0.55f), 4, 5);

        final int[] t = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            t[0]++;
            boolean targetGone = Targeting.gone(target);
            if (t[0] <= VANISH_TICKS) {
                // Mort, parti, ou disparition abandonnée : aucune téléportation
                boolean failed = Targeting.gone(player) || !vanished.containsKey(player.getUniqueId());
                if (failed) unvanish(player);
                else if (t[0] == VANISH_TICKS || targetGone)
                    failed = !reappear(player, target, origin, aimed, targetGone);
                if (failed) {
                    // Elle n'est pas marquée : ni marque, ni surbrillance
                    SpellFx.remove(mark);
                    if (player.isOnline()) GlowUtils.unapply(target, player);
                    task.cancel();
                    return;
                }
            }
            if (targetGone || t[0] >= VANISH_TICKS + MARK_TICKS || !player.isOnline()) {
                SpellFx.shrinkAndRemove(mark, 4, 1);
                if (player.isOnline()) GlowUtils.unapply(target, player);
                task.cancel();
                return;
            }
            // Cible passée sous la Cape d'invisibilité : plus rien ne la signale, à personne
            boolean hidden = target instanceof Player p && Relics.isCloaked(p);
            if (mark.isValid()) {
                if (mark.isVisibleByDefault() == hidden) mark.setVisibleByDefault(!hidden);
                mark.teleport(markSpot(target));
            }
            if (hidden) return;
            if (t[0] < VANISH_TICKS && t[0] % 4 == 0)
                target.getWorld().spawnParticle(Particle.SMALL_FLAME, target.getLocation().add(0, 0.9, 0), 8, 0.3, 0.5, 0.3, 0.01);
            // Le lanceur garde la cible en surbrillance pendant la marque
            if (t[0] >= VANISH_TICKS && t[0] % 10 == 0) GlowUtils.apply(target, player);
        }, 1L, 1L);

        return true;
    }

    /** Fin de la disparition. @return vrai si le lanceur est arrivé derrière sa cible, faux s'il est revenu à son départ */
    private boolean reappear(Player player, LivingEntity target, Location origin, Location aimed, boolean abort) {
        boolean followed = !abort && target.getWorld().equals(aimed.getWorld())
                && target.getLocation().distanceSquared(aimed) <= MAX_FOLLOW * MAX_FOLLOW;
        Location dest = followed && Targeting.canAffect(player, target) ? behind(target) : null;
        boolean arrived = dest != null;
        if (!arrived) dest = origin;

        unvanish(player);
        player.teleport(dest);
        player.setFallDistance(0);

        smoke(dest.clone().add(0, 1, 0), false);
        World w = dest.getWorld();
        w.spawnParticle(Particle.PORTAL, dest.clone().add(0, 1, 0), 60, 0.3, 0.7, 0.3, 0.5);
        w.spawnParticle(Particle.FLAME, dest.clone().add(0, 0.1, 0), 20, 0.5, 0.05, 0.5, 0.03);
        w.spawnParticle(Particle.SWEEP_ATTACK, dest.clone().add(0, 1, 0), 3, 0.4, 0.3, 0.4, 0);
        SpellFx.sound(dest, "spell.apparition", 1.2f, 1.2f);

        if (arrived) {
            if (target instanceof Player victim) Effect.MARKED.apply(victim, MARK_TICKS);
            GlowUtils.apply(target, player);
        }
        return arrived;
    }

    /** Volute d'ombre : à l'aller elle gonfle puis se résorbe, au retour elle éclate puis s'efface. */
    private void smoke(Location at, boolean vanish) {
        Transformation small = SpellFx.scale(0.3f);
        Transformation big = SpellFx.t(new Vector3f(), SpellFx.yaw(90), new Vector3f(vanish ? 2.4f : 3.0f));
        ItemDisplay d = SpellFx.spawn(at, "fx/apparition_fumee", vanish ? small : big);
        if (vanish) {
            SpellFx.animate(d, big, 4);
            SpellFx.shrinkAndRemove(d, 6, 6);
        } else {
            SpellFx.shrinkAndRemove(d, 7, 1);
        }
    }
}
