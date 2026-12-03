package fr.dravenleroi.skydefender.resourcepack;

import com.sun.net.httpserver.HttpServer;
import io.papermc.paper.connection.PlayerConfigurationConnection;
import io.papermc.paper.event.connection.configuration.AsyncPlayerConnectionConfigureEvent;
import io.papermc.paper.event.player.PlayerClientLoadedWorldEvent;
import net.kyori.adventure.resource.ResourcePackInfo;
import net.kyori.adventure.resource.ResourcePackRequest;
import net.kyori.adventure.resource.ResourcePackStatus;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import org.bukkit.Bukkit;
import org.bukkit.configuration.ConfigurationSection;
import org.bukkit.entity.Player;
import org.bukkit.event.EventHandler;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.event.player.PlayerResourcePackStatusEvent;
import org.bukkit.plugin.java.JavaPlugin;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.logging.Level;

/**
 * Pack de ressources SkyDefender (baguette, icônes des sorts, HUD, menus, sons, musiques).
 *
 * <p>Repris du ResourcePackManager de PartyGames, sans les habillages par mini-jeu. Le zip est
 * construit par Gradle (tâche packResourcePack, depuis le dossier resourcepack/) et embarqué dans
 * le jar. Au démarrage, son SHA-1 est calculé, puis il est servi en HTTP sur le port du serveur
 * Minecraft lui-même ({@link GamePortPackServer}), à défaut sur un port séparé, ou par une URL
 * externe (resource-pack.public-url). Il est proposé pendant la phase de configuration de la
 * connexion, avant l'entrée dans le monde.</p>
 */
public final class ResourcePackManager implements Listener {

    /** Chemin du zip dans le jar (voir packResourcePack dans build.gradle.kts). */
    private static final String JAR_RESOURCE = "resourcepack/SkyDefender-pack.zip";
    private static final String FILE_NAME = "SkyDefender-pack.zip";
    /** Attente maximale de la réponse du client pendant la configuration (fenêtre d'accord, téléchargement). */
    private static final long CONFIG_WAIT_SECONDS = 300;

    private final JavaPlugin plugin;

    private boolean active = false;
    private boolean required = true;
    private Component prompt = Component.empty();
    private UUID packId;
    private String packSha1;
    /** URL fixe (public-url ou host configurés) ; null : URL construite pour chaque joueur. */
    private URI fixedUrl;
    private String fixedHost;
    private int httpPort;
    private GamePortPackServer gamePort;
    private HttpServer httpServer;
    private ExecutorService httpExecutor;
    private final Map<String, byte[]> served = new ConcurrentHashMap<>();

    /** Joueurs en jeu qui n'ont pas encore répondu au pack (il leur est proposé une fois le monde chargé). */
    private final Set<UUID> awaitingPack = ConcurrentHashMap.newKeySet();
    /** Joueurs dont le pack a été chargé pendant la phase de configuration. */
    private final Set<UUID> loadedAtConfig = ConcurrentHashMap.newKeySet();

    public ResourcePackManager(JavaPlugin plugin) {
        this.plugin = plugin;
    }

    /** Vrai si le pack est envoyé aux joueurs. */
    public boolean isActive() {
        return active;
    }

    public void enable() {
        ConfigurationSection cfg = plugin.getConfig().getConfigurationSection("resource-pack");
        if (cfg == null) cfg = plugin.getConfig().createSection("resource-pack");
        if (!cfg.getBoolean("enabled", true)) {
            plugin.getLogger().info("Pack de ressources désactivé (resource-pack.enabled).");
            return;
        }
        required = cfg.getBoolean("required", true);
        prompt = Component.text(cfg.getString("prompt",
                "Ce pack ajoute la baguette, les sorts, les menus et les musiques de SkyDefender."), NamedTextColor.GOLD);

        try {
            byte[] bytes;
            try (InputStream in = plugin.getResource(JAR_RESOURCE)) {
                if (in == null) throw new IOException(JAR_RESOURCE + " absent du jar (tâche packResourcePack)");
                bytes = in.readAllBytes();
            }
            String sha1 = sha1Hex(bytes);
            // Identifiant stable tant que le contenu ne change pas : le client garde son cache
            UUID id = UUID.nameUUIDFromBytes(("skydefender-pack-" + sha1).getBytes());

            String url = cfg.getString("public-url", "").trim();
            String described;
            if (!url.isEmpty()) {
                fixedUrl = URI.create(url);
                described = url;
            } else {
                served.put("/" + FILE_NAME, bytes);
                boolean samePort = cfg.getBoolean("same-port", true);
                if (samePort) gamePort = GamePortPackServer.install(plugin, served);
                if (gamePort != null) {
                    httpPort = Bukkit.getPort();
                } else {
                    httpPort = cfg.getInt("port", 8766);
                    if (samePort) plugin.getLogger().warning("Pack servi sur un port séparé (" + httpPort
                            + ") : il doit être ouvert et redirigé comme le port Minecraft.");
                    startHttpServer(cfg.getString("bind", "0.0.0.0"), httpPort);
                }
                String host = cfg.getString("host", "").trim();
                if (!host.isEmpty()) {
                    fixedHost = host;
                    fixedUrl = packUrl(host, httpPort);
                    described = fixedUrl.toString();
                } else {
                    // Chaque joueur reçoit l'adresse qu'il a utilisée pour rejoindre le serveur
                    described = "http://<adresse utilisée par le joueur>:"
                            + (gamePort != null ? "<son port>" : String.valueOf(httpPort)) + "/" + FILE_NAME;
                }
            }
            packId = id;
            packSha1 = sha1;
            active = true;
            Bukkit.getPluginManager().registerEvents(this, plugin);
            plugin.getLogger().info("Pack de ressources prêt : " + described + " (sha1 " + sha1 + ")");

            // Rechargement à chaud : les joueurs déjà en ligne reçoivent le pack (inchangé : gardé en cache)
            for (Player player : Bukkit.getOnlinePlayers()) send(player);
        } catch (Exception e) {
            plugin.getLogger().log(Level.SEVERE, "Pack de ressources indisponible.", e);
            stopServers();
            active = false;
        }
    }

