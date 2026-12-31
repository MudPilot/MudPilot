"""12-30 report: a follower told the leader @ok when its rest was 'close enough' (full_tick), but the rest flag stayed
up while mana stayed under the rest line through fight after fight — every later rest started without a new @wait, so
the leader walked off with the follower at 23% HP. A new rest with no hold out must say @wait again."""
import os, sys, time
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session

real = time.time
clock = [real()]
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def send_raw(self, x): pass
    def close(self): pass


def fresh(**kw):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Jade"
    for k, v in kw.items():
        setattr(st, k, v)
    s = Session(st); s._no_log_file = True
    s.telnet = T(); s._entered = True
    sent = []
    s.bot.send = lambda c, *a, **k: sent.append(c)
    s.send = lambda c, from_bot=False: sent.append(c)
    s.bot.x.send = lambda c, *a, **k: sent.append(c)
    s.bot.log = lambda m, *a, **k: None
    return s, s.bot, s.state, sent


time.time = lambda: clock[0]
try:
    t0 = real()
    clock[0] = t0
    s, b, g, sent = fresh(rest_below_hp=80, rest_until_hp=80, rest_below_ma=65, rest_until_ma=65,
                          party_wait_msg="@wait", party_resume_msg="@ok", party_leader="")
    g.max_hp, g.hp, g.max_ma, g.ma = 93, 50, 70, 30
    g.party = {"Rage": {"hp": 90, "t": t0}, "Jade": {"hp": 50, "t": t0}}
    b.should_rest([], False)
    waits = lambda: [c for c in sent if "@wait" in c]
    oks = lambda: [c for c in sent if "@ok" in c]
    check(f"first rest tells the leader @wait ({waits()})", waits() and waits()[0].startswith("/Rage @wait"))

    # resting; HP climbs near the top and mana within 2% of 'until' -> full_tick's close-enough @ok
    g.resting = True
    clock[0] = t0 + 30
    g.hp, g.ma = 79, 45                    # 45/70 = 64%: within 2 of 65
    b.x.full_tick()
    check(f"close enough: @ok sent ({oks()})", len(oks()) == 1 and not b.x._sent_wait)
    check("rest flag still up (the old trap)", getattr(b, "_rest_begun", False))

    # a fight breaks the rest; HP/mana drop again; fight over -> new rest must @wait again
    g.resting = False
    g.in_combat = True
    clock[0] = t0 + 50
    g.in_combat = False
    g.hp, g.ma = 40, 20
    n = len(waits())
    b.should_rest([], False)
    check(f"new rest after the @ok says @wait again ({waits()[n:]})", len(waits()) == n + 1 and b.x._sent_wait)

    # still inside one hold: sitting back down doesn't spam @wait
    g.resting = False
    clock[0] = t0 + 60
    n = len(waits())
    b.should_rest([], False)
    check("same hold, sit back down: no second @wait", len(waits()) == n)

    # solo: no @wait at all, and no repeat of the before-rest step every sit-down
    s, b, g, sent = fresh(rest_below_hp=80, rest_until_hp=80, party_wait_msg="@wait")
    g.max_hp, g.hp = 93, 40
    clock[0] = t0 + 100
    b.should_rest([], False)
    check("solo: no @wait", not [c for c in sent if "@wait" in c])
finally:
    time.time = real
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
