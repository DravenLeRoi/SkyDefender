package fr.dravenleroi.skydefender.game.dungeons;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.bukkit.NamespacedKey;
import org.bukkit.entity.EntityType;
import org.bukkit.plugin.Plugin;
import org.joml.Vector3f;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Modèles 3D des gardiens des donjons : pièces de chaque créature, chef, monstres et compétences de chaque donjon.
 * Lu dans gardiens.json, écrit avec les modèles du pack par tools/resourcepack/gardiens.py.
 */
final class GuardData {

    private GuardData() {}

    /** Pièce mobile : pivot en blocs (repère du modèle : pieds à l'origine, face vers −Z), angles de repos en radians. */
    record Part(String name, Vector3f pivot, String parent, Vector3f rest, NamespacedKey model) {}

    /** Hauteur du modèle en blocs, avant mise à l'échelle. */
    record Creature(String id, float scale, float height, Map<String, Part> parts) {}

    /** Durées en ticks, distances en blocs. */
    record Skill(String type, String name, String model, double damage, int warn, double radius, double size,
                 double speed, double range, String effect, int effectTicks, int effectLevel, double knockback,
                 boolean fromAbove) {}

    record Dungeon(String name, String chief, EntityType chiefType, Map<EntityType, String> minions, List<Skill> skills) {}

    static final Map<String, Creature> creatures = new HashMap<>();
    static final Map<String, Dungeon> dungeons = new HashMap<>();

    static void load(Plugin plugin) {
        creatures.clear();
        dungeons.clear();
        InputStream in = plugin.getResource("gardiens.json");
        if (in == null) {
            plugin.getLogger().warning("gardiens.json absent : les gardiens gardent leur apparence de Minecraft.");
            return;
        }
        try (Reader r = new InputStreamReader(in, StandardCharsets.UTF_8)) {
            JsonObject root = JsonParser.parseReader(r).getAsJsonObject();
            for (Map.Entry<String, JsonElement> e : root.getAsJsonObject("creatures").entrySet()) {
                JsonObject c = e.getValue().getAsJsonObject();
                Map<String, Part> parts = new LinkedHashMap<>();
                for (Map.Entry<String, JsonElement> p : c.getAsJsonObject("parts").entrySet()) {
                    JsonObject o = p.getValue().getAsJsonObject();
                    Vector3f rest = o.has("rest") ? vec(o.getAsJsonArray("rest"), (float) Math.PI / 180f) : new Vector3f();
                    parts.put(p.getKey(), new Part(p.getKey(), vec(o.getAsJsonArray("pivot"), 1 / 16f),
                            o.has("parent") ? o.get("parent").getAsString() : null, rest,
                            new NamespacedKey("skydefender", "guard/" + e.getKey() + "/" + p.getKey())));
                }
                creatures.put(e.getKey(), new Creature(e.getKey(), c.get("scale").getAsFloat(), c.get("height").getAsFloat(), parts));
            }
            for (Map.Entry<String, JsonElement> e : root.getAsJsonObject("donjons").entrySet()) {
                JsonObject d = e.getValue().getAsJsonObject();
                Map<EntityType, String> minions = new EnumMap<>(EntityType.class);
                for (Map.Entry<String, JsonElement> m : d.getAsJsonObject("monstres").entrySet())
                    minions.put(EntityType.valueOf(m.getKey()), m.getValue().getAsString());
                List<Skill> skills = new ArrayList<>();
                for (JsonElement s : d.getAsJsonArray("competences")) {
                    JsonObject o = s.getAsJsonObject();
                    JsonArray fx = o.has("effet") ? o.getAsJsonArray("effet") : null;
                    skills.add(new Skill(o.get("type").getAsString(), o.get("nom").getAsString(), o.get("modele").getAsString(),
                            o.get("degats").getAsDouble(), o.get("alerte").getAsInt(), o.get("rayon").getAsDouble(),
                            o.get("taille").getAsDouble(), num(o, "vitesse", 1), num(o, "portee", 12),
                            fx == null ? null : fx.get(0).getAsString(), fx == null ? 0 : fx.get(1).getAsInt(),
                            fx == null ? 0 : fx.get(2).getAsInt(), num(o, "recul", 0),
                            o.has("chute") && o.get("chute").getAsBoolean()));
                }
                dungeons.put(e.getKey(), new Dungeon(d.get("nom").getAsString(), d.get("chef").getAsString(),
                        EntityType.valueOf(d.get("type").getAsString()), minions, skills));
            }
        } catch (Exception ex) {
            creatures.clear();
            dungeons.clear();
            plugin.getLogger().warning("gardiens.json illisible (" + ex + ") : les gardiens gardent leur apparence de Minecraft.");
        }
    }

    private static double num(JsonObject o, String key, double def) {
        return o.has(key) ? o.get(key).getAsDouble() : def;
    }

    private static Vector3f vec(JsonArray a, float f) {
        return new Vector3f(a.get(0).getAsFloat() * f, a.get(1).getAsFloat() * f, a.get(2).getAsFloat() * f);
    }
}
