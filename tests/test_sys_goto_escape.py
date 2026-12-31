"""12-19, Dan: on a board with sys goto's, low HP breaks off the fight and 'sys goto sil' instead of hanging up.
If that doesn't take us out of the room, hang up after all. Without goto's (or the box off) it hangs up as before."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make(gotos=True, escape=True):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
    st.hangup_low_hp, st.hangup_hp_pct = True, 25
    st.sys_gotos, st.sys_goto_cmds, st.sys_goto_escape = gotos, "sil, khaz", escape
    s = Session(st)
    sent, closed = [], []
    class T:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): closed.append(1); self.connected = False
    s.telnet = T()
    s.send = lambda c, from_bot=False: sent.append(c)
    g = s.state
    g.max_hp, g.hp = 200, 200; g.max_hp_read = True
    g.candidates = [(1, 100)]
    s._entered = True; s._connected_at = time.time() - 100; s._entered_at = time.time() - 100
    s.safety._was_in = True; s.safety._hp_armed = True
    s._line([("[HP=200/MA=40]:", Style())]); s.safety.tick()
    return s, sent, closed

s, sent, closed = make()
s.safety._hp_drop_at = time.time()
s._line([("[HP=40/MA=40]:", Style())]); s.safety.tick()
check(f"low HP: 'break' then 'sys goto sil' ({sent})", sent[-3:] == ["break", "sys goto sil", ""])  # (12-31: the look is Enter)
check("…and no hang-up", not closed and s.telnet.connected)
s.state.candidates = [(1, 1)]                        # landed in Silvermere
s._line([("[HP=35/MA=40]:", Style())]); s.safety.tick()
check("out of the room: still no hang-up", not closed)

s, sent, closed = make()
s.safety._hp_drop_at = time.time()
s._line([("[HP=40/MA=40]:", Style())]); s.safety.tick()
s.safety._escape["t"] -= s.safety.ESCAPE_WAIT + 1   # the goto didn't take: still in 1/100
s.safety._hp_drop_at = time.time()
s._line([("[HP=30/MA=40]:", Style())]); s.safety.tick()
check(f"still in the same room after the wait: hangs up ({s.safety.last_reason})", closed)

s, sent, closed = make(gotos=False)
s.safety._hp_drop_at = time.time()
s._line([("[HP=40/MA=40]:", Style())]); s.safety.tick()
check(f"no goto's on this board: hangs up as before ({sent})", closed and "sys goto sil" not in sent)

s, sent, closed = make(escape=False)
s.safety._hp_drop_at = time.time()
s._line([("[HP=40/MA=40]:", Style())]); s.safety.tick()
check("escape box off: hangs up", closed)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
