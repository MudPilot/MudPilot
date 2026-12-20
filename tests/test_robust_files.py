"""Bug hunt 2026-12-20 (robust_files): the small JSON / path files MudPilot keeps — damaged, the wrong shape, written
during a crash or a full disk, locked for a moment, or saved by two MudPilots at once — never crash it and never cost
the data around them. Synthetic files only (a temp data folder)."""
import json, os, sys, tempfile, shutil, threading
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
D = os.path.join(tempfile.gettempdir(), "mudpilot_test_robust_files")
shutil.rmtree(D, ignore_errors=True)
os.environ["MUDPILOT_DATA_DIR"] = D
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, jsonfile
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def put(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)

# ---- jsonfile itself
J = os.path.join(D, "j")
os.makedirs(J, exist_ok=True)
p = os.path.join(J, "a.json")
jsonfile.save(p, {"x": 1}, backup=True)
check("save writes the file", jsonfile.load(p) == {"x": 1})
check("no temp files left", not [n for n in os.listdir(J) if n.endswith(".tmp")])
jsonfile.save(p, {"x": 2}, backup=True)              # the first good copy goes to .bak
check("an hourly .bak of the last good file", jsonfile.load(p + ".bak") == {"x": 1})
put(p, '{"x": 2, "cut sho')                          # a crash mid-write
notes = []
got = jsonfile.load(p, note=notes.append)
check(f"a damaged file opens the last good copy ({got})", got == {"x": 1})
check("...and is kept as .damaged", os.path.exists(p + ".damaged"))
check("...and says so", notes and "damaged" in notes[0])
for junk in ("", "\x00" * 40, "[]", "null", "42", "\xff\xfe"):
    q = os.path.join(J, "b.json")
    put(q, junk)
    try:
        got = jsonfile.load(q)
        good = got == {}
    except Exception as ex:
        good = False; print("   ", type(ex).__name__, ex)
    check(f"load of {junk[:6]!r} -> empty, no crash", good)
check("want=list", jsonfile.load(os.path.join(J, "none.json"), want=list) == [])

# a full disk mid-save: the old file stays, no temp left, the error reaches the caller
jsonfile.save(p, {"x": 1})
os.remove(p + ".damaged")
real_fsync = os.fsync
def full(fd):
    raise OSError(28, "No space left on device")
os.fsync = full
try:
    jsonfile.save(p, {"x": 3})
    raised = False
except OSError:
    raised = True
os.fsync = real_fsync
check("full disk: save raises OSError", raised)
check("full disk: the old file is still whole", jsonfile.load(p) == {"x": 1})
check("full disk: no temp left", not [n for n in os.listdir(J) if n.endswith(".tmp")])

# Windows: someone has the file open this instant -> the swap is retried
real_replace, fails = os.replace, [2]
def locked(a, b):
    if fails[0] and str(b) == p:
        fails[0] -= 1
        raise PermissionError(13, "Access is denied")
    return real_replace(a, b)
os.replace = locked
try:
    jsonfile.save(p, {"x": 4})
    good = True
except OSError:
    good = False
os.replace = real_replace
check("a locked file: the save is retried and goes through", good and jsonfile.load(p) == {"x": 4})

# two MudPilots (threads here) saving one shared file at once: it always reads back whole
errs = []
def writer(n):
    for i in range(30):
        try:
            jsonfile.save(p, {"who": n, "i": i, "pad": "x" * 2000})
        except PermissionError:
            pass                                     # (Windows: both swapping in the same instant, 5 tries each)
        except Exception as ex:
            errs.append(ex)
        try:
            d = jsonfile.load(p)
            if not (isinstance(d, dict) and "who" in d) and not os.path.exists(p + ".damaged"):
                errs.append(ValueError(f"read back {d!r}"))
        except Exception as ex:
            errs.append(ex)
ts = [threading.Thread(target=writer, args=(n,)) for n in range(4)]
[t.start() for t in ts]
[t.join() for t in ts]
check(f"4 writers x 30 saves: never a half file ({errs[:1]})", not errs and not os.path.exists(p + ".damaged"))

# ---- a path / loop file: a crash mid-write leaves the old one
from mudpilot import megamud_files
mp_path = os.path.join(J, "loop.mp")
put(mp_path, "old loop\r\n")
os.fsync = full
try:
    megamud_files.write_mp(megamud_files.MPath(name="L", author="t", start_hash="0", end_hash="0"), mp_path)
except OSError:
    pass
os.fsync = real_fsync
with open(mp_path, "rb") as f:
    check("write_mp on a full disk keeps the old .mp", f.read().strip() == b"old loop")

# ---- launcher: a crash roll-back on a full / read-only disk still reopens MudPilot (_skip doesn't raise)
from mudpilot import launcher
real_ctl = launcher.CONTROL
launcher.CONTROL = os.path.join(J, "a.json", "control")     # (under a file: can't be made)
try:
    launcher._skip("9.9.9", root=os.path.join(J, "nope"))
    good = True
