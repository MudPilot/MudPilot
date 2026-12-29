"""Report 12-29: Hands off on during auto-reconnects after a low-HP hang-up. A delayed 'Enter on the tick' waited (the
tick sits out with Hands off) so each login 'stalled' at the menu and re-logged every 105 s; then one try with the tick
unknown sent E at once, straight back into the monsters at 11% HP, and nothing acted. Hands off = never in by itself:
1. tick unknown (or Enter on tick off): E is held, not sent;
2. tick known: held too, and still held after the delay;
3. held at the menu on purpose is not a 'stalled login' (no reconnect loop);
4. Hands off off again: it goes in;
5. without Hands off nothing changed: E goes at once."""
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


def make(hands_off=True, delay=None):
    st = config.Settings(); st.save = lambda: None
    st.username, st.my_name = "grim1", "Grim"
    st.enter_realm_prompt, st.enter_realm_cmd, st.auto_enter_realm = "[PARADIGM]:", "E", True
    st.enter_on_tick = True
    st.auto_reconnect = True
    st.hands_off = hands_off
    s = Session(st); s.password = "secret"; s._no_log_file = True
    s.notify.send = lambda *a, **k: None
    s.on_alert = lambda *a, **k: None
    s.servertick.enter_delay = lambda: delay
    sent, logs = [], []
    s.telnet = T(sent)
    s.log = lambda m, *a, **k: logs.append(m)
    return s, st, sent, logs


def feed(s, text):
    s._line([(text, Style())])
    s.poll()


# --- 1. tick unknown: the trigger path used to send E at once
s, st, sent, logs = make(delay=None)
s.connect("x", 23)
feed(s, "[PARADIGM]: ")
for _ in range(5):
    s.poll()
check(f"Hands off, tick unknown: E not sent ({sent})", "E" not in sent)
check("…held, and it says so", s._enter_pending is not None and any("Hands off: at the realm menu" in m for m in logs))

# --- 2. tick known: held past the delay
s, st, sent, logs = make(delay=0.2)
s.connect("x", 23)
feed(s, "[PARADIGM]: ")
time.sleep(0.3)
for _ in range(5):
    s.poll()
check(f"Hands off, tick known: E not sent after the delay ({sent})", "E" not in sent)

# --- 3. held at the menu is not a stalled login
s._last_data_at = time.time() - 100
s._connected_at = time.time() - 100
s._user_sent_at = 0
s._quiet_line_tick()
check("held at the menu: no 'login stalled' reconnect",
      s.telnet.connected and not any("Stuck at the login" in m for m in logs))

# --- 4. Hands off off: in it goes
st.hands_off = False
for _ in range(3):
    s.poll()
check(f"Hands off switched off: E goes ({sent})", sent.count("E") == 1)

# --- 5. no Hands off: unchanged
s, st, sent, logs = make(hands_off=False, delay=None)
s.connect("x", 23)
feed(s, "[PARADIGM]: ")
check(f"no Hands off, tick unknown: E at once ({sent})", sent[-1:] == ["E"])
s, st, sent, logs = make(hands_off=False, delay=0.2)
s.connect("x", 23)
feed(s, "[PARADIGM]: ")
time.sleep(0.3)
s.poll()
check(f"no Hands off, tick known: E on the tick ({sent})", sent[-1:] == ["E"])
# a real stall (nothing held) still reconnects
s, st, sent, logs = make(hands_off=True, delay=None)
s.connect("x", 23)
s._last_data_at = time.time() - 100
s._connected_at = time.time() - 100
s._user_sent_at = 0
s._quiet_line_tick()
check("a login stuck before the menu still reconnects", any("Stuck at the login" in m for m in logs))

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
