package fr.dravenleroi.skydefender.resourcepack;

import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelPipeline;
import net.kyori.adventure.key.Key;
import org.bukkit.plugin.Plugin;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.logging.Level;

/**
 * Sert le pack de ressources en HTTP sur le port du serveur Minecraft lui-même : aucun second
 * port à ouvrir ni à rediriger.
 *
 * <p>Un aiguilleur est placé en tête de chaque nouvelle connexion du serveur. Il lit les premiers
 * octets : une requête HTTP ({@code GET } ou {@code HEAD}) reçoit le zip puis la connexion est
 * fermée ; tout le reste (connexion de jeu, ping de la liste des serveurs, proxy) lui est rendu
 * intact, et l'aiguilleur se retire. Pas de confusion possible : le 2e octet d'une connexion
 * Minecraft est l'identifiant du paquet de handshake (0), jamais une lettre.</p>
 *
 * <p>Branché via {@code io.papermc.paper.network.ChannelInitializeListenerHolder}, interne à Paper
 * (pas d'API publique pour les connexions) : il est atteint par réflexion, et si une version de
 * Paper le change, {@link #install} renvoie null et le plugin repasse sur son port HTTP séparé.</p>
 */
final class GamePortPackServer {

    private static final Key KEY = Key.key("skydefender", "resource_pack_http");
    private static final String HANDLER_NAME = "skydefender_pack_http";
    private static final String HOLDER = "io.papermc.paper.network.ChannelInitializeListenerHolder";
    private static final String LISTENER = "io.papermc.paper.network.ChannelInitializeListener";
    /** En-têtes d'une requête HTTP au-delà desquels on abandonne (requête anormale). */
    private static final int MAX_REQUEST_BYTES = 8192;

    private final Method removeListener;
    /** Fichiers servis : chemin de la requête (« /nom.zip ») → contenu. Complété en cours de route. */
    private final Map<String, byte[]> files;

    private GamePortPackServer(Method removeListener, Map<String, byte[]> files) {
        this.removeListener = removeListener;
        this.files = files;
    }

    /**
     * Branche l'aiguilleur sur les futures connexions du serveur. Null si Paper ne le permet pas
     * (classe interne absente ou modifiée) : l'appelant sert alors le pack sur un port séparé.
     */
    static GamePortPackServer install(Plugin plugin, Map<String, byte[]> files) {
        try {
            Class<?> holder = Class.forName(HOLDER);
            Class<?> listenerType = Class.forName(LISTENER);
            Method add = holder.getMethod("addListener", Key.class, listenerType);
            Method remove = holder.getMethod("removeListener", Key.class);
            // Écouteur laissé par un rechargement à chaud précédent (autre classloader) : remplacé
            remove.invoke(null, KEY);

            GamePortPackServer server = new GamePortPackServer(remove, files);
            InvocationHandler handler = (proxy, method, args) -> switch (method.getName()) {
                case "afterInitChannel" -> {
                    server.attach((Channel) args[0]);
                    yield null;
                }
                case "equals" -> proxy == args[0];
                case "hashCode" -> System.identityHashCode(proxy);
                case "toString" -> "SkyDefender resource pack HTTP";
                default -> null;
            };
            Object listener = Proxy.newProxyInstance(listenerType.getClassLoader(), new Class<?>[]{listenerType}, handler);
            add.invoke(null, KEY, listener);
            return server;
        } catch (ReflectiveOperationException | LinkageError | RuntimeException e) {
            plugin.getLogger().log(Level.WARNING, "Pack sur le port Minecraft impossible avec cette version de Paper.", e);
            return null;
        }
    }

    /** Débranche l'aiguilleur (les connexions déjà ouvertes ne sont pas touchées). */
    void uninstall() {
        try {
            removeListener.invoke(null, KEY);
        } catch (ReflectiveOperationException | RuntimeException ignored) {
            // Serveur en cours d'arrêt : rien à débrancher
        }
    }

    private void attach(Channel channel) {
        ChannelPipeline pipeline = channel.pipeline();
        if (pipeline.get(HANDLER_NAME) == null) pipeline.addFirst(HANDLER_NAME, new Sniffer());
    }

    /** Aiguilleur d'une connexion : HTTP vers le pack, tout le reste vers Minecraft. */
    private final class Sniffer extends ChannelInboundHandlerAdapter {
        private ByteBuf received;
        private boolean http;

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (!(msg instanceof ByteBuf in)) {
                ctx.fireChannelRead(msg);
                return;
            }
            if (received == null) received = ctx.alloc().buffer(Math.max(64, in.readableBytes()));
            received.writeBytes(in);
            in.release();

