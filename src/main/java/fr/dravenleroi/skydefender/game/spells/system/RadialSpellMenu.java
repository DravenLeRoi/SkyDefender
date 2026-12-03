package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.game.items.CustomItems;
import fr.dravenleroi.skydefender.game.items.Wand;
import fr.dravenleroi.skydefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Player;
import org.bukkit.entity.TextDisplay;
import org.bukkit.inventory.ItemStack;
import org.bukkit.scheduler.BukkitRunnable;
import org.bukkit.util.Transformation;
import org.bukkit.util.Vector;
import org.joml.AxisAngle4f;
import org.joml.Vector3f;

import java.util.*;

/**
 * Menu radial ouvert en jetant la baguette : les sorts débloqués en grille devant le joueur,
 * le Livre des sorts à sa gauche. On vise une icône, clic droit valide : le sort visé va dans la
 * case active du deck ({@link SpellDeck}). Viser ailleurs et valider ferme le menu sans rien changer.
 *
 * Les icônes portent le modèle skydefender:spell/&lt;id&gt; du pack : dans une ItemDisplay, il
 * s'affiche dans un cadre 3D, doré pour l'icône visée.
 */
public class RadialSpellMenu {

    private static final Map<UUID, RadialSpellMenu> ACTIVE_MENUS = new HashMap<>();

    private static final double ICON_SPACING = 0.9;
    private static final double GRID_DISTANCE = 3.0;
    private static final double SIDE_DISTANCE = 2.5;
    private static final float ICON_SCALE = 0.6f;
    private static final float ICON_SCALE_SELECTED = 0.85f;
    /** Au-delà de cet angle entre le regard et l'icône la plus proche, rien n'est visé. */
    private static final double MAX_AIM_ANGLE = Math.toRadians(14);

    private static final Vector UP = new Vector(0, 1, 0);
    private static final TextColor GOLD = TextColor.color(255, 220, 100);

    private final Player player;
    private final List<Spell> spells;
    private final List<ItemDisplay> icons = new ArrayList<>();
    private final List<TextDisplay> labels = new ArrayList<>();
    private ItemDisplay bookIcon;
    private TextDisplay bookLabel;
    private ItemDisplay closeIcon;
    private TextDisplay closeLabel;
    private TextDisplay header;
    private BukkitRunnable tickTask;

    private Vector fixedForward;
    private Vector fixedRight;
    private int gridCols;
    private int gridRows;

    /** Élément visé : index du sort, BOOK (Livre des sorts, à gauche), CLOSE (fermer, à droite), ou NONE. */
    private static final int NONE = -1, BOOK = -2, CLOSE = -3;
    private int hovered = Integer.MIN_VALUE;

    private RadialSpellMenu(Player player, List<Spell> spells) {
        this.player = player;
        this.spells = spells;
    }

    public static void open(Player player, List<Spell> spells) {
        if (ACTIVE_MENUS.containsKey(player.getUniqueId())) return;

        RadialSpellMenu menu = new RadialSpellMenu(player, spells);
        ACTIVE_MENUS.put(player.getUniqueId(), menu);

        Location eye = player.getEyeLocation();
        menu.fixedForward = eye.getDirection().setY(0).normalize();
        if (!Double.isFinite(menu.fixedForward.getX())) menu.fixedForward = new Vector(0, 0, 1); // regard vertical
        menu.fixedRight = new Vector(-menu.fixedForward.getZ(), 0, menu.fixedForward.getX());

        int count = Math.max(1, spells.size());
        menu.gridCols = (int) Math.ceil(Math.sqrt(count));
        menu.gridRows = (int) Math.ceil((double) count / menu.gridCols);

        menu.spawnDisplays();
        menu.startTicking();

        SpellVisuals.playUi(player, "ui.menu_open", 0.8f, 1f);
    }

    // ── Positions ────────────────────────────────────────────────────────────

    private Location gridIconLocation(Location center, int index) {
        int row = index / gridCols;
        int col = index % gridCols;

        double xOffset = (col - (gridCols - 1) / 2.0) * ICON_SPACING;
        double yOffset = ((gridRows - 1) / 2.0 - row) * ICON_SPACING;

        return center.clone()
                .add(fixedForward.clone().multiply(GRID_DISTANCE))
                .add(fixedRight.clone().multiply(xOffset))
                .add(UP.clone().multiply(yOffset));
    }

    private Location bookIconLocation(Location center) {
        return center.clone().add(fixedRight.clone().multiply(-SIDE_DISTANCE));
    }

    private Location closeIconLocation(Location center) {
        return center.clone().add(fixedRight.clone().multiply(SIDE_DISTANCE));
    }

    private Location headerLocation(Location center) {
        double top = (gridRows - 1) / 2.0 * ICON_SPACING + 0.75;
        return center.clone().add(fixedForward.clone().multiply(GRID_DISTANCE)).add(0, top, 0);
    }

