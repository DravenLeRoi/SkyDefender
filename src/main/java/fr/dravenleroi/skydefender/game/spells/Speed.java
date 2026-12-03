package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.block.BlockDispenseArmorEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;
import org.bukkit.inventory.meta.Damageable;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.components.EquippableComponent;
import org.bukkit.persistence.PersistentDataContainer;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.scheduler.BukkitTask;

import java.util.HashMap;
import java.util.List;
import java.util.ListIterator;
import java.util.Map;
import java.util.UUID;

/**
 * Celeritas : grand bonus de vitesse qui retombe progressivement en 10 secondes. Pendant le sort, le plastron
 * est remplacé par des ailes (équipement skydefender:celeritas, au gabarit des élytres, sans vol plané).
 *
 * Les ailes sont une COPIE du plastron (même matériau, mêmes enchantements, même usure) dont seule l'apparence
 * change : la protection reste identique. Le plastron d'origine est rangé dans les ailes elles-mêmes et
 * remis à la fin, avec l'usure subie entre-temps. Sécurités : plastron intouchable pendant le sort, remis à
 * la mort, à la déconnexion, à la reconnexion (après un crash) et à l'arrêt du plugin.
 */
public class Speed implements Spell, Listener {

    private static final NamespacedKey MODIFIER_KEY = new NamespacedKey(SkyDefender.inst, "speed_boost");
    /** Marque des ailes (présence = objet temporaire) */
    private static final NamespacedKey WINGS_KEY = new NamespacedKey(SkyDefender.inst, "celeritas_wings");
    /** Plastron d'origine sérialisé, rangé dans les ailes */
    private static final NamespacedKey ORIGINAL_KEY = new NamespacedKey(SkyDefender.inst, "celeritas_original");

    private static final int DURATION_TICKS = 20 * 10;
    private static final double MAX_BONUS = 1.0;

    private static final Map<UUID, BukkitTask> running = new HashMap<>();

    @Override
    public String getName() {
        return "Celeritas";
    }

    @Override
    public String getDescription() {
        return "Des ailes vous poussent et votre vitesse augmente, puis diminue progressivement jusqu'à revenir à la normale.";
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 35;
    }

    @Override
    public int getUnlockLevels() {
        return 3;
    }

    @Override
    public Type getType() {
        return Type.MOBILITY;
    }

    // ── Lancer ───────────────────────────────────────────────────────────────

    @Override
    public boolean cast(Player player) {
        AttributeInstance attribute = player.getAttribute(Attribute.MOVEMENT_SPEED);
        if (attribute == null)
            return false;

        BukkitTask previous = running.remove(player.getUniqueId());
        if (previous != null) previous.cancel();
        removeModifier(player);
        equipWings(player);

        SpellFx.sound(player.getLocation(), "spell.celeritas");
        player.getWorld().spawnParticle(Particle.CLOUD, player.getLocation().add(0, 0.2, 0), 25, 0.3, 0.1, 0.3, 0.08);
        player.getWorld().spawnParticle(Particle.END_ROD, player.getLocation().add(0, 1.2, 0), 25, 0.5, 0.5, 0.5, 0.06);

        final int stepInterval = 2;
        BukkitTask task = new BukkitRunnable() {
            int elapsed = 0;

            @Override
            public void run() {
                if (!player.isOnline() || player.isDead() || elapsed >= DURATION_TICKS) {
                    end(player);
                    return;
                }

                double progress = (double) elapsed / DURATION_TICKS;
                AttributeInstance attr = player.getAttribute(Attribute.MOVEMENT_SPEED);
                if (attr != null) {
                    removeModifier(player);
                    attr.addModifier(new AttributeModifier(MODIFIER_KEY, MAX_BONUS * (1 - progress),
                            AttributeModifier.Operation.ADD_SCALAR));
                }

                // Plumes qui s'envolent du dos et vent aux pieds
                player.getWorld().spawnParticle(Particle.CLOUD, player.getLocation().add(0, 0.1, 0), 1, 0.1, 0.05, 0.1, 0);
                if (elapsed % 4 == 0) {
                    var back = player.getLocation().getDirection().setY(0).normalize().multiply(-0.4);
                    player.getWorld().spawnParticle(Particle.END_ROD, player.getLocation().add(back).add(0, 1.3, 0),
                            1, 0.25, 0.25, 0.25, 0.01);
                }
                elapsed += stepInterval;
            }
        }.runTaskTimer(SkyDefender.inst, 0L, stepInterval);
        running.put(player.getUniqueId(), task);

        return true;
    }

    private static void end(Player player) {
        BukkitTask t = running.remove(player.getUniqueId());
        if (t != null) t.cancel();
        if (player.isOnline()) {
            removeModifier(player);
            if (restoreChestplate(player))
                player.getWorld().spawnParticle(Particle.CLOUD, player.getLocation().add(0, 1.2, 0), 15, 0.3, 0.3, 0.3, 0.03);
        }
    }

    private static void removeModifier(Player player) {
        AttributeInstance attr = player.getAttribute(Attribute.MOVEMENT_SPEED);
        if (attr == null) return;
        attr.getModifiers().stream()
                .filter(m -> m.getKey().equals(MODIFIER_KEY))
                .findFirst()
                .ifPresent(attr::removeModifier);
    }

    // ── Ailes ↔ plastron ─────────────────────────────────────────────────────

    private static boolean isWings(ItemStack item) {
        return item != null && item.hasItemMeta()
                && item.getItemMeta().getPersistentDataContainer().has(WINGS_KEY, PersistentDataType.BYTE);
    }

