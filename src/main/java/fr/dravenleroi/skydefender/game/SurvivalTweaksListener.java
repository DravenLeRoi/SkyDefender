package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.furniture.FurnitureListener;
import fr.dravenleroi.skydefender.game.spells.Reparo;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Tag;
import org.bukkit.block.Block;
import org.bukkit.block.data.type.Leaves;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.enchantments.Enchantment;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ExperienceOrb;
import org.bukkit.entity.FallingBlock;
import org.bukkit.entity.Item;
import org.bukkit.entity.Player;
import org.bukkit.entity.Skeleton;
import org.bukkit.entity.Zombie;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockDropItemEvent;
import org.bukkit.event.block.BlockExpEvent;
import org.bukkit.event.block.BlockPistonEvent;
import org.bukkit.event.block.BlockPistonExtendEvent;
import org.bukkit.event.block.BlockPistonRetractEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.block.LeavesDecayEvent;
import org.bukkit.event.entity.EntityChangeBlockEvent;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.event.inventory.PrepareItemCraftEvent;
import org.bukkit.inventory.ItemStack;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Ajustements de survie actifs uniquement en partie, pour raccourcir la préparation du stuff :
 * abattage d'arbres entiers, CutClean (minerais fondus, viandes cuites), loots augmentés, flèches dans le gravier,
 * outils enchantés d'office. Réglages dans les sections « harvest » et « tools » de config.yml.
 */
public class SurvivalTweaksListener implements Listener {

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    private static boolean playing() {
        return SkyDefender.game().isPlaying();
    }

    // ── Abattage d'arbres ────────────────────────────────────────────────────

    /** Joueurs dont on est en train de casser une chaîne de blocs (évite la récursion). */
    private final Set<UUID> chainBreaking = new HashSet<>();

