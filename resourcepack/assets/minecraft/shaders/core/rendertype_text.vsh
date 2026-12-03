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
    if (all(equal(ivec3(round(Color.rgb * 255.0)), ivec3(255, 254, 253)))) {
        float guiW = 2.0 / ProjMat[0][0];
        float guiH = 2.0 / abs(ProjMat[1][1]);
        float left = floor(guiW * 0.5 + 0.01) - 128.0;
        float s = guiH * 0.266 / 256.0;
        pos.x = 4.0 + (pos.x - left) * s;
        pos.y = 4.0 + (pos.y - 30.0) * s;
    }
    gl_Position = ProjMat * pos;

    sphericalVertexDistance = fog_spherical_distance(Position);
    cylindricalVertexDistance = fog_cylindrical_distance(Position);
    vertexColor = Color * sample_lightmap(Sampler2, UV2);
    texCoord0 = UV0;
}
