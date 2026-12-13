"""Remote @command layer (bug hunt 2026-12-06, remote_cmds):
1. a refusal to a gang-wide '@where' (Tomoe, 12-05 21:14) went to the whole gang on gangpath — both MudPilots in the
   gang answered 'bg {command invalid or not allowed}'. Refusals now go only to the one who asked, by telepath.
2. '--- Telepath Not Sent ---' resends the telepath 2 s later — but the 8 s party-command repeat filter dropped the
   resend of '/X @where', '/X @join', '/X @do ...' (the log said 'sending it again', nothing went)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
st.remote_enabled = True
st.remote_channels = {"telepath": True, "say": True, "gangpath": True, "broadcast": False}
st.remote_players = {"Revolution": ["query", "location"]}
st.remote_warn_denied = True
s = Session(st); s._no_log_file = True
sent = []
class FakeTel:
    connected = True
    def send_line(self, x): sent.append(x)
    events = __import__("queue").Queue()
    def close(self): pass
s.telnet = FakeTel()
def feed(*lines):
    for l in lines: s._line([(l, Style())])

# 1. gang roll call from someone not on the Remote tab
sent.clear(); feed("Tomoe gangpaths: @where")
check(f"gang '@where' from a stranger: nothing on gangpath ({sent})", not any(c.startswith("bg ") for c in sent))
check(f"...the refusal goes to Tomoe alone ({sent})", any(c.startswith("/Tomoe {") for c in sent))
sent.clear(); s.remote._denied_at = {}; feed("Tomoe gangpaths: @frobnicate")
check(f"unknown gang @command from a stranger: nothing on gangpath ({sent})", not any(c.startswith("bg ") for c in sent))
# a friend's gang query is still answered on gangpath (MegaMUD's way)
sent.clear(); feed("Revolution gangpaths: @version")
check(f"a friend's gang @version is answered on gangpath ({sent})", any(c.startswith("bg {MudPilot") for c in sent))
# a refused telepath still gets its telepath answer
sent.clear(); s.remote._denied_at = {}; feed("Tomoe telepaths: @where")
check(f"refused telepath -> telepath refusal ({sent})", any(c.startswith("/Tomoe {") for c in sent))

# 2. a telepath the game didn't deliver is sent again — even a party command the repeat filter knows
b = s.bot
s._tp_open = []      # (the refusals above never got their '--- Telepath Sent ---' line here; in the game they do)
sent.clear(); s.send("/Revolution @where", from_bot=True)
check(f"first @where goes ({sent})", sent == ["/Revolution @where"])
feed("--- Telepath Not Sent ---")
check("resend queued", getattr(b, "_tp_resend", None) is not None)
b._tp_resend = (b._tp_resend[0], time.time() - 0.1)
sent.clear()
try:
    b.tick()
except Exception as e:
    print("(tick raised after the resend:", e, ")")
check(f"...and the resend really goes out ({sent})", "/Revolution @where" in sent)
# the repeat filter itself still works for a plain repeat
sent.clear(); s.send("/Revolution @join", from_bot=True); s.send("/Revolution @join", from_bot=True)
check(f"plain repeat within 8 s still dropped ({sent})", sent.count("/Revolution @join") == 1)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
