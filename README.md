# MudPilot

A MegaMUD-style client for MajorMUD with MME (MajorMUD Explorer) built in. It always knows your exact map/room number, walks MegaMUD paths and loops, fights, casts the right spell for each mob, keeps your bless spells up, rests, and loots.

**Download:** most players want the ready-to-run build: grab the latest zip from [Releases](https://github.com/MudPilot/MudPilot/releases/latest), unzip anywhere and run `MudPilot.exe`. To update, drop the new zip in your Downloads folder and restart MudPilot. On Linux, take the `-linux.zip` and run `MudPilot`. **On a Mac**, take the `-mac-arm64.zip` (Apple Silicon) or `-mac-x64.zip`, and see [MAC.md](MAC.md) for the first launch. This repository is the full source (GPL-3.0): see **Setup (Windows)** below to run it from Python.

Questions and bug reports: the MudPilot Discord, #bug-reports. Or use **Report a problem** inside MudPilot.

## Credits

Big thanks to **syntax53** for **MajorMUD Explorer (MME)** ([github.com/syntax53/MMUD-Explorer](https://github.com/syntax53/MMUD-Explorer)). MudPilot's map, room, monster, item, shop and spell data come from MME's databases, and many of its game calculations (spell and melee damage, who can use an item, which spells a class learns, the exp tables, the monster attack simulator) are worked the way MME works them. Used with his blessing.

Thanks also to **Phrixas** for **pMUD**. Several of MudPilot's features were designed after studying how pMUD does them: the Go to walker, the gather rules for info commands, @spawn boss timers, area-spell safety, Enter on Tick, NoHang, the stall watchdog, room reports, the walked routes for puzzle areas, and the debug bundle. One file comes straight from pMUD: `mudpilot/bundled/megamud_messages.md` (pMUD's MegaMUD messages import, with its decoding of the flag bits). Used with his blessing.

Thanks to **Tehshortbus** for **MudPlay** ([github.com/Tehshortbus/MudPlay](https://github.com/Tehshortbus/MudPlay), MIT licence). Several of MudPilot's features were built after studying MudPlay: auto-train, the spell-scroll errand, carried lights for dark rooms, Camp lairs, hang-up item pickup, item charge counts, the step-by-step guides and chest offload. Some of its formulas were ported: shop prices, training cost, spell usability and stat breaks. Its notes on how MajorMUD really behaves helped find and fix bugs. MudPlay's copyright and MIT licence notice are in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).

MudPilot ships **truststore** by Seth Michael Larson (MIT licence, `mudpilot/_vendor/truststore/LICENSE`) so update checks and reports use your operating system's own certificate check.

## License

MudPilot is free software under the **GNU General Public License v3.0**; see [LICENSE](LICENSE). You may use, change and share it, and anything you share that's built on it must be released under the GPL too. MajorMUD is a registered trademark of its owners; MudPilot is a fan-made client and isn't affiliated with them.

The full setup guide with screenshots is **MudPilot Setup Guide.pdf** in this folder (an editable Word copy is next to it). Help → Setup guide opens it.

## Setup (Windows)

1. Install Python 3.10 or newer from python.org (tick **Add python.exe to PATH**).
2. Double-click **MudPilot.bat**. The first run sets itself up (about a minute) and puts a MudPilot shortcut on your desktop; after that it just opens.
3. The first time, MudPilot asks where to keep your characters (`Documents\MudPilot` unless you pick another folder). **File → Data location…** changes it later.

## First run

1. MudPilot comes with the **Paradigm** and **Stock** MME data, so on those boards there's nothing to import. For any other board: **File → Import MME database (.mdb)…** and pick your MME data file (e.g. `data-v1.11p.mdb`, or the one for your board). Takes a few seconds. Re-import any time your board's data changes.
2. **Character → Import MegaMUD character (.ini)…** and pick your character file from `MegaMUD\Chars`. You'll see every setting it found and what it maps to; untick anything you don't want. Unrecognised settings are kept with the profile.
3. **File → Import MegaMUD paths folder…** and pick your MegaMUD folder (e.g. `C:\MegaMUD\Chars\All` or `Default`). Every `.mp` path and loop is copied in and matched step by step to MME map/room numbers.
4. **☎ Connect** (or **File → Connect…**), enter the BBS host, port, User-ID and password. Tick **Save password in Windows Credential Manager** to keep it there (never in a plain file). Login prompts are answered automatically; for a BBS menu in the way, add a line under Settings → BBS → **Logon steps** (Paradigm has a ready-made button).

Want to try it without risking a character? **File → Start practice server (local)** runs a local MajorMUD look-alike built from your MME data.

## More than one BBS

MME data belongs to a **board**, and each character plays on one board (the **Board** picker next to **Character**). When you import an MME file you choose which board it's for; give it a new name for a different BBS. Each board keeps its own MME data, MegaMUD paths and boss timers, and switching characters switches boards automatically. A new character starts on the board "Paradigm"; "Stock" is there too.

## For MegaMUD users

| MegaMUD | MudPilot |
|---|---|
| Keypad movement, Enter to look | Same (numpad 8/2/4/6/7/9/1/3, 0 up, . down, 5 look, + rest) |
| Esc / Stop | Esc or **■ Stop (Esc)** |
| Auto-combat / Auto-rest / Auto-get toggles | The quick buttons under the top bar (green = on) |
| Paths & loops (`.mp`) | **⟳ Loop** button, or the **Paths** tab → Loops / Paths → Run loop / Run path (walks to the start first if you're not on it) |
| Go to room | **Goto** button, or **Paths → Go to room**: type a name or `map/room`, or double-click a room on the map |
| Attack spell / secondary | Settings → **Basic** (and Advanced → **Combat**): picked automatically from the spells you know (or list your own) |
| Pre-attack / multi-attack spell | Settings → **Basic**: Area spell + "Use area spells at N or more"; Advanced → **Combat** → Attack spells: Opening spell |
| Bless spells | Settings → Advanced → **Blesses** |
| Run / heal / rest HP & mana % | Settings → **Basic** (and Advanced → **Healing & resting**) |

A Go to route can be saved as a normal MegaMUD `.mp` file: Paths → **More ▾ → Save last Go-to route as .mp…**.

## How location tracking works

Every move is followed through MME's exit map, so the room number comes from where you actually walked, not from guessing by name (MajorMUD has 900+ rooms called "Stone Tunnel"). If you get teleported, flee, or die, it re-finds you from the room name and exits, preferring rooms near where you were, and narrows it down with your next moves. If a path ever drifts, it resyncs to the matching step or routes itself back onto the path.

## Combat rules

- **Attack only if mobs ≥ / ≤**: engage only when the room has between those numbers of attackable mobs; otherwise it keeps walking. If something attacks you anyway it fights back (can be turned off).
- **Automatic spells**: after login it types `spells` and reads every spell the character knows; no spell list to set up. It casts the strongest one that works on the mob (area spells scored on every mob in the room), skipping any that would do under 75% of their rated damage, e.g. fire on a 50% rfir mob. Spells the game refuses are dropped for the session.
- **Spell switching**: for each mob it calculates every attack spell's damage using MME's own formula (magic resist, anti-magic, full-resist chance, undead-only, and rcol/rfir/rsto/rlit/rwat). Any spell doing less than 75% of its rated damage on that mob is skipped, so a 50% rfir mob won't get fireballed. It also records the real damage you deal and uses that once it has a few hits. Settings → **Combat** shows the live comparison for mobs in your room (and holds Character level and the 75% "Skip resisted spells under").
- Ignore 0-exp mobs (shopkeepers), never-attack list, only-attack list.

## Bless spells and ability checks

Settings → Advanced → **Blesses** has MegaMUD's ten bless slots (Secs 0 = recast just before the spell's MME duration runs out). **Ability-check rules…** under My blesses holds the rules below. Each rule is one of:

- **Check command + ability** (e.g. `abil 145`, ability `145`, read from `spells`): reads that line of the reply (`granted:` / `worn:` / `spells:`) and recasts when it's off target. No `spells:` line means the spell isn't up.

**Mana regen (flux / ntap / nity):** use **Mana regen ▾** in Ability-check rules (or **Keep mana regen up…** on the Heal & rest tab) for a ready-made rule. These spells roll a random ManaRegen value each cast and a recast replaces the old roll, so the bot rerolls until the spells line reaches your target. The editor shows each spell's possible range at your level (set Character level on the Combat tab) and warns if a target can't be reached (serenity tops out around +69 at level 38). Two guardrails: it stops after *Max casts in a row* (default 8) and retries later, and it won't cast below *Don't cast below MA %* (default 25).
- **Ability name** from a general command (e.g. `Spellcasting` from `abil`).
- **Recast every N seconds**, and/or a **wear-off text** that triggers an immediate recast.

Checks never interrupt a fight unless you tick "allowed during combat".

## Remote @commands (MegaMUD compatible)

Party members and friends can control you with the same @commands MegaMUD uses, by telepath (`/You @health`), say, gangpath, or broadcast (broadcast is off by default). Replies go back MegaMUD-style in braces, e.g. `{HP=650/650,MA=394/400, Meditating}`.

Supported: `@health @exp @level @status @lives @where @path @who @inventory (@inv) @what @wealth @enc @have @version @help @do @goto @loop @stop @rego @auto-all @auto-combat @auto-nuke @auto-heal @auto-rest @auto-bless @auto-light @auto-cash @auto-get @auto-sneak @auto-hide @auto-search @settings @reset @invite @join @wait @ok @waiting @panic @party @comeback @divert @hangup @relog`, plus MudPilot extras such as `@timer [boss]` and `@bless [spell target]` (e.g. `@bless ntap 150`). **Help → Remote @ commands** lists every one with an example. Not yet: `@share`.

Security works like MegaMUD's: nobody can control you unless you add them on Settings → Advanced → **Talk & remote** and tick what they may do. `@do` and `@hangup` ask for confirmation before you grant them. Party members can always use `@wait/@ok/@comeback`. Anything containing "suicide" or "reroll" is ignored no matter who sends it, and a flood guard caps replies.

## Windows (like MegaMUD)

**Window** menu: **Experience chart** (exp over the session, exp/hr, time to level), **Session statistics** (exp, kills, time fighting/resting/walking, kills by monster), **Conversations** (chat in its own window) and **Inventory calculator** (best armour per slot for AC, DR, mana regen, max mana, HP, spellcasting or a resist, using the board's MME items and MME's own class/race/level/armour rules, compared with what you're wearing, with where to get each piece). **Options** jumps to each settings page; **Help → Setup guide** opens the guide and **Help → Help topics…** (F1) answers most questions.

The calculator has **Armour** and **Weapons** pages. Weapons are ranked by damage per round with MME's combat formula (swings from level/class/agility/encumbrance/strength, crits, quick-and-deadly), optionally against a chosen mob's AC, DR and dodge.

**More windows:** **CP / Exp calculator** (MME's exp tables for any class/race — total exp per level, exp for the next level and hours at your current rate — plus a CP planner: what a set of stats costs and the level you need), **Spell book** (every spell you know with level, mana, single/area, element, damage at your level and damage per mana) and **Game Data** (Options → Game Data, Alt+D): Players, Monsters, Items, Spells, Rooms (search, go there, "I'm here", relearn the current room), Paths (search by name or room) and Macros.

## PvP safety

Settings → Basic → **Safety** and Advanced → **Safety & PvP** (and the **PvP / Users / Listen** toolbar buttons):

- **Alt+H hangs up instantly** — no prompt — and stays off.
- Hang up when a player attacks you (on by default).
- Hang up when HP drops below a % (on, 25% by default; set on the Heal & rest tab).
- Hang up when a player you marked **Enemy** shows up, or optionally when **any** player shows up. Your party, Friends, Talk-tab players and the "never for these players" list are ignored.
- Stay offline for N minutes after a hang-up (0 = until you press Connect).
- **Listen:** on "You hear movement to the northeast" MudPilot looks northeast, then ignores that direction for 3 s (settable) so a chasing pile of mobs doesn't cause five looks. Looking doesn't move you, doesn't start a fight, and doesn't confuse room tracking.

## Heal & rest tab extras

- **Hang up below N%** (on, 25%).
- **Rest / meditate gear** (Settings → Healing & resting → Regen spells & gear: **Rest: send … before / … after**, **Meditate: send …**): Pre-rest / Post-rest / Pre-med / Post-med, as in MegaMUD. `^M` separates commands, e.g. `eq sparkling ring^Mremove platinum ring`. The "pre" commands go out just before rest/meditate; the "post" commands go out as soon as resting ends for any reason (topped up, a mob arrives, combat), before MudPilot moves or fights. Imported from a MegaMUD .ini when present.
- In a party, `par` goes out every 5 s (Settings → Party → Keeping in touch, **Check the party ('par') every**) so **Window → Party** (Alt+P) shows everyone's health and mana bars, MegaMUD-style. The box can stay on top.

## Combat spells

On the **Combat** tab: automatic spell picking, attack spell(s), pre-attack spell, area spell (blank = the best area spell you know) and **Use area spells when there are at least N monsters** (3 by default) — below that, single-target spells only.

## Password

Settings → Connection & login → BBS & password → **Password**. Typed into the login prompt for you; stored in Windows Credential Manager (per BBS and user-ID), not in MudPilot's files. The 🔒 button hides it on screen.

## What's new

Every release and what changed in it: [CHANGELOG.md](CHANGELOG.md).

## Config profiles

Options → **Config Profile 1–4** (Alt+1…Alt+4), like MegaMUD. Each holds a full set of options — combat, spells, bless, health, loot, PvP. Example: Profile 1 "Solo" with PvP hang-ups on; Profile 2 "Group" with them off so five of you don't all hang up when three enemies walk in. Switching keeps who you are, where you connect, your macros, events and learned spells. Rename with Options → Rename this config profile.

## Macros

Game Data → **Macros**. F1–F12 (with Shift/Ctrl) and the number pad. `^M` is Enter: `n^Ml n^M` walks north and looks north; text after the last `^M` stays in the input box for you to finish. **Char** macros belong to one character, **Def** macros to all of them; the number pad starts with MegaMUD's layout (8 = n, 2 = s, 0 = u, . = d, + = rest…). Macros in a MegaMUD .ini are imported with the character.

## Players

MudPilot keeps a player list per board (Game Data → Players): relationship (Friend / Enemy / Neutral / Unknown), class, race, when last seen, and what they were last seen wearing. It learns gear by looking at a player **at most once per day** (settable) — players in shadow form show nothing, and MudPilot still won't look again until the day is up. Tick **Don't look** for anyone you never want looked at, or **Alert** to be told when they show up. The remote-control boxes there are the same as the Talk tab's.

## Chat

The **Chat** tab collects gossip, telepaths, says, gangpaths, broadcasts, auctions and yells, with filters and a send box. Chat is also saved to `data\chat\<date>.log` on your PC.

## Bosses

The **Bosses** tab tracks every MME boss (monsters with a respawn timer and a spawn room, 247 in stock data). Kills are recorded automatically when a boss you were fighting is gone after the experience comes in; sightings are recorded whenever one is in your room. It shows time until respawn, alerts you (sound + log) when one should be back, and **Go to spawn** walks you to the nearest spawn room. Timers are shared by all your characters and survive restarts.

## If MudPilot won't walk where you want

When a Go to doesn't start, the status says **No route — see the log**, a box pops up (for a Go to you started) and the **Log** tab says why (it's also in `data\logs\mudpilot-<date>.log`). What the reasons mean:

- **"the only way is through … (avoided — Settings → Moving → Routing)"**: that area is on your avoid list. Settings → Moving & routes → Planning a route: **Routes through risky areas** (ask / avoid / allow), **Risky areas: room names containing** and **Never walk through these rooms**. With "ask" (the default) you're asked when you click Go to; no answer in 10 s, or a walk nobody started by hand, takes the safe way round. The Negative Power Plane, Black Wasteland and Webbed Mine are asked about out of the box.
- **"blocked by the … exit of <room> (map/room): Level 10 to 999"** (or a class, race, alignment or ability): a gate in MME. Level gates use your level (in a party, the lowest member's: "members of the party aren't big enough"); class, race and ability gates use your stat screen. Quest gates use your quest flags: MudPilot reads them again (`abil`) once before giving up, and the log lists the flags it knows.
- **Keys and items** (rope and grapple, a key): Settings → Moving & routes → Planning a route → **Check I have the keys / items a route needs**, **Missing one? Go and get it first** (kills the monster that drops it or buys it), and Doors & traps → **No key for a door? Pick or bash it anyway**. Type `i` so MudPilot knows what you carry.
- **Rooms that hurt** (cold, magma, drowning) never stop a Go to. If a much safer way round isn't far, you get Yes = the short way / No = the safe way round (no answer = safe way); the log says which it took. Lairs whose monsters could do too much to the weakest member are walked round.
- **"MME's map has no way into that area"** (or out of where you are): some entrances aren't in MME. Walk it once by hand, or import a MegaMUD path that goes there, and MudPilot learns the way.
- **It goes an odd way**: Paths → pick the loop or path → **How?** shows the areas along the way; **Not safe: this room / this whole area** puts it on your avoid list and works the way out again. Lost? Press Enter, or type your board's room-number command (`pro` on Paradigm).

Still stuck? **Help → Report a problem…** sends the log with it.

## Files

Everything lives in your data folder (picked at first run; **File → Open data folder** opens it): `data\boards\<board>\` (that board's `world.db` MME data, `paths\` and `bosses.json`), `data\profiles\` (one file per character), `data\chat\` (chat logs), `data\logs\` (MudPilot's log). Passwords are only in Windows Credential Manager.
