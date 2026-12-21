"""The route map as one read-only file per map data, shared by every MudPilot on this computer (RAM stage B1, 12-20).

Dan, 12-20: "make this thing use less ram" — seven characters each kept their own copy of the same map for the C route
search (croute.Graph). With Settings → Moving → "Share the route map…" on, the first MudPilot to load a world.db writes
its route arrays to <data root>\\shared\\mapcache\\map-<md5 of world.db>-<code tag>.bin (temp name, then os.replace), and
every MudPilot maps that file read-only: Windows / Linux / macOS keep its pages once for all of them.

Only the map as world.db gives it is in the file. Everything a character changes on top (learned exits, board fixes,
teleports, walls, failed steps, refused doors, avoid areas) stays its own: croute.MapGraph compares the character's
rooms to the file and plans the rooms that differ in Python, step for step as the C search would.

Off by default. Anything wrong with the file (missing, cut short, another version, a bad checksum, no way to map it) →
None, and croute builds its own copy as before. MUDPILOT_MAPFILE=1 / 0 switches it on / off (tests, measuring)."""
from __future__ import annotations

import ctypes
import hashlib
import mmap
import os
import struct
import sys
import threading
from bisect import bisect_left

FORMAT = 1
MAGIC = b"MPMAPF01"
# magic, format, n, n_real, m, md5 of world.db, code tag, body digest, section count
_HEAD = struct.Struct("<8sIIII16s16s16sI")
_SEC = struct.Struct("<8sQQ")                    # name, offset, length (bytes)
SECTIONS = ("rmap", "rnum", "off", "to", "plain", "chance", "real", "skey", "snode", "roff", "rfrom")
_TYPES = {"rmap": "i", "rnum": "i", "off": "i", "to": "i", "plain": "B", "chance": "B", "real": "B",
          "skey": "q", "snode": "i", "roff": "i", "rfrom": "i"}

ENABLED = False                                  # Settings → shared_map_file (configure()); env MUDPILOT_MAPFILE wins
CACHE_DIR = None                                 # None: <data root>\shared\mapcache
_lock = threading.Lock()
_open = {}                                       # path → MapFile (kept for the life of the process)
LAST_ERROR = [None]


def enabled() -> bool:
    v = os.environ.get("MUDPILOT_MAPFILE")
    if v in ("0", "1"):
        return v == "1"
    return bool(ENABLED)


def configure(settings) -> None:
    """Session start: the character's setting (takes effect for maps loaded from now on)."""
    global ENABLED
    ENABLED = bool(getattr(settings, "shared_map_file", False))


def cache_dir() -> str:
    if CACHE_DIR:
        return CACHE_DIR
    from . import config
    return os.path.join(config.SHARED_DIR, "mapcache")


def code_tag() -> bytes:
    """Files from another MudPilot version (map reading may differ) or format are never read: own name per version."""
    try:
        from . import __version__ as v
    except ImportError:
        v = "?"
    return hashlib.md5(f"{FORMAT}|{v}|{sys.byteorder}".encode()).digest()


def file_md5(path) -> bytes:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.digest()


def _plain(ex) -> int:
    return 1 if (ex.kind == "normal" and not ex.etype and not ex.actions and getattr(ex, "req", None) is None) else 0


def _skey(k) -> int:
    mp, rm = int(k[0]), int(k[1])
    if not (-(1 << 31) <= mp < (1 << 31) and 0 <= rm < (1 << 32)):
        raise ValueError("room key out of range")
    return (mp << 32) | rm


