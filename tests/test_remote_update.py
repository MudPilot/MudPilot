"""0.8.227.37 @update (Dan, 2026-12-05): a friend on your Remote tab updates you to the newest release — "those in party
don't need it, save it for best of mud buds that have @'s only". Only GitHub's newest official release, only if newer;
the restart is the control folder's own safe-moment restart."""
import os, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, updater
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Grimor"
st.remote_players = {"Buddy": ["update"], "Pal": ["hangup"], "Peeker": ["query", "location", "move", "settings"]}
s = Session(st); s._no_log_file = True
sent, logs = [], []
s.send = lambda c, *a, **k: sent.append(c)
s.log = lambda m, *a, **k: logs.append(m)
s.state.party = {"Grimor": {}, "Member": {}, "Peeker": {}}
s.control.dir = tempfile.mkdtemp()
req = s.control._p("restart.request")
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def tell(who, msg="@update", how="telepaths: "):
    sent.clear(); s.remote._recent.clear()
    s.remote.feed_line(f"{who} {how}{msg}")


updater.under_launcher = lambda: True
updater.frozen = lambda: True
calls = []
updater.check = lambda timeout=10: calls.append("check") or {"version": "9.9.9", "asset": "https://x", "url": "", "notes": ""}
updater.download = lambda info, progress=None: calls.append("download") or "C:/x/MudPilot-9.9.9.zip"


def settle():
    for _ in range(50):
        u = getattr(s.remote, "_upd", None)
        if not u or u.get("state") not in ("checking", "downloading"):
            break
        time.sleep(0.05)
    s.remote._update_tick()


# who may
tell("Member"); check("party member: refused", not calls and not getattr(s.remote, "_upd", None))
tell("Peeker"); check("on the Remote tab without Update/Hangup: refused", not calls)
tell("Stranger"); check("stranger: refused", not calls)
tell("Buddy", how="says \""[:-1] + ' "', msg='@update"')
check("by say: not done", not calls)
tell("Buddy"); settle()
check(f"Update tick: checked + downloaded ({calls})", calls == ["check", "download"])
check(f"…told the sender ({sent})", any("downloaded - restarting" in x and x.startswith("/Buddy ") for x in sent))
check("…asked the control folder for its safe restart", os.path.exists(req))
check("…logged who asked", any("asked for by Buddy" in m for m in logs))
tell("Buddy"); check(f"twice: already updating ({sent})", any("already updating" in x for x in sent))
os.remove(req); s.remote._upd = None; calls.clear()

# Hangup tick counts; already newest
updater.check = lambda timeout=10: calls.append("check") or None
tell("Pal"); settle()
check(f"Hangup tick may; already newest: says so ({sent})", any("already on the newest" in x for x in sent)
      and calls == ["check"] and not os.path.exists(req))

# source install / not under the launcher
calls.clear(); updater.frozen = lambda: False
tell("Buddy"); check(f"source install: says so, nothing fetched ({sent})", not calls and any("source" in x for x in sent))
updater.under_launcher = lambda: False
tell("Buddy"); check("no launcher: says so", any("launcher" in x for x in sent) and not calls)

# failure
updater.under_launcher = lambda: True; updater.frozen = lambda: True
def boom(timeout=10): raise OSError("offline")
updater.check = boom
tell("Buddy"); settle()
check(f"network trouble: tells the sender ({sent})", any("update failed" in x for x in sent) and s.remote._upd is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
