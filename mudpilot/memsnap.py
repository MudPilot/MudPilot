"""Memory snapshot on request (control folder, 12-21): what's big and what's growing in a MudPilot that's been running
for hours, written as names and sizes only.

How it's asked for (control.py polls these every 2 s; what's inside a request file is never read):
  memsnap.request          write control\\memsnap.json once (a few short steps on Tk's thread, ~0.1-0.5 s in all,
                           spread over several passes of the loop so no single pause is long)
  memsnap-trace.request    start tracemalloc (1 frame) so a later memsnap.json shows what was allocated since then
                           and is still alive, by source line: that's the growth. Measured overhead (desktop, 12-21):
                           the program's own CPU roughly doubles to triples while it runs (a 36-min practice-server
                           loop: 118 s -> 238 s of CPU; route planning alone +216%), so a character at ~25% of a core
                           goes to ~50-75%; memory +10-20 MB (tracemalloc's own tables, ~6-9 MB after 30 min, plus
                           ~50-60 bytes per block made since it started and still alive). It stops by itself after
                           TRACE_MAX_HOURS, on memsnap-stop.request, or at the next restart
  memsnap-stop.request     stop tracemalloc now (frees what it holds)

What memsnap.json holds — never a password, chat, screen text, room/monster/player names or dictionary keys:
  * process memory: working set, private (USS / private working set, as "Last 10 min" shows), private bytes (commit:
    Windows never trims it, so it's the one to compare hours apart), Python's allocated blocks, gc counts;
  * gc object counts by type name, top 40;
  * for every list / dict / deque / set / str attribute of MudPilot's own objects reachable from the Session (Bot,
    GameState, RemoteControl, Comeback, stats, timeline, recorder, chat, the WorldDB and its caches…) and the window:
    its dotted attribute path, len and an approximate deep size (big containers are sampled);
  * module-level containers of MudPilot's modules, and the entry count of every functools cache there;
  * the window's Tk text widgets: widget path and line count (back-scroll, logs, chat panes);
  * tracemalloc's top 30 lines (file name inside the program + line number) when it's running.
"""
from __future__ import annotations

import gc
import os
import sys
import time
from collections import deque

TOP_TYPES = 40
TOP_TRACE = 30
TOP_ATTRS = 120                 # the biggest containers listed (every one over MIN_ATTR_BYTES is counted in the total)
MIN_ATTR_BYTES = 4096
MAX_OBJECTS = 600               # MudPilot objects walked from the Session / window
MAX_DEPTH = 4
SAMPLE = 64                     # items measured in a big container (the rest extrapolated)
SAMPLE_INNER = 16               # ... and in a big container inside one
NODE_BUDGET = 6000              # nodes visited per container, at most (~10-20 ms)
SLICE = 0.03                    # seconds of work per pass of the window's loop, then the next pass carries on
TRACE_FRAMES = 1
TRACE_MAX_HOURS = 4.0
MIN_GAP = 20.0                  # seconds between two snapshots, at least

_CONTAINERS = (list, dict, deque, set, frozenset, tuple, bytearray, str, bytes)
_trace_started = 0.0


# ------------------------------------------------------------------ sizing
_MAP_CLASSES = ("Exit", "RoomInfo", "WorldDB", "Session")


def _skip_obj(o, skip_ids=()) -> bool:
    """Things a container points at that aren't its own memory: modules, classes, functions, Tk widgets, map rooms /
    exits (shared with the WorldDB), MudPilot's big objects (walked and counted on their own)."""
    if id(o) in skip_ids:
        return True
    t = type(o)
    if isinstance(o, type) or t in (type(sys), type(_skip_obj), type(len)):
        return True
    if callable(o) and not isinstance(o, _CONTAINERS):
        return True
    mod = getattr(t, "__module__", "") or ""
    if mod.startswith("tkinter") or mod.startswith("mudpilot") and t.__name__ in _MAP_CLASSES:
        return True
    return False


