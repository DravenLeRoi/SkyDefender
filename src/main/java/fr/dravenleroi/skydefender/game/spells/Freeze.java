package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.effects.ControlImmunity;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.Shield;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.SafeSpot;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.Tag;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.data.BlockData;
import org.bukkit.block.data.type.Slab;
import org.bukkit.block.data.type.Stairs;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockExplodeEvent;
import org.bukkit.event.block.BlockPistonExtendEvent;
import org.bukkit.event.block.BlockPistonRetractEvent;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerTeleportEvent;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.scheduler.BukkitTask;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.UUID;
import java.util.function.Predicate;

/**
 * Imobulus : gèle la zone autour du lanceur (sol changé en glace, 10 blocs), des pics de glace 3D (fx/imobulus)
 * jaillissent du sol et emprisonnent les ennemis gelés, puis volent en éclats. Un joueur gelé ne peut lancer aucun sort de
 * déplacement ; s'il échappe à la glace (Protego, Switch d'un allié…), elle ne le reprend pas. Aperçu : cercle de la zone,
 * ennemis visibles en surbrillance.
 */
public class Freeze implements Spell, Aimable, Listener {

    private static final int RADIUS = 10;
    private static final int DURATION = 50; // 2,5 secondes
    private static final Random RANDOM = new Random();

    @Override
    public String getName() {
        return "Imobulus";
    }

    @Override
    public String getDescription() {
        return "Gèle la zone autour de vous, immobilisant les ennemis pris dans les glaces pendant quelques secondes.";
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 30;
    }

    @Override
    public int getUnlockLevels() {
        return 8;
    }

    @Override
    public Type getType() {
        return Type.CONTROL;
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        Location feet = SafeSpot.ground(caster.getLocation(), 0.03);
        view.marker("zone", "fx/zone/glace", feet, SpellFx.grounded(RADIUS, 0.1f));
        // Seulement les ennemis que le lanceur voit : l'aperçu ne révèle personne derrière un mur ni sous la Cape
        Targeting.playersAround(caster, feet, RADIUS).stream()
                .filter(p -> Targeting.canControl(caster, p) && Targeting.canAim(caster, p) && caster.hasLineOfSight(p)
                        && !Shield.separates(feet, p.getLocation()))
                .forEach(view::glow);
    }

