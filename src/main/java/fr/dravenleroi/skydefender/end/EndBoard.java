package fr.dravenleroi.skydefender.end;

import fr.dravenleroi.skydefender.end.EndHonors.Honor;
import fr.dravenleroi.skydefender.game.spells.system.SpellVisuals;
import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.lobby.LobbyGui;
import fr.dravenleroi.skydefender.TeamIds;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.Material;
import org.bukkit.OfflinePlayer;
import org.bukkit.entity.Player;
import org.bukkit.inventory.Inventory;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.inventory.ItemFlag;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.SkullMeta;
import org.jetbrains.annotations.NotNull;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Tableau des scores de fin de partie : un coffre de 6 rangées dont le titre dessine le fond
 * (voir EndGui), une page par camp (8 joueurs par page). Les lignes 6 à 8 et la barre d'action
 * sont l'inventaire du joueur lui-même, rempli pendant l'écran de fin.
 */
public final class EndBoard {

    private static final TextColor GOLD = TextColor.color(255, 240, 160);
    private static final TextColor LABEL = TextColor.color(170, 180, 210);
    private static final TextColor VALUE = NamedTextColor.WHITE;
    private static final int[] HONOR_SLOTS = {1, 2, 6, 7, 3};
    public static final int SLOT_PREV = 0, SLOT_BOARD = 4, SLOT_NEXT = 8;

    /** {@code won} : page du camp gagnant, ou de l'attaquant seul vainqueur. */
    private record Page(TeamIds team, List<UUID> players, boolean won) {}

    /** Coffre ouvert par un joueur : sert à reconnaître le menu. */
    public static final class View implements InventoryHolder {
        private Inventory inventory;

        @Override
        public @NotNull Inventory getInventory() {
            return inventory;
        }
    }

    private static EndBoard current;

    /** Attaquant seul vainqueur, ou null si les défenseurs ont gagné. */
    private final UUID solo;
    private final Map<UUID, Stats> stats;
    private final Map<UUID, String> names = new HashMap<>();
    private final Map<Honor, UUID> honors;
    private final List<Page> pages = new ArrayList<>();
    private final Map<UUID, Integer> pageOf = new HashMap<>();

    private EndBoard(TeamIds winner, UUID solo, Map<UUID, Stats> stats, Map<Honor, UUID> honors) {
        this.solo = solo;
        this.stats = new HashMap<>(stats);
        this.honors = new EnumMap<>(honors);
        stats.forEach((u, s) -> names.put(u, s.getName()));

        int perPage = EndGui.get().lines();
        List<TeamIds> order = new ArrayList<>(List.of(winner));
        for (TeamIds t : TeamIds.values()) if (t != winner) order.add(t);
        // Le seul vainqueur a sa propre page VICTOIRE ; les autres attaquants sont en DÉFAITE
        if (solo != null) pages.add(new Page(winner, List.of(solo), true));
        for (TeamIds team : order) {
            List<UUID> members = new ArrayList<>(team.getPlayers());
            members.removeIf(u -> !this.stats.containsKey(u) || u.equals(solo));
            boolean won = solo == null && team == winner;
            members.sort(Comparator.comparingDouble((UUID u) -> EndHonors.score(this.stats.get(u))).reversed());
            if (members.isEmpty()) {
                if (solo == null || team != winner) pages.add(new Page(team, List.of(), won));
                continue;
            }
            for (int i = 0; i < members.size(); i += perPage)
                pages.add(new Page(team, members.subList(i, Math.min(members.size(), i + perPage)), won));
        }
    }

    // ── Cycle de vie ─────────────────────────────────────────────────────────

    public static EndBoard start(TeamIds winner, UUID solo, Map<UUID, Stats> stats, Map<Honor, UUID> honors) {
        current = new EndBoard(winner, solo, stats, honors);
        return current;
    }

    public static EndBoard current() {
        return current;
    }

