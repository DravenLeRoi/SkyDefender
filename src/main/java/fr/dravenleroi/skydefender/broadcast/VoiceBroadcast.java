package fr.dravenleroi.skydefender.broadcast;

import de.maxhenkel.voicechat.api.BukkitVoicechatService;
import de.maxhenkel.voicechat.api.Group;
import de.maxhenkel.voicechat.api.VoicechatApi;
import de.maxhenkel.voicechat.api.VoicechatConnection;
import de.maxhenkel.voicechat.api.VoicechatPlugin;
import de.maxhenkel.voicechat.api.VoicechatServerApi;
import de.maxhenkel.voicechat.api.events.EventRegistration;
import de.maxhenkel.voicechat.api.events.MicrophonePacketEvent;
import de.maxhenkel.voicechat.api.events.VoicechatServerStartedEvent;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.plugin.Plugin;

import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.logging.Level;

/**
 * Pont avec Simple Voice Chat (plugin « voicechat ») : seule classe du plugin qui touche à son
 * API. Elle n'est chargée que si le plugin est présent ({@link BroadcastFrame#start}).
 * <p>
 * Un joueur est « en broadcast » quand il est dans un groupe vocal nommé « broadcast » (c'est ce
 * que fait {@code /broadcastvoice}) ET qu'il a la permission de diffuser
 * ({@code voicechat_broadcast.broadcast} ou {@code svca.broadcast}) : mêmes règles que les
 * plugins voicechat_broadcast et SimpleVoiceChatAdmin, qui transmettent alors sa voix à tout le
 * monde.
 */
final class VoiceBroadcast implements VoicechatPlugin {

    static final String GROUP = "broadcast";
    static final String[] PERMISSIONS = {"voicechat_broadcast.broadcast", "svca.broadcast"};
    /** Voix considérée comme active pendant ce temps après le dernier paquet du micro (ms). */
    private static final long SPEAKING_MS = 300;

    private volatile VoicechatServerApi api;
    /** Heure du dernier paquet de micro de chaque joueur (écrite par le fil audio). */
    private final Map<UUID, Long> lastPacket = new ConcurrentHashMap<>();
    /** Faux tant que Simple Voice Chat n'a pas appelé nos événements (plugin rechargé à chaud). */
    private volatile boolean eventsLive;

    private VoiceBroadcast() {}

    /** Enregistre le pont auprès de Simple Voice Chat ; null si son API est indisponible. */
    static VoiceBroadcast register(Plugin plugin) {
        BukkitVoicechatService service = Bukkit.getServicesManager().load(BukkitVoicechatService.class);
        if (service == null) return null;
        VoiceBroadcast bridge = new VoiceBroadcast();
        // Les ponts des chargements précédents (pm reload) restent dans la liste de Simple Voice Chat, avec un jar
        // fermé : chaque paquet de micro levait « zip file closed ». On les retire avant de se déclarer.
        List<VoicechatPlugin> list = pluginList(plugin);
        if (list != null) list.removeIf(p -> p.getClass().getName().equals(VoiceBroadcast.class.getName()));
        service.registerPlugin(bridge);
        // Déjà démarré (rechargement à chaud) : Simple Voice Chat refait la table de ses événements, avec nous dedans
        if (list != null) regather(plugin);
        // Plugin rechargé à chaud : Simple Voice Chat a déjà initialisé ses plugins et ne nous
        // appellera pas. On récupère alors directement son API pour lire les groupes.
        Bukkit.getScheduler().runTaskLater(plugin, () -> {
            if (bridge.api == null) bridge.api = lookupApi(plugin);
        }, 40L);
        return bridge;
    }

    /** Arrêt du plugin : le pont se retire de Simple Voice Chat, qui ne garde rien de ce jar. */
    void unregister(Plugin plugin) {
        List<VoicechatPlugin> list = pluginList(plugin);
        if (list == null) return;
        list.removeIf(p -> p == this);
        regather(plugin);
    }

