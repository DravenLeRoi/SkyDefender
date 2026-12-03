package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.game.GameManager;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import fr.dravenleroi.skydefender.ToolBox;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.Entity;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Mannequin;
import org.bukkit.entity.Player;
import org.bukkit.util.BoundingBox;

import java.util.List;

/**
 * Règles de ciblage communes à tous les sorts hostiles.
 * Elles reprennent celles des coups au corps à corps : pas de dégâts tant que le PvP est inactif,
 * pas de tirs alliés entre défenseurs (sauf si def.pvp est activé), jamais sur un spectateur.
 */
public final class Targeting {

    private Targeting() {}

    /** Le lanceur peut-il affecter cette entité avec un sort hostile ? */
    public static boolean canAffect(Player caster, Entity target) {
        if (target.equals(caster)) return false;
        if (!(target instanceof LivingEntity) || target instanceof ArmorStand) return false;
        if (!target.isValid() || target.isDead()) return false;
        // Les ombres de la Pierre de Résurrection n'attaquent pas leur maître, ni lui elles
        if (fr.dravenleroi.skydefender.game.relics.Shades.ownedBy(target, caster)) return false;

        // Les créatures sont toujours des cibles valides, sauf si elles portent un joueur qui n'en est pas une : viser sa
        // monture, c'est le déplacer ou le blesser
        if (!(target instanceof Player victim)) {
            for (Entity rider : target.getPassengers())
                if (rider instanceof Player p && !canAffect(caster, p)) return false;
            return true;
        }

        if (victim.getGameMode() == GameMode.SPECTATOR || victim.getGameMode() == GameMode.CREATIVE)
            return false;

        // Protego : aucun sort hostile ne l'atteint
        if (fr.dravenleroi.skydefender.game.effects.Effect.SHIELDED.hasEffect(victim)) return false;

        // Disparu par Apparition (intouchable), ou tout juste revenu : aucun sort hostile non plus
        if (victim.isInvulnerable()) return false;
        GameManager game = SkyDefender.game();
        fr.dravenleroi.skydefender.game.Stats vs = game.stats().get(victim.getUniqueId());
        if (vs != null && vs.justReturned()) return false;

        // Hors partie, seuls les joueurs en créatif peuvent lancer des sorts (tests) : pas de règle d'équipe
        if (!game.isPlaying()) return true;

        if (game.isInvulnerable() || !game.isPvp()) return false;

        boolean friendlyFire = SkyDefender.inst.getConfig().getBoolean("def.pvp");
        return friendlyFire
                || !TeamIds.DEFENSEUR.hasPlayer(caster.getUniqueId())
                || !TeamIds.DEFENSEUR.hasPlayer(victim.getUniqueId());
    }

    /**
     * La visée automatique peut-elle désigner cette cible ? Jamais un joueur sous la Cape d'invisibilité, ni dans les
     * aperçus ni au lancer. Un trait tiré vers lui ou une zone où il se tient le touchent toujours.
     */
    public static boolean canAim(Player caster, Entity target) {
        return canAffect(caster, target) && !(target instanceof Player p && Relics.isCloaked(p));
    }

    /** Entités vivantes ciblables dans le champ de vision du lanceur, de la plus proche à la plus lointaine. */
    public static List<LivingEntity> inSight(Player caster, double range, double maxAngleDegrees) {
        return ToolBox.findTargetsInSight(caster, range, maxAngleDegrees, LivingEntity.class::isInstance).stream()
                .filter(e -> canAim(caster, e))
                .map(LivingEntity.class::cast)
                .toList();
    }

    /** Aperçu d'un trait magique de contrôle : la cible visée, visible (pas derrière un mur) et non immunisée, ou null. */
    public static LivingEntity boltTarget(Player caster, double range, double maxAngleDegrees) {
        return SafeSpot.bestTarget(caster, inSight(caster, range, maxAngleDegrees).stream()
                .filter(e -> canControl(caster, e))
                .toList());
    }

