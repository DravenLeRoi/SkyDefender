package fr.DravenLeRoi.skyDefender.Spells;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Optional;

public class SpellRegistry {

    private static final List<Spell> spells = new ArrayList<>();

    public static void register(Spell spell) {
        spells.add(spell);
    }

    /** Cherche un sort dont la séquence correspond */
    public static Optional<Spell> find(List<Spell.Click> sequence) {
        return spells.stream()
                .filter(s -> s.getSequence().equals(sequence))
                .findFirst();
    }

    /** Retourne la longueur du sort dont la séquence commence par le buffer actuel */
    public static int getLongestMatchingLength(List<Spell.Click> current) {
        return spells.stream()
                .filter(s -> isPrefix(current, s.getSequence()))
                .mapToInt(s -> s.getSequence().size())
                .max()
                .orElse(-1);
    }

    /** Vérifie si current est un préfixe de target */
    private static boolean isPrefix(List<Spell.Click> current, List<Spell.Click> target) {
        if (current.size() > target.size()) return false;
        return target.subList(0, current.size()).equals(current);
    }

    public static List<Spell> getAll() {
        return Collections.unmodifiableList(spells);
    }
}
