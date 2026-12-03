package fr.dravenleroi.skydefender;

import com.destroystokyo.paper.event.player.PlayerAdvancementCriterionGrantEvent;
import org.bukkit.Bukkit;
import org.bukkit.advancement.Advancement;
import org.bukkit.advancement.AdvancementProgress;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;

import java.util.Iterator;

/**
 * Pas de succès (achievements) : aucun ne peut être obtenu, et ceux déjà obtenus sont retirés au chargement
 * du plugin et à la connexion. Les déblocages de recettes, qui sont aussi des « advancements », sont gardés.
 */
public class Achievements implements Listener {

    private static boolean isRecipe(Advancement a)
    {
        return a.getKey().getKey().startsWith("recipes/");
    }

    /** Annuler le critère évite à la fois la notification, le message dans le chat et l'onglet des succès. */
    @EventHandler
    public void onCriterion(PlayerAdvancementCriterionGrantEvent e)
    {
        if (!isRecipe(e.getAdvancement())) e.setCancelled(true);
    }

    @EventHandler(priority = EventPriority.LOWEST)
    public void onJoin(PlayerJoinEvent e)
    {
        revokeAll(e.getPlayer());
    }

    public static void revokeAll(Player p)
    {
        for (Iterator<Advancement> it = Bukkit.advancementIterator(); it.hasNext(); ) {
            Advancement a = it.next();
            if (isRecipe(a)) continue;

            AdvancementProgress progress = p.getAdvancementProgress(a);
            for (String criterion : progress.getAwardedCriteria())
                progress.revokeCriteria(criterion);
        }
    }
}
