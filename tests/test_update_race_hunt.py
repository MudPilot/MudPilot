"""12-13, live on one PC with three characters:
1) all three fetched the new release at once; two failed 'Access is denied' on the zip the first one's launcher was
   unpacking and stayed on the old version — a version another character already installed isn't downloaded again,
   and a download that hits 'Access is denied' waits for the other character's install;
2) a restart asked to hunt a boss with a party to regroup never started the hunt: the regroup is only cleared by
   walk(), and nothing was walking."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import updater
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

info = {"version": "9.9.9", "asset": "https://github.com/MudPilot/MudPilot/releases/download/v9.9.9/MudPilot-9.9.9.zip"}
calls = []
real_dl, real_inst = updater.download, updater.installed
updater.installed = lambda v: v == "9.9.9"
updater.download = lambda i, p=None: calls.append(i) or "x.zip"
check("already installed by another character: no download", updater.download_or_installed(info) is None and not calls)
state = {"n": 0}
def inst(v):
    state["n"] += 1
    return state["n"] > 2               # appears while we wait
updater.installed = inst
def denied(i, p=None):
    raise PermissionError(13, "Access is denied")
updater.download = denied
check("'Access is denied' while another installs it: waits, then uses theirs",
      updater.download_or_installed(info, wait=20) is None)
updater.installed = lambda v: False
try:
    updater.download_or_installed(info, wait=0.1); raised = False
except PermissionError:
    raised = True
check("nobody installs it: the error still shows", raised)
updater.download, updater.installed = real_dl, real_inst

from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Leader"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
class T:
    connected = True
    def send_line(self, x): pass
    def close(self): pass
s.telnet = T(); s._entered = True
g, b = s.state, s.bot
g.candidates = [(1, 224)]
now = time.time()
s._regroup = {"names": ["Alpha", "Beta"], "t": now, "asked": 0, "until": now + 300}
s._hunt_resume = {"num": next(iter(s.world.monsters)), "back": None, "t": now - 30}
g.party = {"Alpha": {}, "Beta": {}}            # both back in the party
b.walking = False
started = []
import mudpilot.bgplan as bgplan
bgplan.plan = lambda *a, **k: started.append(a)
s.bosshunt.tick()
check(f"party back, nothing walking: regroup cleared and the hunt starts ({len(started)})",
      s._regroup is None and started and s._hunt_resume is None)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
