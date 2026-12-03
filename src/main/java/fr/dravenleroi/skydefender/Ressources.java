package fr.dravenleroi.skydefender;

import net.kyori.adventure.key.Key;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;

public enum Ressources {

    TITRE('\uE000'),
    LOGO('\uE001'),
    TEAMS_GUI('\uE002'),
    OFFSET('\uE003'),
    WAITING('\uE004'),
    STARTING('\uE005'),
    PLAYING('\uE006'),
    ENDING('\uE007'),
    DEF('\uE008'),
    ATT('\uE009'),
    SPEC('\uE010'),
    HOST('\uE011'),
    INFO('\uE012'),
    DEATHS('\uE013'),
    HEART('\uE014');

    private final char character;

    Ressources(char character) {
        this.character = character;
    }

    public Component asComponent() {
        return Component.text("")
                .font(Key.key("minecraft", "default"))
                .append(
                        Component.text(String.valueOf(character))
                                .font(Key.key("minecraft", "custom"))
                                .color(TextColor.color(255, 255, 255))
                                .decoration(TextDecoration.ITALIC, false)
                );
    }

    public Component asGUITitle() {
        return OFFSET.asComponent()
                .append(asComponent());
    }

    public String asString() {
        return String.valueOf(character);
    }
}
