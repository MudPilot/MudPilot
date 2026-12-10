"""Dan, 2026-12-09 (Dimebag): a held/stuck Enter sent ~30 looks a second — 'Why don't you slow down…' / 'You are
typing too quickly - command ignored' mid-fight. Empty Enters from the command line: at most one per 0.25 s."""
import os, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot.app import App
sent = []
class Entry:
    def __init__(self): self.v = ""
    def get(self): return self.v
    def delete(self, a, b): self.v = ""
st = types.SimpleNamespace(afk=False, input_cancels_afk=False, command_splitter=";", aliases=None)
stub = types.SimpleNamespace(entry=Entry(), history=[], hist_i=0, ENTER_REPEAT_SECS=App.ENTER_REPEAT_SECS,
                             s=types.SimpleNamespace(settings=st, telnet=types.SimpleNamespace(connected=True),
                                                     send=lambda c: sent.append(c)))
stub.send_typed = lambda c: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
for _ in range(30):
    App.on_enter(stub)
check(f"30 repeats in a burst: one look ({len(sent)})", len(sent) == 1)
time.sleep(0.3)
App.on_enter(stub)
check(f"a quarter second later: another ({len(sent)})", len(sent) == 2)
stub.entry.v = "turn sk"
App.on_enter(stub)
stub.entry.v = "turn sk"
App.on_enter(stub)
check(f"typed commands are never dropped ({sent[-2:]})", sent[-2:] == ["turn sk", "turn sk"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
