package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.end.EndGame;
import fr.dravenleroi.skydefender.furniture.Furniture;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.ores.PhilosopherStone;
import fr.dravenleroi.skydefender.game.relics.Relics;
import fr.dravenleroi.skydefender.game.spells.Apparition;
import fr.dravenleroi.skydefender.game.spells.AvadaKedavra;
import fr.dravenleroi.skydefender.game.spells.Fireball;
import fr.dravenleroi.skydefender.game.spells.Reparo;
import fr.dravenleroi.skydefender.game.spells.system.RadialSpellMenu;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellDeck;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.game.spells.system.SpellListener;
import fr.dravenleroi.skydefender.game.spells.system.SpellRegistry;
import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.GameState;
import fr.dravenleroi.skydefender.GlobalListener;
import fr.dravenleroi.skydefender.lobby.EditMode;
import fr.dravenleroi.skydefender.lobby.LaunchGame;
import fr.dravenleroi.skydefender.lobby.LobbyItems;
import fr.dravenleroi.skydefender.lobby.SettingsMenu;
import fr.dravenleroi.skydefender.lobby.Training;
import fr.dravenleroi.skydefender.Music;
import fr.dravenleroi.skydefender.lobby.Spawn;
import fr.dravenleroi.skydefender.MapConfig;
import fr.dravenleroi.skydefender.MapTemplate;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.Safe;
import fr.dravenleroi.skydefender.ScoreboardManager;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Difficulty;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Sound;
import org.bukkit.inventory.ItemStack;
import org.bukkit.World;
import org.bukkit.attribute.Attribute;
import org.bukkit.entity.Item;
import org.bukkit.entity.Player;
import org.bukkit.potion.PotionEffectType;
import org.bukkit.scheduler.BukkitTask;

import java.io.IOException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.logging.Level;

/**
 * Porte tout l'état d'une partie et son cycle de vie :
 * WAITING → STARTING → PLAYING → ENDING. On reste dans ce dernier état : pour rejouer, il faut redémarrer le serveur
 * ou recharger le plugin, qui recrée la carte. Une partie = un chargement du plugin.
 */
public final class GameManager {

    private final SkyDefender plugin;

    private final Map<UUID, Stats> stats = new HashMap<>();
    /** Tâches liées à la partie en cours (décompte, boucle de jeu, réapparitions…), annulées à chaque transition. */
    private final List<BukkitTask> tasks = new ArrayList<>();

    private GameState state = GameState.WAITING;
    private boolean pvp = false;
    /** Instant où le PvP s'est activé (ms), 0 s'il ne l'est pas. */
    private long pvpAt = 0;
    private boolean borderShrinking = false;
    private boolean invulnerable = true;
    private int pvpMinute;

    public GameManager(SkyDefender plugin) {
        this.plugin = plugin;
        this.pvpMinute = plugin.getConfig().getInt("pvp");
    }

    // ── État ─────────────────────────────────────────────────────────────────

    public GameState state() {
        return state;
    }

    public boolean is(GameState s) {
        return state == s;
    }

    public boolean isPlaying() {
        return state == GameState.PLAYING;
    }

    /** Lobby au sens large : en attente ou en cours de démarrage. */
    public boolean isLobby() {
        return state == GameState.WAITING || state == GameState.STARTING;
    }

    public boolean isPvp() {
        return pvp;
    }

    public void setPvp(boolean pvp) {
        this.pvp = pvp;
        pvpAt = pvp ? System.currentTimeMillis() : 0;
    }

    public boolean isBorderShrinking() {
        return borderShrinking;
    }

    public void setBorderShrinking(boolean borderShrinking) {
        this.borderShrinking = borderShrinking;
    }

    public boolean isInvulnerable() {
        return invulnerable;
    }

    public void setInvulnerable(boolean invulnerable) {
        this.invulnerable = invulnerable;
    }

    /** Minute d'activation du PvP, figée au lancement de la partie. */
    public int pvpMinute() {
        return pvpMinute;
    }

    /** Statistiques des joueurs de la partie en cours (vide hors partie). */
    public Map<UUID, Stats> stats() {
        return stats;
    }

    // ── Tâches ───────────────────────────────────────────────────────────────

