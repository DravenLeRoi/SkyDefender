"""
Formes 3D pour decorer les schematics (schemlib.Schematic).

Partout, `pick` est soit un etat de bloc ("quartz_block"), soit une fonction
pick(x, y, z) -> etat ou None (None = ne rien poser). Coordonnees absolues.
Les fonctions renvoient le nombre de blocs poses.

    from shapes import *
    ellipsoid(sch, 0, 120, 40, 6, 9, 5, "white_wool")
    tube(sch, catmull_rom([(0, 100, 60), (20, 130, 70), (40, 125, 50)]), [4, 3, 1], "blackstone")
    triangle(sch, (0, 150, 0), (30, 170, 10), (25, 130, 5), "red_concrete", thickness=1)
    only_air(pick) : ne pose que dans l'air (n'abime pas l'existant)
"""
import math
import random

__all__ = [
    "Noise", "P", "only_air", "mix", "box", "ellipsoid", "sphere", "cylinder", "frustum", "disc", "ring",
    "torus", "segment", "tube", "line", "triangle", "quad", "bezier", "catmull_rom", "arc_points",
    "hang", "rotate_y", "rotate_x", "rotate_z", "mirror_x", "spiral", "lerp", "dist",
    "persistent_leaves", "stairs", "slab", "log", "scatter", "foundation", "top_at",
]


# ---------------------------------------------------------------------- bruit
class Noise:
    """Bruit deterministe : rnd (0..1 par bloc), v2 (bruit de valeur 2D lisse), v3 (3D), fbm2."""

    def __init__(self, seed):
        self.seed = seed

    def rnd(self, x, y, z, s=0):
        n = (int(x) * 374761393 + int(y) * 668265263 + int(z) * 2147483647 + s * 144665 + self.seed) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        n ^= n >> 16
        return n / 4294967296

    def v2(self, x, z, scale, s=0):
        fx, fz = x / scale, z / scale
        ix, iz = math.floor(fx), math.floor(fz)
        tx, tz = fx - ix, fz - iz
        tx, tz = tx * tx * (3 - 2 * tx), tz * tz * (3 - 2 * tz)
        r = self.rnd
        a = r(ix, 0, iz, s) + (r(ix + 1, 0, iz, s) - r(ix, 0, iz, s)) * tx
        b = r(ix, 0, iz + 1, s) + (r(ix + 1, 0, iz + 1, s) - r(ix, 0, iz + 1, s)) * tx
        return a + (b - a) * tz

    def v3(self, x, y, z, scale, s=0):
        fx, fy, fz = x / scale, y / scale, z / scale
        ix, iy, iz = math.floor(fx), math.floor(fy), math.floor(fz)
        tx, ty, tz = fx - ix, fy - iy, fz - iz
        tx, ty, tz = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty), tz * tz * (3 - 2 * tz)
        r = self.rnd

        def lx(y_, z_):
            a = r(ix, y_, z_, s)
            return a + (r(ix + 1, y_, z_, s) - a) * tx
        a = lx(iy, iz) + (lx(iy, iz + 1) - lx(iy, iz)) * tz
        b = lx(iy + 1, iz) + (lx(iy + 1, iz + 1) - lx(iy + 1, iz)) * tz
        return a + (b - a) * ty

    def fbm2(self, x, z, scale, octaves=4, s=0):
        tot = amp = 0.0
        a = 1.0
        for o in range(octaves):
            tot += a * self.v2(x, z, scale / (2 ** o), s + o * 31)
            amp += a
            a *= 0.5
        return tot / amp


# ---------------------------------------------------------------------- outils
def P(pick):
    """Normalise un pick (etat ou fonction) en fonction."""
    if pick is None:
        return lambda x, y, z: None
    if callable(pick):
        return pick
    return lambda x, y, z: pick


def only_air(sch, pick):
    """Enveloppe un pick pour ne poser que dans l'air."""
    f = P(pick)
    return lambda x, y, z: f(x, y, z) if sch.is_air(x, y, z) else None


def mix(choices, seed=0):
    """Pick aleatoire pondere et deterministe : mix([("stone", 3), ("andesite", 1)])."""
    n = Noise(seed)
    total = sum(w for _, w in choices)

    def f(x, y, z):
        v = n.rnd(x, y, z, 7) * total
        for b, w in choices:
            v -= w
            if v < 0:
                return b
        return choices[-1][0]
    return f


def _put(sch, f, x, y, z):
    b = f(x, y, z)
    if b:
        sch.set(x, y, z, b)
        return 1
    return 0


def lerp(a, b, t):
    return a + (b - a) * t


def dist(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(3)))


def persistent_leaves(kind="oak"):
    """Feuilles qui ne disparaissent jamais (indispensable sans tronc a proximite)."""
    return f"{kind}_leaves[persistent=true]"


