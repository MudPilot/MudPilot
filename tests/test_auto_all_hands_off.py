"""Dan 12-14: '@auto-all off|on' is MegaMUD's Hands off switch — one switch with the orange bar. Off stops the walk;
on lifts Hands off and carries on with what '@auto-all off' stopped; a bare one reports it. Typed in your own
command line it works here instead of being said in the room."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b = s.bot
r = s.remote.c_auto_all("Tommy", "")
check(f"bare: on ({r})", r.endswith("on"))
b.walking = True
r = s.remote.c_auto_all("Tommy", "off")
check(f"off → Hands off on ({r})", st.hands_off and not b.paused and "off" in r)
check("bare now reports off", "off" in s.remote.c_auto_all("Tommy", ""))
check("off again: already", "already" in s.remote.c_auto_all("Tommy", "off"))
b.walking = False                        # the session tick stops the walk under Hands off
b.resume = {"path": MPath(name="Loop", author="", start_hash="a", end_hash="a"), "loop": True, "after": None}
regos = []
b.rego = lambda: regos.append(1) or True
r = s.remote.c_auto_all("Tommy", "on")
check(f"on → Hands off off ({r})", not st.hands_off and "on" in r)
check("the stopped walk carries on", regos == [1])
s.remote.c_auto_all("Tommy", "off"); s.remote.c_auto_all("Tommy", "on")
check("not walking at off → no rego at on", regos == [1])
# the old pause counts as off too, and '@auto-all on' clears it
b.paused = True
check("legacy pause reads off", "off" in s.remote.c_auto_all("Tommy", ""))
s.remote.c_auto_all("Tommy", "on")
check("on clears the pause", not b.paused and not st.hands_off)
check("@settings says paused under Hands off",
      (s.remote.c_auto_all("Tommy", "off") and "Hands off" in s.remote.c_settings("Tommy", "")))
s.remote.c_auto_all("Tommy", "on")
# typed in your own command line
from mudpilot.app import App
class Fake:
    pass
f = Fake(); f.s = s; logs = []; f.add_log = logs.append
sent.clear()
check("typed '@auto-all off' handled here", App._own_at(f, "@auto-all off") and st.hands_off and not sent)
check("typed '@AUTO-ALL on' handled", App._own_at(f, "@AUTO-ALL on") and not st.hands_off)
check("other @ commands still go to the game", not App._own_at(f, "@party go n") and not App._own_at(f, "say hi"))
check("typed replies show in the log", len(logs) == 2 and "now off" in logs[0])
# Dan 12-14: Hands off also means no hang-ups of its own
st.no_hang = False
closed = []
s.telnet.close = lambda: closed.append(1)
st.hands_off = True
r = s.safety.hangup("HP 10/300 below 30%")
check("Hands off: no low-HP hang-up", r is None and not closed)
r = s.safety.hangup("player seen: Bob")
check("Hands off: no player hang-up", not closed)
s.safety.pvp_hangup("PvP: Bob", "you")
check("Hands off: no PvP hang-up", not closed)
st.allow_hangup_not_afk = True
check("Hands off: a member's @hangup refused (all-off mode)", "all-off" in (s.remote._hangup_allowed() or ""))
disc = []
s.disconnect = lambda *a, **k: disc.append(1)
class _T:
    connected = True
    def close(self): closed.append(1)
s.telnet = _T()
s.scheduler.run({"action": "log off"})
s.scheduler.run({"action": "relog"})
check("Hands off: scheduled log off / relog skipped", not disc)
st.hands_off = False
s.scheduler.run({"action": "log off"})
check("Hands off off: scheduled log off runs again", disc == [1])
s.safety._nohang_said = 0
s.safety.hangup("HP 10/300 below 30%")
check("Hands off off: hang-ups back", closed == [1])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
