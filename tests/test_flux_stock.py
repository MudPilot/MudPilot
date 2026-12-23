"""Dan, 12-23: on a stock board the flux rule can't see its roll (no Spell effects row in 'abil'). MudPilot learns the
plain mana tick, then reads the roll from the first big tick after the cast and rerolls a bad one."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot import fluxroll as FR
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def make(board="Stock"):
    st = config.Settings(); st.save = lambda: None; st.board = board
    st.my_name = "Miserable"
    rule = {"cast": "flux", "name": "Mana flux", "ability": "145", "source": "spells", "op": ">=", "value": 50,
            "enabled": True, "max_rerolls": 4, "min_mana_pct": 5}
    st.buffs = [rule]
    s = Session(st); s._no_log_file = True
    b, g = s.bot, s.state
    b.send = lambda x: None
    g.level, g.max_ma, g.ma = 30, 1000, 400
    g.meditating = False
    b.regen.srv_period = None
    b._abil_unanswered = 2          # a board with no 'abil' (stock: 'Your command had no effect')
    return s, st, b, g, rule


def tick(b, g, d, t):
    g.ma += d
    b.fluxroll.feed(t)


s, st, b, g, rule = make()
F = b.fluxroll
check("stock board: the tick reader takes the flux rule", F.applies(rule))
now = time.time()
F._last_ma = g.ma
need, why = b.buff_status(rule)
check(f"no plain tick known: first cast waits for one ({why})", not need and "without it" in why)
tick(b, g, 60, now)                                  # a plain tick: 60 mana
check(f"plain tick learned ({F.plain})", F.plain.get(30) == [60])
need, why = b.buff_status(rule)
check(f"…now it casts ({why})", need and why == "not cast yet")
b._buff_cast["flux"] = now
need, why = b.buff_status(rule)
check(f"cast: waits for the next tick ({why})", not need and "next mana tick" in why)
tick(b, g, 75, now + 30)                             # 75 vs 60 → ≈+25: below +50 → reroll
need, why = b.buff_status(rule)
check(f"low roll read and rerolled ({why})", need and "+25" in why)
b._buff_cast["flux"] = now + 35
tick(b, g, 100, now + 60)                            # 100 vs 60 → ≈+67
need, why = b.buff_status(rule)
check(f"good roll kept ({why})", not need and "+67" in why)
# capped at full / meditating ticks don't count
b._buff_cast["flux"] = now + 65
g.ma = 950; F._last_ma = 950
tick(b, g, 50, now + 90)
check("a tick capped at full mana isn't read", F.reads["flux"][0] != now + 65)
g.ma = 400; F._last_ma = 400; g.meditating = True
tick(b, g, 40, now + 120)
check("a meditating tick isn't read", F.reads["flux"][0] != now + 65)
g.meditating = False
tick(b, g, 2, now + 125)
check("a small in-between rise isn't a tick", F.reads["flux"][0] != now + 65)
s5, st5, b5, g5, rule5 = make(); b5._abil_unanswered = 0
check("'abil' not tried twice yet (Omniverse has one): not the tick reader", not b5.fluxroll.applies(rule5))
# Paradigm keeps reading the abil table
s2, st2, b2, g2, rule2 = make("Paradigm")
check("Paradigm: not the tick reader", not b2.fluxroll.applies(rule2))
s3, st3, b3, g3, rule3 = make("Stock")
g3.abil_rows[("spells", 145)] = (40, time.time())
check("a board whose abil has the numbered table: not the tick reader", not b3.fluxroll.applies(rule3))
# formula stands in when 'stat' has been read
s4, st4, b4, g4, rule4 = make()
mage = next((c for c in s4.world.classes.values() if int(c.get("MageryType") or 0) == 1), None)
if mage:
    g4.char_class, g4.intellect, g4.willpower, g4.charm = mage["Name"], 90, 50, 50
    check(f"no plain tick but stats known: the formula stands in ({b4.fluxroll.plain_tick()})",
          b4.fluxroll.plain_tick() > 0)
    need, why = b4.buff_status(rule4)
    check(f"…casts straight away ({why})", need)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
