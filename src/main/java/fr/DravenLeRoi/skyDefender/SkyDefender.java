package fr.DravenLeRoi.skyDefender;

import fr.DravenLeRoi.skyDefender.Effects.Effect;
import fr.DravenLeRoi.skyDefender.Items.Wand;
import fr.DravenLeRoi.skyDefender.Spells.*;
import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

public final class SkyDefender extends JavaPlugin {

    public static SkyDefender inst;

    @Override
    public void onEnable() {
        // Plugin startup logic
        inst = this;

        SpellRegistry.register(new Fireball());
        SpellRegistry.register(new Teleport());
        SpellRegistry.register(new Apparition());
        SpellRegistry.register(new Ventus());
        SpellRegistry.register(new FulgurChaine());
        SpellRegistry.register(new MurDeFeu());
        SpellRegistry.register(new Skyvence());

        getServer().getPluginManager().registerEvents(new SpellListener(), this);

        for(Player ps : Bukkit.getOnlinePlayers())
            ps.give(new Wand().get());


        Bukkit.getScheduler().runTaskTimer(inst, Effect::updateIndicators, 0L, 2L); // toutes les 2 ticks
    }

    @Override
    public void onDisable() {
        // Plugin shutdown logic
    }

}
