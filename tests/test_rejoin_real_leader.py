"""Dan, 12-16 (Omni, after an update): Miserable logged off first, so Tommy joined Dimebag for a second and came back
asking Dimebag for an invite — "not in my room" for 5 minutes. And Miserable's one invite on getting back in was
answered "You don't see Tommy here!" (with '!'), which wasn't read, so it walked the loop without him.
A follower asked for an invite points at its leader, the asker switches to that leader, and 'here!' counts."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.party_comeback = True
    st.reinvite_after_reconnect = True
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    s.log = lambda m, *a, **k: None
    return s

# Dimebag follows Miserable; Tommy asks Dimebag for an invite
d = make("Dimebag")
d.bot.x._following = "Miserable"
out = d.remote.c_invite("Tommy", "")
check(f"a follower points at its leader ({out})", out and "I follow Miserable" in out)
d.bot.x._following = None

# Tommy, rejoining Dimebag, hears that: asks Miserable instead
t = make("Tommy")
t._rejoin = {"leader": "Dimebag", "t": time.time() - 30, "asked": time.time(), "tries": 3, "joined": False}
t._rejoin_redirect("Dimebag telepaths: {not inviting: I follow Miserable — ask Miserable}")
check(f"rejoin switches to the real leader ({t._rejoin['leader']})", t._rejoin["leader"] == "Miserable")
check("…and asks again straight away", t._rejoin["tries"] == 0 and t._rejoin["asked"] == 0)
t._rejoin_redirect("Bob telepaths: {not inviting: I follow Joe — ask Joe}")
check("someone else's answer changes nothing", t._rejoin["leader"] == "Miserable")

# Miserable, back in: invite answered "You don't see Tommy here!" — wait for him
m = make("Miserable")
m.send = lambda c, from_bot=False: None
m.state.candidates = [(6, 1238)]
m.state.party = {"Miserable": {}, "Dimebag": {}}
m.bot.x._own_party = True
m._reinvite, m._reinvite_at = ["Tommy"], time.time() - 1
m._reinvite_tick()
m.comeback.feed_line("You don't see Tommy here!")
check(f"'here!' (Omni): the loop waits for him ({m.comeback.holding()})", m.comeback.holding() == "Tommy")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