def arrays_from_world(w):
    """The route arrays exactly as croute.Graph builds them from this map (rooms in the map's order, then the rooms
    exits lead to that the map doesn't have), plus a sorted key index and the reverse exits (to node → from node)."""
    from array import array
    rooms = w.rooms
    idx, keys = {}, []
    for k in rooms:
        if not (isinstance(k, tuple) and len(k) == 2 and type(k[0]) is int and type(k[1]) is int):
            raise ValueError(f"room key {k!r} isn't (map, number)")
        idx[k] = len(keys)
        keys.append(k)
    n_real = len(keys)
    off, to_key, plain, chance = array("i", [0]), [], array("B"), array("B")
    for r in rooms.values():
        for ex in r.exits.values():
            to_key.append(ex.to)
            plain.append(_plain(ex))
            chance.append(1 if getattr(ex, "chance", False) else 0)
        off.append(len(to_key))
    for k in to_key:
        if k not in idx:
            if not (isinstance(k, tuple) and len(k) == 2 and type(k[0]) is int and type(k[1]) is int):
                raise ValueError(f"exit to {k!r} isn't (map, number)")
            idx[k] = len(keys)
            keys.append(k)
            off.append(off[-1])
    n, m = len(keys), len(to_key)
    to = array("i", (idx[k] for k in to_key))
    rmap = array("i", (k[0] for k in keys))
    rnum = array("i", (k[1] for k in keys))
    real = array("B", [1] * n_real + [0] * (n - n_real))
    order = sorted(range(n), key=lambda i: _skey(keys[i]))
    skey = array("q", (_skey(keys[i]) for i in order))
    for a, b in zip(skey, skey[1:]):
        if a == b:
            raise ValueError("two rooms with one key")
    snode = array("i", order)
    # reverse exits: for each node, the nodes that have a map exit into it (with repeats), in exit order
    cnt = [0] * (n + 1)
    for t in to:
        cnt[t + 1] += 1
    for i in range(n):
        cnt[i + 1] += cnt[i]
    roff = array("i", cnt)
    fill = list(cnt[:n])
    rfrom = array("i", bytes(4 * m))
    for i in range(n_real):
        for e in range(off[i], off[i + 1]):
            t = to[e]
            rfrom[fill[t]] = i
            fill[t] += 1
    return {"n": n, "n_real": n_real, "m": m, "rmap": rmap, "rnum": rnum, "off": off, "to": to, "plain": plain,
            "chance": chance, "real": real, "skey": skey, "snode": snode, "roff": roff, "rfrom": rfrom}


def write(path, arrs, md5: bytes, tag: bytes | None = None) -> None:
    """Write a map file: temp name in the same folder, then os.replace (a reader never sees half a file)."""
    tag = tag or code_tag()
    bodies, secs = [], []
    pos = _HEAD.size + _SEC.size * len(SECTIONS)
    pos = (pos + 7) & ~7
    start = pos
    for name in SECTIONS:
        b = arrs[name].tobytes()
        secs.append((name.encode().ljust(8, b"\0"), pos, len(b)))
        pad = (-len(b)) & 7
        bodies.append(b + b"\0" * pad)
        pos += len(b) + pad
    body = b"".join(bodies)
    digest = hashlib.blake2b(body, digest_size=16).digest()
    head = _HEAD.pack(MAGIC, FORMAT, arrs["n"], arrs["n_real"], arrs["m"], md5, tag, digest, len(SECTIONS))
    head += b"".join(_SEC.pack(*s) for s in secs)
    head += b"\0" * (start - len(head))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(head)
            f.write(body)
            f.flush()
            os.fsync(f.fileno())
        try:
            os.replace(tmp, path)
        except OSError:
            if not os.path.exists(path):         # (another MudPilot has it open — theirs is the same map)
                raise
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


class _PyBuffer(ctypes.Structure):
    _fields_ = [("buf", ctypes.c_void_p), ("obj", ctypes.c_void_p), ("len", ctypes.c_ssize_t),
                ("itemsize", ctypes.c_ssize_t), ("readonly", ctypes.c_int), ("ndim", ctypes.c_int),
                ("format", ctypes.c_char_p), ("shape", ctypes.c_void_p), ("strides", ctypes.c_void_p),
                ("suboffsets", ctypes.c_void_p), ("internal", ctypes.c_void_p)]


def _address(mm):
    """The address of a read-only mapping (ctypes' from_buffer wants a writable one). The buffer stays exported for the
    life of the process, so the mapping can't be closed under the C search."""
    get = ctypes.pythonapi.PyObject_GetBuffer
    get.argtypes = [ctypes.py_object, ctypes.POINTER(_PyBuffer), ctypes.c_int]
    get.restype = ctypes.c_int
    pb = _PyBuffer()
    if get(mm, ctypes.byref(pb), 0) != 0 or not pb.buf:
        raise OSError("no buffer")
    return pb.buf, pb


