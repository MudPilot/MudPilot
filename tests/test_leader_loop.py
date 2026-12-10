"""(12-10) The leader tells its MudPilot followers the loop it runs and its stash room ('@mpsync loop'); a follower
stashes there."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

# leader side
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Miserable"
s = Session(st)
class T:
    connected = True
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
class L: is_loop = True; title = "Rugged Shore"; filename = "rugged.mp"; steps = []
s.bot._lap_path = L()
s.bot.x.leading = lambda: True
s.bot.x.stash_room = lambda lp=None: (13, 519)
s.partysync._tell_loop(["Revolution"])
check(f"leader tells a MudPilot follower ({sent})", sent == ["/Revolution @mpsync loop 13/519 Rugged Shore"])
s.partysync._tell_loop(["Revolution"])
check("only once (until it changes)", len(sent) == 1)
L.title = "Full Glades"; s.partysync._tell_loop(["Revolution"])
check("again when the loop changes", len(sent) == 2 and sent[-1].endswith("Full Glades"))

# follower side
st2 = config.Settings(); st2.save = lambda *a, **k: None; st2.my_name = "Revolution"; st2.stash_room = "1/100"
f = Session(st2)
f.bot.x.leader = lambda: "Miserable"
f.partysync.command("Stranger", "loop 5/5 Evil")
check("ignored from someone we don't follow", getattr(f.partysync, "leader_loop", None) is None)
f.partysync.command("Miserable", "loop 13/519 Rugged Shore")
check("noted from the leader", f.partysync.leader_loop["stash"] == (13, 519))
check("follower's stash room = the leader's", f.bot.x.stash_room() == (13, 519))
st2.use_leader_stash = False
check("off: its own default again", f.bot.x.stash_room() == (1, 100))
st2.use_leader_stash = True
f.bot.x.leader = lambda: None
check("not following any more: its own", f.bot.x.stash_room() == (1, 100))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