except Exception as ex:
    good = False; print("   ", type(ex).__name__, ex)
launcher.CONTROL = real_ctl
check("launcher._skip on an unwritable disk doesn't raise", good)

# ---- every board / data file MudPilot reads: the wrong shape never crashes opening or using it
from mudpilot.session import Session
os.makedirs(config.board_dir("Main"), exist_ok=True)
shutil.copy(os.path.join(here, "data", "boards", "Main", "world.db"), config.world_path("Main"))
B, SH = config.board_dir("Main"), config.shared_board_dir("Main")
FILES = {"unfindable": (B, "unfindable.json"), "bosses": (B, "bosses.json"), "lairs": (B, "lairs.json"),
         "loop_stats": (B, "loop_stats.json"), "drops": (B, "drops.json"), "players": (B, "players.json"),
         "learned": (B, "learned_exits.json"), "recent": (B, "recent_goto.json"), "places": (SH, "goto_places.json"),
         "splitters": (SH, "splitters.json"), "bs": (D, "bs_stats.json"), "multi": (B, "multigoto.json"),
         "history": (B, "history.json"), "autotune": (B, "autotune.json")}
JUNK = ["null", "[[1, 2]]", '"s"', '{"x/y": "z", "1/2": [1], "renamed": [1], "removed": 5, "splitters": 3, "stops": 5}']
from mudpilot import splitters, gotodlg

def use(s, name):
    b = s.bot
    {"unfindable": lambda: s.note_unfindable((1, 1), "n"),
     "bosses": lambda: (s.bosses.load(), s.bosses.tracked(), s.bosses.save()),
     "lairs": lambda: (s.lairclock.arrive((1, 2), True), s.lairclock.remaining((1, 2))),
     "loop_stats": lambda: (s.loopstats._load(), s.loopstats.all_summaries(), s.loopstats.summary("x/y")),
     "drops": lambda: s.combatlog._load(),
     "players": lambda: (s.players.load(), s.players.save()),
     "learned": lambda: s._load_learned(),
     "recent": lambda: gotodlg.recent_add(s, "room", (1, 2)),
     "places": lambda: (s.places(), s.known_rooms()),
     "splitters": lambda: splitters.is_splitter(s.settings, "zombie"),
     "bs": lambda: b._bs_stats(),
     "multi": lambda: s.multigoto.load(),
     "history": lambda: s.history._load(),
     "autotune": lambda: None}[name]()

def new_session():
    st = config.Settings(); st.save = lambda: None; st.board = "Main"; st.my_name = "Probe"
    s = Session(st, world_path=config.world_path("Main")); s._no_log_file = True
    return s

# unfindable.json is read inside Session(): a wrong-shaped one stopped MudPilot opening at all
for junk in JUNK[:2] + JUNK[3:]:
    put(os.path.join(B, "unfindable.json"), junk)
    try:
        new_session(); good = True
    except Exception as ex:
        good = False; print("   ", type(ex).__name__, ex)
    check(f"unfindable.json {junk[:12]!r}: MudPilot still opens", good)
os.remove(os.path.join(B, "unfindable.json"))
s = new_session()
for name, (d, fn) in FILES.items():
    bad = []
    for junk in JUNK:
        put(os.path.join(d, fn), junk)
        for a in ("_aggr_set", "_bs_stats_d"):
            s.bot.__dict__.pop(a, None)
        for o in (s.lairclock, s.history):
            o._for = None
        s.loopstats._loaded_for = s.combatlog._drops_loaded_for = s.multigoto._loaded_board = None
        try:
            use(s, name)
        except Exception as ex:
            bad.append(f"{junk[:12]!r}: {type(ex).__name__} {ex}")
        for f_ in os.listdir(d):
            if f_.startswith(fn):
                os.remove(os.path.join(d, f_))
    check(f"{fn} of the wrong shape: opens and works ({bad[:1]})", not bad)

# ---- your own data: a damaged players.json / bosses.json / goto_places.json heals from the hourly copy
s.players.data = {"enemy": {"name": "Enemy", "relationship": "Enemy"}}
s.players.save(); s.players.save()                # (the second save keeps the first as the hourly .bak)
put(s.players.path, '{"enemy": {"name": "Ene')          # a power cut mid-write (an old version / another program)
s.players.load()
check("damaged players.json: your Enemy list comes back from players.json.bak",
      s.players.data.get("enemy", {}).get("relationship") == "Enemy")
for _ in (1, 2):
    s.save_places({"renamed": {"1/2": "Home"}, "removed": [], "added": []})
put(s.places_file, "\x00" * 64)
check("damaged goto_places.json: your Goto renames come back", s.places()["renamed"] == {"1/2": "Home"})
s.bosses.data = {"123": {"stop": True}}
s.bosses.save(); s.bosses.save()
put(s.bosses.file, "")
s.bosses.load()
check("damaged bosses.json: your Stop boxes come back", s.bosses.data.get("123", {}).get("stop") is True)

shutil.rmtree(D, ignore_errors=True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
