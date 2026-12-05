package fr.dravenleroi.skydefender.lobby;

import fr.dravenleroi.skydefender.SkyDefender;
import io.papermc.paper.dialog.Dialog;
import io.papermc.paper.registry.data.dialog.ActionButton;
import io.papermc.paper.registry.data.dialog.DialogBase;
import io.papermc.paper.registry.data.dialog.action.DialogAction;
import io.papermc.paper.registry.data.dialog.body.DialogBody;
import io.papermc.paper.registry.data.dialog.type.DialogType;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.event.ClickEvent;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.GameMode;
import org.bukkit.Sound;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.block.Action;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerInteractEvent;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.PlayerInventory;

import java.util.List;

/**
 * Livre des règles du jeu : objet 3D (lobby/rules_book) dans la hotbar du lobby et dans l'inventaire de départ.
 * Clic droit : ouvre le panneau du joueur (/sd info, voir InfoMenu) ; son bouton du wiki propose d'ouvrir wiki-url
 * (config.yml) dans le navigateur du joueur.
 */
public class RulesBook implements Listener {

    private static final String DEFAULT_URL = "https://dravenleroi.github.io/SkyDefender/";
    private static final TextColor TITLE = TextColor.color(0xFFF0A0);
    private static final TextColor LINK = TextColor.color(0x9CC8FF);

    // ── Objet ────────────────────────────────────────────────────────────────

    public static boolean is(ItemStack it) {
        return LobbyItems.RULES.equals(LobbyItems.idOf(it));
    }

    /** Ajoute le livre à l'inventaire de départ : dernière case de la hotbar si elle est libre, sinon n'importe où. */
    public static void give(Player p) {
        PlayerInventory inv = p.getInventory();
        for (ItemStack it : inv.getContents())
            if (is(it)) return;
        ItemStack last = inv.getItem(8);
        if (last == null || last.getType().isAir()) inv.setItem(8, LobbyItems.rulesItem());
        else inv.addItem(LobbyItems.rulesItem());
    }

    @EventHandler(priority = EventPriority.HIGH)
    public void onUse(PlayerInteractEvent e) {
        if (e.getAction() != Action.RIGHT_CLICK_AIR && e.getAction() != Action.RIGHT_CLICK_BLOCK) return;
        if (e.getHand() != EquipmentSlot.HAND || !is(e.getItem())) return;
        e.setCancelled(true);
        if (e.getPlayer().getGameMode() == GameMode.SPECTATOR) return;
        open(e.getPlayer());
    }

    /** Le livre ne se jette pas (Q) : il resterait au sol. */
    @EventHandler
    public void onDrop(PlayerDropItemEvent e) {
        if (is(e.getItemDrop().getItemStack())) e.setCancelled(true);
    }

    /** Un joueur éliminé ne laisse pas son livre au sol. */
    @EventHandler
    public void onDeath(PlayerDeathEvent e) {
        e.getDrops().removeIf(RulesBook::is);
    }

    // ── Wiki ─────────────────────────────────────────────────────────────────

    /** Adresse du wiki (wiki-url de config.yml) ; celle d'origine si elle est vide ou n'est pas un lien https. */
    private static String url() {
        String s = SkyDefender.inst.getConfig().getString("wiki-url", DEFAULT_URL);
        return s != null && s.startsWith("https://") ? s : DEFAULT_URL;
    }

    /** Clic droit avec le livre : le panneau du joueur (crafts, carte, tableau de droite, meubles 3D, wiki). */
    public static void open(Player p) {
        fr.dravenleroi.skydefender.command.InfoMenu.open(p);
    }

    /**
     * Fenêtre du wiki, ouverte depuis le panneau du joueur : un serveur ne peut pas ouvrir une page web sans un clic du
     * joueur sur un lien ou sur un bouton de ce genre de fenêtre.
     */
    @SuppressWarnings("UnstableApiUsage")
    public static void openWiki(Player p) {
        String url = url();
        Dialog dialog = Dialog.create(b -> b.empty()
                .base(DialogBase.builder(Component.text("Règles du jeu", TITLE))
                        .pause(false)
                        .body(List.of(
                                DialogBody.plainMessage(Component.text("Toutes les règles sont sur le wiki.")),
                                DialogBody.plainMessage(Component.text(url, LINK).clickEvent(ClickEvent.openUrl(url)), 320)))
                        .build())
                .type(DialogType.multiAction(List.of(
                        ActionButton.builder(Component.text("Ouvrir le wiki"))
                                .action(DialogAction.staticAction(ClickEvent.openUrl(url))).build()))
                        .exitAction(ActionButton.builder(Component.text("Fermer")).build())
                        .columns(1)
                        .build()));
        p.showDialog(dialog);
        p.playSound(p.getLocation(), Sound.ITEM_BOOK_PAGE_TURN, 1f, 1f);
    }
}
