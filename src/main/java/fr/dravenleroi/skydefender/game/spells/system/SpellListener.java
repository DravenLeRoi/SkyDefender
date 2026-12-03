package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Material;
import org.bukkit.Sound;
import org.bukkit.Tag;
import org.bukkit.block.Block;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerItemHeldEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemStack;
import org.bukkit.projectiles.ProjectileSource;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Commandes de la baguette :
 * - clic droit : lance le sort de la case active du deck (ou valide le choix du menu radial) ;
 * - accroupi + molette : case suivante / précédente du deck, sans changer d'objet en main ;
 * - jeter la baguette (Q) : menu radial pour choisir le sort de la case active.
 */
public class SpellListener implements Listener {

    private static final TextColor ERROR = TextColor.color(255, 150, 150);

    /** Remet toutes les recharges à zéro (nouvelle partie). */
    public static void resetCooldowns() {
        SpellCooldowns.reset();
        fr.dravenleroi.skydefender.game.effects.ControlImmunity.reset();
    }

    // ── Events ───────────────────────────────────────────────────────────────

    /** Jeter la baguette ouvre le menu radial pour choisir le sort de la case active. */
    @EventHandler(priority = EventPriority.HIGHEST)
    public void onDrop(PlayerDropItemEvent e) {
        Player p = e.getPlayer();
        if (!CustomItems.is(e.getItemDrop().getItemStack(), Wand.class)) return;
        // Baguette de Sureau jetée depuis l'inventaire ouvert : elle tombe vraiment (on peut la donner)
        if (fr.dravenleroi.skydefender.game.relics.Relics.allowWandDrop(p, e.getItemDrop().getItemStack())) return;
        // Plus de place pour la reprendre (baguette au curseur ou dans une grille, inventaire plein, fenêtre qui se
        // ferme) : annuler le lâcher la détruirait, elle tombe donc au sol
        if (!hasRoom(p, e.getItemDrop().getItemStack())) return;
        e.setCancelled(true);

        // Lâchée par une fenêtre que la mort ou le départ referme : pas de menu
        if (p.isDead() || !p.isConnected()) return;
        if (RadialSpellMenu.hasOpenMenu(p)) return;
        RadialSpellMenu.open(p, SpellRegistry.getUnlocked(p.getUniqueId()));
    }

    /** La baguette lâchée peut-elle revenir dans l'inventaire (case libre, ou pile incomplète de la même baguette) ? */
    private static boolean hasRoom(Player p, ItemStack wand) {
        if (p.getInventory().firstEmpty() >= 0) return true;
        for (ItemStack it : p.getInventory().getStorageContents())
            if (it != null && it.isSimilar(wand) && it.getAmount() + wand.getAmount() <= it.getMaxStackSize()) return true;
        return false;
    }

    /** Accroupi + molette avec la baguette en main : change de case dans le deck. */
    @EventHandler(ignoreCancelled = true)
    public void onScroll(PlayerItemHeldEvent e) {
        Player player = e.getPlayer();
        if (!player.isSneaking()) return;
        if (RadialSpellMenu.hasOpenMenu(player)) return;

        ItemStack held = player.getInventory().getItem(e.getPreviousSlot());
        if (!CustomItems.is(held, Wand.class)) return;

        // La molette fait avancer ou reculer d'une case (9 cases, en boucle). Un saut plus grand vient d'une
        // touche numérique : le joueur veut vraiment changer d'objet (sortir son épée), on le laisse faire
        int delta = Math.floorMod(e.getNewSlot() - e.getPreviousSlot(), 9);
        if (delta != 1 && delta != 8) return;
        int direction = delta == 1 ? 1 : -1;

        e.setCancelled(true);
        SpellDeck.cycle(player, direction);

        SpellVisuals.playUi(player, "ui.menu_select", 0.6f, 1f);
        SpellHud.refresh(player); // la barre du deck seule, case active en surbrillance
    }

