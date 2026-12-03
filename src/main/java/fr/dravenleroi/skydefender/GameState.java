package fr.dravenleroi.skydefender;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;

/** Phases d'une partie. L'état courant est porté par le GameManager. */
public enum GameState {

    WAITING(Component.text("En attente").color(TextColor.color(122, 172, 255)), Ressources.WAITING),
    STARTING(Component.text("Démarrage").color(TextColor.color(0, 255, 83)), Ressources.STARTING),
    PLAYING(Component.text("En jeu").color(TextColor.color(255, 194, 1)), Ressources.PLAYING),
    ENDING(Component.text("Partie terminée").color(TextColor.color(118, 89, 38)), Ressources.ENDING);

    private final Component comp;
    private final Ressources res;

    GameState(Component comp, Ressources res) {
        this.comp = comp;
        this.res = res;
    }

    public Component displayName() {
        return comp;
    }

    public Ressources getRessources() {
        return res;
    }
}
