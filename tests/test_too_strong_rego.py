"""0.8.258 (player report "not attacking"): after running from a cave worm twice, MudPilot marked it too strong for 30
minutes (no attacks, the room routed round). The worm loop he picked and Rego'd twice then walked out of the room with
the worm in it. Your own Rego / loop / path pick now tries again, like your own Go to; MudPilot's own restarts don't."""
import os, sys, time, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
b = s.bot
worm = s.world.monster_names.get("cave worm") or {"name": "cave worm"}
room = (1, 866)

def mark():
    b._too_strong = {room: (time.time() + 1800, "cave worm")}
    s.world.user_avoid = frozenset({room, (1, 5)})

started = []
b.start_path = types.MethodType(lambda self, mp, loop=None, checked=False:
                                (self._too_strong and self._user_started() and self._forget_too_strong("Loop x"),
                                 started.append(mp)), b)

# --- MudPilot's own restart (comeback / reconnect): the mark stays
mark()
def own():
    return b._user_started()
check("called from automation itself: not 'you'", own() is False)
check("the worm is marked", b._too_strong_mob(worm))

ns = {"b": b}
# --- the real rego() from an app.py frame
mark()
mp = types.SimpleNamespace(title="CaveWorm-1 866", resolved=False, steps=[])
b.resume = {"path": mp, "loop": True}
b.dead_blocked = lambda why: False
type(s.state).room = property(lambda self: room)
code4 = compile("def rego_click():\n    return b.rego()\n", os.path.join(here, "mudpilot", "app.py"), "exec")
exec(code4, ns)
ns["rego_click"]()
check(f"Rego button: the mark's gone and the loop starts ({len(started)})", not b._too_strong and started)
check("…its room is no longer gone round (other avoided rooms stay)", s.world.user_avoid == frozenset({(1, 5)}))
check("…and the log says why", any("trying the cave worm again" in l for l in logs))
# --- rego() from MudPilot itself (reconnect carry-on): stays
mark()
b.resume = {"path": mp, "loop": True}
b.rego()
check("MudPilot's own Rego: the mark stays", b._too_strong_mob(worm))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
