"""(12-20, Dan: "when i make a new character and select the bbs it should have the omniverse bbs login details ...
have 1 bbs saved for omniverse instead of 3 or 4, the game data/players should match up, if i give someone @'s i'd
like it to be for all my characters across the board with the option to select just this character also")

BBS list entries carry their board; picking a BBS points the character at it; switching BBS drops the old BBS's menu
answers; a character can follow the saved BBS (one copy: a change reaches every follower, realm/character picks stay
its own); existing characters are left alone. @ permissions: all my characters on this BBS by default, just this
character on request (own wins, even 'none'), never another BBS's, nobody else gets anything (default deny); the
shared files survive several characters writing at once."""
import json, os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

if len(sys.argv) > 2 and sys.argv[1] == "--child":           # one of several characters granting at once
    root, who = sys.argv[2], sys.argv[3]
    from mudpilot import config, remoteperms, bbslist
    config.DATA_DIR = os.path.join(root, "data")
    config.SHARED_DIR = os.path.join(root, "shared")
    c = config.Settings(); c.save = lambda: None; c.host = "omniversebbs.com"; c.board = "Stock"
    for i in range(10):
        remoteperms.set_shared(c, f"{who}{i}", ["query"])
    for i in range(5):
        bbslist.put({"name": f"{who}-bbs{i}", "host": f"{who}{i}.example", "port": 23})
    sys.exit(0)

from mudpilot import config
root = tempfile.mkdtemp()
config.DATA_DIR = os.path.join(root, "data")
config.APP_STATE = os.path.join(config.DATA_DIR, "app.json")
config.PROFILES_DIR = os.path.join(config.DATA_DIR, "profiles")
config.BOARDS_DIR = os.path.join(config.DATA_DIR, "boards")
config.SHARED_DIR = os.path.join(root, "shared")
for b in ("Paradigm", "Stock"):                               # (a board counts once its map is there)
    os.makedirs(os.path.join(config.BOARDS_DIR, b), exist_ok=True)
    open(os.path.join(config.BOARDS_DIR, b, "world.db"), "wb").close()


def prof(folder, name, **kw):
    d = os.path.join(root, folder, "profiles"); os.makedirs(d, exist_ok=True)
    json.dump(kw, open(os.path.join(d, name + ".json"), "w"))


OMNI = [{"match": "Please make your selection:", "send": "m", "every": True},
        {"match": "(N)onstop, (Q)uit, or (C)ontinue?", "send": "q", "every": True}]
prof("data-omniv1", "omniv 1", host="omniversebbs.com", port=3237, board="Stock", my_name="Aa", logon_steps=OMNI)
prof("data-omniv2", "omniv 2", host="omniversebbs.com", port=3237, board="Stock", my_name="Bb", logon_steps=OMNI[:1])
prof("data-Mystic", "Mystic", host="omniversebbs.com", port=3237, board="Stock", my_name="Cc", logon_steps=OMNI)
prof("data", "Main", host="paramud.mudinfo.net", port=2323, board="Paradigm", my_name="Dd",
     logon_steps=[{"match": "Please enter your selection:", "send": "p", "every": True},
                  {"match": "Please select a realm:", "send": "2", "every": True}])
from mudpilot import bbslist, remoteperms
ok = True


def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)


def char(**kw):
    c = config.Settings(); c.save = lambda: None
    for k, v in kw.items():
        setattr(c, k, v)
    return c


# ---------------------------------------------------------------- one saved BBS, with its board
lst = bbslist.load()
check(f"one Omniverse entry for three characters ({[e['name'] for e in lst]})",
      [e["name"] for e in lst].count("Omniverse") == 1)
om = bbslist.find("Omniverse")
check(f"Omniverse plays the Stock board ({om.get('board')})", om.get("board") == "Stock")
check("board_for an old entry without one: from the characters on it",
      bbslist.board_for({"name": "x", "host": "omniversebbs.com"}) == "Stock")

# a new character that picks Omniverse (what Tank should have got: Paradigm's address with Omniverse's port)
new = char()
ch = bbslist.apply(new, om, link=True)
check(f"new character: Omniverse address, port, menus, board ({ch})",
      new.host == "omniversebbs.com" and new.port == 3237 and new.board == "Stock"
      and [s["match"] for s in new.logon_steps] == [s["match"] for s in OMNI] and new.bbs_name == "Omniverse")

# switching an existing (own-copy) character from Paradigm to Omniverse: the Paradigm menus go
para = char(host="paramud.mudinfo.net", port=2323, board="Paradigm",
            logon_steps=[{"match": "Please enter your selection:", "send": "p", "every": True},
                         {"match": "Please select a realm:", "send": "2", "every": True}])
ch = bbslist.apply(para, om)
check(f"switching BBS: old BBS's menu answers dropped, new ones in ({para.logon_steps})",
      [s["match"] for s in para.logon_steps] == [s["match"] for s in OMNI])
check("...and the board follows (Game Data, Players, paths)", para.board == "Stock" and "board" in ch)
check("...but it keeps its own copy (not following) unless asked", para.bbs_name == "")
check("board=False leaves the board alone",
      (lambda c: (bbslist.apply(c, om, board=False), c.board)[1])(char(board="Paradigm")) == "Paradigm")

# following: realm / character picks stay the character's own; a change to the BBS reaches it
fol = char(host="omniversebbs.com", port=3237, board="Stock",
           logon_steps=[{"match": "Please make your selection:", "send": "m^M", "every": True},
                        {"match": "Please select a character:", "send": "3", "every": True}])
