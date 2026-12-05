package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.title.Title;
import org.bukkit.*;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityShootBowEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.inventory.CraftingInventory;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;
import org.bukkit.inventory.meta.Damageable;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.LeatherArmorMeta;
import org.bukkit.persistence.PersistentDataContainer;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.scheduler.BukkitRunnable;

import java.io.IOException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

public class GamePlayerInteracts {

    Player p;
    TeamIds t;
    Stats pStats;

    public GamePlayerInteracts(Player p)
    {
        this.p = p;
        pStats = SkyDefender.game().stats().get(p.getUniqueId());

        Optional<TeamIds> ti = TeamIds.getTeamOf(p.getUniqueId());
        if(ti.isEmpty())
            return;

        this.t = ti.get();

    }

    static final long KILL_CREDIT_MS = 10_000;

    /** Note que {@code attacker} vient de s'en prendre à {@code victim} (coup, sort de contrôle). */
    public static void tag(Player victim, Player attacker)
    {
        if (victim.equals(attacker)) return;
        // S'en prendre à quelqu'un, même par un sort, met fin à sa propre protection de retour
        Stats a = SkyDefender.game().stats().get(attacker.getUniqueId());
        if (a != null) a.protectedUntil = 0;
        Stats s = SkyDefender.game().stats().get(victim.getUniqueId());
        if (s == null) return;
        s.lastHitBy = attacker.getUniqueId();
        s.lastHitAt = System.currentTimeMillis();
    }

    /**
     * Joueur crédité d'une mort : celui qui a porté le coup mortel ; sinon (poussé dans le vide par Ventus ou Accio,
     * chute après un Switch…) le dernier adversaire à avoir touché la victime dans les 10 secondes ; sinon son tueur
     * au sens de Minecraft. Null si personne.
     */
    public static Player creditedKiller(PlayerDeathEvent e)
    {
        Player victim = e.getPlayer();
        if (e.getDamageSource().getCausingEntity() instanceof Player direct && !direct.equals(victim)) return direct;
        Stats s = SkyDefender.game().stats().get(victim.getUniqueId());
        Player killer = s != null && s.lastHitBy != null && System.currentTimeMillis() - s.lastHitAt <= KILL_CREDIT_MS
                ? Bukkit.getPlayer(s.lastHitBy) : victim.getKiller();
        return victim.equals(killer) ? null : killer;
    }

    /**
     * Objets tenus au curseur ou posés dans une grille (2 × 2, établi, enclume, table d'enchantement…) : remis dans
     * l'inventaire de celui qui le garde (mort d'un défenseur, Pierre philosophale, déconnexion), au lieu de tomber
     * au sol. Ce qui ne rentre pas tombe.
     */
    public static void keepHeld(Player p)
    {
        Inventory top = p.getOpenInventory().getTopInventory();
        List<ItemStack> held = new ArrayList<>();

        ItemStack cursor = p.getItemOnCursor();
        if (!cursor.isEmpty())
        {
            held.add(cursor.clone());
            p.setItemOnCursor(null);
        }

        if (top instanceof CraftingInventory grid)
        {
            ItemStack[] matrix = grid.getMatrix();
            for (ItemStack it : matrix)
                if (it != null && !it.isEmpty()) held.add(it.clone());
            grid.setMatrix(new ItemStack[matrix.length]);
        }
        else
        {
            // Cases d'entrée seulement : le résultat n'existe pas encore
            int inputs = switch (top.getType()) {
                case ANVIL, GRINDSTONE, ENCHANTING, CARTOGRAPHY, MERCHANT -> 2;
                case SMITHING, LOOM -> 3;
                case STONECUTTER, BEACON -> 1;
                default -> 0;
            };
            for (int i = 0; i < Math.min(inputs, top.getSize()); i++)
            {
                ItemStack it = top.getItem(i);
                if (it == null || it.isEmpty()) continue;
                held.add(it.clone());
                top.setItem(i, null);
            }
        }

        for (ItemStack it : held)
            for (ItemStack rest : p.getInventory().addItem(it).values())
                p.getWorld().dropItem(p.getLocation(), rest);
    }

    private static int respawnDelay()
    {
        return Math.max(0, SkyDefender.inst.getConfig().getInt("def.respawn-delay", 15));
    }

