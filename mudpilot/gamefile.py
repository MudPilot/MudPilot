"""Read-only board game data from one shared, mapped file (RAM stage B3, 12-20).

With Settings → Moving → "Share the route map…" on (mapfile.enabled()), the parts of a board's game data that nothing
ever changes are written once to <data root>\\shared\\mapcache\\game-<digest of the data>-<code tag>.bin and every
MudPilot on this computer maps that file read-only: the pages are kept once for all of them. Each record is decoded
when it's read (marshal: exactly the values world.db gave, None / int / str kept apart) and not kept, so a process holds
only the file's small index.

What goes in:
- MME's textblocks (num → (action, link, called_from) tuples; ~1.4 MB per Paradigm process). Tuples of strings and
  ints can't be changed, so a fresh copy per read is the same to every reader.
- Each monster's attack_data (MME's attack slots, between-round spells, hit spells, item bonus; ~3-5 MB per Paradigm
  process): world.monsters[n]["attack_data"] becomes a read-only Record (a Mapping) that decodes the monster's blob
  when read (the last 64 kept). Every reader only .get()s / indexes / iterates it (monattack, roominfo, danger,
  bestcase, combatcalc, simulate, automation's hold check); a reader that wants to change it copies it first
  (dict(ad, mtype=0)), as with the shared copies since ram_startup. Game data that is changed or
kept by identity (spells' ManaCost, gear names, monster records, Game Data rules) stays a plain dict in each process.

Off → never used. Anything wrong (no folder, a bad / short / other-version file, keys that aren't ints) → None, and the
caller keeps its own dict as before."""
from __future__ import annotations

import hashlib
import json
import marshal
import mmap
import os
import struct
import sys
import threading
from bisect import bisect_left
from collections.abc import Mapping

FORMAT = 1
MAGIC = b"MPGAMF01"
# magic, format, count, content digest, code tag, body digest
_HEAD = struct.Struct("<8sII16s16s16s")
_lock = threading.Lock()
_open = {}                                       # path → Table (kept for the life of the process)
LAST_ERROR = [None]


def code_tag() -> bytes:
    """Another MudPilot version, format or Python (marshal's format) never reads this file: own name per version."""
    from . import mapfile
    return hashlib.md5(mapfile.code_tag() + f"|game{FORMAT}|{sys.version_info[:2]}".encode()).digest()


def _encode(rows, as_json=False):
    """rows: [(int key, value)] in the dict's order → (body bytes, count). Body: keys int64[n] in that order, sorted
    keys int64[n], their positions int32[n] (+pad), record offsets uint64[n+1], then the marshalled records."""
    from array import array
    keys = array("q")
    recs = []
    for k, v in rows:
        if type(k) is not int:
            raise ValueError("key isn't an int")
        keys.append(k)
        recs.append(v.encode("utf-8") if as_json else marshal.dumps(v))
    n = len(keys)
    order = sorted(range(n), key=keys.__getitem__)
    skeys = array("q", (keys[i] for i in order))
    if any(skeys[i] == skeys[i + 1] for i in range(n - 1)):
        raise ValueError("duplicate key")
    spos = array("i", order)
    if n % 2:
        spos.append(0)                           # (keep the offsets 8-byte aligned)
    offs = array("Q", [0])
    for r in recs:
        offs.append(offs[-1] + len(r))
    return keys.tobytes() + skeys.tobytes() + spos.tobytes() + offs.tobytes() + b"".join(recs), n


class Table(Mapping):
    """A read-only {int: record} on the mapped file: the dict's order, lookups by bisect, records decoded per read."""

    def __init__(self, path, digest: bytes, as_json=False):
        self.path, self.as_json = path, as_json
        with open(path, "rb") as f:
            mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        try:
            self._check(mm, digest)
        except BaseException:
            mm.close()
            raise
        self.mm = mm
        self._cache = {}
        self._clock = threading.Lock()

    def _check(self, mm, digest):
        if len(mm) < _HEAD.size:
            raise ValueError("short file")
        magic, fmt, n, dg, tag, body_dg = _HEAD.unpack_from(mm, 0)
        if magic != MAGIC or fmt != FORMAT or dg != digest or tag != code_tag():
            raise ValueError("another data / version")
        h = _HEAD.size + ((-_HEAD.size) & 7)
        if hashlib.blake2b(memoryview(mm)[h:], digest_size=16).digest() != body_dg:
            raise ValueError("checksum")
        p = h
        self.keys_ = memoryview(mm)[p:p + 8 * n].cast("q"); p += 8 * n
        self.skeys = memoryview(mm)[p:p + 8 * n].cast("q"); p += 8 * n
        ln = 4 * (n + (n % 2))
        self.spos = memoryview(mm)[p:p + 4 * n].cast("i"); p += ln
        self.offs = memoryview(mm)[p:p + 8 * (n + 1)].cast("Q"); p += 8 * (n + 1)
        if p > len(mm) or (n and p + self.offs[n] != len(mm)):
            raise ValueError("bad sizes")
        self.base, self.n = p, n

    def _pos(self, k):
        if type(k) is not int:
            hash(k)                              # (a dict's answer for unhashable keys: TypeError)
            try:
                if isinstance(k, (bool, float)) and k == int(k):
                    k = int(k)                   # (True / 3.0 find what a dict would find)
                else:
                    return None
            except (ValueError, OverflowError):  # (nan / inf)
                return None
        sk = self.skeys
        i = bisect_left(sk, k)
        if i < self.n and sk[i] == k:
            return self.spos[i]
        return None

    def _rec(self, i):
        o = self.offs
        b = self.mm[self.base + o[i]:self.base + o[i + 1]]
        return json.loads(b) if self.as_json else marshal.loads(b)

    def __getitem__(self, k):
        i = self._pos(k)
        if i is None:
            raise KeyError(k)
        return self._rec(i)

    def __contains__(self, k):
        return self._pos(k) is not None

    def __iter__(self):
        return iter(self.keys_.tolist())

    def __len__(self):
        return self.n

    def items(self):
        return _Items(self)

    def values(self):
        return _Values(self)

    def cached(self, k):
        """Record k decoded, from a small per-process cache (64): the same object for repeated reads close together."""
        c = self._cache
        d = c.get(k)
        if d is None:
            d = self[k]
            with self._clock:
                if len(c) >= 64:
                    try:
                        del c[next(iter(c))]
                    except (StopIteration, KeyError, RuntimeError):
                        c.clear()
                c[k] = d
        return d

    def __repr__(self):
        return f"<shared table {os.path.basename(self.path)}: {self.n} records>"