            if (!http) {
                int verdict = classify(received);
                if (verdict == 0) return;                      // pas encore assez d'octets
                if (verdict < 0) {                             // connexion Minecraft : rendue intacte
                    ByteBuf data = received;
                    received = null;
                    ctx.pipeline().remove(this);
                    ctx.fireChannelRead(data);
                    return;
                }
                http = true;
                // Connexion HTTP : les gestionnaires Minecraft (délai d'inactivité, décodeurs) sont
                // retirés, sinon ils couperaient un téléchargement long faute de paquets de jeu
                List<String> others = new ArrayList<>();
                for (Map.Entry<String, ChannelHandler> e : ctx.pipeline()) if (e.getValue() != this) others.add(e.getKey());
                for (String name : others) {
                    try { ctx.pipeline().remove(name); } catch (RuntimeException ignored) { }
                }
            }

            int end = indexOfHeadersEnd(received);
            if (end < 0) {
                if (received.readableBytes() > MAX_REQUEST_BYTES) close(ctx);
                return;
            }
            String head = received.toString(0, end, StandardCharsets.ISO_8859_1);
            received.release();
            received = null;
            respond(ctx, head);
        }

        private void respond(ChannelHandlerContext ctx, String head) {
            String[] line = head.split("\r\n", 2)[0].split(" ");
            String method = line[0];
            String target = line.length > 1 ? line[1] : "/";
            int query = target.indexOf('?');
            if (query >= 0) target = target.substring(0, query);
            boolean headOnly = "HEAD".equals(method);

            byte[] pack = files.get(target);
            if (pack == null) {
                byte[] body = "Not found".getBytes(StandardCharsets.US_ASCII);
                ctx.write(Unpooled.wrappedBuffer(header("404 Not Found", "text/plain", body.length)));
                ctx.writeAndFlush(headOnly ? Unpooled.EMPTY_BUFFER : Unpooled.wrappedBuffer(body))
                        .addListener(ChannelFutureListener.CLOSE);
                return;
            }
            ctx.write(Unpooled.wrappedBuffer(header("200 OK", "application/zip", pack.length)));
            // Le tableau du pack est partagé, jamais copié : chaque connexion l'enveloppe
            ctx.writeAndFlush(headOnly ? Unpooled.EMPTY_BUFFER : Unpooled.wrappedBuffer(pack))
                    .addListener(ChannelFutureListener.CLOSE);
        }

        private byte[] header(String status, String type, int length) {
            return ("HTTP/1.1 " + status + "\r\n"
                    + "Content-Type: " + type + "\r\n"
                    + "Content-Length: " + length + "\r\n"
                    + "Cache-Control: no-cache\r\n"
                    + "Connection: close\r\n\r\n").getBytes(StandardCharsets.US_ASCII);
        }

        private void close(ChannelHandlerContext ctx) {
            if (received != null) { received.release(); received = null; }
            ctx.close();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (received != null) { received.release(); received = null; }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            if (http) close(ctx);
            else ctx.fireExceptionCaught(cause);
        }
    }

    /** 1 : requête HTTP ({@code GET } / {@code HEAD}), -1 : autre chose, 0 : pas encore assez d'octets. */
    private static int classify(ByteBuf buf) {
        int get = matches(buf, "GET "), head = matches(buf, "HEAD");
        if (get == 1 || head == 1) return 1;
        if (get == 0 || head == 0) return 0;
        return -1;
    }

    /** 1 : le début correspond, 0 : correspond jusqu'ici mais incomplet, -1 : ne correspond pas. */
    private static int matches(ByteBuf buf, String prefix) {
        int n = Math.min(buf.readableBytes(), prefix.length());
        for (int i = 0; i < n; i++)
            if (buf.getByte(buf.readerIndex() + i) != prefix.charAt(i)) return -1;
        return n == prefix.length() ? 1 : 0;
    }

    /** Position de la fin des en-têtes (avant {@code \r\n\r\n}), -1 si pas encore reçue. */
    private static int indexOfHeadersEnd(ByteBuf buf) {
        int start = buf.readerIndex(), end = buf.writerIndex() - 3;
        for (int i = start; i < end; i++)
            if (buf.getByte(i) == '\r' && buf.getByte(i + 1) == '\n' && buf.getByte(i + 2) == '\r' && buf.getByte(i + 3) == '\n')
                return i - start;
        return -1;
    }
}
