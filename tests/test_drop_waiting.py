"""(12-10) Waiting on someone who isn't in the party any more: a typed 'uninvite X' counts even when the game says
nothing (a vortex had split the party), the Party pane lists them as missing, and Drop stops the waiting."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
b, g = s.bot, s.state
class T:
    connected = True
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
b._bring = {"names": ["Jade", "Rage", "Revolution"], "dest": (1, 1), "t": time.time(), "broke": True, "cmd": "go vortex"}
wn = b.waiting_names()
check(f"waiting on Jade, Rage, Revolution ({wn})", set(wn) == {"Jade", "Rage", "Revolution"})
s.send("uninvite rage")
check("typed 'uninvite rage' (not in the party, game silent): not waited for", "Rage" not in b.waiting_names()
      and s.comeback.is_dismissed("Rage"))
b.drop_member("Jade")
check("Drop on Jade: not waited for", "Jade" not in b.waiting_names())
sent = []
b.send = lambda c: sent.append(c)
b.drop_member("Revolution")
check(f"Drop on someone in the party: uninvited ({sent})", sent == ["uninvite Revolution"] and not b._bring)
s.remote.holds["Buddy"] = time.time()
check("an @wait counts as waiting", "Buddy" in b.waiting_names())
b.drop_member("Buddy")
check("…Drop lets go of it", "Buddy" not in b.waiting_names())
s.send("invite rage")
check("invite again: wanted again", not s.comeback.is_dismissed("Rage"))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
