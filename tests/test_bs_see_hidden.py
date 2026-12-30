"""Player report 2026-12-30 ("trying to bs seehidden monster"): Sneak by said "ancestral guardian sees hidden —
fighting ancestral guardian", then opened with 'bs ancestral guardian' (a plain swing — it sees you coming), and
after a mid-fight 'dfav' the attack was put back on as 'bs ancestral guardian' again. Now: no backstab opener on a
monster that sees hidden, and the mid-fight re-arm after a bless / heal / light is the melee command, never 'bs'."""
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

guardian = s.world.monster_names["ancestral guardian"]
warrior = s.world.monster_names["bone warrior"]
check("MME: ancestral guardian sees hidden, bone warrior doesn't",
      b._sees_hidden(guardian) and not b._sees_hidden(warrior))
line("Attempting to sneak...")
b._bs_try = None
check("sneaking, bone warrior: still a backstab",
      b._opening_attack("a bone warrior", "bone warrior", 1, warrior) == "bs bone warrior")
b._bs_try = None
got = b._opening_attack("a ancestral guardian", "ancestral guardian", 1, guardian)
check(f"sneaking, ancestral guardian (sees hidden): plain attack ({got})", got == "a ancestral guardian")
b._bs_try = None
check("…and the pre-attack spell isn't held back for a backstab that won't come",
      not b._bs_opens("ancestral guardian", 1, guardian) and b._bs_opens("bone warrior", 1, warrior))

# mid-fight re-arm after a bless: the fight opened with 'bs bone warrior'
sent = []
b.send = lambda c, *a, **k: sent.append(c)
b._bs_plain = "a bone warrior"
check("re-arm of a backstab = the melee command", b._rearm_cmd("bs bone warrior") == "a bone warrior")
b._bs_plain = None
check("…with no remembered melee command: attack_cmd for that target",
      b._rearm_cmd("backstab bone warrior") == "a bone warrior")
check("other attacks re-arm as they were", b._rearm_cmd("smash bone warrior") == "smash bone warrior")

src = open(os.path.join(here, "mudpilot", "automation.py"), encoding="utf-8").read()
check("the bless / heal / light mid-fight re-arms all go through _rearm_cmd",
      src.count("self.send(self._rearm_cmd(ac[0]))") == 3)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