    /** Enregistre une tâche pour qu'elle soit annulée automatiquement à la prochaine transition. */
    public BukkitTask track(BukkitTask task) {
        tasks.removeIf(BukkitTask::isCancelled);
        tasks.add(task);
        return task;
    }

    private void cancelTasks() {
        List<BukkitTask> copy = new ArrayList<>(tasks);
        tasks.clear();
        copy.forEach(BukkitTask::cancel);
    }

    // ── Cycle de vie ─────────────────────────────────────────────────────────

    /** Playtest (config « playtest », false en vraie partie) : équipes sans minimum ni maximum, et les défenseurs ne peuvent pas gagner. */
    public static boolean playtest() {
        return SkyDefender.inst.getConfig().getBoolean("playtest");
    }

    /**
     * Ce qui empêche de lancer la partie, ou null si rien. Sans attaquant en ligne, la partie se terminerait
     * à la première seconde (victoire des défenseurs).
     */
    public String launchBlocker() {
        if (state != GameState.WAITING) return "Une partie est déjà en cours.";
        if (MapTemplate.isRestoring()) return "La carte est en cours de restauration : réessayez dans quelques secondes.";
        // Sans la copie de la carte, la partie abîmerait le monde principal, d'où vient le modèle
        if (plugin.getConfig().getBoolean("template.enabled", true) && !MapTemplate.isActive())
            return "La carte de jeu n'a pas pu être créée (voir la console du serveur) : rechargez le plugin.";
        if (Furniture.isImporting())
            return "Les objets 3D sont en cours de pose : réessayez dans quelques secondes.";
        if (fr.dravenleroi.skydefender.game.ores.OreGenerator.isBusy())
            return "Les minerais sont en cours de génération : attendez la fin de la barre de chargement.";
        if (plugin.getConfig().getBoolean("ores.required-to-launch", true)
                && !fr.dravenleroi.skydefender.game.ores.OreGenerator.isGenerated())
            return "Générez d'abord les minerais (Paramètres → Récolte → Minerais → Générer).";
        if (!playtest() && TeamIds.ATTAQUANT.getOnlinePlayers().isEmpty())
            return "Il faut au moins un attaquant pour lancer la partie.";
        if (!playtest() && TeamIds.DEFENSEUR.getOnlinePlayers().isEmpty())
            return "Il faut au moins un défenseur pour lancer la partie.";
        int defenders = TeamIds.DEFENSEUR.getOnlinePlayers().size(), places = plugin.getConfig().getInt("def.max");
        if (!playtest() && defenders > places)
            return "Trop de défenseurs : " + defenders + " inscrits pour " + places + (places > 1 ? " places." : " place.");
        int pvp = plugin.getConfig().getInt("pvp");
        if (Deathmatch.enabled() && Shield.enabled() && Deathmatch.minute() < pvp)
            return "Le deathmatch (minute " + Deathmatch.minute() + ") commence avant le PvP (minute " + pvp
                    + ") : le bouclier empêcherait les attaquants de monter sur l'île.";
        return null;
    }

    /** WAITING → STARTING : lance le décompte. @return ce qui l'a empêché, ou null s'il est lancé */
    public String startCountdown() {
        String blocker = launchBlocker();
        if (blocker != null) return blocker;

        // Tout le monde revient au lobby : kit en cours de modification, éditeurs (la carte est enregistrée), joueurs du
        // camp d'entraînement
        SettingsMenu.cancelKitEdits();
        if (!EditMode.exitAll())
            return "La carte modifiée n'a pas pu être enregistrée (voir la console du serveur). Relancez pour jouer quand "
                    + "même : au prochain démarrage, ces modifications seront perdues.";
        Training.exitAll();

        state = GameState.STARTING;
        for (Player ps : Bukkit.getOnlinePlayers())
            new ScoreboardManager(ps).lobbySidebar();

        LaunchGame.countdown(this);
        return null;
    }

