"""Review 2026-12-20 (b): the 0.8.299/0.8.300 patches as they sit together.

1. jsonfile.load healed a damaged file only in memory: the bad file went aside as .damaged and the last good copy
   (.bak) was returned — but nothing was put back in its place. goto_places.json is read again on every Goto list
   (Session.places) and by every character sharing the board, so the very next read found no file at all and
   returned an empty one: your renames / removals / added rooms gone, and the next save_places wrote that.
2. comeback._scattered runs for 5 min after a Go to arrives (party_sim_stock F2) — also after you clicked Stop or
   walked off by hand. Before F2 it ran only while walking, so Stop / a typed move ended it; now the leader set off
   to fetch the member and then Go-to'd back to the old destination by itself.
3. Gear modes' combat swap re-arms the attack (a 4th re-arm site next to the heal / bless / light ones the combat
   hunt fixed) but didn't stamp _attack_cmd: the eq's *Combat Off* still read as the fight ending."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config, jsonfile
from mudpilot.session import Session

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


# ---------------------------------------------------------------- 1. jsonfile heal must stick
d = tempfile.mkdtemp()
p = os.path.join(d, "goto_places.json")
good = {"renamed": {"1/2": "Home"}, "removed": ["1/3"], "added": []}
with open(p + ".bak", "w", encoding="utf-8") as f:
    json.dump(good, f)
with open(p, "w", encoding="utf-8") as f:
    f.write('{"renamed": {"1/2": "Ho')                       # cut short by a power cut
notes = []
check("damaged: the last good copy is used", jsonfile.load(p, note=notes.append) == good)
check("...and the damaged one kept aside", os.path.exists(p + ".damaged"))
check("read again (the next Goto list / another character): still the good copy",
      jsonfile.load(p, note=notes.append) == good)
check("...the file itself is the good copy again", os.path.exists(p) and json.load(open(p, encoding="utf-8")) == good)
# no .bak: starts afresh as before, and nothing is written
p2 = os.path.join(d, "x.json")
with open(p2, "w", encoding="utf-8") as f:
    f.write("[1,")
check("damaged, no .bak: empty, as before", jsonfile.load(p2) == {} and not os.path.exists(p2))

# ---------------------------------------------------------------- 2. arrived-window fetch after Stop / a typed move
st2 = config.Settings(); st2.save = lambda: None; st2.my_name = "Miserable"; st2.board = "Stock"
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s2 = Session(st2, world_path=os.path.join(here, "mudpilot", "bundled", "Stock.db")); s2._no_log_file = True


class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def send_raw(self, x): pass
    def close(self): self.connected = False


s2.telnet = T()
real_send = s2.send
sent2 = []
s2.send = lambda c, from_bot=False, *a, **k: sent2.append(c)
g, b, cb = s2.state, s2.bot, s2.comeback
rooms = [(1, 2189), (1, 527), (1, 520), (1, 2316), (1, 324)]


def arrived():
    g.party = {"Miserable": {"t": time.time()}, "Revolution": {"t": time.time()}}
    b.x._own_party = True
    g.history.clear(); g.history.extend(rooms)
    g.candidates = [rooms[-1]]
    cb.last_seen = {"revolution": (rooms[0], time.time() - 40)}
    cb.fetch = None
    cb._scatter_asked = {}
    b.walking = False
    b._arrived_at = time.time() - 10
    b._arrived_dest = rooms[-1]
    sent2.clear()


arrived()
cb.tick()
check(f"(F2 still works) arrived without a member: @where ({sent2})", "/Revolution @where" in sent2)
arrived()
b.stop("Stopped by you")
cb.tick()
check(f"arrived, then you clicked Stop: not off fetching anyone ({sent2})", "/Revolution @where" not in sent2
      and not cb.fetch)
arrived()
s2._entered = True
real_send("n")                                              # you walked off by hand
s2.send = lambda c, from_bot=False, *a, **k: sent2.append(c)
sent2.clear()
cb.tick()
check(f"arrived, then you walked off by hand: not dragged off to fetch and back ({sent2})",
      "/Revolution @where" not in sent2 and not cb.fetch)

# ---------------------------------------------------------------- 3. gear swap re-arm counts as our re-send
st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"; st.auto_combat = True
s = Session(st); s._no_log_file = True
s.telnet = T()
s._entered = True
sent = []
s.send = lambda c, from_bot=False, *a, **k: sent.append(c)
s.bot.send = lambda c, late_ok=False: sent.append(c)
bb, gg, gm = s.bot, s.state, s.gearmodes
st.gear_modes_on = True
gm.sets = lambda: {"combat": {"weapon": "sword"}}
gm.mode_now = lambda: "combat"
gm.plan = lambda mode: ["wield sword"]
gm._want, gm._since, gm._applied, gm._sent_at = "combat", time.time() - 5, None, 0
gg.carrying = "dagger (Weapon Hand)"
gg.in_combat = True
bb._attack_cmd = ("bash flaming mammoth", time.time() - 10)
bb._melee_on, bb._melee_target, bb._fight_over_at = True, "flaming mammoth", 0
gm.tick()
check(f"combat gear swap re-arms the attack ({sent})", "wield sword" in sent and "bash flaming mammoth" in sent)
bb.note_line("*Combat Off*")
check("the swap's *Combat Off* isn't the end of the fight", bb._melee_on and not bb._fight_over_at)
bb._attack_cmd = ("bash flaming mammoth", time.time() - 10)
gm._applied, gm._sent_at = None, 0
sent.clear()
s.safety._escape = {"t": time.time(), "room": None, "name": ""}
gm.tick()
check(f"escaping by sys goto: the swap doesn't put the attack back ({sent})", "bash flaming mammoth" not in sent)
s.safety._escape = None

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
