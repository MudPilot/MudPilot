"""Dan, 12-26 (phone, Boss hunts): lady of the dark "should be up (due 3d 14h ago)" — "we killed it today". The Omni
party killed her three times that day in her pitch-black room (15/290): "The lady of the dark lets out a unearthly wail
before vanishing!" then "You gain 100000 experience." The dark room's list is a guess that keeps her on it, so she
never went 'gone after the exp', and the hunt ended "wasn't there (someone got it first?)" with no clock started.
A boss's own death line just before exp worth it is the kill."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.send = lambda c, from_bot=False: None
s.bosses.save = lambda: None
lady = s.world.boss_named("lady of the dark")
check(f"Paradigm knows lady of the dark as a boss ({lady and lady['num']})", bool(lady))
num = str(lady["num"])
s.bosses.data = {num: {"name": "lady of the dark", "kills": [], "hunt": True}}
logs = []
s.log = lambda m, *a, **k: logs.append(m)
def feed(*lines):
    for ln in lines:
        for segs in s.ansi.feed(ln + "\r\n"):
            s._line(segs)
        s.state.feed_partial(s.ansi.partial_text())
feed("[HP=409/MA=14]:", "The room is pitch black - you can't see anything", "[HP=409/MA=14]:",
     "Tommy moves to attack lady of the dark.", "*Combat Engaged*", "[HP=409/MA=14]:",
     "You smash lady of the dark for 165 damage!", "[HP=409/MA=14]:",
     "Tank skewers lady of the dark for 215 damage!", "[HP=409/MA=14]:",
     "The lady of the dark lets out a unearthly wail before vanishing!", "[HP=409/MA=14]:",
     "You gain 100000 experience.", "[HP=409/MA=14]:", "*Combat Off*", "[HP=409/MA=14]:",
     "The room is pitch black - you can't see anything", "[HP=409/MA=14]:")
r = s.bosses.data[num]
check(f"dark room: her kill is recorded ({[l for l in logs if 'Boss' in l]})",
      r.get("dead_since") and len(r.get("kills", [])) == 1)
check("logged as 'Boss killed'", any(l.startswith("Boss killed: lady of the dark") for l in logs))

# her drops in the dark: the floor can't be seen, so 'get' her drop list by name (not the portal)
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
check(f"the room reads as dark ({s.state.view and s.state.view.name})",
      s.state.view is not None and s.state.view.name in ("(dark)", "(blind)"))
got = s.bosshunt.grab_drops(lady["num"])
check(f"blind gets for her drops ({sent})", "get black embroidered robes" in sent and "get black diamond" in sent
      and not any("portal" in c for c in sent))
s.send = lambda c, from_bot=False: None

# small exp after a death line (a party split far under her worth) isn't her
s.bosses.data = {num: {"name": "lady of the dark", "kills": [], "hunt": True}}
logs.clear()
feed("The lady of the dark lets out a unearthly wail before vanishing!", "[HP=409/MA=14]:",
     "You gain 12 experience.", "[HP=409/MA=14]:")
check(f"12 exp isn't her kill ({logs})", not s.bosses.data[num].get("dead_since"))

# a 'vanishes' line from someone talking isn't a death
logs.clear()
feed('Tank says "The lady of the dark vanishes when she dies"', "[HP=409/MA=14]:", "You gain 100000 experience.",
     "[HP=409/MA=14]:")
check("a quoted line isn't her death line", not any("Boss killed" in l for l in logs))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
