"""(12-10) PvP mode: its own settings (the 'PvP' config profile), ranked curses (#1 until it lands, then #2), and
attacking a player yourself turns it on."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Miserable"
st.hangup_on_pvp = True; st.attack_spells = ["mmis"]; st.rest_below_hp = 60
s = Session(st); s._no_log_file = True
b, g, x = s.bot, s.state, s.bot.x
logs, sent = [], []
b.log = lambda m, *a, **k: logs.append(m)
x.send = lambda c: sent.append(c)
# 1. PvP on: settings you don't change follow your usual ones; the ones you change are PvP's own
x.set_pvp_mode(True, "test")
check("PvP on: fights back, no PvP hang-up", st.pvp_mode and not st.hangup_on_pvp and st.pvp_auto_fight)
check("…everything else is your usual settings", st.attack_spells == ["mmis"] and st.rest_below_hp == 60)
st.rest_below_hp = 80
st.pvp_spells = [{"cast": "enta", "tries": 3}, {"cast": "slep"}]
x.set_pvp_mode(False, "test")
check("PvP off: usual settings back", st.rest_below_hp == 60 and st.hangup_on_pvp and not st.pvp_spells
      and not st.pvp_mode)
check(f"…PvP keeps only what you changed ({sorted(st.pvp_overrides)})", set(st.pvp_overrides) == {"rest_below_hp", "pvp_spells"})
st.attack_spells = ["lbol"]                       # changed in your usual settings
x.set_pvp_mode(True, "test")
check("PvP on again: your PvP changes", st.rest_below_hp == 80 and [p["cast"] for p in st.pvp_spells] == ["enta", "slep"])
check("…and an unchanged one mirrors your usual (changed since) value", st.attack_spells == ["lbol"])
st.rest_below_hp = 60                             # set back to the usual value: no longer PvP's own
x.set_pvp_mode(False, "test"); x.set_pvp_mode(True, "test")
check("set back to the usual value: mirrors again", "rest_below_hp" not in st.pvp_overrides)

# 2. ranked curses
g.view = RoomView("Arena", {"N"}, [], [], ["Rage"], time.time()); g.view_seq += 1
x.start_pvp("Rage", "test")
x.is_friend = lambda n: False
def rnd():
    b._cool["pvp_round"] = 0
    return x.pvp_tick()
rnd()
check(f"round 1: #1 entangle ({sent[-1]})", sent[-1] == "enta Rage")
x.note_line("You attempt to cast entangle, but fail.")
x._pvp_pending["t"] -= 2
rnd()
check(f"it failed: entangle again next round ({sent[-1]})", sent[-1] == "enta Rage")
x._pvp_pending["t"] -= 2
rnd()
check(f"it landed: #2 sleep ({sent[-1]})", sent[-1] == "slep Rage")
x.note_line("Rage resists your spell!")
x._pvp_pending["t"] -= 2
rnd()
check("Rage resisted sleep: sleep again", sent[-1] == "slep Rage")
x._pvp_pending["t"] -= 2
rnd()
check(f"both on: the attack spell ({sent[-1]})", sent[-1].startswith("c lbol") or "lbol" in sent[-1])
x._pvp_curse["enta"]["up"] -= 10000
rnd()
check("entangle wore off: #1 again first", sent[-1] == "enta Rage")
# tries run out (try 1 just went out)
for i in range(3):
    x._pvp_pending["failed"] = True; x._pvp_pending["t"] -= 2
    rnd()
check(f"entangle resisted 3 times: on to the next ({sent[-1]})", sent[-1] != "enta Rage")

# 3. attacking a player yourself turns PvP on
x.set_pvp_mode(False, "test"); x.stop_pvp()
check("off", not st.pvp_mode)
g.view = RoomView("Arena", {"N"}, [], [], ["Jade the Mystic"], time.time()); g.view_seq += 1
s.bot.manual.note_cmd("enta jade")
check("typed 'enta jade': PvP on, fighting Jade", st.pvp_mode and x.pvp_target == "Jade")
x.set_pvp_mode(False, "test"); x.stop_pvp()
g.party = {"Miserable": {}, "Jade": {}}
s.bot.manual.note_cmd("enta jade")
check("not at a party member", not st.pvp_mode)
# 4. start-up: off again, usual settings back
x.set_pvp_mode(True, "t")
st.rest_below_hp = 85
import copy
st2 = copy.deepcopy(st); st2.save = lambda *a, **k: None
s2 = Session(st2)
check("start-up: PvP off, usual settings", not st2.pvp_mode and st2.hangup_on_pvp and st2.rest_below_hp == 60
      and st2.pvp_overrides.get("rest_below_hp") == 85)
# 5. (12-10, .86 bug) PvP is never a manual/auto mode default: a loop starting never switches it on
x.set_pvp_mode(False, "t")
st.mode_defaults = {"auto": {"pvp_mode": True, "auto_combat": True}, "manual": {"pvp_mode": True}}
s.bot._mode = "manual"; s.bot.set_mode("auto")
check("a loop starting (auto mode) doesn't switch PvP on", not st.pvp_mode and not st.pvp_base)
import json, tempfile
d = config.asdict(st) if hasattr(config, "asdict") else __import__("dataclasses").asdict(st)
d["mode_defaults"] = {"auto": {"pvp_mode": True}}
d["pvp_mode"] = True
fd, path = tempfile.mkstemp(suffix=".json"); os.close(fd)
json.dump(d, open(path, "w", encoding="utf-8"), default=str)
config.Settings.profile_path = staticmethod(lambda name: path)
st3 = config.Settings.load("X")
check(f"saved mode defaults lose pvp_mode on load ({st3.mode_defaults})", "pvp_mode" not in (st3.mode_defaults.get("auto") or {}))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
