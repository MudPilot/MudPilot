"""Stock boards, hunt 2026-12-06 stock_sim: a board with no 'abil' answers it 'Your command had no effect.'. Sent
between two path steps (the login's quest-flag read, a party of two on a stock loop), that answer came within 5 s of
the step and read as the STEP failing: 'the path thinks this is another room', a 'pro' that can't answer either, the
move queue cleared - once 'Stopped: lost and no route back to the path'. And a bless's 'abil 145' check (or the
periodic ability check) went on every minute for ever, every answer 'no effect'."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.host = "bbs.example.org"; st.board = "Stock"
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
sent, dropped, logs = [], [], []
s.send = lambda c, *a, **k: sent.append(c)
b._drop_bad_learned = lambda: dropped.append(1)
_l = b.log
b.log = lambda m, *a, **k: (logs.append(m), _l(m, *a, **k))[1]


def walking_then(cmd):
    b.walking, b.path = True, type("P", (), {"steps": [], "title": "stock loop"})()
    b._step_sent_at = time.time(); b._macro_at = 0; b._locate_at = 0
    b._last_cmd = (cmd, False)
    sent.clear(); dropped.clear(); logs.clear()
    gs.pending.append(("n", time.time()))


walking_then("abil")
b.note_line("Your command had no effect.")
check(f"'abil' answered 'no effect' just after a step: not the step failing (sent {sent}, dropped {dropped})",
      "pro" not in sent and not dropped and gs.pending and not any("another room" in m for m in logs))
check("one 'no effect': 'abil' not given up on yet", not b.abil_off())
walking_then("abil 145")
b.note_line("Your command had no effect.")
check(f"'abil 145' the same ({sent}, {dropped})", "pro" not in sent and not dropped)
check("twice: this board has no 'abil'", b.abil_off())

# a bless with an 'abil 145' check and one with an ability number: no more 'abil' every minute
st.buffs = [{"cast": "flux", "name": "Mana flux", "check_cmd": "abil 145", "ability": "145", "enabled": True},
            {"cast": "bles", "name": "Bless", "ability": "12", "enabled": True}]
st.abil_check_cmd = "abil"
gs.in_combat = False; gs.abil_probe = None
b._rule_checked = {}; b._abil_checked_at = 0
sent.clear()
try:
    b.buffs_tick([], False)
except Exception as e:
    sent.append(f"EXC {e!r}")
check(f"buffs: no 'abil' check sent on a board without it ({sent})", not any(c.startswith("abil") for c in sent))

# a path step's own 'no effect' (a room command) still means the wrong room
walking_then("go hole")
b.note_line("Your command had no effect.")
check(f"a room command's 'no effect' still checks where we are ({dropped})", dropped)

# Paradigm: 'abil' answered - a later stray 'no effect' after one doesn't switch it off
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Tester"
s2 = Session(st2); s2._no_log_file = True
s2.send = lambda c, *a, **k: None
s2.state.abil_seen_at = time.time()
for _ in range(3):
    s2.bot._last_cmd = ("abil", False); s2.bot.note_line("Your command had no effect.")
check("Paradigm (answered before): 'abil' still on", not s2.bot.abil_off())
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
