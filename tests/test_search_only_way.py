"""Report 12-22 (a half-ogre warrior, boss hunt for the necromancer): 20 searches west at 9/1030 found nothing,
route_around said "…the west exit is the only way — staying with it" and then the Go to stopped straight away. Rego
walked through fine. When the hidden exit is the only way, search another round of 20 before stopping."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Hog"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
sent, stops = [], []
b.send = lambda c, *a, **k: sent.append(c)
b.stop = lambda why="", *a, **k: stops.append(why)
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


R = (9, 1030)
pre = ["search w"]
M = b.SEARCH_MAX                               # (12-23: 40, was 20)
TOTAL = M * b.SEARCH_ONLY_WAY
NONE = "You notice nothing different to the west."


def only_way(here_, d_, why):
    sent.append("ROUND")
    b._only_way_hit = (here_, d_)               # what route_around sets on "…the only way — staying with it"
    return False


def run_to_round():
    b._search_gate(pre, "W", R)
    for _ in range(2):
        b._search_line(NONE); b._search_gate(pre, "W", R)
    b._search_line(NONE); b._search_gate(pre, "W", R)      # the check look
    g.view_seq += 1
    b._search_gate(pre, "W", R)
    for _ in range(M - 3):
        b._search_line(NONE); b._search_gate(pre, "W", R)


check(f"a half-ogre gets 40 tries before going round (Dan 12-23: '10-15 searches sometimes') ({M})", M >= 40)
g.candidates = [R]
b.route_around = only_way
b._search_wait = None
run_to_round()
check(f"{M} searches, then asks for a way round ({sent.count('search w')})",
      "ROUND" in sent and sent[:sent.index("ROUND")].count("search w") == M)
check(f"only way → not stopped, searching on ({stops}, last {sent[-1:]})", not stops and b._search_wait
      and b._search_wait.get("again"))
sent.clear()
b._search_line(NONE); b._search_gate(pre, "W", R)
check(f"…keeps sending searches ({sent})", sent == ["search w"])
b._search_line("You found an exit to the west!")
check("found on the second round → move", not b._search_gate(pre, "W", R) and not stops)
# never found: stops after the second round
sent.clear(); stops.clear(); b._search_wait = None
run_to_round()
b._search_line(NONE); b._search_gate(pre, "W", R)
for _ in range(TOTAL - M - 1):
    b._search_line(NONE); b._search_gate(pre, "W", R)
check(f"only way: up to {TOTAL} found nothing → stops ({sent.count('search w')} searches, {stops})",
      sent.count("search w") == TOTAL and len(stops) == 1 and f"{TOTAL} times" in stops[0])
# a real way round: no second round
sent.clear(); stops.clear(); b._search_wait = None
b.route_around = lambda *a: (sent.append("ROUND") or True)
run_to_round()
check("a way round → goes round, no extra searching", sent[-1] == "ROUND" and not stops and b._search_wait is None)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
