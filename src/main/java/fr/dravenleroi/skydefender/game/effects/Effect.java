package fr.dravenleroi.skydefender.game.effects;

import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.game.relics.Relics;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.entity.Display;
import org.bukkit.entity.Player;
import org.bukkit.entity.TextDisplay;
import org.bukkit.scheduler.BukkitTask;

import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Effets temporaires posés par les sorts (cible marquée, joueur gelé…).
 * Un indicateur flotte au-dessus du joueur tant qu'il porte un effet : une ligne par effet, avec sa jauge
 * de temps restant. C'est une TextDisplay (aucune boîte de collision : elle ne bloque ni les coups ni les flèches).
 */
public enum Effect {

    MARKED("Marqué", TextColor.color(255, 140, 60), true),
    FROZEN("Gelé", TextColor.color(120, 200, 255), true),
    /** Expelliarmus : ne peut plus lancer de sorts, ni frapper, tirer ou utiliser l'objet en main. */
    DISARMED("Désarmé", TextColor.color(255, 95, 70), true),
    /** Stupéfix : immobilisé, et comme désarmé. */
    STUNNED("Stupéfixé", TextColor.color(255, 70, 120), true),
    /** Protego : aucun sort hostile ni aucun coup ne l'atteint. */
    SHIELDED("Protego", TextColor.color(150, 215, 255)),
    /** Deux contrôles d'affilée : insensible aux contrôles (voir ControlImmunity). */
    IMMUNE("Immunisé", TextColor.color(255, 225, 120));

    private final String label;
    private final TextColor color;
    /** Maléfice : il fait lever un joueur assis ou allongé. */
    private final boolean negative;

    Effect(String label, TextColor color) {
        this(label, color, false);
    }

    Effect(String label, TextColor color, boolean negative) {
        this.label = label;
        this.color = color;
        this.negative = negative;
    }

    /** Effet de contrôle (bloqué par l'immunité aux contrôles). */
    public boolean isControl() {
        return this == FROZEN || this == DISARMED || this == STUNNED;
    }

    /** Désarmé ou stupéfixé : ni sort, ni coup, ni objet en main. */
    public static boolean isDisarmed(Player player) {
        return DISARMED.hasEffect(player) || STUNNED.hasEffect(player);
    }

    /** Gelé, désarmé ou stupéfixé : ne peut ni commencer ni poursuivre la prise du drapeau. */
    public static boolean isControlled(Player player) {
        for (Effect e : values())
            if (e.isControl() && e.hasEffect(player)) return true;
        return false;
    }

    private record Active(BukkitTask task, long endsAt, long totalMs) {}

    private static final Map<UUID, Map<Effect, Active>> active = new HashMap<>();
    private static final Map<UUID, TextDisplay> indicators = new HashMap<>();

    /** Hauteur de l'indicateur au-dessus de la tête (au-dessus du pseudo et des cœurs). */
    private static final double INDICATOR_OFFSET = 1.15;
    private static final int BAR_LENGTH = 10;

    // ── Gestion des effets actifs ────────────────────────────────────────────

    /** Applique l'effet au joueur pendant X ticks (relance la durée s'il l'avait déjà). */
    public void apply(Player player, int ticks) {
        // Immunisé aux contrôles : ni gel, ni désarmement, ni étourdissement
        if (isControl() && IMMUNE.hasEffect(player)) return;
        // Assis ou allongé sur un meuble, tout sort reçu fait lever
        if (negative) Furniture.unseat(player);
        UUID uuid = player.getUniqueId();
        remove(uuid);

        int duration = Math.max(1, ticks);
        BukkitTask task = Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> remove(uuid), duration);

