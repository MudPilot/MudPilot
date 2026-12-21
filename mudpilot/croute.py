"""The route search in C (native/route_core.c), with WorldDB._route's own Python search as the fallback and referee.

12-18, Dan: "route planning in C for the long term" — players run MudPilot on VMs and cheap mini PCs. The search loop
(the heap, the best-so-far table, the plain-exit checks) runs in C; every game rule stays in Python and is asked only
for the exits and rooms the search reaches: can_use for anything that isn't a plain exit, exit costs, danger, rooms
with spells, item teleports and random drops. Same costs in the same order, same tie-break → the same route.

search() returns NOT_HANDLED whenever it can't stand in for the Python search exactly (no library for this computer,
a search that doesn't walk 'normal' exits, anything unexpected) — the caller then runs the Python search as before.
MUDPILOT_NO_CROUTE=1 switches it off; MUDPILOT_CROUTE_CHECK=1 runs both and logs any difference (the tests do)."""
from __future__ import annotations

import ctypes
import os
from array import array
from bisect import bisect_right
import sys
import threading
import time as _time
from itertools import compress

NOT_HANDLED = object()
_lib = None
_lib_tried = False
_lock = threading.Lock()
STATS = {"c": 0, "py": 0, "mismatch": 0}

CAN_USE = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_int32)
COST = ctypes.CFUNCTYPE(ctypes.c_double, ctypes.c_int32, ctypes.c_int32)
ROOM = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_int32)
RS = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_int32)
HURT = ctypes.CFUNCTYPE(ctypes.c_double, ctypes.c_int32)
EXTRA = ctypes.CFUNCTYPE(ctypes.c_int32, ctypes.c_int32, ctypes.c_double)
EXT_CAP = 8192


def _lib_name():
    if sys.platform == "win32":
        return "route_core.dll"
    if sys.platform == "darwin":
        return "route_core.dylib"
    return "route_core.so"


def _candidates():
    here = os.path.dirname(os.path.abspath(__file__))
    yield os.path.join(here, "native", _lib_name())
    exe_dir = os.path.dirname(os.path.abspath(sys.executable))      # (the compiled build: next to MudPilot.exe)
    yield os.path.join(exe_dir, "mudpilot", "native", _lib_name())
    yield os.path.join(exe_dir, _lib_name())


def lib():
    """The loaded library, or None (not built for this computer / switched off)."""
    global _lib, _lib_tried
    if _lib_tried:
        return _lib
    with _lock:
        if _lib_tried:
            return _lib
        _lib_tried = True
        if os.environ.get("MUDPILOT_NO_CROUTE") == "1":
            return None
        for p in _candidates():
            if not os.path.isfile(p):
                continue
            try:
                L = ctypes.CDLL(p)
                if L.rc_version() != 3:
                    continue
                P8, P32, PD = ctypes.POINTER(ctypes.c_uint8), ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_double)
                L.rc_search.restype = ctypes.c_int32
                L.rc_search.argtypes = [ctypes.c_int32, P32, P32, P32, P32, P8, P8, P8,
                                        ctypes.c_int32, P8, P8, P8, P8, P8, P8, ctypes.c_int32, ctypes.c_int32,
                                        CAN_USE, COST, ROOM, RS, HURT, EXTRA, P32, PD, P32,
                                        P32, ctypes.c_int32, P32, P8, P8,
                                        ctypes.POINTER(ctypes.c_int8), PD, P8]
                _lib = L
                break
            except (OSError, AttributeError):
                continue
        return _lib


