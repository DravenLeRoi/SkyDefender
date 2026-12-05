package fr.dravenleroi.skydefender;

import fr.dravenleroi.skydefender.game.Borders;
import fr.dravenleroi.skydefender.game.Stats;
import fr.dravenleroi.skydefender.sidebar.SidebarBuilder;
import io.papermc.paper.scoreboard.numbers.NumberFormat;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.TextComponent;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextColor;
import net.kyori.adventure.text.format.TextDecoration;
import org.bukkit.Bukkit;
import org.bukkit.GameMode;
import org.bukkit.Location;
import org.bukkit.entity.Player;
import org.bukkit.scoreboard.*;

import java.util.List;
import java.util.Optional;

public class ScoreboardManager {

    Player p;
    Scoreboard sb;
    Objective sidebar;
    public static final Component version = Component.text("      V2.0   ").color(TextColor.color(58, 0, 0)).decorate(TextDecoration.BOLD);

    /** Repart d'un scoreboard vierge (seulement par GameManager.reset, plus appelée). */
    /**
     * /sd sidebar : la sidebar est retirée de l'écran ou remise, sans toucher au tableau des scores (badges des pseudos,
     * vie sous le nom). Renvoie vrai si elle est affichée.
     */
    public static boolean applyVisibility(Player p)
    {
        Objective o = p.getScoreboard().getObjective("sidebar");
        boolean shown = !HudPrefs.SIDEBAR.hidden(p);
        if(o != null)
        {
            DisplaySlot slot = shown ? DisplaySlot.SIDEBAR : null;
            if(o.getDisplaySlot() != slot)
                o.setDisplaySlot(slot);
        }
        return shown;
    }

    public static void reset(Player p)
    {
        p.setScoreboard(Bukkit.getScoreboardManager().getMainScoreboard());
    }

    public ScoreboardManager(Player p)
    {
        this.p = p;

        // Scoreboard posé par un autre plugin : le nôtre reprend sa place
        if(p.getScoreboard() == Bukkit.getScoreboardManager().getMainScoreboard()
                || p.getScoreboard().getObjective("sidebar") == null)
        {
            init();
        }
        else
        {
            this.sb = p.getScoreboard();
            this.sidebar = p.getScoreboard().getObjective("sidebar");
        }

    }

    private void init()
    {
        sb = Bukkit.getScoreboardManager().getNewScoreboard();

        sidebar = sb.registerNewObjective("sidebar", "dummy", new SidebarBuilder("lobby").title());

        Objective health = sb.registerNewObjective("health", Criteria.HEALTH, Ressources.HEART.asComponent());
        health.setDisplaySlot(DisplaySlot.BELOW_NAME);
        health.setAutoUpdateDisplay(true);

        sidebar.setDisplaySlot(DisplaySlot.SIDEBAR);
        p.setScoreboard(sb);
        sidebar.numberFormat(NumberFormat.blank());

        // préfixes des pseudos (au-dessus des têtes et dans le TAB) : badges dessinés du pack
        Team host = sb.registerNewTeam("a_host");
        host.prefix(SidebarBuilder.prefix("host", TeamIds.HostDisplay()));
        host.color(NamedTextColor.GOLD);

        Team spec = sb.registerNewTeam("c_spec");
        spec.prefix(SidebarBuilder.prefix("spec", TeamIds.noTeamDisplay()));
        spec.color(NamedTextColor.GRAY);

        for(TeamIds tm : TeamIds.values())
        {
            Team t = sb.registerNewTeam("b_" + tm.name);
            t.prefix(SidebarBuilder.prefix(tm == TeamIds.ATTAQUANT ? "att" : "def", tm.display));
            t.color(tm == TeamIds.ATTAQUANT ? NamedTextColor.RED : NamedTextColor.BLUE);
            // Cape d'invisibilité : même un coéquipier ne doit pas voir le porteur (attaquants en alliances secrètes)
            t.setCanSeeFriendlyInvisibles(false);
        }

        p.sendPlayerListHeader(Component.text("")
                .appendNewline().appendNewline().appendNewline().appendNewline().appendNewline().appendNewline().append(Ressources.LOGO.asComponent()).appendNewline().appendNewline().appendNewline().appendNewline());

        p.sendPlayerListFooter(Component.empty()
                .appendNewline()
                .append(Component.text("Organisé par").color(TextColor.color(76, 194, 186)))
                .append(Component.text(" _Pqin").color(TextColor.color(150, 235, 229)))
                .append(Component.text(" &").color(TextColor.color(76, 194, 186)))
                .append(Component.text(" FFManchot").color(TextColor.color(141, 252, 151)))
                .appendNewline()
        );

    }

