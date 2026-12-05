package fr.dravenleroi.skydefender.command;

import fr.dravenleroi.skydefender.GameSounds;
import fr.dravenleroi.skydefender.HudPrefs;
import fr.dravenleroi.skydefender.ScoreboardManager;
import fr.dravenleroi.skydefender.Msg;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import fr.dravenleroi.skydefender.game.Borders;
import fr.dravenleroi.skydefender.game.Deathmatch;
import fr.dravenleroi.skydefender.game.Flag;
import fr.dravenleroi.skydefender.game.GameLoop;
import fr.dravenleroi.skydefender.game.Graveyard;
import fr.dravenleroi.skydefender.game.RespawnScreen;
import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.game.effects.Effect;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.game.ores.OreBlock;
import fr.dravenleroi.skydefender.game.ores.OreItem;
import fr.dravenleroi.skydefender.game.ores.PhilosopherStone;
import fr.dravenleroi.skydefender.lobby.LaunchGame;
import fr.dravenleroi.skydefender.lobby.RulesBook;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Sound;
import org.bukkit.command.Command;
import org.bukkit.command.CommandMap;
import org.bukkit.command.CommandSender;
import org.bukkit.command.PluginIdentifiableCommand;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.plugin.Plugin;
import org.bukkit.potion.PotionEffect;
import org.bukkit.potion.PotionEffectType;
import org.jetbrains.annotations.NotNull;

import java.util.ArrayList;
import fr.dravenleroi.skydefender.game.relics.Relic;
import fr.dravenleroi.skydefender.game.relics.Relics;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.IntFunction;

/**
 * /skydefender (alias /sd). Ni plugin.yml ni Brigadier : la commande est posée dans la table des commandes au démarrage
 * et retirée à l'arrêt, pour que « pm reload » n'ait rien à défaire (voir {@link #register} et {@link #unregister}).
 *
 * Pour tous : info (panneau du joueur, aussi ouvert par le livre des règles), craft (menu des crafts du plugin), sidebar et map (masquer ou remettre le tableau de droite, la carte). Opérateurs (ou permission skydefender.admin) : give, revive, addlife, deathmatch,
 * pvp, bordure.
 */
public final class SkyDefenderCommand extends Command implements PluginIdentifiableCommand {

    private static final String ADMIN = "skydefender.admin";
    private static final int MAX_GIVE = 64 * 36;

    /** Objets de /sd give, dans l'ordre de la complétion. */
    private static final Map<String, IntFunction<ItemStack>> ITEMS = new LinkedHashMap<>();

    static {
        ITEMS.put("baguette", n -> {
            ItemStack wand = new Wand().get();
            wand.setAmount(n);
            return wand;
        });
        Map<OreItem, String> names = Map.of(
                OreItem.FLOO_FRAGMENT, "fragment_cheminette",
                OreItem.FLOO_POWDER, "poudre_cheminette",
                OreItem.PATRONUS_CRYSTAL, "cristal_patronus",
                OreItem.HAPPY_MEMORY, "souvenir_heureux",
                OreItem.PHILOSOPHER_SHARD, "eclat_philosophale",
                OreItem.PHILOSOPHER_STONE, "pierre_philosophale");
        for (OreItem o : OreItem.values())
            ITEMS.put(names.getOrDefault(o, o.id()), o::create);
        for (OreBlock b : OreBlock.values())
            ITEMS.put(b.id, b::create);
    }

    private static SkyDefenderCommand instance;

    private final Plugin plugin;

    private SkyDefenderCommand(Plugin plugin) {
        super("skydefender", "Commandes de SkyDefender", "/sd craft", List.of("sd"));
        this.plugin = plugin;
    }

    @Override
    public @NotNull Plugin getPlugin() {
        return plugin;
    }

    // ── Enregistrement ───────────────────────────────────────────────────────

