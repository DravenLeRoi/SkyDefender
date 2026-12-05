package fr.dravenleroi.skydefender.game;

import fr.dravenleroi.skydefender.ToolBox;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.JoinConfiguration;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.entity.Player;

import fr.dravenleroi.skydefender.SkyDefender;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

public class Stats {

    final UUID uuid;
    final String name;
    public int kills = 0;
    /** Attaquants éliminés par ce joueur quand il est lui-même attaquant (titre « Traître ») */
    public int betrayals = 0;
    public int deaths = 0;
    /** Attaquants ramenés au cimetière : chacun a coûté une part de la vie maximale de départ (voir Graveyard) */
    public int revives = 0;
    public int lives = 1;
    public int arrows = 0;
    public double arrowDistance = 0;
    public double damageDeals = 0;
    public double damageTook = 0;
    /** Instant de déconnexion en cours de partie (ms), 0 si le joueur est en ligne */
    public long offlineSince = 0;
    /** Faux tant qu'il n'a pas commencé : parti pendant le lancement, il reçoit tout à son retour */
    public boolean arrived = false;
    /** Dernier adversaire à avoir blessé, poussé ou ensorcelé ce joueur : crédité s'il meurt peu après */
    public UUID lastHitBy;
    public long lastHitAt = 0;
    /** Fin de la protection d'un joueur qui vient de revenir (ms), levée dès qu'il attaque ; 0 si aucune */
    public long protectedUntil = 0;
    /** Lieu de la dernière mort en partie (null si aucune) : /sd revive y ramène le joueur */
    public org.bukkit.Location deathPlace;
    /** Fin de la Force 1 et de la Résistance 2 d'un défenseur qui vient de revenir (ms) : elles durent même s'il attaque */
    public long returnUntil = 0;

    // ── Compteurs de l'écran de fin ─────────────────────────────────────────
    /** Lancers réussis par sort (clé = identifiant d'icône du contrat : « fulgur », « accio »…) */
    public final Map<String, Integer> spellCasts = new HashMap<>();
    /** Secondes passées vivant à moins de {@code FLAG_RADIUS} blocs du drapeau */
    public int secondsNearFlag = 0;
    /** Coffres (et autres conteneurs du monde) différents ouverts */
    public int chestsOpened = 0;
    private final Set<String> openedContainers = new HashSet<>();

    public Stats(UUID uuid, String name)
    {
        this.uuid = uuid;
        this.name = name;
    }

    public String getName()
    {
        return name;
    }

    public UUID getUuid()
    {
        return uuid;
    }

    /** Vrai pendant les quelques secondes qui suivent un retour : aucun sort hostile ne l'atteint. */
    public boolean justReturned()
    {
        long now = System.currentTimeMillis();
        return now < protectedUntil || now < returnUntil;
    }

    /** Total des sorts lancés avec succès. */
    public int spellsCast()
    {
        int total = 0;
        for (int n : spellCasts.values()) total += n;
        return total;
    }

    /** Sort le plus lancé (identifiant d'icône), ou null si aucun sort lancé. */
    public String favoriteSpell()
    {
        return spellCasts.entrySet().stream()
                .max(Map.Entry.comparingByValue())
                .map(Map.Entry::getKey).orElse(null);
    }

    /** Un conteneur du monde est ouvert ; retourne vrai la première fois pour ce bloc. */
    public boolean recordContainer(String blockKey)
    {
        if (!openedContainers.add(blockKey)) return false;
        chestsOpened++;
        return true;
    }

    /** À appeler après un lancer réussi (SpellListener). */
    public static void recordSpell(Player p, String spellIconId)
    {
        if (!SkyDefender.game().isPlaying()) return;
        Stats s = SkyDefender.game().stats().get(p.getUniqueId());
        if (s != null) s.spellCasts.merge(spellIconId, 1, Integer::sum);
    }

    public List<Component> ComponentAllStats()
    {
        List<Component> list = new ArrayList<>();
        list.add(Component.text("Statistiques du joueur:").color(TextColor.color(209, 145, 169)).decorate(TextDecoration.BOLD).decoration(TextDecoration.ITALIC, false));
        list.add(Component.text("Meurtre(s): ").color(TextColor.color(157, 101, 95)).append(Component.text(kills).color(TextColor.color(255, 255, 255))).decoration(TextDecoration.ITALIC, false));
        list.add(Component.text("Mort(s): ").color(TextColor.color(115, 115, 115)).append(Component.text(deaths).color(TextColor.color(255, 255, 255))).decoration(TextDecoration.ITALIC, false));
        list.add(Component.text("Flèche(s) touchée(s): ").color(TextColor.color(92, 61, 6)).append(Component.text(arrows).color(TextColor.color(255, 255, 255))).decoration(TextDecoration.ITALIC, false));
        list.add(Component.text("Tir le plus lointain: ").color(TextColor.color(181, 125, 14)).append(Component.text(ToolBox.round2(arrowDistance) + " bloc(s)").color(TextColor.color(255, 255, 255))).decoration(TextDecoration.ITALIC, false));
        list.add(Component.text("Dégât(s) infligé(s): ").color(TextColor.color(222, 93, 93)).append(Component.text(ToolBox.round0(damageDeals / 2)).color(TextColor.color(255, 255, 255))).decoration(TextDecoration.ITALIC, false).append(Component.text(" ❤").color(TextColor.color(255, 0, 0))));
        list.add(Component.text("Dégât(s) subi(s): ").color(TextColor.color(93, 222, 136)).append(Component.text(ToolBox.round0(damageTook / 2)).color(TextColor.color(255, 255, 255))).decoration(TextDecoration.ITALIC, false).append(Component.text(" ❤").color(TextColor.color(255, 0, 0))));
        return list;
    }

    /** Statistiques du joueur, affichées au survol de son pseudo dans les messages de mort. */
    public Component ComponentFightStats()
    {
        return Component.join(JoinConfiguration.newlines(), ComponentAllStats());
    }

}
