"""Stunned in a party (01-01, Dan: the priest in the shard creatures): "You are stunned by electrical shock!" held
the bot but nobody was told, so the leader walked off and the party broke; @comeback, re-invite, stunned again, left
again. A stun now says @held (once a bout) and @ok when "The shock wears off!" (or the 30 s cap) ends it."""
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
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b.x.send = lambda c, *a, **k: sent.append(c)
gs.party = {"Miserable": {"hp": 100, "t": time.time()}, "Evolution": {"hp": 90, "t": time.time()}}

def feed(line):
    s.msgrules.feed_line(line)
    b.x.note_line(line)

feed("The shard creature zaps you with a burst of energy!")
feed("You are stunned by electrical shock!")
check("stunned", b.x.stunned())
check("@held told to the party", sent.count("@held") == 1)
feed("You are stunned by electrical shock!")
check("... once a bout", sent.count("@held") == 1)
feed("The shock wears off!")
check("stun over", not b.x.stunned() and "stunned" not in b.x.care._reported)
check("@ok when it wears off", "@ok" in sent)

# the 30 s cap (missed wear-off line) still says @ok
sent.clear()
feed("You are stunned by electrical shock!")
check("next bout reported", sent.count("@held") == 1)
b.x.ailments["stunned"] = time.time() - 31
check("cap ends it", not b.x.stunned())
check("@ok after the cap", "@ok" in sent)

# solo: nothing said
sent.clear()
gs.party = {}
feed("You are stunned by electrical shock!")
check("solo: no @held", "@held" not in sent)
feed("The shock wears off!")
check("solo: no @ok", "@ok" not in sent)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
