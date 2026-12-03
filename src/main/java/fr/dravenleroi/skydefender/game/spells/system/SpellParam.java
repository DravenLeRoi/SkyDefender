package fr.dravenleroi.skydefender.game.spells.system;

import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Material;

import java.util.Locale;

/**
 * Réglage propre à un sort (durée d'étourdissement, rayon de Bombarda…), modifiable par l'hôte dans la page
 * « Sorts » du panneau des paramètres. Valeur lue dans config.yml : {@code spell-settings.<id du sort>.<key>}.
 *
 * @param key         clé de config (« duration », « radius »…)
 * @param label       libellé court en majuscules, écrit dans la carte du menu (une dizaine de lettres au plus)
 * @param name        nom complet (infobulle)
 * @param description phrase d'explication (infobulle)
 * @param icon        icône de la carte
 * @param def         valeur par défaut (si absente de config.yml)
 * @param min         borne basse
 * @param max         borne haute
 * @param step        pas d'un clic
 * @param bigStep     pas d'un Maj + clic
 * @param unit        unité affichée après la valeur (« S », « BL. », « PV »…), vide pour aucune
 * @param decimal     vrai : valeur au dixième ; faux : entier
 */
public record SpellParam(String key, String label, String name, String description, Material icon,
                         double def, double min, double max, double step, double bigStep,
                         String unit, boolean decimal) {

    private String path(Spell spell) {
        return "spell-settings." + spell.getId() + "." + key;
    }

    /** Valeur effective pour ce sort, bornée. */
    public double value(Spell spell) {
        double v = SkyDefender.inst.getConfig().getDouble(path(spell), def);
        return Math.max(min, Math.min(max, v));
    }

    /** Valeur effective convertie de secondes en ticks. */
    public int ticks(Spell spell) {
        return (int) Math.round(value(spell) * 20);
    }

    /** Enregistre une nouvelle valeur (bornée, arrondie) dans la config en mémoire ; à sauvegarder ensuite. */
    public void set(Spell spell, double v) {
        double clamped = Math.max(min, Math.min(max, v));
        Object stored = decimal ? (Object) (Math.round(clamped * 10) / 10.0) : (Object) (int) Math.round(clamped);
        SkyDefender.inst.getConfig().set(path(spell), stored);
    }

    /** Ajoute {@code delta} à la valeur actuelle. */
    public void add(Spell spell, double delta) {
        set(spell, value(spell) + delta);
    }

    /** Valeur formatée pour le menu (« 2,5 BL. », « 3 S »…). */
    public String format(double v) {
        String n = decimal && v != Math.rint(v)
                ? String.format(Locale.FRANCE, "%.1f", v)
                : String.valueOf((long) Math.round(v));
        return unit.isEmpty() ? n : n + " " + unit;
    }

    public String format(Spell spell) {
        return format(value(spell));
    }

    /** Pas formaté pour les infobulles des boutons − / +. */
    public String formatStep(double s) {
        return s == Math.rint(s) ? String.valueOf((long) s) : String.format(Locale.FRANCE, "%.1f", s);
    }
}
