package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.relics.Relic;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.World;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.block.Block;
import org.bukkit.block.data.BlockData;
import org.bukkit.block.data.Lightable;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.entity.BlockDisplay;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.Interaction;
import org.bukkit.entity.Player;
import org.bukkit.entity.TextDisplay;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryDragEvent;
import org.bukkit.event.player.PlayerInteractAtEntityEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.SkullMeta;
import org.bukkit.plugin.Plugin;
import org.bukkit.util.Transformation;
import org.jetbrains.annotations.NotNull;
import org.joml.Quaternionf;
import org.joml.Vector3f;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Cimetière : un attaquant y ramène un attaquant éliminé, au prix d'une part de sa vie maximale de départ ({@code
 * graveyard.health-cost}), perdue jusqu'à la fin de la partie (au plus {@code max-revives} fois chacun). L'autel est fait d'entités
 * posées par le plugin, sans toucher aux blocs de la carte. Réglages : section « graveyard » de config.yml.
 *
 * Le revenant retrouve une copie de l'inventaire et des niveaux qu'il avait en mourant (son stuff est quand même
 * tombé) : tout sauf les Reliques, uniques, et le drapeau.
 */
public final class Graveyard implements Listener {

    private static final NamespacedKey PRICE_KEY = new NamespacedKey("skydefender", "graveyard_price");
    private static final TextColor SOUL = TextColor.color(0x7FE3E8);
    /** Le joueur doit rester à cette distance de l'autel pendant le rituel. */
    private static final double RADIUS = 5;
    private static final int PERIOD = 2;

    /** Ce qu'un attaquant éliminé avait sur lui. */
    private record Belongings(ItemStack[] items, int level, float exp) {}

    /** Coffre de choix : case → éliminé. */
    private static final class View implements InventoryHolder {
        private Inventory inventory;
        private final Map<Integer, UUID> dead = new HashMap<>();

        @Override
        public @NotNull Inventory getInventory() {
            return inventory;
        }
    }

    private static final Map<UUID, Belongings> belongings = new HashMap<>();
    private static final List<Entity> altar = new ArrayList<>();
    private static Interaction trigger;

    // Rituel en cours : un seul à la fois
    private static UUID caster, target;
    private static String casterName, targetName;
    private static int ticks, total;
    private static BossBar bar;

    private static int clock;
    /** Après une interruption, l'autel se repose un peu : pas d'annonces en rafale. */
    private static final int REST_TICKS = 100;
    private static int restUntil;

    private static FileConfiguration cfg() {
        return SkyDefender.inst.getConfig();
    }

    private static boolean enabled() {
        return cfg().getBoolean("graveyard.enabled", true);
    }

    /** Le cimetière peut-il encore servir ? (actif, hors deathmatch, hors du brouillard) */
    public static boolean usable() {
        return enabled() && !Deathmatch.isActive() && Borders.isInside(SkyDefender.map().graveyard(), 0);
    }

    private static int maxRevives() {
        return Math.max(1, cfg().getInt("graveyard.max-revives", 3));
    }

    /** Part de la vie maximale de départ payée à chaque retour. */
    private static double share() {
        return Math.max(0, Math.min(1, cfg().getDouble("graveyard.health-cost", 25) / 100.0));
    }

    public static void init(Plugin plugin) {
        Bukkit.getScheduler().runTaskTimer(plugin, Graveyard::tick, PERIOD, PERIOD);
    }

    /** Nouvelle partie, fin de partie ou arrêt : plus d'autel ni de rituel, plus rien de gardé. */
    public static void reset() {
        clearRitual();
        restUntil = 0;
        belongings.clear();
        removeAltar();
    }

    // ── Inventaire des éliminés ──────────────────────────────────────────────

