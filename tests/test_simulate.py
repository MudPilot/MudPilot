"""Simulate (Map window → room panel → Simulate…): you vs a room's spawns — rounds to kill, damage each way, mana per
kill, can it win without resting, exp/hr with the lair's respawn time; the window's inputs never touch settings."""
import os, sys, math, dataclasses
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, monattack
from mudpilot.session import Session
from mudpilot.spells import calc
from mudpilot import simulate as S
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.char_level = 55; st.char_class = "Mage"
st.host = "paramud.mudinfo.net"; st.known_spells = ["mmis", "magm", "simp", "dfir", "dtch", "esto"]; st.multi_spell = "esto"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
g = s.state
g.level, g.max_hp, g.max_ma, g.ma, g.char_class = 55, 830, 519, 519, "Mage"
g.ac, g.dr, g.magic_res, g.spellcasting, g.strength, g.agility = 74, 8, 95, 276, 80, 50
w = s.world
before = dataclasses.asdict(st)
ROOM = (17, 87)                                   # Northern Road: (Max 3) of 20 undead/beasts, Delay 5
night = w.monster_names["nightshade"]
check("nightshade: 400 HP, 7,000 exp", night["hp"] == 400 and int(night["exp"]) == 7000)

# ---- the nightshade row, with dfir forced: numbers straight from the spell calc and MME's attack simulator
r = S.run(s, ROOM, {"spell": "dfir"})
row = next((x for x in r["rows"] if x["name"] == "nightshade"), None)
check("nightshade is listed (lair)", row and row["how"] == "lair")
dfir = s.spellbook.find("dfir")
c = calc(dfir, 55, night, 276, 0)
sim = monattack.simulate(w, night["num"], {"ac": 74, "dr": 8, "dodge": r["inputs"]["dodge"], "mr": 95, "rfir": 0, "rcol": 0, "rlit": 0,
                                           "rsto": 0, "rwat": 0, "antimagic": False, "prot_evil": 0},
                         rounds=400, seed=1)
check(f"dealt = dfir's round damage on it ({row['dealt']} vs {c.round_dmg})", row["dealt"] == c.round_dmg > 0)
# (rolled since sim_calibrate 2026-12-01: low rolls and missed casts leave it standing now and then)
check(f"rounds to kill, rolled: at least the average's ceil(400 / dealt), under one more ({row['rounds']})",
      math.ceil(400 / c.round_dmg) <= row["rounds"] < math.ceil(400 / c.round_dmg) + 1)
check(f"mana per kill = mana a round x rounds ({row['mana_kill']})", row["mana_kill"] == round(c.mana * row["rounds"]))
check(f"taken = MME sim at AC 74 / DR 8 / MR 95 / your dodge {r['inputs']['dodge']} ({row['taken']} vs {sim['avg']:.1f})",
      abs(row["taken"] - sim["avg"]) < 0.06 and row["taken"] > 0)
check(f"HP per kill = taken x (rounds - half the last round) ({row['hp_kill']})",
      abs(row["hp_kill"] - sim["avg"] * (row["rounds"] - 0.5)) <= sim["avg"] * 0.06 + 1)

# ---- MudPilot's own pick, the whole room
r = S.run(s, ROOM)
check(f"3 at once, the lair's Max ({r['mobs']}/{r['lair_max']})", r["mobs"] == 3 and r["lair_max"] == 3)
check(f"Paradigm respawn: (5-1) min + 30 s ({r['respawn_secs']})", r["respawn_secs"] == 270)
check(f"a level-55 mage wins it from full without resting ({r['hp_lost_worst']:.0f} worst)", r["no_rest"])
check(f"camping exp/hr = exp a clear over the respawn ({r['exp_hr']:,.0f})",
      abs(r["exp_hr"] - r["exp_clear"] * 3600 / 270) < 1 and r["busy_secs"] < 270)
check(f"a loop of rooms like it beats camping one ({r['exp_hr_loop']:,.0f})", r["exp_hr_loop"] > r["exp_hr"])
check("summary reads", any("exp/hr" in x for x in S.summary(r)))

# ---- tweaks: party of 2 halves the hits and doubles the damage; more mobs = more HP lost; fists = dead
r2 = S.run(s, ROOM, {"spell": "dfir", "party": 2})
row2 = next(x for x in r2["rows"] if x["name"] == "nightshade")
check(f"party of 2: twice the damage, half the hits ({row2['dealt']}, {row2['taken']})",
      row2["dealt"] == 2 * row["dealt"] and abs(row2["taken"] - row["taken"] / 2) < 0.06)
r5 = S.run(s, ROOM, {"mobs": 5})
check(f"5 at once costs more HP than 3 ({r5['hp_lost']:.0f} > {r['hp_lost']:.0f})", r5["hp_lost"] > r["hp_lost"])
rm = S.run(s, ROOM, {"spell": "melee"})
check(f"bare-handed: you'd die ({rm['die_pct']:.0f}%)", rm["die_pct"] > 50 and not rm["no_rest"])
check("nothing saved: settings untouched", dataclasses.asdict(st) == before)
check("no room: an error, not a crash", S.run(s, (999, 99999)).get("error"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
