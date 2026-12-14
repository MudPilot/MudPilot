"""Run every test (tests/test_*.py and tests/e2e_*.py). Prints PASS n / FAIL list, exit 0/1.
Usage (from the MudPilot folder):  python tests/runall.py            — all, several at once (CPU count - 1)
                                   python tests/runall.py pilot door — only files whose name has 'pilot' or 'door'
                                   python tests/runall.py -j 1       — one at a time (the old way)
                                   python tests/runall.py --times    — also list the slowest tests
                                   python tests/runall.py -x realm_walk — all but e2e_realm_walk (it runs a
                                   short 10-walk sweep here, ~5 min; the full sweep is run by hand)
Each test gets its own data folder (a copy of data\\boards\\Main\\world.db), its own temp folder (so the fixed
%TEMP%\\mudpilot_test_<name> folders don't collide) and its own block of ports for the practice server — so tests
can run side by side, and two runall.py at once are fine too. (suite_speed 2026-12-01: was ~40 min one at a time.)
--shared: the old way (the real data\\ folder and %TEMP%, fixed ports) — only to chase a test that needs it."""
import argparse, glob, json, os, random, shutil, socket, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(here)
ap = argparse.ArgumentParser(description="Run MudPilot's tests.")
ap.add_argument("names", nargs="*", help="only test files whose name has one of these")
ap.add_argument("-j", "--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1),
                help="tests at once (default: CPU count - 1; 1 = one at a time)")
ap.add_argument("-x", "--skip", action="append", default=[], metavar="NAME",
                help="leave out test files whose name has NAME (e.g. -x realm_walk: its 900 s sweep)")
ap.add_argument("--shared", action="store_true", help="no per-test data / temp folders or ports (implies -j 1)")
ap.add_argument("--keep", action="store_true", help="keep each failed test's data / temp folder (path printed)")
ap.add_argument("--times", action="store_true", help="list the slowest tests at the end")
a = ap.parse_args()
if a.shared:
    a.jobs = 1
env = {**os.environ, "MUDPILOT_NO_RECORD": "1", "MUDPILOT_DEFAULT_BOARD": "Main",
       "PYTHONIOENCODING": "utf-8"}   # Windows console is cp1252: '→' in PASS lines would crash the test
# (Dan, 12-13) test windows stay behind what you're working on: tests/_quiet/sitecustomize.py
_quiet = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_quiet")
env["PYTHONPATH"] = _quiet + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
files = sorted(glob.glob("tests/test_*.py") + glob.glob("tests/e2e_*.py"))
if a.names:
    files = [f for f in files if any(n in os.path.basename(f) for n in a.names)]
files = [f for f in files if not any(n in os.path.basename(f) for n in a.skip)]

# the Main board every test expects (CLAUDE.md: data\boards\Main\world.db, a copy of the bundled Stock.db)
SRC_BOARD = os.path.join(here, "data", "boards", "Main")
SRC_WORLD = os.path.join(SRC_BOARD, "world.db")
if not os.path.exists(SRC_WORLD):
    SRC_WORLD = os.path.join(here, "mudpilot", "bundled", "Stock.db")
SRC_CACHE = os.path.join(SRC_BOARD, "world.db.actions.cache")   # (parsed room actions: saves each test the parse)
TIMES = os.path.join(tempfile.gettempdir(), "mudpilot_runall_times.json")   # last run's seconds per test: longest first
try:
    times = json.load(open(TIMES, encoding="utf-8"))
except Exception:
    times = {}
run_root = None if a.shared else tempfile.mkdtemp(prefix="mudpilot_runall_")
PORT_BLOCK, PORT_LO, PORT_HI = 50, 20000, 44000      # each running test: PORT .. PORT+49 (e2e_loop: one per case)
ports_used, lock, print_lock = set(), threading.Lock(), threading.Lock()
procs, stopping = set(), threading.Event()       # (Ctrl+C: stop the running tests too)
# e2e_realm_walk's own default (30+ walks, 900 s each) never fit runall's 900 s limit and always timed out: a short
# sweep here (~4.5 min alone, at most 10 x 60 s). The full sweep: python tests\e2e_realm_walk.py (see its docstring)
EXTRA_ARGS = {"e2e_realm_walk.py": ["--walks", "10", "--max-secs", "60"]}


def _free_block():
    """A block of ports nobody here or elsewhere is listening on (another runall, a real MudPilot, Windows'
    reserved ranges). The test reads it from PORT."""
    for _ in range(200):
        base = random.randrange(PORT_LO, PORT_HI, PORT_BLOCK)
        with lock:
            if base in ports_used:
                continue
            ports_used.add(base)
        try:
            for p in range(base, base + PORT_BLOCK):
                with socket.socket() as s_:
                    s_.bind(("127.0.0.1", p))
            return base
        except OSError:
            with lock:
                ports_used.discard(base)
    raise RuntimeError("no free block of ports")


