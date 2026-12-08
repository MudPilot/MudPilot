"""Stock boards (bug hunt 2026-11-29): MajorMUD without Paradigm's 'pro'. Its answer, 'Your command had no effect.'
(or 'You say "pro"' with fast talk), came back within 5 s of a path step and was read as the STEP doing nothing: the
move queue was cleared, the pilot's trusted room dropped and a learned exit on the last steps forgotten. Twice
that answer with no room number ever read: the board has no 'pro' — not asked again this session, a Rego included.
Plus a whole login on a Worldgroup-style board (menus, logon steps) through to the realm on the practice server."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Tester"; st.host = "bbs.example.org"
s = Session(st); s._no_log_file = True
b, gs = s.bot, s.state
sent, dropped = [], []
s.send = lambda c, *a, **k: sent.append(c)
b._drop_bad_learned = lambda: dropped.append(1)

def walking_then_pro():
    """A path step a moment ago, then 'pro' (the pilot checking a look-alike room)."""
    b.walking, b.path = True, type("P", (), {"steps": [], "title": "Go to 9/19"})()
    b._last_cmd = ("e", False); b._step_sent_at = time.time(); b._macro_at = 0
    b._locate_at = 0
    sent.clear()
    return b.locate_now("looks like other rooms")

check("stock board: 'pro' is never asked (Dan 12-08: it's the profile settings, sent mid-fight)",
      not walking_then_pro() and not sent)
s.world.paradigm = True                 # the rest: what its 'no effect' does on a board where it is asked
b._no_locate = False
check("'pro' is asked on Paradigm", walking_then_pro() and sent == ["pro"])
gs.pending.append(("e", time.time()))
b.note_line("Your command had no effect.")
check(f"its 'no effect' isn't the step failing (no learned exit dropped {dropped}, queue kept {list(gs.pending)})",
      not dropped and gs.pending)
check("…and isn't asked again straight away", not walking_then_pro() or sent == ["pro"])
b._locate_at = 0
walking_then_pro()
b.note_line('You say "pro"')
check(f"fast talk's 'You say \"pro\"' the same ({dropped})", not dropped)
check(f"twice: the board has no 'pro' — off ({b._locate_failed})", b.locate_off())
check("not sent again", not walking_then_pro() and not sent)
b2_ = Session(st); b2_._no_log_file = True; b2_.send = lambda c, *a, **k: None
for _ in range(2):
    b2_.bot._last_cmd = ("pro", False); b2_.bot.note_line("Huh?")
check("'Huh?' twice the same", b2_.bot.locate_off())
b.resume = {"target": (9, 19)}
b.dead_blocked = lambda *a: False
try:
    b.rego()
except Exception:
    pass
check(f"a Rego doesn't turn it back on ({b._locate_failed})", b.locate_off())
gs.locate_ok += 1                       # you typed it and the board did answer after all
check("a room number read: on again", not b.locate_off())

# Paradigm: 'pro' answered before — a later 'no effect' (knocked down…) doesn't switch it off
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Tester"
s2 = Session(st2); s2._no_log_file = True
b2 = s2.bot
s2.send = lambda c, *a, **k: None
s2.state.locate_ok = 3
for _ in range(3):
    b2._last_cmd = ("pro", False); b2.note_line("Your command had no effect.")
check(f"Paradigm (answered before): still on ({b2._locate_failed})", not b2.locate_off())

# a step's own 'no effect' (not after 'pro') still means the wrong room
dropped.clear()
b._locate_failed, b._no_locate = 0, False
b.walking, b.path = True, type("P", (), {"steps": [], "title": "Go to 2/487"})()
b._last_cmd = ("go hole", False); b._step_sent_at = time.time(); b._macro_at = 0; b._locate_at = 0
b.note_line("Your command had no effect.")
check(f"a room command's 'no effect' still checks where we are ({dropped})", dropped)

# ---- a whole login on a Worldgroup-style board, then the realm (practice server on the Stock map)
import asyncio, threading
from mudpilot import simserver
from mudpilot.worlddb import WorldDB
PORT = int(os.environ.get("PORT", 32431))
os.environ["PROFMT"] = "Your command had no effect."   # stock: no 'pro'
seen = []
async def front(sim, reader, writer):
    def w(t):
        writer.write(t.replace("\n", "\r\n").encode("cp437", "replace"))
    async def line():
        d = await reader.readline()
        if not d:
            raise ConnectionError
        seen.append(d.decode("cp437", "replace").strip())
        return seen[-1]
    w("Worldgroup\nIf you already have a User-ID on this system, type it in and press ENTER: ")
    await line()
    w("Enter your password: ")
    await line()
    w("\nYou have no new mail.\nPress any key to continue...")
    await line()
    w("\n Main Menu\nMake your selection (E,G,X or ? for help): ")
    while (await line()).upper() != "G":
        w("Make your selection (E,G,X or ? for help): ")
    w("\n Games\nMake your selection (M or X to exit): ")
    while (await line()).upper() != "M":
        w("Make your selection (M or X to exit): ")
    w("\n MajorMUD\n[MAJORMUD]: ")
    while (await line()).upper() != "E":
        w("[MAJORMUD]: ")
    class R:
        n = 2
        async def readline(self):
            if self.n:
                self.n -= 1
                return b"x\r\n"                     # (the practice server's own login lines: done above)
            d = await reader.readline()
            seen.append(d.decode("cp437", "replace").strip())
            return d
    await simserver.handle(sim, R(), writer)

world = WorldDB(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mudpilot", "bundled",
                             "Stock.db"))
sim = simserver.Sim(world, seed=3, mob_rate=0.0, start=(1, 1))
def serve():
    async def go():
        srv = await asyncio.start_server(lambda r, w: front(sim, r, w), "127.0.0.1", PORT)
        async with srv:
            await srv.serve_forever()
    asyncio.run(go())
threading.Thread(target=serve, daemon=True).start()
time.sleep(0.5)
st3 = config.Settings(); st3.save = lambda: None
st3.host, st3.port, st3.username, st3.auto_reconnect = "127.0.0.1", PORT, "Tester", False
st3.logon_steps = [{"match": "Press any key", "send": "^M"}, {"match": "Make your selection (E,G,X", "send": "G"},
                   {"match": "Make your selection (M or X", "send": "M"}]
s3 = Session(st3); s3._no_log_file = True; s3.password = "secret"
s3.connect()
end = time.time() + 20
while time.time() < end and s3.state.room != (1, 1):
    s3.poll(); time.sleep(0.03)
check(f"logged in through the menus to the realm ({seen[:6]}, room {s3.state.room})",
      seen[:6] == ["Tester", "secret", "", "G", "M", "E"] and s3.state.room == (1, 1))
try:
    s3.disconnect()
except Exception:
    pass
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