    /** Le lanceur peut-il affecter cette entité avec un sort de contrôle ? (pas un joueur immunisé) */
    public static boolean canControl(Player caster, Entity target) {
        return canAffect(caster, target) && !fr.dravenleroi.skydefender.game.effects.ControlImmunity.isImmune(target);
    }

    /** Cible « de duel » : un joueur, ou un mannequin (camp d'entraînement). Jamais une créature. */
    public static boolean isDuelTarget(Entity e) {
        return e instanceof Player || e instanceof Mannequin;
    }

    /** Joueurs et mannequins ciblables dans le champ de vision du lanceur, du plus proche au plus lointain. */
    public static List<LivingEntity> duelTargetsInSight(Player caster, double range, double maxAngleDegrees) {
        return ToolBox.findTargetsInSight(caster, range, maxAngleDegrees, Targeting::isDuelTarget).stream()
                .filter(e -> canAim(caster, e))
                .map(LivingEntity.class::cast)
                .toList();
    }

    /** La cible a-t-elle disparu (joueur déconnecté, mort ou devenu spectateur, entité retirée) ? */
    public static boolean gone(LivingEntity e) {
        if (e instanceof Player p) return !p.isOnline() || p.isDead() || p.getGameMode() == GameMode.SPECTATOR;
        return !e.isValid() || e.isDead();
    }

    /** Joueurs ciblables dans le champ de vision du lanceur, du plus proche au plus lointain. */
    public static List<Player> playersInSight(Player caster, double range, double maxAngleDegrees) {
        return ToolBox.findTargetsInSight(caster, range, maxAngleDegrees, Player.class::isInstance).stream()
                .filter(e -> canAim(caster, e))
                .map(Player.class::cast)
                .toList();
    }

    /** Vrai si l'entité se tient dans ce cercle posé au sol, quelle que soit sa hauteur. */
    public static boolean inCircle(Entity e, Location center, double radius) {
        Location l = e.getLocation();
        double dx = l.getX() - center.getX(), dz = l.getZ() - center.getZ();
        return dx * dx + dz * dz <= radius * radius;
    }

    /** Vrai si le corps de l'entité touche cette sphère. */
    public static boolean within(Entity e, Location center, double radius) {
        BoundingBox b = e.getBoundingBox();
        double dx = Math.max(0, Math.max(b.getMinX() - center.getX(), center.getX() - b.getMaxX()));
        double dy = Math.max(0, Math.max(b.getMinY() - center.getY(), center.getY() - b.getMaxY()));
        double dz = Math.max(0, Math.max(b.getMinZ() - center.getZ(), center.getZ() - b.getMaxZ()));
        return dx * dx + dy * dy + dz * dz <= radius * radius;
    }

    /** Joueurs et mannequins ciblables dans un cercle autour d'un point. */
    public static List<LivingEntity> duelTargetsAround(Player caster, Location center, double radius) {
        return center.getWorld().getNearbyLivingEntities(center, radius).stream()
                .filter(e -> isDuelTarget(e) && inCircle(e, center, radius) && canAffect(caster, e))
                .toList();
    }

    /** Joueurs, mannequins et créatures ciblables dans un cercle autour d'un point. */
    public static List<LivingEntity> targetsAround(Player caster, Location center, double radius) {
        return center.getWorld().getNearbyLivingEntities(center, radius).stream()
                .filter(e -> (isDuelTarget(e) || e instanceof org.bukkit.entity.Mob)
                        && inCircle(e, center, radius) && canAffect(caster, e))
                .toList();
    }

    /** Joueurs ciblables dans un cercle autour d'un point. */
    public static List<Player> playersAround(Player caster, Location center, double radius) {
        return center.getWorld().getNearbyPlayers(center, radius).stream()
                .filter(p -> inCircle(p, center, radius) && canAffect(caster, p))
                .toList();
    }
}
