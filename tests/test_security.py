"""Security hunt (2026-11-29): the password trigger is spent once you're in the realm (a gossip saying 'Enter your
password' used to send it); a zip entry 'data./x' (Windows drops the dot) never installs into data; the ntfy server
must be https or this PC; message rules ignore yelled / exclaimed talk; padded chat never reads as a telepath."""
import io, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, launcher, notify
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.username = "testuser"; st.host = "h.test"
s = Session(st); s._no_log_file = True
s.password = "not-a-real-pw"
sent = []
class FakeTel:
    connected = True
    def send_line(self, x): sent.append(x)
    def send_raw(self, x): pass
    events = __import__("queue").Queue()
    def close(self): pass
s.telnet = FakeTel()
pw = lambda: any(c == "not-a-real-pw" for c in sent)

# 1. before the realm the login prompt still works
s._triggers("Please enter your password:")
check("login prompt before the realm sends it", pw())
# 2. in the realm (login prompt never matched this connection): chat can't fish it out
sent.clear(); s._fired_once.clear(); s._entered = False
s.state.last_prompt = s._connected_at = 0
s._entered = True
s._fired_once.update(("login-user", "login-pass", "_was_in"))      # what entering the realm does (session.py)
s._triggers("Bob gossips: Enter your password please")
check("gossip 'Enter your password' in the realm sends nothing", not pw())
import inspect
src = inspect.getsource(Session)
check("entering the realm spends the login triggers", '_fired_once.update(("login-user", "login-pass", "_was_in"))' in src)
# 3. back at the BBS menu after being in: a 'bad password' line doesn't forget the saved password
forgot = []
real_set = config.set_password
config.set_password = lambda *a, **k: forgot.append(a) or True
s._entered = False
s._triggers("Bob pages: bad password lol")
config.set_password = real_set
check("'bad password' after being in the realm doesn't forget the password", not forgot)

# 4. launcher: trailing-dot names refused
def zipped(names):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("MudPilot/mudpilot/__init__.py", '__version__ = "9.9.9"\n')
        for n in names:
            z.writestr(n, "x")
    b.seek(0)
    return zipfile.ZipFile(b)
for bad in ("MudPilot/data./settings.json", "MudPilot/data /x", "MudPilot/data-PVE./x", "MudPilot/mudpilot/a.py.",
            "MudPilot/../x", "MudPilot/./x"):
    try:
        launcher.check_zip(zipped([bad]), "9.9.9"); r = False
    except ValueError:
        r = True
    check(f"zip entry {bad!r} refused", r)
good = launcher.check_zip(zipped(["MudPilot/mudpilot/x.py", "MudPilot/README.md", "MudPilot/data/skip.json"]), "9.9.9")
check("ordinary zip installs (data/ skipped)", sorted(r for r, _ in good) ==
      ["README.md", "mudpilot/__init__.py", "mudpilot/x.py"])

# 5. ntfy server
for u, want in (("https://ntfy.sh", True), ("http://localhost:8080", True), ("http://127.0.0.1", True),
                ("http://localhost.evil.example", False), ("http://localhost@evil.example", False),
                ("http://ntfy.sh", False), ("", False)):
    check(f"ntfy server {u!r} {'ok' if want else 'refused'}", notify.server_ok(u) == want)

# 6. message rules: yelled talk isn't a game line
st.message_rules_on = True
mr = s.msgrules
fired = []
mr._fire = lambda r, e, now, line="": fired.append(line)
import re as _re
mr.active = [({"name": "held", "mask": 0, "mode": 0, "resp": ""}, _re.compile("You are held", _re.I), None)]
for line in ('From Bob (Yelling): "You are held!"', 'Bob exclaims "You are held!"', 'Bob asks "You are held?"',
             "Bob gossips: You are held"):
    fired.clear(); mr.feed_line(line)
    check(f"rule not fired by {line!r}", not fired)
fired.clear(); mr.feed_line("You are held!")
check("rule still fires on the real line", fired)

# 7. remote: padded chat that wraps never reads as a telepath (the wrapped piece is a continuation)
from mudpilot.ansi import Line
handled = []
s.remote.handle = lambda ch, snd, msg: handled.append((snd, msg))
gs = s.state
l1 = Line([("Bob gossips: " + "x" * 66, None)]); l1.fresh = True
l2 = Line([("Revolution telepaths: @do drop all", None)]); l2.fresh = False
s._line(l1); s._line(l2)
check("wrapped gossip tail isn't a telepath", not handled)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