    /** Un attaquant est éliminé : garde une copie de ce qu'il a (Reliques et ailes déjà retirées de l'inventaire). */
    public static void remember(Player p) {
        if (!enabled() || !TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId())) return;
        ItemStack[] items = p.getInventory().getContents();
        for (int i = 0; i < items.length; i++) {
            ItemStack it = items[i];
            items[i] = it == null || Relic.isRelic(it) || Flag.isFlagItem(it) ? null : it.clone();
        }
        belongings.put(p.getUniqueId(), new Belongings(items, p.getLevel(), p.getExp()));
    }

    /** Éliminé par déconnexion : à son retour, il a encore son inventaire, qui va être vidé. */
    public static void rememberIfUnknown(Player p) {
        if (!belongings.containsKey(p.getUniqueId()) && p.getGameMode() != GameMode.SPECTATOR) remember(p);
    }

    // ── Prix ─────────────────────────────────────────────────────────────────

    /** Vie maximale retirée : recalculée d'après le nombre de retours payés (survit à une mort, à une reconnexion). */
    private static void applyPrice(Player p, Stats s) {
        AttributeInstance max = p.getAttribute(Attribute.MAX_HEALTH);
        if (max == null) return;
        double price = max.getBaseValue() * share() * s.revives;
        AttributeModifier current = max.getModifier(PRICE_KEY);
        if (current != null && Math.abs(current.getAmount() + price) < 0.001) return;
        if (current != null) max.removeModifier(PRICE_KEY);
        if (price > 0) max.addModifier(new AttributeModifier(PRICE_KEY, -price, AttributeModifier.Operation.ADD_NUMBER));
        if (!p.isDead() && p.getHealth() > max.getValue()) p.setHealth(max.getValue());
    }

    /** Lobby et début de partie : le joueur retrouve toute sa vie maximale. */
    public static void clearPrice(Player p) {
        AttributeInstance max = p.getAttribute(Attribute.MAX_HEALTH);
        if (max != null && max.getModifier(PRICE_KEY) != null) max.removeModifier(PRICE_KEY);
    }

    /** Ce joueur peut-il encore payer un retour ? Il doit lui rester de la vie maximale après. */
    private static boolean canPay(Player p, Stats s) {
        AttributeInstance max = p.getAttribute(Attribute.MAX_HEALTH);
        return s.revives < maxRevives() && max != null
                && max.getBaseValue() * (1 - share() * (s.revives + 1)) >= 1;
    }

    private static String hearts(double hp) {
        return String.format(java.util.Locale.FRANCE, hp % 2 == 0 ? "%.0f" : "%.1f", hp / 2) + " ❤";
    }

    // ── Autel ────────────────────────────────────────────────────────────────

    /** Sol de l'autel : cherché autour de la hauteur prévue, la carte ayant pu être retouchée. */
    private static Location place() {
        Location c = SkyDefender.map().graveyard();
        Block b = c.getBlock().getRelative(0, 8, 0);
        for (int i = 0; i < 24; i++, b = b.getRelative(0, -1, 0))
            if (b.getType().isSolid() && !b.getRelative(0, 1, 0).getType().isSolid()
                    && !b.getRelative(0, 2, 0).getType().isSolid())
                return b.getLocation().add(0.5, 1, 0.5);
        return c;
    }

    private static void removeAltar() {
        altar.forEach(Entity::remove);
        altar.clear();
        trigger = null;
    }

    /** L'autel disparaît quand son morceau de carte est déchargé : il est reposé quand quelqu'un s'en approche. */
    private static void keepAltar() {
        Location c = SkyDefender.map().graveyard();
        if (!c.getWorld().isChunkLoaded(c.getBlockX() >> 4, c.getBlockZ() >> 4)) return;
        if (trigger != null && trigger.isValid()) return;
        removeAltar();

        Location at = place();
        World w = at.getWorld();
        BlockData stone = Material.CHISELED_POLISHED_BLACKSTONE.createBlockData();
        BlockData fire = Material.SOUL_CAMPFIRE.createBlockData();
        if (fire instanceof Lightable l) l.setLit(true);
        altar.add(block(w, at, stone, 0f));
        altar.add(block(w, at, fire, 1f));
        altar.add(w.spawn(at.clone().add(0, 2.3, 0), TextDisplay.class, d -> {
            d.setPersistent(false);
            d.setBillboard(Display.Billboard.CENTER);
            d.text(Component.text("Autel des âmes", SOUL).decorate(TextDecoration.BOLD).append(Component.newline())
                    .append(Component.text("Clic droit", NamedTextColor.GRAY).decoration(TextDecoration.BOLD, false)));
        }));
        trigger = w.spawn(at, Interaction.class, i -> {
            i.setPersistent(false);
            i.setInteractionWidth(1.2f);
            i.setInteractionHeight(1.6f);
            i.setResponsive(true);
        });
        altar.add(trigger);
    }

    private static BlockDisplay block(World w, Location at, BlockData data, float up) {
        return w.spawn(at, BlockDisplay.class, d -> {
            d.setPersistent(false);
            d.setBlock(data);
            d.setBrightness(new Display.Brightness(15, 15));
            d.setTransformation(new Transformation(new Vector3f(-0.5f, up, -0.5f), new Quaternionf(),
                    new Vector3f(1f), new Quaternionf()));
        });
    }

    // ── Menu ─────────────────────────────────────────────────────────────────

    /** Raison pour laquelle ce joueur ne peut pas lancer de rituel, ou null. */
    private static String refusal(Player p) {
        GameManager game = SkyDefender.game();
        if (!game.isPlaying() || !enabled()) return "L'autel est endormi.";
        if (game.isOut(p) || !TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId())) return "Seuls les attaquants peuvent utiliser l'autel.";
        if (Deathmatch.isActive()) return "Trop tard : plus personne ne revient pendant le deathmatch.";
        if (!Borders.isInside(SkyDefender.map().graveyard(), 0)) return "Le brouillard a englouti le cimetière.";
        if (caster != null) return "Un rituel est déjà en cours.";
        if (clock < restUntil) return "L'autel se repose quelques secondes.";
        if (Effect.isControlled(p)) return "Impossible gelé, désarmé ou stupéfixé.";
        if (Relics.isCloaked(p)) return "Impossible sous la Cape d'invisibilité.";
        Stats s = game.stats().get(p.getUniqueId());
        if (!canPay(p, s)) return "Vous n'avez plus assez de vie à offrir.";
        return null;
    }

    /** Attaquant éliminé, connecté : peut être ramené. */
    private static boolean isDead(Player p) {
        GameManager game = SkyDefender.game();
        return p != null && p.isOnline() && !p.isDead() && game.stats().containsKey(p.getUniqueId()) && game.isOut(p)
                && TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId());
    }

    private static void open(Player p) {
        String no = refusal(p);
        if (no != null) {
            SpellHud.flash(p, Component.text(no, Msg.BAD));
            return;
        }
        List<Player> dead = TeamIds.ATTAQUANT.getOnlinePlayers().stream().filter(Graveyard::isDead).limit(54)
                .map(Player.class::cast).toList();
        if (dead.isEmpty()) {
            SpellHud.flash(p, Component.text("Aucun attaquant éliminé à ramener.", Msg.BAD));
            return;
        }

        Stats s = SkyDefender.game().stats().get(p.getUniqueId());
        AttributeInstance max = p.getAttribute(Attribute.MAX_HEALTH);
        double price = max.getBaseValue() * share();
        View view = new View();
        Inventory inv = Bukkit.createInventory(view, Math.max(9, (dead.size() + 8) / 9 * 9), Component.text("Ramener un attaquant"));
        view.inventory = inv;
        int left = maxRevives() - s.revives;
        for (int i = 0; i < dead.size(); i++) {
            ItemStack head = new ItemStack(Material.PLAYER_HEAD);
            SkullMeta meta = (SkullMeta) head.getItemMeta();
            meta.setOwningPlayer(dead.get(i));
            meta.customName(plain(dead.get(i).getName(), TeamIds.ATTAQUANT.color).decorate(TextDecoration.BOLD));
            meta.lore(List.of(
                    plain("Prix : " + hearts(price) + " de vie maximale, jusqu'à la fin", NamedTextColor.GRAY),
                    plain("Il vous restera " + hearts(max.getBaseValue() - price * (s.revives + 1)), NamedTextColor.GRAY),
                    plain("Retours possibles : " + left, NamedTextColor.GRAY),
                    Component.empty(),
                    plain("▶ Clique pour commencer le rituel", TextColor.color(255, 240, 160))));
            head.setItemMeta(meta);
            inv.setItem(i, head);
            view.dead.put(i, dead.get(i).getUniqueId());
        }
        p.openInventory(inv);
    }

    private static Component plain(String s, TextColor color) {
        return Component.text(s, color).decoration(TextDecoration.ITALIC, false);
    }

    /** Paper 26.1 n'émet que PlayerInteractAtEntityEvent pour un clic droit sur une entité (voir FurnitureListener). */
    @EventHandler(priority = EventPriority.HIGH)
    public void onUse(PlayerInteractAtEntityEvent e) {
        if (trigger == null || !e.getRightClicked().equals(trigger)) return;
        e.setCancelled(true);
        if (e.getHand() == EquipmentSlot.HAND && e.getPlayer().getGameMode() != GameMode.SPECTATOR) open(e.getPlayer());
    }

    @EventHandler
    public void onClick(InventoryClickEvent e) {
        if (!(e.getView().getTopInventory().getHolder() instanceof View view)) return;
        e.setCancelled(true);
        if (!(e.getWhoClicked() instanceof Player p) || e.getClickedInventory() != view.inventory) return;
        UUID id = view.dead.get(e.getSlot());
        if (id == null) return;
        // Au tick suivant : on ne ferme pas un coffre pendant son propre évènement de clic
        Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
            p.closeInventory();
            start(p, Bukkit.getPlayer(id));
        });
    }

    @EventHandler
    public void onDrag(InventoryDragEvent e) {
        if (e.getView().getTopInventory().getHolder() instanceof View) e.setCancelled(true);
    }

    // ── Rituel ───────────────────────────────────────────────────────────────

    private static boolean near(Player p) {
        if (trigger == null) return false;
        Location a = trigger.getLocation();
        return p.getWorld().equals(a.getWorld()) && p.getLocation().distanceSquared(a) <= RADIUS * RADIUS;
    }

    private static void start(Player p, Player dead) {
        String no = refusal(p);
        if (no == null && !isDead(dead)) no = "Ce joueur ne peut plus être ramené.";
        if (no == null && !near(p)) no = "Vous êtes trop loin de l'autel.";
        if (no != null) {
            SpellHud.flash(p, Component.text(no, Msg.BAD));
            return;
        }
        caster = p.getUniqueId();
        casterName = p.getName();
        target = dead.getUniqueId();
        targetName = dead.getName();
        ticks = 0;
        total = 20 * Math.max(1, cfg().getInt("graveyard.ritual-seconds", 10));
        bar = BossBar.bossBar(Component.text("Rituel : " + casterName + " ramène " + targetName, SOUL), 0f,
                BossBar.Color.BLUE, BossBar.Overlay.PROGRESS);
        Msg.broadcast(Msg.Tag.GAME, Component.text("Un rituel commence au cimetière : ", SOUL)
                .append(Msg.name(p)).append(Msg.text(" tente de ramener ")).append(Msg.name(dead))
                .append(Msg.text(". Un coup suffit à l'interrompre.")));
        GameSounds.playAll("game.announce", Sound.BLOCK_SOUL_SAND_BREAK, 0.8f, 0.6f);
    }

    private static void clearRitual() {
        if (bar != null)
            for (Player p : Bukkit.getOnlinePlayers()) p.hideBossBar(bar);
        bar = null;
        caster = null;
        target = null;
    }

    private static void stop(String reason) {
        clearRitual();
        restUntil = clock + REST_TICKS / PERIOD;
        Msg.broadcast(Msg.Tag.GAME, Component.text(reason + " : le rituel du cimetière est interrompu.", SOUL));
    }

    /** Des dégâts réellement subis interrompent le rituel (cœurs d'absorption compris, voir GameListener). */
    public static void onDamaged(Player p) {
        if (p.getUniqueId().equals(caster)) stop(casterName + " a été touché");
    }

    private static void tick() {
        clock++;
        if (!SkyDefender.game().isPlaying() || !enabled()) {
            if (caster != null) clearRitual();
            if (!altar.isEmpty()) removeAltar();
            return;
        }
        if (clock % 10 == 0) {
            keepAltar();
            SkyDefender.game().stats().forEach((id, s) -> {
                Player p = s.revives > 0 ? Bukkit.getPlayer(id) : null;
                if (p != null) applyPrice(p, s);
            });
        }
        if (trigger != null && trigger.isValid())
            trigger.getWorld().spawnParticle(Particle.SOUL, trigger.getLocation().add(0, 1.3, 0), 1, 0.3, 0.2, 0.3, 0.02);
        if (caster == null) return;

        Player p = Bukkit.getPlayer(caster), dead = Bukkit.getPlayer(target);
        Stats s = SkyDefender.game().stats().get(caster);
        if (p == null || p.isDead() || p.getGameMode() != GameMode.SURVIVAL || SkyDefender.game().isOut(p)) {
            stop(casterName + " n'est plus là");
        } else if (!near(p)) {
            stop(casterName + " s'est éloigné");
        } else if (Effect.isControlled(p)) {
            stop(casterName + " est maîtrisé par un sort");
        } else if (Relics.isCloaked(p)) {
            stop(casterName + " a mis la Cape d'invisibilité");
        } else if (!isDead(dead)) {
            stop(targetName + " n'est plus là");
        } else if (Deathmatch.isActive()) {
            stop("Le deathmatch commence");
        } else if (!Borders.isInside(SkyDefender.map().graveyard(), 0)) {
            stop("Le brouillard recouvre le cimetière");
        } else {
            ticks += PERIOD;
            bar.progress(Math.min(1f, ticks / (float) total));
            for (Player ps : Bukkit.getOnlinePlayers()) ps.showBossBar(bar);
            Location a = trigger.getLocation();
            double angle = ticks * 0.15;
            for (int i = 0; i < 3; i++) {
                double at = angle + i * Math.PI * 2 / 3;
                a.getWorld().spawnParticle(Particle.SOUL_FIRE_FLAME,
                        a.clone().add(Math.cos(at) * 2, 0.2 + 2.0 * ticks / total, Math.sin(at) * 2), 1, 0, 0, 0, 0);
            }
            if (ticks % 20 == 0) a.getWorld().playSound(a, Sound.BLOCK_BEACON_AMBIENT, 1.2f, 0.6f + ticks / (float) total);
            if (ticks >= total) finish(p, s, dead);
        }
    }

    private static void finish(Player p, Stats s, Player dead) {
        Location at = trigger.getLocation();
        clearRitual();
        if (!canPay(p, s)) return;
        s.revives++;
        applyPrice(p, s);
        bringBack(dead, at, p);

        AttributeInstance max = p.getAttribute(Attribute.MAX_HEALTH);
        double left = max.getBaseValue() * (1 - share() * s.revives);
        Msg.send(p, Msg.Tag.GAME, Msg.text("Votre vie maximale est maintenant de ").append(Msg.hl(hearts(left)))
                .append(Msg.text(", jusqu'à la fin de la partie.")));
        Msg.announceAll(Msg.Tag.GAME, Component.text(dead.getName() + " revient d'entre les morts !", SOUL)
                .decorate(TextDecoration.BOLD), Msg.text("Ramené au cimetière par ").append(Msg.name(p)).append(Msg.text(".")));
        GameSounds.playAll("ores.philosopher_revive", Sound.ITEM_TOTEM_USE, 0.8f, 0.8f);
        at.getWorld().spawnParticle(Particle.SOUL, at.clone().add(0, 1, 0), 60, 0.8, 1, 0.8, 0.08);
        at.getWorld().strikeLightningEffect(at);
    }

    /**
     * Commande /sd revive : l'attaquant revient autrement qu'au cimetière. Un rituel qui le visait s'arrête, et la copie de
     * son équipement est oubliée (ses affaires sont restées là où il est mort).
     */
    public static void forget(Player dead) {
        if (dead.getUniqueId().equals(target)) stop(targetName + " est déjà revenu");
        belongings.remove(dead.getUniqueId());
    }

    private static void bringBack(Player dead, Location at, Player by) {
        Stats ds = SkyDefender.game().stats().get(dead.getUniqueId());
        ds.lives = 1;
        ds.lastHitBy = null;
        ds.offlineSince = 0;

        dead.closeInventory();
        if (dead.getGameMode() == GameMode.SPECTATOR) dead.setSpectatorTarget(null);
        Effect.removeAll(dead);
        dead.clearActivePotionEffects();
        dead.setGameMode(GameMode.SURVIVAL);
        dead.teleport(by.getLocation());   // à côté de l'autel, là où le rituel a été tenu : un endroit sûr
        dead.setFallDistance(0);
        dead.setFireTicks(0);
        dead.setInvulnerable(false);
        dead.setFoodLevel(20);
        dead.setSaturation(5);

        dead.getInventory().clear();   // boussole du spectateur
        Belongings b = belongings.remove(dead.getUniqueId());
        if (b != null) {
            dead.getInventory().setContents(b.items());
            dead.setLevel(b.level());
            dead.setExp(b.exp());
        }
        applyPrice(dead, ds);   // ce qu'il avait lui-même payé reste perdu
        AttributeInstance max = dead.getAttribute(Attribute.MAX_HEALTH);
        dead.setHealth(max.getValue());
        int protection = Math.max(0, cfg().getInt("respawn-protection", 3));
        ds.protectedUntil = System.currentTimeMillis() + protection * 1000L;
        Msg.send(dead, Msg.Tag.GAME, Msg.name(by).append(Msg.text(" vous a ramené à la vie, avec tout votre équipement."))
                .append(protection > 0 ? Msg.muted(" Protégé " + protection + " s, jusqu'à votre première attaque.") : Component.empty()));
    }
}
