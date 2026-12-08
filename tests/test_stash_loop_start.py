"""Report 12-07: 'option to auto stash at start of loop if no stash point set'. Ticked, a loop with no stash room of its
own and no default stash uses its first room; off by default; a set stash room (the loop's or the default) still wins."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath, Step
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
x = s.bot.x
loop = MPath(name="Test loop", author="", start_hash="AAAA", end_hash="AAAA")
loop.steps = [Step("AAAA", 0, "N"), Step("CCCC", 0, "S")]
loop.steps[0].room, loop.steps[1].room = (1, 1382), (1, 1383)
path = MPath(name="One way", author="", start_hash="AAAA", end_hash="BBBB")
path.steps = [Step("AAAA", 0, "N")]
path.steps[0].room = (1, 1382)

check("off by default", st.stash_loop_start is False)
check("off: no stash room", x.stash_room(loop) is None)
st.stash_loop_start = True
check("ticked: the loop's first room", x.stash_room(loop) == (1, 1382))
check("the loop passes it, so no extra walk at lap end", not x.stash_at_lap_end(loop))
s.bot._lap_path = loop
check("stash_room() during the lap uses it too", x.stash_room() == (1, 1382))
check("a one-way path isn't a loop: nothing", x.stash_room(path) is None)
# coins only there (Dan, 12-07)
sent = []
x.send = lambda c, *a, **k: sent.append(c)
s.state.candidates = [(1, 1382)]
s.state.coins = {"gold crown": 120}
s.state.carrying = "120 gold crowns, 3 runed stone cudgels"
st.stash_items = ["runed stone cudgel"]
st.stash_coins = ["gold crown"]
s.bot.walking = True
s.bot.leader = lambda: None
x.leader = lambda: None
x._stash_manual_at = 0
s._user_sent_at = 0
s.state.in_combat = False
s.bot.ready = lambda *a, **k: True
did = x.stash_tick()
check(f"at the loop's start: stashes the ticked coins only ({sent})", did and any("gold" in c for c in sent)
      and not any("cudgel" in c for c in sent))
check("a set stash room still stashes items too", len(x.to_stash()) == 2)

st.stash_room = "3/606"
check("a default stash room wins", x.stash_room(loop) == (3, 606))
st.stash_room = ""
st.loop_stash = {x.loop_key(loop): "14/6534"}
check("the loop's own stash room wins", x.stash_room(loop) == (14, 6534))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
