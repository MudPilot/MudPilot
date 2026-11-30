"""Cures (bug hunt 2026-11-29): when we free a knocked-down member ourselves, our 'You cast freedom on X' line
cleared their 'held' — so their @ok never let the walk go and it waited the full 30 s (Revolution ~70 times a day,
Evolution as leader too). Also: chat ("Rage gossips: hydras dead") isn't a new death line for review."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b.x.send = lambda c, *a, **k: sent.append(c)
gs.party = {"Revolution": {"hp": 100, "t": time.time()}, "Miserable": {"hp": 90, "t": time.time()}}
care = b.x.care

# 1. knocked down, we free them, they say @ok -> the walk goes at once
care.feed_line('Miserable says "@held"')
check("@held holds the walk", "member down" in (getattr(b, "holds", {}) or {}))
care.feed_line("You cast freedom on Miserable!")
check("cure line clears their 'held'", "held" not in care.cond.get("Miserable", {}))
care.feed_line('Miserable says "@ok"')
check("their @ok after our freedom lets the walk go", "member down" not in (getattr(b, "holds", {}) or {}))
check("... and the 30 s timer is off", not getattr(b, "_member_down_until", 0))

# 2. someone else frees them (a third member's line) -> same
care.feed_line('Miserable says "@held"')
care.feed_line("Evolution casts freedom on Miserable!")
care.feed_line('Miserable says "@ok"')
check("@ok after someone else's freedom lets the walk go", "member down" not in (getattr(b, "holds", {}) or {}))

# 3. plain @held / @ok, no cure (unchanged)
care.feed_line('Miserable says "@held"')
care.feed_line('Miserable says "@ok"')
check("plain @held then @ok still lets go", "member down" not in (getattr(b, "holds", {}) or {}))

# 4. a stray @ok with no hold of theirs doesn't touch another source's hold
b.hold("member down", "Miserable can't move")
care._freed = {}
care.feed_line('Miserable says "@ok"')
check("stray @ok (nothing held/freed) leaves the hold as before", "member down" in b.holds)
b.release("member down")

# 5. chat is never a death line
mr = s.msgrules
mr.review = []
mr.save_review = lambda: None
mr._recent = ["Rage gossips: hydras dead", "You gain 1,000 experience."]
mr._capture_death()
check("gossip 'hydras dead' not captured", not mr.review)
mr._recent = ["The tasloi hunter falls backward, dead.", "You gain 1,000 experience."]
mr._capture_death()
check("a real new death line still captured", len(mr.review) == 1)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