    public static void register(Plugin plugin) {
        unregister();   // ancienne instance laissée par un arrêt interrompu
        instance = new SkyDefenderCommand(plugin);
        // Une version précédente du plugin a pu laisser ses noms dans la table (sinon /sd resterait l'ancienne commande)
        Map<String, Command> known = Bukkit.getCommandMap().getKnownCommands();
        List<String> labels = new ArrayList<>(instance.getAliases());
        labels.add(0, instance.getName());
        for (String label : labels)
            for (String key : List.of(label, "skydefender:" + label)) {
                Command old = Bukkit.getCommandMap().getCommand(key);
                if (old != null && (old.getClass().getName().equals(SkyDefenderCommand.class.getName())
                        || (old instanceof PluginIdentifiableCommand pc && pc.getPlugin().getName().equals(plugin.getName()))))
                    known.remove(key);
            }
        Bukkit.getCommandMap().register("skydefender", instance);
        sync();
    }

    public static void unregister() {
        if (instance == null) return;
        CommandMap map = Bukkit.getCommandMap();
        Map<String, Command> known = map.getKnownCommands();
        // Noms écrits en clair : Paper donne aux alias, dans keySet(), le nom de la commande principale
        List<String> keys = new ArrayList<>();
        List<String> labels = new ArrayList<>(instance.getAliases());
        labels.add(0, instance.getName());
        for (String label : labels) {
            keys.add(label);
            keys.add("skydefender:" + label);
        }
        for (String key : keys) known.remove(key);
        instance.unregister(map);
        if (map.getCommand("sd") == instance || map.getCommand("skydefender") == instance)
            SkyDefender.inst.getLogger().warning("La commande /sd n'a pas pu être retirée entièrement (clés : " + keys + ").");
        instance = null;
        sync();
    }

    /** Liste des commandes renvoyée aux clients (complétion, couleur de la commande tapée). */
    private static void sync() {
        try {
            Bukkit.getServer().getClass().getMethod("syncCommands").invoke(Bukkit.getServer());
        } catch (ReflectiveOperationException | RuntimeException e) {
            SkyDefender.inst.getLogger().fine("syncCommands indisponible : " + e);
        }
        for (Player p : Bukkit.getOnlinePlayers()) p.updateCommands();
    }

    // ── Exécution ────────────────────────────────────────────────────────────

    private static boolean admin(CommandSender s) {
        return s.hasPermission(ADMIN);
    }

    @Override
    public boolean execute(@NotNull CommandSender sender, @NotNull String label, @NotNull String[] args) {
        String sub = args.length == 0 ? "aide" : args[0].toLowerCase(Locale.ROOT);
        if (sub.equals("craft") || sub.equals("crafts")) {
            if (sender instanceof Player p) CraftsMenu.open(p);
            else Msg.error(sender, "Le menu des crafts s'ouvre en jeu.");
            return true;
        }
        if (sub.equals("info") || sub.equals("infos")) {
            if (sender instanceof Player p) InfoMenu.open(p);
            else Msg.error(sender, "Le panneau s'ouvre en jeu.");
            return true;
        }
        if (sub.equals("sidebar") || sub.equals("map") || sub.equals("carte")) {
            if (sender instanceof Player p) toggleHud(p, sub.equals("sidebar") ? HudPrefs.SIDEBAR : HudPrefs.MAP);
            else Msg.error(sender, "Cette commande s'utilise en jeu.");
            return true;
        }
        if (sub.equals("aide") || sub.equals("help")) {
            help(sender, label);
            return true;
        }
        if (!admin(sender)) {
            Msg.error(sender, "Cette commande est réservée aux organisateurs. Pour tous : /" + label + " info, craft, sidebar, map.");
            return true;
        }
        switch (sub) {
            case "give" -> give(sender, args);
            case "revive" -> revive(sender, args);
            case "addlife" -> addLife(sender, args);
            case "pvp" -> pvp(sender);
            case "bordure", "border" -> border(sender);
            case "deathmatch", "dm" -> deathmatch(sender);
            default -> help(sender, label);
        }
        return true;
    }

