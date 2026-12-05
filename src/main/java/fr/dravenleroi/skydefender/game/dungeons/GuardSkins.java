package fr.dravenleroi.skydefender.game.dungeons;

import com.google.common.collect.Multimap;
import fr.dravenleroi.skydefender.Safe;
import fr.dravenleroi.skydefender.SkyDefender;
import fr.dravenleroi.skydefender.game.Dungeons;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.TextColor;
import org.bukkit.Bukkit;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.NamespacedKey;
import org.bukkit.World;
import org.bukkit.attribute.Attribute;
import org.bukkit.attribute.AttributeInstance;
import org.bukkit.attribute.AttributeModifier;
import org.bukkit.entity.AbstractSkeleton;
import org.bukkit.entity.Display;
import org.bukkit.entity.Entity;
import org.bukkit.entity.EntityType;
import org.bukkit.entity.ItemDisplay;
import org.bukkit.entity.Mob;
import org.bukkit.entity.Player;
import org.bukkit.entity.Projectile;
import org.bukkit.entity.Spider;
import org.bukkit.entity.TextDisplay;
import org.bukkit.entity.Zombie;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.Listener;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.event.entity.EntityShootBowEvent;
import org.bukkit.event.entity.EntityTransformEvent;
import org.bukkit.inventory.EntityEquipment;
import org.bukkit.inventory.EquipmentSlot;
import org.bukkit.inventory.ItemStack;
import org.bukkit.plugin.Plugin;
import org.joml.Matrix4f;
import org.joml.Vector3f;

