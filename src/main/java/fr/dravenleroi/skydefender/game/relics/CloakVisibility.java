package fr.dravenleroi.skydefender.game.relics;

import com.mojang.datafixers.util.Pair;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.ChannelPromise;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientGamePacketListener;
import net.minecraft.network.protocol.game.ClientboundBundlePacket;
import net.minecraft.network.protocol.game.ClientboundSetEntityDataPacket;
import net.minecraft.network.protocol.game.ClientboundSetEquipmentPacket;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import org.bukkit.Bukkit;
import org.bukkit.craftbukkit.entity.CraftPlayer;
import org.bukkit.entity.Player;
import org.bukkit.inventory.EquipmentSlot;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Ce que les autres joueurs voient d'un porteur de la Cape d'invisibilité.
 *
 * On ne cache PAS le joueur (hidePlayer) : sans entité côté client, plus de boîte de collision, et on ne
 * pourrait plus le toucher en frappant dans le vide. Le porteur garde un effet d'invisibilité (corps invisible,
 * pseudo caché, coups et particules de coup normaux) et un filtre posé sur la connexion de chaque joueur
 * réécrit, pour les joueurs EN JEU, ce que le serveur envoie sur lui :
 *  - équipement (armure, objets en main) : vide, quand il change comme quand le joueur arrive à portée ;
 *  - particules d'effets de potion : aucune ;
 *  - flèches et dards plantés dans le corps : aucun ;
 *  - feu, sprint (poussière soulevée) et surbrillance : retirés (sauf la lueur du Maître de la Mort).
 * Les spectateurs, joueurs éliminés et hôtes hors partie reçoivent tout tel quel : ils le voient translucide,
 * comme un coéquipier invisible en vanilla.
 */
final class CloakVisibility {

    private CloakVisibility() {}

    private static final String HANDLER = "skydefender_cloak";
    private static final EquipmentSlot[] SLOTS = {EquipmentSlot.HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.FEET,
            EquipmentSlot.LEGS, EquipmentSlot.CHEST, EquipmentSlot.HEAD};

    /** Identifiants d'entité des porteurs de la cape (lu par les fils réseau). */
    private static final Set<Integer> cloaked = ConcurrentHashMap.newKeySet();
    /** Porteurs dont la lueur reste visible (Maître de la Mort). */
    private static final Set<Integer> glowAllowed = ConcurrentHashMap.newKeySet();
    /** Joueurs qui voient la vérité (spectateurs, éliminés, hors partie). */
    private static final Set<UUID> truthViewers = ConcurrentHashMap.newKeySet();

    private static final int FLAGS_ID, PARTICLES_ID, ARROWS_ID, STINGERS_ID;
    private static final EntityDataAccessor<Byte> FLAGS;
    private static final EntityDataAccessor<List<net.minecraft.core.particles.ParticleOptions>> PARTICLES;
    private static final EntityDataAccessor<Integer> ARROWS, STINGERS;
    private static final byte ON_FIRE = 0x01, SPRINTING = 0x08, GLOWING = 0x40;

    static {
        try {
            FLAGS = accessor(Entity.class, "DATA_SHARED_FLAGS_ID");
            PARTICLES = accessor(LivingEntity.class, "DATA_EFFECT_PARTICLES");
            ARROWS = accessor(LivingEntity.class, "DATA_ARROW_COUNT_ID");
            STINGERS = accessor(LivingEntity.class, "DATA_STINGER_COUNT_ID");
        } catch (ReflectiveOperationException e) {
            throw new IllegalStateException("Cape d'invisibilité : accès aux données d'entité impossible", e);
        }
        FLAGS_ID = FLAGS.id();
        PARTICLES_ID = PARTICLES.id();
        ARROWS_ID = ARROWS.id();
        STINGERS_ID = STINGERS.id();
    }

    @SuppressWarnings("unchecked")
    private static <T> EntityDataAccessor<T> accessor(Class<?> owner, String field) throws ReflectiveOperationException {
        Field f = owner.getDeclaredField(field);
        f.setAccessible(true);
        return (EntityDataAccessor<T>) f.get(null);
    }

    // ── État (fil principal) ─────────────────────────────────────────────────

    static boolean isCloaked(Player p) {
        return cloaked.contains(p.getEntityId());
    }

    static void setGlowAllowed(Player p, boolean allowed) {
        if (allowed) glowAllowed.add(p.getEntityId());
        else glowAllowed.remove(p.getEntityId());
    }

    /** Le joueur met la cape : les joueurs en jeu ne voient plus son équipement. */
    static void cloak(Player wearer) {
        if (!cloaked.add(wearer.getEntityId())) return;
        // Flèches et dards déjà plantés : leur nombre n'est renvoyé que lorsqu'il change, ils suivraient le porteur
        wearer.setArrowsInBody(0);
        wearer.setBeeStingersInBody(0);
        for (Player viewer : Bukkit.getOnlinePlayers())
            if (viewer != wearer && !truthViewers.contains(viewer.getUniqueId()))
                viewer.sendEquipmentChange(wearer, empty());
    }

    /** Le joueur retire la cape (ou la perd) : tout le monde revoit son équipement. */
    static void uncloak(Player wearer) {
        if (!cloaked.remove(wearer.getEntityId())) return;
        if (!wearer.isOnline()) return;
        Map<EquipmentSlot, org.bukkit.inventory.ItemStack> real = real(wearer);
        for (Player viewer : Bukkit.getOnlinePlayers())
            if (viewer != wearer) viewer.sendEquipmentChange(wearer, real);
    }

