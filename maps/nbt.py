"""
Lecture / ecriture NBT minimale (big-endian, format Java), sans dependance externe.

Representation : chaque valeur est un couple (type, charge) :
  - TAG_Compound (10) : dict  nom -> (type, charge)
  - TAG_List     (9)  : (type_des_elements, [charges...])
  - tableaux 7/11/12  : bytes / list[int] / list[int]
  - autres            : int, float ou str

Les fonctions utilitaires `c()`, `lst()`, etc. construisent ces couples.
"""
import gzip
import io
import struct

END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTE_ARRAY, STRING, LIST, COMPOUND, INT_ARRAY, LONG_ARRAY = range(13)

_SIMPLE = {BYTE: ">b", SHORT: ">h", INT: ">i", LONG: ">q", FLOAT: ">f", DOUBLE: ">d"}


# ------------------------------------------------------------------ lecture
def _read_payload(f, t):
    if t in _SIMPLE:
        fmt = _SIMPLE[t]
        return struct.unpack(fmt, f.read(struct.calcsize(fmt)))[0]
    if t == BYTE_ARRAY:
        (n,) = struct.unpack(">i", f.read(4))
        return f.read(n)
    if t == STRING:
        (n,) = struct.unpack(">H", f.read(2))
        return f.read(n).decode("utf-8", "surrogatepass")
    if t == LIST:
        et, n = struct.unpack(">bi", f.read(5))
        return (et, [_read_payload(f, et) for _ in range(n)])
    if t == COMPOUND:
        d = {}
        while True:
            tt = f.read(1)[0]
            if tt == END:
                return d
            (n,) = struct.unpack(">H", f.read(2))
            name = f.read(n).decode("utf-8", "surrogatepass")
            d[name] = (tt, _read_payload(f, tt))
    if t == INT_ARRAY:
        (n,) = struct.unpack(">i", f.read(4))
        return list(struct.unpack(f">{n}i", f.read(4 * n)))
    if t == LONG_ARRAY:
        (n,) = struct.unpack(">i", f.read(4))
        return list(struct.unpack(f">{n}q", f.read(8 * n)))
    raise ValueError(f"type NBT inconnu : {t}")


def read(data: bytes):
    """Lit un NBT non compresse. Renvoie (nom_racine, compound)."""
    f = io.BytesIO(data)
    t = f.read(1)[0]
    if t != COMPOUND:
        raise ValueError("la racine NBT n'est pas un compound")
    (n,) = struct.unpack(">H", f.read(2))
    name = f.read(n).decode("utf-8")
    return name, _read_payload(f, COMPOUND)


def read_file(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return read(raw)


# ------------------------------------------------------------------ ecriture
def _write_str(f, s):
    b = s.encode("utf-8", "surrogatepass")
    f.write(struct.pack(">H", len(b)))
    f.write(b)


def _write_payload(f, t, v):
    if t in _SIMPLE:
        f.write(struct.pack(_SIMPLE[t], v))
    elif t == BYTE_ARRAY:
        f.write(struct.pack(">i", len(v)))
        f.write(bytes(v))
    elif t == STRING:
        _write_str(f, v)
    elif t == LIST:
        et, items = v
        if not items:
            et = END
        f.write(struct.pack(">bi", et, len(items)))
        for it in items:
            _write_payload(f, et, it)
    elif t == COMPOUND:
        for name, (tt, vv) in v.items():
            f.write(bytes([tt]))
            _write_str(f, name)
            _write_payload(f, tt, vv)
        f.write(b"\x00")
    elif t == INT_ARRAY:
        f.write(struct.pack(f">i{len(v)}i", len(v), *v))
    elif t == LONG_ARRAY:
        f.write(struct.pack(f">i{len(v)}q", len(v), *v))
    else:
        raise ValueError(f"type NBT inconnu : {t}")


def write(compound: dict, name: str = "") -> bytes:
    f = io.BytesIO()
    f.write(bytes([COMPOUND]))
    _write_str(f, name)
    _write_payload(f, COMPOUND, compound)
    return f.getvalue()


# ------------------------------------------------------------------ raccourcis
def byte(v): return (BYTE, v)
def short(v): return (SHORT, v)
def int_(v): return (INT, v)
def long(v): return (LONG, v)
def double(v): return (DOUBLE, v)
def string(v): return (STRING, v)
def compound(d=None): return (COMPOUND, d or {})
def int_array(v): return (INT_ARRAY, list(v))
def long_array(v): return (LONG_ARRAY, list(v))
def lst(elem_type, items): return (LIST, (elem_type, list(items)))
