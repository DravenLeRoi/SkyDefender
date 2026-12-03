package fr.dravenleroi.skydefender.game.spells;

import fr.dravenleroi.skydefender.furniture.FurnitureListener;
import fr.dravenleroi.skydefender.game.Flag;
import fr.dravenleroi.skydefender.game.GamePlayerInteracts;
import fr.dravenleroi.skydefender.game.ores.OreGenerator;
import fr.dravenleroi.skydefender.game.spells.system.Aimable;
import fr.dravenleroi.skydefender.game.spells.system.Spell;
import fr.dravenleroi.skydefender.game.spells.system.SpellAim;
import fr.dravenleroi.skydefender.game.spells.system.SpellBolt;
import fr.dravenleroi.skydefender.game.spells.system.SpellDamage;
import fr.dravenleroi.skydefender.game.spells.system.SpellFx;
import fr.dravenleroi.skydefender.game.spells.system.SpellParam;
import fr.dravenleroi.skydefender.game.spells.system.Targeting;
import fr.dravenleroi.skydefender.game.spells.system.Tunable;
import fr.dravenleroi.skydefender.lobby.Training;
import fr.dravenleroi.skydefender.SkyDefender;
import org.bukkit.Bukkit;
import org.bukkit.Color;
import org.bukkit.FluidCollisionMode;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.World;
import org.bukkit.block.Block;
import org.bukkit.block.data.BlockData;
import org.bukkit.entity.Entity;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.LivingEntity;
import org.bukkit.entity.Player;
import org.bukkit.inventory.InventoryHolder;
import org.bukkit.util.RayTraceResult;
import org.bukkit.util.Vector;
import org.joml.Vector3f;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/**
 * Bombarda : pensé pour les attaquants, un brise-murs. Une charge orange (fx/bombarda) file vers le point visé et
 * explose au premier obstacle (bloc ou cible ennemie) : souffle (fx/bombarda_explosion), dégâts aux ennemis proches,
 * et les blocs dans le rayon sont pulvérisés. Sur une bulle de Protego, un dôme ou le bouclier du château, elle se dissipe
 * sans exploser. Aperçu : cercle orange au point d'impact prévu.
 *
 * Explosion contrôlée : elle ne casse rien avant le PvP (ni en créatif hors partie), jamais le drapeau ni son support,
 * ni la glace d'Imobulus, ni les blocs incassables ou très résistants (obsidienne…), ni les blocs à inventaire
 * (coffres, fours…). Un tiers seulement des blocs pulvérisés lâche son objet, jamais un minerai spécial. Chaque bloc
 * cassé est noté pour Reparo. Au camp d'entraînement, les blocs reviennent seuls après quelques secondes.
 */
public class Bombarda implements Spell, Tunable, Aimable {

    private static final double SPEED = 1.4, RANGE = 40;
    /** Résistance aux explosions au-delà de laquelle un bloc tient (pierre 6, pierre de l'End 9, obsidienne 1200). */
    private static final float MAX_RESISTANCE = 9f;
    private static final double DROP_CHANCE = 1 / 3.0;
    private static final long TRAINING_RESTORE_TICKS = 20 * 8;
    private static final Color TRAIL = Color.fromRGB(255, 150, 40);
    private static final Random RANDOM = new Random();

    private static final SpellParam RADIUS = new SpellParam("radius", "RAYON", "Rayon de l'explosion",
            "Rayon (en blocs) dans lequel les blocs sont pulvérisés ; les ennemis sont touchés 1,5 bloc plus loin.",
            Material.TNT, 2.5, 1, 5, 0.5, 1, "BL.", true);
    private static final SpellParam DAMAGE = new SpellParam("damage", "DÉGÂTS", "Dégâts",
            "Points de vie retirés à un ennemi au centre de l'explosion (moitié au bord ; 2 PV = 1 cœur).",
            Material.IRON_SWORD, 6, 0, 20, 1, 4, "PV", false);

    @Override
    public String getName() { return "Bombarda"; }

    @Override
    public String getDescription() {
        return "Lance une charge explosive qui pulvérise les murs et les ponts au point d'impact et blesse les ennemis proches.";
    }

    @Override
    public int getCooldownTicks() { return 20 * 20; }

    @Override
    public int getUnlockLevels() { return 7; }

    @Override
    public Type getType() { return Type.OFFENSIVE; }

    @Override
    public List<SpellParam> params() {
        return List.of(RADIUS, DAMAGE);
    }

    @Override
    public void preview(Player caster, SpellAim.View view) {
        RayTraceResult r = caster.rayTraceBlocks(RANGE, FluidCollisionMode.NEVER);
        if (r == null) return;
        Location at = r.getHitPosition().toLocation(caster.getWorld()).add(0, 0.05, 0);
        float radius = (float) RADIUS.value(this);
        view.marker("zone", "fx/zone/orange", at, SpellFx.grounded(radius, 0.1f));
    }

    @Override
    public boolean cast(Player player) {
        SpellAim.clear(player);
        SpellFx.sound(player.getLocation(), "spell.bombarda", 1.2f, 1f);
        player.getWorld().spawnParticle(Particle.FLAME, player.getEyeLocation().add(player.getLocation().getDirection()),
                10, 0.1, 0.1, 0.1, 0.03);
        double radius = RADIUS.value(this), damage = DAMAGE.value(this);
        SpellBolt.fire(player, "fx/bombarda", 0.5f, SPEED, RANGE, TRAIL,
                (target, at) -> explode(player, target.getLocation().add(0, target.getHeight() / 2, 0), radius, damage),
                (at, why) -> {
                    if (why != SpellBolt.Stop.SHIELD) explode(player, at, radius, damage);
                });
        return true;
    }