bbslist.apply(fol, om, link=True)
check(f"following: the BBS's answers + its own character pick ({fol.logon_steps})",
      [s["send"] for s in fol.logon_steps] == ["m", "q", "3"])
own = char(host="omniversebbs.com", port=3237, board="Stock", logon_steps=list(OMNI))
e = dict(om, port=4000, logon_steps=OMNI + [{"match": "Hit any key", "send": "x", "every": True}])
bbslist.put(e)
ch = bbslist.sync(fol)
check(f"sync: a follower picks up the changed BBS ({ch})", fol.port == 4000 and fol.logon_steps[-2]["match"] == "Hit any key"
      and fol.logon_steps[-1]["send"] == "3")
check("sync: a character with its own copy is untouched", bbslist.sync(own) == [] and own.port == 3237
      and len(own.logon_steps) == 2)
check("put keeps the BBS's board", bbslist.find("Omniverse").get("board") == "Stock")
# a follower's own edit (Settings -> BBS) goes to the saved BBS for every character on it
fol.port = 3237
fol.logon_steps = [s for s in fol.logon_steps if s["match"] != "Hit any key"]
bbslist.save_from(fol, "Omniverse")
saved = bbslist.find("Omniverse")
check(f"save_from: port + menus back for everyone, character pick kept out ({saved['logon_steps']})",
      saved["port"] == 3237 and not any("character" in s["match"] for s in saved["logon_steps"])
      and saved.get("board") == "Stock")
fol2 = char(bbs_name="Omniverse", host="omniversebbs.com", port=4000)
bbslist.sync(fol2)
check("...and the next follower to connect gets it", fol2.port == 3237)
gone = char(bbs_name="Nowhere", host="h", port=1)
check("a follower whose BBS was removed keeps what it has", bbslist.sync(gone) == [] and gone.host == "h")
check("bbs_name is per character, not per config slot", "bbs_name" in config.Settings.CONFIG_SHARED)

# an existing profile loads unchanged (no migration): no bbs_name, its own host/port/steps
p = config.Settings()
check("existing characters: not following by default", p.bbs_name == "")

# ---------------------------------------------------------------- @ permissions for all my characters
a = char(host="omniversebbs.com", board="Stock", remote_players={"Old": ["query"]})
b = char(host="omniversebbs.com", board="Stock")
other_bbs = char(host="paramud.mudinfo.net", board="Stock")
check("default deny: nobody listed gets nothing", remoteperms.perms(b, "Stranger") == [])
remoteperms.grant(a, "Seath", ["query", "execute"], this_only=False)
check("granted on one character -> every character of mine on that BBS",
      set(remoteperms.perms(b, "seath")) == {"query", "execute"} and remoteperms.source(b, "Seath") == "mine")
check("...not on another BBS (a name there is someone else)", remoteperms.perms(other_bbs, "Seath") == [])
check("...and not in this character's own settings", "Seath" not in a.remote_players)
remoteperms.grant(a, "Hog", ["query"], this_only=True)
check("just this character", remoteperms.perms(a, "Hog") == ["query"] and remoteperms.perms(b, "Hog") == [])
remoteperms.grant(b, "Seath", [], this_only=True)
check("take a shared grant away on just this character", remoteperms.perms(b, "Seath") == []
      and remoteperms.perms(a, "Seath") and remoteperms.source(b, "Seath") == "char")
remoteperms.grant(b, "Seath", ["query", "execute"], this_only=False)
check("...give it back for everyone: own block dropped", remoteperms.perms(b, "Seath") and "Seath" not in b.remote_players)
remoteperms.grant(a, "Seath", [], this_only=False)
check("take away for all", remoteperms.perms(a, "Seath") == [] and remoteperms.perms(b, "Seath") == [])
check("existing per-character grants still count", remoteperms.perms(a, "Old") == ["query"])
moved = remoteperms.share_own(a)
check(f"share this character's list with all ({moved})", "Old" in moved and remoteperms.perms(b, "Old") == ["query"]
      and "Old" not in a.remote_players and "Hog" in moved)
nohost = char(host="", board="Stock")
check("no BBS address: only its own list (tests, fresh installs)", remoteperms.eff(nohost) == {})

# the remote handler goes by the merged list
from mudpilot.remote import RemoteControl as Remote


class FakeS:
    pass


r = Remote.__new__(Remote)
r.s = FakeS()
r.s.settings = b
r.s.state = FakeS(); r.s.state.party = {}
b.trust_my_characters = False
check("Remote.allowed: shared grant counts", r.allowed("Old", "query"))
check("Remote.allowed: stranger refused", not r.allowed("Stranger", "query"))

# ---------------------------------------------------------------- several characters writing at once
procs = [subprocess.Popen([sys.executable, os.path.abspath(__file__), "--child", root, w]) for w in "PQRSTU"]
for p in procs:
    p.wait()
remoteperms._cache.clear()       # (other characters' writes show within RECHECK seconds)
c = char(host="omniversebbs.com", board="Stock")
got = set(remoteperms.shared(c))
want = {f"{w}{i}" for w in "PQRSTU" for i in range(10)}
check(f"six characters granting at once: none lost ({len(want & got)}/{len(want)})", want <= got)
names = {e["name"] for e in bbslist.load()}
want = {f"{w}-bbs{i}" for w in "PQRSTU" for i in range(5)}
check(f"six characters saving BBSes at once: none lost ({len(want & names)}/{len(want)})", want <= names
      and "Omniverse" in names)
left = [f for f in os.listdir(root) if f.endswith(".tmp") or f.endswith(".lock")]
check(f"no temp / lock files left ({left})", not left)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
