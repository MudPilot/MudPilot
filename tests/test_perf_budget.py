"""Speed and memory budget (12-18, Dan: "every couple weeks this starts bogging down" — most players run MudPilot on
VMs and cheap mini PCs). The same fixed work every run, measured against tests/perf_budget.json:
  * game text: a walk of rendered rooms, monsters, fight lines and prompts fed through a real Session (the line
    reader, room tracker, bot tick) — CPU time per 1,000 lines;
  * route planning: fixed Go tos across the Paradigm map — CPU time;
  * memory: what loading the Paradigm map holds.
Times are CPU time divided by a fixed pure-Python calibration run in the same process, so a faster or busier PC
(the suite runs tests side by side) moves both alike. A release more than BUDGET_X over the recorded numbers
fails here, before it reaches anyone's mini PC. Made something faster on purpose, or slower for a good reason?
Record new numbers: set MUDPILOT_PERF_RECORD=1 and run this file on its own."""
import gc, json, os, queue, random, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_NO_TB_CACHE", "1")
try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass
BUDGET = os.path.join(here, "tests", "perf_budget.json")
BUDGET_X = 1.5           # time may grow this much before it fails (timing on a shared PC is noisy)
MEM_X = 1.15             # memory is steadier
PARADIGM = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n, flush=True)


def calib():
    """A fixed bit of dict / string / list work — the yardstick the other numbers are divided by. Best of 3."""
    best = 1e9
    for _ in range(5):
        t = time.process_time()
        d = {}
        for i in range(200000):
            k = f"room {i % 5000}"
            d[k] = d.get(k, 0) + len(k.split())
        sorted(d.items(), key=lambda kv: -kv[1])
        best = min(best, time.process_time() - t)
    return best


from mudpilot import worlddb, config, simserver
from mudpilot.session import Session


def mem_now():
    from mudpilot import selfmon
    return selfmon.memory_mb() or 0.0


# ---- memory: loading the Paradigm map
gc.collect()
m0 = mem_now()
w = worlddb.WorldDB(PARADIGM)
gc.collect()
map_mb = mem_now() - m0

# ---- route planning: fixed Go tos
rnd = random.Random(1218)
keys = sorted(w.rooms)
pairs = []
while len(pairs) < 12:
    a, b = rnd.choice(keys), rnd.choice(keys)
    if a[0] == b[0] or rnd.random() < 0.3:           # (mostly within a map, some across)
        pairs.append((a, b))
w.MEMO_SECS = 0
w.route(pairs[0][0], pairs[0][1])                   # (warm-up: first-search setup isn't what's measured)
best_r, found = 1e9, 0
for _rep in range(2):                                # (best of two: a busy moment on the PC shouldn't fail it)
    u = calib()
    t = time.process_time()
    found = 0
    for a, b in pairs:
        w.forget_routes()
        found += w.route(a, b) is not None
    best_r = min(best_r, (time.process_time() - t) / u)
routes = best_r

# ---- game text: a walk of rendered rooms with monsters, fights and prompts through a real Session
T = [time.time()]
real_time = time.time
sim = simserver.Sim(w, seed=7, mob_rate=0.5, start=(1, 1))
p = simserver.Player(w, (1, 1))
walk = []
for k in [k for k in keys if k[0] == 1][::37]:       # (a fixed walk out from Town Square and back, ~150 rooms)
    r_ = w.route((1, 1), k)
    if r_ and 25 <= len(r_) <= 60:
        back = w.route(k, (1, 1)) or []
        walk += r_ + back
    if len(walk) >= 150:
        break
st = config.Settings(); st.save = lambda *a_, **k: None; st.my_name = "Tester"; st.board = "Paradigm"
st.auto_combat = True; st.auto_spells = False; st.auto_rest = False
time.time = lambda: T[0]
s = Session(st, world_path=PARADIGM); s._no_log_file = True
sent = []


class Tel:
    connected = True
    events = queue.Queue()
    def send_line(self, x): sent.append(x)
    def send_raw(self, x): pass
    def close(self): pass


s.telnet = Tel(); s._entered = True
s.bot.log = lambda m, *a_, **k: None
s.state.max_hp = s.state.hp = 250; s.state.level = 50; st.char_level = 50
s.state.candidates = [(1, 1)]
chunks = []
for ex in walk:
    p.room = ex.to
    txt = sim.render(p) + "\r\n" + sim.prompt(p)
    mobs = sim.mobs.get(p.room) or []
    for m in mobs[:2]:
        nm = m["name"]
        txt += (f"\r\n*Combat Engaged*\r\nYou slash the {nm} for 12 damage!\r\nThe {nm} hits you for 4 damage!\r\n"
                + sim.prompt(p) + f"\r\nYou killed the {nm}!\r\nYou gain 120 experience.\r\n*Combat Off*\r\n" + sim.prompt(p))
    chunks.append(txt + "\r\n")
n_lines = sum(c.count("\r\n") for c in chunks)


def feed():
    for c in chunks:
        s.telnet.events.put(("data", c))
        for _ in range(4):
            T[0] += 0.05
            s.poll()


feed()                                               # (warm-up: first-time parsing / caches aren't what's measured)
best_l = 1e9
for _rep in range(3):
    u2 = calib()
    t = time.process_time()
    feed()
    best_l = min(best_l, (time.process_time() - t) / u2 / max(1, n_lines) * 1000)
lines = best_l
time.time = real_time

now = {"map_mb_paradigm": round(map_mb, 1), "routes_x_calib": round(routes, 2), "lines_x_calib_per_1000": round(lines, 2)}
print(f"measured: {now}  ({n_lines} game lines, {len(pairs)} routes / {found} found, calib {u * 1000:.0f} ms)", flush=True)
if os.environ.get("MUDPILOT_PERF_RECORD") == "1" or not os.path.exists(BUDGET):
    json.dump({**now, "recorded": time.strftime("%Y-%m-%d"), "note": "tests/test_perf_budget.py — re-record with "
               "MUDPILOT_PERF_RECORD=1 when a change is meant to cost more (or saved a lot)"},
              open(BUDGET, "w", encoding="utf-8"), indent=1)
    print("recorded new budget numbers", flush=True)
else:
    b = json.load(open(BUDGET, encoding="utf-8"))
    check(f"map memory {now['map_mb_paradigm']} MB (budget {b['map_mb_paradigm']} MB x{MEM_X})",
          now["map_mb_paradigm"] <= b["map_mb_paradigm"] * MEM_X + 2)
    check(f"route planning {now['routes_x_calib']} (budget {b['routes_x_calib']} x{BUDGET_X})",
          now["routes_x_calib"] <= b["routes_x_calib"] * BUDGET_X)
    check(f"game text {now['lines_x_calib_per_1000']} per 1,000 lines (budget {b['lines_x_calib_per_1000']} x{BUDGET_X})",
          now["lines_x_calib_per_1000"] <= b["lines_x_calib_per_1000"] * BUDGET_X)
print("ALL PASS" if ok else "SOME FAILED", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
