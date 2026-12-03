"""
Terrain de la map SkyDefender : relief par quadrant, lac et marais, strates, grottes.
Aucun minerai n'est pose : le plugin les place a chaque partie (voir sites_minerais dans generer.py).
"""
from __future__ import annotations

import numpy as np

from sd_common import (B_FORET, B_LAC, B_LANDE, B_MARAIS, B_MONT, B_PARC, HALF, SIZE, WATER_Y,
                       fbm2, noise2, noise3, ridged2, rnd, smoothstep)
from plan import LAC_AXES, LAC_CENTRE, LAC_ILOTS, SITES

CAVE_RADIUS = 530          # pas de grottes au-dela (anneau de decor)


# ---------------------------------------------------------------------- relief
def heightmap(w, log=print):
    X, Z = w.X, w.Z
    r = np.hypot(X, Z)
    # quadrants aux frontieres ondulees
    wx = (fbm2(X, Z, 330, 3, 1) - 0.5) * 300 + (fbm2(X, Z, 150, 3, 26) - 0.5) * 190 + (fbm2(X, Z, 60, 3, 6) - 0.5) * 80
    wz = (fbm2(X, Z, 330, 3, 2) - 0.5) * 300 + (fbm2(X, Z, 150, 3, 27) - 0.5) * 190 + (fbm2(X, Z, 60, 3, 7) - 0.5) * 80
    sx = smoothstep(-34, 34, X + wx)
    sz = smoothstep(-34, 34, Z + wz)

    # lac : ellipse couchee le long de la rive
    lx, lz = LAC_CENTRE
    dt = ((X - lx) * -1 + (Z - lz) * 1) / np.sqrt(2)       # le long de la rive
    dr = ((X - lx) + (Z - lz)) / np.sqrt(2)                # vers le large
    dlac = np.sqrt((dt / LAC_AXES[0]) ** 2 + (dr / LAC_AXES[1]) ** 2)
    dlac = dlac + (fbm2(X, Z, 80, 4, 5) - 0.5) * 0.36
    near_lake = smoothstep(1.7, 1.15, dlac)
    # le marais entoure toujours le lac
    sx = np.maximum(sx, near_lake)
    sz = np.maximum(sz, near_lake)
    w_no, w_ne, w_se, w_so = (1 - sx) * (1 - sz), sx * (1 - sz), sx * sz, (1 - sx) * sz

    rc = r + (fbm2(X, Z, 120, 3, 3) - 0.5) * 50
    park = (1 - smoothstep(95, 140, rc)) * (1 - near_lake)
    outer = smoothstep(506, 585, r + (fbm2(X, Z, 150, 3, 4) - 0.5) * 50)

    h_park = 70.5 + 3.5 * fbm2(X, Z, 110, 3, 10) + 1.5 * fbm2(X, Z, 30, 2, 9)
    rid = ridged2(X, Z, 260, 5, 11)
    h_no = (75 + 60 * smoothstep(110, 540, r) ** 1.1
            + (rid - 0.45) * (8 + 46 * smoothstep(150, 540, r)) + 6 * fbm2(X, Z, 60, 3, 12) + 2 * fbm2(X, Z, 18, 2, 8))
    gully = smoothstep(0.84, 0.96, ridged2(X, Z, 170, 3, 19))                 # ravines de la foret
    h_ne = (71 + 18 * fbm2(X, Z, 200, 4, 13) + 6 * fbm2(X, Z, 48, 3, 14) + 2 * fbm2(X, Z, 15, 2, 23)
            + 8 * smoothstep(280, 520, r) - 8 * gully)
    tor = ridged2(X, Z, 110, 4, 16) ** 3
    h_so = 71 + 20 * fbm2(X, Z, 180, 4, 15) + 5 * fbm2(X, Z, 40, 3, 24) + 18 * tor * smoothstep(120, 230, r)
    step = np.round(h_so / 4) * 4                              # ressauts rocheux de la lande
    h_so = h_so + (step - h_so) * 0.55 * smoothstep(0.25, 0.5, tor)
    marsh = WATER_Y - 0.1 + 2.6 * (fbm2(X, Z, 30, 3, 17) - 0.5) * 1.8 + 4.0 * smoothstep(440, 520, r)
    mound = smoothstep(0.66, 0.8, noise2(X, Z, 20, 18)) * 2.2    # buttes seches du marais
    h_se = marsh + mound

    h = w_no * h_no + w_ne * h_ne + w_se * h_se + w_so * h_so
    h = park * h_park + (1 - park) * h
    # anneau de montagnes hors bordure
    wall = 40 + 70 * ridged2(X, Z, 220, 5, 20) + 30 * w_no - 16 * w_se
    h = h + outer * wall

    # hors du quadrant du lac, jamais sous le niveau de l'eau (sinon mares parasites)
    dry = 1 - smoothstep(0.35, 0.6, w_se)
    h = np.maximum(h, (WATER_Y + 2.5) * dry + 30 * (1 - dry))

    # replats des structures
    for name, s in SITES.items():
        rad, y = s["pad"]
        if rad <= 0:
            continue
        px, pz = s["pos"]
        d = np.hypot(X - px, Z - pz)
        k = smoothstep(rad * 1.55, rad, d)
        if not (d < rad).any():
            continue
        if y is None:
            y = float(h[(d < rad)].mean())
            s["y"] = int(round(y))
        else:
            s["y"] = int(y)
        h = h * (1 - k) + s["y"] * k

    # cuvette du lac
    bed = WATER_Y - 1.5 - 30 * (1 - smoothstep(0.3, 1.0, dlac)) + 4 * (fbm2(X, Z, 26, 3, 21) - 0.5)
    h = np.where(dlac < 1.0, np.minimum(h, bed), h)
    for (ix, iz, rad, top) in LAC_ILOTS:
        d = np.hypot(X - ix, Z - iz) + (fbm2(X, Z, 9, 2, 22) - 0.5) * 4
        isl = top - 30 * smoothstep(rad * 0.75, rad * 2.6, d) ** 1.2
        h = np.maximum(h, isl)

    w.height = np.clip(np.round(h), 8, 250).astype(np.int16)
    lake = (dlac < 1.0) & (w.height < WATER_Y)

    # biomes (resolution 4 x 4)
    wstack = np.stack([w_no, w_ne, w_se, w_so])
    jit = np.stack([noise2(X, Z, 7, 60 + i) for i in range(4)]) * 0.3      # lisieres en dentelle
    quad = np.argmax(wstack + jit, axis=0)
    biome = np.choose(quad, [B_MONT, B_FORET, B_MARAIS, B_LANDE]).astype(np.uint8)
    biome[park > 0.5] = B_PARC
    biome[lake] = B_LAC
    w.biome_full = biome
    w.biome2d[...] = biome[2::4, 2::4]
    w.fields = dict(r=r, w_no=w_no, w_ne=w_ne, w_se=w_se, w_so=w_so, park=park, outer=outer, dlac=dlac, lake=lake,
                    tor=tor, rid=rid, gully=gully)
    # emprise des structures : ni arbre, ni decor, ni point d'apparition
    for name, s in SITES.items():
        rad = s.get("emprise") or s["pad"][0]
        if rad > 0:
            px, pz = s["pos"]
            ex, ez = s.get("centre_emprise", (px, pz))
            w.reserved |= np.hypot(X - ex, Z - ez) < rad + 2
    log(f"relief : y de {w.height.min()} a {w.height.max()}")