    public void disable() {
        HandlerList.unregisterAll(this);
        stopServers();
        active = false;
        served.clear();
    }

    /** Envoie le pack à un joueur déjà en jeu. */
    public void send(Player player) {
        if (!active || packId == null) return;
        player.sendResourcePacks(ResourcePackRequest.resourcePackRequest()
                .packs(ResourcePackInfo.resourcePackInfo(packId, urlFor(player.getVirtualHost()), packSha1))
                .required(required)
                .replace(true)
                .prompt(prompt)
                .build());
    }

    /**
     * Le pack est proposé pendant la phase de configuration, avant l'entrée dans le monde (comme
     * le pack de server.properties) : rien ne peut fermer la fenêtre d'accord, et la connexion
     * attend la réponse du client.
     */
    @EventHandler
    public void onConfigure(AsyncPlayerConnectionConfigureEvent event) {
        if (!active || packId == null) return;
        PlayerConfigurationConnection conn = event.getConnection();
        UUID uuid = conn.getProfile().getId();
        String name = conn.getProfile().getName();
        if (uuid == null) return;
        loadedAtConfig.remove(uuid);
        URI url = urlFor(conn.getVirtualHost());
        CompletableFuture<ResourcePackStatus> answer = new CompletableFuture<>();
        try {
            conn.getAudience().sendResourcePacks(ResourcePackRequest.resourcePackRequest()
                    .packs(ResourcePackInfo.resourcePackInfo(packId, url, packSha1))
                    .required(required)
                    .replace(true)
                    .prompt(prompt)
                    .callback((id, status, audience) -> {
                        if (!status.intermediate()) answer.complete(status);
                    })
                    .build());
        } catch (RuntimeException e) {
            plugin.getLogger().log(Level.WARNING, "Pack de ressources : envoi impossible à " + name
                    + " pendant la configuration, nouvel essai en jeu.", e);
            return;
        }
        ResourcePackStatus status = null;
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(CONFIG_WAIT_SECONDS);
        try {
            while (status == null && conn.isConnected() && System.nanoTime() < deadline) {
                try {
                    status = answer.get(1, TimeUnit.SECONDS);
                } catch (TimeoutException waiting) {
                    // toujours pas de réponse : on revérifie que le joueur est encore là
                }
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return;
        } catch (ExecutionException e) {
            return;
        }
        if (!conn.isConnected()) return;
        if (status == ResourcePackStatus.SUCCESSFULLY_LOADED) {
            loadedAtConfig.add(uuid);
        } else if (status == ResourcePackStatus.DECLINED && required) {
            plugin.getLogger().info("Pack de ressources refusé par " + name + " : déconnecté.");
            conn.disconnect(Component.text("Le pack de ressources est obligatoire pour jouer.\n\n", NamedTextColor.RED)
                    .append(Component.text("Liste des serveurs → Modifier → Packs de ressources : Activés,\n"
                            + "puis reconnecte-toi.", NamedTextColor.GRAY)));
        } else {
            plugin.getLogger().warning("Pack de ressources : " + (status == null ? "pas de réponse" : status)
                    + " pour " + name + " pendant la configuration (" + url + "), nouvel essai en jeu.");
        }
    }

    @EventHandler
    public void onJoin(PlayerJoinEvent event) {
        UUID uuid = event.getPlayer().getUniqueId();
        if (!loadedAtConfig.remove(uuid)) awaitingPack.add(uuid);
    }

    /** Monde chargé côté client : le pack est proposé à ceux qui ne l'ont pas encore. */
    @EventHandler
    public void onClientLoaded(PlayerClientLoadedWorldEvent event) {
        Player player = event.getPlayer();
        if (awaitingPack.contains(player.getUniqueId())) send(player);
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent event) {
        awaitingPack.remove(event.getPlayer().getUniqueId());
        loadedAtConfig.remove(event.getPlayer().getUniqueId());
    }

    @EventHandler
    public void onStatus(PlayerResourcePackStatusEvent event) {
        if (packId == null || !packId.equals(event.getID())) return;
        Player player = event.getPlayer();
        awaitingPack.remove(player.getUniqueId());
        switch (event.getStatus()) {
            // La musique lancée avant la fin du chargement était muette : elle repart au tick suivant
            case SUCCESSFULLY_LOADED -> Bukkit.getScheduler().runTask(plugin,
                    () -> fr.dravenleroi.skydefender.Music.restart(player));
            case DECLINED -> player.sendMessage(Component.text(
                    "Pack de ressources refusé : la baguette, les sorts et les menus s'afficheront mal.",
                    NamedTextColor.RED));
            case FAILED_DOWNLOAD, INVALID_URL, FAILED_RELOAD -> {
                plugin.getLogger().warning("Pack de ressources : échec pour " + player.getName()
                        + " (" + event.getStatus() + ", " + urlFor(player.getVirtualHost()) + ").");
                player.sendMessage(Component.text("Le pack de ressources n'a pas pu être chargé ("
                        + event.getStatus() + ").", NamedTextColor.RED));
            }
            default -> { }
        }
    }

    // ── URL ──────────────────────────────────────────────────────────────────

    /**
     * URL du pack : l'URL fixe si elle est configurée, sinon l'adresse par laquelle le joueur a
     * rejoint le serveur. Pack sur le port Minecraft : le port qu'il a lui-même utilisé.
     */
    private URI urlFor(InetSocketAddress joined) {
        if (fixedUrl != null) return fixedUrl;
        String host = joined != null ? joined.getHostString() : null;
        if (host == null || host.isBlank()) host = Bukkit.getIp().isBlank() ? "localhost" : Bukkit.getIp();
        int port = gamePort != null && joined != null && joined.getPort() > 0 ? joined.getPort() : httpPort;
        return packUrl(host, port);
    }

    /** http://host:port/SkyDefender-pack.zip (adresse IPv6 entre crochets ; point final d'un nom DNS retiré). */
    private static URI packUrl(String host, int port) {
        String h = host.trim();
        int nul = h.indexOf('\0'); // clients moddés : marqueurs après un caractère nul
        if (nul >= 0) h = h.substring(0, nul);
        if (h.endsWith(".")) h = h.substring(0, h.length() - 1);
        if (h.contains(":") && !h.startsWith("[")) h = "[" + h + "]";
        return URI.create("http://" + h + ":" + port + "/" + FILE_NAME);
    }

    // ── Serveur HTTP séparé (repli) ──────────────────────────────────────────

    /** Clé (propriété système) du serveur HTTP en cours, retrouvé après un rechargement à chaud raté. */
    private static final String HTTP_SERVER_KEY = "skydefender.resourcepack.httpserver";

    private void startHttpServer(String bind, int port) throws IOException {
        if (System.getProperties().get(HTTP_SERVER_KEY) instanceof HttpServer orphan) {
            orphan.stop(0);
            System.getProperties().remove(HTTP_SERVER_KEY);
        }
        httpServer = HttpServer.create(new InetSocketAddress(bind, port), 0);
        httpServer.createContext("/", exchange -> {
            try (exchange) {
                String method = exchange.getRequestMethod();
                boolean head = "HEAD".equalsIgnoreCase(method);
                if (!head && !"GET".equalsIgnoreCase(method)) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }
                byte[] bytes = served.get(exchange.getRequestURI().getPath());
                if (bytes == null) {
                    exchange.sendResponseHeaders(404, -1);
                    return;
                }
                exchange.getResponseHeaders().set("Content-Type", "application/zip");
                exchange.sendResponseHeaders(200, head ? -1 : bytes.length);
                if (!head) {
                    try (OutputStream out = exchange.getResponseBody()) {
                        out.write(bytes);
                    }
                }
            }
        });
        httpExecutor = Executors.newFixedThreadPool(2, r -> {
            Thread t = new Thread(r, "SkyDefender-ResourcePack-HTTP");
            t.setDaemon(true);
            return t;
        });
        httpServer.setExecutor(httpExecutor);
        httpServer.start();
        System.getProperties().put(HTTP_SERVER_KEY, httpServer);
    }

    private void stopServers() {
        if (gamePort != null) {
            gamePort.uninstall();
            gamePort = null;
        }
        if (httpServer != null) {
            httpServer.stop(0);
            System.getProperties().remove(HTTP_SERVER_KEY, httpServer);
            httpServer = null;
        }
        if (httpExecutor != null) {
            httpExecutor.shutdownNow();
            httpExecutor = null;
        }
    }

    private static String sha1Hex(byte[] data) throws NoSuchAlgorithmException {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-1").digest(data));
    }
}
