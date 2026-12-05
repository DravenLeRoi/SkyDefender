package fr.dravenleroi.skydefender;

import fr.dravenleroi.skydefender.broadcast.BroadcastFrame;
import fr.dravenleroi.skydefender.end.EndListener;
import fr.dravenleroi.skydefender.game.Borders;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.GameListener;
import fr.dravenleroi.skydefender.game.GameManager;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.spells.*;
import fr.dravenleroi.skydefender.game.spells.system.RadialSpellMenu;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellHud;
import fr.dravenleroi.skydefender.game.spells.system.SpellListener;
import fr.dravenleroi.skydefender.game.spells.system.SpellRegistry;
import fr.dravenleroi.skydefender.game.SurvivalTweaksListener;
import fr.dravenleroi.skydefender.lobby.EditMode;
import fr.dravenleroi.skydefender.lobby.LobbyListener;
import fr.dravenleroi.skydefender.lobby.Training;
import fr.dravenleroi.skydefender.lobby.Spawn;
import fr.dravenleroi.skydefender.resourcepack.ResourcePackManager;
import org.bukkit.Bukkit;
import org.bukkit.Difficulty;
import org.bukkit.configuration.InvalidConfigurationException;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.entity.Player;
import org.bukkit.event.Listener;
import org.bukkit.plugin.java.JavaPlugin;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.logging.Level;

public final class SkyDefender extends JavaPlugin {

    public static SkyDefender inst;
    public static InventorySystem invSystem;

    private MapConfig map;
    private GameManager game;
    private ResourcePackManager resourcePack;
    /** Ce qu'il faut dire aux opérateurs quand config.yml n'a pas pu être lu, ou null. */
    private String configProblem;

    /** État et cycle de vie de la partie. */
    public static GameManager game() {
        return inst.game;
    }

    /** Positions de la carte (section "map" de config.yml). */
    public static MapConfig map() {
        return inst.map;
    }

    /** Vrai si le pack de ressources est envoyé aux joueurs (sons et musiques du pack disponibles). */
    public static boolean packActive() {
        return inst.resourcePack != null && inst.resourcePack.isActive();
    }

