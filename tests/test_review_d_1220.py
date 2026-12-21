"""Review of the staged 12-20 patches (review_d, wave 5):
1. 1220_minors #5 — a hand-typed 'eq': any refusal-looking line before the game's answer to it ("You do not have enough
   mana…" for a cast MudPilot sent just before, "You can't …") dropped the hold AND ended the watch, so the real
   "You are now wearing X" a moment later was ignored — the item you put on yourself wasn't left alone (0.8.301 always
   kept it 10 minutes).
2. 1220_gear #1 — the refusal "You may not ready a 2-handed weapon with your X worn!" within 5 s of an unswap was taken
   as the USUAL weapon being a two-hander even when it answered the backstab blade going back on (the rearm after a
   quick kill): a one-handed usual weapon was then marked two-handed and the off-hand item came off before it for the
   rest of the session."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
config.get_password = lambda *a, **k: None
config.set_password = lambda *a, **k: True
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True


def check(n, c):
    global ok; ok &= bool(c); print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())


class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False


# ---------------------------------------------------------------- 1. typed 'eq' and an unrelated line first
st = config.Settings(); st.save = lambda *a, **k: None; st.save_quietly = lambda *a, **k: None
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel()
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b, g = s.bot, s.state
b.send = lambda c, **k: None
g.carrying = ("53 platinum pieces, golden headdress (Head), rift staff (Weapon Hand), platinum plate gauntlets, "
              "platinum boots, white gold ring")
s.send("eq white gold ring")
b.note_line("You do not have enough mana to cast that spell.")    # (the answer to a cast sent just before)
b.note_line("You are now wearing white gold ring.")
check(f"typed eq, an earlier command's 'You do not have…' first: the ring is still kept ({b.manual_kept()})",
      "white gold ring" in b.manual_kept())
check(f"...and logged as put on ({[l for l in logs if 'put on' in l]})",
      any("white gold ring" in l for l in logs if "You put on" in l))
logs.clear()
s.send("eq platinum boots")
b.note_line("You may not wear that item!")
check(f"a real refusal still drops it ({b.manual_kept()})", "platinum boots" not in b.manual_kept())
check(f"...and isn't logged ({logs})", not [l for l in logs if "You put on" in l])
b._typed_wear = None

# ---------------------------------------------------------------- 2. blade refused right after an unswap
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Qzyphus"
s2 = Session(st2, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s2._no_log_file = True
sent = []
s2.telnet = Tel(); s2._entered = True
b2 = s2.bot
b2.log = lambda m, *a, **k: None
b2.send = lambda c, *a, **k: sent.append(c)
st2.backstab_weapon, st2.main_weapon = "magical quartz rod", "emerald-hilted rapier"


def feed(*ls):
    for ln in ls:
        s2._line([(ln, Style())])


feed("You are now holding magical quartz rod.",
     "You are carrying phoenix feather (Neck), elven cloak (Back), magical quartz rod (Weapon Hand), "
     "emerald-hilted rapier, blackened wrist guard, rope and grapple")
b2._bs_back = None
check("unswap with the blade in hand", b2._bs_unswap())
feed("You are now holding emerald-hilted rapier.", "You are now wearing blackened wrist guard.")
# a one-round kill: *Combat Off*, the rearm puts the blade back on a second later — refused (a two-hander MME
# doesn't call one), well inside 5 s of the unswap
b2._held = "emerald-hilted rapier"
pre, back = b2._bs_swap("magical quartz rod")
b2._bs_back = back
feed("You may not ready a 2-handed weapon with your blackened wrist guard worn!")
two = getattr(b2, "_bs_two", set())
check(f"the blade is learnt as a two-hander ({two})", "magical quartz rod" in two)
check(f"the one-handed usual weapon is NOT ({two})", "emerald-hilted rapier" not in two)
b2._held = "magical quartz rod"
pre, back = b2._bs_swap("magical quartz rod")
check(f"...so the wrist guard isn't taken off before the rapier ({back})",
      "remove blackened wrist guard" not in back)

# ---------------------------------------------------------------- 3. a bot Go to waiting behind YOUR Go to's plan
# 1220_threads: the waiting Go to's done(False) now comes after your plan is in — when your Go to is already walking
# by then, a caller's 'no route → start the loop from here' (back to the loop after a boss hunt / Multi Go to /
# a walk's 'back to the loop instead') took the walk over from your Go to. Before 1220_threads it came at once, while
# yours was still being worked out, so yours set off after it and won.
import threading
st3 = config.Settings(); st3.save = lambda: None; st3.my_name = "Miserable"
s3 = Session(st3); s3._no_log_file = True
s3.telnet = Tel(); s3._entered = True
s3.log = lambda m, *a, **k: None
b3 = s3.bot
MINE, LOOP = (15, 10023), (1, 1813)
gate = threading.Event()
calls = []


def fake_goto(target, then=None, ask=None, _retry=False, _looked=False):
    if getattr(b3, "_planning", False) and threading.current_thread() is threading.main_thread():
        calls.append((tuple(target), "refused"))
        return False
    calls.append((tuple(target), threading.current_thread().name))
    if tuple(target) == MINE:
        b3._user_goto_at = time.time()          # (goto(): your Go to from the window)
        gate.wait(5)                            # (a short Go to: worked out well inside the 100 ms wait)
        b3.walking = walk_off["v"]              # (your Go to sets off — or found no way)
    return walk_off["v"]


b3.goto = fake_goto
walk_off = {"v": True}
q = []
s3.tk_after = lambda ms, f: q.append((time.time() + ms / 1000, f))


def pump(secs, until=lambda: False):
    t0 = time.time()
    while time.time() - t0 < secs:
        now = time.time()
        for x in [x for x in q if x[0] <= now]:
            q.remove(x); x[1]()
        if until():
            return True
        time.sleep(0.005)
    return until()


took_over = []
fallback = lambda ok: ok or took_over.append("start_path(loop)" + (" over your walk" if b3.walking else ""))
gate.set()
b3.goto_bg(MINE)
b3.goto_bg(LOOP, done=fallback)
pump(1)
check(f"your Go to set off first: the waiting one's fallback doesn't take the walk over ({took_over}, {calls})",
      not any("over your walk" in x for x in took_over) and not any(c[0] == LOOP for c in calls))
# your Go to found no way (nothing walking): the waiting caller still hears 'no' and does its fallback, as before
gate.clear(); calls.clear(); took_over.clear(); b3.walking = False; walk_off["v"] = False
gate.set()
b3.goto_bg(MINE)
b3.goto_bg(LOOP, done=fallback)
pump(1)
check(f"your Go to went nowhere: the caller's fallback runs ({took_over})", took_over == ["start_path(loop)"])
pump(2, lambda: not getattr(b3, "_planning", False) and not q)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