def deep_size(o, budget: int = NODE_BUDGET, skip_ids=()) -> tuple[int, bool]:
    """Approximate bytes held by o: builtin containers and scalars, plus small helper objects' own attributes. Big
    containers are sampled (SAMPLE items, evenly spaced) and extrapolated. Returns (bytes, sampled)."""
    seen = set()
    sampled = [False]
    left = [budget]

    def size(x, depth=0):
        if left[0] <= 0 or depth > 12:
            sampled[0] = True
            return 0
        i = id(x)
        if i in seen:
            return 0
        seen.add(i)
        left[0] -= 1
        try:
            n = sys.getsizeof(x)
        except Exception:
            return 0
        if isinstance(x, (str, bytes, bytearray, int, float, bool, complex)) or x is None:
            return n
        if depth and _skip_obj(x, skip_ids):
            return 0
        if isinstance(x, dict):
            items = list(x.items())
            return n + _sum(items, lambda kv: size(kv[0], depth + 1) + size(kv[1], depth + 1), depth)
        if isinstance(x, (list, tuple, set, frozenset, deque)):
            try:
                items = list(x)
            except RuntimeError:
                return n
            return n + _sum(items, lambda v: size(v, depth + 1), depth)
        d = getattr(x, "__dict__", None)
        if isinstance(d, dict):
            n += size(d, depth + 1)
        for sl in getattr(type(x), "__slots__", ()) or ():
            try:
                n += size(getattr(x, sl), depth + 1)
            except Exception:
                pass
        return n

    def _sum(items, f, depth):
        k, m = len(items), SAMPLE if depth == 0 else SAMPLE_INNER
        if k <= m:
            return sum(f(v) for v in items)
        sampled[0] = True
        step = k / m
        got = sum(f(items[int(j * step)]) for j in range(m))
        return int(got * k / m)

    return size(o), sampled[0]


# ------------------------------------------------------------------ walking MudPilot's objects
def _is_ours(o) -> bool:
    t = type(o)
    return (getattr(t, "__module__", "") or "").startswith("mudpilot") and hasattr(o, "__dict__") \
        and not isinstance(o, type)


def _attrs(o):
    try:
        return list(vars(o).items())
    except TypeError:
        return []


def walk_objects(roots):
    """(dotted name, object) for MudPilot objects reachable through attributes from the roots, breadth first."""
    out, seen = [], set()
    q = deque((name, o, 0) for name, o in roots if o is not None)
    while q and len(out) < MAX_OBJECTS:
        name, o, d = q.popleft()
        if id(o) in seen:
            continue
        seen.add(id(o))
        out.append((name, o))
        if d >= MAX_DEPTH:
            continue
        for k, v in _attrs(o):
            if _is_ours(v) and id(v) not in seen and type(v).__name__ not in ("Exit", "RoomInfo"):
                q.append((f"{name}.{k}", v, d + 1))
    return out


def container_attrs(objs):
    """(dotted name, container) for every container attribute of the walked objects, each container once."""
    out, done = [], set()
    for name, o in objs:
        for k, v in _attrs(o):
            if not isinstance(v, _CONTAINERS) or id(v) in done:
                continue
            if isinstance(v, (str, bytes)) and len(v) < MIN_ATTR_BYTES:
                continue
            done.add(id(v))
            out.append((f"{name}.{k}", v))
    return out


def module_attrs():
    """(name, container) for module-level containers of MudPilot's own modules, and the size of every functools cache
    there (lru_cache / cache: entries only)."""
    out, caches = [], []
    for mn, m in list(sys.modules.items()):
        if not mn.startswith("mudpilot") or m is None:
            continue
        for k, v in list(vars(m).items()):
            if isinstance(v, (list, dict, deque, set)) and not k.startswith("__"):
                out.append((f"{mn}.{k}", v))
            elif callable(getattr(v, "cache_info", None)):
                try:
                    caches.append({"name": f"{mn}.{k}", "entries": v.cache_info().currsize})
                except Exception:
                    pass
    caches.sort(key=lambda r: -(r["entries"] or 0))
    return out, caches


def container_row(name, v, skip_ids=()) -> dict:
    """name, type, len and approximate deep size. A container that's another row's attribute (skip_ids) isn't counted
    again inside this one."""
    try:
        n = len(v)
    except Exception:
        n = None
    b, smp = deep_size(v, skip_ids=skip_ids)
    return {"name": name, "type": type(v).__name__, "len": n, "bytes": b, **({"sampled": True} if smp else {})}


