"""Phone page extras (Dan, 2026-12-08): 'update available' badge, Update all, Stop after this lap (not in a lair room),
Relog (not mid-fight; carries on like a dropped line), where the time went, and the last 24 h of alerts (kept across a
restart)."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, updater, webremote, webpage, notify, __version__
from mudpilot.session import Session

ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

config.DATA_DIR = os.path.join(tempfile.mkdtemp(), "data")
os.makedirs(config.DATA_DIR)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
logs = []
s.log = lambda m, *a, **k: logs.append(m)
w, b = s.web, s.bot
w.control_why = lambda: ""
def act(a, v=""):
    w._last_act = 0
    return w.act(a, v)

# ---- update badge
check("no badge before GitHub was asked", w.snapshot()["newer"] == "" and webremote._newest() == __version__)
updater.LATEST.update(ver="99.0.0", t=time.time())
check("newer release seen → badge", w.snapshot()["newer"] == "99.0.0" and webremote._newest() == "99.0.0")
updater.LATEST.update(ver=__version__)
check("same version → no badge", w.snapshot()["newer"] == "")
asked = []
updater.check = lambda *a, **k: asked.append(1)
updater.LATEST["t"] = 0
w.server = object()                                   # (as if the page were on)
w._ver_at = 0
w._check_version()
time.sleep(0.3)
check("page asks GitHub when nothing has lately", asked)
asked.clear(); updater.LATEST["t"] = time.time()
w._check_version(); time.sleep(0.2)
check("…not again within the hour", not asked)
st.update_check = False; updater.LATEST["t"] = 0
w._check_version(); time.sleep(0.2)
check("…nor with 'Check for a new MudPilot' off", not asked)
w.server = None
check("page: Update all + per-card badge", 'id="bupdall"' in webpage.HTML and '"update"' in webpage.JS and "older(" in webpage.JS)

# ---- stop after this lap
check("not looping: refused", act("lapstop")["ok"] is False)
b.walking, b.loop = True, True
r = act("lapstop")
check(f"looping: armed ({r['msg']})", r["ok"] and b.stop_after_lap == "lap" and w.snapshot()["lap_stop"])
r = act("lapstop")
check("pressed again: off", r["ok"] and not b.stop_after_lap)
act("lapstop")
b.stop_after_lap = "clear"                            # (the lap's end sets this)
lair = next(k for k, rm in s.world.rooms.items() if getattr(rm, "lair", None)) if hasattr(s.world, "rooms") else None
plain = next(k for k, rm in s.world.rooms.items() if not getattr(rm, "lair", None)) if hasattr(s.world, "rooms") else None
if lair and plain:
    s.state.set_room(lair); s.state.pending.clear(); s.state.in_combat = False
    check("lap done in a lair room: keeps walking", not b._lap_stop_here() and b.walking)
    s.state.set_room(plain)
    s.state.in_combat = True
    check("…nor mid-fight", not b._lap_stop_here())
    s.state.in_combat = False
    from mudpilot.megamud_files import MPath
    b.path = MPath("Test loop", "", "", "")
    check("first plain room: stops", b._lap_stop_here() and not b.walking and not b.stop_after_lap)
    check("…and Rego carries on", getattr(b, "resume", None) is not None)
else:
    check("world has rooms with and without lairs", False)
b.stop_after_lap = "lap"
b.stop("Stopped by you")
check("your Stop clears it", not b.stop_after_lap)
src = open(os.path.join(here, "mudpilot", "automation.py"), encoding="utf-8").read()
check("lap end switches it to 'clear'", 'self.stop_after_lap = "clear"' in src)

# ---- relog
class T:
    connected = True
    closed = 0
    def send_line(self, x): pass
    def close(self): T.closed += 1
s.telnet = T()
s._last_addr = ("127.0.0.1", 23)
st.auto_reconnect = True
s.state.in_combat = True
check("relog mid-fight: refused", act("relog")["ok"] is False and not T.closed)
s.state.in_combat = False
st.auto_reconnect = False
check("relog with Auto-reconnect off: refused", act("relog")["ok"] is False and not T.closed)
st.auto_reconnect = True
r = act("relog")
check(f"relog: closes the line ({r['msg']})", r["ok"] and T.closed == 1)
check("…and stays wanting to be connected, back in ~8 s", s._want_connected and
      7 <= (s._closed_at + s._retry_delay()) - time.time() <= 9)
check("…no 'line dropped' alert (not a drop)", s._drop_started)

# ---- where the time went
b.acct = {"fighting": 200, "resting": 100, "moving": 60}
a = w.snapshot()["acct"]
check(f"live breakdown ({a})", a["label"] == "Last 6 min" and a["parts"][0] == ["fighting", 56])
b.acct = {}
b.acct_summary = "fighting 41%, resting 27%, moving 18%, waiting on party 14% · room→next step median 1.2s"
a = w.snapshot()["acct"]
check(f"last logged 10 min ({a})", a["label"] == "Last 10 min" and a["parts"][-1] == ["waiting on party", 14])

# ---- alerts
s.notify.send("hangup", "Hung up: Sombar attacked")
s.notify.send("test", "Test alert")
s.notify.send("death", "Died to a dragon")
al = w.snapshot()["alerts"]
check(f"alerts newest first, no test alerts ({len(al)})", [x[1] for x in al] == ["death", "hangup"])
s.notify.send("death", "Died to a dragon")
check("same alert twice in a row: once", len(w.snapshot()["alerts"]) == 2)
check("kept on disk across a restart", [x[1] for x in notify.Notifier._load_history()] == ["hangup", "death"])
s.notify.history[0][0] = time.time() - 30 * 3600
check("older than 24 h: not shown", [x[1] for x in w.snapshot()["alerts"]] == ["death"])


# ---- Hunt button (Dan 12-25: "hit a hunt button and see the hunt list or modify it")
check("the page has a Hunt button", 'id="bhunt"' in webpage.HTML)
mon = s.world.monster_names.get("lady of the dark") or next(iter(s.world.monsters.values()))
s.bosses.track(mon)
bl = w.boss_list()
check(f"the hunt list has the tracked boss ({[x['n'] for x in bl][:3]})", any(x["num"] == mon["num"] for x in bl))
r = act("hunt", str(mon["num"]))
check(f"tap: Hunt on ({r})", r["ok"] and s.bosses.data[str(mon["num"])].get("hunt"))
r = act("hunt", str(mon["num"]))
check(f"tap again: off ({r})", r["ok"] and not s.bosses.data[str(mon["num"])].get("hunt"))
check("a search lists monsters to add", any(x["n"].lower().startswith("lady of the dark") for x in w.boss_list("lady of")))
check("unknown monster refused", not act("hunt", "abc")["ok"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
