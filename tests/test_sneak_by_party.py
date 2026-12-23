"""0.8.227.32 (Dan, 2026-12-04): "I'd like it to tell other mudpilot users we're sneaking by too so they dont attack unless
the 'notice someone sneaking' into the room (meaning their sneak broke)" — "super ideal for non sneaking classes. It's
pretty common for a level 40-50 mage to break sneak". The leader tells its MudPilot followers (@mpsync sneakby on/off);
a follower holds fire unless it's hit, the leader fights, or a party member's sneak broke here (and the room's winnable).
The leader fights the room when it notices a member's sneak broke too."""
import os, sys
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.partysync import PartySync as _PS
_PS.SNEAKBY_SETTLE_SECS = 0     # (the 1.5 s settle has its own test: test_lag_attack_spam)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def mk(name):
    cfg = config.Settings(); cfg.save = lambda: None; cfg.my_name = name; cfg.auto_combat = True; cfg.party_sync = True
    s = Session(cfg); s._no_log_file = True
    sent = []
    class Tel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): pass
    s.telnet = Tel(); s._entered = True
    s.send = lambda c, *a, **k: sent.append(c)
    logs = []
    s.bot.log = lambda m, *a, **k: logs.append(m)
    s.log = lambda m, *a, **k: logs.append(m)
    s.bot._held_now = lambda: False
    g = s.state
    g.max_hp = g.hp = 300; g.char_class = "Mage"
    s.danger.mob_dpr = lambda r: 10.0
    s.danger.my_dpr = lambda r: 40.0
    s.danger.party_factor = lambda: 1.0
    return s, cfg, sent, logs

orc = ("orc", {"name": "orc", "abils": {}, "exp": 100, "hp": 50})

# ---- leader tells its followers
L, lc, lsent, llogs = mk("Miserable")
L.state.party = {"Miserable": {}, "Revolution": {}}
L.bot.x._own_party = True
L.partysync.peers["Revolution"] = {"rest": 0, "hp": 100, "ma": 100, "t": 0}
L.partysync._tell_sneakby(["Revolution"])
check("Fight: nothing sent", not any("sneakby" in x for x in lsent))
lc.sneak_by = True
L.partysync._tell_sneakby(["Revolution"])
check(f"Sneak by on: follower told ({lsent[-1:]})", lsent[-1:] == ["/Revolution @mpsync sneakby on"])
n = len(lsent); L.partysync._tell_sneakby(["Revolution"])
check("…only once", len(lsent) == n)
L.partysync.command("Revolution", "hi tune lvl=50")
L.partysync._tell_sneakby(["Revolution"])
check("follower restarted: told again", len(lsent) == n + 1)
lc.auto_combat = False
L.partysync._tell_sneakby(["Revolution"])
check("Run: told off", lsent[-1] == "/Revolution @mpsync sneakby off")

# ---- follower
F, fc, fsent, flogs = mk("Revolution")
g, b = F.state, F.bot
g.party = {"Miserable": {}, "Revolution": {}}
b.x._following = "Miserable"
b.walking = False
g.candidates = [(1, 10)]
check("no leader word: fights as usual", b._sneak_by_filter([orc], False) == [orc])
F.partysync.command("Miserable", "sneakby on")
check("told: says so", any("Miserable is sneaking by" in m for m in flogs))
check("holds fire on an orc", b._sneak_by_filter([orc], False) == [])
check("hit: fights", b._sneak_by_filter([orc], True) == [orc])
b.x._leader_target = ("orc", __import__("time").time())
check("leader attacks: joins in", b._sneak_by_filter([orc], False) == [orc])
b.x._leader_target = None
F.bot.x.note_line("You notice Miserable sneak into the room from the south.")
check("a member noticed sneaking in: fights", b._sneak_by_filter([orc], False) == [orc])
stack = [("cave bear", {"name": "cave bear", "abils": {}, "hp": 80}) for _ in range(12)]
check("…but not a grossly stacked room", b._sneak_by_filter(stack, False) == [])
g.candidates = [(1, 11)]
check("next room: holding fire again", b._sneak_by_filter([orc], False) == [])
F.bot.x.note_line("You notice Gandalf sneak into the room from the south.")
check("a stranger sneaking in doesn't count", b._sneak_by_filter([orc], False) == [])
# sneaks in an empty room
g.candidates = [(1, 12)]; g.view = None; g.sneaking = False; g.in_combat = False; g.resting = False
fsent.clear()
b._sneak_by_filter([], False)
check(f"empty room: sneaks ({fsent})", fsent == [fc.sneak_cmd])
b._sneak_by_filter([], False)
check("…once", fsent == [fc.sneak_cmd])
# Combat off (Run) on the follower: still sneaks with the leader
fc.auto_combat = False; g.candidates = [(1, 13)]; fsent.clear()
b._sneak_by_filter([], False)
check(f"Combat off: still sneaks ({fsent})", fsent == [fc.sneak_cmd])
fc.auto_combat = True
# can't sneak (Stealth 0): doesn't try
g.stealth_read, g.stealth = True, 0; g.candidates = [(1, 14)]; fsent.clear()
b._sneak_by_filter([], False)
check(f"Stealth 0: doesn't try (only tells the leader why: {fsent})",
      fc.sneak_cmd not in fsent and all("{can't sneak:" in t for t in fsent))