def container_sizes(objs) -> list:
    conts = container_attrs(objs)
    skip = {id(o) for _n, o in objs} | {id(v) for _n, v in conts}
    rows = [container_row(n, v, skip) for n, v in conts]
    rows.sort(key=lambda r: -r["bytes"])
    return rows


def type_counts(top: int = TOP_TYPES):
    from collections import Counter
    c = Counter()
    for g in range(3):
        c.update(map(type, gc.get_objects(g)))
    return _type_rows(c, top)


def _type_rows(c, top):
    return [{"type": f"{getattr(t, '__module__', '') or ''}.{t.__qualname__}".lstrip("."), "count": n}
            for t, n in c.most_common(top)]


def _short_file(fn: str) -> str:
    """Only the part inside the program ('mudpilot/session.py', 'tkinter/__init__.py'): no folders of this PC."""
    p = fn.replace("\\", "/")
    for mark in ("/mudpilot/", "/Lib/", "/lib/"):
        i = p.rfind(mark)
        if i >= 0:
            return p[i + 1:] if mark == "/mudpilot/" else p[i + len(mark):]
    return os.path.basename(p)


def trace_top(top: int = TOP_TRACE):
    import tracemalloc
    if not tracemalloc.is_tracing():
        return None
    snap = tracemalloc.take_snapshot().filter_traces((tracemalloc.Filter(False, tracemalloc.__file__),
                                                      tracemalloc.Filter(False, __file__)))   # (not this snapshot's own)
    stats = snap.statistics("lineno")
    cur, peak = tracemalloc.get_traced_memory()
    out = {"since_secs": round(time.time() - _trace_started) if _trace_started else None,
           "frames": tracemalloc.get_traceback_limit(), "traced_bytes": cur, "peak_bytes": peak,
           "overhead_bytes": tracemalloc.get_tracemalloc_memory(),
           "top": [{"where": f"{_short_file(s.traceback[0].filename)}:{s.traceback[0].lineno}",
                    "bytes": s.size, "blocks": s.count} for s in stats[:top]]}
    del snap, stats
    return out


def trace_start(frames: int = TRACE_FRAMES) -> bool:
    global _trace_started
    import tracemalloc
    if tracemalloc.is_tracing():
        return False
    tracemalloc.start(frames)
    _trace_started = time.time()
    return True


def trace_stop() -> bool:
    global _trace_started
    import tracemalloc
    if not tracemalloc.is_tracing():
        return False
    tracemalloc.stop()
    _trace_started = 0.0
    return True


def trace_tick():
    """Self-healing: tracemalloc never runs longer than TRACE_MAX_HOURS."""
    if _trace_started and time.time() - _trace_started > TRACE_MAX_HOURS * 3600:
        trace_stop()
        return True
    return False


