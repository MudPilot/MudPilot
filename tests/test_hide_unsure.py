"""12-19, Dan: a stash 'in 2/873' (Dragon's Teeth Hills, Omni) was all gone — 33 rooms there look exactly alike and
the board has no 'pro'. A typed 'hide <item>' in a room MudPilot can't be sure of is held once with a warning; typing
it again goes through. A known room, the bot's own hides and plain 'hide' (yourself) are never held."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
out = []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): out.append(x)
    def close(self): pass
s.telnet = T(); s._entered = True
alerts = []; s.on_alert = lambda m: alerts.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
s.bot.locate_off = lambda: True                 # (Omni: no 'pro')
s.state.candidates = [(2, 873)]
s.send("hide icehammer")
check(f"look-alike hills room, no 'pro': held with a warning ({alerts[-1][:70] if alerts else ''}…)",
      not any("hide icehammer" in x for x in out) and alerts and "33 rooms" in alerts[-1])
s.send("hide icehammer")
check("typed again: hidden", any("hide icehammer" in x for x in out))
out.clear()
s.send("hide")
check("plain 'hide' (yourself) never held", any(x.strip() == "hide" for x in out))
out.clear()
s.send("hide blood lance", from_bot=True)
check("the bot's own hides aren't held", any("hide blood lance" in x for x in out))
out.clear()
s.state.candidates = [(2, 873), (2, 874)]
s.send("hide sandals")
check("two candidate rooms: held", not out)
out.clear()
s.state.candidates = [(1, 1)]                    # a one-of-a-kind room
s.send("hide sandals")
check("a room it's sure of: straight through", any("hide sandals" in x for x in out))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