class Graph:
    """The map as arrays for C, built once per map (and again whenever a room's exits are swapped for new ones —
    learned exits, teleports: every such change in worlddb gives the room a new exits dict)."""

    def __init__(self, w):
        from .worlddb import EXITS_GEN
        self.gen = EXITS_GEN[0]
        rooms = w.rooms
        rlist = list(rooms.values())
        idx, keys = {}, []
        for r in rlist:
            idx[r.key] = len(keys)
            keys.append(r.key)
        self.n_real = len(keys)
        exits, off, to_key = [], [0], []
        for r in rlist:
            for ex in r.exits.values():
                exits.append(ex)
                to_key.append(ex.to)
            off.append(len(exits))
        for k in to_key:                             # rooms exits lead to that the map doesn't have: nodes with no exits
            if k not in idx:
                idx[k] = len(keys)
                keys.append(k)
                off.append(off[-1])
        self.idx, self.keys, self.exits = idx, keys, exits
        n, m = len(keys), len(exits)
        self.n, self.m = n, m
        I32 = ctypes.c_int32
        self.rmap = (I32 * n)(*[int(k[0]) for k in keys])
        self.rnum = (I32 * n)(*[int(k[1]) for k in keys])
        self.off = (I32 * (n + 1))(*off)
        self.to = (I32 * max(1, m))(*[idx[k] for k in to_key])
        self.plain = (ctypes.c_uint8 * max(1, m))(*[1 if (ex.kind == "normal" and not ex.etype and not ex.actions and
                                                         getattr(ex, "req", None) is None) else 0 for ex in exits])
        self.chance = (ctypes.c_uint8 * max(1, m))(*[1 if getattr(ex, "chance", False) else 0 for ex in exits])
        self.real = (ctypes.c_uint8 * n)(*([1] * self.n_real + [0] * (n - self.n_real)))
        # (12-20, memory: a {id(exit): index} dict and a [(index, dir)] list per room were ~34 MB of the Paradigm map —
        #  more than the exits themselves. Sorted id array + bisect for the few shut / refused doors; a room's exits
        #  are exits[off[i]:off[i + 1]])
        order = sorted(range(m), key=lambda e: id(exits[e]))
        self._ids = array("Q", [id(exits[e]) for e in order])
        self._ids_at = array("i", order)

    def exit_index(self, ex_id):
        """The graph's index of the exit with this id(), or None."""
        ids = self._ids
        try:
            j = bisect_right(ids, ex_id) - 1         # (the last of equal ids: what the old dict kept)
        except TypeError:
            return None
        if j >= 0 and ids[j] == ex_id:
            return self._ids_at[j]
        return None

    def room_exits(self, i):
        """[(exit index, dir)] of node i (a real room)."""
        exits = self.exits
        return [(e, exits[e].dir) for e in range(self.off[i], self.off[i + 1])]

    def flags(self, *dicts):
        """uint8 per node: 1 for rooms that are keys of any of these dicts. Kept while the dicts are the same objects
        at the same sizes (room_spells, item_casts and scatter are only ever replaced or added to)."""
        sig = tuple((id(d), len(d)) if d else None for d in dicts)
        c = self.__dict__.setdefault("_flags", {})
        hit = c.get(sig)
        if hit is not None and all(a is b for a, b in zip(hit[1], dicts)):
            return hit[0]
        a = (ctypes.c_uint8 * self.n)()
        for d in dicts:
            for k in (d or ()):
                i = self.idx.get(k)
                if i is not None:
                    a[i] = 1
        if len(c) > 16:
            c.clear()
        c[sig] = (a, dicts)
        return a

    def current(self, w) -> bool:
        from .worlddb import EXITS_GEN
        return self.gen == EXITS_GEN[0] and len(w.rooms) == self.n_real

    sup = ()                                         # (MapGraph: the shared file's exits this map doesn't have now)
    patched = None

    def extra_flags(self, casts, scatter):
        return self.flags(casts, scatter)


class _Nodes:
    """MapGraph.idx: room key → node, looked up in the shared file (no 57k-entry dict per MudPilot)."""
    __slots__ = ("node",)

    def __init__(self, mf):
        self.node = mf.node

    def get(self, k, default=None):
        i = self.node(k)
        return default if i is None else i

    def __contains__(self, k):
        return self.node(k) is not None

    def __getitem__(self, k):
        i = self.node(k)
        if i is None:
            raise KeyError(k)
        return i


