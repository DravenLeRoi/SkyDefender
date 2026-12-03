package fr.dravenleroi.skydefender.game;

import net.minecraft.network.protocol.game.ClientboundSetCameraPacket;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.craftbukkit.entity.CraftEntity;
import org.bukkit.craftbukkit.entity.CraftPlayer;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.Player;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;

/**
 * Caméra d'un joueur qui attend de revenir (réapparition, Pierre philosophale) : un support d'armure invisible et sans
 * boîte de collision, haut au-dessus de lui et tourné vers le ciel. Le joueur y est attaché en spectateur et n'y voit
 * rien, même sans le voile du pack : la cécité est posée sur la caméra elle-même, car un client attaché à une entité
 * montre ce que voit cette entité et non le joueur.
 */
public final class WaitCamera {

    private WaitCamera() {}

    /** Hauteur de la caméra au-dessus de l'endroit donné, et marge sous le plafond du monde. */
    private static final double UP = 80, TOP_MARGIN = 4;
    private static final int RESEND_TICKS = 10;
    private static final PotionEffect BLIND = new PotionEffect(PotionEffectType.BLINDNESS, 20 * 600, 0, false, false, false);

    /** Point d'attente au-dessus de {@code at}, regard vers le ciel. */
    public static Location above(Location at) {
        Location high = at.clone();
        high.setY(Math.max(at.getWorld().getMinHeight(), Math.min(at.getWorld().getMaxHeight() - TOP_MARGIN, at.getY() + UP)));
        high.setPitch(-90);
        return high;
    }

    public static ArmorStand spawn(Location high) {
        return high.getWorld().spawn(high, ArmorStand.class, a -> {
            a.setPersistent(false);
            a.setInvisible(true);
            a.setMarker(true);
            a.setGravity(false);
            a.setInvulnerable(true);
            a.setCanTick(false);
        });
    }

    /**
     * À chaque tick : le joueur reste spectateur, attaché à sa caméra. Le client ignore l'accroche tant qu'il ne
     * connaît pas la caméra (il vient de changer d'endroit) : elle est donc renvoyée régulièrement, avec la cécité.
     */
    public static void hold(Player p, ArmorStand camera) {
        if (p.getGameMode() != GameMode.SPECTATOR) p.setGameMode(GameMode.SPECTATOR);
        if (p.getSpectatorTarget() != camera) {
            if (p.getWorld() != camera.getWorld() || p.getLocation().distanceSquared(camera.getLocation()) > 4)
                p.teleport(camera.getLocation());
            p.setSpectatorTarget(camera);
        }
        if (Bukkit.getCurrentTick() % RESEND_TICKS != 0) return;
        ((CraftPlayer) p).getHandle().connection.send(new ClientboundSetCameraPacket(((CraftEntity) camera).getHandle()));
        p.sendPotionEffectChange(camera, BLIND);
    }

    /** Fin de l'attente : le joueur est détaché et la caméra retirée. */
    public static void release(Player p, ArmorStand camera) {
        if (camera == null) return;
        if (p != null && p.isOnline() && p.getGameMode() == GameMode.SPECTATOR && p.getSpectatorTarget() == camera)
            p.setSpectatorTarget(null);
        if (camera.isValid()) camera.remove();
    }
}
