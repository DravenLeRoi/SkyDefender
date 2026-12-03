package fr.dravenleroi.skydefender.furniture;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import fr.dravenleroi.skydefender.SkyDefender;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.logging.Level;

/**
 * Un meuble du catalogue (furniture.json, écrit par tools/resourcepack/meubles.py avec les modèles du pack).
 * Toutes les mesures sont en blocs, dans les axes du modèle, par rapport au point d'ancrage (centre de la case
 * d'origine, au sol) : la face avant du meuble regarde vers -z.
 *
 * @param hitboxes zones de clic : x, y, z du bas de la boîte, largeur, hauteur
 * @param seats    assises : x, y (dessus de l'assise), z
 * @param cells    cases de bloc rendues solides (bloc invisible) quand le meuble est posé droit sur la grille
 * @param light    niveau de lumière puis x, y, z de la source, ou null
 * @param group    famille de variantes de couleur (une seule case dans le panel), sinon l'identifiant lui-même
 * @param color    nom de la couleur dans sa famille, ou null
 * @param hidden   état secondaire (ouvert, éteint) : absent du panel
 * @param toggle   identifiant de l'autre état (clic droit pour basculer), ou null
 * @param kind     famille de bascule : fire, door, chest, drawer
 * @param on       état « actif » (allumé, ouvert)
 * @param use      petit effet au clic : bell, harp, brew, hat ; ou null
 * @param lie      on s'y allonge au lieu de s'y asseoir
 */
public record FurnitureType(String id, String name, String category, Mount mount, List<double[]> hitboxes,
                            List<double[]> seats, List<int[]> cells, double[] light, String group, String color,
                            boolean hidden, String toggle, String kind, boolean on, String use, boolean lie) {

    public enum Mount {FLOOR, WALL, CEILING}

    public record Category(String id, String name) {}

    private static final Map<String, FurnitureType> TYPES = new LinkedHashMap<>();
    private static final List<Category> CATEGORIES = new ArrayList<>();

    public static FurnitureType get(String id) {
        return id == null ? null : TYPES.get(id);
    }

    public static List<Category> categories() {
        return CATEGORIES;
    }

    public static List<FurnitureType> of(String category) {
        return TYPES.values().stream().filter(t -> t.category.equals(category)).toList();
    }

    public static int count() {
        return TYPES.size();
    }

    /** Les meubles d'une catégorie tels que le panel les montre : une liste de variantes par famille, états secondaires exclus. */
    public static List<List<FurnitureType>> families(String category) {
        Map<String, List<FurnitureType>> out = new LinkedHashMap<>();
        for (FurnitureType t : TYPES.values())
            if (t.category.equals(category) && !t.hidden) out.computeIfAbsent(t.group, k -> new ArrayList<>()).add(t);
        return new ArrayList<>(out.values());
    }

    private static String str(JsonObject o, String key) {
        return o.has(key) ? o.get(key).getAsString() : null;
    }

    private static boolean flag(JsonObject o, String key) {
        return o.has(key) && o.get(key).getAsBoolean();
    }

    /** Lit le catalogue embarqué dans le jar. */
    public static void load() {
        TYPES.clear();
        CATEGORIES.clear();
        FurnitureSet.SETS.clear();
        try (InputStream in = SkyDefender.inst.getResource("furniture.json")) {
            if (in == null) {
                SkyDefender.inst.getLogger().warning("furniture.json absent du jar : aucun objet 3D disponible.");
                return;
            }
            JsonObject root = JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
            for (JsonElement e : root.getAsJsonArray("categories")) {
                JsonObject o = e.getAsJsonObject();
                CATEGORIES.add(new Category(o.get("id").getAsString(), o.get("name").getAsString()));
            }
            for (JsonElement e : root.getAsJsonArray("types")) {
                JsonObject o = e.getAsJsonObject();
                List<int[]> cells = new ArrayList<>();
                for (double[] c : doubles(o.getAsJsonArray("cells")))
                    cells.add(new int[]{(int) c[0], (int) c[1], (int) c[2]});
                List<double[]> light = o.has("light") ? doubles(wrap(o.getAsJsonArray("light"))) : List.of();
                FurnitureType t = new FurnitureType(o.get("id").getAsString(), o.get("name").getAsString(),
                        o.get("category").getAsString(), Mount.valueOf(o.get("mount").getAsString().toUpperCase()),
                        doubles(o.getAsJsonArray("hitboxes")), doubles(o.getAsJsonArray("seats")), cells,
                        light.isEmpty() ? null : light.getFirst(),
                        o.has("group") ? o.get("group").getAsString() : o.get("id").getAsString(), str(o, "color"),
                        flag(o, "hidden"), str(o, "toggle"), str(o, "kind"), flag(o, "on"), str(o, "use"), flag(o, "lie"));
                TYPES.put(t.id, t);
            }
            if (root.has("sets"))
                for (JsonElement e : root.getAsJsonArray("sets")) {
                    JsonObject o = e.getAsJsonObject();
                    List<FurnitureSet.Piece> pieces = new ArrayList<>();
                    for (JsonElement pe : o.getAsJsonArray("pieces")) {
                        JsonObject p = pe.getAsJsonObject();
                        FurnitureType t = TYPES.get(p.get("type").getAsString());
                        if (t != null)
                            pieces.add(new FurnitureSet.Piece(t, p.get("x").getAsDouble(), p.get("y").getAsDouble(),
                                    p.get("z").getAsDouble(), p.get("yaw").getAsFloat()));
                    }
                    FurnitureType icon = TYPES.get(o.get("icon").getAsString());
                    if (icon != null && !pieces.isEmpty())
                        FurnitureSet.SETS.put(o.get("id").getAsString(),
                                new FurnitureSet(o.get("id").getAsString(), o.get("name").getAsString(), icon, pieces));
                }
        } catch (Exception e) {
            SkyDefender.inst.getLogger().log(Level.SEVERE, "furniture.json illisible : aucun objet 3D disponible.", e);
            TYPES.clear();
            FurnitureSet.SETS.clear();
        }
    }

    private static JsonArray wrap(JsonArray inner) {
        JsonArray a = new JsonArray();
        a.add(inner);
        return a;
    }

    private static List<double[]> doubles(JsonArray rows) {
        List<double[]> out = new ArrayList<>();
        for (JsonElement row : rows) {
            JsonArray a = row.getAsJsonArray();
            double[] v = new double[a.size()];
            for (int i = 0; i < v.length; i++) v[i] = a.get(i).getAsDouble();
            out.add(v);
        }
        return out;
    }
}
