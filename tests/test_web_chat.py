"""Phone page chat box (Dan, 2026-12-07: "a chat box popup too"): /api/chat gives the Chat tab's lines (newer than
`since`, party bot chatter left out); the 'chat' action says it on a channel, only with phone control on."""
import json, os, queue, sys, tempfile, threading, time, urllib.request, urllib.error
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, webremote, webpage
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

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.log_chat = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
class T:
    connected = True
    events = queue.Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
s.log = lambda m, *a, **k: None
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
stop_pump = False
def pump():
    while not stop_pump:
        try:
            s._bg.get(timeout=0.05)()
        except queue.Empty:
            pass
threading.Thread(target=pump, daemon=True).start()

st.web_on, st.web_bind = True, "127.0.0.1"
st.web_port = int(os.environ.get("PORT", 8790)) + 9
s.web.tick()
base = s.web.url.rstrip("/")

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

key = req("/api/pair", data={"code": s.web.pair_code()})[1].get("key")
check("paired", bool(key))
check("no key: chat refused", req("/api/chat")[0] == 403)

s.chat.feed("Phrixas gossips: hello all")
s.chat.feed("Revolution telepaths: @ok")
s.chat.feed("Location: 1, 2")
code, r = req("/api/chat?since=0", key=key)
msgs = [x[3] for x in r.get("lines", [])]
check("chat readable while watch-only", code == 200 and "hello all" in msgs)
check("party bot chatter and 'pro' lines left out", "@ok" not in msgs and not any("map 1" in m for m in msgs))
t0 = r["lines"][-1][0]
time.sleep(0.01)
s.chat.feed("Buddy telepaths: you there?")
r = req("/api/chat?since=%s" % t0, key=key)[1]
check("since: only the new line", [x[3] for x in r["lines"]] == ["you there?"] and r["lines"][0][1] == "telepath")
check("bad since is 0", req("/api/chat?since=abc", key=key)[0] == 200)

def do(v):
    s.web._last_act = 0
    return req("/api/do", key=key, data={"a": "chat", "v": json.dumps(v)})[1]
r = do({"ch": "Gossip", "msg": "hi"})
check("sending needs phone control", not r.get("ok") and not sent)
st.web_control = True
r = do({"ch": "Gossip", "msg": "hi there; drop all"})
check("gossip sent as one line (no ; split)", r.get("ok") and sent[-1] == "gos hi there; drop all")
r = do({"ch": "Telepath", "to": "Buddy", "msg": "yes"})
check("telepath", r.get("ok") and sent[-1] == "/Buddy yes")
r = do({"ch": "Telepath", "to": "Bud dy;x", "msg": "yes"})
check("telepath to a junk name: refused", not r.get("ok") and sent[-1] == "/Buddy yes")
r = do({"ch": "Say", "msg": "a\x1b[2Jb"})
check("say, control chars stripped", r.get("ok") and sent[-1] == "say a[2Jb")
r = do({"ch": "Wiz", "msg": "x"})
check("unknown channel refused", not r.get("ok"))
r = do({"ch": "Gossip", "msg": "   "})
check("empty refused", not r.get("ok"))
# the laptop/desktop layout's map: the rooms around you, like the PC's map
g = s.state
g.candidates = []
code, m = req("/api/map", key=key)
check("map: location unknown says so", code == 200 and m.get("error") == "location unknown")
g.candidates = [(1, 1)]
code, m = req("/api/map", key=key)
me_row = [r for r in m.get("rooms", []) if r[:2] == [1, 1]]
check(f"map: rooms around you, you in the middle ({len(m.get('rooms', []))} rooms)", code == 200 and m["me"] == [1, 1]
      and me_row and me_row[0][2:4] == [0, 0] and len(m["rooms"]) > 20 and m["edges"])
check("map: no key, no map", req("/api/map")[0] == 403)
check("page has the desk layout's map", 'id="map"' in webpage.HTML and "/api/map" in webpage.JS)
check("page has the chat box and button", 'id="chatbox"' in webpage.HTML and 'id="bchat"' in webpage.HTML
      and "/api/chat?since=" in webpage.JS)

stop_pump = True
st.web_on = False
s.web.tick()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
