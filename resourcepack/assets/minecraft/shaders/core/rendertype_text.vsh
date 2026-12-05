#version 330

#moj_import <minecraft:fog.glsl>
#moj_import <minecraft:dynamictransforms.glsl>
#moj_import <minecraft:projection.glsl>
#moj_import <minecraft:sample_lightmap.glsl>

in vec3 Position;
in vec4 Color;
in vec2 UV0;
in ivec2 UV2;

uniform sampler2D Sampler2;

out float sphericalVertexDistance;
out float cylindricalVertexDistance;
out vec4 vertexColor;
out vec2 texCoord0;

void main() {
    vec4 pos = ModelViewMat * vec4(Position, 1.0);

    // SkyDefender : Carte du Maraudeur (texte de couleur #FFFEFD, titres des barres de boss, centre en
    // haut de l'ecran) deplacee dans le coin haut gauche, a l'echelle de la hauteur de l'ecran (maraudeur.py).
    // Taille au choix du joueur (/sd info), dans le bleu : 253 = x1, puis en descendant de 1 : x0,5, x1,5, x0,75,
    // x1,25 (MarauderMap.java).
    ivec3 sdc = ivec3(round(Color.rgb * 255.0));
    if (sdc.r == 255 && sdc.g == 254 && sdc.b <= 253 && sdc.b >= 253 - 4) {
        float guiW = 2.0 / ProjMat[0][0];
        float guiH = 2.0 / abs(ProjMat[1][1]);
        float left = floor(guiW * 0.5 + 0.01) - 128.0;
        int sdk = 253 - sdc.b;
        float size = sdk == 1 ? 0.5 : (sdk == 2 ? 1.5 : (sdk == 3 ? 0.75 : (sdk == 4 ? 1.25 : 1.0)));
        float s = guiH * 0.266 / 256.0 * size;
        pos.x = 4.0 + (pos.x - left) * s;
        pos.y = 4.0 + (pos.y - 30.0) * s;
    }
    gl_Position = ProjMat * pos;

    sphericalVertexDistance = fog_spherical_distance(Position);
    cylindricalVertexDistance = fog_cylindrical_distance(Position);
    vertexColor = Color * sample_lightmap(Sampler2, UV2);
    texCoord0 = UV0;
}