    /** Met à jour qui voit la vérité ; renvoie l'équipement des porteurs à ceux dont le statut change. */
    static void updateViewer(Player viewer, boolean truth) {
        boolean changed = truth ? truthViewers.add(viewer.getUniqueId()) : truthViewers.remove(viewer.getUniqueId());
        if (!changed || cloaked.isEmpty()) return;
        for (Player wearer : Bukkit.getOnlinePlayers()) {
            if (wearer == viewer || !cloaked.contains(wearer.getEntityId())) continue;
            viewer.sendEquipmentChange(wearer, truth ? real(wearer) : empty());
        }
    }

    static void forget(Player p) {
        cloaked.remove(p.getEntityId());
        glowAllowed.remove(p.getEntityId());
        truthViewers.remove(p.getUniqueId());
    }

    static void clear() {
        cloaked.clear();
        glowAllowed.clear();
    }

    private static Map<EquipmentSlot, org.bukkit.inventory.ItemStack> empty() {
        Map<EquipmentSlot, org.bukkit.inventory.ItemStack> m = new EnumMap<>(EquipmentSlot.class);
        for (EquipmentSlot s : SLOTS) m.put(s, null);
        return m;
    }

    private static Map<EquipmentSlot, org.bukkit.inventory.ItemStack> real(Player p) {
        Map<EquipmentSlot, org.bukkit.inventory.ItemStack> m = new EnumMap<>(EquipmentSlot.class);
        for (EquipmentSlot s : SLOTS) m.put(s, p.getEquipment().getItem(s));
        return m;
    }

    // ── Filtre réseau ────────────────────────────────────────────────────────

    static void inject(Player viewer) {
        try {
            Channel ch = ((CraftPlayer) viewer).getHandle().connection.connection.channel;
            if (ch == null) return;
            Filter filter = new Filter(viewer.getUniqueId(), viewer.getEntityId());
            // À la suite du retrait demandé par uninject : après un rechargement du plugin, l'ancien filtre ne doit ni
            // rester en place, ni emporter celui-ci
            ch.eventLoop().execute(() -> {
                ChannelPipeline line = ch.pipeline();
                if (line.get(HANDLER) != null) line.remove(HANDLER);
                if (line.get("packet_handler") != null) line.addBefore("packet_handler", HANDLER, filter);
            });
        } catch (RuntimeException e) {
            Bukkit.getLogger().warning("[SkyDefender] Cape d'invisibilité : filtre non posé pour " + viewer.getName() + " (" + e + ")");
        }
    }

    static void uninject(Player viewer) {
        try {
            Channel ch = ((CraftPlayer) viewer).getHandle().connection.connection.channel;
            if (ch != null && ch.pipeline().get(HANDLER) != null)
                ch.eventLoop().execute(() -> {
                    if (ch.pipeline().get(HANDLER) != null) ch.pipeline().remove(HANDLER);
                });
        } catch (RuntimeException ignored) {
            // connexion déjà fermée
        }
    }

    private static final class Filter extends ChannelDuplexHandler {
        private final UUID viewer;
        private final int selfId;

        Filter(UUID viewer, int selfId) {
            this.viewer = viewer;
            this.selfId = selfId;
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg, ChannelPromise promise) throws Exception {
            if (!cloaked.isEmpty() && !truthViewers.contains(viewer)) {
                try {
                    msg = rewrite(msg);
                } catch (RuntimeException ignored) {
                    // en cas de surprise, le paquet part tel quel plutôt que de couper la connexion
                }
            }
            super.write(ctx, msg, promise);
        }

        private Object rewrite(Object msg) {
            if (msg instanceof ClientboundSetEquipmentPacket p) {
                int id = p.getEntity();
                if (id == selfId || !cloaked.contains(id)) return msg;
                List<Pair<net.minecraft.world.entity.EquipmentSlot, ItemStack>> slots = new ArrayList<>();
                for (Pair<net.minecraft.world.entity.EquipmentSlot, ItemStack> s : p.getSlots())
                    slots.add(Pair.of(s.getFirst(), ItemStack.EMPTY));
                return new ClientboundSetEquipmentPacket(id, slots);
            }
            if (msg instanceof ClientboundSetEntityDataPacket p) {
                int id = p.id();
                if (id == selfId || !cloaked.contains(id)) return msg;
                List<SynchedEntityData.DataValue<?>> values = new ArrayList<>(p.packedItems().size());
                boolean glow = glowAllowed.contains(id);
                for (SynchedEntityData.DataValue<?> v : p.packedItems()) {
                    if (v.id() == FLAGS_ID && v.value() instanceof Byte b) {
                        byte mask = (byte) (ON_FIRE | SPRINTING | (glow ? 0 : GLOWING));
                        values.add(SynchedEntityData.DataValue.create(FLAGS, (byte) (b & ~mask)));
                    } else if (v.id() == PARTICLES_ID) {
                        values.add(SynchedEntityData.DataValue.create(PARTICLES, List.of()));
                    } else if (v.id() == ARROWS_ID) {
                        values.add(SynchedEntityData.DataValue.create(ARROWS, 0));
                    } else if (v.id() == STINGERS_ID) {
                        values.add(SynchedEntityData.DataValue.create(STINGERS, 0));
                    } else {
                        values.add(v);
                    }
                }
                return new ClientboundSetEntityDataPacket(id, values);
            }
            if (msg instanceof ClientboundBundlePacket bundle) {
                List<Packet<? super ClientGamePacketListener>> out = new ArrayList<>();
                boolean changed = false;
                for (Packet<? super ClientGamePacketListener> sub : bundle.subPackets()) {
                    Object r = rewrite(sub);
                    if (r != sub) changed = true;
                    @SuppressWarnings("unchecked")
                    Packet<? super ClientGamePacketListener> cast = (Packet<? super ClientGamePacketListener>) r;
                    out.add(cast);
                }
                return changed ? new ClientboundBundlePacket(out) : msg;
            }
            return msg;
        }
    }
}
