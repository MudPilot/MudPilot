"""Login / reconnect hunt 2026-12-06 (bug_hunt/HUNT_1206_login_reconnect.md):
1. nothing automatic goes out at the BBS login / menus (a comeback search from before a drop sent 'pro' between the
   user name and the password prompt);
2. your own 'e' at the menu while 'Entering the realm on the tick' waits: no second 'e' from MudPilot (and yours
   right after ours isn't sent again) — once in, a second 'e' is a move east;
3. a line dropped with the train stats form up doesn't block the next login's triggers;
4. a hang-up (Alt+H / low HP) ends a comeback search — it would walk back to the room we got out of."""
import os, queue, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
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
    st.enter_realm_prompt, st.enter_realm_cmd, st.auto_enter_realm = "[PARADIGM]:", "e", True
    st.enter_on_tick = False
    s = Session(st); s.password = "secret"; s._no_log_file = True
    s.notify.send = lambda *a, **k: None
    sent, logs = [], []
    s.telnet = T(sent)
    s.log = lambda m, *a, **k: logs.append(m)
    return s, st, sent, logs


def feed(s, text):
    s._line([(text, Style())])
    s.poll()


def chase(s, phase="asked"):
    s.comeback.fetch = {"name": "Revolution", "phase": phase, "t": time.time() - 30, "room": None, "back": None}
    s.comeback.missing["Revolution"] = {"t": time.time() - 30, "why": "left behind"}
    s.comeback.__dict__.setdefault("last_seen", {})["revolution"] = ((12, 1799), time.time() - 30)


# --- 1. a comeback search alive at the login: only the user name and password go out
s, st, sent, logs = make()
s.connect("x", 23)
chase(s)
feed(s, 'Please enter your username or "new": ')
for _ in range(20):
    s.poll()
feed(s, "Please enter your password: ")
feed(s, "Please enter your selection: ")
for _ in range(20):
    s.poll()
check(f"login: only user name + password went out ({sent})", sent == ["miserable1", "secret"])
check("…and it says why once", sum("not in the realm yet" in m for m in logs) == 1)
feed(s, "[PARADIGM]: ")
check(f"enters the realm ({sent[-1:]})", sent[-1:] == ["e"])
feed(s, "Town Square")
feed(s, "Obvious exits: north, south")
feed(s, "[HP=100/MA=50]:")
check("in the realm", s._entered)
n = len(sent)
s.send("par", from_bot=True)
check(f"in the realm: automatic commands go out again ({sent[n:]})", sent[n:] == ["par"])

# --- 2a. you type 'e' while 'Entering the realm on the tick' waits: no second 'e'
s, st, sent, logs = make()
st.enter_on_tick = True
s.servertick.enter_delay = lambda: 1.0
s.connect("x", 23)
feed(s, "[PARADIGM]: ")
check(f"waiting for the tick ({s._enter_pending and s._enter_pending[1]})", s._enter_pending is not None and not sent)
s.send("e")                                   # you, at the menu
s._enter_pending = (time.time() - 1, "e") if s._enter_pending else None   # (the tick comes)
s.poll()
check(f"your 'e' only — the waiting one is off ({sent})", sent == ["e"])

# --- 2b. ours went first: your 'e' a moment later isn't sent (in the realm it walks east)
s, st, sent, logs = make()
st.enter_on_tick = True
s.servertick.enter_delay = lambda: 0.2
s.connect("x", 23)
feed(s, "[PARADIGM]: ")
time.sleep(0.25)
s.poll()
check(f"ours went on the tick ({sent})", sent == ["e"])
s.send("e")
check(f"your 'e' 0.1 s later isn't a second one ({sent})", sent == ["e"])
check("…and it says so", any("not sending a second" in m for m in logs))
s.send("h")
check(f"anything else you type at the menu goes ({sent})", sent == ["e", "h"])
s2, st2, sent2, _ = make()
s2.connect("x", 23)
s2.send("e")
check(f"no 'e' from us before: yours goes ({sent2})", sent2 == ["e"])

# --- 3. the line drops with the train stats form up: the next login still logs in
s, st, sent, logs = make()
s.connect("x", 23)
feed(s, "Town Square")
feed(s, "[HP=100/MA=50]:")
s.send("train stats", from_bot=True)
s.note_form_seen()
check("train stats: in the form", s.form_held() and not s._entered)
s.telnet.close()
s.poll()
del sent[:]
s.connect("x", 23)
feed(s, 'Please enter your username or "new": ')
feed(s, "Please enter your password: ")
check(f"after the drop the login goes through ({sent})", sent == ["miserable1", "secret"])

# --- 4. a hang-up ends a comeback search (Alt+H and a low-HP one)
s, st, sent, logs = make()
s.connect("x", 23)
feed(s, "Town Square")
feed(s, "[HP=100/MA=50]:")
chase(s)
s.hangup_now()
check("Alt+H: no search left", s.comeback.fetch is None and any("not going after Revolution" in m for m in logs))
s, st, sent, logs = make()
st.hangup_low_hp, st.no_hang = True, False
s.connect("x", 23)
feed(s, "Town Square")
feed(s, "[HP=100/MA=50]:")
chase(s)
s.safety.hangup("HP 40/755 below 25%")
check("low-HP hang-up: no search left", s.comeback.fetch is None)
s, st, sent, logs = make()
st.no_hang = True
s.connect("x", 23)
chase(s)
s.safety.hangup("HP 40/755 below 25%")
check("NoHang on (stayed in): the search goes on", s.comeback.fetch is not None)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
