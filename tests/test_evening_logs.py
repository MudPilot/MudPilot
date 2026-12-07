"""Bug hunt 2026-12-06 evening (evening_logs), Miserable PVE on the Wraith Spiders / Old Mine loops:
1. Died of its own rest swap: 38 HP after an 11-spider fight, the regen set took off the platinum ring (+10 max HP),
   phoenix feather (+25) and sunstone wristband (+25) — HP 38 → 28 → 3 → -22, mortally wounded (15:24:05).
2. 'Danger ahead — resting to 100% HP first' got up on the regen tick at 93% (the up-on-tick check measured against
   'rest until' 90%), put the fighting gear back, and sat straight back down: 3 full swaps in 20 s (14:19). And a
   regen set worth 60 max HP less can never rest to 100%.
3. Dan's gossip "…how'd you die in pyramid lol" — the board's echo of it — read as our death: 'Stopped: character
   died' at 892/1032 HP (12:13).
4. The death replay of a mortal wound that bled out for 4 minutes held only '[HP=-22]' lines."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, gearswap
from mudpilot.session import Session
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 65
st.save_quietly = lambda *a, **k: None
st.auto_regen_gear = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.log = lambda *a, **k: None
b, g = s.bot, s.state
sent = []
s.send = lambda c, from_bot=False: sent.append(c)

# the 'i' at 15:23:25 (fighting set on)
INV = ("121 runic coins, 66 platinum pieces, 234 gold crowns, golden headdress (Head), crimson earrings (Ears), mask of "
       "the farseer (Face), phoenix feather (Neck), runed cape (Back), shining metallic robes (Torso), silver-threaded "
       "armwraps (Arms), ivory bracelet (Wrist), sunstone wristband (Wrist), silversilk gloves (Hands), platinum ring "
       "(Finger), tarnished band (Finger), sash of the arch wizard (Waist), simple sandals (Feet), rift staff (Weapon "
       "Hand), white gold ring, sparkling pendant, braided silver bracelet, silver-runed mitts, faded shawl, onyx "
       "earrings, rainbow stone")
HP_GEAR = ("platinum ring", "phoenix feather", "sunstone wristband")

# 1. plan() itself
def plan(**kw):
    try:
        return gearswap.plan(s.world, INV, 1.0, 0.1, 65, **kw)
    except TypeError:                            # (a tree without the HP guards)
        return gearswap.plan(s.world, INV, 1.0, 0.1, 65)
pre, post, _n = gearswap.plan(s.world, INV, 1.0, 0.1, 65)
check(f"no limits: the old rest set ({pre})", "eq sparkling pendant" in pre and "remove platinum ring" in pre)
pre, post, notes = plan(hp_room=38 - 103)
check(f"38 HP: no +max HP item comes off ({pre})",
      not any(c.startswith("remove") and any(h in c for h in HP_GEAR) for c in pre)
      and "eq sparkling pendant" not in pre)
check(f"…the harmless swaps still go ({pre})", "eq silver-runed mitts" in pre)
check(f"…and the back list only undoes what went on ({post})", "eq phoenix feather" not in post)
pre, post, _n = plan(hp_room=900, max_loss=0)
check(f"rest to 100%: nothing that costs max HP ({pre})",
      "eq sparkling pendant" not in pre and "remove platinum ring" not in pre)
check(f"…a like-for-like +25 swap is fine ({pre})", "eq braided silver bracelet" in pre)
pre, post, _n = plan(hp_room=900, max_loss=103)
check(f"rest to 90%: the usual set ({pre})", "eq sparkling pendant" in pre and "eq white gold ring" in pre)

# 1b. through the Bot: a rest at 38 HP
st.rest_until_hp = 100                       # (the default)
g.carrying = INV
g.max_hp, g.hp, g.max_ma, g.ma = 1032, 38, 619, 432
b._inv_stale = False
b._swap, b._swap_back = None, []
sent.clear()
b._begin_swap("rest")
check(f"Bot rest at 38/1032 HP: no +max HP gear off ({sent})",
      not any(c.startswith(("remove", "eq")) and any(h in c for h in HP_GEAR) for c in sent))
b._swap, b._swap_back = None, []
g.hp = 750
sent.clear()
b._begin_swap("rest")
check(f"Bot rest at 750 HP: regen set as before ({sent})", "eq sparkling pendant" in sent)
b._danger_hp, b.walking = 100, True
b._swap, b._swap_back = None, []
sent.clear()
b._begin_swap("rest")
check(f"Bot danger rest to 100%: nothing that costs max HP ({sent})",
      "eq sparkling pendant" not in sent and "remove platinum ring" not in sent)
b._danger_hp, b.walking = 0, False
b._swap, b._swap_back = None, []

# 2. up-on-tick in a danger-ahead rest
class RC:
    learned = True
    period = 5.0
    last_tick = time.time()
    def just_ticked(self): return True
    def gain(self, k): return 6.0 if k == "hp" else 8.0
b.regen = RC()
st.rest_up_on_tick, st.rest_until_hp, st.rest_below_hp, st.rest_below_ma, st.rest_until_ma = True, 90, 70, 60, 70
g.hp, g.ma = 960, 600                       # 93% HP
b.walking = True
b._danger_hp = 100
check("danger rest to 100% at 93%: not up on the tick", b._up_on_tick() is False)
b._danger_hp = 0
check("ordinary rest (until 90%) at 93%: up on the tick as before", b._up_on_tick() is True)
b.walking = False

# 3. the echo of our own gossip isn't a death
from mudpilot.ansi import Style
L = lambda t: [(t, Style())]
g.dead = False
g.feed_line(L("gos fuck arent you in your 50's?  how'd you die in pyramid lol"))
check("echo of 'gos … how'd you die …' isn't our death", not g.dead)
g.feed_line(L("/Revolution you die if you go in there"))
check("echo of a telepath isn't either", not g.dead)
g.feed_line(L("You die."))
check("a real 'You die.' still is", g.dead)
g.dead = False

# 4. death replay of a bleed-out
tl = s.timeline
now = time.time()
tl.hp.clear(); tl.screen.clear()
tl.hp.extend([(now - 240, 758, 1032, 460, 619), (now - 236, 38, 1032, 432, 619), (now - 235, -22, 1032, 432, 619)])
tl.screen.extend([(now - 238, "*Combat Engaged*"), (now - 236, "The fierce wraith spider bites you for 31 damage!"),
                  (now - 200, "Webbed Mine Tunnel")])
try:
    rep = tl.death_replay(now=now)
except Exception as ex:
    rep = {"err": str(ex)}
check(f"replay starts before HP went under 0 (hp_start {rep.get('hp_start')}, tips {rep.get('tips')})",
      rep.get("hp_start") not in (None, -22) and not any("-2%" in t or "-3%" in t for t in rep.get("tips") or []))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
