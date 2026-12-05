package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.end.EndGame;
import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.bossbar.BossBar;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.*;
import org.bukkit.block.Banner;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.BlockState;
import org.bukkit.block.TileState;
import org.bukkit.block.data.BlockData;
import org.bukkit.block.data.Directional;
import org.bukkit.block.data.Rotatable;
import org.bukkit.block.banner.Pattern;
import org.bukkit.block.banner.PatternType;
import org.bukkit.damage.DamageSource;
import org.bukkit.damage.DamageType;
import org.bukkit.entity.Interaction;
import org.bukkit.entity.Item;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.BannerMeta;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.scheduler.BukkitTask;
import org.bukkit.util.BoundingBox;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

public class Flag {

    private static final NamespacedKey FLAG_KEY =
            new NamespacedKey(SkyDefender.inst, "sky_flag_item");

    private static final TextColor ERROR = TextColor.color(255, 100, 100);
    private static final TextColor OK = TextColor.color(0, 255, 191);

    private static Location location;
    /** État du bloc du drapeau (sens, bannière au sol ou murale), pour le reposer s'il disparaît. */
    private static BlockData blockData;
    /**
     * Drapeau 3D planté (pack actif) : le modèle {@code skydefender:flag} est porté par une ItemDisplay et le bloc
     * du drapeau devient une barrière invisible (collision et clic). Sans pack, la bannière vanilla reste posée.
     */
    private static ItemDisplay model;

    /** Vrai si le drapeau est planté en 3D (le pack est actif) plutôt qu'en bannière vanilla. */
    private static boolean planted3d() {
        return SkyDefender.packActive();
    }

    /** Le bloc porte bien le drapeau : bannière, ou barrière du drapeau 3D. */
    private static boolean isFlagBlock(Block block) {
        Material type = block.getType();
        return planted3d() ? type == Material.BARRIER : Tag.BANNERS.isTagged(type);
    }

    public static Location getLocation() {
        return location;
    }

    /** Pose la bannière du drapeau à l'endroit donné et lance ses effets. */
    public static void place(Location loc) {
        remove();
        location = loc.getBlock().getLocation();

        BlockData data = Material.LIGHT_BLUE_BANNER.createBlockData();
        if (data instanceof Rotatable rotatable)
            rotatable.setRotation(BlockFace.NORTH_WEST);
        blockData = data;

        putBanner();
        startFlagEffects();
    }

    /** (Re)pose le bloc du drapeau tel qu'il doit être, sans déclencher la physique des blocs voisins. */
    private static void putBanner() {
        Block block = location.getBlock();
        if (planted3d()) {
            block.setType(Material.BARRIER, false);
            putModel();
            return;
        }
        block.setBlockData(blockData, false);

        BlockState state = block.getState();
        if (state instanceof Banner banner && createFlagItem().getItemMeta() instanceof BannerMeta bannerMeta) {
            banner.setPatterns(bannerMeta.getPatterns());
            banner.update(true, false);
        }
    }

