"""Dan, 2026-12-08 — Dimebag on Omniverse cast 'harm' after a reroll in the character editor: the spell list was read
once a run, so the old one stayed ('Your command had no effect.'). Now every time we're back in the realm the
spells are read again, and out of the character editor the old list is dropped and 'stat' is read first too."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda *a, **k: None; st.my_name = "Dimebag"; st.auto_spells = True
s = Session(st); s._no_log_file = True
sent, logs = [], []
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): sent.append(x)
    def close(self): self.connected = False
s.telnet = T()
s.log = lambda m, *a, **k: logs.append(m)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.send = lambda c, *a, **k: sent.append(c)
g.char_class, g.level = "Priest", 5
s._connected_at = time.time() - 100
for _n in ("_reconnect_tick", "_dead_line_tick", "_quiet_line_tick", "_idle_partial_tick"):
    setattr(s, _n, lambda *a, **k: None)          # (no game here: keep the fake line up)
class _V: pass

def back_in():
    time.sleep(0.01)
    g.last_prompt = time.time()
    v = _V(); v.t = time.time(); v.name = "Sewer Tunnel"; v.monsters = []; v.items = []; v.exits = []; v.players = []
    g.view = v                                     # (a room shows: we're back in)
    sent.clear(); g.pending.clear()
    s.poll()
    if b._spells_asked:
        return [c for c in sent if c in ("stat", "spells")]
    return ask()[1]

def ask():
    sent.clear(); g.pending.clear(); g.in_combat = False
    g.last_prompt = time.time()
    return b.maybe_read_spells(), list(sent)

def entered():
    """back in: what went out for it (the poll's own bot tick, or the next ask)"""
    out = back_in()
    return [c for c in out if c in ("stat", "spells")]

# first entry: spells read
out = entered()
check("in the realm", s._entered)
check(f"first entry: spell list asked for ({out})", "spells" in out and "stat" not in out)
g.known_spells = ["harm", "mihe"]
check("…once (not again while still in)", not ask()[0])

# train stats and back: read again; the list kept till the new one comes
s.leave_realm("training stats")
known_at_entry = []
_orig = b.maybe_read_spells
def _spy():
    known_at_entry.append(g.known_spells)
    return _orig()
b.maybe_read_spells = _spy
out = entered()
check("back from train stats: in again", s._entered)
check(f"…spells read again ({out})", "spells" in out and "stat" not in out)
check("…the old list kept till the new one comes", known_at_entry[:1] == [["harm", "mihe"]])

# character editor (a reroll): list dropped, stat + spells
s.leave_realm("character editor")
known_at_entry.clear()
out = entered()
check("back from the character editor: old list dropped", known_at_entry[:1] == [None])
check(f"…stat and spells read ({out})", out[:2] == ["stat", "spells"])
check("…stat only that once", "stat" not in ask()[1])

# a fresh login (new connection) reads them too
s._entered = False; s._left_at = 0.0; s._connected_at = time.time() - 1
b._spells_asked = True
out = entered()
check(f"new login: spells read ({out})", "spells" in out)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
