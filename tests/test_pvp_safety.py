"""Bug hunt 12-01 (pvp_safety): a player's hit with a verb the fixed list didn't have ('Vendor whaps …', 'Bob critically
slashes …', 'Bob surprise stabs …') went by with no PvP hang-up. Room spells / traps / monsters / heals / a party
member still never hang up, and with Hang up on PvP off the attack is written to the log."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.hangup_on_pvp = True; st.pvp_realm = True
st.no_hang = False
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
logs = []
_log = s.log
s.log = lambda m, *a, **k: (logs.append(m), _log(m, *a, **k))


class Tel:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False


s._entered = True
feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


def fresh():
    s.telnet = Tel()
    s.safety._pvp_hang = None
    s.state.party = {"Miserable": {}, "Revolution": {}}


# hits on you that must hang up (a real player's verb from party Miserable's traces, crits, backstabs)
for line in ["Vendor whaps you for 110 damage!", "Bob critically smashes you for 80 damage!",
             "Bob surprise stabs you for 300 damage!", "Bob slices you for 30 damage!",
             "Bob hits you for 30 damage!"]:
    fresh()
    feed(line)
    check(f"'{line}' → hang-up", not s.telnet.connected)
# hits on a party member: the PvP hang-up is set up (it goes off before the next round)
for line in ["Vendor whaps Revolution for 110 damage!", "Bob critically slashes Revolution for 80 damage!"]:
    fresh()
    feed(line)
    check(f"'{line}' → PvP hang-up on the way", bool(s.safety._pvp_hang) or not s.telnet.connected)
# never a hang-up: room spells, traps, monsters (incl. capitalised ones), heals, someone hitting a monster, the party
for line in ["Ice freezes you for 7 damage!", "Fire burns you for 2 damage!", "Lightning strikes you for 9 damage!",
             "Shards of stone slice you for 12 damage!", "Dark energy drains you of life for 20 damage!",
             "Darts shoot out of the walls and strike you for 22 damage!",
             "Spikes shoot out and stab Revolution viciously!", "Rattleskull whaps you for 40 damage!",
             "Champion of Blood whaps you for 40 damage!", "Astor guard slashes you for 12 damage!",
             "Vendor whaps basilisk for 110 damage!", "Painful looks Revolution up and down.",
             "Bob casts greater heal on you, healing 40 damage!", "Revolution whaps you for 20 damage!",
             "The sand elemental pounds Revolution with a sandy fist for 12 damage!",
             "Blue lightning streaks out and sears your foes for 678 damage!"]:
    fresh()
    feed(line)
    check(f"'{line}' → no hang-up", s.telnet.connected and not s.safety._pvp_hang)
# Hang up on PvP off: the attack still goes in the log (it only went to the phone)
fresh()
st.hangup_on_pvp = False
logs.clear()
feed("Vendor whaps you for 110 damage!")
check("Hang up on PvP off → stays in", s.telnet.connected)
check("…and the log says who attacked", any("Vendor" in m and "not hanging up" in m for m in logs))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
