"""Security hunt 2026-12-20: (1) 'No pairing' on the phone page only lets in requests carrying the page's own
X-MudPilot-Key header (a plain form post from another web site — CSRF — could type commands); (2) pairing tries are
counted one at a time (400 wrong codes at once never burnt the code); (3) in the realm a BBS logon step needs its
prompt at the start of a line ('Bob gossips: Please select a realm:' typed the realm digit); (4) a password typed by
hand at the login is shown as (password) and kept out of the Sent list Copy diagnostics pastes."""
import json, os, queue, sys, tempfile, threading, time, urllib.request, urllib.error
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, webremote
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

vault = {}
config.get_password = lambda user, *a: vault.get(user)
config.set_password = lambda user, pw, *a: (vault.__setitem__(user, pw) if pw else vault.pop(user, None)) or True

root = tempfile.mkdtemp()
config.DATA_DIR = os.path.join(root, "data")
os.makedirs(os.path.join(config.DATA_DIR, "control"))

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
class T:
    connected = True
    events = queue.Queue()
    lines = []
    def send_line(self, x): self.lines.append(x)
    def send_raw(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
logs = []
s.log = lambda m, *a, **k: logs.append(m)

# ---------------------------------------------------------------- 1. No pairing + CSRF
typed = []
stop_pump = False
def pump():
    while not stop_pump:
        try:
            s._bg.get(timeout=0.05)()
        except queue.Empty:
            pass
threading.Thread(target=pump, daemon=True).start()
st.web_on, st.web_bind, st.web_control, st.web_no_pair = True, "127.0.0.1", True, True
st.web_port = int(os.environ.get("PORT", 23300)) + 11
webremote.HUB_LOOPBACK = False
s.web.tick()
base = s.web.url.rstrip("/")
check("phone page started on loopback", bool(base))
s.web._a_type = lambda v: typed.append(v) or "sent"

def post(path, body, headers):
    r = urllib.request.Request(base + path, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()

# what a hostile page can send cross-site without the browser asking first: a text/plain form post, no custom header
csrf = b'{"a":"type","v":"drop all","x":"="}'
code, _ = post("/api/do", csrf, {"Content-Type": "text/plain"})
check("no pairing: a cross-site form post (no X-MudPilot-Key header) is refused", code == 403 and not typed)
s.web._last_act = 0
code, body = post("/api/do", json.dumps({"a": "type", "v": "look"}).encode(),
                  {"Content-Type": "application/json", "X-MudPilot-Key": ""})
check("no pairing: the page's own request (empty key header) still gets in", code == 200 and typed == ["look"])
r = urllib.request.Request(base + "/api/me")
try:
    urllib.request.urlopen(r, timeout=5); g = 200
except urllib.error.HTTPError as e:
    g = e.code
check("no pairing: a GET without the header is refused too", g == 403)
r = urllib.request.Request(base + "/api/me", headers={"X-MudPilot-Key": ""})
with urllib.request.urlopen(r, timeout=5) as resp:
    check("no pairing: a GET with the page's header gets in", resp.status == 200)
st.web_no_pair = False
s.web.fails.clear(); s.web.blocked.clear()

# ---------------------------------------------------------------- 2. pairing tries one at a time
c = s.web.pair_code()
wrong = [f"{(int(c) + i) % 1000000:06d}" for i in range(1, 200)]
bar = threading.Barrier(len(wrong))
def guess(n, g):
    bar.wait()
    s.web.pair(f"100.64.0.{n % 250}", g)
ts = [threading.Thread(target=guess, args=(n, g)) for n, g in enumerate(wrong)]
[t.start() for t in ts]; [t.join() for t in ts]
check("199 wrong codes sent at once burn the code (5 tries)", not s.web.pair("100.64.1.1", c))
s.web.fails.clear(); s.web.blocked.clear()
c = s.web.pair_code()
check("a fresh code still pairs", bool(s.web.pair("100.64.1.2", c)))
stop_pump = True
st.web_on = False
s.web.tick()

# ---------------------------------------------------------------- 3. logon steps vs chat in the realm
st.logon_steps = [{"match": "Please select a realm:", "send": "2", "every": True},
                  {"match": "(N)onstop, (Q)uit, or (C)ontinue?", "send": "q", "every": True}]
s._fired_once.clear(); s._entered = False
T.lines.clear()
s._triggers("Please select a realm:")
check("at the BBS menu the logon step still answers", T.lines == ["2"])
T.lines.clear(); s._every_at = {}
s._entered = True
s._fired_once.update(("login-user", "login-pass", "_was_in"))
s._triggers("Bob gossips: Please select a realm:")
s._triggers("Eve telepaths: (N)onstop, (Q)uit, or (C)ontinue?")
check("in the realm, chat quoting a menu prompt types nothing", T.lines == [])
s._every_at = {}
s._triggers("Please select a realm:")
check("in the realm, the menu itself (back at the BBS) still answers", T.lines == ["2"])
st.logon_steps = []

# ---------------------------------------------------------------- 4. a password typed by hand at the login
s._entered = False; s._fired_once.clear()
st.username, st.host = "testuser", "h.test"
s.password = ""
shown = []
s.on_sent = lambda cmd, from_bot: shown.append(cmd)
s._triggers("Enter your password: ")            # (nothing saved: the login trigger has nothing to type)
T.lines.clear()
s.send("not-a-real-pw-1220")
check("typed password goes to the game", T.lines[-1:] == ["not-a-real-pw-1220"])
check("typed password isn't in the Sent list (Copy diagnostics)",
      all("not-a-real-pw-1220" not in c for _t, c in s.timeline.sent))
check("typed password shows as (password) on the screen", shown[-1:] == ["(password)"])
s._triggers("Please enter your selection:")
s.send("p")
check("a menu answer still shows as typed", shown[-1:] == ["p"] and s.timeline.sent[-1][1] == "p")
vault["testuser"] = "saved-pw-1220"            # (the fake vault ignores host)
s._triggers("Some board's own prompt >")
s.send("saved-pw-1220")
check("the saved password typed at an odd prompt is hidden too", shown[-1:] == ["(password)"])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
