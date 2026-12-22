"""DECISIONS_1220 #2 (Dan OK'd): after its own low-HP sys goto escape the leader sat stopped for ~3 h ("rest up, then
Rego") with nobody there to Rego. Once rested — and the party that was with us is back in, or comeback_wait_mins have
gone by — it carries on by itself. Not after your Stop, a move you typed, a hang-up, a follower's escape, or when the
Go to ends in the room we escaped from."""
import os, sys, time
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

class P:                                             # a loop, as Rego would carry on
    title = "easy Magma River loop"

def make(party=None, following=None, target=None):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
    st.hangup_low_hp, st.hangup_hp_pct = True, 25
    st.sys_gotos, st.sys_goto_cmds, st.sys_goto_escape = True, "sil", True
    st.rest_below_hp, st.rest_until_hp, st.rest_below_ma = 60, 100, 0
    st.comeback_wait_mins = 5
    s = Session(st)
    sent, closed, regos, logs = [], [], [], []
    class T:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): closed.append(1); self.connected = False
    s.telnet = T()
    s.send = lambda c, from_bot=False: sent.append(c)
    lg = s.log
    s.log = lambda m, *a, **k: (logs.append(m), lg(m, *a, **k))
    b, g = s.bot, s.state
    b.rego = lambda: regos.append(1) or True
    b.walking = False
    b.resume = {"path": P(), "loop": True, "after": None, "target": target}
    if party:
        g.party = {n: {"class": "", "ma": 100, "hp": 100, "rank": "", "t": time.time() - 60, "flags": ""} for n in party}
        b.x._own_party = True
    if following:
        b.x._following = following
    g.max_hp, g.hp = 200, 200; g.max_hp_read = True
    g.candidates = [(7, 1380)]
    s._entered = True; s._connected_at = time.time() - 100; s._entered_at = time.time() - 100
    s.safety._was_in = True; s.safety._hp_armed = True
    s._line([("[HP=200/MA=40]:", Style())]); s.safety.tick()
    return s, sent, closed, regos, logs

def escape(s):
    s.safety._hp_drop_at = time.time()
    s._line([("[HP=40/MA=40]:", Style())]); s.safety.tick()

def land(s, hp=40):
    s.state.candidates = [(1, 2189)]                 # the temple
    s._line([(f"[HP={hp}/MA=40]:", Style())]); s.safety.tick()

def full(s):
    s._line([("[HP=200/MA=40]:", Style())]); s.safety.tick()

# 1. solo: rests, then Regos by itself (once)
s, sent, closed, regos, logs = make()
escape(s)
check(f"escaped by sys goto ({sent[-3:]})", "sys goto sil" in sent and not closed)
check("armed", bool(s.safety._auto_rego))
land(s)
check("landed, still low: no Rego yet", not regos)
s._line([("[HP=150/MA=40]:", Style())]); s.safety.tick()
check("75% (rest until 100%): no Rego yet", not regos)
full(s)
check("rested: Rego'd by itself", regos == [1])
check("…logged clearly", any("carrying on by itself" in m for m in logs))
full(s)
check("…only once", regos == [1])

# 2. party leader: waits until the member is back in the party
s, sent, closed, regos, logs = make(party=["Miserable", "Revolution"])
escape(s); land(s); full(s)
check("rested, member not back: no Rego", not regos)
check(f"…asks 'par' ({sent[-3:]})", "par" in sent)
s.state.party["Revolution"]["t"] = time.time()   # a fresh 'par' shows them back in
full(s)
check("member back in the party: Rego", regos == [1])
check("…'the party's back' in the log", any("party's back" in m for m in logs))

# 3. member never comes back: gives up after comeback_wait_mins
s, sent, closed, regos, logs = make(party=["Miserable", "Revolution"])
escape(s); land(s); full(s)
s.safety._auto_rego["t"] -= 5 * 60 + 1
s.state.party["Revolution"]["t"] = s.safety._auto_rego["t"] - 60    # (the list from before the goto)
full(s)
check("member gone past comeback_wait_mins: Rego anyway", regos == [1])
check("…says who didn't come back", any("Revolution didn't come back" in m for m in logs))

# 4. you pressed Stop after the escape
s, sent, closed, regos, logs = make()
escape(s); land(s)
s.bot._user_stop_at = time.time() + 1
full(s)
check("your Stop: no auto Rego", not regos and not s.safety._auto_rego)

# 5. you typed a move
s, sent, closed, regos, logs = make()
escape(s); land(s)
s.bot._user_moved_at = time.time() + 1
full(s)
check("a move you typed: no auto Rego", not regos and not s.safety._auto_rego)

# 6. the goto didn't take: hung up, no Rego
s, sent, closed, regos, logs = make()
escape(s)
s.safety._escape["t"] -= s.safety.ESCAPE_WAIT + 1
s.safety._hp_drop_at = time.time()
s._line([("[HP=30/MA=40]:", Style())]); s.safety.tick()
check("hung up", closed)
s.state.hp = 200; s.safety.tick()
check("…no auto Rego after a hang-up", not regos and not s.safety._auto_rego)

# 7. a follower's escape: its leader's @comeback, not a trip of its own
s, sent, closed, regos, logs = make(party=["Miserable", "Dimebag"], following="Dimebag")
escape(s)
check("follower: not armed", not s.safety._auto_rego)
land(s); full(s)
check("…no Rego", not regos)

# 8. the Go to ends in the room we escaped from: left to you
s, sent, closed, regos, logs = make(target=(7, 1380))
escape(s); land(s); full(s)
check("Go to ends in the escape room: no auto Rego", not regos)
check("…and says so", any("room we escaped from" in m for m in logs))

# 9. Hands off: waits; off again → Rego
s, sent, closed, regos, logs = make()
escape(s); land(s)
s.settings.hands_off = True
full(s)
check("Hands off: waits", not regos and s.safety._auto_rego)
s.settings.hands_off = False
full(s)
check("Hands off off: Rego", regos == [1])

# 10. something else started meanwhile (you Rego'd / started a loop): nothing more
s, sent, closed, regos, logs = make()
escape(s); land(s)
s.bot.resume = None
full(s)
check("Rego'd already: nothing more", not regos and not s.safety._auto_rego)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
