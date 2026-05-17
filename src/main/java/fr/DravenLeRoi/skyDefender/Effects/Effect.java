package fr.DravenLeRoi.skyDefender.Effects;

import fr.DravenLeRoi.skyDefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.scheduler.BukkitTask;

import java.util.*;

public enum Effect {

    SLOW(player -> {
        player.setWalkSpeed(0.1f);
    }, player -> {
        player.setWalkSpeed(0.2f); // vitesse par défaut
    }),

    WEAKNESS(player -> {
        player.addPotionEffect(new org.bukkit.potion.PotionEffect(
                org.bukkit.potion.PotionEffectType.WEAKNESS, Integer.MAX_VALUE, 1, false, false));
    }, player -> {
        player.removePotionEffect(org.bukkit.potion.PotionEffectType.WEAKNESS);
    }),

    BLINDNESS(player -> {
        player.addPotionEffect(new org.bukkit.potion.PotionEffect(
                org.bukkit.potion.PotionEffectType.BLINDNESS, Integer.MAX_VALUE, 0, false, false));
    }, player -> {
        player.removePotionEffect(org.bukkit.potion.PotionEffectType.BLINDNESS);
    }),

    FROZEN(player -> {
        player.setWalkSpeed(0f);
        player.addPotionEffect(new org.bukkit.potion.PotionEffect(
                org.bukkit.potion.PotionEffectType.SLOWNESS, Integer.MAX_VALUE, 10, false, false));
    }, player -> {
        player.setWalkSpeed(0.2f);
        player.removePotionEffect(org.bukkit.potion.PotionEffectType.SLOWNESS);
    });

    // ── Fonctions apply / remove ─────────────────────────────────────────────

    private final java.util.function.Consumer<Player> onApply;
    private final java.util.function.Consumer<Player> onRemove;

    private static final Map<UUID, Map<Effect, org.bukkit.entity.ArmorStand>> indicators = new HashMap<>();
    private static final Map<UUID, Map<Effect, Long>> totalTimes = new HashMap<>();
    private static final Map<UUID, Map<Effect, Long>> endTimes = new HashMap<>();

    Effect(java.util.function.Consumer<Player> onApply, java.util.function.Consumer<Player> onRemove) {
        this.onApply  = onApply;
        this.onRemove = onRemove;
    }

    // ── Gestion des effets actifs ────────────────────────────────────────────

    private static final Map<UUID, Map<Effect, BukkitTask>> active = new HashMap<>();

