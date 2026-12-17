"""12-14, after an auto-update: the leader came back, a member's automatic '@rego auto' walked the loop off at once, and
the third member — whose '@stop until I'm back' never arrived (the leader had already closed) — was left behind. That
member's 'died' flag from hours before was carried through the restart, so it never went looking, and after 5 minutes
it gave up and sat alone. Now: the leader counts the restart's party as away (an @rego waits for them, up to
comeback_wait_mins, then says who didn't come); a stale death isn't carried over and fighting again clears it; a
follower that can't go to its leader asks it to come back for it, and keeps asking past 5 minutes."""
import os, sys, time, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config, control
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
from mudpilot.megamud_files import MPath
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class T:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass

# --- the leader
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.comeback_wait_mins = 5
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = T(); s._entered = True
logs = []; s.log = lambda m, *a, **k: logs.append(m)
d = tempfile.mkdtemp()
c = control.ControlBox(s, folder=d)
json.dump({"t": time.time(), "party": ["Tommy"], "connected": True}, open(os.path.join(d, "resume.json"), "w"))
c.load_resume()
cb = s.comeback
check(f"the restart's party counts as away ({cb.away})", cb.stepped_away("Tommy"))
b = s.bot
b.resume = {"path": MPath(name="Quaggoths", author="", start_hash="a", end_hash="a"), "loop": True, "after": None}
regos = []
b.rego = lambda: regos.append(1) or True
s.state.party = {"Dimebag": {"t": time.time()}, "Miserable": {"t": time.time()}}
r = s.remote.c_rego("Dimebag", "auto")
check(f"a member's automatic @rego waits for the one still restarting ({r})", "Tommy" in (r or "") and not regos)
cb.feed_line("Tommy started to follow you.")
check("…and goes once they're following again", regos == [1])
# nobody comes: after comeback_wait_mins the held @rego goes, saying who's missing
regos.clear(); logs.clear()
json.dump({"t": time.time(), "party": ["Tommy"], "connected": True}, open(os.path.join(d, "resume.json"), "w"))
c.load_resume()
s.remote.c_rego("Dimebag", "auto")
cb.away["tommy"] = time.time() - cb.AWAY_SECS - 1
cb._rego_check()
check(f"…5 minutes on, it goes and says who didn't come ({logs[-1:]})", regos == [1] and
      any("Tommy didn't come back after the restart" in m for m in logs))

# --- a death from hours ago isn't carried through a restart; fighting again clears it
b.dead_hold = time.time() - 4 * 3600
c.write_resume()
r = json.load(open(os.path.join(d, "resume.json"), encoding="utf-8"))
check(f"old death not written ({r.get('died')})", not r.get("died"))
b.dead_hold = time.time() - 60
c.write_resume()
r = json.load(open(os.path.join(d, "resume.json"), encoding="utf-8"))
check("a fresh one still is", r.get("died"))
os.remove(os.path.join(d, "resume.json"))
b.dead_hold = time.time() - 600
s._exp_after_death(362)
check("exp since the death: the hold is off", not b.dead_hold)

# --- a follower that can't go to its leader asks it to come, and keeps asking past 5 minutes
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Tommy"
f = Session(st2, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); f._no_log_file = True
f.telnet = T(); f._entered = True; f._connected_at = time.time() - 30
flogs = []; f.log = lambda m, *a, **k: flogs.append(m)
f.bot.dead_hold = time.time()                                    # (a fresh death)
f._rejoin = {"leader": "Miserable", "t": time.time(), "asked": 0, "tries": 0, "joined": False}
f.state.candidates = [(1, 1)]
f.state.view = RoomView("Somewhere", {"N"}, [], [], [], time.time()); f.state.view_seq += 1
f._rejoin_tick()
# (Dan, 12-17: a dead follower's @comeback took the party off a boss by sys goto — nothing restarts after a death)
check(f"dead: doesn't ask the leader to come ({f.telnet.sent})",
      not any(x.startswith("/Miserable @comeback") for x in f.telnet.sent))
f.bot.dead_hold = 0                                              # (you started it again)
f._rejoin_tick()
check(f"leader not here, can't go: asks them to come back for it ({f.telnet.sent})",
      any(x.startswith("/Miserable @comeback") for x in f.telnet.sent))
f._rejoin["t"] = time.time() - 400
f._rejoin["cb_asked"] = 0
f.telnet.sent.clear()
f._rejoin_tick()
check("past 5 minutes: still asking, not given up", f._rejoin is not None and
      any(x.startswith("/Miserable @comeback") for x in f.telnet.sent))
check("…and says so once", sum("still asking" in m for m in flogs) == 1)
f._rejoin["t"] = time.time() - f.REJOIN_GIVE_UP - 1
f._rejoin_tick()
check("half an hour on: gives up", f._rejoin is None)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
