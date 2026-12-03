package fr.dravenleroi.sdtest;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.ServerTickManager;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.java.JavaPlugin;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Commandes de la partie pour le spectateur du serveur de test : pause, ralenti, accéléré, depuis son inventaire.
 *
 * <p>Ce plugin n'existe que sur le serveur de test des joueurs simulés (tools/bots) ; il n'est jamais déployé en ligne.
 * La vitesse est celle des ticks du serveur : le minuteur de SkyDefender, la bordure et le drapeau comptent en ticks,
 * ils suivent donc. Les joueurs simulés, eux, lisent la ligne « vitesse=… pause=… » écrite dans la console et calent
 * leurs gestes et leurs décisions dessus (voir tools/bots/src/temps.js).</p>
 */
public final class SkyDefenderTest extends JavaPlugin implements Listener {

    /** Vitesses proposées, de la plus lente à la plus rapide (1 = normale). */
    private static final double[] SPEEDS = {0.25, 0.5, 1, 2, 3, 4};
    /** Cases de l'inventaire du spectateur (rangée du haut ; la boussole de SkyDefender est en 4 et 22). */
    private static final int SLOT_SLOWER = 10, SLOT_PAUSE = 11, SLOT_NORMAL = 12, SLOT_FASTER = 13;

    private NamespacedKey key;
    /** Pseudos des humains autorises (operateurs.txt, ecrit par le lanceur) ; vide = tout operateur. */
    private final Set<String> humans = new HashSet<>();
    private int speed = 2;            // indice dans SPEEDS
    private boolean paused = false;
    private long lastMeasure = System.nanoTime();
    private double announced = 1;     // dernière vitesse annoncée aux joueurs simulés
    private int skip = 5;             // mesures à ignorer (démarrage du serveur, changement de vitesse)

    @Override
    public void onEnable() {
        key = new NamespacedKey(this, "action");
        // Les joueurs simules cliquent dans leur inventaire pour fabriquer : seuls les humains listes ont les boutons
        Path list = getDataFolder().toPath().resolve("operateurs.txt");
        try {
            if (Files.exists(list)) for (String line : Files.readAllLines(list)) if (!line.isBlank()) humans.add(line.trim().toLowerCase(Locale.ROOT));
        } catch (IOException ex) {
            getLogger().warning("operateurs.txt illisible : " + ex.getMessage());
        }
        Bukkit.getPluginManager().registerEvents(this, this);
        // Toutes les 20 ticks : boutons du spectateur, et vitesse réellement tenue par le serveur
        Bukkit.getScheduler().runTaskTimer(this, this::everySecond, 20L, 20L);
        announce(1);
    }

    @Override
    public void onDisable() {
        ServerTickManager ticks = Bukkit.getServerTickManager();
        ticks.setFrozen(false);
        ticks.setTickRate(20f);
    }

    // ── Vitesse ──────────────────────────────────────────────────────────────