    /** STARTING → WAITING : annule le démarrage, y compris pendant la phase de téléportation. */
    public void cancelCountdown() {
        if (state != GameState.STARTING) return;

        cancelTasks();
        boolean teleported = LaunchGame.abort();
        state = GameState.WAITING;

        // Les joueurs partis pendant le décompte ne gardent pas leur place dans l'équipe
        for (TeamIds team : TeamIds.values())
            for (UUID member : new ArrayList<>(team.getPlayers()))
                if (Bukkit.getPlayer(member) == null)
                    team.removePlayer(member);

        Msg.broadcast(Msg.Tag.GAME, Component.text("Le démarrage de la partie a été annulé.", Msg.BAD));

        for (Player ps : Bukkit.getOnlinePlayers()) {
            ps.setExp(0);
            ps.setLevel(0);
            GameSounds.play(ps, "game.start_cancelled", Sound.ENTITY_PARROT_IMITATE_WITHER, 0.5f, 1);

            ps.clearTitle();   // voile du lancement
            if (teleported) {
                ps.removePotionEffect(PotionEffectType.BLINDNESS);
                ps.removePotionEffect(PotionEffectType.NAUSEA);
                // Un membre d'équipe en créatif a été placé et vidé comme les autres
                boolean placed = TeamIds.getTeamOf(ps.getUniqueId()).isPresent();
                if (placed || ps.getGameMode() != GameMode.CREATIVE)
                    ps.teleport(plugin.map().lobby());
                if (placed) LobbyItems.give(ps);
            }

            new ScoreboardManager(ps).lobbySidebar();
        }
    }

    /** STARTING → PLAYING : appelé à la fin de la séquence de lancement. */
    public void begin() {
        MapConfig map = plugin.map();
        World w = map.world();

        cancelTasks();
        AvadaKedavra.resetAll();   // un sort lancé au lobby ne doit pas amputer la vie de départ
        Apparition.restoreAll();   // ni laisser quelqu'un invisible

        state = GameState.PLAYING;
        setPvp(false);
        borderShrinking = false;
        invulnerable = true;
        pvpMinute = plugin.getConfig().getInt("pvp");

        w.setDifficulty(Difficulty.NORMAL);
        w.setTime(0);

        Deathmatch.reset();
        Shield.reset();
        Reparo.reset();
        Dungeons.begin();
        Graveyard.reset();
        DefenderReturn.capture();
        Flag.place(map.flag());

        // Chacun repart des sorts gratuits de cette partie, recharges à zéro : rien ne reste du lobby ni du camp
        SpellRegistry.resetUnlocks();
        SpellDeck.clearAll();
        SpellHud.clearAll();
        SpellListener.resetCooldowns();

        // Les joueurs sans équipe regardent la partie (le créatif est laissé à l'hôte qui construit ou teste)
        for (Player ps : Bukkit.getOnlinePlayers()) {
            if (TeamIds.getTeamOf(ps.getUniqueId()).isPresent()) continue;
            ps.closeInventory();
            if (ps.getGameMode() == GameMode.CREATIVE) continue;
            ps.getInventory().clear();
            ps.setGameMode(GameMode.SPECTATOR);
            Msg.send(ps, Msg.Tag.SPECTATOR, "Vous regardez la partie en spectateur.");
            SpectatorMenu.hint(ps);
        }

        // Objets jetés au lobby par un opérateur en créatif : on ne part qu'avec le kit
        for (Item item : w.getEntitiesByClass(Item.class)) item.remove();

        stats.clear();
        PveSafety.reset();
        for (TeamIds team : TeamIds.values())
            for (UUID id : team.getPlayers()) {
                Player ps = Bukkit.getPlayer(id);
                String name = ps != null ? ps.getName() : Bukkit.getOfflinePlayer(id).getName();
                Stats s = new Stats(id, name == null ? "Un joueur" : name);
                if (team == TeamIds.DEFENSEUR) s.lives = defenderLives();
                stats.put(id, s);

                if (ps != null)
                    Safe.run("départ d'un joueur", () -> {
                        prepare(ps, s);
                        sendBriefing(ps);
                    });
                else {
                    // Parti pendant le lancement : il a le même délai que les autres pour revenir, et commencera alors
                    s.offlineSince = System.currentTimeMillis();
                    announceLeave(Component.text(s.getName(), team.color));
                }
            }

        Safe.run("Reliques cachées", () -> Relics.start());   // Reliques de la Mort cachées dans les coffres
        Safe.run("fanfare du départ", () -> Music.jingle("music.start"));
        for (Player ps : Bukkit.getOnlinePlayers()) ps.updateCommands();   // messages privés coupés (voir GlobalListener)
        track(new GameLoop(plugin, this).runTaskTimer(plugin, 0, 1));
    }

