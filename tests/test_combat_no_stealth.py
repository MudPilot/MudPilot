"""(12-10) The Combat button: Fight → Sneak by → Run for a character that can sneak (any class — it goes by 'st''s
Stealth, a Nekojin mage has plenty); Fight ↔ Run (Combat off) for one whose Stealth is 0."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.app import App
ok = True
def check(n, c):
    global ok; ok &= bool(c); print(("PASS " if c else "FAIL ") + n)
class St: pass
class Fake:
    def __init__(self):
        self.s = type("S", (), {})()
        self.s.state = St(); self.s.settings = config.Settings()
        self.mode = "fight"; self.seq = []
    def combat_mode(self): return self.mode
    def set_combat_mode(self, m, why=""): self.mode = m; self.seq.append(m)
for name in ("can_sneak", "combat_cycle", "sneak_run_flip"):
    setattr(Fake, name, getattr(App, name))
a = Fake()
check("Stealth not seen yet: all three", a.can_sneak())
for _ in range(3): a.combat_cycle()
check(f"…Fight → Sneak by → Run → Fight ({a.seq})", a.seq == ["sneak", "run", "fight"])
a.s.state.stealth_read, a.s.state.stealth, a.s.state.stealth_max = True, 126, 126
check("Stealth 126 (a Nekojin mage): all three", a.can_sneak())
b = Fake(); b.s.state.stealth_read, b.s.state.stealth, b.s.state.stealth_max = True, 0, 0
check("Stealth 0: no Sneak by", not b.can_sneak() and b.s.settings.known_stealth == 0)
for _ in range(3): b.combat_cycle()
check(f"…Fight ↔ Run only ({b.seq})", b.seq == ["run", "fight", "run"])
b.mode = "sneak"; b.combat_cycle()
check("…a Sneak by left over goes to Fight", b.mode == "fight")
b.sneak_run_flip()
check("Alt+S without stealth: Combat off", b.mode == "run")
c = Fake(); c.s.settings.known_stealth = 0
check("remembered from before (not read yet this time): no Sneak by", not c.can_sneak())
c.s.state.stealth_read, c.s.state.stealth, c.s.state.stealth_max = True, 40, 40
check("…until it shows some Stealth", c.can_sneak() and c.s.settings.known_stealth == 40)
print("ALL PASS" if ok else "SOME FAILED"); sys.exit(0 if ok else 1)