_NO, _ASK = object(), object()


class Record(Mapping):
    """One record of a Table as a read-only Mapping (a monster's attack_data): equal to, and with the repr of, the dict
    it was made from. Reads decode it from the file (Table.cached: the last 64 records kept per table)."""
    __slots__ = ("_t", "_k", "_fast")

    FAST = ("mme_avg", "mtype")                  # (read for every monster: danger, bestcase, Eco, boss checks — kept)

    def __init__(self, t, k, d=None):
        self._t, self._k = t, k
        # d: the decoded record at load, for the few top-level values read for every monster (no decode for those)
        self._fast = tuple(d[f] if f in d else _NO for f in self.FAST) if isinstance(d, dict) else None

    def _d(self):
        return self._t.cached(self._k)

    def _quick(self, k):
        f = self._fast
        if f is not None and type(k) is str:
            try:
                return f[self.FAST.index(k)]
            except ValueError:
                pass
        return _ASK

    def __getitem__(self, k):
        v = self._quick(k)
        if v is _ASK:
            return self._d()[k]
        if v is _NO:
            raise KeyError(k)
        return v

    def get(self, k, default=None):
        v = self._quick(k)
        if v is _ASK:
            return self._d().get(k, default)
        return default if v is _NO else v

    def __contains__(self, k):
        v = self._quick(k)
        return k in self._d() if v is _ASK else v is not _NO

    def __iter__(self):
        return iter(self._d())

    def __len__(self):
        return len(self._d())

    def __bool__(self):                          # (only non-empty dicts become Records: `ad or {}` without a decode)
        return True

    def keys(self):
        return self._d().keys()

    def items(self):
        return self._d().items()

    def values(self):
        return self._d().values()

    def __eq__(self, other):
        if isinstance(other, Record):
            other = other._d()
        return self._d() == other if isinstance(other, Mapping) else NotImplemented

    __hash__ = None

    def __repr__(self):
        return repr(self._d())

    def __reduce__(self):                        # (a copy / pickle is a plain dict, as before)
        return (dict, (dict(self._d()),))


class _Items:
    __slots__ = ("t",)

    def __init__(self, t):
        self.t = t

    def __len__(self):
        return self.t.n

    def __iter__(self):
        t = self.t
        ks = t.keys_.tolist()
        return ((ks[i], t._rec(i)) for i in range(t.n))


class _Values(_Items):
    __slots__ = ()

    def __iter__(self):
        t = self.t
        return (t._rec(i) for i in range(t.n))


def write(path, body: bytes, n: int, digest: bytes) -> None:
    """Temp name in the same folder, then os.replace (a reader never sees half a file)."""
    h = _HEAD.size + ((-_HEAD.size) & 7)
    head = _HEAD.pack(MAGIC, FORMAT, n, digest, code_tag(), hashlib.blake2b(body, digest_size=16).digest())
    head += b"\0" * (h - len(head))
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
            if not os.path.exists(path):         # (another MudPilot has it open — theirs holds the same data)
                raise
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def table(kind: str, rows, as_json=False):
    """A shared read-only Table holding rows [(int key, value)] in order, or None (setting off, or anything wrong:
    the caller keeps its own dict). as_json: the values are JSON texts, kept as they are and json.loads'ed per read
    (the very call the dicts came from before)."""
    from . import mapfile
    if not mapfile.enabled():
        return None
    try:
        body, n = _encode(rows, as_json)
        digest = hashlib.blake2b(kind.encode() + (b"\1" if as_json else b"\0") + body, digest_size=16).digest()
        path = os.path.join(mapfile.cache_dir(), f"game-{kind}-{digest.hex()}-{code_tag().hex()[:8]}.bin")
        with _lock:
            t = _open.get(path)
            if t is not None:
                return t
            try:
                t = Table(path, digest, as_json)
            except (OSError, ValueError, struct.error):
                write(path, body, n, digest)
                t = Table(path, digest, as_json)
            del body
            _open[path] = t
            _tidy(path)
            return t
    except Exception as ex:                      # (never stop a map loading: the old dict)
        LAST_ERROR[0] = repr(ex)
        return None


def _tidy(keep):
    """Game files of other MudPilot versions: removed after a day when nobody has them open; stray temp files after an
    hour. (Another world.db's file with this version's tag stays: another board may be using it.)"""
    import time
    d = os.path.dirname(keep)
    tag = code_tag().hex()[:8]
    try:
        names = os.listdir(d)
    except OSError:
        return
    for nm in names:
        p = os.path.join(d, nm)
        if p == keep or not nm.startswith("game-"):
            continue
        try:
            age = time.time() - os.path.getmtime(p)
            if (nm.endswith(".tmp") and age > 3600) or (nm.endswith(".bin") and f"-{tag}." not in nm and age > 86400):
                os.remove(p)
        except OSError:
            pass
