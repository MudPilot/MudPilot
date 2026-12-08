"""Phone page controls (Dan, 2026-12-07: "controls via cellphone"): off unless web_control is ticked; then the
paired key can Stop / Rego, Go to / Run / Sneak, start a loop, set Combat, flip a few toggles, Connect / Hang up and
type — and nothing else. Never over a plain LAN address. No key = nothing."""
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
config.set_password = lambda user, pw: (vault.__setitem__(user, pw) if pw else vault.pop(user, None)) or True

root = tempfile.mkdtemp()
config.DATA_DIR = os.path.join(root, "data")
os.makedirs(os.path.join(config.DATA_DIR, "control"))

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
class T:
    connected = True
    events = queue.Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
logs = []
s.log = lambda m, *a, **k: logs.append(m)
sent, did = [], []
s.send = lambda c, from_bot=False: sent.append(c)
s.bot.goto = lambda key, then=None, ask=None, **k: did.append(("goto", tuple(key), then)) or True
s.bot.stop = lambda why="": did.append(("stop", why))
s.safety.hangup = lambda reason, manual=False: did.append(("hangup", manual))

# the window's thread: drain the session's job queue like Session.poll does
stop_pump = False
def pump():
    while not stop_pump:
        try:
            s._bg.get(timeout=0.05)()
        except queue.Empty:
            pass
threading.Thread(target=pump, daemon=True).start()

check("control off by default", st.web_control is False)
st.web_on, st.web_bind = True, "127.0.0.1"
st.web_port = int(os.environ.get("PORT", 8790)) + 7
s.web.tick()
base = s.web.url.rstrip("/")
c = s.web.pair_code()

def req(path, key=None, data=None):
    h = {"X-MudPilot-Key": key} if key else {}
    if data is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    r = urllib.request.Request(base + path, data=data, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {}

code, body = req("/api/pair", data={"code": c})
key = body.get("key")
check("paired", code == 200 and key)

def do(a, v=""):
    s.web._last_act = 0
    return req("/api/do", key=key, data={"a": a, "v": v})[1]

r = do("stop")
check("watch-only while unticked: nothing happens", not r.get("ok") and "watch-only" in r.get("msg", "") and not did)
check("no key: refused", req("/api/do", data={"a": "stop"})[0] == 403)
check("wrong key: refused", req("/api/do", key="nope", data={"a": "stop"})[0] == 403)

st.web_control = True
s.web._snap_at = 0
s.web.tick()
me = req("/api/me", key=key)[1]
check("me says control is on, with combat + toggles", me.get("control") is True and me.get("combat") in ("fight", "sneak", "run")
      and "no_wait" in me.get("toggles", {}))

r = do("stop")
check("Stop", r.get("ok") and did[-1][0] == "stop")
s.bot.walking = False; s.bot.resume = None
r = do("rego")
check("Rego with nothing to resume says so", not r.get("ok") and "nothing" in r["msg"])

r = do("goto", "1/1")
check("Go to a room by number", r.get("ok") and did[-1][:2] == ("goto", (1, 1)))
r = do("goto", "999/999999")
check("Go to a room that doesn't exist: refused", not r.get("ok"))
r = do("goto", "1/1; drop all")
check("junk after the room number: refused", not r.get("ok"))

r = do("combat", "sneak")
check("Combat → Sneak by", r.get("ok") and st.auto_combat and st.sneak_by)
r = do("combat", "run")
check("Combat → Run", r.get("ok") and not st.auto_combat and not st.sneak_by)
r = do("combat", "nuke everything")
check("Combat: only fight/sneak/run", not r.get("ok"))

was = st.no_wait
r = do("toggle", "no_wait")
check("NoWait flips", r.get("ok") and st.no_wait is (not was))
pw_before = st.save_password
r = do("toggle", "save_password")
check("a setting that isn't a phone toggle: refused", not r.get("ok") and st.save_password == pw_before)
r = do("toggle", "web_control")
check("can't untick its own guard either", not r.get("ok") and st.web_control)

r = do("type", "say hi\x1b[2J")
check("typing goes out as typed (control chars stripped)", r.get("ok") and sent[-1] == "say hi[2J")
r = do("type", "x" * 500)
check("typing capped at 200", len(sent[-1]) == webremote.TYPE_MAX)

r = do("hangup")
check("Hang up (manual)", r.get("ok") and did[-1] == ("hangup", True))
T.connected = False
r = do("connect")
check("Connect with no saved password: refused, says why", not r.get("ok") and "password" in r["msg"])
T.connected = True

r = do("_say", "x")
check("private methods aren't actions", not r.get("ok") and r["msg"] == "unknown action")
r = do("__init__")
check("dunder names aren't actions", not r.get("ok"))

s.web._last_act = time.time()
r = req("/api/do", key=key, data={"a": "stop"})[1]
check("a burst is slowed down", not r.get("ok") and "one at a time" in r["msg"])

code, pl = req("/api/places?q=1/1", key=key)
check("places: a room by number", code == 200 and any(x["k"] == "1/1" for x in pl.get("rooms", [])))

check("every action is logged as Phone: …", sum(1 for m in logs if m.startswith("Phone: ")) >= 8)

# never over a plain LAN address
s.web.addr = "192.168.1.20"
check("LAN address: watch-only", not s.web.control_on() and "LAN" in s.web.control_why())
s.web.addr = "100.71.2.3"
check("tailnet address: control works", s.web.control_on())
s.web.addr = "127.0.0.1"

stop_pump = True
st.web_on = False
s.web.tick()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