    private void apply() {
        ServerTickManager ticks = Bukkit.getServerTickManager();
        // En pause : monde figé, et 1 tick par seconde (le minimum) pour que le minuteur de la partie n'avance presque plus
        ticks.setFrozen(paused);
        ticks.setTickRate(paused ? 1f : (float) (20 * SPEEDS[speed]));
        lastMeasure = System.nanoTime();
        skip = 3;
        announce(SPEEDS[speed]);
        Component bar = paused
                ? Component.text("⏸ Partie en pause", NamedTextColor.RED)
                : Component.text("▶ Vitesse x" + label(SPEEDS[speed]), speed == 2 ? NamedTextColor.GREEN : NamedTextColor.GOLD);
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (!allowed(p)) continue;
            p.sendActionBar(bar);
            give(p);
        }
    }

    /** Ligne lue par le lanceur des joueurs simulés (tools/bots/src/main.js). */
    private void announce(double factor) {
        announced = factor;
        getLogger().info("vitesse=" + String.format(Locale.ROOT, "%.2f", factor) + " pause=" + paused);
    }

    private void everySecond() {
        long now = System.nanoTime();
        double seconds = (now - lastMeasure) / 1e9;
        lastMeasure = now;
        for (Player p : Bukkit.getOnlinePlayers()) if (allowed(p)) give(p);
        if (skip > 0) { skip--; return; }
        if (paused || seconds <= 0) return;
        // Si le serveur ne tient pas la vitesse demandée, les joueurs simulés suivent la vitesse réelle
        double real = Math.min(SPEEDS[speed], 1 / seconds);
        if (Math.abs(real - announced) / announced > 0.12) announce(real);
    }

    private static String label(double factor) {
        return factor == Math.rint(factor) ? String.valueOf((int) factor) : String.valueOf(factor);
    }

    private boolean allowed(Player p) {
        return p.isOp() && (humans.isEmpty() || humans.contains(p.getName().toLowerCase(Locale.ROOT)));
    }

    // ── Boutons ──────────────────────────────────────────────────────────────

    private ItemStack button(Material material, String action, String name, NamedTextColor color, String help) {
        ItemStack it = new ItemStack(material);
        ItemMeta meta = it.getItemMeta();
        meta.customName(Component.text(name, color).decoration(TextDecoration.ITALIC, false).decorate(TextDecoration.BOLD));
        meta.lore(List.of(
                Component.text(help, NamedTextColor.GRAY).decoration(TextDecoration.ITALIC, false),
                Component.text(paused ? "En pause" : "Vitesse actuelle : x" + label(SPEEDS[speed]), NamedTextColor.DARK_GRAY)
                        .decoration(TextDecoration.ITALIC, false)));
        meta.getPersistentDataContainer().set(key, PersistentDataType.STRING, action);
        it.setItemMeta(meta);
        return it;
    }

    /** Pose les boutons dans l'inventaire d'un opérateur spectateur. */
    private void give(Player p) {
        if (p.getGameMode() != GameMode.SPECTATOR) return;
        set(p, SLOT_SLOWER, button(Material.SLIME_BALL, "slower", "Ralentir", NamedTextColor.AQUA, "▶ Clique pour ralentir la partie"));
        set(p, SLOT_PAUSE, paused
                ? button(Material.LIME_DYE, "pause", "Reprendre", NamedTextColor.GREEN, "▶ Clique pour reprendre la partie")
                : button(Material.RED_DYE, "pause", "Pause", NamedTextColor.RED, "▶ Clique pour mettre la partie en pause"));
        set(p, SLOT_NORMAL, button(Material.CLOCK, "normal", "Vitesse normale", NamedTextColor.WHITE, "▶ Clique pour revenir à x1"));
        set(p, SLOT_FASTER, button(Material.SUGAR, "faster", "Accélérer", NamedTextColor.GOLD, "▶ Clique pour accélérer la partie"));
    }

    private static void set(Player p, int slot, ItemStack it) {
        if (!it.equals(p.getInventory().getItem(slot))) p.getInventory().setItem(slot, it);
    }

    private String action(ItemStack it) {
        if (it == null || !it.hasItemMeta()) return null;
        return it.getItemMeta().getPersistentDataContainer().get(key, PersistentDataType.STRING);
    }

    private void run(String action) {
        switch (action) {
            case "pause" -> paused = !paused;
            case "slower" -> { paused = false; speed = Math.max(0, speed - 1); }
            case "faster" -> { paused = false; speed = Math.min(SPEEDS.length - 1, speed + 1); }
            case "normal" -> { paused = false; speed = 2; }
            default -> { return; }
        }
        apply();
    }

    /** Clic d'un spectateur dans son inventaire (l'évènement arrive déjà annulé par le serveur). */
    @EventHandler(priority = EventPriority.LOWEST)
    public void onClick(InventoryClickEvent e) {
        if (!(e.getWhoClicked() instanceof Player p) || !allowed(p)) return;
        String action = action(e.getCurrentItem());
        if (action == null) return;
        e.setCancelled(true);
        run(action);
    }

    /** Clic droit avec un bouton en main (hors mode spectateur). */
    @EventHandler
    public void onUse(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_AIR && e.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        if (!allowed(e.getPlayer())) return;
        String action = action(e.getItem());
        if (action == null) return;
        e.setCancelled(true);
        run(action);
    }

    // ── /sdtest pause | reprendre | vitesse <x> ───────────────────────────────

    @Override
    public boolean onCommand(CommandSender sender, Command command, String label, String[] args) {
        if (args.length == 1 && args[0].equalsIgnoreCase("pause")) { paused = true; apply(); return true; }
        if (args.length == 1 && args[0].equalsIgnoreCase("reprendre")) { paused = false; apply(); return true; }
        if (args.length == 2 && args[0].equalsIgnoreCase("vitesse")) {
            try {
                double wanted = Double.parseDouble(args[1].replace(',', '.'));
                for (int i = 0; i < SPEEDS.length; i++) {
                    if (Math.abs(SPEEDS[i] - wanted) < 0.01) { speed = i; paused = false; apply(); return true; }
                }
            } catch (NumberFormatException ignored) { }
            sender.sendMessage("Vitesses possibles : 0.25, 0.5, 1, 2, 3, 4");
            return true;
        }
        return false;
    }
}