    /** Remet un participant à neuf et lui donne de quoi commencer : au départ, ou à son arrivée s'il l'a manqué. */
    private void prepare(Player ps, Stats s) {
        s.arrived = true;

        ps.leaveVehicle();
        ps.setItemOnCursor(null);
        ps.closeInventory();
        ps.setGameMode(GameMode.SURVIVAL);
        ps.setInvulnerable(false);
        ps.setAllowFlight(false);
        ps.setGlowing(false);
        ps.setFireTicks(0);
        ps.setFreezeTicks(0);
        ps.setFallDistance(0);
        Effect.removeAll(ps);
        ps.clearActivePotionEffects();
        ps.setAbsorptionAmount(0);
        AvadaKedavra.clearCurse(ps);

        // Tout le monde part de zéro : les niveaux servent à apprendre les sorts
        ps.setExp(0);
        ps.setLevel(0);
        ps.setTotalExperience(0);

        // Même barre de vie pour tous les joueurs, défenseurs comme attaquants
        double health = Math.max(2, plugin.getConfig().getDouble("def.health", 30));
        Graveyard.clearPrice(ps);
        ps.setMaxHealth(health);
        ps.setHealth(Math.min(health, ps.getAttribute(Attribute.MAX_HEALTH).getValue()));

        // Départ comme un joueur vanilla tout neuf : barre pleine, saturation de base
        ps.setFoodLevel(20);
        ps.setSaturation(5);
        ps.setExhaustion(0);

        ps.getInventory().clear();
        ps.getEnderChest().clear();   // ce qu'il y avait rangé dans une partie précédente
        try {
            SkyDefender.invSystem.giveInventory(ps);
        } catch (IOException | ClassNotFoundException | RuntimeException e) {
            // Un kit illisible ne doit jamais interrompre le lancement de la partie
            plugin.getLogger().log(Level.SEVERE, "Impossible de donner l'inventaire de départ à " + ps.getName(), e);
        }

        enchantStarterTools(ps);

        // La baguette se fabrique : personne n'en reçoit, même si le kit de départ enregistré en contient une
        ItemStack[] kit = ps.getInventory().getContents();
        for (int i = 0; i < kit.length; i++)
            if (CustomItems.is(kit[i], Wand.class)) ps.getInventory().setItem(i, null);
        fr.dravenleroi.skydefender.lobby.RulesBook.give(ps);   // livre des règles, dernière case de la hotbar
    }

