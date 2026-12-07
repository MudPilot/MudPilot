"""pve_live hunt, 2026-12-06 (Miserable PVE, 12-05 traces).
1. A bless refused with "You have already cast a spell this round!" counted as cast: the 'st' just after showed the
   OLD bless's few seconds left ("Learned armr lasts 17s at level 64"), so it was cast twice more within ~20 s.
   (05:03:24 armr, 09:43:38 chao, 10:21:33 armr, 22:15:52 armr, 22:48:11 blur.)
2. A bless that went up between an 'st' listing and the check 1.5 s later was taken as missing from the effects list:
   "'blur' isn't in your effects list — recasting" and a second blur 5 s after the first (~13 a day)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MUDPILOT_NO_RECORD"] = "1"
from mudpilot import config
from mudpilot.session import Session

real = time.time
clock = [real()]
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print(("PASS " if c else "FAIL ") + n)


def at(t):
    clock[0] = t


def fresh():
    st = config.Settings(); st.save = lambda: None; st.my_name = "Miserable"
    s = Session(st); s._no_log_file = True
    b = s.bot
    logs = []
    b.log = lambda m, *a, **k: logs.append(m)
    sent = []
    b.spell_for_cast = lambda c: {"Name": {"armr": "magic armour", "blur": "blur", "come": "comet"}.get(c, c)}
    b._cmd_spell = lambda cmd, w: ({"Name": w[0]} if w and w[0] in ("armr", "blur", "come", "mans") else None)
    s.send = lambda c, from_bot=False: sent.append(c)
    return s, b, st, logs, sent


ST = lambda secs: ["Name: Miserable Cunt                   Lives/CP:      7/0",
                   "Race: Gnome       Exp: 7611928354      Perception:    137",
                   f"You feel armoured! ({secs}s)"]

time.time = lambda: clock[0]
try:
    t0 = real()
    # ---- 1. 'already cast a spell this round' on a bless
    at(t0)
    s, b, st, logs, sent = fresh()
    armr = {"name": "armr", "cast": "armr", "on_msg": "You feel armoured!", "enabled": True}
    st.buffs = [armr]
    st.char_level = 64
    b._buff_cast["armr"] = t0 - 1
    for l in ST(382):
        b.note_line(l)
    check(f"a good cast learns the length ({b.learned_duration(armr)})", b.learned_duration(armr) == 383)
    # due recast with ~17 s of the old one left; the game refuses it
    at(t0 + 400)
    b._st_read = 0
    b._buff_cast["armr"] = t0 + 400
    b.send("armr")
    b.send("e")                                     # a step goes out before the answer
    at(t0 + 400.1)
    b.note_line("You have already cast a spell this round!")
    need, why = b.buff_status(armr)
    check(f"refused bless isn't up: recast ({need}, {why})", need is True)
    check("…and not before the next round", not b.slot_free())
    st.bless_st_timers = False
    b._last_spell_at = 0                            # (the round clock may think a new round started — the game knows)
    b._cast_block_until = t0 + 402.5
    at(t0 + 401.5)
    sent.clear(); n0 = len([1 for k in b._buff_cast])
    fired = b.buffs_tick([], False)
    check(f"bless loop waits out the game's 'already cast' ({fired}, {sent})", not fired and "armr" not in sent)
    at(t0 + 402.6)
    b.send("st")
    for l in ST(15):
        b.note_line(l)
    check(f"the st after it doesn't teach the old one's time left ({b.learned_duration(armr)})",
          b.learned_duration(armr) == 383)
    check("no 'Learned armr lasts 17s' line", not any("lasts 1" in m and "armr" in m for m in logs))

    # the refused spell was an attack sent after the bless: the bless went off — leave it alone
    at(t0 + 1000)
    s, b, st, logs, sent = fresh()
    st.buffs = [armr]
    b._buff_cast["armr"] = t0 + 1000
    b.send("armr")
    b.send("come crab")
    b.note_line("You have already cast a spell this round!")
    check(f"an attack's refusal leaves the bless up ({b.buff_status(armr)})",
          not b._buff_off.get("armr") and b._buff_cast["armr"] == t0 + 1000)
    # an old bless cast long before isn't blamed either
    s, b, st, logs, sent = fresh()
    st.buffs = [armr]
    b._buff_cast["armr"] = t0 + 1000
    b.send("armr")
    at(t0 + 1020)
    b.note_line("You have already cast a spell this round!")
    check("a refusal 20 s after the bless isn't its", not b._buff_off.get("armr"))

    # ---- 2. bless up after the 'st' listing isn't 'missing from the effects list'
    at(t0 + 2000)
    s, b, st, logs, sent = fresh()
    blur = {"name": "blur", "cast": "blur", "on_msg": "You are blurred!", "enabled": True}
    st.buffs = [armr, blur]
    b.x._stat_lists_effects = True
    b.x._bless_active["armr"] = t0 + 1900
    for l in ["Name: Miserable Cunt                   Lives/CP:      9/5",
              "Willpower: 60     Charm:   60          MagicRes:       82",
              "You feel armoured! (300s)"]:
        b.note_line(l)
    at(t0 + 2000.6)
    b.x.note_cast_buff("blur")                      # blur cast after the listing…
    at(t0 + 2001.4)
    b.note_line("You are blurred!")                 # …and up
    at(t0 + 2001.6)
    b.x.stat_block_tick()
    check("a bless that went up after the 'st' isn't marked worn off",
          not b._buff_off.get("blur") and "blur" in b.x._bless_active)
    check("no 'isn't in your effects list' line", not any("effects list" in m for m in logs))
    # a bless that really is gone still gets recast (pMUD rule kept)
    at(t0 + 3000)
    s, b, st, logs, sent = fresh()
    st.buffs = [armr, blur]
    b.x._stat_lists_effects = True
    b.x._bless_active["blur"] = t0 + 2900
    for l in ["Name: Miserable Cunt                   Lives/CP:      9/5",
              "Willpower: 60     Charm:   60          MagicRes:       82",
              "You feel armoured! (300s)"]:
        b.note_line(l)
    at(t0 + 3001.6)
    b.x.stat_block_tick()
    check("a bless the listing really lacks is still recast", b._buff_off.get("blur") is True)
finally:
    time.time = real
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