    private static void help(CommandSender s, String label) {
        String c = "/" + label;
        s.sendMessage(Msg.rule());
        s.sendMessage(Msg.hl(c + " info").append(Msg.muted(" : votre panneau (crafts, carte, tableau, meubles 3D, wiki)")));
        s.sendMessage(Msg.hl(c + " craft").append(Msg.muted(" : les crafts du plugin")));
        s.sendMessage(Msg.hl(c + " sidebar").append(Msg.muted(" : masque ou remet le tableau de droite")));
        s.sendMessage(Msg.hl(c + " map").append(Msg.muted(" : masque ou remet la Carte du Maraudeur")));
        if (admin(s)) {
            s.sendMessage(Msg.hl(c + " give [joueur] <objet> [quantité]").append(Msg.muted(" : baguette, minerais, blocs de minerai, Reliques de la Mort (en partie)")));
            s.sendMessage(Msg.hl(c + " revive <joueur>").append(Msg.muted(" : ramène un éliminé là où il est mort")));
            s.sendMessage(Msg.hl(c + " addlife <défenseur> [nombre]").append(Msg.muted(" : vies en plus pour un défenseur")));
            s.sendMessage(Msg.hl(c + " pvp").append(Msg.muted(" : active le PvP maintenant")));
            s.sendMessage(Msg.hl(c + " bordure").append(Msg.muted(" : la bordure commence à se réduire maintenant")));
            s.sendMessage(Msg.hl(c + " deathmatch").append(Msg.muted(" : le deathmatch commence maintenant")));
        }
        s.sendMessage(Msg.rule());
    }

    // ── sidebar, map (pour tous) ─────────────────────────────────────────────

    private static void toggleHud(Player p, HudPrefs what) {
        boolean shown = what.toggle(p);
        if (what == HudPrefs.SIDEBAR) {
            ScoreboardManager.applyVisibility(p);
            Msg.ok(p, shown ? "Tableau de droite affiché." : "Tableau de droite masqué. /sd sidebar pour le remettre.");
        } else
            Msg.ok(p, shown ? "Carte du Maraudeur affichée."
                    : "Carte du Maraudeur masquée. /sd map pour la remettre.");
    }

    /** Reliques de la Mort de /sd give : uniques, données seulement pendant une partie (voir Relics.give). */
    private static final Map<String, Relic> RELICS = new LinkedHashMap<>();

    static {
        RELICS.put("baguette_sureau", Relic.ELDER_WAND);
        RELICS.put("pierre_resurrection", Relic.RESURRECTION_STONE);
        RELICS.put("cape_invisibilite", Relic.INVISIBILITY_CLOAK);
    }

    /** Tout ce que /sd give sait donner, dans l'ordre de la complétion. */
    private static List<String> givable() {
        List<String> all = new ArrayList<>(ITEMS.keySet());
        all.addAll(RELICS.keySet());
        return all;
    }

    private static boolean isGivable(String name) {
        String n = name.toLowerCase(Locale.ROOT);
        return ITEMS.containsKey(n) || RELICS.containsKey(n);
    }

    // ── give ─────────────────────────────────────────────────────────────────

    private static void give(CommandSender sender, String[] args) {
        // /sd give <objet> [quantité] (à soi) ou /sd give <joueur|@a> <objet> [quantité]
        int i = 1;
        List<Player> targets;
        if (args.length > 1 && isGivable(args[1])) {
            if (!(sender instanceof Player p)) {
                Msg.error(sender, "Précisez le joueur : /sd give <joueur> <objet> [quantité].");
                return;
            }
            targets = List.of(p);
        } else {
            if (args.length < 3) {
                Msg.error(sender, "Usage : /sd give [joueur] <objet> [quantité]. Objets : " + String.join(", ", givable()) + ".");
                return;
            }
            targets = players(sender, args[1]);
            if (targets == null) return;
            i = 2;
        }

        Relic relic = RELICS.get(args[i].toLowerCase(Locale.ROOT));
        if (relic != null) {
            // une relique est unique : un seul joueur, pas de quantité ; elle quitte son coffre, le sol ou son porteur
            if (targets.size() != 1) {
                Msg.error(sender, "Une relique est unique : donnez-la à un seul joueur.");
                return;
            }
            String blocker = Relics.give(relic, targets.get(0));
            if (blocker != null) Msg.error(sender, blocker);
            else Msg.ok(sender, Msg.text("Donné : ").append(Msg.hl(relic.displayName()))
                    .append(Msg.text(" à " + targets.get(0).getName() + ".")));
            return;
        }

        IntFunction<ItemStack> item = ITEMS.get(args[i].toLowerCase(Locale.ROOT));
        if (item == null) {
            Msg.error(sender, "Objet inconnu : " + args[i] + ". Objets : " + String.join(", ", givable()) + ".");
            return;
        }
        int amount = 1;
        if (args.length > i + 1) {
            Integer n = number(sender, args[i + 1], 1, MAX_GIVE);
            if (n == null) return;
            amount = n;
        }

        for (Player t : targets) {
            int left = amount;
            while (left > 0) {
                ItemStack stack = item.apply(1);
                int size = Math.min(left, stack.getMaxStackSize());
                stack.setAmount(size);
                left -= size;
                t.getInventory().addItem(stack).values().forEach(rest -> t.getWorld().dropItem(t.getLocation(), rest));
            }
        }
        String who = targets.size() == 1 ? targets.get(0).getName() : targets.size() + " joueurs";
        Msg.ok(sender, Msg.text("Donné : ").append(Msg.hl(amount + " × " + args[i].toLowerCase(Locale.ROOT)))
                .append(Msg.text(" à " + who + ".")));
    }

