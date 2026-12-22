"""(Dan 12-21) Typed 'hide': coins and a known room go straight through; an item where MudPilot doesn't know the room
asks Yes/No (no window: just hides)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None
s = Session(st); s._no_log_file = True
g = s.state
asked = []
s.ask_hide = lambda q: asked.append(q) or False
g.candidates = [(2, 873)]
check("one room (even a look-alike): straight through", s._hide_unsure("hide runed stone cudgel") is False and not asked)
g.candidates = [(2, 873), (2, 874), (2, 875)]
check("coins in an unknown room: straight through", s._hide_unsure("hide 56 gold crowns") is False and not asked)
check("item in an unknown room: asked, No = held", s._hide_unsure("hide runed stone cudgel") is True and len(asked) == 1
      and "3 rooms" in asked[0])
s.ask_hide = lambda q: True
check("Yes = hides", s._hide_unsure("hide runed stone cudgel") is False)
g.candidates = []
s.ask_hide = None
check("no window to ask: hides", s._hide_unsure("hide runed stone cudgel") is False)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
