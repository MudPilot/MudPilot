"""0.8.227.10 (Dan: "for the spots that have this room damage that I'm missing... If I manually put something back on
and re-rest, MudPilot shouldn't fight me for at least 10 minutes on it"). Gear you put on yourself stays on for 10
minutes: rest gear, Gear modes and the fighting set coming back after a rest leave its slot alone."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_manual_gear"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.save_quietly = lambda *a, **k: None; st.auto_regen_gear = True
st.gear_modes_on = True
st.gear_modes = {"base": {"Neck": "rainbow stone"}, "combat": {"Neck": "rainbow stone"}}
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
logs = []
s.log = lambda m, *a, **k: logs.append(m)
w, b, g = s.world, s.bot, s.state
sent = []
b.send = lambda c, **k: sent.append(c)
PACK = ("1 runic coin, golden headdress (Head), rainbow stone (Neck), faded shawl (Back), platinum ring (Finger), "
        "rift staff (Weapon Hand), phoenix feather, sparkling pendant, runed cape, white gold ring")
FEATHER = PACK.replace("rainbow stone (Neck)", "phoenix feather (Neck)").replace("phoenix feather,", "rainbow stone,")
g.carrying = PACK; g.level = 62; g.candidates = [(1, 1)]
on, _back = b._regen_gear("rest")
check(f"control: the rest set puts the pendant on ({on})", any("sparkling pendant" in c for c in on))
s.send("eq feather")                                   # you, by hand
check(f"'eq feather' typed: the phoenix feather is kept ({b.manual_kept()})", "phoenix feather" in b.manual_kept())
g.carrying = FEATHER
on, _back = b._regen_gear("rest")
check(f"…the next rest leaves it on ({on})", not any("sparkling pendant" in c for c in on))
check(f"…so does Combat gear ({s.gearmodes.plan('combat')})", not s.gearmodes.plan("combat"))
# you put it on mid-rest, over the pendant: the fighting set coming back doesn't put the stone over it
b._swap, b._swap_back = "rest", ["eq rainbow stone", "eq faded shawl"]
b._save_swap_owed = lambda *a: None
b._swap_cmds = lambda kind: ("", "")
sent.clear()
b.end_swap("done")
check(f"…nor the fighting set after the rest ({sent})", "eq rainbow stone" not in sent and "eq faded shawl" in sent)
# 10 minutes later it's fair game again
b._manual_gear["phoenix feather"] = time.time() - 601
check(f"after 10 minutes Combat gear swaps again ({s.gearmodes.plan('combat')})",
      "wear rainbow stone" in s.gearmodes.plan("combat"))
s.send("eq feather"); s.send("remove feather")
check(f"taking it off yourself ends the hold ({b.manual_kept()})", "phoenix feather" not in b.manual_kept())
s.send("eq feather", from_bot=True)
check("MudPilot's own swaps don't count", "phoenix feather" not in b.manual_kept())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