    @Override
    public void onEnable() {
        inst = this;

        // Ajoute au config.yml existant les clés apparues depuis sa création
        saveDefaultConfig();
        checkConfig();
        getConfig().options().copyDefaults(true);
        // Le rayon de l'île, 130 jusqu'au 1er décembre 2026, ne couvrait pas tout l'îlot est : ancienne valeur remplacée
        if (getConfig().getDouble("map.island-radius") == 130) getConfig().set("map.island-radius", 134);
        if (configProblem == null) saveConfig();

        map = new MapConfig(this);
        MapTemplate.init();      // la partie se joue dans une copie de la carte (refaite au démarrage, sauf template.reset-on-load: false)
        fr.dravenleroi.skydefender.game.ores.OreGenerator.restoreSession();
        fr.dravenleroi.skydefender.game.ores.OreGenerator.startSparkles();
        game = new GameManager(this);
        invSystem = new InventorySystem(getDataFolder().toPath().resolve("datas"));

        registerSpells();

        registerListeners(
                new GlobalListener(),
                new Achievements(),
                new LobbyListener(),
                new GameListener(),
                new EndListener(),
                new SurvivalTweaksListener(),
                new fr.dravenleroi.skydefender.game.Graveyard(),
                new fr.dravenleroi.skydefender.game.FlooNetwork(),
                new fr.dravenleroi.skydefender.game.Dungeons(),
                new fr.dravenleroi.skydefender.lobby.RulesBook(),
                new fr.dravenleroi.skydefender.game.PveSafety(),
                new SpellListener(),
                new EditMode(),
                new fr.dravenleroi.skydefender.game.relics.RelicListener(),
                new fr.dravenleroi.skydefender.game.ores.OreListener()
        );


        map.world().setDifficulty(Difficulty.PEACEFUL);
        // Pas de Nether (en 26.1, allow-nether est remplacé par cette gamerule, monde par monde)
        // Ultra hardcore : la vie ne remonte jamais toute seule (pommes dorées, potions et sorts soignent toujours).
        // Le camp d'entraînement, recréé plus bas, garde la régénération
        for (org.bukkit.World w : Bukkit.getWorlds()) {
            w.setGameRule(org.bukkit.GameRules.ALLOW_ENTERING_NETHER_USING_PORTALS, false);
            w.setGameRule(org.bukkit.GameRules.NATURAL_HEALTH_REGENERATION, false);
            w.setGameRule(org.bukkit.GameRules.LOCATOR_BAR, false);   // sinon chacun voit la direction de tous les autres
        }

        // La protection du point d'apparition empêche les non-opérateurs de casser des blocs autour du centre
        // du monde, sans prévenir les plugins : le drapeau deviendrait incassable pour les attaquants
        if (Bukkit.getSpawnRadius() > 0)
            getLogger().warning("spawn-protection = " + Bukkit.getSpawnRadius() + " dans server.properties : "
                    + "les joueurs non opérateurs ne peuvent rien casser à cette distance du point d'apparition "
                    + "du monde (drapeau compris). Mettre spawn-protection=0.");

        // Bordure remise à sa taille du lobby (un arrêt en pleine partie la laisse réduite)
        Borders.configure(
                getConfig().getInt("border.min"),
                getConfig().getInt("border.max"),
                getConfig().getDouble("border.speed")
        );
        Borders.setMax();
        Borders.start(this);
        fr.dravenleroi.skydefender.game.Shield.start(this);   // bouclier du château, jusqu'au PvP
        fr.dravenleroi.skydefender.game.Floo.start(this);   // cheminée de descente des défenseurs
        fr.dravenleroi.skydefender.game.Dungeons.init(this);   // gardiens des coffres, générateurs
        fr.dravenleroi.skydefender.game.Graveyard.init(this);   // autel du cimetière
        fr.dravenleroi.skydefender.game.FlooNetwork.init(this);   // réseau de cheminées (poudre de Cheminette)
        fr.dravenleroi.skydefender.game.relics.Relics.init(this);   // Reliques de la Mort

        registerRecipes();
        fr.dravenleroi.skydefender.game.ores.Patronus.init(this);
        fr.dravenleroi.skydefender.game.ores.PhilosopherStone.init(this);

        Bukkit.getScheduler().runTaskTimer(this, Effect::updateIndicators, 0L, 2L);
        SpellHud.start();
        fr.dravenleroi.skydefender.game.spells.system.SpellAim.start(); // aperçu de visée des sorts

        resourcePack = new ResourcePackManager(this);
        resourcePack.enable();
        Music.start(this);
        Spawn.startVoidGuard();
        Training.init(this);
        fr.dravenleroi.skydefender.furniture.Furniture.init(this);   // objets 3D (meubles) : catalogue, sièges, import
        BroadcastFrame.start(this);
        fr.dravenleroi.skydefender.game.MarauderMap.start(this); // Carte du Maraudeur en haut à gauche

        // /skydefender (/sd) : posée dans la table des commandes, sans plugin.yml (voir SkyDefenderCommand)
        registerListeners(new fr.dravenleroi.skydefender.command.CraftsMenu(), new fr.dravenleroi.skydefender.command.InfoMenu());
        Safe.run("commande /sd", () -> fr.dravenleroi.skydefender.command.SkyDefenderCommand.register(this));

        // Succès déjà obtenus par les joueurs en ligne (rechargement à chaud) ; les autres à leur connexion
        for (Player p : Bukkit.getOnlinePlayers())
            Achievements.revokeAll(p);

        // Rechargement à chaud : les joueurs déjà là reviennent au lobby de la carte recréée
        for (Player p : Bukkit.getOnlinePlayers()) {
            Spawn.setupLobbyPlayer(p);
            warnAboutConfig(p);
        }
    }

    /** Au démarrage, et après un « /reload » de Minecraft, qui efface les recettes des plugins. */
    void registerRecipes() {
        new Wand().registerRecipe(this);
        fr.dravenleroi.skydefender.game.ores.OreItem.registerRecipes(this);   // poudre de Cheminette, Souvenir heureux, Pierre philosophale
    }

    // ── config.yml ───────────────────────────────────────────────────────────