    @Override
    public boolean cast(Player player) {
        // Zone centrée au sol, même si l'on saute au moment du lancer
        Location center = SafeSpot.ground(player.getLocation(), 0.0);
        World world = player.getWorld();
        int radius = RADIUS;
        SpellAim.clear(player);

        // Blocs gelés et leur état d'origine, remis à la fin du sort (ou à l'arrêt du plugin)
        Map<Block, BlockData> original = new LinkedHashMap<>();

        int cx = center.getBlockX(), cy = center.getBlockY(), cz = center.getBlockZ();
        Predicate<Block> sameSide = Shield.sameSide(center);
        for (int x = -radius; x <= radius; x++) {
            for (int z = -radius; z <= radius; z++) {
                if (x * x + z * z > radius * radius) continue;
                for (int y = -radius; y <= radius; y++) {
                    int by = cy + y;
                    if (by < world.getMinHeight() || by >= world.getMaxHeight()) continue;

                    Block block = world.getBlockAt(cx + x, by, cz + z);
                    if (!sameSide.test(block)) continue;
                    BlockData data = block.getBlockData();
                    BlockData frozen = frozenVersion(data);
                    if (frozen == null || !exposed(block)) continue;
                    // Les blocs à inventaire/données (coffres, fours, bannières, panneaux…) ne sont jamais gelés :
                    // les remplacer détruirait leur contenu
                    if (block.getState(false) instanceof org.bukkit.block.TileState) continue;

                    original.put(block, data);
                    // Sans physique : les plantes, torches, rails ou portes posés contre ces blocs ne tombent pas
                    block.setBlockData(frozen, false);
                }
            }
        }

        FROZEN_BLOCKS.addAll(original.keySet());
        Runnable restore = () -> {
            original.forEach((block, data) -> block.setBlockData(data, false));
            FROZEN_BLOCKS.removeAll(original.keySet());
        };
        ACTIVE.add(restore);

        List<ItemDisplay> spikes = new ArrayList<>();

        // Onde de gel qui s'étend + couronne de pics de glace au bord de la zone
        Location feet = center.clone().add(0, 0.04, 0);
        ItemDisplay wave = SpellFx.spawn(feet, "fx/zone/glace", SpellFx.grounded(0.4f, 0.1f));
        SpellFx.animate(wave, SpellFx.grounded(radius, radius, 0.1f, SpellFx.yaw(45)), 6);
        SpellFx.shrinkAndRemove(wave, 4, DURATION);
        for (int i = 0; i < 18; i++) {
            double a = i * Math.PI * 2 / 18 + RANDOM.nextDouble() * 0.3;
            double r = radius - 0.8 - RANDOM.nextDouble() * 2.5;
            Location at = groundAt(center.clone().add(Math.cos(a) * r, 0, Math.sin(a) * r));
            if (at == null) continue;
            spikes.add(spike(at, 0.6f + RANDOM.nextFloat() * 0.5f, i * 1L));
        }

        world.spawnParticle(Particle.SNOWFLAKE, center, 200, radius, 0.5, radius, 0.1);
        world.spawnParticle(Particle.ITEM_SNOWBALL, center.clone().add(0, 0.5, 0), 40, radius * 0.6, 0.3, radius * 0.6, 0.1);
        SpellFx.sound(center, "spell.imobulus", 1.5f, 1f);

        Object cast = new Object();
        // Joueurs déjà pris par cette glace, qu'elle les retienne encore ou non
        Set<UUID> caught = new HashSet<>();
        final int[] elapsed = {0};
        // Immobilise les joueurs dans la zone toutes les 5 ticks
        BukkitTask freezeTask = Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, () -> {
            Set<UUID> reached = new HashSet<>();
            for (Player p : Targeting.playersAround(player, center, radius)) {
                UUID id = p.getUniqueId();
                if (Shield.separates(center, p.getLocation())) continue;

                if (!caught.contains(id)) {
                    // Immunisé aux contrôles, ou déjà retenu par une autre glace : celle-ci ne le prend pas
                    if (ControlImmunity.isImmune(p) || Effect.FROZEN.hasEffect(p)) continue;
                    caught.add(id);
                    Effect.FROZEN.apply(p, DURATION - elapsed[0]);
                    ControlImmunity.controlled(p, DURATION - elapsed[0]);
                    GamePlayerInteracts.tag(p, player);
                    HELD.put(id, new Hold(cast, p.getLocation()));
                    // Prison de glace autour du joueur gelé
                    spikes.add(spike(p.getLocation(), 1.25f, 0));
                    world.spawnParticle(Particle.BLOCK, p.getLocation().add(0, 1, 0), 30, 0.4, 0.8, 0.4, 0.1,
                            Material.ICE.createBlockData());
                }
                if (!isHeld(id, cast) || !Effect.FROZEN.hasEffect(p)) continue;

                reached.add(id);
                p.addPotionEffect(new PotionEffect(PotionEffectType.SLOWNESS, 10, 10, false, false));
                world.spawnParticle(Particle.SNOWFLAKE, p.getLocation().add(0, 1, 0), 5, 0.3, 0.5, 0.3, 0.01);
                hold(p, HELD.get(id).at());
            }
            // Passé sous Protego, sorti de la zone, mort… : il n'est plus retenu, et n'est plus gelé
            for (UUID id : caught)
                if (!reached.contains(id) && isHeld(id, cast)) release(id);

            elapsed[0] += 5;
        }, 0L, 5L);