    // ── Spawn ────────────────────────────────────────────────────────────────

    private void spawnDisplays() {
        Location center = player.getEyeLocation();

        for (int i = 0; i < spells.size(); i++) {
            Location iconLoc = gridIconLocation(center, i);
            icons.add(spawnIcon(iconLoc, SpellVisuals.radialIcon(spells.get(i), false)));
            labels.add(spawnLabel(iconLoc.clone().add(0, 0.5, 0), Component.empty()));
        }

        if (spells.isEmpty()) {
            Location loc = gridIconLocation(center, 0);
            icons.add(spawnIcon(loc, SpellVisuals.menuIcon("empty")));
            labels.add(spawnLabel(loc.clone().add(0, 0.5, 0), Component.text("Aucun sort appris")
                    .color(TextColor.color(255, 100, 100)).decoration(TextDecoration.BOLD, true)));
        }

        Location bookLoc = bookIconLocation(center);
        bookIcon = spawnIcon(bookLoc, SpellVisuals.menuIcon("spellbook"));
        bookLabel = spawnLabel(bookLoc.clone().add(0, 0.5, 0), Component.empty());

        // Pas d'icône « fermer » dans le pack : la barrière vanilla
        Location closeLoc = closeIconLocation(center);
        closeIcon = spawnIcon(closeLoc, new ItemStack(Material.BARRIER));
        closeLabel = spawnLabel(closeLoc.clone().add(0, 0.5, 0), Component.empty());

        int slot = SpellDeck.activeSlot(player) + 1;
        header = spawnLabel(headerLocation(center), Component.text("Sort de la case " + slot + "/" + SpellDeck.SIZE)
                .color(TextColor.color(207, 252, 255)).decoration(TextDecoration.BOLD, true));
    }

    private ItemDisplay spawnIcon(Location loc, ItemStack item) {
        ItemDisplay d = player.getWorld().spawn(loc, ItemDisplay.class, display -> {
            display.setItemStack(item);
            display.setBillboard(Display.Billboard.CENTER);
            display.setTransformation(scaled(ICON_SCALE));
            display.setTeleportDuration(2);
            display.setPersistent(false);
            display.setVisibleByDefault(false);
        });
        player.showEntity(SkyDefender.inst, d);
        return d;
    }

    private TextDisplay spawnLabel(Location loc, Component text) {
        TextDisplay d = player.getWorld().spawn(loc, TextDisplay.class, display -> {
            display.text(text);
            display.setBillboard(Display.Billboard.CENTER);
            display.setAlignment(TextDisplay.TextAlignment.CENTER);
            display.setShadowed(true);
            display.setDefaultBackground(false);
            display.setTeleportDuration(2);
            display.setPersistent(false);
            // Cachée à tout le monde dès sa création (y compris aux joueurs qui arrivent ensuite),
            // puis montrée au seul propriétaire du menu
            display.setVisibleByDefault(false);
        });
        player.showEntity(SkyDefender.inst, d);
        return d;
    }

    private static Transformation scaled(float scale) {
        return new Transformation(
                new Vector3f(0, 0, 0),
                new AxisAngle4f(0, 0, 1, 0),
                new Vector3f(scale, scale, scale),
                new AxisAngle4f(0, 0, 1, 0)
        );
    }

    // ── Visée ────────────────────────────────────────────────────────────────

    private void startTicking() {
        tickTask = new BukkitRunnable() {
            @Override
            public void run() {
                // Joueur parti, mort, passé spectateur, changé de monde ou qui a lâché la baguette : menu fermé
                if (!player.isOnline() || player.isDead() || player.getGameMode() == GameMode.SPECTATOR
                        || !player.getWorld().equals(icons.getFirst().getWorld())
                        || !CustomItems.is(player.getInventory().getItemInMainHand(), Wand.class)) {
                    close(false);
                    return;
                }
                repositionAround(player.getEyeLocation());
                setHovered(aimedElement());
            }
        };
        tickTask.runTaskTimer(SkyDefender.inst, 0L, 1L);
    }

    private int aimedElement() {
        Location eye = player.getEyeLocation();
        Vector look = eye.getDirection().normalize();

        double best = MAX_AIM_ANGLE;
        int result = NONE;
        for (int i = 0; i < spells.size(); i++) {
            double angle = look.angle(icons.get(i).getLocation().toVector().subtract(eye.toVector()).normalize());
            if (angle < best) {
                best = angle;
                result = i;
            }
        }
        double bookAngle = look.angle(bookIcon.getLocation().toVector().subtract(eye.toVector()).normalize());
        if (bookAngle < best) {
            best = bookAngle;
            result = BOOK;
        }
        double closeAngle = look.angle(closeIcon.getLocation().toVector().subtract(eye.toVector()).normalize());
        if (closeAngle < best) result = CLOSE;
        return result;
    }

