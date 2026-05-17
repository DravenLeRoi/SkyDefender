package fr.DravenLeRoi.skyDefender.Spells;

import net.kyori.adventure.text.Component;
import org.bukkit.entity.Player;

import java.util.List;

public class Skyvence implements Spell{
    @Override
    public String getName() {
        return "Bon anniversaire Skyvence !";
    }

    @Override
    public List<Click> getSequence() {
        return List.of(Click.DOUBLE_RIGHT, Click.DOUBLE_RIGHT, Click.DOUBLE_RIGHT);
    }

    @Override
    public int getCooldownTicks() {
        return 20 * 5;
    }

    @Override
    public Type getType() {
        return Type.SKYVENCE;
    }

    @Override
    public boolean cast(Player player) {
        player.chat("Bon anniversaire Skyvence !");
        return true;
    }
}
