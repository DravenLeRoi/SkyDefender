package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.game.GameManager;
import fr.dravenleroi.skydefender.GameState;
import fr.dravenleroi.skydefender.ScoreboardManager;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.ItemStack;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;

/**
 * « Rejoindre une équipe » : l'illustration de l'ancien pack (fond « teams » de lobby_gui.json),
 * nombre de joueurs écrit dans les pastilles des cartes, halo autour de l'équipe du joueur.
 * Cases : attaquants 1-3 × 0-3, défenseurs 5-7 × 0-3, spectateurs 3-5 × 4-5 (comme avant).
 */
public class TeamsMenu extends LobbyMenu {

    private static final Set<Integer> ATT_SLOTS = Set.of(1, 2, 3, 10, 11, 12, 19, 20, 21, 28, 29, 30);
    private static final Set<Integer> DEF_SLOTS = Set.of(5, 6, 7, 14, 15, 16, 23, 24, 25, 32, 33, 34);
    private static final Set<Integer> SPEC_SLOTS = Set.of(39, 40, 41, 48, 49, 50);

    private static final TextColor RED = TextColor.color(0xFF6B5A);
    private static final TextColor BLUE = TextColor.color(0x7FB8FF);
    private static final TextColor GREY = TextColor.color(0xC3C5C8);

    /** État affiché, pour ne redessiner que lorsqu'il change. */
    private String shown = "";

    public static void openFor(Player p) {
        new TeamsMenu().open(p);
        LobbyGui.sound(p, "ui.menu_open", 1f);
    }

    /** Tâche unique (activation du plugin) : redessine les menus ouverts quand les équipes changent. */
    public static void startRefresher() {
        Bukkit.getScheduler().runTaskTimer(SkyDefender.inst, () -> {
            for (Player p : Bukkit.getOnlinePlayers()) {
                if (p.getOpenInventory().getTopInventory().getHolder() instanceof TeamsMenu menu
                        && !menu.shown.equals(state(p)))
                    menu.open(p);
            }
        }, 10L, 10L);
    }

    private static int maxDef() {
        return SkyDefender.inst.getConfig().getInt("def.max");
    }

    private static boolean defFull() {
        return !GameManager.playtest() && TeamIds.DEFENSEUR.getSize() >= maxDef();
    }

    private static int spectators() {
        int n = 0;
        for (Player ps : Bukkit.getOnlinePlayers())
            if (TeamIds.getTeamOf(ps.getUniqueId()).isEmpty()) n++;
        return n;
    }

    private static String state(Player p) {
        return TeamIds.ATTAQUANT.getSize() + "/" + TeamIds.DEFENSEUR.getSize() + "/" + maxDef() + "/" + spectators()
                + "/" + TeamIds.getTeamOf(p.getUniqueId()).map(Enum::name).orElse("SPEC")
                + "/" + TeamIds.ATTAQUANT.getOnlinePlayers().size() + "/" + TeamIds.DEFENSEUR.getOnlinePlayers().size();
    }

    @Override
    protected Component title(Player p) {
        shown = state(p);
        String chosen = TeamIds.getTeamOf(p.getUniqueId())
                .map(t -> t == TeamIds.ATTAQUANT ? "chosen_att" : "chosen_def").orElse("chosen_spec");
        return LobbyGui.get().title("teams")
                .overlay(chosen)
                .centered(0, 52, String.valueOf(TeamIds.ATTAQUANT.getSize()), RED)
                .centered(0, 124, GameManager.playtest() ? String.valueOf(TeamIds.DEFENSEUR.getSize())
                        : TeamIds.DEFENSEUR.getSize() + "/" + maxDef(), BLUE)
                .centered(6, 88, String.valueOf(spectators()), GREY)
                .build();
    }

    @Override
    protected void fill(Player p, Inventory inv) {
        ItemStack att = card(p, TeamIds.ATTAQUANT);
        ItemStack def = card(p, TeamIds.DEFENSEUR);
        ItemStack spec = spectatorCard(p);
        ATT_SLOTS.forEach(s -> inv.setItem(s, att));
        DEF_SLOTS.forEach(s -> inv.setItem(s, def));
        SPEC_SLOTS.forEach(s -> inv.setItem(s, spec));
    }

