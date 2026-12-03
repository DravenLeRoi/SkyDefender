package fr.dravenleroi.skydefender;

import net.minecraft.network.protocol.game.ClientboundSetEntityDataPacket;
import net.minecraft.network.syncher.EntityDataAccessor;
import net.minecraft.network.syncher.SynchedEntityData;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import org.bukkit.craftbukkit.entity.CraftEntity;
import org.bukkit.craftbukkit.entity.CraftPlayer;
import org.bukkit.entity.Player;

import java.lang.reflect.Field;
import java.util.List;

public class GlowUtils {

    private static final int GLOWING_FLAG = 0x40;
    private static final EntityDataAccessor<Byte> DATA_FLAGS;

    static {
        try {
            Field field = Entity.class.getDeclaredField("DATA_SHARED_FLAGS_ID");
            field.setAccessible(true);
            //noinspection unchecked
            DATA_FLAGS = (EntityDataAccessor<Byte>) field.get(null);
        } catch (NoSuchFieldException | IllegalAccessException e) {
            throw new RuntimeException("Impossible d'accéder à DATA_SHARED_FLAGS_ID", e);
        }
    }

    public static void apply(org.bukkit.entity.Entity entity, Player receiver) {
        send(entity, receiver, true);
    }

    public static void unapply(org.bukkit.entity.Entity entity, Player receiver) {
        send(entity, receiver, false);
    }

    private static void send(org.bukkit.entity.Entity entity, Player receiver, boolean glowing) {
        ServerPlayer serverPlayer = ((CraftPlayer) receiver).getHandle();
        Entity nmsEntity = ((CraftEntity) entity).getHandle();

        byte currentFlags = nmsEntity.getEntityData().get(DATA_FLAGS);
        // L'extinction renvoie l'état réel : qui brille pour tous (Maître de la Mort, ombre…) continue de briller
        byte newFlags = glowing ? (byte) (currentFlags | GLOWING_FLAG) : currentFlags;

        ClientboundSetEntityDataPacket packet = new ClientboundSetEntityDataPacket(
                nmsEntity.getId(),
                List.of(SynchedEntityData.DataValue.create(DATA_FLAGS, newFlags))
        );

        serverPlayer.connection.send(packet);
    }
}