"""0.8.227.12 (Dan: "Digging treasure it digs too fast. Shouldn't dig more than once per round"). Miserable's trace:
'dig treasure' went every 2.6 s, the game answered one a round (4.0 s apart) and the rest queued. The next dig now goes
once this one's "You use your spade and dig up the ground, to find..." is in — or after DIG_WAIT_MAX without it."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.megamud_files import Step
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
dig = Step("", 0, "", ["dig treasure"], (13, 211), (13, 211))
b.walking = True
t0 = time.time() - 3.0
b._stay_step(dig, t0)
check("first dig goes", sent == ["dig treasure"])
g.last_prompt = time.time()
b._stay_step(dig, time.time())
check("3 s on, no result yet: waits (no step on)", b.idx == 0 and "waiting for this dig" in b.status)
b.note_line("You use your spade and dig up the ground, to find...")
b._stay_step(dig, time.time())
check("its result came in: on to the next dig", b.idx == 1 and b._stay_sent is None)
# no result at all (lag, odd board): not stuck for good
b.idx, b._stay_sent, b._dig_result_at = 0, None, 0
sent.clear()
b._stay_step(dig, time.time() - 10)
g.last_prompt = time.time()
b._stay_step(dig, time.time())
check("no result for DIG_WAIT_MAX: carries on anyway", b.idx == 1)
# a step that isn't a dig keeps the old 2.5 s pace
other = Step("", 0, "", ["search"], (13, 211), (13, 211))
b.idx, b._stay_sent = 0, None
b._stay_step(other, time.time() - 3)
g.last_prompt = time.time()
b._stay_step(other, time.time())
check("another stay step: unchanged", b.idx == 1)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