    public void death(PlayerDeathEvent e)
    {
        // Joueur hors partie (hôte, spectateur…) : mort vanilla
        if (pStats == null) return;

        // Déjà éliminé (spectateur tombé sous la carte…) : rien n'est recompté ni annoncé, rien ne tombe
        if (pStats.lives <= 0)
        {
            e.deathMessage(Component.empty());
            e.setKeepInventory(true);
            e.setKeepLevel(true);
            e.setDroppedExp(0);
            e.getDrops().clear();
            Bukkit.getScheduler().runTask(SkyDefender.inst, () ->
            {
                if (!p.isOnline()) return;
                p.spigot().respawn();
                p.setGameMode(GameMode.SPECTATOR);
                p.teleport(SkyDefender.map().defenderSpawn());
                SpectatorMenu.hint(p);
            });
            return;
        }

        TextColor pColor = TeamIds.playerColor(p);
        Player killer = creditedKiller(e);

        boolean isEliminated = !(TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId()) && pStats.lives > 1);

        String verb = isEliminated ? "éliminé" : "mort";
        String verbPar = isEliminated ? "éliminé par " : "tué par ";

        pStats.lives--;
        pStats.deaths++;
        if(isEliminated)
            Flag.refreshSight();   // tant qu'on peut le ramener, un attaquant ne doit plus voir le drapeau

        Component victimName = Component.text(p.getName()).color(pColor).hoverEvent(pStats.ComponentFightStats());
        // Défenseur qui revient : vies restantes ; joueur éliminé : marqué comme tel
        Component after = isEliminated
                ? Component.text(" ☠", Msg.BAD)
                : Msg.muted(" (" + pStats.lives + (pStats.lives > 1 ? " vies restantes)" : " vie restante)"));

        if(killer != null)
        {
            Stats kStats = SkyDefender.game().stats().get(killer.getUniqueId());
            TextColor kColor = TeamIds.playerColor(killer);

            Component killerName = Component.text(killer.getName()).color(kColor);
            if (kStats != null) {
                kStats.kills++;
                if (TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId()) && TeamIds.ATTAQUANT.hasPlayer(killer.getUniqueId()))
                    kStats.betrayals++;
                killerName = killerName.hoverEvent(kStats.ComponentFightStats());
            }

