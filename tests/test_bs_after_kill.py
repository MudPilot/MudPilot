"""Player report 12-25 (0.8.314), "randomly didn't BS when sneaking": a backstab killed a tunnel horror in one hit,
another walked in 15 s later while sneaking — and got a plain 'a'. The 'just tried a backstab on this one' memory
(for one that failed) stayed after a landed one-hit kill no tick saw. Cleared on "You surprise…"."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.ansi import Style
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
b.log = lambda m, *a, **k: None
line = lambda t: s._line([(t, Style())])
st.bs_attacks, st.attack_cmd, st.bs_cmd = True, "a {target}", "bs {target}"
line("Attempting to sneak...")
b._bs_try = None
check("sneaking: backstab", b._opening_attack("a tunnel horror", "tunnel horror", 1) == "bs tunnel horror")
# the one-hit kill, all between ticks
for t in ("*Combat Engaged*", "You surprise loose an arrow and strike tunnel horror for 481 damage!",
          "The tunnel horror's carapace shatters as it falls dead.", "You gain 6000 experience.", "*Combat Off*"):
    line(t)
line("Attempting to sneak...")
check(f"the next one 15 s later, sneaking: backstab again ({b._bs_try})",
      b._opening_attack("a tunnel horror", "tunnel horror", 1) == "bs tunnel horror")
# a backstab that didn't land still waits out its 20 s on that monster
b._bs_try = ("tunnel horror", time.time())
line("Attempting to sneak...")
check("one that failed: still a plain attack on that one for a bit",
      b._opening_attack("a tunnel horror", "tunnel horror", 1) == "a tunnel horror")
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
