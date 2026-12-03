package fr.dravenleroi.skydefender.furniture;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Ensemble de meubles prêt à poser d'un seul clic (section « sets » de furniture.json, écrite par meubles.py) :
 * une table et ses chaises, un coin cheminée, une chambre…
 * Chaque pièce est placée par rapport au point d'ancrage de l'ensemble, dans les axes d'un meuble (face avant
 * vers -z), avec une orientation relative à celle de l'ensemble.
 */
public record FurnitureSet(String id, String name, FurnitureType icon, List<Piece> pieces) {

    public record Piece(FurnitureType type, double x, double y, double z, float yaw) {}

    /** Une pièce à sa place dans le monde. */
    public record Spot(FurnitureType type, double x, double y, double z, float yaw) {}

    static final Map<String, FurnitureSet> SETS = new LinkedHashMap<>();

    public static FurnitureSet get(String id) {
        return id == null ? null : SETS.get(id);
    }

    public static Collection<FurnitureSet> all() {
        return SETS.values();
    }

    /** Place de chaque pièce pour un ensemble ancré en (x, y, z) et orienté yaw. */
    public List<Spot> spots(double x, double y, double z, float yaw) {
        List<Spot> out = new ArrayList<>();
        for (Piece p : pieces) {
            double[] o = Furniture.offset(p.x, p.z, yaw);
            out.add(new Spot(p.type, x + o[0], y + p.y, z + o[1], Furniture.wrap(yaw + p.yaw)));
        }
        return out;
    }

    /** Un meuble seul, vu comme un ensemble d'une pièce. */
    public static List<Spot> single(FurnitureType type, double x, double y, double z, float yaw) {
        return List.of(new Spot(type, x, y, z, yaw));
    }
}
