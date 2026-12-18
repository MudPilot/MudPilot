"""Dan, 2026-12-17: turned back at the Silvermere toll gate — "You do not have enough to cover the toll of 5 gold
crowns." — and the walker just kept sending 'e' into the same answer. "This should prompt MudPilot to run the 12
rooms to bank and grab some cash, not stop."

withdraw_for() already did the bank run; nothing read the refusal. These check that the line now starts the trip,
in the right amount, and that it doesn't loop, fire on a trip already running, or ignore the Settings box."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
sent, logs = [], []
s.send = lambda x, from_bot=False, **k: sent.append(x)
_log = s.log
s.log = lambda m, *a, **k: logs.append(str(m)) or _log(m, *a, **k)
tr = s.trips
ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name)


GATE = (1, 100)
BANK = (1, 112)
gotos = []


def fake_goto(room, then=None, ask=None):
    gotos.append(room)
    return True


s.bot.goto = fake_goto
tr.banks = lambda: [BANK]
tr._nearest = lambda rooms, limit=0: (BANK, 12)
s.state.candidates = [GATE]          # st.room is derived from candidates
s.state.wealth = 0
st.toll_bank_run = True

REFUSAL = "You do not have enough to cover the toll of 5 gold crowns."

# --- the line starts a bank trip -------------------------------------------
started = tr.toll_short(REFUSAL)
check(f"the refusal starts a bank trip ({started})", started is True)
check(f"…to the bank ({gotos})", gotos == [BANK])
check(f"…as a withdraw trip ({(tr.trip or {}).get('kind')})", (tr.trip or {}).get("kind") == "withdraw")

# 5 gold crowns = 500 copper, carrying nothing: short the lot, plus withdraw_for's 10% and 100
cmd = (tr.trip or {}).get("cmds", [""])[0]
amt = int("".join(ch for ch in cmd if ch.isdigit()) or 0)
check(f"5 gold crowns read as 500 copper, so it draws more than that ({cmd})", amt >= 500)
check(f"…and not a wild amount ({amt})", amt <= 5000)

# --- it comes back to the gate, not to a path ------------------------------
after = (tr.trip or {}).get("after")
gotos.clear()
check("a return hook is set", callable(after))
if callable(after):
    after()
    check(f"the return hook walks back to the gate ({gotos})", gotos == [GATE])

# --- not twice, and not while already on a trip ----------------------------
again = tr.toll_short(REFUSAL)
check(f"not a second trip while one is running ({again})", again is False)

tr.trip = None
again2 = tr.toll_short(REFUSAL)
check(f"and not again within the 10-minute guard — an empty account can't loop ({again2})", again2 is False)

# --- carrying some of it: only the difference ------------------------------
tr.trip = None
tr._withdrew = {}
s.state.wealth = 300          # 300 of the 500 already in hand
gotos.clear()
tr.toll_short(REFUSAL)
cmd2 = (tr.trip or {}).get("cmds", [""])[0]
amt2 = int("".join(ch for ch in cmd2 if ch.isdigit()) or 0)
check(f"carrying 300 of the 500: draws for the 200 short, not the whole toll ({cmd2})", 200 <= amt2 < 500)

# --- other coins -----------------------------------------------------------
tr.trip = None
tr._withdrew = {}
s.state.wealth = 0
tr.toll_short("You do not have enough to cover the toll of 2 platinum crowns.")
cmd3 = (tr.trip or {}).get("cmds", [""])[0]
amt3 = int("".join(ch for ch in cmd3 if ch.isdigit()) or 0)
check(f"2 platinum = 20,000 copper ({cmd3})", amt3 >= 20000)

# --- the Settings box is the owner's answer --------------------------------
tr.trip = None
tr._withdrew = {}
tr._toll_off_said = 0
st.toll_bank_run = False
gotos.clear()
off = tr.toll_short(REFUSAL)
check(f"'go to the bank for a toll' off: no trip ({off})", off is False and not gotos)
check(f"…and it says why ({logs[-1][:60] if logs else ''})", any("is off" in m for m in logs[-3:]))
st.toll_bank_run = True

# --- lines that aren't this ------------------------------------------------
tr.trip = None
tr._withdrew = {}
check("an unrelated line does nothing", tr.toll_short("You do not have enough gold.") is False)
check("an empty line does nothing", tr.toll_short("") is False)
check("None does nothing", tr.toll_short(None) is False)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
