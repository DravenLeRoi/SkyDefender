package fr.dravenleroi.skydefender.furniture;

import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.Flag;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.spells.system.SpellListener;
import fr.dravenleroi.skydefender.lobby.EditMode;
import io.papermc.paper.event.player.PrePlayerAttackEntityEvent;
import org.bukkit.Bukkit;
import org.bukkit.FluidCollisionMode;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Interaction;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockBurnEvent;
import org.bukkit.event.block.BlockExplodeEvent;
import org.bukkit.event.block.BlockFadeEvent;
import org.bukkit.event.block.BlockPistonExtendEvent;
import org.bukkit.event.block.BlockPistonRetractEvent;
import org.bukkit.event.block.LeavesDecayEvent;
import org.bukkit.event.entity.EntityChangeBlockEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.entity.EntityDismountEvent;
import org.bukkit.event.player.PlayerInteractAtEntityEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerVelocityEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemStack;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;

import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Clics sur les objets 3D.
 * Tout le monde, à tout moment : clic droit sur un siège pour s'asseoir (sur un lit : s'allonger ; s'accroupir pour
 * se lever), clic droit sur un meuble à deux états pour l'ouvrir / le fermer ou l'allumer / l'éteindre, et quelques
 * objets qui répondent d'un son (horloge, harpe, chaudron, Choixpeau). En partie, baguette en main, le sort part toujours
 * et le meuble ne répond pas ; assis ou allongé, tout coup ou sort reçu fait lever.
 * Éditeurs du lobby ({@link EditMode}) : clic droit sur un bloc avec un objet 3D ou un ensemble en main pour le poser
 * là où l'aperçu fantôme le montre ({@link FurniturePreview} ; accroupi : placement fin, au huitième de bloc et par
 * pas de 22,5°), clic droit sur un meuble avec un objet en main pour le poser dessus, clic gauche sur un meuble pour
 * le retirer, accroupi + clic droit (sans objet 3D en main) pour le tourner de 45°. Deux poses d'un même éditeur
 * sont séparées d'au moins 0,25 s.
 * En partie, partout sauf sur l'île : un joueur casse un meuble en {@value #HITS} coups, et un meuble dont le support
 * est détruit (sol, mur, plafond, meuble du dessous) tombe en morceaux. Rien n'est retiré du modèle de carte.
 */
public final class FurnitureListener implements Listener {

    private static final String[] HOUSES = {"Gryffondor", "Serpentard", "Serdaigle", "Poufsouffle"};
    /** Délai minimal entre deux poses d'un même éditeur (un clic un peu long ou deux clics rapprochés n'en posent qu'un). */
    private static final long PLACE_DELAY_NANOS = 250_000_000L;
    private static final Map<Player, Long> LAST_PLACE = new java.util.WeakHashMap<>();

    /** Vrai (et le délai repart) si l'éditeur a le droit de poser un objet maintenant. */
    private static boolean placeReady(Player player) {
        long now = System.nanoTime();
        Long last = LAST_PLACE.get(player);
        if (last != null && now - last < PLACE_DELAY_NANOS) return false;
        LAST_PLACE.put(player, now);
        return true;
    }
    /** Coups nécessaires pour casser un meuble en partie, et délai (ms) au-delà duquel les coups sont oubliés. */
    private static final int HITS = 3;
    private static final long HIT_WINDOW = 4000;
    /** Portées de Minecraft en survie : sur un bloc et sur un joueur. */
    private static final double BLOCK_REACH = 4.5, PLAYER_REACH = 3;
    private static final Map<String, long[]> hits = new HashMap<>();

    /** Temps que met un piston à déplacer des blocs (ticks), marge comprise. */
    private static final int PISTON_TICKS = 4;

    /** Vrai si ce meuble peut être cassé par les joueurs : partie en cours, et pas sur l'île. */
    private static boolean breakable(Entity furniture) {
        if (!SkyDefender.game().isPlaying() || !furniture.getWorld().equals(SkyDefender.map().world())
                || SkyDefender.map().isOnIsland(furniture.getLocation())) return false;
        // Cheminées du réseau de poudre de Cheminette : incassables
        Furniture.Placed p = Furniture.find(furniture);
        return p == null || !fr.dravenleroi.skydefender.game.FlooNetwork.TYPES.contains(p.type().id());
    }

