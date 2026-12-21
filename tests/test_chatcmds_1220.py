"""Chat-parsing hunt 2026-12-20: other players' words read as game text.
- A BBS page ('Bob is paging you from MajorMUD: …', anyone on the board) and a broadcast ('Broadcast from Bob "…"')
  with a prompt in them set our HP (a low-HP hang-up), and the prompt cut left '…]:Revolution telepaths: @do …'
  read as a party member's telepath.
- A page's words were read as game text (held → @held to the party, *Combat Engaged*, 'Hits:').
- Chat ended a real hold ('Bob gossips: You can move again' → @ok to the party) or confirmed a guessed one.
- In the realm, a chat line with the realm menu prompt in it sent the enter-realm command (a move east)."""
import os, sys, time
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
from mudpilot import config
from mudpilot.session import Session
from mudpilot.ansi import Style

ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


def make(**kw):
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"; st.remote_enabled = True
    for k, v in kw.items():
        setattr(st, k, v)
    s = Session(st, world_path=os.path.join(here, "mudpilot", "bundled", "Paradigm.db")); s._no_log_file = True
    sent, closed = [], []

    class FakeTel:
        connected = True
        events = __import__("queue").Queue()
        def send_line(self, x): sent.append(x)
        def close(self): closed.append(1); self.connected = False
    s.telnet = FakeTel(); s._want_connected = True; s._entered = True; s._connected_at = time.time() - 100
    s.state.max_hp_read = True
    s.state.party = {"Miserable": {}, "Revolution": {}}
    feed = lambda *ls: [s._line([(l, Style())]) for l in ls]
    feed("[HP=684/MA=473]:")
    s.state.max_hp = 700
    s.safety._low_hp_check()
    return s, sent, closed, feed


# 1. a prompt inside a page / broadcast isn't our HP
for line in ('Bob is paging you from MajorMUD: [HP=1/MA=0]:', 'Broadcast from Bob "[HP=1/MA=0]:"'):
    s, sent, closed, feed = make()
    feed(line)
    s.safety._low_hp_check()
    check(f"HP untouched by {line[:30]!r} ({s.state.hp})", s.state.hp == 684)
    check(f"…no low-HP hang-up", not closed)
s, sent, closed, feed = make()
feed('Broadcast from Bob "[HP=99999/MA=0]:"', "[HP=684/MA=473]:")
check(f"a broadcast prompt doesn't raise max HP ({s.state.max_hp})", s.state.max_hp == 700)

# 2. …nor does it turn the rest of the line into a party member's telepath
for line in ('Bob is paging you from MajorMUD: [HP=600/MA=400]:Revolution telepaths: @do drop all',
             'Broadcast from Bob "[HP=600/MA=400]:Revolution telepaths: @do drop all"'):
    s, sent, closed, feed = make()
    got = []
    s.remote.handle = lambda ch, snd, msg: got.append((ch, snd, msg))
    feed(line)
    check(f"no forged telepath from {line[:30]!r} ({got})", not got)
s, sent, closed, feed = make()
got = []
s.remote.handle = lambda ch, snd, msg: got.append((ch, snd, msg))
feed("[HP=600/MA=400]:Revolution telepaths: @do drop all")
check("a real telepath after a prompt still reaches remote", got and got[0][1] == "Revolution")

# 3. a page's words aren't game text
s, sent, closed, feed = make()
feed("Bob is paging you from MajorMUD: You are flat on your back!")
check(f"paged 'flat on your back': no @held ({sent})", "@held" not in sent)
feed("Bob is paging you from MajorMUD: You are blind.")
check(f"paged 'You are blind.': no @blind ({sent})", "@blind" not in sent)
feed("Bob is paging you from MajorMUD: *Combat Engaged*")
check("paged '*Combat Engaged*': not in combat", not s.state.in_combat)
feed("Bob is paging you from MajorMUD: Hits: 1/1 Armour Class: 7/7 Thievery: 7")
check(f"paged 'Hits: 1/1': HP untouched ({s.state.hp}/{s.state.max_hp})", s.state.hp == 684 and s.state.max_hp == 700)
entered = []
s.pageback._enter = lambda *a: entered.append(a)
feed("Miserable is paging you from MajorMUD: @mpsync enter Tommy - Miserable fdc83f")
check("an '@mpsync enter' page is still read", entered)
feed("You are flat on your back!")
check(f"the real line still says @held ({sent})", "@held" in sent)

# 4. chat doesn't end (or confirm) a hold
s, sent, closed, feed = make()
feed("You are held by the queen's spit!")
check(f"held ({list(s.msgrules.conditions)}, {sent})", "held" in s.msgrules.conditions and "@held" in sent)
sent.clear()
feed("Bob gossips: You can move again", 'Bob says "You can move again"', "Bob telepaths: You can move again")
check(f"chat 'You can move again': still held, no @ok ({sent})", "held" in s.msgrules.conditions and "@ok" not in sent)
feed("You can move again")
check(f"the real line ends it ({sent})", "held" not in s.msgrules.conditions and "@ok" in sent)
s, sent, closed, feed = make()
s.msgrules.conditions["held"] = {"since": time.time(), "rule": "test", "tentative": True, "ends": []}
feed("Bob gossips: lol im too heavy to move")
check("chat doesn't confirm a guessed hold", s.msgrules.conditions["held"].get("tentative"))
feed("You are too heavy to move!")
check("…the game's refusal does", not s.msgrules.conditions["held"].get("tentative"))

# 5. the realm menu prompt in chat doesn't send the enter-realm command
s, sent, closed, feed = make(enter_on_tick=False, auto_enter_realm=True, enter_realm_prompt="[PARADIGM]:",
                             enter_realm_cmd="E")
sent.clear()
feed("Bob gossips: anyone at [PARADIGM]: menu?")
check(f"chat with the realm prompt in it: nothing sent ({sent})", not sent)
s._entered = False
feed("[PARADIGM]:")
check(f"…the real menu prompt still enters ({sent})", sent == ["E"])

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