def private_bytes_mb():
    """Windows: private bytes (commit charge) — unlike the private working set, Windows never trims this when the PC is
    short of memory, so it's the figure to compare across hours. None elsewhere."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        import ctypes.wintypes as w

        class PMC(ctypes.Structure):
            _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD)] + \
                       [(n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                                       "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                                       "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage",
                                                       "PrivateUsage")]
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = w.HANDLE
        fn = k.K32GetProcessMemoryInfo
        fn.argtypes = [w.HANDLE, ctypes.POINTER(PMC), w.DWORD]
        p = PMC()
        p.cb = ctypes.sizeof(p)
        if fn(k.GetCurrentProcess(), ctypes.byref(p), p.cb):
            return p.PrivateUsage / 2 ** 20
    except Exception:
        pass
    return None


def process_memory() -> dict:
    from . import selfmon
    out = {}
    for k, f in (("working_set_mb", selfmon.memory_mb), ("private_mb", selfmon.private_mb),
                 ("private_bytes_mb", private_bytes_mb)):
        try:
            v = f()
            out[k] = round(v, 1) if v is not None else None
        except Exception:
            out[k] = None
    try:
        out["py_blocks"] = sys.getallocatedblocks()
    except Exception:
        pass
    out["gc_counts"] = list(gc.get_count())
    return out


def tk_text_lines(root) -> list:
    """Line count of every Tk Text widget under root (widget path and count, never the text)."""
    out = []
    if root is None:
        return out
    try:
        import tkinter as tk
    except Exception:
        return out
    stack = [root]
    while stack and len(out) < 200:
        w = stack.pop()
        try:
            kids = w.winfo_children()
        except Exception:
            kids = []
        stack.extend(kids)
        if isinstance(w, tk.Text):
            try:
                n = int(str(w.index("end-1c")).split(".")[0])
                out.append({"widget": str(w)[-80:], "lines": n})
            except Exception:
                pass
    out.sort(key=lambda r: -r["lines"])
    return out


# ------------------------------------------------------------------ the steps (control.py runs one per pass)
def steps(session, app=None):
    """A generator: each next() does about SLICE seconds of work and yields None; the last one yields the finished
    dict. Run on Tk's thread, one step per pass of the loop, so the game is still read and played in between."""
    from collections import Counter
    t0 = time.perf_counter()
    times = {}
    snap = {"t": time.time(), "kind": "mudpilot-memsnap-1"}
    try:
        from . import __version__
        snap["version"] = __version__
    except Exception:
        pass
    snap["uptime_min"] = round((time.time() - getattr(getattr(session, "control", None), "started", time.time())) / 60, 1)
    a = time.perf_counter()
    snap["process"] = process_memory()
    times["process"] = time.perf_counter() - a
    yield None
    a = time.perf_counter()
    c, total = Counter(), 0
    for g in range(3):                                   # one generation per pass (the oldest holds most)
        objs = gc.get_objects(g)
        total += len(objs)
        for i in range(0, len(objs), 50000):
            c.update(map(type, objs[i:i + 50000]))
            times["types"] = times.get("types", 0) + time.perf_counter() - a
            yield None
            a = time.perf_counter()
        del objs
    snap["process"]["gc_objects"] = total
    snap["types"] = _type_rows(c, TOP_TYPES)
    del c
    a = time.perf_counter()
    roots = [("session", session)]
    if app is not None:
        roots.append(("app", app))
    objs = walk_objects(roots)
    conts = container_attrs(objs)
    try:
        mods, snap["lru_caches"] = module_attrs()
        have = {id(v) for _n, v in conts}
        conts += [(n, v) for n, v in mods if id(v) not in have]
    except Exception:
        pass
    skip = {id(o) for _n, o in objs} | {id(v) for _n, v in conts}
    snap["objects_walked"], snap["containers_walked"] = len(objs), len(conts)
    rows, sl = [], time.perf_counter()
    for n, v in conts:
        rows.append(container_row(n, v, skip))
        if time.perf_counter() - sl > SLICE:
            times["containers"] = times.get("containers", 0) + time.perf_counter() - a
            yield None
            a = sl = time.perf_counter()
    del objs, conts, skip
    rows.sort(key=lambda r: -r["bytes"])
    snap["containers_total_bytes"] = sum(r["bytes"] for r in rows)
    snap["containers"] = [r for r in rows if r["bytes"] >= MIN_ATTR_BYTES][:TOP_ATTRS]
    times["containers"] = times.get("containers", 0) + time.perf_counter() - a
    a = time.perf_counter()
    try:
        snap["tk_text"] = tk_text_lines(getattr(app, "root", None))
    except Exception:
        snap["tk_text"] = []
    times["tk"] = time.perf_counter() - a
    yield None
    a = time.perf_counter()
    try:
        snap["tracemalloc"] = trace_top()
    except Exception as ex:
        snap["tracemalloc_error"] = type(ex).__name__
    times["tracemalloc"] = time.perf_counter() - a
    snap["took_ms"] = {k: round(v * 1000) for k, v in times.items()}
    snap["took_ms"]["work"] = sum(snap["took_ms"].values())
    snap["took_ms"]["all"] = round((time.perf_counter() - t0) * 1000)
    yield snap


def snapshot(session, app=None) -> dict:
    """All at once (tests, the desktop's own use)."""
    out = None
    for out in steps(session, app):
        pass
    return out
