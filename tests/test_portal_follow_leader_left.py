"""A follower must not 'go through' anything when the party broke because the leader left the game (update restart)
or because we joined someone else's party. Live 12-20 13:25: Dimebag logged off for the 0.8.299 update, Tommy typed
the room's only command 'disarm trap sw' and took 97 damage from the spikes. A real portal step still follows."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def mk(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    sent = []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): self.connected = False
    s.telnet = Tel(); s._entered = True
    return s, st, sent
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
ROOM = ("[HP=684/MA=473]:Negative Power Plane", "You notice whirling vortex here.",
        "Obvious exits: northeast, northwest, southeast, southwest, up, down")

def setup():
    s, st, sent = mk("Revolution")
    feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
    feed(*ROOM[:2], "Also here: Miserable.", ROOM[2], "You are now following Miserable.",
         "The following people are in your travel party:",
         "  Miserable Revolution          (Mage)       [M: 94%] [H:100%]  - Frontrank",
         "  Revolution Abil               (Druid)      [M:100%] [H:100%]  - Backrank", "[HP=684/MA=473]:")
    s.state.candidates = [(8, 958)]
    return s, sent, feed

def after(s, sent, feed):
    pw = s.bot.x._portal_watch
    if pw:
        pw["t"] -= 2
    feed(*ROOM)
    s.state.candidates = [(8, 958)]
    sent.clear()
    return s.bot.x.portal_follow(), list(sent)

try:
    # 1. the leader disconnected (update restart): the party breaks, nobody went through the vortex
    s, sent, feed = setup()
    feed("Miserable just disconnected!!!", "[HP=684/MA=473]:You are no longer following Miserable.")
    went, out = after(s, sent, feed)
    check(f"leader disconnected: no 'go vortex' ({out})", not went and "go vortex" not in out)
    check("...and the watch is dropped", s.bot.x._portal_watch is None)

    # 2. the other line order: no longer following, then the leader left the Realm
    s, sent, feed = setup()
    feed("You are no longer following Miserable.", "Miserable just left the Realm.")
    went, out = after(s, sent, feed)
    check(f"leader left the Realm: no 'go vortex' ({out})", not went and "go vortex" not in out)

    # 3. we joined someone else's party (12-18: 'buy 0 raft' four times after joining another party)
    s, sent, feed = setup()
    feed("You are no longer following Miserable.", "You are now following Bob.")
    went, out = after(s, sent, feed)
    check(f"joined another party: no 'go vortex' ({out})", not went and "go vortex" not in out)

    # 4. a real portal step is still followed
    s, sent, feed = setup()
    feed("Miserable steps into the swirling vortex.", "Your party has been disbanded.")
    went, out = after(s, sent, feed)
    check(f"leader stepped into the vortex: followed ({out})", went and "go vortex" in out)

    # 5. Omni 12-28: held, the leader walked out a plain exit — the room's only command isn't the way they went
    s, sent, feed = setup()
    feed("Miserable just left to the northeast.", "You can't seem to move anywhere!",
         "You are no longer following Miserable.")
    went, out = after(s, sent, feed)
    check(f"leader walked out an exit: no 'go vortex' ({out})", not went and "go vortex" not in out)
except Exception as e:
    import traceback; traceback.print_exc(); check(f"no exception ({e})", False)

print("ALL PASS" if ok else "SOME FAILED")
sys.stdout.flush()
os._exit(0 if ok else 1)
