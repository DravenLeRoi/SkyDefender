package fr.dravenleroi.skydefender.game.ores;

import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.Display;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.plugin.Plugin;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Patronus appelé avec un Souvenir heureux (8 Cristaux de Patronus) : il tourne autour du joueur un moment,
 * absorbe une part des dégâts (jusqu'à un plafond, puis se dissipe), arrête flèches et projectiles et protège de
 * l'aura de terreur du Maître de la Mort. Il n'empêche pas l'interruption de la prise du drapeau (les dégâts
 * restants l'interrompent) et ne bloque pas les sorts. Un seul à la fois : pas de Souvenir pendant la protection.
 * L'animal est tiré au hasard pour chaque joueur, une fois par partie (modèles skydefender:patronus/...).
 * Sous la Cape d'invisibilité, la protection continue mais lui seul voit et entend son Patronus.
 */
public final class Patronus {

    private Patronus() {}

    static final String[] ANIMALS = {"stag", "otter", "cat", "hare", "wolf", "swan"};
    private static final TextColor SILVER = TextColor.color(0xDCEBFF);
    private static final Color GLOW = Color.fromRGB(0xBFD8FF);

    private static final class Active {
        final int end;
        double shield;
        ItemDisplay display;

        Active(int end, double shield) {
            this.end = end;
            this.shield = shield;
        }
    }

    private static final Map<UUID, Active> active = new HashMap<>();
    /** Animal de chaque joueur pour la partie en cours. */
    private static final Map<UUID, String> animals = new HashMap<>();
    private static int ticks;

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    static int seconds() {
        return Math.max(1, cfg().getInt("ores.patronus.seconds", 30));
    }

    public static void init(Plugin plugin) {
        Bukkit.getScheduler().runTaskTimer(plugin, Patronus::tick, 1L, 1L);
    }

    /** Le joueur est protégé par son Patronus. */
    public static boolean isActive(Player p) {
        return active.containsKey(p.getUniqueId());
    }

    /** Clic droit avec un Souvenir heureux. @return vrai si le Patronus est apparu (le Souvenir est alors consommé). */
    static boolean summon(Player p) {
        if (!SkyDefender.game().isPlaying() || p.getGameMode() != GameMode.SURVIVAL) {
            SpellHud.flash(p, Component.text("Votre Patronus ne répond qu'en pleine partie.", TextColor.color(0xFF7A6A)));
            return false;
        }
        if (isActive(p)) {
            SpellHud.flash(p, Component.text("Votre Patronus vous protège déjà.", TextColor.color(0xFF7A6A)));
            return false;
        }
        double max = Math.max(0, cfg().getDouble("ores.patronus.absorb-max", 12));
        Active a = new Active(ticks + seconds() * 20, max);
        active.put(p.getUniqueId(), a);
        String animal = animals.computeIfAbsent(p.getUniqueId(),
                id -> ANIMALS[ThreadLocalRandom.current().nextInt(ANIMALS.length)]);
        boolean hidden = Relics.isCloaked(p);

        Location at = orbit(p, 0);
        if (SkyDefender.packActive()) {
            a.display = p.getWorld().spawn(at, ItemDisplay.class, d -> {
                d.setPersistent(false);
                ItemStack it = new ItemStack(Material.PAPER);
                ItemMeta m = it.getItemMeta();
                m.setItemModel(new NamespacedKey("skydefender", "patronus/" + animal));
                it.setItemMeta(m);
                d.setItemStack(it);
                d.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.FIXED);
                d.setBrightness(new Display.Brightness(15, 15));
                d.setGlowing(true);
                d.setGlowColorOverride(GLOW);
                d.setTeleportDuration(2);
                d.setViewRange(2f);
                if (hidden) d.setVisibleByDefault(false);
            });
            if (hidden) p.showEntity(SkyDefender.inst, a.display);
        }
        World w = p.getWorld();
        if (hidden) {
            p.spawnParticle(Particle.END_ROD, p.getLocation().add(0, 1, 0), 60, 0.6, 0.9, 0.6, 0.12);
            GameSounds.play(p, "ores.patronus_summon", Sound.BLOCK_BEACON_ACTIVATE, 0.8f, 1.6f);
        } else {
            w.spawnParticle(Particle.END_ROD, p.getLocation().add(0, 1, 0), 60, 0.6, 0.9, 0.6, 0.12);
            w.spawnParticle(Particle.FLASH, p.getLocation().add(0, 1.2, 0), 1, 0, 0, 0, 0, Color.WHITE);
            GameSounds.playAll("ores.patronus_summon", Sound.BLOCK_BEACON_ACTIVATE, 0.8f, 1.6f);
        }
        SpellHud.flash(p, Component.text("Spero Patronum ! Votre Patronus vous protège " + seconds() + " s.", SILVER));
        return true;
    }

    private static Location orbit(Player p, int t) {
        double a = t * 0.09;
        Location c = p.getLocation();
        Location at = c.clone().add(Math.cos(a) * 1.7, 0.15 + Math.sin(t * 0.07) * 0.15, Math.sin(a) * 1.7);
        // l'animal court dans le sens de la rotation : direction (−sin a, cos a). L'ItemDisplay fait déjà le
        // demi-tour du modèle (tête vers −Z) : il regarde dans la direction de son lacet (si c'est à l'envers : +180°)
        double dx = -Math.sin(a), dz = Math.cos(a);
        at.setYaw((float) Math.toDegrees(Math.atan2(-dx, dz)));
        at.setPitch(0);
        return at;
    }

    private static void tick() {
        ticks++;
        if (!SkyDefender.game().isPlaying()) {
            if (!active.isEmpty() || !animals.isEmpty()) clearAll();
            return;
        }
        for (Map.Entry<UUID, Active> e : new ArrayList<>(active.entrySet())) {
            Player p = Bukkit.getPlayer(e.getKey());
            Active a = e.getValue();
            if (p == null || p.isDead() || p.getGameMode() != GameMode.SURVIVAL || ticks >= a.end) {
                dissipate(e.getKey(), p, ticks >= a.end ? "Votre Patronus s'efface." : null);
                continue;
            }
            int t = a.end - ticks;
            Location at = orbit(p, ticks);
            if (a.display != null && a.display.isValid()) a.display.teleport(at);
            boolean hidden = Relics.isCloaked(p);
            SpellFx.hide(a.display, p, hidden);
            World w = p.getWorld();
            if (ticks % 2 == 0) {
                Location trail = at.clone().add(0, 0.5, 0);
                if (hidden) p.spawnParticle(Particle.END_ROD, trail, 1, 0.15, 0.2, 0.15, 0.005);
                else w.spawnParticle(Particle.END_ROD, trail, 1, 0.15, 0.2, 0.15, 0.005);
            }
            if (ticks % 5 == 0 && !hidden) w.spawnParticle(Particle.DUST, p.getLocation().add(0, 1, 0), 3, 0.5, 0.7, 0.5, 0,
                    new Particle.DustOptions(GLOW, 0.8f));
            if (t <= 60 && ticks % 4 == 0 && a.display != null && a.display.isValid())
                a.display.setGlowing(!a.display.isGlowing());   // il clignote avant de s'effacer
        }
    }

    private static void dissipate(UUID id, Player p, String message) {
        Active a = active.remove(id);
        if (a == null) return;
        if (a.display != null && a.display.isValid()) {
            Location l = a.display.getLocation();
            l.add(0, 0.5, 0);
            if (p != null && Relics.isCloaked(p)) p.spawnParticle(Particle.END_ROD, l, 30, 0.4, 0.4, 0.4, 0.08);
            else l.getWorld().spawnParticle(Particle.END_ROD, l, 30, 0.4, 0.4, 0.4, 0.08);
            a.display.remove();
        }
        if (p != null && p.isOnline()) {
            GameSounds.play(p, "ores.patronus_fade", Sound.BLOCK_AMETHYST_BLOCK_RESONATE, 1f, 1.2f);
            if (message != null) SpellHud.flash(p, Component.text(message, SILVER));
        }
    }

    /** Le Patronus de ce joueur s'efface (il vient d'échapper à la mort). */
    static void dismiss(Player p) {
        dissipate(p.getUniqueId(), p, null);
    }

    /**
     * Dégâts subis : le Patronus en absorbe une part, jusqu'à son plafond. Tout se compte sur la vie vraiment épargnée
     * (armure, bouclier et délai d'invulnérabilité déduits) : un coup qui n'enlève rien ne l'use pas.
     */
    static void onDamage(Player p, EntityDamageEvent e) {
        Active a = active.get(p.getUniqueId());
        if (a == null) return;
        switch (e.getCause()) {
            case VOID, KILL, WORLD_BORDER, STARVATION, SUFFOCATION, DROWNING -> {
                return;
            }
            default -> {}
        }
        double pct = Math.max(0, Math.min(100, cfg().getDouble("ores.patronus.absorb-percent", 50))) / 100.0;
        double lost = e.getFinalDamage();
        double absorbed = Math.min(lost * pct, a.shield);
        if (absorbed <= 0) return;
        e.setDamage(e.getDamage() * (lost - absorbed) / lost);
        a.shield -= Math.max(0, lost - e.getFinalDamage());
        if (Relics.isCloaked(p)) p.spawnParticle(Particle.END_ROD, p.getLocation().add(0, 1, 0), 8, 0.4, 0.5, 0.4, 0.05);
        else p.getWorld().spawnParticle(Particle.END_ROD, p.getLocation().add(0, 1, 0), 8, 0.4, 0.5, 0.4, 0.05);
        if (a.shield <= 0.01) dissipate(p.getUniqueId(), p, "Votre Patronus s'est sacrifié pour vous.");
    }

    /** Fin de partie, arrêt du plugin. */
    public static void clearAll() {
        for (UUID id : new ArrayList<>(active.keySet())) dissipate(id, null, null);
        active.clear();
        animals.clear();
    }
}
