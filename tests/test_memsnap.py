"""memsnap (12-21): a memory snapshot a live character writes into its control folder on request — names and sizes
only. memsnap.request -> memsnap.json (taken in short steps on the window's thread); memsnap-trace.request starts
tracemalloc, memsnap-stop.request stops it; a request from before this start is dropped unread; never a password,
chat, screen text or dictionary key in the file."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MUDPILOT_DATA_DIR", tempfile.mkdtemp(prefix="mp_memsnap_"))
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DEFAULT_BOARD", "Main")
import tracemalloc
from mudpilot import config, control, memsnap
from mudpilot.session import Session

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st)
SECRET = "Pw" + "Zq9x7SECRET"
CHAT = "gossipXYZZY" + "marker"
s.password = SECRET
s.log(f"Revolution gossips: {CHAT}")
s.timeline.line(f"Revolution telepaths: {CHAT} {SECRET}")
s.state.party = {CHAT + "name": {}}
s.big_test_list = [f"{i:0200d}" for i in range(5000)]          # a container that should show up near the top

tmp = tempfile.mkdtemp()
box = control.ControlBox(s, folder=os.path.join(tmp, "control"))
s.control = box
out = os.path.join(box.dir, "memsnap.json")


def run_ticks(n=400):
    longest = 0.0
    for _ in range(n):
        box._next_check = 0
        t = time.perf_counter()
        box.tick()
        longest = max(longest, time.perf_counter() - t)
        if os.path.exists(out) and box._memsnap is None:
            break
    return longest


# a request from before this start: dropped, nothing written
req = os.path.join(box.dir, "memsnap.request")
with open(req, "w") as fh:
    fh.write("ignored")
os.utime(req, (time.time() - 3600, time.time() - 3600))
box._next_check = 0; box.tick()
check("an old request is dropped unread", not os.path.exists(req) and box._memsnap is None)

# a fresh request: memsnap.json written in steps
with open(req, "w") as fh:
    fh.write("do something else entirely")              # (contents never read)
longest = run_ticks()
check("memsnap.json written", os.path.exists(out) and not os.path.exists(req))
raw = open(out, encoding="utf-8").read()
d = json.loads(raw)
check("process memory reported", d["process"].get("private_mb") is None or d["process"]["private_mb"] > 10)
check("type counts, at most 40", 0 < len(d["types"]) <= 40 and all("count" in r for r in d["types"]))
names = [r["name"] for r in d["containers"]]
check(f"objects walked from the Session ({d['objects_walked']})", d["objects_walked"] > 30)
big = next((r for r in d["containers"] if r["name"] == "session.big_test_list"), None)
check(f"a big list shows with its len and a sensible size ({big})",
      big and big["len"] == 5000 and 0.7e6 < big["bytes"] < 2.5e6)
check(f"every container attribute is counted ({d['containers_walked']})", d["containers_walked"] > 100)
check("no password in the file", SECRET not in raw)
check("no chat / screen text / dict keys in the file", CHAT not in raw and "gossips" not in raw)
check("tracemalloc not running: null", d.get("tracemalloc") is None)
check(f"each step short ({longest * 1000:.0f} ms)", longest < 0.5)
check("how long it took is noted", d["took_ms"]["longest_step"] >= 0 and d["took_ms"]["work"] > 0)

# a second request at once: waits out MIN_GAP (no back-to-back snapshots)
os.remove(out)
open(req, "w").close()
box._next_check = 0; box.tick()
check("a second request inside MIN_GAP is dropped", box._memsnap is None and not os.path.exists(out))

# tracemalloc on request, shown in the next snapshot, stopped on request
trq = os.path.join(box.dir, "memsnap-trace.request")
open(trq, "w").close()
box._next_check = 0; box.tick()
check("memsnap-trace.request starts tracemalloc (1 frame)",
      tracemalloc.is_tracing() and tracemalloc.get_traceback_limit() == memsnap.TRACE_FRAMES)
grow = [("y%d" % i) * 30 for i in range(20000)]
box._memsnap_at = 0
open(req, "w").close()
run_ticks()
d2 = json.load(open(out, encoding="utf-8"))
tm = d2.get("tracemalloc") or {}
check(f"the snapshot has tracemalloc's top lines ({len(tm.get('top', []))})", 0 < len(tm.get("top", [])) <= 30)
check("tracemalloc lines name only the file inside the program",
      all(":" in r["where"] and "Users" not in r["where"] and "\\" not in r["where"] for r in tm.get("top", [])))
check("this test's growth shows by line", any(r["where"].startswith("test_memsnap.py") for r in tm.get("top", [])))
open(os.path.join(box.dir, "memsnap-stop.request"), "w").close()
box._next_check = 0; box.tick()
check("memsnap-stop.request stops it", not tracemalloc.is_tracing())

# self-healing: a trace never runs past TRACE_MAX_HOURS
memsnap.trace_start()
memsnap._trace_started = time.time() - memsnap.TRACE_MAX_HOURS * 3600 - 5
box._next_check = 0; box.tick()
check("a forgotten trace stops by itself", not tracemalloc.is_tracing())

# Tk text widgets: line counts only
try:
    import tkinter as tk
    root = tk.Tk(); root.withdraw()
    t = tk.Text(root)
    t.insert("end", "\n".join(f"{CHAT} {i}" for i in range(300)))
    rows = memsnap.tk_text_lines(root)
    check(f"Tk text widgets: path and line count ({rows})", rows and rows[0]["lines"] == 300 and CHAT not in json.dumps(rows))
    root.destroy()
except tk.TclError:
    print("(no display: Tk part skipped)")

print("ALL PASS" if ok else "SOME FAILED", flush=True)
os._exit(0 if ok else 1)
