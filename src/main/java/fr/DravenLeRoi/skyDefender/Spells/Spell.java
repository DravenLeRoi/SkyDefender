package fr.DravenLeRoi.skyDefender.Spells;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.entity.Player;

import java.util.List;

public interface Spell {

    enum Click { LEFT, RIGHT, DOUBLE_LEFT, DOUBLE_RIGHT, SHIFT_LEFT, SHIFT_RIGHT }
    enum Type { OFFENSIVE, DEFENSIVE, CONTROL, MOBILITY, SKYVENCE }

    String getName();
    List<Click> getSequence();
    int getCooldownTicks(); // 👈 cooldown propre à chaque sort
    Type getType();

    boolean cast(Player player);
}