def stairs(material, facing, half="bottom"):
    return f"{material}_stairs[facing={facing},half={half}]"


def slab(material, kind="bottom"):
    return f"{material}_slab[type={kind}]"


def log(material, axis="y"):
    return f"{material}[axis={axis}]"


def top_at(sch, x, z, below=None):
    """Y du bloc non-air le plus haut de la colonne (sous `below` si donne), ou None."""
    start = sch.my + sch.H - 1 if below is None else min(below, sch.my + sch.H - 1)
    for y in range(start, sch.my - 1, -1):
        if not sch.is_air(x, y, z):
            return y
    return None


def foundation(sch, x, z, y_top, pick, y_min=None):
    """Remplit la colonne vers le bas depuis y_top jusqu'au premier bloc (ou y_min)."""
    f = P(pick)
    n = 0
    y = y_top
    stop = sch.my if y_min is None else max(sch.my, y_min)
    while y >= stop and sch.is_air(x, y, z):
        n += _put(sch, f, x, y, z)
        y -= 1
    return n


# ---------------------------------------------------------------------- volumes
def box(sch, x0, y0, z0, x1, y1, z1, pick, hollow=False):
    f = P(pick)
    n = 0
    xa, xb = sorted((int(x0), int(x1)))
    ya, yb = sorted((int(y0), int(y1)))
    za, zb = sorted((int(z0), int(z1)))
    for y in range(ya, yb + 1):
        for z in range(za, zb + 1):
            for x in range(xa, xb + 1):
                if hollow and xa < x < xb and ya < y < yb and za < z < zb:
                    continue
                n += _put(sch, f, x, y, z)
    return n


def ellipsoid(sch, cx, cy, cz, rx, ry, rz, pick, hollow=0.0):
    """Ellipsoide pleine (ou creuse : coque d'epaisseur `hollow` blocs)."""
    f = P(pick)
    n = 0
    for y in range(math.floor(cy - ry), math.ceil(cy + ry) + 1):
        dy = (y - cy) / ry
        for z in range(math.floor(cz - rz), math.ceil(cz + rz) + 1):
            dz = (z - cz) / rz
            for x in range(math.floor(cx - rx), math.ceil(cx + rx) + 1):
                dx = (x - cx) / rx
                d = dx * dx + dy * dy + dz * dz
                if d > 1:
                    continue
                if hollow:
                    ix = (x - cx) / max(rx - hollow, 0.01)
                    iy = (y - cy) / max(ry - hollow, 0.01)
                    iz = (z - cz) / max(rz - hollow, 0.01)
                    if ix * ix + iy * iy + iz * iz < 1:
                        continue
                n += _put(sch, f, x, y, z)
    return n


def sphere(sch, cx, cy, cz, r, pick, hollow=0.0):
    return ellipsoid(sch, cx, cy, cz, r, r, r, pick, hollow)


def cylinder(sch, cx, cz, y0, y1, r, pick, hollow=0.0):
    f = P(pick)
    n = 0
    r2 = r * r
    ri2 = (r - hollow) ** 2 if hollow else -1
    for y in range(int(min(y0, y1)), int(max(y0, y1)) + 1):
        for z in range(math.floor(cz - r), math.ceil(cz + r) + 1):
            for x in range(math.floor(cx - r), math.ceil(cx + r) + 1):
                d = (x - cx) ** 2 + (z - cz) ** 2
                if d <= r2 and d >= ri2:
                    n += _put(sch, f, x, y, z)
    return n


def frustum(sch, cx, cz, y0, y1, r0, r1, pick, hollow=0.0):
    """Cone tronque vertical : rayon r0 en y0, r1 en y1 (r1=0 : cone pointu)."""
    f = P(pick)
    n = 0
    h = max(1, abs(y1 - y0))
    step = 1 if y1 >= y0 else -1
    for y in range(int(y0), int(y1) + step, step):
        t = abs(y - y0) / h
        r = r0 + (r1 - r0) * t
        if r < 0.3:
            n += _put(sch, f, round(cx), y, round(cz))
            continue
        r2 = r * r
        ri2 = (r - hollow) ** 2 if hollow else -1
        for z in range(math.floor(cz - r), math.ceil(cz + r) + 1):
            for x in range(math.floor(cx - r), math.ceil(cx + r) + 1):
                d = (x - cx) ** 2 + (z - cz) ** 2
                if ri2 <= d <= r2:
                    n += _put(sch, f, x, y, z)
    return n


def disc(sch, cx, y, cz, r, pick):
    return cylinder(sch, cx, cz, y, y, r, pick)


