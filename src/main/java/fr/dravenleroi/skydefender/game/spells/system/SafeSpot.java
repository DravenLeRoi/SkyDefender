package fr.dravenleroi.skydefender.game.spells.system;

import org.bukkit.FluidCollisionMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;

import java.util.Comparator;
import java.util.List;

/**
 * Géométrie de visée partagée par le lancer ET l'aperçu des sorts : ce que montre l'aperçu est exactement
 * ce que fera le sort.
 */
public final class SafeSpot {

    private SafeSpot() {}

    /** Résultat d'une visée de point d'arrivée. {@code spot} est nul si aucun point sûr ; {@code aimed} est le point visé. */
    public record Aim(Location spot, Location aimed) {
        public boolean ok() { return spot != null; }
    }

    // ── Blocs ────────────────────────────────────────────────────────────────

    /** Un joueur peut-il se tenir les pieds dans ce bloc (pieds et tête libres, sol solide dessous) ? */
    public static boolean standable(Block feet) {
        return passable(feet) && passable(feet.getRelative(BlockFace.UP))
                && feet.getRelative(BlockFace.DOWN).getType().isSolid()
                && feet.getY() > feet.getWorld().getMinHeight();
    }

    private static boolean passable(Block b) {
        Material m = b.getType();
        return b.isPassable() && m != Material.LAVA && m != Material.FIRE && m != Material.SOUL_FIRE
                && m != Material.POWDER_SNOW && m != Material.COBWEB && m != Material.SWEET_BERRY_BUSH;
    }

    /** Descend depuis {@code start} (au plus {@code maxDrop} blocs) jusqu'au premier bloc où l'on peut se tenir. */
    public static Block dropToGround(Block start, int maxDrop) {
        Block b = start;
        for (int i = 0; i <= maxDrop; i++) {
            if (!passable(b)) return null;               // on rencontre le sol sans place pour se tenir
            if (standable(b)) return b;
            b = b.getRelative(BlockFace.DOWN);
        }
        return null;
    }

    /** Distance maximale à laquelle on cherche le sol sous un joueur en l'air. */
    public static final double MAX_GROUND_DROP = 12;

    /**
     * Surface du sol sous {@code from} (même x, z), en suivant un rayon vers le bas : marche aussi en plein saut,
     * sur une dalle ou un escalier (on prend le dessus réel du bloc). {@code lift} est ajouté à la hauteur trouvée
     * (quelques centièmes pour qu'un cercle au sol ne clignote pas avec le bloc). Sans sol à moins de
     * {@link #MAX_GROUND_DROP} blocs, on reste à la hauteur des pieds.
     */
    public static Location ground(Location from, double lift) {
        Location start = from.clone().add(0, 0.2, 0);
        RayTraceResult r = from.getWorld().rayTraceBlocks(start, new Vector(0, -1, 0), MAX_GROUND_DROP + 0.2,
                FluidCollisionMode.NEVER, true);
        Location g = from.clone();
        if (r != null && r.getHitBlock() != null) g.setY(r.getHitPosition().getY());
        g.setY(g.getY() + lift);
        g.setYaw(0);
        g.setPitch(0);
        return g;
    }

    /** Rien ne bloque entre les deux points (on ne traverse jamais un mur). */
    public static boolean clearPath(Location from, Location to) {
        Vector v = to.toVector().subtract(from.toVector());
        double len = v.length();
        if (len < 0.01) return true;
        RayTraceResult r = from.getWorld().rayTraceBlocks(from, v.normalize(), len, FluidCollisionMode.NEVER, true);
        return r == null || r.getHitBlock() == null;
    }

    /** Centre d'un bloc où se tenir, regard conservé. */
    private static Location center(Block b, Location look) {
        Location l = b.getLocation().add(0.5, 0, 0.5);
        l.setYaw(look.getYaw());
        l.setPitch(look.getPitch());
        return l;
    }

    // ── Visée d'un point d'arrivée (Portus Instantum, Umbra Porta) ───────────

    /**
     * Point d'arrivée visé, avec tolérance : on suit le regard jusqu'au premier bloc (jamais à travers un mur),
     * on recule un peu devant une paroi, on se pose sur le dessus d'un bloc visé par le haut, on descend au sol
     * si l'on vise le vide, puis, si l'endroit exact ne convient pas, on prend le bloc sûr le plus proche
     * (dans un rayon d'un bloc) encore visible depuis les yeux.
     */
    public static Aim aim(Player player, double range, int maxDrop, double minDistance) {
        Location eye = player.getEyeLocation();
        Vector dir = eye.getDirection().normalize();
        World w = player.getWorld();
        RayTraceResult hit = w.rayTraceBlocks(eye, dir, range, FluidCollisionMode.NEVER, true);

        Location aimed;
        Block base;
        if (hit != null && hit.getHitBlock() != null) {
            aimed = hit.getHitPosition().toLocation(w);
            if (hit.getHitBlockFace() == BlockFace.UP) {
                base = hit.getHitBlock().getRelative(BlockFace.UP);
            } else {
                // devant la paroi (ou sous un plafond) : on recule d'un demi-bloc le long du regard
                base = aimed.clone().subtract(dir.clone().multiply(0.5)).getBlock();
            }
        } else {
            aimed = eye.clone().add(dir.clone().multiply(range));
            base = aimed.getBlock();
        }

        Block found = searchNear(eye, base, maxDrop);
        if (found == null) return new Aim(null, aimed);
        Location spot = center(found, player.getLocation());
        if (spot.distance(player.getLocation()) < minDistance) return new Aim(null, aimed);
        return new Aim(spot, aimed);
    }

    private static Block searchNear(Location eye, Block base, int maxDrop) {
        Block best = null;
        double bestD = Double.MAX_VALUE;
        for (int dx = -1; dx <= 1; dx++) {
            for (int dz = -1; dz <= 1; dz++) {
                for (int dy = 1; dy >= -1; dy--) {
                    Block start = base.getRelative(dx, dy, dz);
                    Block g = dropToGround(start, maxDrop);
                    if (g == null) continue;
                    Location c = g.getLocation().add(0.5, 1.0, 0.5);
                    // le point doit rester visible depuis les yeux : la tolérance ne fait jamais passer un mur
                    if (!clearPath(eye, c)) continue;
                    double d = Math.abs(dx) + Math.abs(dz) + Math.abs(dy) * 0.5 + (base.getY() - g.getY()) * 0.1;
                    if (d < bestD) {
                        bestD = d;
                        best = g;
                    }
                }
            }
            if (best != null && bestD == 0) break;
        }
        return best;
    }

    // ── Choix d'une cible ────────────────────────────────────────────────────

    /**
     * Cible la plus proche du centre du regard (et non la plus proche du lanceur) parmi celles du cône,
     * visibles (pas derrière un mur). Bien plus naturel pour viser quelqu'un dans un groupe.
     */
    public static <T extends LivingEntity> T bestTarget(Player caster, List<T> candidates) {
        Location eye = caster.getEyeLocation();
        Vector look = eye.getDirection().normalize();
        return candidates.stream()
                .filter(e -> caster.hasLineOfSight(e))
                .min(Comparator.comparingDouble(e -> {
                    // La distance avant toute normalisation : Vector#normalize modifie le vecteur lui-même
                    Vector to = e.getLocation().add(0, e.getHeight() * 0.6, 0).toVector().subtract(eye.toVector());
                    return look.angle(to) + to.length() * 0.004;
                }))
                .orElse(null);
    }
}