class MapGraph(Graph):
    """RAM stage B1 (12-20): the map's arrays come from the shared map file (mapfile.py), mapped read-only — one copy
    for every MudPilot on the same map data. This MudPilot's own changes (learned exits, board fixes, teleports, an
    exit changed in place…) are rooms whose exits aren't the file's any more: C skips the file's exits there and asks
    for the room's real ones through its extra-exits callback, where search() works them out as the C loop would."""

    def __init__(self, w, mf):
        from .worlddb import EXITS_GEN
        self.gen = EXITS_GEN[0]
        self.mf = mf
        n, m, n_real = mf.n, mf.m, mf.n_real
        rooms = w.rooms
        if len(rooms) != n_real:
            raise ValueError("rooms aren't the file's")
        rmap, rnum, off, to, plain, chance = mf.rmap, mf.rnum, mf.off, mf.to, mf.plain, mf.chance
        node = mf.node
        exits = [None] * m
        keys = [None] * n
        patched = {}
        sup = array("i")
        i = 0
        for k, r in rooms.items():
            if i < n_real and rmap[i] == k[0] and rnum[i] == k[1]:
                j = i
            else:
                j = node(k)
                if j is None or j >= n_real or keys[j] is not None:
                    raise ValueError("a room the file doesn't have")
            i += 1
            keys[j] = k
            a, b = off[j], off[j + 1]
            rx = r.exits
            same = len(rx) == b - a
            if same:
                e = a
                for ex in rx.values():
                    t = to[e]
                    tk = ex.to
                    pl = 1 if (ex.kind == "normal" and not ex.etype and not ex.actions and
                               getattr(ex, "req", None) is None) else 0
                    if tk[0] != rmap[t] or tk[1] != rnum[t] or plain[e] != pl or \
                            chance[e] != (1 if getattr(ex, "chance", False) else 0):
                        same = False
                        break
                    exits[e] = ex
                    e += 1
            if not same:
                for e in range(a, b):
                    exits[e] = None
                    sup.append(e)
                patched[j] = list(rx.values())
        for j in range(n_real, n):
            keys[j] = (rmap[j], rnum[j])
        self.n, self.m, self.n_real = n, m, n_real
        self.idx, self.keys, self.exits = _Nodes(mf), keys, exits
        self.rmap, self.rnum, self.off, self.to = mf.c_rmap, mf.c_rnum, mf.c_off, mf.c_to
        self.plain, self.chance, self.real = mf.c_plain, mf.c_chance, mf.c_real
        self.patched, self.sup = patched, sup
        self._pkeys = {keys[j]: 1 for j in patched}
        self._id_at = {}

    def extra_flags(self, casts, scatter):
        return self.flags(casts, scatter, self._pkeys)

    def exit_index(self, ex_id):
        """The node index of the exit with this id(), or None — found by a walk over the exits, once per id."""
        c = self._id_at
        if ex_id in c:
            return c[ex_id]
        self.prepare_ids((ex_id,))
        return c.get(ex_id)

    def prepare_ids(self, ids):
        c = self._id_at
        need = {i for i in ids if i not in c and isinstance(i, int)}
        if not need:
            return
        for i in need:
            c[i] = None
        for e, ex in enumerate(self.exits):
            if ex is not None and id(ex) in need:
                c[id(ex)] = e                        # (the last of equal ids: what the old dict kept)

    def room_exits(self, i):
        if i in self.patched:
            return []                                # (its file exits are skipped; search() checks its real ones)
        return Graph.room_exits(self, i)


MAP_ERROR = [None]


def graph(w):
    g = w.__dict__.get("_croute_graph")
    if g is None or not g.current(w):
        g = None
        mf = w.__dict__.get("_mapfile")
        if mf is not None:
            try:
                g = MapGraph(w, mf)
            except Exception as ex:                  # (anything the file can't stand in for: this MudPilot's own copy)
                MAP_ERROR[0] = repr(ex)
                g = None
        if g is None:
            g = Graph(w)
        w.__dict__["_croute_graph"] = g
    return g


