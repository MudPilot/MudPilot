"""Report 12-21 (Grimor, 0.8.304): "sent comeback after uninvited from party". The leader, standing in the same room,
took the member out of the party; the member read "You are no longer following Mayhem." as a broken party and sent
'/Mayhem @comeback 1/866' to someone already in its room. Now: the leader's MudPilot tells the member first
('@mpsync uninvited'), and without that word a leader still in the room after a fresh look isn't asked. A leader
who really left (a portal, a run) still gets @comeback."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_uninvite_no_comeback"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.party_sync = True; st.party_comeback = True
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    wire = []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): wire.append(x)
        def close(self): self.connected = False
    s.telnet = Tel(); s._entered = True
    return s, st, wire

def view(players, t=None):
    return RoomView("Dark Cave", "Dark Cave", [], [], list(players), t or time.time())

ROOM = (1, 866)

def member():
    g, gcfg, gwire = make("Grimor")
    g.state.party = {"Mayhem": {}, "Grimor": {}}
    g.bot.x._following = "Mayhem"; g.bot.x._followed = "Mayhem"
    g.state.candidates = [ROOM]
    g.state.view = view(["Mayhem", "Runthing"], time.time() - 3)
    g.comeback._self_left = 0
    return g, gwire

# ---- leader side: typing 'uninvite grim' tells Grimor's MudPilot first
m, mcfg, mwire = make("Mayhem")
m.state.party = {"Mayhem": {}, "Grimor": {}}
m.partysync.peers = {"Grimor": {"me": {"lvl": 14}}}
m.bot.x._own_party = True
m.send("uninvite grim")
tell = [i for i, c in enumerate(mwire) if c == "/Grimor @mpsync uninvited"]
un = [i for i, c in enumerate(mwire) if c == "uninvite grim"]
check(f"leader tells Grimor ahead of the uninvite ({mwire})", tell and un and tell[0] < un[0])
mwire.clear()
m.bot.drop_member("Grimor")
check(f"…the Party pane's Drop too ({mwire})", "/Grimor @mpsync uninvited" in mwire
      and mwire.index("/Grimor @mpsync uninvited") < mwire.index("uninvite Grimor"))
mwire.clear()
m.state.party = {"Mayhem": {}, "Grimor": {}}
m.send("uninvite grim", from_bot=True)
check(f"…not for an uninvite MudPilot sends itself ({mwire})", "/Grimor @mpsync uninvited" not in mwire)

# ---- member told it's meant: no @comeback
g, gwire = member()
g.partysync.command("Mayhem", "uninvited")
g.comeback.feed_line("You are no longer following Mayhem.")
g.bot.x._following = None
for _ in range(3):
    g.comeback.tick()
check(f"told it's meant: no @comeback ({gwire})", not any("@comeback" in c for c in gwire))

# ---- not told (older leader / MegaMUD), leader still standing here: look, then no @comeback
g, gwire = member()
g.comeback.feed_line("You are no longer following Mayhem.")
g.bot.x._following = None
check(f"leader in the room: looks first, nothing sent yet ({gwire})", "" in gwire and
      not any("@comeback" in c for c in gwire))
g.comeback.tick()
g.state.view = view(["Mayhem", "Runthing"])          # the fresh look: still here
time.sleep(0.01); g.state.view.t = time.time()
g.comeback.tick()
check(f"…still here after the look: no @comeback ({gwire})", not any("@comeback" in c for c in gwire))

# ---- leader in the room list but gone by the fresh look (a portal): @comeback as before
g, gwire = member()
g.comeback.feed_line("You are no longer following Mayhem.")
g.bot.x._following = None
time.sleep(0.01)
g.state.view = view(["Runthing"])
g.comeback.tick()
check(f"gone by the fresh look: @comeback ({gwire})", "/Mayhem @comeback 1/866" in gwire)

# ---- leader already gone from the room: straight @comeback (unchanged)
g, gwire = member()
g.state.view = view(["Runthing"], time.time() - 3)
g.comeback.feed_line("You are no longer following Mayhem.")
check(f"leader not here: @comeback at once ({gwire})", "/Mayhem @comeback 1/866" in gwire)

# ---- no fresh look in 5 s and they walked out: @comeback
g, gwire = member()
g.comeback.feed_line("You are no longer following Mayhem.")
g.bot.x._following = None
g.state.member_moves = {"mayhem": (time.time(), "out")}
g.comeback._left_here = ("Mayhem", time.time() - 6)
g.comeback.tick()
check(f"no look back, they walked out: @comeback ({gwire})", "/Mayhem @comeback 1/866" in gwire)
# ---- report 01-02 (Qzyphus): a board where Enter doesn't redraw the room — no look back, no line saying they left:
#      a real 'l' first, and still nothing back: no @comeback to a leader who may well be standing here
g, gwire = member()
g.comeback.feed_line("You are no longer following Mayhem.")
g.bot.x._following = None
g.state.view = view(["Mayhem", "Runthing"], time.time() - 20)   # (the look from before it: nothing new came back)
g.comeback._left_here = ("Mayhem", time.time() - 6)
gwire.clear()
g.comeback.tick()
check(f"no look back: a real 'l' first, no @comeback yet ({gwire})", "l" in gwire and
      not any("@comeback" in c for c in gwire))
g.comeback._left_here = ("Mayhem", time.time() - 6, "l")
g.comeback.tick()
check(f"…still nothing, nobody left: no @comeback ({gwire})", not any("@comeback" in c for c in gwire))

# ---- report 01-02: joined the leader in this room (their invite) — never 'left behind' 30 s later for want of a look
g, gwire = member()
g.bot.x._following = None; g.state.party = {}
g.state.view = view(["Runthing"], time.time() - 60)          # the last look is from before they walked in
g.bot.x.note_line("You are now following Mayhem.")
mv = (g.state.member_moves or {}).get("mayhem")
check(f"joining counts as the leader being here ({mv})", mv and mv[1] == "in")

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
