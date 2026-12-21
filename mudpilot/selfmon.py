"""How much of the computer this MudPilot uses, and how the computer is coping.

12-18, Dan: "every couple weeks this starts bogging down" — six MudPilots on a 4-core, 8 GB mini PC, and most players
run on VMs or cheap mini PCs. So every character keeps its own numbers:
  * the "Last 10 min" log line: its CPU (share of one core), memory, the window's slowest pass and any stalls, and
    the PC's total CPU and free memory;
  * data\\perf.csv: the same, one row every 10 minutes with the version — read across updates, it shows whether a
    release got heavier, a character grows over a long run, or the PC as a whole runs short;
  * a log line the moment the window stalls (didn't get to run for 2 s+), with what the PC looked like then.
Nothing here ever raises."""
from __future__ import annotations

import os
import sys
import time

_last = None          # (wall, cpu) at the previous cpu_pct reading
_sys_last = None      # (idle, kernel, user) at the previous pc_cpu_pct reading
_t0 = time.monotonic()

STALL_SECS = 2.0      # the window didn't get to run for this long: log it
STALL_LOG_GAP = 60    # at most one stall line a minute (a frozen PC would otherwise fill the log)


class _Loop:
    def __init__(self):
        self.reset()
        self.stall_logged = 0.0
        self.end = None

    def reset(self):
        self.passes, self.work, self.worst, self.stalls, self.worst_gap = 0, 0.0, 0.0, 0, 0.0


loop = _Loop()


def loop_pass(started: float, ended: float, log=None):
    """One pass of the window's loop ran from started to ended (time.monotonic). The gap before it — beyond the 50 ms
    it was asked to wait — is time the window couldn't run: the PC busy, or something in MudPilot holding it up."""
    try:
        lp = loop
        lp.passes += 1
        w = ended - started
        lp.work += w
        if w > lp.worst:
            lp.worst = w
        if lp.end is not None:
            gap = started - lp.end - 0.05
            if gap > lp.worst_gap:
                lp.worst_gap = gap
            if gap >= STALL_SECS:
                lp.stalls += 1
                if log and ended - lp.stall_logged >= STALL_LOG_GAP:
                    lp.stall_logged = ended
                    pc = pc_summary()
                    log(f"Window stalled {gap:.1f}s (it couldn't run — the PC busy or MudPilot held up)"
                        + (f" · {pc}" if pc else ""))
        lp.end = ended
    except Exception:
        pass


def memory_mb() -> float | None:
    """Memory this process holds (Windows: working set; Linux: resident), in MB. None if it can't tell."""
    try:
        if sys.platform == "win32":
            import ctypes
            import ctypes.wintypes as w

            class PMC(ctypes.Structure):
                _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = w.HANDLE
            fn = k.K32GetProcessMemoryInfo
            fn.argtypes = [w.HANDLE, ctypes.POINTER(PMC), w.DWORD]
            p = PMC()
            p.cb = ctypes.sizeof(p)
            if fn(k.GetCurrentProcess(), ctypes.byref(p), p.cb):
                return p.WorkingSetSize / 2 ** 20
            return None
        if os.path.exists("/proc/self/status"):
            with open("/proc/self/status") as f:
                for ln in f:
                    if ln.startswith("VmRSS:"):
                        return int(ln.split()[1]) / 1024
        import resource
        r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss        # (mac: bytes, peak — the best it offers)
        return r / 2 ** 20 if sys.platform == "darwin" else r / 1024
    except Exception:
        return None