def _unasked(n):
    a = (ctypes.c_int8 * n)()
    ctypes.memset(a, 0xFF, n)                        # (-1 everywhere: not asked yet)
    return a


def search(w, start, goals, passable, max_nodes, avoid, level, have, failed, fk, ok, use_scatter):
    """WorldDB._route's search, from just after its set-up (ok = this search's _use_fn) to its return value.
    NOT_HANDLED: run the Python search instead."""
    L = lib()
    if L is None or "normal" not in passable or not getattr(ok, "plain_rules", False):
        return NOT_HANDLED                           # (an exit rule of someone else's: C only knows _use_fn's own)
    try:
        g = graph(w)
    except Exception:
        return NOT_HANDLED
    n, m, idx, exits = g.n, g.m, g.idx, g.exits
    if start not in idx:
        return NOT_HANDLED                           # (start somewhere the map has never heard of: the Python way)
    U8 = ctypes.c_uint8
    goal = (U8 * n)()
    for k in goals:
        i = idx.get(k)
        if i is not None:
            goal[i] = 1
    av = (U8 * n)()
    for k in (avoid or ()):
        i = idx.get(k)
        if i is not None:
            av[i] = 1
    rs_ = w.__dict__.get("room_spells") or {}
    have_ = have
    casts = (w.item_casts or {}) if have_ else None
    scatter = (w.scatter or {}) if use_scatter else None
    rs = g.flags(rs_)
    extra = g.extra_flags(casts, scatter)
    # plain exits _use_fn refuses for the exit itself: a shut door, a door that just refused us
    pb = (U8 * max(1, m))()
    for e in g.sup:                                  # (MapGraph: the file's exits of a room whose exits changed)
        pb[e] = 1
    patched = g.patched
    shut = w.shut_doors or ()
    rd = w.refused_doors
    gate_any = bool((w.char or {}).get("gate_any"))
    if patched is not None:
        g.prepare_ids(list(shut) + (list(rd) if rd and not gate_any else []))
    for ex_id in shut:
        e = g.exit_index(ex_id)
        if e is not None:
            pb[e] = 1
    now = None
    if rd and not gate_any:
        now = _time.time()
        for ex_id, until in list(rd.items()):
            e = g.exit_index(ex_id)
            if e is not None and until > now:
                pb[e] = 1
    fl = (U8 * max(1, m))()
    for item in (failed or ()):
        try:
            room, d = item
        except (TypeError, ValueError):
            continue
        i = idx.get(room)
        if i is None or i >= g.n_real:
            continue
        for e, dd in g.room_exits(i):
            if dd == d:
                fl[e] = 1
    danger_fn = w.danger_fn if w._no_danger else None
    hc = w.__dict__.get("_hc")
    dz = hc.setdefault("_dz", {}) if hc is not None else {}
    # room-spell answers and hurt costs: Python keeps them in _hc for one route() call — C keeps them as long
    if hc is not None:
        keep = hc.get("_croute")
        if keep is None or keep[0] is not g:
            keep = hc["_croute"] = (g, _unasked(n), (ctypes.c_double * n)(), (U8 * n)())
        _g, rsx_a, hc_a, hcs_a = keep
        rsx_d = hc.setdefault("_rsx", {})
    else:
        rsx_a, hc_a, hcs_a = _unasked(n), (ctypes.c_double * n)(), (U8 * n)()
        rsx_d = None
    keys = g.keys
    exit_cost, hurt_cost = w._exit_cost, w.hurt_cost
    ext_to = (ctypes.c_int32 * EXT_CAP)()
    ext_cost = (ctypes.c_double * EXT_CAP)()
    ext_ref = (ctypes.c_int32 * EXT_CAP)()
    extras_list = []
    err = []

    def guard(fn, bad):
        def run(*a):
            try:
                return fn(*a)
            except BaseException as ex:              # (never let an error cross into C: note it, give up after)
                err.append(ex)
                return bad
        return run

    def c_can_use(e):
        ex = exits[e]
        return 1 if (ex is not None and ok(ex)) else 0

    def c_cost(e, cur):
        return float(exit_cost(exits[e], keys[cur], have_))

    def c_danger(i):
        to = keys[i]
        v = dz.get(to)
        if v is None:
            v = dz[to] = bool(danger_fn(to))
        return 1 if v else 0

    def c_rs(e):
        return c_rs_ex(exits[e])

    def c_rs_ex(ex):
        okv = ok(ex)
        if rsx_d is None:
            return 0 if okv else 2                   # (no _hc: this search's own answer for the room — goals fixed)
        m_ = rsx_d.get(ex.to)
        if m_ is None:
            raise RuntimeError("room-spell answer missing")    # (→ the Python search)
        return (1 if m_[0] else 0) | (2 if m_[1] else 0) | (4 if m_[2] else 0)

    def c_hurt(i):
        return float(hurt_cost(keys[i], have_))

    party_carry = w._party_carry
    hv = set(have_) if have_ else set()

    shut_ids = set(shut) if patched else ()
    real_a = g.real

    def blocked(ex):
        x = id(ex)
        if x in shut_ids:
            return True
        return now is not None and rd.get(x, 0) > now

    def c_patched(i, cur, cost, out):
        """A room whose exits aren't the shared file's: its real exits, as the C loop takes a room's exits (C has
        skipped the file's ones). The same checks in the same order; costs never under 1, so C's 'already reached
        for one step more' skip changes nothing here."""
        for ex in patched[i]:
            t = idx.get(ex.to)
            if not (ex.kind == "normal" and not ex.etype and not ex.actions and getattr(ex, "req", None) is None):
                u = 2 if ok(ex) else 0
                if u and t is None:
                    raise RuntimeError("exit outside the shared map")
            elif t is None or not real_a[t]:
                u = 0
            else:
                u = 1
                in_goal = goal[t]
                if av[t] and not in_goal:
                    u = 0
                elif danger_fn is not None and not in_goal and c_danger(t):
                    u = 0
                if u and blocked(ex):
                    u = 0
                if u and rs[t]:
                    if rsx_a[t] < 0:
                        rsx_a[t] = c_rs_ex(ex)
                    v = rsx_a[t]
                    if ((v & 1) and not in_goal) or (v & 2) or (v & 4):
                        u = 0
            if not u:
                continue
            if failed and (cur, ex.dir) in failed:
                continue
            if u == 1 and not getattr(ex, "chance", False):
                c2 = cost + 1
            else:
                c2 = cost + float(exit_cost(ex, cur, have_))
            if rs[t]:
                if not hcs_a[t]:
                    hc_a[t] = float(hurt_cost(keys[t], have_))
                    hcs_a[t] = 1
                c2 += hc_a[t]
            out.append((ex, c2))

    def c_extra(i, cost):
        cur = keys[i]
        k = 0
        out = []
        if patched and i in patched:
            c_patched(i, cur, cost, out)
        for ex, items in (casts.get(cur, ()) if casts is not None else ()):
            # (WorldDB._route's item-teleport loop, as it is)
            if party_carry and not (items & set((w.char or {}).get("party_have") or ())):
                continue
            if not (items & hv) or (avoid and ex.to in avoid and ex.to not in goals) or \
                    (failed and (cur, ex.dir) in failed):
                continue
            out.append((ex, cost + w.exit_cost(ex)))
        for ex, gate in (scatter.get(cur, ()) if scatter is not None else ()):
            if (avoid and ex.to in avoid and ex.to not in goals) or (failed and (cur, ex.dir) in failed) \
                    or not w.scatter_ok(gate):
                continue
            out.append((ex, cost + w.SCATTER_COST))
        for ex, c2 in out:
            t = idx.get(ex.to)
            if t is None or k >= EXT_CAP:
                err.append(RuntimeError("extra exit outside the graph"))
                return 0
            ext_to[k], ext_cost[k] = t, float(c2)
            ext_ref[k] = len(extras_list)
            extras_list.append(ex)
            k += 1
        return k

    cbs = (CAN_USE(guard(c_can_use, 0)), COST(guard(c_cost, 0.0)), ROOM(guard(c_danger, 1)), RS(guard(c_rs, 0)),
           HURT(guard(c_hurt, 0.0)), EXTRA(guard(c_extra, 0)))
    path = (ctypes.c_int32 * n)()
    plen = ctypes.c_int32(0)
    reached = (U8 * n)()
    touched = (U8 * n)()
    rc = L.rc_search(n, g.rmap, g.rnum, g.off, g.to, g.plain, g.chance, g.real,
                     idx[start], goal, av, rs, extra, pb, fl, 1 if danger_fn is not None else 0, int(max_nodes),
                     *cbs, ext_to, ext_cost, ext_ref, path, n, ctypes.byref(plen), reached, touched,
                     rsx_a, hc_a, hcs_a)
    if err or rc < 0:
        return NOT_HANDLED
    if rc == 1:
        steps = [exits[e] if e >= 0 else extras_list[-e - 1] for e in path[:plen.value]]
        return ("found", steps)
    if rc == 0:
        rb = bytes(reached)
        best = set(compress(keys, rb))
        if patched:
            tch = _touched(g, rb, bytearray(touched))
        else:
            tch = set(compress(keys, bytes(touched)))
        for d_ in (w.item_casts or {}, getattr(w, "scatter", None) or {}):   # (_fail_note's teleports / drops)
            for cur, pairs in d_.items():
                if cur in best:
                    tch.update(ex.to for ex, _x in pairs)
        return ("exhausted", best, tch)
    return ("cutoff", None)


