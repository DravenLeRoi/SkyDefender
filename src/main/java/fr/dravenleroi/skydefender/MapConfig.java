package fr.dravenleroi.skydefender;

import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.World;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.configuration.file.FileConfiguration;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.plugin.java.JavaPlugin;

import java.io.File;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Positions de la carte. Elles viennent du fichier écrit par le générateur de la map (skydefender_map.yml :
 * celui du dossier du plugin s'il existe, sinon celui embarqué dans le jar), et à défaut de la section « map »
 * de config.yml. Mettre « map.use-map-file: false » pour ne lire que config.yml.
 * Chaque appel renvoie une nouvelle Location : l'appelant peut la modifier librement.
 */
public final class MapConfig {

    private static final String MAP_FILE = "skydefender_map.yml";

    private final JavaPlugin plugin;
    /** Fichier de la map, ou null si on ne lit que config.yml. */
    private YamlConfiguration mapFile;

    public MapConfig(JavaPlugin plugin) {
        this.plugin = plugin;
        loadMapFile();
    }

    private void loadMapFile() {
        mapFile = null;
        if (!cfg().getBoolean("map.use-map-file", true)) {
            plugin.getLogger().info("Positions de la carte : section « map » de config.yml (map.use-map-file: false).");
            return;
        }

        String source = null;
        try {
            File local = new File(plugin.getDataFolder(), MAP_FILE);
            if (local.isFile()) {
                mapFile = YamlConfiguration.loadConfiguration(local);
                source = local.getPath();
            } else {
                try (InputStream in = plugin.getResource(MAP_FILE)) {
                    if (in != null) {
                        mapFile = YamlConfiguration.loadConfiguration(new InputStreamReader(in, StandardCharsets.UTF_8));
                        source = MAP_FILE + " embarqué dans le plugin";
                    }
                }
            }
        } catch (Exception e) {
            plugin.getLogger().warning(MAP_FILE + " illisible (" + e + ") : positions de config.yml.");
            mapFile = null;
        }

        if (mapFile != null && !mapFile.isConfigurationSection("map")) mapFile = null;
        plugin.getLogger().info(mapFile != null
                ? "Positions de la carte : " + source + "."
                : "Positions de la carte : section « map » de config.yml (pas de " + MAP_FILE + ").");
    }

    /**
     * Monde où se joue la partie : la copie recréée depuis le modèle (MapTemplate) quand il est actif, sinon le
     * monde de config.yml.
     */
    public World world() {
        World template = MapTemplate.world();
        if (template != null) return template;
        String name = cfg().getString("map.world", "world");
        World w = Bukkit.getWorld(name);
        if (w == null)
            throw new IllegalStateException("Monde introuvable : '" + name + "' (map.world dans config.yml)");
        return w;
    }

    /** Point d'apparition du lobby (sur l'île). */
    public Location lobby() {
        return loc("lobby");
    }

    /** Centre de la carte : bordure, cercle d'apparition des attaquants, boussole du scoreboard. */
    public Location center() {
        return loc("center");
    }

    /**
     * Centre du château (Carte du Maraudeur) : milieu des quatre bords de l'île (section « chateau.portes » du
     * fichier de la map), à défaut le centre de la carte.
     */
    public Location castle() {
        Location c = center();
        ConfigurationSection doors = mapFile == null ? null : mapFile.getConfigurationSection("chateau.portes");
        if (doors == null) return c;
        double minX = Double.MAX_VALUE, maxX = -Double.MAX_VALUE, minZ = Double.MAX_VALUE, maxZ = -Double.MAX_VALUE;
        for (String key : doors.getKeys(false)) {
            List<?> p = doors.getList(key);
            if (p == null || p.size() < 3 || !(p.get(0) instanceof Number x) || !(p.get(2) instanceof Number z))
                continue;
            minX = Math.min(minX, x.doubleValue());
            maxX = Math.max(maxX, x.doubleValue());
            minZ = Math.min(minZ, z.doubleValue());
            maxZ = Math.max(maxZ, z.doubleValue());
        }
        if (minX > maxX) return c;
        c.setX((minX + maxX) / 2 + 0.5);
        c.setZ((minZ + maxZ) / 2 + 0.5);
        return c;
    }

    /** Apparition et réapparition des défenseurs. */
    public Location defenderSpawn() {
        return loc("defender-spawn");
    }

    /** Position initiale du drapeau. */
    public Location flag() {
        return loc("flag");
    }

    /** Cheminée de l'île où un défenseur se place pour descendre au sol. */
    public Location floo() {
        return loc("floo");
    }

    /** Point d'arrivée sur l'île quand un défenseur utilise un feu de camp au sol. */
    public Location campfireArrival() {
        return loc("campfire-arrival");
    }

    /** Hauteur sous laquelle on considère qu'un joueur a quitté l'île. */
    public double islandMinY() {
        return num("map.island-min-y", 140);
    }

    /** Rayon de l'île autour du centre de la carte, îlots compris (0 : pas de limite). */
    public double islandRadius() {
        return cfg().getDouble("map.island-radius", 134);
    }

    /** Vrai si le point est sur l'île des défenseurs : au-dessus de sa base et dans son rayon. */
    public boolean isOnIsland(Location l) {
        Location c = center();
        if (!c.getWorld().equals(l.getWorld()) || l.getY() < islandMinY()) return false;
        return isInIslandRadius(l);
    }

    /** Vrai si le point est dans le rayon de l'île autour du centre de la carte, quelle que soit sa hauteur. */
    public boolean isInIslandRadius(Location l) {
        double r = islandRadius();
        if (r <= 0) return true;
        Location c = center();
        double dx = l.getX() - c.getX(), dz = l.getZ() - c.getZ();
        return dx * dx + dz * dz <= r * r;
    }

    /**
     * Points d'apparition au sol des attaquants pour une bordure de ce rayon (liste « spawns » du fichier de la
     * map : sol plein et sec, ciel dégagé, hors structures). On prend la série prévue pour la plus grande
     * bordure qui tient dans la bordure actuelle. Liste vide si le fichier n'en propose pas.
     */
    public List<Location> attackerSpawns(double borderRadius) {
        List<Location> points = new ArrayList<>();
        if (mapFile == null) return points;
        ConfigurationSection spawns = mapFile.getConfigurationSection("spawns");
        if (spawns == null) return points;

        String best = null;
        double bestRadius = -1;
        for (String key : spawns.getKeys(false)) {
            try {
                double r = Double.parseDouble(key);
                if (r <= borderRadius + 0.5 && r > bestRadius) {
                    bestRadius = r;
                    best = key;
                }
            } catch (NumberFormatException ignored) {
                // clé qui n'est pas un rayon
            }
        }
        if (best == null) return points;

        World w = world();
        List<?> raw = spawns.getList(best);
        if (raw == null) return points;
        for (Object o : raw) {
            if (!(o instanceof List<?> p) || p.size() < 3) continue;
            if (p.get(0) instanceof Number x && p.get(1) instanceof Number y && p.get(2) instanceof Number z)
                points.add(new Location(w, x.doubleValue(), y.doubleValue(), z.doubleValue()));
        }
        return points;
    }

    /** Rayon de la carte : la plus grande des bordures prévues (liste « borders » du fichier de la map), 0 si inconnu. */
    public double mapRadius() {
        double max = 0;
        List<?> raw = mapFile == null ? null : mapFile.getList("borders");
        if (raw == null) return max;
        for (Object o : raw)
            if (o instanceof Number n) max = Math.max(max, n.doubleValue());
        return max;
    }

    /** Autel du cimetière : structure « cimetiere » du fichier de la map, à défaut graveyard.x/y/z de config.yml. */
    public Location graveyard() {
        ConfigurationSection s = mapFile == null ? null : mapFile.getConfigurationSection("structures.cimetiere");
        if (s != null && s.contains("x") && s.contains("y") && s.contains("z"))
            return new Location(world(), s.getInt("x") + 0.5, s.getInt("y"), s.getInt("z") + 0.5);
        return new Location(world(), cfg().getInt("graveyard.x", -150) + 0.5, cfg().getInt("graveyard.y", 90),
                cfg().getInt("graveyard.z", 136) + 0.5);
    }

    /** Coffre à table de loot de la carte (liste « coffres » du fichier de la map). */
    public record LootChest(Location location, String rarity, String structure) {}

    /**
     * Coffres à table de loot des structures (liste « coffres » de skydefender_map.yml : [x, y, z, rareté,
     * structure]). Liste vide sans fichier de map.
     */
    public List<LootChest> lootChests() {
        List<LootChest> chests = new ArrayList<>();
        if (mapFile == null) return chests;
        List<?> raw = mapFile.getList("coffres");
        if (raw == null) return chests;
        World w = world();
        for (Object o : raw) {
            if (!(o instanceof List<?> p) || p.size() < 5) continue;
            if (p.get(0) instanceof Number x && p.get(1) instanceof Number y && p.get(2) instanceof Number z)
                chests.add(new LootChest(new Location(w, x.intValue(), y.intValue(), z.intValue()),
                        String.valueOf(p.get(3)), String.valueOf(p.get(4))));
        }
        return chests;
    }

    /** Structures fixes de la carte (section « structures » du fichier de la map) : identifiant → centre. Vide sans fichier. */
    public Map<String, Location> structures() {
        Map<String, Location> out = new LinkedHashMap<>();
        ConfigurationSection s = mapFile == null ? null : mapFile.getConfigurationSection("structures");
        if (s == null) return out;
        for (String key : s.getKeys(false)) {
            ConfigurationSection one = s.getConfigurationSection(key);
            if (one != null && one.contains("x") && one.contains("z"))
                out.put(key, new Location(world(), one.getInt("x") + 0.5, one.getInt("y"), one.getInt("z") + 0.5));
        }
        return out;
    }

    /** Générateurs de monstres de la carte (liste « generateurs » : [x, y, z, monstre, structure]). */
    public List<Location> spawners() {
        List<Location> out = new ArrayList<>();
        List<?> raw = mapFile == null ? null : mapFile.getList("generateurs");
        if (raw == null) return out;
        for (Object o : raw)
            if (o instanceof List<?> p && p.size() >= 3 && p.get(0) instanceof Number x
                    && p.get(1) instanceof Number y && p.get(2) instanceof Number z)
                out.add(new Location(world(), x.intValue(), y.intValue(), z.intValue()));
        return out;
    }

    private double num(String path, double def) {
        if (mapFile != null && mapFile.contains(path)) return mapFile.getDouble(path);
        // La valeur de repli passerait avant celle du config.yml du jar : elle ne sert que si la clé n'existe nulle part
        return cfg().contains(path) ? cfg().getDouble(path) : def;
    }

    private Location loc(String key) {
        String path = "map." + key + ".";
        return new Location(
                world(),
                num(path + "x", 0),
                num(path + "y", 0),
                num(path + "z", 0),
                (float) num(path + "yaw", 0),
                (float) num(path + "pitch", 0)
        );
    }

    private FileConfiguration cfg() {
        return plugin.getConfig();
    }
}
