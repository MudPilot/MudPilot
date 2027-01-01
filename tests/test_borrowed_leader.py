"""0.8.227.25 (Dan, 2026-12-02: "how the fuck did revolution end up in bank of arlysia"). Rage (a player) invited
Miserable, who left its own party (with Revolution) to join; Revolution joined too. Rage dropped them both in the
Bank of Arlysia and walked off. Both MudPilots asked *Rage* to @comeback; nobody answered, Miserable started its loop
alone and Revolution stood there 87 minutes. Now each goes back to the party it had before joining Rage's."""
import os, sys, tempfile, time, types
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

def make(name):
    st = config.Settings(); st.save = lambda: None; st.my_name = name; st.party_comeback = True
    s = Session(st); s._no_log_file = True
    wire = []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): wire.append(x)
        def close(self): self.connected = False
    s.telnet = Tel(); s._entered = True
    s.state.candidates = [(17, 2435)]
    s.state.view = types.SimpleNamespace(players=[], monsters=[], items=[], name="Bank of Arlysia")
    return s, st, wire

BANK = (17, 2435)

# ---- the leader (Miserable): led Revolution, joined Rage, Rage dropped us
m, mcfg, mwire = make("Miserable")
m.state.party = {"Miserable": {}, "Revolution": {}}
m.bot.x._own_party = True
m.comeback.tick()
m.bot.x._own_party = False; m.bot.x._following = "Rage"
m.comeback.feed_line("You are now following Rage.")
check(f"remembers its own party ({m.comeback.home})", (m.comeback.home or {}).get("leader") == "Miserable"
      and m.comeback.home["members"] == ["Revolution"])
m.state.party = {"Rage": {}, "Quirk": {}, "Miserable": {}, "Revolution": {}}
m.comeback.tick()
check("…kept while in Rage's party", (m.comeback.home or {}).get("leader") == "Miserable")
m.state.view.players = ["Revolution"]
m.bot.x._following = None; m.state.party = {}
mwire.clear()
m.comeback.feed_line("You are no longer following Rage.")
check(f"dropped: invites Revolution back, no @comeback to Rage ({mwire})",
      "invite Revolution" in mwire and not any("Rage" in c for c in mwire))
m.comeback.feed_line("Revolution started to follow you.")
check("…home forgotten once Revolution's back", m.comeback.home is None)

# ---- the follower (Revolution): followed Miserable, then Rage
r, rcfg, rwire = make("Revolution")
r.state.party = {"Miserable": {}, "Revolution": {}}
r.bot.x._following = "Miserable"; r.bot.x._followed = "Miserable"
r.comeback.tick()
r.state.party = {}
r.bot.x._following = "Rage"; r.bot.x._followed = "Rage"
r.comeback.feed_line("You are now following Rage.")
check(f"remembers Miserable's party ({r.comeback.home})", (r.comeback.home or {}).get("leader") == "Miserable")
r.state.party = {"Rage": {}, "Quirk": {}, "Miserable": {}, "Revolution": {}}
r.comeback.tick()
r.bot.x._following = None; r.state.party = {}
rwire.clear()
r.comeback._self_left = 0
r.comeback.feed_line("You are no longer following Rage.")
check(f"dropped: asks Miserable, not Rage ({rwire})",
      "/Miserable @comeback 17/2435" in rwire and not any("/Rage" in c for c in rwire))
check("…once", r.comeback.home is None)

# ---- Miserable answers that @comeback in the same room with an invite (existing c_comeback)
m2, _, m2wire = make("Miserable")
m2.state.view.players = ["Revolution"]
rk = next(iter(m2.world.rooms)); m2.state.candidates = [rk]
print("  ", m2.remote.c_comeback("Revolution", f"{rk[0]}/{rk[1]}"))
check(f"Miserable invites Revolution for its @comeback ({m2wire})", "invite Revolution" in m2wire)

# ---- control: an ordinary break of our own party still asks our own leader as before
c, ccfg, cwire = make("Revolution")
c.state.party = {"Miserable": {}, "Revolution": {}}
c.bot.x._following = "Miserable"; c.bot.x._followed = "Miserable"
c.comeback.tick()
c.comeback.feed_line("You are now following Miserable.")
check("no home for re-joining the same leader", c.comeback.home is None)
c.bot.x._following = None; c.state.party = {}
c.comeback._self_left = 0
c.state.candidates = [(1, 1)]
c.comeback.feed_line("You are no longer following Miserable.")
check(f"…and a break there still asks Miserable ({cwire})",
      any(w.startswith("/Miserable @comeback") for w in cwire) or getattr(c.comeback, "_comeback_ask", None))

# ---- control: joining someone with no party before: nothing remembered
n, _, _ = make("Buddy")
n.comeback.feed_line("You are now following Rage.")
check("no party before: nothing to go back to", n.comeback.home is None)
# ---- 01-01 (Dan, the little-people party): Jetli led Miserable, then everyone followed Evolution (a MudPilot with
#      @ commands here). A stun dropped Jetli out of Evolution's party: it must ask Evolution back, not go 'back to my
#      own party' and invite people — nor invite Evolution, which pulled Evolution out of its own party
j, jcfg, jwire = make("Jetli")
jcfg.remote_players = {"Evolution": ["party"]}
j.state.party = {"Jetli": {}, "Miserable": {}}
j.bot.x._own_party = True
j.comeback.tick()
j.bot.x._own_party = False; j.bot.x._following = "Evolution"; j.bot.x._followed = "Evolution"
j.comeback.feed_line("You are now following Evolution.")
check("remembers its own party", (j.comeback.home or {}).get("leader") == "Jetli")
j.state.party = {"Evolution": {}, "Jetli": {}, "Miserable": {}}
j.comeback.tick()
j.state.view.players = ["Miserable", "Evolution"]
j.bot.x._following = None; j.state.party = {}
j.comeback._self_left = 0
jwire.clear()
j.comeback.feed_line("You are no longer following Evolution.")
check(f"dropped by a MudPilot leader: no invites ({jwire})", not any(w.startswith("invite") for w in jwire))
# a later 'par' with us leading (someone joined us) doesn't count Evolution as a member who fell out
j.comeback._par_snapshot = ["Jetli", "Evolution", "Miserable"]
j.comeback._seen_member = {"evolution": time.time(), "miserable": time.time()}
j.bot.x._own_party = True
j.state.party = {"Jetli": {}, "Miserable": {}}
j.state.party_seq = getattr(j.state, "party_seq", 0) + 1
jwire.clear()
j.comeback._silent_drop_check()
check(f"…and never invites the leader it just followed ({jwire})", "invite Evolution" not in jwire)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
