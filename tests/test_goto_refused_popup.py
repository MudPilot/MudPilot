"""Qzyphus 12-07 (0.8.227.41): "goto silently (apart from in the log) failing after dismissing message about needing
rope and grapple on first attempt". The first Go to's refusal popped up; every retry re-read the inventory first
('Checking your inventory again before getting rope and grapple') and the refusal came a tick later, from give_up,
outside _started_after — so only the log said why. Now give_up pops it up for your own Go to, once."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import MPath
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, from_bot=False: None
s.on_alert = lambda m: None
pops = []
s.on_no_route = lambda m: pops.append(m)
b = s.bot
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def goto_mp(t):
    mp = MPath(f"Go to {t[0]}/{t[1]} Elders' Council Chambers", "", "", ""); mp.steps = []
    return mp

why = "Not walking 'Go to 16/384 Elders' Council Chambers': you need rope and grapple — none of the shops can be reached"
# 1. your own Go to, refused after the inventory re-check (give_up a tick later): pops up
b._goto_by_user = ((16, 384), time.time())
b._goto_target = (16, 384)
b._gave_up_at = 0
b.give_up(why, goto_mp((16, 384)), None, (16, 384))
check(f"own Go to refused after the re-check pops up ({len(pops)})", len(pops) == 1 and "rope and grapple" in pops[0])

# 2. the same refusal inside _started_after's window: one popup, not two
pops.clear()
t0 = time.time() - 0.01
b._gave_up_at = 0
b.give_up(why, goto_mp((16, 384)), None, (16, 384))
r = b._started_after(t0, (16, 384))
check(f"refused straight away: one popup, not two ({len(pops)}, returned {r})", len(pops) == 1 and r is False)

# 3. a Go to somebody else started (errand, @goto, comeback): no popup
pops.clear()
b._goto_by_user = None
b._gave_up_at = 0
b.give_up(why, goto_mp((16, 384)), None, (16, 384))
check(f"someone else's Go to: no popup ({len(pops)})", not pops)

# 4. your Go to from 20 minutes ago: no popup for a later re-plan
b._goto_by_user = ((16, 384), time.time() - 1200)
b._gave_up_at = 0
b.give_up(why, goto_mp((16, 384)), None, (16, 384))
check(f"old Go to (20 min ago): no popup ({len(pops)})", not pops)

# 5. a loop (not a Go to) that can't start: no Go to popup
b._goto_by_user = ((16, 384), time.time())
lp = MPath("Some loop", "", "", ""); lp.steps = []
b._gave_up_at = 0
b.give_up("Not walking 'Some loop': you need rope and grapple", lp, None, None)
check(f"a loop that can't start: no Go to popup ({len(pops)})", not pops)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