            Msg.broadcast(Msg.Tag.DEATH, victimName.append(Msg.text(" a été " + verbPar)).append(killerName)
                    .append(Msg.text(".")).append(after));
        }
        else
        {
            Msg.broadcast(Msg.Tag.DEATH, victimName.append(Msg.text(" est " + verb + ".")).append(after));
        }

        p.setGameMode(GameMode.SPECTATOR);
        e.deathMessage(Component.text(""));
        Location l = p.getLocation();
        l.getWorld().strikeLightningEffect(l);
        // Mort dans le vide : sous la carte, même un spectateur prend des dégâts
        pStats.deathPlace = l.clone();   // pour /sd revive
        l.setY(Math.max(l.getY(), l.getWorld().getMinHeight()));
        if(!isEliminated)
        {
            keepHeld(p);
            e.setKeepInventory(true);
            e.setKeepLevel(true);
            e.setDroppedExp(0);
            e.getDrops().clear();
        }
        else
        {
            Graveyard.remember(p);   // de quoi revenir du cimetière
            // Ni baguette ni drapeau au sol : la baguette reste à son propriétaire (rendue au cimetière), et un
            // drapeau ramassé ne sert à rien
            e.getDrops().removeIf(d -> CustomItems.is(d, Wand.class) || Flag.isFlagItem(d));
        }

        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () ->
        {

            p.spigot().respawn();
            // Défenseur qui a encore des vies : écran noir et décompte ; éliminé : spectateur là où il est tombé
            // (parti dans ce même tick : il sera repris à son retour, voir GameManager#onRejoin)
            if(p.isOnline())
            {
                if(!isEliminated && SkyDefender.game().isPlaying())
                    respawnWithTimer(respawnDelay());
                else
                    p.teleport(l);
            }
            if(isEliminated)
            {
                GameSounds.playAll("game.eliminated", Sound.BLOCK_NOTE_BLOCK_IMITATE_ENDER_DRAGON, 1f, 0.8f);
                SpectatorMenu.hint(p);
                Msg.send(p, Msg.Tag.SPECTATOR, Msg.text("Vous êtes éliminé : vous suivez la partie en spectateur. ")
                        .append(Msg.muted("Vos messages ne sont plus lus que par les spectateurs.")));
                if (t == TeamIds.ATTAQUANT && Graveyard.usable())
                    Msg.send(p, Msg.Tag.SPECTATOR, Msg.text("Un attaquant peut encore vous ramener au cimetière."));
            }
            else
                GameSounds.playAll("game.death", Sound.ENTITY_PARROT_IMITATE_WITHER, 1f, 0.6f);

        }, 1);
    }

    public void hitPlayer(EntityDamageByEntityEvent e)
    {
        Player damager;
        if (e.getDamager() instanceof Projectile projectile)
        {
            if (!(projectile.getShooter() instanceof Player shooter)) return;
            damager = shooter;
        } else if (e.getDamager() instanceof Player d) {
            damager = d;
        } else if (e.getDamageSource().getCausingEntity() instanceof Player d) {
            damager = d;   // TNT allumée par un joueur, cristal qu'il a fait exploser, nuage de sa potion…
        } else return;

        // Dégâts que l'on s'inflige soi-même (sa propre explosion…) : ni règle d'équipe, ni statistiques
        if(damager.equals(p)) return;

        if(!SkyDefender.game().isPvp())
        {
            SpellHud.flash(damager, Component.text("Le PvP n'est pas encore activé !").color(TextColor.color(181, 78, 78)));
            e.setCancelled(true);
            return;
        }

        if(!SkyDefender.inst.getConfig().getBoolean("def.pvp"))
        {
            if(TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId()) && TeamIds.DEFENSEUR.hasPlayer(damager.getUniqueId()))
            {
                SpellHud.flash(damager, Component.text("Vous ne pouvez pas taper vos alliés !").color(TextColor.color(255, 165, 154)));
                e.setCancelled(true);
                return;
            }
        }

        Stats dStats = SkyDefender.game().stats().get(damager.getUniqueId());

        tag(p, damager);

        if (e.getDamager() instanceof Projectile projectile)
        {
            if (!(projectile.getShooter() instanceof Player)) return;

            // Vie restante de la cible, en cœurs (1 cœur = 2 points de vie)
            double heartsAfter = Math.max(0, p.getHealth() - e.getFinalDamage()) / 2.0;

            SpellHud.flash(damager, Component.empty()
                    .append(Component.text(p.getName()).color(TeamIds.playerColor(p)))
                    .append(Component.text(": ").color(TextColor.color(255, 255, 255)))
                    .append(Component.text(String.format(java.util.Locale.FRANCE, "%.1f ❤", heartsAfter)).color(TextColor.color(255, 153, 156)))
            );

            if (dStats != null && p.getWorld().equals(damager.getWorld()))
            {
                dStats.arrows++;
                double distance = p.getLocation().distance(damager.getLocation());

                if(distance > dStats.arrowDistance)
                    dStats.arrowDistance = distance;
            }
        }

        if (pStats != null) pStats.damageTook += e.getFinalDamage();
        if (dStats != null) dStats.damageDeals += e.getFinalDamage();
    }

    /**
     * Attente d'un défenseur avant sa réapparition : écran noir, décompte, ni chat ni vue sur la partie
     * (voir RespawnScreen), puis retour sur l'île (voir DefenderReturn).
     */
    public void respawnWithTimer(int seconds)
    {
        RespawnScreen.begin(p, SkyDefender.map().defenderSpawn());

        // Suivie par le GameManager : annulée si la partie se termine pendant le décompte
        SkyDefender.game().track(new BukkitRunnable() {

            int tick = 0;
            int remaining = seconds;

            @Override
            public void run() {
                if (!p.isOnline()) {
                    RespawnScreen.end(p, false);
                    cancel();
                    return;
                }

                if (tick % 20 == 0)
                {
                    if (remaining <= 0)
                    {
                        RespawnScreen.end(p, true);   // le noir se dissipe
                        p.setGameMode(GameMode.SURVIVAL);
                        DefenderReturn.arrive(p);
                        p.setHealth(p.getMaxHealth());   // sans régénération, un cœur vide au retour le resterait
                        p.setFallDistance(0);
                        p.setFireTicks(0);
                        GameSounds.play(p, "game.respawn", Sound.ENTITY_PLAYER_LEVELUP, 0.7f, 1.2f);

                        Component back = Msg.text("Vous avez réapparu. Il vous reste ")
                                .append(Component.text(pStats.lives + (pStats.lives > 1 ? " vies" : " vie"), Msg.BAD)
                                        .decorate(TextDecoration.BOLD))
                                .append(Msg.text("."));
                        if (DefenderReturn.seconds() > 0)
                            back = back.append(Msg.muted(" Force 1 et Résistance 2 pendant " + DefenderReturn.seconds() + " s."));
                        Msg.send(p, Msg.Tag.GAME, back);

                        cancel();
                        return;
                    }

                    RespawnScreen.show(p, remaining, tick == 0);
                    GameSounds.play(p, "game.respawn_tick", Sound.BLOCK_NOTE_BLOCK_HAT, 0.5f, 1f);
                    remaining--;
                }

                RespawnScreen.hold(p);
                tick++;
            }
        }.runTaskTimer(SkyDefender.inst, 0L, 1L));
    }

}