def private_mb() -> float | None:
    """Memory only this process holds, in MB (12-20: the working set above counts pages shared with other processes —
    a map file several characters share would show in full in each — so this goes next to it). Windows: private
    working set (Task Manager's 'Memory' column; Windows 10 before 20348 has no such counter: private bytes); Linux:
    Private_Clean + Private_Dirty (USS); elsewhere psutil's USS if it's installed. None if it can't tell."""
    try:
        if sys.platform == "win32":
            import ctypes
            import ctypes.wintypes as w

            class PMC2(ctypes.Structure):
                _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD)] + \
                           [(n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize",
                                                           "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                                                           "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
                                                           "PagefileUsage", "PeakPagefileUsage", "PrivateUsage",
                                                           "PrivateWorkingSetSize", "SharedCommitUsage")]
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = w.HANDLE
            fn = k.K32GetProcessMemoryInfo
            fn.argtypes = [w.HANDLE, ctypes.POINTER(PMC2), w.DWORD]
            p = PMC2()
            p.cb = ctypes.sizeof(p)                                   # (EX2: the private working set)
            if fn(k.GetCurrentProcess(), ctypes.byref(p), p.cb) and p.PrivateWorkingSetSize:
                return p.PrivateWorkingSetSize / 2 ** 20
            p = PMC2()
            p.cb = PMC2.PrivateUsage.offset + ctypes.sizeof(ctypes.c_size_t)      # (EX: private bytes)
            if fn(k.GetCurrentProcess(), ctypes.byref(p), p.cb):
                return p.PrivateUsage / 2 ** 20
            return None
        if os.path.exists("/proc/self/smaps_rollup"):
            kb = 0
            with open("/proc/self/smaps_rollup") as f:
                for ln in f:
                    if ln.startswith(("Private_Clean:", "Private_Dirty:")):
                        kb += int(ln.split()[1])
            return kb / 1024
        if os.path.exists("/proc/self/status"):
            with open("/proc/self/status") as f:
                for ln in f:
                    if ln.startswith("RssAnon:"):
                        return int(ln.split()[1]) / 1024
        import psutil                                                 # (not shipped; a source install may have it)
        return psutil.Process().memory_full_info().uss / 2 ** 20
    except Exception:
        return None


def cpu_pct() -> float | None:
    """CPU used since the last call, as a % of one core (100 = one core flat out). None on the first call."""
    global _last
    try:
        now = (time.monotonic(), time.process_time())
    except Exception:
        return None
    prev, _last = _last, now
    if prev is None or now[0] - prev[0] < 1:
        return None
    return max(0.0, (now[1] - prev[1]) / (now[0] - prev[0]) * 100)


def pc_free_mb() -> float | None:
    """Memory the whole PC has left (Windows 'available'; Linux MemAvailable), in MB."""
    try:
        if sys.platform == "win32":
            import ctypes
            import ctypes.wintypes as w

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", w.DWORD), ("dwMemoryLoad", w.DWORD), ("ullTotalPhys", ctypes.c_uint64),
                            ("ullAvailPhys", ctypes.c_uint64), ("ullTotalPageFile", ctypes.c_uint64),
                            ("ullAvailPageFile", ctypes.c_uint64), ("ullTotalVirtual", ctypes.c_uint64),
                            ("ullAvailVirtual", ctypes.c_uint64), ("ullAvailExtendedVirtual", ctypes.c_uint64)]
            m = MS()
            m.dwLength = ctypes.sizeof(m)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
                return m.ullAvailPhys / 2 ** 20
            return None
        if os.path.exists("/proc/meminfo"):
            with open("/proc/meminfo") as f:
                for ln in f:
                    if ln.startswith("MemAvailable:"):
                        return int(ln.split()[1]) / 1024
    except Exception:
        pass
    return None


def pc_cpu_pct() -> float | None:
    """The whole PC's CPU use since the last call, % of all cores (Windows / Linux). None on the first call."""
    global _sys_last
    try:
        if sys.platform == "win32":
            import ctypes
            import ctypes.wintypes as w
            i, k, u = w.FILETIME(), w.FILETIME(), w.FILETIME()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u)):
                return None
            v = lambda ft: (ft.dwHighDateTime << 32) | ft.dwLowDateTime
            now = (v(i), v(k), v(u))                 # (kernel time includes idle)
            busy = lambda t: (t[1] + t[2] - t[0], t[1] + t[2])
        elif os.path.exists("/proc/stat"):
            with open("/proc/stat") as f:
                xs = [int(x) for x in f.readline().split()[1:]]
            now = (xs[3] + (xs[4] if len(xs) > 4 else 0), sum(xs), 0)
            busy = lambda t: (t[1] - t[0], t[1])
        else:
            return None
        prev, _sys_last = _sys_last, now
        if prev is None:
            return None
        b1, t1 = busy(prev)
        b2, t2 = busy(now)
        return max(0.0, min(100.0, (b2 - b1) / (t2 - t1) * 100)) if t2 > t1 else None
    except Exception:
        return None


