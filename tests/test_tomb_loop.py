"""Dan 12-13: the stock 'Tomb Loop' (Silvermere graveyard's tomb vaults, barrow wights) was 'not matched to MME's map' —
eight 'pull lever' steps, each done where you stand, were bridged as moves and used up the 6 bridges, so MudPilot
couldn't walk to the loop or get back onto it. Now a command step whose next step starts in the same room is a stay
step; and the hidden alcove each lever opens a few rooms on is retried (back to the lever) without hurrying."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot.worlddb import WorldDB
from mudpilot import megamud_files as M
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
LOOP = '[Tomb Loop][]\n[TOMB:Graveyard:Tomb Vault]\n12910055:12910055:146:-1:0:::\n12910055:0001:s\n89500011:0001:e\n89500044:0001:s\n89500011:0001:e\n89500041:0001:n\n89500005:0001:n\n89500014:0001:e\n89500044:0001:s\n89500011:0001:e\n89500050:0001:e\nBFE00042:0001:n\n7B800048:0001:w\n7B800011:0001:n\n7B800014:0001:e\n7B800040:0001:pull lever\n7B800040:0001:w\n7B800014:0001:s\n7B800011:0001:e\n7B800048:0001:s\nBFE00042:0001:w\n89500050:0001:w\n89500011:0001:n\n89500044:0001:w\n89500014:0001:s\n89500005:0001:s\n89500041:0001:w\n89500011:0001:n\n89500044:0001:w\n89500011:0001:n\n12910055:0001:n\n89500044:0001:w\n89500011:0001:n\n89500044:0001:n\nDA200000:0001:pull lever\nDA200000:0001:s[search s]\n89500044:0001:s\n89500011:0001:e\n89500044:0001:s\n12910055:0001:w\n89500014:0001:s\n89500041:0001:w\n89500014:0001:s\n89500011:0001:e\n89500050:0001:e\n89500044:0001:s\n89500041:0001:w\n89500014:0001:s\n89500005:0001:s\nBFE00021:0001:e\n7B800081:0001:n\n7B800014:0001:e\n7B800044:0001:s\n7B800001:0001:pull lever\n7B800001:0001:n\n7B800044:0001:w\n7B800014:0001:s\n7B800081:0001:w\nBFE00021:0001:n\n89500005:0001:n\n89500014:0001:e\n89500041:0001:n\n89500044:0001:w\n89500050:0001:w\n89500011:0001:n\n89500014:0001:w\nDA200000:0001:pull lever\nDA200000:0001:e[search e]\n89500014:0001:e\n89500041:0001:n\n89500014:0001:e\n12910055:0001:e\n89500041:0001:n\n89500014:0001:e\n89500041:0001:n\n89500044:0001:w\n89500050:0001:w\n89500011:0001:n\n89500014:0001:e\n89500041:0001:n\n89500005:0001:n\nBFE00084:0001:w\n7B800024:0001:s\n7B800041:0001:w\n7B800011:0001:n\n7B800004:0001:pull lever\n7B800004:0001:s\n7B800011:0001:e\n7B800041:0001:n\n7B800024:0001:e\nBFE00084:0001:s\n89500005:0001:s\n89500041:0001:w\n89500014:0001:s\n89500011:0001:e\n89500050:0001:e\n89500044:0001:s\n89500041:0001:w\n89500014:0001:s\n89500041:0001:w\n12910055:0001:s\n89500011:0001:e\n89500044:0001:s\n89500011:0001:s\nDA200000:0001:pull lever\nDA200000:0001:n[search n]\n89500011:0001:n\n89500044:0001:w\n89500011:0001:n\n12910055:0001:n\n89500044:0001:w\n89500011:0001:n\n89500044:0001:w\n89500014:0001:s\n89500005:0001:s\n89500041:0001:w\n89500011:0001:n\n89500044:0001:w\n89500050:0001:w\nBFE00018:0001:s\n7B800012:0001:e\n7B800044:0001:s\n7B800041:0001:w\n7B800010:0001:pull lever\n7B800010:0001:e\n7B800041:0001:n\n7B800044:0001:w\n7B800012:0001:n\nBFE00018:0001:e\n89500050:0001:e\n89500044:0001:s\n89500011:0001:e\n89500041:0001:n\n89500005:0001:n\n89500014:0001:e\n89500044:0001:s\n89500011:0001:e\n89500044:0001:s\n12910055:0001:e\n89500041:0001:n\n89500014:0001:e\n89500041:0001:e\nDA200000:0001:pull lever\nDA200000:0001:w[search w]\n89500041:0001:w\n89500014:0001:s\n89500041:0001:w\n'
f = os.path.join(tempfile.mkdtemp(), "Tombopen.mp")
open(f, "w", encoding="latin-1", newline="").write(LOOP)
for db in ("Stock", "Paradigm"):
    w = WorldDB(os.path.join(here, "mudpilot", "bundled", db + ".db"))
    mp = M.read_mp(f)
    check(f"{db}: the Tomb Loop matches MME ({mp.resolve_note if M.resolve_path(w, mp) else mp.resolve_note})",
          mp.resolved and mp.steps[0].room == (6, 861))
    stays = [s for s in mp.steps if not s.move]
    check(f"{db}: the 8 lever pulls are done where you stand ({len(stays)})",
          len(stays) == 8 and all(s.pre == ["pull lever"] and s.room == s.dest for s in stays))
    check(f"{db}: the loop start is reachable from the graveyard", w.route((1, 827), (6, 861)))
    check(f"{db}: 4 lever-and-alcove gates, retried not hurried ({mp.rush})",
          len(mp.rush) == 4 and all(not r["hurry"] for r in mp.rush) and mp.rush[1]["room"] == (6, 878))

# after a restart (the match cache): still stay steps, the gates rebuilt, no 'pull lever' exit learned
import types
from mudpilot.session import Session
learned = []
fake = types.SimpleNamespace(_match_cache={}, _sig=Session._sig, world=w,
                             _learn_step=lambda stp: learned.append(stp.move) if stp.move and stp.dest == stp.room else None)
Session._remember_match(fake, mp)
mp2 = M.read_mp(f); mp2.filename = f
mp.filename = f
Session._remember_match(fake, mp)
Session._apply_cached(fake, mp2)
check("restart: the lever pulls are still done where you stand",
      [(s.room, s.dest, s.move, s.pre) for s in mp2.steps] == [(s.room, s.dest, s.move, s.pre) for s in mp.steps])
check(f"restart: the 4 lever gates come back ({len(mp2.rush)})", len(mp2.rush) == 4)
check("restart: no fake 'pull lever' exit learned", not learned)

# the walker: no way into the alcove → back to the lever; and no hurrying on the way
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s._no_log_file = True
b = s.bot
logs = []
b.log = lambda m, *a, **k: logs.append(m)
mp = M.read_mp(f); M.resolve_path(s.world, mp)
b.path, b.walking = mp, True
g = mp.rush[1]
b.idx = g["first"] + 3
check("between the lever and its alcove: not hurrying (fights as usual)", b._rushing() is None)
b.idx = g["gate"]; s.state.candidates = [g["room"]]
check("'no exit' at the alcove: goes back to pull the lever again", b._rush_retry() and b.idx == g["begin"])
check(f"…and says so ({logs[-1:]})", logs and "pull the lever again" in logs[-1])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