def _touched(g, rb, tb):
    """C marked the file's exits of every room it reached; for a MapGraph room whose exits changed, the rooms its own
    exits lead to count instead (WorldDB._fail_note: what the map's exits of the rooms reached lead to)."""
    mf, patched = g.mf, g.patched
    off, to, roff, rfrom = mf.off, mf.to, mf.roff, mf.rfrom
    add = []
    for j, exs in patched.items():
        if not rb[j]:
            continue
        for e in range(off[j], off[j + 1]):
            t = to[e]
            if rb[t] or not tb[t]:
                continue
            for q in range(roff[t], roff[t + 1]):
                p = rfrom[q]
                if rb[p] and p not in patched:
                    break                            # (another room reached has a file exit there)
            else:
                tb[t] = 0
        add.extend(ex.to for ex in exs)
    tch = set(compress(g.keys, bytes(tb)))
    tch.update(add)
    return tch


def same(a, b) -> bool:
    """Do the C and Python searches agree? (the same exits, one for one; or the same rooms reached)"""
    if a[0] != b[0]:
        return False
    if a[0] == "found":
        return len(a[1]) == len(b[1]) and all(x is y for x, y in zip(a[1], b[1]))
    if a[0] == "exhausted":
        return set(a[1]) == set(b[1])
    return True


MISMATCHES = []


def note_mismatch(start, goals, c, py):
    """Kept for the tests (and in the log if it ever happens in play): the Python answer is the one used."""
    def show(r):
        if r[0] == "found":
            return [(e.dir, tuple(e.to)) for e in r[1]]
        if r[0] == "exhausted":
            return f"{len(r[1])} rooms reached"
        return r[0]
    MISMATCHES.append({"start": tuple(start), "goals": sorted(tuple(g) for g in goals)[:3], "c": show(c), "py": show(py)})
    del MISMATCHES[:-20]
    print(f"FAIL croute: C and Python routes differ {MISMATCHES[-1]}", flush=True)   # (the test runner fails on it)
