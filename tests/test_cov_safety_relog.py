"""Coverage (bug hunt 2026-11-29): safety.py's low-HP hang-up arming and the party low-HP relog look
(_party_relog_look): back in, monsters still there = out again (ignore list doesn't count), clear room = stay;
twice at most, then offline; PvP never comes back by itself; NoHang only logs."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
class Tel:
    connected = True
    def close(self): self.connected = False
    def send_line(self, t): pass
s.telnet = Tel()
s.show_down = lambda *a, **k: None
s.on_alert = lambda *a, **k: None
logs = []
_log = s.log
s.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))
sf, g = s.safety, s.state

# ---- low-HP line
st.hangup_low_hp, st.hangup_hp_pct = True, 30
g.max_hp, g.hp, g.max_hp_read = 100, 100, True
g.last_prompt = time.time()
s._connected_at = time.time() - 100
s._entered, s._left_at = True, 0
hung = []
real_hangup = sf.hangup
sf.hangup = lambda r, manual=False: hung.append(r)
sf._was_in = False
sf._low_hp_check()
check("first check in at full HP arms", sf._hp_armed and sf._was_in and not hung)
g.hp = 25
sf._low_hp_check()
check("under the line: hangs up once", len(hung) == 1 and not sf._hp_armed)
g.hp = 20
sf._low_hp_check()
check("a bit lower, disarmed: no second hang-up", len(hung) == 1)
g.hp = 12
sf._low_hp_check()
check("10%+ lower still: hangs up again", len(hung) == 2 and sf._hp_floor == 12)
g.hp = 31
sf._low_hp_check()
check("just over the line: not re-armed yet (3% margin)", not sf._hp_armed)
g.hp = 34
sf._low_hp_check()
check("3% over: re-armed", sf._hp_armed)
sf._was_in = False
g.hp = 20
sf._low_hp_check()
check("coming back in under the line: no hang-up, disarmed", len(hung) == 2 and not sf._hp_armed)
g.hp = 0
sf._was_in, sf._hp_armed = True, True
sf._low_hp_check()
check("0 HP (dead / not read): nothing", len(hung) == 2)
sf.hangup = real_hangup

# ---- party low-HP relog
g.party = {"Miserable": {"hp": 50}, "Revolution": {"hp": 90}}
st.no_hang = False
sf._party_relog = None
sf.hangup("HP 20/100 below 30%")
pr = sf._party_relog
check(f"party low-HP hang-up: back in later, try 1 ({pr})", pr and pr["n"] == 1 and s._want_connected
      and not s.hold_realm and sf.hung_up_until > time.time() + 30)
s.telnet.connected = True
st.ignore_mobs = ["rat"]
g.view = RoomView("Cave", {"N"}, monsters=[("rat", None)])
check("only an ignored monster: room counts as clear", not sf._party_relog_look(g))
check("clear room keeps the bout", sf._party_relog.get("clear") and sf._party_relog["looked"])
check("looked once only", not sf._party_relog_look(g))
sf._party_relog["looked"] = False
g.view = RoomView("Cave", {"N"}, monsters=[("orc", {"name": "orc"}), ("rat", None)])
check("monster still here: out again", sf._party_relog_look(g) and sf._party_relog and sf._party_relog["n"] == 2)
s.telnet.connected = True
sf._party_relog["looked"] = False
sf._party_relog_look(g)
check("third time: offline for good", sf._party_relog is None and s.hold_realm and not s._want_connected
      and sf.hung_up_until == float("inf"))
check("say why in the log", any("staying offline" in l for l in logs))

# ---- (12-19) back in at the Temple Healer: the healer and a wounded messenger (good townsfolk) aren't a threat
s.telnet.connected = True
sf._party_relog = {"n": 1, "t": time.time(), "looked": False}
g.view = RoomView("Temple Healer", {"N"}, monsters=[("wounded messenger", {"name": "wounded messenger", "align": 4}),
                                                    ("healer", {"name": "healer", "align": 4})])
check("good townsfolk only: stays in", not sf._party_relog_look(g) and s.telnet.connected)
sf._party_relog["looked"] = False
g.view = RoomView("Temple Healer", {"N"}, monsters=[("healer", {"name": "healer", "align": 4}),
                                                    ("orc", {"name": "orc", "align": 2})])
check("…an evil monster with them: out again", sf._party_relog_look(g))

# ---- an old bout (10+ min) starts over
s.telnet.connected = True
sf._party_relog = {"n": 2, "t": time.time() - 700, "looked": True}
sf.hangup("HP 10/100 below 30%")
check("10 minutes later it's a new bout", sf._party_relog and sf._party_relog["n"] == 1)

# ---- (log review 12-13) back in to a pitch-black room: can't see if they're still there — out again
s.telnet.connected = True
s._entered = True
st.no_hang = False
sf._party_relog = {"n": 1, "t": time.time() - 5, "looked": False}
g.view = RoomView("(dark)", None, t=time.time())
hung = []
_h = sf.hangup
sf.hangup = lambda why, *a, **k: hung.append(why) or True
sf._party_relog_dark()
check(f"dark after the relog: hangs up again ({hung})", hung and "too dark" in hung[0] and sf._party_relog["looked"])
hung.clear()
sf._party_relog = {"n": 1, "t": time.time() - 5, "looked": False}
g.view = RoomView("Temple", set(), t=time.time())
sf._party_relog_dark()
check("a room you can see: left to the look", not hung and not sf._party_relog["looked"])
sf.hangup = _h

# ---- PvP never by itself; NoHang only logs
s.telnet.connected = True
sf.hangup("PvP: attacked by Bob")
check("PvP: held offline", s.hold_realm and not s._want_connected and sf._party_relog is None
      and sf.hung_up_until == float("inf"))
s.telnet.connected = True
st.no_hang = True
sf._nohang_said = 0
r = sf.hangup("HP 5/100 below 30%")
check("NoHang: stays connected", r is None and s.telnet.connected and any("NoHang is on" in l for l in logs))
st.no_hang = False
check("is_pvp_reason", sf.is_pvp_reason("player seen: Bob") and sf.is_pvp_reason("Attacked by X")
      and not sf.is_pvp_reason("HP 1/2") and not sf.is_pvp_reason(None))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