    @EventHandler
    public void onInventoryClick(InventoryClickEvent e) {
        if (!(e.getWhoClicked() instanceof Player player)) return;
        Component title = e.getView().title();

        if (title.equals(SpellBook.BOOK_TITLE)) {
            e.setCancelled(true);
            if (e.getClickedInventory() != e.getView().getTopInventory()) return;

            int slot = e.getSlot();
            if (SpellBook.isTrainingSlot(slot)) {
                SpellBook.clickTraining(player);
                return;
            }
            List<Spell> spells = SpellBook.displayedSpells.get(player.getUniqueId());
            if (spells == null || slot < 0 || slot >= spells.size()) return;

            player.playSound(player.getLocation(), Sound.UI_BUTTON_CLICK, 0.6f, 1.3f);
            SpellBook.openCraftView(player, spells.get(slot));
            return;
        }

        if (title.equals(SpellBook.CRAFT_TITLE)) {
            e.setCancelled(true);
            if (e.getClickedInventory() != e.getView().getTopInventory()) return;

            Spell spell = SpellBook.viewingCraft.get(player.getUniqueId());
            if (spell == null) return;

            int slot = e.getSlot();

            if (slot == SpellBook.CRAFT_BACK_SLOT) {
                player.playSound(player.getLocation(), Sound.UI_BUTTON_CLICK, 0.6f, 1.1f);
                SpellBook.open(player);
                return;
            }

            if (slot == SpellBook.CRAFT_CONFIRM_SLOT) {
                SpellBook.attemptCraft(player, spell);
                SpellBook.openCraftView(player, spell); // rafraîchit la vue (statut / quantités à jour)
            }
        }
    }

