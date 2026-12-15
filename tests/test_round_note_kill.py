"""12-12 report: 'round summaries not printing when mob dies' - the killing round's lines end in *Combat Off*,
which closed the round before the '» Round: …' line (Settings → Combat → Show my damage at the end of each round)
was due half a second later, so the last round of every fight had no line."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.show_round_damage = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
shown = []
s.on_line = lambda segs: shown.append("".join(t for t, _ in segs))
cl = s.combatlog

# the killing round, as it came in on the report's screen
for ln in ("The large dire wolf bites you for 3 damage!", "Grimor clobbers dire wolf for 74 damage!",
           "You critically whip dire wolf for 100 damage!", "The dire wolf utters a low growl, and dies.",
           "You gain 175 experience.", "*Combat Off*"):
    cl.feed_line(ln)
now = time.time()
check("round closed by *Combat Off*", cl._round is None)
# (12-12, 0.8.227.104 report: "printing too late for killing rounds" — a round *Combat Off* closed is over: no
#  half-second wait, and the session shows it right under the *Combat Off* line, before the look in the same burst)
s._round_note(now)
check(f"the killing round gets its line ({shown})", len(shown) == 1 and shown[0].startswith("» Round: 100 damage · 1 hit (1 crit) · took 3"))
s._round_note(now + 1.0)
check("only once", len(shown) == 1)

# a round already shown before *Combat Off* came in isn't shown again
shown.clear()
cl.feed_line("You whip the orc for 50 damage!")
cl._round["last"] -= 1
s._round_note(time.time())
cl.feed_line("*Combat Off*")
s._round_note(time.time() + 0.6)
check(f"no repeat after Combat Off ({shown})", len(shown) == 1 and shown[0].startswith("» Round: 50 damage · 1 hit"))

# a closed round left unshown (setting was off) doesn't pop up much later
shown.clear()
cl.feed_line("You whip the orc for 60 damage!")
cl.feed_line("*Combat Off*")
s._round_note(time.time() + 10)
check(f"stale closed round: nothing ({shown})", not shown)
# the whole burst through the session: the line comes right after *Combat Off*, before the room look
order = []
s.on_line = lambda segs: None
s._round_note = (lambda f: (lambda now: order.append(("note", f(now)))))(lambda now: s.combatlog.round_note(now))
from mudpilot.ansi import plain
burst = ("You surprise loose an arrow and strike fierce wererat for 427 damage!\r\n"
         "The wererat squeals in agony, and dies!\r\n*Combat Off*\r\nDragon's Teeth Hills, Lookout\r\n"
         "Also here: Grimor.\r\nObvious exits: north, east\r\n")
for segs in s.ansi.feed(burst):
    s._line(segs)
    order.append(("line", plain(segs).strip()))
    if getattr(s, "_round_note_now", False):     # (what Session.poll does after each line)
        s._round_note_now = False
        s._round_note(time.time())
i_off = order.index(("line", "*Combat Off*"))
check(f"right under *Combat Off*, before the look ({order[i_off:i_off + 2]})",
      order[i_off + 1][0] == "note" and (order[i_off + 1][1] or "").startswith("» Round: 427 damage"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
