"""12-12 report: the leader typed 'use silverm' (token of Silvermere) with a member in the party. The party broke, the
member's MudPilot sent '@comeback 2/10111' and the leader walked 364 steps back. Dan: after our own token / sys goto,
@comeback from members is ignored — the leader stays where it landed. Members in the room are told '@party use <token>'
first; anyone who doesn't make it gets '{teleported - come to me: … map M room R}' and walks there; each is invited back
when they turn up."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_teleport_party"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView

ok = True
def check(name, cond):
    global ok; ok &= bool(cond); print(("PASS " if cond else "FAIL ") + name)

DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
CAMP, PIER = (2, 10111), (1, 1813)


def make(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name
    s = Session(st, world_path=DB); s._no_log_file = True
    sent, logs, gotos = [], [], []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): pass
    s.telnet = Tel(); s._entered = True
    s.log = lambda m, *a, **k: logs.append(m)
    s.bot.goto_bg = lambda target, then=None, done=None, **k: gotos.append(tuple(target)) or True
    s.bot.goto = lambda target, then=None, ask=None, **k: gotos.append(tuple(target)) or True
    feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
    return s, sent, logs, gotos, feed


def put(s, room, players=()):
    g = s.state
    g.set_room(room)
    g.view = RoomView(s.world.room(room).name, {"n", "s"}, [], [], list(players), time.time())
    g.view_seq += 1


# ---------------------------------------------------------------- the leader
L, sent, logs, gotos, feed = make("Qzyphus")
c = L.comeback
check("'use silverm' is a teleport token", c.teleport_cmd("use silverm").lower() == "token of silvermere")
check("'sys goto sil' is a teleport", c.teleport_cmd("sys goto sil") == "sys goto sil")
check("'use orange keyring' / 'use healing potion' aren't", not c.teleport_cmd("use orange keyring")
      and not c.teleport_cmd("use healing potion"))

L.bot.x._own_party = True
L.state.party = {"Qzyphus": {}, "Grimor": {}}
put(L, CAMP, ["Grimor"])
L.send("use silverm")                                      # typed by hand
i_party = next((i for i, x in enumerate(sent) if x.lower().lstrip(".") == "@party use token of silvermere"), None)
i_use = next((i for i, x in enumerate(sent) if x == "use silverm"), None)
check(f"the member in the room is told '@party use token of silvermere' first ({sent})",
      i_party is not None and i_use is not None and i_party < i_use)

feed("Grimor is no longer following you.", "Your party has been disbanded.")
L.state.party = {}
check("no @where / fetch after our own teleport", not any("@where" in x for x in sent) and c.fetch is None)
check("log says we teleported (not 'Grimor stopped following')",
      any("we teleported" in m for m in logs) and not any("stopped following — holding" in m for m in logs))
put(L, PIER)                                               # landed on the Pier
c.tick()
n0 = len(sent)
L.remote.c_comeback("Grimor", f"{CAMP[0]}/{CAMP[1]}")      # the member's @comeback
check(f"@comeback ignored — no walk back ({gotos})", not gotos and c.fetch is None)
c.tick()
tell = [x for x in sent[n0:] if x.startswith("/Grimor ") and "come to me" in x]
check(f"told where we are ({tell})", tell and "map 1 room 1813" in tell[0])
c.tick()
check("…once", len([x for x in sent if "come to me" in x]) == 1)
check("holding while they come", c.holding() == "Grimor")

put(L, PIER, ["Grimor"])                                   # they walked in
c.tick()
check("invited back when they turn up", "invite Grimor" in sent)
L.state.party = {"Qzyphus": {"t": time.time() + 1}, "Grimor": {"t": time.time() + 1}}
c.tick()
check("back in the party: nothing left to wait for", not (c.teleport or {}).get("gone") and c.holding() is None)

# no party: no @party, nothing set up
L2, sent2, logs2, gotos2, feed2 = make("Solo")
put(L2, CAMP)
L2.send("use silverm")
check("solo: no @party and no teleport window", not any("@party" in x for x in sent2)
      and getattr(L2.comeback, "teleport", None) is None)

# a later @comeback (window over) is answered as before
c.teleport = None
L.state.party = {"Qzyphus": {}}
put(L, PIER)
c._self_left = 0                                          # (and the @party pause long over)
L.remote.c_comeback("Grimor", f"{CAMP[0]}/{CAMP[1]}")
check(f"outside the window @comeback still fetches ({gotos})", gotos and gotos[-1] == CAMP)

# ---------------------------------------------------------------- the member who didn't make it
F, fsent, flogs, fgotos, ffeed = make("Grimor")
F.bot.x._following = "Qzyphus"
F.state.party = {"Qzyphus": {}, "Grimor": {}}
put(F, CAMP)
ffeed("You are no longer following Qzyphus.")
F.bot.x._following = None
F.state.party = {}
ffeed("Bob telepaths: {teleported - come to me: Pier - map 1 room 1813}")
check("someone else's 'come to me' is ignored", not fgotos)
ffeed("Qzyphus telepaths: {teleported - come to me: Pier - map 1 room 1813}")
check(f"walks to the leader ({fgotos})", fgotos and fgotos[-1] == PIER)
rj = getattr(F, "_rejoin", None) or {}
check("…and asks to rejoin them there", rj.get("leader") == "Qzyphus" and rj.get("no_rego"))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
