package fr.dravenleroi.skydefender.game.relics;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.spells.system.SpellDamage;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Material;
import org.bukkit.block.Block;
import org.bukkit.block.data.Powerable;
import org.bukkit.entity.AbstractArrow;
import org.bukkit.entity.Allay;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Item;
import org.bukkit.entity.ItemFrame;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.entity.EntityCombustEvent;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityPickupItemEvent;
import org.bukkit.event.entity.ItemDespawnEvent;
import org.bukkit.event.entity.ItemMergeEvent;
import org.bukkit.event.entity.ItemSpawnEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.entity.ProjectileHitEvent;
import org.bukkit.event.entity.ProjectileLaunchEvent;
import org.bukkit.event.inventory.ClickType;
import org.bukkit.event.inventory.InventoryAction;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.event.inventory.InventoryMoveItemEvent;
import org.bukkit.event.inventory.InventoryPickupItemEvent;
import org.bukkit.event.inventory.InventoryType;
import org.bukkit.event.inventory.PrepareItemCraftEvent;
import org.bukkit.event.player.PlayerArmorStandManipulateEvent;
import org.bukkit.event.player.PlayerAttemptPickupItemEvent;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerInteractEntityEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.world.LootGenerateEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;

/**
 * Règles des Reliques de la Mort : ramassage, mort, cape, et surtout « ne se range nulle part » (coffre, coffre
 * de l'Ender, shulker, entonnoir, cadre, bundle, pot décoré, étagère, support d'armure, allay…). Une relique se
 * jette au sol et se ramasse, c'est tout.
 */
public class RelicListener implements Listener {

    // ── Aura de terreur ──────────────────────────────────────────────────────

    /** Ennemi dans l'aura du Maître de la Mort : aucune régénération (pommes, potions). */
    @EventHandler(ignoreCancelled = true)
    public void onRegain(org.bukkit.event.entity.EntityRegainHealthEvent e) {
        if (e.getEntity() instanceof Player p && Relics.isTerrified(p))
            e.setCancelled(true);
    }

