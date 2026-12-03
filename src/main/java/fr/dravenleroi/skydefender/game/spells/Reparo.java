package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.Flag;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellParam;
import fr.dravenleroi.skydefender.game.spells.system.Tunable;
import fr.dravenleroi.skydefender.lobby.Training;
import com.destroystokyo.paper.event.block.BlockDestroyEvent;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.FluidCollisionMode;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.BlockState;
import org.bukkit.block.TileState;
import org.bukkit.block.data.Bisected;
import org.bukkit.block.data.BlockData;
import org.bukkit.block.data.type.Stairs;
import org.bukkit.block.data.type.TrapDoor;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.FallingBlock;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockBurnEvent;
import org.bukkit.event.block.BlockExplodeEvent;
import org.bukkit.event.block.BlockMultiPlaceEvent;
import org.bukkit.event.block.BlockPistonExtendEvent;
import org.bukkit.event.block.BlockPistonRetractEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.entity.EntityChangeBlockEvent;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.world.WorldUnloadEvent;
import org.bukkit.util.BoundingBox;
import org.bukkit.util.RayTraceResult;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Reparo : pensé pour les défenseurs. Les blocs cassés récemment (à la main, par une explosion, par le feu ou par
 * Bombarda) autour du point visé reprennent leur place, de bas en haut, en une demi-seconde. Aperçu : cercle argenté
 * de la zone, au point visé.
 *
 * Journal : chaque bloc cassé en partie (ou au camp d'entraînement) est noté avec son état d'origine, les deux moitiés
 * ensemble pour une porte ou une haute plante. Les blocs à contenu (coffres, fours, bannières, panneaux…) ne sont jamais
 * notés : les recréer vides serait trompeur ; ni ce qu'on remplace en construisant (herbe, neige…), ni les explosifs.
 * Un bloc réparé ne donne plus rien quand on le recasse, de quelque façon que ce soit, et un piston ne le déplace pas
 * (sinon Reparo servirait à multiplier les blocs).
 */
public class Reparo implements Spell, Tunable, Aimable, Listener {

    private static final double RANGE = 30;
    /** Durée de vie maximale d'une entrée du journal, quel que soit le réglage (millisecondes). */
    private static final long MAX_MEMORY_MS = 300_000;
    private static final int MAX_LOG = 20_000;

    private static final SpellParam RADIUS = new SpellParam("radius", "RAYON", "Rayon de réparation",
            "Rayon (en blocs) autour du point visé dans lequel les blocs cassés sont remis en place.",
            Material.COMPASS, 4, 1, 8, 1, 2, "BL.", false);
    private static final SpellParam MEMORY = new SpellParam("memory", "MÉMOIRE", "Mémoire des dégâts",
            "Ancienneté maximale (en secondes) d'un bloc cassé pour qu'il puisse être réparé.",
            Material.CLOCK, 90, 10, 300, 10, 30, "S", false);
    private static final SpellParam MAX_BLOCKS = new SpellParam("max-blocks", "BLOCS MAX", "Blocs par sort",
            "Nombre maximal de blocs remis en place par un seul lancer.",
            Material.BRICKS, 64, 8, 256, 8, 32, "", false);

    private record Broken(BlockData data, long at) {}

    /** Blocs cassés récemment, du plus ancien au plus récent. */
    private static final Map<Block, Broken> LOG = new LinkedHashMap<>();
    /** Blocs remis en place par Reparo : ils ne lâchent plus rien. */
    private static final Set<Block> REPAIRED = new HashSet<>();

    @Override
    public String getName() { return "Reparo"; }

    @Override
    public String getDescription() {
        return "Remet en place les blocs cassés récemment autour du point visé : ponts, murs et remparts se reconstruisent.";
    }

    @Override
    public int getCooldownTicks() { return 20 * 25; }

    @Override
    public int getUnlockLevels() { return 5; }

    @Override
    public Type getType() { return Type.DEFENSIVE; }

    @Override
    public List<SpellParam> params() {
        return List.of(RADIUS, MEMORY, MAX_BLOCKS);
    }

    // ── Visée ────────────────────────────────────────────────────────────────

    private static Location aimed(Player p) {
        RayTraceResult r = p.rayTraceBlocks(RANGE, FluidCollisionMode.NEVER);
        if (r != null) return r.getHitPosition().toLocation(p.getWorld());
        return p.getEyeLocation().add(p.getLocation().getDirection().multiply(RANGE));
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        float r = (float) RADIUS.value(this);
        view.marker("zone", "fx/zone/argent", aimed(caster).add(0, 0.05, 0), SpellFx.grounded(r, 0.1f));
    }

    // ── Lancer ───────────────────────────────────────────────────────────────

    @Override
    public boolean cast(Player player) {
        Location center = aimed(player);
        if (fr.dravenleroi.skydefender.game.Shield.separates(player.getEyeLocation(), center)) return false;
        World world = center.getWorld();
        double radius = RADIUS.value(this);
        long maxAge = MEMORY.ticks(this) * 50L;
        int max = (int) MAX_BLOCKS.value(this);
        SpellAim.clear(player);
        prune();

        long now = System.currentTimeMillis();
        List<Map.Entry<Block, Broken>> todo = new ArrayList<>();
        for (Map.Entry<Block, Broken> e : LOG.entrySet()) {
            Block b = e.getKey();
            if (!b.getWorld().equals(world) || now - e.getValue().at() > maxAge) continue;
            if (b.getLocation().add(0.5, 0.5, 0.5).distanceSquared(center) > radius * radius) continue;
            if (!restorable(b, e.getValue())) continue;
            todo.add(e);
        }
        if (todo.isEmpty()) return false;
        // De bas en haut, puis du centre vers le bord (les supports d'abord)
        todo.sort(Comparator.<Map.Entry<Block, Broken>>comparingInt(e -> e.getKey().getY())
                .thenComparingDouble(e -> e.getKey().getLocation().distanceSquared(center)));
        if (todo.size() > max) todo = new ArrayList<>(todo.subList(0, max));

        SpellFx.sound(player.getLocation(), "spell.reparo", 1.2f, 1f);
        ItemDisplay ring = SpellFx.spawn(center.clone().add(0, 0.05, 0), "fx/zone/argent", SpellFx.grounded(0.3f, 0.1f));
        SpellFx.animate(ring, SpellFx.grounded((float) radius, (float) radius, 0.1f, SpellFx.yaw(90)), 8);
        SpellFx.shrinkAndRemove(ring, 6, 18);
        world.spawnParticle(Particle.END_ROD, center, 30, radius * 0.4, 0.5, radius * 0.4, 0.04);

        List<Map.Entry<Block, Broken>> queue = todo;
        int perTick = Math.max(1, (int) Math.ceil(queue.size() / 12.0));
        final int[] index = {0};
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, task -> {
            for (int k = 0; k < perTick && index[0] < queue.size(); k++) {
                Map.Entry<Block, Broken> e = queue.get(index[0]++);
                Block b = e.getKey();
                if (LOG.get(b) != e.getValue() || !restorable(b, e.getValue())) continue;
                restore(b);
                Block other = otherHalf(b, e.getValue().data());
                if (other != null) restore(other);
                Location c = b.getLocation().add(0.5, 0.5, 0.5);
                world.spawnParticle(Particle.BLOCK, c, 10, 0.3, 0.3, 0.3, 0.05, e.getValue().data());
                world.spawnParticle(Particle.END_ROD, c, 2, 0.3, 0.3, 0.3, 0.02);
                if (k == 0) SpellFx.sound(c, "spell.reparo_block", 0.8f, 0.9f + (float) Math.random() * 0.3f);
            }
            if (index[0] >= queue.size()) task.cancel();
        }, 2L, 1L);
        return true;
    }

    /** Remet en place un bloc noté. */
    private static void restore(Block b) {
        b.setBlockData(LOG.remove(b).data(), false);
        REPAIRED.add(b);
    }

    /** Case de l'autre moitié d'une porte ou d'une haute plante, ou null si le bloc est d'un seul tenant. */
    private static Block otherHalf(Block b, BlockData data) {
        if (!(data instanceof Bisected half) || data instanceof Stairs || data instanceof TrapDoor) return null;
        return b.getRelative(half.getHalf() == Bisected.Half.BOTTOM ? BlockFace.UP : BlockFace.DOWN);
    }

    /** Vrai si ce sont les deux moitiés d'un même bloc. */
    private static boolean paired(BlockData a, BlockData b) {
        return a.getMaterial() == b.getMaterial() && a instanceof Bisected x && b instanceof Bisected y && x.getHalf() != y.getHalf();
    }

    /** Le bloc noté peut revenir, et avec lui son autre moitié s'il en a une : les deux ensemble, ou aucune. */
    private static boolean restorable(Block b, Broken broken) {
        if (!canRestore(b)) return false;
        Block other = otherHalf(b, broken.data());
        if (other == null) return true;
        Broken half = LOG.get(other);
        return half != null && paired(broken.data(), half.data()) && canRestore(other);
    }

    /** La place est libre (air, eau, herbe, feu…), personne ne s'y tient, ce n'est pas le drapeau. */
    private static boolean canRestore(Block b) {
        if (!b.isReplaceable()) return false;
        Location flag = Flag.getLocation();
        if (flag != null && flag.getWorld().equals(b.getWorld()) && flag.getBlockX() == b.getX()
                && flag.getBlockY() == b.getY() && flag.getBlockZ() == b.getZ()) return false;
        return b.getWorld().getNearbyEntities(BoundingBox.of(b),
                e -> e instanceof LivingEntity && !(e instanceof ArmorStand) && !e.isDead()
                        && !(e instanceof Player p && p.getGameMode() == GameMode.SPECTATOR)).isEmpty();
    }

    // ── Journal des blocs cassés ─────────────────────────────────────────────

    /** On ne garde la trace des blocs cassés qu'en partie et au camp d'entraînement. */
    private static boolean logging(Block b) {
        if (b.getWorld().getName().equals(Training.WORLD_NAME)) return true;
        return SkyDefender.game().isPlaying();
    }

    /** Note qu'un bloc va être cassé (appelé aussi par Bombarda, qui casse sans évènement). */
    public static void record(Block b) {
        if (!logging(b) || !note(b)) return;
        Block other = otherHalf(b, b.getBlockData());
        if (other != null && paired(b.getBlockData(), other.getBlockData())) note(other);
        if (LOG.size() > MAX_LOG) prune();
    }

    private static boolean note(Block b) {
        Material type = b.getType();
        // Herbe, neige, feu… : on les remplace en construisant, ce n'est pas un bloc cassé. Explosifs : jamais recréés
        if (type.isAir() || b.isReplaceable() || type == Material.TNT || type == Material.RESPAWN_ANCHOR) return false;
        if (b.getState(false) instanceof TileState || Freeze.isFrozen(b)) return false;
        LOG.remove(b);
        LOG.put(b, new Broken(b.getBlockData(), System.currentTimeMillis()));
        return true;
    }

    /** Un bloc réparé qui disparaît ne lâche rien ; vrai s'il était réparé. */
    public static boolean consumeRepaired(Block b) {
        return REPAIRED.remove(b);
    }

    /** Vrai si ce bloc a été remis en place par Reparo. */
    public static boolean isRepaired(Block b) {
        return REPAIRED.contains(b);
    }

    /**
     * Oublie les blocs trop anciens, jusqu'au premier qui ne l'est pas (le journal est en ordre). Journal trop long : un
     * millier d'entrées d'un coup, pour ne pas recommencer à chaque bloc cassé.
     */
    private static void prune() {
        long limit = System.currentTimeMillis() - MAX_MEMORY_MS;
        boolean full = LOG.size() > MAX_LOG;
        for (Iterator<Broken> it = LOG.values().iterator(); it.hasNext(); ) {
            if (it.next().at() >= limit && !(full && LOG.size() > MAX_LOG - 1000)) break;
            it.remove();
        }
    }

    /** Nouvelle partie : rien à réparer de la précédente. */
    public static void reset() {
        LOG.clear();
        REPAIRED.clear();
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBreak(BlockBreakEvent e) {
        Block b = e.getBlock();
        if (REPAIRED.remove(b)) {
            e.setDropItems(false);
            e.setExpToDrop(0);
        }
        record(b);
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBurn(BlockBurnEvent e) {
        REPAIRED.remove(e.getBlock());
        record(e.getBlock());
    }

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onEntityExplode(EntityExplodeEvent e) {
        explode(e.blockList());
    }

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onBlockExplode(BlockExplodeEvent e) {
        explode(e.blockList());
    }

    /** Explosion : tout est noté ; les blocs réparés disparaissent sans rien lâcher. */
    private static void explode(List<Block> blocks) {
        for (Iterator<Block> it = blocks.iterator(); it.hasNext(); ) {
            Block b = it.next();
            record(b);
            if (REPAIRED.remove(b)) {
                it.remove();
                b.setType(Material.AIR);
            }
        }
    }

    // ── Blocs réparés : ils ne rapportent rien, où qu'ils finissent ──────────

    /** Marque portée par un bloc réparé qui tombe (sable, gravier…). */
    private static final String FALLING_TAG = "skydefender_repare";

    /**
     * Un autre bloc prend la place d'un bloc réparé : lui donnera normalement ses objets (et son contenu). Le même bloc
     * complété (seconde dalle, bougie…) reste réparé.
     */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onPlace(BlockPlaceEvent e) {
        if (REPAIRED.isEmpty()) return;
        if (e.getBlockReplacedState().getType() != e.getBlockPlaced().getType()) REPAIRED.remove(e.getBlockPlaced());
        if (e instanceof BlockMultiPlaceEvent multi)
            for (BlockState s : multi.getReplacedBlockStates())
                if (s.getType() != s.getBlock().getType()) REPAIRED.remove(s.getBlock());
    }

    @EventHandler(ignoreCancelled = true)
    public void onPistonExtend(BlockPistonExtendEvent e) {
        if (!REPAIRED.isEmpty() && e.getBlocks().stream().anyMatch(REPAIRED::contains)) e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onPistonRetract(BlockPistonRetractEvent e) {
        if (!REPAIRED.isEmpty() && e.getBlocks().stream().anyMatch(REPAIRED::contains)) e.setCancelled(true);
    }

    /** Bloc réparé qui disparaît avec son support (torche, rail, moitié de porte…). */
    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onDestroy(BlockDestroyEvent e) {
        if (!REPAIRED.remove(e.getBlock())) return;
        e.setWillDrop(false);
        e.setExpToDrop(0);
    }

    /** Bloc réparé qui tombe : il reste réparé là où il se pose, et ne lâche rien s'il se brise en tombant. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onFall(EntityChangeBlockEvent e) {
        if (!(e.getEntity() instanceof FallingBlock f)) return;
        if (e.getTo() == f.getBlockData().getMaterial()) {
            if (f.getScoreboardTags().contains(FALLING_TAG)) REPAIRED.add(e.getBlock());
        } else if (REPAIRED.remove(e.getBlock())) {
            f.addScoreboardTag(FALLING_TAG);
            f.setDropItem(false);
        }
    }

    @EventHandler
    public void onWorldUnload(WorldUnloadEvent e) {
        World w = e.getWorld();
        LOG.keySet().removeIf(b -> b.getWorld().equals(w));
        REPAIRED.removeIf(b -> b.getWorld().equals(w));
    }
}