def pc_summary() -> str:
    """'PC: CPU 45%, 1.2 GB free' (the parts it can read)."""
    parts = []
    c = pc_cpu_pct()
    if c is not None:
        parts.append(f"CPU {c:.0f}%")
    f = pc_free_mb()
    if f is not None:
        parts.append(f"{f / 1024:.1f} GB free")
    return ("PC: " + ", ".join(parts)) if parts else ""


def summary(data_dir: str | None = None, version: str = "") -> str:
    """' · CPU 18% of a core, memory 260 MB (private 190) · window slowest 40 ms · PC: CPU 30%, 1.4 GB free' — and a
    row in data_dir\\perf.csv. Starts the next 10 minutes' window numbers."""
    try:
        c, m, pm = cpu_pct(), memory_mb(), private_mb()
        pc_c, pc_f = pc_cpu_pct(), pc_free_mb()
        lp = loop
        parts = []
        if c is not None:
            parts.append(f"CPU {c:.0f}% of a core")
        if m is not None:
            parts.append(f"memory {m:.0f} MB" + (f" (private {pm:.0f})" if pm is not None else ""))
        out = (" · " + ", ".join(parts)) if parts else ""
        if lp.passes:
            w = f"window slowest {lp.worst * 1000:.0f} ms"
            if lp.stalls:
                w += f", {lp.stalls} stall{'s' if lp.stalls != 1 else ''} (worst {lp.worst_gap:.1f}s)"
            out += " · " + w
        pc = ", ".join(x for x in ((f"CPU {pc_c:.0f}%" if pc_c is not None else ""),
                                   (f"{pc_f / 1024:.1f} GB free" if pc_f is not None else "")) if x)
        if pc:
            out += " · PC: " + pc
        if data_dir:
            _csv(data_dir, version, c, m, lp, pc_c, pc_f, pm)
        lp.reset()
        return out
    except Exception:
        return ""


CSV_HEAD = "time,version,uptime_min,cpu_pct,memory_mb,window_passes,window_avg_ms,window_worst_ms,stalls,worst_stall_s," \
           "pc_cpu_pct,pc_free_mb,private_mb\n"
CSV_MAX = 512 * 1024      # ~3,000 rows (three weeks of 10-minute rows); then the older half goes


def _csv(data_dir, version, c, m, lp, pc_c, pc_f, pm=None):
    try:
        p = os.path.join(data_dir, "perf.csv")
        f_ = lambda v, n=1: "" if v is None else f"{v:.{n}f}"
        row = ",".join([time.strftime("%Y-%m-%d %H:%M:%S"), str(version), f"{(time.monotonic() - _t0) / 60:.0f}",
                        f_(c), f_(m, 0), str(lp.passes), f_(lp.work / lp.passes * 1000 if lp.passes else None),
                        f_(lp.worst * 1000, 0), str(lp.stalls), f_(lp.worst_gap if lp.stalls else None),
                        f_(pc_c, 0), f_(pc_f, 0), f_(pm, 0)]) + "\n"
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                head = fh.readline()
            big = os.path.getsize(p) > CSV_MAX
            if big or head != CSV_HEAD:              # (12-20: an older file's header gets the private_mb column)
                with open(p, encoding="utf-8") as fh:
                    lines = fh.readlines()
                if lines and lines[0].startswith("time,"):
                    lines = lines[1:]
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write(CSV_HEAD)
                    fh.writelines(lines[len(lines) // 2:] if big else lines)
        new = not os.path.exists(p)
        with open(p, "a", encoding="utf-8") as fh:
            if new:
                fh.write(CSV_HEAD)
            fh.write(row)
    except Exception:
        pass
