package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.game.ores.PhilosopherStone;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import com.destroystokyo.paper.event.player.PlayerStartSpectatingEntityEvent;
import io.papermc.paper.event.player.PrePlayerAttackEntityEvent;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockExplodeEvent;
import org.bukkit.event.block.BlockPhysicsEvent;
import org.bukkit.event.block.BlockPistonExtendEvent;
import org.bukkit.event.block.BlockPistonRetractEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityExplodeEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.entity.ProjectileHitEvent;
import org.bukkit.event.block.Action;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.inventory.InventoryCloseEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerRespawnEvent;
import org.bukkit.event.player.PlayerTeleportEvent;

/** Tout ce qui ne s'applique qu'en partie (état PLAYING). */
public class GameListener implements Listener {

    private static boolean playing() {
        return SkyDefender.game().isPlaying();
    }

    // ── Drapeau ──────────────────────────────────────────────────────────────

    @EventHandler
    public void onBreak(BlockBreakEvent e)
    {
        if(playing())
            Flag.onBreak(e);
    }

    /** Drapeau 3D : son bloc est une barrière, qu'on ne casse pas en survie ; le clic gauche suffit. */
    @EventHandler
    public void onFlagClick(PlayerInteractEvent e)
    {
        if(playing() && e.getAction() == Action.LEFT_CLICK_BLOCK)
            Flag.onLeftClick(e.getPlayer(), e.getClickedBlock());
    }

    @EventHandler
    public void onPlace(BlockPlaceEvent e)
    {
        if(playing())
            Flag.onPlace(e);
    }

    @EventHandler
    public void onExplode(EntityExplodeEvent e)
    {
        Flag.protectFlag(e.blockList());
    }

    @EventHandler
    public void onBlockExplode(BlockExplodeEvent e)
    {
        Flag.protectFlag(e.blockList());
    }

