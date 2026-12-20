"""Hunt 12-20 (live_pve): Omni party, Dragon Nest 2026-12-20 09:11 — Tommy, then Dimebag, escaped by 'sys goto sil'
at low HP and only sent the leader '@wait (resting)' / '@ok'. Nothing told Miserable they'd gone (no "is no longer
following you" on that board), so it held, took the @ok as ready, walked on alone into adolescent red dragons and
died; Tommy's @comeback went 4.7 min later. A following member that escapes now asks the leader to come back for it
as soon as it lands — once (the later "You are no longer following" doesn't ask again)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make(follow=True):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"
    st.hangup_low_hp, st.hangup_hp_pct = True, 25
    st.sys_gotos, st.sys_goto_cmds, st.sys_goto_escape = True, "sil", True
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
    g.max_hp, g.hp = 248, 248; g.max_hp_read = True
    g.candidates = [(7, 1342)]
    g.party = {"Miserable": {}, "Tommy": {}, "Dimebag": {}}
    s.bot.x._following = "Miserable" if follow else None
    s.bot.x._followed = "Miserable" if follow else None
    s._entered = True; s._connected_at = time.time() - 100; s._entered_at = time.time() - 100
    s.safety._was_in = True; s.safety._hp_armed = True
    s._line([("[HP=248/KAI=20]:", Style())]); s.safety.tick()
    return s, sent, closed

s, sent, closed = make()
s.safety._hp_drop_at = time.time()
s._line([("[HP=60/KAI=5]:", Style())]); s.safety.tick()
check(f"low HP: 'sys goto sil' ({sent})", "sys goto sil" in sent)
check("…no @comeback before it lands", not any("@comeback" in c for c in sent))
s.state.candidates = [(1, 2189)]                     # landed in the Temple, Halls of the Dead
s._line([("[HP=60/KAI=5]:", Style())]); s.safety.tick()
check(f"landed: the leader is asked to come back for us ({sent})", "/Miserable @comeback 1/2189" in sent)
n = sum("@comeback" in c for c in sent)
s.state.party = {}                                   # (the board dropped us from it)
s._line([("You are no longer following Miserable.", Style())])
check(f"…and only once — not again when the board says we stopped following ({sent})",
      sum("@comeback" in c for c in sent) == n == 1)

s, sent, closed = make(follow=False)                 # leading our own party: nobody to ask
s.state.party = {}
s.safety._hp_drop_at = time.time()
s._line([("[HP=60/KAI=5]:", Style())]); s.safety.tick()
s.state.candidates = [(1, 2189)]
s._line([("[HP=60/KAI=5]:", Style())]); s.safety.tick()
check(f"not following anyone: no @comeback ({sent})", "sys goto sil" in sent and not any("@comeback" in c for c in sent))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
