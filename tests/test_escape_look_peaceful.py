"""Hunt 12-20 live_party (Stock party, 12-19/20 logs):
1. a sys goto moves you without showing the new room — Tommy's took him to the temple five times, but with no room on
   screen 4 s later it read as "the sys goto didn't get us out" and hung up (04:08 → offline 4.5 h). The escape now
   looks right after the goto.
2. back in under the hang-up line at the Temple Healer, a 'wounded messenger' (a good-aligned townsfolk NPC) counted
   as a monster showing up / a threat — sys goto, then the hang-up. Peaceful NPCs aren't threats.
3. stopped, '(Resting)' at full HP and mana: 'l' every 6 s for three hours. Topped-up resting while stopped is idle."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
from mudpilot.gamestate import RoomView
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make():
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
    g.max_hp, g.hp = 239, 239; g.max_hp_read = True
    g.candidates = [(7, 1380)]
    g.view = RoomView("Magma River, Dragon Nest", {"N"}, t=time.time() - 10)
    s._entered = True; s._connected_at = time.time() - 100; s._entered_at = time.time() - 100
    s.safety._was_in = True; s.safety._hp_armed = True
    s._line([("[HP=239/KAI=5]:", Style())]); s.safety.tick()
    return s, sent, closed

# 1. the escape looks after the goto
s, sent, closed = make()
s.safety._hp_drop_at = time.time()
s._line([("[HP=55/KAI=5]:", Style())]); s.safety.tick()
i = sent.index("sys goto sil") if "sys goto sil" in sent else -1
check(f"escape: 'sys goto sil' then a look ({sent})", i >= 0 and sent[i + 1:i + 2] == [""])  # (12-31: Enter)
check("no hang-up yet", not closed)
# the look's answer: another room, which the tracker can't place (stock board, no 'pro') — still out, no hang-up
s.state.candidates = []
s.state.view = RoomView("Temple, Halls of the Dead", {"U"}, t=time.time())
s.safety._escape["t"] -= 0.5
s._line([("[HP=55/KAI=5]:", Style())]); s.safety.tick()
s.safety._escape["t"] -= s.safety.ESCAPE_WAIT + 1
s.safety._hp_drop_at = time.time()
s._line([("[HP=55/KAI=5]:", Style())]); s.safety.tick()
check(f"landed in an unplaced room: no hang-up ({s.safety.last_reason if closed else ''})", not closed)

# 2. back in under the line: a peaceful NPC walking in is no threat; a dragon is
def back_under(mobs):
    s, sent, closed = make()
    sf = s.safety
    sf._hp_armed, sf._hp_floor = False, 23
    sf._back_under_at = time.time() - 5
    sf._hp_drop_at = 0
    s.state.hp = 55; sf._hp_last = 55
    s.state.view = RoomView("Temple Healer", {"S", "D"}, monsters=mobs, t=time.time())
    s._line([("[HP=55/KAI=5]:", Style())]); sf.tick()
    return sent, closed, sf
peace = [("wounded messenger", {"name": "wounded messenger", "align": 4}), ("healer", {"name": "healer", "align": 4})]
sent, closed, sf = back_under(peace)
check(f"wounded messenger + healer: no sys goto, no hang-up ({sent})", "sys goto sil" not in sent and not closed)
check("…and they're not a threat", not sf._threat())
sent, closed, sf = back_under([("baby red dragon", {"name": "baby red dragon", "align": 2})])
check(f"baby red dragon walks in: escapes ({sent})", "sys goto sil" in sent or closed)
sent, closed, sf = back_under([("thing", None)])
check("an unknown monster still counts", "sys goto sil" in sent or closed)

# 3. stopped and resting at full HP/mana = idle (keep-alive Enter only); still resting up = not idle
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st)
b, g = s.bot, s.state
g.candidates = [(1, 2189)]
g.view = RoomView("Temple, Halls of the Dead", {"U"}, t=time.time())
b.walking = False
g.resting = True
g.max_hp, g.hp, g.max_ma, g.ma = 303, 303, 62, 62
check("stopped, resting, topped up: idle", b._idle_here())
g.hp = 150
check("stopped, resting at half HP: not idle (still resting up)", not b._idle_here())
g.hp, g.ma = 303, 30
check("stopped, resting, mana not full: not idle", not b._idle_here())
g.ma = 62
b.walking = True
check("walking (a loop's rest): not idle", not b._idle_here())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
