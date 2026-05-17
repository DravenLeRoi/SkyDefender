package fr.DravenLeRoi.skyDefender.Spells;

import fr.DravenLeRoi.skyDefender.SkyDefender;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Particle;
import org.bukkit.Sound;
import org.bukkit.entity.*;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public class FulgurChaine implements Spell {

    private static final int MAX_TARGETS = 4;
    private static final double RANGE = 20;
    private static final double CHAIN_RANGE = 8; // portée entre chaque rebond

    @Override
    public String getName() { return "Fulgur Dumbledore"; }

    @Override
    public List<Click> getSequence() {
        return List.of(Click.SHIFT_LEFT, Click.RIGHT, Click.RIGHT);
    }

    @Override
    public int getCooldownTicks() { return 1; } // 5 secondes

    @Override
    public Type getType() { return Type.OFFENSIVE; }

    Player caster;

    @Override
    public boolean cast(Player player)
    {
        caster = player;

        // Première cible — la plus proche du joueur
        Entity first = player.getNearbyEntities(RANGE, RANGE, RANGE).stream()
                .filter(e -> e instanceof Monster)
                .min(Comparator.comparingDouble(e -> e.getLocation().distanceSquared(player.getLocation())))
                .orElse(null);

        if (first == null) {
            player.sendActionBar(Component.text("Aucune cible à portée !")
                    .color(TextColor.color(255, 80, 80)));
            return false;
        }

        // Construit la chaîne de cibles
        List<Entity> chain = buildChain(first, MAX_TARGETS);

        // Lance les éclairs en chaîne avec un délai entre chaque
        for (int i = 0; i < chain.size(); i++) {
            final int index = i;
            final Entity target = chain.get(i);

            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {

                // Frappe l'entité
                strikeTarget(target);

                // Particules de connexion vers la cible suivante
                if (index < chain.size() - 1) {
                    Entity next = chain.get(index + 1);
                    drawChainParticles(target.getLocation(), next.getLocation());
                }

            }, (long) index * 8); // 8 ticks entre chaque rebond
        }

        player.sendMessage(Component.text("Fulgur Dumbledore — ")
                .color(TextColor.color(255, 255, 100))
                .append(Component.text(chain.size() + " cible(s) frappée(s) !")
                        .color(TextColor.color(255, 255, 255))));

        return true;
    }

    // ── Construit la chaîne de cibles ────────────────────────────────────────

    private List<Entity> buildChain(Entity first, int maxTargets) {
        List<Entity> chain = new ArrayList<>();
        chain.add(first);

        Entity current = first;

        while (chain.size() < maxTargets) {
            final Entity currentFinal = current;

            // Cherche le monstre le plus proche non encore dans la chaîne
            Entity next = current.getNearbyEntities(CHAIN_RANGE, CHAIN_RANGE, CHAIN_RANGE).stream()
                    .filter(e -> e instanceof Monster)
                    .filter(e -> !chain.contains(e))
                    .min(Comparator.comparingDouble(e -> e.getLocation().distanceSquared(currentFinal.getLocation())))
                    .orElse(null);

            if (next == null) break; // plus de cibles disponibles
            chain.add(next);
            current = next;
        }

        return chain;
    }

    // ── Frappe une entité avec l'éclair ──────────────────────────────────────

    private void strikeTarget(Entity target) {
        Location loc = target.getLocation();

// Lance un éclair visuel sans dégâts
        LightningStrike lightning = loc.getWorld().strikeLightningEffect(loc);
        lightning.setCausingPlayer(caster);

// Applique les dégâts manuellement aux entités proches
        double damage = 8.0; // 👈 modifie ici
        double radius = 3.0;

        loc.getNearbyEntities(radius, radius, radius).stream()
                .filter(e -> e instanceof LivingEntity)
                .forEach(e -> ((LivingEntity) e).damage(damage, caster));

        // Son
        loc.getWorld().playSound(loc, Sound.ENTITY_LIGHTNING_BOLT_THUNDER, 0.5f, 1.5f);

        // Particules
        loc.getWorld().spawnParticle(Particle.ELECTRIC_SPARK, loc, 40, 0.3, 1, 0.3, 0.1);
    }

    // ── Dessine une ligne de particules entre deux points ────────────────────

    private void drawChainParticles(Location from, Location to) {
        double distance = from.distance(to);
        int points = (int) (distance * 5); // densité des particules

        for (int i = 0; i <= points; i++) {
            double t = (double) i / points;
            double x = from.getX() + (to.getX() - from.getX()) * t;
            double y = from.getY() + (to.getY() - from.getY()) * t + 1;
            double z = from.getZ() + (to.getZ() - from.getZ()) * t;

            from.getWorld().spawnParticle(
                    Particle.ELECTRIC_SPARK,
                    new Location(from.getWorld(), x, y, z),
                    1, 0, 0, 0, 0
            );
        }
    }
}