g.stealth = 103
# Dan's '@auto-sneak on' on a follower with no Sneak by word: sneaks each room too
F.partysync.sneakby_from = None
fc.auto_sneak = False; g.candidates = [(1, 15)]; fsent.clear()
b._sneak_by_filter([], False)
check("Sneak off, no word: doesn't sneak", fsent == [])
fc.auto_sneak = True
b._sneak_by_filter([], False)
check(f"Sneak on while following: sneaks ({fsent})", fsent == [fc.sneak_cmd])
fc.auto_sneak = False
F.partysync.command("Miserable", "sneakby on")
# 2026-12-04 run: hit in the last room doesn't start a fight in the next one
g.candidates = [(1, 30)]; g.in_combat = False
b._attacked_room = (1, 29)
check("hit in the last room: holds fire here", b._sneak_by_filter([orc], True) == [])
b._attacked_room = (1, 30)
check("hit here: fights", b._sneak_by_filter([orc], True) == [orc])
g.candidates = [(1, 31)]
b.x._leader_target = ("basilisk", __import__("time").time())
check("leader's last target was in the last room: holds fire", b._sneak_by_filter([orc], False) == [])
b.x._leader_target = None
F.bot.x.note_line("You notice Miserable sneaking out to the southwest.")
check("a member sneaking OUT isn't a broken sneak", b._sneak_by_filter([orc], False) == [])
# casting breaks a sneak
F.known_spell_dicts = lambda: [{"Short": "ston"}, {"Short": "flux"}]
check("ston is a cast", F._casts("ston") and F._casts("magm crab") is False and not F._casts("sn"))
g.sneaking = True
Session.send(F, "ston")
check("casting: not sneaking any more", g.sneaking is False)
g.sneaking = True
Session.send(F, "n")
check("a move: still sneaking", g.sneaking is True)
# following someone else: ignored
b.x._following = "Buddy"; g.party = {"Buddy": {}, "Revolution": {}, "Miserable": {}}
check("following someone else: fights as usual", b._sneak_by_filter([orc], False) == [orc])
b.x._following = "Miserable"
F.partysync.command("Miserable", "sneakby off")
check("told off: fights as usual", b._sneak_by_filter([orc], False) == [orc])

# ---- the leader fights when a member's sneak broke
L.bot._held_now = lambda: False
lc.auto_combat = True; lc.sneak_by = True
L.bot.walking = True
L.state.candidates = [(1, 20)]; L.state.sneaking = True
check("leader sneaking: walks past", L.bot._sneak_by_filter([orc], False) == [])
L.bot.x.note_line("You notice Revolution sneak into the room from the north.")
check("leader: Revolution's sneak broke — fights", L.bot._sneak_by_filter([orc], False) == [orc])
check("…says why", any("Revolution's sneak broke" in m for m in llogs))
# ---- the leader clears the room when a member starts a fight (Dan, 2026-12-09: "Revolution … engaged and Miserable
# kept running... that's when it's time to clear the room and start sneaking by again")
import types, time as _t
L.state.candidates = [(1, 21)]; L.state.sneaking = True
L.state.view = types.SimpleNamespace(monsters=[orc], items=[], players=[], exits=[])
L.bot._sneak_by_said = None
check("next room, sneaking: walks past", L.bot._sneak_by_filter([orc], False) == [])
L.bot.note_line("Revolution moves to attack orc.")
check("Revolution attacks the orc: the leader fights it", L.bot._sneak_by_filter([orc], False) == [orc])
check("…says why", any("Revolution is fighting here" in m for m in llogs))
L.state.candidates = [(1, 22)]
gob = ("goblin", {"name": "goblin", "abils": {}, "exp": 100, "hp": 50})
L.state.view = types.SimpleNamespace(monsters=[gob], items=[], players=[], exits=[])
check("a room on, a different monster: walks past again", L.bot._sneak_by_filter([gob], False) == [])
L.state.view = types.SimpleNamespace(monsters=[orc], items=[], players=[], exits=[])
check("…but the orc followed us in: fights it", L.bot._sneak_by_filter([orc], False) == [orc])
L.bot._member_fight = ("Revolution", "orc", (1, 21), _t.time() - 20)
check("…not 20 s later", L.bot._sneak_by_filter([orc], False) == [])
L.bot.note_line("Revolution moves to attack everyone in the room.")
check("'everyone in the room' here: fights", L.bot._sneak_by_filter([orc], False) == [orc])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
