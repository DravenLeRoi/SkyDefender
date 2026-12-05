package fr.dravenleroi.skydefender.game.ores;

import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.ToolBox;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.game.spells.system.SpellListener;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.block.Block;
import org.bukkit.entity.AbstractArrow;
import org.bukkit.entity.Egg;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.entity.Snowball;
import org.bukkit.event.Event;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockDamageAbortEvent;
import org.bukkit.event.block.BlockDamageEvent;
import org.bukkit.event.block.BlockExplodeEvent;
import org.bukkit.event.block.BlockPistonEvent;
import org.bukkit.event.block.BlockPistonExtendEvent;
import org.bukkit.event.block.BlockPistonRetractEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.entity.ProjectileHitEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.world.ChunkLoadEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.EquipmentSlotGroup;
import org.bukkit.inventory.ItemStack;

import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

/** Minerais du plugin : pose au chargement, récolte des minerais spéciaux, fragments de Cheminette, Souvenir heureux, Patronus. */
public class OreListener implements Listener {

    private static final NamespacedKey DIG_KEY = new NamespacedKey("skydefender", "philosopher_dig");
    private static final TextColor FLOO = TextColor.color(0x6BE88A);

    /** Facteur d'expérience des minerais (ores.xp-percent). */
    public static double xpFactor() {
        return Math.max(0, SkyDefender.inst.getConfig().getDouble("ores.xp-percent", 100)) / 100.0;
    }

    static boolean isOre(Material m) {
        return m.name().endsWith("_ORE") || OreKind.specialOf(m) != null;
    }

    // ── Pose ─────────────────────────────────────────────────────────────────

    @EventHandler
    public void onChunkLoad(ChunkLoadEvent e) {
        OreGenerator.onChunkLoad(e.getChunk());
    }

    /** Bloc de minerai spécial donné par /sd give : reconnu au minage. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onPlaceGiven(org.bukkit.event.block.BlockPlaceEvent e) {
        if (OreBlock.isGiven(e.getItemInHand()) && OreKind.specialOf(e.getBlockPlaced().getType()) != null)
            OreGenerator.markGiven(e.getBlockPlaced());
    }

    // ── Récolte ──────────────────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onBreak(BlockBreakEvent e) {
        Block b = e.getBlock();
        Material type = b.getType();
        Player p = e.getPlayer();
        if (OreKind.specialOf(type) != null) stopDigBoost(p);
        if (!isOre(type)) return;

        double factor = xpFactor();
        OreKind special = OreKind.specialOf(type);
        boolean placed = OreGenerator.isPlaced(b);
        OreGenerator.onRemoved(b);
        if (special != null && placed) {
            OreGenerator.forget(b);
            e.setDropItems(false);
            if (p.getGameMode() == GameMode.SURVIVAL && isPickaxe(p.getInventory().getItemInMainHand())) {
                ThreadLocalRandom r = ThreadLocalRandom.current();
                ItemStack drop = switch (special) {
                    case FLOO -> OreItem.FLOO_FRAGMENT.create(1 + r.nextInt(2));
                    case PATRONUS -> OreItem.PATRONUS_CRYSTAL.create(1);
                    default -> OreItem.PHILOSOPHER_SHARD.create(1);
                };
                Location l = b.getLocation().add(0.5, 0.5, 0.5);
                b.getWorld().dropItemNaturally(l, drop);
                int xp = switch (special) {
                    case FLOO -> 2 + r.nextInt(3);
                    case PATRONUS -> 3 + r.nextInt(3);
                    default -> 6 + r.nextInt(4);
                };
                e.setExpToDrop((int) Math.round(xp * factor));
                b.getWorld().spawnParticle(Particle.END_ROD, l, 8, 0.3, 0.3, 0.3, 0.03);
            } else {
                e.setExpToDrop(0);
            }
            return;
        }
        if (factor != 1.0) e.setExpToDrop((int) Math.round(e.getExpToDrop() * factor));
    }

    private static boolean isPickaxe(ItemStack it) {
        return it != null && it.getType().name().endsWith("_PICKAXE");
    }

    /** Explosions : un minerai spécial soufflé ne donne rien (le bloc vanilla donnerait du quartz ou de l'or). */
    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onEntityExplode(EntityExplodeEvent e) {
        explode(e.blockList());
    }

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onBlockExplode(BlockExplodeEvent e) {
        explode(e.blockList());
    }

    private static void explode(List<Block> blocks) {
        blocks.removeIf(b -> {
            if (!isOre(b.getType())) return false;
            boolean special = OreKind.specialOf(b.getType()) != null && OreGenerator.isPlaced(b);
            OreGenerator.onRemoved(b);
            if (!special) return false;
            OreGenerator.forget(b);
            b.setType(Material.AIR, false);
            return true;
        });
    }

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onPistonExtend(BlockPistonExtendEvent e) {
        piston(e, e.getBlocks());
    }

    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onPistonRetract(BlockPistonRetractEvent e) {
        piston(e, e.getBlocks());
    }

    /** Pistons : un minerai spécial posé par le plugin ne se déplace pas ; les autres comptent alors comme minés. */
    private static void piston(BlockPistonEvent e, List<Block> moved) {
        if (moved.stream().anyMatch(b -> OreKind.specialOf(b.getType()) != null && OreGenerator.isPlaced(b))) {
            e.setCancelled(true);
            return;
        }
        for (Block b : moved)
            if (isOre(b.getType())) OreGenerator.onRemoved(b);
    }

