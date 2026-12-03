"""0.8.227.25 @reloop invites (Dan, 2026-12-02: "should just run the last loop it was running as well as invite
whoever it was looping with assuming they're in the room")."""
import os, sys, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
wire = []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): wire.append(x)
    def close(self): pass
s.telnet = Tel(); s._entered = True
b, g = s.bot, s.state
g.view = types.SimpleNamespace(players=[], monsters=[], items=[], name="x")

# looping and leading: the party is remembered
b.walking, b.loop = True, True
g.party = {"Miserable": {}, "Revolution": {}, "Buddy": {}}
b.note_loop_mates()
check(f"remembers loop mates ({st.last_loop_mates})", st.last_loop_mates == ["Buddy", "Revolution"])
g.party = {}
b.note_loop_mates()
check("a party break mid-loop doesn't wipe them", st.last_loop_mates == ["Buddy", "Revolution"])
b.x._following = "Rage"; g.party = {"Rage": {}, "Miserable": {}}
b.note_loop_mates()
check("following someone else: not recorded", st.last_loop_mates == ["Buddy", "Revolution"])
b.x._following = None
b.walking = b.loop = False

# @reloop: invites the ones here, not the ones away or already in the party
r = s.remote
loopmp = types.SimpleNamespace(title="Tidepool", resolved=False, steps=[], filename="tide.mp")
b.last_loop_mp = lambda: loopmp
started = []
r._loop_from_here = lambda mp: (started.append(mp), f"looping '{mp.title}'")[1]
r._busy = lambda: None
g.view.players = ["Revolution", "Quirk"]
g.party = {}
wire.clear()
ans = r.c_reloop("Revolution", "")
check(f"loops ({ans})", started == [loopmp])
check(f"invites Revolution (here), not Buddy (away) or Quirk ({wire})",
      "invite Revolution" in wire and not any("Buddy" in w or "Quirk" in w for w in wire))
check("…and says so", "inviting Revolution" in ans)

g.party = {"Miserable": {}, "Revolution": {}}
wire.clear(); started.clear()
r.c_reloop("Revolution", "")
check(f"already in the party: no invite ({wire})", not any(w.startswith("invite") for w in wire))

# was following someone: leaves, then invites (the stale party list doesn't count)
b.x._following = "Rage"
g.party = {"Rage": {}, "Miserable": {}, "Revolution": {}}
wire.clear()
r.c_reloop("Revolution", "")
check(f"left Rage's party, invites Revolution ({wire})", "leave" in wire and "invite Revolution" in wire)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
