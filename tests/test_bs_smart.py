"""Dan, 12-15: "smart bs. It skips bs'ing monsters that it wont hit anyway. Some of them have real high perception
and are almost impossible to backstab." Off by default; learned per monster (tries / "You surprise"), skipped under
1 in 5 after 5 tries, tried again every 15 skips."""
import os, sys, tempfile, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
config.DATA_DIR = tempfile.mkdtemp()
st = config.Settings(); st.save = lambda: None; st.my_name = "Qzyphus"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b, g = s.bot, s.state
logs = []; b.log = lambda m, *a, **k: logs.append(m)
g.sneaking = True
st.bs_attacks, st.attack_cmd, st.bs_cmd = True, "a {target}", "bs {target}"
check("off by default", st.bs_smart is False)
g.view = types.SimpleNamespace(monsters=[("nightshade", None)], items=[], exits=[])
def fight_once(landed):
    b._bs_try = None
    atk = b._opening_attack("a nightshade", "nightshade", 1)
    if atk.startswith("bs"):
        b._bs_count("nightshade", landed=False)
        if landed:
            b.on_line_bot = None
            b._bs_wait = 1.0
            b._bs_count(None, landed=True)
    return atk
for i in range(6):
    fight_once(landed=(i == 0))
rec = b._bs_stats().get("nightshade")
check(f"learned: 6 tries, 1 landed ({rec})", rec and rec[0] == 6 and rec[1] == 1)
check("box off: still backstabs it", fight_once(False).startswith("bs"))
st.bs_smart = True
check("box on: 1 of 7 → plain attack", fight_once(False) == "a nightshade")
check(f"…and says why ({logs[-1:]})", logs and "only 1 of 7" in logs[-1])
outs = [fight_once(False) for _ in range(14)]
check(f"tried again after 15 skips ({outs[-1]})", outs[-1].startswith("bs") and all(o == "a nightshade" for o in outs[:-1]))
g.view = types.SimpleNamespace(monsters=[("orc", None)], items=[], exits=[])
b._bs_try = None
check("a monster it hasn't learned: backstab", b._opening_attack("a orc", "orc", 1).startswith("bs"))
# kept across restarts
b2 = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")).bot
check(f"saved for next time ({b2._bs_stats().get('nightshade')})", (b2._bs_stats().get("nightshade") or [0])[0] >= 7)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
