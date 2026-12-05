package fr.dravenleroi.skydefender.game.ores;

import org.bukkit.Material;

/**
 * Minerais posés par le plugin. Les trois minerais spéciaux, en pierre et en deepslate, sont des blocs du Nether retexturés par le pack
 * (le jeu n'a pas de Nether) : voir tools/resourcepack/minerais.py et la section 18 de resourcepack/CONTRAT.md.
 * {@code deep} : bloc utilisé quand la roche d'origine est de la deepslate ou du tuf.
 */
public enum OreKind {

    COAL(Material.COAL_ORE, Material.DEEPSLATE_COAL_ORE, 8, 20),
    IRON(Material.IRON_ORE, Material.DEEPSLATE_IRON_ORE, 3, 7),
    GOLD(Material.GOLD_ORE, Material.DEEPSLATE_GOLD_ORE, 3, 8),
    REDSTONE(Material.REDSTONE_ORE, Material.DEEPSLATE_REDSTONE_ORE, 3, 7),
    LAPIS(Material.LAPIS_ORE, Material.DEEPSLATE_LAPIS_ORE, 2, 6),
    DIAMOND(Material.DIAMOND_ORE, Material.DEEPSLATE_DIAMOND_ORE, 2, 6),
    /** Poudre de Cheminette : des fragments, pour de l'expérience ou la poudre du réseau de cheminées. */
    FLOO(Material.NETHER_QUARTZ_ORE, Material.CHISELED_NETHER_BRICKS, 1, 3),
    /** Cristal de Patronus : 8 cristaux font un Souvenir heureux. */
    PATRONUS(Material.NETHER_GOLD_ORE, Material.CRACKED_NETHER_BRICKS, 1, 3),
    /** Éclat de pierre philosophale : 3 éclats font la Pierre philosophale. */
    PHILOSOPHER(Material.RED_NETHER_BRICKS, Material.ANCIENT_DEBRIS, 1, 1);

    final Material stone, deep;
    final int minSize, maxSize;

    OreKind(Material stone, Material deep, int minSize, int maxSize) {
        this.stone = stone;
        this.deep = deep;
        this.minSize = minSize;
        this.maxSize = maxSize;
    }

    boolean special() {
        return this == FLOO || this == PATRONUS || this == PHILOSOPHER;
    }

    /** Minerai spécial porté par ce bloc (les blocs du Nether retexturés), ou null. */
    static OreKind specialOf(Material m) {
        return switch (m) {
            case NETHER_QUARTZ_ORE, CHISELED_NETHER_BRICKS -> FLOO;
            case NETHER_GOLD_ORE, CRACKED_NETHER_BRICKS -> PATRONUS;
            case ANCIENT_DEBRIS, RED_NETHER_BRICKS -> PHILOSOPHER;
            default -> null;
        };
    }

    /**
     * Part des blocs retirés quand ils touchent l'air ou un liquide, comme Minecraft le fait pour cacher ses minerais
     * précieux dans la roche. Calée (avec la taille des veines) sur les veines visibles d'un monde normal.
     */
    double exposedDiscard() {
        return switch (this) {
            case DIAMOND -> 0.6;
            case LAPIS -> 0.5;
            case GOLD -> 0.3;
            default -> 0;
        };
    }

    /** Taille moyenne d'une veine (mesurée elle aussi sur un monde normal). */
    double meanSize() {
        return (minSize + maxSize) / 2.0;
    }

    /**
     * Part de la roche occupée à ×1 par ce minerai, en %, par couche de profondeur. Mesurée le 2026-11-29 sur
     * 4 000 chunks d'un monde Minecraft 26.1 normal, à profondeur comparable : haut (y &gt; 44) = y 0 à 100 de
     * Minecraft, milieu (y 19 à 44) = y -30 à -1, profond (y ≤ 18) = y -64 à -31. Pas de cuivre ni d'émeraude dans
     * le jeu. Minerais spéciaux : comptés à part.
     */
    double share(int layer) {
        double[] s = switch (this) {
            //                          haut    milieu  profond
            case COAL -> new double[]{0.5924, 0.0010, 0};
            case IRON -> new double[]{0.4228, 0.2694, 0.0876};
            case GOLD -> new double[]{0.0449, 0.1814, 0.1192};
            case REDSTONE -> new double[]{0.0281, 0.1116, 0.3406};
            case LAPIS -> new double[]{0.0855, 0.1244, 0.0600};
            case DIAMOND -> new double[]{0.0048, 0.1317, 0.2072};
            case FLOO, PATRONUS, PHILOSOPHER -> new double[]{0, 0, 0};
        };
        return s[layer];
    }
}
