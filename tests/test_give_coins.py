"""Hunt 12-20 (live_pve): Miserable PVE "gave Buddy 19961 gold for tolls" twice on 12-19 and Buddy never got a coin —
the game wants 'give {amount} {currency} TO {someone}' (the stock board answered 'give 50 gold Dimebag' with
"Syntax: GIVE {amount} {currency} TO {someone}"), and Miserable PVE carries 69 gold crowns (the rest is platinum and
runics). Buddy couldn't pay the Blackwater ship ("Learn to count…") and was left on the wharf three times, ~8 min at
sea each. Gold is now given with 'to', in coins we actually carry."""
import os, sys, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_give_coins"))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.partysync import give_coins
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

class St: coins = {}
pve = St(); pve.coins = {"runic coin": 130, "platinum piece": 33, "gold crown": 69, "silver noble": 8}
cmds, given = give_coins(pve, 1996100, "Buddy")
check(f"19961 gold with 69 gold crowns on us: 2 runics ({cmds}, {given})",
      cmds == ["give 2 runic to Buddy"] and given == 2_000_000)
cmds, given = give_coins(pve, 5000, "Buddy")
check(f"50 gold: gold crowns ({cmds})", cmds == ["give 50 gold to Buddy"] and given == 5000)
stock = St(); stock.coins = {"platinum piece": 59, "gold crown": 48, "silver noble": 1, "copper farthing": 6}
cmds, given = give_coins(stock, 5000, "Dimebag")
check(f"50 gold with 48 gold crowns: 1 platinum ({cmds})", cmds == ["give 1 platinum to Dimebag"] and given == 10000)
cmds, _g = give_coins(St(), 5000, "Tommy")
check(f"purse not read yet: gold, with 'to' ({cmds})", cmds == ["give 50 gold to Tommy"])
mix = St(); mix.coins = {"platinum piece": 2, "gold crown": 150}
cmds, given = give_coins(mix, 30000, "Tommy")
check(f"no one coin covers it: platinum, then gold ({cmds}, {given})",
      cmds == ["give 2 platinum to Tommy", "give 100 gold to Tommy"] and given == 30000)
poor = St(); poor.coins = {"platinum piece": 2, "gold crown": 10}
check("not enough coins on us: nothing", give_coins(poor, 30000, "Tommy") == ([], 0))

# --- the leader's toll top-up, with Miserable PVE's purse
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.party_sync = True
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
sent = []
s.send = lambda c, from_bot=False: sent.append(c)
s.state.party = {"Miserable": {}, "Buddy": {}}
s.state.wealth = 185_538_380
s.state.coins = dict(pve.coins)
s.state.view = type("V", (), {"players": ["Buddy"]})()
s.partysync.peers = {"Buddy": {"me": {"lvl": 50, "cash": 3980}}}
got = s.partysync.pay_tolls(1996100)
check(f"Buddy short of the ship's fare: runics handed over ({sent})",
      got == ["Buddy"] and sent == ["give 2 runic to Buddy"])
check(f"…our purse and Buddy's cash follow ({s.state.coins.get('runic coin')}, {s.partysync.peers['Buddy']['me']})",
      s.state.coins.get("runic coin") == 128 and s.partysync.peers["Buddy"]["me"]["cash"] == 3980 + 2_000_000)
# --- 0.8.297's top-up of a member with unknown cash (died, no 'Wealth:' yet), stock leader's purse: a coin we carry
sent.clear()
s.state.party = {"Miserable": {}, "Dimebag": {}}
s.state.wealth = 6_004_806
s.state.coins = {"platinum piece": 59, "gold crown": 48, "silver noble": 1, "copper farthing": 6}
s.state.view = type("V", (), {"players": ["Dimebag"]})()
s.partysync.peers = {"Dimebag": {"me": {"lvl": 25}}}
got = s.partysync.pay_tolls(500)
check(f"unknown cash + a 5-gold toll ahead, 48 gold crowns on us: 1 platinum ({sent})",
      got == ["Dimebag"] and sent == ["give 1 platinum to Dimebag"])
kinds = {"platinum": "platinum piece", "gold": "gold crown", "runic": "runic coin"}
check("…a coin the leader actually carries", all(s.state.coins.get(kinds[c.split()[2]], 0) >= 0 and
      c.split()[2] in kinds for c in sent) and s.state.coins["platinum piece"] == 58)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
