package fr.dravenleroi.skydefender.game.spells.system;

import org.bukkit.Location;
import org.bukkit.damage.DamageSource;
import org.bukkit.damage.DamageType;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;

/**
 * Dégâts infligés directement au nom d'un joueur : par un de ses sorts, ou par une de ses ombres (Pierre de
 * Résurrection). Le serveur y voit un coup de ce joueur ; le temps de l'appel, les écouteurs peuvent les distinguer d'un
 * vrai coup (bonus de la Baguette de Sureau, Cape d'invisibilité, combats que suivent les ombres).
 */
public final class SpellDamage {

    private SpellDamage() {}

    private enum Kind { SPELL, SHADE }

    private static Kind kind;
    private static Player author;

    /** Un sort de {@code caster} blesse cette cible. */
    public static void spell(LivingEntity target, double amount, Player caster) {
        run(Kind.SPELL, caster, () -> target.damage(amount, caster));
    }

    /** Une ombre de {@code master}, placée en {@code from}, frappe cette cible : recul et bouclier se jugent depuis l'ombre. */
    public static void shade(LivingEntity target, double amount, Player master, Location from) {
        DamageSource source = DamageSource.builder(DamageType.PLAYER_ATTACK)
                .withCausingEntity(master).withDirectEntity(master).withDamageLocation(from).build();
        run(Kind.SHADE, master, () -> target.damage(amount, source));
    }

    private static void run(Kind k, Player by, Runnable damage) {
        Kind oldKind = kind;
        Player oldAuthor = author;
        kind = k;
        author = by;
        try {
            damage.run();
        } finally {
            kind = oldKind;
            author = oldAuthor;
        }
    }

    /** Les dégâts en cours, au nom de ce joueur, viennent directement d'un de ses sorts. */
    public static boolean isSpell(Player attacker) {
        return kind == Kind.SPELL && attacker.equals(author);
    }

    /** Les dégâts en cours, au nom de ce joueur, sont le coup d'une de ses ombres. */
    public static boolean isShade(Player attacker) {
        return kind == Kind.SHADE && attacker.equals(author);
    }
}