    private static void equipWings(Player player) {
        PlayerInventory inv = player.getInventory();
        ItemStack chest = inv.getChestplate();
        if (isWings(chest)) return; // relance : les ailes sont déjà là

        boolean hasChest = chest != null && !chest.getType().isAir();
        ItemStack wings = hasChest ? chest.clone() : new ItemStack(Material.PAPER);
        ItemMeta meta = wings.getItemMeta();
        meta.setItemModel(new NamespacedKey("skydefender", "spell/celeritas"));
        EquippableComponent eq = meta.getEquippable();
        eq.setSlot(EquipmentSlot.CHEST);
        eq.setModel(new NamespacedKey("skydefender", "celeritas"));
        meta.setEquippable(eq);
        meta.customName(Component.text("Ailes de Celeritas", TextColor.color(180, 212, 255))
                .decoration(TextDecoration.ITALIC, false));
        PersistentDataContainer pdc = meta.getPersistentDataContainer();
        pdc.set(WINGS_KEY, PersistentDataType.BYTE, (byte) 1);
        if (hasChest) pdc.set(ORIGINAL_KEY, PersistentDataType.BYTE_ARRAY, chest.serializeAsBytes());
        wings.setItemMeta(meta);
        inv.setChestplate(wings);
    }

    /** Plastron d'origine reconstruit à partir des ailes (usure reportée), ou null s'il n'y en avait pas. */
    private static ItemStack originalOf(ItemStack wings) {
        byte[] data = wings.getItemMeta().getPersistentDataContainer().get(ORIGINAL_KEY, PersistentDataType.BYTE_ARRAY);
        if (data == null) return null;
        ItemStack original = ItemStack.deserializeBytes(data);
        if (wings.getItemMeta() instanceof Damageable dw && original.getItemMeta() instanceof Damageable) {
            Damageable dm = (Damageable) original.getItemMeta();
            dm.setDamage(dw.getDamage());
            original.setItemMeta(dm);
        }
        return original;
    }

    /** Remplace toutes les ailes du joueur (portées, dans l'inventaire, au curseur) par son plastron. */
    private static boolean restoreChestplate(Player player) {
        boolean found = false;
        PlayerInventory inv = player.getInventory();
        ItemStack chest = inv.getChestplate();
        if (isWings(chest)) {
            inv.setChestplate(originalOf(chest));
            found = true;
        }
        ItemStack[] contents = inv.getContents();
        for (int i = 0; i < contents.length; i++) {
            if (isWings(contents[i])) {
                ItemStack orig = originalOf(contents[i]);
                inv.setItem(i, orig);
                found = true;
            }
        }
        if (isWings(player.getItemOnCursor())) {
            player.setItemOnCursor(originalOf(player.getItemOnCursor()));
            found = true;
        }
        return found;
    }

    /** Arrêt du plugin : tout le monde récupère son plastron. */
    public static void restoreAll() {
        for (Player p : Bukkit.getOnlinePlayers()) end(p);
    }

    // ── Sécurités ────────────────────────────────────────────────────────────

    private static boolean active(Player p) {
        return running.containsKey(p.getUniqueId()) || isWings(p.getInventory().getChestplate());
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onClick(InventoryClickEvent e) {
        if (!(e.getWhoClicked() instanceof Player p)) return;
        if (isWings(e.getCurrentItem()) || isWings(e.getCursor())) {
            e.setCancelled(true);
            return;
        }
        // Pas de plastron posé (clic, maj-clic, touche numérique) tant que les ailes sont là
        if (active(p) && e.getSlotType() == org.bukkit.event.inventory.InventoryType.SlotType.ARMOR) e.setCancelled(true);
        if (active(p) && e.isShiftClick() && e.getCurrentItem() != null
                && e.getCurrentItem().getType().name().endsWith("_CHESTPLATE")) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onDrag(InventoryDragEvent e) {
        if (e.getWhoClicked() instanceof Player p && active(p) || isWings(e.getOldCursor())) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onDrop(PlayerDropItemEvent e) {
        if (isWings(e.getItemDrop().getItemStack())) e.setCancelled(true);
    }

    /** Clic droit avec un plastron en main : il remplacerait les ailes. */
    @EventHandler(priority = EventPriority.LOWEST)
    public void onEquipFromHand(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_AIR && e.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        ItemStack item = e.getItem();
        if (item == null || !active(e.getPlayer())) return;
        String n = item.getType().name();
        if (n.endsWith("_CHESTPLATE") || item.getType() == Material.ELYTRA) e.setCancelled(true);
    }

    @EventHandler
    public void onDispense(BlockDispenseArmorEvent e) {
        if (e.getTargetEntity() instanceof Player p && active(p)) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onDeath(PlayerDeathEvent e) {
        Player p = e.getPlayer();
        BukkitTask t = running.remove(p.getUniqueId());
        if (t != null) t.cancel();
        removeModifier(p);
        // Les objets lâchés : les ailes redeviennent le plastron
        List<ItemStack> drops = e.getDrops();
        for (ListIterator<ItemStack> it = drops.listIterator(); it.hasNext(); ) {
            ItemStack d = it.next();
            if (!isWings(d)) continue;
            ItemStack orig = originalOf(d);
            if (orig == null) it.remove();
            else it.set(orig);
        }
        // Inventaire conservé (keepInventory)
        restoreChestplate(p);
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        end(e.getPlayer());
    }

    /** Après un crash : les ailes encore sur le joueur redeviennent son plastron. */
    @EventHandler
    public void onJoin(PlayerJoinEvent e) {
        removeModifier(e.getPlayer());
        restoreChestplate(e.getPlayer());
    }
}