    /** (Re)plante le modèle 3D sur le bloc du drapeau, tourné comme la bannière posée. */
    private static void putModel() {
        Location at = location.clone().add(0.5, 0.5, 0.5);
        at.setYaw(yaw(blockData));
        at.setPitch(0f);
        if (model != null && model.isValid()) {
            if (model.getLocation().distanceSquared(at) > 0.01 || model.getYaw() != at.getYaw()) model.teleport(at);
            return;
        }
        removeModel();
        model = at.getWorld().spawn(at, ItemDisplay.class, d -> {
            d.setItemStack(createFlagItem());
            d.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.NONE);
            d.setPersistent(false);
            d.setViewRange(2f);
            d.setVisibleByDefault(false);   // montré joueur par joueur
        });
        refreshSight();
    }

    private static void removeModel() {
        if (model != null) model.remove();
        model = null;
    }

    /** Sens de la bannière posée (au sol : rotation ; murale : face) en yaw de l'ItemDisplay. */
    private static float yaw(BlockData data) {
        BlockFace face = data instanceof Rotatable r ? r.getRotation()
                : data instanceof Directional d ? d.getFacing() : BlockFace.SOUTH;
        return (float) Math.toDegrees(Math.atan2(-face.getModX(), face.getModZ()));
    }

    /** Retire le drapeau de la carte (fin de partie, arrêt). */
    public static void remove() {
        stopFlagEffects();
        setRevealed(false);
        removeModel();
        blind.clear();
        if (location == null) return;

        Block block = location.getBlock();
        if (Tag.BANNERS.isTagged(block.getType()) || block.getType() == Material.BARRIER)
            block.setType(Material.AIR);

        location = null;
        blockData = null;
        clearCapture();
    }

    // ── Qui le voit ──────────────────────────────────────────────────────────

    /** La tâche du drapeau (toutes les 2 ticks) vérifie qui le voit une fois par seconde. */
    private static final int SIGHT_PERIOD = 10;
    /** Attaquants éliminés qu'on peut encore ramener : ni le drapeau ni ses effets ne leur sont montrés. */
    private static final Set<UUID> blind = new HashSet<>();
    /** Passages de la tâche avant la prochaine vérification. */
    private static int sightIn;

    /**
     * Montre ou cache le drapeau à chacun (voir {@link GameManager#mayReturn}). À rappeler dès que quelqu'un perd ou
     * retrouve le droit de le voir ; refait de toute façon chaque seconde : ce droit change aussi sans évènement (brouillard
     * sur le cimetière), et un joueur reconnecté repart de zéro.
     */
    public static void refreshSight() {
        sightIn = SIGHT_PERIOD;
        if (location == null) return;

        World w = location.getWorld();
        boolean loaded = w.isChunkLoaded(location.getBlockX() >> 4, location.getBlockZ() >> 4);
        for (Player p : Bukkit.getOnlinePlayers()) {
            boolean hide = SkyDefender.game().mayReturn(p);
            boolean changed = hide ? blind.add(p.getUniqueId()) : blind.remove(p.getUniqueId());

            if (model != null && model.isValid()) {
                if (hide) p.hideEntity(SkyDefender.inst, model);
                else p.showEntity(SkyDefender.inst, model);
            }

            // Son bloc aussi : la bannière sans le pack, la barrière du modèle 3D avec
            if (!loaded || !p.getWorld().equals(w)) continue;
            if (hide) p.sendBlockChange(location, Material.AIR.createBlockData());
            else if (changed) {
                p.sendBlockChange(location, location.getBlock().getBlockData());
                if (location.getBlock().getState() instanceof TileState state) p.sendBlockUpdate(location, state);
            }
        }
    }

    /** Les joueurs de ce monde à qui montrer les effets du drapeau. */
    private static List<Player> seers(World w) {
        return w.getPlayers().stream().filter(p -> !blind.contains(p.getUniqueId())).toList();
    }

    // ── Drapeau révélé (deathmatch) ──────────────────────────────────────────

    private static final org.bukkit.Color REVEAL_COLOR = org.bukkit.Color.fromRGB(102, 204, 255);

    private static boolean revealed = false;
    /** Contour lumineux visible à travers les murs, posé sur la bannière. */
    private static org.bukkit.entity.BlockDisplay revealGlow;

    /** Deathmatch : le drapeau est en surbrillance pour tous, avec un faisceau visible de loin. */
    public static void setRevealed(boolean on) {
        revealed = on;
        if (!on && revealGlow != null) {
            revealGlow.remove();
            revealGlow = null;
        }
    }

    /** Garde le contour sur le drapeau (il peut encore bouger avant le PvP) et dessine le faisceau. */
    private static int revealTicks = 0;

    private static void tickReveal(World w) {
        if (!revealed) return;
        boolean beam = revealTicks++ % 5 == 0;   // tâche toutes les 2 ticks : faisceau toutes les 0,5 s
        Location at = location.clone().add(0.5, 0, 0.5);
        if (revealGlow == null || !revealGlow.isValid()) {
            revealGlow = w.spawn(at, org.bukkit.entity.BlockDisplay.class, d -> {
                d.setBlock(Material.LIGHT_BLUE_STAINED_GLASS.createBlockData());
                d.setTransformation(new org.bukkit.util.Transformation(
                        new org.joml.Vector3f(-0.3f, 0f, -0.3f), new org.joml.Quaternionf(),
                        new org.joml.Vector3f(0.6f, 1.9f, 0.6f), new org.joml.Quaternionf()));
                d.setGlowing(true);
                d.setGlowColorOverride(REVEAL_COLOR);
                d.setBrightness(new org.bukkit.entity.Display.Brightness(15, 15));
                d.setViewRange(16f);
                d.setPersistent(false);
            });
        } else if (revealGlow.getLocation().distanceSquared(at) > 0.01) {
            revealGlow.teleport(at);
        }

        if (!beam) return;
        // Faisceau vertical, affiché même de très loin
        for (double y = 2; y < 40; y += 1.5)
            w.spawnParticle(Particle.END_ROD, at.clone().add(0, y, 0), 1, 0.05, 0.2, 0.05, 0, null, true);
    }

    // ── Prise du drapeau ─────────────────────────────────────────────────────

    /** L'attaquant doit rester à moins de cette distance du drapeau pendant toute la prise. */
    private static final double CAPTURE_RADIUS = 4;
    private static final TextColor CAPTURE = TextColor.color(255, 90, 60);

    private static UUID capturer;
    private static int captureTicks;
    /** Durée de la prise en cours, en secondes : fixée au départ, le début du deathmatch ne l'abrège pas. */
    private static int captureTotal;
    private static BossBar captureBar;

    /** Hauteur maximale du drapeau posé par un défenseur (flag.max-y de config.yml). */
    private static int maxY() {
        return SkyDefender.inst.getConfig().getInt("flag.max-y", 257);
    }

    /** Durée d'une prise commencée maintenant : raccourcie en deathmatch. */
    private static int currentCaptureSeconds() {
        return Deathmatch.isActive() ? deathmatchCaptureSeconds() : captureSeconds();
    }

    /** Durée de la prise en deathmatch (flag.deathmatch-capture-seconds), jamais plus longue que la normale. */
    public static int deathmatchCaptureSeconds() {
        return Math.min(captureSeconds(),
                Math.max(1, SkyDefender.inst.getConfig().getInt("flag.deathmatch-capture-seconds", 5)));
    }

    /** Durée de la prise avant le deathmatch, en secondes (flag.capture-seconds de config.yml). */
    public static int captureSeconds() {
        return Math.max(1, SkyDefender.inst.getConfig().getInt("flag.capture-seconds", 12));
    }

    /**
     * Un attaquant commence à prendre le drapeau : il doit tenir {@link #currentCaptureSeconds()} secondes près de lui
     * sans être blessé (hors dégâts du décor et du deathmatch). Tout le monde voit la barre de progression.
     */
    private static void startCapture(Player p) {
        if (capturer != null) {
            if (!capturer.equals(p.getUniqueId()))
                SpellHud.flash(p, Component.text("Un autre attaquant prend déjà le drapeau : arrêtez-le ou il gagne seul !").color(ERROR));
            return;
        }

        // Ni un hôte en créatif, qu'aucun coup n'interromprait, ni un joueur disparu par Apparition
        if (p.getGameMode() != GameMode.SURVIVAL || p.isInvulnerable()) return;

        if (p.getLocation().distanceSquared(location.clone().add(0.5, 0.5, 0.5)) > CAPTURE_RADIUS * CAPTURE_RADIUS) {
            SpellHud.flash(p, Component.text("Approchez-vous du drapeau").color(ERROR));
            return;
        }

        if (Relics.attackBlocked(p)) {
            SpellHud.flash(p, Component.text(Relics.isCloaked(p)
                    ? "Impossible de prendre le drapeau sous la Cape d'invisibilité"
                    : "Vous venez de retirer la Cape d'invisibilité : attendez un instant").color(ERROR));
            return;
        }

        if (Effect.isControlled(p)) {
            SpellHud.flash(p, Component.text("Impossible de prendre le drapeau gelé, désarmé ou stupéfixé").color(ERROR));
            return;
        }

        capturer = p.getUniqueId();
        captureTicks = 0;
        captureTotal = currentCaptureSeconds();
        captureBar = BossBar.bossBar(Component.text(p.getName() + " prend le drapeau !").color(CAPTURE)
                .decorate(TextDecoration.BOLD), 0f, BossBar.Color.RED, BossBar.Overlay.PROGRESS);

        Msg.broadcast(Msg.Tag.FLAG, Msg.name(p).decorate(TextDecoration.BOLD)
                .append(Component.text(" prend le drapeau ! ", CAPTURE).decoration(TextDecoration.BOLD, false))
                .append(Msg.text("Il reste ").decoration(TextDecoration.BOLD, false))
                .append(Msg.hl(captureTotal + " s").decoration(TextDecoration.BOLD, false))
                .append(Msg.text(" pour le blesser ou le repousser.").decoration(TextDecoration.BOLD, false)));
        GameSounds.playAll("game.flag_taken", Sound.ENTITY_ENDER_DRAGON_GROWL, 1f, 1f);
        SpellHud.flash(p, Component.text("Restez près du drapeau " + captureTotal + " s sans être touché !").color(OK));
    }

    /**
     * Dégâts du décor (lave, feu, cactus, magma…) : ils blessent mais n'interrompent pas la prise, sinon il suffirait
     * d'en entourer le drapeau pour le rendre imprenable. On compare le type de dégâts et non la cause : un sort qui
     * blesse sans source (Avada Kedavra) reste un vrai coup.
     */
    private static final Set<DamageType> SCENERY = Set.of(DamageType.LAVA, DamageType.IN_FIRE, DamageType.ON_FIRE,
            DamageType.HOT_FLOOR, DamageType.CAMPFIRE, DamageType.CACTUS, DamageType.SWEET_BERRY_BUSH, DamageType.STALAGMITE);

    /** Vrai si ce joueur est en train de prendre le drapeau. */
    public static boolean isCapturing(Player p) {
        return capturer != null && capturer.equals(p.getUniqueId());
    }

    private static boolean isScenery(DamageSource source) {
        return SCENERY.contains(source.getDamageType()) && source.getCausingEntity() == null;
    }

    /** Coup reçu par un joueur, même paré au bouclier : s'il prenait le drapeau, la prise est interrompue (sauf dégâts du décor). */
    public static void onDamaged(Player p, DamageSource source) {
        if (isCapturing(p) && !isScenery(source))
            stopCapture(p.getName() + " a été touché : la prise du drapeau est interrompue.");
    }

    /**
     * À appeler juste avant un coup : si le décor (lave, feu…) vient de blesser ce preneur, le délai d'invulnérabilité
     * qui suit avalerait les petits coups, et la prise continuerait.
     */
    public static void wake(Player p) {
        if (!isCapturing(p)) return;
        EntityDamageEvent last = p.getLastDamageCause();
        if (last != null && isScenery(last.getDamageSource())) p.setNoDamageTicks(0);
    }

    private static void stopCapture(String reason) {
        clearCapture();
        Msg.broadcast(Msg.Tag.FLAG, reason);
        GameSounds.playAll("game.flag_placed", Sound.BLOCK_ANVIL_LAND, 0.6f, 1.2f);
    }

    private static void clearCapture() {
        if (captureBar != null)
            for (Player ps : Bukkit.getOnlinePlayers()) ps.hideBossBar(captureBar);
        captureBar = null;
        capturer = null;
        captureTicks = 0;
    }

    /** Avance la prise en cours (appelé toutes les 2 ticks par la tâche du drapeau). */
    private static void tickCapture() {
        if (capturer == null || location == null) return;

        Player p = Bukkit.getPlayer(capturer);
        if (p == null || p.isDead() || p.getGameMode() != GameMode.SURVIVAL || !SkyDefender.game().isPlaying()) {
            stopCapture("La prise du drapeau est interrompue.");
            return;
        }

        // Apparition : une seconde caché de tous et intouchable
        if (p.isInvulnerable()) {
            stopCapture(p.getName() + " a disparu : la prise du drapeau est interrompue.");
            return;
        }

        if (Relics.isCloaked(p)) {
            stopCapture(p.getName() + " a mis la Cape d'invisibilité : la prise du drapeau est interrompue.");
            return;
        }

        if (Effect.isControlled(p)) {
            stopCapture(p.getName() + " est maîtrisé par un sort : la prise du drapeau est interrompue.");
            return;
        }

        Location center = location.clone().add(0.5, 0.5, 0.5);
        if (!p.getWorld().equals(center.getWorld())
                || p.getLocation().distanceSquared(center) > CAPTURE_RADIUS * CAPTURE_RADIUS) {
            stopCapture(p.getName() + " s'est éloigné : la prise du drapeau est interrompue.");
            return;
        }

        if (captureTicks % 10 == 0) drawCaptureLimit(center);   // dès le début, puis toutes les 0,5 s

        captureTicks += 2;
        int total = captureTotal * 20;
        float progress = Math.min(1f, captureTicks / (float) total);
        captureBar.progress(progress);
        for (Player ps : Bukkit.getOnlinePlayers()) ps.showBossBar(captureBar);

        // Filet de lumière entre l'attaquant et le drapeau, battement chaque seconde
        List<Player> seers = seers(center.getWorld());
        Location chest = p.getLocation().add(0, 1.1, 0);
        center.getWorld().spawnParticle(Particle.DUST, seers, null, chest.getX(), chest.getY(), chest.getZ(), 4, 0.3, 0.5, 0.3, 0,
                new Particle.DustOptions(org.bukkit.Color.fromRGB(255, 90, 60), 1.2f));
        if (captureTicks % 20 == 0) {
            int left = Math.max(0, (total - captureTicks) / 20);
            SpellHud.flash(p, Component.text("Prise du drapeau : " + left + " s").color(OK));
            for (Player ps : seers) ps.playSound(center, Sound.BLOCK_NOTE_BLOCK_BASS, 1.5f, 0.6f + progress);
        }

        if (captureTicks >= total) {
            clearCapture();
            EndGame.winner(p);
        }
    }

    /** Flammes dessinées sur le cercle de la zone de prise. */
    private static final int LIMIT_POINTS = 48;

    /**
     * Cercle de feu au sol pendant la prise : la limite que le preneur ne doit pas franchir. La distance se compte en
     * 3D depuis le centre du drapeau : le cercle suit le relief et se resserre là où le sol monte ou descend.
     */
    private static void drawCaptureLimit(Location center) {
        World w = center.getWorld();
        List<Player> seers = seers(w);
        for (int i = 0; i < LIMIT_POINTS; i++) {
            double a = 2 * Math.PI * i / LIMIT_POINTS;
            double cos = Math.cos(a), sin = Math.sin(a);
            double y = groundY(center.clone().add(cos * CAPTURE_RADIUS, 0, sin * CAPTURE_RADIUS));
            double dy = y - center.getY();
            double r = Math.sqrt(Math.max(0, CAPTURE_RADIUS * CAPTURE_RADIUS - dy * dy));
            w.spawnParticle(Particle.FLAME, seers, null,
                    center.getX() + cos * r, y + 0.15, center.getZ() + sin * r,
                    1, 0, 0, 0, 0, null, true);
        }
    }

    /** Hauteur du sol sous ce point, près du niveau du drapeau ; ce niveau s'il n'y en a pas (vide, mur). */
    private static double groundY(Location at) {
        int base = location.getBlockY();
        for (int y = base + 1; y >= base - 3; y--) {
            Block b = at.getWorld().getBlockAt(at.getBlockX(), y, at.getBlockZ());
            if (!b.isPassable() && b.getRelative(BlockFace.UP).isPassable()) return b.getBoundingBox().getMaxY();
        }
        return base;
    }

    // ── Protections ──────────────────────────────────────────────────────────

    public static void protectFlag(List<Block> blocks) {
        if (location != null) blocks.removeIf(Flag::isFlagOrSupport);
    }

    /**
     * Vrai pour le bloc du drapeau et ses six voisins : leurs mises à jour physiques sont annulées, pour que la
     * bannière ne tombe jamais quand son support disparaît (bloc cassé sur le côté d'une bannière murale,
     * feuilles qui pourrissent, sable qui tombe, explosion voisine…).
     */
    public static boolean isFlagOrNeighbour(Block b) {
        Location f = location;
        if (f == null || !b.getWorld().equals(f.getWorld())) return false;
        int d = Math.abs(b.getX() - f.getBlockX()) + Math.abs(b.getY() - f.getBlockY()) + Math.abs(b.getZ() - f.getBlockZ());
        return d <= 1;
    }

    /** Bloc qui porte le drapeau : celui du mur s'il y est accroché, sinon celui du dessous. */
    private static Block support() {
        Block b = location.getBlock();
        return blockData instanceof Directional d ? b.getRelative(d.getFacing().getOppositeFace()) : b.getRelative(BlockFace.DOWN);
    }

    /** Vrai pour le bloc du drapeau et celui qui le porte, qui ne se détruisent pas. */
    public static boolean isFlagOrSupport(Block b) {
        return location != null && (isSameBlock(b.getLocation(), location) || b.equals(support()));
    }

    /** Vrai si un piston qui déplace ces blocs (ou les casse) emporterait le drapeau ou son support. */
    public static boolean isMovedBy(List<Block> moved, BlockFace direction) {
        if (location == null) return false;
        for (Block b : moved)
            if (isFlagOrSupport(b) || isSameBlock(b.getRelative(direction).getLocation(), location)) return true;
        return false;
    }

    /**
     * Filet de sécurité : si le bloc du drapeau n'est plus une bannière (cas non prévu), on le repose.
     * Sans drapeau, les attaquants ne pourraient plus gagner.
     */
    private static void heal() {
        if (location == null || blockData == null) return;
        Block block = location.getBlock();
        if (isFlagBlock(block)) {
            if (planted3d()) putModel();   // le modèle disparaît quand son morceau de carte est déchargé
            return;
        }

        putBanner();

        // La bannière tombée a pu laisser un objet au sol : ce n'est pas un vrai drapeau, on le retire
        for (Item item : location.getWorld().getEntitiesByClass(Item.class)) {
            if (item.getLocation().distanceSquared(location) > 9) continue;
            ItemStack stack = item.getItemStack();
            if (Tag.ITEMS_BANNERS.isTagged(stack.getType()) && !isFlagItem(stack)) item.remove();
        }
    }

    // ── Évènements ───────────────────────────────────────────────────────────

    /** Appelé quand un joueur casse la bannière du drapeau */
    public static void onBreak(BlockBreakEvent e) {
        Block block = e.getBlock();

        if (!isFlagOrSupport(block)) return;

        e.setCancelled(true); // le vrai drapeau reste en place, et son support aussi
        if (isSameBlock(block.getLocation(), location)) onHit(e.getPlayer());
    }

    /**
     * Clic gauche sur le drapeau 3D (une barrière ne se casse pas en survie : pas de BlockBreakEvent). Le mode
     * créatif est laissé à {@link #onBreak}, qui reçoit aussi ce clic.
     *
     * @return vrai si ce bloc est bien le drapeau 3D
     */
    public static boolean onLeftClick(Player p, Block block) {
        if (location == null || block == null || !planted3d() || p.getGameMode() == GameMode.CREATIVE) return false;
        if (!isSameBlock(block.getLocation(), location)) return false;
        onHit(p);
        return true;
    }

    /** Un joueur frappe le drapeau : prise (attaquant) ou reprise en main pour le déplacer (défenseur). */
    private static void onHit(Player p) {

        boolean isDefenseur = TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId());
        boolean isAttaquant = TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId());

        // Défenseur : ne peut pas casser (déplacer) le drapeau une fois le PvP activé
        if (isDefenseur && SkyDefender.game().isPvp())
        {
            SpellHud.flash(p, Component.text("Vous ne pouvez plus déplacer le drapeau, le PvP est activé !").color(ERROR));
            return;
        }

        // Attaquant : ne peut pas casser le drapeau tant que le PvP n'est pas activé
        if (isAttaquant)
        {
            if(!SkyDefender.game().isPvp())
            {
                SpellHud.flash(p, Component.text("Vous ne pouvez pas encore toucher au drapeau !").color(ERROR));
                return;
            }

            startCapture(p);
            return;
        }

        if (isDefenseur)
        {
            // Un seul objet drapeau par défenseur : casser la bannière plusieurs fois ne remplit pas l'inventaire
            if (!hasFlagItem(p) && !p.getInventory().addItem(createFlagItem()).isEmpty())
            {
                SpellHud.flash(p, Component.text("Faites une place dans votre inventaire").color(ERROR));
                return;
            }

            SpellHud.flash(p, Component.text("Drapeau en main : posez-le où vous voulez avant le PvP !").color(OK));
            GameSounds.play(p, "game.flag_taken", Sound.ENTITY_ITEM_PICKUP);
        }
    }

    /** Appelé quand un joueur pose un item drapeau custom */
    public static void onPlace(BlockPlaceEvent e) {
        ItemStack item = e.getItemInHand();

        if (!isFlagItem(item)) return;

        // Pose déjà refusée (protection du serveur, autre plugin) : le drapeau ne bouge pas
        if (e.isCancelled() || !e.canBuild()) return;

        Player p = e.getPlayer();

        if (location == null || !TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId()))
        {
            e.setCancelled(true);
            return;
        }

        if (SkyDefender.game().isPvp())
        {
            e.setCancelled(true);
            SpellHud.flash(p, Component.text("Vous ne pouvez plus déplacer le drapeau, le PvP est activé !").color(ERROR));
            return;
        }

        Block placed = e.getBlockPlaced();
        Location newLoc = placed.getLocation();

        // Le drapeau reste sur l'île : sans ça il pourrait être caché n'importe où sur la carte,
        // et les attaquants n'ont aucun moyen de le retrouver
        if (!SkyDefender.map().isOnIsland(newLoc))
        {
            e.setCancelled(true);
            SpellHud.flash(p, Component.text("Le drapeau doit rester sur l'île !").color(ERROR));
            return;
        }

        if (newLoc.getBlockY() > maxY())
        {
            e.setCancelled(true);
            SpellHud.flash(p, Component.text("Trop haut ! Le drapeau se pose jusqu'à la couche " + maxY() + ".").color(ERROR));
            return;
        }

        // Il doit toujours rester prenable : au-delà du rayon final, le brouillard finirait par le recouvrir
        // (l'emplacement de départ reste toujours permis)
        if (Borders.willEngulf(newLoc.clone().add(0.5, 0, 0.5)) && !isSameBlock(newLoc, SkyDefender.map().flag()))
        {
            e.setCancelled(true);
            SpellHud.flash(p, Component.text("Trop loin du centre ! À la fin, la bordure n'ira qu'à "
                    + (int) Borders.getFinalRadius() + " blocs.").color(ERROR));
            return;
        }

        if (DefenderReturn.blocks(placed))
        {
            e.setCancelled(true);
            SpellHud.flash(p, Component.text("Les défenseurs arrivent ici : posez-le ailleurs").color(ERROR));
            return;
        }

        // La zone de clic d'un meuble, incassable sur l'île, arrêterait les coups donnés au drapeau
        if (!placed.getWorld().getNearbyEntities(BoundingBox.of(placed).expand(1),
                x -> x instanceof Interaction && Furniture.group(x) != null).isEmpty())
        {
            e.setCancelled(true);
            SpellHud.flash(p, Component.text("Trop près d'un meuble : posez-le ailleurs").color(ERROR));
            return;
        }

        if (!isSameBlock(newLoc, location))
            location.getBlock().setType(Material.AIR);
        location = newLoc;
        blockData = placed.getBlockData().clone();
        sightIn = 2;   // un peu après : le serveur envoie d'abord le nouveau bloc à tout le monde
        // Drapeau 3D : la bannière posée devient la barrière du modèle (au tick suivant, une fois la pose finie)
        if (planted3d())
            Bukkit.getScheduler().runTask(SkyDefender.inst, () -> {
                if (location != null && isSameBlock(location, newLoc)) putBanner();
            });

        SpellHud.flash(p, Component.text("Le drapeau a été déplacé ici !").color(OK));
        for (Player ps : TeamIds.DEFENSEUR.getOnlinePlayers())
            GameSounds.play(ps, "game.flag_placed", Sound.BLOCK_WOOD_PLACE);
    }

    // ── Création de l'item ──────────────────────────────────────────────────

    public static ItemStack createFlagItem() {
        ItemStack item = new ItemStack(Material.LIGHT_BLUE_BANNER);
        BannerMeta meta = (BannerMeta) item.getItemMeta();

        meta.displayName(Component.text("Drapeau")
                .color(TextColor.color(102, 204, 255))
                .decoration(TextDecoration.ITALIC, false)
                .decorate(TextDecoration.BOLD));

        meta.addPattern(new Pattern(DyeColor.WHITE, PatternType.CIRCLE));
        meta.addPattern(new Pattern(DyeColor.CYAN, PatternType.RHOMBUS));
        meta.addPattern(new Pattern(DyeColor.WHITE, PatternType.STRIPE_CENTER));
        meta.addPattern(new Pattern(DyeColor.WHITE, PatternType.STRIPE_MIDDLE));
        meta.addPattern(new Pattern(DyeColor.CYAN, PatternType.BORDER));
        meta.addPattern(new Pattern(DyeColor.WHITE, PatternType.TRIANGLES_BOTTOM));

        // Drapeau 3D du pack, en main, dans l'inventaire et planté (ItemDisplay, voir putModel)
        if (SkyDefender.packActive())
            meta.setItemModel(new NamespacedKey("skydefender", "flag"));

        meta.getPersistentDataContainer().set(FLAG_KEY, PersistentDataType.BOOLEAN, true);

        item.setItemMeta(meta);
        return item;
    }

    public static boolean isFlagItem(ItemStack item) {
        if (item == null || item.getItemMeta() == null) return false;
        return item.getItemMeta().getPersistentDataContainer()
                .has(FLAG_KEY, PersistentDataType.BOOLEAN);
    }

    private static boolean hasFlagItem(Player p) {
        for (ItemStack it : p.getInventory().getContents())
            if (isFlagItem(it)) return true;
        return false;
    }

    private static boolean isSameBlock(Location a, Location b) {
        return a.getWorld().equals(b.getWorld())
                && a.getBlockX() == b.getBlockX()
                && a.getBlockY() == b.getBlockY()
                && a.getBlockZ() == b.getBlockZ();
    }

    private static BukkitTask flagTask;

    public static void startFlagEffects()
    {
        if (flagTask != null) flagTask.cancel();

        flagTask = new BukkitRunnable() {
            double angle = 0;

            @Override
            public void run() {
                if (location == null) return;

                tickCapture();
                if (location == null) return;

                if (--sightIn <= 0) refreshSight();

                // Personne aux alentours (morceau de carte déchargé) : rien à surveiller ni à afficher
                World w = location.getWorld();
                if (!w.isChunkLoaded(location.getBlockX() >> 4, location.getBlockZ() >> 4)) return;

                heal();
                tickReveal(w);

                List<Player> seers = seers(w);
                Location center = location.clone().add(0.5, 0, 0.5);

                int points = 12;
                double radius = 0.6;

                for (int i = 0; i < points; i++) {
                    double a = angle + (2 * Math.PI / points) * i;
                    double x = Math.cos(a) * radius;
                    double z = Math.sin(a) * radius;

                    w.spawnParticle(
                            Particle.DUST, seers, null,
                            center.getX() + x, center.getY() + 0.1, center.getZ() + z,
                            1, 0, 0, 0, 0,
                            new Particle.DustOptions(org.bukkit.Color.fromRGB(102, 204, 255), 1.3f)
                    );
                }

                w.spawnParticle(
                        Particle.END_ROD, seers, null,
                        center.getX(), center.getY() + 0.5, center.getZ(),
                        2, 0.15, 0.4, 0.15, 0.01, null
                );

                angle += Math.PI / 16;
            }
        }.runTaskTimer(SkyDefender.inst, 0, 2);
    }

    public static void stopFlagEffects() {
        if (flagTask != null) {
            flagTask.cancel();
            flagTask = null;
        }
    }
}
