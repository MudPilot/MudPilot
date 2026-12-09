"""Bug hunt 11-29 / DECISIONS_1130 low items:
- combat 7 / HUNT_exp 6: a dig's "…emerges" line names what came up — it goes on the room's list and the tick doesn't
  wait 2.5 s for a room look the game holds after a dig; no bless-timer 'st' between digs.
- livewalk_A 1: a boss we're timing our way past isn't in attackable() (unless it attacks us).
- EXP_rbox 1: the "Last 10 min" line has the step→room-shown median; an hourly hint when that's over 1.5 s while
  Medium/Heavy encumbered."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_dig_pit_attack"))
from types import SimpleNamespace
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Miserable"
s = Session(cfg, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []; s.log = lambda m, *a, **k: logs.append(m)
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
b, g, w = s.bot, s.state, s.world
b.hostile = lambda rec: True

# ---- 1. dig monsters
MON = next(n for n in ("giant rat", "kobold thief", "orc", "skeleton", "goblin") if w.identify_monster(n))
g.candidates = [(13, 211)]
g.view = RoomView("Treasure field", {"N"}, [], [], [], time.time() - 5)
b._dig_at = time.time() - 1
b.note_line(f"A {MON} emerges from the hole!")
check(f"dig: '{MON} emerges' goes on the room's list", any(sh == MON for sh, _r in g.view.monsters))
check("…and it's attackable at once", any(sh == MON for sh, _r in b.attackable()))
n0 = len(g.view.monsters)
b.note_line(f"A {MON} emerges from the hole!")
check("…not twice", len(g.view.monsters) == n0)
b.note_line("Revolution emerges from the hole!")
b.note_line("The ground collapses beneath you!")
check("…players and non-monsters aren't added", len(g.view.monsters) == n0)
# not after a dig: left alone (arrivals have their own look)
g.view = RoomView("Treasure field", {"N"}, [], [], [], time.time() - 5)
b._dig_at = time.time() - 60
b._dig_mon_at = 0
b.note_line(f"A {MON} emerges from the hole!")
check("no dig lately: not added by this", not g.view.monsters)

# tick: the 2.5 s wait for a fresh look is skipped once a dig named what's here
def gate_passed(ago=0.2):
    called = []
    b.maybe_locate = lambda *a, **k: called.append(1) or True
    g.need_refresh = False
    b._refresh_at = time.time() - ago
    was = s.telnet
    s.telnet = SimpleNamespace(connected=True, send=lambda *a, **k: None)
    try:
        b.tick()
    except Exception as e:
        print("  (tick raised", repr(e), ")")
    del b.maybe_locate
    s.telnet = was
    return bool(called)
g.view = RoomView("Treasure field", {"N"}, [], [], [], time.time() - 5)
b._dig_mon_at = 0
check("(the tick gets that far once the wait's over)", gate_passed(3.0))
check("no dig monsters: tick still waits for the fresh look", not gate_passed())
b._dig_at = time.time() - 1
b.note_line(f"A {MON} emerges from the hole!")
check("dig monster named: tick goes on (attack straight away)", gate_passed())

# no bless 'st' read between digs
buffs = [{"cast": "bles", "on_msg": "You feel blessed"}]
b._st_read = time.time() - 400
b._st_no_timers = 0
b._cool.pop("st_timers", None)
b._dig_at = time.time() - 3
check("digging: no 'st' for bless timers", b._st_due(buffs) is False)
b._dig_at = 0
b._cool.pop("st_timers", None)
check("not digging: 'st' due as before", b._st_due(buffs) is True)

# ---- 2. a boss we're passing isn't attackable
boss = {"num": 999001, "name": "test boss", "exp": 5000, "hp": 500}
other = w.identify_monster(MON)
g.candidates = [(16, 10249)]
g.in_combat = False
g.view = RoomView("Boss room", {"N"}, [("test boss", boss), (MON, other)], [], [], time.time())
b.walking = True
b._boss_passing = ((16, 10249), [boss], time.time())
names = [sh for sh, _r in b.attackable()]
check(f"passing the boss: it's not attackable ({names})", "test boss" not in names and MON in names)
b._aggro = {"test boss": time.time()}; b._aggro_room = {"test boss": g.room}
check("…unless it attacks us", "test boss" in [sh for sh, _r in b.attackable()])
b._aggro = {}
b._boss_passing = None
check("not passing: attackable as before", "test boss" in [sh for sh, _r in b.attackable()])
b.walking = False

# ---- 3. step lag readout + encumbrance hint
b.acct, b.step_gaps, b._acct_since = {}, [], time.time()
b._acct_t = time.time()
for i in range(6):
    t = time.time()
    b._lag_from = (t - 2.0, g.view_seq)
    g.view = RoomView("r", {"N"}, [], [], [], t - 0.1)
    g.view_seq += 1
    b._acct_t = time.time()
    b._account(time.time())
check(f"step lags measured ({getattr(b, 'step_lags', None)})", len(getattr(b, "step_lags", [])) == 6
      and all(1.8 < x < 2.0 for x in b.step_lags))
g.enc = (1430, 2000, "Medium", 63)
logs.clear()
b._acct_since = time.time() - 700
b._acct_t = time.time()
b._account(time.time())
line = next((m for m in logs if m.startswith("Last 10 min")), "")
check(f"Last 10 min shows the step lag ({line})", "step→room shown median 1.9s" in line)
check("Medium + slow steps: hint logged", any("encumbered" in m for m in logs))
logs.clear()
b.step_lags = [2.0] * 6
b._acct_since = time.time() - 700
b._acct_t = time.time()
b._account(time.time())
check("…once an hour at most", not any("encumbered" in m for m in logs))
b._lag_hint_at = 0
g.enc = (300, 2000, "None", 15)
b.step_lags = [2.0] * 6
b._acct_since = time.time() - 700
b._acct_t = time.time()
logs.clear()
b._account(time.time())
check("not encumbered: no hint", not any("encumbered" in m for m in logs))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
