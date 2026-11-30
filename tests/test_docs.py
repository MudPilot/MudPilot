"""README / setup guide vs the code (docs pass, 2026-11-30): every menu item, button and settings page the docs
send people to must exist in the UI, and names that were renamed or removed mustn't come back.
Prints PASS/FAIL lines, "ALL PASS", exit 0/1."""
import html
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def check(ok, what):
    global fails
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        fails += 1


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


code = "".join(read("mudpilot", n) for n in ("app.py", "gamedata.py", "windows.py", "pathbuilder.py", "remote.py"))
readme = read("README.md")
guide = ""
gp = os.path.join(ROOT, "MudPilot Setup Guide.docx")
if os.path.exists(gp):
    x = zipfile.ZipFile(gp).read("word/document.xml").decode("utf-8")
    guide = "\n".join(html.unescape("".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", p)))
                      for p in re.findall(r"<w:p[ >].*?</w:p>", x, re.S))

# labels the docs name: each must be in the code
LABELS = ["Import MME database (.mdb)…", "Import MegaMUD character (.ini)…", "Import MegaMUD paths folder…",
          "Start practice server (local)", "Data location…", "Open data folder", "New character…", "Connect…",
          "Save password in Windows Credential Manager", "■ Stop (Esc)", "⟳ Loop", " Goto", "Go to room",
          "Run loop", "More ▾", "Save last Go-to route as .mp…", "How?", "Not safe: this room",
          "Not safe: this whole area", "Mana regen ▾", "Ability-check rules…", "Keep mana regen up…", "Set target",
          "Add player", "Add as trusted (all)", "Logon steps", "Enter the realm at", "Room-number command",
          "Areas to avoid", "Room names containing", "Never walk through", "Check for needed keys/items",
          "Missing one? Go get it first", "No key and none to fetch? Walk anyway and pick/bash the door",
          "'par' frequency", "Rest / meditate commands (gear swaps)", "Hang up below", "Remote @ commands",
          "Help topics…", "Report a problem…", "Start here (my room)", "Route there", "Add command",
          "Use area spells when there are at least", "Switch below % of rated", "Character level",
          "Rename this config profile…", "Go to spawn", "Relearn current room", "No route — see the log"]
for lb in LABELS:
    check(lb in code or lb in read("mudpilot", "automation.py"), f"label exists in the code: {lb!r}")

for tab in ("Attack spells", "Health", "Bless", "Talk", "Combat", "Party", "Other", "BBS"):
    check(f'"{tab}"' in code.split("SETTINGS_TABS = (")[1].split(")")[0], f"Settings tab exists: {tab}")

# things the docs used to say that aren't true any more
STALE = ["Connection →", "Stop bot", "Character → New profile", "Remote** tab", "Remote tab",
         "Paths tab → Import folder", "Walk from here", "Run as loop", "from this chat", "danmc",
         "after 20 seconds", "+ up, − down", "auto-light/sneak/hide/search", "Party check every",
         "Everything lives next to the app", 'board "Main"']
for s in STALE:
    check(s not in readme, f"README doesn't say {s!r}")
    if guide:
        check(s not in guide, f"setup guide doesn't say {s!r}")

check("## If MudPilot won't walk where you want" in readme, "README has the Go to troubleshooting section")
if guide:
    check("If MudPilot won't walk where you want" in guide, "setup guide has the Go to troubleshooting section")

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
