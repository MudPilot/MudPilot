"""Dan, 12-21 (a player's report): Combat off, the party held in a room waiting on a member's rest, a fat bugbear
berserker hitting them for 3 minutes. "Even with combat off mp should never sit and eat hits": being hit with Combat
off and not getting out of the room (5 s there, no step under way) fights back. Just walked in: walks on as before."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.auto_combat = False
st.auto_spells = False; st.auto_rest = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
s.log = lambda m, *a, **k: logs.append(m)
w, b, g = s.world, s.bot, s.state
g.inv_at = float("inf")
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
room = (1, 364)
r = w.room(room)
mob = next(m for m in w.monsters.values() if m.get("exp", 0) > 0 and m.get("name") and m.get("hp", 0) < 200)
g.candidates = [room]; g.max_hp, g.hp = 300, 250
def run(secs_here):
    sent.clear(); logs.clear(); b._cool.clear()
    b._attack_sent_at = 0; b._melee_on = False
    g.view = RoomView(r.name, set(r.exits), [(mob["name"], mob)])
    g.in_combat = True
    b.walking = False
    now = time.time()
    b._attacked_at = now
    b._room_at = (room, now - secs_here)
    b._combat_off_at = now - 600                # (Combat went off long ago — 12-22: the clock counts from then too)
    for _ in range(3):
        b.tick()
    return [c for c in sent if c.strip()]
out = run(10)
check(f"Combat off, hit, stood 10 s in the room: fights back ({out[:4]}, {[l for l in logs if 'fighting back' in l]})",
      any(mob["name"].split()[-1] in c or c.split()[0] in ("a", "aa", "attack", "bash", "smash", "kill") for c in out)
      and any("fighting back" in l for l in logs))
out = run(1)
check(f"…just walked in: no attack ({out[:4]})", not any("fighting back" in l for l in logs))
st.auto_combat = True
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
