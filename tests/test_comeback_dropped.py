"""12-19 (Dan, Omni: 'he just left dimebag'): Dimebag (priest, has freedom) was held by thin tendrils and never said
@held — 'I can cure it myself' — so the blind leader walked on and the game took Dimebag out of the party. He asked
@comeback; Miserable came back, logged 'Found Dimebag' and walked off without inviting him. Now: held is always
reported, and a found member a fresh 'par' doesn't list gets invited back before carrying on."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
LOG = []; _ol = s.log; s.log = lambda m, *a, **k: (LOG.append(m), _ol(m, *a, **k))
s.telnet.sock = object(); s._connected_at = time.time() - 60
sent = []
s.telnet.send_line = lambda c: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g, cb, r = s.state, s.comeback, s.remote
room = (17, 1640)
g.candidates = [(17, 1638)]
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
s.bot.x._own_party = True
r._goto_bg = lambda who, key, where: f"walking to {where}"
msg = r.c_comeback("Dimebag", "17 1640")
check(f"@comeback from a member: going ({msg})", cb.fetch and cb.fetch["phase"] == "going")
cb.fetch["no_invite"] = True                       # (a member who thinks he's still with us)
# on the way a 'par' comes back without him: the game dropped him
g.party = {"Tommy": {"t": time.time()}}
g.candidates = [room]; s.bot.walking = False; sent.clear()
cb.fetch["t"] = time.time(); g.party_read_at = time.time() + 0.01
cb.tick(); cb.tick()
check(f"found, not in the party: invites him ({sent})", "invite Dimebag" in sent)
check("…not finished yet", cb.fetch is not None)
g.party = {"Tommy": {"t": time.time()}, "Dimebag": {"t": time.time()}}
cb.tick()
check("…joined: the trip carries on", cb.fetch is None)
# still in the party: no invite, carries on as before
cb.fetch = None; sent.clear(); g.candidates = [(17, 1638)]
r.c_comeback("Dimebag", "17 1640"); cb.fetch["no_invite"] = True
cb.fetch["t"] = time.time(); g.party_read_at = time.time() + 0.01; g.candidates = [room]   # (a 'par' since we set off)
cb.tick(); cb.tick()
check(f"still in the party: no invite ({sent})", "invite Dimebag" not in sent and cb.fetch is None)
# held is reported even by someone with a freedom spell
pc = s.bot.x.care
said = []
pc.x.send = lambda c, *a, **k: said.append(c)
pc._cmd_for = lambda name: "freedom"
pc._reported = set()
pc.report_mine("held", True)
check(f"held with a freedom spell: still says @held ({said})", "@held" in said)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
