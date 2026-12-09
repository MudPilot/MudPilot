"""Dan, 2026-12-09: "they trained then just stood there for 4 hours". Omni: Dimebag ordered Miserable to train at
1/1376; Miserable trained, both bots sat down to rest, and training on each side waited for 'not resting' — which in
MajorMUD never comes by itself. A rest is now waited on at most REST_WAIT seconds."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import training
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

class St: resting = True
T = training.Training.__new__(training.Training)
st, t0 = St(), 1000.0
check("just sat down: wait for the rest", T._rest_holds(st, t0) is True)
check("half a minute in: still waiting", T._rest_holds(st, t0 + 30) is True)
check(f"after {training.REST_WAIT:g} s: go on anyway (the '(Resting)' prompt never clears by itself)",
      T._rest_holds(st, t0 + training.REST_WAIT + 1) is False)
st.resting = False
check("not resting: never holds", T._rest_holds(st, t0 + 100) is False)
st.resting = True
check("a new rest starts its own minute", T._rest_holds(st, t0 + 200) is True)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
