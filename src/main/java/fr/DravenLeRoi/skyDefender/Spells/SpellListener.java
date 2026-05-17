package fr.DravenLeRoi.skyDefender.Spells;

import fr.DravenLeRoi.skyDefender.Items.CustomItems;
import fr.DravenLeRoi.skyDefender.Items.Wand;
import fr.DravenLeRoi.skyDefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.title.Title;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.player.PlayerAnimationEvent;
import org.bukkit.event.player.PlayerAnimationType;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.scheduler.BukkitTask;

import java.time.Duration;
import java.util.*;

public class SpellListener implements Listener {

    private final Map<UUID, List<Spell.Click>> buffer    = new HashMap<>();
    private final Map<UUID, BukkitTask>        timers    = new HashMap<>();
    private final Map<UUID, BukkitTask>        pending   = new HashMap<>();
    private final Map<UUID, Spell.Click>       lastClick = new HashMap<>();
    private final Map<UUID, Long>              lastTime  = new HashMap<>();
    private final Map<UUID, Map<String, Long>> cooldowns = new HashMap<>();
    private final Map<UUID, Long> lastLeftClick = new HashMap<>();

    private final Set<UUID> openingBook = new HashSet<>();

    private static final long DOUBLE_CLICK_MS    = 300;
    private static final int  MAX_LENGTH         = 3;
    private static final int  CAST_TIMEOUT_TICKS = 20;
    private static final long LEFT_CLICK_DELAY_MS = 100; // ignore si < 100ms

    // ── Events ───────────────────────────────────────────────────────────────


