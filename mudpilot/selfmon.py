"""How much of the computer this MudPilot uses: CPU (share of one core since the last reading) and memory.

Written into the "Last 10 min" log line (12-18, Dan: six MudPilots on a 4-core, 8 GB mini PC felt slow — the
numbers show which character costs what, and whether memory creeps up over a long run). Never raises."""
from __future__ import annotations

import os
import sys
import time

_last = None          # (wall, cpu) at the previous reading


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


def summary() -> str:
    """' · CPU 18% of a core, memory 260 MB' (parts it can't read left out), or ''."""
    parts = []
    c = cpu_pct()
    if c is not None:
        parts.append(f"CPU {c:.0f}% of a core")
    m = memory_mb()
    if m is not None:
        parts.append(f"memory {m:.0f} MB")
    return (" · " + ", ".join(parts)) if parts else ""
