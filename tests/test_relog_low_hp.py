"""Back in after a low-HP hang-up, still under the line, in a quiet room: no second hang-up (Evolution, 2026-11-01:
the check judged the full HP from before the hang-up, armed itself, and the first real prompt — 38/208 — hung it up
again). Falling another 10% (something hitting you) still hangs up."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
st = config.Settings(); st.save = lambda: None; st.my_name = "Evolution"
st.hangup_low_hp, st.hangup_hp_pct = True, 25
s = Session(st)
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
hung = []
s.safety.hangup = lambda why: hung.append(why)
g = s.state
g.max_hp, g.hp = 208, 208                      # what we knew before the hang-up
g.max_hp_read = True                           # (the real max was read before the drop — 0.8.225 waits for 'st' otherwise)
s._connected_at = time.time(); s._entered = True
s.safety._was_in = False
s.safety.tick()
check("just reconnected, no HP prompt yet: nothing decided", not hung and not s.safety._was_in)
time.sleep(0.01)
s._line([("[HP=38/MA=40]:", Style())])         # the first real prompt
s.safety.tick()
check(f"back in at 18% in a quiet room: no hang-up ({hung})", not hung)
s._line([("[HP=12/MA=40]:", Style())])         # something's hitting us: another 10%+ down
s.safety.tick()
check(f"…but falling further still hangs up ({hung})", hung)
# (12-11) back in mortally wounded (-71), mended to 1 in a room with nothing in it: never a hang-up
hung.clear()
s.safety._was_in = False; s.safety._hp_armed = True; s.safety._hp_floor = None; s.safety._hp_last = None
s.safety._hp_drop_at = 0
g.view = None; g.in_combat = False
s._connected_at = time.time(); time.sleep(0.01)
s._line([("[HP=-71/MA=40]:", Style())]); s.safety.tick()
s._line([("[HP=1/MA=40]:", Style())]); s.safety.tick()
check(f"back in at -71, mended to 1, nothing here: no hang-up ({hung})", not hung)
# armed, over the line, then low HP with no threat (no fight, no monster, HP not dropping): no hang-up either
s.safety._hp_armed, s.safety._hp_floor = True, None
s._line([("[HP=150/MA=40]:", Style())]); s.safety.tick()
s.safety._hp_drop_at = 0; s.safety._hp_last = 30
s._line([("[HP=30/MA=40]:", Style())]); s.safety.tick()
check(f"under the line with no threat: no hang-up ({hung})", not hung)
s._line([("[HP=20/MA=40]:", Style())]); s.safety.tick()
check(f"…HP dropping is a threat: hangs up ({hung})", hung)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
