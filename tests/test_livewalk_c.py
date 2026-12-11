"""livewalk_C hunt (2026-11-29, practice-server walks on maps 12-18):
1. a guard too strong to fight at a 'room must be clear' exit (the Shadow Lord on Talgarn's Ruined Bridge 14/10097,
   'jump west') goes round it when there's another way; stops only when there isn't (the deranged priest's 'go hole');
2. a level-50+ caster with Combat off (single-target spells off) and one guard (too few for an area spell) swings
   instead of standing there 5 minutes;
4. a Go to started aboard the Swiftwind waits for the landing and plans from there, instead of 'walk out by hand'."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_livewalk_c"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import Step
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.char_level = 8
s = Session(st, world_path=DB); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
s.on_alert = lambda m: None; s.on_no_route = lambda m: None
b, w, g = s.bot, s.world, s.state
b.held_items = lambda: set()
s.route_char()

# ---- 1. the Shadow Lord at 14/10097 'jump west': round him
g.candidates = [(14, 10097)]; g.max_hp = 104; g.hp = 104; g.level = 8
b.goto((14, 8179))
mp = b.path
d0 = mp.steps[0] if mp and mp.steps else None
check(f"Go to 14/8179 planned through 'jump west' ({d0 and d0.move})", d0 and "jump" in str(d0.move))
lord = w.monster_names.get("shadow lord")
check("the Shadow Lord is in the monster list", lord)
g.view = RoomView("Talgarn, Ruined Bridge", {"E"}, [("Shadow Lord", lord)])
stopped = []
b.stop = (lambda f: (lambda why="Stopped": (stopped.append(why), f(why))[1]))(b.stop)
held = b._guard_first(d0, (14, 10097), time.time())
fe = getattr(w, "failed_edges", None) or {}
check(f"held, not stopped ({stopped})", held and not stopped)
check(f"the exit's struck off ({list(fe)[:3]})", any(k[0] == (14, 10097) and "jump" in str(k[1]) for k in fe))
mp2 = b.path
check(f"a new way there that skips it ({len(mp2.steps) if mp2 else None} steps)",
      b.walking and mp2 and mp2.steps[-1].dest == (14, 8179)
      and not any(s_.room == (14, 10097) and "jump" in str(s_.move) for s_ in mp2.steps))

# ---- 1b. the deranged priest's 'go hole' (16/356) has no other way: still stops
b.stop("reset"); stopped.clear(); fe.clear(); w.forget_routes()
priest = w.monster_names.get("deranged priest")
g.candidates = [(16, 356)]; g.max_hp = 30; g.hp = 30; st.char_level = 55; g.level = 55
s.route_char()
b.goto((16, 543))
step = b.path.steps[0] if b.path and b.path.steps else Step(w.room((16, 356)).mega_hash, 0, "go hole", [], (16, 356),
                                                             (16, 543))
g.view = RoomView("Guarded Hut", {"N"}, [("deranged priest", priest)])
b._guard_at = None
held = b._guard_first(step, (16, 356), time.time())
check(f"the priest's hole, no way round: stops ({stopped[-1:] if stopped else None})",
      held and stopped and "too strong" in stopped[-1])

# ---- 2. L55 mage, Combat off, Nuke on, one guard: _no_melee lets it swing
stopped.clear()
g.max_hp = 613; g.hp = 613; g.max_ma = 400; g.ma = 400
st.char_class = "Mage"; g.char_class = "Mage"
spells = [sp for sp in (w.spells.values() if isinstance(w.spells, dict) else w.spells)
          if (sp.get("Short") or "").lower() in ("mmis", "fbal", "lbol", "esto")]
s.known_spell_dicts = lambda: spells
s.full_caster = lambda: True
st.auto_spells = True; st.auto_nuke = True; st.use_area_min = True; st.multi_min_mobs = 2
st.attack_spells = [spells[0].get("Short")]   # (12-11: no spell set = no spells)
st.auto_combat = True
check(f"Combat on: a caster at 55 doesn't swing ({len(spells)} spells)", spells and b._no_melee(priest))
st.auto_combat = False
check("Combat off, one guard: single-target spells can't go out — it swings", not b._no_melee(priest))

# ---- 4. a Go to started aboard the Swiftwind
st.auto_combat = True; st.char_level = 55; g.level = 55
b.stop("reset"); logs.clear(); fe.clear(); w.forget_routes()
s.route_char()
g.view = RoomView("Aboard the Swiftwind", set(), [])
g.candidates = [(14, 715)]
replans = []
b.replan = lambda t, then=None, ask=None, retry=True, looked=False: replans.append(tuple(t))
r = b.goto((13, 503))
check(f"aboard: not refused, waits for the landing ({b.status}; {b.no_route_msg!r})",
      r and not b.no_route_msg and (b._boat or {}).get("goto") and "At sea" in b.status)
check("…counts as a parked Go to", b.parked())
check(f"still aboard: at sea ({b.status})", b._at_sea(time.time()) and not replans)
g.candidates = [(14, 759)]
check(f"landed at 14/759: the Go to is planned from there ({replans})", not b._at_sea(time.time())
      and replans == [(13, 503)] and not b._boat)
b._boat = None; replans.clear()
b.replan = type(b).replan.__get__(b)
g.candidates = [(14, 759)]
r = b.goto((13, 503))
check(f"from 14/759 the Go to walks ({b.path and len(b.path.steps)} steps)", r and b.walking)
b.stop("reset")
g.candidates = [(14, 715)]
b.goto((13, 503))
b.stop("Stopped")
check("Stop drops the waiting Go to", not b._boat)
print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
