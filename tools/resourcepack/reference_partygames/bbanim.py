"""
Conversion d'un modèle Blockbench animé (.bbmodel, format « Generic Model ») pour Minecraft vanilla.

Minecraft ne lit pas les animations : le modèle est découpé en OS (groupes du .bbmodel, imbriqués
ou non). Chaque os devient un modèle Java fixe, affiché en jeu par une ItemDisplay ; le plugin
déplace ces entités en suivant les keyframes, et le client interpole entre deux positions.

  bone_models(model)       -> {os: modèle Java (dict)}, géométrie recentrée sur le pivot de l'os
  animation_data(model)    -> dict sérialisable lu par le plugin (fr.DravenLeRoi.partyGames.animation)

Règles du modèle Blockbench :
  - les os sont les groupes ; un groupe imbriqué est un os enfant (sa pose s'ajoute à celle de
    son parent) ; un cube hors groupe est refusé ;
  - rotations de cubes : un seul axe, -45 / -22.5 / 0 / 22.5 / 45 degrés (limite de Minecraft Java) ;
  - une fois recentrée sur le pivot, la géométrie d'un os doit tenir dans -16..32 (≈ 1,5 bloc
    de part et d'autre du pivot) ;
  - keyframes : position (pixels), rotation (degrés), échelle ; interpolation linear, catmullrom
    ou step (bezier est jouée en linéaire).
"""
from __future__ import annotations

import json
from pathlib import Path

JAVA_ANGLES = (-45.0, -22.5, 0.0, 22.5, 45.0)
AXES = "xyz"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _num(v) -> float:
    return float(v) if v not in ("", None) else 0.0


def bones(model: dict) -> list[dict]:
    """
    Os du modèle : [{name, pivot, parent, elements}], parents avant leurs enfants (ordre de
    l'outliner, en profondeur). Les groupes imbriqués sont des os enfants : le plugin compose
    leur pose avec celle de leur parent (genou dans la cuisse, coude dans l'épaule...).
    """
    groups = {g["uuid"]: g for g in model.get("groups", [])}
    elements = {e["uuid"]: e for e in model["elements"]}
    out = []

    def visit(node, parent):
        group = groups[node["uuid"]]
        cubes = []
        entry = {"name": group["name"], "pivot": [float(v) for v in group["origin"]],
                 "parent": parent, "elements": cubes}
        out.append(entry)
        for child in node.get("children", []):
            if isinstance(child, str):
                cubes.append(elements[child])
            else:
                visit(child, group["name"])

    for node in model["outliner"]:
        if isinstance(node, str):
            raise ValueError(f"Cube « {elements[node]['name']} » hors d'un os : le placer dans un groupe")
        visit(node, None)
    names = [b["name"] for b in out]
    if len(set(names)) != len(names):
        raise ValueError("Deux os portent le même nom")
    return out


def _java_rotation(element: dict, shift: list[float]) -> dict | None:
    rot = [float(v) for v in element.get("rotation", [0, 0, 0])]
    axes = [i for i, v in enumerate(rot) if abs(v) > 1e-6]
    if not axes:
        return None
    if len(axes) > 1 or rot[axes[0]] not in JAVA_ANGLES:
        raise ValueError(f"Cube « {element['name']} » : rotation {rot} impossible en Java "
                         f"(un seul axe, angles {JAVA_ANGLES})")
    origin = [float(element["origin"][i]) + shift[i] for i in range(3)]
    return {"angle": rot[axes[0]], "axis": AXES[axes[0]], "origin": origin}