    /** S'accroupir désactive l'abattage en chaîne (utile pour construire ou casser un seul bloc). */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onChainBreak(BlockBreakEvent e)
    {
        if (!playing()) return;

        Player p = e.getPlayer();
        Block origin = e.getBlock();
        boolean placed = placedLogs.remove(origin);
        if (chainBreaking.contains(p.getUniqueId())) return;
        if (p.getGameMode() != GameMode.SURVIVAL || p.isSneaking()) return;

        // Bûche posée par un joueur : une construction, même appuyée contre un arbre
        if (placed || !Tag.LOGS.isTagged(origin.getType()) || !cfg().getBoolean("harvest.timber", true)) return;

        List<Block> chain = findTree(origin, cfg().getInt("harvest.timber-max", 128));
        if (chain.isEmpty()) chain = findDeadTree(origin, cfg().getInt("harvest.timber-max", 128));
        if (chain.isEmpty()) return;

        Material tool = p.getInventory().getItemInMainHand().getType();
        List<Block> tree = chain;

        // Le bloc d'origine est cassé à la fin de cet évènement : la chaîne part au tick suivant
        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> breakChain(p, tree, tool));
    }

    /**
     * Casse les blocs comme si le joueur les cassait lui-même : mêmes évènements (protection du drapeau,
     * minerais fondus, loots), même usure de l'outil, même expérience.
     * S'arrête si l'outil casse ou change.
     */
    private void breakChain(Player p, List<Block> chain, Material tool)
    {
        if (!p.isOnline() || !playing()) return;

        chainBreaking.add(p.getUniqueId());
        try {
            for (Block b : chain) {
                if (p.getInventory().getItemInMainHand().getType() != tool) break;
                if (b.getType().isAir()) continue;
                p.breakBlock(b);
            }
        } finally {
            chainBreaking.remove(p.getUniqueId());
        }
    }

    /**
     * Bûches reliées au bloc cassé (diagonales comprises), sauf celles que des joueurs ont posées.
     * Renvoie une liste vide si aucune feuille naturelle ne les touche : c'est alors une construction, pas un arbre.
     */
    private List<Block> findTree(Block origin, int max)
    {
        List<Block> logs = new ArrayList<>();
        Set<Block> seen = new HashSet<>();
        Deque<Block> queue = new ArrayDeque<>();
        boolean naturalLeaves = false;

        seen.add(origin);
        queue.add(origin);

        while (!queue.isEmpty() && logs.size() < max) {
            Block current = queue.poll();

            for (int dx = -1; dx <= 1; dx++)
                for (int dy = -1; dy <= 1; dy++)
                    for (int dz = -1; dz <= 1; dz++) {
                        if (dx == 0 && dy == 0 && dz == 0) continue;
                        Block next = current.getRelative(dx, dy, dz);

                        if (next.getBlockData() instanceof Leaves leaves && !leaves.isPersistent())
                            naturalLeaves = true;

                        if (!Tag.LOGS.isTagged(next.getType()) || placedLogs.contains(next) || !seen.add(next)) continue;

                        logs.add(next);
                        queue.add(next);
                    }
        }

        // Du bas vers le haut : l'arbre se « déroule » depuis la souche
        logs.sort((a, b) -> Integer.compare(a.getY(), b.getY()));
        return naturalLeaves ? logs : List.of();
    }

    // ── Arbres morts (bûches écorcées, sans feuilles) ────────────────────────

    /** Bûches posées par des joueurs : une construction en bûches n'est pas un arbre. */
    private final Set<Block> placedLogs = new HashSet<>();

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onLogPlace(BlockPlaceEvent e)
    {
        if (playing() && Tag.LOGS.isTagged(e.getBlockPlaced().getType()))
            placedLogs.add(e.getBlockPlaced());
    }

    /**
     * Arbre mort de la carte : bûches écorcées reliées au bloc cassé, sans feuilles pour le reconnaître.
     * Renvoie une liste vide si une bûche a été posée par un joueur, ou touche autre chose que du terrain,
     * des plantes ou un autre arbre : c'est alors une construction (cabane, épave, totem…).
     */
    private List<Block> findDeadTree(Block origin, int max)
    {
        if (!isStrippedLog(origin.getType())) return List.of();

        List<Block> logs = new ArrayList<>();
        Set<Block> seen = new HashSet<>();
        Deque<Block> queue = new ArrayDeque<>();
        seen.add(origin);
        queue.add(origin);

        while (!queue.isEmpty() && logs.size() < max) {
            Block current = queue.poll();

            for (int dx = -1; dx <= 1; dx++)
                for (int dy = -1; dy <= 1; dy++)
                    for (int dz = -1; dz <= 1; dz++) {
                        Block next = current.getRelative(dx, dy, dz);
                        if (seen.contains(next)) continue;

                        Material type = next.getType();
                        if (isStrippedLog(type)) {
                            if (placedLogs.contains(next)) return List.of();
                            seen.add(next);
                            logs.add(next);
                            queue.add(next);
                        }
                        else if (!isNatural(type)) return List.of();
                    }
        }

        logs.sort((a, b) -> Integer.compare(a.getY(), b.getY()));
        return logs;
    }

    private static boolean isStrippedLog(Material m)
    {
        return m.name().startsWith("STRIPPED_") && m.name().endsWith("_LOG");
    }

    /** Sol, roche, plantes et arbres : tout ce qu'un arbre mort peut toucher sans être une construction. */
    private static boolean isNatural(Material m)
    {
        if (!m.isSolid() || Tag.LOGS.isTagged(m) || Tag.LEAVES.isTagged(m) || Tag.DIRT.isTagged(m)
                || Tag.SAND.isTagged(m) || Tag.ICE.isTagged(m) || Tag.BASE_STONE_OVERWORLD.isTagged(m)
                || isOre(m))
            return true;

        return switch (m) {
            case GRASS_BLOCK, PODZOL, MYCELIUM, MUD, MUDDY_MANGROVE_ROOTS, MANGROVE_ROOTS, MOSS_BLOCK, DIRT_PATH,
                 GRAVEL, CLAY, SNOW_BLOCK, POWDER_SNOW, COBBLESTONE, MOSSY_COBBLESTONE, COBBLED_DEEPSLATE,
                 // Décors de la carte collés à certains arbres morts : toiles, stèles et poteaux à lanterne
                 COBWEB, COBBLESTONE_WALL, MOSSY_COBBLESTONE_WALL, MANGROVE_FENCE, SOUL_LANTERN,
                 BAMBOO, BROWN_MUSHROOM_BLOCK, RED_MUSHROOM_BLOCK, MUSHROOM_STEM -> true;
            default -> false;
        };
    }

    private static boolean isOre(Material m)
    {
        return m.name().endsWith("_ORE") || m == Material.ANCIENT_DEBRIS;
    }

    /** CutClean : minerais fondus et viandes cuites (harvest.cutclean). */
    private static boolean cutClean()
    {
        return cfg().getBoolean("harvest.cutclean", true);
    }

    // ── Créatures ────────────────────────────────────────────────────────────

    private static final Map<Material, Material> COOKED = Map.of(
            Material.BEEF, Material.COOKED_BEEF,
            Material.PORKCHOP, Material.COOKED_PORKCHOP,
            Material.CHICKEN, Material.COOKED_CHICKEN,
            Material.MUTTON, Material.COOKED_MUTTON,
            Material.RABBIT, Material.COOKED_RABBIT,
            Material.COD, Material.COOKED_COD,
            Material.SALMON, Material.COOKED_SALMON
    );

    @EventHandler
    public void onEntityDeath(EntityDeathEvent e)
    {
        if (!playing()) return;
        if (e.getEntity() instanceof Player) return;

        boolean cutClean = cutClean();

        if (cutClean && e.getEntity() instanceof Zombie)
        {
            e.getDrops().removeIf(drop -> drop.getType() == Material.ROTTEN_FLESH);
            e.getDrops().add(new ItemStack(Material.COOKED_BEEF, 1));
        }

        boolean skeleton = e.getEntity() instanceof Skeleton;

        for (ItemStack drop : e.getDrops()) {
            Material cooked = cutClean ? COOKED.get(drop.getType()) : null;
            if (cooked != null)
                drop.setType(cooked);

            if (drop.getType() == Material.LEATHER)
                drop.setAmount(drop.getAmount() * 2);

            if (skeleton && drop.getType() == Material.ARROW)
                drop.setAmount(drop.getAmount() * 3);
        }
    }

    // ── Feuilles ─────────────────────────────────────────────────────────────

    /**
     * Une feuille ne donne qu'une pomme, parfois. Après toutes les protections (bloc qui porte le drapeau…) : refusée, la
     * feuille reste en place. Elle part sinon comme n'importe quel bloc (meuble posé dessus, Reparo).
     */
    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onLeafBreak(BlockBreakEvent e)
    {
        if (!playing() || !(e.getBlock().getBlockData() instanceof Leaves)) return;

        e.setDropItems(false);
        e.setExpToDrop(0);
        if (!Reparo.isRepaired(e.getBlock())) dropApple(e.getBlock());
    }

    @EventHandler
    public void onLeafDrop(LeavesDecayEvent e)
    {
        if (!playing()) return;
        if (!(e.getBlock().getBlockData() instanceof Leaves)) return;

        e.setCancelled(true);

        // Les feuilles qui portent le drapeau ne pourrissent pas
        Location flag = Flag.getLocation();
        if (flag != null && flag.getWorld().equals(e.getBlock().getWorld())
                && flag.getBlockX() == e.getBlock().getX() && flag.getBlockZ() == e.getBlock().getZ()
                && flag.getBlockY() == e.getBlock().getY() + 1)
            return;

        Block block = e.getBlock();
        block.setType(Material.AIR);
        if (!Reparo.consumeRepaired(block)) dropApple(block);
        FurnitureListener.unsupported(block.getWorld(), List.of(block));   // meuble posé dessus
    }

    private static void dropApple(Block leaf)
    {
        if (Math.random() < cfg().getDouble("harvest.apple-chance", 0.05))
            leaf.getWorld().dropItemNaturally(leaf.getLocation(), new ItemStack(Material.APPLE));
    }

    // ── Minerais ─────────────────────────────────────────────────────────────

    private static final Map<Material, Material> SMELT_MAP = Map.of(
            Material.RAW_IRON, Material.IRON_INGOT,
            Material.RAW_GOLD, Material.GOLD_INGOT,
            Material.RAW_COPPER, Material.COPPER_INGOT
    );

    private static final Map<Material, Float> SMELT_XP = Map.of(
            Material.IRON_INGOT, 0.7f,
            Material.GOLD_INGOT, 1.0f,
            Material.COPPER_INGOT, 0.7f
    );

    /**
     * Ressource rare dont la quantité est multipliée (harvest.loot-multiplier) : seulement celle du minerai cassé. Ce
     * qu'un joueur a posé dessus (de la redstone, par exemple) tombe avec lui et ne doit pas être doublé.
     */
    private static boolean boosted(Material ore, Material drop)
    {
        String name = ore.name();
        return switch (drop) {
            case DIAMOND -> name.endsWith("DIAMOND_ORE");
            case RAW_GOLD, GOLD_NUGGET -> name.endsWith("GOLD_ORE");
            case REDSTONE -> name.endsWith("REDSTONE_ORE");
            case LAPIS_LAZULI -> name.endsWith("LAPIS_ORE");
            default -> false;
        };
    }

    @EventHandler
    public void onOreDrop(BlockDropItemEvent e)
    {
        if (!playing()) return;

        // Uniquement les drops de minerais (pas les blocs d'or/de diamant posés puis recassés)
        Material ore = e.getBlockState().getType();
        if (!isOre(ore)) return;

        // Récolté au Toucher de soie : le minerai tombe lui-même, rien n'est multiplié
        boolean silk = e.getItems().stream().anyMatch(item -> item.getItemStack().getType() == ore);
        int multiplier = silk ? 1 : Math.max(1, cfg().getInt("harvest.loot-multiplier", 2));
        boolean cutClean = cutClean();
        float totalXp = 0f;

        for (Item item : e.getItems()) {
            ItemStack stack = item.getItemStack();

            if (boosted(ore, stack.getType()))
                stack.setAmount(Math.min(stack.getMaxStackSize(), stack.getAmount() * multiplier));

            Material smelted = cutClean ? SMELT_MAP.get(stack.getType()) : null;
            if (smelted != null) {
                stack = stack.withType(smelted);
                totalXp += SMELT_XP.getOrDefault(smelted, 0f) * stack.getAmount();
            }

            item.setItemStack(stack);
        }

        totalXp *= (float) fr.dravenleroi.skydefender.game.ores.OreListener.xpFactor();   // ores.xp-percent
        if (totalXp > 0) {
            int xp = Math.round(totalXp);
            e.getBlock().getWorld().spawn(
                    e.getBlock().getLocation().add(0.5, 0.5, 0.5),
                    ExperienceOrb.class,
                    orb -> orb.setExperience(xp)
            );
        }
    }

    // ── Gravier ──────────────────────────────────────────────────────────────

    /**
     * Gravier posé par les joueurs : il ne donne pas de flèches, quel que soit celui qui le casse (sinon poser et casser
     * le même bloc en boucle en donnerait à l'infini). Il est suivi quand il tombe ou qu'un piston le pousse.
     */
    private final Set<Block> placedGravel = new HashSet<>();

    /** Marque d'un gravier posé par un joueur, pendant sa chute. */
    private static final String FALLING_GRAVEL = "skydefender_gravier_pose";

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onGravelPlace(BlockPlaceEvent e)
    {
        if (playing() && e.getBlockPlaced().getType() == Material.GRAVEL)
            placedGravel.add(e.getBlockPlaced());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onGravelFall(EntityChangeBlockEvent e)
    {
        Entity falling = e.getEntity();
        if (!playing() || !(falling instanceof FallingBlock)) return;

        if (e.getTo() != Material.GRAVEL) {
            if (placedGravel.remove(e.getBlock())) falling.addScoreboardTag(FALLING_GRAVEL);   // il se détache
        }
        else if (falling.getScoreboardTags().contains(FALLING_GRAVEL)) placedGravel.add(e.getBlock());
        else placedGravel.remove(e.getBlock());   // gravier de la carte retombé là
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onGravelPush(BlockPistonExtendEvent e)
    {
        moveGravel(e, e.getBlocks());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onGravelPull(BlockPistonRetractEvent e)
    {
        moveGravel(e, e.getBlocks());
    }

    private void moveGravel(BlockPistonEvent e, List<Block> blocks)
    {
        List<Block> moved = new ArrayList<>();
        for (Block b : blocks)
            if (placedGravel.remove(b)) moved.add(b.getRelative(e.getDirection()));
        placedGravel.addAll(moved);
    }

    /** Casser du gravier donne des flèches en plus du drop normal (harvest.gravel-arrows, 0 = aucune). */
    @EventHandler
    public void onGravelDrop(BlockDropItemEvent e)
    {
        if (!playing() || e.getBlockState().getType() != Material.GRAVEL) return;

        if (placedGravel.remove(e.getBlock())) return;

        int arrows = cfg().getInt("harvest.gravel-arrows", 1);
        if (arrows > 0)
            e.getBlock().getWorld().dropItemNaturally(e.getBlock().getLocation().add(0.5, 0.5, 0.5),
                    new ItemStack(Material.ARROW, arrows));
    }

    // ── Outils ───────────────────────────────────────────────────────────────

    /**
     * Meule : elle désenchante sans rendre d'expérience. Les outils sortent enchantés de l'établi : une pelle en bois
     * passée à la meule vaudrait sinon des niveaux, et tous les sorts avec quelques bûches.
     */
    @EventHandler
    public void onGrindstone(BlockExpEvent e)
    {
        if (playing() && e.getBlock().getType() == Material.GRINDSTONE) e.setExpToDrop(0);
    }

    /** Outils fabriqués : enchantés dès l'aperçu du résultat (section « tools » de config.yml). */
    @EventHandler
    public void onPrepareCraft(PrepareItemCraftEvent e)
    {
        if (!playing()) return;

        ItemStack result = e.getInventory().getResult();
        if (result == null || !isTool(result.getType())) return;

        result = result.clone();
        enchantTool(result);
        e.getInventory().setResult(result);
    }

    public static boolean isTool(Material type)
    {
        return Tag.ITEMS_PICKAXES.isTagged(type) || Tag.ITEMS_AXES.isTagged(type)
                || Tag.ITEMS_SHOVELS.isTagged(type) || Tag.ITEMS_HOES.isTagged(type) || type == Material.SHEARS;
    }

    /**
     * Ajoute Efficacité et Solidité (tools.efficiency / tools.unbreaking) à un outil.
     * Un enchantement déjà présent et plus fort est conservé.
     */
    public static void enchantTool(ItemStack item)
    {
        if (item == null || !isTool(item.getType())) return;

        int efficiency = cfg().getInt("tools.efficiency", 3);
        int unbreaking = cfg().getInt("tools.unbreaking", 3);

        if (efficiency > item.getEnchantmentLevel(Enchantment.EFFICIENCY))
            item.addUnsafeEnchantment(Enchantment.EFFICIENCY, efficiency);
        if (unbreaking > item.getEnchantmentLevel(Enchantment.UNBREAKING))
            item.addUnsafeEnchantment(Enchantment.UNBREAKING, unbreaking);
    }
}