        long totalMs = duration * 50L;
        active.computeIfAbsent(uuid, k -> new EnumMap<>(Effect.class))
                .put(this, new Active(task, System.currentTimeMillis() + totalMs, totalMs));
        if (roots()) NoJump.hold(player);
    }

    /** Gelé ou stupéfixé : cloué au sol, sans pouvoir sauter. */
    private boolean roots() {
        return this == FROZEN || this == STUNNED;
    }

    /** Retire l'effet immédiatement */
    public void remove(Player player) {
        remove(player.getUniqueId());
    }

    private void remove(UUID uuid) {
        Map<Effect, Active> effects = active.get(uuid);
        if (effects == null) return;

        Active a = effects.remove(this);
        if (a != null) a.task().cancel();

        if (a != null && roots() && !effects.containsKey(FROZEN) && !effects.containsKey(STUNNED)) {
            Player player = Bukkit.getPlayer(uuid);
            if (player != null) NoJump.release(player);
        }

        if (effects.isEmpty()) {
            active.remove(uuid);
            removeIndicator(uuid);
        }
    }

    /** Vérifie si le joueur a cet effet */
    public boolean hasEffect(Player player) {
        Map<Effect, Active> effects = active.get(player.getUniqueId());
        return effects != null && effects.containsKey(this);
    }

    /** Retire tous les effets d'un joueur */
    public static void removeAll(Player player) {
        for (Effect e : values()) e.remove(player);
    }

    /** Retourne les effets actifs d'un joueur */
    public static List<Effect> getActive(Player player) {
        Map<Effect, Active> effects = active.get(player.getUniqueId());
        return effects == null ? List.of() : List.copyOf(effects.keySet());
    }

    /** Arrêt du plugin : plus aucun effet ni indicateur. */
    public static void clearAll() {
        for (Map<Effect, Active> effects : active.values())
            effects.values().forEach(a -> a.task().cancel());
        for (Player player : Bukkit.getOnlinePlayers()) NoJump.release(player);
        active.clear();
        for (UUID uuid : new ArrayList<>(indicators.keySet())) removeIndicator(uuid);
    }

    // ── Indicateur ───────────────────────────────────────────────────────────

    private static void removeIndicator(UUID uuid) {
        TextDisplay display = indicators.remove(uuid);
        if (display != null && display.isValid()) display.remove();
    }

    private static TextDisplay spawnIndicator(Location loc) {
        return loc.getWorld().spawn(loc, TextDisplay.class, d -> {
            d.setBillboard(Display.Billboard.CENTER);
            d.setAlignment(TextDisplay.TextAlignment.CENTER);
            d.setShadowed(true);
            d.setDefaultBackground(false);
            d.setSeeThrough(false);
            d.setTeleportDuration(2);
            d.setPersistent(false);
        });
    }

    private static Component bar(long endsAt, long totalMs) {
        long remaining = Math.max(0, endsAt - System.currentTimeMillis());
        double ratio = totalMs <= 0 ? 0 : Math.min(1.0, (double) remaining / totalMs);
        int filled = (int) Math.round(ratio * BAR_LENGTH);

        // Du vert (plein) au rouge (presque fini)
        TextColor filledColor = TextColor.color((int) (255 * (1 - ratio)), (int) (255 * ratio), 0);
        return Component.text("|".repeat(filled), filledColor)
                .append(Component.text("|".repeat(BAR_LENGTH - filled), TextColor.color(40, 40, 40)));
    }

    /** Appelé toutes les 2 ticks : place l'indicateur de chaque joueur affecté et met ses jauges à jour. */
    public static void updateIndicators() {
        // Indicateurs devenus inutiles (joueur parti, mort, effets terminés ailleurs)
        for (Iterator<Map.Entry<UUID, TextDisplay>> it = indicators.entrySet().iterator(); it.hasNext(); ) {
            Map.Entry<UUID, TextDisplay> entry = it.next();
            Player player = Bukkit.getPlayer(entry.getKey());
            boolean keep = player != null && !player.isDead() && player.getGameMode() != GameMode.SPECTATOR
                    && active.containsKey(entry.getKey())
                    && entry.getValue().isValid() && entry.getValue().getWorld().equals(player.getWorld());
            if (!keep) {
                if (entry.getValue().isValid()) entry.getValue().remove();
                it.remove();
            }
        }

        for (Map.Entry<UUID, Map<Effect, Active>> entry : active.entrySet()) {
            UUID uuid = entry.getKey();
            Player player = Bukkit.getPlayer(uuid);
            if (player == null || player.isDead() || player.getGameMode() == GameMode.SPECTATOR) continue;
            // Sous la Cape d'invisibilité, rien ne flotte au-dessus de lui
            if (Relics.isCloaked(player)) {
                removeIndicator(uuid);
                continue;
            }

            Location loc = player.getLocation().add(0, player.getHeight() + INDICATOR_OFFSET, 0);
            loc.setYaw(0);
            loc.setPitch(0);

            TextDisplay display = indicators.get(uuid);
            if (display == null) {
                display = spawnIndicator(loc);
                indicators.put(uuid, display);
            } else {
                display.teleport(loc);
            }

            TextComponent.Builder text = Component.text();
            boolean first = true;
            for (Map.Entry<Effect, Active> e : entry.getValue().entrySet()) {
                if (!first) text.append(Component.newline());
                first = false;
                text.append(Component.text(e.getKey().label + " ", e.getKey().color).decorate(TextDecoration.BOLD))
                        .append(bar(e.getValue().endsAt(), e.getValue().totalMs()));
            }
            display.text(text.build());
        }
    }
}
