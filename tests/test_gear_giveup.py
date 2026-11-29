"""0.8.227.14: Revolution's gear modes sent 'wield runed petrified staff' + 'i' 209 times in 20 minutes, every one
answered "Your command had no effect." (the game won't let him wield it). After two tries that didn't stick, the item is
left alone for GIVE_UP_SECS; one that does go on is never held back."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config, gearmodes
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
sent = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
g = s.gearmodes
ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)
st.gear_modes_on = True
st.gear_modes = {"base": {"Weapon Hand": "runed petrified staff"}, "combat": {"Torso": "silk robe"}}
inv = "padded robe (Torso), runed petrified staff, silk robe"
def flip(mode):
    """change mode and let tick apply it"""
    s.state.in_combat = mode == "combat"
    g._sent_at = 0
    g.tick(); g._since -= 5; g.tick()
s.state.carrying = inv
total = 0
for i, mode in enumerate(["base", "combat", "base", "combat", "base", "combat", "base"]):
    sent.clear()
    if i == 0:
        g._applied = None
    flip(mode)
    total += sent.count("wield runed petrified staff")
    s.state.carrying = inv                       # the game never takes it
check(f"7 mode changes (Combat keeps Base's weapon): wield sent twice, then left alone ({total})", total == 2)
# one that does go on: worn → its count is cleared, and it's sent again whenever it's off
g._tried.clear()
st.gear_modes = {"base": {"Weapon Hand": "quarterstaff"}, "combat": {"Weapon Hand": "rift staff"}}
s.state.carrying = "rift staff (Weapon Hand), quarterstaff"
sends = 0
for i in range(4):
    sent.clear(); g._applied = None; s.state.in_combat = False
    g._sent_at = 0; g.tick(); g._since -= 5; g.tick()
    sends += sent.count("wield quarterstaff")
    s.state.carrying = "quarterstaff (Weapon Hand), rift staff"   # it went on
    sent.clear(); s.state.in_combat = True
    g._sent_at = 0; g.tick(); g._since -= 5; g.tick()
    s.state.carrying = "rift staff (Weapon Hand), quarterstaff"
check(f"an item that goes on: sent every time it's needed (4 of 4: {sends})", sends == 4)
# time's up: tried again
g._tried["runed petrified staff"] = [2, time.time() - gearmodes.GIVE_UP_SECS - 1, True]
st.gear_modes = {"base": {"Weapon Hand": "runed petrified staff"}}
s.state.carrying = inv; s.state.in_combat = False
sent.clear(); g._applied = None; g._sent_at = 0; g.tick(); g._since -= 5; g.tick()
check(f"after {gearmodes.GIVE_UP_SECS // 60} min: tried again ({sent})", "wield runed petrified staff" in sent)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