    @EventHandler(priority = EventPriority.HIGHEST)
    public void onDrop(PlayerDropItemEvent e) {
        Player p = e.getPlayer();

        if (!CustomItems.is(e.getItemDrop().getItemStack(), Wand.class)) return;
        e.setCancelled(true);
        openingBook.add(p.getUniqueId());
        SpellBook.open(p);
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst,
                () -> openingBook.remove(p.getUniqueId()), 2L);
    }

    @EventHandler
    public void onInventoryClick(InventoryClickEvent e) {
        if (!e.getView().title().equals(
                Component.text("✨ Livre des Sorts").color(TextColor.color(255, 215, 0)))) return;
        e.setCancelled(true);
    }

    @EventHandler
    public void onLeftClick(PlayerAnimationEvent e) {
        if (e.getAnimationType() != PlayerAnimationType.ARM_SWING) return;
        if (!CustomItems.is(e.getPlayer().getInventory().getItemInMainHand(), Wand.class)) return;
        if (openingBook.contains(e.getPlayer().getUniqueId())) return;
        Player p = e.getPlayer();

        UUID uuid = p.getUniqueId();
        long now = System.currentTimeMillis();

        // Ignore si le dernier clic gauche était il y a moins de 100ms
        if (now - lastLeftClick.getOrDefault(uuid, 0L) < LEFT_CLICK_DELAY_MS) return;
        lastLeftClick.put(uuid, now);

        handleClick(p, p.isSneaking() ? Spell.Click.SHIFT_LEFT : Spell.Click.LEFT);
    }

    @EventHandler
    public void onRightClick(PlayerInteractEvent e) {
        Action a = e.getAction();
        if (a != Action.RIGHT_CLICK_AIR && a != Action.RIGHT_CLICK_BLOCK) return;
        if (e.getHand() != org.bukkit.inventory.EquipmentSlot.HAND) return; // 👈 ignore la main secondaire
        if (!CustomItems.is(e.getPlayer().getInventory().getItemInMainHand(), Wand.class)) return;
        Player p = e.getPlayer();
        handleClick(p, p.isSneaking() ? Spell.Click.SHIFT_RIGHT : Spell.Click.RIGHT);
    }

    // ── Handle ───────────────────────────────────────────────────────────────

    private void handleClick(Player player, Spell.Click click) {
        UUID uuid = player.getUniqueId();
        long now  = System.currentTimeMillis();

        // Shift clics — instantanés, pas de double clic possible
        if (click == Spell.Click.SHIFT_LEFT || click == Spell.Click.SHIFT_RIGHT) {
            cancelPending(uuid);
            commitToBuffer(uuid, click);
            List<Spell.Click> seq = buffer.get(uuid);
            showSequenceTitle(player, seq);
            if (checkAndCast(player, seq)) return;
            resetTimer(player, CAST_TIMEOUT_TICKS);
            return;
        }

        // Double clic détecté
        if (lastClick.get(uuid) == click && now - lastTime.getOrDefault(uuid, 0L) < DOUBLE_CLICK_MS
                && pending.containsKey(uuid)) {
            cancelPending(uuid);
            lastClick.remove(uuid);
            lastTime.remove(uuid);

            Spell.Click doubled = click == Spell.Click.LEFT ? Spell.Click.DOUBLE_LEFT : Spell.Click.DOUBLE_RIGHT;
            commitToBuffer(uuid, doubled);

            List<Spell.Click> seq = buffer.get(uuid);
            showSequenceTitle(player, seq);
            if (checkAndCast(player, seq)) return;
            resetTimer(player, CAST_TIMEOUT_TICKS);
            return;
        }

        // Simple clic — attend pour confirmer
        lastClick.put(uuid, click);
        lastTime.put(uuid, now);

        // Preview immédiat
        List<Spell.Click> preview = new ArrayList<>(buffer.getOrDefault(uuid, new ArrayList<>()));
        preview.add(click);
        showSequenceTitle(player, preview);

        BukkitTask task = Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            pending.remove(uuid);
            commitToBuffer(uuid, click);
            List<Spell.Click> seq = buffer.get(uuid);
            showSequenceTitle(player, seq);
            if (checkAndCast(player, seq)) return;
            resetTimer(player, CAST_TIMEOUT_TICKS);
        }, DOUBLE_CLICK_MS / 50);

        pending.put(uuid, task);
    }

    // ── Helpers ───────────────────────────────────────────────────────────────

    private void commitToBuffer(UUID uuid, Spell.Click click) {
        List<Spell.Click> seq = buffer.computeIfAbsent(uuid, k -> new ArrayList<>());
        seq.add(click);
        if (seq.size() > MAX_LENGTH) seq.remove(0);
    }

    private void cancelPending(UUID uuid) {
        if (pending.containsKey(uuid)) {
            pending.get(uuid).cancel();
            pending.remove(uuid);
        }
    }

    // ── Cast ─────────────────────────────────────────────────────────────────

    private boolean checkAndCast(Player player, List<Spell.Click> seq) {
        for (int start = 0; start < seq.size(); start++) {
            List<Spell.Click> sub = seq.subList(start, seq.size());
            Optional<Spell> spell = SpellRegistry.find(sub);
            if (spell.isPresent()) {
                if (isOnCooldown(player, spell.get())) {
                    notifyCooldown(player, spell.get());
                    clearPlayer(player);
                    return true;
                }
                if (!spell.get().cast(player)) {
                    clearPlayer(player);
                    player.sendActionBar(Component.text(spell.get().getName())
                            .color(TextColor.color(207, 252, 255))
                            .append(Component.text(" n'a pas fonctionné")
                                    .color(TextColor.color(88, 0, 0))));
                    return true;
                }
                applyCooldown(player, spell.get());
                clearPlayer(player);
                player.sendActionBar(Component.text("Sort: ").color(TextColor.color(200, 255, 198))
                        .append(Component.text(spell.get().getName())
                                .color(TextColor.color(207, 252, 255))));
                return true;
            }
        }
        return false;
    }

    // ── Title ─────────────────────────────────────────────────────────────────

    private void showSequenceTitle(Player player, List<Spell.Click> sequence) {
        int targetLength = MAX_LENGTH;

        List<Component> parts = new ArrayList<>();
        for (int i = 0; i < targetLength; i++) {
            if (i < sequence.size()) {
                Spell.Click click = sequence.get(i);
                parts.add(Component.text(clickLabel(click))
                        .color(clickColor(click))
                        .decoration(TextDecoration.BOLD,
                                click == Spell.Click.SHIFT_LEFT  ||
                                        click == Spell.Click.SHIFT_RIGHT ||
                                        click == Spell.Click.DOUBLE_LEFT ||
                                        click == Spell.Click.DOUBLE_RIGHT));
            } else {
                parts.add(Component.text("?").color(TextColor.color(150, 150, 150)));
            }
        }

        Component separator = Component.text(" - ").color(TextColor.color(255, 215, 0));
        Component text = parts.stream()
                .reduce((a, b) -> a.append(separator).append(b))
                .orElse(Component.empty());

        player.showTitle(Title.title(
                Component.empty(),
                text,
                Title.Times.times(Duration.ofMillis(0), Duration.ofMillis(800), Duration.ofMillis(200))
        ));
    }

    private static String clickLabel(Spell.Click click) {
        return switch (click) {
            case LEFT         -> "L";
            case RIGHT        -> "R";
            case SHIFT_LEFT   -> "⇧L";
            case SHIFT_RIGHT  -> "⇧R";
            case DOUBLE_LEFT  -> "LL";
            case DOUBLE_RIGHT -> "RR";
        };
    }

    private static TextColor clickColor(Spell.Click click) {
        return switch (click) {
            case LEFT         -> TextColor.color(100, 180, 255);
            case RIGHT        -> TextColor.color(255, 100, 100);
            case SHIFT_LEFT   -> TextColor.color(50,  120, 255);
            case SHIFT_RIGHT  -> TextColor.color(255,  50,  50);
            case DOUBLE_LEFT  -> TextColor.color(150, 220, 255);
            case DOUBLE_RIGHT -> TextColor.color(255, 150, 150);
        };
    }

    // ── Timer / Clear ─────────────────────────────────────────────────────────

    private void resetTimer(Player player, int ticks) {
        UUID uuid = player.getUniqueId();
        if (timers.containsKey(uuid)) timers.get(uuid).cancel();
        timers.put(uuid, Bukkit.getScheduler().runTaskLater(SkyDefender.inst,
                () -> clearPlayer(player), ticks));
    }

    private void clearPlayer(Player player) {
        UUID uuid = player.getUniqueId();
        buffer.remove(uuid);
        cancelPending(uuid);
        if (timers.containsKey(uuid)) {
            timers.get(uuid).cancel();
            timers.remove(uuid);
        }
        player.clearTitle();
    }

    // ── Cooldown ──────────────────────────────────────────────────────────────

    private boolean isOnCooldown(Player player, Spell spell) {
        Map<String, Long> cd = cooldowns.getOrDefault(player.getUniqueId(), new HashMap<>());
        if (!cd.containsKey(spell.getName())) return false;
        return System.currentTimeMillis() < cd.get(spell.getName());
    }

    private void applyCooldown(Player player, Spell spell) {
        cooldowns.computeIfAbsent(player.getUniqueId(), k -> new HashMap<>())
                .put(spell.getName(), System.currentTimeMillis() + spell.getCooldownTicks() * 50L);
    }

    private void notifyCooldown(Player player, Spell spell) {
        long remaining = cooldowns.get(player.getUniqueId()).get(spell.getName()) - System.currentTimeMillis();
        player.sendActionBar(Component.text(spell.getName() + " en cooldown — ")
                .color(TextColor.color(255, 80, 80))
                .append(Component.text(String.format("%.1fs", remaining / 1000.0))
                        .color(TextColor.color(255, 150, 150))));
    }
}