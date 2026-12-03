package fr.dravenleroi.skydefender;

import org.bukkit.Material;
import org.bukkit.configuration.file.YamlConfiguration;
import org.bukkit.entity.Player;
import org.bukkit.inventory.ItemStack;
import org.bukkit.util.io.BukkitObjectInputStream;
import org.bukkit.util.io.BukkitObjectOutputStream;
import org.yaml.snakeyaml.external.biz.base64Coder.Base64Coder;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.nio.file.Path;
import java.util.*;

public class InventorySystem {
    private final File sharedFile;

    public InventorySystem(Path saveFolder) {
        saveFolder.toFile().mkdirs();
        this.sharedFile = saveFolder.resolve("inv.yml").toFile();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Sauvegarde l'inventaire complet du joueur dans le fichier partagé
    // ─────────────────────────────────────────────────────────────────────────
    public void saveInventory(Player player) throws IOException {
        ItemStack[] contents = buildFullInventory(player);

        YamlConfiguration config = new YamlConfiguration();
        config.set("inv", serialize(contents));
        YamlFile.save(config, sharedFile);
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Donne au joueur l'inventaire partagé
    // ─────────────────────────────────────────────────────────────────────────
    public void giveInventory(Player player) throws IOException, ClassNotFoundException {
        player.getInventory().clear();
        if (!sharedFile.exists()) return;

        YamlConfiguration config = YamlConfiguration.loadConfiguration(sharedFile);
        String data = config.getString("inv");
        if (data == null) return; // fichier vide ou abîmé : pas de kit de départ, mais la partie démarre

        ItemStack[] contents = deserialize(data);
        if (contents.length < 40) return;

        player.getInventory().setContents(      Arrays.copyOfRange(contents, 0,  36));
        player.getInventory().setArmorContents( Arrays.copyOfRange(contents, 36, 40));
        player.getInventory().setItemInOffHand( contents.length > 40 ? contents[40] : null);
        player.updateInventory();
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Récupère les objets supplémentaire d'un joueur
    // ─────────────────────────────────────────────────────────────────────────
    public List<ItemStack> getExtraItems(Player player) throws IOException, ClassNotFoundException {
        ItemStack[] current = buildFullInventory(player);

        if (!sharedFile.exists()) return Arrays.asList(current);

        YamlConfiguration config = YamlConfiguration.loadConfiguration(sharedFile);
        ItemStack[] saved = deserialize(config.getString("inv"));

        Set<Material> savedMaterials = new HashSet<>();
        for (ItemStack item : saved) {
            if (item == null) continue;
            savedMaterials.add(item.getType());
        }

        List<ItemStack> extras = new ArrayList<>();
        for (ItemStack item : current) {
            if (item == null) continue;
            if (!savedMaterials.contains(item.getType())) {
                extras.add(item.clone());
            }
        }
        return extras;
    }

    // ─────────────────────────────────────────────────────────────────────────
    // Utilitaires privés
    // ─────────────────────────────────────────────────────────────────────────

    private ItemStack[] buildFullInventory(Player player) {
        ItemStack[] full = new ItemStack[41];
        System.arraycopy(player.getInventory().getContents(),      0, full, 0,  36);
        System.arraycopy(player.getInventory().getArmorContents(), 0, full, 36,  4);
        full[40] = player.getInventory().getItemInOffHand();
        return full;
    }

    private String serialize(ItemStack[] items) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (BukkitObjectOutputStream out = new BukkitObjectOutputStream(bytes)) {
            out.writeInt(items.length);
            for (ItemStack item : items) out.writeObject(item);
        }
        return Base64Coder.encodeLines(bytes.toByteArray());
    }

    private ItemStack[] deserialize(String data) throws IOException, ClassNotFoundException {
        byte[] bytes = Base64Coder.decodeLines(data);
        try (BukkitObjectInputStream in = new BukkitObjectInputStream(new ByteArrayInputStream(bytes))) {
            ItemStack[] items = new ItemStack[in.readInt()];
            for (int i = 0; i < items.length; i++) items[i] = (ItemStack) in.readObject();
            return items;
        }
    }
}