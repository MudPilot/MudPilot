"""2026-11-29 path_refusals sweep (offline Go tos from ~1,550 odd rooms × 6 profiles) + HUNT_1129_realm #2-#4:
- a refusal names the real wall: standing in an avoided area (Black Wasteland) or in rooms that already hurt for your
  whole max HP (White Forest, L10), "No walkable route" no longer lists the rooms round you three times over;
- a door whose 'key' isn't a real item ('Key: 1 [or 31 picklocks/strength]') says so, not "can't fetch item #1";
- fetching an opener (raft + king crab claw) that costs far more than the way through the avoided area asks first;
- an NPC that gives the item after a quest: says what the ask needs, not "won't kill an NPC for it";
- shop errands short of cash go to the bank before the long walk to the shop."""
import os, sys, time, queue
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

P = {"w10": dict(level=10, cls="Warrior", hp=70, pick=0, strength=30, wealth=500),
     "t30": dict(level=30, cls="Thief", hp=390, pick=80, strength=40, wealth=200000)}
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
st.char_race = "Human"; st.char_alignment = "Good"
st.auto_light = True; st.light_cmd = "light torch"  # (0.8.276: with no light, dark lairs on the way through count as dangerous)
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.state.inv_at = float("inf")
class T:
    connected = True
    events = queue.Queue()
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
s.on_no_route = lambda m: None
s.on_alert = lambda m: None
w, b, g = s.world, s.bot, s.state
s._board_fixes()
b._ask_gate_abilities = lambda *a, **k: False
b._reread_flags = lambda *a, **k: False
asked = []


def at(room, prof):
    p = P[prof]
    b.stop("Stopped by you"); b.errands.cancel()
    s.trips.reset("test")
    b._pending_abil = None; b._pending_goto = None
    for k in ("_trip_allow", "_trip_deny", "_hurt_pick_ans", "_avoid_blocked", "_opener_ok", "_way_memo", "_shortcut_no"):
        b.__dict__.pop(k, None)
    st.char_level = p["level"]; st.char_class = p["cls"]
    g.candidates = [tuple(room)]; g.level = p["level"]
    g.carrying = "dagger-ish"; g.keys = ""; g.inv_seq += 1
    g.picklocks, g.strength = p["pick"], p["strength"]
    g.max_hp = g.hp = p["hp"]; g.max_hp_read = True
    g.wealth = p["wealth"]
    w.forget_routes(); w.refused_doors = {}
    s.route_char()


def goto(a, t, prof, ask="yes"):
    at(a, prof)
    asked.clear()
    lg = len(s.logs)
    b._goto_by_next = "app.goto_dialog"
    fn = None if ask is None else (lambda *x: (asked.append(x), ask == "yes")[1])
    r = b.goto(t, ask=fn)
    return r, b.no_route_msg or "", "\n".join(s.logs[lg:])


# 1. standing in Black Wasteland (avoided), L30 thief: the wall is a level / fare, not "an area you avoid" ×3
r, msg, log = goto((3, 743), (14, 3220), "t30")
check(f"in Black Wasteland: refused ({r})", r is False)
check(f"...the message doesn't blame the avoided area ({msg[:160]})", "area you avoid" not in msg)
check("...and names the real wall (a level / a fare)", "level" in msg or "copper" in msg)
# avoided exits, when they are listed: once, after the hard walls
at((15, 10037), "t30")
bl = w.why_no_route((15, 10037), (5, 3639), level=30, have=b.held_items() or set(), avoid=b.avoid_set(), limit=3)
av = [x for x in bl if x[2] == "goes through an area you avoid"]
check(f"why_no_route: an avoided area at most once, and last ({[x[2][:40] for x in bl]})",
      len(av) <= 1 and (not av or bl.index(av[0]) == len(bl) - 1 or all("area you avoid" in x[2] for x in bl[bl.index(av[0]):])))

# 2. L10 (70 HP) in the White Forest (100 a room): walking out is the point — not "White Forest can do 100" ×4
r, msg, log = goto((17, 1700), (5, 245), "w10")
check(f"in the White Forest at 70 HP: refused ({r})", r is False)
check(f"...not for the White Forest rooms round you ({msg[:200]})", "White Forest" not in msg)

# 3. a door with no key in the game, too strong to bash: says so — no "item #1"
r, msg, log = goto((8, 463), (8, 461), "w10")
check(f"Town Gates 8/462 N at strength 30: not walking ({r})", not b.walking)
check(f"...says the door has no key ({msg[:200]})", "no key in the game" in msg and "item #1" not in msg)

# 4. HUNT_1129_realm #2: thief at 3/180 → 1/1 — the claw + raft errand (~340 rooms) vs 115 through Black Wasteland
r, msg, log = goto((3, 180), (1, 1), "t30")
check(f"opener far dearer than the way through: you're asked ({[a[2] for a in asked]})",
      any("Black Wasteland" in str(a[2]) for a in asked))
r, msg, log = goto((3, 180), (1, 1), "t30", ask=None)
check(f"...unattended: not the king crab claw errand ({log[-300:]})", "king crab claw" not in log)

# 5. HUNT_1129_realm #3: the gnome alchemist GIVES the potion of levitation ('ask alchemist potion', quest flag 133)
g.abil_rows[("granted", 133)] = (0, time.time())
r, msg, log = goto((6, 1630), (9, 1177), "t30")
txt = msg + "\n" + log
check(f"an NPC who gives it: no 'won't kill an NPC' for the potion ({msg[:240]})",
      "potion of levitation — MudPilot won't kill" not in txt and "has the potion of levitation" not in txt)
check("...and says what the ask needs (quest flag 133)", "133" in txt)
g.abil_rows.pop(("granted", 133), None)

# 6. HUNT_1129_realm #4: L10 with 500 copper, Go to the Iron Mine (mine pass, 20,000 copper at the guild): bank first
st.toll_bank_run = True
r, msg, log = goto((15, 183), (6, 1569), "w10")
check(f"mine pass dearer than your cash: the bank before the shop ({log[-260:]})",
      "copper short for mine pass" in log and "Bank" in log)
print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