    /**
     * config.yml mal écrit (tabulation, deux-points oublié…) : Bukkit prend alors les réglages d'origine, et les
     * enregistrer par-dessus ferait perdre ceux de l'hôte. Le fichier est copié à côté, et les opérateurs prévenus.
     */
    private void checkConfig() {
        File file = new File(getDataFolder(), "config.yml");
        Exception error;
        try {
            YamlConfiguration yml = new YamlConfiguration();
            yml.load(file);
            if (!yml.getKeys(false).isEmpty()) return;
            error = new IOException("fichier vide");
        } catch (IOException | InvalidConfigurationException e) {
            error = e;
        }

        // Daté par le fichier : le même n'est copié qu'une fois, même après plusieurs rechargements
        String date = LocalDateTime.ofInstant(Instant.ofEpochMilli(file.lastModified()), ZoneId.systemDefault())
                .format(DateTimeFormatter.ofPattern("yyyy-MM-dd_HH-mm-ss"));
        File copy = new File(getDataFolder(), "config.yml.illisible-" + date);
        try {
            if (!copy.exists()) Files.copy(file.toPath(), copy.toPath());
        } catch (IOException e) {
            getLogger().log(Level.SEVERE, "config.yml est illisible, et n'a pas pu être copié", e);
        }
        configProblem = "config.yml est illisible : les réglages d'origine sont utilisés. Corrigez le fichier et rechargez le "
                + "plugin avant de toucher aux Paramètres (une copie est gardée : " + copy.getName() + ").";
        getLogger().log(Level.SEVERE, configProblem, error);
    }

    public static void warnAboutConfig(Player p) {
        if (inst.configProblem != null && p.isOp()) Msg.error(p, inst.configProblem);
    }

    @Override
    public void saveConfig() {
        try {
            YamlFile.save(getConfig(), new File(getDataFolder(), "config.yml"));
            configProblem = null;   // réglages changés depuis : c'est ce fichier qui vaut désormais
        } catch (IOException e) {
            getLogger().log(Level.SEVERE, "config.yml n'a pas pu être enregistré", e);
        }
    }

    @Override
    public void onDisable() {
        Safe.each("arrêt du plugin",
                () -> fr.dravenleroi.skydefender.command.SkyDefenderCommand.unregister(),
                () -> fr.dravenleroi.skydefender.command.CraftsMenu.closeAll(),
                () -> fr.dravenleroi.skydefender.command.InfoMenu.closeAll(),
                () -> RadialSpellMenu.closeAll(),
                () -> fr.dravenleroi.skydefender.game.spells.system.SpellAim.clearAll(),
                () -> fr.dravenleroi.skydefender.game.spells.system.SpellFx.removeAll(),
                () -> fr.dravenleroi.skydefender.game.spells.Speed.restoreAll(), // ailes de Celeritas -> plastron
                () -> fr.dravenleroi.skydefender.game.spells.Freeze.restoreAll(), // sol gelé par Imobulus -> blocs d'origine
                () -> fr.dravenleroi.skydefender.game.spells.AvadaKedavra.resetAll(), // vie maximale des joueurs maudits
                () -> fr.dravenleroi.skydefender.game.spells.Apparition.restoreAll(), // joueurs en train de disparaître
                () -> Effect.clearAll(),
                () -> Music.stopAll(),
                () -> BroadcastFrame.stop(),
                () -> fr.dravenleroi.skydefender.game.MarauderMap.stop(),
                () -> fr.dravenleroi.skydefender.furniture.Furniture.shutdown(),   // sièges occupés
                () -> EditMode.saveOnShutdown(),   // carte éditée -> modèle
                () -> Training.shutdown(),
                () -> { if (resourcePack != null) resourcePack.disable(); },
                () -> { if (game != null) game.shutdown(); },
                () -> fr.dravenleroi.skydefender.game.Floo.shutdown(),
                () -> fr.dravenleroi.skydefender.game.FlooNetwork.shutdown(),
                () -> fr.dravenleroi.skydefender.game.relics.Relics.shutdown(),
                () -> fr.dravenleroi.skydefender.game.ores.Patronus.clearAll(),
                () -> fr.dravenleroi.skydefender.game.ores.PhilosopherStone.shutdown(),
                () -> fr.dravenleroi.skydefender.game.ores.OreGenerator.shutdown(),
                () -> MapTemplate.shutdown());
    }

    private void registerSpells() {
        List<Spell> spells = List.of(
                new Fireball(),
                new Teleport(),
                new Apparition(),
                new Ventus(),
                new FulgurChaine(),
                new Episkey(),
                new Lumos(),
                new ProtegoMaxima(),
                new Freeze(),
                new AvadaKedavra(),
                new Accio(),
                new Portals(),
                new Switch(),
                new Speed(),
                new Expelliarmus(),
                new Stupefix(),
                new Protego(),
                new Reparo(),
                new Bombarda(),

                new Skyvence()
        );

        for (Spell spell : spells) {
            SpellRegistry.register(spell);

            // Un sort qui écoute des évènements est enregistré avec la même instance
            if (spell instanceof Listener listener)
                registerListeners(listener);
        }
    }

    private void registerListeners(Listener... listeners) {
        for (Listener listener : listeners)
            getServer().getPluginManager().registerEvents(listener, this);
    }
}