    private static void shatter(Entity part) {
        Location at = part.getLocation().add(0, 0.6, 0);
        World w = part.getWorld();
        Furniture.Placed p = Furniture.find(part);
        List<Block> freed = new ArrayList<>();
        if (p != null) for (int[] b : p.blocks()) freed.add(w.getBlockAt(b[0], b[1], b[2]));
        List<ItemDisplay> above = p == null ? List.of() : Furniture.restingOn(p);
        if (!Furniture.remove(part, false)) return;
        // Ce qui était posé dessus tombe aussi : sur ses blocs invisibles, ou directement sur lui
        unsupported(w, freed);
        if (!above.isEmpty())
            Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
                for (ItemDisplay d : above) if (d.isValid() && breakable(d)) shatter(d);
            });
        w.playSound(at, Sound.BLOCK_WOOD_BREAK, 1.0f, 0.8f);
        w.spawnParticle(Particle.BLOCK, at, 30, 0.35, 0.4, 0.35, Material.SPRUCE_PLANKS.createBlockData());
    }

    /** Un coup de joueur sur un meuble, en partie. */
    private static void hit(Player player, Entity part) {
        if (player.getGameMode() != GameMode.SURVIVAL || !breakable(part) || Effect.isDisarmed(player)) return;
        String gid = Furniture.group(part);
        long now = System.currentTimeMillis();
        long[] h = hits.computeIfAbsent(gid, k -> new long[2]);
        if (now - h[1] > HIT_WINDOW) h[0] = 0;
        h[0]++;
        h[1] = now;
        if (h[0] >= HITS) {
            hits.remove(gid);
            shatter(part);
            return;
        }
        Location at = part.getLocation().add(0, 0.6, 0);
        part.getWorld().playSound(at, Sound.BLOCK_WOOD_HIT, 1.0f, 0.9f);
        part.getWorld().spawnParticle(Particle.BLOCK, at, 8, 0.3, 0.3, 0.3, Material.SPRUCE_PLANKS.createBlockData());
        if (hits.size() > 200) hits.values().removeIf(v -> now - v[1] > HIT_WINDOW);
    }

    /** Les meubles qui reposaient sur ces blocs détruits tombent en morceaux (vérifié au tick suivant). */
    public static void unsupported(World w, Collection<Block> broken) {
        unsupported(w, broken, 1);
    }

    private static void unsupported(World w, Collection<Block> broken, int ticks) {
        if (broken.isEmpty() || !SkyDefender.game().isPlaying() || !w.equals(SkyDefender.map().world())) return;
        Set<Block> gone = new HashSet<>(broken);
        int x0 = Integer.MAX_VALUE, y0 = x0, z0 = x0, x1 = Integer.MIN_VALUE, y1 = x1, z1 = x1;
        for (Block b : gone) {
            x0 = Math.min(x0, b.getX());
            y0 = Math.min(y0, b.getY());
            z0 = Math.min(z0, b.getZ());
            x1 = Math.max(x1, b.getX());
            y1 = Math.max(y1, b.getY());
            z1 = Math.max(z1, b.getZ());
        }
        int[] box = {x0, y0, z0, x1, y1, z1};
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            for (ItemDisplay d : Furniture.displaysIn(w, box[0], box[1], box[2], box[3], box[4], box[5], 2.0)) {
                Furniture.Placed p = Furniture.find(d);
                if (p == null || !d.isValid() || !breakable(d)) continue;
                // Seul compte son vrai support : une barque sur l'eau ou une lanterne sur une malle n'ont pas de bloc dessous
                Block support = Furniture.support(p);
                if (gone.contains(support) && support.isPassable()) shatter(d);
            }
        }, ticks);
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBlockBreak(BlockBreakEvent event) {
        unsupported(event.getBlock().getWorld(), List.of(event.getBlock()));
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onEntityExplode(EntityExplodeEvent event) {
        unsupported(event.getLocation().getWorld(), event.blockList());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBlockExplode(BlockExplodeEvent event) {
        unsupported(event.getBlock().getWorld(), event.blockList());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBurn(BlockBurnEvent event) {
        unsupported(event.getBlock().getWorld(), List.of(event.getBlock()));
    }

    /** Sable ou gravier qui tombe, bloc emporté par une créature. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onBlockTaken(EntityChangeBlockEvent event) {
        if (event.getTo().isAir()) unsupported(event.getBlock().getWorld(), List.of(event.getBlock()));
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onLeavesDecay(LeavesDecayEvent event) {
        unsupported(event.getBlock().getWorld(), List.of(event.getBlock()));
    }

    /** Glace ou neige qui fond. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onMelt(BlockFadeEvent event) {
        if (!event.getNewState().getType().isSolid()) unsupported(event.getBlock().getWorld(), List.of(event.getBlock()));
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onPistonPush(BlockPistonExtendEvent event) {
        unsupported(event.getBlock().getWorld(), event.getBlocks(), PISTON_TICKS);
    }

    /** Morceau de carte qui se charge : ses meubles prennent les réglages d'affichage actuels (distance, masquage). */
    @EventHandler
    public void onEntitiesLoad(org.bukkit.event.world.EntitiesLoadEvent event) {
        Furniture.retuneAll(event.getEntities());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onPistonPull(BlockPistonRetractEvent event) {
        unsupported(event.getBlock().getWorld(), event.getBlocks(), PISTON_TICKS);
    }

    /**
     * Clic gauche sur le bloc invisible d'un meuble plein : le clic n'atteint pas toujours la zone de clic du meuble,
     * cachée derrière ce bloc. Même effet qu'un coup sur le meuble.
     */
    @EventHandler(priority = EventPriority.LOW)
    public void onHitBarrier(PlayerInteractEvent event) {
        if (event.getHand() != EquipmentSlot.HAND || event.getAction() != Action.LEFT_CLICK_BLOCK) return;
        Block block = event.getClickedBlock();
        if (block == null || block.getType() != Material.BARRIER) return;
        Player player = event.getPlayer();
        boolean editing = EditMode.isEditing(player);
        if (!editing && !SkyDefender.game().isPlaying()) return;
        Entity owner = Furniture.ownerOf(block);
        if (owner == null) return;
        event.setCancelled(true);
        if (editing) {
            Furniture.Placed p = Furniture.find(owner);
            if (Furniture.remove(owner)) {
                player.playSound(player.getLocation(), Sound.BLOCK_WOOD_BREAK, 0.8f, 1.0f);
                player.sendActionBar(Msg.text((p != null ? p.type().name() : "Objet") + " retiré"));
            }
        } else hit(player, owner);
    }

    private static void placed(Player player, String what) {
        player.playSound(player.getLocation(), Sound.BLOCK_WOOD_PLACE, 0.8f, 1.0f);
        player.sendActionBar(Msg.text(what + " · clic gauche sur un meuble pour le retirer"));
    }

    // ── Panel et pose sur un bloc ────────────────────────────────────────────

    @EventHandler(priority = EventPriority.LOW)
    public void onUse(PlayerInteractEvent event) {
        if (event.getHand() != EquipmentSlot.HAND) return;
        ItemStack item = event.getItem();
        Player player = event.getPlayer();
        if (FurnitureMenu.isPanelItem(item)) {
            event.setCancelled(true);
            if (event.getAction() == Action.PHYSICAL) return;
            if (EditMode.isEditing(player)) FurnitureMenu.open(player, null);
            else player.getInventory().setItemInMainHand(null);   // panel resté hors du mode édition
            return;
        }
        FurnitureType type = Furniture.typeOf(item);
        FurnitureSet set = type == null ? Furniture.setOf(item) : null;
        if (type == null && set == null) return;
        event.setCancelled(true);
        if (!EditMode.isEditing(player)) {
            player.getInventory().setItemInMainHand(null);
            return;
        }
        if (event.getAction() != Action.RIGHT_CLICK_BLOCK || event.getClickedBlock() == null) return;
        if (!placeReady(player)) return;

        double[] a = Furniture.aim(player, type != null ? type.mount() : FurnitureType.Mount.FLOOR, event.getClickedBlock(),
                event.getBlockFace(), event.getInteractionPoint());
        if (type != null) {
            Furniture.place(player.getWorld(), type, a[0], a[1], a[2], (float) a[3]);
            placed(player, type.name() + " posé");
        } else {
            int n = Furniture.placeSet(player.getWorld(), set, a[0], a[1], a[2], (float) a[3]);
            placed(player, set.name() + " posé (" + n + " objets)");
        }
    }

    // ── Clics sur un meuble ──────────────────────────────────────────────────

    /**
     * Clic droit sur un meuble. Paper 26.1 n'émet plus que PlayerInteractAtEntityEvent pour un clic sur une entité
     * (PlayerInteractEntityEvent seul n'existe plus) : tout se décide ici.
     * Éditeur accroupi : le meuble tourne de 45°. Éditeur avec un objet 3D en main : il le pose dessus, à l'endroit
     * cliqué. Sinon : le meuble change d'état s'il en a deux, répond s'il a un effet, ou l'on s'y assoit.
     */
    @EventHandler(priority = EventPriority.LOWEST)
    public void onClick(PlayerInteractAtEntityEvent event) {
        Entity target = event.getRightClicked();
        if (Furniture.group(target) == null) return;
        event.setCancelled(true);
        Player player = event.getPlayer();
        if (event.getHand() != EquipmentSlot.HAND || player.getGameMode() == GameMode.SPECTATOR) return;
        boolean editing = EditMode.isEditing(player);
        if (editing) {
            FurnitureType type = Furniture.typeOf(player.getInventory().getItemInMainHand());
            // Accroupi sans objet 3D en main : le meuble tourne. Avec un objet en main, accroupi ou non : on le pose dessus
            if (type == null && player.isSneaking()) {
                if (Furniture.rotate(target, 45f)) player.playSound(player.getLocation(), Sound.ENTITY_ITEM_FRAME_ROTATE_ITEM, 0.8f, 1.0f);
                return;
            }
            if (type != null) {
                if (!placeReady(player)) return;
                Location base = target.getLocation();
                double top = target instanceof Interaction i ? i.getInteractionHeight() : 0;
                double x = Furniture.eighth(base.getX() + event.getClickedPosition().getX());
                double z = Furniture.eighth(base.getZ() + event.getClickedPosition().getZ());
                double y = Math.round((base.getY() + top) * 16) / 16.0;
                Furniture.place(target.getWorld(), type, x, y, z, Furniture.snap(player.getLocation().getYaw() + 180f, 22.5f));
                placed(player, type.name() + " posé");
                return;
            }
        }
        if (SkyDefender.game().isPlaying()) {
            // Baguette en main : le sort part toujours (ou le menu radial se valide), accroupi ou non
            if (CustomItems.is(player.getInventory().getItemInMainHand(), Wand.class)) {
                SpellListener.wandClick(player);
                return;
            }
            if (Effect.isControlled(player)) return;   // gelé, désarmé ou stupéfixé : il ne se sert de rien
            // Cheminée du réseau : poudre de Cheminette, seau d'eau, ou suivre quelqu'un dans les flammes vertes
            if (!editing && fr.dravenleroi.skydefender.game.FlooNetwork.onHearthClick(player, target)) return;
        }
        if (player.isSneaking()) return;

        Furniture.Placed p = Furniture.find(target);
        if (p == null) return;
        Location at = p.anchor().add(0, 0.5, 0);
        FurnitureType to = Furniture.toggle(target, editing);
        if (to != null) {
            Sound sound = switch (String.valueOf(to.kind())) {
                case "fire" -> to.on() ? Sound.ITEM_FLINTANDSTEEL_USE : Sound.BLOCK_FIRE_EXTINGUISH;
                case "chest" -> to.on() ? Sound.BLOCK_CHEST_OPEN : Sound.BLOCK_CHEST_CLOSE;
                case "drawer" -> to.on() ? Sound.BLOCK_BARREL_OPEN : Sound.BLOCK_BARREL_CLOSE;
                default -> to.on() ? Sound.BLOCK_WOODEN_DOOR_OPEN : Sound.BLOCK_WOODEN_DOOR_CLOSE;
            };
            at.getWorld().playSound(at, sound, 0.8f, 1.0f);
            return;
        }
        if (p.type().use() != null) {
            use(player, p.type().use(), at);
            return;
        }
        Furniture.sit(player, target);
    }

    /** Petit effet d'un objet qui répond au clic. */
    private static void use(Player player, String effect, Location at) {
        switch (effect) {
            case "bell" -> at.getWorld().playSound(at, Sound.BLOCK_BELL_USE, 0.8f, 0.7f);
            case "brew" -> at.getWorld().playSound(at, Sound.BLOCK_BREWING_STAND_BREW, 0.8f, 1.0f);
            case "harp" -> {
                float[] notes = {0.67f, 0.84f, 1.0f, 1.26f, 1.33f};
                int from = ThreadLocalRandom.current().nextInt(2);
                for (int i = 0; i < 4; i++) {
                    float pitch = notes[from + i];
                    Bukkit.getScheduler().runTaskLater(SkyDefender.inst,
                            () -> at.getWorld().playSound(at, Sound.BLOCK_NOTE_BLOCK_HARP, 0.9f, pitch), i * 4L);
                }
            }
            case "hat" -> {
                at.getWorld().playSound(at, Sound.ENTITY_VILLAGER_YES, 0.8f, 0.6f);
                player.sendActionBar(Msg.text("Le Choixpeau réfléchit… « " + HOUSES[ThreadLocalRandom.current().nextInt(HOUSES.length)] + " ! »"));
            }
            default -> {
            }
        }
    }

    /**
     * Coup arrêté par la zone de clic d'un meuble, en partie : il va au joueur ou au drapeau qui se trouve derrière, s'il
     * est à portée et qu'aucun bloc ne le cache. Vrai s'il a trouvé quelqu'un ou le drapeau.
     */
    private static boolean passThrough(Player player) {
        if (!SkyDefender.game().isPlaying() || player.getGameMode() != GameMode.SURVIVAL) return false;
        Location eye = player.getEyeLocation();
        RayTraceResult r = player.getWorld().rayTrace(eye, eye.getDirection(), BLOCK_REACH, FluidCollisionMode.NEVER, true, 0,
                e -> e instanceof Player other && other != player && other.getGameMode() == GameMode.SURVIVAL);
        if (r == null) return false;
        if (r.getHitEntity() instanceof Player other) {
            if (r.getHitPosition().distance(eye.toVector()) > PLAYER_REACH) return false;
            player.attack(other);
            return true;
        }
        return Flag.onLeftClick(player, r.getHitBlock());
    }

    /** Clic gauche : un éditeur retire le meuble ; en partie, ailleurs que sur l'île, un joueur le casse en quelques coups. */
    @EventHandler(priority = EventPriority.LOWEST)
    public void onAttack(PrePlayerAttackEntityEvent event) {
        Entity target = event.getAttacked();
        if (Furniture.group(target) == null) return;
        event.setCancelled(true);
        Player player = event.getPlayer();
        if (!EditMode.isEditing(player)) {
            if (!passThrough(player)) hit(player, target);
            return;
        }
        Furniture.Placed p = Furniture.find(target);
        if (Furniture.remove(target)) {
            player.playSound(player.getLocation(), Sound.BLOCK_WOOD_BREAK, 0.8f, 1.0f);
            player.sendActionBar(Msg.text((p != null ? p.type().name() : "Objet") + " retiré"));
        }
    }

    // ── Sièges ───────────────────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDismount(EntityDismountEvent event) {
        if (!Furniture.isSeat(event.getDismounted())) return;
        Furniture.releaseSeat(event.getDismounted());
        if (event.getEntity() instanceof Player player) Furniture.standUp(player);
    }

    /** Assis ou allongé, un coup reçu fait lever (les effets des sorts aussi : voir Effect#apply). */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDamage(EntityDamageEvent event) {
        if (event.getEntity() instanceof Player player) Furniture.unseat(player);
    }

    /** Poussé ou attiré sur son siège (Accio, Ventus, souffle…) : il se lève, puis part ; assis, rien ne le déplacerait. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onVelocity(PlayerVelocityEvent event) {
        Player player = event.getPlayer();
        if (!Furniture.isSeat(player.getVehicle())) return;
        Vector velocity = event.getVelocity();
        Furniture.unseat(player);
        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
            if (player.isOnline() && !player.isDead()) player.setVelocity(velocity);
        });
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent event) {
        Player player = event.getPlayer();
        FurniturePreview.clear(player);
        Entity vehicle = player.getVehicle();
        if (Furniture.isSeat(vehicle)) {
            player.leaveVehicle();
            Furniture.releaseSeat(vehicle);
        }
        Furniture.standUp(player);
    }
}