    // ── Coffres ──────────────────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onLoot(LootGenerateEvent e) {
        Relics.onLootGenerate(e);
    }

    // ── Mort, connexions ─────────────────────────────────────────────────────

    /** Pierre de Résurrection : le tueur est relevé avant le traitement de la mort (GameListener)… */
    @EventHandler(priority = EventPriority.LOWEST, ignoreCancelled = true)
    public void onDeathShadeKiller(PlayerDeathEvent e) {
        Shades.onDeathEarly(e);
    }

    /** … et l'ombre se relève si la mort n'a pas été annulée (Pierre philosophale). */
    @EventHandler(priority = EventPriority.MONITOR)
    public void onDeathShade(PlayerDeathEvent e) {
        Shades.onDeathLate(e);
    }

    /** Ombres : leur porteur invisible ne prend pas de coups (redirigés sur l'ombre), leurs coups passent par le porteur de la Pierre. */
    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onShadeDamage(EntityDamageEvent e) {
        Shades.onDamage(e);
    }

    /** Une flèche ne s'arrête pas sur le porteur invisible d'une ombre : elle frappe le corps, qui est au même endroit. */
    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onShadeArrow(ProjectileHitEvent e) {
        if (e.getEntity() instanceof AbstractArrow && Shades.isDriver(e.getHitEntity())) e.setCancelled(true);
    }

    /** Cape : aucune créature ne peut prendre pour cible celui qui la porte (ni riposter, ni suivre son odeur). */
    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onCloakTarget(org.bukkit.event.entity.EntityTargetEvent e) {
        if (e.getTarget() instanceof Player p && Relics.isCloaked(p)) e.setCancelled(true);
    }

    /** Le Warden fonctionne à la colère : celui qui porte la Cape n'en provoque aucune. */
    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onCloakAnger(io.papermc.paper.event.entity.WardenAngerChangeEvent e) {
        if (e.getTarget() instanceof Player p && Relics.isCloaked(p)) e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onShadeTarget(org.bukkit.event.entity.EntityTargetEvent e) {
        Shades.onTarget(e);
    }

    @EventHandler
    public void onShadeDeath(org.bukkit.event.entity.EntityDeathEvent e) {
        Shades.onEntityDeath(e);
    }

    /** Combats du porteur de la Pierre : ses ombres attaquent ceux qu'il frappe et ceux qui le frappent. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onShadeFight(EntityDamageByEntityEvent e) {
        Shades.onFight(e);
    }

    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onDeathDrops(PlayerDeathEvent e) {
        Relics.onDeathDrops(e);
    }

    @EventHandler
    public void onJoin(PlayerJoinEvent e) {
        Relics.onJoin(e.getPlayer());
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onQuit(PlayerQuitEvent e) {
        Relics.onQuit(e.getPlayer());
    }

    // ── Au sol ───────────────────────────────────────────────────────────────

    /** Objet apparu au sol : relevé au tick suivant (un lancer annulé fait disparaître l'objet aussitôt). */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onItemSpawn(ItemSpawnEvent e) {
        if (Relic.isRelic(e.getEntity().getItemStack())) later(e.getEntity());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDrop(PlayerDropItemEvent e) {
        Relic r = Relic.of(e.getItemDrop().getItemStack());
        if (r == null) return;
        later(e.getItemDrop());
        if (r == Relic.ELDER_WAND) Relics.onElderDropped(e.getPlayer());
    }

    private static void later(Item item) {
        org.bukkit.Bukkit.getScheduler().runTask(SkyDefender.inst, () -> Relics.registerGround(item));
    }

    /** Indestructible au sol : feu, lave, cactus, explosions. */
    @EventHandler(priority = EventPriority.HIGHEST)
    public void onItemDamage(EntityDamageEvent e) {
        if (e.getEntity() instanceof Item it && Relic.isRelic(it.getItemStack())
                && e.getCause() != EntityDamageEvent.DamageCause.VOID)
            e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.HIGHEST)
    public void onItemCombust(EntityCombustEvent e) {
        if (e.getEntity() instanceof Item it && Relic.isRelic(it.getItemStack())) e.setCancelled(true);
    }

    /** Une ombre ne prend jamais feu : ni au soleil (son porteur invisible est un zombie), ni dans la lave ou un feu. */
    @EventHandler(priority = EventPriority.HIGHEST)
    public void onShadeCombust(EntityCombustEvent e) {
        if (Shades.isPart(e.getEntity())) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.HIGHEST)
    public void onDespawn(ItemDespawnEvent e) {
        if (Relic.isRelic(e.getEntity().getItemStack())) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.HIGHEST)
    public void onMerge(ItemMergeEvent e) {
        if (Relic.isRelic(e.getEntity().getItemStack()) || Relic.isRelic(e.getTarget().getItemStack()))
            e.setCancelled(true);
    }

    /** Ni monstre, ni allay, ni spectateur : seul un joueur en jeu ramasse une relique. */
    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onPickup(EntityPickupItemEvent e) {
        Relic r = Relic.of(e.getItem().getItemStack());
        if (r == null) return;
        if (!(e.getEntity() instanceof Player p) || !Relics.canPickup(p)) {
            e.setCancelled(true);
            return;
        }
        if (r == Relic.ELDER_WAND && Relics.pickupElder(p, e.getItem())) e.setCancelled(true);
    }

    /** Sac plein : la Baguette de Sureau se ramasse quand même, puisqu'elle prend la place de la baguette. */
    @EventHandler(priority = EventPriority.HIGH, ignoreCancelled = true)
    public void onFullPickup(PlayerAttemptPickupItemEvent e) {
        if (e.getRemaining() <= 0 || Relic.of(e.getItem().getItemStack()) != Relic.ELDER_WAND) return;
        if (Relics.canPickup(e.getPlayer()) && Relics.pickupElder(e.getPlayer(), e.getItem())) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onPickedUp(EntityPickupItemEvent e) {
        Relic r = Relic.of(e.getItem().getItemStack());
        if (r != null && e.getEntity() instanceof Player p) Relics.onPickedUp(p, r);
    }

    /** Entonnoirs et wagonnets à entonnoir. */
    @EventHandler(priority = EventPriority.HIGHEST)
    public void onHopperPickup(InventoryPickupItemEvent e) {
        if (Relic.isRelic(e.getItem().getItemStack())) e.setCancelled(true);
    }

    /** Entonnoir sous le coffre qui cache la relique. */
    @EventHandler(priority = EventPriority.HIGHEST)
    public void onMove(InventoryMoveItemEvent e) {
        if (Relic.isRelic(e.getItem())) e.setCancelled(true);
    }

    // ── Rangement interdit ───────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.LOWEST)
    public void onClick(InventoryClickEvent e) {
        if (!(e.getWhoClicked() instanceof Player p)) return;
        ItemStack current = e.getCurrentItem(), cursor = e.getCursor();
        Relic rCurrent = Relic.of(current), rCursor = Relic.of(cursor);
        ItemStack hotbar = e.getClick() == ClickType.NUMBER_KEY && e.getHotbarButton() >= 0
                ? p.getInventory().getItem(e.getHotbarButton()) : null;
        ItemStack offhand = e.getClick() == ClickType.SWAP_OFFHAND ? p.getInventory().getItemInOffHand() : null;
        if (rCurrent == null && rCursor == null && !Relic.isRelic(hotbar) && !Relic.isRelic(offhand)) return;

        // Jeter la Baguette de Sureau depuis l'inventaire : elle doit tomber, pas ouvrir le menu des sorts
        InventoryAction a = e.getAction();
        if ((a == InventoryAction.DROP_ALL_SLOT || a == InventoryAction.DROP_ONE_SLOT) && rCurrent == Relic.ELDER_WAND
                || (a == InventoryAction.DROP_ALL_CURSOR || a == InventoryAction.DROP_ONE_CURSOR) && rCursor == Relic.ELDER_WAND)
            Relics.markInventoryDrop(p);

        // Bundle : ni la relique dans un bundle, ni un bundle sur la relique
        if (rCursor != null && isBundle(current) || rCurrent != null && isBundle(cursor)) {
            e.setCancelled(true);
            return;
        }

        Inventory top = e.getView().getTopInventory();
        boolean inTop = e.getClickedInventory() != null && e.getClickedInventory().equals(top);
        boolean ownInventory = top.getType() == InventoryType.CRAFTING;
        if (inTop) {
            // poser au curseur, échanger avec la barre d'accès rapide ou la seconde main, dans un conteneur
            // (y compris la grille d'artisanat 2 × 2)
            if (rCursor != null || Relic.isRelic(hotbar) || Relic.isRelic(offhand)) e.setCancelled(true);
            return;
        }
        // maj + clic depuis l'inventaire vers le conteneur ouvert
        if (!ownInventory && rCurrent != null && a == InventoryAction.MOVE_TO_OTHER_INVENTORY) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onDrag(InventoryDragEvent e) {
        if (!Relic.isRelic(e.getOldCursor())) return;
        int topSize = e.getView().getTopInventory().getSize();
        for (int raw : e.getRawSlots())
            if (raw < topSize) {
                e.setCancelled(true);
                return;
            }
    }

    @EventHandler(priority = EventPriority.HIGHEST)
    public void onCraft(PrepareItemCraftEvent e) {
        for (ItemStack it : e.getInventory().getMatrix())
            if (Relic.isRelic(it)) {
                e.getInventory().setResult(null);
                return;
            }
    }

    /** Cadres, allays, supports d'armure. */
    @EventHandler(priority = EventPriority.LOWEST)
    public void onInteractEntity(PlayerInteractEntityEvent e) {
        Entity t = e.getRightClicked();
        if (!(t instanceof ItemFrame) && !(t instanceof Allay)) return;
        ItemStack hand = e.getPlayer().getInventory().getItem(e.getHand());
        if (Relic.isRelic(hand)) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onArmorStand(PlayerArmorStandManipulateEvent e) {
        if (Relic.isRelic(e.getPlayerItem())) e.setCancelled(true);
    }

    /**
     * Pot décoré, étagères : on y pose l'objet tenu en main d'un clic droit. Une étagère alimentée en redstone échange
     * toute la barre d'accès rapide : elle ne répond pas tant qu'une Relique s'y trouve.
     */
    @EventHandler(priority = EventPriority.LOWEST)
    public void onInteractBlock(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_BLOCK || e.getClickedBlock() == null) return;
        Block b = e.getClickedBlock();
        boolean shelf = b.getType().name().endsWith("_SHELF");
        boolean stores = Relic.isRelic(e.getItem())
                && (shelf || b.getType() == Material.DECORATED_POT || b.getType() == Material.CHISELED_BOOKSHELF);
        if (shelf && b.getBlockData() instanceof Powerable power && power.isPowered())
            for (int i = 0; i < 9; i++) stores |= Relic.isRelic(e.getPlayer().getInventory().getItem(i));
        if (stores) e.setCancelled(true);
    }

    /** Pas de cape enfilée d'un clic droit par-dessus les ailes de Celeritas (elles seraient mises en main). */
    @EventHandler(priority = EventPriority.LOWEST)
    public void onEquipCloak(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_AIR && e.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        if (Relic.of(e.getItem()) == Relic.INVISIBILITY_CLOAK && Relic.isWings(e.getPlayer().getInventory().getChestplate()))
            e.setCancelled(true);
    }

    private static boolean isBundle(ItemStack it) {
        return it != null && it.getType().name().endsWith("BUNDLE");
    }

    // ── Combat ───────────────────────────────────────────────────────────────

    /** Marque d'un projectile tiré sous la Cape (ou juste après l'avoir retirée) : il ne blesse aucun joueur. */
    private static final String CLOAKED_SHOT = "skydefender_tir_sous_cape";

    /** L'interdiction se juge au tir : mettre ou retirer la Cape pendant le vol n'y change rien. */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onLaunch(ProjectileLaunchEvent e) {
        if (e.getEntity().getShooter() instanceof Player p && Relics.attackBlocked(p))
            e.getEntity().addScoreboardTag(CLOAKED_SHOT);
    }

    /** Sous la Cape d'invisibilité : impossible de frapper un joueur (les autres peuvent le frapper, lui). */
    @EventHandler(priority = EventPriority.LOWEST, ignoreCancelled = true)
    public void onAttack(EntityDamageByEntityEvent e) {
        if (!(e.getEntity() instanceof Player)) return;
        Player attacker = attacker(e.getDamager());
        if (attacker == null || attacker.equals(e.getEntity())) return;
        if (e.getDamager() instanceof Projectile shot) {
            if (!shot.getScoreboardTags().contains(CLOAKED_SHOT)) return;
            e.setCancelled(true);
            SpellHud.flash(attacker, Component.text("Tiré sous la Cape d'invisibilité : il ne blesse aucun joueur",
                    TextColor.color(255, 150, 150)));
            return;
        }
        if (!Relics.attackBlocked(attacker)) return;
        if (SpellDamage.isShade(attacker)) return;   // ses ombres, elles, frappent toujours
        e.setCancelled(true);
        Relics.flashNoAttack(attacker);
    }

    /** Baguette de Sureau : un peu plus de dégâts pour les sorts de son porteur (ni les flèches, ni les coups d'épée). */
    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onSpellDamage(EntityDamageByEntityEvent e) {
        if (!SkyDefender.game().isPlaying()) return;
        Player attacker = attacker(e.getDamager());
        if (attacker == null || attacker.equals(e.getEntity())) return;
        if (e.getDamager() instanceof AbstractArrow) return;
        EntityDamageEvent.DamageCause cause = e.getCause();
        boolean melee = cause == EntityDamageEvent.DamageCause.ENTITY_ATTACK || cause == EntityDamageEvent.DamageCause.ENTITY_SWEEP_ATTACK;
        // Coup direct : seulement s'il vient d'un sort (ni un coup porté à la main, ni celui d'une ombre)
        if (melee && e.getDamager().equals(attacker) && !SpellDamage.isSpell(attacker)) return;
        double f = Relics.damageFactor(attacker);
        if (f != 1) e.setDamage(e.getDamage() * f);
    }

    private static Player attacker(Entity damager) {
        if (damager instanceof Player p) return p;
        if (damager instanceof Projectile pr && pr.getShooter() instanceof Player p) return p;
        return null;
    }
}
