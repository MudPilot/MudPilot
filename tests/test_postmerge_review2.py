"""Postmerge review 2026-12-06 (bug_hunt/HUNT_1206_postmerge_review2.md): a hang-up while the comeback walks to a member
(login_reconnect's end_chase) left Rego — and a restart's resume.json — on the Go to that member's room, with the loop
only in the dropped fetch. Rego walked back into the room we'd just got out of, and the loop was forgotten."""
import os, queue, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


class T:
    def __init__(self, sent):
        self.connected, self.events, self.sent = True, queue.Queue(), sent
    def send_line(self, x): self.sent.append(x)
    def send_raw(self, x): self.sent.append(x)
    def close(self):
        self.connected = False
        self.events.put(("closed", "disconnected"))
    def connect(self, h, p): self.connected = True
    def adopt(self, sk): self.connected = True


def make():
    st = config.Settings(); st.save = lambda: None
    st.username, st.my_name = "miserable1", "Miserable"
    s = Session(st); s.password = "secret"; s._no_log_file = True
    s.notify.send = lambda *a, **k: None
    sent, logs = [], []
    s.telnet = T(sent)
    s.log = lambda m, *a, **k: logs.append(m)
    s.connect("x", 23)
    for t in ("Town Square", "[HP=100/MA=50]:"):
        s._line([(t, Style())])
        s.poll()
    return s, st


def fetching(s, back, resume_before=None):
    b = s.bot
    gt = types.SimpleNamespace(title="Go to 12/1799", steps=[], filename="", is_loop=False, resolved=True)
    b.path, b.walking, b.loop, b.after_goto, b._goto_target = gt, True, False, None, (12, 1799)
    s.comeback.fetch = {"name": "Revolution", "phase": "going", "t": time.time(), "room": (12, 1799), "back": back,
                        "resume_before": resume_before}


loop = types.SimpleNamespace(title="Tidepool", steps=[], filename="Tidepool.mp", is_loop=True, resolved=True)
for how in ("Alt+H", "low-HP hang-up"):
    s, st = make()
    if how != "Alt+H":
        st.hangup_low_hp, st.no_hang = True, False
    fetching(s, (loop, True))
    s.hangup_now() if how == "Alt+H" else s.safety.hangup("HP 40/755 below 25%")
    r = s.bot.resume or {}
    check(f"{how} mid-comeback: Rego carries on with the loop, not the Go to the room we left ({r.get('target')}, "
          f"{getattr(r.get('path'), 'title', None)})", not r.get("target") and r.get("path") is loop and r.get("loop"))
# the comeback was on the way somewhere else (a Go to and what came after it)
s, st = make()
fetching(s, ("goto", (13, 420), loop))
s.hangup_now()
r = s.bot.resume or {}
check(f"Alt+H, comeback from a Go to: Rego carries on to 13/420 then the loop ({r.get('target')})",
      r.get("target") == (13, 420) and r.get("after") is loop)
# stopped before the comeback set off: Rego goes back to what it carried on with then
s, st = make()
before = {"path": loop, "loop": True, "after": None, "target": None}
fetching(s, None, resume_before=before)
s.hangup_now()
check("Alt+H, nothing to go back to: Rego is what it was before the comeback", s.bot.resume is before)
# a hang-up with no comeback walking: Rego untouched
s, st = make()
gt = types.SimpleNamespace(title="Go to 9/100", steps=[], filename="", is_loop=False, resolved=True)
s.bot.path, s.bot.walking, s.bot.loop, s.bot.after_goto, s.bot._goto_target = gt, True, False, None, (9, 100)
s.hangup_now()
check("Alt+H on your own Go to: Rego still carries on with it", (s.bot.resume or {}).get("target") == (9, 100))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