import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Apparence 3D des gardiens des donjons. Le monstre de Minecraft reste le « cerveau » (hitbox, déplacements, vie,
 * attaques) mais devient invisible ; son modèle du pack est fait de pièces (corps, tête, bras, jambes...), une
 * ItemDisplay par pièce, passagères du monstre : elles le suivent sans un paquet de plus. Le plugin les anime en
 * changeant leur transformation (marche, attaque, coup reçu, incantation, mort).
 *
 * Les ItemDisplay ne sont pas enregistrées avec la carte : quand son morceau de carte se décharge, le gardien perd son
 * modèle, et on le rhabille à son retour. Elles portent toutes la marque {@link #TAG}, retirée en bloc par {@link #clear()}.
 */
public final class GuardSkins implements Listener {

    /** Marque des ItemDisplay des gardiens et de leurs compétences. */
    public static final String TAG = "skydefender_gardien_modele";

    private static final TextColor NAME = TextColor.color(0xC084FC);
    private static final NamespacedKey HIDDEN = new NamespacedKey("skydefender", "menu/invisible");
    /** Une pose toutes les STEP ticks, que le client interpole ; durée de la chute à la mort. */
    private static final int STEP = 2, DEATH_TICKS = 18, ATTACK_TICKS = 9, HURT_TICKS = 6;
    private static final float PI = (float) Math.PI;

    private static final class Skin {
        final UUID id;
        final GuardData.Creature creature;
        final Map<String, ItemDisplay> parts = new LinkedHashMap<>();
        final int offset;
        Location last;
        double phase, walk;
        float yaw = Float.NaN, dy = 2f, labelAt = Float.NaN;
        /** Nom du chef, affiché au-dessus de son modèle (plus haut que le monstre qui le porte). */
        Component name;
        TextDisplay label;
        int attackAt = -99, hurtAt = -99, biteAt = -99, castUntil = -1, deathAt = -1;
        boolean lit, measured, lost;

        Skin(UUID id, GuardData.Creature creature) {
            this.id = id;
            this.creature = creature;
            this.offset = (int) (id.getLeastSignificantBits() & 0x3F);
        }

        boolean whole() {
            if (parts.isEmpty()) return false;
            for (ItemDisplay d : parts.values()) if (!d.isValid()) return false;
            return name == null || (label != null && label.isValid());
        }

        /** Sans regarder si elles sont « valides » : dans un morceau de carte déchargé, elles existent encore sans l'être. */
        void remove() {
            parts.values().forEach(Entity::remove);
            parts.clear();
            if (label != null) label.remove();
            label = null;
        }
    }

    private static final Map<UUID, Skin> skins = new HashMap<>();
    private static int now;

    private GuardSkins() {}

    public static void init(Plugin plugin) {
        GuardData.load(plugin);
        Bukkit.getPluginManager().registerEvents(new GuardSkins(), plugin);
        Bukkit.getScheduler().runTaskTimer(plugin, GuardSkins::tick, 1L, 1L);
    }

    /** Les modèles demandent le pack de ressources ; sans lui les gardiens gardent leur apparence de Minecraft. */
    public static boolean active() {
        return !GuardData.dungeons.isEmpty() && SkyDefender.inst.getConfig().getBoolean("dungeons.models")
                && SkyDefender.packActive();
    }

    static int now() {
        return now;
    }

    /** Journal de mise au point (dungeons.debug: true), pour les essais sans joueur. */
    static void debug(String message) {
        if (SkyDefender.inst.getConfig().getBoolean("dungeons.debug")) SkyDefender.inst.getLogger().info("[gardiens] " + message);
    }

    /** Nombre de gardiens habillés et de pièces affichées (commande de contrôle, essais). */
    public static String status() {
        int parts = 0;
        for (Skin s : skins.values()) parts += s.parts.size();
        return skins.size() + " gardiens habillés, " + parts + " pièces, " + ChiefSkills.status();
    }

    /** Monstre qui sert de cerveau au chef de ce donjon (sinon, celui tiré au sort). */
    public static EntityType chiefType(String structure, EntityType drawn) {
        GuardData.Dungeon d = GuardData.dungeons.get(structure);
        return active() && d != null && GuardData.creatures.containsKey(d.chief()) ? d.chiefType() : drawn;
    }

    /** Habille un gardien qui vient d'apparaître, du modèle de « look ». Le chef reçoit son nom et ses compétences. */
    public static void dress(Mob m, String structure, EntityType look, boolean chief) {
        if (!active()) return;
        GuardData.Dungeon d = GuardData.dungeons.get(structure);
        if (d == null) return;
        GuardData.Creature c = GuardData.creatures.get(chief ? d.chief() : d.minions().get(look));
        if (c == null) return;
        hide(m);
        Skin s = new Skin(m.getUniqueId(), c);
        skins.put(s.id, s);
        if (chief) {
            s.name = Component.text(d.name(), NAME);
            m.customName(s.name);
            m.setCustomNameVisible(false);
        }
        build(s, m);
        debug("habillé : " + c.id() + " sur " + m.getType() + (chief ? " (chef)" : "") + ", " + s.parts.size() + " pièces");
        if (chief) ChiefSkills.track(m, d);
    }

    /** Fin de partie, arrêt : plus aucun modèle (ceux des morceaux de carte déchargés n'existent déjà plus). */
    public static void clear() {
        if (!skins.isEmpty()) debug("nettoyage : " + status());
        skins.values().forEach(Skin::remove);
        skins.clear();
        ChiefSkills.clear();
        for (World w : Bukkit.getWorlds())
            for (Display d : w.getEntitiesByClass(Display.class))
                if (d.getScoreboardTags().contains(TAG)) d.remove();
    }

    /** Le chef lève les bras le temps d'annoncer sa compétence. */
    static void casting(Mob m, int ticks) {
        Skin s = skins.get(m.getUniqueId());
        if (s != null) s.castUntil = now + ticks;
    }

    // ── Monstre invisible ────────────────────────────────────────────────────

    /** Rien du monstre ne doit se voir : ni lui, ni son armure (remplacée par des points d'armure), ni son arme. */
    private static void hide(Mob m) {
        m.setInvisible(true);
        if (m instanceof Zombie z) z.setShouldBurnInDay(false);
        if (m instanceof AbstractSkeleton sk) sk.setShouldBurnInDay(false);
        EntityEquipment eq = m.getEquipment();
        if (eq == null) return;
        double armor = 0, toughness = 0;
        for (EquipmentSlot slot : new EquipmentSlot[]{EquipmentSlot.HEAD, EquipmentSlot.CHEST, EquipmentSlot.LEGS, EquipmentSlot.FEET}) {
            ItemStack it = eq.getItem(slot);
            if (it.getType() == Material.AIR) continue;
            Multimap<Attribute, AttributeModifier> mods = it.getType().getDefaultAttributeModifiers(slot);
            for (AttributeModifier mod : mods.get(Attribute.ARMOR)) armor += mod.getAmount();
            for (AttributeModifier mod : mods.get(Attribute.ARMOR_TOUGHNESS)) toughness += mod.getAmount();
            eq.setItem(slot, null);
        }
        add(m, Attribute.ARMOR, armor);
        add(m, Attribute.ARMOR_TOUGHNESS, toughness);
        for (EquipmentSlot slot : new EquipmentSlot[]{EquipmentSlot.HAND, EquipmentSlot.OFF_HAND}) {
            ItemStack it = eq.getItem(slot);
            if (it.getType() == Material.AIR) continue;
            it.editMeta(meta -> meta.setItemModel(HIDDEN));
            eq.setItem(slot, it);
        }
    }

    private static void add(Mob m, Attribute attribute, double amount) {
        AttributeInstance a = m.getAttribute(attribute);
        if (a != null && amount > 0) a.setBaseValue(a.getBaseValue() + amount);
    }

    private static void build(Skin s, Mob m) {
        Location at = m.getLocation();
        for (GuardData.Part p : s.creature.parts().values()) {
            ItemDisplay d = at.getWorld().spawn(at, ItemDisplay.class, e -> {
                e.setPersistent(false);
                e.addScoreboardTag(TAG);
                ItemStack it = new ItemStack(Material.PAPER);
                it.editMeta(meta -> meta.setItemModel(p.model()));
                e.setItemStack(it);
                e.setItemDisplayTransform(ItemDisplay.ItemDisplayTransform.FIXED);
                e.setTransformationMatrix(new Matrix4f().scale(0.001f));
                e.setTeleportDuration(2);
                if (p.name().equals("body")) {
                    e.setShadowRadius(0.45f * s.creature.scale());
                    e.setShadowStrength(0.8f);
                }
            });
            m.addPassenger(d);
            s.parts.put(p.name(), d);
        }
        s.yaw = Float.NaN;
        s.labelAt = Float.NaN;
        if (s.name != null) {
            s.label = at.getWorld().spawn(at, TextDisplay.class, e -> {
                e.setPersistent(false);
                e.addScoreboardTag(TAG);
                e.text(s.name);
                e.setBillboard(Display.Billboard.CENTER);
                e.setTransformationMatrix(new Matrix4f().scale(0.001f));
            });
            m.addPassenger(s.label);
        }
    }

    // ── Suivi et animation ───────────────────────────────────────────────────

    private static void tick() {
        now++;
        Safe.run("compétences des chefs", () -> ChiefSkills.tick(now));
        if (skins.isEmpty()) return;
        skins.values().removeIf(s -> Safe.test("modèle d'un gardien", () -> animate(s)));
    }

    /** @return vrai si cette apparence n'a plus à être suivie */
    private static boolean animate(Skin s) {
        if (s.deathAt >= 0) {
            if (now - s.deathAt > DEATH_TICKS) {
                s.remove();
                return true;
            }
            if ((now - s.deathAt) % STEP == 0) pose(s, null);
            return false;
        }
        if (!(Bukkit.getEntity(s.id) instanceof Mob m) || !m.isValid()) {
            // Morceau de carte déchargé (ou gardien retiré) : ses pièces n'ont plus de raison d'être. On n'oublie son
            // apparence que si le donjon ne le suit plus : sinon, il reviendra avec sa carte
            s.remove();
            s.lost = true;
            return !Dungeons.tracked(s.id);
        }
        if (s.lost) {
            s.lost = false;
            for (Entity p : m.getPassengers()) if (p.getScoreboardTags().contains(TAG)) p.remove();
        }
        if (!s.whole()) {
            s.remove();
            build(s, m);
            debug("rhabillé : " + s.creature.id());
        }
        Location l = m.getLocation();
        if (s.last != null && s.last.getWorld() == l.getWorld()) {
            double d = Math.hypot(l.getX() - s.last.getX(), l.getZ() - s.last.getZ());
            if (d < 2) s.phase += d * 3.9;
            s.walk += ((d > 0.02 ? 1 : 0) - s.walk) * 0.3;
        }
        s.last = l;
        if (m instanceof Spider spider) hunt(s, spider);
        float yaw = m.getBodyYaw();
        if (Float.isNaN(s.yaw) || Math.abs(yaw - s.yaw) > 0.5f) {
            s.yaw = yaw;
            for (ItemDisplay d : s.parts.values()) d.setRotation(yaw, 0);
        }
        if (s.lit && now - s.hurtAt >= 4) light(s, false);
        if ((now + s.offset) % STEP == 0 && watched(l)) pose(s, m);
        return false;
    }

    /**
     * Une araignée qui porte des passagers (ici, les pièces de son modèle) n'attaque pas d'elle-même, et de jour elle ne
     * choisit plus de cible : on la fait poursuivre le joueur le plus proche, et mordre quand elle le touche.
     */
    private static void hunt(Skin s, Spider m) {
        Player prey = m.getTarget() instanceof Player p && ChiefSkills.prey(m, p) ? p : null;
        if (prey == null && (now + s.offset) % 10 == 0) {
            prey = ChiefSkills.targets(m).stream().findFirst().orElse(null);
            if (prey != null) m.setTarget(prey);
        }
        if (prey == null) return;
        if ((now + s.offset) % 5 == 0) m.getPathfinder().moveTo(prey, 1.0);
        if (now - s.biteAt >= 20 && m.getBoundingBox().expand(0.6).overlaps(prey.getBoundingBox()) && m.hasLineOfSight(prey)) {
            s.biteAt = now;
            m.attack(prey);
        }
    }

    private static boolean watched(Location l) {
        for (Player p : l.getWorld().getPlayers())
            if (p.getLocation().distanceSquared(l) < 56 * 56) return true;
        return false;
    }

    private static void light(Skin s, boolean on) {
        s.lit = on;
        for (ItemDisplay d : s.parts.values()) d.setBrightness(on ? new Display.Brightness(15, 15) : null);
    }

    /** Progression 0..1 d'un geste commencé au tick « at », −1 s'il est fini. */
    private static float progress(int at, int ticks, float t) {
        float a = (t - at) / ticks;
        return a < 0 || a > 1 ? -1 : a;
    }

    private static float key(float a, float v0, float v1, float v2) {
        if (a < 0.35f) return v0 + (v1 - v0) * (a / 0.35f);
        if (a < 0.7f) return v1 + (v2 - v1) * ((a - 0.35f) / 0.35f);
        return v2 + (v0 - v2) * ((a - 0.7f) / 0.3f);
    }

    /**
     * Calcule et envoie la pose visée dans STEP ticks. Repère du modèle : face vers −Z, un angle positif autour de X
     * lève un membre vers l'avant. L'ItemDisplay affiche son objet retourné d'un demi-tour : la transformation est
     * donc F·A·F (F = demi-tour autour de Y), et le modèle regarde dans le sens du lacet du monstre.
     */
    private static void pose(Skin s, Mob m) {
        float t = now + STEP;
        GuardData.Creature c = s.creature;
        if (m != null && !s.parts.isEmpty()) {
            ItemDisplay any = s.parts.values().iterator().next();
            // Hauteur où le monstre porte ses passagers (elle dépend de son espèce) ; au premier tick, pas encore connue
            double carried = m.equals(any.getVehicle()) ? any.getLocation().getY() - m.getLocation().getY() : 0;
            s.dy = (float) (carried > 0.01 ? carried : m.getHeight());
            if (!s.measured && carried > 0.01) {
                s.measured = true;
                debug(c.id() + " : pièces portées " + m.equals(any.getVehicle()) + ", à " + s.dy + " bloc(s) au-dessus des pieds");
            }
        }
        if (s.label != null && s.label.isValid() && (s.deathAt >= 0 || Math.abs(s.dy - s.labelAt) > 0.01f)) {
            s.labelAt = s.dy;
            s.label.setTransformationMatrix(s.deathAt >= 0 ? new Matrix4f().scale(0.001f)
                    : new Matrix4f().translate(0, c.height() * c.scale() + 0.3f - s.dy, 0));
        }
        float attack = progress(s.attackAt, ATTACK_TICKS, t), hurt = progress(s.hurtAt, HURT_TICKS, t);
        float death = s.deathAt < 0 ? -1 : Math.clamp((t - s.deathAt) / DEATH_TICKS, 0f, 1f);
        boolean cast = death < 0 && now < s.castUntil;
        float walk = (float) s.walk;
        float swing = (float) Math.sin(s.phase) * 0.75f * walk;
        float idle = (float) Math.sin(t * 0.09 + s.offset);
        float strike = attack < 0 ? 0 : (float) Math.sin(Math.PI * attack);
        boolean spider = c.parts().containsKey("sleg_r1");

        Matrix4f root = new Matrix4f().translate(0, -s.dy, 0).rotateY(PI).scale(c.scale());
        if (death >= 0) {
            float fall = death * death, late = Math.max(0, (death - 0.7f) / 0.3f);
            root.translate(0, -0.25f * late, 0).rotateX(fall * 1.5f).scale(1 - 0.85f * late);
        } else {
            root.translate(0, (float) Math.abs(Math.sin(s.phase)) * 0.03f * walk, spider ? -0.3f * strike : 0);
            if (hurt >= 0) {
                float k = (float) Math.sin(Math.PI * hurt);
                root.translate(0, 0, 0.14f * k).rotateX(0.2f * k);
            }
        }

        Map<String, Matrix4f> world = new HashMap<>();
        for (GuardData.Part p : c.parts().values()) {
            Vector3f a = new Vector3f(p.rest());
            switch (p.name()) {
                case "leg_r", "leg_fr", "leg_bl" -> a.x += swing;
                case "leg_l", "leg_fl", "leg_br" -> a.x -= swing;
                case "arm_r", "arm_l" -> {
                    boolean right = p.name().equals("arm_r");
                    boolean held = p.rest().x > 1f;
                    a.x += (right ? -swing : swing) * (held ? 0.2f : 0.7f);
                    a.z += (right ? idle : -idle) * 0.03f;
                    if (cast) {
                        a.x = 2.7f + idle * 0.1f;
                        a.z += right ? -0.3f : 0.3f;
                    } else if (attack >= 0 && (right || held || spider)) a.x = key(attack, a.x, 2.5f, 0.5f);
                }
                case "body" -> a.x -= 0.2f * strike;
                case "head" -> {
                    a.x += (cast ? 0.22f : 0) - 0.15f * strike;
                    if (walk < 0.3f) a.y += 0.1f * (float) Math.sin(t * 0.045 + s.offset);
                }
                case "neck" -> {
                    a.z += 0.1f * idle;
                    a.x += 0.06f * (float) Math.sin(t * 0.13) + (cast ? 0.25f : 0) - 0.7f * strike;
                }
                case "tail" -> a.y += 0.35f * (float) Math.sin(t * 0.3 + s.offset);
                default -> {
                    if (p.name().startsWith("sleg_") || p.name().startsWith("stip_"))
                        spiderLeg(p.name(), a, (float) s.phase, walk, idle, strike);
                }
            }
            if (death >= 0) a.mul(1 - death);
            Matrix4f parent = p.parent() == null ? null : world.get(p.parent());
            Matrix4f w = (parent == null ? new Matrix4f() : new Matrix4f(parent))
                    .translate(p.pivot()).rotateXYZ(a.x, a.y, a.z).translate(-p.pivot().x, -p.pivot().y, -p.pivot().z);
            world.put(p.name(), w);
            ItemDisplay d = s.parts.get(p.name());
            if (d == null || !d.isValid()) continue;
            d.setInterpolationDelay(0);
            d.setInterpolationDuration(STEP);
            d.setTransformationMatrix(new Matrix4f(root).mul(w).translate(p.pivot()).rotateY(PI));
        }
    }

    /**
     * Marche d'une araignée, patte par patte (« sleg_r1 » : cuisse de la première patte droite ; « stip_r1 » : son bout,
     * articulé au genou). Deux groupes de quatre pattes alternent : la patte se lève, se déplie vers l'avant, se pose,
     * puis pousse vers l'arrière au sol. À l'attaque, les deux pattes avant se dressent.
     */
    private static void spiderLeg(String name, Vector3f a, float phase, float walk, float idle, float strike) {
        boolean tip = name.startsWith("stip_");
        float side = name.charAt(5) == 'r' ? 1 : -1;                  // une patte droite pointe vers +X
        int row = name.charAt(6) - '1';                               // 0 = avant, 3 = arrière
        float ph = phase + ((row + (side > 0 ? 0 : 1)) % 2 == 0 ? 0 : PI);
        float reach = (float) Math.sin(ph);                           // +1 : patte portée vers l'avant
        float lift = Math.max(0, (float) Math.cos(ph)) * walk;        // en l'air pendant qu'elle avance
        float front = row == 0 ? strike : 0;
        if (tip) {
            // Le bout se déplie vers l'extérieur quand la patte est levée, et se replie un peu quand elle pousse
            a.z += side * (0.55f * lift - 0.12f * Math.max(0, -reach) * walk + 0.5f * front);
        } else {
            a.y += side * 0.4f * reach * walk;
            a.z += side * (0.38f * lift + 0.025f * idle * (row % 2 == 0 ? 1 : -1) + 0.7f * front);
        }
    }

    // ── Évènements ───────────────────────────────────────────────────────────

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onDamage(EntityDamageEvent e) {
        if (skins.isEmpty()) return;
        Skin hurt = skins.get(e.getEntity().getUniqueId());
        if (hurt != null && hurt.deathAt < 0) {
            hurt.hurtAt = now;
            light(hurt, true);
        }
        if (e instanceof EntityDamageByEntityEvent by && !(by.getDamager() instanceof Projectile)) {
            Skin striker = skins.get(by.getDamager().getUniqueId());
            if (striker != null && now - striker.attackAt > ATTACK_TICKS) striker.attackAt = now;
        }
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onShoot(EntityShootBowEvent e) {
        Skin s = skins.get(e.getEntity().getUniqueId());
        if (s != null) s.attackAt = now;
    }

    @EventHandler(priority = EventPriority.MONITOR)
    public void onDeath(EntityDeathEvent e) {
        Skin s = skins.get(e.getEntity().getUniqueId());
        if (s == null || s.deathAt >= 0) return;
        s.deathAt = now;
        debug("mort : " + s.creature.id());
        if (s.lit) light(s, false);
    }

    /** Un gardien reste ce qu'il est : un zombie noyé ne devient pas un autre monstre, sans marque ni modèle. */
    @EventHandler(ignoreCancelled = true)
    public void onTransform(EntityTransformEvent e) {
        if (Dungeons.isGuard(e.getEntity())) e.setCancelled(true);
    }
}
