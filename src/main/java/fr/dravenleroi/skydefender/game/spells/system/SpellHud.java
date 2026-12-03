package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Material;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Barre d'action du deck, affichée tant que le joueur tient la baguette : les 4 sorts du deck
 * (mini-icône + jauge de recharge), la case active en clair, les autres assombries.
 * Les messages des sorts (« pas prêt », « sort équipé »…) passent par {@link #flash} et
 * remplacent le deck quelques instants.
 *
 * La baguette n'a pas de recharge vanilla : elle vaudrait pour tout le groupe d'objets (le papier,
 * donc aussi les icônes des menus), et n'a pas de sens avec 4 sorts aux recharges séparées. Seule
 * exception : un joueur désarmé par Expelliarmus, dont la pointe s'éteint le temps de l'effet.
 */
public final class SpellHud {

    private SpellHud() {}

    private static final int REFRESH_TICKS = 2;
    private static final int FLASH_TICKS = 30;

    private static final TextColor DIM_ICON = TextColor.color(120, 120, 120);
    private static final TextColor DIM_GAUGE = TextColor.color(160, 160, 160);
    private static final TextColor EMPTY = TextColor.color(70, 70, 70);

    private record Flash(Component message, long until) {}

    private static final Map<UUID, Flash> flashes = new HashMap<>();
    /** Sorts du deck encore en recharge au dernier passage, par joueur (pour le son « prêt »). */
    private static final Map<UUID, Set<String>> recharging = new HashMap<>();


    public static void start() {
        // Recharge vanilla laissée sur le papier par une version précédente du plugin
        for (Player player : Bukkit.getOnlinePlayers()) player.setCooldown(Material.PAPER, 0);
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, SpellHud::tick, 0L, REFRESH_TICKS);
    }

    /** Affiche un message à la place du deck pendant ~1,5 s. */
    public static void flash(Player player, Component message) {
        flashes.put(player.getUniqueId(), new Flash(message, System.currentTimeMillis() + FLASH_TICKS * 50L));
        player.sendActionBar(message);
    }


    /** Réaffiche tout de suite la barre du deck (efface un message en cours). */
    public static void refresh(Player player) {
        flashes.remove(player.getUniqueId());
        player.sendActionBar(render(player));
    }

    public static void clearAll() {
        flashes.clear();
        recharging.clear();
    }

    // ── Rafraîchissement ─────────────────────────────────────────────────────

    private static void tick() {
        long now = System.currentTimeMillis();
        for (Player player : Bukkit.getOnlinePlayers()) {
            if (player.getGameMode() == GameMode.SPECTATOR) continue;
            notifyReady(player);

            if (!CustomItems.is(player.getInventory().getItemInMainHand(), Wand.class)) continue;
            if (RadialSpellMenu.hasOpenMenu(player)) continue;

            Flash flash = flashes.get(player.getUniqueId());
            if (flash != null && now < flash.until()) {
                player.sendActionBar(flash.message());
                continue;
            }
            flashes.remove(player.getUniqueId());
            player.sendActionBar(render(player));
        }
    }

    /** Son « prêt » quand le sort actif termine sa recharge. */
    private static void notifyReady(Player player) {
        Set<String> before = recharging.computeIfAbsent(player.getUniqueId(), k -> new HashSet<>());
        Set<String> now = new HashSet<>();
        for (int i = 0; i < SpellDeck.SIZE; i++) {
            Spell spell = SpellDeck.get(player, i);
            if (spell != null && !SpellCooldowns.isReady(player, spell)) now.add(spell.getId());
        }
        Spell active = SpellDeck.active(player);
        if (active != null && before.contains(active.getId()) && !now.contains(active.getId()))
            SpellVisuals.playUi(player, "ui.spell_ready", 0.8f, 1f);
        recharging.put(player.getUniqueId(), now);
    }

    private static Component render(Player player) {
        TextComponent.Builder hud = Component.text().font(SpellVisuals.HUD_FONT);
        int activeSlot = SpellDeck.activeSlot(player);

        for (int i = 0; i < SpellDeck.SIZE; i++) {
            if (i > 0) hud.append(Component.text(SpellVisuals.hudSpace(SLOT_GAP)));
            Spell spell = SpellDeck.get(player, i);
            boolean active = i == activeSlot;

            if (spell == null) {
                // Case vide : médaillon « ? » et jauge éteinte, sans nom
                hud.append(Component.text(SpellVisuals.HUD_EMPTY_ICON, active ? NamedTextColor.WHITE : DIM_ICON));
                hud.append(Component.text(SpellVisuals.hudSpace(1) + SpellVisuals.hudGauge(0, false), active ? DIM_GAUGE : EMPTY));
                continue;
            }

            boolean ready = SpellCooldowns.isReady(player, spell);
            int filled = (int) Math.floor(SpellCooldowns.progress(player, spell) * 10);
            String icon = SpellVisuals.hudIcon(spell);

            hud.append(Component.text(icon == null ? SpellVisuals.hudSpace(16) : icon,
                    active ? NamedTextColor.WHITE : DIM_ICON));
            hud.append(Component.text(SpellVisuals.hudSpace(1) + SpellVisuals.hudGauge(filled, ready),
                    active ? NamedTextColor.WHITE : DIM_GAUGE));
            appendLabel(hud, SpellVisuals.hudLabel(spell), active ? NamedTextColor.WHITE : DIM_GAUGE);
        }

        return hud.build();
    }

    /** Écart entre deux cases du deck (assez large pour que deux noms voisins ne se touchent pas). */
    private static final int SLOT_GAP = 8;
    /** Distance entre la fin de la jauge (position courante) et son milieu : jauge de 42 px + 1 d'avance. */
    private static final int GAUGE_CENTER_BACK = 22;

    /**
     * Écrit le nom du sort centré au-dessus de la jauge qui vient d'être posée (police hud_label,
     * décalée vers le haut), puis revient à la fin de la jauge pour la case suivante.
     */
    private static void appendLabel(TextComponent.Builder hud, String label, TextColor color) {
        int width = SpellVisuals.hudLabelWidth(label);
        int back = GAUGE_CENTER_BACK + (width - 1) / 2;
        hud.append(Component.text(SpellVisuals.hudShift(-back)));
        hud.append(Component.text(label, color).font(SpellVisuals.HUD_LABEL_FONT));
        hud.append(Component.text(SpellVisuals.hudShift(back - width)));
    }
}