def _sandbox(f):
    """Its own data folder (Main board copied in), temp folder and ports → (env, folder)."""
    name = os.path.splitext(os.path.basename(f))[0]
    box = os.path.join(run_root, name)
    tmp, data = os.path.join(box, "tmp"), os.path.join(box, "data")
    board = os.path.join(data, "boards", "Main")
    os.makedirs(tmp); os.makedirs(board)
    shutil.copy2(SRC_WORLD, os.path.join(board, "world.db"))
    if os.path.exists(SRC_CACHE):
        shutil.copy2(SRC_CACHE, os.path.join(board, "world.db.actions.cache"))
    e = {**env, "TEMP": tmp, "TMP": tmp, "TMPDIR": tmp, "PORT": str(_free_block()),
         "REALM_WALK_OUT": box}                      # (e2e_realm_walk's json, not tests\)
    # a test that picks its own data folder with setdefault(...) keeps doing so (in its own temp folder now);
    # every other one gets the copy instead of the real data\ folder
    if 'setdefault("MUDPILOT_DATA_DIR"' not in open(f, encoding="utf-8", errors="replace").read():
        e["MUDPILOT_DATA_DIR"] = data
    return e, box


def run_one(f):
    t0 = time.time()
    e, box = (env, None) if a.shared else _sandbox(f)
    if stopping.is_set():
        return f, False, 0.0
    p = subprocess.Popen([sys.executable, f] + EXTRA_ARGS.get(os.path.basename(f), []), env=e, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))   # no console flashing per test
    with lock:
        procs.add(p)
    try:
        so, se = p.communicate(timeout=(900 if os.path.basename(f).startswith('e2e_') else 400))
        out = so + se
        good = p.returncode == 0 and "SOME FAILED" not in out and "Traceback" not in out and \
            not any(l.startswith("FAIL") for l in out.splitlines())
    except subprocess.TimeoutExpired:
        p.kill(); p.communicate()
        good, out = False, "timed out"
    finally:
        with lock:
            procs.discard(p)
    secs = time.time() - t0
    if box:
        with lock:
            ports_used.discard(int(e["PORT"]))
        # the first test to parse the Main board's room actions hands its cache on to the rest
        made = os.path.join(box, "data", "boards", "Main", "world.db.actions.cache")
        if not os.path.exists(SRC_CACHE) and os.path.exists(made) and SRC_WORLD.startswith(SRC_BOARD):
            try:
                shutil.copy2(made, SRC_CACHE + f".{os.getpid()}.tmp"); os.replace(SRC_CACHE + f".{os.getpid()}.tmp", SRC_CACHE)
            except OSError:
                pass
        if good or not a.keep:
            shutil.rmtree(box, ignore_errors=True)
    if not good:
        with print_lock:
            print(f"FAIL {f}\n" + "\n".join(l for l in out.splitlines() if l.startswith("FAIL") or "Error" in l)[:2000]
                  + (f"\n  (kept: {box})" if box and a.keep else ""), flush=True)
    return f, good, secs


# longest first (last run's times; e2e_* are the long ones), so the slow few don't finish alone at the end
order = sorted(files, key=lambda f: -times.get(os.path.basename(f), 300 if "e2e_" in f else 10))
t_start = time.time()
results = []
pool = ThreadPoolExecutor(max_workers=max(1, a.jobs))
try:
    futs = [pool.submit(run_one, f) for f in (order if a.jobs > 1 else files)]
    while not all(x.done() for x in futs):
        time.sleep(0.2)                              # (a plain wait: Ctrl+C still gets through on Windows)
    results = [x.result() for x in futs]
except KeyboardInterrupt:
    stopping.set()
    with lock:
        for p in list(procs):
            p.kill()
    pool.shutdown(wait=True, cancel_futures=True)
    print("stopped")
    sys.exit(1)
finally:
    pool.shutdown(wait=True)
    if run_root and not a.keep:
        shutil.rmtree(run_root, ignore_errors=True)
ok = sum(1 for _, g, _ in results if g)
bad = sorted(f for f, g, _ in results if not g)
for f, _, s in results:
    times[os.path.basename(f)] = round(s, 1)
try:
    json.dump(times, open(TIMES, "w", encoding="utf-8"))
except OSError:
    pass
if a.times:
    for f, _, s in sorted(results, key=lambda r: -r[2])[:15]:
        print(f"  {s:7.1f} s  {f}")
    print(f"  wall {time.time() - t_start:.0f} s, {len(files)} tests, -j {a.jobs}")
print(f"PASS {ok}  FAIL {len(bad)}: {' '.join(bad)}")
sys.exit(1 if bad else 0)