    private static ItemStack card(Player p, TeamIds team) {
        boolean mine = team.hasPlayer(p.getUniqueId());
        boolean full = team == TeamIds.DEFENSEUR && defFull();
        List<Component> lore = new ArrayList<>();
        lore.add(Component.text(team == TeamIds.ATTAQUANT
                ? "Volez le drapeau du château : un seul attaquant gagne."
                : "Protégez le drapeau sur l'île du château.", NamedTextColor.GRAY));
        lore.add(Component.empty());
        String count = team == TeamIds.DEFENSEUR && !GameManager.playtest() ? team.getSize() + " / " + maxDef() : String.valueOf(team.getSize());
        lore.add(Component.text("Joueurs : ", NamedTextColor.GRAY).append(Component.text(count, team.color)));
        lore.addAll(members(team.getOnlinePlayers()));
        lore.add(Component.empty());
        if (mine) lore.add(Component.text("✔ Tu fais partie de cette équipe", TextColor.color(0x7CF58A)));
        else if (full) lore.add(Component.text("✖ Équipe complète", TextColor.color(0xFF6B5A)));
        else lore.add(Component.text("▶ Clique pour rejoindre", TextColor.color(0xFFF0A0)));
        String name = team == TeamIds.ATTAQUANT ? "Attaquants" : "Défenseurs";
        return LobbyGui.hidden(Component.text(name, team.color).decorate(TextDecoration.BOLD), lore);
    }

    private static ItemStack spectatorCard(Player p) {
        boolean mine = TeamIds.getTeamOf(p.getUniqueId()).isEmpty();
        List<Component> lore = new ArrayList<>();
        lore.add(Component.text("Regarder la partie sans y jouer.", NamedTextColor.GRAY));
        lore.add(Component.empty());
        List<Player> specs = Bukkit.getOnlinePlayers().stream()
                .filter(ps -> TeamIds.getTeamOf(ps.getUniqueId()).isEmpty()).map(ps -> (Player) ps).toList();
        lore.add(Component.text("Joueurs : ", NamedTextColor.GRAY).append(Component.text(specs.size(), GREY)));
        lore.addAll(members(specs));
        lore.add(Component.empty());
        lore.add(mine ? Component.text("✔ Tu es spectateur", TextColor.color(0x7CF58A))
                : Component.text("▶ Clique pour regarder", TextColor.color(0xFFF0A0)));
        return LobbyGui.hidden(Component.text("Spectateurs", GREY).decorate(TextDecoration.BOLD), lore);
    }

    private static List<Component> members(List<Player> players) {
        List<Component> out = new ArrayList<>();
        int shown = 0;
        for (Player ps : players) {
            if (shown++ == 8) {
                out.add(Component.text("  … et " + (players.size() - 8) + " autres", NamedTextColor.DARK_GRAY));
                break;
            }
            out.add(Component.text("  • " + ps.getName(), NamedTextColor.WHITE));
        }
        return out;
    }

    @Override
    public void click(Player p, InventoryClickEvent e) {
        int slot = e.getSlot();
        TeamIds target;
        if (ATT_SLOTS.contains(slot)) target = TeamIds.ATTAQUANT;
        else if (DEF_SLOTS.contains(slot)) target = TeamIds.DEFENSEUR;
        else if (SPEC_SLOTS.contains(slot)) target = null;
        else return;

        if (SkyDefender.game().is(GameState.STARTING)) {
            fr.dravenleroi.skydefender.Msg.error(p, "Vous ne pouvez pas changer d'équipe au démarrage.");
            LobbyGui.sound(p, "ui.denied", 1f);
            p.closeInventory();
            return;
        }

        TeamIds current = TeamIds.getTeamOf(p.getUniqueId()).orElse(null);
        if (Objects.equals(current, target)) return;

        if (target == TeamIds.DEFENSEUR && defFull()) {
            fr.dravenleroi.skydefender.Msg.error(p, "L'équipe des défenseurs est pleine !");
            LobbyGui.sound(p, "ui.denied", 1f);
            return;
        }

        if (current != null) current.removePlayer(p.getUniqueId());
        if (target != null) {
            target.addPlayer(p.getUniqueId());
            fr.dravenleroi.skydefender.Msg.ok(p, fr.dravenleroi.skydefender.Msg.text("Vous rejoignez les ")
                    .append(Component.text(target == TeamIds.DEFENSEUR ? "Défenseurs" : "Attaquants", target.color)
                            .decorate(net.kyori.adventure.text.format.TextDecoration.BOLD))
                    .append(fr.dravenleroi.skydefender.Msg.text(".")));
        } else {
            fr.dravenleroi.skydefender.Msg.ok(p, fr.dravenleroi.skydefender.Msg.text("Vous rejoignez les ")
                    .append(fr.dravenleroi.skydefender.Msg.muted("spectateurs"))
                    .append(fr.dravenleroi.skydefender.Msg.text(".")));
        }
        LobbyGui.sound(p, "game.team_join", 1f);

        new ScoreboardManager(p).lobbySidebar();
        for (Player ps : Bukkit.getOnlinePlayers())
            new ScoreboardManager(ps).refreshPrefixs();
        open(p);
    }
}