        // Restaure les blocs après la durée, les pics volent en éclats
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            freezeTask.cancel();
            for (UUID id : caught) {
                if (!isHeld(id, cast)) continue;
                HELD.remove(id);
                Player p = Bukkit.getPlayer(id);
                if (p != null) p.setFallDistance(0);   // pris en l'air : seule la chute à venir compte
            }
            ACTIVE.remove(restore);
            restore.run();
            for (ItemDisplay s : spikes) {
                if (!s.isValid()) continue;
                s.getWorld().spawnParticle(Particle.BLOCK, s.getLocation().add(0, 0.6, 0), 25, 0.4, 0.6, 0.4, 0.1,
                        Material.ICE.createBlockData());
                SpellFx.shrinkAndRemove(s, 3, 1);
            }
            world.spawnParticle(Particle.CLOUD, center, 40, radius, 0.5, radius, 0.05);
            SpellFx.sound(center, "spell.imobulus_shatter", 1.5f, 1f);
        }, DURATION);

        return true;
    }

    // ── Joueurs retenus ──────────────────────────────────────────────────────

    /** Joueur pris dans les glaces : le lancer qui le retient, et l'endroit. */
    private record Hold(Object cast, Location at) {}

    private static final Map<UUID, Hold> HELD = new HashMap<>();
    /** Vrai pendant que la glace elle-même remet un joueur à sa place. */
    private static boolean holding;
    /** Déplacé de plus que cela par autre chose que la glace, un joueur lui a échappé (blocs). */
    private static final double ESCAPE = 2;

    private static boolean isHeld(UUID id, Object cast) {
        Hold h = HELD.get(id);
        return h != null && h.cast() == cast;
    }

    /** Remet le joueur là où la glace l'a pris, regard conservé. */
    private static void hold(Player p, Location at) {
        at.setPitch(p.getPitch());
        at.setYaw(p.getYaw());
        if (at.distance(p.getLocation()) <= 0.1) return;
        holding = true;
        try {
            p.teleport(at);
        } finally {
            holding = false;
        }
        p.setFallDistance(0);
    }

    /** La glace lâche ce joueur avant l'heure. */
    private static void release(UUID id) {
        if (HELD.remove(id) == null) return;
        Player p = Bukkit.getPlayer(id);
        if (p != null) Effect.FROZEN.remove(p);
    }

    /** Déplacé par autre chose que la glace (Switch, portail, réapparition…) : elle ne le ramène pas. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onTeleport(PlayerTeleportEvent e) {
        if (holding) return;
        Hold h = HELD.get(e.getPlayer().getUniqueId());
        if (h == null) return;
        Location to = e.getTo();
        if (h.at().getWorld().equals(to.getWorld()) && h.at().distanceSquared(to) <= ESCAPE * ESCAPE) return;
        release(e.getPlayer().getUniqueId());
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        release(e.getPlayer().getUniqueId());
    }

    // ── Gel du sol ───────────────────────────────────────────────────────────

    /** Gels en cours (remise en état de leurs blocs), pour tout restaurer si le plugin s'arrête pendant un sort. */
    private static final List<Runnable> ACTIVE = new ArrayList<>();

    /** Blocs actuellement changés en glace par un Imobulus en cours. */
    private static final Set<Block> FROZEN_BLOCKS = new HashSet<>();

    /**
     * La glace d'Imobulus ne se casse pas : elle redevient le bloc d'origine à la fin du sort, et la miner
     * permettrait de traverser en deux secondes un mur d'obsidienne changé en glace.
     */
    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onBreakFrozen(BlockBreakEvent e) {
        if (!FROZEN_BLOCKS.contains(e.getBlock())) return;
        e.setCancelled(true);
        SpellHud.flash(e.getPlayer(), Component.text("Ce bloc est pris dans les glaces d'Imobulus",
                TextColor.color(150, 215, 255)));
    }

    /** Une explosion n'emporte pas la glace d'Imobulus (elle reviendrait de toute façon, en lâchant des objets). */
    @EventHandler(ignoreCancelled = true)
    public void onEntityExplode(EntityExplodeEvent e) {
        if (!FROZEN_BLOCKS.isEmpty()) e.blockList().removeIf(FROZEN_BLOCKS::contains);
    }

    @EventHandler(ignoreCancelled = true)
    public void onBlockExplode(BlockExplodeEvent e) {
        if (!FROZEN_BLOCKS.isEmpty()) e.blockList().removeIf(FROZEN_BLOCKS::contains);
    }

    /** Un piston ne déplace pas un bloc gelé : il serait remis à sa place d'origine en écrasant ce qui s'y trouve. */
    @EventHandler(ignoreCancelled = true)
    public void onPistonExtend(BlockPistonExtendEvent e) {
        if (!FROZEN_BLOCKS.isEmpty() && e.getBlocks().stream().anyMatch(FROZEN_BLOCKS::contains)) e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onPistonRetract(BlockPistonRetractEvent e) {
        if (!FROZEN_BLOCKS.isEmpty() && e.getBlocks().stream().anyMatch(FROZEN_BLOCKS::contains)) e.setCancelled(true);
    }

    /** Bloc actuellement changé en glace par un Imobulus en cours (il reviendra à son état d'origine). */
    public static boolean isFrozen(Block block) {
        return FROZEN_BLOCKS.contains(block);
    }

    /** Arrêt du plugin : le sol encore gelé retrouve ses blocs d'origine. */
    public static void restoreAll() {
        new ArrayList<>(ACTIVE).forEach(Runnable::run);
        ACTIVE.clear();
        HELD.clear();
        FROZEN_BLOCKS.clear();
    }

    /**
     * Version gelée d'un bloc, ou null s'il ne gèle pas. Seuls les blocs pleins, les feuilles, les dalles et
     * les escaliers gèlent : portes, barrières, vitres fines, lits… gardent leur forme (les changer en cubes
     * de glace boucherait les passages), et ce qui est déjà gelé par un autre lanceur n'est pas repris.
     */
    private static BlockData frozenVersion(BlockData data) {
        Material type = data.getMaterial();
        if (type == Material.BLUE_ICE || type == Material.PRISMARINE_BRICK_SLAB || type == Material.PRISMARINE_BRICK_STAIRS
                || type == Material.BARRIER)
            return null;

        if (data instanceof Slab slab) {
            Slab frozen = (Slab) Material.PRISMARINE_BRICK_SLAB.createBlockData();
            frozen.setType(slab.getType());
            frozen.setWaterlogged(slab.isWaterlogged());
            return frozen;
        }
        if (data instanceof Stairs stairs) {
            Stairs frozen = (Stairs) Material.PRISMARINE_BRICK_STAIRS.createBlockData();
            frozen.setFacing(stairs.getFacing());
            frozen.setShape(stairs.getShape());
            frozen.setHalf(stairs.getHalf());
            frozen.setWaterlogged(stairs.isWaterlogged());
            return frozen;
        }
        if (type.isOccluding() || Tag.LEAVES.isTagged(type) || Tag.IMPERMEABLE.isTagged(type))
            return Material.BLUE_ICE.createBlockData();
        return null;
    }

    private static final BlockFace[] FACES = {
            BlockFace.UP, BlockFace.DOWN, BlockFace.NORTH, BlockFace.SOUTH, BlockFace.EAST, BlockFace.WEST};

    /** Le bloc a au moins une face visible : inutile de geler l'intérieur du sol, que personne ne voit. */
    private static boolean exposed(Block block) {
        for (BlockFace face : FACES)
            if (!block.getRelative(face).getType().isOccluding()) return true;
        return false;
    }

    /** Pic de glace qui jaillit du sol (base du modèle en y = 0). */
    private ItemDisplay spike(Location at, float scale, long delay) {
        ItemDisplay d = SpellFx.spawn(at, "fx/imobulus", SpellFx.grounded(scale, 0.01f, 0f, SpellFx.yaw(RANDOM.nextInt(4) * 22.5f)));
        SpellFx.animate(d, SpellFx.grounded(scale, scale, 0f, SpellFx.yaw(RANDOM.nextInt(8) * 45)), 3, 1 + delay);
        return d;
    }

    private static Location groundAt(Location around) {
        Block b = around.getBlock().getRelative(0, 2, 0);
        for (int k = 0; k < 6; k++) {
            if (!b.isPassable() && b.getRelative(0, 1, 0).isPassable()) return b.getLocation().add(0.5, 1, 0.5);
            b = b.getRelative(0, -1, 0);
        }
        return null;
    }
}
