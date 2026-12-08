"""Dan, 2026-12-07: "Pair a phone isn't working". Two MudPilots on one PC both listened on the same tailnet address and
port (Windows lets two servers share a port when they ask for SO_REUSEADDR), so the phone reached the other one's page
with the wrong code. Now: one port per MudPilot, and a code shown in any MudPilot on the PC pairs on any of their pages."""
import json, os, queue, sys, tempfile, urllib.request, urllib.error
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
port = int(os.environ.get("PORT", 8790)) + 11

def mk(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name
    s = Session(st); s._no_log_file = True
    class T:
        connected = True; events = queue.Queue()
        def send_line(self, x): pass
        def close(self): pass
    s.telnet = T()
    st.web_on, st.web_bind = True, "127.0.0.1"
    return s, st

a, sta = mk("Buddy")
b, stb = mk("Miserable")
sta.web_port = stb.web_port = port
a.web.tick()
b.web.tick()
check("first one listens on the port", a.web.server is not None and a.web.port == port)
check("the second can't take the same port (no silent sharing)", b.web.server is None)
stb.web_port = port + 1
b.web._next_try = 0
b.web.tick()
check("the second on its own port", b.web.server is not None and b.web.port == port + 1)

def pair(srv, code):
    r = urllib.request.Request(srv.url.rstrip("/") + "/api/pair", data=json.dumps({"code": code}).encode(),
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, {}

c = b.web.pair_code()                       # shown in Miserable's Settings...
check("Settings sees the code waiting", b.web.code_live(c))
code, body = pair(a.web, c)                 # ...typed on Buddy's page
check("a code from one MudPilot pairs on another's page", code == 200 and body.get("key") == vault.get(webremote.SECRET_USER))
check("then it's used up everywhere", not b.web.code_live(c) and pair(b.web, c)[0] == 403)
check("only a hash is kept on disk", not os.path.exists(webremote._pair_file()))

# one page for every character: Buddy's page answers for Miserable (no other port to visit)
key = vault.get(webremote.SECRET_USER)
b.web._snap_at = 0; b.web.tick(); a.web._snap_at = 0; a.web.tick()
def get(srv, path, peer=None, data=None):
    h = {"X-MudPilot-Key": key, "Content-Type": "application/json"}
    if peer:
        h["X-MudPilot-Peer"] = peer
    r = urllib.request.Request(srv.url.rstrip("/") + path, headers=h,
                               data=json.dumps(data).encode() if data is not None else None)
    try:
        with urllib.request.urlopen(r, timeout=15) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, {}
# both are 'data' here (one test folder): give Miserable a sibling folder of its own to be found by
sib = os.path.join(root, "data-Miserable", "control"); os.makedirs(sib)
json.dump({"port": b.web.port, "addr": "127.0.0.1"}, open(os.path.join(sib, "web.json"), "w"))
code, me = get(a.web, "/api/me", peer="data-Miserable")
check(f"Buddy's page shows Miserable ({me.get('name')})", code == 200 and me.get("name") == "Miserable")
check("no peer header: its own character", get(a.web, "/api/me")[1].get("name") == "Buddy")
check("a peer that isn't on: says so", get(a.web, "/api/me", peer="data-Nobody")[0] == 503)
check("no path tricks in the peer name", get(a.web, "/api/me", peer="../x")[0] == 503)
r = urllib.request.Request(a.web.url.rstrip("/") + "/api/me", headers={"X-MudPilot-Peer": "data-Miserable"})
try:
    urllib.request.urlopen(r, timeout=5); nokey = 200
except urllib.error.HTTPError as e:
    nokey = e.code
check("no key: refused before anything is passed on", nokey == 403)
stb.web_control = True
b.web._last_act = 0
import threading
pumping = True
def pump():
    while pumping:
        try:
            b._bg.get(timeout=0.05)()
        except queue.Empty:
            pass
threading.Thread(target=pump, daemon=True).start()
code, res = get(a.web, "/api/do", peer="data-Miserable", data={"a": "combat", "v": "sneak"})
pumping = False
check(f"buttons reach the other character through the one page ({res})", code == 200 and res.get("ok") and stb.sneak_by
      and stb.auto_combat and not sta.sneak_by)

c2 = a.web.pair_code()
wrong = "000000" if c2 != "000000" else "111111"
for _ in range(webremote.CODE_TRIES):
    pair(b.web, wrong)
check("5 wrong tries on any page burn it", not a.web.code_live(c2) and pair(a.web, c2)[0] == 403)
c3 = a.web.pair_code()
raw = open(webremote._pair_file()).read()
check("the code itself isn't written to disk", c3 not in raw)
# the shared file can't be written (a locked folder): the MudPilot that showed it still takes it
real = webremote._pair_file
webremote._pair_file = lambda: os.path.join(root, "no-such-dir", "phone-pair.json")
c4 = b.web.pair_code()
check("can't share it: Settings still shows it", b.web.code_live(c4))
check("…and its own page still takes it", pair(b.web, c4)[0] == 200 and not b.web.code_live(c4))
webremote._pair_file = real
sta.web_on = stb.web_on = False
a.web.tick(); b.web.tick()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