    /** Parti pendant le lancement, il revient : il commence maintenant (déjà éliminé : il regarde). */
    private void joinLate(Player p, Stats s) {
        boolean defender = TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId());
        if (s.lives > 0) {
            if (defender) {
                Location at = plugin.map().defenderSpawn();
                DefenderReturn.campfire(at);   // des joueurs ont pu construire au point d'arrivée
                p.teleport(at);
            } else p.teleport(LaunchGame.attackerPlace());
        }
        prepare(p, s);
        if (s.lives > 0) {
            sendBriefing(p);
            return;
        }
        Graveyard.remember(p);   // ce qu'il aurait eu au départ
        p.setGameMode(GameMode.SPECTATOR);
        p.getInventory().clear();
        p.teleport(plugin.map().lobby());
        SpectatorMenu.hint(p);
    }

    private int defenderLives() {
        return Math.max(1, plugin.getConfig().getInt("def.lives", 3));
    }

    /** Vrai pour quelqu'un qui ne joue pas (ou plus) la partie en cours : sans statistiques, ou éliminé. */
    public boolean isOut(Player p) {
        Stats s = stats.get(p.getUniqueId());
        return s == null || s.lives <= 0;
    }

    /**
     * Attaquant éliminé qu'un autre peut encore ramener : d'ici là il ne voit ni le drapeau ni ce que se disent les
     * défenseurs. Les autres éliminés et les vrais spectateurs voient tout.
     */
    public boolean mayReturn(Player p) {
        if (state != GameState.PLAYING || !TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId())) return false;
        Stats s = stats.get(p.getUniqueId());
        return s != null && s.lives <= 0 && Graveyard.usable();
    }

    /** Rappel des règles en début de partie : objectif de l'équipe, PvP, chat, baguette. */
    private void sendBriefing(Player p) {
        boolean defender = TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId());
        TeamIds team = defender ? TeamIds.DEFENSEUR : TeamIds.ATTAQUANT;

        Component role = defender
                ? Component.text("Vous êtes Défenseur", team.color).decorate(TextDecoration.BOLD)
                        .append(Msg.text(" : protégez le drapeau de l'île. Vous avez ").decoration(TextDecoration.BOLD, false))
                        .append(Msg.hl(defenderLives() + (defenderLives() > 1 ? " vies" : " vie")).decoration(TextDecoration.BOLD, false))
                        .append(Msg.text(".").decoration(TextDecoration.BOLD, false))
                : Component.text("Vous êtes Attaquant", team.color).decorate(TextDecoration.BOLD)
                        .append(Msg.text(" : montez sur l'île, frappez le drapeau puis tenez ").decoration(TextDecoration.BOLD, false))
                        .append(Msg.hl(Flag.captureSeconds() + " s").decoration(TextDecoration.BOLD, false))
                        .append(Msg.text(" près de lui sans être touché. Vous n'avez qu'une vie.").decoration(TextDecoration.BOLD, false));

        java.util.List<Component> rules = new ArrayList<>();
        rules.add(Msg.text("PvP à la minute ").append(Msg.hl(pvpMinute)).append(Msg.text(defender
                ? " : jusque-là, vous pouvez déplacer le drapeau (cassez-le puis reposez-le)."
                : " : d'ici là, équipez-vous au sol.")));
        if (Shield.enabled() && pvpMinute > 0)
            rules.add(Msg.text(defender
                    ? "Le bouclier du château arrête les attaquants jusqu'au PvP ; vous le traversez librement."
                    : "Le bouclier du château vous arrête jusqu'au PvP : préparez votre montée en dessous."));
        if (defender)
            rules.add(Msg.text("Pour aller au sol : clic droit sur la cheminée du château avec une ").append(Msg.hl("poudre de Cheminette"))
                    .append(Msg.text(", puis choisissez où. Un feu de camp au sol ou la poudre vous ramène sur l'île.")));
        if (Deathmatch.enabled())
            rules.add(Msg.text("Deathmatch à la minute ").append(Msg.hl(Deathmatch.minute()))
                    .append(Msg.text(" : plus de vie bonus, drapeau révélé, et il faudra être sur l'île ("
                            + Deathmatch.safeZone() + ").")));
        if (!defender && Graveyard.usable())
            rules.add(Msg.text("Au ").append(Msg.hl("cimetière")).append(Msg.text(", vous pouvez ramener un attaquant éliminé contre "
                    + Math.round(Math.max(0, Math.min(100, SkyDefender.inst.getConfig().getDouble("graveyard.health-cost", 25))))
                    + " % de votre vie maximale de départ.")));
        if (!defender)
            rules.add(Msg.hl("Un seul attaquant gagne").append(Msg.text(" : celui qui prend le drapeau. Vos alliés perdront.")));
        rules.add(Msg.text("Baguette (à fabriquer : ").append(Msg.hl("1 diamant et 2 bâtons"))
                .append(Msg.text(" en diagonale) : ")).append(Msg.hl("clic droit")).append(Msg.text(" lance le sort, "))
                .append(Msg.hl("jeter (Q)")).append(Msg.text(" ouvre les sorts et le Livre des sorts.")));
        rules.add(defender
                ? Msg.text("Chat : entre défenseurs, ").append(Msg.hl("!")).append(Msg.text(" devant le message pour parler à tous."))
                : Msg.text("Chat : tout le monde lit vos messages."));

        Msg.announce(p, Msg.Tag.GAME, role, rules.toArray(new Component[0]));
    }

    /**
     * Enchante les outils déjà dans l'inventaire au démarrage (section « tools » de config.yml) ;
     * les outils fabriqués ensuite le sont par SurvivalTweaksListener.
     */
    private void enchantStarterTools(Player p) {
        for (ItemStack item : p.getInventory().getContents())
            SurvivalTweaksListener.enchantTool(item);
    }

    /** PLAYING → ENDING : fige la partie et passe tout le monde en spectateur. */
    public void finish() {
        if (state != GameState.PLAYING) return;

        state = GameState.ENDING;
        cancelTasks();
        Safe.each("fin de la partie",
                () -> CampFire.cancelAll(),
                () -> RadialSpellMenu.closeAll(),
                () -> SpellAim.clearAll(),
                () -> RespawnScreen.clearAll(),
                () -> Apparition.restoreAll(),
                () -> Relics.stop(),
                () -> Deathmatch.reset(),
                () -> Graveyard.reset(),
                () -> Dungeons.reset(),
                () -> Flag.refreshSight());   // plus rien à cacher aux éliminés

        for (Player ps : Bukkit.getOnlinePlayers())
            Safe.run("fin de la partie, un joueur", () -> {
                ps.closeInventory();
                Effect.removeAll(ps);
                ps.setGameMode(GameMode.SPECTATOR);
                ps.getInventory().clear();
                ps.updateCommands();
            });
        // la suite (annonce puis tableau des scores) est dans end/EndGame
    }

    // ── Déconnexions en cours de partie ──────────────────────────────────────

    /** Minutes accordées à un participant déconnecté pour revenir avant d'être éliminé (0 = immédiat). */
    private int disconnectGraceMinutes() {
        return Math.max(0, plugin.getConfig().getInt("disconnect-grace", 5));
    }

    /** Un joueur quitte le serveur : s'il participe encore, son délai de retour démarre. */
    public void onQuit(Player p) {
        if (state != GameState.PLAYING) return;

        Stats s = stats.get(p.getUniqueId());
        if (s == null || s.lives <= 0) return;

        s.offlineSince = System.currentTimeMillis();
        announceLeave(Msg.name(p));
    }

    private void announceLeave(Component name) {
        int minutes = disconnectGraceMinutes();
        if (minutes > 0)
            Msg.broadcast(Msg.Tag.GAME, name.append(Msg.text(" s'est déconnecté : éliminé dans "))
                    .append(Msg.hl(minutes + " min")).append(Msg.text(" s'il ne revient pas.")));
    }

    /** Un participant revient en cours de partie. */
    public void onRejoin(Player p) {
        Stats s = stats.get(p.getUniqueId());
        if (s == null) return;

        // Absent quand le PvP s'est activé : il est soigné à son retour, comme les autres l'ont été
        boolean heal = s.arrived && pvp && s.offlineSince > 0 && s.offlineSince < pvpAt;
        s.offlineSince = 0;
        // Invulnérabilité restée sur le joueur (déconnexion pendant Apparition ou l'écran de fin précédent)
        p.setInvulnerable(false);

        if (!p.isDead()) {
            takeBack(p, s, heal);
            return;
        }
        // Parti dans le tick de sa mort : il réapparaît d'abord
        Bukkit.getScheduler().runTask(plugin, () -> {
            if (!isPlaying() || !p.isOnline() || stats.get(p.getUniqueId()) != s) return;
            p.spigot().respawn();
            takeBack(p, s, heal);
        });
    }

    /** Remet un participant de retour dans l'état où il doit être. */
    private void takeBack(Player p, Stats s, boolean heal) {
        if (!s.arrived) {
            // Un tick plus tard : une barque où il était au lobby est recréée avec lui juste après sa connexion
            Bukkit.getScheduler().runTask(plugin, () -> {
                if (!isPlaying() || !p.isOnline() || s.arrived || stats.get(p.getUniqueId()) != s) return;
                GlobalListener.dropVehicle(p);
                joinLate(p, s);
            });
        }
        else if (s.lives <= 0) {
            // Éliminé pendant son absence : s'il était parti pendant le retour de sa Pierre philosophale, son inventaire
            // est encore sur lui
            if (PhilosopherStone.diedAway(p)) Graveyard.remember(p);
            else Graveyard.rememberIfUnknown(p);
            p.setGameMode(GameMode.SPECTATOR);
            p.getInventory().clear();
            SpectatorMenu.hint(p);
        }
        else if (PhilosopherStone.resume(p)) {
            // Parti pendant le retour de sa Pierre philosophale : celui-ci reprend
            return;
        }
        else if (p.getGameMode() == GameMode.SPECTATOR && TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId())) {
            // Parti pendant son décompte de réapparition : on le relance
            new GamePlayerInteracts(p).respawnWithTimer(Math.max(0, plugin.getConfig().getInt("def.respawn-delay", 15)));
        }
        else if (heal)
            p.setHealth(p.getMaxHealth());
    }

    /** Élimine les participants déconnectés depuis trop longtemps. Appelé une fois par seconde. */
    public void checkDisconnected() {
        long graceMs = disconnectGraceMinutes() * 60_000L;
        long now = System.currentTimeMillis();

        for (Stats s : stats.values()) {
            if (s.offlineSince <= 0 || s.lives <= 0) continue;
            if (now - s.offlineSince < graceMs) continue;

            s.lives = 0;
            s.offlineSince = 0;

            Msg.broadcast(Msg.Tag.DEATH, Component.text(s.getName(), Msg.GOLD)
                    .append(Msg.text(" est éliminé ")).append(Msg.muted("(déconnexion)")).append(Msg.text(".")));
        }
    }

    /**
     * Retour au lobby depuis n'importe quel état : remet à zéro tout l'état de partie.
     * La carte elle-même (blocs cassés/posés) n'est pas restaurée.
     * Plus appelée : après une partie on reste spectateur jusqu'au redémarrage. Gardée si le retour au lobby revient un jour.
     */
    public void reset() {
        MapConfig map = plugin.map();

        cancelTasks();
        Safe.each("retour au lobby",
                () -> EndGame.cleanup(),
                () -> LaunchGame.abort(),
                () -> CampFire.cancelAll(),
                () -> RadialSpellMenu.closeAll(),
                () -> SpellAim.clearAll(),
                () -> RespawnScreen.clearAll(),
                () -> Apparition.restoreAll(),
                () -> Relics.stop(),
                () -> Flag.remove(),
                () -> Graveyard.reset(),
                () -> Dungeons.reset());

        stats.clear();
        TeamIds.clearAll();

        pvp = false;
        borderShrinking = false;
        invulnerable = true;

        Safe.each("retour au lobby, sorts",
                () -> SpellRegistry.resetUnlocks(),
                () -> SpellDeck.clearAll(),
                () -> SpellHud.clearAll(),
                () -> SpellListener.resetCooldowns(),
                () -> AvadaKedavra.resetAll());

        state = GameState.WAITING;

        for (Player ps : Bukkit.getOnlinePlayers())
            Safe.run("retour au lobby, un joueur", () -> {
                Effect.removeAll(ps);
                ps.clearActivePotionEffects();
                ps.setFireTicks(0);
                ps.setExp(0);
                ps.setLevel(0);
                ScoreboardManager.reset(ps);
                ps.updateCommands();
            });

        // La carte n'est pas remise à neuf ici : seul le démarrage du plugin la recrée depuis le modèle
        map.world().setDifficulty(Difficulty.PEACEFUL);
        Borders.configure(
                plugin.getConfig().getInt("border.min"),
                plugin.getConfig().getInt("border.max"),
                plugin.getConfig().getDouble("border.speed")
        );
        Borders.setMax();

        for (Player ps : Bukkit.getOnlinePlayers())
            Spawn.setupLobbyPlayer(ps);
        for (Player ps : Bukkit.getOnlinePlayers())
            new ScoreboardManager(ps).refreshPrefixs();
    }

    /**
     * Arrêt du plugin : coupe les tâches et retire ce qui a été posé temporairement. Plus rien ne doit retenir un bloc ou
     * une entité : après un rechargement à chaud, l'ancienne carte resterait entière en mémoire.
     */
    public void shutdown() {
        cancelTasks();
        Safe.each("arrêt de la partie",
                () -> EndGame.cleanup(),   // caméra, tableau des scores et sa barre
                () -> LaunchGame.abort(),
                () -> CampFire.cancelAll(),
                () -> RespawnScreen.clearAll(),
                () -> Relics.stop(),
                () -> Deathmatch.reset(),
                () -> Graveyard.reset(),
                () -> Dungeons.reset(),
                () -> Flag.remove(),
                () -> Borders.shutdown(),
                () -> Shield.reset(),
                () -> DefenderReturn.reset(),
                () -> Reparo.reset(),
                () -> Fireball.reset());
    }
}
