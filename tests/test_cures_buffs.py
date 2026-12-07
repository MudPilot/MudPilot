"""Cures / buffs (bug hunt 2026-12-06): a Messages rule that matches "You are blind" (the shipped 'blind' entry)
runs before the cure code and marks you blind first — so the cure code thought it had already told the party and
'@blind' never went out (the party's healer never heard). Same for a shipped hold rule ('You are entangled…')."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.message_rules_on = True
st.cure_blind_cmd = ""          # a mage: can't cure it himself — the party should hear
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b.x.send = lambda c, *a, **k: sent.append(c)
gs.party = {"Miserable": {"hp": 100, "t": time.time()}, "Revolution": {"hp": 90, "t": time.time()}}

def feed(line):
    # the order the session uses: Messages rules first, then the bot (cures / reports)
    s.msgrules.feed_line(line)
    b.x.note_line(line)

check("shipped Messages file has a 'You are blind' rule", any(
    r["start"].lower().startswith("you are blind") for r, _s, _e in s.msgrules.active))

# 1. blind: the party hears @blind once, and @ok-free 'seeing again' clears it
feed("You are blind!")
check("the Messages rule saw it", "blind" in s.msgrules.conditions)
check("@blind told to the party", sent.count("@blind") == 1)
feed("You are blind.")
check("... only once a bout", sent.count("@blind") == 1)
feed("You can see again!")
check("blind over", "blind" not in b.x.ailments and "blind" not in b.x.care._reported)
sent.clear()
feed("You are blind!")
check("a new bout is reported again", sent.count("@blind") == 1)
feed("You can see again!")

# 2. a real hold the shipped file knows: the party hears @held, then @ok
sent.clear()
feed("You are held in place!")
check("@held told to the party", sent.count("@held") == 1)
feed("You can move again.")
check("@ok when free", "@ok" in sent)

# 2b. a shipped hold rule ('entangle') on the same line: @held still goes; when the minute's pause turns it back to
#     'try a step' the party hears @ok, and the next knock-down is reported again (not stuck 'already told')
sent.clear()
feed("You are entangled!")
check("shipped 'entangle' rule holds", (s.msgrules.conditions.get("held") or {}).get("tentative") is False)
check("@held told for a shipped hold rule", sent.count("@held") == 1)
s.msgrules.conditions["held"]["confirmed"] = time.time() - 61
s.msgrules.holding_walk()
check("after the minute's pause: @ok", "@ok" in sent and "held" not in b.x.care._reported)
s.msgrules.conditions.pop("held", None)
sent.clear()
feed("You are knocked off your feet, and land with a heavy thump!")
check("next knock-down reported", sent.count("@held") == 1)
feed("You get back on your feet.")
check("... and @ok after it", "@ok" in sent)

# 3. solo: nothing said
sent.clear()
gs.party = {}
feed("You are blind!")
check("solo: no @blind", "@blind" not in sent)
feed("You can see again!")

# 4. someone's chat isn't your blindness
gs.party = {"Miserable": {"hp": 100, "t": time.time()}, "Revolution": {"hp": 90, "t": time.time()}}
sent.clear()
feed("Revolution gossips: You are blind!")
check("chat: no @blind", "@blind" not in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
