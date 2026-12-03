package fr.dravenleroi.skydefender;

import java.util.HashMap;
import java.util.Map;
import java.util.function.BooleanSupplier;
import java.util.logging.Level;

/**
 * Filet des boucles et des enchaînements : une étape en panne n'empêche pas les suivantes. À n'utiliser que sur le fil
 * principal. Passer des lambdas plutôt que des références de méthode : une classe introuvable n'arrête que son étape.
 */
public final class Safe {

    private Safe() {}

    /** Une étape qui échoue à chaque tick n'est écrite en console qu'une fois par minute. */
    private static final long LOG_PERIOD_MS = 60_000;

    private static final Map<String, Long> lastLog = new HashMap<>();

    public static void run(String step, Runnable body) {
        try {
            body.run();
        } catch (RuntimeException | LinkageError e) {
            report(step, e);
        }
    }

    /** @return le résultat, ou faux si l'étape a échoué */
    public static boolean test(String step, BooleanSupplier body) {
        try {
            return body.getAsBoolean();
        } catch (RuntimeException | LinkageError e) {
            report(step, e);
            return false;
        }
    }

    /** Toutes les étapes, dans l'ordre, même si l'une échoue. */
    public static void each(String what, Runnable... steps) {
        for (int i = 0; i < steps.length; i++) run(what + ", étape " + (i + 1), steps[i]);
    }

    private static void report(String step, Throwable e) {
        long now = System.currentTimeMillis();
        Long last = lastLog.get(step);
        if (last != null && now - last < LOG_PERIOD_MS) return;
        lastLog.put(step, now);
        SkyDefender.inst.getLogger().log(Level.SEVERE, "Panne (" + step + ") : le reste continue.", e);
    }
}
