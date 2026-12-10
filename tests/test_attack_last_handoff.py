"""Dan, 2026-12-09: telepathing someone '@attack-last on' hands attack last to them, so the sender's own attack last
goes off (two on attack last race to re-attack after each other)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Dimebag Darrel"
s = Session(st); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

for cmd, off in (("/Miserable @attack-last on", True), ("telepath Miserable @attack-last on", True),
                 ("/miserable @ATTACK-LAST ON", True), ("/Miserable @attack-last off", False),
                 ("/Dimebag @attack-last on", False), ("gos @attack-last on", False),
                 ("/Miserable hi there", False)):
    st.attack_last = True
    s._handing_attack_last(cmd)
    check(f"{cmd!r}: attack last {'off' if off else 'left on'}", st.attack_last is (not off))
st.attack_last = False
logs.clear()
s._handing_attack_last("/Miserable @attack-last on")
check("already off: nothing logged", not logs)
# the replies say whether it changed (Dan, 12-09)
r = s.remote
st.attack_last = True
check("@attack-last on when on: already on", r.c_attack_last("Miserable", "on") == "@attack-last already on")
check("@attack-last off: now off", r.c_attack_last("Miserable", "off") == "@attack-last now off" and not st.attack_last)
st.auto_combat = False
check("@auto-combat on: now on", r._auto("combat", "on") == "@auto-combat now on" and st.auto_combat)
check("@auto-combat on again: already on", r._auto("combat", "on") == "@auto-combat already on")
check("@auto-combat (no word): just says", r._auto("combat", "") == "@auto-combat: on")
# said to the party (Dan, 12-09: Dimebag said '@attack-last on' and turned its own on too)
for cmd in ("@attack-last on", ".@attack-last on"):
    st.attack_last = True
    s._own_auto(cmd)
    check(f"{cmd!r} said to the party: your own attack last handed off", st.attack_last is False)
st.attack_last = False
s._own_auto("@attack-last on")
check("…and not switched on for you when it was off", st.attack_last is False)
st.attack_last = True
s._own_auto("@attack-last off")
check("'@attack-last off' said: yours off too, as before", st.attack_last is False)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
