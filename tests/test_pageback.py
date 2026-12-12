"""Dan, 2026-12-07: a party member that hung up at low HP waits at the BBS menu; once the monster's dead, someone it
lets @relog it types '@bringback Buddy' and a BBS page brings it back in. Paradigm's page line:
'revolution5219 is paging you from Paradigm: sexy stud'. One BBS account can have the same name in both realms."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config, pageback
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def mk(name, uid, realm):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.username = uid
    st.logon_steps = [{"match": "Please select a realm:", "send": realm}, {"match": "Please select a character:", "send": "1"}]
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    s.logs, s.out = [], []
    s.log = lambda m, *a, **k: s.logs.append(m)
    type(s.telnet).connected = property(lambda self: True)
    s.telnet.send_line = lambda c: s.out.append(c)
    s.telnet.close = lambda: s.out.append("<closed>")
    return s

buddy = mk("Buddy", "buddy99", "2")
mis = mk("Miserable", "miserable1", "2")
buddy.settings.remote_players = {"Miserable": ["hangup"]}

check("Paradigm's page line is read", pageback.recv_regex(pageback.DEFAULT_RECV).match(
    "revolution5219 is paging you from Paradigm: sexy stud").group("userid") == "revolution5219")
check("realm from the logon steps", pageback.realm_key(buddy.settings) == "2")
bits = buddy.pageback.my_bits()
check(f"Buddy shares its user ID and realm (it lets Miserable @relog it): {bits}", bits == ["uid=buddy99", "rk=2"])
check("Miserable (nobody may @relog it) shares nothing", mis.pageback.my_bits() == [])
# party sync carries it to Miserable
mis.partysync._note_me("Buddy", "lvl=30 hp=300 " + " ".join(bits))
check("Miserable knows Buddy's user ID", mis.partysync.peers["Buddy"]["me"].get("uid") == "buddy99")
buddy.partysync._note_me("Miserable", "lvl=50 uid=miserable1 rk=2")

# Buddy hangs up at low HP after its looks: waits at the menu instead of going offline
buddy.safety._party_relog = {"n": buddy.safety.PARTY_RELOG_TRIES, "t": time.time(), "looked": True}
buddy.state.party = {"Miserable": {}, "Buddy": {}}
buddy.safety.hangup("HP 20% (below 25%)")
check(f"low-HP hang-up: waiting at the menu ({buddy.pageback.waiting is not None}, hold {buddy.hold_realm})",
      buddy.pageback.waiting and buddy.hold_realm and buddy._want_connected)
buddy._entered = False

# Miserable: @bringback Buddy → a page, never the typed line itself
mis.send("@bringback Buddy")
page = next((c for c in mis.out if c.startswith("/p ")), "")
check(f"@bringback sends a page to Buddy's user ID ({page})", page.startswith("/p buddy99 @mpsync enter Buddy 2 Miserable "))
check("…and '@bringback' itself never goes to the game", not any(c.startswith("@bringback") for c in mis.out))
code = page.split()[-1]

def recv(s, line):
    s.out.clear()
    s._line([(line, None)])
# wrong realm (same name in the PVE realm)
recv(buddy, f"miserable1 is paging you from Paradigm: @mpsync enter Buddy 1 Miserable {code}")
check("the other realm's Buddy: ignored", not buddy.out and buddy.pageback.waiting)
# forged: right words, wrong user ID
recv(buddy, f"someoneelse is paging you from Paradigm: @mpsync enter Buddy 2 Miserable {code}")
check("a page from another user ID pretending to be Miserable: ignored", not buddy.out and buddy.pageback.waiting)
# not allowed
buddy.settings.remote_players = {"Miserable": ["party"]}
recv(buddy, f"miserable1 is paging you from Paradigm: @mpsync enter Buddy 2 Miserable {code}")
check("Miserable without @relog permission: ignored", not buddy.out and buddy.pageback.waiting)
buddy.settings.remote_players = {"Miserable": ["hangup"]}
# the real one
recv(buddy, f"miserable1 is paging you from Paradigm: @mpsync enter Buddy 2 Miserable {code}")
check(f"the right page: Buddy enters the realm ({buddy.out})", buddy.out == [buddy.settings.enter_realm_cmd]
      and not buddy.hold_realm and buddy.pageback.waiting is None)
check("…and checks the room on the way in (monsters = straight back out)", buddy.safety._party_relog
      and not buddy.safety._party_relog["looked"])
# the same page again
buddy.pageback.waiting = {"t": time.time(), "until": time.time() + 60, "why": "x"}
recv(buddy, f"miserable1 is paging you from Paradigm: @mpsync enter Buddy 2 Miserable {code}")
check("the same page twice: once only", not buddy.out)
# not waiting (logged off on purpose / in the realm)
buddy.pageback.waiting = None
recv(buddy, f"miserable1 is paging you from Paradigm: @mpsync enter Buddy 2 Miserable abc123")
check("not waiting after a hang-up: ignored", not buddy.out)
# 12-12 (Omni): hung up by hand (Alt+H), connected again, sitting at the MajorMUD menu — a page brings it in
buddy._entered = False; buddy.hold_realm = True; buddy._menu_seen = True
buddy.settings.remote_players = {"Miserable": ["party"]}
recv(buddy, f"miserable1 is paging you from Paradigm: @mpsync enter Buddy 2 Miserable def456")
check("at the menu after Alt+H, sender can't @relog me: ignored", not buddy.out and buddy.hold_realm)
buddy.settings.remote_players = {"Miserable": ["hangup"]}
recv(buddy, f"someoneelse is paging you from Paradigm: @mpsync enter Buddy 2 Miserable def457")
check("at the menu after Alt+H, wrong user ID: ignored", not buddy.out and buddy.hold_realm)
recv(buddy, f"miserable1 is paging you from Paradigm: @mpsync enter Buddy 2 Miserable def458")
check(f"at the menu after Alt+H: the page brings it in ({buddy.out})", buddy.out == [buddy.settings.enter_realm_cmd]
      and not buddy.hold_realm)
buddy._menu_seen = False

# nobody pages: after the wait, it logs off
buddy.pageback.waiting = {"t": time.time() - 4000, "until": time.time() - 1, "why": "x"}
buddy._entered = False; buddy.out.clear()
buddy.pageback.tick()
check("nobody paged within the wait: logs off", "<closed>" in buddy.out and not buddy._want_connected)

# switched off / nobody may @relog it: offline as before
b2 = mk("Buddy", "buddy99", "2")
b2.settings.remote_players = {}
check("nobody may @relog it: no waiting", b2.pageback.wait("HP") is False)
# another board's wording
b2.settings.page_recv = "*** Page from {userid}: {message}"
check("another board's page wording", b2.pageback.recv_regex if False else
      pageback.recv_regex(b2.settings.page_recv).match("*** Page from bob: hi").group("userid") == "bob")
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
