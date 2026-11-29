"""0.8.227.12 (Dan: "i just kicked phrixas and deacon from the party and sent them back looping. Mudpilot was trying
to wait for deacon to come back... if i didn't uninvite him i'd like him to wait but it was clearly intentional").
'uninvite deac' → "Deacon has been removed from your followers." Then their @comeback is ignored, a fetch for them
stops, a portal 'bring through' left over for them is dropped, and 'no longer following' doesn't start a fetch —
until they follow you again or you invite them. Someone who just got left behind (not uninvited) is still fetched."""
import os, sys, time, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ["MUDPILOT_NO_RECORD"] = "1"
os.environ.setdefault("MUDPILOT_DATA_DIR", os.path.join(tempfile.gettempdir(), "mudpilot_test_uninvite"))
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.party_comeback = True
s = Session(st); s._no_log_file = True
logs = []; s.log = lambda m, *a, **k: logs.append(m)
sent = []
class T:
    connected = True
    def send_line(self, c): sent.append(c)
    def __getattr__(self, k): return lambda *a, **kw: None
s.telnet = T()
cb, b = s.comeback, s.bot
s.state.party = {"Miserable": {}, "Deacon": {}, "Phrixas": {}, "Revolution": {}}
s.state.candidates = [(17, 2400)]
# a portal 'bring through' left over from earlier, with Deacon in it (the 09:48 one that fired at 09:51)
b._bring = {"dest": None, "names": ["Deacon"], "t": time.time(), "from": None, "cmd": "pull lever", "broke": True,
            "typed": True}
# a fetch under way for Phrixas
cb.missing["Phrixas"] = {"t": time.time(), "why": "left behind"}
cb.fetch = {"name": "Phrixas", "phase": "asked", "room": None, "back": None, "t": time.time()}
for line in ["Phrixas has been removed from your followers.", "Deacon has been removed from your followers."]:
    cb.feed_line(line)
check("both remembered as uninvited", cb.is_dismissed("Phrixas") and cb.is_dismissed("deacon"))
check("the Phrixas fetch is over", cb.fetch is None and "Phrixas" not in cb.missing)
check("the leftover 'bring Deacon through' is gone", b._bring is None)
check("logged", any("you uninvited Deacon" in m for m in logs))
r = s.remote.c_comeback("Deacon", "")
check("Deacon's @comeback is ignored", r is None and cb.fetch is None and any("you uninvited them" in m for m in logs))
cb.feed_line("Deacon is no longer following you.")
check("'no longer following' for him starts nothing", cb.fetch is None and "Deacon" not in cb.missing)
check("_bring_to_comeback skips him", b._bring_to_comeback(["Deacon"]) is False and cb.fetch is None)
# someone else, not uninvited: still fetched as before
r = s.remote.c_comeback("Revolution", "")
check("a member you didn't uninvite: @comeback still fetches", cb.fetch and cb.fetch["name"] == "Revolution")
cb.fetch = None; cb.missing.clear()
# wanted again
cb.feed_line("Deacon started to follow you.")
check("following again: back to normal", not cb.is_dismissed("Deacon"))
s.send("invite phr")
check("you typed 'invite phr': Phrixas wanted again", not cb.is_dismissed("Phrixas"))
cb.dismiss("Phrixas")
s.send("invite phr", from_bot=True)
check("…but the bot's own invite doesn't undo it", cb.is_dismissed("Phrixas"))
# the party list drops them at once
from mudpilot.gamestate import PARTY_LEFT_RE
check("the party list's 'left' line covers a removal", PARTY_LEFT_RE.match("Deacon has been removed from your followers."))
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
