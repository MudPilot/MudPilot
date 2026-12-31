"""Dan, 2026-12-08/09 (Miserable on Omniverse, Dark Cave): 'You attempt to cast starlight, but fail.' left him in the
dark — the retry 2 s later hit 'You have already cast a spell this round!' and then waited 20 s, and fights never
cast it at all. Now a fizzle or a refusal of our light retries next round, in fights too (with the attack put back),
and once we know how long it lasts it's renewed a little before it fades in rooms that need it."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.gamestate import RoomView
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
s = Session(st); s._no_log_file = True
sent = []
s.log = lambda *a, **k: None
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.send = lambda c, *a, **k: sent.append(c)
st.auto_light, st.light_cmd = True, "star"
b.spell_for_cast = lambda cmd: {"Name": "starlight"} if cmd == "star" else {"Name": "magic missile"}
b.slot_free = lambda: True
g.in_combat = False

def lit(ago):
    b._light_next = time.time() + 20 - ago
    b._lit_at = time.time() - ago

lit(0.2)
b.note_line("You attempt to cast starlight, but fail.")
check("starlight fizzled: free to retry next round, not in 20 s", b._light_next == 0)
check("…and the 'light ahead' 90 s wait is reset", not b._lit_at)

lit(0.2)
b.note_line("You attempt to cast magic missile, but fail.")
check("another spell fizzled: wait left alone", b._light_next - time.time() > 19)

lit(30)
b.note_line("You attempt to cast starlight, but fail.")
check("a fizzle long after the light was sent: left alone", b._lit_at and time.time() - b._lit_at > 29)

lit(0.5)
b._last_spell_cmd = "star"
b.note_line("You have already cast a spell this round!")
check("'already cast a spell this round' after our light: next round, not 20 s", b._light_next == 0)

# dark, in a fight: cast it and put the attack straight back
g.view = RoomView("(dark)", {"E"})
g.in_combat = True
b._light_next = 0
b._attack_cmd = ("bash cave worm", time.time() - 3)
sent.clear()
check("dark in a fight: lights up", b.misc_tick())
check(f"…starlight then the attack again ({sent})", sent[:2] == ["star", "bash cave worm"])
sent.clear()
b.note_line("You attempt to cast starlight, but fail.")
b.misc_tick()
check(f"…fizzled: tries again (round gate is slot_free) ({sent})", sent[:1] == ["star"])
b.slot_free = lambda: False
sent.clear()
b._light_next = 0
b.misc_tick()
check(f"…but never twice in a round ({sent})", "star" not in sent)
b.slot_free = lambda: True

# it takes: learn the room, learn how long it lasts, renew before it fades
sent.clear()
b.note_line("You cast starlight!")
check("cast took: no more tries for 20 s", b._light_next - time.time() > 19)
g.view = RoomView("Dark Cave", {"E"})
g.in_combat = False
b.misc_tick()
check(f"the room it lit is remembered ({getattr(b, '_light_names', None)})", "Dark Cave" in getattr(b, "_light_names", set()))
b._light_up_at = time.time() - 260
b.note_line("Your starlight spell fades away.")
check(f"learned how long it lasts ({getattr(b, '_light_secs', 0):.0f} s)", 255 < getattr(b, "_light_secs", 0) < 265)
b.note_line("You cast starlight!")
b._light_next = 0
sent.clear()
b.misc_tick()
check(f"fresh light: no renewal yet ({sent})", "star" not in sent)
b._light_up_at = time.time() - 250
b.misc_tick()
check(f"~10 s before it fades: NOT recast (a recast doesn't extend it — wasted mana) ({sent})", "star" not in sent)
b.note_line("Your starlight spell fades away.")
b._light_next = 0
b.misc_tick()
check(f"faded in a dark-cave room: put back up ({sent})", "star" in sent)
b._light_dark_at = 0                       # (a renewal, not lighting a dark room: no new room name to learn)
b.note_line("You cast starlight!")
b._light_next = 0
b.note_line("Your starlight spell fades away.")
g.view = RoomView("Sunny Meadow", {"E"})
sent.clear()
b.misc_tick()
check(f"…but not in a room that doesn't need it ({sent})", "star" not in sent)

# Dan, 12-30 (Omni): recasts while it's up don't extend it; timing it from the latest recast 'learned' 30-45 s
# and renewed it every 20 s (~800 casts a session)
g.view = RoomView("Dark Cave", {"E"})
b._light_secs = 340
b._light_up_at = 0
b.note_line("You cast starlight!")
first = b._light_up_at
b._light_up_at = first - 300
b.note_line("You cast starlight!")          # a recast 300 s in
check("a recast while it's up doesn't restart the clock", abs(b._light_up_at - (first - 300)) < 1)
b.note_line("Your starlight spell fades away.")
check(f"…so the fade 300 s after the first cast keeps ~300 s, not 0 ({b._light_secs:.0f})", 295 < b._light_secs < 305)
b._light_up_at = time.time() - 35
b._light_secs = 340
b._light_renew = False
b.note_line("Your starlight spell fades away.")
check(f"a fade 35 s after the cast isn't learned as its length ({b._light_secs:.0f})", b._light_secs == 340)

st.light_cmd = ""
lit(0.2)
b.note_line("You attempt to cast starlight, but fail.")
check("no light command: left alone", b._light_next - time.time() > 19)

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