    /** Applique l'effet au joueur pendant X ticks */
    public void apply(Player player, int ticks) {
        UUID uuid = player.getUniqueId();

        // Annule l'effet en cours si déjà actif
        remove(player);

        // Applique l'effet
        onApply.accept(player);

        // Programme la suppression
        BukkitTask task = Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            remove(player);
        }, ticks);


        active.computeIfAbsent(uuid, k -> new HashMap<>()).put(this, task);

        long totalMs = ticks * 50L;
        totalTimes.computeIfAbsent(uuid, k -> new HashMap<>()).put(this, totalMs);
        endTimes.computeIfAbsent(uuid, k -> new HashMap<>()).put(this, System.currentTimeMillis() + totalMs);

        spawnIndicator(player); // ✅ Crée l'indicateur
    }

    /** Retire l'effet immédiatement */
    public void remove(Player player) {
        UUID uuid = player.getUniqueId();
        Map<Effect, BukkitTask> playerEffects = active.getOrDefault(uuid, new HashMap<>());

        if (playerEffects.containsKey(this)) {
            playerEffects.get(this).cancel();
            playerEffects.remove(this);
        }



        endTimes.getOrDefault(uuid, new HashMap<>()).remove(this);
        onRemove.accept(player);
        spawnIndicator(player); // ✅ Met à jour les indicateurs
    }

    /** Vérifie si le joueur a cet effet */
    public boolean hasEffect(Player player) {
        return active.getOrDefault(player.getUniqueId(), new HashMap<>()).containsKey(this);
    }

    /** Retire tous les effets d'un joueur */
    public static void removeAll(Player player) {
        Arrays.stream(values()).forEach(e -> e.remove(player));
    }

    /** Retourne les effets actifs d'un joueur */
    public static List<Effect> getActive(Player player) {
        return active.getOrDefault(player.getUniqueId(), new HashMap<>())
                .keySet().stream().toList();
    }

    // ── Fonctions Indicator ─────────────────────────────────────────────

    private void spawnIndicator(Player player) {
        UUID uuid = player.getUniqueId();
        Map<Effect, BukkitTask> playerEffects = active.getOrDefault(uuid, new HashMap<>());

        // Supprime les anciens indicateurs
        removeIndicators(player);

        if (playerEffects.isEmpty()) return;

        // Crée un ArmorStand par effet actif
        Map<Effect, org.bukkit.entity.ArmorStand> stands = new HashMap<>();
        int offset = 0;

        for (Map.Entry<Effect, BukkitTask> entry : playerEffects.entrySet()) {
            Effect effect = entry.getKey();
            Location loc = player.getLocation().add(0, 2.2 + (offset * 0.3), 0);

            org.bukkit.entity.ArmorStand stand = (org.bukkit.entity.ArmorStand)
                    player.getWorld().spawnEntity(loc, org.bukkit.entity.EntityType.ARMOR_STAND);

            stand.setInvisible(true);
            stand.setGravity(false);
            stand.setInvulnerable(true);
            stand.setCustomNameVisible(true);
            stand.customName(Component.text(" "));
            stand.setSmall(true);
            stand.setPersistent(false);
            stand.setMarker(false);

            stands.put(effect, stand);
            offset++;
        }

        indicators.put(uuid, stands);
    }

    private void removeIndicators(Player player) {
        UUID uuid = player.getUniqueId();
        if (!indicators.containsKey(uuid)) return;
        indicators.get(uuid).values().forEach(org.bukkit.entity.ArmorStand::remove);
        indicators.remove(uuid);
    }

    private static Component buildBar(long endsAt, long totalMs) {
        int BAR_LENGTH = 10;
        long remaining = Math.max(0, endsAt - System.currentTimeMillis());
        double ratio = (double) remaining / totalMs;
        int filled = (int) Math.round(ratio * BAR_LENGTH);

        // ✅ Une seule couleur pour toute la barre selon le ratio
        int r = (int) (255 * (1 - ratio));
        int g = (int) (255 * ratio);
        TextColor filledColor = TextColor.color(r, g, 0);

        Component bar = Component.empty();

        for (int i = 0; i < BAR_LENGTH; i++) {
            bar = bar.append(Component.text("|").color(
                    i < filled ? filledColor : TextColor.color(40, 40, 40)
            ));
        }

        return bar;
    }

    public static void updateIndicators() {
        for (Map.Entry<UUID, Map<Effect, BukkitTask>> entry : active.entrySet()) {
            UUID uuid = entry.getKey();
            Player player = Bukkit.getPlayer(uuid);
            if (player == null) continue;

            Map<Effect, org.bukkit.entity.ArmorStand> stands = indicators.getOrDefault(uuid, new HashMap<>());
            int offset = 0;

            for (Map.Entry<Effect, BukkitTask> effectEntry : entry.getValue().entrySet()) {
                Effect effect = effectEntry.getKey();

                // Calcule le temps restant
                long endsAt = endTimes.getOrDefault(uuid, new HashMap<>()).getOrDefault(effect, 0L);

                // Met à jour le nom
                if (stands.containsKey(effect))
                {
                    org.bukkit.entity.ArmorStand stand = stands.get(effect);

                    // Suit le joueur
                    Location loc = player.getLocation().add(0, 1.2 + (offset * 0.3), 0);
                    stand.teleport(loc);

                    // Dans updateIndicators
                    long totalMs = totalTimes.getOrDefault(uuid, new HashMap<>()).getOrDefault(effect, 1L);


                    Component name = Component.empty()
                            .append(Component.text(effect.name() + " ")
                                    .color(TextColor.color(102, 0, 62)).decorate(TextDecoration.BOLD))
                            .append(buildBar(endsAt, totalMs));

                    stand.customName(name);


                }

                offset++;
            }
        }
    }
}