def ring(sch, cx, y, cz, r_in, r_out, pick):
    f = P(pick)
    n = 0
    for z in range(math.floor(cz - r_out), math.ceil(cz + r_out) + 1):
        for x in range(math.floor(cx - r_out), math.ceil(cx + r_out) + 1):
            d = math.hypot(x - cx, z - cz)
            if r_in <= d <= r_out:
                n += _put(sch, f, x, y, z)
    return n


def torus(sch, cx, cy, cz, R, r, pick, axis="y"):
    """Tore (anneau epais) ; axis = axe de revolution ('y' : a plat)."""
    f = P(pick)
    n = 0
    ext = R + r
    rng = lambda c, e: range(math.floor(c - e), math.ceil(c + e) + 1)  # noqa: E731
    xs = rng(cx, ext if axis != "x" else r)
    ys = rng(cy, ext if axis != "y" else r)
    zs = rng(cz, ext if axis != "z" else r)
    for y in ys:
        for z in zs:
            for x in xs:
                dx, dy, dz = x - cx, y - cy, z - cz
                if axis == "y":
                    q = math.hypot(dx, dz) - R
                    d = q * q + dy * dy
                elif axis == "x":
                    q = math.hypot(dy, dz) - R
                    d = q * q + dx * dx
                else:
                    q = math.hypot(dx, dy) - R
                    d = q * q + dz * dz
                if d <= r * r:
                    n += _put(sch, f, x, y, z)
    return n


# ---------------------------------------------------------------------- courbes et tubes
def segment(sch, p0, p1, r0, r1=None, pick="stone"):
    """Capsule de p0 a p1, rayon variant lineairement de r0 a r1."""
    r1 = r0 if r1 is None else r1
    f = P(pick)
    (x0, y0, z0), (x1, y1, z1) = p0, p1
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    L2 = dx * dx + dy * dy + dz * dz
    R = max(r0, r1)
    n = 0
    for y in range(math.floor(min(y0, y1) - R), math.ceil(max(y0, y1) + R) + 1):
        for z in range(math.floor(min(z0, z1) - R), math.ceil(max(z0, z1) + R) + 1):
            for x in range(math.floor(min(x0, x1) - R), math.ceil(max(x0, x1) + R) + 1):
                if L2 == 0:
                    t = 0.0
                else:
                    t = ((x - x0) * dx + (y - y0) * dy + (z - z0) * dz) / L2
                    t = 0.0 if t < 0 else 1.0 if t > 1 else t
                px, py, pz = x0 + dx * t, y0 + dy * t, z0 + dz * t
                r = r0 + (r1 - r0) * t
                if r < 0.5:
                    r = 0.5
                if (x - px) ** 2 + (y - py) ** 2 + (z - pz) ** 2 <= r * r:
                    n += _put(sch, f, x, y, z)
    return n


def tube(sch, points, radii, pick):
    """Tube le long d'une polyligne. radii : un nombre, ou une liste (interpolee le long du tube)."""
    if isinstance(radii, (int, float)):
        radii = [radii]
    m = len(points)
    if m == 1:
        return sphere(sch, *points[0], radii[0], pick)

    def radius_at(i):
        if len(radii) == 1:
            return radii[0]
        t = i / (m - 1) * (len(radii) - 1)
        k = min(int(t), len(radii) - 2)
        return radii[k] + (radii[k + 1] - radii[k]) * (t - k)
    n = 0
    for i in range(m - 1):
        n += segment(sch, points[i], points[i + 1], radius_at(i), radius_at(i + 1), pick)
    return n


def line(sch, p0, p1, pick):
    """Ligne d'un bloc d'epaisseur (pas de 0.25 bloc)."""
    f = P(pick)
    d = dist(p0, p1)
    steps = max(1, int(d * 4))
    seen = set()
    n = 0
    for i in range(steps + 1):
        t = i / steps
        q = tuple(round(p0[k] + (p1[k] - p0[k]) * t) for k in range(3))
        if q not in seen:
            seen.add(q)
            n += _put(sch, f, *q)
    return n


def bezier(p0, p1, p2, p3=None, n=32):
    """Points d'une courbe de Bezier quadratique (p3=None) ou cubique."""
    pts = []
    for i in range(n + 1):
        t = i / n
        if p3 is None:
            a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
            pts.append(tuple(a * p0[k] + b * p1[k] + c * p2[k] for k in range(3)))
        else:
            a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
            pts.append(tuple(a * p0[k] + b * p1[k] + c * p2[k] + d * p3[k] for k in range(3)))
    return pts


def catmull_rom(points, per_segment=8):
    """Courbe lisse passant par tous les points."""
    if len(points) < 2:
        return list(points)
    pts = [points[0]] + list(points) + [points[-1]]
    out = []
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for s in range(per_segment):
            t = s / per_segment
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in range(3)))
    out.append(tuple(points[-1]))
    return out


