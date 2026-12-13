"""12-13 (a player's ask): the leader gave both followers a raft while sneaking by; nobody could tell why they weren't
sneaking. A follower that can't sneak tells its leader why; '@auto-sneak on' says so; a MudPilot leader sneaking by
has them stash the raft when the walk doesn't cross water."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.mkdtemp(), "data"))
from mudpilot import config
from mudpilot.session import Session
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def mk(name):
    st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"; st.my_name = name
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    sent = []
    s.send = lambda t, *a, **k: sent.append(t)
    s.bot.send = lambda t, *a, **k: sent.append(t)
    return s, sent


# follower: carrying a raft, Stealth -1, following Lead
f, fsent = mk("Miserable")
b = f.bot
b.st.stealth, b.st.stealth_read = -1, True
b.st.carrying = "52 runic coins, log raft, golden headdress"
b.x._following = "Lead"
check("can't sneak", b._sneak_hopeless())
check(f"told the leader why ({fsent})", any(t.startswith("/Lead {can't sneak:") and "log raft" in t and "Stealth -1" in t
                                           for t in fsent))
n = len(fsent); b._sneak_hopeless()
check("only once (not every room)", len(fsent) == n)
f.settings.auto_sneak = False
r = f.remote._auto("sneak", "on")
check(f"'@auto-sneak on' says why it can't ({r})", "can't sneak" in r and "log raft" in r)

# leader: sneaking by, member says so, the walk doesn't cross water → @stash raft
L, lsent = mk("Lead")
lb = L.bot
L.state.party = {"Lead": {}, "Miserable": {}}
L.settings.sneak_by = True
L.comeback.leading = lambda: True
lb._walk_needs_boat = lambda: False
lb.note_line("Miserable telepaths: {can't sneak: carrying log raft, Stealth -1}")
check(f"leader has them stash the raft ({lsent})", "/Miserable @stash raft" in lsent)
lb.st.member_loud = {"miserable": [time.time()] * 3}
lsent.clear()
lb.ready = lambda *a, **k: True
L2, l2 = mk("Lead")
L2.state.party = {"Lead": {}, "Miserable": {}}
L2.settings.sneak_by = True
L2.comeback.leading = lambda: True
L2.bot._walk_needs_boat = lambda: True
L2.bot.note_line("Miserable telepaths: {can't sneak: carrying log raft, Stealth -1}")
check("…not when the walk crosses water", not any("@stash" in t for t in l2))
L3, l3 = mk("Lead")
L3.state.party = {"Lead": {}}
L3.bot.note_line("Stranger telepaths: {can't sneak: carrying log raft}")
check("not from someone outside the party", not l3)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
