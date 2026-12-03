package fr.dravenleroi.skydefender.furniture;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.lobby.EditMode;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.World;
import org.bukkit.entity.Display;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Transformation;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Aperçu « fantôme » : tant qu'un éditeur tient un objet 3D (ou un ensemble) et vise un bloc, le meuble apparaît
 * là où le clic droit le poserait, à la bonne orientation, cerné d'un contour vert. Lui seul le voit.
 * Les fantômes sont des ItemDisplay non sauvegardées, sans identifiant de meuble : elles ne se cliquent pas, ne
 * comptent pas comme meubles et n'entrent jamais dans le modèle de carte.
 */
final class FurniturePreview {

    private FurniturePreview() {}

    static final String TAG = "skydefender_ghost";
    private static final double REACH = 5.0;

    private record Ghost(String key, List<ItemDisplay> parts) {}

    private static final Map<UUID, Ghost> ghosts = new HashMap<>();

    static void start(SkyDefender plugin) {
        Bukkit.getScheduler().runTaskTimer(plugin, FurniturePreview::tick, 20L, 2L);
    }

    static void clearAll() {
        for (Ghost g : ghosts.values()) g.parts().forEach(ItemDisplay::remove);
        ghosts.clear();
    }

    static void clear(Player player) {
        Ghost g = ghosts.remove(player.getUniqueId());
        if (g != null) g.parts().forEach(ItemDisplay::remove);
    }

    private static void tick() {
        if (ghosts.isEmpty() && !EditMode.anyEditing()) return;
        ghosts.entrySet().removeIf(e -> {
            Player p = Bukkit.getPlayer(e.getKey());
            if (p != null && p.isOnline()) return false;
            e.getValue().parts().forEach(ItemDisplay::remove);
            return true;
        });
        for (Player p : Bukkit.getOnlinePlayers()) update(p);
    }

    private static void update(Player p) {
        if (!EditMode.isEditing(p)) {
            clear(p);
            return;
        }
        ItemStack hand = p.getInventory().getItemInMainHand();
        FurnitureType type = Furniture.typeOf(hand);
        FurnitureSet set = type == null ? Furniture.setOf(hand) : null;
        RayTraceResult hit = type == null && set == null ? null : p.rayTraceBlocks(REACH);
        if (hit == null || hit.getHitBlock() == null || hit.getHitBlockFace() == null) {
            clear(p);
            return;
        }
        World w = p.getWorld();
        double[] a = Furniture.aim(p, type != null ? type.mount() : FurnitureType.Mount.FLOOR, hit.getHitBlock(),
                hit.getHitBlockFace(), hit.getHitPosition().toLocation(w));
        List<FurnitureSet.Spot> spots = type != null ? FurnitureSet.single(type, a[0], a[1], a[2], (float) a[3])
                : set.spots(a[0], a[1], a[2], (float) a[3]);
        String key = (type != null ? "t:" + type.id() : "s:" + set.id()) + "@" + w.getName();

        Ghost g = ghosts.get(p.getUniqueId());
        if (g != null && (!g.key().equals(key) || g.parts().size() != spots.size() || g.parts().stream().anyMatch(d -> !d.isValid()))) {
            clear(p);
            g = null;
        }
        if (g == null) {
            List<ItemDisplay> parts = new ArrayList<>();
            for (FurnitureSet.Spot s : spots) parts.add(spawn(p, w, s));
            ghosts.put(p.getUniqueId(), new Ghost(key, parts));
            return;
        }
        for (int i = 0; i < spots.size(); i++) {
            FurnitureSet.Spot s = spots.get(i);
            ItemDisplay d = g.parts().get(i);
            Location at = d.getLocation();
            if (Math.abs(at.getX() - s.x()) > 1e-4 || Math.abs(at.getY() - s.y()) > 1e-4 || Math.abs(at.getZ() - s.z()) > 1e-4
                    || Math.abs(Furniture.wrap(at.getYaw() - s.yaw())) > 0.01f)
                d.teleport(new Location(w, s.x(), s.y(), s.z(), s.yaw(), 0));
        }
    }

    private static ItemDisplay spawn(Player viewer, World w, FurnitureSet.Spot s) {
        ItemDisplay ghost = w.spawn(new Location(w, s.x(), s.y(), s.z(), s.yaw(), 0), ItemDisplay.class, d -> {
            d.setItemStack(Furniture.item(s.type()));
            d.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.NONE);
            d.setTransformation(new Transformation(new Vector3f(0, 0.5f, 0), new Quaternionf(), new Vector3f(1, 1, 1), new Quaternionf()));
            d.setPersistent(false);
            d.setVisibleByDefault(false);
            d.setGlowing(true);
            d.setGlowColorOverride(Color.fromRGB(0x7CFF8A));
            d.setBrightness(new Display.Brightness(15, 15));
            d.setTeleportDuration(1);
            d.addScoreboardTag(TAG);
        });
        viewer.showEntity(SkyDefender.inst, ghost);
        return ghost;
    }
}
