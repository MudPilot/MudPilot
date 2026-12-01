"""Qzyphus's report (2026-12-01, 0.8.227.18): his prompt is the long statline '[HP=448/448,MA=190/190]:'. MudPilot
read none of it, so HP never updated and a death never cleared (only a prompt clears it): every Go to / Rego after
the death stopped the same second with 'Stopped: character died'. The long statline is read now, maxes included,
and the short forms still are."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
from mudpilot.session import Session
from mudpilot.gamestate import leading_prompts

st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet.sock = object()
s.send = lambda c, from_bot=False: None
g = s.state
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def feed(data):
    for segs in s.ansi.feed(data):
        s._line(segs)
    g.feed_partial(s.ansi.partial_text())


feed("[HP=390/448,MA=200/200]: ")
check(f"long statline read (hp {g.hp}/{g.max_hp}, ma {g.ma}/{g.max_ma})",
      (g.hp, g.max_hp, g.ma, g.max_ma) == (390, 448, 200, 200))
feed("[HP=4/448,MA=200/200]: [HP=-27/448,MA=200/200]: *Combat Off*\r\n")
check(f"negative HP read ({g.hp})", g.hp == -27)
feed("[HP=-27/448,MA=200/200]: [HP=-41/448,MA=200/200]: You have been killed!\r\n"
     "But, due to a miracle, you have been saved.\r\n")
check("the death is seen", g.dead)
feed("[HP=-41/448,MA=190/190]: You have 1 lives left.\r\nYour life-force is critically depleted!\r\n")
feed("[HP=448/448,MA=190/190]: Training Grounds, Halls of the Dead\r\nObvious exits: down\r\n")
feed("[HP=448/448,MA=190/190]: ")
check(f"next prompt clears the death (dead {g.dead}, hp {g.hp})", not g.dead and g.hp == 448)
check(f"max mana follows the statline down ({g.max_ma})", g.max_ma == 190)

# the bot after the death: once you start a walk, the tick no longer stops it as 'character died'
b = s.bot
b.dead_hold = 0
b.walking = True
stops, real_stop = [], b.stop
b.stop = lambda why="Stopped": (stops.append(why), real_stop(why))
try:
    b.tick()
except Exception as ex:
    print("  (tick:", type(ex).__name__, ex, ")")
check(f"tick doesn't stop the walk as died (stops {stops})", not any("died" in w for w in stops))
b.stop, b.walking = real_stop, False

# the short forms still read the same
for text, want in (("[HP=684/MA=473]:", (684, "MA", 473)), ("[HP=91 (Resting) ]:", (91, None, None)),
                   ("[HP=120/KAI=30]: (Resting)", (120, "KAI", 30)), ("[HP=448/448,KAI=12/40]:", (448, "KAI", 12)),
                   ("[HP=448/448]:", (448, None, None))):
    ms = leading_prompts(text)
    got = (int(ms[-1].group(1)), ms[-1].group(2), int(ms[-1].group(3)) if ms[-1].group(3) else None) if ms else None
    check(f"{text} → {got}", got == want)
ms = leading_prompts("[HP=514/514,MA=10/90]: (Resting) [HP=517/520,MA=12/90]: (Resting) Bob casts mend")
check(f"chained long prompts ({len(ms)})", len(ms) == 2 and ms[-1].group("rest"))
check("someone quoting a prompt isn't yours", not leading_prompts("Vel gossips: [HP=5/448,MA=0/90]:"))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
