package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.SoundCategory;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.AxisAngle4f;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.HashSet;
import java.util.Set;
import java.util.function.Consumer;

/**
 * Effets 3D des sorts : ItemDisplay portant un modèle du pack ({@code skydefender:fx/...}, voir CONTRAT.md §5),
 * animées par interpolation côté client, et sons du pack.
 *
 * Repère des modèles : 16 unités = 1 bloc, le centre (8, 8, 8) du modèle tombe sur la position de l'entité.
 * Les entités ne sont jamais sauvegardées (persistent = false) et toutes celles encore en vie sont retirées
 * à l'arrêt du plugin ({@link #removeAll()}).
 */
public final class SpellFx {

    private SpellFx() {}

    public static final String TAG = "skydefender_fx";

    private static final Set<Entity> alive = new HashSet<>();

    // ── Création ─────────────────────────────────────────────────────────────

    /** ItemDisplay du modèle {@code skydefender:<model>} (ex. « fx/lumos »), lumineuse, visible par tous. */
    public static ItemDisplay spawn(Location loc, String model, Transformation t) {
        return spawn(loc, model, t, null);
    }

    /**
     * Même chose, mais visible uniquement par {@code viewer} si non nul (aperçus de visée) : l'entité est créée
     * cachée pour tout le monde puis montrée à ce seul joueur.
     */
    public static ItemDisplay spawn(Location loc, String model, Transformation t, Player viewer) {
        Location at = loc.clone();
        at.setYaw(0);
        at.setPitch(0);
        ItemDisplay d = at.getWorld().spawn(at, ItemDisplay.class, e -> {
            e.setItemStack(SpellVisuals.modelItem(model));
            e.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.NONE);
            e.setTransformation(t);
            e.setBrightness(new Display.Brightness(15, 15));
            e.setViewRange(2.5f);
            e.setPersistent(false);
            e.addScoreboardTag(TAG);
            e.setTeleportDuration(2);
            if (viewer != null) e.setVisibleByDefault(false);
        });
        if (viewer != null) viewer.showEntity(SkyDefender.inst, d);
        alive.add(d);
        return d;
    }

    public static void remove(Entity e) {
        if (e == null) return;
        alive.remove(e);
        if (e.isValid()) e.remove();
    }

    public static void removeLater(Entity e, long ticks) {
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> remove(e), ticks);
    }

    /**
     * Visuel attaché à un joueur : tant qu'il porte la Cape d'invisibilité ({@code hidden}), lui seul le voit ; il
     * reparaît pour tous quand il la quitte. À appeler à chaque tick, rien n'est envoyé sans changement.
     */
    public static void hide(Entity e, Player owner, boolean hidden) {
        if (e == null || !e.isValid() || e.isVisibleByDefault() != hidden) return;
        e.setVisibleByDefault(!hidden);
        if (hidden) owner.showEntity(SkyDefender.inst, e);
    }

    /** Arrêt du plugin : retire toutes les entités d'effet encore présentes. */
    public static void removeAll() {
        for (Entity e : new HashSet<>(alive))
            if (e.isValid()) e.remove();
        alive.clear();
    }

    // ── Animation ────────────────────────────────────────────────────────────

    /**
     * Interpole l'entité vers la transformation {@code to} en {@code duration} ticks. Lancé un tick plus tard :
     * le client doit avoir reçu l'état de départ pour pouvoir interpoler.
     */
    public static void animate(ItemDisplay d, Transformation to, int duration) {
        animate(d, to, duration, 1);
    }

    public static void animate(ItemDisplay d, Transformation to, int duration, long delay) {
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            if (!d.isValid()) return;
            d.setInterpolationDelay(0);
            d.setInterpolationDuration(duration);
            d.setTransformation(to);
        }, Math.max(1, delay));
    }

    /** Fait disparaître l'effet en le réduisant à rien en {@code duration} ticks, puis le supprime. */
    public static void shrinkAndRemove(ItemDisplay d, int duration, long delay) {
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            if (!d.isValid()) return;
            Transformation t = d.getTransformation();
            d.setInterpolationDelay(0);
            d.setInterpolationDuration(duration);
            d.setTransformation(new Transformation(t.getTranslation(), t.getLeftRotation(), new Vector3f(0.001f), t.getRightRotation()));
            removeLater(d, duration + 1);
        }, Math.max(1, delay));
    }

    /** Petit utilitaire de tâche répétée : {@code body} reçoit le numéro du tick (0, 1, 2…) ; s'arrête après {@code ticks}. */
    public static void repeat(int ticks, long period, Consumer<Integer> body) {
        final int[] n = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            if (n[0] >= ticks) { task.cancel(); return; }
            body.accept(n[0]);
            n[0] += (int) period;
        }, 0L, period);
    }

    // ── Transformations ──────────────────────────────────────────────────────

    public static Transformation scale(float s) {
        return t(new Vector3f(), new Quaternionf(), new Vector3f(s));
    }

    public static Transformation t(Vector3f translation, Quaternionf rotation, Vector3f scale) {
        return new Transformation(translation, rotation, scale, new Quaternionf());
    }

    /**
     * Modèle dont la base est en y = 0 (pics, cercles au sol, tornade…) posé avec sa base sur la position de l'entité.
     * {@code baseY} = hauteur de la base dans le modèle (unités de 1/16).
     */
    public static Transformation grounded(float scale, float baseY) {
        return grounded(scale, scale, baseY, new Quaternionf());
    }

    public static Transformation grounded(float sxz, float sy, float baseY, Quaternionf yaw) {
        float ty = sy * (8f - baseY) / 16f;
        return t(new Vector3f(0, ty, 0), yaw, new Vector3f(sxz, sy, sxz));
    }

    /** Rotation qui amène l'axe +z du modèle sur {@code dir}. */
    public static Quaternionf faceZ(Vector dir) {
        Vector3f d = toV3(dir).normalize();
        // Direction horizontale : simple rotation autour de y (rotationTo choisirait un axe quelconque pour -z
        // et pourrait retourner le modèle tête en bas)
        if (Math.abs(d.y) < 1e-3) return new Quaternionf().rotationY((float) Math.atan2(d.x, d.z));
        // Sinon : d'abord le cap (y), puis l'inclinaison, pour garder le haut du modèle vers le haut
        float yaw = (float) Math.atan2(d.x, d.z);
        float pitch = (float) -Math.asin(Math.max(-1, Math.min(1, d.y)));
        return new Quaternionf().rotationY(yaw).rotateX(pitch);
    }

    /** Rotation autour de y (degrés). */
    public static Quaternionf yaw(float degrees) {
        return new Quaternionf(new AxisAngle4f((float) Math.toRadians(degrees), 0, 1, 0));
    }

    /**
     * Modèle « colonne » (base en y = {@code baseY}, longueur {@code modelLength} blocs à l'échelle 1, comme fx/accio et
     * fx/fulgur) étiré entre {@code from} (position de l'entité) et {@code to}.
     */
    public static Transformation beam(Location from, Location to, float width, float modelLength, float baseY) {
        Vector v = to.toVector().subtract(from.toVector());
        double len = Math.max(0.05, v.length());
        Quaternionf rot = new Quaternionf().rotationTo(new Vector3f(0, 1, 0), toV3(v).normalize());
        float sy = (float) (len / modelLength);
        Vector3f tr = new Vector3f(0, sy * (8f - baseY) / 16f, 0);
        rot.transform(tr);
        return t(tr, rot, new Vector3f(width, sy, width));
    }

    public static Vector3f toV3(Vector v) {
        return new Vector3f((float) v.getX(), (float) v.getY(), (float) v.getZ());
    }

    // ── Sons du pack ─────────────────────────────────────────────────────────

    /** Joue {@code skydefender:<event>} (ex. « spell.fulgur_strike ») à une position, pour tout le monde. */
    public static void sound(Location loc, String event, float volume, float pitch) {
        loc.getWorld().playSound(loc, SpellVisuals.NAMESPACE + ":" + event, SoundCategory.PLAYERS, volume, pitch);
    }

    public static void sound(Location loc, String event) {
        sound(loc, event, 1f, 1f);
    }
}
