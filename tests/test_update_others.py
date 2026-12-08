"""Dan, 2026-12-07: "when i update 1 mudpilot it just automatically updates the others... a 20 second countdown pop
up for someone to cancel". updatesync.py: the other characters on this install (update.signal) and the party's
MudPilots (@mpsync update) count down 20 s, then update — only to GitHub's newest release, only if newer."""
import os, sys, time, json, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, updatesync, updater, __version__
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
tmp = tempfile.mkdtemp()
updatesync.UpdateSync.signal_path = staticmethod(lambda: os.path.join(tmp, "update.signal"))
updater.under_launcher = lambda: True
updater.frozen = lambda: True
st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
us = updatesync.UpdateSync(s); s.updatesync = us
logs, sent, offers, started = [], [], [], []
s.log = lambda m, *a, **k: logs.append(m)
s.send = lambda c, from_bot=False: sent.append(c)
s.on_update_offer = lambda p: offers.append(p)
s.remote.start_update = lambda who, quiet=False: started.append((who, quiet))
newer = ".".join(__version__.split(".")[:-1] + [str(int(__version__.split(".")[-1]) + 1)])

check("on by default", st.update_others is True)
# 1. another character on this PC updated: the signal file
with open(us.signal_path(), "w") as f:
    json.dump({"ver": newer, "by": "Miserable", "t": time.time(), "pid": -1}, f)
us._poll_at = 0; us.tick()
check(f"signal from Miserable: 20 s countdown offered ({offers[-1] if offers else None})",
      offers and offers[-1]["ver"] == newer and offers[-1]["who"] == "Miserable" and 18 <= us.pending["until"] - time.time() <= 20)
us.tick()
check("still counting down: nothing started", not started and us.pending)
us.pending["until"] = time.time() - 1; us.tick()
check(f"after 20 s: updates, quietly ({started})", started == [("Miserable", True)] and not us.pending)
us._poll_at = 0; us.tick()
check("the same signal doesn't start it twice", len(started) == 1 and len(offers) == 1)

# 2. Not now
us._done.clear(); offers.clear(); started.clear()
us.offer(newer, "Miserable", "party")
us.cancel()
us.tick()
check("Not now: nothing starts, and it isn't offered again", not started and not us.pending)
us.offer(newer, "Miserable", "party")
check("…even when asked again", not us.pending and len(offers) == 1)

# 3. the party's word comes by @mpsync — only from a party member
us._done.clear(); offers.clear()
s.partysync.members = lambda: ["Miserable", "Buddy"]
s.partysync.command("Stranger", f"update {newer}")
check("a stranger's @mpsync update is ignored", not offers)
s.partysync.command("Miserable", f"update {newer}")
check("a party member's is offered", offers and offers[-1]["how"] == "party")
us.cancel()

# 4. older / same version, from source, or switched off: never
us._done.clear(); offers.clear()
us.offer(__version__, "Miserable", "pc")
check("same version: no offer", not offers)
updater.frozen = lambda: False
us.offer(newer, "Miserable", "pc")
check("running from source: no offer, says why", not offers and "by hand" in logs[-1])
updater.frozen = lambda: True
us._done.clear(); st.update_others = False
us.offer(newer, "Miserable", "pc")
check("switched off: no offer", not offers)
st.update_others = True

# 5. announce: writes the signal and tells the party's MudPilots
s.partysync._peers_now = lambda: ["Revolution"]
sent.clear()
us.announce(newer)
d = json.load(open(us.signal_path()))
check(f"announce: signal written ({d['ver']}, {d['by']})", d["ver"] == newer and d["by"] == "Buddy")
check(f"…and the party told ({sent})", sent == [f"/Revolution @mpsync update {newer}"])
us._poll_at = 0; offers.clear(); us.tick()
check("its own signal doesn't make it offer to itself", not offers)

# 6. a version already installed here by another character: just the restart
import mudpilot.launcher as L
L.app_versions = lambda root=None: [newer]
reqs = []
s.control._p = lambda n: os.path.join(tmp, n)
us._done.clear(); started.clear()
us.offer(newer, "Miserable", "pc"); us.go_now()
check("already installed: restart asked for, no download",
      not started and os.path.exists(os.path.join(tmp, "restart.request")))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
