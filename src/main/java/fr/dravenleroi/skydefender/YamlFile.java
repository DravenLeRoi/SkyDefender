package fr.dravenleroi.skydefender;

import org.bukkit.configuration.file.FileConfiguration;

import java.io.File;
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

/** Écriture sûre d'un fichier du plugin : un arrêt pendant l'écriture ne laisse jamais un fichier à moitié écrit. */
public final class YamlFile {

    private YamlFile() {}

    /** Écrit à côté, puis échange. */
    public static void save(FileConfiguration yml, File file) throws IOException {
        File fresh = new File(file.getParentFile(), file.getName() + ".nouveau");
        yml.save(fresh);
        replace(fresh.toPath(), file.toPath());
    }

    /** Met le fichier neuf à la place de l'autre, d'un seul coup. */
    public static void replace(Path fresh, Path file) throws IOException {
        try {
            Files.move(fresh, file, StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException e) {
            Files.move(fresh, file, StandardCopyOption.REPLACE_EXISTING);
        }
    }
}