    // -- SIDEBAR --

    /** Thème de la sidebar (couleurs du panneau) selon l'équipe du joueur. */
    private String theme()
    {
        return TeamIds.getTeamOf(p.getUniqueId())
                .map(t -> t == TeamIds.ATTAQUANT ? "att" : "def").orElse("spec");
    }

    /** Badge d'équipe du joueur (ou de l'hôte / spectateur) pour la ligne « Équipe ». */
    private Component teamBadge(SidebarBuilder b)
    {
        Optional<TeamIds> team = TeamIds.getTeamOf(p.getUniqueId());
        if(team.isPresent())
            return team.get() == TeamIds.ATTAQUANT
                    ? b.badge("att", "Attaquant", SidebarBuilder.ATT)
                    : b.badge("def", "Défenseur", SidebarBuilder.DEF);
        return b.badge("spec", "Spectateur", SidebarBuilder.MUTED);
    }

    public void lobbySidebar()
    {
        SidebarBuilder b = new SidebarBuilder("lobby");
        int online = Bukkit.getOnlinePlayers().size();
        var cfg = SkyDefender.inst.getConfig();

        b.row("joueurs", "Joueurs", String.valueOf(online), SidebarBuilder.INK)
         .row("drapeau", "Équipe", teamBadge(b))
         .separator().header("Partie");
        if(SkyDefender.game().is(GameState.STARTING))
            b.row("sablier", "État", "Démarrage !", SidebarBuilder.OK);
        else
            b.row("sablier", "État", "En attente", SidebarBuilder.WARN);

        // Réglages de la partie à venir (suivent le panneau de l'hôte)
        b.separator().header("Réglages")
         .row("epee", "PvP", "à " + cfg.getInt("pvp") + " min", SidebarBuilder.INK);
        if(cfg.getBoolean("border.activated"))
            b.row("bordure", "Bordure", cfg.getInt("border.max") + " → " + cfg.getInt("border.min")
                    + " · " + cfg.getInt("border.time") + " min", SidebarBuilder.INK);
        else
            b.row("bordure", "Bordure", "Fixe, " + cfg.getInt("border.max"), SidebarBuilder.INK);
        if(fr.dravenleroi.skydefender.game.Deathmatch.enabled())
            b.row("crane", "Deathmatch", "à " + fr.dravenleroi.skydefender.game.Deathmatch.minute() + " min", SidebarBuilder.INK);
        else
            b.row("crane", "Deathmatch", "Désactivé", SidebarBuilder.MUTED);
        b.row("coeur", "Vies déf.", String.valueOf(cfg.getInt("def.lives")), SidebarBuilder.DEF);
        show(b);
    }

