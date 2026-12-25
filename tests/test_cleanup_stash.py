"""Sunstone wristband (flag 134) with a party of four (Dan, 12-24): a saracen head each farmed in one go, Tolgard's
heavy box asked for by each member (an NPC hand-out, not something to fetch), 'peruse red book' retried (an intellect
roll), and a dwarven ale each bought at the one shop and handed over there."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, questrun
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Leader"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, g, qr, w = s.bot, s.state, s.questrun, s.world
sent = s.telnet.sent
logs = []
s.on_alert = lambda m, *a, **k: None
import types
cfg = s.settings
cl = b.cleanup
now = time.time()
lt = time.localtime(now + 20 * 60)
cfg.cleanup_time = f"{lt.tm_hour:02d}:{lt.tm_min:02d}"       # cleanup in ~20 min
cfg.cleanup_stash_on = True
cfg.cleanup_stash_room = "1/2000"
cfg.cleanup_stash_mins = 30
cfg.stash_items = ["white dragon hide"]
STASH, HOUSE, START = (15, 2075), (1, 2000), (15, 2070)
loop = types.SimpleNamespace(steps=[types.SimpleNamespace(room=START)], title="Ice loop", is_loop=True)
b.x.stash_room = lambda lp=None: STASH
b.x.leader = lambda: None
cl.note_hidden(STASH, [(2, "white dragon hide"), (500, "gold crowns")])
check(f"the tally counts what the stash hid ({cl.ledger()})",
      cl.ledger()["15/2075"]["items"] == {"white dragon hide": 2, "gold crowns": 500})
goes, sent = [], []
def goto(room, then=None, **k):
    goes.append((tuple(room), then)); g.candidates = [tuple(room)]; b.walking = False; return True
b.goto = goto
b.send = lambda t, *a, **k: sent.append(t)
check("20 min before a 30-min window: due", cl.due())
check("lap end starts the move", cl.lap_end(loop) and goes[-1][0] == STASH)
def run(n=40, until_i=False):
    for _ in range(n):
        if cl.job: cl.job["t"] -= 60
        k = len(sent)
        cl.tick()
        if until_i and len(sent) > k and sent[-1] == "i":
            return
run(12, until_i=True)
check(f"searches and picks it all up ({sent})", sent[:4] == ["search", "get white dragon hide", "get white dragon hide",
                                                            "get 500 gold crowns"])
g.carrying = "500 gold crowns, 2 white dragon hide"
g.coins = {"gold crown": 500}
g.inv_seq += 1
sent.clear()
run(3)
check(f"then to the gang house ({goes[-1]})", goes[-1][0] == HOUSE)
check("the tally's empty once it's picked up", "15/2075" not in cl.ledger())
run(12, until_i=True)
check(f"drops it in the gang house ({sent})", "drop white dragon hide" in sent and "drop 500 gold crowns" in sent)
g.carrying = "Nothing!"; g.coins = {}
g.inv_seq += 1
run(4)
check(f"back to the loop ({goes[-1]})", goes[-1] == (START, loop) and cl.job is None)
check("only once per cleanup", not cl.due() and not cl.lap_end(loop))
check("after the move, till cleanup: nothing more stashed on the loop", cl.holding() and not b.x.stash_tick())
cl._done_for = 0
cfg.cleanup_stash_hide = True
g.carrying = "2 white dragon hide"; g.coins = {}
check(f"hide instead of drop when ticked ({cl._put_cmds()})", cl._put_cmds() == ["hide white dragon hide"] * 2)
cfg.cleanup_stash_on = False
check("off: never due", not cl.due())
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