    public static void stop() {
        if (current == null) return;
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (p.getOpenInventory().getTopInventory().getHolder() instanceof View) p.closeInventory();
            p.getInventory().clear();
        }
        current = null;
    }

    public static boolean isBoard(Inventory inv) {
        return inv != null && inv.getHolder() instanceof View;
    }

    // ── Affichage ────────────────────────────────────────────────────────────

    /** Ouvre le tableau au joueur, sur sa page courante (par défaut : son camp, sinon la première). */
    public void open(Player p) {
        int page = pageOf.computeIfAbsent(p.getUniqueId(), u -> defaultPage(u));
        Page pg = pages.get(page);
        View view = new View();
        Inventory inv = Bukkit.createInventory(view, 54, title(pg));
        view.inventory = inv;
        // Les icônes des colonnes sont peintes sur le fond : un objet invisible par-dessus les explique au survol
        inv.setItem(5, hint("Éliminations", "Épée : joueurs éliminés"));
        inv.setItem(6, hint("Morts", "Crâne : nombre de morts"));
        inv.setItem(7, hint("Dégâts infligés", "Cœur : dégâts faits aux autres joueurs,", "comptés en cœurs"));
        inv.setItem(8, hint("Sort favori", "Baguette : le sort le plus lancé"));

        PlayerInventory pinv = p.getInventory();
        pinv.clear();
        for (int line = 0; line < EndGui.get().lines(); line++) {
            UUID u = line < pg.players().size() ? pg.players().get(line) : null;
            ItemStack head = u == null ? null : head(u, pg.team());
            ItemStack spell = u == null ? null : spellItem(stats.get(u));
            if (line < 5) {
                inv.setItem((line + 1) * 9, head);
                inv.setItem((line + 1) * 9 + 8, spell);
                if (u != null) statHints(inv, (line + 1) * 9, stats.get(u));
            } else {
                int base = 9 + (line - 5) * 9;
                pinv.setItem(base, head);
                pinv.setItem(base + 8, spell);
                if (u != null) statHints(pinv, base, stats.get(u));
            }
        }
        hotbar(p);
        p.openInventory(inv);
    }

    /** Barre d'action : flèches de page, médailles, parchemin qui rouvre le tableau. */
    public void hotbar(Player p) {
        PlayerInventory pinv = p.getInventory();
        int page = pageOf.getOrDefault(p.getUniqueId(), defaultPage(p.getUniqueId()));
        pinv.setItem(SLOT_PREV, pages.size() > 1 ? item("end/arrow_left", Component.text("Page précédente", GOLD), List.of(pageLabel(page))) : null);
        pinv.setItem(SLOT_NEXT, pages.size() > 1 ? item("end/arrow_right", Component.text("Page suivante", GOLD), List.of(pageLabel(page))) : null);
        Honor[] all = Honor.values();
        for (int i = 0; i < all.length && i < HONOR_SLOTS.length; i++)
            pinv.setItem(HONOR_SLOTS[i], medal(all[i]));
        pinv.setItem(SLOT_BOARD, item("end/board", plain("Tableau des scores", GOLD),
                List.of(plain("Clic droit : rouvrir le tableau", LABEL))));
        pinv.setHeldItemSlot(SLOT_BOARD);
    }

    public void changePage(Player p, int delta) {
        int page = pageOf.getOrDefault(p.getUniqueId(), defaultPage(p.getUniqueId()));
        page = Math.floorMod(page + delta, pages.size());
        pageOf.put(p.getUniqueId(), page);
        open(p);
    }

    private int defaultPage(UUID u) {
        for (int i = 0; i < pages.size(); i++)
            if (pages.get(i).players().contains(u)) return i;
        return 0;
    }

    private Component pageLabel(int page) {
        Page pg = pages.get(page);
        return plain("Page " + (page + 1) + "/" + pages.size() + " : " + teamName(pg.team()), LABEL);
    }

    private static String teamName(TeamIds t) {
        return t == TeamIds.DEFENSEUR ? "Défenseurs" : "Attaquants";
    }

    private static String teamKey(TeamIds t) {
        return t == TeamIds.DEFENSEUR ? "def" : "att";
    }

    private Component title(Page pg) {
        EndGui gui = EndGui.get();
        TextComponent.Builder b = Component.text().append(gui.background(teamKey(pg.team()), pg.won()));
        for (int line = 0; line < pg.players().size(); line++) {
            UUID u = pg.players().get(line);
            Stats s = stats.get(u);
            List<Honor> mine = honorsOf(u);
            int tagsW = mine.size() * gui.tagAdvance + (mine.isEmpty() ? 0 : 2);
            String name = gui.fit(names.getOrDefault(u, "?"), gui.nameMaxX - gui.nameX - tagsW);
            TextColor nameColor = s.lives <= 0 && !pg.won() ? TextColor.color(190, 190, 200) : NamedTextColor.WHITE;
            b.append(gui.text(line, gui.nameX, name, nameColor));
            int x = gui.nameX + gui.width(name) + 3;
            for (Honor h : mine) {
                b.append(gui.tag(h.id, line, x));
                x += gui.tagAdvance;
            }
            String[] values = {String.valueOf(s.kills), String.valueOf(s.deaths), String.valueOf(hearts(s.damageDeals))};
            for (int c = 0; c < values.length && c < gui.statCenters.length; c++)
                b.append(gui.centered(line, gui.statCenters[c], values[c], c == 0 ? GOLD : NamedTextColor.WHITE));
        }
        return b.build();
    }

    private List<Honor> honorsOf(UUID u) {
        List<Honor> l = new ArrayList<>();
        honors.forEach((h, holder) -> { if (holder.equals(u)) l.add(h); });
        return l;
    }

    // ── Objets ───────────────────────────────────────────────────────────────

    private static long hearts(double damage) {
        return Math.round(damage / 2);
    }

    private static Component plain(String s, TextColor c) {
        return Component.text(s, c).decoration(TextDecoration.ITALIC, false);
    }

    private static Component stat(String label, String value) {
        return plain(label + " : ", LABEL).append(Component.text(value, VALUE));
    }

    private static String time(int seconds) {
        return (seconds / 60) + ":" + String.format("%02d", seconds % 60);
    }

    /** Vrai nom du sort (« Boule du Phénix », avec ses accents), d'après son identifiant d'icône. */
    private static String spellName(String iconId) {
        return iconId == null ? "aucun" : SpellVisuals.nameOfIcon(iconId);
    }

    private static ItemStack item(String model, Component name, List<Component> lore) {
        ItemStack it = SpellVisuals.modelItem(model);
        ItemMeta m = it.getItemMeta();
        m.customName(name.decoration(TextDecoration.ITALIC, false));
        m.lore(lore);
        m.addItemFlags(ItemFlag.values());
        m.setMaxStackSize(99);                 // la quantité affiche un nombre (lancers, secondes)
        it.setItemMeta(m);
        return it;
    }

    private static ItemStack hint(String title, String... lines) {
        List<Component> lore = new ArrayList<>();
        for (String l : lines) lore.add(Component.text(l, LABEL));
        return LobbyGui.hidden(Component.text(title, GOLD), lore);
    }

    /** Infobulles des trois valeurs d'une ligne (cases 5 à 7 à partir de {@code base}). */
    private static void statHints(Inventory inv, int base, Stats s) {
        inv.setItem(base + 5, hint("Éliminations : " + s.kills));
        inv.setItem(base + 6, hint("Morts : " + s.deaths));
        inv.setItem(base + 7, hint("Dégâts infligés : " + hearts(s.damageDeals) + " ❤", "Dégâts reçus : " + hearts(s.damageTook) + " ❤"));
    }

    private ItemStack head(UUID u, TeamIds team) {
        Stats s = stats.get(u);
        ItemStack it = new ItemStack(Material.PLAYER_HEAD);
        SkullMeta m = (SkullMeta) it.getItemMeta();
        OfflinePlayer op = Bukkit.getOfflinePlayer(u);
        m.setOwningPlayer(op);
        m.customName(plain(names.getOrDefault(u, "?"), team.color).decorate(TextDecoration.BOLD));
        List<Component> lore = new ArrayList<>();
        List<Honor> mine = honorsOf(u);
        if (u.equals(solo)) lore.add(plain("♛ Seul vainqueur : a pris le drapeau", GOLD));
        for (Honor h : mine) lore.add(plain("★ " + h.title, GOLD));
        if (!mine.isEmpty()) lore.add(Component.empty());
        lore.add(stat("Éliminations", String.valueOf(s.kills)));
        lore.add(stat("Morts", String.valueOf(s.deaths)));
        lore.add(stat("Dégâts infligés", hearts(s.damageDeals) + " ❤"));
        lore.add(stat("Dégâts reçus", hearts(s.damageTook) + " ❤"));
        String fav = s.favoriteSpell();
        lore.add(stat("Sorts lancés", String.valueOf(s.spellsCast())));
        if (fav != null) lore.add(stat("Sort favori", spellName(fav) + " ×" + s.spellCasts.get(fav)));
        if (team == TeamIds.DEFENSEUR || s.secondsNearFlag > 0) lore.add(stat("Près du drapeau", time(s.secondsNearFlag)));
        lore.add(stat("Coffres ouverts", String.valueOf(s.chestsOpened)));
        if (s.arrows > 0) lore.add(stat("Flèches touchées", s.arrows + " (max " + Math.round(s.arrowDistance) + " blocs)"));
        m.lore(lore);
        it.setItemMeta(m);
        return it;
    }

    private ItemStack spellItem(Stats s) {
        String fav = s.favoriteSpell();
        if (fav == null) return null;
        int n = s.spellCasts.get(fav);
        ItemStack it = item("spell/" + fav, plain("Sort favori : " + spellName(fav), GOLD),
                List.of(plain("Lancé " + n + " fois", LABEL)));
        it.setAmount(Math.max(1, Math.min(99, n)));
        return it;
    }

    private ItemStack medal(Honor h) {
        UUID holder = honors.get(h);
        List<Component> lore = new ArrayList<>();
        if (holder == null) lore.add(plain("Personne cette fois-ci", LABEL));
        else {
            Stats s = stats.get(holder);
            lore.add(plain(names.getOrDefault(holder, "?"), NamedTextColor.WHITE).decorate(TextDecoration.BOLD));
            lore.add(plain(h.reason + " : " + honorValue(h, s), LABEL));
        }
        return item("end/medal_" + h.id, plain(h.title, GOLD).decorate(TextDecoration.BOLD), lore);
    }

    static String honorValue(Honor h, Stats s) {
        return switch (h) {
            case MVP -> Math.round(EndHonors.score(s)) + " pts";
            case DUELIST -> s.kills + " élimination" + (s.kills > 1 ? "s" : "");
            case GUARDIAN -> time(s.secondsNearFlag);
            case WIZARD -> s.spellsCast() + " sorts";
            case TRAITOR -> s.betrayals + " attaquant" + (s.betrayals > 1 ? "s" : "");
        };
    }

    // ── Accès ────────────────────────────────────────────────────────────────

    public Map<Honor, UUID> honors() {
        return honors;
    }

    public String nameOf(UUID u) {
        return names.getOrDefault(u, "?");
    }

    public Stats statsOf(UUID u) {
        return stats.get(u);
    }
}
