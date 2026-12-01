"""live_1201 (Miserable PVE, 2026-12-01 08:58): a Go to that needs a shop item you can't afford goes to the bank
first (HUNT_1129_realm #4) — but start_path's errand branch then set walking False, killing the bank walk it had just
started. 30 s later "Trip: the walk there stopped", the bank was "just tried", and it walked 64 rooms to the shop
with 0 copper: "couldn't buy the rope and grapple". The bank walk must keep going."""
import os, sys, queue
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n, flush=True)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
st.char_race = "Human"; st.char_alignment = "Good"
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

st.toll_bank_run = True
st.char_level = 10; st.char_class = "Warrior"
g.candidates = [(15, 183)]; g.level = 10
g.carrying = "dagger-ish"; g.keys = ""; g.inv_seq += 1
g.picklocks, g.strength = 0, 30
g.max_hp = g.hp = 70; g.max_hp_read = True
g.wealth = 500
w.forget_routes(); w.refused_doors = {}
s.route_char()
lg = len(s.logs)
b._goto_by_next = "app.goto_dialog"
b.goto((6, 1569), ask=lambda *x: True)
log = "\n".join(s.logs[lg:])
t = s.trips.trip
check(f"short of cash for the mine pass: a bank trip ({log[-200:]})", bool(t) and t.get("kind") == "withdraw")
check(f"...and the walk to the bank is going (walking={b.walking})", b.walking)
title = getattr(b.path, "title", "") if b.path else ""
bank = tuple(t["room"]) if t else None
check(f"...on the bank Go to ({title}, bank {bank})", bool(bank) and title.startswith(f"Go to {bank[0]}/{bank[1]}"))

# 2. Miserable PVE 2026-11-30 15:10:41: 'st' sent, 'mans' cast before its answer came — the answer's (12s) is the old
#    manashield's time left: not its length, and the recast isn't lined up to it
import time
b.stop("Stopped by you"); s.trips.reset("test"); b.errands.cancel()
st.char_level = 64; g.level = 64
mans = {"name": "mans", "cast": "mans", "on_msg": "You are surrounded by a shield of mana!"}
st.buffs = [mans]
mans["secs"], mans["secs_level"] = 206, 64
b._buff_cast["mans"] = time.time() - 194
b.send("st")
time.sleep(0.02)
b._buff_cast["mans"] = time.time()                  # 'Casting mans (due)' right after the st went out
t_cast = b._buff_cast["mans"]
for l in ["Name: Miserable Cunt                   Lives/CP:      7/0",
          "You are surrounded by a shield of mana! (12s)"]:
    b.note_line(l); b.x.note_line(l)
check(f"stale st answer: length not learned as 12 s ({b.learned_duration(mans)})", b.learned_duration(mans) == 206)
check(f"...and the fresh cast's time kept ({b._buff_cast['mans'] - t_cast:+.1f}s)", b._buff_cast["mans"] == t_cast)
need, why = b.buff_status(mans)
check(f"...no recast for minutes ({need}, {why})", not need and why.startswith("recast in")
      and int(why.split()[2].rstrip("s")) > 100)
# the next 'st' (after the cast) is believed again
time.sleep(0.02)
b.send("st")
for l in ["Name: Miserable Cunt                   Lives/CP:      7/0",
          "You are surrounded by a shield of mana! (200s)"]:
    b.note_line(l); b.x.note_line(l)
check(f"an st sent after the cast is used ({b.learned_duration(mans)})", b.learned_duration(mans) in (200, 201))
print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