    /** Tick du dernier clic droit traité, par joueur. */
    private static final Map<UUID, Integer> lastClick = new HashMap<>();

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        lastClick.remove(e.getPlayer().getUniqueId());
    }

    /**
     * Clic droit avec la baguette : valide la sélection si le menu radial est ouvert,
     * sinon lance le sort de la case active.
     */
    @EventHandler
    public void onRightClick(PlayerInteractEvent e) {
        Action a = e.getAction();
        if (a != Action.RIGHT_CLICK_AIR && a != Action.RIGHT_CLICK_BLOCK) return;
        if (e.getHand() != EquipmentSlot.HAND) return;
        if (!CustomItems.is(e.getPlayer().getInventory().getItemInMainHand(), Wand.class)) return;

        Player player = e.getPlayer();
        if (isSecondClick(player)) return;

        if (RadialSpellMenu.hasOpenMenu(player)) {
            e.setCancelled(true);
            RadialSpellMenu.confirm(player);
            return;
        }

        // Clic sur un coffre, une porte, un établi… : le bloc s'ouvre, le sort ne part pas
        // (accroupi, le bloc ne s'ouvre pas et le sort part normalement)
        if (a == Action.RIGHT_CLICK_BLOCK && !player.isSneaking()
                && e.getClickedBlock() != null && opensOnClick(e.getClickedBlock()))
            return;

        castActiveSpell(player);
    }

    /** Clic droit, baguette en main, sur un meuble 3D : comme dans le vide (Minecraft n'envoie alors aucun autre clic). */
    public static void wandClick(Player player) {
        if (isSecondClick(player)) return;
        if (RadialSpellMenu.hasOpenMenu(player)) RadialSpellMenu.confirm(player);
        else castActiveSpell(player);
    }

    /**
     * Un clic, un lancer : quand un sort de déplacement part d'un clic sur un bloc, le client envoie aussitôt un second
     * clic, dans le vide, que le serveur juge depuis la nouvelle place.
     */
    private static boolean isSecondClick(Player player) {
        int tick = Bukkit.getCurrentTick();
        Integer last = lastClick.put(player.getUniqueId(), tick);
        return last != null && tick - last <= 1;
    }

    private static final Set<Material> USABLE_BLOCKS = Set.of(
            Material.CRAFTING_TABLE, Material.ENCHANTING_TABLE, Material.ENDER_CHEST, Material.GRINDSTONE,
            Material.SMITHING_TABLE, Material.STONECUTTER, Material.LOOM, Material.CARTOGRAPHY_TABLE,
            Material.LEVER, Material.BELL, Material.NOTE_BLOCK, Material.REPEATER, Material.COMPARATOR,
            Material.DAYLIGHT_DETECTOR, Material.BEACON, Material.RESPAWN_ANCHOR, Material.CAKE);

    /** Bloc qui réagit à un clic droit (conteneur, porte, bouton, poste de travail…). */
    public static boolean opensOnClick(Block block) {
        Material m = block.getType();
        return USABLE_BLOCKS.contains(m)
                || Tag.DOORS.isTagged(m) || Tag.TRAPDOORS.isTagged(m) || Tag.FENCE_GATES.isTagged(m)
                || Tag.BUTTONS.isTagged(m) || Tag.BEDS.isTagged(m) || Tag.ANVIL.isTagged(m)
                || Tag.ALL_SIGNS.isTagged(m)
                || block.getState(false) instanceof InventoryHolder;
    }

    /** Aucun glisser-déposer dans le Livre des sorts : les objets posés là seraient perdus. */
    @EventHandler
    public void onInventoryDrag(InventoryDragEvent e) {
        Component title = e.getView().title();
        if (title.equals(SpellBook.BOOK_TITLE) || title.equals(SpellBook.CRAFT_TITLE))
            e.setCancelled(true);
    }


    private static final double MARKED_DAMAGE_MULTIPLIER = 1.25;

    /** Priorité basse : le bonus est déjà compté quand la partie lit les dégâts (statistiques, vie restante). */
    @EventHandler(priority = EventPriority.LOW, ignoreCancelled = true)
    public void onHit(EntityDamageByEntityEvent e) {
        if (!(e.getEntity() instanceof Player victim)) return;
        if (!Effect.MARKED.hasEffect(victim)) return;

        Player attacker = resolveAttacker(e.getDamager());
        if (attacker == null) return;

        e.setDamage(e.getDamage() * MARKED_DAMAGE_MULTIPLIER);
    }


    /** Résout le joueur à l'origine des dégâts, que ce soit un coup direct ou un projectile */
    private Player resolveAttacker(org.bukkit.entity.Entity damager) {
        if (damager instanceof Player p) return p;

        if (damager instanceof Projectile projectile) {
            ProjectileSource source = projectile.getShooter();
            if (source instanceof Player p) return p;
        }

        return null;
    }

    // ── Cast ─────────────────────────────────────────────────────────────────

    private static void castActiveSpell(Player player) {
        Spell spell = SpellDeck.active(player);

        if (spell == null) {
            SpellHud.flash(player, Component.text("Case vide — jette la baguette (Q) pour choisir un sort", ERROR));
            return;
        }
        if (!SpellRegistry.isUnlocked(player.getUniqueId(), spell)) {
            SpellHud.flash(player, Component.text("Vous n'avez pas appris ce sort", ERROR));
            return;
        }

        castSpell(player, spell);
    }

    /** Les sorts ne se lancent qu'en partie ; le créatif reste autorisé pour les tests. */
    private static boolean canCast(Player player) {
        if (player.getGameMode() == GameMode.CREATIVE) return true;
        if (player.getGameMode() == GameMode.SPECTATOR) return false;
        if (fr.dravenleroi.skydefender.lobby.Training.isIn(player)) return true;

        if (!SkyDefender.game().isPlaying()) {
            SpellHud.flash(player, Component.text("Les sorts ne sont utilisables qu'en partie", ERROR));
            return false;
        }

        return true;
    }

    private static void castSpell(Player player, Spell spell) {
        if (!canCast(player)) return;
        // Sous la Cape d'invisibilité : aucun sort
        if (fr.dravenleroi.skydefender.game.relics.Relics.blockCast(player)) return;

        // Clic qui vient de valider un choix dans le menu radial
        if (SpellDeck.isLocked(player)) return;

        // Expelliarmus / Stupéfix : plus de sorts tant que l'effet dure
        if (Effect.isDisarmed(player)) {
            SpellVisuals.playUi(player, "ui.spell_cooldown", 0.7f, 0.8f);
            SpellHud.flash(player, Component.text(Effect.STUNNED.hasEffect(player)
                    ? "Vous êtes stupéfixé !" : "Vous êtes désarmé !", TextColor.color(255, 95, 70)));
            return;
        }

        // Pris dans les glaces d'Imobulus : aucun sort de déplacement, et rien n'est dépensé
        if (spell.movesCaster() && Effect.FROZEN.hasEffect(player)) {
            SpellVisuals.playUi(player, "ui.spell_cooldown", 0.7f, 0.8f);
            SpellHud.flash(player, Component.text("Vous êtes pris dans les glaces !", TextColor.color(120, 200, 255)));
            return;
        }

        long remaining = SpellCooldowns.remainingMillis(player, spell);
        if (remaining > 0) {
            SpellVisuals.playUi(player, "ui.spell_cooldown", 0.7f, 1f);
            SpellHud.flash(player, Component.text(spell.getName() + " pas prêt — ", TextColor.color(255, 80, 80))
                    .append(Component.text(String.format("%.1fs", remaining / 1000.0), ERROR)));
            return;
        }

        // Sort sans effet (pas de cible, rien à faire…) : il ne se passe rien, la recharge n'est pas consommée
        if (!spell.cast(player)) return;

        SpellCooldowns.start(player, spell);
        fr.dravenleroi.skydefender.game.Stats.recordSpell(player, SpellVisuals.iconId(spell)); // écran de fin
    }
}
