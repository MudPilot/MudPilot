"""Two real MudPilots (Session + Bot) on the practice server at once: a leader and a follower in one party.
Shared by tests/test_party_sim.py (2026-12-01). Each Session talks to the server over telnet like the real ones; the
test polls both and can move / drop / restart a player on the server side."""
import asyncio, os, sys, tempfile, threading, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
try:
    sys.stdout.reconfigure(errors="replace")         # (log lines with '—' / '→' on a cp1252 console)
except Exception:
    pass
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_party_sim"))
from mudpilot import config, simserver
from mudpilot.session import Session
from mudpilot.worlddb import WorldDB
DB = os.path.join(here, "mudpilot", "bundled", "Paradigm.db")
_real = None
ALL = ["query", "location", "inventory", "invite", "move", "execute", "settings", "hangup", "divert"]


def world():
    global _real
    if _real is None:
        _real = WorldDB(DB)
    return _real


def server(port, start, gates=None, seed=5, mob_rate=0, opts=None):
    sim = simserver.Sim(world(), seed=seed, mob_rate=mob_rate, start=start, gates=gates)
    sim.player_opts.update(opts or {})
    sim.port = port

    def run_server():
        async def go():
            srv = await asyncio.start_server(lambda r, w_: simserver.handle(sim, r, w_), "127.0.0.1", port)
            async with srv:
                await srv.serve_forever()
        asyncio.run(go())
    threading.Thread(target=run_server, daemon=True).start()
    time.sleep(0.4)
    return sim


class Char:
    def __init__(self, sim, name, friend, level=55, **cfg):
        st = config.Settings(); st.save = lambda: None; st.board = "Paradigm"
        st.my_name = name; st.host, st.port, st.username = "127.0.0.1", sim.port, name
        st.auto_reconnect = False; st.auto_combat = False; st.auto_rest = False; st.char_level = level
        st.remote_players = {friend: list(ALL)}
        for k, v in cfg.items():
            setattr(st, k, v)
        self.st, self.sim, self.name, self.level = st, sim, name, level
        self.logs = []
        self.open()

    def open(self):
        s = Session(self.st, world_path=DB); s.password = "x"; s._no_log_file = True
        s.on_alert = lambda m: None; s.on_no_route = lambda m: None
        _l = s.log
        s.log = lambda m, *a, **k: (self.logs.append((time.time(), m)), _l(m, *a, **k))[1]
        self.s = s
        s.connect()
        return s

    def entered(self):
        return self.s.state.room is not None and self.s._entered

    def p(self):
        """This character's player on the server."""
        return next((q for q in self.sim.players if q.name == self.name and q.online), None)

    @property
    def b(self):
        return self.s.bot

    def said(self, pat):
        import re
        return [m for _t, m in self.logs if re.search(pat, m)]


def run(chars, secs, until=None, step=0.02):
    end = time.time() + secs
    while time.time() < end:
        for c in chars:
            try:
                c.s.poll()
            except Exception as e:                     # a crash in poll is a finding: keep it visible
                c.logs.append((time.time(), f"POLL EXCEPTION {e!r}"))
                import traceback; traceback.print_exc()
        if until and until():
            return True
        time.sleep(step)
    return False


def gates_setup(sim, c):
    """Gates.setup for a player that's already in (the test's own levels / cash)."""
    p = c.p()
    if p is not None and sim.gates is not None:
        sim.gates.setup(p)
        for k, v in (sim.player_opts.get(p.name) or {}).items():
            setattr(p, k, v)
    return p


def form_party(ld, fo, secs=20):
    """Leader invites (session.send adds the '/Follower @join'); the follower's MudPilot joins on its own."""
    run([ld, fo], 6, lambda: ld.entered() and fo.entered())
    ld.s.send(f"invite {fo.name}")
    ok = run([ld, fo], secs, lambda: fo.p() is not None and fo.p().leader is ld.p())
    run([ld, fo], 2)
    return ok
