"""12-20 RAM: the "Last 10 min" line shows private memory next to the working set ("memory 312 MB (private 240)"),
and data\\perf.csv gets a private_mb column (an older file's header is upgraded, its rows kept). private_mb() is
cheap (it runs every 10 minutes) and never raises; without a figure the line reads exactly as before."""
import os
import re
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import selfmon

fails = 0


def check(name, ok):
    global fails
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails += 1


# ---- the figure itself
m, pm = selfmon.memory_mb(), selfmon.private_mb()
check(f"working set read ({m})", m is not None and m > 1)
if sys.platform == "win32" or os.path.exists("/proc/self/status"):
    check(f"private read ({pm})", pm is not None and pm > 1)
    check(f"private ({pm:.0f}) not far over the working set ({m:.0f})", pm is not None and pm <= m * 1.5 + 50)
blob = bytearray(64 * 2 ** 20)
for i in range(0, len(blob), 4096):
    blob[i] = 1                                     # (touch every page so it's resident)
pm2 = selfmon.private_mb()
check(f"64 MB of our own shows in private ({pm} -> {pm2})", pm is None or (pm2 is not None and pm2 - pm > 40))
del blob

t = time.perf_counter()
for _ in range(20):
    selfmon.private_mb()
ms = (time.perf_counter() - t) / 20 * 1000
check(f"private_mb is cheap ({ms:.2f} ms a call)", ms < 50)

# ---- the log line
line = selfmon.summary(None, "test")
mm = re.search(r"memory (\d+) MB(?: \(private (\d+)\))?", line)
check(f"line has memory ({line})", bool(mm))
if pm is not None:
    check("line has private", bool(mm and mm.group(2)))
check("old parsers still read 'memory N MB'", bool(re.search(r"memory (\d+) MB", line)))

real = selfmon.private_mb
selfmon.private_mb = lambda: None
try:
    line = selfmon.summary(None, "test")
    check(f"no private figure: line as before ({line})", re.search(r"memory \d+ MB", line) and "private" not in line)
finally:
    selfmon.private_mb = real

selfmon.private_mb = lambda: 1 / 0
try:
    check("a failing reader never raises", isinstance(selfmon.summary(None, "test"), str))
finally:
    selfmon.private_mb = real

# ---- perf.csv
d = tempfile.mkdtemp()
p = os.path.join(d, "perf.csv")
old_head = "time,version,uptime_min,cpu_pct,memory_mb,window_passes,window_avg_ms,window_worst_ms,stalls," \
           "worst_stall_s,pc_cpu_pct,pc_free_mb\n"
old_row = "2026-12-19 10:00:00,0.8.298,60,5.0,250,100,1.0,30,0,,20,3000\n"
with open(p, "w", encoding="utf-8") as fh:
    fh.write(old_head + old_row)
selfmon.summary(d, "test")
lines = open(p, encoding="utf-8").read().splitlines()
check(f"header upgraded ({lines[0]})", lines[0] + "\n" == selfmon.CSV_HEAD and lines[0].endswith(",private_mb"))
check("old row kept", lines[1] + "\n" == old_row)
check("new row has 13 columns", len(lines) == 3 and len(lines[2].split(",")) == 13)
if pm is not None:
    check(f"new row's private_mb filled ({lines[2]})", lines[2].split(",")[-1].isdigit())
selfmon.summary(d, "test")
lines2 = open(p, encoding="utf-8").read().splitlines()
check("next row just appends", len(lines2) == 4 and lines2[:3] == lines)

# a full file still halves, one header
with open(p, "w", encoding="utf-8") as fh:
    fh.write(selfmon.CSV_HEAD)
    fh.write(("2026-12-19 10:00:00,0.8.298,60,5.0,250,100,1.0,30,0,,20,3000,200\n") * 9000)
selfmon.summary(d, "test")
lines = open(p, encoding="utf-8").read().splitlines()
check(f"full file halved ({len(lines)} lines)", 4000 < len(lines) < 5000 and lines[0] + "\n" == selfmon.CSV_HEAD
      and sum(1 for x in lines if x.startswith("time,")) == 1)

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
