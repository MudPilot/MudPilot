"""Dan, 2026-12-09 (Omni): Miserable walked into Dimebag's room and asked '@invite' — 'not inviting yet: you're not in
my room', twice, off Dimebag's old room view. Someone the last view didn't show: look first, then invite or say no."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object(); s._connected_at = time.time() - 60
sent, replies = [], []
s.telnet.send_line = lambda c: sent.append(c)
r = s.remote
r.reply = lambda ch, who, text: replies.append((ch, who, text))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g = s.state

def view(players):
    g.view = RoomView("Dark Cave", {"W"}, [], [], players, time.time()); g.view_seq += 1

view([])
r._channel = "telepath"
out = r.c_invite("Miserable", "")
check(f"not in the old view: no 'not in my room' yet ({out})", out is None)
check(f"…looks first ({sent})", "" in sent and not any(c.startswith("invite") for c in sent))
r._invite_tick()
check("…nothing while waiting for the look", not replies)
view(["Miserable"])
sent.clear(); r._invite_tick()
check(f"he's there after all: invited ({sent})", "invite Miserable" in sent)
check(f"…and told ({replies})", replies and replies[-1][2] == "inviting Miserable" and replies[-1][0] == "telepath")

replies.clear(); sent.clear()
view([])
r.c_invite("Miserable", "")
view([])
r._invite_tick()
check(f"really not here: 'not in my room' after the look ({replies})",
      replies and "not in my room" in replies[-1][2] and not any(c.startswith("invite") for c in sent))

replies.clear(); sent.clear()
view(["Miserable"])
check("in the view already: invited straight away", r.c_invite("Miserable", "") == "inviting Miserable"
      and "invite Miserable" in sent)

replies.clear(); sent.clear()
view([])
r.c_invite("Miserable", "")
r._invite_waits[-1]["t"] -= 5                     # the look never came back
r._invite_tick()
check(f"no answer to the look in 4 s: says no anyway ({replies})", replies and "not in my room" in replies[-1][2])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
