package fr.dravenleroi.skydefender.game.ores;

import fr.dravenleroi.skydefender.game.Borders;
import fr.dravenleroi.skydefender.game.CampFire;
import fr.dravenleroi.skydefender.game.Deathmatch;
import fr.dravenleroi.skydefender.game.DefenderReturn;
import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.game.WaitCamera;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.spells.AvadaKedavra;
import fr.dravenleroi.skydefender.game.spells.system.RadialSpellMenu;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.Tag;
import org.bukkit.attribute.Attribute;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.EnderPearl;
import org.bukkit.entity.Player;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;
import org.bukkit.plugin.Plugin;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.util.Vector;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Pierre philosophale (3 Éclats de pierre philosophale) : une seconde vie. Si son porteur meurt une fois le PvP
 * actif, la mort est annulée, la pierre se consume et il retrouve une part de sa vie. Un défenseur revient aussitôt à
 * son point de réapparition (voir DefenderReturn). Un attaquant attend quelques secondes, sans rien voir, puis revient
 * à un endroit au hasard de la carte : en surface, dans la bordure du moment, jamais sur l'île. Sans effet pendant le
 * deathmatch (sauf réglage ores.philosopher.deathmatch).
 */
public final class PhilosopherStone {

    private PhilosopherStone() {}

    private static final TextColor RED = TextColor.color(0xFF5A4E);

    /** Essais pour trouver un point de retour ; distances gardées avec le brouillard et les coffres des structures. */
    private static final int TRIES = 24;
    private static final double BORDER_MARGIN = 8, CHEST_DISTANCE = 16;

    /** Attaquant en train de revenir. */
    private static final class Revival {
        final Location death;
        final int end;
        ArmorStand camera;
        /** Point de retour trouvé pendant l'attente, null tant qu'il n'y en a pas. */
        Location spot;

        Revival(Location death, int end) {
            this.death = death;
            this.end = end;
            this.camera = WaitCamera.spawn(WaitCamera.above(death));
        }
    }

    private static final Map<UUID, Revival> reviving = new HashMap<>();
    /** Partis pendant leur retour, puis éliminés en leur absence. */
    private static final Set<UUID> diedAway = new HashSet<>();
    private static int ticks;

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    public static void init(Plugin plugin) {
        Bukkit.getScheduler().runTaskTimer(plugin, PhilosopherStone::tick, 1L, 1L);
    }

    /** Attaquant en train de revenir (spectateur attaché à sa caméra). */
    public static boolean isReviving(Player p) {
        return reviving.containsKey(p.getUniqueId());
    }

    /** Où se tient ce joueur pendant son retour, ou null s'il ne revient pas. */
    public static Location camera(Player p) {
        Revival r = reviving.get(p.getUniqueId());
        return r == null ? null : r.camera.getLocation();
    }

    /** Où est mort ce joueur en train de revenir (ses Reliques y tombent s'il quitte), ou null. */
    public static Location deathPlace(Player p) {
        Revival r = reviving.get(p.getUniqueId());
        return r == null ? null : r.death.clone();
    }

    /** Vrai s'il est parti pendant son retour et a été éliminé en son absence : il a encore son inventaire sur lui. */
    public static boolean diedAway(Player p) {
        return diedAway.remove(p.getUniqueId());
    }

