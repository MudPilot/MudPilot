"""Dan, 12-17: looking toward a sound while running / walking ('it looks before it even sees the room') confused the
room tracking — walls. No sound looks right after a step or a run; '@auto-listen off' switches it off remotely."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, remote
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.look_on_sound = True
st.look_ignore_secs = 0
s = Session(st); s._no_log_file = True
s.telnet.sock = object()                                 # feed_line only runs while connected
sent = []
s.send = lambda c, *a, **k: sent.append(c)
s.state.view = RoomView("Path", {"N", "S"}, [], [], [], time.time())
b = s.bot
def hear():
    sent.clear(); s.safety._heard = {}
    s.safety.feed_line("You hear movement to the north.")
    return [c for c in sent if c.startswith("l ")]
check("standing still: looks north", hear() == ["l n"])
b.walking = True; b._step_sent_at = time.time()
check("just stepped on a walk: no look", hear() == [])
b._step_sent_at = time.time() - 10
check("walking but stopped a while (resting/fighting on a loop): looks", hear() == ["l n"])
b.walking = False; b._flee_at = time.time()
check("just ran: no look", hear() == [])
b._flee_at = 0
check("@auto-listen maps to look_on_sound", remote.AUTO_FLAGS.get("listen") == "look_on_sound"
      and "@auto-listen" in remote.COMMANDS if hasattr(remote, "COMMANDS") else remote.AUTO_FLAGS.get("listen") == "look_on_sound")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
