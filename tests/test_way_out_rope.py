"""The way back out needs a shop item a room command uses (pathing_stock 12-20, Stock map sweep): Pit Bottom 7/1524
(the Massive Black Worm) — its only way out is 'climb hole', which needs a rope and grapple. A Go to there was refused
"no way back out … (needs rope and grapple, which you don't carry)", while a way out through an item exit (Dark-Elf
City's Large Hole) has its rope bought first. Now the rope is fetched first here too."""
import os, sys, time, tempfile, queue
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
config.DATA_DIR = tempfile.mkdtemp()
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name)


st = config.Settings(); st.save = lambda: None; st.char_level = 55; st.my_name = "Tester"; st.board = "Stock"
st.auto_get_items = True; st.bash_key_doors = False; st.check_needed_items = True
st.char_class = "Mage"; st.char_race = "Human"; st.char_alignment = "Good"
s = Session(st); s._no_log_file = True
s.world = WorldDB(os.path.join(here, "mudpilot", "bundled", "Stock.db")); s.state.world = s.world
s.sent = []


class T:
    connected = True
    events = queue.Queue()
    def send_line(self, x): s.sent.append(x)
    def send_raw(self, x): pass
    def close(self): pass


s.telnet = T(); s._entered = True; s.state.level = 55
s.on_no_route = lambda m: None
s.on_alert = lambda m: None
s.state.carrying = "astral staff (Weapon Hand)"; s.state.keys = ""; s.state.inv_seq += 1
s.state.picklocks, s.state.strength = 40, 60
s.state.hp = s.state.max_hp = 700; s.state.max_hp_read = True
s.state.wealth = 200000
s.bot._reread_flags = lambda target: False
s.state.candidates = [(1, 1)]
s.state.inv_at = time.time()
w = s.world
rope = int((w.item_names.get("rope and grapple") or {}).get("num") or 0)
pit = w.room((7, 1524))
check("set-up: Pit Bottom's way out is 'climb hole' needing the rope and grapple",
      rope and any(rope in [int(i) for i in ((getattr(e, "req", None) or {}).get("items") or [])]
                   for e in pit.exits.values()))
log0 = len(s.logs)
s.bot.goto((7, 1524))
logs = s.logs[log0:]
check("not refused for the way back out " + str([l for l in logs if "Not going" in l][:1]),
      not any("no way back out" in l for l in logs))
act = s.bot.errands.active
items = [t["num"] for t in ((act or {}).get("todo") or [])]
check(f"the rope and grapple is fetched first (errands {items}; log {[l for l in logs if 'way back out' in l][:1]})",
      rope in items or any("way back out of" in l and "rope and grapple" in l and "getting it first" in l for l in logs))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
