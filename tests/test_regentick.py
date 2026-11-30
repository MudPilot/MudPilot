"""Sitting down on the server's mana tick (0.8.228, PVE traces 2026-11-28/29: the mana tick is server-wide, every
30.0 s; rests sat down ~10 s before it for nothing and ~35 ticks an hour landed walking, +160 instead of +235).
(1) RegenClock learns the beat from mana jumps in any state and keeps it across rests (and in a file).
(2) A mana rest walks on till the tick is ~2 s off; just over the rest line, a one-tick meditate (solo).
(3) The spell tuner keeps a slower-but-cheaper spell when resting is a big share of the time.
Optional: python tests\\test_regentick.py <trace.ndjson> also replays a real trace through the clock."""
import json, os, random, re, sys, tempfile, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.regenclock import RegenClock
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

MAX = 607
def synth(rc, t0, secs, phase=7.0, seed=1):
    """Walk/meditate in 3-minute spells: ticks every 30 s on the beat (+160 walking, +235 meditating, a +37 half tick
    meditating), spending mana on 'casts' in between; prompts come every ~1.3 s with up to 0.4 s of lag."""
    rnd = random.Random(seed)
    ma, t, nxt = 300, t0, t0 + phase
    while t < t0 + secs:
        resting = int((t - t0) // 180) % 2 == 1
        t += rnd.uniform(1.0, 1.6)
        if t >= nxt:
            ma = min(MAX, ma + (235 if resting else 160))
            rc.feed(resting, 900, 1000, ma, MAX, now=nxt + rnd.uniform(0, 0.4))
            nxt += 30.0
            if resting:
                ma = min(MAX, ma + 37)
                rc.feed(True, 900, 1000, ma, MAX, now=nxt - 15 + rnd.uniform(0, 0.4))
            continue
        if not resting and rnd.random() < 0.3:
            ma = max(0, ma - rnd.choice((16, 75)))
        rc.feed(resting, 900, 1000, ma, MAX, now=t)
    return phase

# (1) the clock
rc = RegenClock()
t0 = 1_800_000_000.0
synth(rc, t0, 1800)
end = t0 + 1800
check(f"beat learned from walking + meditating ticks: {rc.srv_period:.2f} s", rc.srv_period and abs(rc.srv_period - 30) < 0.1)
n = rc.srv_next_in(end)
want = (t0 + 7.0 - end) % 30
check(f"next tick predicted within 1 s ({n:.2f} vs {want:.2f})", n is not None and abs(((n - want + 15) % 30) - 15) < 1.0)
rc.feed(False, 900, 1000, 300, MAX, now=end + 1)     # stand up, walk a while
rc.feed(True, 900, 1000, 300, MAX, now=end + 2)      # sit back down: a new rest resets the in-rest clock …
n2 = rc.srv_next_in(end + 3)
check("... but not the server beat", n2 is not None and abs(((n2 - (want - 3) + 15) % 30) - 15) < 1.0)
check("meditated tick ~235, walking ~160", abs(rc.srv_tick_gain("rest") - 235) < 5 and abs(rc.srv_tick_gain("walk") - 160) < 5)
check(f"mana a second known ({rc.mana_per_sec():.1f})", 5 < rc.mana_per_sec() < 8.5)
check("a beat not seen for over an hour isn't trusted", rc.srv_next_in(end + 4000) is None)
d = tempfile.mkdtemp()
p = os.path.join(d, "regen_clock.json")
rc.path = p; rc._saved_at = 0; rc.save(time.time() - 10)
rc2 = RegenClock(p)
check("the beat survives a restart (saved next to round_clock.json)", rc2.srv_period and abs(rc2.srv_period - rc.srv_period) < 0.01)
rc3 = RegenClock()
for i in range(8):
    rc3.feed(False, 900, 1000, 100 + i, MAX, now=t0 + i * 5)    # small dribbles only
check("no beat from small mana rises", rc3.srv_next_in(t0 + 60) is None)

# (2) the rest logic
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.rest_below_hp, st.rest_until_hp, st.rest_below_ma, st.rest_until_ma = 50, 70, 60, 70
st.use_meditate, st.meditate_cmd, st.auto_regen_gear, st.rest_smart_full = True, "medi", False, False
st.multi_spell = ""
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
b, g = s.bot, s.state
sent = []
s.send = lambda c, *a, **k: sent.append(c)
b.send = lambda c, *a, **k: sent.append(c)
b.x.send = lambda c, *a, **k: sent.append(c)
b.cheapest_attack_cost = lambda: 16
g.max_hp, g.max_ma, g.hp = 1000, MAX, 950
g.party = {}
g.in_combat = False
b.walking = True
b._fled = False
b.in_deadly = lambda: False
b._rest_elsewhere = lambda mobs: False
clk = RegenClock()
clk.srv_period, clk.srv_gain = 30.0, {"rest": [235] * 5, "walk": [160] * 5}
b.regen = clk

def beat(next_in):
    now = time.time()
    clk.srv_last = now - (30 - next_in)
    clk.srv_anchor = now + next_in

def reset(ma, resting=False):
    sent.clear()
    g.ma, g.resting, g.meditating = ma, resting, resting
    b._cool.clear()
    b._tick_rest, b._rest_begun, b._swap, b._idle_rest = None, False, None, False

reset(330); beat(12)                           # 54% mana
check("walk-on-to-the-tick is off by default (traces: a fight usually catches the tick): sits now",
      not st.rest_on_tick_walk and b.should_rest([], False) and "medi" in sent)
st.rest_on_tick = True             # (off by default until Dan decides)
st.rest_on_tick_walk = True
reset(330); beat(12)
check("54% mana, tick 12 s off, box on: walks on", not b.should_rest([], False) and "medi" not in sent and "walking on" in b.status)
reset(330); beat(1.6)
check("tick 1.6 s off: sits down to meditate", b.should_rest([], False) and "medi" in sent)
reset(330); beat(0.3)
check("tick 0.3 s off (too late to catch): walks on, sits for the next", not b.should_rest([], False) and "medi" not in sent)
reset(100); beat(12)
check("16% mana (under the fight floor): sits now", b.should_rest([], False) and "medi" in sent)
reset(330); beat(12); g.hp = 400
check("HP low too: rests now as before", b.should_rest([], False) and sent)
g.hp = 950
reset(330); clk.srv_last = 0
check("no beat known: rests now as before", b.should_rest([], False) and "medi" in sent)
reset(330); beat(12); st.rest_on_tick = False
check("main box off: rests now as before", b.should_rest([], False) and "medi" in sent)
st.rest_on_tick = True
reset(330); beat(12); b.walking = False
check("standing still (not walking a path): rests now", b.should_rest([], False) and "medi" in sent)
b.walking = True

# (b) one tick, just over the line (on by default)
st.rest_on_tick_walk = False
reset(400); beat(1.5)                          # 66%
check("66% mana, tick 1.5 s off, solo: meditates for one tick", b.should_rest([], False) and "medi" in sent and b._tick_rest)
g.resting = g.meditating = True; g.ma = 430   # 71%: over 'rest until', the tick hasn't landed yet
check("over 'rest until' before the tick: stays down for it", b.should_rest([], False))
clk.srv_last = time.time() + 0.01; g.ma = 607
check("the tick's in: up and on", not b.should_rest([], False) and not b._tick_rest)
reset(400); beat(8)
check("tick 8 s off: no one-tick meditate", not b.should_rest([], False) and "medi" not in sent)
reset(460); beat(1.5)                          # 76%
check("76% mana (over rest line + 10%): no one-tick meditate", not b.should_rest([], False) and "medi" not in sent)
reset(400); beat(1.5); g.party = {"buddy": {}}
check("in a party: no one-tick meditate (it'd @wait the party)", not b.should_rest([], False) and "medi" not in sent)
g.party = {}
reset(400); beat(1.5); b.in_deadly = lambda: True
check("deadly room: no one-tick meditate", not b.should_rest([], False) and "medi" not in sent)
b.in_deadly = lambda: False
reset(400); beat(1.5)
check("monsters here: no one-tick meditate", not b.should_rest(["crab"], False) and "medi" not in sent)

# (3) the spell tuner
tune = s.spelltune
st.spell_efficiency = True
me = tune.me()
def trial(secs, mana, share):
    tune.mons.clear()
    b.rest_share = share
    tune.record("scorpion crab", 1, 1.0, 1)          # makes the record
    m = tune.mons["scorpion crab"]
    m.update({"lv": {me: 1}, "trial": {"caster": me, "from": 0}, "base": (4.4, 45.7), "top": (4.4, 45.7),
              "recs": [], "n": {me: 5}})
    for _ in range(6):
        tune.record("scorpion crab", secs, 1.0, mana)
    return m["lv"].get(me, 0)
clk.srv_gain = {"rest": [235] * 10, "walk": [160] * 4}
check("resting 5%: magm-like spell 5.5 s / 33 mana vs comet 4.4 s / 45.7: back to comet", trial(5.5, 33, 0.05) == 0)
check("resting 29%: the cheaper spell is kept", trial(5.5, 33, 0.29) == 1)
check("resting 29% but 8 s kills (way slower): back to comet", trial(8.0, 33, 0.29) == 0)
check("resting 29%, no cheaper: back to comet", trial(5.5, 44, 0.29) == 0)

# optional: a real trace
if len(sys.argv) > 1:
    AN = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\r")
    PR = re.compile(r"\[HP=(\d+)/MA=(\d+)\]:(?: \((Meditating|Resting)\))?")
    rc, last, pred, errs, mx = RegenClock(), None, None, [], 0
    for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
        j = json.loads(line)
        if j.get("k") != "rx" or not isinstance(j.get("d"), str):
            continue
        for m in PR.finditer(AN.sub("", j["d"])):
            ma = int(m.group(2)); mx = max(mx, ma)
            if last is not None and ma - last >= 90 and pred is not None:
                errs.append(abs(((pred - j["t"] + 15) % 30) - 15))
            last = ma
            rc.feed(bool(m.group(3)), int(m.group(1)), 10000, ma, max(mx, 1), now=j["t"])
            nx = rc.srv_next_in(j["t"] + 0.001)
            pred = j["t"] + nx if nx is not None else None
    good = sum(e <= 1.0 for e in errs)
    check(f"real trace: {good}/{len(errs)} ticks predicted within 1 s (period {rc.srv_period})",
          errs and good >= 0.95 * len(errs))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