# ---------------------------------------------------------------------- strates et surface
def strata(w, log=print):
    G, h, F = w.G, w.height.astype(np.int32), w.fields
    X, Z = w.X, w.Z
    p = w.pid
    STONE, DEEP, BED, DIRT, GRASS = p("stone"), p("deepslate"), p("bedrock"), p("dirt"), p("grass_block")
    AND, GRA, DIO, TUFF = p("andesite"), p("granite"), p("diorite"), p("tuff")
    WATER = p("water")
    xi = X.astype(np.int64)
    zi = Z.astype(np.int64)
    ds_top = 20 + 6 * fbm2(X, Z, 40, 3, 30)
    for y in range(0, int(h.max()) + 1):
        m = h >= y
        if not m.any():
            break
        layer = np.zeros((SIZE, SIZE), np.uint16)
        n = noise3(X, np.float32(y), Z, 26, 31, yscale=18)
        n2 = noise3(X, np.float32(y), Z, 22, 32, yscale=16)
        deep = (y < ds_top - 1) | ((y < ds_top + 1) & (rnd(xi, y, zi, 33) < 0.5))
        blk = np.full((SIZE, SIZE), STONE, np.uint16)
        blk[n > 0.74] = AND
        blk[n < 0.24] = GRA
        blk[n2 > 0.77] = DIO
        blk[deep] = DEEP
        blk[deep & (n2 < 0.25)] = TUFF
        if y == 0:
            blk[:] = BED
        elif y <= 3:
            blk[rnd(xi, y, zi, 34) < (0.8 - 0.22 * y)] = BED
        layer[m] = blk[m]
        G[y] = layer
    log("strates posees")

    # ---- surface par biome
    b = w.biome_full
    gy, gx = np.gradient(h.astype(np.float32))
    slope = np.hypot(gx, gy)
    rn = rnd(xi, 0, zi, 40)
    nz1 = fbm2(X, Z, 14, 3, 41)
    nz2 = fbm2(X, Z, 40, 3, 42)
    top = np.full((SIZE, SIZE), GRASS, np.uint16)
    fill = np.full((SIZE, SIZE), DIRT, np.uint16)
    depth = np.full((SIZE, SIZE), 3, np.int32)

    # foret : sol sombre
    f = b == B_FORET
    top[f & (nz1 > 0.56)] = p("podzol")
    top[f & (nz1 < 0.36)] = p("coarse_dirt")
    top[f & (nz2 > 0.62) & (rn < 0.6)] = p("moss_block")
    top[f & (rn < 0.05)] = p("rooted_dirt")
    # lande : herbe rase, terre nue, rocher
    la = b == B_LANDE
    top[la & (nz1 > 0.6)] = p("coarse_dirt")
    top[la & (nz1 < 0.3) & (rn < 0.5)] = p("podzol")
    rock = la & ((slope > 1.5) | (F["tor"] > 0.6))
    top[rock] = np.where(rn[rock] < 0.3, p("cobblestone"), np.where(rn[rock] < 0.55, p("andesite"), STONE))
    top[rock & (rn > 0.86)] = p("mossy_cobblestone")
    fill[rock] = STONE
    # marais
    ma = b == B_MARAIS
    top[ma & (nz1 > 0.5)] = p("mud")
    top[ma & (nz1 < 0.3)] = p("moss_block")
    fill[ma] = p("mud")
    wet = h < WATER_Y
    top[ma & wet] = np.where(rn[ma & wet] < 0.35, p("clay"), p("mud"))
    # lac : fond sombre
    lk = b == B_LAC
    deepness = np.clip((WATER_Y - h) / 22.0, 0, 1)
    lb = np.where(rn < 0.3, p("mud"), np.where(rn < 0.55, p("blackstone"), np.where(rn < 0.8, p("deepslate"),
                                                                                    p("cobbled_deepslate"))))
    lb = np.where((deepness < 0.25) & (rn < 0.6), p("mud"), lb)
    top[lk] = lb[lk]
    fill[lk] = p("deepslate")
    # montagnes (et tout l'anneau exterieur)
    # neige : basse dans le quadrant de Pre-au-Lard, seulement sur les sommets ailleurs
    snow_line = 138 - 59 * smoothstep(0.35, 0.7, F["w_no"]) + 9 * (nz2 - 0.5) * 2
    mo = (b == B_MONT) | ((F["outer"] > 0.45) & (h > 96))
    high = mo & (h > snow_line - 14)
    rocky = mo & ((slope > 1.45) | (h > snow_line - 4))
    top[rocky] = np.where(rn[rocky] < 0.2, p("andesite"), np.where(rn[rocky] < 0.3, p("cobblestone"), STONE))
    fill[rocky] = STONE
    snowy = mo & (h > snow_line) & (slope < 2.4)
    top[snowy] = p("snow_block")
    fill[snowy] = np.where(slope[snowy] < 1.2, p("snow_block"), STONE)
    depth[snowy] = 2
    top[high & ~rocky & ~snowy & (rn < 0.3)] = p("coarse_dirt")
    top[mo & ~rocky & ~snowy & (nz1 > 0.62)] = p("podzol")
    # falaises partout ailleurs
    cliff = (slope > 2.3) & ~lk & ~ma
    top[cliff] = STONE
    fill[cliff] = STONE
    # berges sous l'eau hors lac
    under = wet & ~lk & ~ma
    top[under] = p("mud")

    zz, xx = np.indices((SIZE, SIZE))
    G[h, zz, xx] = top
    for k in range(1, 4):
        m = depth >= k
        G[(h - k)[m], zz[m], xx[m]] = fill[m]

    # ---- eau : tout ce qui est sous le niveau du lac
    for y in range(int(h.min()) + 1, WATER_Y + 1):
        m = h < y
        if m.any():
            G[y][m] = WATER
    w.fields["slope"] = slope
    log("surface et eau posees")


