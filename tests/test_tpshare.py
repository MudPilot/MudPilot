"""Dan, 12-24: my other characters' personal telepaths (same realm, this PC) in my convo box —
'tp to Dimebag from Basilio: …'. Never bot traffic, never between my own characters, never another realm."""
import os, sys, json, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
root = tempfile.mkdtemp(prefix="mudpilot_tpshare_")
os.environ["MUDPILOT_DATA_DIR"] = os.path.join(root, "data")
from types import SimpleNamespace as NS
from mudpilot import tpshare
from mudpilot.windows import ChatPane
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

PVP = [{"match": "Please enter your selection:", "send": "M"}, {"match": "Please select a realm:", "send": "2"}]
PVE = [{"match": "Please enter your selection:", "send": "M"}, {"match": "Please select a realm:", "send": "1"}]
check("Paradigm PvP and PVE are different realms",
      tpshare.realm_key("paramud.mudinfo.net", 2323, PVP) != tpshare.realm_key("paramud.mudinfo.net", 2323, PVE))
check("a 'b^M' answer is the same realm as 'b'",
      tpshare.realm_key("h", 1, [{"match": "select a realm", "send": "b^M"}]) == tpshare.realm_key("h", 1, [{"match": "select a realm", "send": "b"}]))
omni = tpshare.realm_key("omniversebbs.com", 3237, [])
def sib(folder, name, realm, t=None):
    d = os.path.join(root, folder)
    os.makedirs(os.path.join(d, "control"), exist_ok=True)
    os.makedirs(os.path.join(d, "chat"), exist_ok=True)
    with open(os.path.join(d, "control", "status.json"), "w", encoding="utf-8") as f:
        json.dump({"t": t or time.time(), "name": name, "in_game": True, "realm": realm}, f)
    return os.path.join(d, "chat", time.strftime("%Y-%m-%d") + ".log")
def say(path, line):
    with open(path, "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S") + " " + line + "\n")
os.makedirs(os.path.join(root, "data"), exist_ok=True)
dime = sib("data-omniv2", "Dimebag", omni)
tank = sib("data-Tank", "Tank", omni)
pve = sib("data-PVE", "Buddy", tpshare.realm_key("omniversebbs.com", 3237, PVE))   # another realm
old = sib("data-old", "Stale", omni, t=time.time() - 3600)
say(dime, "[telepath] Basilio: from before we started — not shown")
got = []
cfg = NS(my_name="Miserable", host="omniversebbs.com", port=3237, logon_steps=[], share_telepaths=True)
sess = NS(settings=cfg, chat=NS(_add=lambda ch, who, msg: got.append((ch, who, msg))))
ts = tpshare.TpShare(sess)
t = time.time()
ts.tick(t)
check(f"siblings on this realm: {sorted(ts.names())}", ts.names() == {"dimebag", "tank"})
check("nothing old copied in", not got)
say(dime, "[telepath] Basilio: hey dime, want to group?")
say(dime, "[telepath] You → Basilio: sure, at the gates")
say(dime, "[telepath] Basilio: @health")
say(dime, "[telepath] Tank: between my own characters")
say(dime, "[gossip] Basilio: gossip is shown anyway")
say(tank, "[telepath] Zed (to you): {ok}")
say(pve, "[telepath] Someone: another realm")
ts.tick(t + 4)
check(f"two real telepaths copied ({got})", [g[1] for g in got] == ["Basilio → Dimebag", "Dimebag → Basilio"])
check("…as 'tp-other'", all(g[0] == "tp-other" for g in got))
check("shown as 'tp to Dimebag from Basilio: …'",
      ChatPane.megamud_line("tp-other", "Basilio → Dimebag", "hi") == "tp to Dimebag from Basilio: hi")
got.clear()
with open(dime, "a", encoding="utf-8", newline="") as f:
    f.write(time.strftime("%H:%M:%S") + " [telepath] Basil")       # half a line…
ts.tick(t + 8)
check("half a line waits", not got)
with open(dime, "a", encoding="utf-8", newline="") as f:
    f.write("io: rest of it\n")
ts.tick(t + 12)
check(f"…then reads whole ({got})", got and got[-1][2] == "rest of it")
got.clear()
cfg.share_telepaths = False
say(dime, "[telepath] Basilio: off now")
ts.tick(t + 16)
check("box off: nothing", not got)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
