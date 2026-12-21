"""Review 12-20 (review_f) of 1220_party_sim3:
1. The follower's '@party' window ends on "You are now following X." after the crossing broke the party — but a real
   follower re-joins with 'join X' first (players._join on the leader's invite), and comeback.note_sent's join rule
   restarted the window, so it never ended early: a member dropped a few seconds into the next lap was still read as
   the crossing's (no @comeback, never fetched).
2. The escaped follower's @comeback: while our sys goto hasn't landed, the party-broke @comeback is held back and the
   landing asks instead — with the leader from _following / a _followed refreshed in the last 2 min. leader_watch only
   refreshes _followed_t when the tick gets that far (not in a fight), so after a fight of 2+ minutes the landing found
   nobody to ask and no @comeback went at all (before party_sim3 the party-broke one went, with the fight's room)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object(); s._connected_at = time.time() - 60; s._entered = True
sent = []
s.telnet.send_line = lambda c: sent.append(c)
s.state.party = {"Miserable": {}, "Buddy": {}}
cb, x = s.comeback, s.bot.x

# 1. '@party go rift' from the leader, the crossing breaks the party, the leader invites, we join, now following
x.note_line("You are now following Miserable.")
cb.party_move()
cb.feed_line("You are no longer following Miserable.")
x.note_line("You are no longer following Miserable.")
check("the crossing broke the party: moving together", cb.moving_together())
s.send("join Miserable", from_bot=True)
check(f"join sent ({sent})", "join Miserable" in sent)
cb.feed_line("You are now following Miserable.")
x.note_line("You are now following Miserable.")
check("joined back and following: the crossing's window is over", not cb.moving_together())
# a plain join of someone's party (no crossing) still keeps its 10 s
cb._self_left = time.time() - 100
s.send("join Rage", from_bot=True)
cb.feed_line("You are now following Rage.")
check("a join with no '@party' crossing keeps its own 10 s", cb.moving_together())

# 2. escaped after a long fight
sent.clear()
cb._self_left = time.time() - 100
x.note_line("You are now following Miserable.")
x.leader_watch()
x._followed_t = time.time() - 200            # (a 3-minute fight: the tick never got to leader_watch)
s.state.candidates = [(15, 1189)]
s.safety.escape_told = None
s.safety._escape = None
st.sys_gotos, st.sys_goto_cmds = True, "sil"
s.safety._threat = lambda: True
s.state.hp, s.state.max_hp = 10, 200
s.safety._sys_goto_escape("HP 10/200")
check(f"escape: sys goto sent ({sent})", any(c.startswith("sys goto") for c in sent))
cb.feed_line("You are no longer following Miserable.")
x.note_line("You are no longer following Miserable.")
s.state.candidates = [(1, 2189)]
s.safety._escape["done"] = True
s.safety._escaped_tell_leader()
check(f"landed after a long fight: asks the leader to come back ({sent})", "/Miserable @comeback 1/2189" in sent)
# …but an escape while not following anyone asks nobody
sent.clear()
s.safety.escape_told = None
x._followed, x._followed_t, x._following = None, 0, None
s.safety._escape = None
s.state.candidates = [(15, 1189)]
s.safety._sys_goto_escape("HP 10/200")
s.state.candidates = [(1, 2189)]
s.safety._escape["done"] = True
s.safety._escaped_tell_leader()
check(f"solo escape: no @comeback ({sent})", not any("@comeback" in c for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