def arc_points(cx, cy, cz, r, a0, a1, n=32, plane="xz"):
    """Points d'un arc de cercle (angles en degres)."""
    pts = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        if plane == "xz":
            pts.append((cx + r * math.cos(a), cy, cz + r * math.sin(a)))
        elif plane == "xy":
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), cz))
        else:
            pts.append((cx, cy + r * math.sin(a), cz + r * math.cos(a)))
    return pts


def spiral(cx, cz, y0, y1, r0, r1, turns, n=200, phase=0.0):
    pts = []
    for i in range(n + 1):
        t = i / n
        a = phase + t * turns * 2 * math.pi
        r = r0 + (r1 - r0) * t
        pts.append((cx + r * math.cos(a), y0 + (y1 - y0) * t, cz + r * math.sin(a)))
    return pts


def hang(sch, p0, p1, sag, pick):
    """Guirlande / chaine pendante entre deux points (parabole)."""
    f = P(pick)
    d = dist(p0, p1)
    steps = max(2, int(d * 4))
    seen = set()
    n = 0
    for i in range(steps + 1):
        t = i / steps
        x = p0[0] + (p1[0] - p0[0]) * t
        y = p0[1] + (p1[1] - p0[1]) * t - sag * 4 * t * (1 - t)
        z = p0[2] + (p1[2] - p0[2]) * t
        q = (round(x), round(y), round(z))
        if q not in seen:
            seen.add(q)
            n += _put(sch, f, *q)
    return n


# ---------------------------------------------------------------------- surfaces
def triangle(sch, a, b, c, pick, thickness=1.0):
    """Triangle plein en 3D (membranes d'ailes, voiles, toits...), epaisseur en blocs."""
    f = P(pick)
    ab = [b[k] - a[k] for k in range(3)]
    ac = [c[k] - a[k] for k in range(3)]
    nrm = [ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0]]
    ln = math.sqrt(sum(v * v for v in nrm)) or 1.0
    nrm = [v / ln for v in nrm]
    lab, lac = math.sqrt(sum(v * v for v in ab)), math.sqrt(sum(v * v for v in ac))
    nu = max(2, int(lab * 2.5))
    nv = max(2, int(lac * 2.5))
    layers = [0.0] if thickness <= 1 else [k - (thickness - 1) / 2 for k in range(int(round(thickness)))]
    seen = set()
    n = 0
    for i in range(nu + 1):
        u = i / nu
        for j in range(nv + 1 - int(nv * u)):
            v = j / nv
            if u + v > 1.0001:
                continue
            for o in layers:
                q = (round(a[0] + ab[0] * u + ac[0] * v + nrm[0] * o),
                     round(a[1] + ab[1] * u + ac[1] * v + nrm[1] * o),
                     round(a[2] + ab[2] * u + ac[2] * v + nrm[2] * o))
                if q not in seen:
                    seen.add(q)
                    n += _put(sch, f, *q)
    return n


def quad(sch, a, b, c, d, pick, thickness=1.0):
    """Quadrilatere (a, b, c, d dans l'ordre du contour)."""
    return triangle(sch, a, b, c, pick, thickness) + triangle(sch, a, c, d, pick, thickness)


# ---------------------------------------------------------------------- transformations
def rotate_y(p, deg, center=(0, 0, 0)):
    a = math.radians(deg)
    x, y, z = p[0] - center[0], p[1], p[2] - center[2]
    return (center[0] + x * math.cos(a) - z * math.sin(a), y, center[2] + x * math.sin(a) + z * math.cos(a))


def rotate_x(p, deg, center=(0, 0, 0)):
    a = math.radians(deg)
    y, z = p[1] - center[1], p[2] - center[2]
    return (p[0], center[1] + y * math.cos(a) - z * math.sin(a), center[2] + y * math.sin(a) + z * math.cos(a))


def rotate_z(p, deg, center=(0, 0, 0)):
    a = math.radians(deg)
    x, y = p[0] - center[0], p[1] - center[1]
    return (center[0] + x * math.cos(a) - y * math.sin(a), center[1] + x * math.sin(a) + y * math.cos(a), p[2])


def mirror_x(p, cx=0):
    return (2 * cx - p[0], p[1], p[2])


# ---------------------------------------------------------------------- semis
def scatter(sch, x0, z0, x1, z1, count, seed, accept, place):
    """Place `count` objets : tire des (x, z) au hasard, accept(x, z) -> bool, place(x, z)."""
    rng = random.Random(seed)
    done = tries = 0
    while done < count and tries < count * 30:
        tries += 1
        x, z = rng.randint(min(x0, x1), max(x0, x1)), rng.randint(min(z0, z1), max(z0, z1))
        if accept(x, z):
            place(x, z)
            done += 1
    return done