# ---------------------------------------------------------------------- grottes
def caves(w, log=print):
    G, h, F = w.G, w.height.astype(np.int32), w.fields
    X, Z = w.X, w.Z
    p = w.pid
    LAVA = p("lava")
    r = F["r"]
    # epaisseur de roche gardee sous la surface : grande sous l'eau, nulle aux entrees de grottes
    wet = h <= WATER_Y + 1
    wet_wide = wet.copy()
    for _ in range(7):
        g2 = wet_wide.copy()
        g2[1:] |= wet_wide[:-1]
        g2[:-1] |= wet_wide[1:]
        g2[:, 1:] |= wet_wide[:, :-1]
        g2[:, :-1] |= wet_wide[:, 1:]
        wet_wide = g2
    entrance = (smoothstep(0.7, 0.8, noise2(X, Z, 46, 50)) > 0.5) & ~wet_wide & ~w.reserved & (r > 40) & (r < 506)
    roof = np.full((SIZE, SIZE), 7, np.int32)
    roof[entrance] = -1
    roof[wet_wide] = 9
    limit = h - roof                       # on creuse seulement en y <= limit
    allowed = r < CAVE_RADIUS
    edge = smoothstep(CAVE_RADIUS, CAVE_RADIUS - 20, r)       # les galeries se referment vers le bord
    carved = 0
    air = np.uint16(0)
    y_top = int(limit[allowed].max())
    for y in range(4, y_top + 1):
        m = allowed & (y <= limit)
        if not m.any():
            continue
        yf = np.float32(y)
        a = noise3(X, yf, Z, 46, 51, yscale=30) + 0.5 * noise3(X, yf, Z, 19, 52, yscale=14) - 0.25
        b_ = noise3(X, yf, Z, 46, 53, yscale=30) + 0.5 * noise3(X, yf, Z, 19, 54, yscale=14) - 0.25
        width = (0.055 + 0.05 * noise3(X, yf, Z, 70, 55, yscale=50)) * edge
        tunnel = (np.abs(a - 0.5) < width) & (np.abs(b_ - 0.5) < width)
        c = noise3(X, yf, Z, 58, 56, yscale=30) + 0.35 * noise3(X, yf, Z, 20, 57, yscale=14)
        depth_bonus = 0.07 * smoothstep(60, 22, yf)
        cavern = c > (0.93 - depth_bonus) + (1 - edge) * 0.5
        cut = (tunnel | cavern) & m
        # pres de la surface : seulement les galeries (pas d'effondrement de grande salle), sauf aux entrees
        near = (y > h - 12) & ~entrance
        cut &= ~(near & cavern & ~tunnel)
        if not cut.any():
            continue
        G[y][cut] = LAVA if y <= 6 else air
        carved += int(cut.sum())
    w.entrance = entrance
    log(f"grottes : {carved / 1e6:.2f} M de blocs creuses")
    # blocs flottants isoles et herbe retombee dans les entrees : rien a faire, la surface y est ouverte
    # met a jour la hauteur du sol la ou une entree a perce la surface
    opened = G[h, np.indices((SIZE, SIZE))[0], np.indices((SIZE, SIZE))[1]] == 0
    w.cave_open = opened
    log(f"entrees de grottes : {int(opened.sum())} colonnes ouvertes")