    // ── revive ───────────────────────────────────────────────────────────────

    private static void revive(CommandSender sender, String[] args) {
        if (!playing(sender)) return;
        if (args.length < 2) {
            Msg.error(sender, "Usage : /sd revive <joueur>.");
            return;
        }
        Player p = Bukkit.getPlayerExact(args[1]);
        if (p == null) {
            Msg.error(sender, args[1] + " n'est pas connecté.");
            return;
        }
        Stats s = SkyDefender.game().stats().get(p.getUniqueId());
        boolean defender = TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId());
        if (s == null || (!defender && !TeamIds.ATTAQUANT.hasPlayer(p.getUniqueId()))) {
            Msg.error(sender, p.getName() + " ne joue pas cette partie.");
            return;
        }
        if (s.lives > 0) {
            Msg.error(sender, p.getName() + " n'est pas éliminé" + (defender ? " : /sd addlife pour lui donner des vies." : "."));
            return;
        }
        if (p.isDead() || PhilosopherStone.isReviving(p) || RespawnScreen.isWaiting(p)) {
            Msg.error(sender, p.getName() + " est en train de mourir ou de revenir : réessayez dans quelques secondes.");
            return;
        }

        if (!defender) Graveyard.forget(p);   // pas de copie d'équipement : ce n'est pas le cimetière
        Location at = deathPlace(s.deathPlace, defender);
        bringBack(p, s, at);
        Flag.refreshSight();   // un attaquant qui pouvait être ramené ne voyait plus le drapeau

