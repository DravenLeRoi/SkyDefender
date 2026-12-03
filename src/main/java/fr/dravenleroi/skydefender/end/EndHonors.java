package fr.dravenleroi.skydefender.end;

import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.TeamIds;

import java.util.Collection;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.Map;
import java.util.UUID;
import java.util.function.ToDoubleFunction;

/** Titres honorifiques de fin de partie. */
public final class EndHonors {

    public enum Honor {
        MVP("mvp", "MVP", "meilleur score de la partie"),
        DUELIST("duelist", "Meilleur duelliste", "le plus d'éliminations"),
        GUARDIAN("guardian", "Gardien du drapeau", "le plus de temps près du drapeau"),
        WIZARD("wizard", "Sorcier le plus actif", "le plus de sorts lancés"),
        TRAITOR("traitor", "Traître", "le plus d'attaquants éliminés par un attaquant");

        public final String id, title, reason;

        Honor(String id, String title, String reason) {
            this.id = id;
            this.title = title;
            this.reason = reason;
        }
    }

    private EndHonors() {}

    /**
     * Score du MVP : 3 points par élimination, 1 point par 4 cœurs infligés,
     * 1 point par minute près du drapeau, 1 point par 10 sorts lancés.
     */
    public static double score(Stats s) {
        return 3.0 * s.kills + s.damageDeals / 8.0 + s.secondsNearFlag / 60.0 + s.spellsCast() / 10.0;
    }

    /** Attribue chaque titre (au plus un joueur par titre ; personne si la valeur est nulle). */
    public static Map<Honor, UUID> compute(Collection<Stats> all) {
        Map<Honor, UUID> out = new EnumMap<>(Honor.class);
        best(all, EndHonors::score, null).ifPresent(u -> out.put(Honor.MVP, u));
        best(all, s -> s.kills - s.deaths / 1000.0, null).ifPresent(u -> out.put(Honor.DUELIST, u));
        best(all, s -> s.secondsNearFlag, TeamIds.DEFENSEUR).ifPresent(u -> out.put(Honor.GUARDIAN, u));
        best(all, s -> s.betrayals, TeamIds.ATTAQUANT).ifPresent(u -> out.put(Honor.TRAITOR, u));
        best(all, Stats::spellsCast, null).ifPresent(u -> out.put(Honor.WIZARD, u));
        return out;
    }

    private static java.util.Optional<UUID> best(Collection<Stats> all, ToDoubleFunction<Stats> value, TeamIds team) {
        return all.stream()
                .filter(s -> team == null || team.hasPlayer(s.getUuid()))
                .filter(s -> value.applyAsDouble(s) > 0)
                .max(Comparator.comparingDouble(value))
                .map(Stats::getUuid);
    }
}
