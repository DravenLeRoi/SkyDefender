plugins {
    id("java-library")
    id("xyz.jpenilla.run-paper") version "3.0.2"
    id("io.papermc.paperweight.userdev") version "2.0.0-beta.20"
}

repositories {
    mavenCentral()
    maven("https://repo.papermc.io/repository/maven-public/")
    // API de Simple Voice Chat (plugin « voicechat » du serveur) : bandeau de broadcast
    maven("https://maven.maxhenkel.de/repository/public")
}

dependencies {
    compileOnly("io.papermc.paper:paper-api:26.1.2.build.+")
    compileOnly("de.maxhenkel.voicechat:voicechat-api:2.6.20")
    paperweight.paperDevBundle("26.1.2.build.+")
}

java {
    toolchain.languageVersion = JavaLanguageVersion.of(25)
}

// Pack de ressources : le dossier resourcepack/ (généré par tools/resourcepack/build_pack.py) est
// zippé puis embarqué dans le jar sous resourcepack/SkyDefender-pack.zip (servi par ResourcePackManager).
// Zip reproductible (ordre et dates fixes) : même contenu => même SHA-1, le client garde le pack en cache.
val packResourcePack by tasks.registering(Zip::class) {
    val mcmeta = layout.projectDirectory.file("resourcepack/pack.mcmeta").asFile
    doFirst { require(mcmeta.isFile) { "$mcmeta manque : le pack est incomplet, relancer tools/resourcepack/build_pack.py" } }
    from(layout.projectDirectory.dir("resourcepack")) {
        exclude("apercus/**", "**/*.md")
    }
    archiveFileName.set("SkyDefender-pack.zip")
    destinationDirectory.set(layout.buildDirectory.dir("generated/resourcepack/resourcepack"))
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
sourceSets.main {
    resources.srcDir(layout.buildDirectory.dir("generated/resourcepack"))
}

tasks {
    runServer {
        // Configure the Minecraft version for our task.
        // This is the only required configuration besides applying the plugin.
        // Your plugin's jar (or shadowJar if present) will be used automatically.
        minecraftVersion("26.1.2")
        jvmArgs("-Xms2G", "-Xmx2G")
    }

    processResources {
        dependsOn(packResourcePack)
        // Sans eux, le jar se construirait quand même, et le manque ne se verrait que sur le serveur
        val needed = listOf("resourcepack/apercus/durees_musiques.json", "maps/skydefender/sortie/skydefender_map.yml",
                "maps/skydefender/sortie/minerais_sites.csv").map { layout.projectDirectory.file(it).asFile }
        doFirst { needed.forEach { f -> require(f.isFile) { "$f manque : relancer le script qui l'écrit" } } }
        // Durées exactes des musiques (écrites par build_pack.py) : le plugin s'en sert pour relancer les boucles
        from(layout.projectDirectory.file("resourcepack/apercus/durees_musiques.json"))
        // Positions de la carte et points d'apparition des attaquants, écrits par maps/skydefender/generer.py
        from(layout.projectDirectory.file("maps/skydefender/sortie/skydefender_map.yml"))
        // Emplacements possibles des minerais (même script) : le plugin y tire les veines quand l'hôte clique « Générer ».
        // Une copie dans plugins/SkyDefender/ passe avant celle-ci.
        from(layout.projectDirectory.file("maps/skydefender/sortie/minerais_sites.csv"))
        val props = mapOf("version" to version)
        // sans cette entrée, un changement de version seul ne refait pas plugin.yml
        inputs.property("version", version.toString())
        filesMatching("plugin.yml") {
            expand(props)
        }
    }
}

// Attention : jar, build et runServer écrivent dans le serveur de dev. Pour compiler sans rien installer : gradlew classes
tasks.jar {
    destinationDirectory.set(file("C:/Jeux/MC Servers/Dev 26.1.2/plugins"))
}