        Msg.announceAll(Msg.Tag.GAME, Component.text(p.getName() + " revient dans la partie !", Msg.GOLD).decorate(TextDecoration.BOLD),
                Msg.text("Ramené par l'organisateur, là où il est tombé."));
        GameSounds.playAll("ores.philosopher_revive", Sound.ITEM_TOTEM_USE, 0.8f, 0.8f);
        Msg.ok(sender, p.getName() + " est revenu là où il est mort (1 vie, protégé " + REVIVE_SECONDS + " s).");
    }

    /** Résistance 2 et Résistance au feu après /sd revive (seulement par la commande, pas au cimetière). */
    private static final int REVIVE_SECONDS = 15;

    /**
     * Là où le joueur est mort ; tombé dans le vide (ou sous la carte), le sol sûr le plus proche. Sans lieu de mort connu
     * dans la partie : le point de retour des défenseurs, ou une place d'attaquant.
     */
    private static Location deathPlace(Location l, boolean defender) {
        org.bukkit.World w = SkyDefender.map().world();
        if (l == null || !w.equals(l.getWorld()))
            return defender ? SkyDefender.map().defenderSpawn() : LaunchGame.attackerPlace();
        l = l.clone();
        org.bukkit.block.Block b = w.getBlockAt(l.getBlockX(), Math.max(l.getBlockY(), w.getMinHeight()), l.getBlockZ());
        while (b.isPassable() && !b.isLiquid() && b.getY() > w.getMinHeight()) b = b.getRelative(0, -1, 0);
        boolean floor = !b.isPassable() || b.isLiquid();
        if (l.getY() < w.getMinHeight() + 1 || !floor) return Borders.safeGround(l);
        return l;
    }

    /** Une vie, à {@code at}, avec le seul livre des règles (ses affaires sont restées où il est mort). */
    private static void bringBack(Player p, Stats s, Location at) {
        s.lives = 1;
        s.lastHitBy = null;
        s.offlineSince = 0;

        p.closeInventory();
        p.setSpectatorTarget(null);
        Effect.removeAll(p);
        p.clearActivePotionEffects();
        p.getInventory().clear();   // boussole du spectateur
        p.setGameMode(GameMode.SURVIVAL);
        p.setInvulnerable(false);
        p.setFallDistance(0);
        p.setFireTicks(0);
        p.setFoodLevel(20);
        p.setSaturation(5);
        p.teleport(at);
        RulesBook.give(p);
        p.setHealth(p.getMaxHealth());
        p.addPotionEffect(new PotionEffect(PotionEffectType.RESISTANCE, REVIVE_SECONDS * 20, 1, false, true, true));
        p.addPotionEffect(new PotionEffect(PotionEffectType.FIRE_RESISTANCE, REVIVE_SECONDS * 20, 0, false, true, true));
        Msg.send(p, Msg.Tag.GAME, Msg.text("L'organisateur vous a ramené là où vous êtes tombé : il vous reste ")
                .append(Msg.hl("1 vie")).append(Msg.text(". "))
                .append(Msg.muted("Résistance 2 et Résistance au feu pendant " + REVIVE_SECONDS + " s.")));
    }

    // ── addlife ──────────────────────────────────────────────────────────────

    private static void addLife(CommandSender sender, String[] args) {
        if (!playing(sender)) return;
        if (args.length < 2) {
            Msg.error(sender, "Usage : /sd addlife <défenseur> [nombre].");
            return;
        }
        Player p = Bukkit.getPlayerExact(args[1]);
        if (p == null) {
            Msg.error(sender, args[1] + " n'est pas connecté.");
            return;
        }
        Stats s = SkyDefender.game().stats().get(p.getUniqueId());
        if (s == null || !TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId())) {
            Msg.error(sender, p.getName() + " n'est pas un défenseur de cette partie.");
            return;
        }
        if (s.lives <= 0) {
            Msg.error(sender, p.getName() + " est éliminé : /sd revive " + p.getName() + " d'abord.");
            return;
        }
        int n = 1;
        if (args.length > 2) {
            Integer v = number(sender, args[2], 1, 100);
            if (v == null) return;
            n = v;
        }
        s.lives += n;
        String lives = s.lives + (s.lives > 1 ? " vies" : " vie");
        Msg.send(p, Msg.Tag.GAME, Msg.text("L'organisateur vous donne ").append(Msg.hl("+" + n + (n > 1 ? " vies" : " vie")))
                .append(Msg.text(" : il vous en reste ")).append(Msg.hl(lives)).append(Msg.text(".")));
        Msg.ok(sender, p.getName() + " a maintenant " + lives + ".");
        if (Deathmatch.isActive())
            Msg.warn(sender, "Deathmatch en cours : d'habitude il n'y a plus de vie bonus.");
    }

    // ── pvp, bordure ─────────────────────────────────────────────────────────

    private static void pvp(CommandSender sender) {
        if (!playing(sender)) return;
        if (SkyDefender.game().isPvp()) {
            Msg.error(sender, "Le PvP est déjà activé.");
            return;
        }
        if (GameLoop.forcePvp()) Msg.ok(sender, "Le PvP s'active maintenant.");
        else Msg.error(sender, "La partie n'a pas encore démarré.");
    }

    private static void border(CommandSender sender) {
        if (!playing(sender)) return;
        if (!GameLoop.borderEnabled()) {
            Msg.error(sender, "La bordure est désactivée pour cette partie (Paramètres) : elle reste fixe.");
            return;
        }
        if (SkyDefender.game().isBorderShrinking()) {
            Msg.error(sender, "La bordure se réduit déjà.");
            return;
        }
        if (GameLoop.forceBorder()) Msg.ok(sender, "La bordure commence à se réduire maintenant.");
        else Msg.error(sender, "La partie n'a pas encore démarré.");
    }

    private static void deathmatch(CommandSender sender) {
        if (!playing(sender)) return;
        if (!Deathmatch.enabled()) {
            Msg.error(sender, "Le deathmatch est désactivé pour cette partie (Paramètres).");
            return;
        }
        if (Deathmatch.isActive()) {
            Msg.error(sender, "Le deathmatch a déjà commencé.");
            return;
        }
        // Pas de deathmatch sans PvP : le bouclier du château empêcherait encore les attaquants de monter
        boolean pvp = !SkyDefender.game().isPvp() && GameLoop.forcePvp();
        if (Deathmatch.force()) Msg.ok(sender, "Le deathmatch commence maintenant" + (pvp ? ", et le PvP avec lui." : "."));
        else Msg.error(sender, "Le deathmatch n'a pas pu être lancé.");
    }

    // ── Aides ────────────────────────────────────────────────────────────────

    private static boolean playing(CommandSender sender) {
        if (SkyDefender.game().isPlaying()) return true;
        Msg.error(sender, "Aucune partie en cours.");
        return false;
    }

    /** Un joueur, ou tous avec @a ; null (message envoyé) si personne. */
    private static List<Player> players(CommandSender sender, String name) {
        if (name.equalsIgnoreCase("@a")) return new ArrayList<>(Bukkit.getOnlinePlayers());
        if (name.equalsIgnoreCase("@s") && sender instanceof Player p) return List.of(p);
        Player p = Bukkit.getPlayerExact(name);
        if (p != null) return List.of(p);
        Msg.error(sender, name + " n'est pas connecté.");
        return null;
    }

    private static Integer number(CommandSender sender, String s, int min, int max) {
        try {
            int n = Integer.parseInt(s);
            if (n >= min && n <= max) return n;
        } catch (NumberFormatException ignored) {
        }
        Msg.error(sender, "Nombre attendu entre " + min + " et " + max + " : " + s + ".");
        return null;
    }

    // ── Complétion ───────────────────────────────────────────────────────────

    @Override
    public @NotNull List<String> tabComplete(@NotNull CommandSender sender, @NotNull String alias, @NotNull String[] args) {
        List<String> out = new ArrayList<>();
        boolean admin = admin(sender);
        if (args.length == 1) {
            out.addAll(List.of("info", "craft", "sidebar", "map"));
            if (admin) out.addAll(List.of("give", "revive", "addlife", "pvp", "bordure", "deathmatch"));
        } else if (admin) {
            String sub = args[0].toLowerCase(Locale.ROOT);
            int n = args.length;
            switch (sub) {
                case "give" -> {
                    if (n == 2) {
                        out.addAll(givable());
                        out.add("@a");
                        out.addAll(names(null));
                    } else if (n == 3 && !isGivable(args[1])) out.addAll(givable());
                }
                case "revive" -> {
                    if (n == 2) out.addAll(names(p -> {
                        Stats s = SkyDefender.game().stats().get(p.getUniqueId());
                        return s != null && s.lives <= 0;
                    }));
                }
                case "addlife" -> {
                    if (n == 2) out.addAll(names(p -> TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId())));
                    else if (n == 3) out.addAll(List.of("1", "2", "3"));
                }
                default -> { }
            }
        }
        String last = args.length == 0 ? "" : args[args.length - 1].toLowerCase(Locale.ROOT);
        out.removeIf(s -> !s.toLowerCase(Locale.ROOT).startsWith(last));
        return out;
    }

    private static List<String> names(java.util.function.Predicate<Player> keep) {
        List<String> out = new ArrayList<>();
        for (Player p : Bukkit.getOnlinePlayers())
            if (keep == null || keep.test(p)) out.add(p.getName());
        return out;
    }
}