    /** La bannière du drapeau ne tombe jamais, même si son support disparaît. */
    @EventHandler(ignoreCancelled = true)
    public void onPhysics(BlockPhysicsEvent e)
    {
        if(Flag.getLocation() != null && Flag.isFlagOrNeighbour(e.getBlock()))
            e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onPistonExtend(BlockPistonExtendEvent e)
    {
        if(Flag.isMovedBy(e.getBlocks(), e.getDirection()))
            e.setCancelled(true);
    }

    @EventHandler(ignoreCancelled = true)
    public void onPistonRetract(BlockPistonRetractEvent e)
    {
        if(Flag.isMovedBy(e.getBlocks(), e.getDirection()))
            e.setCancelled(true);
    }

    // ── Combat ───────────────────────────────────────────────────────────────

    /**
     * Dégâts qui ne doivent pas arriver. Avant les autres écouteurs : un coup annulé ici ne compte pas (voir
     * {@link #onHit}), et dans une même classe l'ordre de deux écouteurs de même priorité change à chaque démarrage.
     */
    @EventHandler(priority = EventPriority.LOW)
    public void onDamage(EntityDamageEvent e)
    {
        if(!playing()) return;

        // Feu d'artifice du retour d'un défenseur : décoratif
        if(e instanceof EntityDamageByEntityEvent by && DefenderReturn.isFirework(by.getDamager()))
        {
            e.setCancelled(true);
            return;
        }

        if(!(e.getEntity() instanceof Player p)) return;

        // Spectateur descendu sous la carte : même lui y prend des dégâts
        if(p.getGameMode() == GameMode.SPECTATOR && e.getCause() == EntityDamageEvent.DamageCause.VOID)
        {
            e.setCancelled(true);
            return;
        }

        // Quelques secondes de protection après un retour du cimetière (levée dès que le joueur attaque)
        Stats stats = SkyDefender.game().stats().get(p.getUniqueId());
        if(stats != null && System.currentTimeMillis() < stats.protectedUntil)
        {
            e.setCancelled(true);
            return;
        }

        if(SkyDefender.game().isInvulnerable())
        {
            SpellHud.flash(p, Component.text("Vous êtes invulnérable les " + GameLoop.INVULNERABILITY_SECONDS + " premières secondes")
                    .color(TextColor.color(78, 181, 171)));
            e.setCancelled(true);
        }
    }

    /**
     * Coup reçu par un joueur. Un coup déjà annulé (porteur de la Cape, attaquant désarmé, cible sous Protego,
     * protection de réapparition…) ne compte pas : il ne fait pas de l'attaquant le dernier à avoir touché
     * la victime, donc ne lui vaut ni kill indirect ni Baguette de Sureau.
     */
    @EventHandler(ignoreCancelled = true)
    public void onHit(EntityDamageByEntityEvent e)
    {
        if(!playing()) return;
        if(!(e.getEntity() instanceof Player p)) return;

        new GamePlayerInteracts(p).hitPlayer(e);
    }

    /** Une mort annulée (Pierre philosophale, Felix Felicis) ne compte pas. */
    @EventHandler(ignoreCancelled = true)
    public void onDeath(PlayerDeathEvent e)
    {
        if(playing())
            new GamePlayerInteracts(e.getPlayer()).death(e);
    }

    /** Coup ou projectile qui va toucher un preneur du drapeau : le décor ne doit pas l'avaler (voir Flag#wake). */
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onPreAttack(PrePlayerAttackEntityEvent e)
    {
        if(e.getAttacked() instanceof Player p)
            Flag.wake(p);
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onProjectileHit(ProjectileHitEvent e)
    {
        if(e.getHitEntity() instanceof Player p)
            Flag.wake(p);
    }

    /**
     * Des dégâts réellement subis interrompent la prise du drapeau (sauf ceux du décor, voir Flag), y compris ceux
     * que les cœurs d'absorption encaissent : ils sont déduits des dégâts finaux, il faut les rajouter. Un coup paré
     * avec un bouclier l'interrompt aussi (mais pas le rituel du cimetière).
     */
    @SuppressWarnings({"deprecation", "removal"})
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDamaged(EntityDamageEvent e)
    {
        if(!playing() || !(e.getEntity() instanceof Player p)) return;

        double absorbed = -e.getDamage(EntityDamageEvent.DamageModifier.ABSORPTION);
        double blocked = -e.getDamage(EntityDamageEvent.DamageModifier.BLOCKING);
        boolean hurt = e.getFinalDamage() + absorbed > 0;
        if(hurt || blocked > 0)
            Flag.onDamaged(p, e.getDamageSource());
        if(hurt)
            Graveyard.onDamaged(p);
    }

    // ── Attente, réapparition, déconnexion ───────────────────────────────────

    /**
     * Le menu des spectateurs de Minecraft permet de sauter sur un joueur. Pas à qui attend de revenir (écran noir, Pierre
     * philosophale) : seul l'accrochage à sa caméra passe. Ni sur un défenseur à qui ne doit pas le suivre.
     */
    @EventHandler(priority = EventPriority.HIGHEST, ignoreCancelled = true)
    public void onSpectate(PlayerTeleportEvent e)
    {
        if(e.getCause() != PlayerTeleportEvent.TeleportCause.SPECTATE) return;

        Player p = e.getPlayer();
        Location to = e.getTo();
        Location camera = RespawnScreen.camera(p);
        if(camera == null) camera = PhilosopherStone.camera(p);
        if(camera != null)
        {
            if(!camera.getWorld().equals(to.getWorld()) || to.distanceSquared(camera) > 4)
                e.setCancelled(true);
            return;
        }

        if(!playing()) return;
        for(Player target : TeamIds.DEFENSEUR.getOnlinePlayers())
            if(!SpectatorMenu.mayFollow(p, target) && target.getWorld().equals(to.getWorld())
                    && target.getLocation().distanceSquared(to) < 1)
                e.setCancelled(true);
    }

    /** De même s'il clique sur un défenseur pour voir par ses yeux. */
    @EventHandler(ignoreCancelled = true)
    public void onSpectateStart(PlayerStartSpectatingEntityEvent e)
    {
        if(playing() && e.getNewSpectatorTarget() instanceof Player target && !SpectatorMenu.mayFollow(e.getPlayer(), target))
            e.setCancelled(true);
    }

    /** Un participant réapparaît dans le monde de jeu, sans détour par le monde principal (voir GamePlayerInteracts#death). */
    @EventHandler(priority = EventPriority.HIGH)
    public void onRespawn(PlayerRespawnEvent e)
    {
        if(!playing()) return;
        Player p = e.getPlayer();
        Stats stats = SkyDefender.game().stats().get(p.getUniqueId());
        if(stats == null) return;

        Location at = p.getLocation();
        if(stats.lives > 0 && TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId()))
            at = WaitCamera.above(SkyDefender.map().defenderSpawn());
        else if(!SkyDefender.map().world().equals(at.getWorld()))
            at = SkyDefender.map().defenderSpawn();
        at.setY(Math.max(at.getY(), at.getWorld().getMinHeight()));
        e.setRespawnLocation(at);
    }

    /** Connexion coupée : ce qui est posé dans un établi, une enclume, une table d'enchantement… n'est pas jeté au sol. */
    @EventHandler
    public void onDisconnectClose(InventoryCloseEvent e)
    {
        if(e.getReason() == InventoryCloseEvent.Reason.DISCONNECT && e.getPlayer() instanceof Player p)
            keepHeld(p);
    }

    /** De même pour l'objet tenu au curseur et la grille 2 × 2 (après les Reliques, qui tombent : voir RelicListener). */
    @EventHandler
    public void onQuit(PlayerQuitEvent e)
    {
        keepHeld(e.getPlayer());
    }

    private static void keepHeld(Player p)
    {
        if(!playing() || p.isDead()) return;
        Stats stats = SkyDefender.game().stats().get(p.getUniqueId());
        if(stats != null && stats.lives > 0)
            GamePlayerInteracts.keepHeld(p);
    }

    /** Spectateur qui clique dans son inventaire : boussole, puis liste des joueurs à suivre. */
    @EventHandler
    public void onSpectatorClick(InventoryClickEvent e)
    {
        if(playing() && e.getWhoClicked().getGameMode() == GameMode.SPECTATOR)
            SpectatorMenu.onClick(e);
    }

    // ── Feux de camp (téléportation des défenseurs) ──────────────────────────

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onPlaced(BlockPlaceEvent e)
    {
        if(playing())
            CampFire.onPlace(e.getBlockPlaced());
    }

    @EventHandler
    public void onCampfireStep(EntityDamageEvent e)
    {
        if(playing())
            CampFire.onCampfireStep(e);
    }
}
