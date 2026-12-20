"""Hunt 12-20 safety_relog (omniv1 12-19 13:56, Tommy's low-HP relogs 12-18 21:02 / 23:56): Omniverse's screen pauses
took one answer too many, the extra 'N' picked the main menu's NETWORK entry, the learned logon step 'x' took it back to
the main menu — but the main menu's 'm' step had already fired on this connection, so the login sat 45 s for the
stuck-login check, dropped and logged in again (1-3 min each time, after a low-HP hang-up too). A logon step now
answers its menu again when another step brought it back: twice at most, not after you typed, not in the realm."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)

MAIN = "Main Menu (MAIN)\r\nMake your selection (N,T,D,O,H,M,L,B,? for help, or X to exit): "
NET = "Telnet / Rlogin (NETWORK)\r\nMake your selection (T,R,? for help, or X to exit): "


def make():
    st = config.Settings(); st.save = lambda: None
    st.logon_steps = [{"match": "Make your selection (N,T,D", "send": "m"},
                      {"match": "Make your selection (T,R,", "send": "x"}]
    st.answer_pagers = False
    s = Session(st); s._no_log_file = True
    sent = []
    class Sock:
        def sendall(self, b): sent.append(b.decode("cp437").rstrip("\r\n"))
        def shutdown(self, *a): pass
        def close(self): pass
    s.telnet.sock = Sock()
    s._connected_at = time.time() - 5
    def feed(txt):
        del sent[:]
        s.telnet.events.put(("data", txt))
        s.poll()
        s._idle_partial_tick(time.time() + 0.6)
        return list(sent)
    return s, feed


s, feed = make()
check("main menu -> m", feed(MAIN) == ["m"])
check("NETWORK menu (an extra N typed ahead) -> x", feed("N\r\n" + NET) == ["x"])
check("back at the main menu -> m again", feed("x\r\n" + MAIN) == ["m"])
check("…NETWORK again -> x again", feed("N\r\n" + NET) == ["x"])
check("…main menu once more -> m", feed("x\r\n" + MAIN) == ["m"])
feed("N\r\n" + NET)
check("…but not round and round: a third time it stops (the stuck-login check takes over)", feed("x\r\n" + MAIN) == [])

s, feed = make()
feed(MAIN)
check("the same menu shown again with no other step in between: not answered twice", feed("\r\n" + MAIN) == [])

s, feed = make()
feed(MAIN); feed("N\r\n" + NET)
s._user_sent_at = time.time()
check("you typed at the menus yourself: left to you", feed("x\r\n" + MAIN) == [])

s, feed = make()
feed(MAIN); feed("N\r\n" + NET)
s._connected_at = time.time() + 1            # a reconnect since: that connection's steps don't count
check("a step from an earlier connection doesn't make it answer again", not s._step_again("logon-0"))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