    private void explode(Player caster, Location at, double radius, double damage) {
        World world = at.getWorld();

        // Souffle : sphère qui gonfle puis s'éteint (Ø ≈ 0,9 bloc à l'échelle 1)
        float size = (float) (radius * 2 / 0.9);
        ItemDisplay burst = SpellFx.spawn(at, "fx/bombarda_explosion", SpellFx.scale(0.3f));
        SpellFx.animate(burst, SpellFx.t(new Vector3f(), SpellFx.yaw(60), new Vector3f(size)), 4);
        SpellFx.shrinkAndRemove(burst, 5, 7);
        world.spawnParticle(Particle.EXPLOSION, at, 3, radius * 0.3, radius * 0.3, radius * 0.3, 0);
        world.spawnParticle(Particle.FLAME, at, 50, radius * 0.4, radius * 0.4, radius * 0.4, 0.15);
        world.spawnParticle(Particle.LARGE_SMOKE, at, 30, radius * 0.5, radius * 0.5, radius * 0.5, 0.05);
        SpellFx.sound(at, "spell.bombarda_impact", 2f, 1f);

        // Ennemis touchés
        double reach = radius + 1.5;
        for (Entity e : world.getNearbyEntities(at, reach, reach, reach)) {
            if (!(e instanceof LivingEntity le) || !Targeting.canAffect(caster, le)) continue;
            Location body = le.getLocation().add(0, le.getHeight() / 2, 0);
            double d = body.distance(at);
            if (d > reach) continue;
            double factor = 1 - 0.5 * d / reach;
            if (le instanceof Player p) Flag.wake(p);
            if (damage > 0) SpellDamage.spell(le, damage * factor, caster);
            if (le instanceof Player p) GamePlayerInteracts.tag(p, caster);
            Vector push = body.toVector().subtract(at.toVector());
            if (push.lengthSquared() < 1e-4) push = new Vector(0, 1, 0);
            le.setVelocity(le.getVelocity().add(push.normalize().multiply(0.7 * factor).setY(0.35 * factor + 0.1)));
        }

        // Terrain
        boolean training = world.getName().equals(Training.WORLD_NAME);
        boolean terrain = training || (SkyDefender.game().isPlaying() && SkyDefender.game().isPvp()
                && caster.getGameMode() != GameMode.CREATIVE);
        if (!terrain) return;

        List<Block> blocks = blocksIn(at, radius);
        // Tout est noté avant de casser : une moitié de porte emporte l'autre, un mur ce qui y est accroché
        Map<Block, BlockData> removed = new LinkedHashMap<>();
        for (Block b : blocks) {
            removed.put(b, b.getBlockData());
            Reparo.record(b);
        }
        for (Block b : blocks) {
            BlockData data = removed.get(b);
            world.spawnParticle(Particle.BLOCK, b.getLocation().add(0.5, 0.5, 0.5), 6, 0.3, 0.3, 0.3, 0.1, data);
            if (b.getType() != data.getMaterial()) continue;   // parti avec son support ou son autre moitié
            boolean nothing = Reparo.consumeRepaired(b) | OreGenerator.destroyed(b);
            if (!nothing && !training && RANDOM.nextDouble() < DROP_CHANCE) b.breakNaturally();
            else b.setType(Material.AIR);
        }
        FurnitureListener.unsupported(world, removed.keySet());   // meubles posés dessus

        // Camp d'entraînement : la cour se reconstruit seule (si Reparo ne l'a pas déjà fait)
        if (training && !removed.isEmpty()) {
            Bukkit.getScheduler().runTaskLater(SkyDefender.inst, () -> removed.forEach((b, data) -> {
                if (b.getWorld().equals(world) && b.getType().isAir()) b.setBlockData(data, false);
            }), TRAINING_RESTORE_TICKS);
        }
    }

    /** Blocs pulvérisables dans la sphère, protections appliquées. */
    private static List<Block> blocksIn(Location at, double radius) {
        World world = at.getWorld();
        List<Block> out = new ArrayList<>();
        int r = (int) Math.ceil(radius);
        int cx = at.getBlockX(), cy = at.getBlockY(), cz = at.getBlockZ();
        for (int x = -r; x <= r; x++)
            for (int y = -r; y <= r; y++)
                for (int z = -r; z <= r; z++) {
                    int by = cy + y;
                    if (by < world.getMinHeight() || by >= world.getMaxHeight()) continue;
                    Block b = world.getBlockAt(cx + x, by, cz + z);
                    if (b.getLocation().add(0.5, 0.5, 0.5).distanceSquared(at) > radius * radius) continue;
                    Material type = b.getType();
                    if (type.isAir() || b.isLiquid()) continue;
                    if (type.getHardness() < 0 || type.getBlastResistance() > MAX_RESISTANCE) continue;
                    if (Flag.isFlagOrSupport(b) || Freeze.isFrozen(b)) continue;
                    if (b.getState(false) instanceof InventoryHolder) continue;
                    out.add(b);
                }
        // Du haut vers le bas : ce qui est posé dessus part avant son support
        out.sort((a, b) -> Integer.compare(b.getY(), a.getY()));
        return out;
    }
}
