"""A ranger's report (2026-12-12, 0.8.227.104): "bless interrupted bs". 'bs tunnel horror' → *Combat Engaged* → 'grze'
(greater zeal, a bless) → *Combat Off*: the backstab was thrown away. Then 'bs' again → 'a tunnel horror' → lost again.
While our backstab is still to land, spells and attacks wait (a heal under half HP still goes)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
logs = []
b.log = lambda m, *a, **k: logs.append(m)
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b._late_round = lambda *a, **k: False
b._info_gate = lambda c: True
b._cmd_spell = lambda cmd, w: {"Name": "greater zeal"} if (w and w[0] in ("grze", "gmen")) else None
g.max_hp, g.hp = 466, 466

b.send("bs tunnel horror")
b._bs_wait = time.time()                         # *Combat Engaged*: the backstab is waiting for the round
g.in_combat = True
check(f"the backstab went ({sent})", sent == ["bs tunnel horror"])
sent.clear()
b.send("grze")
check(f"a bless while the backstab's still to land: held ({sent})", not sent)
check(f"…and logged ({logs[-1:]})", any("Backstab still to land" in l for l in logs))
b.send("a tunnel horror")
check(f"a plain attack: held too ({sent})", not sent)
b.send("bs tunnel horror")
check(f"the backstab itself (again) still goes ({sent})", sent == ["bs tunnel horror"])
sent.clear()
b.send("look")
b.send("par")
check(f"non-combat commands go ({sent})", sent == ["look", "par"])
sent.clear()
g.hp = 200                                       # under half: a heal can't wait
b.send("gmen")
check(f"under half HP a spell goes ({sent})", sent == ["gmen"])
sent.clear()
g.hp = 466
b._bs_wait = None; b._bs_try = None              # it landed ("You surprise …")
b.send("grze")
b.send("a tunnel horror")
check(f"after it lands: bless and attack go ({sent})", sent == ["grze", "a tunnel horror"])
sent.clear()
b._bs_wait = time.time() - 10                    # long gone (missed) — nothing held any more
b.send("grze")
check(f"a backstab that never landed doesn't hold things for ever ({sent})", sent == ["grze"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