    /** Liste des extensions de Simple Voice Chat (la même que celle de son gestionnaire), ou null. */
    @SuppressWarnings("unchecked")
    private static List<VoicechatPlugin> pluginList(Plugin plugin) {
        try {
            Plugin voicechat = Bukkit.getPluginManager().getPlugin("voicechat");
            if (voicechat == null) return null;
            Class<?> main = Class.forName("de.maxhenkel.voicechat.Voicechat", true, voicechat.getClass().getClassLoader());
            Object service = main.getField("apiService").get(null);
            return service == null ? null : (List<VoicechatPlugin>) service.getClass().getMethod("getPlugins").invoke(service);
        } catch (ReflectiveOperationException | LinkageError | ClassCastException e) {
            plugin.getLogger().log(Level.INFO, "Liste des extensions de Simple Voice Chat introuvable", e);
            return null;
        }
    }

    /** Fait refaire à Simple Voice Chat sa table d'événements, s'il a déjà démarré (sinon il la fera lui-même). */
    private static void regather(Plugin plugin) {
        try {
            Plugin voicechat = Bukkit.getPluginManager().getPlugin("voicechat");
            if (voicechat == null) return;
            Class<?> manager = Class.forName("de.maxhenkel.voicechat.plugins.PluginManager", true, voicechat.getClass().getClassLoader());
            Object instance = manager.getMethod("instance").invoke(null);
            if (instance == null) return;
            Field events = manager.getDeclaredField("events");
            events.setAccessible(true);
            if (events.get(instance) == null) return;              // pas encore démarré
            Method gather = manager.getDeclaredMethod("gatherEvents");
            gather.setAccessible(true);
            gather.invoke(instance);
        } catch (ReflectiveOperationException | LinkageError | RuntimeException e) {
            plugin.getLogger().log(Level.INFO, "Événements de Simple Voice Chat non mis à jour", e);
        }
    }

    private static VoicechatServerApi lookupApi(Plugin plugin) {
        try {
            Plugin voicechat = Bukkit.getPluginManager().getPlugin("voicechat");
            if (voicechat == null) return null;
            Class<?> impl = Class.forName("de.maxhenkel.voicechat.plugins.impl.VoicechatServerApiImpl", true,
                    voicechat.getClass().getClassLoader());
            Object instance = impl.getMethod("instance").invoke(null);
            return instance instanceof VoicechatServerApi s ? s : null;
        } catch (ReflectiveOperationException | LinkageError e) {
            plugin.getLogger().log(Level.INFO, "API de Simple Voice Chat introuvable : pas de cadre de broadcast", e);
            return null;
        }
    }

    @Override
    public String getPluginId() {
        return "skydefender";
    }

    @Override
    public void initialize(VoicechatApi api) {
        if (api instanceof VoicechatServerApi s) this.api = s;
    }

    @Override
    public void registerEvents(EventRegistration registration) {
        eventsLive = true;
        registration.registerEvent(VoicechatServerStartedEvent.class, e -> api = e.getVoicechat());
        registration.registerEvent(MicrophonePacketEvent.class, e -> {
            VoicechatConnection sender = e.getSenderConnection();
            if (sender != null) lastPacket.put(sender.getPlayer().getUuid(), System.currentTimeMillis());
        });
    }

    /** Le joueur est-il en mode broadcast (groupe « broadcast » et permission de diffuser) ? */
    boolean isBroadcasting(Player player) {
        VoicechatServerApi a = api;
        if (a == null) return false;
        boolean allowed = false;
        for (String perm : PERMISSIONS) allowed |= player.hasPermission(perm);
        if (!allowed) return false;
        VoicechatConnection connection = a.getConnectionOf(player.getUniqueId());
        if (connection == null) return false;
        Group group = connection.getGroup();
        return group != null && group.getName() != null && group.getName().strip().equalsIgnoreCase(GROUP);
    }

    /**
     * Le joueur parle-t-il en ce moment ? Sans nos événements (plugin rechargé à chaud), on ne
     * peut pas le savoir : on considère qu'il parle, les ondes restent animées.
     */
    boolean isSpeaking(UUID id) {
        if (!eventsLive) return true;
        Long at = lastPacket.get(id);
        return at != null && System.currentTimeMillis() - at < SPEAKING_MS;
    }

    void forget(UUID id) {
        lastPacket.remove(id);
    }
}
