"""Dan, 2026-12-22 (walk to Jorah, laggy board): 'smash thin orc rogue' went out 5 times in 0.2 s — attack last answered
every party member's "moves to attack" before the game had even taken our own attack — and cycling the Combat button
told every follower 'sneakby on' then 'off' in 0.1 s. The board said "Why don't you slow down"."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = "Miserable"
s = Session(cfg); s._no_log_file = True
s.log = lambda m, *a, **k: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

b, st = s.bot, s.state
sent = []
b.send = lambda c, *a, **k: sent.append(c)
b._bot_attack_ok = lambda: True
cfg.attack_last = True
st.party = {"Tommy": {}, "Dimebag": {}, "Tank": {}}

def fresh(engaged):
    now = time.time()
    sent.clear()
    b._attack_cmd = ("smash thin orc rogue", now - 0.05)
    b._al_answered, b._al_times, b._al_pending = {}, [], None
    b._kill_at = 0
    st.in_combat = engaged
    st.combat_on_at = now if engaged else 0
    st.pending = []

fresh(False)
for n in ("Tommy", "Dimebag", "Tank", "Dimebag"):
    b._attack_after_party(n)
check("our attack not taken yet: no re-sends for the joins (we're already last)", sent == [])
fresh(True)
b._attack_after_party("Dimebag")
check("our attack engaged, then a member joins: re-attack once", sent == ["smash thin orc rogue"])
fresh(False)
b._attack_cmd = ("smash thin orc rogue", time.time() - 4.5)
b._attack_after_party("Tommy")
check("no *Combat Engaged* after 4 s: answered as before", sent == ["smash thin orc rogue"])

# sneak-by tells settle before they go out
ps = s.partysync
tells = []
s.send = lambda c, *a, **k: tells.append(c)
s.comeback.leading = lambda: True
cfg.auto_combat, cfg.sneak_by = True, True
ps._tell_sneakby(["Tommy"])
cfg.auto_combat = False                         # Combat button: Sneak by → Combat off 0.1 s later
ps._tell_sneakby(["Tommy"])
check("flipping on then off at once: nobody told", tells == [])
ps._sb_want = (ps._sb_want[0], time.time() - 2)
ps._tell_sneakby(["Tommy"])
check("settled off, never told on: still nothing to say", tells == [])
cfg.auto_combat = True
ps._tell_sneakby(["Tommy"])
ps._sb_want = (ps._sb_want[0], time.time() - 2)
ps._tell_sneakby(["Tommy"])
check("Sneak by held 1.5 s: follower told on once", tells == ["/Tommy @mpsync sneakby on"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
