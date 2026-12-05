package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.spells.Freeze;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.FireworkEffect;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.block.Block;
import org.bukkit.block.data.BlockData;
import org.bukkit.block.data.Waterlogged;
import org.bukkit.block.data.type.Slab;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Firework;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.FireworkMeta;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.BoundingBox;

import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/**
 * Retour d'un défenseur sur l'île, à un point fixe. Un feu d'artifice y détruit ce que les joueurs ont posé, blocs et
 * liquides, à {@value #AROUND} blocs autour et sur {@value #HEIGHT} de haut (les objets tombent au sol, un coffre lâche
 * son contenu) ; le château d'origine, le drapeau et son support ne bougent pas. Après une réapparition ou une Pierre
 * philosophale, il a aussi quelques secondes de Force 1 et de Résistance 2, même s'il attaque. L'arrivée par un feu de
 * camp n'a que le nettoyage.
 */
public final class DefenderReturn {

    private DefenderReturn() {}

    private static final int AROUND = 3, HEIGHT = 4;
    /** Force 1 et Résistance 2 (niveaux comptés à partir de 0). Jusqu'au 5 décembre 2026 : Force 5 et Résistance 5. */
    private static final int STRENGTH_LEVEL = 0, RESISTANCE_LEVEL = 1;
    /** Second passage : du sable ou du gravier posé plus haut a pu tomber entre-temps. */
    private static final long SECOND_PASS_TICKS = 20;
    private static final NamespacedKey FIREWORK_KEY = new NamespacedKey("skydefender", "defender_return");

    /** Terre qui change d'elle-même (herbe qui pousse ou qui meurt) : ce n'est pas un bloc posé. */
    private static final Set<Material> SOIL = Set.of(Material.DIRT, Material.GRASS_BLOCK, Material.MYCELIUM,
            Material.PODZOL, Material.DIRT_PATH, Material.FARMLAND);

    /** Ce qu'il y avait autour des deux points de retour au départ de la partie : le reste a été posé par un joueur. */
    private static final Map<Block, BlockData> original = new HashMap<>();

    /** Départ d'une partie : retient l'état des alentours des points de retour. */
    public static void capture() {
        original.clear();
        for (Location at : new Location[]{SkyDefender.map().defenderSpawn(), SkyDefender.map().campfireArrival()})
            for (Block b : zone(at)) original.put(b, b.getBlockData());
    }

    public static void reset() {
        original.clear();
    }

    private static Block[] zone(Location at) {
        Block feet = at.getBlock();
        Block[] out = new Block[(2 * AROUND + 1) * (2 * AROUND + 1) * HEIGHT];
        int i = 0;
        for (int y = 0; y < HEIGHT; y++)
            for (int x = -AROUND; x <= AROUND; x++)
                for (int z = -AROUND; z <= AROUND; z++)
                    out[i++] = feet.getRelative(x, y, z);
        return out;
    }

    /** Secondes de Force 1 et de Résistance 2 après un retour (0 = aucune). */
    public static int seconds() {
        return Math.max(0, SkyDefender.inst.getConfig().getInt("def.respawn-power", 5));
    }

    /** Vrai si un drapeau posé là gênerait un défenseur qui revient (réapparition ou feu de camp). */
    public static boolean blocks(Block b) {
        if (!b.getWorld().equals(SkyDefender.map().world())) return false;
        BoundingBox cube = BoundingBox.of(b);
        return body(SkyDefender.map().defenderSpawn()).overlaps(cube) || body(SkyDefender.map().campfireArrival()).overlaps(cube);
    }

    private static BoundingBox body(Location feet) {
        return BoundingBox.of(feet.clone().add(-0.3, 0, -0.3), feet.clone().add(0.3, 1.8, 0.3));
    }

    /** Réapparition ou Pierre philosophale : le défenseur est ramené à son point, qui est dégagé, et protégé. */
    public static void arrive(Player p) {
        Location at = SkyDefender.map().defenderSpawn();
        clear(at);
        p.teleport(at);
        firework(at);
        int s = seconds();
        if (s <= 0) return;
        p.addPotionEffect(new PotionEffect(PotionEffectType.STRENGTH, s * 20, STRENGTH_LEVEL, false, true, true));
        p.addPotionEffect(new PotionEffect(PotionEffectType.RESISTANCE, s * 20, RESISTANCE_LEVEL, false, true, true));
        Stats st = SkyDefender.game().stats().get(p.getUniqueId());
        if (st != null) st.returnUntil = System.currentTimeMillis() + s * 1000L;
    }

    /** Arrivée par un feu de camp : le point est dégagé, avec un feu d'artifice s'il y avait quelque chose à détruire. */
    public static void campfire(Location at) {
        if (clear(at)) firework(at);
    }

    /** Détruit ce que les joueurs ont posé autour de ce point. @return vrai s'il y avait quelque chose */
    private static boolean clear(Location at) {
        boolean any = sweep(at);
        if (any) Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            if (SkyDefender.game().isPlaying()) sweep(at);
        }, SECOND_PASS_TICKS);
        return any;
    }

    private static boolean sweep(Location at) {
        boolean any = false;
        for (Block b : zone(at)) {
            BlockData was = original.get(b);
            if (was == null || Flag.isFlagOrSupport(b) || Freeze.isFrozen(b)) continue;
            BlockData now = b.getBlockData();
            Material before = was.getMaterial(), type = now.getMaterial();
            if (type.isAir()) continue;

            if (type == before) {
                // Bloc du château : seul ce qu'on y a ajouté s'en va (eau versée dedans, seconde dalle)
                if (now instanceof Slab s && was instanceof Slab o && s.getType() == Slab.Type.DOUBLE
                        && o.getType() != Slab.Type.DOUBLE) {
                    b.setBlockData(was);
                    b.getWorld().dropItemNaturally(b.getLocation().add(0.5, 0.5, 0.5), new ItemStack(type));
                    any = true;
                } else if (now instanceof Waterlogged w && was instanceof Waterlogged o && w.isWaterlogged() && !o.isWaterlogged()) {
                    w.setWaterlogged(false);
                    b.setBlockData(w);
                    any = true;
                }
                continue;
            }
            if (SOIL.contains(type) && SOIL.contains(before)) continue;

            if (b.isLiquid() || type == Material.FIRE || type == Material.SOUL_FIRE) b.setType(Material.AIR);
            else {
                b.breakNaturally();
                if (b.isLiquid()) b.setType(Material.AIR);   // il contenait de l'eau
            }
            any = true;
        }
        return any;
    }

    private static void firework(Location at) {
        Firework f = at.getWorld().spawn(at.clone().add(0, 1.2, 0), Firework.class, fw -> {
            FireworkMeta meta = fw.getFireworkMeta();
            meta.addEffect(FireworkEffect.builder()
                    .withColor(Color.fromRGB(0x067CFF), Color.fromRGB(0xFFD75A))
                    .withFade(Color.WHITE)
                    .with(FireworkEffect.Type.BALL_LARGE)
                    .trail(true).flicker(true).build());
            fw.setFireworkMeta(meta);
            fw.getPersistentDataContainer().set(FIREWORK_KEY, PersistentDataType.BYTE, (byte) 1);
        });
        f.detonate();
    }

    /** Feu d'artifice d'un retour : il ne blesse personne (voir GameListener). */
    public static boolean isFirework(Entity e) {
        return e instanceof Firework f && f.getPersistentDataContainer().has(FIREWORK_KEY, PersistentDataType.BYTE);
    }
}