    static void onDeath(PlayerDeathEvent e) {
        if (!SkyDefender.game().isPlaying() || !SkyDefender.game().isPvp()) return;
        if (Deathmatch.isActive() && !cfg().getBoolean("ores.philosopher.deathmatch", false)) return;
        Player p = e.getPlayer();
        Stats st = SkyDefender.game().stats().get(p.getUniqueId());
        if (st == null || st.lives <= 0) return;
        if (!consume(p)) return;

        e.setCancelled(true);
        e.deathMessage(null);
        // Cette mort ne compte pour personne, et son auteur n'est pas crédité de la suivante
        st.lastHitBy = null;
        p.setKiller(null);

        // La vie d'abord : à 0, le serveur jette au sol ce qui est tenu au curseur et refuse toute téléportation
        Location death = p.getLocation();
        AvadaKedavra.clearCurse(p);
        restoreHealth(p);
        GamePlayerInteracts.keepHeld(p);
        p.closeInventory();
        cleanse(p);

        Msg.broadcast(Msg.Tag.GAME, Component.text("Une Pierre philosophale s'est consumée : quelqu'un échappe à la mort…", RED));
        GameSounds.playAll("ores.philosopher_revive", Sound.ITEM_TOTEM_USE, 0.6f, 0.8f);

        if (TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId())) {
            DefenderReturn.arrive(p);
            welcome(p);
            // Le coup mortel n'est pas fini : son recul et le feu de l'arme arrivent après cet évènement
            Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
                if (p.isOnline()) calm(p);
            });
            return;
        }

        Msg.send(p, Msg.Tag.GAME, Component.text("La Pierre philosophale se consume dans votre main… vous allez revenir.", RED));
        Revival r = new Revival(death, ticks + 20 * Math.max(1, cfg().getInt("ores.philosopher.delay", 4)));
        reviving.put(p.getUniqueId(), r);
        p.setGameMode(GameMode.SPECTATOR);
        p.teleport(r.camera.getLocation());
        blind(p);
        WaitCamera.hold(p, r.camera);
        search(p.getUniqueId(), r, chests(), TRIES);
    }

    /** Vie rendue par la pierre, en part de la vie maximale. */
    private static void restoreHealth(Player p) {
        double max = p.getAttribute(Attribute.MAX_HEALTH).getValue();
        double frac = Math.max(5, Math.min(100, cfg().getDouble("ores.philosopher.health", 50))) / 100.0;
        p.setHealth(Math.max(1, Math.min(max, max * frac)));
    }

    /** Ce qu'une vraie mort aurait effacé : effets, sorts et téléportations en cours, véhicule, feu, chute… */
    private static void cleanse(Player p) {
        p.leaveVehicle();
        Effect.removeAll(p);
        p.clearActivePotionEffects();
        Patronus.dismiss(p);
        RadialSpellMenu.close(p);
        SpellAim.clear(p);
        CampFire.cancel(p);
        // Une perle de l'Ender encore en vol le ramènerait là où elle tombe
        for (EnderPearl pearl : new ArrayList<>(p.getEnderPearls())) pearl.remove();
        calm(p);
    }

    private static void calm(Player p) {
        p.setVelocity(new Vector());
        p.setFireTicks(0);
        p.setFreezeTicks(0);
        p.setFallDistance(0);
        p.setRemainingAir(p.getMaximumAir());
    }

    private static void blind(Player p) {
        p.addPotionEffect(new PotionEffect(PotionEffectType.BLINDNESS, 20 * 600, 0, false, false, false));
    }

    // ── Point de retour d'un attaquant ───────────────────────────────────────

    private static List<Location> chests() {
        return SkyDefender.map().lootChests().stream().map(c -> c.location()).toList();
    }

    /** Tire un endroit au hasard de la carte, sans bloquer le serveur : le morceau de carte est chargé à part. */
    private static void search(UUID id, Revival r, List<Location> chests, int tries) {
        Location c = SkyDefender.map().center();
        double max = Borders.getRadius(), map = SkyDefender.map().mapRadius();
        if (map > 0) max = Math.min(max, map);
        double angle = Math.random() * 2 * Math.PI, dist = Math.sqrt(Math.random()) * Math.max(0, max - BORDER_MARGIN);
        int x = (int) Math.floor(c.getX() + Math.cos(angle) * dist), z = (int) Math.floor(c.getZ() + Math.sin(angle) * dist);
        c.getWorld().getChunkAtAsync(x >> 4, z >> 4).thenAccept(chunk -> {
            if (reviving.get(id) != r) return;   // revenu, éliminé ou partie finie entre-temps
            Location l = Borders.ground(new Location(c.getWorld(), x + 0.5, 0, z + 0.5));
            if (l != null && suits(l, chests)) r.spot = l;
            else if (tries > 1) search(id, r, chests, tries - 1);
        });
    }

    /** Ni au sommet d'un arbre, ni à côté d'un coffre : il réveillerait aussitôt ses gardiens. */
    private static boolean suits(Location l, List<Location> chests) {
        if (Tag.LEAVES.isTagged(l.getBlock().getRelative(0, -1, 0).getType())) return false;
        for (Location chest : chests)
            if (chest.distanceSquared(l) < CHEST_DISTANCE * CHEST_DISTANCE) return false;
        return true;
    }

    /** Point de retour au moment d'arriver : la bordure a pu avancer et le terrain changer. Jamais l'île. */
    private static Location arrival(Revival r) {
        Location l = r.spot == null ? null : Borders.ground(r.spot);
        if (l == null) l = Borders.safeGround(r.spot != null ? r.spot : r.death);
        l.setYaw((float) (Math.random() * 360));
        return l;
    }

    // ── Cycle ────────────────────────────────────────────────────────────────

    /**
     * Un participant revient en cours de partie : s'il était parti pendant son retour, celui-ci reprend. Faux si
     * aucune pierre n'attend ce joueur.
     */
    public static boolean resume(Player p) {
        Revival r = reviving.get(p.getUniqueId());
        if (r == null) return false;
        blind(p);
        if (r.spot == null) search(p.getUniqueId(), r, chests(), TRIES);
        return true;   // la tâche le rattache à sa caméra
    }

    private static boolean consume(Player p) {
        PlayerInventory inv = p.getInventory();
        for (int i = 0; i < inv.getSize(); i++) {
            ItemStack it = inv.getItem(i);
            if (OreItem.of(it) == OreItem.PHILOSOPHER_STONE) {
                it.setAmount(it.getAmount() - 1);
                inv.setItem(i, it.getAmount() <= 0 ? null : it);
                return true;
            }
        }
        ItemStack cursor = p.getItemOnCursor();
        if (OreItem.of(cursor) == OreItem.PHILOSOPHER_STONE) {
            cursor.setAmount(cursor.getAmount() - 1);
            p.setItemOnCursor(cursor.getAmount() <= 0 ? null : cursor);
            return true;
        }
        return false;
    }

    private static void tick() {
        ticks++;
        boolean playing = SkyDefender.game().isPlaying();
        if (!playing) diedAway.clear();
        for (Map.Entry<UUID, Revival> e : new ArrayList<>(reviving.entrySet())) {
            Player p = Bukkit.getPlayer(e.getKey());
            Revival r = e.getValue();
            Stats st = SkyDefender.game().stats().get(e.getKey());
            // Fin de partie, ou éliminé pendant son absence : la pierre ne le ramène plus
            if (!playing || st == null || st.lives <= 0) {
                reviving.remove(e.getKey());
                WaitCamera.release(p, r.camera);
                if (p != null) p.removePotionEffect(PotionEffectType.BLINDNESS);
                else if (playing && st != null) diedAway.add(e.getKey());
                continue;
            }
            if (p == null) continue;   // déconnecté : son retour l'attend (voir resume)
            if (!r.camera.isValid()) r.camera = WaitCamera.spawn(r.camera.getLocation());   // morceau de carte déchargé
            if (ticks % 2 == 0) {
                Location c = r.death.clone().add(0, 1, 0);
                c.getWorld().spawnParticle(Particle.FLAME, c, 2, 0.5, 0.7, 0.5, 0.01);
                c.getWorld().spawnParticle(Particle.DUST, c, 3, 0.6, 0.8, 0.6, 0,
                        new Particle.DustOptions(org.bukkit.Color.fromRGB(0xE0484A), 1.2f));
            }
            if (ticks >= r.end) finish(p, r);
            else WaitCamera.hold(p, r.camera);
        }
    }

    private static void finish(Player p, Revival r) {
        reviving.remove(p.getUniqueId());
        WaitCamera.release(p, r.camera);
        p.setGameMode(GameMode.SURVIVAL);
        p.removePotionEffect(PotionEffectType.BLINDNESS);
        p.teleport(arrival(r));
        calm(p);
        restoreHealth(p);
        welcome(p);
    }

    private static void welcome(Player p) {
        Location c = p.getLocation().add(0, 1, 0);
        c.getWorld().spawnParticle(Particle.FLAME, c, 40, 0.6, 0.8, 0.6, 0.05);
        c.getWorld().spawnParticle(Particle.TOTEM_OF_UNDYING, c, 40, 0.6, 0.8, 0.6, 0.3);
        GameSounds.play(p, "ores.philosopher_revive", Sound.ITEM_TOTEM_USE, 1f, 1f);
        Msg.send(p, Msg.Tag.GAME, Component.text("La pierre a fait son œuvre : vous revenez à la vie.", RED));
    }

    /** Arrêt du plugin : les joueurs en attente sont rendus à eux-mêmes (le lobby les reprend au redémarrage). */
    public static void shutdown() {
        for (Map.Entry<UUID, Revival> e : new ArrayList<>(reviving.entrySet())) {
            Player p = Bukkit.getPlayer(e.getKey());
            WaitCamera.release(p, e.getValue().camera);
            if (p == null) continue;
            p.setGameMode(GameMode.SURVIVAL);
            p.removePotionEffect(PotionEffectType.BLINDNESS);
        }
        reviving.clear();
        diedAway.clear();
    }
}
