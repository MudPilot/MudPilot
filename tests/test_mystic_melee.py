"""Dan, 2026-12-17: Tommy Chong (Mystic) backstabbed a carrion crawler for 73 and then sat on the realm's own swing
— "his crits are for 14-25 they're usually 50-70". 'pu' is the Mystic's punch and costs no kai, but with a plain
melee command set, the follow-up after a backstab is skipped as pointless (_opening_attack), so nothing went out.

MudPilot now says so once. Mystic only — the other classes' commands are not guessed at."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mudpilot import config
from mudpilot.session import Session

st = config.Settings(); st.save = lambda: None; st.my_name = "Tommy"
s = Session(st); s._no_log_file = True
logs = []
_log = s.log
s.log = lambda m, *a, **k: logs.append(str(m)) or _log(m, *a, **k)
b = s.bot
ok = True


def check(name, cond):
    global ok
    ok &= bool(cond)
    print(("PASS " if cond else "FAIL ") + name)


def said():
    return [m for m in logs if "Mystic" in m and "melee attack command" in m]


# --- a Mystic on the default command: said once ----------------------------
b._myst_hint_said = False
s.state.char_class = "Mystic"
st.attack_cmd = "a {target}"
logs.clear()
b.mystic_melee_hint()
check(f"a Mystic on 'a {{target}}' is told ({len(said())})", len(said()) == 1)
check("…and told which setting", any("Melee attack command" in m for m in said()))
check("…and told the command to use", any("pu {target}" in m for m in said()))
check("…and that it costs no kai", any("no kai" in m for m in said()))

b.mystic_melee_hint()
b.mystic_melee_hint()
check(f"not said again ({len(said())})", len(said()) == 1)

# --- already set to something of their own: nothing ------------------------
for cmd in ("pu {target}", "punch {target}", "jumpkick {target}"):
    b._myst_hint_said = False
    st.attack_cmd = cmd
    logs.clear()
    b.mystic_melee_hint()
    check(f"'{cmd}' set already: nothing said", not said())

# --- every other class: nothing, whatever the command ----------------------
for cls in ("Ranger", "Priest", "Warrior", "Monk", "Ninja", "Mage", ""):
    b._myst_hint_said = False
    s.state.char_class = cls
    st.attack_cmd = "a {target}"
    logs.clear()
    b.mystic_melee_hint()
    check(f"a {cls or '(unknown class)'} is left alone", not said())

# --- the other plain attacks count as default too --------------------------
s.state.char_class = "mystic"          # (lower case: the class comes off the party line as typed)
for cmd in ("a {target}", "attack {target}", "kill {target}", "k {target}"):
    b._myst_hint_said = False
    st.attack_cmd = cmd
    logs.clear()
    b.mystic_melee_hint()
    check(f"'{cmd}' counts as the default and is flagged", len(said()) == 1)

# --- it only talks; it never changes the setting ---------------------------
b._myst_hint_said = False
st.attack_cmd = "a {target}"
b.mystic_melee_hint()
check(f"the setting is left alone ({st.attack_cmd})", st.attack_cmd == "a {target}")

# --- an empty command is nobody's business ---------------------------------
b._myst_hint_said = False
st.attack_cmd = ""
logs.clear()
b.mystic_melee_hint()
check("an empty melee command: nothing said", not said())

print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