    /**
     * Dureté des minerais spéciaux posés par le plugin : la vitesse de minage est ajustée le temps de les casser.
     * Débris antiques (Éclat, très durs en vanilla) : ≈ 2,5 s à la pioche en fer, moins d'1 s en diamant ; l'Éclat en
     * pierre prend le même temps. Briques du Nether (trop tendres) : aussi dures qu'un minerai de deepslate.
     */
    @EventHandler(ignoreCancelled = true)
    public void onDamageBlock(BlockDamageEvent e) {
        Block b = e.getBlock();
        stopDigBoost(e.getPlayer());
        if (!OreGenerator.isPlaced(b)) return;
        Material tool = e.getItemInHand().getType();
        double factor = switch (b.getType()) {
            case ANCIENT_DEBRIS -> 10;
            case RED_NETHER_BRICKS -> tool == Material.DIAMOND_PICKAXE || tool == Material.NETHERITE_PICKAXE ? 2 / 3.0 : 0.2;
            case CHISELED_NETHER_BRICKS, CRACKED_NETHER_BRICKS -> 2 / 4.5;
            default -> 1;
        };
        if (factor == 1) return;
        AttributeInstance speed = e.getPlayer().getAttribute(Attribute.BLOCK_BREAK_SPEED);
        if (speed == null || speed.getModifier(DIG_KEY) != null) return;
        speed.addTransientModifier(new AttributeModifier(DIG_KEY, factor - 1, AttributeModifier.Operation.MULTIPLY_SCALAR_1,
                EquipmentSlotGroup.ANY));
    }

    @EventHandler
    public void onDamageAbort(BlockDamageAbortEvent e) {
        stopDigBoost(e.getPlayer());
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        stopDigBoost(e.getPlayer());
    }

    private static void stopDigBoost(Player p) {
        AttributeInstance speed = p.getAttribute(Attribute.BLOCK_BREAK_SPEED);
        if (speed != null && speed.getModifier(DIG_KEY) != null) speed.removeModifier(DIG_KEY);
    }

    // ── Objets ───────────────────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.HIGH)
    public void onUse(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_AIR && e.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        ItemStack it = e.getItem();
        OreItem o = OreItem.of(it);
        if (o == null || e.getHand() == null) return;
        Player p = e.getPlayer();
        // Désarmé ou stupéfixé : l'objet en main ne répond pas (un simple clic dans le vide arrive parfois déjà refusé)
        if (e.useItemInHand() == Event.Result.DENY && Effect.isDisarmed(p)) {
            e.setCancelled(true);
            return;
        }
        // Objet en seconde main, baguette dans l'autre : le clic lance le sort, rien d'autre
        if (e.getHand() == EquipmentSlot.OFF_HAND && CustomItems.is(p.getInventory().getItemInMainHand(), Wand.class)) return;
        // Coffre, porte, établi… : le bloc s'ouvre (accroupi, l'objet sert)
        if (e.getAction() == Action.RIGHT_CLICK_BLOCK && !p.isSneaking() && e.getClickedBlock() != null
                && SpellListener.opensOnClick(e.getClickedBlock())) return;
        switch (o) {
            case FLOO_FRAGMENT -> {
                e.setCancelled(true);
                if (!SkyDefender.game().isPlaying() || p.getGameMode() != GameMode.SURVIVAL) return;
                // Quantité fixe (27 points = du niveau 0 au niveau 3) : bien moins d'un niveau pour un joueur déjà haut
                int points = Math.max(0, SkyDefender.inst.getConfig().getInt("ores.floo-xp", 27));
                consume(p, e.getHand(), it);
                p.giveExp(points);
                p.getWorld().spawnParticle(Particle.HAPPY_VILLAGER, p.getLocation().add(0, 1, 0), 16, 0.4, 0.6, 0.4, 0.04);
                GameSounds.play(p, "ores.moonstone", Sound.BLOCK_AMETHYST_BLOCK_CHIME, 1f, 1.4f);
                SpellHud.flash(p, Component.text("Le fragment vous donne " + points + " points d'expérience.", FLOO));
            }
            case FLOO_POWDER -> e.setCancelled(true);   // se jette dans une cheminée : voir FlooNetwork
            case HAPPY_MEMORY -> {
                e.setCancelled(true);
                if (Patronus.summon(p)) consume(p, e.getHand(), it);
            }
            default -> {}
        }
    }

    private static void consume(Player p, EquipmentSlot hand, ItemStack it) {
        if (p.getGameMode() == GameMode.CREATIVE) return;
        it.setAmount(it.getAmount() - 1);
        p.getInventory().setItem(hand, it.getAmount() <= 0 ? null : it);
    }

    // ── Patronus ─────────────────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onDamage(EntityDamageEvent e) {
        if (e.getEntity() instanceof Player p) Patronus.onDamage(p, e);
    }

    /** Flèches et projectiles lancés contre un joueur protégé : arrêtés net (les sorts passent). */
    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onProjectile(ProjectileHitEvent e) {
        if (!(e.getHitEntity() instanceof Player p) || !Patronus.isActive(p)) return;
        Projectile pr = e.getEntity();
        if (!(pr instanceof AbstractArrow || pr instanceof Snowball || pr instanceof Egg)) return;
        if (p.equals(pr.getShooter())) return;
        e.setCancelled(true);
        p.getWorld().spawnParticle(Particle.END_ROD, pr.getLocation(), 10, 0.15, 0.15, 0.15, 0.06);
        p.getWorld().playSound(pr.getLocation(), Sound.BLOCK_AMETHYST_BLOCK_HIT, 0.8f, 1.6f);
        ToolBox.stop(pr, pr.getLocation());
    }

    // ── Pierre philosophale ──────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.LOWEST, ignoreCancelled = true)
    public void onDeath(PlayerDeathEvent e) {
        PhilosopherStone.onDeath(e);
    }
}
