"""Bug hunt 2026-12-20 (combat): a mid-fight heal / bless / light spell stops the attack the game was repeating, so
MudPilot sends the attack straight back ('mahe' + 'bash flaming mammoth'). The game answers '*Combat Off*' then
'*Combat Engaged*' — but the re-armed attack never stamped _attack_cmd, so that *Combat Off* was read as the END of
the fight: melee marked off, attack-last answers and aggro forgotten, and fight() sent the attack a second time a few
seconds later (*Combat Off* / *Engaged* again). Buddy 12-19 17:07 trace: 391 of 933 re-arms got a duplicate attack;
Dimebag (priest) 12-19/20: ~2,000."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session
st = config.Settings(); st.save = lambda: None; st.my_name = "Buddy"
st.heal_cmd = "mihe"; st.heal_pct = 80; st.major_heal_cmd = "mahe"; st.major_heal_pct = 60
st.heal_min_ma_fight = 0; st.heal_min_ma_rest = 0; st.party_heal = False; st.auto_combat = True
s = Session(st); s._no_log_file = True
class T:
    connected = True
    events = __import__("queue").Queue()
    def send_line(self, x): pass
    def close(self): self.connected = False
s.telnet = T()
sent = []
s.bot.send = lambda c, late_ok=False: sent.append(c)
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
b, g = s.bot, s.state
b.slot_free = lambda: True
b.early_in_round = lambda: True


def fighting():
    g.in_combat = True
    g.hp, g.max_hp, g.ma, g.max_ma = 600, 800, 200, 200      # 75%: a minor heal
    b._attack_cmd = ("bash flaming mammoth", time.time() - 10)   # our attack went out a while ago
    b._melee_on, b._melee_target = True, "flaming mammoth"
    b._cool.pop("heal", None)
    b._fight_over_at = 0
    sent.clear()


fighting()
healed = b.heal_tick()
check(f"mid-fight heal goes out with the attack re-armed ({sent})",
      healed and sent[:1] == ["mihe"] and "bash flaming mammoth" in sent)
b.note_line("*Combat Off*")                  # the heal stopped the repeating attack…
b.note_line("*Combat Engaged*")              # …and the re-armed one started it again
check("the heal's *Combat Off* isn't the end of the fight: still swinging", b._melee_on)
check("…at the same monster", b._melee_target == "flaming mammoth")
check("…and the fight isn't marked over", not b._fight_over_at)

# a light spell mid-fight re-arms the same way
fighting()
st.light_cmd = "illu"
b._light_send(time.time())
check(f"light spell mid-fight re-arms the attack ({sent})", sent == ["illu", "bash flaming mammoth"])
b.note_line("*Combat Off*")
check("the light's *Combat Off* isn't the end of the fight", b._melee_on and not b._fight_over_at)

# a mid-fight bless re-arms the same way
fighting()
st.buffs = [{"name": "mshi", "cast": "mshi", "enabled": True}]
b.buff_status = lambda bf: (True, "due")
b.may_cast = lambda gap=None: True
b.just_after_round = lambda secs=None: True
b._buff_cast.clear()
b.buffs_tick([("flaming mammoth", {"name": "flaming mammoth"})], True)
check(f"bless mid-fight re-arms the attack ({sent})", sent[-2:] == ["mshi", "bash flaming mammoth"])
b.note_line("*Combat Off*")
check("the bless's *Combat Off* isn't the end of the fight", b._melee_on and not b._fight_over_at)

# omni 12-20 01:59: HP 32/303 — safety's 'break' + 'sys goto sil', then 'mend' and the re-armed 'smash baby red
# dragon' in the same breath. Broken off = heal yes, attack back no
fighting()
g.hp = 100
s.safety._escape = {"t": time.time(), "room": None, "name": ""}
b.heal_tick()
check(f"escaping by sys goto: the heal goes out but the attack isn't put back ({sent})",
      any(c in ("mihe", "mahe") for c in sent) and "bash flaming mammoth" not in sent)
s.safety._escape = None
fighting()
b._break_at = time.time()
b._light_send(time.time())
check(f"just sent 'break': a light spell doesn't re-arm the attack ({sent})", sent == ["illu"])
b._break_at = 0

# a real end of the fight still ends it
fighting()
b.note_line("*Combat Off*")
check("a *Combat Off* with no re-send of ours still ends the fight", not b._melee_on and b._fight_over_at)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