    public void gameSidebar(int min, int sec)
    {
        SidebarBuilder b = new SidebarBuilder(theme());
        String time = (min > 9 ? "" + min : "0" + min) + ":" + (sec > 9 ? "" + sec : "0" + sec);

        b.header("Partie")
         .row("horloge", "Temps", time, SidebarBuilder.INK);

        if(SkyDefender.game().isPvp())
            b.row("epee", "PvP", "Actif", SidebarBuilder.ATT);
        else
            b.row("epee", "PvP", "dans " + Math.max(0, SkyDefender.game().pvpMinute() - min) + " min", SidebarBuilder.WARN);

        if(fr.dravenleroi.skydefender.game.Deathmatch.isActive())
            b.row("crane", "Deathmatch", "Actif", SidebarBuilder.ATT);
        else if(fr.dravenleroi.skydefender.game.Deathmatch.enabled())
            b.row("crane", "Deathmatch", "dans " + Math.max(0, fr.dravenleroi.skydefender.game.Deathmatch.minute() - min) + " min",
                    SidebarBuilder.WARN);

        boolean borderActivated = SkyDefender.inst.getConfig().getBoolean("border.activated");
        String radius = ToolBox.round0(Borders.getRadius());
        if(!borderActivated)
            b.row("bordure", "Bordure", "Fixe, " + radius, SidebarBuilder.INK);
        else if(Borders.isReduced())
            b.row("bordure", "Bordure", radius + " (finale)", SidebarBuilder.INK);
        else if(Borders.isReducing())
            b.row("bordure", "Bordure", radius + " ↘ " + ToolBox.round2(Borders.getSpeed()) + " b/s", SidebarBuilder.ATT);
        else
            b.row("bordure", "Bordure", radius + " · " + Borders.getLeftTime(min) + " min", SidebarBuilder.INK);

        // Joueurs encore en vie, par camp (plus parlant qu'un total)
        b.row("epee", "Attaquants", String.valueOf(TeamIds.playersAlive(TeamIds.ATTAQUANT)), SidebarBuilder.ATT)
         .row("bouclier", "Défenseurs", String.valueOf(TeamIds.playersAlive(TeamIds.DEFENSEUR)), SidebarBuilder.DEF)
         .separator().header("Toi")
         .row("drapeau", "Équipe", teamBadge(b));

        Stats pStats = SkyDefender.game().stats().get(p.getUniqueId());
        if(pStats != null)
        {
            // Vies restantes : les défenseurs en ont plusieurs
            if(pStats.lives <= 0)
                b.row("coeur_vide", "Vies", "Éliminé", SidebarBuilder.MUTED);
            else if(TeamIds.DEFENSEUR.hasPlayer(p.getUniqueId()))
                b.row("coeur", "Vies", String.valueOf(pStats.lives), SidebarBuilder.INK);
            b.row("crane", "Éliminations", String.valueOf(pStats.kills), SidebarBuilder.INK);
        }
        b.row("boussole", "Centre", centerIndicator(p));
        show(b);
    }

    /** Affiche les lignes du constructeur (du haut vers le bas) et efface les lignes en trop. */
    private void show(SidebarBuilder b)
    {
        if(!applyVisibility(p)) return;
        Component title = b.title();
        if(!title.equals(sidebar.displayName()))
            sidebar.displayName(title);
        List<Component> lines = b.lines();
        int n = Math.min(15, lines.size());
        for(int i = 0; i < n; i++)
            setLine(sidebar, n - 1 - i, lines.get(i));
        for(int line = n; line < 15; line++)
        {
            String entry = "§" + Integer.toHexString(line);
            if(sb.getEntries().contains(entry))
                sb.resetScores(entry);
            Team team = sb.getTeam("l" + line);
            if(team != null)
                team.unregister();
        }
    }

    private void setLine(Objective obj, int line, Component content)
    {
        String entry = "§" + Integer.toHexString(line);

        Team team = sb.getTeam("l" + line);
        if (team == null) {
            team = sb.registerNewTeam("l" + line);
            team.addEntry(entry);
            obj.getScore(entry).setScore(line);
        }

        if(!content.equals(team.prefix()))
            team.prefix(content);
    }

    public static Component centerIndicator(Player p) {
        Location loc = p.getLocation();
        Location center = SkyDefender.map().center();
        double dx = center.getX() - loc.getX();
        double dz = center.getZ() - loc.getZ();
        double distance = Math.sqrt(dx * dx + dz * dz);

        double targetAngle = Math.toDegrees(Math.atan2(-dx, dz));
        double relativeAngle = targetAngle - loc.getYaw();

        // Normalise entre -180 et 180
        relativeAngle = ((relativeAngle % 360) + 540) % 360 - 180;

        String arrow = ToolBox.getArrowForAngle(relativeAngle);

        int d = (int) distance;
        return Component.text(arrow + " " + d + (d > 1 ? " blocs" : " bloc"), SidebarBuilder.INK);
    }

    // -- PREFIXS --
    public void refreshPrefixs()
    {
        for(Player ps : Bukkit.getOnlinePlayers())
        {
            Optional<TeamIds> playerTeam = TeamIds.getTeamOf(ps.getUniqueId());
            Team team;
            if (playerTeam.isPresent())
                team = sb.getTeam("b_" + playerTeam.get().name);
            else
                team = sb.getTeam(ps.isOp() ? "a_host" : "c_spec");

            // Rien n'est renvoyé au client si le joueur est déjà dans la bonne équipe
            if (team != null && !team.hasEntity(ps))
                team.addEntity(ps);
        }
    }

}