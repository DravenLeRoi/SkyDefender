package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.GlowUtils;
import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.util.Transformation;

import java.util.*;

/**
 * Aperçu de visée des sorts : marqueurs 3D et surbrillances montrés au seul lanceur, tant qu'il tient la
 * baguette avec un sort {@link Aimable} dans la case active du deck.
 *
 * Léger : une tâche toutes les 2 ticks ; chaque marqueur est une ItemDisplay réutilisée d'une mise à jour à
 * l'autre (téléportée et non recréée), retirée dès qu'elle ne sert plus. Aucune entité n'est sauvegardée.
 */
public final class SpellAim implements Listener {

    private static final long PERIOD = 2L;
    /** Le paquet de surbrillance est écrasé par le serveur quand l'état de l'entité change : on le renvoie souvent. */
    private static final int GLOW_RESEND_TICKS = 10;

    private static final Map<UUID, View> views = new HashMap<>();

    private SpellAim() {}

    public static void start() {
        Bukkit.getPluginManager().registerEvents(new SpellAim(), SkyDefender.inst);
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, SpellAim::tick, 20L, PERIOD);
    }

    /** Arrêt du plugin / fin de partie : efface tous les aperçus. */
    public static void clearAll() {
        views.values().forEach(View::clear);
        views.clear();
    }

    /** Efface l'aperçu d'un joueur (après un lancer réussi, il réapparaît à la mise à jour suivante). */
    public static void clear(Player player) {
        View v = views.remove(player.getUniqueId());
        if (v != null) v.clear();
    }

    private static void tick() {
        for (Player p : Bukkit.getOnlinePlayers()) {
            Aimable spell = activeAimable(p);
            if (spell == null) {
                clear(p);
                continue;
            }
            View v = views.computeIfAbsent(p.getUniqueId(), u -> new View(p));
            v.begin();
            try {
                spell.preview(p, v);
            } catch (RuntimeException ex) {
                SkyDefender.inst.getLogger().warning("Aperçu de " + spell.getClass().getSimpleName() + " : " + ex);
            }
            v.end();
        }
        views.keySet().removeIf(u -> Bukkit.getPlayer(u) == null);
    }

    private static Aimable activeAimable(Player p) {
        if (p.isDead() || p.getGameMode() == GameMode.SPECTATOR) return null;
        if (!CustomItems.is(p.getInventory().getItemInMainHand(), Wand.class)) return null;
        if (RadialSpellMenu.hasOpenMenu(p)) return null;
        Spell spell = SpellDeck.active(p);
        if (!(spell instanceof Aimable a)) return null;
        if (!SpellRegistry.isUnlocked(p.getUniqueId(), spell)) return null;
        return a;
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent e) {
        clear(e.getPlayer());
    }

    // ── Vue d'un joueur ──────────────────────────────────────────────────────

    /** Marqueurs et surbrillances de l'aperçu d'un joueur, recalculés à chaque mise à jour. */
    public static final class View {

        private final Player viewer;
        private final Map<String, ItemDisplay> markers = new HashMap<>();
        private final Map<String, String> markerModels = new HashMap<>();
        private final Set<String> touched = new HashSet<>();
        private final Map<UUID, Entity> glowing = new HashMap<>();
        private final Set<UUID> glowTouched = new HashSet<>();
        private final Map<UUID, Integer> glowAge = new HashMap<>();

        private View(Player viewer) {
            this.viewer = viewer;
        }

        public Player viewer() {
            return viewer;
        }

        /**
         * Place (ou déplace) le marqueur {@code key} : modèle {@code model} à {@code loc} avec la transformation
         * {@code t}. Si le modèle change (ex. vert → rouge), l'objet affiché est remplacé sans recréer l'entité.
         */
        public void marker(String key, String model, Location loc, Transformation t, Display.Billboard billboard) {
            touched.add(key);
            ItemDisplay d = markers.get(key);
            if (d != null && (!d.isValid() || d.getWorld() != loc.getWorld())) {
                SpellFx.remove(d);
                d = null;
            }
            if (d == null) {
                d = SpellFx.spawn(loc, model, t, viewer);
                d.setBillboard(billboard);
                d.setTeleportDuration((int) PERIOD);
                markers.put(key, d);
                markerModels.put(key, model);
                return;
            }
            if (!model.equals(markerModels.get(key))) {
                d.setItemStack(SpellVisuals.modelItem(model));
                markerModels.put(key, model);
            }
            Location at = loc.clone();
            at.setYaw(0);
            at.setPitch(0);
            if (d.getLocation().distanceSquared(at) > 1e-4) d.teleport(at);
            if (!d.getTransformation().equals(t)) {
                d.setInterpolationDelay(0);
                d.setInterpolationDuration((int) PERIOD);
                d.setTransformation(t);
            }
        }

        public void marker(String key, String model, Location loc, Transformation t) {
            marker(key, model, loc, t, Display.Billboard.FIXED);
        }

        /** Met l'entité en surbrillance pour le lanceur seul. */
        public void glow(Entity e) {
            UUID id = e.getUniqueId();
            glowTouched.add(id);
            int age = glowAge.getOrDefault(id, GLOW_RESEND_TICKS);
            if (!glowing.containsKey(id) || age >= GLOW_RESEND_TICKS) {
                GlowUtils.apply(e, viewer);
                age = 0;
            }
            glowing.put(id, e);
            glowAge.put(id, age + (int) PERIOD);
        }

        private void begin() {
            touched.clear();
            glowTouched.clear();
        }

        private void end() {
            markers.entrySet().removeIf(en -> {
                if (touched.contains(en.getKey())) return false;
                SpellFx.remove(en.getValue());
                markerModels.remove(en.getKey());
                return true;
            });
            glowing.entrySet().removeIf(en -> {
                if (glowTouched.contains(en.getKey())) return false;
                if (en.getValue().isValid() && viewer.isOnline()) GlowUtils.unapply(en.getValue(), viewer);
                glowAge.remove(en.getKey());
                return true;
            });
        }

        private void clear() {
            begin();
            end();
        }
    }
}