def bone_models(model: dict, texture_var: str) -> dict[str, dict]:
    """Un modèle Java par os ; toutes les faces utilisent la texture « #texture_var »."""
    uv_scale = {}
    for i, tex in enumerate(model.get("textures", [])):
        uv_scale[i] = 16.0 / float(tex.get("uv_width") or model["resolution"]["width"])
    out = {}
    for bone in bones(model):
        # pivot de l'os -> centre du modèle (8, 8, 8) : l'ItemDisplay tourne et grandit autour
        shift = [8 - p for p in bone["pivot"]]
        elements = []
        for e in bone["elements"]:
            frm = [float(e["from"][i]) + shift[i] for i in range(3)]
            to = [float(e["to"][i]) + shift[i] for i in range(3)]
            if min(frm + to) < -16 or max(frm + to) > 32:
                raise ValueError(f"Os « {bone['name']} », cube « {e['name']} » : hors des limites "
                                 f"Java (-16..32) une fois recentré sur le pivot")
            faces = {}
            for direction, face in e["faces"].items():
                if face.get("texture") is None:
                    continue  # face désactivée dans Blockbench
                s = uv_scale.get(face["texture"], 1.0)
                f = {"uv": [round(v * s, 4) for v in face["uv"]], "texture": "#" + texture_var}
                if face.get("rotation"):
                    f["rotation"] = face["rotation"]
                faces[direction] = f
            el = {"from": frm, "to": to, "faces": faces}
            rot = _java_rotation(e, shift)
            if rot:
                el["rotation"] = rot
            if e.get("light_emission"):
                el["light_emission"] = int(e["light_emission"])
            elements.append(el)
        out[bone["name"]] = {"textures": {"particle": "#" + texture_var}, "elements": elements}
    return out


def animation_data(model: dict) -> dict:
    """
    Données lues par le plugin :
    {"bones": {os: {"pivot": [x, y, z]}},
     "animations": {nom: {"length": s, "loop": bool,
                          "bones": {os: {"position"|"rotation"|"scale": [[t, x, y, z, interp], ...]}}}}}
    Le préfixe « animation. » ajouté par Blockbench est retiré des noms.
    """
    bone_list = bones(model)
    data = {"bones": {b["name"]: ({"pivot": b["pivot"], "parent": b["parent"]} if b["parent"]
                                  else {"pivot": b["pivot"]}) for b in bone_list}, "animations": {}}
    names = {b["name"] for b in bone_list}
    for anim in model.get("animations", []):
        name = anim["name"].removeprefix("animation.")
        entry = {"length": float(anim["length"]), "loop": anim.get("loop") == "loop", "bones": {}}
        for animator in anim.get("animators", {}).values():
            if animator.get("type", "bone") != "bone" or animator["name"] not in names:
                continue
            channels: dict[str, list] = {}
            for kf in animator["keyframes"]:
                dp = kf["data_points"][0]
                interp = kf.get("interpolation", "linear")
                if interp not in ("linear", "catmullrom", "step"):
                    interp = "linear"
                channels.setdefault(kf["channel"], []).append(
                    [round(float(kf["time"]), 4), _num(dp.get("x")), _num(dp.get("y")), _num(dp.get("z")), interp])
            for keys in channels.values():
                keys.sort(key=lambda k: k[0])
            entry["bones"][animator["name"]] = channels
        entry["events"] = _events(entry["bones"])
        data["animations"][name] = entry
    return data


def _events(bone_channels: dict) -> list:
    """
    Instants clés déduits des keyframes, pour synchroniser les particules du plugin :
      apparition  : l'os quitte l'échelle 0 (début de son entrée)
      impact      : l'os atteint sa pose finale après être apparu (il « se pose »)
      disparition : l'os arrive à l'échelle 0
    Retour : [[temps, os, type], ...] trié par temps.
    """
    def hidden(k):
        return max(abs(k[1]), abs(k[2]), abs(k[3])) < 1e-6

    def settle(keys):
        # première keyframe à partir de laquelle la valeur ne change plus
        last = keys[-1][1:4]
        t = keys[-1][0]
        for k in reversed(keys):
            if k[1:4] != last:
                break
            t = k[0]
        return t

    events = []
    for bone, ch in bone_channels.items():
        scale = ch.get("scale", [])
        appeared = None
        for a, b in zip(scale, scale[1:]):
            if hidden(a) and not hidden(b):
                appeared = a[0]
                events.append([a[0], bone, "apparition"])
            elif not hidden(a) and hidden(b):
                events.append([b[0], bone, "disparition"])
        if appeared is not None and scale and not hidden(scale[-1]):
            t = max(settle(keys) for keys in ch.values() if keys)
            if t > appeared:
                events.append([t, bone, "impact"])
    events.sort(key=lambda e: (e[0], e[1]))
    return events