    private void setHovered(int element) {
        if (element == hovered) return;
        int previous = hovered;
        hovered = element;

        if (previous >= 0) {
            icons.get(previous).setItemStack(SpellVisuals.radialIcon(spells.get(previous), false));
            icons.get(previous).setTransformation(scaled(ICON_SCALE));
            labels.get(previous).text(Component.empty());
        } else if (previous == BOOK) {
            bookIcon.setTransformation(scaled(ICON_SCALE));
            bookIcon.setGlowing(false);
            bookLabel.text(Component.empty());
        } else if (previous == CLOSE) {
            closeIcon.setTransformation(scaled(ICON_SCALE));
            closeLabel.text(Component.empty());
        }

        if (element >= 0) {
            Spell spell = spells.get(element);
            icons.get(element).setItemStack(SpellVisuals.radialIcon(spell, true));
            icons.get(element).setTransformation(scaled(ICON_SCALE_SELECTED));

            Component label = Component.text(spell.getName()).color(GOLD).decoration(TextDecoration.BOLD, true);
            int slot = SpellDeck.slotOf(player, spell);
            if (slot >= 0)
                label = label.append(Component.text(" (case " + (slot + 1) + ")")
                        .color(TextColor.color(180, 180, 180)).decoration(TextDecoration.BOLD, false));
            labels.get(element).text(label);
        } else if (element == BOOK) {
            bookIcon.setTransformation(scaled(ICON_SCALE_SELECTED));
            bookIcon.setGlowing(true);
            bookLabel.text(Component.text("Livre des sorts").color(GOLD).decoration(TextDecoration.BOLD, true));
        } else if (element == CLOSE) {
            closeIcon.setTransformation(scaled(ICON_SCALE_SELECTED));
            closeLabel.text(Component.text("Fermer").color(TextColor.color(255, 120, 120)).decoration(TextDecoration.BOLD, true));
        }

        if (element != NONE) SpellVisuals.playUi(player, "ui.menu_select", 0.5f, 1f);
    }

    private void repositionAround(Location center) {
        for (int i = 0; i < icons.size(); i++) {
            Location iconLoc = gridIconLocation(center, i);
            icons.get(i).teleport(iconLoc);
            labels.get(i).teleport(iconLoc.clone().add(0, 0.5, 0));
        }
        Location bookLoc = bookIconLocation(center);
        bookIcon.teleport(bookLoc);
        bookLabel.teleport(bookLoc.clone().add(0, 0.5, 0));
        Location closeLoc = closeIconLocation(center);
        closeIcon.teleport(closeLoc);
        closeLabel.teleport(closeLoc.clone().add(0, 0.5, 0));
        header.teleport(headerLocation(center));
    }

    // ── Fermeture ────────────────────────────────────────────────────────────

    /** Ferme le menu ; si {@code apply}, applique l'élément visé (sort ou Livre des sorts). */
    private void close(boolean apply) {
        tickTask.cancel();
        icons.forEach(Entity::remove);
        labels.forEach(Entity::remove);
        bookIcon.remove();
        bookLabel.remove();
        closeIcon.remove();
        closeLabel.remove();
        header.remove();
        ACTIVE_MENUS.remove(player.getUniqueId());

        if (!player.isOnline()) return;

        if (apply && hovered == BOOK) {
            SpellBook.open(player);
        } else if (apply && hovered >= 0) {
            Spell spell = spells.get(hovered);
            SpellDeck.pickForActiveSlot(player, spell);
            SpellVisuals.playUi(player, "ui.menu_confirm");
            SpellHud.flash(player, Component.text("Case " + (SpellDeck.activeSlot(player) + 1) + " : ")
                    .color(TextColor.color(200, 255, 198))
                    .append(Component.text(spell.getName()).color(TextColor.color(207, 252, 255))));
        }
    }

    public static boolean hasOpenMenu(Player player) {
        return ACTIVE_MENUS.containsKey(player.getUniqueId());
    }

    /** Valide la sélection en cours (clic droit pendant que le menu est ouvert). */
    public static void confirm(Player player) {
        RadialSpellMenu menu = ACTIVE_MENUS.get(player.getUniqueId());
        if (menu != null) menu.close(true);
    }

    /** Ferme le menu de ce joueur sans rien appliquer. */
    public static void close(Player player) {
        RadialSpellMenu menu = ACTIVE_MENUS.get(player.getUniqueId());
        if (menu != null) menu.close(false);
    }

    /** Ferme tous les menus ouverts sans rien appliquer (arrêt du plugin, fin de partie). */
    public static void closeAll() {
        for (RadialSpellMenu menu : new ArrayList<>(ACTIVE_MENUS.values())) menu.close(false);
    }
}
