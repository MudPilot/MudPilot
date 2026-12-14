"""Dan 12-13 (party of three, Go to the necromancer): the leader gave Tommy a levitation potion, then 6 s later asked
him to hand one back for itself — Tommy went without, the @have round came back short and, asked twice, the Go to
was refused ("lots of options other than not going"). Now: never ask a member for an item the walk needs everyone to
carry, or one we just handed them; and once we've handed every member what the walk needs, walk."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from types import SimpleNamespace as NS
from mudpilot import config
from mudpilot.session import Session
from mudpilot.chat import ChatLog
from mudpilot.windows import ChatPane
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class Tel:
    connected = True
    events = __import__("queue").Queue()
    def __init__(self): self.sent = []
    def send_line(self, x): self.sent.append(x)
    def close(self): pass
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
s.telnet = Tel(); s._entered = True
b, er, w = s.bot, s.bot.errands, s.world
logs = []
b.log = lambda m, *a, **k: logs.append(m)
pot = w.item_names["potion of levitation"]["num"]
raft = w.item_names["log raft"]["num"]
s.state.party = {"Tommy": {}, "Dimebag": {}}
s.comeback.leading = lambda: True
sent = s.telnet.sent
mp = NS(title="Go to 9/1431 Amethyst Cave", steps=[])

# party_check remembers what everyone must carry
er.party_check(mp, False, [[pot], [raft]])
check("the walk's carry set is remembered", pot in er._carry_all[0] and raft in er._carry_all[0])
er.asking = None

# the leader needs a potion itself: it doesn't ask the members for theirs
sent.clear()
cur = {"num": pot, "kind": "ask"}
check(f"everyone needs their own: not asked to hand theirs over ({sent})", not er._from_party(cur, time.time())
      and not any("@have" in x for x in sent))
# one we just gave a member isn't asked back either (another item, not in the carry set)
er._carry_all = (frozenset(), time.time())
key = w.item_names.get("titanium fork", {}).get("num") or raft
er.given_to[("tommy", key)] = time.time()
sent.clear()
er._from_party({"num": key, "kind": "spawn"}, time.time())
check(f"one we just gave Tommy: only Dimebag is asked ({sent})",
      any(x.startswith("/Dimebag @have") for x in sent) and not any(x.startswith("/Tommy") for x in sent))

# asked twice, but we've since handed every member what the walk needs: walk
er.given_to.clear()
for m in ("tommy", "dimebag"):
    er.given_to[(m, pot)] = er.given_to[(m, raft)] = time.time()
er._rounds[mp.title] = (2, time.time())
er.giving_up = None; logs.clear()
r = er.party_check(mp, False, [[pot], [raft]])
check(f"handed everyone theirs: walks, no giving up ({logs[-1:]})", r is False and not er.giving_up)
# still missing one after two rounds: gives up as before
er.given_to.pop(("tommy", pot))
er._rounds[mp.title] = (2, time.time())
r = er.party_check(mp, False, [[pot], [raft]])
check("Tommy still without a potion after two rounds: not walking, says why", r is True and er.giving_up)

# 12-14 (Omni, 0.8.235): Dimebag said '{yes: log raft}', Tommy was handed one, both were handed potions earlier — the
# rafts are an either-or set. It gave up 'asked the party twice'. A member's own yes counts like a hand-over
skiff = w.item_names.get("wooden skiff", {}).get("num")
rafts = [raft] + ([skiff] if skiff else [])
er.given_to.clear(); er.known_have.clear()
er.given_to[("tommy", pot)] = er.given_to[("dimebag", pot)] = time.time() - 400
er.given_to[("tommy", raft)] = time.time()
er.known_have[("dimebag", raft)] = (True, time.time() - 5)
er._rounds[mp.title] = (2, time.time())
er.giving_up = None; logs.clear()
r = er.party_check(mp, False, [rafts, [pot]])
check(f"Dimebag's own raft + Tommy's handed one: walks ({logs[-1:]})", r is False and not er.giving_up)
er.known_have[("dimebag", raft)] = (False, time.time() - 5)
er._rounds[mp.title] = (2, time.time())
r = er.party_check(mp, False, [rafts, [pot]])
check("Dimebag said no and got none: still not walking", r is True and er.giving_up)

# Conversations: a member's notice shows even with '@ / bot' off; {ok} stays hidden
check("{can't sneak: …} is shown", not ChatPane.is_bot("{can't sneak: heavy gear, Stealth 0}"))
check("{Quest flag: …} is shown", not ChatPane.is_bot('(to you) "{Quest flag: you need the key}"'))
check("{ok} stays hidden", ChatPane.is_bot("{ok}") and ChatPane.is_bot('(to you) "{ok}"'))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
