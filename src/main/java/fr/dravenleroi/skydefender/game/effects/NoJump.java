package fr.dravenleroi.skydefender.game.effects;

import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.NamespacedKey;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.entity.LivingEntity;
import org.bukkit.inventory.EquipmentSlotGroup;

import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Empêche de sauter (gelé, stupéfixé) : force de saut ramenée à zéro par un modificateur qui ne s'enregistre pas. L'effet
 * « Saut amélioré » de niveau 128, qui servait à cela, fait au contraire sauter à plus de 10 blocs par tick.
 */
public final class NoJump {

    private NoJump() {}

    private static final NamespacedKey KEY = new NamespacedKey("skydefender", "no_jump");

    /** Créatures retenues pour une durée : tick de fin. */
    private static final Map<UUID, Integer> until = new HashMap<>();

    static void hold(LivingEntity e) {
        AttributeInstance jump = e.getAttribute(Attribute.JUMP_STRENGTH);
        if (jump == null || jump.getModifier(KEY) != null) return;
        jump.addTransientModifier(new AttributeModifier(KEY, -1, AttributeModifier.Operation.MULTIPLY_SCALAR_1,
                EquipmentSlotGroup.ANY));
    }

    static void release(LivingEntity e) {
        AttributeInstance jump = e.getAttribute(Attribute.JUMP_STRENGTH);
        if (jump != null && jump.getModifier(KEY) != null) jump.removeModifier(KEY);
    }

    /** Créature ou mannequin : plus de saut pendant {@code ticks} (pour un joueur, voir {@link Effect}). */
    public static void hold(LivingEntity e, int ticks) {
        UUID id = e.getUniqueId();
        until.merge(id, Bukkit.getCurrentTick() + ticks, Math::max);
        hold(e);
        Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> {
            Integer end = until.get(id);
            if (end != null && Bukkit.getCurrentTick() < end) return;   // repris entre-temps pour plus longtemps
            until.remove(id);
            release(e);
        }, ticks);
    }
}