class MapFile:
    """One mapped map file: ctypes arrays straight on the shared pages (for C), memoryviews (for Python)."""

    def __init__(self, path, md5: bytes):
        self.path = path
        with open(path, "rb") as f:
            mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            self._load(mm, md5)
        except BaseException:
            mm.close()
            raise
        self._pin = None
        try:
            addr, self._pin = _address(mm)
            self.how = "read-only"
        except (OSError, AttributeError, ValueError, TypeError):
            # (no ctypes.pythonapi — a compiled build that doesn't export it): a copy-on-write view. Its pages are
            # still the file's, shared, until written — and nothing writes them
            mm.close()
            with open(path, "rb") as f:
                mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_COPY)
            try:
                self._load(mm, md5)
                self._pin = ctypes.c_char.from_buffer(mm)
                addr = ctypes.addressof(self._pin)
            except BaseException:
                mm.close()
                raise
            self.how = "copy-on-write"
        self.mm = mm
        C = {"i": ctypes.c_int32, "B": ctypes.c_uint8, "q": ctypes.c_int64}
        for name, (o, ln) in self._secs.items():
            t = C[_TYPES[name]]
            cnt = ln // ctypes.sizeof(t)
            setattr(self, "c_" + name, (t * max(1, cnt)).from_address(addr + o) if cnt else (t * 1)())
            setattr(self, name, memoryview(mm)[o:o + ln].cast(_TYPES[name]))

    def _load(self, mm, md5):
        if len(mm) < _HEAD.size:
            raise ValueError("short file")
        magic, fmt, n, n_real, m, md5_, tag, digest, ns = _HEAD.unpack_from(mm, 0)
        if magic != MAGIC or fmt != FORMAT or md5_ != md5 or tag != code_tag() or ns != len(SECTIONS):
            raise ValueError("another map / version")
        secs, end = {}, 0
        for j in range(ns):
            name, o, ln = _SEC.unpack_from(mm, _HEAD.size + j * _SEC.size)
            name = name.rstrip(b"\0").decode()
            if name != SECTIONS[j] or o % 8 or o + ln > len(mm):
                raise ValueError("bad section table")
            secs[name] = (o, ln)
            end = o + ln + ((-ln) & 7)
        first = secs[SECTIONS[0]][0]
        if end != len(mm) or hashlib.blake2b(memoryview(mm)[first:end], digest_size=16).digest() != digest:
            raise ValueError("checksum")
        want = {"rmap": n, "rnum": n, "off": n + 1, "to": m, "plain": m, "chance": m, "real": n, "skey": n,
                "snode": n, "roff": n + 1, "rfrom": m}
        for name, cnt in want.items():
            if secs[name][1] != cnt * struct.calcsize(_TYPES[name]):
                raise ValueError("bad section size")
        self.n, self.n_real, self.m, self._secs = n, n_real, m, secs

    def node(self, k):
        """The node of room key k, or None (a dict lookup's answers: unhashable keys raise TypeError)."""
        hash(k)
        if type(k) is not tuple or len(k) != 2 or not isinstance(k[0], int) or not isinstance(k[1], int):
            return None                          # (room keys are (map, number) ints; the file has no others)
        if not (-(1 << 31) <= k[0] < (1 << 31) and 0 <= k[1] < (1 << 32)):
            return None
        s = (k[0] << 32) | k[1]
        sk = self.skey
        lo = bisect_left(sk, s)
        if lo < len(sk) and sk[lo] == s:
            return self.snode[lo]
        return None


def for_world(w):
    """The shared map file for this WorldDB's world.db (built from w if there's none yet), or None."""
    if not enabled():
        return None
    path0 = getattr(w, "path", None)
    if not path0 or not os.path.isfile(path0) or not w.rooms:
        return None
    try:
        md5 = file_md5(path0)
        path = os.path.join(cache_dir(), f"map-{md5.hex()}-{code_tag().hex()[:8]}.bin")
        with _lock:
            mf = _open.get(path)
            if mf is not None:
                return mf
            try:
                mf = MapFile(path, md5)
            except (OSError, ValueError, struct.error):
                write(path, arrays_from_world(w), md5)
                mf = MapFile(path, md5)
            _open[path] = mf
            _tidy(path)
            return mf
    except Exception as ex:                      # (never stop a map loading: no shared file, the old way)
        LAST_ERROR[0] = repr(ex)
        return None


def _tidy(keep):
    """Map files of older versions / older world.db: removed when nobody has them open (Windows says no otherwise)."""
    import time
    d = os.path.dirname(keep)
    tag = code_tag().hex()[:8]
    try:
        names = os.listdir(d)
    except OSError:
        return
    for nm in names:
        p = os.path.join(d, nm)
        if p == keep or not nm.startswith("map-"):
            continue
        try:
            age = time.time() - os.path.getmtime(p)
            if (nm.endswith(".tmp") and age > 3600) or (nm.endswith(".bin") and f"-{tag}." not in nm and age > 86400):
                os.remove(p)                     # (a half-written file / another MudPilot version's file)
        except OSError:
            pass
