"""0.8.227.10 (Dan: Revolution PVE "requires hands on just to get him to follow every time we go a portal or vortex").
Evolution disbanded on purpose (party sync 'disband': 5 minutes of no automatic regrouping), then Miserable invited
Revolution PVE and sent @join: both were refused ("Not joining Miserable — automatic regrouping paused") for the whole
5 minutes, and only '@do join miser' got through. An invite or @join from a player with @ commands is them asking."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_disband_new_leader"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Revolution"; st.party_sync = True
st.remote_players = {"Miserable": {"invite": True}, "Evolution": {"invite": True}}
s = Session(st); s._no_log_file = True
wire, logs = [], []
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): wire.append(x)
    def close(self): self.connected = False
s.telnet = Tel(); s._entered = True
_log = s.log
s.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))
s.state.party = {"Evolution": {}, "Revolution": {}}
s.bot.x._following = "Evolution"
s.partysync.command("Evolution", "disband")
check("Evolution's disband: the pause is on", s._party_hold_until > 0)
wire.clear()
s.remote.note_invite("Miserable has invited you to follow him.")
check(f"Miserable's invite: joined ({wire})", "join Miserable" in wire)
check("…no 'Not joining' refusal", not any("Not joining" in m for m in logs))
wire.clear(); s.remote._joined = {}
s.remote.c_join("Miserable", "")
check(f"Miserable's @join: joined ({wire})", "join Miserable" in wire)
# the pause still stops automatic regrouping MudPilot does by itself
wire.clear()
s.send("join Evolution", from_bot=True)
check(f"…but an automatic join of its own is still held ({wire})", "join Evolution" not in wire)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
