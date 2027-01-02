# MudPilot changelog

Every release, newest first. Download the latest from [Releases](https://github.com/MudPilot/MudPilot/releases/latest).

## 0.8.334
**Fixes**
- In a travel party that isn't a gang, running (from a monster set to Run, say) no longer sends a gangpath
  @panic every time: after "You are not in a gang" MudPilot stops sending gangpath messages for 10 minutes.
- An item rule with a max (e.g. "black star key: get, max 1") no longer goes over it right after logging in. With
  no inventory read yet it counted 0 each look and picked up one more every time (a gang house with 7 on the
  floor ended at 8). It now reads the inventory first, and each "You took …" counts straight away.
- A follower no longer asks a leader standing in the same room to @comeback. On boards where Enter doesn't
  redraw the room, it couldn't see the leader after being dropped, or after joining them, and asked anyway. It
  now tries a real look first and takes joining someone as proof they're here.

**Changes**
- "Run if below" now only applies when you're leading the party or playing solo. A character following a leader
  no longer runs at the run line: it stays and keeps healing and fighting with the party. The log says when it
  would have run.

## 0.8.333
**Fixes**
- A party member dropped out of a MudPilot leader's party (stunned, say) now asks that leader to come back for it,
  instead of going "back to my own party" and inviting people. It also never invites the leader it was just
  following: that pulled the leader out of its own party, and the rest of the party then broke up too.

## 0.8.332
**Fixes**
- Stunned in a party ("You are stunned by electrical shock!" from shard creatures) now tells the party @held, and
  @ok when the shock wears off. Nobody was told before, so the leader walked on, the party broke, and after the
  @comeback and re-invite the same stun left the stunned member behind again.
- Following a party with Sneak and backstabs on, the backstab weapon now goes on before each sneak. A follower
  sneaked again after every kill with the usual weapon still in hand, so every fight said "Backstabbing with what's
  in hand" and the blade never went on.

## 0.8.331
**Changes**
- Lost on a walk no longer ends in a stop for the night. When MudPilot keeps getting knocked off its path (two
  look-alike rooms it can't tell apart, say), it now:
  1. Pauses and looks, and asks the board's 'sys map' on boards that have one.
  2. Then, on every board: forgets which look-alike it thought it was in, looks into every way out and walks up
     to 40 rooms. It prefers rooms it hasn't stood in yet, so it spreads out instead of going back and forth, and
     never steps into a boss, a monster that attacks on sight or a fight that could nearly kill you. Once the room
     is certain it carries on to where it was going.
  3. If that walk can't place it either: on realms with goto's the party does 'sys goto sil' and walks back from
     there; elsewhere it carries on anyway and finds its place as it goes.
  It only stops if it gets lost for good again within 10 minutes.
- MudPilot looks at the room with a bare Enter again, which shows the room's name, who and what is there, and the
  exits, without the long description every time. It used to switch to 'l' by itself after a few Enters that showed
  no room (often just lag or a dark room) and kept that for good. If Enter never shows the room on your board,
  tick Settings → Moving & routes → Walking → "Look with 'l' instead of Enter". MudPilot says so in the log when
  Enter seems not to be working.

**Fixes**
- Running from the same monster twice on a loop you're running no longer marks it "too strong" when it's in one of
  the loop's own rooms. The loop used to walk past it (and every monster of that name) for 30 minutes of empty laps.
  Now it rests up and fights it again, like MegaMUD. Off the loop, and on a Go to, it's still left alone for 30 minutes.
- Player details (Players tab) fits on a small screen. Its OK and Cancel buttons used to be cut off at the bottom,
  so @ permissions couldn't be saved. The buttons now always stay on screen and the rest scrolls when it doesn't
  fit. Enter saves and Esc cancels.
- Healed past your max HP (resist cold over 100 turns a white dragon's frost breath into healing, "for -7 damage")
  no longer raises what MudPilot thinks your max HP is. It used to, so a full health bar read as about 77% and the
  character rested for hours at full HP. Once 'st' has shown your max, HP over it counts as full.
- In a pitch-black room, an attack spell at a monster that had already left ("You do not see … here!") now takes it
  off the room's list. The bot used to keep casting at it, along with Enter and 'par', until someone stepped in.

## 0.8.330
**Fixes**
- A follower whose leader logged off and back on in the same room kept asking the leader to come back for it
  ("@comeback" every minute, the leader answering "we're in the same room"), even after it had joined their
  party again. Joining them now counts as being back.
- MegaMUD loops with an "any room" step that didn't move when it was recorded (the Orc Barracks (easy) loop's lone
  "e" between two "s" steps) skip that step now. MudPilot used to walk it, which put the whole loop one column over in
  the look-alike Orc Barracks rooms. Every lap then stopped at step 70 in a corner with no east exit.
- A loop lost in a block of look-alike rooms (the Orc Barracks) finds its way again instead of stopping. A wrong guess
  about which look-alike it was in could put it in a room the loop never goes through. It then stopped with "I can't
  tell which room this is", and every Rego or Loop pick put it back in the same spot. Now it walks a room or two the
  way a lost Go to does, heading for the south corners where the rooms can be told apart, and goes back to the loop.
- Items you pick up with "You took …" (an orc-head, for one) aren't called too heavy any more. When another one
  dropped from the next kill was lying there, the pickup was taken for a refused one, so MudPilot said "Too heavy for
  me" and asked the party to pick it up.

## 0.8.329
**New**
- Settings, reorganised. Basic has the everyday settings, each box with a "more…" link. Everything else is under
  Advanced, in 12 topics down the left: Combat (melee and spells together), Healing & resting (HP, mana and rest
  together), Blesses (yours and the party's together), Party, Loot & money, Moving & routes, Safety & PvP, Talk &
  remote, Alerts & events, Connection & login, Game commands, and App & screen. Sections start folded and show how
  many options they hold and how many you've changed. Search finds any setting, folded or not, and takes you to it.
  A green ● marks what you've changed from the default (hover it to see the default), and each section can be put
  back to its defaults (it asks first, and never touches tables like blesses or logon steps). Old tab names in
  guides and messages still open the right place. A few settings that fought each other are now one control:
  attack order, remote control on/off, the mana floor for attack spells, area spells, and what happens after a
  hang-up. Four settings that did nothing are gone. Your saved settings are untouched. New characters start with
  updates, the usual-junk drop and blessing while resting on, and casters meditate.
- Your own toolbar buttons: right-click the toolbar (or Settings → Advanced → App & screen → Window → Customize…). Add a button with
  a label and a command, or one click for Get all / Deposit all. Click runs it for you; double-click runs it for you
  and asks everyone in your party to do it too. None are added unless you add them. The same window hides any of
  the toolbar switches you don't use (right-click one → Hide works too).

**Changes**
- Listen (look toward movement you hear) is off by default for new characters. Characters you already have keep
  whatever it's set to; right-click the Listen switch → Keep Listen off turns it off for good.
- Who to heal first and which monster to hit first say what they do now. Healing & resting → Healing the party:
  "Heal these people first … treating them as N% more hurt than they are". Combat → Which monster first: one
  "Attack first" choice (the biggest threat / the first listed / the last listed) replaces the old reverse-order
  and biggest-threat ticks, plus "Two MudPilots in one room: I take the [1st] monster" to split a room.

**Fixes**
- Eco walks past small fry for real. On a stock board nearly every hostile monster ends up on the learned "attacks
  on sight" list, and one swing from a lone bandit was enough to stop the walk, so Eco stopped for almost
  everything. Now a Go to stops only for monsters worth the exp, ones that hit harder than your (or your weakest
  party member's) limit, ones that can hold or knock someone down, a pack that's hurting you, or when someone's HP
  is low. Monsters left in a room you've just fought in are still cleared. With Sneak by on, a party member's fight
  no longer stops an Eco Go to: they fight on the run.
- A light spell (the Light command) is no longer cast over and over. Casting it again while it's still up doesn't
  make it last longer, but MudPilot timed it from the latest cast, decided it only lasts about 40 seconds, and then
  recast it every 20 seconds, draining mana. It now times the light from the cast that put it up and puts it back
  once it fades. It also waits for the mana instead of sending it into "You do not have enough mana".
- Boss hunts no longer get lost when a party member has to be fetched. A hunt waits until the party is back
  together before it sets off. A fetch that ends while a hunt is on its way carries on to the boss, instead of
  going back to the trip from before the hunt. If the walk there breaks before it arrives, the hunt tries again
  in 15 minutes (up to 3 times) instead of waiting a whole respawn, which for a slow boss could be four days.
- A follower tells the leader @wait again every time it sits down to rest. Once it had said @ok near the top of a
  rest, a fight that broke the rest left it thinking the old rest was still going. While mana stayed under the rest
  line, every later rest went without a word, and the leader walked off with it at low HP.
- Deposit at the bank when carrying… counts the coins you've picked up since the last inventory. It only looked at
  the 'Wealth:' line from the last 'i', so after logging in it could loop on carrying well over the amount and never
  go to the bank.
- Loot no longer tries to pick up things from the room you just walked out of. After a search found hidden coins
  and the walk stepped on, 'get' went out for them before the next room showed ("You don't see 1 gold crown").
- Game Data → Monsters: your spell for a monster is used in a room of 3+ when you have no area spell to cast. It was
  dropped for "the area spell" even when you don't know one, so the automatic pick (with your Min mana) swung instead —
  "cast even below Min mana" included.
- 'Update now' on the "X updated to MudPilot …" pop-up updates now. If a Go to had been stopped partway, the click did
  nothing and the update waited up to half an hour. It still restarts at a safe moment; only the countdown running out
  by itself waits for the Go to.
- Gear changes asked for while sneaking (@equip-all after a death, putting a weapon back) now really wait for the
  sneak to end and then go on. The log said "holding … till the next kill", but the commands were dropped, so
  nothing was put on.

## 0.8.328
**Fixes**
- Blesses whose 'st' time left shows only in whole minutes ("A halo appears over your head! (7m)") are read again.
  Those lines were skipped, so a priest's halo and holy aura kept a wrongly learned 16-17 s length and were recast
  every few seconds all day; the next 'st' after a cast now relearns the real length.
- A 'sys goto' into a pitch-black room is no longer taken for a failed one. "The room is pitch black - you can't see
  anything" read as the teleport not working, so the leader tried another sys goto, which went to a different town
  and left the party behind. Now a dark landing places everyone at the room the sys goto goes to; only the game's
  own refusal ("command invalid or not allowed", "not while in combat") counts as a failure.
- Never leaving a party member behind: anyone still online who has been out of the party for 5 minutes, and the
  search hasn't brought them back, gets the last-ditch regroup. The whole party 'sys goto sil's (the missing ones
  by @do, told again every 45 s), the leader invites them at the landing, then carries on. Needs "This realm has
  goto's" on.
- Timing a walk through a boss's room between its rounds now allows for a door on the way out (pick or bash, then
  open): a locked door out of the fallen angel's room kept a player in there past the next round. No blesses or
  'st' reads go out while crossing one either.
- Updates work when MudPilot sits in a protected folder like Program Files: the download used to go in the folder
  above MudPilot ("isn't allowed to save files in C:\Program Files (x86)"); when that folder can't be written to it
  now goes in MudPilot's own folder, and the restart installs it from there.
- No backstab opener on a monster that sees hidden, and the attack put back on after a mid-fight bless / heal / light
  is your melee command, never 'bs'.
- Long blesses that 'st' shows only to the minute ("(7m)") are read now: a bless wrongly learned as lasting a few
  seconds and recast every round relearns its real length.

## 0.8.327
**Fixes**
- Encumbrance is now worked out between inventory reads: coins picked up or dropped (3 coins = 1 encumbrance) and
  items by their weight. It used to stay at whatever the last 'i' said, for hours, while the pack filled with coins.
  'i' checks it once an hour in a quiet moment, and whenever a pickup is refused; never once per coin.

## 0.8.326
**New**
- Item editor (Game Data → Items → Add item… / Edit item…, or right-click an item). Add an item the map data
  doesn't have (a board's newer items) or change any item's details: name, type, slot, armour/weapon type, AC, DR,
  damage, accuracy, speed, strength needed, weight, price, abilities, class/race limits. Saved for every character
  on that board and kept through a map re-import; gear picks, the encumbrance check, selling and item rules use
  your numbers. Type 'edited' in Find to list them; "Put back to the map's details" undoes an edit.

**Fixes**
- Gates: "You successfully unlocked the gate." and "The gate is now open." are now read like a door's. A one-use
  key on a gate (the Black Moat gate down) used to end the walk with "the door won't open".
- Ninjas (and any class a board doesn't make Kai): when the game answers 'pow' with "You are not KAI! You must list
  your spells.", MudPilot asks with 'spells' from then on instead of sending 'pow' again at every spell read.
- "You cannot carry that much!" when picking up coins now counts as a no: the pile is left there for 5 minutes and
  the inventory is read again. It used to ask for the same piles every few seconds, for hours, without walking on.
- Updates while leading a party: the restart now waits until every member has walked into the room after you. It
  used to close the moment you stepped into the next room, leaving a member a room back (with monsters) and the
  party split.

## 0.8.325
**New**
- Settings → Combat → Backstab: "Shield with the normal weapon". After the backstab it goes on with a one-handed
  normal weapon. The same shield as the backstab one just stays on; a two-handed normal weapon gets none. Blank =
  as before (whatever came off goes back on).

**Fixes**
- Hands off with auto-reconnect: after a reconnect it now waits at the realm menu instead of going in by itself.
- Black Moat: the Rancid Underwater Passage is run through like the Black Moat, and Sneak by no longer stops to help
  a party member fight in a room you can drown in.
- Sneaking with a backstab opener: the room's pre-attack spell now goes after the backstab, not before it. It was
  breaking the sneak and costing the opening round.
- Back button: after walking forward from a Go to's out-and-back, Back retraces your own steps instead of skipping
  over them.
- Two searches in a row no longer make it try to pick up an item it already picked up.

## 0.8.324
**New**
- Realms with goto's (sys goto sil, khaz…): when a party member is lost and three searches didn't find them, the
  leader now has a last try before stopping: the whole party, the lost one included, does 'sys goto sil', regroups
  where it lands and carries on. If they still don't turn up within two minutes, it stops and waits as before.

**Fixes**
- Paradigm: a player who "is poised to assault the room" now counts as PvP (Hang up on PvP), a couple of seconds
  before their attack lands. Not for your party, your friends or yourself.
- Sneak by: a follower that can't sneak (Stealth 0, heavy gear) now fights alongside its sneaking leader. The
  monsters see it anyway, and the leader was fighting every room on its own.
- A follower held in place (manacles, webs) while the leader walks out an ordinary exit no longer takes the room's
  special command (like 'ask … ready') for the way the leader went. It used to teleport away alone.
- A follower that goes through a room command after its leader now knows where that put it, even when the far side
  is pitch black, so "@where" answers right.

## 0.8.323
**New**
- Paradigm: a ready-made loop, **Pull books (Hidden Study)**. It pulls a book on a Hidden Study bookshelf over and over
  (books and scrolls, and now and then a monster to fight). It works on any of the ten shelves. It's added to your
  paths once; if you delete it, it stays deleted, and a path of your own with the same file name is never replaced.
- Paradigm, Blesses tab: a **Fewer** button next to More takes the blank extra slots away again. Filled ones are kept.

**Fixes**
- A loop that never moves (one command done where you stand, like pulling books) no longer walks off to "get back"
  to the room it was matched to when it's in a look-alike room. It used to pull a book or three, then stop because
  its move "isn't getting anywhere".

## 0.8.322
**Fixes**
- Boss hunts: a boss killed in a dark room (lady of the dark) is counted as killed. Its timer starts, and MudPilot
  tries to pick up its drops by name, since the floor can't be seen. It used to say "wasn't there", leave the drops
  behind, and never start the boss's timer.

## 0.8.321
**New**
- Settings → Bless (Paradigm): a More button under Bless spells and Party bless spells adds five more slots at a
  time. Paradigm has no 10-bless limit. On every board, blesses saved past the tenth now get a slot, so saving the
  tab can't drop them.

**Fixes**
- Blesses: form of the dragon (and any bless that works through a second spell) goes by its real 15-minute length,
  and recasting it while it's up no longer reads as it wearing off. It was being recast every few seconds.
- Backstab: leaving the room you hid in ends the hide; coming back in without sneaking no longer opens with a
  backstab.
- Doors (stock boards): a failed pick ("Your skill fails you this time.") is read as one, so the next try goes
  straight away instead of sneaking in between.

## 0.8.320
**New**
- Phone page: a Hunt button. It shows the boss list with timers; tap a boss to tick Hunt on or off, or Now to go
  after it.
- Party: leading through rooms that hurt (the swamp's poison), MudPilot buys a cheap item that stops it (swamp boots)
  for you and every member without one, within the hazard price cap (Settings → Routing).

**Fixes**
- Fights: walking into a pitch-black boss room, everyone in the party attacks the boss at once instead of waiting for
  it to swing first.
- Walking: after a text exit that moves you (ask an NPC, touch something) MudPilot looks once after 2 s instead of
  waiting out the step timeout.
- Boss hunts: picking a loop while a hunt is on cancels the hunt. It used to stay "already hunting" for good and
  block every other hunt. A boss with no kill time yet still gets its next look booked.
- Quests: a step MME ties to a monster's death under a misspelled name (Gulgulthra on the good quest) is found; the
  run no longer stops with "MME has no step".
- Remote: a Go to a player asks for with @summon or @goto may use 'sys goto' like your own (realms that have it);
  @comeback still walks.
- Log: "Danger ahead" for a lair judged from fights you've had there said "0/round each". It now says the damage
  figure comes from fights seen there.

## 0.8.319
**New**
- Quest guide: "For: ▾" next to ▶ Run it. Tick who the run is for; everyone else in the party comes along to help.
- Settings → Combat: luring has its own number for when you're in a party ("…in a party, when mobs >"; 0 = no luring
  in a party).
- Party: a leader short of toll money (or a training fee) gets it from a party member's MudPilot, as followers already
  did.
- Fights (stock boards): monsters only a certain weapon can hurt (Dao Lord, spectral knight, Gulgulthra…) get melee
  only, with that weapon wielded if you carry it. Your usual attack, never a spell, punch or kick; bash, smash and
  backstab are fine.

**Fixes**
- Quests: a monster the quest needs dead (like the Kai Master) is attacked by you and every MudPilot in the party, even
  when it's peaceful and worth no exp.
- Quests: a party run works for whoever in the party needs the quest. Members on another alignment quest or already
  done just come along; the one furthest behind goes first, then everyone together.
- Quests: a boss that isn't home is skipped while the run gets the other pieces, then waited for (its room and the
  room next door, back and forth) until it's back, with no time limit. Stop ends it.
- Quests: an item a monster drops one per kill is killed for again until everyone the run is for has one.
- Quests: the run checks your inventory before going to kill for an item, so one you already got isn't fetched again;
  an item that didn't come back with you (a stop on the way) is fetched again.
- Quests: another monster's fight in a boss's room is no longer taken for the boss dying.

## 0.8.318
**Fixes**
- Settings → BBS: logon steps past the six boxes move up when you clear a box, so you can see, edit and delete them
  all.
- The round damage line no longer shows the last kill's total on the next monster of the same name.
- A backstab that kills in one hit no longer makes the next fight with the same kind of monster open with a plain
  attack.

### Good to know
- **"Drain heal isn't casting."** Draining spells do nothing to undead and non-living monsters (skeletons, spirits…),
  so drain heal skips them on purpose. MudPilot now says so in the log when it would otherwise have drained.
- **Logon steps you didn't type:** with "Learn the BBS menus" ticked (Settings → BBS), answers you type before entering
  the realm are saved as logon steps. Untick it to stop that.

## 0.8.317
**Quests**
- On the 3rd neutral quest, everyone in the party gets a gnomish fish-helm from the inventor and puts it on before the
  water spirit, not just the one questing.
- The Quest guide keeps showing the good, neutral or evil quest you've started even after your alignment has changed,
  instead of swapping in the other side's (you can only do one). Another side's quest shows only when a party
  member's MudPilot says they're on it.
- It warns when your alignment won't let the quest's steps work — "too good for the neutral quest", "not evil enough
  for the evil quest" — on the quest's row and above its steps, and ▶ Run it won't start a run you can't finish.

## 0.8.316
**Quests**
- The 3rd neutral quest can be run by itself. Its 'summon avatar' step at the Overgrown Shrine was missing (and with
  it the four things it needs). A quest run now kills the Kai Master, the gemstone juggernaut and the efreeti for the
  Storm Spirit, Heartstone and Eternal Fire — the Kai Master first, so a bad fight costs nothing you've collected —
  then gets the gnomish fish-helm from the inventor, wears it, and asks the water spirit for the Ice Tear.
- The good, neutral and evil quests have a row for each part in the Quest guide ("3rd neutral"). Pick one and ▶ Run it
  stops at the end of that part; the steps on the right are just that part's.
- When only you can get to a quest step (Jorah's transport to the Grey Lord lets the neutral quester through, not the
  rest of the party), MudPilot tells the party's MudPilots "brb" so they sit tight, leaves the party, does the step,
  comes back to them, invites them again and carries on — no @comeback chasing.
- A character that's done a quest can lead a smaller one through it: the Quest guide lists quests a party member
  still needs (their alignment, class and race count too), and ▶ Run it walks the steps and has them ask. Members
  whose alignment can't do the quest just come along.
- The tracker panel's quest list ends at the step you marked "stop here" (or the end of the part you picked), on every
  party member's MudPilot too.
- With a quest flag not read yet, the Quest guide's Next step shows the quest's first step (marked as not read)
  instead of a step from near the end.

**Walking**
- Travelling through the Black Moat in the Dark-Elf City, MudPilot swims straight through without stopping to fight,
  even when hurt: the water hurts every tick and you drown if you dawdle. A loop you run in the moat still fights.
- The "picking or bashing the door instead of fetching the key" note is only logged when the route really goes that
  way.

## 0.8.315
**Quests**
- Quest runs take a sys goto when it's quicker, all the way through, including after checking the party's quest
  flags and on the errands for a step's items. (The sunstone run walked 323 rooms to the Curio Shop; sys goto sil
  lands about 15 rooms away.)
- The Quest guide shows getting an item an NPC hands out as its own step (the heavy box from the trader before Meia),
  and a step you can ask about several ways as one line.
- The Quest guide's names read better: the ice sorceress, dark druid, she-dragon and other quests by name, stat
  rewards as "Max mana reward (alignment quests)", and the good, neutral and evil quests split into their parts by
  level (part 1 at level 10, part 2 at 20…).

**Bosses tab**
- Simpler: what you're hunting, when it was killed ("12-24 6pm"), hours till it's up ("47h", "UP") and whether it was
  home last trip. ⤢ Full view (next to Boss settings) opens a big window with all the details, where you add, remove
  and edit bosses.

**Loot and stash**
- New: before the realm's daily cleanup, MudPilot can take the loop's stash to your gang house, so things like white
  dragon hides aren't cleaned up. Settings → Loot, under the stash settings: tick it, set the cleanup time, the gang
  house room ("this room" fills it in) and how many minutes before. Off unless you set it.
- A party member in the leader's stash room now hides its coins too — only the coin kinds ticked in its own Stash
  coins.

**Combat**
- Drain heal no longer casts one more drain at full health every fight (it wasted the mana the attack spell needed),
  and no longer re-sends the drain a few seconds in, which restarted the fight round.

**Window**
- The status bar's spell-round bar is gone (spells in a fight go on the combat round). The path, rooms-to-go and lag
  cells have tooltips: the green blocks are lag, one per half second.

**Walking**
- Crossing from the Silvermere pier to Island, Beach Landing no longer fetches a raft — it's one room of water.

**Also**
- Conversations box: a long gangpath, gossip, telepath, auction or say that the game wraps onto a second line now
  really shows in full — the earlier fix never reached the box, so only the first line was kept.
- A brand-new character's creation screens are left to you: logon steps saved by older versions (or copied from a
  saved BBS) for sign-up and creation questions (name, birth date, sex, race, class, Lawful) no longer type
  themselves. Your real BBS menu steps still do.
- @comeback from a follower you've given full control now works when they're outside the party (after the leader
  restarted, or its party list had dropped them): anyone allowed to move you (@goto / @loop) may ask you to come
  back for them. Nobody else gets anything new.
- Fixed: after an update restart, a party member already standing in the room wasn't invited back — "Invite if
  seen" fired before you were fully in the realm, so the invite never went out. It now goes on your first look once
  you're in, so the member joins and the loop carries on.
- A Go to refused with "asked the party twice … someone still has none" no longer stays refused for 10 minutes:
  picking the Go to again asks the party afresh. A follower whose MudPilot reports a boat in its pack (party sync)
  now counts as having one, even if it was asked about a different boat.
- Fixed: a MegaMUD loop recorded where its start room has an exit more or less than MME's map (the shared Newhaven
  Arena loops on the Stock board) came out unmatched and stopped a few seconds after starting, even in its own start
  room. Such loops now match, and MudPilot can walk to them and back onto them.
- Fixed: a character dragged off to jail by town guards stopped for good at the cell's locked door, and stood there
  after being let out. It now waits out the jail time and carries on by itself once it's let out, as if Rego was pressed.
- Fixed: finishing a nearly dead monster with a cheaper spell (Overkill "cheaper") flipped between that spell and your
  attack spell many times a second, filling the log. It now stays on the cheaper spell until the monster dies.

## 0.8.314
**Quests (Run it)**
- The Quest guide lists quests by name ("Sunstone wristband quest (flag 134)", "Feather quest", "Good quest") instead
  of "quest flag 134". The good, neutral and evil quests show only for your own alignment; class and race quests only
  for those classes and races.
- When the leader runs a quest for the party, the tracker panel shows it on every member's MudPilot too.
- After a step, a party run waits for every member's new flag (up to 40 s) before deciding the step didn't work —
  a slow answer no longer has it re-do the step, hand over a second item and go farming another.
- A Go to on a quest step no longer takes an item from a member who needs it for that same step.
- If the errand for a step's items is stopped, the run goes back for the items instead of walking on without them.
- Clicking Run it while a run is going says so, instead of doing nothing.
- Farming saracen heads goes round the three Living Quarters lairs only, away from the Entrance Hall.

**Scorching Desert**
- Waterskins work again: each character drinks one walking into the desert and when the heat gets them, and a party
  walking the desert gets a waterskin for every member first.

**Party**
- A member's quest flag change reaches the Go to straight away — a flag-gated exit no longer stays shut for 30
  minutes on an old answer.
- The regroup after someone drops out of the party no longer overrides an errand that's already walking on (a farm
  on the way to a Go to).
- New remote command: @sneakby on / off, and "@summon sneak" — summon a member who sneaks to you.

**Stealth**
- Dropping a raft or skiff reads your stealth again (it reads 0 while you carry a boat), so sneaking starts again.

**Boss hunts**
- A hunt no longer parks at a lair after a skipped rest, and skips a lair behind a key nobody carries instead of
  farming the key.
- Fixed: an update could restart MudPilot the moment the first of several monsters died, with the rest still in the
  room and swinging. It now waits for the look after a fight before deciding the room is clear.

**Walking**
- Fixed: Search each room looked with the search instead of after it, so the look came back before the search's
  answer and the walk moved on without picking up the gold it turned up. The walk now waits for the search's answer
  (3 s at most), then looks, and loot takes what it found.
- Fixed: pressing Back several times could turn round after a few rooms and walk the way you'd just come (rooms that
  look alike, like Slum Street). Back now keeps leading the way you came.

## 0.8.313
**New: Lure** (Settings → Combat → "Lure when mobs >", 0 = off)
- With more monsters in a room than that number, MudPilot waits for a round to go off, attacks one with your plain
  attack and steps straight back the way it came before the next round lands. It fights whatever follows in the room
  behind (looting and resting there as usual), then goes back in, and lures again while there are still too many.
- A lure never uses a backstab, so sneaking is always broken and the monsters follow.
- If nothing follows twice in a row, that room is fought as usual for 10 minutes. Party followers don't lure; they go
  with the leader.

**Boss hunts**
- A lair the hunt can't get to is skipped, and the hunt checks the rest instead of giving up halfway.
- In a party, a door key you don't carry (one with no shop or drop, like the dragon key) is asked for from the party
  instead of the way being called "only through an avoided area".

**Quests (Run it)**
- With a party, a step's item is got for everyone who needs one in one trip: a drop is farmed until there's one each,
  a shop item is bought for each member at the shop and handed over there.
- An item an NPC hands out (like the heavy box) is asked for by each member, instead of the run stopping.
- Steps that roll a stat (reading a book against intellect) are tried up to 50 times.

**Tracker panel**
- A panel right of the game text while a boss hunt checks several lairs or a quest run is going: lairs ticked off
  (and the ones it can't reach), quest steps done / now / to do. Drag its edge to size it; the ▸ button folds it to a
  slim strip with the counts.

**Paths**
- Loop and path files copied into the paths folder while MudPilot runs show up in the lists by themselves within a
  minute (or as soon as you open Run a loop…) — no import or restart needed.

## 0.8.312
**New: Passive monsters** (Game Data → Monsters → Attitude → Passive, or `@passive <monster>` remotely)
- For monsters that only fight when provoked: MudPilot kills them one at a time, never uses an area spell on them
  (that would set them all on you), and rests with the others still standing in the room. Anything hostile in the
  room is fought first; one that's already on you is fought whatever your HP.

**Party**
- After you train (or a member relogs), a member's automatic @rego no longer restarts your old loop when nothing was
  interrupted — the party stays where you took it. Your own Rego / @rego still does.
- Inviting two members at once: each gets its @join (the second used to be left at '[Invited]').

**Window**
- Conversations box: game lines (a monster's breath, a kick) no longer get stuck onto the end of a long gossip or
  gangpath that wrapped onto two lines.

**Gear**
- "Upgrade here" no longer suggests an off-hand item while you wield a two-handed weapon.

## 0.8.311
**New: quests on their own — Quest guide → ▶ Run it**
- Pick a quest in Window → Quest guide and press **▶ Run it**. MudPilot walks the quest's steps from MME by itself:
  goes to each one, talks / asks, types the room command, or waits for the monster and kills it. After each step it
  reads your quest flags (`abil`) to check it worked, tries a step up to 3 times, then stops and says why.
- **Whole party** (on by default): the party's MudPilots share their quest flags, and the lowest one picks the step.
  You say or do it, and each member who still needs that step is sent `@do` with the same command. A kill counts
  for everyone in the room. Members who are past a step are left out of it.
- **Items each person needs** (a gleaming shard, for example): members are asked `@have`. Anyone without one gets
  yours handed over, and MudPilot fetches another for itself. With no spare it gets one more (shop, NPC, or hunting
  whatever drops it), and repeats until everyone has one. It asks again after each trip, so one a member looted
  themselves counts.
- **Stop here**: each step in the guide has a *stop here* link. The run stops before that step, for the parts you'd
  rather do yourself. **■ Stop** (or your Stop button) ends it at any time.
- Steps MME doesn't know: it stops there and asks you to do that part by hand, then Run it again.

**Getting around**
- **Lost in a room that looks like many others** (a street of identical rooms, a fall from a rooftop jump): where the
  board has `sys map`, MudPilot reads it to tell which room this is (tried once per board and remembered). Otherwise
  it looks each way out and walks safe rooms itself — up to 40 rooms — until it knows where it is, then carries on
  with the same Go to instead of stopping. If every way out looks deadly it waits for things to move and looks again.
- **Solo Go tos keep off chance jumps** (rooftop leaps and the like) when there's a sensible way round.
- **Go to never swims:** a way that crosses water with no raft in the pack gets a raft first, or doesn't go and says
  why. A sys goto that lands you on the wrong side of a river with no raft is passed over (or used if you carry one).
- **Party Go tos through a mine-pass gate** no longer walk a long way round it when everyone has a pass — it was
  read like water nobody had a raft for, and could send the party through far more dangerous tunnels.
- **Hidden exits:** low-Intelligence characters get far more searches before MudPilot goes round (40) or, when it's
  the only way, stops (120).

**Fighting**
- **At the run line MudPilot heals once first** and only runs if that didn't lift HP back over it (Settings → Heal &
  rest: "Heal first", on by default).
- **Finishing a room with a cheaper area spell:** once a cheaper area spell is sure to kill everything left in the
  room, it's cast instead of the big one.
- **Drain heal (a mage's deathtouch) works for lower-level mages:** it drains any monster it out-heals, and may use the
  mana kept back from attack spells. Settings → Combat now has a box for it (on by default as before), where you can
  untick it or pick another drain spell.
- **Attack last by area:** Attack last can count only in some areas, or everywhere except them — so one party member
  tanks in one area and another everywhere else (Settings → Party).
- **Monsters marked Friend** (gang house guardians by default): after one goes for a party member, MudPilot no longer
  attacks it on sight when you walk back into its room later — only while it's swinging at you.
- **Unnatural darkness (globe of darkness):** MudPilot no longer tries torches, light spells or asks the party for a
  light — none of them lift it; it waits for it to lift.
- **Combat button:** a character whose race and class can't sneak goes straight Fight ↔ Combat off, even if an old
  Stealth reading said otherwise; party members' MudPilots now share their race, so a party with one of them skips
  Sneak by too.

**Boss hunts**
- **A ticked boss is always gone for** — hunts no longer skip a boss for being too far away, and use a sys goto when
  it's quicker.
- **A hunt that walks into a dark boss room attacks the boss anyway** instead of standing there.

**Gear and items**
- **Swamp boots and other items that stop a room's damage** go on for those rooms and come off after, with what you
  had on put back (Settings → Other → Routing, on by default).
- **Every character picks up a black star key (up to 2)** by default — change it on Game Data → Items.

**Safety and alerts**
- **After a drop or restart with no lives left**, MudPilot stays put and tells you instead of walking on (Settings →
  Heal & rest: "Don't carry on by myself under N lives", 1 by default; Rego still carries on).
- **New phone alert:** a loop earning well under its usual exp/hr (tick it on the Phone alerts page).

**Window and chat**
- **Your other characters' telepaths:** with several characters on one PC and the same realm, each convo box shows the
  others' personal telepaths, e.g. "tp to X from Y: …" (Settings → Talk to turn it off; its own filter and colour).
- **Conversations box:** a long gossip, telepath, gangpath or auction that wraps onto a second or third line now shows
  in full.
- **Toolbar:** right-click any switch → Keep off — starting or stopping a loop won't switch it back on.
- **The game's "You notice your … is missing from your stash!" lines** are hidden now; the log notes each item once an
  hour. Untick it in Settings → Stash to see them again.
- **MudPilot windows sitting behind other windows** update their display less often (and catch up the moment you click
  into them) — less CPU when you run several at once. The bot itself runs at full speed either way.

**Also**
- **Search each room while following the party leader** no longer floods the game: it waits a moment after
  walking into a room (so a fight there goes first, and a room with monsters isn't searched), and holds its searches
  for a few seconds whenever the game says "Why don't you slow down" — the queued search used to delay your attack
  until the fight was over.
- **Session stats: the "L.. ready to train" level is right before you type `exp`.** With two or three levels banked
  and no `exp` line yet, it read the wrong exp table on Paradigm and showed a level too low (and one level fewer to
  train) until `exp` was typed.

## 0.8.310
- **Disband now cleanly breaks up the party** so you can run off solo: nobody is waited for, fetched or told to
  come to you, and followers stop asking you to come back, until you invite them again — even when a sys goto
  had already split the party before you disbanded.
- **Go to from a room MudPilot can't place:** instead of "walk a room or two and try again", it looks each way out
  and walks up to 10 rooms itself until it knows where it is — never stepping into a boss, a monster that attacks
  on sight, a fight that could kill you, or a room with 5 or more monsters. Stop cancels it.
- **Party tab:** anyone MudPilot is waiting for — resting up, down, or the leader you're waiting to be invited back
  by — now shows there with the ✕, so you can let them go.
- **Gang house guardians** (ruby, topaz, amber, emerald, sapphire, amethyst, onyx, silver, gold, diamond) are Friend
  by default: MudPilot never starts a fight with them. Your own Game Data → Monsters attitude still wins.
- **Town guards on routes:** a guard that attacked an evil player once is no longer remembered as attacking
  everyone — routes through town stop warning about guards unless your party has an evil member.
- **Loose coins in your stash room:** MudPilot hides the amount it actually picked up (it tried to hide the whole
  pile when there was more than you could carry), then goes back for the rest.
- **Rejoining in a dark room:** a member who comes through a teleport into a pitch-black room and can't see the
  leader to join asks for a light, and the leader lights it even though they're out of the party.
- **Combat button with a non-sneaker in the party:** when a member's race and class both have no stealth (a
  Half-Ogre Warrior, a Dwarf Priest), the button skips Sneak by and goes between Fight and Combat off, and says once
  who's stopping it.
- **Mana flux on boards without 'abil':** MudPilot learns your normal mana tick and reads the flux / nature tap /
  serenity roll from the first tick after the cast, so the reroll target works there too.
- **Bottom bar:** what MudPilot's doing now shows in full, right of "rooms to go".
- **Alerts** keep the character's name in the window title (so the taskbar hover shows who it is), and only a boss
  you're hunting makes the alert sound.

## 0.8.309
- **@name to meet someone:** type @<name> (e.g. @baba) in your own command line and MudPilot asks that player @where,
  then starts a Go to their room. Needs their MudPilot (or MegaMUD) to let you @where them. A MegaMUD answer is only
  used when the room name and exits fit one room, or one room in your Rooms.md; otherwise it says so and stays put.
  Party members can be shortened (@bab); anyone else needs the full name.
- **Go to with an evil character (Outlaw or worse) in the party:** Silvermere's streets cost extra, so it takes the
  sewers / slums when they're not much further (temple to Lava Fields: 16 street rooms down to 6 for ~14 more steps),
  and town guards count as monsters that fight. Good parties route as before.
- **Danger detours:** dark rooms you can't see in no longer count as "dangerous lairs" toward how far round a Go to
  may go (seven dark sewer rooms allowed a 91-room detour).
- **Attack last on a laggy board:** it no longer re-sends the attack for each party member who joins before the game
  has even taken yours (one join after another fired 5 attacks in 0.2 s and the game said "slow down"). Yours already
  lands after theirs.
- **Combat button:** cycling it (Fight, Sneak by, Combat off) no longer tells every follower "sneak by on" and then
  "off" a moment later. Followers hear once the setting has stayed put for 1.5 s.
- **sys goto in a fight:** on "You may not be in autocombat when you do that." MudPilot breaks off and sends the sys
  goto again at once, and doesn't re-engage while it goes.
- **Deaths:** hanging up while mortally wounded and coming back in somewhere else (the temple) now counts as a death
  in the room you went down in, so you get "Died at <room>" and @death knows where. The game prints no death line.
- **Toggle doors (the slum Warehouse Office switch to the trap door up):** the room command isn't sent when the door
  already shows open. It used to shut it again, so Go tos through the slums kept getting stuck at the warehouse.
- **Go to:** no rest during the 10 s dangerous-route hold (it sat down at full HP and logged "waiting on the party");
  the rest skip button also walks on past that hold.
- **Party boat check:** @have asks only about a log raft, not skiffs or canoes.
- **Log:** after a party sys goto, followers no longer log that the leader took them out of the party (the game ends
  every follow on a teleport and the leader invites everyone back).

## 0.8.308
- **A hidden exit that's the only way no longer stops the walk after 20 searches:** a low-Intelligence character
  missed it 20 times, the log said "…the only way — staying with it", and then the Go to (and a boss hunt) stopped
  anyway. It now searches another round of 20 first, and only stops if that finds nothing too.
- **Find never takes the long way round.** Find (Bosses tab, Goto, '@find') moves one room at a time, looking
  into each room first. When the step it wanted had no direct way (a hidden exit not found yet, a one-way exit),
  the walk planned the long way round instead (341 rooms once), through rooms it had never looked into. Now a step
  like that isn't walked: Find marks it off and carries on searching from the other side.

## 0.8.307
- **A monster a party member kills while you're not in the fight comes off the room list:** "The dark cultist
  collapses without a sound" gave no exp line (you weren't fighting yet), so your next attack named the dead one —
  "Your command had no effect", a lost round. The death line now takes off the one just hit (by its full name), or
  looks again when it can't tell which.
- **New: Window → Equipment.** Every slot in a row — what you wear, or **Empty** so missing slots stand out — with a
  drop-down per slot to try other pieces: totals (AC, DR, MR, HP/mana regen, resists) and your encumbrance follow
  what you pick, against what you wear now. **Current / Best / My picks:** Best fills in the best piece per slot for AC, DR, MR, HP
  regen, mana regen or a resist that your class, race, level and strength can use. Where your board wears a piece
  somewhere else than the map data says (masks on the face, not the ears) it goes by what your own gear shows.
  Filters: All / Empty / Changed, limited items on or off.
- **Find a boss from the Bosses tab or Goto.** New **Find (stop outside)** button on the Bosses tab, and a
  "↳ find <monster>" row under each boss in Goto: searches the rooms round where it was last seen (or its spawn room),
  looks before each step and stops outside its room, as '@find' does. It goes by the row you pick, so when two
  bosses share a name (two master assassins) it looks for that one.
- **Go to uses sys goto's once it's seen them work.** On a realm with 'sys goto' (sil, kha…), Go to used them only
  with Settings → Moving → "This realm has goto's" ticked, which is off by default, so a trip could walk 140 rooms
  where 'sys goto kha' lands 17 away. Now, once a sys goto has worked on that realm (or MudPilot already learned
  where one lands), Go to plans with them whenever they save a long walk. The low-HP 'sys goto' escape still goes by
  the box. A Find or Multi Go to you started may use them too.
- **Combat off mid-fight walks out at once.** Switching Combat off during a fight on a walk read as "being hit and not
  moving on" straight away (the fight had already used up the 5 s), so MudPilot fought the monster to death before
  walking on. It now leaves on the next step, and only fights back if it's still stuck being hit 5 s after Combat
  went off. Settings → Running and searching → **Break combat before running** (off by default) now also applies here.

## 0.8.306
- **@find <monster> [radius] [at map/room]:** searches the rooms round a monster's home for it (one dragged off
  somewhere), looking into each room before stepping in. Stops outside the room it's in, doesn't fight it, and
  alerts you (window, phone, party). '@find' says how it's going, '@find off' stops it. Works typed in your own
  window too.
- **Bosses tab:** right-click a boss → Remove. A removed boss now stays off the list after later kills (it used to
  come straight back); its kill history is kept, and searching for it + Add brings it back.
- **Keys over long ways round:** a Go to whose short way crosses an area you said No to now also weighs a key
  shortcut (it used to take the way round without looking — 346 steps through an ankheg lair instead of 169 through
  the Black House door). A key a party member carries costs nothing (they hand it over); a key that drops from
  monsters is farmed in the lairs nearest by walking (not by room number) and priced by laps, so the four Slum
  cultist lairs by the Black House door are used for the black star key.
- **Route prompt:** the "short way goes through …" question (with its 10 s count) only comes up when the short way
  saves at least 20 rooms and a quarter of the trip. Saving a room or two: the safe way, no question.
- **NPCs that hand out items are left alone:** a 0-exp NPC that gives an item (talk / ask / trade in MME) is never
  attacked any more, even when MME calls it evil — the party killed the sleazy shopkeeper, who trades the glowing key.
  Mark it Enemy (Game Data → Monsters / @enemy) if you really want it dead.
- **Keys you trade an NPC for:** a Go to that needs an item an NPC trades for another item (the glowing key: ask the
  sleazy shopkeeper with an opal brooch) now gets it — the brooch from a party member or its monster first, then the
  ask, then on. If the NPC isn't there it waits (up to 15 min, or says when he's due) instead of giving up with
  "quest item?"; when it can't be done it says exactly what's missing.
- **Memory:** a few things that slowly grew while playing are now trimmed (old route-planning notes, a MUD screen
  left scrolled back for 10 minutes, two small lists). Back-scroll is kept between 500 and 50,000 lines.
- **Typing `hide`:** no more "Not hidden yet… type it again" with a ding. Coins always hide, and so does anything when
  MudPilot knows the room. Only an item hidden where it doesn't know which room you're in asks first (Yes / No).

## 0.8.305
- **Party trips for a rope and grapple (or anything else every walker needs):** when you have to buy one yourself, the party
  is asked first and theirs is bought on the same shopping trip. It used to walk to the shop for yours, walk back,
  then ask the party and go back to the shop again.
- **Taken out of the party on purpose:** when the leader uninvites a member (typed, or the Party pane's Drop), the
  member's MudPilot no longer answers with @comeback. The leader's MudPilot tells it first; with a MegaMUD or older
  leader, a leader still standing in the room after a fresh look isn't asked to come back.
- **Party:** the leader stays with a member who drops to the ground (bleeding) until they're back up, heals them and
  invites them back if the game dropped them from the party; a member who falls out of the party without a message is
  now noticed and fetched.
- **Go to:** a Go to you pick while another route is still being worked out is no longer dropped with "one moment":
  yours replaces it and goes as soon as the planner is free; the newest pick wins.
- **Escape:** after a low-HP sys goto escape, MudPilot rests up and carries on by itself (as if Rego was pressed) once
  the party is back in, or the comeback wait time has run out; your own Stop, a typed move or a hang-up still leaves it
  stopped.
- **Traps:** a known trap that would take you under your low-HP escape line even at full HP is now gone round when
  there's another way; otherwise the walk stops before it and says so (Rego walks in anyway).
- **Traps:** a trap's own hit in a room with no monsters no longer sets off the low-HP escape or hang-up; it still
  escapes if a monster shows up or HP keeps falling.
- **Goto list:** gang house entrances and their Main Road shops from an imported Rooms.md now show on stock-map boards
  (the map has those rooms with no name, so they never matched).
- **Errands:** two items that each need the other on the way (a raft and a crab claw) no longer swap places back and
  forth; after the first swap the errand walks as planned.
- **@sys on / @sys off:** switches the low-HP 'sys goto' escape from chat — off means hang up and come back instead (the
  party clears the room, you rejoin). Said in the room it sets everyone there, you included: '@sys off' before a boss
  run, '@sys on' after.
- **All characters window + phone page:** new "To level" and "Time" columns — exp still needed for the next level
  (or "train N" when you can already train) and how long at the current exp/hr. Same numbers as @exp.

## 0.8.304
- **Combat off never stands and takes hits:** if something keeps hitting you and the walk isn't getting you out of
  the room (waiting on the party, a hold), MudPilot fights back.
- **Boss hunts over several lairs** (e.g. the crimson mist's 16) go on to the next lair when the party arrived
  mid-fight and rested there; they used to give up with 'the walk there stopped'.
- **Run** to a room then picking another Go to or a Loop on the way puts Combat back: it used to stay off for the
  whole new trip, and the party stood being hit.
- **Restarts:** a party member who'd already logged off for their own update when the leader restarted is waited
  for again; the others' automatic @rego used to set off without them.
- **Bosses tab:** its settings sit behind a 'Boss settings ▸' button, so the boss list has the room.

**Less memory, again:**
- **Back-scroll / find (Alt+B)** copies the screen in pieces, so the program keeps about 28 MB less after you've used
  it; the back-scroll kept for restarts takes ~3 MB less. Room numbers are shared at load (−2 MB on Paradigm).
- **New, off by default: Settings → Moving → Walker → "Share the route map…"** — every MudPilot on the same board
  shares one read-only map file instead of each building its own copy, and plain exits and game text are stored
  slimmer. Measured per Paradigm character: **115 → 87 MB** of private memory with the map work alone (Stock 66 → 52),
  plus ~9 MB from shared game text. Routes are identical (over 12,000 compared), and long simulations, several
  characters starting at once and damaged map files all behaved the same. Try it on one character first.

## 0.8.303
**Less memory: about 55 MB less per Paradigm character once it's playing (about 25 MB on Stock), roughly a fifth**, measured,
with no change in behaviour (Stock in brackets below):
- **The route finder's copy of the map** (built on the first Go to — the 40-55 MB jump a character's memory took
  10-70 minutes after starting) keeps compact arrays instead of a per-exit lookup: **−32 MB (−15 MB)**, about 19%.
  Routes are identical (checked on 2,000 random routes per map, with doors shut, refused and failed).
- **Monster attack data** keeps one copy of the parts many monsters share, spawn text is read from the map file when
  needed, and the wandering-monster index is stored flat: **−8 MB at login, −16.5 MB once playing (−4.3 / −6.5 MB)**.
- **Route caches:** expired route-distance maps are dropped and the cache is capped, the reverse-exit index is
  stored flat (**−8.6 MB** once errands have run), and old failed-search notes are pruned (up to **~10 MB**).
- **The memory line** in "Last 10 min" now also shows private memory — "memory 312 MB (private 240)" — the figure
  Task Manager shows, which doesn't count memory shared with other programs.

- **Light stays on:** walks starting and stopping no longer turn the Light switch off (it isn't a Manual/Auto mode
  default any more).
- **Dark rooms:** MudPilot joins a fight it can't see when a monster is attacking another player in the room, or a
  player is hitting one.
- **Dark rooms:** attacked where you can't see, MudPilot lights a carried torch or lantern before attacking (attacks
  typed into the dark came out as speech).

Party staying together:
- **Back from an update:** a follower's @rego to the leader is sent again if the game drops it (the party sat stopped
  until you pressed Rego).
- **Comeback:** a member in our room isn't fetched from its look-alike twin.
- **A member who logged off isn't fetched:** when a member drops and comes back in without answering @where, the
  leader holds and asks again instead of walking back to where they dropped (it once set off on a 175-room trip, and
  bought a raft for a member who was offline). A member who drops again while we walk to them calls the walk off;
  errands and portal waits skip members who are logged off.
- **A second '@party' crossing** (through a portal and straight back) is no longer swallowed as a repeat; members
  were left behind.
- **A member who escaped with sys goto** asks the leader to come back straight away, names the room it landed in,
  and is fetched even if it escapes right after a crossing; the leader no longer stops on the first step thinking
  it found them.

Pathing:
- **A locked door still shown closed** is no longer taken as open after going round it (a Go to looped on a dungeon
  cell door for minutes).
- **A party errand where every member was handed the item** walks on at once instead of asking nobody in a loop.

Updates:
- **A character parked in a lair room** waits the full 10 minutes before following an update after a cancelled
  follow or a long Go to.

Stock boards (no 'pro'):
- **Loops no longer stop for good after being knocked into a look-alike room:** the first "no exit" now looks
  before trying again, an old "no exit" from an earlier visit doesn't count towards a wall, and the "took you
  elsewhere twice" guard ignores rooms MudPilot only guessed at (in tests, 5 of 7 real loops stopped; now none).

## 0.8.302
- **Lights:** MudPilot keeps using the light you're holding (a moon-lamp isn't swapped for a torch), and when you're
  down to 2 torches it buys 10 more at the end of a lap or before a Go to (Settings → Moving: 'Torches: down to' /
  'buy this many').
- **Chat window:** ';' always sends several commands (the 'Split ;' box is gone), the same as the main command line;
  ';;' types a real ';'.

Party staying together:
- **Low-HP escapes in a party:** a member who escapes by sys goto is fetched again. The leader used to think they were
  still in the room and fight on without them.
- **After the leader's low-HP escape** (`sys goto`), members now follow its "come to me" message. When it came
  before the next 'par', or the last room they'd looked at still listed the leader, they stayed behind (a member
  sat in a trap area for 3½ minutes).
- **A restart mid-step** no longer puts the loop one room behind ("Off path") when two rooms look alike.

Doors:
- **A member's failed bash** is no longer read as the door opening, and "The door was already open." is understood
  (the leader kept sending 'open' for 45 s at an open door).

Gear:
- **Two-handed weapon back after a backstab:** an off-hand item you wear comes off first; if the game still refuses,
  MudPilot remembers the weapon is two-handed (it kept fighting with the backstab blade).
- **Regen gear skips items your class or race can't wear** (one character sent about 1,000 refused gear commands a
  day).
- **Stock boards:** "(Two handed)" and "(Weapon Hand)" are one weapon slot for Gear modes, regen gear and item
  spells; the weapon goes on first, the off-hand comes off before a two-hander, and regen gear never swaps your
  weapon. A weapon swap no longer sends 'remove' first (a refused wield left you bare-handed — all boards).
- **Backstab blade not in your pack:** MudPilot backstabs with what's in hand instead of re-sending 'eq' every 5 s.

Loot:
- **Piles of one item** (4 black diamonds) get one 'get' per item, up to 5 a look, instead of one 'get' and
  "couldn't pick up — leaving it here".
- **Coins dropped to make room** aren't picked straight back up, and aren't dropped twice in one look.
- **Auto-share** no longer sends 'share 0'.

Logon:
- **Creating a new character** no longer teaches logon steps with its sign-up answers (name, birth date, race…),
  which then typed themselves on the creation screens.

Windows:
- **New character on another board's saved BBS** loads that board's map, paths and Game Data.
- **Switching character with Settings open** no longer carries the last character's logon steps, Loot cash rows
  or PvP curse rows into the new one.
- **@ commands for "all my characters"** on a character with no BBS address are kept for that character.
- **Game Data and Record Path follow a board switch** (Paths → Run could start the wrong path).
- **Settings → BBS no longer deletes logon steps past the 6th box** when you edit one; a note says how many more
  there are.
- **Loot and General tab lists** (bank, then-loop, start loop) refill after a board switch or path import.
- **Best spots "Search again"** clicked twice no longer runs two searches.
- **A Players entry with no name** no longer breaks the Players list.
- **A hand-typed 'eq'** logs and keeps the item the game says you put on (not the word you typed), and nothing when
  the game refuses it.

Background route planning:
- **A bot Go to asked for while another route is being planned** (a comeback fetch, an errand) waits for it instead
  of reporting "no route" (comeback gave up on members standing on a reachable pier).
- **Stop during a Go to's last checks** really stops it.
- **An update restart waits for a route being planned,** so the character resumes its Go to after the restart.
- **An error in the route question** no longer leaves every later command silently dropped until a restart.
- **A remote @goto's y/n question** is released by the window's Stop, a loop pick or a typed move (it held 90 s).

Fights:
- **In the dark, a member's hit line no longer becomes a monster name** ('godstrike on …', 'punches …'): attacks
  at those names were wasted rounds ("Your command had no effect") and the made-up names counted as extra monsters.
- **Good bosses the game won't let you attack** are no longer walked round or stopped for once the game has refused
  a good monster.
- **A manual fight ends when you hang up and come back,** instead of taking the monster back over.

Updates:
- **A brief "Access is denied" while installing an update** is retried, instead of opening the old version and
  needing a second restart.
- **A zip of the other build kind** (source vs compiled) is refused without being added to the skip list, so it no
  longer blocks good updates for everyone on that install.
- **A character waiting in a lair room** now follows another MudPilot's update after 10 minutes as intended (the
  clock kept restarting).

Security:
- **BBS pages and broadcasts are treated as talk:** a page with a fake prompt in it ("[HP=1/MA=0]:") could set your
  HP and trigger a low-HP hang-up, or pose as a party member's telepath and run trusted @ commands. Page text no
  longer sets holds, blindness, combat or HP either.
- **Chat can't end a real hold** ("X gossips: You can move again" told the party @ok while still held).
- **The enter-realm answer only fires on a real prompt**, not on chat that quotes it.

## 0.8.301
- **One saved BBS for all your characters:** New character… asks which saved BBS it plays on and fills in the address,
  port, BBS menus and that BBS's map, Game Data and Players. Settings → BBS → "Use the saved BBS" keeps one copy for
  every character on that BBS (an edit reaches all of them; realm and character picks stay per character). Switching
  BBS now drops the old BBS's menu answers. @ commands you give a player now go to all your characters on that BBS,
  with a "Just this character" box and a button to share a character's existing list. Nobody listed still gets nothing.
- **Shield with the backstab weapon** (Settings → Combat): wear a shield with a one-handed backstab weapon; after the
  backstab, landed or not, the shield comes off and your normal (e.g. two-handed smash) weapon goes back on.
- *Good to know:* existing characters keep their own copy until you tick "Use the saved BBS". If a character has the
  wrong BBS's port or menu answers, pick the right BBS in Settings → BBS and tick the box.
- **Light with no light command:** the toolbar's Light switch now readies a torch or lantern you carry when no light
  command is set (before, nothing lit).

Party staying together:
- **When the leader logs off** (for an update, say), a follower no longer types the room's only command (it set off a
  spike trap). A real portal step is still followed.
- **A member who wasn't with us** no longer teaches the leader to '@party' a walk-through exit; the leader fetches
  them instead. Two members who miss a portal are both fetched, and a member being fetched isn't waited on at the
  portal.
- **A MudPilot member's @wait from another room** now makes the leader go back for them, instead of a hold that could
  leave both waiting.
- **A line drop just after a portal** is noted, so the member is found again.
- **@where while blind or in the dark** asks the board first, and looks again when blindness wears off (it gave the
  wrong room for minutes).
- **A member the leader can't see** (dark room, blind, sneaking) who answers @where "here with us" is asked again
  every 2 minutes, not every 30 s: each ask stopped the Go to, and in dark rooms the party could stand still for good
  (new in 0.8.300).
- **A long chat line no longer swallows the next game line** that comes in later (a long @where answer hid a
  room look, and the leader placed itself in the wrong room).
- **A follower's restart no longer wipes the leader's Rego** (each restart sends the leader @stop; two followers
  updating together lost the loop). The same member twice, or someone outside the party, still clears it.
- **Two @invites or @comebacks in the same second** both get answered (one was lost, or told "busy").
- **A say aimed at someone else** ("X says (to Sam) …") is no longer acted on by every MudPilot in the room.
- **Several @have asks at once** send one 'i'; answers keep their spacing ("3.7 hours - made…").
- A second member left behind at a walk-through exit is fetched too.

Cures and messages:
- **Your own poison** is cured when only 'par' shows it (a blow-dart trap left a healer poisoned for nearly 3 minutes).
  After 3 casts that don't take, it waits a minute.
- **Casting a cure on someone else** no longer clears your own poison; a member's cure that doesn't take isn't recast
  every 6 seconds forever.
- **Blindness from violet fluid** ends when it dries up (it stayed on 2 minutes).
- **A real hold stays real** when a guessed hold line fires during it; a missed "back on your feet" clears after 60 s.
- **A monster's death line is never learned as a bless wearing off** (and chat is never learned).

Pathing:
- **Go to no longer locks you out of an area after a restart:** when a hidden exit was searched for 20 times without
  luck, MudPilot treats it as a wall for a day and remembers that across restarts. If that exit turned out to be the
  only way in (the catacombs to the necromancer), the wall was dropped for the rest of the session but came back on
  the next restart, so every Go to there said "no way into that area at all". Now it's forgotten for good, and a Go to
  whose only way is such an exit tries it again.
- **Teleports aren't learned as exits:** a heal or rest sent before a `sys goto` landed was saved as a "way" to the
  temple. Saved bad ones are dropped.
- **Ways out that need an item** (a rope to climb out of Pit Bottom) get the item first instead of refusing the Go to.
- **An exit skipped for lack of its item** opens again once you have it.

Goto list:
- **@goto by name works without the punctuation** ("@goto alba river confluence" used to say "no match" for about
  1,000 Rooms.md names); same for the Goto window, Map search and the phone's room picker. `@goto 17-1626` works.
- **Renamed shops and NPCs** can be reached by their new name; Rename… works on search hits too.
- **One bad row in the Goto places file** no longer stops the whole list from opening.

MegaMUD files:
- **Settings import** reads MegaMUD's real keys (melee command, attack/multi/pre-attack spells, blesses, HP logoff,
  monster counts); toolbar buttons no longer overwrite settings.
- **Paths recorded before rooms were renamed** match again (about 20 more library paths).
- **Sending a path to another MudPilot** works for paths with stand-still commands and party portal moves.
- **Loop edits** are saved safely; an odd name line in one stock path file is read correctly.

Calculators:
- **Simulate:** protection from evil only counts against evil monsters.
- **Best case:** Accuracy items, Crits items, the weapon's own abilities and smash/bash are valued correctly.
- **Paradigm exp to next level** uses the game's own table (it showed 2.6G to go instead of 508M), also in @exp and
  training.
- **Combat calculator** starts with your real dodge.

## 0.8.300
- **Spawned monsters first:** when a monster splits or something crawls out of its corpse (gibbering horrors,
  stitched zombies), the party kills the smallest ones first instead of the big ones that add more. A leader's target
  no longer overrides that.

Security:
- **Phone page "No pairing" can't be used from another web site:** a hostile page opened on a phone on your
  Tailscale network could post commands to MudPilot. The page's own key header is now required too.
- **Pairing codes can't be guessed in parallel:** wrong tries sent at the same moment didn't count against the 5-try
  limit. They now do, one at a time.
- **Chat can't make MudPilot type logon answers:** a line like `Bob gossips: Please select a realm:` typed the realm
  number in the game. Once you're in, a logon prompt must start the line.
- **A password typed by hand at the login** no longer shows in Help → Copy diagnostics.

Party staying together (stock boards):
- A follower that missed one step now notices the leader has walked out, instead of thinking it's still there.
- After a Go to arrives without a member, the leader goes back for them (for 5 minutes after arriving, not after
  Stop or a move by hand), then carries on.
- A "didn't follow — fetching them" trip is no longer called off by the next 'par'.
- Nameless gang-house rooms no longer match any room name in a member's @where answer (that sent the leader through
  a locked door).
- Holds from Messages rules (tendrils, bola, entangle and so on) now tell the party @held and @ok, so the leader waits.
- Going back for a member found and then left behind again isn't delayed 2 minutes; the leader doesn't ask @where for
  a follower standing next to it.
- A follower whose own `@party sys goto` failed no longer asks a leader a map away for an invite every 30 s forever;
  it looks, then asks the leader to come for it.

Fights and resting:
- **A heal, bless or light spell mid-fight** was taken as the end of the fight, so the attack went out twice. Same for
  the attack put back after a combat gear swap.
- **During a low-HP escape** a heal no longer puts the attack back after `break`.
- **A follower waits for its own heal to land** (up to 2 s) before sitting down and holding the party with @wait.
- The rest reason in the log matches the numbers ("short of 'Rest until' 70% after our own spell").

Files and room tracking:
- **Damaged data files heal themselves:** a damaged or wrong-shaped file (Enemy list, Bosses, Goto places, paths and
  others) is set aside as `.damaged` and the last good hourly copy is put back, instead of crashing MudPilot or being
  wiped by the next save. Saves are atomic (no half-written files after a crash or a full disk). A full disk during a
  crash roll-back no longer stops MudPilot reopening.
- **Boards that echo your commands** (Omniverse): a room reprinted before your move's echo is no longer taken as the
  move's answer (it made the walker resync and send the step twice).

## 0.8.299
- **Doors only a party member can bash:** when the leader is too weak for a door, it now asks the strong member to
  bash it, instead of waiting for them to join in and then going off for the key.
- **Spend it all on a boss:** Game Data → Monsters → double-click a monster: a new box keeps casting your chosen spell
  below 'Min mana for combat spells' / 'only above N% mana', for bosses you want everything thrown at.
- **Bosses get everything:** a boss with a respawn timer now gets your hardest spell even below 'Min mana for combat
  spells' / 'only above N% mana' and past Max casts. Those settings are for everyday hunting. Switch it off with
  Settings → 'Bosses with a respawn timer: always the hardest-hitting spell'.
- **Loops remember their step across a restart:** after an update restart the loop carried on from the copy of the
  room nearest step 1, which on loops that pass a room twice skipped a stretch or went back. The step is now saved,
  and a restart caught mid-move no longer trusts the room it was leaving.

## 0.8.298
Party staying together:
- **Gold for tolls and fares actually arrives:** party gold went out as `give 50 gold Name`, which the game rejects
  (it needs `to`), and in gold crowns even when the leader carries platinum or runic coins. Members were left on the
  ship wharf. Gold now goes out as `give N <coin> to Name` in coins the leader really has (training cash too).
- **Ship fares:** a member the fare master turned away for too little money ("Learn to count…") now asks the leader
  for the fare.
- **Gates a member can't pass:** a loop or imported path through an exit a member can't use (level, class, race,
  alignment) no longer starts and leaves them behind; it says who can't go through. A follower turned back at a gate
  now tells a MudPilot leader, which goes back for them and stops routing through that exit for an hour.
- **Comeback:** a member re-sending @comeback no longer restarts the leader's trip every minute (it never arrived). In
  a party of two, a member who dropped out of the party is invited back. A 'par' from before the member dropped no
  longer counts. When the party disbands with two members missing, both are fetched.
- **Escapes:** a member that escapes by `sys goto` tells the leader where it landed (the leader used to walk on alone).
  Only a leader followed in the last 2 minutes is told, so a solo character never calls an old leader.
- **Blind followers** no longer think they've been left behind (every room says "You are blind") and hold the leader.
- **A stale portal wait** no longer wakes up much later somewhere else and sends a member back through the portal.
- **No waiting in a drowning room:** a portal regroup that lands in a room you drown in waits in the next safe room.
- **Look after a kill:** on boards where Enter doesn't show the room, the look after a kill was sometimes dropped and
  the party stepped out with a monster still there.
- **Chat can't stop the party:** someone saying a gate refusal line in chat no longer blocks that exit.

Safety and logging in:
- **Low-HP escape by `sys goto`** on boards that don't show the new room was read as a failure and hung up. It now
  looks right after the goto.
- **Townsfolk** (good or neutral NPCs) no longer set off the low-HP escape or hang-up; unknown monsters still do.
- **PvP hang-up on a realm whose own banner says "PVP Disabled"** (shown before you enter) no longer happens; a Server
  PvP Message still hangs up.
- **Stuck at a BBS menu:** a logon step can answer its menu again when another step brought it back (twice at most),
  instead of waiting 45 s and reconnecting.
- **Scheduled "relog"** now logs back in (it just went offline), and @relog / scheduled log on connect without
  freezing the window.
- **Stopped at full HP and mana** no longer sends `l` every 6 seconds.

Pathing and Go to:
- **Stuck inside an avoided area's pocket** (the Mausoleum and the Tomb): Go tos out of there no longer need a yes;
  you just walk out.
- **Keys you must wear** ("You must be wearing that item to use it!") are put on and tried again, and whatever they
  replaced goes back on afterwards.
- **Boss checks** now use the boss's own room, not the lair you're standing in.
- **Running away** from a fight tries another exit when the way back is a shut door.
- **Changing "route danger %"** now takes effect straight away.
- **Cutting through an avoided area** when the way round needs a raft fetched: the raft trip is counted, so you're
  asked again when the long way is far dearer (lost in 0.8.289).
- **Gang house names** (stock boards): never a name the map gives another room, a wrong one corrects itself on the
  next visit, and never a description line.

Items and windows:
- **A raft handed over by hand** during an @have round counts as theirs (no second raft bought).
- **"(Two handed)"** without a hyphen counts as a weapon in hand (no more "nothing wielded" upgrade alerts).
- **Map window** no longer crashes after switching to a board without the room it showed; Spellbook and the
  calculators work with no map data loaded; Font…, About and the Remote commands help don't open second copies.

## 0.8.297
- **Nobody left at a toll gate:** a member who couldn't pay a toll but was still in the party (just not following)
  was left behind. The party walked on for a couple of minutes until that member's @wait came in. The leader now
  stops and goes back as soon as it hears the member couldn't pay, then hands over the gold.
- **Toll money after a death:** a member who had died didn't know how much money they had until their next
  inventory check, so the leader didn't top them up before a walk through a toll gate. Unknown money now counts as
  none, so they get the usual 50 gold first.

## 0.8.296
- **Held members always say @held:** a member who knows a cure for being held (a priest with freedom) never told
  the party, assuming they'd cure it themselves. You can't cast while held, and the leader walked on. Held is now
  always reported, so the walk waits.
- **Nobody left behind after a comeback:** if the game dropped a member from the party while they were stuck, the
  leader came back for them, found them, and then walked off without inviting them back. Now a member that the last
  'par' doesn't list is invited back, and the trip carries on once they've joined.

## 0.8.295
- **Gang houses on stock boards:** the map data has no names for the gang house rooms, so stepping into one lost
  track of where you were and the map went blank. A step into one of these rooms along a known exit now keeps your
  place, and the room takes the name the game shows ("Entrance Green House Room"). Names are saved per board.
- **Goto lists gang houses:** a new "Gang houses" group with every house entrance on the map. A house you've been
  in shows its real name.

## 0.8.294

- **Back in after a low-HP hang-up: townsfolk don't count.** After hanging up at low HP in a party, MudPilot logs back in and hangs up again if monsters are still in the room. That check counted friendly townsfolk too, so a healer and a wounded messenger at the Temple Healer hung it up a second time. Good and neutral NPCs no longer count unless you've marked them Enemy. An unknown monster still counts.

## 0.8.293

- **A warning before you hide items in a room MudPilot isn't sure of.** If you type `hide <item>` where MudPilot can't tell which room you're in, it holds the command once and says why. That covers rooms with exact look-alikes on a board with no room-number command (one stretch of hills has 33 identical rooms), or more than one possible room. Type it again within 20 seconds to hide it there anyway. Plain `hide` (hiding yourself) and MudPilot's own stashing are never held.
- **A setting changed for you at the next start.** A file named `settings-set.json` in the data folder's `control` folder (for example `{"web_no_pair": true}`) is put into your settings the next time MudPilot starts, then renamed so it's only used once. A running MudPilot saves its settings all the time, so editing the settings file by hand while it runs gets written over; this waits for the next start instead.

## 0.8.292

- **The Black Ice Cavern book now works.** In the Tower bedroom (10/235) you get to the Black Ice Cavern by reading the red book on the nightstand. The map also has a book you can carry, so MudPilot looked for one in your pack, found none, and stopped with "no book left" before it ever typed `read book`. A room command that names something that is part of the room no longer needs one in your pack. Commands that use up a carried item, like the levitation potion at the waterfall, are still checked.
- **The phone stays paired.** The phone page kept its key in the browser's own storage, and phone browsers wipe that from sites you haven't opened for a week or so (iPhone Safari after 7 days), so you had to pair again. Pairing now also sets a long-lasting cookie that's renewed every time you open the page. It covers every MudPilot on the PC, and "Forget all phones" still cancels it.
- **Phone page without pairing (optional).** New box in Settings → Phone alerts: "No pairing". Any device on your Headscale/Tailscale network, or the PC itself, gets in without a code. It's off by default; a plain home-network address still has to pair.

## 0.8.291

- **Long says reach the convo box.** The game wraps a long `say` (yours or anyone's) onto two or three lines, and the convo box only took a say whose closing quote was on the first line, so long ones never showed up. The wrapped lines are now joined back into one entry. Yells and broadcasts get the same fix.

## 0.8.290

- **A party member grabbing the key you went for.** A Go to that fetches keys first (for example cross, runed and skull keys for a locked temple) asks the party for each key before going after it. If a member then picked up the drop before your `get`, the errand never noticed and stood there checking your own pack. Now "<member> picks up <the key>" gets them asked to hand it over right away, and a key further down the list is asked for again when its turn comes.

## 0.8.289

- **Go to walks round a run of dangerous lairs.** A way round used to win only if it was at most 30 rooms longer, so a party at level 23 going from the Darkwood Forest towards the Black Fortress took 445 rooms through eight green dragon lairs rather than a 487-room way with none. Each dangerous lair the way round avoids now earns it 15 more rooms, up to twice the length of the short way.
- **Low HP on a realm with goto's: escape instead of hanging up.** If "This realm has goto's" is on (Settings → Moving), low HP now sends `break` and then `sys goto` the first goto in your list (for example `sys goto sil`) instead of hanging up. If you're still in the same room a few seconds later, it hangs up as before. Turn it off with the new "Low HP on such a realm…" box under the goto's.

## 0.8.288
- **No more healing yourself over and over when you're already full.** If your max HP dropped since
  the last `st` (a drained stat, for example), MudPilot still counted against the old, higher max, so
  "full" looked like 89%. A priest with a 90% heal line then cast minor healing on itself every few
  seconds: each cast healed nothing and broke its meditation. Now, when `par` shows you at 100%, what
  you have is taken as your full HP until the next `st` says otherwise.

## 0.8.287
- **The weapon MudPilot grabs after the game takes yours off is now a better pick.** It used to go for
  the biggest damage number. Now it first looks for weapons magical enough to hurt the monsters in the
  room, then picks by damage per second of swinging, so a quick magic rapier beats a slow, non-magic
  greatsword. Weapons your class can't use are skipped.

## 0.8.286
- **When the game takes your weapon off, MudPilot wields another one (or stops).** Weapons that need
  a certain alignment come off by themselves once your alignment changes. A neutral-only weapon came
  off like that on re-entry ("Your … has been removed."). MudPilot carried on with its loop
  bare-handed through monsters that fists can't hurt, and the party went down. Now it re-reads your
  pack and wields the hardest-hitting other weapon you carry. If there's nothing else to wield, it
  stops the walk and tells you.
- **Route planning is about 3x faster.** The search that finds the way to a Go to target now runs as
  compiled C code instead of Python: a long Go to across Paradigm plans in roughly a third of the time,
  and the stock map is about 3.5x faster. That means less CPU on cheap mini PCs and VMs, and shorter
  "Calculating route…" waits.
  - The routes are exactly the same. All the game rules (doors, keys, levels, danger, room spells,
    teleports) are still the same Python code; only the search loop moved. Before this shipped, 6,600
    searches over 3,000 routes on both bundled maps were run both ways and every answer matched.
  - If the C part can't load on your computer, MudPilot quietly uses the Python search as before.
- **MudPilot now keeps its own performance history** in `perf.csv` in your data folder: CPU, memory,
  how slow the window got, and how busy and full the whole PC was, every 10 minutes, per character. If
  things start to bog down after a while, that file shows when and which character. It stays small
  (old rows are dropped past 512 KB).
- **A window that freezes for 2 seconds or more is logged** ("Window stalled …"), along with how busy
  the PC was at the time. At most one such line a minute.

## 0.8.285
- **Each MudPilot uses 20-40 MB less memory.** The map now keeps one copy of the text it repeats: room
  names, door descriptions and monster attack lines. Paradigm's map went from about 125 MB to 84 MB per
  copy, and the stock map from 68 MB to 46 MB. With several characters on one PC that adds up: six
  copies free about 200 MB.
  - Nothing about the map changed. Every room, exit and door is the same, and a check of 3,000 routes
    across both bundled maps gave identical results before and after. Route planning is about 10%
    faster as a side effect.
- **A minimized MudPilot uses about a third less CPU.** A window nobody can see no longer redraws its
  map, spell table, status bar and labels. It catches up the moment you bring it back. The game is
  still read and played at full speed the whole time. If you run several characters, minimize the
  ones you're not watching: a window that's only covered by another one still draws.
  - The map and the spell table also wait while you're on another tab.
- **The "Last 10 min" log line now shows CPU and memory**, for example "CPU 14% of a core, memory
  260 MB". It shows which character costs what, and whether memory creeps up over a long run.

## 0.8.284
- **Min monsters no longer walks a party past monsters that can hold or knock someone down.** With
  Min monsters at 3, a party walked straight past single wraith spiders and gnaj golems. One member
  held or knocked down as the rest walk on gets left behind, and a split party is slower, not faster.
  In a party, a monster that can hold, stun or knock a member down is now fought whatever Min
  monsters says. This uses the same box as Eco: **In a party, still fight monsters that can hold, stun
  or knock you down**.
  - Solo, or for monsters that can't hold or knock down, Min monsters works as before.

## 0.8.283
- **An attack you order is never overridden.** Telling MudPilot to attack something, typed or sent by
  `@do a tap` from a party member, now keeps that monster a target in that room until it dies or you
  leave. Nothing automatic breaks it off.
  - `@do` attacks and spells at a monster now start the hand-fight override, the same as ones you type.
  - Found on the ancient tapestry: the map has it at 0 exp and 9999 HP, so MudPilot read it as "can't be
    killed" (like the pyramid's stone sphinx). It broke combat every 4 seconds, through `@enemy` and
    through `@do a tap`.
- **Setting a monster to enemy means fight it.** `@enemy <monster>` (or Game Data → Monsters) now
  wins over "can't be killed", "skip 0-exp monsters" and "not hostile".

## 0.8.282
- **Fixed: a boss with its guards got one single-target spell instead of the area spell.** A boss that
  respawns on a timer gets your hardest-hitting spell — that's right when it's alone. In a pit with a
  hydra and six heads it sent necromantic bolt at the hydra, every head moved to protect it, and three
  heads tore a mage down to a quarter of his HP before a second round. A crowded room (your **Use
  area spells when there are at least N**) now gets the area spell. A boss alone, or with fewer than
  N monsters, still gets the hardest-hitting spell.

## 0.8.281
- **Party members no longer ask each other to pick up coins.** A follower that was full telepathed
  `@do get 2 gold crowns` to the leader in every room. It asked about coins it couldn't carry, and
  about the few it dropped to be able to move. Now each MudPilot decides for itself, from its own Loot
  settings, whether it wants coins lying on the floor.
  - A follower that's too heavy to move still drops a few coins to get going.
  - Asking a stronger member to carry a heavy *item* (armour, weapons) is unchanged.

## 0.8.280
- **Fixed: Responses written the way you type them never fired.** A rule like `br kill {1}` → `kill {1}`
  waited for a message that literally read "br kill {1}". The game shows a broadcast without the `br`
  (`Broadcast from Bob "kill orc"`), and only `*` counted as a wildcard in the **When** pattern.
  - A leading `br` / `bg` / `tele` / `say` / `gos` in the pattern is now dropped.
  - `{1}`, `$1` and `%1` work as wildcards in the pattern as well as `*`, and `$1` works in the response.
  - A wildcard at the end of the pattern takes a monster name with spaces: `kill large ghoul`.
  - Who may trigger a rule and the odd-text guard are unchanged.
- **Joins the party's fight in a dark room.** In the dark the room list is empty. Until now MudPilot
  only picked up a monster there when a member "moves to attack" it or it swung at the party. A
  caster's spell gesture ("…points a finger at the scorpion crab") and a member's hit ("…slashes the
  barrow wight for 40 damage!") now put that monster on the list too, and MudPilot attacks it.
  - Party members only, and only in a dark or blind room. A member just looking at something doesn't count.

## 0.8.279
- **A Mystic on the default melee command is now told so.** A Mystic backstabbed a carrion crawler for 73
  and then sat on the realm's own swing for the rest of the fight — crits of 14 to 25 where they are
  usually 50 to 70. A Mystic's punch, `pu {target}`, costs no kai and hits far harder, and while a
  plain `a {target}` is set the command that should go out when a backstab lands is skipped as
  pointless (for most classes it genuinely is — the realm is already swinging for you). MudPilot now
  says this once in the log when it sees a Mystic still on a plain attack command, naming the setting.
  - It only says so. Changing it is yours: **Settings → Combat → Melee attack command**.
  - Mystic only. The best command for the other classes is not guessed at.

## 0.8.278
- **Short for a toll now sends you to the bank instead of standing at the gate.** At the Silvermere
  gates: "You do not have enough to cover the toll of 5 gold crowns." — and the walk kept sending `e`
  into the same answer. The bank run already existed and "Short for a toll: go to the bank and
  withdraw it first" was already on; it only ever ran when the map said there was a toll on the path
  we planned. Nothing read the gate turning us away. Now that line starts the trip itself.
  - Works out how short you are — the toll in copper, less what you are carrying — and draws only the
    difference, so 300 copper in hand against a 500 copper toll fetches 200 and not the lot.
  - Reads copper, silver, gold, platinum and runic crowns.
  - Walks back to the gate afterwards and carries on.
  - Once per gate per ten minutes, so an empty account cannot loop between the gate and the bank.
  - With the Settings box off it says so in the log and does nothing else.

## 0.8.277
- **Fixed: losing a whole fight to weapon swaps, then trying to sneak next to a dragon.** In the Dragon
  Nest the backstab blade went on, came straight off again, and then `sn` went out with two dragons in
  the room — "You may not sneak right now!" — while the character never swung once. Equipping a weapon
  makes the realm print `*Combat Off*`, and that line was wiping the room's monster list on the
  assumption that combat ended because something died. Every sneak check reads that list, so the bot's
  own weapon swap was telling it the room was empty.
  - A `*Combat Off*` within 2.5 seconds of your own eq / remove no longer clears the monster list.
    Nothing died and nothing left, so what we were already holding is still the truth.
  - The three places that send `sn` now hold off while the room is waiting for a fresh look, instead of
    reading "no monsters listed" as "no monsters here". The look comes back in about a second and a half,
    so a sneak is delayed by a beat rather than stopped.

## 0.8.276
- **Go to keeps out of dark lairs you have no light for.** Some rooms are too dark to see in without a light, and
  their monsters follow you and pile up. Routes now treat those rooms like a dangerous lair and go another way when
  there is one. The Diamond Mine Go to now goes through the gold mines, not Gnaj's pitch-black tunnels. Rooms count
  as lit if your worn Illumination, a light spell (the Light switch) or a light you carry with "Ready a carried
  light" on is enough to see in them.
  - Rooms no light can help in (pyramid level 2) are walked as before.
  - With "Ready a carried light" on, a Go to that has no way round buys a light strong enough first (a torch or a
    lantern from the nearest shop), then plans the Go to again.
  - With it off, the log says how to fix it: turn it on, or set a light spell.
  - Best spots still offers dark areas (a lantern opens them).

## 0.8.275
- **Monsters that walk in while you step into a dark room now stop the walk too.** In the dark the room never lists
  anyone, so "A large ghoul lopes into the room…", "…strides in from nowhere" and "A shade materializes in the room"
  came and went while the walk stepped on. Monsters that arrive as you step into a dark room now go on that room's
  list. The walk stops and you fight them first. If one was really in the room you left, the attack gets "Your
  command had no effect" and it comes off the list.

## 0.8.274
- **No more walking away from monsters in the dark.** Walking pitch-black tunnels with no light, a monster that hit
  you didn't stop the walk: the dark room's monster list was empty, so the next step went out. The monsters followed,
  more joined on the way, and three or four were hitting at once. Now a monster that attacks you or walks in while
  you're in the dark stops the walk. You stand and fight it, and the walk goes on once it's been quiet for 5 seconds
  (at most 40 seconds in one room).
- Some monster spells arrive with no capital letter ("big gnaj zombie fires a blast of energy at you…"). Those weren't
  read as a monster at all, so in the dark the monster never went on the room's list. They are now.

## 0.8.273
- **Boss kill / respawn times take decimals.** Typing "1.25h" in Set kill time read as 25 hours ago. Decimals now
  count (1.25h = 1h 15m, .5h = 30 minutes), "1:15" means 1h 15m, and a plain number is minutes.

## 0.8.272
- **No more automatic sys goto.** A party member who died and came back in the temple kept sending `@comeback` to
  the leader, once a minute. The leader set off to fetch them; stopped, the next `@comeback` set it off again, and
  this time the Go to took a `sys goto` — the whole party left a boss fight, and the sys goto can't be used again for
  a day. Three changes:
  - After a death a follower no longer asks the leader to come for it (nothing restarts by itself after a death).
  - Only a Go to you start yourself uses a sys goto. A Go to started by a party member's `@comeback`, an errand or
    anything else automatic walks (or uses an item token if you carry one).
  - Once you Stop going after a member, their `@comeback` is ignored for 30 minutes. Go to them yourself to fetch
    them sooner.

## 0.8.271
- **No looking toward sounds while on the move.** "You hear movement to the …" made MudPilot look that way even
  just after a step or while running from a fight. The look's answer could arrive before the next room and be read
  as where you were, and the walk then ran into walls. It now only looks toward a sound when it hasn't just stepped
  or run (resting or fighting on a loop still listens).
- **`@auto-listen on/off`** switches Listen remotely, like the other @auto- switches. Over gangpath
  (`bg @auto-listen off`) it reaches the whole party at once.

## 0.8.270
- **One refusal covers every good monster.** Once the game refuses an attack on a good monster ("feeling of guilt" or
  "turn off your evil warnings"), MudPilot stops going for any good monster for the rest of the session instead of
  trying each one in turn. Evil monsters are still fought as usual.

## 0.8.269
- **"You are overcome with a feeling of guilt and break off your attack."** With "Also attack good monsters" ticked,
  a good character kept swinging at the boatman every few seconds; the game refuses every time. MudPilot now reads
  that line like the "turn off your evil warnings" refusal and leaves that monster alone for the session.
- **Town guards aren't dangerous lairs for a good or neutral character.** A Go to warned that Sheriff Lionheart's and
  the guardsmen's corners were deadly (thousands of percent of your HP) because "Also attack good monsters" was
  ticked. Good monsters only count as danger on the way if your character is evil (Outlaw or worse) or one has
  attacked you unprovoked.

## 0.8.268
- **Followers no longer go looking for their leader.** After a party broke up (a death, hang-ups), a follower would
  walk off on its own to wherever the leader was — over 150 rooms across town in one case — or, when the leader
  hadn't answered yet (still at the login menu), back into the room where the party had just been killed. Now a
  follower stays where it is and asks the leader to come for it, once a minute. It only goes to the leader when the
  leader asks it to come (a teleport's "come to me").

## 0.8.267
- **A small monster with a boss's name is no longer counted as the boss.** Killing an ordinary "dark mage" (shown
  as "small dark mage", 200 exp) on the Black House stairs went down as a kill of the 2,000,000-exp Dark Mage boss,
  and its timer said it was dead. A same-name monster now only counts as the boss in the boss's own room, and the
  exp has to be at least a tenth of what the boss is worth (a party's split share still counts).

## 0.8.266
- **Party finds itself again after a server outage.** When the game comes back, characters can log in to different
  rooms. The leader read "You don't see X here!" as "not logged in yet" and waited for a "just entered the Realm" line
  that had already gone by; now, if they're on the `who` list it just read, it asks where they are and goes to get
  them. Followers also ask their leader to have them back after a long outage (this used to stop after 30 minutes).
- **Bosses list: only the ones you're farming.** A boss gets on the list when you kill it, as before, but once it has
  been back up for 48 hours without another kill it drops off (its kill history is kept, so the next kill brings it
  straight back). Bosses you add yourself or tick Hunt on stay until you remove them.
- **Bosses tab: search to add.** Type part of a name and a list of matching monsters shows up (bosses first, with
  their respawn time and exp); pick one and press Add (or double-click it).

## 0.8.265
- **Go to no longer freezes on routes with gates inside gates.** Where a way through is opened from somewhere else (a
  lever, a push block) and the walk to *that* is behind another such gate, the planner tried up to 40 starting points
  for every gate at every level — millions of route searches. A Go to into the Storm Fortress sat on "Calculating
  route" for minutes with the window stalling every 30 s; the same plan now takes about 6 s.

## 0.8.264
- **Running from a "Run" monster no longer blocks your route.** Leaving a room because a monster set to Run (Game Data
  → Monsters — the gigantic black ooze by default) walked in counted as running from the room's *other* monster. Twice,
  and that monster was marked too strong for 30 minutes and its room routed round — when it was the only way through,
  Go to stopped with "No walkable route". Only real low-HP runs count now.

## 0.8.263
- **The party stays together after an update.** Two things split it: on boards that answer "You don't see X here!"
  (with an exclamation mark), the leader's invite on getting back in wasn't seen to have missed, so it walked off on
  its loop without the member who wasn't back yet — it now waits and fetches them. And if the leader logged off first,
  a follower could briefly join another member and come back asking that member for an invite; a member who follows
  someone now answers "I follow <leader> — ask <leader>", and the asker switches to the real leader.

## 0.8.262
- **No more looking every 6 seconds next to a monster it won't fight.** Standing still with a boss it stops short of
  (or an ignored monster) in the room counted as "busy", so it sent a look every few seconds for as long as it waited.
  Only a monster it would actually fight keeps it checking that often now; otherwise it's the idle keep-alive (8 min).
  Anything that attacks you still shows up by itself.
- **Enter in a pitch-dark room no longer teaches "this board needs 'l'".** In the dark, Enter only answers "The room is
  very dark", which wasn't counted as an answer — three of those and every later Enter went out as a look. It now
  counts, and the old learned setting is forgotten once (boards that really need 'l' learn it again in three Enters).

## 0.8.261
- **Never attacking the room next door after a "heard something" look.** When MudPilot hears movement it looks that way
  (`l e`). If an earlier look of its own had never been answered, that peek's answer — the room next door — was taken
  as your room, and from then on every answer was one behind: it kept swinging at a monster in the next room ("Your
  command had no effect.") while your real room was read as the peek. A look the game hasn't answered within 8 s is
  now dropped, so each answer goes to the right command.

## 0.8.260
- **Meditate first (for healers).** New in Settings → Heal & rest → Rest: *Meditate first (healers)*. While your mana
  isn't full, MudPilot meditates instead of resting even when it's HP that's low, and your usual out-of-fight heals
  turn the mana into HP. Once mana is full and HP is still short of *Rest until HP*, it rests. Needs a meditate
  command; off until you tick it.

## 0.8.259
- **No more attacking a monster that isn't there in a dark room.** In the dark the room never shows, so a monster that
  had walked in (or hit you) stayed on MudPilot's list after it left, and it kept sending `bash <monster>` every few
  seconds — "Your command had no effect." each time. That answer to your own attack now takes the monster off the
  list. If it walks back in or attacks again, MudPilot fights it again straight away.

## 0.8.258
- **Boards where Enter doesn't show the room: always `l`.** Once MudPilot has learned that a blank Enter brings back only
  the prompt, every look it does goes out as `l` (a second one within 3 s of a look is dropped). Before, a look within
  a few seconds of the last room view still went out as a blind Enter — most of them are "look again after the fight".
  It's also remembered for that character, so it isn't learned again after every reconnect.
- **Pre-attack spell on a laggy connection.** An out-of-combat room spell counted as cast if nothing was refused
  within 0.4 s. On a board ~1 s away, "You have already cast a spell this round!" came later, so it went straight to
  melee and never cast it. The wait now follows how quickly the game answers you (the step → room shown time).
- **Your own Rego or loop pick tries a "too strong" monster again.** After running from the same monster twice,
  MudPilot leaves it alone for 30 minutes. Rego, or picking a loop or path yourself, now clears that (like your own
  Go to already did), so a loop on that monster's room fights it again.

### Good to know
- **⏩ while Hands off is on** now says Hands off is on instead of "carrying on": with Hands off nothing automatic
  happens, resting included, until you switch it off.

## 0.8.257
- **Bring a member back in by itself once the room is clear.** New in Settings → Remote → Bring back in by page:
  - *Go straight to waiting* (for the member who hangs up): after a low-HP hang-up in a party, it reconnects at once
    and waits at the MajorMUD menu, instead of logging back in twice to look. That makes a higher hang-up level cheap.
  - *When I lead: bring a member who dropped back in by myself once my room is clear* (for the leader): when a party
    member drops, the leader pages them back in once its room has had no monsters and no combat for a few seconds,
    again every 45 s (up to 8 times) until they're in; the usual comeback then invites them.
  The member still has to let the leader @relog them (Remote tab, 'hangup'). Both are off until you tick them.

## 0.8.256
- **Monsters shooting at you from the room are fought back.** A line like "The dark goblin archer shoots an arrow
  at you" was read as a monster called "dark goblin archer shoots an", which isn't one, so an archer you hadn't seen
  could shoot you for minutes until you typed `look`. The attacker's name is now found before the verb, so it goes on
  the room's list and is fought straight away.
- **Gold pickup on boards that want an amount.** Some stock boards answer "g gold crown" with
  "Syntax: GET {Amount} {Currency}", so dropped gold was left on the floor. MudPilot now notices that answer and picks
  gold up as "get 3 gold" (with the amount from the drop line) from then on.

## 0.8.255
- **Boards where Enter doesn't show the room.** On some stock boards a blank Enter only brings back the prompt, and
  you have to type `look` to see the room. MudPilot looked with Enter, so on those boards it was working blind: it
  kept attacking monsters that had died and missed ones that had come in. It now notices this by itself (three Enters
  in a row that show no room) and looks with `l` instead. It only does that when it hasn't seen the room for a few
  seconds, so it doesn't fill the screen with full room descriptions. Boards where Enter shows the room are unchanged.

## 0.8.254
- **Bosses with a respawn timer: the big spell only if it out-hits your melee.** Since 0.8.251 a character with no
  attack spells set cast its hardest spell at any timed boss. For a fighter-type class that could be a weak spell
  (acid jet at ~80 a round instead of ~200 from melee) and it cost a fight. Now it only casts when the spell does
  more a round than your own melee has been doing; before your rounds are known, only full casters use it.
- **Round line: bow hits count against the monster.** "You loose an arrow and strike X" was counted as a round
  against "arrow", so its damage was missing from the monster's running total.
- **Round line: the killing round says "dead".** It used to show a share of MME's HP (like "477 / 800 (60%)") even
  though the monster had died — it had been hurt earlier, or MME's figure is high.

## 0.8.253
- **The leader checks the party before moving on.** A member who just joined or came back in was counted as full HP
  until the next `par`, so the leader could walk on a second after someone rejoined at 12% HP. Now the leader reads
  `par` first whenever someone joins, rejoins, or takes a big hit (15% of their HP since the last `par`), whatever the
  par interval, then waits for anyone who needs to rest.
- **Back in under the hang-up line: hang up again if a monster shows up.** After a low-HP hang-up, coming back in
  still under the line keeps you in a quiet room. But if a monster then turns up before HP is back over the line,
  MudPilot hangs up again (the relog limit still applies), instead of fighting at 13% HP.
- **"PVP Disabled" isn't a PvP realm.** A realm banner reading "PVP Disabled" was taken as a PvP-only menu and switched
  "This is a PvP realm" on. Where the game says PvP is disabled, area spells no longer wait for other players in the
  room (a downed party member stopped them for a whole fight).
- **No more swinging at a monster the game won't let you attack.** "To do this action, you must turn off your evil
  warnings" now puts that monster on a leave-alone list for the session, instead of re-sending the attack every few
  seconds.
- **A bless or heal no longer costs the first swing.** With a dangerous-fight opener set, a bless cast on walking in
  made the opener wait a whole round for the spell slot, with no attack. Now you engage at once and the opener goes
  next round. An opener the game twice answers with "Your command had no effect" is left out for the session.

## 0.8.252
- **Dangerous-lair warning: no more pop-up.** A Go to past a dangerous lair now shows a flashing yellow "Dangerous lair
  ahead" badge on the toolbar instead of a window. It still waits 10 s before walking on. Click the badge to see which
  lairs, and to cancel or stop the Go to.
- **Fewer false dangerous-lair warnings.** A lair that can hold 4 monsters was judged as if all 4 were its hardest
  hitter, even when 10 kinds spawn there and most are weak. The warning (and Preview route) now counts one of the
  worst plus average ones for the rest. Route planning still keeps out of lairs the old way.

## 0.8.251
- **Typing a bless name no longer casts half of it.** In Settings → Bless, each letter you typed went live at once,
  so typing 'smit' cast 's' (a move south), 'sm' and 'smi' first. A bless slot now takes effect when you leave the
  box, or once you've stopped typing for a moment with a spell name it knows. Party bless slots too.
- **A mana floor for each bless slot.** Settings → Bless has a Min MA % box on every Bless spells and Party bless
  slot: that bless only goes out above that mana (or Kai) %. Blank = the "Don't bless below MA %" line. For example,
  keep tiger blank and give boar 90, so boar only runs while there's Kai to spare.
- **A third heal.** Settings → Heal & rest has a Greater heal under Minor and Major, and the Party tab has a
  Greater party heal too. The biggest heal whose HP line you're under goes out, for example mihe below 90, mahe
  below 80, grhe below 70. If you can't afford it, the next one down goes instead. Blank = not used, as before.
- **Smart backstab (off unless you tick it).** Settings → Combat → "Smart backstab" learns, per monster, how often
  your backstab lands. A monster it lands on fewer than 1 time in 5 (after 5 tries) gets your melee attack
  instead. Every 15th time it tries the backstab again, since your stealth improves as you level.

## 0.8.250
- **Sneaking again after a monster swings.** Right after being swung at (running past a monster), it sends sneak
  and waits for the answer before stepping on. If the game says "You may not sneak right now!", it waits for the
  round to pass and tries again; a second no walks on as before. Before, the sneak went out with the move, the
  game's no came after it had left the room, and the next rooms went by unsneaked. A room it couldn't sneak in is
  tried again the next time through.
- **Bosses get your hardest-hitting spell, with no setup.** A monster with a respawn timer (MME's regen time) is
  fought with the spell you know that does it the most damage, even if you have no attack spells set. Your own
  spell for it in Game Data → Monsters still wins, and the mana you keep back for heals is still kept. Settings →
  Combat → "Bosses with a respawn timer: always the hardest-hitting spell I know" turns it off.
- **Small gibbering horrors first.** They're attacked before the bigger ones by default, so the room doesn't fill
  up. Set it to Normal in Game Data → Monsters to undo.
- **Far fewer 'abil' reads.** MudPilot's own walking and errands (searching for a hidden exit, a route's lever or
  barrier, stashing the raft, handing the party gold or items, drinking a route's potion) no longer count as
  possible quest steps. What you type, what a leader has you do (@do), and talking to someone still do.

## 0.8.249
- **Sys goto's under any spelling.** A sys goto learned as you typed it ('kha') now counts for the one in Settings →
  Moving → Goto's ('khaz'), since the game takes either. Before, the typed one was never planned with, so a
  walk back to Khazarad went by 'sys goto sil' and through the Silvermere toll gate. A sys goto you type that
  isn't in the list is planned with too.
- **Sys goto landings learned right.** A follower that the leader walked on straight after a sys goto learned that
  next room as where the sys goto lands. Now it learns only the room it actually lands in, and a landing that's
  plainly wrong (Silvermere's and Khazarad's are known) is forgotten by itself.

## 0.8.248
- **Nobody is left at a toll gate.** The leader hands gold to a member who can't pay before the party walks through
  a toll. This was skipped when the walk started right after the party-items check.
- **The leader goes back for a member who didn't make it through.** A member who couldn't pay a toll, or who sends
  @wait from outside the party a few minutes after dropping out of it, is fetched like a member who stopped
  following: the walk holds and the leader goes back for them. Before, the toll message was put off "until we're
  together", and the @wait was dropped as "not in the party any more".
- **A follower left behind asks to be fetched.** A minute after it's been left behind and is no longer in the
  leader's party, it asks the leader to come back for it (@comeback with its room), every 2 minutes. Before, it
  only sent @wait.

## 0.8.247
- **After an update the leader waits for the whole party.** Back from a restart, everyone who was in the party
  counts as away: a member's automatic @rego waits until they're following again (up to "Comeback: wait for a
  dropped member", 5 min by default), then carries on and says who didn't come back. Before, a member whose
  "stop until I'm back" didn't arrive (the leader had already closed) was left behind.
- **An old death no longer follows a character through restarts.** The "died — nothing walks until you start it"
  hold is only carried over a restart within the hour, and fighting again since the death clears it.
- **A follower keeps asking to be taken back.** If it can't go to its leader, it asks the leader to come back for
  it (once a minute); after 5 minutes it says so but keeps asking, for up to half an hour, instead of giving up.

## 0.8.246
- **The round line shows the fight's total.** With Settings → Combat → "Show my damage at the end of each round" on,
  the "» Round:" line now ends with the whole fight's damage to the monster, and how much of its HP that is when the
  map knows it — e.g. `· 1,310 / 2,000 (66%) total to cave bear`. Party members' hits on it count too (shown with
  "(yours …)" for your part). It starts again when the monster dies, leaves, or you move on.
- Includes 0.8.245 (failed room commands retried; no leftover walls).

## 0.8.245
- **Room commands that only work now and then are tried again.** On the way to the necromancer, 'clear rubble' at
  the Crumbling Ruin entrance sometimes says "you fail to unblock the entrance" — the 'no exit' after it was taken as
  a wall, and the Go to stopped. Now a failed room command ("you fail to…") waits a moment and tries again, up to 10
  times, and an exit a room command opens is never walled after the command was just tried there.
- **"No way into that area" after "the only way — staying with it" is fixed.** The exit was left walled for two
  hours, so every Go to after (Rego included) found no route. The wall is cleared now, and an exit the room shows
  open again (opened by hand) is planned with straight away.

## 0.8.244
- **@auto-all is the Hands off switch now, as in MegaMUD.** `@auto-all off` turns Hands off on (the orange bar
  shows, nothing automatic); `@auto-all on` switches it off again and carries on with the walk it stopped; a bare
  `@auto-all` says which. The bar, Settings and @auto-all always agree. Works from a party member and typed in your
  own command line (it's no longer said out loud in the room).
- **Hands off also means no hang-ups.** While it's on (the bar, the mode or `@auto-all off`) MudPilot never hangs
  up or logs out by itself: no low-HP, PvP, player/enemy, message-rule or "died" hang-ups, and scheduled log offs /
  relogs are skipped. A party member's `@hangup` / `@relog` is refused too (MegaMUD's all-off mode, unless "Allow
  @hangup in all-off mode" is ticked). Your own ☎ button still works, and the line is still dropped and reconnected
  if it goes dead. Switch Hands off off and hang-ups are back as normal.

## 0.8.243

- **A party Go to no longer swaps a short way for a deadly one just because a member's item isn't known.** When the
  short way needs an item every walker must carry (a mine pass, an idol) and MudPilot didn't know whether every member
  had one, it took the way that needs nothing — even 8× longer through dozens of lairs that out-damage the party (a
  party was killed that way by the red worms in the Cracked Tunnel). Now that swap only happens when the other way is
  no more dangerous; otherwise it keeps the short way and the party's `@have` check sorts out the item.

## 0.8.242

- **Go to uses the realm's goto's while leading a party.** With "This realm has goto's" ticked (Settings → Moving), a
  leader's Go to now takes a `sys goto …` when it saves enough walking, the same as solo: the party is told
  `@party sys goto …` as it goes, the walk waits where it lands until everyone's there and back in the party
  (anyone missing after 10 s is asked again; after a minute it stops and says who), then carries on. That goes for
  every Go to MudPilot makes itself too — boss hunts away from the loop and the walk back (whichever goto lands nearest
  the loop), errands and supply runs. Teleport tokens
  stay solo-only, since everyone would need one. Also fixed: the goto's were only planned when "use a teleport
  token" was ticked as well.

## 0.8.241

- **Out of mana mid-fight no longer walks away by default.** A level-50+ caster with no mana left for a spell that hurts
  the monster used to back off a room and rest — the monster usually followed and it made a pile. That's now a setting,
  **off** by default (Settings → Moving → Running and searching: "Out of mana mid-fight: back off a room and rest"); off,
  it stays and waits for its next spell. Switched on, it never backs off into a lair room.

## 0.8.240

- **One Goto button.** The Goto, Run and Sneak buttons all opened the same list; now there's just **Goto**, and its
  window has a **How: Walk / Run / Sneak by** choice for the room you pick (Run and Sneak by work exactly as the old
  buttons did). It remembers how you went last time.
- **@forget, as in MegaMUD.** A member who leaves the party on purpose sends `@forget` to the leader (MudPilot does it
  for you when you type `leave`): the leader stops asking `@where`, fetching them, re-inviting them and waiting for
  them, until they ask back in (`@invite`) or you invite them. `@forget <name>` forgets someone else.
- **No more armour recast every round when the leader asks for a heal.** A member's heal sent by the leader (`@do grhe …`)
  that the game refused ("You have already cast a spell this round!") was blamed on the member's own bless from a moment
  before — the bless counted as "not up", went out again the next round, and the heal was refused again, over and over.
  Now a spell the leader asks for is that round's spell: your own blesses wait their turn, a refusal is the heal's, and
  the heal is tried again next round (twice at most).

## 0.8.238

- **A character who can't use the item an exit needs now stops and says so**, instead of calling it "no exit". On the
  way to the necromancer, a class that can't wield the titanium fork got "You may not use that weapon." at the fork
  walls; the "no exit" after it was taken as a wall, and every Go to there afterwards said "MME's map has no way into
  that area at all". Now it stops with "you can't use the titanium fork … let the leader go first and do it for the
  party", and the exit isn't marked as missing.

## 0.8.237

- **Party items: no more "asked the party twice … someone still has none" when everyone has it.** A Go to that needs
  everyone to carry something (a raft or skiff or canoe, plus a levitation potion) gave up after the leader bought the
  last member their raft, because a member who already had their own raft (answered "yes") wasn't counted — only
  ones the leader handed over were. A member's own "yes" now counts too, so the leader walks.

## 0.8.236

- **Much less CPU.** The window relabelled every part of its status display 20 times a second, even when nothing had
  changed, and that was most of what MudPilot cost the computer. Now a label is only touched when its text changes, the
  status display updates 5 times a second, and the round timers aren't redrawn while nothing is counting down. The game
  is still read and acted on just as often as before (in fact a little more often, since each pass is now cheaper).
  On a test machine: idle 13.7% → 2.4% of a core, walking and fighting 10.2% → about 5%.

## 0.8.235

- **Leader no longer sits resting at 100% after a party wait.** If the leader started waiting for a member while it was
  under its own rest line, it rested, then kept "Resting while we wait" after everyone was back to full, until you
  skipped it. It now re-checks the party while it sits, and gets up when they're over the line or the wait times out.
- **New monster attitude: Run** (Game Data → Monsters, next to Enemy / Neutral / Friend): leave the room when it's
  there. MudPilot ships the **gigantic black ooze** set to Run; set it to anything else yourself and yours wins. In a
  party only the leader runs (the party follows).

## 0.8.234

- **The stock Tomb Loop works** (Silvermere graveyard's tomb vaults, barrow wights). It came up as "not matched to MME's map",
  so MudPilot couldn't walk to it or get back onto it. Commands a path does where you stand (its eight `pull lever` steps)
  were being counted as moves. Now they're done in place, and if the hidden alcove a lever opens isn't open when you get
  there, MudPilot goes back and pulls that lever again (no hurrying — the party fights as usual on the way).
- The same fix matches seven more stock MegaMUD paths that used to fail: the Wererat loop, the Dhelvanen trade loop,
  Ancient Crypt → minotaur, Mausoleum third floor → Ozrin, and the Darkened Tunnels ↔ Master Assassin paths.
- Saved path matches are redone once after updating (a few seconds in the background), and a step done where you stand
  is never learned as an exit.

## 0.8.233
- Running low on mana: when the leader backs off a room to rest for mana, it no longer tells the party @panic. That made every member run too. The party just follows it to the next room. A real run (low HP) still says @panic.
- Game Data → Items: a **Drop** button next to Auto-stash. Pick items (Ctrl/Shift for several) and they're never picked up, and dropped when they turn up in your pack, for example the books a room command like "pull book" hands you.

## 0.8.232
- Party items: the leader no longer asks a member to hand back something the walk needs everyone to carry (like a levitation potion it had just given them). That left the member without one and the Go to was refused.
- Party items: once the leader has handed every member what the walk needs, it walks. Before, it asked again and could give up after two rounds.
- Conversations: a member's notices to the leader ("can't sneak: heavy gear…", "Quest flag: …", "teleported - come to me…") now show even with the @ / bot filter off, so they don't scroll away on the main screen. Routine answers like {ok} stay hidden.

## 0.8.231
- Go to list: right-click a room → **Show on map** opens the Map window centred on it, to see the area around it. It doesn't walk.

## 0.8.230
- Darkness: a fight in a dark room restarts the wait to see (up to "wait at most"), since more may be in there. Before, the party walked on blind as soon as the last monster died.
- Darkness: once one room has waited the full time and is still dark, the rest of that darkness is walked, unless something attacks. A big darkness covers many rooms for minutes; it used to cost a full wait in each one. Seeing again ends it, and the next darkness holds afresh.
- Darkness: when MudPilot isn't sure which room it's in (alike rooms in the dark), it goes by the loop step's room and holds there too.
- A monster set to First in Game Data → Monsters that walks in mid-fight now takes the attack. Before, the party stayed on whatever it was already fighting.

## 0.8.229
- Game Data → Monsters: the "Send a loop's order to party…" button now sits right after First / Last / Normal. It used to drop off the edge of a narrow window.
- Darkness: a monster casting at you or your party in the dark ("Nanati sorceress fires an eldritch bolt at …") is now fought. Before, only lines starting with "The" counted as an attack, so a spellcaster you couldn't see was never attacked.
- Darkness: "*Combat Off*" no longer wipes the monster list in a dark room (the game prints it on every re-attack and kill, and a look in the dark never brings the monsters back). A dead or departed one comes off on "You don't see … here".
- Darkness: "nanati sorceress" is no longer mistaken for the "big nanati sorceress" already in the room, so both get fought.
- Darkness: the dark-room wait keeps looking even if one look's answer goes missing, instead of standing blind for the whole minute.
- Darkness: fights in a dark room no longer pause about 2.5 s after every kill or re-attack.
- Settings and other pop-ups could flash up and vanish the first time you opened them (the second click worked). Fixed.
- After a party low-HP hang-up, coming back in to a room too dark to see now counts as "the monsters may still be there", so it goes out again. Before, the "still there?" check needed to see the room, so in the dark it never ran, and the character fought on at low HP.
- A follower back from a restart sends its leader an automatic "@rego auto". That no longer turns Hands off back off on the leader. A person's @rego still does.
- Item rules: a drop that doesn't take is tried 3 times, with the pack read again, then left alone for 30 minutes. Before, it was tried every 30 s for as long as the item stayed in the pack.
- No join / par / invite while mortally wounded. The game refuses them anyway; they go out once you're back up.

## 0.8.228
- Shared paths: when several characters start together for the first time on shared paths (after an update), the others now wait until the first has finished copying everyone's paths in. Before, they gave up after 15 s and loaded a half-copied folder, so some loops were missing from their list until the next restart. Also, if a restart can't find the loop it was on in the path list, it now reads that loop straight from its file and carries on, instead of logging in with no loop.
- A monster that walks into your room ("nanati sorceress moves into the room from the east") is now attacked as soon as that line comes in. Before, MudPilot looked at the room first and waited for the answer, and in a dark room the monster never showed up at all. If you're already fighting something, that fight carries on as usual.
- A path step that goes nowhere (a loop's "stat" step) no longer counts as a portal the party has to come through. The leader used to wait, decide the party "didn't follow 'stat'", and go looking for them.
- Game Data → Monsters → "Hit it with" now lists your attack spells even when you have no attack spell set, so a character that normally only melees can still blast one monster (for example, nanati sorceresses). Before, the list only offered "automatic" and "melee only". The spell you pick is cast at that monster; everything else is still melee.
- Rooms that go dark now stop the walk. If a room is lit on the map but dark when you get there (a darkness spell, like the nanati shadows' globe of darkness), the walk stops: it tries your light, looks again every few seconds, fights anything that attacks, and walks on once you can see, or after 60 s at most. Before, it walked straight on past monsters it couldn't see and dragged them along. Rooms that are dark on the map anyway (the pyramid, caves) are walked through as before. Settings → Moving → "Stop walking when a lit room goes dark" (on by default) and the wait time.
- Party attack order: Game Data → Monsters → "Send a loop's order to party…" sends your attack order (First / Last / Normal) for the monsters on a loop to everyone in your party. It asks which loop (the one running, or pick one). Only that loop's monsters are sent, so orders set elsewhere stay as they are. The leader works the monsters out from its own copy of the loop and names each one, so the others don't need the loop file, even for a custom loop. Party members can send it by hand too: "@order nanati sorceress=first; nanati shadow=last" ("@order" alone lists yours).
- No more attacks on the room you just walked out of. After a step, a fight could start from the last room's monster list before the next room came in, for example "bs tunnel horror" in an empty room ("Your command had no effect."). It happened when the game was slow to answer the move (sneak moves can take a few seconds) or the move wasn't listed as pending any more. Now no fight starts from that old room display until the next room shows, for up to 8 s (a move the game refused shows no room, so you're still there).
- Sneak by: a monster that swung at you in the room you just left no longer counts as "being attacked" in the next room. Right after a fight, the walker could backstab a monster it had sneaked in past (still hidden), because the last room's hits were a few seconds old.

## 0.8.227.125
- Goto → Preview route… now works on loops: it shows the way to the loop's first room. Before, it did nothing on a loop. For an imported MegaMUD loop whose rooms aren't on MME's map, a box now explains that there's no room number to route to, and how to get there: walk your MegaMUD path to the loop's start, or record the loop once with the Map window's Record Loop so it uses MME rooms.

## 0.8.227.124
- Great Pyramid, levels 1-2 (timed): the Go to now pushes each block on the way and goes straight through the wall it opens. It used to walk up to each wall first, back to the block, then to the wall again, so the climb from the entrance to level 3 took 206 steps and a party could be thrown out before reaching it. It's now 176 steps, with level 3 at step 160. A test pins this route so later changes can't make it longer.
- Attack order: monsters that split into more monsters when killed (stitched zombies split into a torso and waist, then legs, arms and a head) are now fought after the ones that don't, so the room doesn't fill with pieces all swinging at once. Splitting monsters are learned from the game's split lines and shared by every character on the board. Your own Attack order (Game Data → Monsters: First / Last) still wins.
- Paths and Goto rooms are now shared by every character on the same BBS (board), not kept per character. The first start merges every character's paths and rooms (newest copy wins; renames and removals are kept), and the old copies are left in place.
- Game Data → Monsters and Items: "Changes are for:" lets you choose who a change is for: this character only, every character on this BBS, or every MudPilot. For example, one character can collect diamonds while every character attacks a certain monster first. The character's own setting beats the BBS one, and the BBS one beats the one for every MudPilot.
- Settings and other pop-up windows now belong to their own MudPilot window: they stay above it, come up with it, and open in front of everything, so they don't get buried behind other MudPilot windows. The Map, Party and other tool windows are unchanged.
- Goto: "Preview route…" now works on the "↳ outside <monster>'s room (stop next door)" rows. It used to do nothing on them (only plain room rows were taken); it now shows the way to the room next door, and "Go this way" walks there.
- A party member that can't sneak (carrying a raft, or Stealth 0 or below) now tells its leader why ("{can't sneak: carrying log raft, Stealth -1}"), and "@auto-sneak on" answers with the reason too. A MudPilot leader that's sneaking by has that member (or itself) stash the raft right there when the walk doesn't cross water. A route that needs a raft later fetches it again or buys one.
- MudPilot now reopens at the size and place you left it, instead of always maximised (full-screen only on the very first start, or if you closed it maximised). The main window's right-hand tab (Map, Paths, Stats…) is remembered too.

### Good to know (reports that weren't bugs)
- **"Sneak by is on but nobody in the party is sneaking."** Carrying a raft (log raft, skiff, canoe, punt) drops your Stealth below 0, so the game won't let you sneak at all ("You don't think you're sneaking"). One member that can't sneak means the monsters see the whole party, so Sneak by fights like Combat on. Don't hand rafts out while sneaking; MudPilot now says why and stashes the raft when it can.
- **"Eco mode keeps fighting thugs / orc rogues."** Eco walks past weak monsters only if they leave you alone. Monsters that attack on sight are always fought, since walking past them just means getting hit from behind.

## 0.8.227.123
- "@goto <monster>" with a monster's exact name now walks to that monster (where it stands or spawns), even when your Goto list has a room with the same name. An imported room list had a different room called "Necromancer", so "@goto necromancer" walked there instead of to the necromancer.
- No more false "Couldn't wield …" after a weapon swap. A second "eq" for a weapon already in hand gets "You do not have … left unequipped", which was read as "can't use this weapon", so that weapon wasn't tried on that monster again.

## 0.8.227.122
- Party members answered "@have" from the inventory they read before buying something from an NPC (the shop line is just "Here's one. That will be 100 gold, please."), so a party carrying several levitation potions each kept being sent back to the shop for more. Members now re-read their inventory after anything the leader has them do, or after an NPC sale, before answering.
- Sneaking up to a boss: the stop outside its room no longer waits on blesses. While you're sneaking a bless never goes out (it would end the sneak), so "Outside …: blessing" just stood there for the whole wait with nothing being cast.
- An update or restart now waits while a hostile monster is in the room, not only while you're fighting (at most 2 minutes, as before). It used to close the moment combat was off and log back in next to the monster.
- Sneak by on your own: a member of an earlier party who'd walked in seen no longer counts. After the party broke it still said "<member> isn't sneaking — the party can't sneak by" and attacked everything with nobody else there.

## 0.8.227.121
- A party could sit "resting" at full HP and mana until you pressed Stop. Resting together counted any member marked resting in 'par' — but a full member is only sitting because the leader is, and the leader was sitting because they were. Now a member who's already full doesn't count as resting, so everyone gets up.

## 0.8.227.120
- After any step that takes the party through by magic — a portal, a vortex, a levitation potion, a room command the followers have to be told — the leader now types "par" once everyone's there and counts the party before the next step. Anyone missing from it gets invited back, then "par" again; it only walks on when everyone's counted in. Going through ends everyone's follow without the leader being told: two members came out and asked for an invite, one got it, and the walk went on without the other. If someone still isn't back in after 3 minutes it stops and says who, instead of leaving them behind.

## 0.8.227.119
- Multi Go to: **Add rooms from Goto…** opens the Goto window in "add" mode (titled "Add stops to Multi Go to…"): Go, Enter or a double-click there add the room to the list. Before, it was the normal Goto window, so picking a room started walking there.
- Multi Go to: stops added while the list window is open now show up in it straight away. They were saved, but the list on screen didn't change until you closed and reopened it.

## 0.8.227.118
- Party steps that use up an item (the levitation potion up the waterfall): the leader now stops at the top and makes sure everyone's back in the party before going on. The float ends everyone's follow without the leader being told; two members came up and asked for an invite, only one got it, and the walk went on without the other — twice in a row. Now it checks 'par', invites whoever isn't in it, and doesn't take another step until each one has joined.
- Mystics (and other Kai classes) list their powers with "pow" — MudPilot sent "spells", got "You must list your powers" and never read them. It now asks with "pow" when your prompt shows KAI or your class is a Kai class, and answers that message with "pow" if it ever comes up.

## 0.8.227.117
- A restart remembers which room you were in. After logging back in, the first room shown is taken to be that room if it matches, so a restart in a maze of look-alike rooms (the Catacombs on the way to the necromancer, on boards with no room-number command) no longer comes back with "current room unknown" and a Go to that won't start.

## 0.8.227.116
- Logging back in to a dark room: MudPilot now knows it's dark and casts your light spell. Before, a "very dark" answer to a look (as you get right after logging in) didn't count, so it stood in the dark looking every few seconds and never lit up.
- Updates wait while a Go to is stopped partway (Rego carries it on), and while a Multi Go to runs — not just while one is walking. Following another MudPilot's update waits the same way. Before, a party member's update stopped the trip and the leader restarted into its own update straight after, mid-trip on the way to a boss.

## 0.8.227.115
- Multi Go to: **saved lists** — build a trip once (stops, commands, the tick boxes) and **Save as…** a name, like a quest script ("Feather quest"). Pick it from the Saved lists drop-down any time to load it, or **New (empty)** to start another. Each one is its own file in the board's multigoto folder, so you can share them. Changes to a saved list are kept when you Save as… it again.

## 0.8.227.114
- The Catacombs walls on the way to the necromancer: the titanium fork's command is "aim fork <direction>" ("You aim the fork at the western wall… The wall explodes in a shower of rubble!"). MME lists "use fork" first, which does nothing, so Go to never got past the first wall. MudPilot now aims the fork, on every board.

## 0.8.227.113
- Multi Go to: **Back to my loop when done** — tick it, start a Multi Go to while you're looping (say, off to kill two or three bosses), and when the last stop's done it walks back to that loop and carries on looping. With no loop running it goes back to the last loop you ran.
- Multi Go to: **Repeat when done** — the trip starts again from the first stop after the last one, round after round, until you Stop. Both options are saved with the list.
- Exits opened by using an item that has to be in hand (the titanium fork in the Catacombs on the way to the necromancer): MudPilot now equips the item first, uses it, then puts your weapon back. It used to send "use fork east" straight from the pack, get "You must have that item readied to use it!", then take the "no exit" that followed as a wall — after which every Go to there said "no walkable route". A "no exit" right after that message no longer counts as a wall.

## 0.8.227.112
- **Multi Go to**: a list of stops walked one after another. In the Goto window, pick rooms (Ctrl-click several) and click **+ Multi Go to** (or right-click → Add to Multi Go to); **Multi Go to list…** opens the list. Drag the stops (or Up / Down) into the order you want, tick "Stop next door" for a boss's room, and click a stop to give it commands to type once you're there. A command can have "wait for this text" and a number of tries: it's sent again until that text shows up (for things that don't always work, like perusing a book), and the trip stops and says so if it never does. Fights come first; your Stop ends the trip. The list is kept for next time.
- Party steps that use up an item (the levitation potion up the waterfall): the leader now always says "@party use …" first so everyone goes up together. If someone doesn't come up, they're asked to use theirs and the leader waits at the top, instead of walking back down to fetch them (which cost the leader's potion and split the party). The leader also checks it still has one before the step, and stops saying so if not, instead of telling everyone else to drink theirs.

## 0.8.227.111
- A party Go to no longer refuses with "no shop sells it" when a member really does carry the item. The game drops some telepaths in a burst ("--- Telepath Not Sent ---"), and only the last refused one used to be sent again, so a member's "yes" to @have could get lost. Every refused telepath is now sent again, spaced out. Questions nobody answered are asked a second time before deciding, and a "yes" from the last few minutes counts if the new answer gets lost.
- The leader doesn't ask @have about an item it handed that member a moment ago. A member who's just been given something ("X just gave you …") reads their pack again before answering.
- An item an NPC hands out (like the alchemist's levitation potion) can now be fetched for a party member too: the leader asks for it and gives it to them, instead of saying no shop sells it.
- Updates: when several characters on one PC update at once, a character no longer fails with a file-in-use error because another already installed it. It sees the update is there and uses it.
- A boss hunt resumed after a restart with the party regrouping no longer waits forever: it regroups first, then hunts.

## 0.8.227.110
- Go to the Necromancer's catacombs works on other boards that use the plain game's map, not only one. The levitation-potion step up from Mossy Cave, Waterfall was added on that one board alone, so everywhere else Go to said MME's map had no way in. It's now added on any map with those rooms (the potion, titanium fork and quartz rod are still needed).

## 0.8.227.109
- Dangerous-route warning: when a Go to's way passes lairs too dangerous for anyone in the party (measured on the weakest member's HP), a warning names them and the walk waits 10 seconds. Cancel stops the trip so you can route round it yourself; Go now or no answer walks on. A re-planned trip isn't warned twice, and timed walks (pyramid timer, lever gates) aren't held.

## 0.8.227.108
- Go to now keeps out of the graveyard beside Blackwood Forest by default, like the Black Wasteland and the Webbed Mine. Almost every Go to into Blackwood used to cut through it; the way round is only a couple of rooms longer. Graveyards on other maps aren't affected. A Go to into the graveyard itself still goes there, and "allow" in Settings → Other → Routing turns this off.

## 0.8.227.107
- No phone alerts for an update's restart: for 10 minutes after MudPilot restarts to update, "line dropped", "back in" and "leader gone" alerts are held (for every character in the same install). Deaths, player attacks and hang-ups still come through.
- No bless goes out while a step is on its way and its room hasn't shown yet (it could break the sneak in front of a monster).
- Fixed in 0.8.227.105: a bless held for a landing backstab was noted as cast, so a bless's length was learned wrong (11–15 s) and it was recast far too often.
- Fixed in 0.8.227.105: a backstab could be sent twice (the second one cancelled the first) and the usual weapon went back on before it landed. Nothing else goes out in a fight until the backstab lands or fails.
- A boss's drops aren't picked up in the next room after you've walked on.
- Backstabs while sneaking with the backstab weapon not in hand go out with what you're holding (they used to turn into a plain attack); the backstab weapon goes on after the fight, before the next sneak.
- Monsters in a room's lair that open a door when you talk to them now count as that door's opener: a Go to asks them instead of stopping at "the door is locked".

## 0.8.227.106
- Picking, unlocking or opening a door (and changing gear) ends a sneak: MudPilot sneaks again before the next step instead of walking through unsneaked.
- Eco travel judges by the party's weakest member: the hit limit is 8% of the smallest max HP, a monster hitting a member counts, and a member under the Eco HP % makes it fight everything (like you being low).
- No attack goes out at the room you're leaving: while a step is on its way, fights wait for the next room to show.
- Settings → Bless: "Don't bless below MA %" (25 by default, as before) and a separate floor for party blesses (0 = the same as your own). A rule's own "Don't cast below MA %" still wins.
- Game Data → Items: "Only items I've set auto-get, stash, never or max for" shows just your customised items.
- Party blesses: a spell cast on "you or a player" (like `dfav`) entered without `{name}` now goes to each member. Before, it only ever re-blessed you.
- Item blesses (`use warhammer`) go by the spell of the item you carry, so they're recast before they run out. A weapon bless was recast every 5 minutes while it lasts 3. The `st` line "Your weapon is blessed!" is now learned as its start line.
- Preview route and danger-aware routing no longer count peaceful monsters (ones you don't attack, that have never attacked you unprovoked) as dangerous lairs.

## 0.8.227.105
- Sneak by with a party member who isn't sneaking (seen walking in 3 times in 2 minutes): the monsters see the party anyway, so it fights like combat on.
- A backstab that's still to land isn't thrown away by a bless or an attack sent in the same round: they wait until it lands (a heal under half HP still goes).
- While sneaking, blesses and gear swaps wait for the next kill (both end a sneak); under half HP they go at once.
- Show my damage at the end of each round: the round that kills the monster gets its line right under *Combat Off*, not after the look and the pick-ups.
- **Grabbing gold takes only gold.** When gold crowns hit the floor MudPilot sent `g g`, which takes whatever item
  starts with "g". If another player got the gold first, it picked up trash instead. It now sends `g gold crown`.

## 0.8.227.104
- **Quest flags on boards other than Paradigm.** On a board whose `abil` lists quest flags (Omniverse does), party
  members read theirs again when the leader asks or right after a quest step. Before, they read them once a session,
  answered with flags from hours before, and trips through quest gates were refused. Boards whose `abil` shows no
  quest flags still read it once a session.
- **An invite that didn't reach anyone doesn't block the next one.** After "You don't see X here", inviting X when
  they walk in is no longer dropped as a repeat.
- **@bringback works after you hang up by hand.** If you hang up yourself (Alt+H), connect again and sit at the
  MajorMUD menu, a party member you let @relog you can now bring you in with @bringback. Before, it only worked after
  an automatic low-HP hang-up. The same checks apply: the page has to come from that member's own BBS user ID, and
  monsters still in the room mean straight back out.
- **A follower left behind notices when its leader comes back for it.** A party member walking into the room no
  longer makes MudPilot look again (that was made quicker a while ago), so a follower waiting where it got left
  behind never saw the leader arrive. It didn't send its @ok, and the leader stood with it for 45 s before walking
  on. The follower now counts its leader's arrival line as the leader being back.

## 0.8.227.103
- **Quest guide: the phoenix feather quest has all its steps.** It was missing the kills that move the quest on (the
  dread mystic, then the smuggler boss): MME files those under a name the guide didn't read. It now also lists the
  steps that don't change the quest flag, from the tutorial players use: the skeleton key from the Thieves' Guild,
  the wire key from the flesh golem, the potion of levitation and titanium fork from the gnomes, 'destroy barrier' at
  the haunting spirit, and the golden egg from the necromancer.
- **Item sources say where scripted items come from.** Items MME lists as coming from a script now name the monster
  to kill or the room command, e.g. acid gland (kill: white jelly), cave roots ('get roots' at 9/500), golden egg (kill:
  necromancer), instead of "quest / scripted". Other quests with kill steps filed the same way show them too.

## 0.8.227.102
- **Teleport tokens keep the party together.** When the party leader uses a teleport token (token of Silvermere
  and the like) or `sys goto`, typed by hand or by MudPilot, the party breaks. The leader used to answer the
  members' @comeback by walking all the way back, hundreds of steps. Now, for 5 minutes after its own teleport,
  the leader ignores @comeback and stays where it landed. Members in the room are told `@party use <token>` first,
  so MudPilot and MegaMUD followers use theirs too. A member who doesn't make it (no token, too low a level) gets a
  telepath with the leader's room and walks there. Each one is invited back into the party when they arrive. The
  log now says the leader teleported, not that the member "stopped following".
- **No more resting in rooms that hurt you.** Some rooms hurt you every few seconds (the Black Moat and the Rancid
  Underwater Passage in Dark-Elf City take 10-15 HP a tick). MudPilot used to rest there, or stand there waiting
  for a party member's @wait, so most of the regen was lost, and it cast heals on itself until mana ran out. Now,
  when the party leader (or a solo player) needs to rest or wait in such a room, it first steps to the nearest
  room next door that doesn't hurt. It tries the next room on the path first, then the room it came from. It rests
  or waits there, then carries on. It doesn't heal itself in the hurting room while it's about to step out, unless
  HP is under 30%. Followers stay with their leader. If nothing next door is safe, it rests where it is as before.
  It moves out at most 3 times in 5 minutes, so it can't go back and forth.
- **⏩ skip always gets you up.** The ⏩ skip button used to do nothing when HP or mana was under your *Rest below*
  lines. Now a click always ends the rest. If you're under a line, the log says it's skipping anyway. It won't sit
  back down for that same reason until the next fight ends or a minute passes. If something new comes up (HP
  drops under its line when you skipped for mana), it rests as usual. Switching Rest off and back on still only
  skips when you're over the lines.
- **Key doors: the far side gets bashed or picked.** Most key doors take their key from one side only. On the
  other side (MME has it as a plain locked door) MudPilot tried the key anyway and got "Your command had no
  effect.". If you or the party can bash or pick that side, it now does that straight away. It still tries the key
  where nobody can. A key that gets "no effect" at a door is remembered and not tried there again.
- **Eco travel fights monsters that attack on sight.** MME has no flag for this, so MudPilot learns it: a monster
  that swings at you or a party member before any of you went for it attacks on sight. Eco never walks past those
  again, and the log says so. Monsters that only hit back once you've hit them are still walked past.
- **Search each room searches rooms with harmless monsters.** Rooms with shopkeepers, town NPCs or monsters set not
  to be attacked are now searched. Before, only empty rooms were. Anything you'd fight (Eco's walk-pasts too) is
  still cleared first, then the room is searched. A room that still isn't searched gets one log line saying which monster is holding it. A search that's due
  also goes out before a quest-flag re-read, so a fast leader doesn't leave the room first.
- **Damage taken counts every hit.** Hits worded with the adverb after "you" ("rips you savagely for 3 damage!")
  were missed in the round summary and the Combat totals. They're counted now.
- **A backstab gets a full round to land.** A backstab goes off on the next combat round, which can be a whole
  round (5 s) away, but MudPilot gave up on it after 4 s: your usual weapon went back on (which ends the fight)
  and attack last answered with a plain attack before the backstab could land. It now waits a round plus a second.
- **"Open each fight with a backstab" decides.** With the box unticked, a melee command of `bs {target}` still
  counted as backstabs on and swapped to the backstab blade. It's now a plain attack with no weapon swap. Unticking
  the box puts your usual weapon back on straight away (once you're out of a fight), not at the next fight.
- **Sneak by doesn't walk away from your own backstab.** With Sneak by on, the walk could step out of the room
  after `bs` had started the fight but before the backstab went off, throwing it away. It now waits for the
  backstab to land (or fail) first.
- **Sneaks again after bashing a door.** Bashing a door ends a sneak, but MudPilot still thought it was sneaking, so
  the step through the door went out unsneaked. It now sneaks again before that step.
- **Party quest-flag check sees the step a member has just done.** Leading to a quest-gated spot (the Small
  Pyramid entrance needs DaoLordQuest 2), MudPilot has a member whose flag is one short talk to the NPC there,
  then asks their flags again. The member didn't re-read them: the NPC and its guards counted as "monsters
  here", and the last read was under two minutes old. So the old value came back and the trip was refused,
  though the member could now get through. A member now re-reads its flags straight after that talk.
- **"Show my damage at the end of each round" now shows the round that kills the monster.** The killing round's
  lines end in *Combat Off*, which cleared the round before its `» Round: …` line was due, so the last round of
  every fight had no line.
- **Two-handed backstab blade takes the shield off even when you put the shield on yourself.** If you wore your
  shield by hand after MudPilot last read your inventory, it didn't know the shield was on and kept sending `eq`
  for the blade ("You may not ready a 2-handed weapon with your … worn!") every fight. It now follows what you
  wear and remove between inventory reads, and the item the game names in that message.
- **Fewer `par`s while you get your health back.** Standing idle after a fight, a character above its rest line
  but not at full health still sent `par` every 5 seconds for minutes. Your own health and mana come from the
  prompt, so only the other members' health now decides: everyone else full and nothing on them = every 30 s.

## 0.8.227.101
- **No new firewall prompt every update (Windows download).** Each update ran MudPilot from a new
  `app\<version>\` folder, so Windows Firewall saw a new program and asked again (or added another rule) whenever
  the phone page started listening. MudPilot now runs from one of two fixed folders, `app\current-1` and
  `app\current-2`, with a copy of the version to run — one is refreshed while the other may still be open in another
  character on the same install. Allow those two once and updates stop asking. (Costs ~200 MB of disk for the two
  copies; if a copy can't be made it runs from the version's own folder as before.)

## 0.8.227.100
- **New remote commands `@get-all` and `@equip-all`.** `@get-all` picks up everything on the floor where it's
  standing (not copper or silver). `@equip-all` puts back on the gear it last wore that's in its pack — handy after
  a death or a gear mix-up; with nothing remembered yet it wears the armour it can use. Both are in the Inventory
  group on the Remote tab, like `@deposit-all`.

## 0.8.227.99
- **Attack last no longer throws away a backstab.** With attack last on, a party member joining straight after
  your opening backstab got answered with another `bs` — that toggles combat off and on, so the backstab never
  landed and your usual weapon went straight back on. Attack last now waits for the backstab to land (or fail), then
  re-attacks with your melee command.
- **Preview route… agrees with Go.** With a lower-level party member, Preview route… could say "No route: no way
  found" (Dark-Elf City from the slums) while Go walks there by fetching the openers (bloodstone orb, gate key) on
  the way. The preview now finds that way too and says the keys / items get fetched first.
- **Rego after a restart doesn't give up.** On a board without `pro`, coming back in (after an update, say) in a
  room that looks like several others could leave Rego "still not sure where we are" — and the character sat there
  until someone clicked Rego again. After 30 s it now carries on anyway, and the loop finds its place as it walks.

## 0.8.227.98
- **Smart resting keeps to your mana line for heals.** "Only heal when your mana is above… resting / walking, MA %"
  (Settings → Heal & rest; was labelled "out of a fight") now also holds back smart resting's heals, so mana you're
  saving for fights isn't spent healing while you rest. Under 30% HP you're still healed whatever the mana.

## 0.8.227.97
- **A boss hunt looks before it gives up.** A long walk to a boss, with rests on the way, could run past the hunt's
  time limit just as it arrived, and it turned back without looking for the boss. The time limit now only counts once
  the walk is over, and a hunt that has just arrived always looks first.

## 0.8.227.96
- **Backstab only when it can work:** "Open each fight with a backstab" sent `bs` (shield off, backstab blade on)
  even when you weren't sneaking — right after another kill, or with the monster already swinging — so the fight
  started as a plain one with the wrong weapon in hand. Now it backstabs only while sneaking (or hidden in that
  room); otherwise it opens with your melee command and doesn't swap weapons.
- **The backstab blade goes on before the sneak.** Changing gear ends a sneak without a word, and you can't sneak
  again with a monster in the room, so swapping to the backstab blade in the monster's room turned every backstab into
  a plain attack. The blade now goes on as soon as a fight ends and the room is clear, and stays on between fights.
  The sneak comes after it. Your usual weapon (and shield) goes back on only when the fight goes on after the backstab
  lands, or when the next fight can't open with one.
- **The melee command after a backstab waits for it to land.** A bash or smash set as the melee command went out
  straight after `bs` and could cancel the backstab.
- **Smart sneak sneaks everywhere when you backstab.** "Smart" only sneaks into lair rooms when you're in a party, so
  a backstabber walked unsneaked into rooms with wandering monsters. With backstabs on it sneaks into every room.

## 0.8.227.95
- **A party member who only needs to talk to someone here does it.** When a member's quest flag would stop the trip
  and their answer says the next step is a talk to someone in the room you're in ("talk to Guildmaster about
  'bounty'"), MudPilot asks them to do it (`@do ask guildmaster bounty`), checks their flags again and goes.
- **Far fewer `abil` reads.** Quest flags are read once when you enter the realm. After that only when a party member
  asks for them (at most every 2 minutes), or after a quest-style command of yours (at most every 10 minutes). The
  30-minute re-read is gone, and so is the "quest watch" that had every follower re-reading every 30 seconds after the
  leader said or gave anything.

## 0.8.227.94
- **A party member's quest flag is asked twice before a trip is refused.** A member answers `@flags` from its last
  quest-flag read and starts a fresh one at the same time, so someone who had just done a quest step answered "not
  set" and the leader refused the trip. Now a member's answer that would block the trip is asked again about 10 s
  later, once the fresh read is in, and that answer decides.
- **The "can't go" popup shows every time.** When the party was too low for the only way there, or the only way went
  through an area you avoid, a Go to you started only logged it.
- **Your corpse comes first.** When you walk into the room where your corpse lies, MudPilot now recovers it and puts
  your gear back on before it attacks anything there. Before, it attacked on entry and fought naked, and 'recover
  corpse' waited until the room was clear.
- **No floor grab in the wrong room.** After you recover your corpse, MudPilot picks up the floor of the corpse room.
  If you've already stepped out (you typed a move right after 'recover corpse'), it now leaves the next room's floor
  alone.
- **Item rules' "max" now counts keys.** Keys are listed on their own inventory line, so a rule like
  `black star key: get, max 1` never saw the keys you carried and picked up another in every room that had one.
  It now stops at the max.
- **Eco no longer walks away from a fight it started.** If a monster walked in while you rested on a Go to, the attack
  or backstab went out (Eco is off while you rest). Standing up turned Eco back on, and the walk left mid-fight. A
  monster you've already swung at is now finished, just like one you've cast at.
- **A "rest while we wait" no longer turns into a full rest once the wait is over.** If the walk was still held (by a
  door, say), MudPilot swapped in the rest gear and rested on to 'Rest until', well above 'Rest below'.
- **Grey Lord's teleport works as a shortcut again.** In the Floating Citadel Great Hall, a Go to could pick 'ask Lord
  code'. That only works at one exact step of a quest, and the game says nothing when it fails. Going round it also
  ruled out 'ask Lord teleport', which needs nothing. Now a talk teleport that needs nothing is planned ahead of a
  checked one to the same room. Going round a failed wording only rules out wordings with the same check.

## 0.8.227.93
- **Exp needed is right when a level is already earned.** With "Exp needed for next level: 0" both exp tables say
  "ready to train", and the Stats window could pick the wrong one (17.8M to L49 when L49 was already earned).
  MudPilot now checks the next level's total in brackets on the game's `exp` line to choose the table.
- **Backstab settings of their own** (Settings → Combat → Backstab, and a box on the Basic page). Until now the only
  way to backstab was typing `bs` as the melee command, so every attack was a backstab and there was no way to
  backstab and then bash. Now:
  - **Open each fight with a backstab**, then the melee command (`a`, `bash`, `smash`…) for the rest of the fight.
  - A backstab that doesn't start the fight (not sneaking, seen coming) falls back to the melee command, so a failed
    backstab never leaves you standing there not attacking.
  - **Only with this many monsters or fewer** (1 = never backstab into a crowd).
  - **Backstab weapon** and **Normal weapon** (both read from a MegaMUD import).
  - **Take my shield off for the backstab** (always done for a two-handed blade).
  - **Run if the backstab fails**: it started the fight but no "You surprise…" came.
  - **Normal weapon back on before an attack spell** if you're still holding the backstab weapon.
  - An old `bs {target}` melee command still works: it opens with the backstab and falls back to a plain attack.
- The Basic page's melee choices are now attack, bash, smash, jumpkick, kick and punch (backstab has its own box).

## 0.8.227.92
- **Exp needed fills in by itself for characters with no blesses.** The Stats window works out exp needed and time to
  level from `st`, but only blesses, doors and routing ever sent `st`. A character with no blesses kept showing "type
  exp" after every restart. MudPilot now reads `st` once at a quiet moment when those numbers aren't known yet.
- **No low-HP hang-up after a mend.** Coming back in mortally wounded (below 0 HP) didn't count as "back in under the
  line", so being mended to 1 HP hung up again. And a low-HP hang-up now needs a threat: a fight, a monster in the
  room, or HP dropping. Low HP in a quiet room never hangs up.
- **Go to weighs danger when choosing between a key and the long way.** Through the Black House MudPilot walked a
  276-room way round crossing 27 dangerous lairs instead of farming the black star key for a 125-room way. Each lair
  that would maul the party now counts as 15 extra rooms, so farming the key wins there; with no danger on the long
  way, the sure way still wins.
- **No wall from the wrong room.** On boards without `pro`, a late move could leave the party a room past where
  MudPilot thought it was, and "There is no exit" walled a real exit of the room it only thought it was in. When the
  room on screen shows exits that room doesn't have, MudPilot now looks again first.
- **A way round a wall that could kill someone isn't taken by itself.** If the only way round goes through a hostile
  lair expected to do the weakest member's whole HP (baby green dragons), the Go to stops and says so. Rego goes
  anyway.
- **Exp graph: hover for a moment in time.** Move the mouse over the graph and the legend shows the exp/hr and every
  trend line's figure at that point, with its time stamp and a cursor line. Move off and it goes back to the latest.
- **Exp graph: a narrow window shows less history, not a squashed one.** Below about 300 pixels of plot the graph
  keeps its scale and shows the most recent part of the chosen span ("last 1.7h of 4h — widen to see more").

## 0.8.227.91
- **`@death` works on every board.** Paradigm's `pro` lists recent deaths; other boards don't, so `@death` had nothing
  to say. MudPilot already saves a record of every death with the room it happened in, and `@death` now answers from
  that off Paradigm: when, what hit hardest, and the room's name and number.
- **Death records keep the whole monster name.** "The nasty chimera swipes at you…" was filed as "nasty". The
  Deaths window (Window → Deaths) now shows the room's name next to its number.

## 0.8.227.90
- **Keys you carry more than one of count.** The game lists them as "2 green metal keys", and MudPilot didn't
  recognise that as a green metal key, so a Go to to the Guardian Golem said nobody had one and refused to go.
  Counted, plural names are now read as the item.

## 0.8.227.89
- **Backstab weapon swaps work.** Three fixes from a ranger's reports:
  - The usual weapon used to go back on at *Combat Engaged*. That ended combat before the backstab landed, so it
    did no damage and the walk went on. Now it goes back after the backstab hits ("You surprise …") or the fight ends.
  - A two-handed backstab weapon over a shield got "You may not ready a 2-handed weapon with your … worn!" every
    time. The off-hand item now comes off first and goes back on after.
  - A backstab that didn't land ("Your command had no effect.") left the backstab weapon in hand, and MudPilot
    sent 'eq' for it over and over. The usual weapon goes back now, and there's no 'eq' for a weapon already held.
- **The Ancient Darkwood Tree's west door to Morukai** (9/1423) opens with 'ask shadow orfeo'. MME doesn't list
  it, so the walk used to stand there sending 'open west'.
- **Importing a MegaMUD character** now brings across auto-sneak, auto-hide, the backstab weapon and the normal
  weapon.

- **No attack spell set means no spells.** MudPilot no longer picks attack spells by itself when you haven't set any,
  whatever the class: a mystic or warrior with none set fights with its weapon. With a spell set and "Choose attack
  spells automatically" on, your spell is cast first, and MudPilot only switches to another spell you know when a
  monster resists yours too much (or you can't afford it).
- **In a party, MudPilot always gets into the fight.** When nothing could hurt a monster, it used to cast a spell
  anyway to share the kill, even after the game answered "Your spell has no effect on …" every round, so it never
  actually joined. Once the game says that, it attacks with its weapon instead, unless its weapon is known not to
  touch that monster either.
- **A raft (or other item) MudPilot hands to a party member counts as theirs.** A player without MudPilot can't
  answer `@have`, so after MudPilot bought and gave them a raft it asked again, got no answer, bought another one
  and then took the long way. Now it remembers what it handed over and doesn't ask that person again for 30
  minutes. It also reads "You just gave log raft to …" as the hand-over.
- **A laggy "no exit" no longer stops a loop.** When the server lags badly, for example in the last two minutes before a nightly
  shutdown, the answers to old repeated moves can arrive after the next step. A "There is no exit in that direction!"
  meant for an old `n` was being read as "no exit west", so a real exit was marked as a wall and the loop stopped for
  good. The game repeats each move before answering it, so MudPilot now checks which move the answer is for and
  ignores answers to old ones.
- **The Combat button is a plain on/off for characters that can't sneak.** If a character's `st` has never shown a
  Stealth above 0, Combat just flips between Fight and Combat off (Run), with no Sneak by in between; Alt+S does the
  same. This goes by each character's own Stealth, not its class: a mage of a race with stealth keeps all three. It
  remembers across restarts, and switches back to all three if Stealth ever shows up.

## 0.8.227.87
- **PvP no longer switches itself on.** In 0.8.227.86 the new ⚔ PvP button went into the manual/auto mode defaults,
  switched on. So whenever a loop or Go to started, PvP came on by itself: fight back, no PvP hang-up, and the log
  said "you clicked PvP". PvP is now never a mode default and is taken out of every saved set of mode defaults. It
  only goes on when you click it or attack a player yourself, and it's off every time MudPilot starts.

## 0.8.227.86
- **Exp graph.** Session statistics has a new **📈 Exp graph** button:
  - exp/hour over time as a filled area, with rolling trend lines (5 / 15 / 30 / 60 / 120 min, plus 4 / 8 / 12 h);
  - history of 4 h to 7 days, kept across restarts;
  - Graph / Trends / Clear menus (history span, which trends show, scale to the trends, smoothing, line thickness).

  Time offline shows as a gap.
- **PvP mode: its own settings.** A new **⚔ PvP** button on the toolbar turns PvP on: fight back, defend the party, no
  PvP hang-up. Any setting you change while PvP is on (combat, curses, heals, blesses…) becomes PvP's own. Every
  setting you don't change follows your usual settings, including changes you make to them later. Turning PvP off
  puts your usual settings back exactly as they were. It's off again whenever MudPilot starts, an automatic update
  waits until it's off, and switching config profile turns it off first. The old "PvP" toolbar button (hang up when
  a player attacks) is now called "PvP hang".
- **Attacking a player turns PvP on.** An attack or spell you type at a player in the room (not a party member or a
  friend) switches PvP on and makes them the target.
- **Ranked PvP curses.** Settings → PvP lists curses in order:
  - #1 goes out until it lands. A fizzle or a resist means the same curse again the next round, up to its tries (3 by
    default), then it moves on.
  - Then #2, and so on.
  - Each one is recast when it wears off: its spell length from the game data, or after N rounds if you set that.
  - With every curse on them, MudPilot casts your attack spells at the player, else melee.

## 0.8.227.85
- **Uninviting someone the party already lost now counts.** After a vortex or portal split the party, typing
  `uninvite <name>` got no answer from the game (they weren't in the party any more), so MudPilot kept waiting for
  them to come through and then went looking for them. A typed uninvite now always stops the waiting.
- **The Party pane shows who MudPilot is waiting for, even if they're not in the party.** They show up as "missing ·
  waiting: …" with a **✕ Drop — stop waiting** button. Someone in the party it's waiting on gets a red ✕ by their name
  that stops waiting for them and uninvites them.
- **Going to a boss: MudPilot gets ready next door first.** A Go to whose end is a boss's room used to walk straight
  in. Now it stops in the room before and:
  - waits for the party to be together,
  - rests to 90% HP,
  - recasts blesses that would run out within 2½ minutes; the MudPilot followers top theirs up too.

  Then it goes in. It only walks straight in on a boss expected to do under 15% of your HP. It waits at most 90 s,
  and time spent resting doesn't count. Off: Settings → Bosses → "Go to a boss: get ready in the room before, then go
  in".
- **Goto lists the room outside every boss.** Searching a monster in Goto now shows "↳ outside <boss>'s room" under
  each boss room: the room next door on the way in from where you are. Pick it to stop there and get ready yourself.
- **"Not now" on an update now holds every MudPilot on the PC.** Clicking Not now on one window kept only that one back:
  the others still followed, the hourly auto-update came round again, and a click that landed just as the 20 s ran
  out didn't stop the restart already on its way. Now Not now holds updates for every MudPilot on this PC for 2 hours
  (auto-update too), calls off an update restart that's already waiting for a safe moment, and the other windows' own
  countdowns stop. Update now, the Update button or Help → Check for updates clears the hold.
- **Eco in a party fights what can hold you or knock you down.** Walking past a monster that can paralyse, entangle,
  stun, put to sleep or knock someone off their feet leaves that one behind. In a party, Eco now fights those (MME's
  monster attacks say which ones can), and logs why. Solo it still walks past. Off: Settings → Eco → "In a party,
  still fight monsters that can hold, stun or knock you down".
- **The start-up window is never kept on top.** It opens in front, then other windows can cover it (after updates it
  still goes in the bottom-right corner).

## 0.8.227.84
- **Faster after every fight.** After a kill MudPilot wanted a fresh look at the room before anything else. The
  board already prints the room right after the kill, but MudPilot ignored it, waited up to 1.5 s, sent its own Enter
  and waited for the answer, about 1.5 s lost after every fight. It now takes the room the board printed. When it
  does need its own look, it no longer waits out the 1.5 s once its last look has been answered.
- **The leader tells the party its loop and stash room.** A MudPilot leading a loop tells the MudPilots in its party
  which loop it's running and which room it stashes in. Followers log it and stash in that room as they pass it,
  instead of their own default stash room. Off: Settings → Loot → "Following a MudPilot leader: stash in its loop's
  stash room".
- **The start-up window stays out of the way on updates.** After an update or restart the splash sits in the
  bottom-right corner and isn't kept on top. It can be dragged anywhere. Opening MudPilot yourself still shows it big
  and centred. (From a player.)
- **Data location next to Sync between PCs.** Settings shows which folder this PC keeps its characters in, with a
  Change… button, above "Sync between PCs" (also still File → Data location…). (From a player.)

## 0.8.227.83
- **Followers don't look the wrong way after a sound.** A follower that heard movement looked that way at once, but
  by the time its look arrived the leader had often walked it into the next room. The look then pointed at a wall
  ("There are no exits to the south!"). Following, it now waits 0.8 s and skips the look if it's been moved on (it
  sees the new room anyway). Leading or solo, it still looks straight away. (From a player report.)

## 0.8.227.82
- **The game screen survives restarts, updates and reboots.** MudPilot saves its back-scroll (up to your Back-scroll
  setting, at most 20,000 lines) when it closes, and every 30 s while new lines come in. A power cut loses half a
  minute at most. Next start, the old screen is back in its colours above a "saved screen from …" divider. Any line
  that holds your password is never saved.

## 0.8.227.81
- **Followers help bash doors by themselves.** A following MudPilot that sees a party member in the room try to bash
  a door ("You see … attempt to bash the door to the east") bashes it too, about every 1.6 s, up to 20 bashes.
  It stops when the door opens, when you move on, when the basher stops, or when a fight starts. Each bash costs a
  few HP, so below your rest line it waits to rest, then carries on with the bashes it has left. The leader no
  longer telepaths "@do bash" to followers that do this (an extra bash on an open door hurts too). Settings → Party:
  "Following: bash a door with the party member I see bashing it".

## 0.8.227.80
- **No more "woke up after sleep" drop when the PC didn't sleep.** A box left waiting for OK (here the "Paths
  imported" box, open 15 minutes) holds the window still. Afterwards MudPilot took that as the PC having slept and
  hung up. Now it checks whether the board kept sending the whole time; if it did, MudPilot catches up and stays
  connected. A real sleep still reconnects fresh.
- The paths import result goes in the log instead of a box that stops the window until you click OK.

## 0.8.227.79
- **BBS list.** Settings → BBS and File → Connect… now have a BBS dropdown. Pick a board and MudPilot fills in its
  address, port and menu answers; you only type your user-ID and password. Every MudPilot on the same PC shares the
  list (bbs-list.json next to your data folders). The first time, it builds itself from the characters you already
  have. "Save this one to the list…" adds the board you're on. User-IDs and passwords stay per character.
- **BBS menus learned.** The first time you answer a BBS menu yourself before entering the realm (e.g. "Please make
  your selection:" → M), it becomes a logon step, so MudPilot types it next time. You can change or delete it in
  Settings → BBS. Never learns your user-ID, password or a "new" prompt. Realm and character picks stay with that
  character; other menu answers go into the BBS list for everyone on that board. Off: Settings → BBS → "Learn the
  BBS menus".
- **Your own characters may use every @.** Another character on the same PC playing the same BBS can use every @
  command without being listed on the Talk tab. Off: Settings → Talk.
- **A taskbar button per BBS.** Windows groups MudPilots playing the same BBS under one taskbar button (Paradigm,
  Omniverse…) instead of all of them under one. To put them all together again, untick it in Settings → Other.
  Takes effect from the next start.

## 0.8.227.78

- "Hang up if naked" only counts once MudPilot has seen the character wearing something. A brand-new character, or one that fights with nothing on, no longer hangs up for having no gear.
- MudPilot types `who` once each time it connects and enters the realm, so everyone online goes into Game Data → Players. It waits until you're out of a fight. Turn it off under Settings → Other ("Type 'who' when I enter the realm").
- The quieter idle `par` (every 30 s when everyone is full) waits until it has actually read everyone's health. Before, health it hadn't read yet counted as full.

## 0.8.227.77

- Settings are tidier still: the grey paragraphs under a heading or a tick box now show when you hover over it (marked ⓘ), instead of taking up lines on the page. Notes that change while you play, like the spell list status, stay on screen, and Search settings still finds the hidden text.

## 0.8.227.76

- Clicking Connect no longer freezes the window while the board is slow or down: the connection opens in the background (it froze for up to 15 seconds when the board didn't answer). Reconnecting by itself already worked this way.

## 0.8.227.75

- Coins you've set not to pick up (Loot → coin rules, e.g. silver nobles off) are no longer grabbed the moment they hit the ground and then dropped again. The instant pickup read "1 silver drops to the ground." as a coin with no rule.
- The instant `g g` also fires for "3 gold drop to the ground." (more than one coin). Before, only a single coin ("1 gold drops…") got it, and bigger piles waited for the look.
- "Drop coins I've stopped collecting" waits for a coin get/drop that's still on its way before dropping. On a slow connection it read the pile it had just picked up and sent `drop 7 silver nobles` with only 4 left ("You don't have 7 silver nobles to drop!").
- ⏩ (skip the rest) now also works during "Danger ahead — resting to 100% HP first" and "resting to full" before a trap or rooms that hurt. Before, the skip was taken but the walk still waited until full HP.

- Settings → Combat (and the Basic page): **casts a fight** and **only above % mana** now sit right next to Attack spell(s). Set casts to 1 to open with the spell and finish with your weapon on monsters the party clears in two rounds; 0 = no limit, until the mana floor. The separate rows further down are gone; the mana-points box stays.
- Settings are less cluttered: long grey hints beside a box now show when you hover (a small ⓘ marks them). Short ones like "0 = spell cap" stay on screen, and Search settings still finds the hidden text.
- New remote commands **@frontr**, **@midr** and **@backr** set another MudPilot's party Rank setting, and it moves there. Anyone with the Settings tick on its Talk tab may send them, and so may its party leader.

## 0.8.227.74

- Phone page: one MudPilot on the PC now also answers on port 80, so `http://<your PC's Headscale/Tailscale address>/` opens the phone page with no port number. It switches between every MudPilot on the PC, the same as the numbered address. Give the PC a name in your Headscale/Tailscale DNS (for example `mudpilot`), and `http://mudpilot` works from your phone. If that MudPilot closes, another one takes port 80 over within 30 seconds. A new address means pairing the phone once more there.

## 0.8.227.73

- Phone page: a **Train** button in the top row (the buttons are a little narrower so it still fits on one row). It heads to the trainer now if you have a level banked, even with auto-train off, and takes party members who are ready when party training is on. A loop you were walking picks up again afterwards.
- Fewer `par`s while standing still: when you're out of a fight, not resting and everyone in the party is at full health and mana, `par` goes out every 30 seconds instead of every 5. Fights, rests, anyone hurt and party heals still check at the normal pace.
- Changes made in Game Data → Items (auto-get, auto-get up to, never get, auto-stash) are now written to the log file too, not just the log pane.

## 0.8.227.72

- Phone page: typing an address in Settings after it couldn't start ("no Headscale/Tailscale address on this PC yet") starts it straight away. Before, it waited up to 30 seconds, or until Settings was closed and opened again.

## 0.8.227.71

- Attack last answers every time a party member engages, several times a round if need be: a cast at the monster (`moves to cast … upon`), switching to melee, re-attacking after a heal. Their swings and casts landing no longer trigger a needless re-attack every round.
- Attack last: if a party member still engaged after your last attack, MudPilot tries once more with about 0.1 s of the round left, so you're last when it goes off.
- Attack last with a melee attack (bash, attack, backstab): when a party member joins the fight, MudPilot attacks again straight away, before the round goes off, so it's last for that round. Spell attacks still wait for their opening cast to land first.
- Saying `@attack-last on` to the party now hands attack last to the others and turns yours off, the same as telepathing it to one person. Before, it also turned yours on, so two characters kept re-attacking after each other.

## 0.8.227.70

- Attack last: when a party member attacks again mid-fight (a healer whose heal re-arms its attack every round), MudPilot attacks again after them so it stays last. Before, it only answered each member once per fight.

## 0.8.227.69

- Blind or in the dark, walking into the room of a monster that's back the moment it dies (the mummy, cave worm, slime beast, hydra…) attacks it by name every time instead of walking past. If the game says it isn't there, it's dropped. Shopkeepers and quest NPCs are left alone.
- Go to through a lever gate (the mummy's passage on crypt level 1): if the room already shows the way open, MudPilot goes straight through instead of turning back to pull the levers. If it's shut, or shuts before you get there, it does the levers as before.
- Stock boards: `abil` is read once per login, not again every time you come back into the realm (after training, for example). `pro` was already off on stock boards.

## 0.8.227.68

- Fighting a monster by hand: a spell you cast at a monster you're already fighting no longer ends your manual fight. The game's *Combat Off* / *Combat Engaged* used to look like the monster had gone, so MudPilot attacked right over your next cast. `c` counts as recasting.
- During a manual fight, auto-heal no longer goes out in the same round as your own cast (it replaced your spell), unless you're under 30% HP.
- Holding Enter (or a stuck Enter key) on an empty command line sends at most 4 looks a second, not 30 — the game was saying "slow down" and ignoring commands mid-fight.

## 0.8.227.67

- `@invite` from someone the leader's last room view didn't show (they'd just walked in) no longer gets "not inviting yet: you're not in my room" straight away: the leader looks first, then invites them or says no.

## 0.8.227.66

- Reading a spell scroll you bought (`read disr`, `read divine f`) no longer makes MudPilot type `abil` a few seconds later. Reading signs, books and the like still re-checks your quest flags.
- The bottom bar shows the experience still needed for your next level and about how long that is at your current rate, e.g. "350k to lvl · 3.2h" (2.4m, 9.5k…). It says "Ready to train!" once you have enough.

## 0.8.227.65

- Light spells in dark rooms: a fizzled or refused cast ('You have already cast a spell this round!') is tried again the next round instead of 20-40 s later, and it's cast during fights too, with your attack put straight back. Small characters whose starlight fails often no longer fight blind.
- Light spells are renewed about 15 s before they fade, once MudPilot has seen how long yours lasts, in rooms that needed lighting.
- Telepathing someone `@attack-last on` (`/Name @attack-last on`) hands attack last to them: your own attack last turns off, so the two of you don't race to attack after each other.
- `@attack-last`, `@auto-…` and `@auto-all` replies say whether they changed anything: "now on" / "now off", or "already on" / "already off".

## 0.8.227.64

- **Treasure digging: monsters that come out of a dig are attacked straight away.** It used to wait about 2.5 s for a room look. The bless-timer `st` read no longer goes out between digs either.
- **A boss you're timing your way past is left alone** unless it attacks you first.
- **The "Last 10 min" log line now shows how long a step takes to show the next room.** When steps are slow (over 1.5 s) and you're Medium or Heavy encumbered, the log suggests carrying less, at most once an hour.
- **Errands: a dropper with only one lair within reach** is now fought in that room, and the errand gives up after 20 minutes. Before, it stood there idle for up to 45 minutes "farming" a single room.
- **Errands: buying an item weighs price as well as distance.** A much cheaper shop a little farther away wins, and a shop you can't afford loses to one you can.
- **Errands: after "You cannot afford" at a shop, MudPilot goes to the bank right away** instead of trying to buy twice more first.
- **Errands: a restart in the middle of an errand for a loop or path** (not a Go to) now carries on with that loop, instead of walking to the shop and standing there.
- **Errands: if the walk to a shop or item room hasn't arrived after 30 minutes**, MudPilot logs it, gives the errand up and goes back to the loop.
- **"Too heavy to move" when you're just overloaded now drops your cheapest coins and says so.** It drops copper, then silver. Gold goes only when a party member's MudPilot is there to pick it up. It only says "weakened, waiting" when a weakness really is the cause.
- **Imported loops find their place more reliably when the room is unsure.** A step in one of the possible rooms now wins over a look-alike match.
- **Loops that pass the same room twice** (dead ends like Jungle Trail) no longer flick back and forth between the two steps after a missed move.
- **Treasure digging with no light now stops after 3 digs it can't see**, with a "carry a light" message, instead of digging blind in the pit for minutes.
- **Boss hunting no longer freezes the window** while it decides which boss to go for. It works out the full route only for the boss it actually picks.
- **The How? window, Bosses → Go to spawn and Paths → Build a loop** work out their routes in the background, so the window stays responsive on big maps.
- **More of your changes show in the log** ("You: set …", listing what was added, changed or removed): Item rules, How? "Not safe", the Bless tab and Bless rules window, and the Events tab. Problem reports include them.
- **Record Path / Record Loop won't save a recording with a blank name.**
- **The Paths tab search waits until you pause typing** instead of searching on every letter.
- **New profiles: "Drop the usual junk" starts off.** At low level everything sells. Turn it on once money stops mattering. Profiles that already have it on keep it.
- **Arriving or starting a loop also turns Bless back on**, along with combat, rest and heal (never Nuke).
- **New: "Only cast attack spells above N% mana"** (Settings → Combat, under Combat spells — both mana boxes moved up there from Spell choice). Below that line, attack spells stop and the character melees, so a healer keeps its mana for heals. Heals, cures and blesses still cast. It doesn't make the walk stop to rest for attack mana.
- **Coins picked up the moment they drop.** When "N gold drops to the ground" comes up, MudPilot sends `g g` straight away instead of waiting for the look after the fight, so a MegaMUD partner no longer gets there first. Other coins get the same treatment with `get <coin>`. Your cash rules, the stash room and the encumbrance limits still apply.

## 0.8.227.63

- **Fixed: a party stood still for hours after training a member.** After the member trained, both sat down to rest. The leader and the member were each waiting for their own rest to end before carrying on, but in MajorMUD "(Resting)" lasts until you do something, so nobody ever moved again. Training now waits on a rest for at most a minute, then goes back to the loop.

## 0.8.227.62

- **Bosses tab: hunted bosses first, and when you last killed or checked on each.** Bosses with Hunt ticked sit at the top, soonest due first. A new "Last killed / checked" column next to the Hunt box shows the most recent of: killed it, a hunt that went to look, or seen alive. Before, the Last hunt column sat off the right edge.
- **Hover a boss** to see its last kills with the time between them, the last hunt, and when it's due back over the next few spawns. So if you miss a kill, you can still work out roughly when it'll be back.

## 0.8.227.61

- **Fixed: Go to stood still in look-alike rooms with 'Calculating route…'.** When it couldn't tell which of a few identical rooms it was in, it planned from the likeliest one. Then it threw the plan away because the tracker still wasn't sure, and planned again, forever, without taking the step that would tell them apart. It now walks on, and the next room settles it.
- **Training money: the party shares, and only a nearby bank.** Someone short of their training fee:
  - The leader hands a short member gold on the spot. A short leader asks a member carrying enough to hand some over (at least 50 gold).
  - Only then does it check the banks. MudPilot reads `bal`, which lists each bank separately, and only uses a bank within the trip limit that actually holds the money. It never crosses the map for it.
  - If nothing covers the fee, that character skips training and says so. It no longer walks to the trainer every lap with 84 copper for a 250 fee.
- **New: `@balance`.** Answers with what's in each bank and the cash carried.
- **New: realms with goto's.** Settings → Moving → "This realm has goto's (sys goto sil, khaz, rhud, lost…)". Go to uses a `sys goto` when it saves as much walking as a teleport token would (solo only, for now). `sys goto sil` is known to land in Temple, Halls of the Dead. Where the others land is learned the first time you or MudPilot use one.
- **Sneak by: the leader clears the room when a party member starts a fight.** If a member attacks something the leader was sneaking past, or a monster it attacked follows the party into the next room, the leader now fights the room. It then sneaks on again. Before, Eco or Sneak by kept walking and left the member fighting behind with the monsters following.
- **Sneak by: heals wait for a quiet room, then sneak again at once.** While the party is sneaking by, heals wait for a room with no monsters and no lair, unless someone is under 30% HP. Right after the heal it sends sneak (like typing `grme;sn`), so it's hidden again before the leader walks it into the next room. Before, the healer healed beside the monsters, which gave the party away.
- **Fixed: a follower broke Sneak by after healing itself.** A follower's own heal line ("You cast greater mend on …, healing 44 damage!") counted as something hurting it. An HP tick from disease or poison right after then looked like being attacked, so it cast at a monster the party was sneaking past. Its log now also says why it started a fight.
- **Fixed: the round timer drifted between fights.** Paradigm's rounds average exactly 5 s, but the timer threw out the rounds that come early and learned about 5.04 s. Mid-fight it re-syncs every round, so that didn't show, but a few minutes after a fight the bar could be 2 s off: it said a new round when a spell still got "already cast a spell this round". Now the early rounds count, and between fights the bar follows the last half hour of rounds.

## 0.8.227.60

- **Update switches on the Basic page.** A new Updates box on Settings → Basic holds "Update by itself", "Tell me when a new MudPilot is out" and "When one of my MudPilots updates, update this one too". Update by itself is still off until you tick it, and worth ticking.
- **Low-level characters train by themselves.** Below level 15, when a trainer for your class and level is within 30 steps of your loop, MudPilot goes and trains at the end of a lap, even with Auto-train off. Leading a MudPilot party, it takes members who are also under the line to their trainers too. Anyone short of their fee gets it from the bank first: the leader stops at the nearest bank on the way, and each party member withdraws their own fee there. This also applies to party training with Auto-train on; before, a member who couldn't pay was left out. Settings → Loot → Training: "Even with that off, train by itself below level" (on by default; untick it, or change the level and steps).
- **Party heals can keep their own mana floor.** The Party tab's Party heal box now has "Only heal the party when your mana is above", one line for in a fight and one for out of a fight. "Same as Heal & rest" is ticked by default, so nothing changes until you untick it. Then you can, say, stop healing the party at 40% mana out of a fight so they rest instead, while still healing them in a fight down to 10%. Anyone under 30% HP is still healed whatever your mana.
- **Fixed: Update said "restarting at a safe moment" but never restarted.** If a second MudPilot was open on the same character (opened "anyway" from the character picker), it could take the restart the first one asked for and restart itself instead, leaving the first on the old version. A restart asked for by Update, @update or "update with" now belongs to the MudPilot that asked; another one on the same folder leaves it alone.
- **Fixed: casting spells you don't have after a reroll.** The spell list was read once each time MudPilot started, so after rerolling in the character editor it kept casting from the old list ("Your command had no effect."). Now it reads your spells every time you come back into the realm, and after the character editor it reads `stat` and `spells` again before casting anything.

## 0.8.227.59

- **Fixed: a character showing "already open" when it isn't running.** If MudPilot was closed the hard way (crash, Task Manager, a restart that didn't finish), its "in use" mark stayed behind. Once Windows gave that process number to another program, the character picker said it was open and wouldn't let you pick it. MudPilot now checks that the process really is the one that marked it, and that the character is still actually running. If it still says "already open" and you know it isn't, you can now click it and open it anyway.

## 0.8.227.58

- **Old update zips are cleaned up.** Each Update left its zip in your Downloads folder. When MudPilot opens, it now deletes the update zips it has already installed. A newer one that isn't installed yet stays, and so does anything that isn't a MudPilot update.

## 0.8.227.57

- **Fixed: standing still instead of resting before a dangerous room.** On a path whose step is marked "don't rest" in that room, "Danger ahead — resting to N% HP first" held the walk there but never sat down, so it waited minutes for HP to creep back up on its own. Now it doesn't hold in a don't-rest room. A don't-rest room is also no longer picked as the "quieter room" to walk to and rest in; it rests where it is instead.

## 0.8.227.56

- **Fixed: standing in the dark after a light spell fizzles.** After "You attempt to cast starlight, but fail." it waited 20 seconds before trying again. Two or three fails in a row meant most of a minute in the dark. Now it tries again about a round later.

## 0.8.227.55

- **New: Update button on the phone page.** One tap next to Connect / Hang up: MudPilot checks for a newer release and, if there is one, downloads it and restarts into it at a safe moment, the same as `@update`. Nothing to pick or confirm. It only shows on copies that can update themselves, and only phones allowed to control MudPilot can press it.
- **Phone page: "update available".** The page asks GitHub once an hour (only when *Check for a new MudPilot* is ticked). A character on an older version gets an *update* tag on its card, and its Update button reads *Update to X*. The character list gets an **Update all** bar: one tap updates this MudPilot, and the others on the PC (and in its party) follow, each at its own safe moment.
- **Phone page: Stop after lap.** While looping, it finishes the lap and stops in the first room that isn't a lair, so nothing spawns on a party standing still. Tap again to cancel; Rego carries the loop on.
- **Phone page: Relog.** Logs out and straight back in, then carries on the way it does after a dropped line. Not mid-fight, and only with Auto-reconnect on.
- **Fixed: gold left lying in the stash room.** With *Hide* on, coins you stash that lie in plain sight in your stash room (a monster's drop, or a stash someone's search turned up) were skipped as "your own stash", lap after lap. Now they're picked up and hidden with the rest. A dropped (not hidden) stash and a party member's stash room are still left alone.
- **Fixed: Hide cutting meditation short.** *Hide while resting* sent `hide` every 30 seconds, and hiding stands you up from meditating. Most meditates ended after one tick at about half mana, then the walk went on. Now it hides once per rest in each room, and never while meditating.
- **Fixed: sitting back down in the next room.** After a rest was cut short and the walk went on, a buff cast in the next room counted as "our own spell interrupted the rest", and it sat straight back down (35% mana, 94% HP). Only a spell cast in the room you were resting in keeps you resting now.
- **Phone page: where the time went and recent alerts.** A bar shows fighting / resting / moving / waiting on party over the last 10 minutes. Underneath is the last 24 hours of alerts (hang-ups, deaths, PvP, stops, tracks…) with times, kept across restarts, whether or not ntfy is set up.
- **New: ⏩ Skip the rest.** While it's resting, a **⏩ skip** button shows in the bottom bar, next to *Resting to full*. It makes it get up now and carry on instead of resting until it's full. Switching Rest off and back on does the same. It only works while you're above your rest lines (*Rest below HP %* and *Rest below MA %*). Below them it keeps resting and says why in the log. Turning Rest off still lets it carry on no matter what.
- **Settings tidied up.** Every setting is still there with the same value, but some have moved:
  - **Heal & rest** (new) holds everything about healing and resting: heal and cure spells, rest and meditate lines, regen spells, run / hang up below / if I die, rest gear and Smarter resting. It replaces the Health and Spells tabs. The heal spell, regen spells and light command used to be on both.
  - **Moving** (new) holds doors, running and searching, sneaking and light, Routing, On a loop, the Go to walker switches and Auto-roam. Most of these were on Other before.
  - Every hang-up switch is now on **PvP**. *Bless during combat* is on **Bless**, next to *while resting*. Party's waits and messages have their own box, because their notes were cut off at the window's edge.
  - Number boxes no longer stretch across the whole window. *Choose spells automatically* is shown once on Combat instead of twice. The Auto-tune resting button no longer covers the text under it.

## 0.8.227.54

- **New: update by itself.** Settings → *Update by itself* (off by default): MudPilot looks for a new release 5 minutes after opening and then every hour, downloads it, and restarts into it at a safe moment — not mid-fight, not in a lair room (so nothing spawns while the party's logged out), not on a Go to, not while Hands off is on. It logs back in and carries on; your other MudPilots follow as usual. A version you chose to skip is left alone.
- **New: Distances in the Goto list.** Search (say, "general store") and click *Distances*: the rooms shown (up to 25) are listed nearest first with their steps from here, using the same route planning as Go. Ctrl-click a few rooms to compare just those; measured rooms stay at the top while you search for something else, so you can compare different kinds of places. Preview route… and Go work on the one you pick.
- **Fixed: `abil` sent over and over on stock boards.** A stock board's `abil` has no quest flags, so it's now read once a session there. And on every board, MudPilot's own junk drops and stashing no longer count as quest steps (each one used to set off another `abil`).
- **Fixed: `pro` sent on stock boards.** Off Paradigm, `pro` shows your profile settings, not a room number — and it could go out in the middle of a fight. MudPilot no longer sends it there and goes by its room tracker; if you type `pro` and your board does answer with a room number, it's used again.
- **Fixed: unlocking a door by hand made MudPilot open a different door.** After you typed `use white key s` at a locked south door, "You successfully unlocked the door." got `open north` — the last door MudPilot had picked itself. The door that gets opened is now the one the last key or pick command named, whoever typed it.
- **Fixed: a bless cast mid-step broke a sneak.** Sneaking along a Go to, a bless could go out after the step but before the next room came in; when that room held monsters, the cast ended the sneak and they jumped you. While sneaking, blesses now wait until the room is in and clear.

## 0.8.227.53

- **The jungle's snake pit: straight through, no fighting.** In the Abandoned Temple hallway (16/1406-1410), which spawns snakes faster than anyone can kill them, nobody attacks: leaders walk on even while bitten, and followers don't join in. MudPilot fights there only when you can't get out (held, knocked down, pinned) or a party member is held. Whatever follows you out is fought as usual.
- **Jeweled vipers are left alone.** They're immune to magic and not worth the trouble, so they're never attacked unless someone's pinned or held; then it's melee only. (Set a spell for them in Game Data → Monsters to change that.)
- **Fixed: a follower stopped sneaking after a fight.** Two causes: a heal sent right after `sn` broke the sneak, but the game's "Attempting to sneak..." reply that came afterwards switched it back on; and follow moves were never checked for the "Sneaking..." line. Now the heal wins, and a follow room that comes in without "Sneaking..." means the follower sneaks again.

## 0.8.227.52

- **Fixed: one attack spell cast at everything.** If Attack spells held something that isn't a spell you know (a stray letter, say), every monster was treated as "magical — your usual spells can't hurt it" and your strongest spell (divine fury, for a missionary) went out at all of them. Now MudPilot melees and says once in the log that none of your Attack spells is a spell you know.
- **Fixed: Run turning Combat back on partway.** The Manual/Auto mode defaults (applied whenever a walk starts or stops) quietly switched Combat back on during a Run — e.g. picking Run again mid-walk — so it stopped to fight on the way. A Run or Sneak trip now keeps Combat as set until the trip's over; the mode defaults still apply to everything else.

## 0.8.227.52

- **The phone page on a laptop or desktop looks like MudPilot.** On a wide screen the buttons sit in a bar along the top that stays put, the game screen fills the left with the command box under it, chat is always open top right, and a live map is bottom right: you in green, your path in blue, regen rooms red, shops purple, doors, traps and up/down marked. Hover a room for its name; click one to Go to it (with phone control on). − / + or the mouse wheel zooms. On a phone the page is the same as before, except the command box now sits under the screen.

## 0.8.227.51

- **Fixed: every other room walked unsneaked after searching.** Searching breaks a sneak in the game, but MudPilot still thought it was sneaking, so the step after a room's searches went out without `sn`. It sneaks again before every step now.
- **Rooms are searched only once they're cleared.** With monsters still in the room (or a fight going on), Search each room waits; once it's clear it searches, then sneaks and moves on.
- **No blesses while sneaking past monsters.** A bless breaks a sneak, and the game won't let you sneak again with a monster in the room. While sneaking, blesses (Priority ones too) wait for the next room with no monsters, and MudPilot sneaks again before the next step.
- **New: show your damage each round.** Settings → Combat → *Show my damage at the end of each round on the screen* (off by default) prints a line like `» Round: 420 damage · 2 hits (1 crit), 1 miss · took 40` on the screen after each round, scrolling with the rest of the text.

## 0.8.227.50

- **Chat on the phone page.** A **Chat** button at the top of a character's page opens a chat box: gossip, telepaths, says, gangpaths, broadcasts and auctions as they come in, coloured by channel, with the last few hours already there. A red count on the button shows new lines while the box is closed. Pick a channel and type to talk; tap someone's name to telepath them back. Reading works on any paired phone; sending needs "Allow control from the phone" ticked, like the other controls. On a phone the chat fills the screen; on a PC it opens as a panel in the corner.
- **The phone page looks good on a PC too.** On a wide screen (a PC, or a tablet held sideways) the characters list is a grid of cards, and a character's page puts its stats and buttons on the left with a big live screen filling the right. The screen text is a little larger there, and the A−/A+ size is remembered separately for wide screens and phones. On a phone it looks the same as before.

## 0.8.227.49

- **Fixed: "update the others too" could fail with "Access is denied".** When one MudPilot updated, the other characters on the same PC downloaded the same file at the same moment it was being installed, and their update failed. Now they wait for the first one to finish installing (up to 4 minutes), then just restart into it. A MudPilot in your party on another PC still downloads it as before.
- **Pairing a phone is sturdier.** If a MudPilot can't share its pairing code with the others on the PC, its own page still takes the code, and Settings keeps showing it instead of blanking it after two seconds.
- **Fixed: @rego held up by someone who isn't in the party.** An @stop from a player outside your party (for example after they sent you @update) was taken as "they're restarting, wait for them", so the party leader's next @rego answered "waiting for X to get back first". Only party members' @stop counts that way now.

## 0.8.227.48

- **Fixed: "Pair a phone" didn't work with more than one MudPilot on the PC.** On Windows, two MudPilots could both take the same phone page address, so your phone could reach a different MudPilot than the one showing the code, and the code was turned down. Each MudPilot now gets a port of its own, and a pairing code shown in any MudPilot works on any of their pages.
- **One phone page for every character.** Open one address and you get a list of all the characters on that PC. Tap one to watch or control it right there, with no jumping to another address. One pairing and one home-screen icon cover them all.

## 0.8.227.47

- **Bosses tab: a Last hunt column.** Every boss hunt now leaves a note of when it went and how it ended: killed, wasn't there (someone got it first?), not in any of its lairs, took too long, cancelled, or didn't go (too many steps away, or no route). While a hunt is under way it says "hunting it now". You no longer have to dig through the log to find out a hunt went out and missed.

## 0.8.227.46

- **Control MudPilot from your phone.** The phone page used to be watch-only. Now it has Stop / Rego, Go to, Run and Sneak to any room (search by name or type a number like 12/2085), start a loop, Combat (Fight / Sneak by / Run), the main toggles (NoWait, Hands off, NoHang, Rest, Nuke, Heal, Bless, Get, Cash, Eco, Sneak step), Connect / Hang up, and a box to type commands. It's off until you tick "Let paired phones control this MudPilot" (Settings → Phone alerts), separately in each MudPilot. Phones can't change settings or see passwords, every press shows in the log as "Phone: …", and control only works over your private Tailscale/Headscale address, never a plain home-network address. On Android, Chrome's ⋮ menu → Add to Home screen gives it an app icon.
- **VPN setup help.** A new "VPN setup help…" button on the Phone page section explains why the phone needs a private VPN to reach your PC (opening a router port would put your characters' controls on the open internet), and walks through setting up Tailscale, which is free and takes about five minutes.
- **Stash coins at the loop's start.** New tick box on the Loot tab, next to the default stash room: "No stash room set? Stash coins at the loop's start". When it's ticked and neither the loop nor the Loot tab has a stash room, MudPilot hides the coins you've ticked to stash (not items) in the loop's first room as it passes. A stash room you've set still wins and works as before. Off by default.
- **Checks for updates every 6 hours,** not just when MudPilot opens, and shows the update bar at the top when a new version is out. "Skip this version" makes the bar go away until a newer one comes out, and the bar's "Release notes" button shows what's new.

## 0.8.227.45

- **New: bring a party member back in by page.** When a party member hangs up at low HP, it now reconnects and waits at the BBS menu (up to 60 minutes) instead of going offline, if it lets someone @relog it (Remote tab, "hangup"). Once the monster's dead, that player types `@bringback <name>` and a BBS page brings it back into the realm. If monsters are still in the room, it hangs straight back up. The page only works for that character in that realm (one account can have the same name in the PVE and PVP realms), only from the user ID that player's MudPilot shared, and only once. Settings → Remote → "Bring back in by page": on/off, how long to wait, and the page command and page wording, for boards that word pages differently.

## 0.8.227.44

- **Update one MudPilot and the others follow.** When you update a MudPilot and restart into the new version, your other characters on the same PC and the MudPilots in your party update too. Each one shows a 20-second countdown ("Not now" stops it), then restarts at a safe moment and logs back in. They only ever install GitHub's newest official release, and only if it's newer than what they have. Settings → Other: "When one of your MudPilots updates, update this one too" (on by default).
- **No more Enter every few seconds when you're standing idle.** In the bank or anywhere with nothing going on (not walking, resting or fighting, no monsters in the room), MudPilot now sends a keep-alive Enter every 8 minutes instead of every 6 seconds. Anything that walks in still gets an immediate look.
- **Preview route… opens with a short list of what to watch for on the way:** items or keys it needs and whether you have them, locked doors to pick or bash, tolls, traps, hidden exits, dangerous and risky lairs (the worst one named), and monsters that see hidden. Red is a real problem, orange is worth knowing, and a clear route says so.
- **See-hidden warnings on the way.** Preview route… now shows in red every place where monsters that see hidden can turn up, with their names in the right-hand column ("Sees hidden: umber hulk"), and says how many there are at the top. Sneaking won't get you past them, so a low-level character that only gets through by sneaking can avoid them (double-click) before going. A Go to started with Combat on Sneak by also logs a heads-up listing those places.
- **Risky and dangerous lairs on the way.** Preview route… also marks lairs by what they're expected to do to you (your max HP, AC/DR, how fast you kill, your party): orange "Risky: 3 × cave bear, ~45% of your HP" from 35%, red "Dangerous" from your route danger % (60 by default). Routing already goes round dangerous lairs when there's another way; when it can't, the Go to logs a heads-up naming them.

## 0.8.227.43

- **New: Run and Sneak to a room.** » Run and ◌ Sneak buttons next to Goto (and Run / Sneak beside Go in the Goto window): pick a room and MudPilot walks there with Combat on Run (past everything) or Sneak by. When the trip's over (arrived, stopped, or it couldn't go) Combat goes back to what it was. Switch Combat yourself on the way and your choice stays.
- **Hitting one monster yourself doesn't turn the rest of its kind into targets.** After you attack a non-hostile monster (a male slave, a guard) and it swings back, MudPilot used to treat every monster of that name as "attacking you" for two minutes, in that room and the next ones, and went after them itself. Now only one that swings at you in the room you're in counts, and the end of the fight clears it.
- **Session stats has MegaMUD's Monsters box.** Game Data → Session stats now shows Killed, RTK (average rounds to kill), RTC (average rounds per fight, first round to the last kill), Had to run, and your lowest Health and Mana this session with their %.
- **Exp needed and Time to level work like MegaMUD's when you stack levels.** Exp needed shows the level it gets you to ("103,031,678 (L57)"), counting levels you can already train for, and Time to level says how many levels you'll be able to train by then ("+2 in 13h 20m"). It's checked against the game's own exp line, so a board with its own exp table just keeps the old display.
- **No more 'pick north' at a plain exit at the start of a Go to.** If you walked into a closed door by hand and opened it yourself, MudPilot remembered the bump, and the next Go to — even much later, in another room — started by picking or bashing that direction there. A bump now only counts in the room it happened in, for two minutes.

## 0.8.227.42

- **Less 'abil' spam.** Map commands that open the way on from the room you're in (push sarcophagus, the Lost City treetops' turn knot / push knot / tear bark, go hatch…) are walking, not quest steps, so they no longer re-read 'abil' — or, leading, put the whole party on a quest watch that read 'abil' every 30 s. Dropping coins for weight doesn't either. A command at a quest-flag gate still re-reads.
- **A Go to that can't go always says why.** Picking the same Go to again after "you need rope and grapple…" only logged the reason (the inventory re-check made the refusal come a moment later); now it pops up every time, for your own Go tos.
- **Back keeps going back.** Pressing Back again walks further back the way you came, instead of to and fro between the last two rooms.
- **Stats window at a level you've earned** says "0 — ready to train" instead of "type exp".

## 0.8.227.41

- **Credits: MudPlay.** Thanks to Tehshortbus for MudPlay (github.com/Tehshortbus/MudPlay, MIT licence): several MudPilot features were built after studying it and a few of its formulas were ported. The credit is in the README, Help → Credits and the About box; the MIT notice is in THIRD_PARTY_NOTICES.txt, which now ships with every download (with LICENSE).

## 0.8.227.40

- **Rest gear can't kill you any more.** Swapping into the regen set at very low HP took off rings and wristbands that add max HP, and the drop finished a badly hurt character off. Max-HP gear now stays on when taking it off would bring you near zero, and a ring or wrist swap counts the moment both are off.
- **"Danger ahead — resting to 100% HP" rests stay down.** The rest used to stand up at the normal "rest until" line, then sit back down, swapping gear each time. Rests like this one also keep your max-HP gear on, so 100% can be reached.
- **No false "character died" stop** from a chat line that mentions dying ("how'd you die lol").
- **The death replay covers the whole bleed-out**, starting a minute before HP dropped below 1.
- **Go to plans fast again.** 0.8.227.39 added a class check for the Grand Hallway's class filter rooms, which made the first big Go to take several seconds longer to plan. It's back to a fraction of a second.
- **A hang-up mid-comeback doesn't send Rego back into the room you ran from.** Rego goes back to your loop (or the Go to you were on) instead.
- **Followers fight again after their leader restarts.** A follower could keep holding fire for a whole loop, thinking the leader was still sneaking by.

## 0.8.227.39

- **New: a Basic page in Settings.** The everyday settings on one page, MegaMUD style: character, combat (melee, jumpkick or spells), heals, blesses, rest, party, loot and safety. Everything else is still on the Advanced tabs, each Basic section has a "more…" link to its tab, and a search box finds any setting by name.
- **A loop starting switches Sneak by to Fight.** Sneak by gets you there; the loop is where you fight. Go tos, errands and boss trips keep sneaking.
- **Nuke straight after mist.** After the last "Dangerous fight: curse first" spell, the attack spell goes 0.4 s later instead of waiting for the next round. A curse refused with "already cast a spell this round" is cast again, not skipped. The pre-attack spell waits for a free spell slot.
- **Fewer lost rounds.** Comet, chain lightning, hellstorm and death touch casts are recognised as yours, so they aren't re-sent mid-fight. The round clock keeps closer to the server's beat. Attack last no longer re-sends the opening attack before its first round.
- **Rests:** no rest or meditate next to monsters Sneak by is walking past. Resting ends a sneak and MudPilot now knows it. Regen gear stays on through a spell cast mid-rest. No sitting down while a step is still in flight.
- **Loops:** a loop started again part-way picks up at the right step when it passes a room twice. Part laps aren't counted as laps.
- **Party:**
  - A member who rejoins while the leader rests isn't waited on forever.
  - @blind and @held are told to the party.
  - A follower's pyramid timer ends at level 3 too.
  - Comebacks stop on a disconnect or a hang-up.
  - Owed @oks are sent after a party break.
  - @command refusals asked to the whole gang go only to the asker.
- **Logins:** nothing automatic goes out at the BBS login (a leftover 'pro' could land in the password prompt). Your own 'e' at the realm menu isn't doubled.
- **Pathing:**
  - A refused boat passage doesn't hold the walk "at sea" for 10 minutes.
  - Class filter rooms (Grand Hallway) are walls for classes they bounce.
  - A random drop into a look-alike room asks where you are.
  - Key-only doors fetch their key first.
  - A pickable door needs picklocks.
  - Dark rooms don't carry monsters into the next room.
  - Better MegaMUD path matching: '@party go portal' steps, look-alike start rooms and random drops.
- **Stock boards:** 'Your command had no effect.' after `abil` isn't read as a failed step, and `abil` stops being sent when the board doesn't have it.
- **Boss drops** don't pick up coins your cash rules would drop. Shop trips stop after the shop refuses.
- **Simulate and Best case:** single-monster rooms run 300 fights (one roll used to decide win or die). Best case counts every cast's mana and honours "Choose spells automatically" being off.
- **Settings:** config slots keep login steps and quest flags with the character. Start-up survives odd settings files.

## 0.8.227.38

- **New: spell round countdown.** A second bar on the status line, purple, next to the combat round bar. Spell rounds are every 3 seconds, separate from the 5-second combat rounds: blesses, curses and heals over time wear off and tick on them. MudPilot learns the beat from when your spells wear off, so it shows up after the first couple of wear-offs.

## 0.8.227.37

- **New: @update.** A friend can update your MudPilot to the newest release by telepath: `/Bob @update`. Only players on your Remote tab ticked **Update** (or already allowed to @relog you) can, never just anyone in your party. It only ever installs the newest official release, and only if it's newer than yours. It waits for a safe moment (out of fights and danger rooms), restarts, logs back in and carries on, and tells them how it went. Works on the ready-to-run build opened from its shortcut.
- **Fewer 'abil' reads.** The bot's own room search and a bless from your worn weapon ('use black flail') were treated as quest steps, so 'abil' went out after nearly every room. They don't count any more; quest commands like 'use lion key', 'turn stand' or 'ask ...' still re-read your quest flags.
- **A loop you pick isn't taken over by an older Go to.** A Rego or Go to that was still being worked out (or waiting on an inventory check) could start a second after you picked a loop, and walk off somewhere else (in one case across the realm to fetch a key for a Go to you'd already stopped).
- **Your own Go to replaces what Rego remembers.** Picking a Go to while you're already standing there left Rego aimed at the trip before it.
- **A party pickup on the way to fetch a key doesn't forget where the key was for.** After fetching the member, it carries on to the real destination, not just to the key room.

## 0.8.227.35

- **Search each room N times does all N searches.** It used to stop at the first find, so in rooms that always have something hidden (the Crypt's coins) it only ever searched once. A 2nd search can turn up more.
- **Manual/auto mode defaults no longer switch Search off.** Search stays on until you turn it off. It's gone from the mode-defaults boxes in Settings.

## 0.8.227.34

- **Casting a spell breaks your sneak, and MudPilot now knows it.** It used to cast (mana flux, an area spell, stoneskin) and then step on thinking it was still hidden, which walked the party into monsters it meant to sneak past. Now it sneaks again before the next step.
- **Sneak by followers don't carry a fight into the next room.** A swing from the last room's monster, or the leader's last target from there, no longer counts as "being attacked" or "the leader is fighting" here. Followers hold fire in the new room unless something there attacks them or the leader fights there.
- **"You notice the mage sneaking out…" isn't a broken sneak.** Only a member seen sneaking *in* makes the party fight the room.

## 0.8.227.33

- **Followers sneak too.** A MudPilot follower whose leader is in Sneak by now sneaks in every room it can (no monsters there), even with its own Combat set to Run. A follower with its own Sneak on (or told `@auto-sneak on`) also sneaks in each room now. Before, a follower never sneaked on its own, because it never walks a step itself. It doesn't try when sneaking can't work: Stealth 0 or less, a raft, failing over and over, or "You may not sneak right now". The leader already sneaks every step in Sneak by, so you don't need to click Sneak first.

## 0.8.227.32

- **Sneak by works for the whole party.** A leader in Sneak by now tells its MudPilot followers, so they don't start a fight with the monsters the party is sneaking past. A follower still fights when it's attacked or the leader starts fighting. It also fights when a party member's sneak breaks in the room ("You notice the mage sneak into the room…"), unless the room's too stacked to win. The leader fights the room in that case too. Followers also sneak in each room with no monsters, so they move hidden with the leader. This is handy when a mage, who often breaks sneak at level 40-50, walks with the party: you can cross the realm fast without watching every room. Followers on an older MudPilot, or on MegaMUD, fight as before.

## 0.8.227.31

- **The Combat button has three ways: Fight, Sneak by and Run.** Click it to go Fight → Sneak by → Run and round again. Alt+S flips between Sneak by and Run. Fight is the usual. Run is Combat off: walk past everything. Sneak by sneaks every step and walks past monsters, and stops to clear the room when the sneak breaks, a monster there sees hidden, or something attacks. Sneak by used to be a separate button that Combat off quietly overrode, and it switched itself off after 100 rooms. Now it's part of the Combat button and stays on until you switch it, even across a restart.
- **Sneak by keeps running from a room too stacked to win.** When the sneak breaks or a see-hidden monster turns up in a grossly stacked room, Sneak by now works out what the room would do to you. That's the same sum Go to uses to keep you out of deadly lairs: what the monsters hit for, for as many rounds as the party needs to kill them, against the lower of your HP now and your weakest party member's HP. If it's 60% or more, MudPilot keeps running instead of stopping to fight, walks on out of combat and doesn't sit down to rest there. Held, it fights back, since it can't leave. The log says which: "fighting cave bear" or "too much to fight … running on".

## 0.8.227.30

- **Sneak by is easy to find on the toolbar.** If you'd dragged your toolbar buttons into your own order before 0.8.227.25, Sneak by went on the far end, after Hands off. It was also the only button with no icon, so on a narrow window it was off the edge. Buttons added in an update now go next to their neighbour in the usual order (Sneak by right after Sneak), and Sneak by has its own icon: footprints with a ».
- **Exp needed and time to level fill in by themselves.** The Stats window said "type exp" until you typed 'exp'. MudPilot now works it out from your 'st' (total exp and level, which it already reads) and your class and race exp chart. It sends no extra command. A real 'exp' line still wins, and training still waits for one. On a board whose classes or races MudPilot doesn't know, it says "type exp" as before.

## 0.8.227.29

- **The mouse wheel no longer changes settings.** Scrolling down the Settings window, the wheel would change whatever dropdown or number box passed under the pointer, without you noticing. Now the wheel just scrolls the page. To change a value, click its arrows or type in it; an open dropdown list still scrolls with the wheel.

## 0.8.227.28

- **No second bless right after a recast that follows a fizzle.** When an early recast failed ("You attempt to cast protection from evil, but fail.") while the old one still had a few seconds left, the 'st' read just after was taken as the new cast's full length ("Learned prev lasts 6s"), so the real recast was followed by another one a few seconds later. A failed or not-enough-mana cast no longer teaches the bless length.
- **Clerics: no 'abil' after every turn undead.** 'turn fierce zombie' was taken for a quest command (like 'turn stand'), so MudPilot read your abilities again after nearly every fight and filled the screen with the table. A known spell aimed at a monster in the room no longer counts; room commands like 'turn stand' still do.
- **Update check failures are written to the log.** The reason (and the error's details) was only shown in the box and the log pane, so a problem report couldn't show why the check failed. It now goes into the day's log file too.
- **Check for updates works on PCs that failed the secure-connection check.** Some Windows PCs said "couldn't check for updates" with CERTIFICATE_VERIFY_FAILED ("unable to get local issuer certificate"), even though GitHub opened fine in a browser. Python checks GitHub's certificate against the roots it can read, and Windows only fetches a missing root when its own secure connection asks for it. Now, when that check fails, MudPilot asks the operating system to check the certificate instead (Windows' own check, the same one your browser uses; macOS's on a Mac). It's still a full check, nothing is switched off. The same goes for sending a problem report and phone alerts. This uses truststore (MIT licence), shipped inside MudPilot.

## 0.8.227.27

- **Paths without a name show one in the Paths list.** MegaMUD saves many paths with no name and no start or end room written in the file, and the Paths list showed them blank (just an arrow). They're now named after their first and last rooms from the map ("Town Gates → Estwall Street", or "Loop @ …" for a loop), or by their file name if they don't match the map. Paths that do have a name or room labels look the same as before.

## 0.8.227.26

- **Update errors say what went wrong, in plain words.** When Check for updates or Update fails, the box now says why and what to do: GitHub is limiting requests (wait an hour), your system's file isn't up yet (Mac and Linux files can arrive a few minutes after a release, try again in 10-15 minutes), no internet, a firewall or antivirus is blocking MudPilot, the computer's clock is wrong, MudPilot isn't allowed to save in its folder (Program Files, OneDrive, or the zip open in another program: it names the folder), the disk is full, or the download came through broken. The raw error is still at the bottom for reports, and it's also written to the log now. A compiled copy whose system has no file in the release yet no longer gets told it "runs from source".
- **A bless that fails to cast no longer shows as up.** After "You attempt to cast bless, but fail." the bless panel counted it as cast ("recast in 223s") and nothing recast it until then. Now it's not up, and it's cast again straight away. Another spell failing at the same moment doesn't count against the bless.
- **"Min mana for combat spells" set above your max mana says so.** It's mana points kept back, not a percent. Set to 40 with 34 max mana, no attack spell could ever go off, and the monster line just said "not enough mana for turn undead". Now it says the setting is more than your max mana, the log says how to fix it, and the setting's tip says it's points, not %.
- **No more flipping between a spell and melee in one fight.**
  - Spell lines like "You cast turn undead on fierce zombie for 19 damage!" ("on", not "at") weren't seen as our spell landing. About 10 s in, MudPilot re-sent the spell, which restarts combat and loses a round.
  - A bless cast mid-fight (its *Combat Off*) wiped the Max casts count, so the spell went out again after the casts were used up.
  - **Max casts now counts rounds the spell goes off, not commands sent.** The game repeats your spell every round, so counting sends meant a Max casts of 2 or more almost never switched to melee. A spell that casts twice a round counts once.
  - Once it's swinging, switching back to the spell waits until there's mana for two rounds of it above "Min mana for combat spells". Before, one regen tick over the line sent the spell, and the next round put it back to melee.
  - A Max casts count left over from the last fight no longer opens the next one on melee.

## 0.8.227.25

- **New: Sneak by** (toolbar button). Turn it on before a long walk and MudPilot sneaks every step and walks past monsters instead of fighting them, for the next 100 rooms (Settings → Combat → Stealth: "Sneak by lasts"), then switches itself off. It still fights when the sneak breaks or can't be done, when a monster in the room sees hidden (MME's SeeHidden flag — it would spot you anyway, so it's fought before a pile builds up behind it), or when something attacks. A blue badge shows the rooms left; click it to stop early.
- **Back to your own party when someone else's breaks up.** Joining another player's party and then getting dropped from it left both MudPilots asking that player to come back for them (they never would). Now the leader re-invites the members it had before, and a member asks its own leader to come back for it.
- **@reloop invites your loop partners.** It goes back to the last loop as before, and now also invites whoever was in your party on that loop, if they're standing in the room (remembered across a restart).
- **New remote: @hang on / @hang off.** '@hang off' switches NoHang on from a party member (no automatic hang-ups: PvP, low HP, enemies, rules); '@hang on' puts them back; '@hang' says which. Needs the Hang up permission, like @hangup. Off again whenever MudPilot starts. On a PvP realm NoHang (from @hang off or the toolbar) now switches itself off after 20 minutes: the party is told with 5 minutes left, another '@hang off' gives 20 more, and the NoHang banner shows the minutes left.

## 0.8.227.24

- **"Min mana for combat spells" is easier to find.** The setting that stops attack spells below a mana level (warlocks, gypsies) was labelled "Keep mana in reserve". It is now "Min mana for combat spells" (Settings → Combat → Spell choice), with a note that it counts mana points and a hover tip. Same setting, nothing to change.

## 0.8.227.23

- **Loops and paths with a small recording glitch now match the map.** If MegaMUD wrote the wrong room code on one or two steps of a longer path, MudPilot used to reject the whole path, so Rego couldn't find its way back to a loop after a fight pulled you off it ("that loop isn't matched to MME's map"). The Graveyard small loop was one; about 30 other common paths and loops match now too.
- **New — room curse before a fight, for melee characters too** (Settings → Combat → Pre-attack spell "at [ ] + monsters"): set a curse like wind or pclo and how many monsters it takes, and MudPilot casts it once as the fight opens, before attacking. It now goes out even with combat spells and Nuke off, sends room spells with no target, tries again if it fizzles (up to 3 casts) and waits for the spell to go off before swinging. The PreAttack button still turns it on and off.
- **Settings tabs fit a normal-size window.** Long notes and tick-box labels used to sit on one line, which made several tabs 1,000-1,300 pixels wide (Health, Loot, PvP, Other…). They wrap now, and on the Health tab the longest notes moved into hover tips.

## 0.8.227.22

- **Search:** "Search each room 2 times" now searches every room twice. Before, it skipped every other room and searched the rest only once. Paradigm's "Your search revealed nothing." is also recognised now, so the next search goes straight away.
- **Loot:** coins and items a search turns up are now picked up (Get cash / Get items). The look after a search doesn't list them, so they were being left behind.
- **Gear:** auto-wear now puts on the upgrade you just picked up straight away, instead of the one you picked up before it. A shop room shown twice could leave every later upgrade one pickup behind.
- **Combat:** with "Max casts in a row" set to 1, the spell now gets its round before MudPilot switches to melee. Before, it sent the attack straight after the cast, so the spell never went off.
- **New — finish off a nearly dead monster cheaply** (Settings → Combat → "Nearly dead monster: finish with"): once a monster has under 25% of its HP left (adjustable), MudPilot switches to the cheapest spell that should still kill it, or to melee, instead of the big spell. Off by default; hover it for details.
- **Settings → Combat now has everything about fighting:** engage rules, melee and backstab, combat spells, spell choice (the old Attack spells tab) and Max attack casts (was on the Spells tab). The Spells tab keeps healing, regen and cures.
- **Settings wording:** "Switch below % of rated" is now "Skip resisted spells under … % of full damage", with an explanation when you hover it.
- **Go to:** no more sending "ask Jorah transport" (or any other quest-only teleport) over and over when your character doesn't have the quest. Quest flags from a character you switched away from no longer carry over, and a teleport command that does nothing is walked around after 4 tries.

## 0.8.227.21

- **Other BBSes draw right.** The "where's your cursor?" logon check (Synchronet, Mystic…) is answered, odd escape codes no longer show as junk or hold back a login prompt, and full-screen ANSI pages (menus, train stats, Paradigm's title art) draw like a real terminal.
- **PvP:** A player hitting you is noticed whatever verb the game uses ("Vendor whaps you" was missed), and with "Hang up on PvP" off an attack is also written to the log.
- **Stock boards (no `pro`):** a Go to from a room that looks like others plans from the likeliest one instead of refusing (up to 12 look-alikes), a wrong guess is ruled out when its step times out, and Alt+R past a boss covers that boss for the rest of the walk (the Bloody Executioner stopped the walk in each of his 18 rooms).
- **Party:** a follower that was left behind sends `@ok` once it's back with the leader (the leader stood 45 s waiting), a new invite after a party break is joined straight away, the leader's wait for the party restarts after a boat trip, and a leader held a room or two from a member asks @where after a minute.
- **Errands:** after buying an item the Go to no longer gets stuck on a different way that needs a key you don't have, a shop trip with no money and none in the bank stops at once and says why instead of walking there broke, and choosing the nearest bank or shop no longer logs false danger warnings.
- **Pyramid (party):** a party quest-flag question left over from the start of the climb no longer restarts the old Go to after a stop (the 'then on to 12/2085' leg was lost), and the pyramid timer's hurry isn't dropped on a room the tracker can't name.
- **Look on sound:** when the game answers the look into the next room before your own room, the next room's monsters are no longer taken as being with you (it attacked a monster in the room below — "Your command had no effect.").
- The Log and Conversations panes keep the last 10,000 lines, so a run of several days doesn't keep growing in memory.

## 0.8.227.20

- **Go to plans faster.** Choosing a Go to location starts walking sooner: the map search is about twice as fast with exactly the same routes, the raft-shop check only runs when it can matter, and the first Go to after logging in no longer works out every lair's danger first (that's done in the background once your armour is read).
- **Fewer window freezes.** Re-planning a Go to while walking, Rego, @loop, boss hunts and party regroups now work their routes out in the background instead of freezing the window.
- **Stuck in a pit or pocket:** rooms whose only way out is a command (the grottos under 'dig grave', Flame Pit, trap pockets) are never planned round, and a loop knocked into one forgets failed exits before giving up. A way out that keeps failing now stops after 20 tries with an alert instead of trying forever.
- **Gear:** casting your own spell mid-rest no longer swaps the whole regen set off and back on, and taking off +HP gear no longer counts as being hit (it started fights with a lone monster).
- **Shop errands:** the bank trip before a shop errand no longer gets cancelled the moment it starts (it walked to the shop with no money).
- **Blesses:** a bless cast right after `st` no longer learns the old bless's time left as its length.
- **Simulate** now matches real fights much more closely: it uses your dodge and protection from evil, rolls damage, and uses the same spells MudPilot would.
- **The long HP prompt is read.** With the long statline (`[HP=448/448,MA=190/190]:`) MudPilot read none of your prompts: HP and mana never updated, and after a death every Go to and Rego stopped the same second with "Stopped: character died". Both prompt styles work now, and the long one's max HP / mana are used.

## 0.8.227.19

- **Treasure digging / the Dark Pit:** after digging too deep, "climb out" refused with "You cannot do that right now!" (a monster in the pit) no longer counts as the way out failing. Before, two refusals made MudPilot plan round the pit's only exit and stand there "lost and no route back to the path". Now it fights, then climbs. A room's only way out is never planned round: it's tried again after a moment.

## 0.8.227.18

- **Update now actually updates (compiled builds: Windows, Mac and Linux).** The Update button saved the new version in a folder the launcher never looks in, so MudPilot restarted on the old version. **If you're on 0.8.227.17 or older, download this one by hand once** (GitHub Releases or the Discord); after that, Update works.
- **Screen pauses are answered for you.** "(N)onstop, (Q)uit, or (C)ontinue?" gets N; "-- More --", "Press any key", "[Hit Return]" get Enter. It never answers your HP prompt or while you're typing. Settings → BBS → "Answer screen pauses by itself" turns it off. Auto responses, triggers and logon steps can now also match a prompt that sits on the screen without a line ending (after half a second) — that's why putting the pause in an auto response didn't work.
- **BBS screens no longer pile up on the last line.** After a BBS menu that places the cursor, the bottom row now scrolls instead of overwriting itself, a clear-screen (form feed) clears, and a line the BBS wipes and rewrites ("…(C)ontinue?g:1p-WG3NT!") comes out right. The status bar no longer says "Disconnected" while you're connected.
- **Stock boards (no `pro`):** the "no effect"/"Huh?" answer to `pro` is no longer read as a failed step. After two, MudPilot says the board has no `pro` and goes by its room tracker. Look-alike rooms with no `pro` to ask: a Go to carries on from the likeliest room instead of stopping after 60 s, and dark rooms are matched by the exits they still show.
- **Go to: fewer refusals, clearer reasons, faster planning.** Planning is about twice as fast (worst cases 80-130 s → ~25 s), with the same routes. A guard too strong to fight at a "room must be clear" exit (the Shadow Lord on the way to Talgarn) is walked round instead of stopping. A Go to started on the boat waits to land and walks on. A rare-drop key (10%) no longer beats a sure walk of similar length (Black Fortress). Fetching an item that costs far more than walking asks first. Refusals name the real wall (level, fare, quest flag, no key in the game) and shop errands fetch money from the bank first. A key farm no longer stands still next to a shopkeeper or banker. Combat goes back off after an errand that turned it on.
- **Getting lost and stops:** in the Dark Pit `pro` is asked every 3 s instead of 15 after a step; a step is re-planned instead of stopped right after `pro` confirmed the room; "You cannot do that right now!" retries in 3 s instead of a 10 s time-out. A party regroup invite after 'climb out' is no longer dropped as a repeat.
- **Path files:** wrong exits that MegaMUD paths taught (a step landing on a look-alike twin, room commands, 'i'/'l' read as moves) are no longer learned, and the known bad ones are dropped. Doors that need two button pushes in any order (12/2169) are opened. Loops with a `hide 500 gold` step can get back on their path.
- **Fights:** mid-fight blesses go out just after a round instead of just before it; no attack at a monster in the room you're leaving; the stall watchdog no longer fires right after you attacked; a caster with Combat off swings at a guard instead of standing there; the combat gear swap re-sends the attack; no extra look after every step into a lair (about 0.3 s a fight). A lone hostile Enigma Lord that's hitting you gets fought. Boss pass-through is timed on Go tos too, a Go to a boss's room doesn't stop before that boss, and our own death is no longer recorded as a boss kill.
- **Party:** a follower that drops rejoins its leader when it's back, and the leader fetches a member who comes back after it gave up. A member's @ok after you freed them releases the walk at once (it waited up to 30 s). A follower no longer walks off after rejoining, and the leader no longer walks back to an old room after a member answered @where. A follower's room tracking no longer falls one room behind after a peek. @reloop on a follower tells its MudPilot leader instead of being chased. Another leader's disband no longer blocks an ordinary invite. `@dark`: a member who can't see asks the party for light, and a member with a light lights it.
- **Resting:** a bless or heal mid-meditate no longer stands you up short of your rest-until mana. Blesses use your real level for their length (fewer early recasts), and blesses the game prints no start line for are learned from `st`. Spells your character doesn't have (a druid's `flux` rule) aren't sent.
- **Safety and robustness:** the saved password is never sent in answer to a chat line asking for it; launcher zips can't write into data\; message rules ignore chat; a damaged profile opens from its newest backup instead of blank; two launchers can't install at once; a held restart keeps its resume; the naked hang-up doesn't fire again on every reconnect after a death; a restart waits out the pyramid timer. Tracking alerts no longer broadcast your location because someone's chat named a player. A MegaMUD .ini import no longer keeps the MegaMUD password in the profile (it goes in Windows' Credential Manager). An update no longer replaces a board's MME data you imported yourself. Errors inside MudPilot now reach the log with where they happened.
- **Map window → room → Simulate…:** fights your character against that room's spawns: rounds and mana per kill, damage taken, win chance, whether it needs to rest, and exp/hour camping it. Best spots counts party exp sharing and rest time.
- **Junk list:** gear you wear, gear in a gear mode, and items named in your Loot, stash, sell or restock lists are never dropped as junk.
- MudPilot does about 44% less work per tick (same commands). Settings boxes keep decimals (2.5 stayed 2), and the README and setup guide match the current menus.

- **The usual junk gets dropped without setting anything up.** Every stone (amethyst, diamond, ruby, opaline crystal and the rest), the crimson scale armour, blackwood cudgels, arlysian rods and the other low-value loot from blackwood and bloodwood chests is left on the floor, and dropped if you already carry one. Settings → Loot → "Drop the usual junk" turns it off, and List… shows every item on it. An Item rule of your own for one of them (`diamond: get`) still wins. Worn gear, keys and quest items are never dropped.

## 0.8.227.17

- **Being stunned no longer turns off the room check for the rest of the session.** On Paradigm, MudPilot types `pro` to find out which room it's in, and it gave up on `pro` after three answers it couldn't read, counted since you logged in. Treasure digging keeps dropping you into the Dark Pit, which is a set of identical dark rooms with no exits. One "You are stunned!" answer there was the third of the day, `pro` went off, and every fall into the pit after that stopped the loop with "couldn't find the path for 60s". Now it takes three failed answers in a row, a stunned answer doesn't count, `pro` isn't sent while you're stunned, and Rego turns it back on.

## 0.8.227.16

- **A new install keeps your characters in a usual folder, chosen the first time you open it.** MudPilot asks where to keep your profiles, settings, maps and logs, and offers Documents\MudPilot on Windows and Mac or ~/MudPilot on Linux. You can browse to another folder or keep them next to MudPilot. It remembers your choice, and File → Data location… changes it later; "Copy my characters there" copies them and leaves the old folder as it is. Installs that already have a data folder next to them keep using it and are never asked.
- **Leaving a boat by token or teleport ends the voyage.** It used to keep counting down 'At sea' wherever you landed and wouldn't walk a new Go to until the timer ran out. Now, once you're in a known room that isn't on the ship, it says "Off the boat" and carries on.
- **When your Area spell can't hurt the room, the next-best one goes out.** If the game said it had no effect, MME says they're immune, or they resist it down below your efficiency floor, MudPilot casts the best other area spell you know and says so once. Before, the spell you set was the only area spell allowed, so the room got single-target casts. The druid had to switch his Area spell from acid tempest to earthquake by hand for the water-resistant crabs. Now acid tempest can stay set: the crabs get earthquake and everything else gets acid tempest.
- **Gear modes stop retrying gear the game won't take.** If an item still isn't on after two tries, it's left alone for 30 minutes and MudPilot says so once. The druid's gear modes sent 'wield runed petrified staff' and an inventory check 209 times in 20 minutes, on every switch between walking, fighting and resting, and the game answered "Your command had no effect." every time. Gear that does go on is swapped exactly as before.
- **Your Area spell goes out even if it's a low-level one.** Level-50+ mages, druids and priests skip attack spells under level 30 (no vine strike at level 55), and that rule was also dropping the Area spell you set yourself — without saying so. The druid set earthquake (level 28) for 3+ monsters and cast inferno at one crab of four instead. The spell you choose now goes out; the floor still holds for the spells MudPilot picks on its own.

- **Treasure digging digs once a round.** The game does one dig per round and queues the rest, but MudPilot sent 'dig treasure' every 2.5 s, so digs piled up. The mage's digs went every 2.6 s and the answers came out 4.0 s apart. Now the next dig waits until the last one's "You use your spade and dig up the ground…" is in, so it lands on the next round with nothing queued.
- **@reloop: back to the last loop.** `/Bob @reloop` sends that MudPilot back to the last loop it ran, even after a restart. If it's off the loop, it walks to the loop's start first. If it's in a Go to or following someone, it drops that first (it leaves the party, so you don't have to uninvite them). Pair it with uninvite to send a party member off on their own. It's in the "move" permissions, with @loop and @rego.
- **Uninvite someone and MudPilot lets them go.** When you `uninvite` a member ("Bob has been removed from your followers."), it no longer goes looking for them. Their MudPilot's @comeback is ignored, a fetch already under way stops, and a leftover "bring them through the portal" is dropped. Before, kicking two members and sending them off to loop had the mage walking back to fetch another player. Anyone who drops or gets left behind without you uninviting them is still waited for and fetched as before. It ends when they follow you again or you invite them.
- **Boss rooms you're only passing through: timed, not stopped at.** A loop or trip that goes through a boss's room on its way somewhere else (Harbinger of the Void, Shadow Master) used to stop at the door and wait for Alt+R. Now MudPilot times the round: it steps in just after a round goes off and out the other side before the next one, without attacking, the same as a run-through room. This is only for bosses that stay put. The Bloody Executioner comes after you, so it still stops for him, and any boss that turns up in the next room after you pass is remembered and stopped for from then on. It still stops when the boss's room is where the walk ends, or when there's no round timing to go by yet.
- **Window → Quests shows where you are.** A new "Where you are" list at the top shows each quest you've started, your flag from the last abil, and the step you're on ("EvilQuest (128) = 17 — 5th Evil: 128(17) 'Ask Enigma Lord bring', requires item 1341 ('red parchment')"). In the board's questflags pages, finished steps get a ✓ and your current step a ►. A new "Only quests I've started" box hides the rest, and a button opens the Quest guide.
- **Reading the quest pages works again.** 'Read them from the game' had stopped keeping anything new: the command that starts each page only counted after a summoning command like 'touch statue'. That also stopped MudPilot re-reading abil after you'd asked a quest NPC something. Pages now also end cleanly: an abil or par you type, or the room showing, no longer gets kept as part of a page. Abil is read after the pages, not in the middle of one.
- **A room you've started on gets finished.** With "don't attack under 3 monsters" set, a room of 3 got one monster killed, and then MudPilot walked off from the other two, which were now under 3. Min mobs now only decides whether to start on a room. Once the fight's begun there, what's left gets killed too.
- **A monster swinging at you while you meditate gets fought, even when it misses.** MudPilot only counted being attacked when your HP dropped. A crab walked in and lunged for three rounds, every swing missed, so it kept meditating (and once walked off with two crabs on it). Any swing at you now counts, hit or miss.
- **Treasure digging → a loop.** Settings → Loot has a new row: "Out of spades (treasure digging): open the chests, drop what's under that gold line, then loop [pick one]". When the spades run out, it opens every chest you dug up. Anything a shop pays less than your gold line for is dropped, the rest is kept, and then it walks off to the loop you picked. It waits out fights and Hands off first, and gives up after 4 minutes. It's off by default.
- **Mini map: a missed right-click doesn't throw you back to your room.** When you right-click across the map to look far ahead, empty space now does nothing. A yellow ⌖ Current room button (bottom right) or moving brings it back, and so does right-clicking your own room.
- **Farming a drop builds itself a loop of the monster's rooms.** Go to Balthazar needs the black serpent key, which drops from dark monks. MudPilot walked to one of their lairs, killed the one monk there, and stood there 'Idle' waiting for it to fill. Now any item MudPilot has to farm from a monster (the black serpent key, the black star key, a barmaid's tankard…) gets a loop of that monster's spawn rooms and lairs: up to 12 close together, nearest first. It fights them even under Eco, never waits for one room to respawn, and keeps going round until the item drops (45 minutes at most). A boss with one spawn room on a timer is still waited for.
- **The phoenix feather stays on in the Temple of Fire.** Gear modes' Combat gear swapped it off for the rainbow stone there, and the temple's fire got you ("A blast of flame jets out and burns you!"). Gear modes now leave on whatever stops a room's harmful spell, as rest gear has since 0.8.227.8. Walk into such a room carrying it but not wearing it, and it goes on, followers included. The burn line puts it straight back on too.
- **Loops wait at the Blackwood graveyard's weeping statues.** MME's graveyard room spell turns a weeping statue lying in the room into a Death Shrieker (150k exp, 1% a cast), so you have to stand there until it comes. On a loop, MudPilot now waits (resting meanwhile) at any room where a statue like that still stands, until the monster spawns and is killed. It walks straight past a statue that has already turned, and gives up on one after 20 minutes. The spots come from MME, so any room that works this way counts, not just the graveyard.
- **Gear you put on yourself stays on for 10 minutes.** Type `wear`/`eq` something (the phoenix feather in a room MudPilot doesn't know burns) and rest gear, Gear modes and the fighting set coming back after a rest all leave that slot alone for 10 minutes. Taking it off yourself ends that sooner.
- **`@friend` / `@neutral` / `@enemy <monster>` you type count for you too.** Said to the room, they set that monster for the party, but your own character didn't change. Now it does, the same way typing `@auto-combat off` does. A telepath to one character (`/the druid @friend flaming zombie`) still only sets theirs.
- **The Wooden Hut's two Enigma Lords.** The hostile one (2M exp) is fought, and the friendly one (3 HP) is left alone: one point of damage would turn him into another hostile one. That holds even though the hostile one hit you under the same name, and no area spell goes out while he's in the room, so he's still there for you to talk to. Both used to read as the friendly one, since the room is his. Also: an area curse in Dangerous fight: curse first now waits for the AoE safety like every other area spell.
- **The changelog moved out of the README into CHANGELOG.md** (thanks for the feedback).
- **Dangerous fight: curse first takes a list, one a round.** Put `mist, stnk` and MudPilot casts mist the first round and stnk the second. A room curse (MME: every monster here) goes out on its own, just `mist`, not `mist stone giant chieftain`. If the main monster (the boss, else the one you're fighting) resists, the same curse goes again next round (3 tries at most). A guard or two resisting doesn't count.
- **A leader's deliberate disband no longer blocks another leader's invite.** After another character disbanded on purpose, a PVE follower turned down the mage's invites and @joins for 5 minutes ("automatic regrouping paused"), so every portal or vortex needed an `@do join`. That pause now only holds back regrouping with the player who disbanded. Anyone else's invite or @join goes straight through. Your own disband still holds every automatic join, as before.
- **Session statistics → Players seen…** lists who you've seen in the game, newest first. Each row shows when you saw them, where (room name and map/room) and the other places they've turned up. Pick a time span (this session, the last hour, 24 hours, 7 days, or all), and double-click a player to go to where they were last seen. Friends show green and enemies red. Your own party is left out.

## 0.8.227.9

- **Asking an NPC something it has no answer for doesn't start a fight.** "old sea captain has nothing to tell you!" read as the captain going for you (it names you and ends in '!'), so MudPilot fought back. It cast magma blast, then swung at him once the druid had left, and his flintlock killed the mage. NPC no-answers ("has nothing to tell you", "doesn't know", "ignores you", "shakes his head"…) no longer count as an attack. One that really hits you is still fought back.

## 0.8.227.8

- **Regen gear keeps on what protects you from the room.** A PVE leader rested in the Volcanic Chamber. The rest set swapped his phoenix feather for the sparkling pendant, and the flames seared him for 40-60 a tick, down to 27 HP. Now, in a room whose spell an item you're wearing stops (MME's list: the phoenix feather in the volcano, a magma amulet), that item stays on and the other slots still swap. If a room hurts you mid-rest anyway ("You are seared by the flames for 49 damage!"), your fighting set goes straight back on, and that room gets no regen swap for an hour.
- **Boss rooms on Game Data → Rooms have a Stop box.** Type `bosses` in the search (or press **Boss rooms**) to list every boss room. Each one shows ☑ (stop before walking in) or ☐ (walk straight in). Click it to flip it. As a character outgrows a boss, untick its room; tick it again any time. It's the same list as the Stop column on the Bosses tab, so the two always agree.

## 0.8.227.7

- **Sell when the party's full.** New on Auto Sell: "…only once the whole party is full". The sell trip waits until nobody has room for another item on the sell list. The leader goes by its own encumbrance, and MudPilot followers now send theirs in party sync. Then the whole party walks to the shop, however far it is (Exquisite Blunt is 277 rooms from the cudgel loop; the usual trip step limit doesn't apply). The leader sells its own, then each MudPilot follower in the shop sells theirs, down to their own 'keep' rule. Once everyone's done, the party walks back to the loop.
- **Auto Sell counts stacks.** The game writes several of an item in the plural ("6 runed stone cudgels"), and Auto Sell looked for the singular name on your list, so it counted none and never went. Restock had the same problem and bought more than it needed.
- **Auto Sell finds shops that only buy.** Runed stone cudgels have no "Obtained From" in MME, and Exquisite Blunt lists them in its stock but never restocks them, so Auto Sell found no shop for them. It now also goes by the shops' stock lists. Restock doesn't, since those shops never sell one.
- **No @comeback when you disband on purpose.** When you disband the party you lead (to let someone else lead), your MudPilot first tells its MudPilot followers that it's meant. They don't send @comeback and don't regroup on their own for 5 minutes, the same pause the leader already keeps; your own @invite, @loop and @rego still work straight away. A party broken by a portal, a room spell or a trap still gets @comeback as before.
- **The MUD window can't get stuck scrolling up.** A click that closed a popup (the Goto list) could leave Tk thinking you were still dragging a selection above the top of the screen, so the screen kept scrolling up on its own. Clicking the yellow back-scroll bar jumped down, but the screen scrolled straight back up. The bar, Ctrl+End, Enter, the mouse wheel and Page Up/Down now stop that stuck scroll.

## 0.8.227.6

- **A follower dropping their raft is noticed.** The drop updates their pack, and their next party sync (within a minute) leaves the raft out of their kit. An older "@have log raft" yes no longer outlasts that: the newer kit wins.
- **Enter in the conversation window's box looks at the room**, like the command line under the MUD window. An empty Enter there used to do nothing.
- **A follower who can't pay a toll gets gold from the leader.** When the gate says "You do not have enough to cover the toll", the follower's MudPilot tells the leader's. Once they're in the same room, the leader gives them 50 gold (or the toll, if it's more). Party sync now also carries each follower's cash, so before a walk with tolls on it the leader tops up anyone short. Before this, the leader kept walking back through the gate for them and paying the toll each way.
- **A heal mid-meditate doesn't turn it into a rest.** Healing a teammate stands you up. MudPilot already sat you back down, but it sat you down to rest whenever your HP was under 'rest until', even when you were meditating for mana with HP over 'rest below'. It meditates again now.
- **New remote command @deposit-all**: the other player deposits all its cash in the bank it's standing in. It reads its pack first, so the amount is current.

## 0.8.227.5

- **No more sneaking on the spot with a raft.** A raft is a huge stealth penalty: The mage's Stealth went to -17, every 'sn' answered "You don't think you're sneaking.", and with "don't move unless sneaking" on, the walk sent 'sn' every 2 seconds and never moved. MudPilot read Stealth only as a positive number, so it never saw the -17. Now it doesn't try to sneak when your Stealth is 0 or below, or when you carry a raft and 'st' hasn't been read yet. After 3 failed sneaks in a row, it walks on without sneaking for 5 minutes.
- **Followers tell the leader what they carry right after logging in.** Party sync's kit (the raft, the golden idol) only goes out once the follower has read its pack, and a follower that just logged in might not read it for an hour. The leader then planned the party as raftless, and the mage waited at Shadow Lord's door. It reads its pack now.

## 0.8.227.4

- **Stopped right outside a boss's room, a Go to can back out the other way.** Going round a boss walls off his whole area (all of Farnholme for Shadow Lord), so standing inside it, at his door, there was no way out but through him. Inside the area now, only his own room is the wall.

## 0.8.227.3

- **Going round a boss counts the party's rafts.** A Go to that passes a boss you stop for goes round him, but the way round can take more water. MudPilot planned a party as carrying no rafts, so with Tagesh Plateau's exits out of use, it threw the way round Shadow Lord out and walked up to his room and stopped. Now rafts you hold, and that every follower is known to carry (party sync or '@have'), count.

## 0.8.227.2

- **A weakness no longer stops your walk.** Near full encumbrance, "You feel weak and powerless!" leaves you too heavy to move until it wears off. MudPilot should wait that out, but its stat check missed the weakness (the 'st' line says "weak and powerless", not "held"), so it counted every "too heavy to move" against the exit, went round it, and stopped. Now it waits, trying again every few seconds. Still too heavy after 3 minutes, it stops and says to drop something.
- **No room for a raft: the dry way, however long.** Before a Go to sets off over water (or anything else each walker has to carry, like a climbing harness), MudPilot checks there's room for it: your pack, plus the copper, silver and gold it can drop. If a party member couldn't take one in the last half hour, that counts too. Without room, it takes any dry way there is, not just one up to about double the length. Only when there's no dry way at all does it still go for the raft.

## 0.8.227.1

- **Macs: the MUD window lines up.** MudPilot asked for Consolas, a Windows font. A Mac doesn't have it, so the text came out in the system font, whose letters are different widths, and boxes and columns (character creation, `who`) went crooked. On a Mac, Consolas and the other Windows monospace fonts are now drawn in Menlo, which every Mac has. A font you've picked yourself and do have is used as it is, and your settings aren't changed. Font… and the Conversations font menu list the Mac's own monospace fonts first. Windows and Linux work as before.

## 0.8.227

- **Attack order for each monster.** Game Data → Monsters: pick a monster and press **First** or **Last** (or right-click it). Set non-hostile bosses like the storm giant king or storm commander to Last, and the little ones in the room get cleared first. A monster set First is fought before the others. The leader's target still wins when "Attack what the leader attacks" is on.
- **Resting no longer waits on a mana tick that isn't coming.** "Take one more tick when it fills you right up" timed its wait on the HP tick (every ~5 s meditating), but mana only comes back every ~15–30 s. A PVE leader sat at 100% HP and 86% mana for 7 s and got nothing. It now waits for the stat that's short, and only when that tick is due within 10 s. Otherwise it gets up and walks.
- **Edit loop: No attack / Don't rest on one pass through a room.** A room your loop walks through more than once now has a line for each time through ("1st time through — in from E, out W", "2nd time through — in from W, out E"), each with its own No attack and Don't rest boxes. The boxes above them still set every pass at once. Pick a pass and the map shows cyan arrows for the way it comes in and goes out, so there's no guessing whether a mark is before or after a move. The map label reads `NA 2/2` when only the 2nd pass is marked, and the list on the right has a row per pass. The .mp file is unchanged, so MegaMUD still reads it.
- **The map's hover label wraps instead of running off the edge.** One fact per line (room, regen room and what spawns there, traps) on a dark box that stays inside the map. A regen room also says when it respawns: your own timing if you've camped it, else MME's delay.

## 0.8.226.2

- **Macs no longer beachball on Character → New character…** (or any other menu item that opens a box). On macOS 27 a menu pick runs inside the system menu bar's own callback, and a box opened straight from it kept that callback waiting, so macOS showed the app as frozen. On a Mac, menu picks now run just after the menu closes. Windows and Linux work as before.

## 0.8.226.1

- **Macs no longer freeze on the loading screen** at "Opening the gates…". On macOS the loading screen's redraw never returned once MudPilot's timers were running, and the window layout re-applied itself hundreds of thousands of times in its first 10 seconds. Windows and Linux work as before.

## 0.8.226

- **A boss you stop for is a wall for routing.** A Go to takes any way round it, however long, unless the boss's room is where you're going. A PVE leader's Go to the Great Pyramid went through the Crazed Inquisitor's Command Room (and a pool dive, a portal and an imp teleport) because the Khazarad → Dusty Village way was 160 rooms longer than the old "about as short" rule allowed. The every-key fallback (doors to pick) now goes round bosses too. A boss you'd simply fight keeps the old rule.
- **Look-alike rooms that all lead the same way don't need 'pro'.** Every Dark Pit's 'climb out' lands in 13/211, so after a dig drops you in, MudPilot doesn't ask which pit it is (26 'pro's in 10 minutes of digging). Look-alikes with different ways out (mazes, the Great Pyramid) are still checked.
- **The MUD screen's back-scroll stops fighting you.** Scrolling up while fight text poured in could snap you straight back down. Tk reports a scroll only when it's idle, and a line arriving before that queued a jump to the bottom.
- **Clicking the yellow back-scroll bar** jumps to the bottom and puts you in the command line.
- **Up arrow brings back your last command** (Down goes forward again), as in MegaMUD. Handy for retrying a spell in a boss fight: Up, Enter. On Windows, the arrow keys were being read as the number pad, so Up walked you north. The number pad still walks, with NumLock on or off.

## 0.8.225.1

- **Treasure digging kept stopping:** a dig that drops you into the Dark Pit counted as being knocked off the path. At 2–3 laps a minute that reached 7 in 5 minutes, and the loop stopped. The climb back out after a dig no longer counts.

## 0.8.225

From the 2026-11-22 hunt: about 12,000 Go tos on 0.8.224.2, loop and party walks, and a day of the six characters' logs.



The author's picks from the hunt (HUNT_1123)
- **The Negative Power Plane by level:** under level 50 (the party's lowest) it's avoided unless it's the only way, and then it goes instead of refusing. From level 50 it isn't avoided at all, since it's much less dangerous there. So a level-50+ Go to to Tidepool goes through NPP to Port Blackwater and takes the ship to Terra Fuego, which needs level 50 and 2,000,000 copper. (From Silvermere the only way to Blackwater that keeps out of NPP needs quest flag 204.)
- **Two characters each running their own loop stay on their own loops.** No join and no more invites back and forth. Before, a "name that sorts first leads" join was decided, then refused by another check, and they kept inviting each other.
- **Drawing a loop on the map works wherever the keyboard focus is.** Clicking on the map first let its number-pad look-ahead take the keys: the view moved, but nothing was drawn.
- **Route searches are quicker and repeatable:** equal-length ways are broken by room number, so the same Go to gives the same route every time.
- **Leading a party, the items followers carry against room spells count** (a phoenix feather or magma amulet against magma heat). Followers' party sync only listed idols and passes, so the leader counted every lava room at full damage: "up to 3,060" for another character, who takes none. Followers on older versions still under-report until they update.
- **An errand finds the shop behind a door you said "try anyway" to.** The item search treated that door as a wall, so an L8 was told "the crowbar drops off Giovanni, too strong" with 8 shops selling one. If you said no, it names the door.
- **MudPilot's own Go tos are worked out in the background too**, as yours already were: back to the loop, comeback trips, errand and stash walks, event walks, boss-hunt returns, shop and bank trips, scroll and training trips. These froze the window for 2-13 s (about 45% of freezes). Rego, going round a failed exit and loop rotation still plan in place.
- **Leftover code from the old rooms-that-hurt wall is gone** (no change in behaviour).
- **Loop advice is realistic.** "A loop built around here could do …" is scaled by how this loop's own estimate compares with what it really pays (rests, waits, exp split, other players), skips a candidate that is the loop you're on, and is said once, not every 10 laps (the druid got "~4,412k/hr" 33 times).
- **"Upgrade here" is said once per item per session** (as documented), and never for an item your own rule stashes, sells or drops (the druid's runed stone cudgel: 18 alerts, then stashed).
- **The route question's answer is remembered for 3 hours** instead of being asked again on every re-plan.
- **Back in after a party low-HP hang-up:** monsters on your ignore list don't count as "still there".
- "What you really do a round" counts rounds you missed in, so a dropper doesn't look weaker than it is.
- **Stuck somewhere the map has no way out of** (aboard the Swiftwind, 14/744), a Go to says so instead of blaming the target.
- The time breakdown counts a party-wait rest that started topped up as waiting on the party, not resting.
- An errand leg whose Go to was refused for an item doesn't give up a second time with a wrong "no way from here" reason.
- Fewer log lines: "up on the tick" (the rest summary says it) and the knockdown "held … walking on" note (once every 10 minutes). Pre/post-rest commands show "; " instead of "^M".

Resting
- **Your own heal mid-rest no longer ends the rest early.** With heal at 85%, rest below 80 and rest until 89, the heal stood a paladin up at 81% and he walked on (178 of 188 rests). Once that took him into three manticores and a hang-up. It sits back down to 'rest until' now.
- **"Up on the tick" waits until mana is over the rest line too.** It stood up at 59% mana with the line at 60 and sat straight back down, with a full gear swap each way (186 times on PVE in a day).

Safety
- **A fresh start under the hang-up line no longer hangs up at once.** A board whose prompt shows no max HP read the first prompt (131) as full, then 'st' showed 131/738 and it hung up in an empty room. It waits for 'st' (15 s at most) first.

Fighting
- **No-attack rooms: the lap's last step counts too.** The 0.8.224 fix missed it (47 of 48 remaining casts at the Camp Site).
- **The stall watchdog knows touch spells** ("You reach out and touch…").

Walking
- **A Go to that its item check refuses says so.** It used to report "walking to…" (and @goto replied that) with nothing walking.
- **The "safe way round" never needs a door the party can't open** (it set off on a 1% key farm), and the question says whose max HP it means.
- **"No way into that area" Go tos are quicker** (15-50 s to about 6 s): look-alike rooms nothing leads to from here aren't searched.
- **A MegaMUD loop still being matched isn't stopped as "not matched to MME's map".**

Smaller fixes
- The saved password isn't looked up on every command sent (about 5 ms each; it showed in UI freezes).
- "Charged items you carry" is logged only when something on it is new (it was about 1,000 lines a session).
- The Stats and Exp chart panes aren't redrawn while hidden (22 freezes on one character).
- Settings → Connection: the reconnect hint no longer promises a back-off, and the unused "Longest wait between tries" row is gone.
- If MudPilot can't save your settings (a locked or full disk), it now says so in the log, at most once every 10 minutes, instead of failing silently.
- On Linux and Mac, the password and phone-alert messages say "the system keyring" instead of "Windows Credential Manager".
- Two old settings that do nothing any more (attack_last_wait, stash_looted) are marked unused in the code.
- The MUD screen scrolls once per burst of text instead of once per line. Scrolling back works as before, and the back-scroll bar no longer flickers.
- Faster start: the room commands read from the MME data are cached next to world.db, so the map loads in about a third of the time after the first start. The cache is rebuilt whenever world.db or MudPilot changes.

## 0.8.224.4

- **Item spells that need a two-handed weapon work after the first one again** (PVEREV's divine intervention failed 217 of 221 times). After any wear/remove line the hands lost their slot names until the next 'i', so the off-hand chalice wasn't taken off first. The slots are kept now.

## 0.8.224.3

- **A follower says "@ok" after rests again after a reconnect or a death.** Since 0.8.224 a follower that had been knocked down or held, then reconnected or died, never said "@ok" again until MudPilot restarted, so the leader waited about 2 minutes every rest.
- **The party low-HP relog really is twice at most.** A clear room on the look reset the count, so a character could relog again and again, lower each time. Now only 10 minutes ends a bout.
- **An engulfed follower says "@ok" when it's freed,** and later rests' "@ok" isn't swallowed (since 0.8.224).
- **A party you re-form yourself after a disband gets comeback again:** an invite or join you type ends the 5-minute pause.
- **A pyramid timed door that never opens is gone round at most every 10 s after 40 tries too** (it re-planned 1,037 times in 3 minutes).
- **Stop works while the "short way / safe way round" question is up.**
- **The safe way round gets the same boss-room and party-item checks** as the normal way, so it can't lead into a boss room or split the party at an item exit.

## 0.8.224.2

- **Rooms that hurt never stop a Go to any more** (the author: "being the only option, it should just go"). The 0.8.223/0.8.224 "N rooms that hurt in a row" wall is gone, with its "go anyway?" question and its "no route" messages: the only way there is walked. The druid's Go to to the Choira Pyromancer was stopped by the Lava Tube: 52 rooms of magma heat, counted at the most each room can do (60), came to ~3,100, and the real damage is far less.
- **A safe way round is offered when there's a real one.** If the short way has a run of rooms that could do more than half your max HP (and past your hang-up line), and a way round hurts no more than a quarter as much, is at most twice as long and no more than 120 rooms longer: "Yes = the short way through them / No = the safe way round". No answer, or nobody to ask, takes the safe way round. Room damage still weighs which way is planned, as before.
- A rest you type yourself gets your pre-rest / regen gear swap too, then sits back down.
- **A quest step you just did opens the way straight away, wherever you're standing.** Another character asked the Grey Lord 'box' (NeutralQuest 4 → 5), then a Go to to Chancellor Annora said "No walkable route … next step: talk to The Grey Lord about 'box'". MudPilot did read `abil` again and the game said 5, but the answer was only taken in from a room with no monsters and no items, and Town Square has its two signs, so it was never saved. The Go to also tried again 3 s after asking, before the answer counted. Now the answer counts wherever you are, and the Go to waits for it (10 s at most).
- Goto → Add a room… adds any room by number (e.g. 2 873 for a gear stash), not just the one you're in. Right-click any room in the list → Add to my list as…
- **Mac: Update fetches the Mac build.** Anything that wasn't Linux was treated as Windows, so a Mac would have downloaded the Windows zip. It now takes MudPilot-x.y.z-mac-arm64.zip (Apple Silicon) or -mac-x64.zip (Intel).

## 0.8.224.1

- **The heal mana lines moved** to Settings → Health → Mana, under Rest below / Rest until MA %: "Heal in a fight above MA %" and "Heal out of a fight above MA %". Each shows what the % is in mana (0 = off, heal at any mana).

## 0.8.224

Found by re-walking 0.8.223 against 0.8.222 and by going through a week of the six characters' real logs.

New setting
- **Heal only above a mana %** (Spells tab): one line for in a fight, one for out of a fight (resting, walking). In a fight you might heal down to 15%; out of one, keep 60% for moving on and blessing. Below the line no heal goes out (yours or the party's) unless someone is under 30% HP. 0 = any mana, as before.

Rooms that hurt in a row (the author's answers)
- **A question, not a wall.** A run of rooms that hurts past your limit asks "this way does up to N damage (your limit is M) — go anyway?". Yes walks it, and the same Go to isn't asked again for 3 hours. No, no answer, or nobody to ask (an errand, a member's @goto) refuses it, as before.
- **The limit is your hang-up line, not your whole max HP.** With 500 HP and a 30% hang-up, a run may do up to 350.
- **A cheap item that stops them is offered.** If a shop sells something that stops every room in the run (swamp boots in the bog, a fur cape on the icy path), you're asked whether to fetch one first. Yes buys it on the way and walks.
- **The right reason.** When rooms that hurt are what's in the way, it no longer says "only through Negative Power Plane", reads your quest flags again, or says "MME has no way into that area". A look-alike room cut off that way is named.
- **Faster refusals.** The same refusal again in one Go to comes back at once, and no search is made that can't succeed (Misty Bog from town: 9 s to 4 s).

Routing (0.8.223 regressions)
- **Raft errands are back.** 0.8.223's "rooms that hurt in a row" check refused every Silver River Go to that 0.8.222 got a log raft for. A boat a shop sells (log raft, river punt, skiff, canoe, waterskin) now counts when the walk would fetch it first. The Lava Tube, the bogs and magma still need a yes (below).
- **A dry way is found before "no route".** A thief was refused 14/1923 to 14/9045 with a 254-room dry way there. Go to now makes one last search round every room that hurts before giving up.
- **Starting inside a key door without its key** (the Fiery Lair): Go to fetches the key. It used to plan out and stop at "the door east is locked".
- **An errand leg's party check asks the quest flags too.** The pyramid walk no longer leaves a follower at a flag gate.
- **The bank-trip check is quicker.** When no toll over your cash leads towards the target, it skips its search.

Fighting
- **The stall watchdog knows the game's spell lines.** These include "Your flaming magma blast strikes…", "…blasts your foes for N damage", "You move your hands…", "You glow…", "You summon…" and "You raise your palm…". In the logs, 9 in 10 of its "No attack of ours… attacking again" re-sends came while our spell was landing every round, and each one cost a round.
- **The area spell isn't sent again before *Combat Engaged*.** That happened 1,513 times in a week, and each one toggled combat off.
- **Leaving a No-attack room, no spell at that room's monsters.** While the move is on its way, the step you're leaving counts. There were 1,925 chai casts on the way out of the Zombie pen's run-through rooms.
- **After a kill, MudPilot waits for the room to show again before resting** (2.5 s at most). It no longer swaps on the regen gear and rests with the zombie's parts still there.
- **'no effect' is blamed on the right bless.** When two go out at once, the one that isn't your spell gets the blame (a druid's flux, not his ntap). A bless's "no effect" just after a step no longer reads as "wrong room".

Party
- **A follower still flat on its back doesn't tell the leader "@ok — ready to go".** The leader walked off on it, and the party broke (83 times).
- **"X dropped — waiting here" isn't called off straight away.** The room display from before the disconnect no longer counts as them being back.
- **"You are engulfed!"** reads as being held, not as a wall that stops the walk.
- Joining someone sends 'disband party', not the gang command 'disband'.

The author's answers: fighting and party
- **Attack last no longer throws away your opening cast** (PVEREV: 5,781 combat toggles a week). The re-attack went out before your first cast had landed, so *Combat Off* / *Engaged* cancelled it (1,867 of 2,093 in one trace). It now waits until the cast has had time to land (1.5 s).
- **A low-HP hang-up in a party comes back in after a minute** to see whether the party cleared the room. Monsters still there means it hangs up again at once. It tries twice at most, then stays offline. After a PvP hang-up it never comes back in by itself, whatever Relog / Stay offline say.
- **Heals much smaller than the damage coming in are skipped in heavy fights.** 'mihe' healed 5-14 a round while three nightshades did 100-420, and each cast is a round with no attack. A self-heal whose last casts averaged under a quarter of a round's damage (when rounds take 10%+ of your max HP) gives way to attacking.
- **Held or engulfed with Combat off, it fights back.**
- **Being hit with Combat off, it doesn't sit down.** Walking, it walks on; standing, it stays up.
- **A disband you meant: no automatic regrouping for 5 minutes,** no invites and no joins (it was 60 s, invites only). Someone who takes an invite from before the disband is disbanded again. Invites and joins you type still go.
- "The 'par' timer event fired" and "X not allowed @comeback" are logged once, then every 30 / 10 minutes (12,432 lines in one log).

The author's answers: resting and walking
- **A short rest while waiting on the party doesn't swap gear.**
- **A self-mend mid-rest no longer swaps the regen ring off and back on** (11 swaps in one 60 s rest).
- **A room that keeps breaking rests up** (three times in 2 minutes) means resting a few rooms on, as in a lair.
- **A MegaMUD loop that isn't matched to MME's map stops at once when you're off it,** saying why, instead of pressing Enter for 60 s.
- **Wrong learned ways stay forgotten across sessions** (forgotten_exits.json next to learned_exits.json). 10/179 NE was re-learned and failed every start.
- **A pyramid timed door that won't open is gone round at most every 10 s** (it re-planned every tick, ~12 log lines a second).
- **"Too strong for you" for a key's dropper uses what you really do a round,** not 60 for anyone without an attack spell (the fire knight read the same for an L30 thief and an L60 warrior).

Smaller fixes
- The low-HP hang-up re-arms 3% over the line, so your own ring swap no longer hangs you up.
- A text exit with several wordings ('ask Lord code', 'ask Lord codeword'…): when one fails, all of them are gone round.
- "Reset session stats" mid-lap no longer saves a 0-exp lap into the loop stats.

## 0.8.223

The author's answers to the 2026-11-21 bug hunt's "for the author" list (everything but the start-room rule for rooms that hurt):

Routing
- **Go to counts rooms that hurt.** A bog, magma or a river without a raft now costs a route according to how much of your HP it would take. An L30 thief (390 HP) was walked 181 steps through 20+ Quagmire rooms (1,840 damage) when a 219-step dry way existed. Now it takes the dry way. A strong character still takes the short way through rooms that only scratch it.
- **A run of rooms that hurt for your whole max HP, with nowhere to rest between, isn't walked.** Go to finds a way round. If there isn't one, it stops and says so ("30 rooms that hurt in a row (7/996 to 15/1137) can do up to 1800 damage — your whole max HP (533) or more"). A paladin hung up in the middle of the Lava Tube this way.
- **The "no way back out" check counts only keys you can really get.** A key counts if you hold it, if the walk in fetches it, or if it can be had where you'd be. A thief who picked the jail cell's 101 door in couldn't pick the 151 door out (the jail key drops outside), and is now told before going in.
- **The inside of a key door is the same door.** MME types the inside of the Fiery Lair's, Molten River's and Mage Tower's key doors as plain locked doors ('[71 picklocks/strength]'). With the key, Go to walks in and back out through them, and uses the key on the way out.
- **The way back out needs a rope? It's bought first.** Dark-Elf City by the Large Hole, the Webbed Cave. It isn't refused, and you aren't sent in without one.
- **A key door your picklocks or strength open is used when it saves 30+ rooms.** Through Silvermere's sewer door 1/1098 W it's 10 rooms, not 106 round.
- **Planning is quicker.** On Go tos that find no route, 0.8.222 was 25-40% slower than 0.8.221. It's now within about a fifth of it, counting the new room-damage costs. The bank-trip check does one quick search first, the max-HP and room-damage answers are worked out once per search, and a way blocked only by rooms that hurt skips the look-alike-room and alignment searches.

Party
- **Errands ask the party too.** When a Go to first sends you on an errand (a key, a drop, your own raft), the walk there now asks the party `@have` for the rafts, waterskins, rope or idol it needs, and buys theirs first. It used to walk raftless followers down the Silver River on the leader's raft run. The golden idol is asked about before any errand.
- **A door only a follower can open: they're asked, and given time.** When a member's picklocks or strength will do and yours won't, MudPilot asks them (`@do pick south` / `@do bash south`, again every 20 s) and tries the door while they work. It waits a minute before going round or fetching the key, and up to 3 minutes when it's the only way. It used to give up within a second. A key that turns up at its door gets used.
- **Refusals say who.** "A paladin's whole max HP (90)" when it's a follower's. Class and alignment gates say who can't pass: "Druids only — the mage (Mage) can't go through".

Fighting and resting
- **Ran from the same monster twice in a few minutes? It's too strong for 30 minutes.** MudPilot goes round that room and leaves that monster alone unless it attacks. It no longer runs, rests and walks straight back. A Go to you start yourself tries again.
- **After moving away from a fight, MudPilot no longer thinks it's still fighting** (it ran over and over with nothing hitting it).
- **Guards and item droppers get the "can I win this?" check.** One that would all but kill you isn't fought (an L10 sent after Sheriff Lionheart for the jail key), and the log says why.
- **Stop no longer blocks resting on your next trip.** A level 50+ caster out of mana with a monster in the room backs off a room and rests.

Errands, doors and keys
- **The warehouse door in Slum Street (1/1104 north) opens.** MudPilot sends 'use crowbar' and tries a few times (a strength test). Without a crowbar, Go to buys one first. Behind it are 18 rooms, including the Warehouse Loft boss lair (2/26).
- **A key only an NPC has: Go to says who.** For example, "the sleazy shopkeeper (8/486) has the moldy key — MudPilot won't kill an NPC for it".
- **Errands fetch things in the order the walk needs them.** The log raft now comes before the fang farm's Silver River crossing, and the errand still runs to the end. There's no waterskin run through the Go to's own target (112 rooms for a 26-room Go to).
- **"Can't fetch <key>" names the trap when that's the real block.**

Smaller fixes
- A pyramid door that never opens is no longer "gone round" forever (a few minutes of retries for the timed doors, then it stops and names the door).
- 'dig grave' digs on in the same grave (up to 40 tries), and notices a broken shovel.
- A loop started one room beside it in open country walks back onto it instead of shifting onto a look-alike row. Knocked off a loop, it rejoins where it was when that's only a little further, so a spur isn't skipped.
- Go to checks 'pro' before "Arrived" in a dark room that looks like others.
- Loop key steps written `use chiseled key(1264) SW` work.
- A Go to that reads 'st' first waits for the answer (up to 10 s).
- @status shows a toll you can't cover, not an old door reason.
- The low-picklocks "only through Black Wasteland" for Dark-Elf City wasn't a bug: every other way needs a door that character can't open. It now names the real block.

## 0.8.222

(includes the 0.8.221.1-0.8.221.3 hotfixes: the item-spell crash fix; a parked character no longer walks off to a leader it stopped following hours ago (another character walked 481 steps to the zombie pen); commands use the monster's / item's full name — 'smash large stitched zombie', 'use large iron key')

**MudPilot is open source now**, under the GNU General Public License v3.0 (`LICENSE`, in the zip too), with the blessing of Phrixas and syntax53. The source is at github.com/MudPilot/MudPilot. pMUD is credited next to MME in the README, the About box and the help book's Credits.

The author's picks from the 2026-11-20 bug hunt's "for the author" list:
- **Go to won't walk into a dead end.** Before it sets off, it checks that there's a way back out of where it's going that this character can use. A door nobody in the party can pick or bash counts as a wall when nobody's there to ask about trying it, and a '1000' door always does. If there's no way out it doesn't go, and says which doors are in the way (Stone Barracks 14/6217 and 14/6229, Manor Stables, Ruined Manor). It only refuses when doors (or a trap bigger than your max HP) are what shut you in: a spell-trap way out, random drops, sea rooms or a room MME shows no way out of (Ozrinom's Grand Chamber, the Tomb of the Pharaoh) walk as before, and so does a Go to inside a pocket you're already in. When the plain way has a '1000' door and a key or your picklocks open another, it takes that one (the Dark-Elf Castle by the moat) — re-plans on the way included.
- **A '1000' door as the only way stops before setting off.** It was tried over and over (a level-30 warrior at 15/731 NE on the way to the Throne Room). The pyramid's timed doors and Morukai's lair door, which do open, are left as they were.
- **A trap or room that can do your whole max HP (the weakest member's, leading) is never planned.** Go to goes another way, or says which trap or room is in the way (an L12 with 156 HP walked onto 8/1835's 200-damage trap from full and hung up at 1 HP).
- **No resting to full before rooms that hurt when full HP wouldn't see you through them either.** It used to rest about 2 minutes first anyway. When full HP would see you through, it still rests first (60 of 130 HP before a 100-damage trap), and a run of traps with safe rooms between them counts one trap at a time (the Ebon Blade corridor's 33 traps read as one 9,975-damage stretch, so it never rested).
- **'st' before a Go to that depends on a locked door.** When a door on the way, or on the way back out, comes down to picklocks / strength and those aren't read yet, it reads 'st' first. That takes a few seconds, instead of walking 135 rooms to find it can't open the door.
- **A toll or fare your cash won't cover: the bank first.** With the money in the bank, any toll or fare was a wall (even 5 copper). Now Go to plans the way with the toll or fare, goes to the nearest bank for what's missing, then on, the way bank runs for items work. An empty account still ends in "no route" with the reason. (Your Settings switch for toll bank runs still decides.)
- **A way in that needs a particular monster there says so.** It used to go to a look-alike room and say "Arrived". Now it says "needs <monster> there" and doesn't try the exit (14/1290 'go courtyard' into the Castle Courtyard).
- **A scattered member: the walk waits for their @where answer**, for 30 seconds at most, instead of walking on further away from them.
- **A member who sent @stop but never logged off** no longer holds everyone's @rego for 15 minutes before it's quietly dropped. Still in the party and following about 2 minutes after the @stop, they count as back, and the @rego goes ahead (logged). An @rego held the full 15 minutes is dropped with a log line.

From the 2026-11-21 simulated walks (12 agents on the practice server: maps 1-4, 9-18, the rest of map 14, 227 more loops, party routing with `e2e_realm_walk.py --party`, and a 0.8.221 / 0.8.222 comparison; `bug_hunt\HUNT_1121.md`):
- **Route planning is fast again.** The max-HP check made every plan with keys / items 4-7 times slower (one Go to took 40-100 s, long enough for "paused — reconnecting"). The spell-damage lookup now keys on just the items that matter to that spell.
- **Standing in rooms that hurt that much, Go to still walks you out** (an L8 in the White Forest got "No walkable route"). The max-HP check goes by what you really carry, not every item the key planner assumes (it read the magma as harmless thanks to a phoenix feather you didn't have), and by your real max HP from 'st', not the best prompt seen after a hurt login.
- **"No way in on MME's map" isn't said for a room behind a door you said no to, a trap bigger than your HP, or a quest arch** — those end in the normal "no route" with the real reason, instead of a walk to a look-alike room that "Arrived".
- **Loops:** a step that goes through a wall gives up after 3 tries (it asked 'pro' forever at 8/654); a loop run inside the Negative Power Plane, Black Wasteland or the Webbed Mine can find its way back onto its path; bumping a door the room didn't show as closed goes back to that step instead of skipping the room behind it (44 dead-end rooms in 11 loops); a loop's last move that didn't land is tried again, not counted as a lap each time; MegaMUD's `sea n` is a search (it was sent raw, and one miss stopped the loop); a text command two exits share ('go alley' at 2/2519) no longer loses the bot's place in the dark.
- **`@loop last` and @rego's fallback walk to the loop first** when you're not on it, as `@loop <name>` and the Paths tab do.
- **The lever tour no longer loops forever** behind a door nobody in the party can open (3,958 rooms in 15 minutes at the Temple Control Room); at most 8 times per leg.
- **Fetching an item never plans its way through exits that need that same item** (rope runs down Storm Mountain's rope exits; the red rock key behind its own key door; the chiseled key's own door at 16/1994).
- **'st' comes after the '1000'-door check** (no stats open those) and isn't sent when stats couldn't change the answer.
- **Quest flags on room commands get an 'abil N'** before giving up (the Tal'kiran passage, flag 211).
- **"The only way is through <area>" names the area the way really needs** (Webbed Hollow: the Webbed Mine, not Black Wasteland), and a Yes walks through that one only.
- **Leading a party, class / race room commands check every member** (a Bard led a Warrior up 'ask barmaid adventure').
- **A path's own `use <key> <dir>` is sent twice at most** when the door doesn't unlock ("You don't have …", a key that crumbled on an earlier lap); then the normal locked-door handling takes over. It was sent every 2.5 s forever.
- **Running away doesn't go straight back into the room you just ran out of**, nor, a few runs on, into the room the first run left (12 runs between two rooms, then a hang-up). Running from a fight at the Go to's destination isn't taken as the destination throwing you out.
- **A Go to a room nothing on the map leads into decides quickly** (it searched the whole realm twice: 40-150 s).
- **The warehouse door (1/1104 N) stop says how the game opens it** ('use crowbar' in that room — MudPilot doesn't do that yet; open it by hand, then Go to again). A rope or harness you don't carry isn't counted as the way back out of a pocket (the Stone Tunnel / Webbed Cave 1/1542, Storm Mountain 16/836).
- A step that was on its way when you pressed Stop no longer "places" you in a look-alike room on the next walk.
- **"Your path is blocked." isn't read as a locked door** any more: it bashed the last door's direction (from another room, even another loop) for ever. The step's retry limit only waits for a door in that step's own direction.
- **A walk waits for 'pro''s answer before its next move.** The answer cleared the move queue, so a move sent in between was lost — in the dark the bot thought it hadn't moved, walled a real exit and stopped (Storm Mountain, 16/1020).
- A stray control byte in a MegaMUD path step (`N` plus 0x05) is dropped instead of sent.
- **Max HP not read yet and a trap or room on the way could be all of it: 'st' first**, so the max-HP check works from the first Go to (an L8 walked into the White Forest's magma while it waited for some other 'st').
- **The bank run for a toll or fare makes the same checks first** (it withdrew 2,000,000 for the Blackwater fare, then the Go to was refused anyway), and an "only through <area>" left from planning the bank trip isn't given for another Go to.
- **The pyramid arches' "does it throw you" answer follows your quest flags** (an old answer, from before 'abil' was read, planned through the level-4 arches at DaoLord 8).
- A Go to whose last step lands somewhere else says so ("the step into 2/2530 took you to 2/2540") instead of "2/2530 sends you back out"; @status doesn't answer with an old plan's reason while walking.
- **Leading a party, the max-HP check counts only what every member carries** (a 50-HP follower was walked through 23 rooms of magma on the leader's phoenix feather), and a room command that needs an item ('climb hole' with a rope) needs one for each member, not just you (a follower was left in the 7/1524 pit).
- **Leading a party, a 'Level 0 to 5'-style gate has to let your highest member through too** (an L55 leader with an L3 follower walked to the Silver River's 'Level 0 to 3' gate), and a key only the party could have is asked about first, not after an 840-room errand for the other items.
- **A random drop into look-alike rooms (the Padded Cells) is checked with 'pro'** before "Arrived" — it said Arrived in whichever cell it landed in.
- **A door your picklocks cover that's the only way keeps being picked**, as an only-way door keeps being bashed (an L60 thief was left inside the Stone Barracks after 3 missed picks).
- **In the dark, a "no exit" isn't taken as a wall until 'pro' has said where you are** (a real exit was walled off for 2 hours and the way round, walked from the wrong room, walled more). The 'st' check before a Go to also looks at traps on the way back out (an L30 warrior was stranded in the Large Cave behind 600-damage traps).
- "No route" names a trap or room that can do your whole max HP first (8/1835's 200-damage trap was cut off behind three key doors), and a refused dead end names a room command that needs an item you don't carry (Pit Bottom 7/1524's 'climb hole' and its rope).
- Tests: `test_hunt1121_walks.py`; `e2e_realm_walk.py --party` now runs a pretend party on the practice server.

## 0.8.221

From a simulated bug hunt on the practice server (live loop walks, the first live walk of map 14, maps 5-8, party play, and Go to with combat, dark rooms, quest flags, a banked character and the Stock board):
- **Loops keep their place where MegaMUD's path has a step MME's map hasn't.** The way learned from the path was saved as an exit the game lists, so the room stopped matching itself and the loop lost its place (Sandy Beach SE at 13/530, Frozen Cavern, Ancient Stronghold, Abandoned Inn). Learned ways now count as exits the game may not show; ones already saved are read the same way.
- **'Resting to full first' doesn't stand there when resting isn't allowed.** Before a stretch of rooms that hurt or a dangerous lair, it held the step to rest, while the 2 minutes after a Stop, a message rule's 'keep going' or the pyramid timer said no resting, so it stood still until that ran out (Black Dragons loop, 6/415).
- **A held @rego goes ahead with 'Party comeback' off.** It waited for the members away for a restart to rejoin, but with that switch off nothing ever let it go.
- **@flags from a character that has never read its quest flags** says "not read yet" instead of "not set", which the leader took as a sure "doesn't have it" and refused the Go to or went the long way round.
- **Rooms past a spell trap count in "how far".** Go to already takes a spell trap when there's no other way; the distance lists (errand sources, spell scrolls, training) didn't, so the Darkened Tunnels Throne Room and ~250 more rooms read as unreachable.
- **A Rooms.md entry stays on its number when the monster it names lives there.** 'Thief Spirit (11)-1 2275' and 'Warrior Spirit (11)-1 2231' were moved one digit off by the 0.8.218 fix-up, to rooms with no way to the spirits' tombs.
- **A toll you can't pay is the reason, not "no way in".** Go to the 14/1792 Training Hall with too little for the 80,000 toll went to the 14/1791 Training Hall it stood in and said it had arrived. Deciding whether a room has a way in at all now goes by the map, not your cash, level, class or quest flags; the real reason (the toll) is shown.
- **Items you picked up count only until the next inventory.** They were counted as carried for good, so a key that crumbled or an item stashed or sold was never fetched again.
- **No 45-minute 'farm' for a part nothing drops.** A house key's parchment deed (sold only in a no-restock shop, which MudPilot doesn't buy from) was 'farmed' standing in the key room; it now stops with the reason.
- **A door's no-route reason** says "you said no to trying, or nobody was there to ask" (it claimed you'd said no when nobody was asked).

## 0.8.220

- **Keys whose short name matches something else you carry are used by their whole name.** At Thrag's door the druid had the large iron key and the iron keyring, so 'use iron key east' got "Please be more specific" and the bot went on to bash. Now it sends 'use large iron key east'. Before, only another key ending in the same words counted as a clash.

## 0.8.220

- **A loop always starts with Combat on.** You can still run to the loop with combat off; when the loop starts, Combat comes back on even if 'When a loop starts or a Go to arrives, turn … back on' (Settings → Other) is unticked. When you lead a party, MudPilot also says '@auto-combat on' so followers you switched off with '.@auto-combat off' fight too.

## 0.8.219

- **'.@auto-combat off' / '@auto-combat on' typed yourself switches your own character too.** It was said to the party and their MudPilots acted on it, but your own never did (what you say comes back as 'You say', not a remote command). Same for the other @auto- switches, @auto-all and @attack-last.

## 0.8.218

- **Quest gates have to let the whole party through.** Before leading the party by a quest-flag gate, MudPilot asks everyone `@flags`; a member who has never had the flag answers `{ability 127 = not set …}`, and that form wasn't read, so after 12 s the party went anyway. Now both forms are read, the answers count for routing (30 min), and when someone's flag differs the Go to is worked out again by a way everyone gets through. Another character (NeutralQuest 13) took the druid, the mage and a paladin (none) to Jorah to 'ask Jorah transport' on the way to the Pier.
- **Goto goes to the right room for Rooms.md entries with a wrong, squeezed or missing number.** 'Choira Pyromancer-15 1168' is the Temple of Fire inside the Crimson Fortress (behind the ancient obsidian key), so Goto detoured for the key; the hash is 15/1165, the Lava Pool where Choira stands. 'Stone Giant Chieftain-1601095' (no space) went to 2/10 Top of Mountain Stair near Annora, which shares the hash with 16/1095, the Chieftain's Tent (the druid, 2026-11-20). An audit of the shared Rooms.md (the author, 2026-11-21) found ~45 more: map typos ('Outside Master Assassin-8 1262' is 7/1262), one digit off ('Crystal Lake, Southern Dock-17 569' is 17/1569), names that nearly match the hash room, two spaces or a dash in the number, and unnumbered entries sent to the wrong area ('Blue Tower, Weapons (sharp)' went to a forest trail). When the hash and the room's name don't back the number: a hash room the named monster lives in, then a map or one-digit typo, then the hash room whose name fits best. Ties go to the map the entry's area mostly uses, then the room nearest the number, and an entry never moves onto a room another entry names by number.

## 0.8.217

- **No-attack rooms are for running through, not for being pinned.** Knocked down, held or stunned, it fights back at once (hit yet or not); being hit with the path's move 2 s gone and still here, or 4 s in the room, the same. A PVE leader was knocked down in the zombie pen's no-attack room and went 920 → 88 HP in 33 s without a swing or a spell, then died a room later. (Run-through rooms work the same way.)
- **Don't-rest rooms rest as long as the room's refill allows.** From the lair clock's refill time (or the soonest it's been seen stocked), counted from when the room was cleared, less 12 s: a 90 s room rests ~75 s and moves on; an 8 s room, or one not learned yet, still moves straight on.

## 0.8.216

- **The combat calculator counts bash and smash.** Melee shows normal, bash and smash a round for the weapon, with the best marked, from MME's attack formula (stock rules): bash is double energy a swing, x1.1 then x3, no crits, -15 accuracy; smash is one swing a round, x1.2 then x5, no crits, -25 accuracy. A monster's DR comes off before the multiplier. Best spots uses the attack your attack command sends (bash / smash / sm).

## 0.8.215

- **Go to's own lever tours never go through their gate either**, and the Darkened Tunnels' 15/477 N is a timed gate (run from the first lever, no fighting). A paladin stopped at 15/335: "the N exit of 15/477 is opened from 15/604, and there's no way there from here". Walked on the practice server: both levers, then the Throne Room.

## 0.8.214

- **Timed gates are redone as often as it takes.** A lever gate that shut before we got there is gone back round up to 8 times (Go to: was 2; loops: was 3), with no human needed — the Darkened Tunnels gates often need a second or third go.

## 0.8.213

- **One-way '1000' gates are a last resort.** A '1000 picklocks/strength' door nothing we know opens now costs the router 2000 steps (was 60), and when the only other way is through spell traps, Go to takes the spell traps (disarming them) instead. The Darkened Tunnels Throne Room (15/416): A paladin sat at 15/401 NE and 15/546 NW, which never open from that side; now it walks to the levers at 15/604 and 15/730 and rushes back to 15/477 N, like the FMASDRKT path.
- **Lever tours never go through their own gate** to reach a lever (15/477 N's tour came out empty).
- **A '1000' door is tried 6 times (~12 s), not 40,** before going round it when there's a way round.
- **Loop / Goto picker: type a letter to jump.** Click in the list and press R to jump to the first folder starting with R, R again for the next one, or type 'rug' quickly to narrow it down.

## 0.8.212

- **The leader stays the leader when a party breaks.** A follower that isn't running a loop of its own no longer auto-invites (Game Data *invite if seen*, comeback, regroup) the member it followed in the last half hour: it joins them. And a leader walking its loop that has just invited a member back no longer leaves to join that member on their `@join`. (The PvP party broke at 23:39, the mage invited the druid, the druid joined the mage, and both stood there until morning.)

## 0.8.211

- **Run through rooms** (loop editor): tick *Run through (time the round)* on a room. The walker waits next door until a combat round has just gone off, then crosses the room (and any run-through rooms right after it) before the next round lands: no fighting, no resting in it. It needs the round clock (any fight in the last half hour); without it, it just walks straight through.

## 0.8.210

- **Edit loop on the map:** Paths → Edit loop now opens the loop on a map, MME style. Walk round it with the arrow keys / number pad or Prev / Next room, or click a room, then tick **No attack here**, **Don't rest here** or **Stash room here**. The loop's rooms are blue and their marks show as NA / DR / $; the list beside it is the same rooms in loop order. No attack means no fighting there even when hit, so mobs pile up behind you for an area spell in the next room.

## 0.8.209

- **Party items:** "asked the party twice … someone still has none" only counts rounds that came back short. A round where everyone said yes, or one you stopped before the answers came in, no longer counts, so a Go to after a Stop asks again instead of refusing.

## 0.8.208

- **Monster attitude: Enemy / Neutral / Friend** (Game Data → Monsters: right-click, or the Attitude buttons, as on MegaMUD; new Attitude column). Enemy attacks a monster MME calls non-hostile, like the amazon shamans for nature tap. Neutral and Friend leave it alone unless it attacks. Remotely: `@enemy amazon shaman`, `@neutral …`, `@friend …`, `@enemy off <name>` for default (needs the settings permission).
- **Help → My quests.** Opens the Quest guide (also under Window), which now has a **Next step** column, so every quest's next step shows at once. For example, GoodQuest 16: "talk to Chancellor Annora about 'success' — Large Office". The dark phoenix is the step after (17 → 18). Click a quest for every step, and click a room to walk there.
- **Route preview** (Goto → pick a room → **Preview route…**). Lists the places the Go to passes, with a run of rooms of one name shown once and tolls, keys, items, doors and teleports noted. Pick a place you'd rather not go through and **Avoid** it (or double-click). It finds another way, and you can keep striking places off: Seher, then the Negative Power Plane, then round by Arlysia and the lake. **Go this way** walks it. The struck-off rooms count for that Go to only, including its re-plans on the way.
- **Party heals every round again between fights.** Each heal on a member waits for a fresh `par`, which should go out 2 s after the heal. While walking out of combat, the 60 s "don't slow the moves" backstop held it back: The druid healed the mage once every 15 s, and 40% of heals waited over 10 s for the next `par`. For 20 s after a party heal, a member knocked down, or a member hit hard, `par` runs at the normal 5 s pace.
- **Freedom waits until the party is ready to move.** A knocked-down member was freed at once because the last `par` was from before the hit (the mage read 97%), and the healer was under the mana rest line and about to sit anyway. Freedom now also waits for a `par` taken after the @held report (10 s at most), and while you are under "Rest below MA". Most knockdowns wear off on their own while the party heals.
- **Invites after a disband work when a member asks.** `@invite` and `@do invite …` from a member always go out. Before, the druid's own blocked auto-invite filled the 8 s repeat filter, so the mage's `@invite` was dropped without a word, and `@do invite` hit the 60 s disband pause.
- **A join refused with "You must be invited first!" no longer counts as joined.** The invite that arrives a second later joins. Before, a paladin's early `join` made the invite and the `@join` look like repeats.
- **Followers stash too.** Following through one of your loops' stash rooms stashes there, once a visit as before. The mage's Stonecaps stash only applied while he led.
- **`@stash here`** sets a character's real stash room remotely, coins included. It goes to the loop it is walking (Paths tab), or to its default stash room (Loot tab) when it isn't looping. Needs the settings permission. Plain `@stash` is unchanged: a room for Auto-stash items only.
- **Spell traps get disarmed.** Exits MME marks "(Spell Trap: …)", like the Vine Bridge east of 16/1206 that drops you into the mists, now get `disarm trap <dir>` first, as plain traps do (with "Disarm traps" on, or the party's best disarmer). Before, only "(Trap" exits were disarmed.
- **The party quest-flag check no longer reads like a refusal.** It now says "a step on the way goes by quest flag (NeutralQuest) — asking the druid theirs first (a few seconds), then walking".
- **No waiting on mana a member doesn't need.** Each MudPilot tells the leader its own "Rest below MA" line. A member with it at 0, like a paladin, a melee Paladin whose mana is a bonus, isn't waited on for mana. HP waits still apply, and its own MudPilot still rests mana if it wants to.
- **No rest-gear flapping while you wait.** Waiting for the party already over your "rest until" line, MudPilot rested in its regen gear, called it rested at once, swapped back, and did it again 6 s later (a PVE leader swapped 4 items each way, over and over). It now rests in what's on when you're already rested.
- **Goto: a wrong room number in Rooms.md no longer sends you the wrong way.** MegaMUD's list has "Ship Captains Quarters-16 1617", but its checksum is 16/1517. 16/1617 is in the Undermountain Caverns, behind a raft, rope and grapple, and a golden idol for everyone. When the number in a name doesn't fit the checksum and the checksum fits a room with that exact name, the checksum wins.

## 0.8.207

- **The stash room hides once a visit.** Following a leader, standing in the stash room hid whatever you carried every few seconds — the mage searched it, picked up the 10,800 gold to use his coin bag on it, and it was hidden again behind him. Now it stashes at most once each time you come into the room, and not at all while you've typed something in the last minute. Worst case a lap goes by before the next stash.

- **Smart resting (switch, off by default — Health tab → Smarter resting).** Picks the quickest way back to 'rest until': rest, meditate + your Heal command, HP regen spell (rgen) + meditate, or a few heals then rgen + meditate. It works it out from this character's own numbers: rest / meditate HP and mana per second, learned from finished rests, and the heal's real size from "healing N damage". On the druid's logs: meditating gives ~3.8 mana/s and greater mend turns 9 mana into ~35 HP, so from 40% HP meditate + heals gets back in about half the time of resting; from 78% HP with low mana, one rgen then meditate is quickest. Each cast stands you up, so heals mid-rest go right after a regen tick. Under the safety line (50% HP by default) the heal goes straight out whatever the plan, and out of a fight a self-heal over that line only goes out when it's the quicker way back. Until it has learned enough it changes nothing.

- **Rest below MA % means what it says.** The mana throttle (Health tab → Smarter resting) also let a character walk on below the mana rest line, down to half of it, on cheap spells — the druid, set to rest at 70%, walked on at 44%. It now only switches to cheaper spells as mana nears the line (renamed "Stretch mana"); at the line it stops to rest/meditate.

- **Single-target the moment someone walks in (PvP realm).** Anyone outside the party walking in — including a party member logging back in where they hung up ("walks into the room from nowhere"), who isn't in the party yet — stops area spells at once, before the room list catches up, and if the game is repeating your area spell MudPilot breaks off straight away. The mage logged back in 8 minutes after hanging up, straight into the druid's repeating tempest.

- **Keep mana regen up… picks your class's spell.** The Health tab button made a mage's flux rule for everyone; a druid gets nature tap (ntap) and a priest serenity (nity) now.

- **A spell rule the game won't take is left alone.** Three "Your command had no effect." in a row for a bless / regen rule (the druid sending flux) and MudPilot skips it for 10 minutes and says why, instead of sending it again and again.

## 0.8.206

- **Says when Combat is off.** With the Combat button off and monsters in the room, the status line says "Combat is off — not attacking N mob(s)" (and the log says so every 10 minutes), and @status starts with "Combat OFF - not attacking" instead of just "idle". A paladin followed his party for three hours with it off and nothing showed it.

- **Edit loop: No attack / Don't rest rooms.** Paths tab → right-click a loop (or More) → Edit loop… lists each room on the loop with tick boxes. No attack walks through without starting a fight; Don't rest never stops to rest there. They're MegaMUD's own step marks, so only those step lines change in the .mp file and MegaMUD still reads it. A room the loop passes twice is one row. Find my room jumps to where you're standing.

- **"Stay offline (minutes)" goes back in.** After a hang-up with Settings → Safety → Stay offline set, MudPilot reconnected after the wait but then sat at the MajorMUD menu ("not entering by itself because you hung up last time"), so the setting did nothing. It now goes back into the realm. With it at 0 (the default) a hang-up still waits for you, as before.

## 0.8.205

- **A follower says who it's following.** Back in its leader's party after a restart, it still showed "Stopped (before the restart) — Rego carries on…" until something else changed the status, which looked like a stuck character. It now shows "Following another character" (or whoever).
- **No river detour round a boss.** Stonecaps → Rodolfo's Salvage Yard is dry over the Dale Road, but going round Shadow Lord's spawn room took the River Lorian instead, so MudPilot went off for a wooden skiff (202 rooms, down the river itself) and later swapped a dry way back for the river. Going round a boss never trades a dry way for water you'd need a raft for now (a party is planned as carrying none); when water is the only way round, it keeps the dry road and the usual stop-before-a-boss rules apply. The dry way also holds through the later route checks, and counts as worth it up to the length of the trip by way of the raft shop.
- **Your own stashed raft before a shop.** A Go to that needs a boat picks up the raft stashed at the loop instead of buying another kind (the mage's log raft sat at the Stonecaps while MudPilot went for a wooden skiff). Party members short of one still get one bought.
- **No paying a toll to regroup.** Going back for a party member (their `@comeback`, or finding them after the party breaks) whose room is past a toll now stops outside the toll and sends them `@summon` to come out. The druid walked into Rodolfo's Training Hall four times at 80,000 copper a go while the mage trained. If they haven't come out after 2 minutes, it waits there rather than paying.

## 0.8.204

- **The party stays together through an update.** A follower whose leader logged off a moment before its own restart (the PVE party: Another character leads in the game and closed first) came back thinking it led, invited everyone, and the party re-formed under it without its loop, leaving the druid behind. It now rejoins the leader it was following, a leader regrouping after a restart invites people back instead of joining them, and the rollout closes followers one at a time, the in-game leader last.
- **Fewer location checks after a knockdown.** The game's 'no effect' can arrive a moment after the knockdown wears off — that's covered too now (it was still asking `pro` now and then in Stonecaps).

## 0.8.203

- **No location check after a knockdown.** Knocked off your feet, the game answers the path's next step with 'Your command had no effect.' — MudPilot took that as being in the wrong room and asked `pro` every few minutes in Stonecaps, always finding the room it already thought. Knocked down or held, it now just waits.
- **Heal first, free after.** A party member knocked off their feet or held isn't freed while the party is still resting or healing (it was cast and then everyone sat healing for 3-4 rounds anyway). Once everyone's healed up and ready to move, anyone still down gets freedom / cure paralysis. Same for yourself. Poison, blindness and disease are still cured straight away.

## 0.8.202

Text the game sends that MudPilot misread (found by checking against another MajorMUD client):
- **Yells can't fake a telepath any more.** A yell ("From Bob (Yelling): …"), "You exclaim" and "You ask" now count
  as chat, and a quote that isn't closed yet means the next line is still their words. A yell padded so its second
  line reads "The druid telepaths: @do drop all" is no longer taken as a real telepath, and a prompt quoted in a
  yell isn't read as your HP.
- **Nobody can kill you by talking.** "You have been killed!" yelled, exclaimed or said inside quotes is never your
  death, and the spells that wear off with "The flames enveloping you die down!" or "The insects biting and stinging
  you die off." aren't deaths either.
- **Down at 0 HP or less, it waits.** No more flee every 3 s with running off, no heals spammed and no walking at 0 HP
  (it already held below 0): the game won't take commands until you're healed back up.
- **Asleep, paralyzed, too stunned, drunk, turned to stone, in limbo, retching:** the step is refused for now, not a bad
  exit. It waits 3 s and tries again, and it never counts towards giving up on the exit.
- **A room command said aloud** ('You say "go hole"', with fast talk on) is handled like "Your command had no effect.":
  it checks where it really is instead of saying it again.
- **An attack said aloud** ('You say "bash wizard"': blind, or no such target) — it stops, looks again and waits a
  little longer each time before the next try.
- **Monsters that run, stalk, stomp, float, swim… in from a direction** are now noticed as they arrive, not at the next
  look.
- **"above" / "below" exits** ("secret passage below", "closed trap door above") read as up / down, so those rooms are
  recognised. A wrapped exits line ending in "passage", "trap" or "secret" keeps its last exit.
- **"There is a closed door in that direction!"** starts the door handling even when the room view didn't show it shut.
- **"Slightly dazed you get back onto your feet."** ends the knocked-down wait.
- **"Also here: Bob(Hidden), giant rat (Charmed)"** reads as Bob and giant rat, so a hidden party member counts as here.

## 0.8.201

- **Switches to a weapon that can hit.** A monster your weapon can't hurt (it needs a more magical one: A paladin's holy
  avenger, magic 3, against the Hidden Copse copsewights, magic 4) — if you carry one that can, MudPilot wields it and
  attacks again, then puts your own weapon back once the room's clear. It swaps before the first swing when MME says
  the monster needs more magic, never flips back and forth, and skips a weapon the game won't let you wield. Settings →
  Combat, on by default.
- **The stash room only stashes while looping.** Standing in it by hand (collecting the cash to use the coin bag on
  it) no longer hides everything again, and it waits 3 minutes after you've been there before stashing on a Rego.
- **Teleport tokens on a Go to.** Settings → Other → Routing → "Go to: use a teleport token I carry…" (off until you
  tick it). When you carry a town token (token of Silvermere, Rhudaur, Khazarad…) and it saves at least 40 rooms of
  walking (you can change that), Go to uses it: MME says where each one lands, the level it needs and the cash it
  costs. Only when you're on your own (it doesn't take the party), with no monsters in the room, out of combat, and
  not in the same round as a spell. If it doesn't work (out of uses, monsters walked in, a no-token room) the trip
  just walks. Only the new Go to walker uses tokens; loops never do.
- **Cheap items for rooms that hurt.** Settings → Other → Routing → "Rooms that hurt on the way…" (off until you
  tick it) and "Hazard item: at most" (300 gold). A path through swamp poison, freezing cold, magma and the like:
  if a shop sells something MME says stops it, it's under your cap, and the damage on the way is a real chunk of
  your HP, the errand buys it first (one you already carry counts — nothing bought). Dearer ones are only mentioned
  in the log. It doesn't put it on for you — wear it for the stretch.
- **Drop cheap loot, sell only what's worth the trip.** Settings → Loot → Bank and shop trips → "Drop cheap loot"
  (off until you tick it; default line 100 gold). What a shop pays is worked out from MME's price and your Charm
  (Paradigm pays half). Loot under the line isn't picked up, and what a chest you open hands you under the line is
  dropped straight away (the pack is read before and after the open). Valuable chest loot goes on the Sell trip
  (when "Sell these…" is ticked) — never more copies than the chests gave — and cheap items on your sell list are no
  longer walked to a shop. Never dropped: items with a rule in Game Data → Items, keys, lights, chests, quest items,
  your restock items, worn gear, or anything MME has no price for.
- **Upgrade alerts for weapons and shop lists.** The gear upgrade watch (on by default, alert only) now also says when
  a weapon would hit harder per round than the one you wield (MME's attack formula with your level, agility,
  strength and encumbrance), and checks every row of a shop's 'list'. Weapons are never picked up or wielded by
  themselves. Tick "Gear upgrade" under Alerts to get it on your phone too.
- **Charged items are counted.** Wands and other N-use items count down with each 'use' nothing turned away; per-day
  items (MME "Retain After Uses") get their uses back at the daily cleanup — set its time under Settings → Loot →
  Gear upgrades (blank = 24 h after it ran out). Paradigm's "Uses remaining: N" (look at the item) and "Nothing
  happens." / "no charges" straight after a use beat the count. An item that's out isn't used automatically any more
  (one try every 30 minutes in case it refilled); anything you type still goes out. Unlimited items (the crozier)
  are never counted. What you carry shows in the log after each inventory read ("Charged items you carry: teak wand
  7/10 left, skull wand 0/3 today").
- **Step-by-step guides.** Help → Step-by-step guides (also a button in the F1 help book): short walkthroughs for
  first-run setup (board, BBS, logon steps, Connect), running a loop, party play and remote @commands, auto-get /
  auto-stash items, and phone alerts. A small panel says "Step 2 of 5" with Back / Next / Close (Esc closes), opens the
  right Settings / Game Data tab, and flashes a yellow border round the real thing to click. Nothing is locked while it
  runs — the game and the bot carry on. Also fixed: Options → Map / Paths / Bosses / Stats and "Dock conversations"
  did nothing (they looked for the tabs in the wrong place).
- **BBS art (CP437), off by default.** Settings → Other → "BBS art (CP437)": the MUD window (and the full-screen page
  view) uses a font that draws the IBM PC box lines and block characters at letter width — an IBM VGA font
  (Mx437/Px437 IBM VGA 8x16, Perfect DOS VGA 437) when one is installed, else your own font if it already lines them
  up, else Consolas / Lucida Console. What the bot reads is unchanged: the board's bytes were already decoded as CP437.
- **All characters window.** Window → All characters (or `python -m mudpilot --overview` on its own) shows one row per
  MudPilot: name, realm, level/class, HP/mana, room, what it's doing (looping, resting, fighting, walking to…,
  stopped, hung up, offline), exp/hr, how old the news is (grey = stale, red = not running) and version. It reads each
  character's control\status.json (now every 10 s, with name/level/room added) from this PC's data folders plus any
  folders you add with Folders… (e.g. `M:\MudPilot\MudPilot`, `R:\MudPilot\MudPilot`). Read-only: nothing in it can
  send to, stop or restart a character. Optional LAN status packets (UDP broadcast) are off by default both ways.
- **Aliases and key bindings in Game Data.** A new Aliases tab (next to Macros): type "bs" and it sends "bash door";
  `$1 $2…` are the words after it, `$*` all of them (with no `$`, they go on the end: "k orc" → "kill orc"), and `^M`
  or `;` splits it into several commands. Only what you type or a macro key sends expands — a party member's `@do`
  never does. Key bindings stay on the Macros tab (F-keys, number pad, Ctrl+letter, and a macro can send an alias);
  it no longer hands out keys MudPilot already uses (F1 help, Ctrl+S, Ctrl+Shift+D, Page Up/Down, Ctrl+Home/End).
- **Chat keyword alerts (off unless ticked).** Settings → Phone alerts → Chat keywords: a gossip / auction / telepath /
  gangpath / broadcast / say / yell line from another player with one of your words is highlighted in the Log, and
  sent to the phone if ntfy is set up (one a minute at most; the same word from the same player once per 10 min).
- **Game Data → Items sorts by Get, Slot and Type.** Click the Get heading and everything you auto-grab (or stash,
  or never pick up) comes to the top; click again to flip it. Blank cells always sort to the bottom, and the sort
  stays put while you type in Find. The list also shows all of the realm's items now; it used to stop at 2,000.
- **Level-50+ druids and priests fight high-MR monsters.** When no spell rated over the minimum, only a mage fell back
  to its best below-par spell; a druid or priest wasn't allowed to swing either, so it stood there "waiting for mana"
  with full mana. They now cast the spell that hurts it most, like a mage.
- **A monster your weapon can't hurt no longer freezes the fight.** With the ghost first in the room it stood there for
  good, never swinging at the orc beside it; and "Your weapon has no effect" after its own swing was never acted on.
  It now swings at the first monster the weapon can hurt, breaks off (with your break command) when it's swinging at
  the immune one, and walks on when nothing here can be hurt. *Combat Off* now ends the swing, and a fight you typed
  yourself blames the monster you typed at, not the one MudPilot last attacked.
- **Area-spell "no effect" is stored against the right monster.** "Your spell has no effect on blood skeleton" after a
  quake aimed at a kobold thief marked quake useless on kobold thieves for good. It now goes against the monster the
  line names.
- **The multi spell isn't cast at what it can't hurt.** It went out with only a mana check: swarm at blood skeletons
  every round until the mana ran out, and a spell you haven't learned (or a typo) resent every 2 s. It's now skipped
  when it can't hurt any of them, the game refused it, or it's too low for your level, and its results are learned.
- **Area spells wait while something you don't attack is here.** A guard, a neutral shopkeeper or a monster on your
  never-attack list got hit by the area spell. Area spells (the multi spell, openers and the automatic picks) are now
  held while one is in the room, as they already were for a stranger on a PvP board; single-target spells still go out.
- **Heals and cures between PvP rounds.** While an enemy player was in the room nothing but the PvP attack ran — a
  priest never healed itself or the party. Heals and cures now go out between rounds.
- **Attack last ignores a party member's heal.** "Another character casts cure poison on a paladin!" counted as starting a fight,
  and the re-attack cost a round. Only a cast at a monster in the room counts now.
- **A solo caster doesn't cast what it can't afford.** The "cast it anyway to share the party's kill" fallback also ran
  alone, sending a spell the game refused every round. It's party-only now.
- **The game's level beats the Character level setting in fights.** A stale level (say 30, imported from a MegaMUD
  profile, on a level-52 mage) switched off the too-low-spell filter and the no-melee rule and rated spells at 30.
- **The stall watchdog knows more of your own attacks** ("You slap", "You jumpkick", critical and surprise hits), so it
  doesn't re-attack mid-fight.
- **Room tracking after a summon or trap into a look-alike room.** A room shown with nothing asked for, looking just
  like the room we were in, read as "never moved". It now keeps both until the next room tells them apart. Moves
  typed just before dying are also dropped, so the respawn room isn't read as one of them.
- **No bless recast loop on stock MajorMUD.** Stock 'st' doesn't list effects, but every 'st' marked each bless as
  worn off and recast it, about every 15 s. Blesses only go by the 'st' list on a board that shows one (Paradigm).
- **A real rest goes to "rest until".** An old "resting while we wait" flag (a wait broken by a fight or a move)
  made the next real rest end at "rest below".
- **@ok after a broken rest.** A follower that sat down (and said @wait), then had the rest broken by a fight and
  ended over the rest line, never said @ok. It does now.
- **No endless rest on a max HP that dropped.** HP stuck short of the top for a minute while resting reads 'st',
  so a max that went down (regen gear swap, a bless wearing off) doesn't keep you sitting.
- **Ailments clear on death and reconnect; "You feel sick." isn't poison.** Your own cures stop after 3 tries
  with no "cured" line, instead of every 4 s for good.
- **Heals check mana.** A heal you can't afford isn't sent; with no mana for your own heal, it asks the party.
- **Party wait timeout is quiet.** After "Done waiting", the same members aren't logged every tick; once they're
  back over the line, a new wait can start.
- **Area heal waits for a fresh 'par'.** It was recast every 3 s on members it had just healed.
- **"You do not have enough mana" for a bless** counts it as down and not as a reroll; a bless costing more than
  your mana waits.
- **Kai with no KAI in the prompt reads as 0**, not the last value.
- **Party training asks a trailing member again.** A follower one room behind answered "not there" and was skipped
  for the whole trip; the leader now asks a few more times over about 10 s.
- **Hands off mid train-stats form** keeps the form going to its checked SAVE or QUIT, not frozen half-typed.
- **Someone's gossip about "now level 20"** no longer starts a spell scrolls errand.
- **Someone else's torch going out** no longer clears your lit light.
- **Spell scrolls / training trips stop** when you're made a follower mid-trip (and training when auto-train is
  switched off).
- **A failed update download** leaves no .part file, and a broken zip says "isn't a MudPilot zip".
- **Relog instead of hanging up really is 5 s.** The line's own "closed" note reset the reconnect timer, so the
  relog waited a whole reconnect delay (60 s) instead.
- **A hang-up survives a restart.** A restart or update during the stay-offline time logged straight back into the
  room it had run from. The hang-up (and "wait at the MajorMUD menu") now goes into resume.json, and the next start
  waits out the rest of the time, or stays off when the setting says to stay off until you connect.
- **A restart while the line is down carries on.** A restart during an outage or a reconnect forgot the loop and could
  come back offline. Now it comes back in and carries on with the loop, as it would after a dropped line.
- **One MudPilot per character folder, however it's opened.** Only the launcher checked this, so `python -m mudpilot`
  could open a second copy on a character that was already running, and the two kept logging each other off.
- **Back in after a drop: rest and regroup first.** The loop used to carry on 4 s after reconnecting, whatever the HP
  and whoever was back. Now it waits (resting meanwhile) until HP is over the rest line and the re-invited members
  are back in, for up to the comeback wait, then carries on.
- **Party @ commands come from the party leader.** @stash, @unstash, @makeroom, @panic, @party and @share are now
  taken only from the leader of our party, or from someone with the "party" box ticked. Any other permission no
  longer counts for them. Members can still send @wait, @ok, @waiting, @comeback, @health, the condition reports
  and party sync, and @ptrain follows its own rules.
- **Remote hardening.** Refusals ("command invalid or not allowed") go to each sender at most once every 10 s, so a
  stranger can't make us spam the server. A stranger's "{mpsync ok}" no longer saves a fake party peer into the
  profile. Digits like "²" no longer cause an error in @ptrain or @flags. A long chat line that arrives without the
  game's line-clear code still has its wrapped second half treated as chat, not as a telepath.
- **First run asks which board you play on**: Paradigm, Stock, or your own MME file. Before, a new install routed on
  Paradigm's map without asking. Installs that already have settings are left as they are.
- **Lair camping (Paths → Camp lairs).** A new mode, off unless you start it: mark a handful of lairs (Add this room,
  type a map/room, or Game Data → Rooms → Add to Camp lairs) and click **Start camping**. MudPilot waits in the room
  next to a lair and steps in as it comes back — never early — fights, loots and leaves (an empty lair after 3 s, a
  fight that won't end after 30 s once it's safe to walk), then picks the next: the closest lair that will be back by
  the time it walks in, else the one back soonest (or tick **Least-late pick**). Respawn times come from MME's room
  Delay — Stock: Delay×60+30 s from the last kill; Paradigm: (Delay−1)×60+30 s from your entry — until MudPilot has
  timed a lair itself. A lair behind a door the character can't open is dropped; one that won't let us in is tried
  again after 2 s, 4, 8 … 60. Bank, stash, sell and train trips go between lairs and come back to camping; a dropped
  line carries on with the clocks kept. Stop ends it; it never starts on a follower (the party follows the leader).
  From a party member: `@camp start`, `@camp stop`, `@camp list` (the "move" permission). The old loop lair pacing
  stays switched off.
- **Hang-up item pickup (Settings → PvP).** Some Stock boards drop items when you hang up in a fight. Tick "This board
  drops items…" and set how many it drops: back in the game the walk waits while MudPilot reads `i`, works out what's
  missing, checks it came back in the same room and can see it (not dark or blind, no monster), and gets each item
  back — never more than the floor shows or the board drops — then puts worn gear back on. Once per login. A hang-up
  that killed you (one life fewer) is left to death recovery. Off and 0 by default; Paradigm never drops items (only
  HP).
- **Doors nobody in the party can open are asked about.** A route through a locked door no one can pick or bash (and
  no key to fetch) went ahead silently. ('1000 picklocks' doors aren't counted: those open another way — a lever, a
  quest step — like Morukai's lair door.) Now: "<door> — nobody in the
  party can open it. Try anyway?", No by default (no answer or nobody at the keys = No). No plans round it, or says
  there's no route and names the door; Yes walks it as before. "How far is…" and errands no longer count rooms behind
  such doors. A member who can bash or pick it still does it.
- **"Drop smaller coins" no longer throws away a pile of gold.** It dropped every cheaper coin you carried — 300 gold
  crowns for 1 platinum piece. It now drops only as many as the pile needs, cheapest first, never a stash coin, and
  re-reads the encumbrance after.
- **Party gates check everyone.** Alignment and race gates only looked at the leader, so a Seedy or half-ogre follower
  was refused and left behind. They now use each member's alignment and race from Game Data → Players.
- **Tolls add up.** The cash check used the biggest toll on the path, not the total: 450 copper "passed" two 300 gates
  and the walk stopped at the second. A small toll before your cash is known is no longer a wall either.
- **Stash rooms are safe from loot and auto-search.** Only this loop's stash room was protected; another loop's and
  the party stash got searched and looted (and re-stashed, over and over).
- **Loot weighs everything it asks for in one look**, so the second heavy item goes to a stronger member instead of
  being refused; copper looted counts what you actually picked up; death forgets your coins and encumbrance.
- **Going round a blocked exit on a loop rejoins at the next visit** to that room, not the first (it re-walked half
  the lap).
- **Regen gear can't get stuck on.** A restart or death mid-rest left the regen set on for good (and Redress
  remembered it as your gear). The "put the fighting gear back" commands are saved and sent at the next login, nothing
  is remembered while resting in the regen set, a partial redress no longer shrinks the remembered set, and two worn
  rings with the same name are handled as two (regen swap and redress).
- **Shop trips that fail stop repeating.** A buy, sell or deposit that changed nothing (no cash, out of stock, refused)
  waits 30 minutes instead of going every lap; buying isn't tried without the cash for one; worn gear isn't counted as
  something to sell. An errand shop that's out of stock is left alone for 30 minutes instead of a bank run.
- **@makeroom drops only what's needed** and, in a shop, never the coins the item's price needs.
- **Paradigm's map fixes stay on Paradigm.** The pyramid doors, segments, sphinx answer, pinned path, timed gates and
  the 3/1 levitation exit were applied to Stock too (same room numbers). They now apply only on Paradigm (its board
  or its MME data).
- **"How far" agrees with the planner.** Rooms reached by a random drop (the Warped Asylum), item teleports and a sea
  room as the end of a trip were counted unreachable; and "no route" into Crystal Lake now says it's open water.
- **A fetch inside a fetch keeps the first errand.** The walk to the bracelet needed the bloodstone orb (or a key door
  on the way): the new errand replaced the first, so it got the orb, walked to the bracelet room and stood there. The
  new item now goes in front and the errand carries on to the real target.
- **A bank run for an item goes back to the Go to, not the bank.** After the withdraw it walked back to the bank
  itself and forgot where it was going.
- **Room commands aren't spells.** 'jump north', 'dive moat' and 'light torch' matched some MME spell's short name and
  were counted as casts — a failed rooftop jump then waited out the 10 s step timeout every time. Only your own spells
  count now, and never a room or path command.
- **Room-command exits that need an item are checked.** 'dig grave' needs a shovel: Go to walked to the graveyard and
  sent it 8 times. The shovel is now fetched (or you're told), and tolls, traps and quest flags on room commands count too.
- **Comeback: a member's @stop ends the fetch, and two drops at once are both fetched.** After the druid's @stop the
  loop restarted by itself 30 s later; a second member who dropped mid-fetch was forgotten.
- **Room names padded with spaces in MME match.** The Mausoleum Labyrinth rooms (17/2245-2256) never matched, so the
  tracker picked a look-alike and the Go to to Ozrinom stopped.
- **A caster with Combat off swings at a guard.** No spell could go out, but the no-melee rule still held, so it stood
  at the deranged priest for 5 minutes.
- **Spell-trap pockets aren't one-way any more.** With "walk through spell-trap exits" off, the Darkened Tunnels' side
  pockets (trap only on the way out) let you in with no way back. With no other way, a trap exit is now used.
- **MegaMUD paths with 'FFFFFFFF' steps resolve** (Lower Bristlewood loop, Dark-elf Royal Guards), and a path's guess
  onto another map ('raise idol' at 3/817 → the swamp) is no longer saved as a learned exit.
- **A target inside an avoided area can be walked to.** Go to a Negative Power Plane room said "only through Black
  Wasteland" or went 651 rooms round; the target's own area is no longer avoided for that walk (the rest still is).
- **A follower doesn't run its own boss hunt.** With the leader's @hunt on, a follower set off for a boss by itself.
- **Stop (and your own Go to) cancel a shop/bank trip.** A trip left running finished on its own and its walk back
  hijacked your next Go to.
- **Small walk fixes:** the 1/1104 warehouse door is priced like the other 1000-picklock doors; one invite while on
  your loop no longer sends both 'invite' and 'join'; "put the  in at …" reads "get it at …"; a target whose room spell
  throws you back out stops after the second throw instead of 18-room laps.

## 0.8.200

- **Switching weapons lets it melee again.** A paladin's holy avenger had no effect on the copsewights (magic 4), so
  MudPilot stopped swinging at them. He switched to the ice crystal falchion, which can hurt them, and a paladin still
  wouldn't attack. "Your weapon has no effect" is now remembered for the weapon in hand only, and the game's "You are
  now holding …" clears it straight away.
- **Update check.** When MudPilot opens it asks GitHub whether there's a newer version (nothing about you is sent;
  Settings → General turns it off; Help → Check for updates asks now). If there is, a bar shows: **What's new** (the
  release notes), **Update** (downloads it next to the install; a restart installs it and logs back in), or **Skip
  this version**. A copy run from source is pointed at the download page instead.
- **Stat & mana-regen breakpoints** (Window menu). The game rounds every derived value down, so a stat only changes
  something at certain values. Pick a stat: each thing it feeds (dodge, crit, stealth, picklocks, carry weight, HP
  and mana a tick…), its value now, and the next stat values where it goes up. The Mana regen tab lists the spell
  rolls (ManaRgn +N) where your mana tick actually goes up, for your level, stats and gear: a flux / ntap / nity
  reroll target on one of those is worth it, anything in between buys nothing. Formulas for Stock and Paradigm.
- **Help topics (F1).** A searchable help book inside MudPilot: getting started, paths and Go to, combat, blesses,
  resting, loot and stashing, party play, every remote @command (built from the live list), boss hunting, PvP safety,
  phone alerts, calculators, updates, reporting a problem and keys.
- **Spell scrolls after a level-up** (Settings → Spells: "After a level-up, buy and read scrolls for spells I can
  now learn", off by default; **Look for scrolls now** runs it once). MudPilot works out which spells your class can
  learn at your level and you don't know yet, finds the shops that stock their scrolls, and buys and reads them —
  lowest level first, as far as the cash you carry goes, nearest shop first (one on your loop wins). It skips
  anything the shop marks "(You can't use)" or "(Too powerful)", reads scrolls you already carry instead of buying
  more, and goes back to the loop afterwards. Never mid-fight, never with Hands off on; Stop ends it.
- **Auto-train** (Settings → Loot → Training, every switch off by default). **Train levels automatically**: once a
  level is banked, at the end of a lap MudPilot walks to the nearest trainer that takes your class and level (from
  MME), fetches the fee from the bank if you're short, trains (again while more levels are banked) and goes back to
  the loop; you can keep some levels banked and set a level not to train above. **Spend CP by my CP plan**: after
  training, your plan's stats for the new level (type them in, e.g. `10: STR 60 AGL 50; 20: STR 70`, or use Game
  Data → Exp/CP → *Save as CP plan row*) go into `train stats`. Nothing automatic is sent while that form is up, and
  the form is read back before saving — if anything isn't exactly as typed it leaves with QUIT, so no CP is spent
  wrongly. **Train together with my MudPilot party**: the leader takes its MudPilot members to their trainers too,
  invites everyone back afterwards, and nobody's comeback treats the trip as the party breaking. Never mid-fight,
  never with Hands off on; Stop ends it.
- **Carried lights for dark rooms** (Settings → Other: "Ready a carried light (torch, lantern…) before dark rooms",
  off by default). Before the walk steps into a room too dark to see in, MudPilot lights the weakest torch or
  lantern you carry that's bright enough (then looks, so monsters there aren't missed), and puts it away where you
  can see without it. When one burns out it lights a spare; if it can't see with a light it thought was lit, it
  checks the pack first. At the end of a lap, short of a light bright enough for the loop's darkest room (or the
  one in use nearly spent with no spare), it buys about two hours' worth, as far as your cash goes. The older Light
  switch (a light command or spell) still works as before.

**Bugs fixed before anyone hit them.** Another MajorMUD client (MudPlay) keeps a long record of how the game really
behaves. Checked against MudPilot, these were wrong:

- **Mystics and Monks stayed in the party.** Once a Kai class has any kai, its `par` row shows `[K: 40%]` where a
  caster's shows `[M: …]`. The row wasn't read, so they dropped out of the party: no heals, no party blesses.
- **Stock boards: exits read right.** Stock hides a backspace inside direction words ("n", a stray capital,
  backspace, "orth"). The backspace was thrown away before it was applied, so exits read "nQorth" and room tracking
  failed. (Paradigm doesn't do this.)
- **"Your command had no effect." after an attack isn't "wrong room".** Paradigm says it for an attack on a monster
  the party has just killed, a spell that can't go, a 'break' or a 'bash' at a wall. Arriving and swinging at the
  party's kill was read as the path's own command failing, and MudPilot went looking for where it was.
- **More refusals read as a failed move:** too heavy to move (it reads the pack), held ("can't seem to move
  anywhere", "flat on your back"), "There is a closed door in that direction!", "The portal is shut!". A gate that
  won't let this character through (toll money short, alignment, quest progress, a spell or an item it needs)
  stops the walk with the game's own line after the second refusal, instead of retrying the step forever.
- **A resting class with no mana** shows `[HP=91 (Resting) ]:`; that status line wasn't read, so no HP while resting.
- **Martial arts:** "Your fists/feet have no effect against this monster!" stops it punching, like the weapon line.
- **"You are too sick to rest!"** holds rests off for a bit instead of resending `rest` every 4 s (it meditates if it
  can). **"Meditation will not help at this time."** means mana's full: the old max is dropped.
- **"--- Telepath Not Sent ---"** (Stock's 4-per-3-seconds limit): the @command is sent again once. The game's
  "typing too quickly" lines are logged.
- Also: a monster's hit that names "your feet" counts in a dark room; "rises from the ground" and "moves into the"
  count as arrivals; `lo` and `loo` count as looks.

- **Stash rooms typed with a backslash work, and a room it can't read is caught.** The mage set Stonecaps' stash
  room as "14\6534"; only "14/6534" was read, so the loop had no stash room and kept its cash. "14\6534",
  "14 6534" and "14,6534" are all read now. The stash dialog won't save text it can't read or a room that isn't in
  the map data, and says so, and the Loot tab's stash box says the same under it.
- **Auto-stash, per item.** Game Data → Items has an **Auto-stash** button next to Auto-get: that item is picked up
  and hidden in the stash room, while everything else you auto-get (ears and the like) stays in your pack. Find
  "stash" lists them. Auto-get and Auto-stash are separate: an item on auto-get that isn't ticked Auto-stash (the
  rares) stays in your pack for good, and only the ticked ones (the sellables) are hidden, so you don't walk round
  heavy or make trips to sell. Loot tab → "Also stash everything the Get button picks up" is gone for that reason;
  "Stash these items" and the coin ticks still work.
- **`@stash` gives a party member your stash room.** Stand in the stash room and telepath `/the druid @stash`: he
  remembers it and hides *his* Auto-stash items there every time the party passes, with no loop or stash room of
  his own. Only Auto-stash items, never his coins or anything else. The raft hand-off the leader sends is now
  `@stash raft`.
- **`@collect <item>` and `@stash <item>`: set them from across the realm.** `/the druid @collect silver dagger`
  sets it to auto-get; `/the druid @stash runed stone cudgel` sets it to auto-get and hide in the stash room. Part of
  a name is enough when only one item matches ("which one? …" when several do). `@collect off <item>` and
  `@stash off <item>` undo them; `@collect` on its own lists what it auto-gets, `@stash list` what it stashes.
  They change what the character picks up, so they need the Settings permission on its Remote tab.
- **Things a member picks up for you get stashed too.** Too heavy for the mage, the runed stone cudgels went to
  The druid and never reached the stash. Now, in the stash room, the mage asks him to hide the Auto-stash items he
  picked up on the mage's behalf (`/the druid @do hide runed stone cudgel`).

## 0.8.199

- **Party heals while resting check the party straight away.** After healing a member MudPilot sends 'par' a
  couple of seconds later, so it can heal again as soon as needed. A follower sitting still could have that 'par'
  held back 12 seconds, so healers healed once every 12-15 s and rests ran longer than they needed to (the druid).

## 0.8.198

- **The chat box keeps the conversation after a restart or update.** The last 12 hours of chat come back from
  data/chat, with a "MudPilot restarted" line under them, so you can see what was said before the update. The
  party's @ok / @held chatter is left out.

## 0.8.197

- **A comeback no longer forgets the loop.** When the party broke and the leader was already walking back for a
  member, that member's own @comeback replaced "back to the loop afterwards" with "go to this room". The leader
  found them, stood there, and never picked the loop up again (the mage and the druid, Stonecaps loop, overnight).
  The second @comeback now keeps the loop.

## 0.8.196

- **A spell's short name means the spell you know.** 'fury' is elemental fury for a druid and divine fury for a
  priest; 0.8.195 sent another character's attack spell 'fury' out as the Priest's divine fury. MudPilot now looks in your
  own spell list first.

## 0.8.195

- **The spell you set is the spell it casts**, unless there's a real reason not to: the game said "no effect",
  the monster resists that element by 50% or more, its spell immunity is above the spell's level, it's too low a
  spell for a level-50+ caster, or you can't afford it. Your spell for that monster (Game Data) comes first, then
  your attack spell list in your order. Damage ratings and mana-saving switches only come in when none of yours
  can go out. In a crowded room your area spell still comes first.
- **"Magical" no longer limits spells.** MME's Magical rating is the weapon needed to hit a monster; spells are
  limited only by its spell immunity. The adult red dragon needs a +4 weapon, but any level-20+ spell hits it
  (spell immunity 20). A gorgimera (Magical 5, no immunity) takes magma blast or sphere of implosion, so
  The mage no longer storms a single one.
- **A level-50+ caster's floor is now level 30** (was 20).

## 0.8.194

- **A mage no longer swings when a monster in the room can't be hurt.** A large nightmare and a small gorehoof
  walked in on the mage in Albion. Magma blast hurts the nightmare, but MudPilot dropped any spell that couldn't
  hurt every monster in the room, and the gorehoof is Magical 5. The storm was held because only 2 monsters were
  there, so the mage meleed. A single-target spell is now judged on the monster it's cast at, and an area spell
  counts if it can hurt any of them.
- **When nothing seems able to hurt a monster, the spell used to join the fight is the strongest you can afford,
  not the cheapest.** It was vine strike every time. A bigger spell is the one that may beat a magical monster,
  and once it lands MudPilot counts it as able to hurt that monster.
- **A level-50+ caster (Mage, Druid, Priest) never casts an attack spell below level 20:** no vine strike, magic
  missile, chaos and so on, whatever the attack list or a per-monster pick says.
- **A level-50+ caster never melees unless the monster is immune to all its magic.** Out of mana, it waits for
  the next spell instead of punching.
- **Drain healing (death touch) goes up to your rest max or 90%, whichever is lower,** then switches to a real
  spell. It used to stop at the rest line + 20 (80% at the usual 60).
  The game repeats a spell every round by itself, and MudPilot didn't interrupt its own drain, so a PVE leader
  drained from 75% to 99%. Now it switches to the real spell as soon as the drain is done.
- **Your spell for a monster (Game Data) goes out unless the game says "no effect".** MME's Magical rule no
  longer overrules it: Another character set elemental fury for copsewights and got an earthquake on a single one
  after logging back in.
- **Spells seen hurting a monster are remembered across restarts** (spell_memory.json in the board folder), so a
  relog doesn't forget that fury hurts copsewights.

## 0.8.193

- **@have finds keys too.** The game lists some carried items on their own line ("You have the following keys:
  golden idol."), and @have only searched "You are carrying". The mage had the golden idol but answered the druid
  "{no golden idol}", so the druid wouldn't take the party to the Stone Chief (the idol teleport needs everyone to
  carry one). @have now searches both lines.
- Groundwork for a Linux version (no Linux download yet): files and folders open with the system's own program,
  sounds play through the Linux sound player, and the Windows fonts map to the Linux system fonts.
- **Magical monsters: what you've seen hit beats the game data.** Paradigm's copsewight is "Magical 4" in MME, which reads as single-target spells of level 40+ only, so another character's elemental fury (level 35, his spell for copsewights) was ruled out and MudPilot cast vine strike at them saying nothing he had could hurt them, while that vine strike (level 1) was hitting them for 13. Once a spell has done damage to a monster, any single-target spell of that level or higher counts as able to hurt it, so your spell for that monster and the automatic pick go back to working. A "no effect" from the game still rules a spell out.

## 0.8.192

- **The Go to to the Spectral Knight opens everything on the way.** The way down to the Ornate Tomb (6/994) is:
  - 'push sarcophagus' to get into the Tomb Vaults
  - four levers pulled in order in four alcoves to open the stairwell at 6/861; each alcove is behind a wall that a
    lever in an Ancestral Tomb opens, behind an iron door
  - a row of hidden rooms to search, then 'push button'

  Before 0.8.189 the walk round the levers gave up and typed 'd' into the wall at 6/861, so no lever was pulled.
  0.8.189 handled walls behind other walls. One gap was left: when an iron door's bashes kept missing, the Go to
  "went round" it, but the tomb lever is only behind that door, so the walk typed 'd' into 6/861 again. Now the walk
  round the levers goes back through a door that failed if it's the only way to a lever. When a lever really can't be
  reached, the walk stops and says which exit and room instead of walking into the wall.

## 0.8.191

- **A character on its own loop follows nobody.** A PVE leader was still in another character's party from a relog and was
  looping Tidepool alone. On a restart it treated another character as its leader: it @stopped another character (the whole PVE party
  stood still) and walked off to Rotting Glade to rejoin them. Walking a loop of its own, a character now sends no
  @stop before a restart, asks nobody to @comeback when the party breaks, and comes back on its own loop.

## 0.8.190

- **Settings come back on the right character after a power cut.** The druid's PC lost power and PVEREV came back
  on its old 'PVEREV' profile (last saved Oct 30) instead of 'the druid', the profile it had run on for two weeks:
  no blesses, no @ players. Nothing was lost, it had opened the wrong one. Now the status file (written every 30 s)
  remembers which profile is running, and the next start opens that one if app.json disagrees; the log says which
  settings opened and when they were last saved. Game Data's player list is now flushed to the disk before it's
  swapped in, like the profiles always were.
- **A stuck window gets going again by itself.** A PVE leader's window stopped at 07:59 with none of MudPilot's
  own code running (Windows / Tk holding it), and the character stood in a crab fight until it died; nothing moved
  until the window was clicked 2 h 45 min later. Now, stuck 15 s in the game, MudPilot cancels any menu or window
  move holding it; still stuck after 45 s (5 min if its own code is busy), it notes the loop and closes for the
  launcher, which reopens it: it logs back in and carries on, about a minute offline instead of hours.
- **New look.** A new loading screen (the moonlit keep, with "Another the mage Gift" on the book) and a new
  MudPilot emblem for the window, the taskbar and MudPilot.exe.
- **Traps weighed against your HP.** A trap used to cost a route at most 21 rooms whatever it did, so a level 55 with
  715 HP was walked through the Hedge Maze's 400-700 damage traps. Now a trap counts by what it does against your max
  HP down to the hang-up line (in a party, the weakest member's, from party sync): one that could take someone to the
  hang-up line or kill them is only used when there's no other way, and smaller ones cost more the more they hurt.
  Farnholme's 400-damage trap (14/8543 east) now gets the 39-room way round.
- **Rest before a trap or a stretch that hurts.** Before a trap, or a run of rooms that damage you (Volcano magma,
  a bog, a river without a raft), the walk rests to full first if your HP wouldn't see you through above the hang-up
  line. Already full and it still wouldn't, it says so and goes. Already in the middle of the stretch, it keeps going
  instead of sitting down in it.
- **Doors you can't open are planned round.** A locked door's '[61 picklocks/strength]' is now compared with your
  picklocks and strength when planning (leading a party, with the best picker or basher among members who share their
  stats). If nobody can beat it, another way is used when there is one, instead of walking 100+ rooms and stopping at
  "the door is locked". Until your stats are known (from 'st'), doors cost what they always did.
- **Walls opened from another room cost what the walk round really is.** A lever or button in another room used to
  add a flat 12 rooms. Now it's the walk to each action room and back (the Grand Stair door is 7, the mummy's gate
  41). One whose action rooms are behind other such walls (the Treetops, the four-lever stairwell at 6/861) counts
  as 100.
- **Guarded portals.** A portal or hole MME only lets you use with the room clear (the Deranged Priest's 'go hole',
  the master assassin's 'push panel', the Altar of Blood's teleport): the walk now fights what's guarding it
  first, Combat on or off, then goes, instead of typing the command 8 times and giving up.
- **The golden idol for every follower.** Leading a party, the Earthen Catacombs' idol teleport, or any exit each
  walker needs their own item for, is only used when every follower is known to carry the item. A follower's MudPilot
  now tells the leader what it carries of those (party sync), and '@have' answers count too. Otherwise another way
  is used, even one that needs keys fetched; only if there's none at all is it the idol way as before.
- **A small log fix.** Hit straight after logging in, the stall check said "No attack of ours for 1794560551 s"
  (the time since 1970). It now says "No attack of ours yet".

## 0.8.189

- **Walls opened from another room, behind another such wall.** The Treetops' north wall at 16/551 opens with
  'tear bark' in 16/569, which is behind a wall 'push knot' in 16/567 opens, which is behind one 'pull vine' in
  16/556 opens. Go to gave up on the walk round them and typed 'n' into the wall: every Go to from the Lost City to
  the Volcano or Undermountain stopped there ("no exit n from 16/551"). Now each wall on the way gets its own walk
  round: vine, knot, bark, back, north.
- **Dark-Elf City alone, without Black Wasteland.** Solo, Silvermere to Dark-Elf City said "the only way is through
  Black Wasteland, which you're avoiding". The way in with every key went over the roofs with the amber talisman,
  which MME has nowhere to get, so the whole "fetch the opener instead" plan was dropped. Items nobody can get are now
  left out and the way without them is used: the Fungus Tunnel, with the bloodstone orb fetched on the way.
- **Fetches in the right order.** That way in needs the black star key, the bloodstone orb and the gate key, and the
  gate key's statue is past the orb's door (8/398 south). The fetches went key, statue, orb and stopped at 8/398 ("no
  exit s"): the fallback that lets a fetch plan through doors you can pick was counting on the orb still to be
  fetched. An item still to get is never assumed on the way to another; now it's key, orb, statue, Dark-Elf City.
- **The Heavy Iron Gates need the signet ring.** 'show signet ring' opens 6/2619 south only with the gold signet
  ring; MudPilot took the command as the opener but forgot the ring, walked a ringless character 944 rooms there and
  stood showing a ring it didn't have. A door a room command opens with an item now needs that item: it's fetched,
  or the Go to goes another way.
- **A lever door that's shut again gets its lever pulled again.** The Grand Stair's south-east door (7/150) opens
  with the lever in 7/152. A Go to that pulled it a few minutes earlier counted it as done, so the next one went
  straight to the door, shut again by then, typed 'pull lever' in 7/150 (there's no lever there), tried 'open' and
  stopped: "the door southeast is locked". A shut door that's opened from another room now sends the walk back round
  to do it again (twice at most).
- **A boss you've killed isn't stopped for again.** A wandering boss has a row of rooms (the Bloody Executioner on
  the Winding Trail, Shadow Master on the Library Steps): killed in the first, the walk still stopped before each of
  the others ("Alt+R to go in"), and an unattended walk stood there. A boss that's dead by its clock on the Bosses tab
  (killed, not due back) isn't stopped for or walked round; once it's due back it is again.
- **The right key when two look alike.** Doors are unlocked with the key's last two words ('use house key s'). With
  the iron and the copper house key on you that's either of them; when another key you carry ends the same way the
  whole name goes out.
- **Landing on a look-alike wharf.** The Kingsport boat lands on Kingsport Harbor, Wharf, one of 45 rooms of that
  name, so the walk sat "At sea" on the wharf until its estimate plus 90 s ran out. The landing room among the
  look-alikes now counts as landed.
- **"No route" says when it's the fare.** From Kingsport the only way off the island is the 2,000,000-copper secure
  passage; short of the money the message said the passage "needs level 1+". It now says the fare and what you have.
- **New toolbar buttons.** A fresh set of icons across the toolbar; hover any of them to see what it does, as before.
- **`@auto-combat` help** no longer mentions the retired `-cast` switch (Combat covers attack spells now).
- **Practice server with honest gates** (`python -m mudpilot.simserver --gates`): locked doors you unlock, pick or
  bash, keys that wear out, items an exit needs (the golden idol, rope and grapple), tolls out of your purse, traps,
  class / race / alignment / ability / level gates, the spells exits and rooms cast on you (the idol teleport, rivers
  without a raft), room commands run from MME's textblocks, hidden exits you search for or open in order, boats,
  shops, monsters that stand in their rooms and drop what MME says. `tests\e2e_realm_walk.py` walks whole Go tos
  all over the realm on it (the sweep behind the fixes above).

## 0.8.188

- **Item blesses wait for your pack.** Straight after logging in, a bless that uses an item's spell waits until the
  inventory has been read, so it knows what to take off first (PVEREV's first crozier cast after the 0.8.187 restart
  went out blind and hit the golden chalice again).
- **Record a loop by walking it.** Paths → More → "Record a loop by walking it…" (or a path) opens the map window
  and records every room you walk into, number pad or typed directions, until ■ Stop / Save. The map window's record
  bar has a "walk it in the game" tick for the same thing; unticked it still draws on the map without moving you.
  "Build a loop from the map" is now called "Find loops automatically (lair chains)" — that's what it does.

## 0.8.187

- **Item blesses swap gear properly.** A bless that uses an item's spell (the emerald-tipped crozier's divine
  intervention) now does the same swap as `#etc`: a two-hander takes the off-hand item off first, then it's equipped,
  used, and your weapon and off-hand item go back as they were. PVEREV's crozier never went on ("You may not ready a
  2-handed weapon with your golden chalice worn!"), so divine intervention never went up. Any unlimited-use item
  spell works the same way; a ring or amulet is swapped in and the old one put back.
- **Party lines are never learned as a bless's start or wear-off.** The crozier had learned "You are no longer
  following another character." as its wear-off; lines like that are ignored now, and ones already learned are forgotten.

## 0.8.186

- **Attack spells follow Combat.** The separate Cast button is gone: with Combat on, single-target attack
  spells are on; with Combat off, they're off. Nuke (area spells) keeps its own button. `@auto-cast` now toggles Combat.
- **Report a problem reaches the developer.** Reports now go to the developer's private Discord channel.

## 0.8.185

- **A second `@stop` clears Rego.** Already stopped, another `@stop` wipes what Rego (and `@rego`) would carry on
  with, so an old trip doesn't come back. PVEREV kept 'Rego carries on to 13/825' on the Pirate Galleon through
  two restarts. The first `@stop` still stops the walk and keeps Rego.
- **Bank and shop trips sit right under Cash** on the Loot tab, and Gear modes moved to the bottom.
- **Pick the bank by name.** The deposit bank is a dropdown of the realm's banks (Bank of Arlysia, Bank of Delanon
  (Shadowmere), the Blackwater branch…) or the nearest bank, instead of typing a room number. A named bank has no
  step limit.
- **Walks round bosses, even easy ones.** Going from the Bank of Arlysia to the Abandoned Inn, a level-55 Mage went
  down Haven Street into Shadow Master: only bosses you'd stop before (40%+ of your HP) were gone round, and the way
  back to a loop after a trip didn't check bosses at all. Now Go to, bank and shop trips and the way back all go round
  any boss you aren't hunting when the way round is at most a quarter longer (or 20 rooms). A Go to the boss itself
  still goes there. Bosses tab: "Walk round boss rooms when there's a way about as short" (on).

## 0.8.184

- **A mage never melees while a spell can hurt the monster.** A PVE leader swung at the hanging tree: no spell
  rated over the minimum (the tree resists comet, chain lightning was blocked by strangers in the room), and the
  fallback was melee. A Mage now casts the strongest spell that can hurt it (comet; when it's immune to that, the
  next one that can), and only swings when no spell hurts it or there's no mana for one. Spells that can't hit it
  (magma blast, level 45, against level-50 magic) are never picked. Other classes keep the melee-fallback setting.

## 0.8.183

- **Go to goes round a boss room it would stop before, when there's a way about as short.** A Go to Tidepool
  rowed out to the Pirate Galleon, walked the deck past Captain Flintlock and jumped back onto the beach; the shore
  way is the same length. It now takes the shore. It keeps off the boss's whole area (the ship), not just the
  room, and only when the way round is at most a quarter longer, so a boss you're there for (the king crab for
  Seher'Sahham's shortcut) is still walked to. A Go to the boss itself still goes straight there.

## 0.8.182

- **Anyone in your party can ask `@health`**, even with no @ permissions (a MegaMUD habit: they'd otherwise keep
  sending it). Only `@health`: every other command still needs its permission. Someone outside the party with no
  permissions gets no answer.

## 0.8.181

- **Fixed: a Go to went hundreds of rooms out of the way instead of through the Earthen Catacombs with the golden
  idol.** The catacombs' idol exit (16/2273 east) is a spell that sends you to 16/2431 if you carry the idol, but
  MME draws it going to 16/2274, so MudPilot treated it as a teleport and never used it. An exit whose spell
  sends you somewhere only if you carry an item is now planned to where it really lands when you have that item.
  The Abandoned Temple to the Deranged Priest is 93 steps with the idol (it was 286).
- **Fixed: more window freezes while planning a Go to.** What you do to each monster is now worked out once per
  monster for the spells you have, not again for every lair on the way.

## 0.8.180

- **File → Open character…** lists every character on this PC, shows which one this window is and which are
  open already (those can't be opened twice), and opens the one you pick in its own window.
- **Fixed: reopening a character could open a second copy of one already running.** If nobody clicked in the
  "Which character?" box within 20 seconds, it opened `data\` (PvP the mage) even when that one was open, and
  the two logged each other off. It now never opens a character that's already open, and the launcher refuses
  to run a second copy on the same folder.
- **Fixed: a long Go to could freeze the window.** A PVE leader froze on a 784-step Go to: every lair on the
  way was fight-simulated again because a buff had just changed AC. The result for a monster is now reused when
  AC is within 10 and DR within 3.

## 0.8.179

- **Fixed: the PVE party stood still after a restart.** Another character was walking the Rotting Glade loop when a paladin
  invited it; it joined a paladin's party and dropped its loop, and a paladin runs no loop. A character walking its own
  loop no longer joins on an invite (join if invited, or an invite from someone with @ commands). It invites
  them to follow it instead. An explicit `@join` is still obeyed, and on a one-off Go to or standing still it
  joins as before, and it always rejoins its own leader (after a restart). If both are walking loops, the
  name that sorts first leads so they don't hunt apart.
- **Fixed: the leader stood 'waiting for a paladin (regrouping)' with everyone grouped up at 100%.** A paladin dropped,
  came back 22 s later and the party re-formed, but another character's 'a paladin dropped' note was only cleared when
  Another character was leading, so it waited out the full 5 minutes. A member who's back in the party (seen in a
  `par`) or standing in the room now ends the wait straight away.

## 0.8.178

- **Fixed: a Go to to the Crimson Fortress went off to fetch the dirty obsidian key.** The gate bashes or picks at
  about 91, and that key is a witchunter's quest ('ask witchunter' in a town shop on another map). A door you can
  bash or pick yourself now only gets a key run when the key is right there: on the way, or one step off it (like
  the Dark-Elf City gate statue).

## 0.8.177

- **`@inventory` answers with all of it**, with no `...(more)`. Long lists go out one game line at a time, 2 seconds
  apart, so the server keeps up. Each line fits in one game line, so no item is cut in two.
- Two old tests brought up to date. MudPilot was doing the right thing; the tests hadn't caught up:
  - Spell efficiency only steps down to a weaker spell when it really kills for less mana.
  - The Go to to the Crimson Fortress now fetches the dirty obsidian key instead of crossing Black Wasteland.

## 0.8.176

Fixes from a full bug sweep of the code:

- **Security:**
  - A long chat line the game wraps onto a second line is never read as game text. Someone padding a gossip or
    telepath could otherwise make the second line look like `another character telepaths: @do …`, a hit on you, your death
    or a fake HP prompt.
  - Chat no longer gives you ailments. Someone gossiping "you are poisoned" or "you can't move" made MudPilot cure,
    say `@held`, or stop walking.
  - Updates:
    - A zip that's still being copied in when a character restarts is tried again next start, not skipped for good.
    - An update that fails halfway (a file held open) puts the previous version back instead of starting on a mix.
  - The recover password can't slip into a trace file when the network splits it across two pieces.
- **Go to:**
  - **Stop**, `@stop` or moving by hand now also cancels a Go to that hasn't set off yet ("Calculating route…",
    "Checking your inventory…", reading `abil` or `who`).
  - A Go to waiting on `i` could freeze the window for up to 2 minutes if it needed to ask you something. It now
    asks straight away.
  - The new Go to walker no longer stops a trip with "no route" while it's waiting on `abil` or `who`.
  - "Finding out which room this is first" no longer gets lost when a loop was walking.
  - "Walk to the loop start, then loop" no longer ends standing at the start after a `who` check.
  - Rego keeps the trip if it couldn't set off yet.
- **Fighting:**
  - The AoE safety (someone outside the party in the room on a PvP board) now covers every area spell: openers,
    "keep casting", the "nothing else can hurt it" fallback and `#nuke`.
  - An area spell the game is repeating stops when a stranger walks in or the room drops under your "at least N".
  - The area spell's mana floor holds when the auto pick chooses an area spell too.
  - Party cures no longer use up their three tries while the healer's spell slot is busy.
  - The bot's attack isn't re-sent after a heal or for attack-last while you're fighting by hand, paused, or with
    Combat off.
- **Party:**
  - A stranger healing or blessing a party member is no longer read as PvP.
  - Two `@comeback`s at once: both members are fetched in turn, then the party carries on where it was going.
  - Attack-last now answers party members whose names end in "s".

## 0.8.175

- **Fixed: a spell at a monster that had just died** ("You don't see nightshade here!"). The death line
  ("The nightshade wails as it turns to dust") comes before "You gain … experience", and MudPilot only treated the
  room's monster list as out of date from the exp line, so a cast could go out in between. It now waits for the
  room to show again from the death line too.

## 0.8.174

- **Fixed: lag and a "No walkable route" popup after being flung out of the Dao Lord's room.** A party member's
  MudPilot briefly saw the party as broken. It sent `@comeback` for the room you were both standing in, then
  re-joined a second later. The search was called off, but the Go to was still being worked out in the
  background, so it went ahead anyway. Flung out to 12/335, it searched the whole map for a way back through the
  portal, read `abil`, searched again, then popped up the dialog.
  - A called-off Go to now never starts, even if it's still being planned or waiting on `i` / `abil`.
  - `@comeback` for the room you're already in (or from someone standing next to you) doesn't walk anywhere.
  - The "No route" popup only appears for a Go to you started yourself. A party member's `@comeback`, an errand,
    or a re-plan just logs it.

## 0.8.173

- **Nuke now means area spells; the new Cast button means single-target spells.** Before, Nuke switched every attack
  spell on or off, so a druid couldn't cast earthfist on single monsters without also earthquaking.
  - **Cast** (new, on by default): single-target attack spells: your Attack spell(s), or the automatic pick.
  - **Nuke**: area spells only, cast from the "Use area spells when there are at least N monsters" count on
    Settings → Combat. Unticking that box now means *no area spells at all*. Before, it meant "area spells with no
    minimum", which is how another character came to quake one nightshade.
  - Both buttons are in the Manual-mode and Auto-mode defaults (Settings → General). Over Talk: `@auto-cast on/off`
    as well as `@auto-nuke`.
  - Characters with Nuke on behave as before: Cast is on for everyone.
- **Fixed: "nightshade is magical — casting earthquake" on single nightshades and geists.** When the usual spell
  pick came up empty for any reason (most often being under the *Keep mana in reserve* line), MudPilot treated the
  monster as one your spells can't hurt. It then cast the area spell at any monster count, with any mana (`quak` at
  2 mana), even past the "no area spells while someone outside the party is here" safety. Now that fallback runs only
  when none of your single-target spells could hurt the monster at all, and the safety holds there too. Otherwise it
  swings until there's mana again.

## 0.8.172

- **Phone page (watch-only).** You can watch every MudPilot on this PC from your phone's browser over
  Headscale/Tailscale. MudPilot keeps running on the PC as before, and the phone only looks.
  - **Turning it on:** Settings → Phone alerts → **Phone page**. Tick *Run the phone page*. It finds this PC's
    Headscale address by itself and says where it's listening, for example `http://100.64.0.5:8770/`.
  - **Pairing a phone:** click **Pair a phone** and type the 6-digit code into the page on the phone. In Chrome,
    ⋮ → *Add to Home screen* gives it an icon.
  - **What it shows:** every character on this PC (exp/hr, HP/MA, where it is, what it's doing, who it follows,
    or "not running"), and a tap opens a character's live coloured screen, stats and party.
  - **Security:**
    - Off by default.
    - It listens only on the tailnet address, never on every address.
    - Every request needs the phone key, which lives in Credential Manager and is shared by each MudPilot on
      the PC, so one pairing covers them all.
    - A pairing code lasts 5 minutes and is burned by 5 wrong tries. An address that keeps failing is shut out
      for 10 minutes.
    - *Forget all phones* makes a new key.
    - Nothing on the page can walk, type or change settings. The recover password stays hidden, as on screen.
  - Tick it in each MudPilot you want to open from the phone. Each one takes the next port from 8770.

## 0.8.171

- **A loop you start yourself carries on after a restart.** MudPilot remembered the last party it was in, even after you went off on your own. A paladin left another character's party to loop Crimson Fort; after a restart he stood still, waiting for an invite from another character that never came. Now, if a character was walking a loop of its own (or a Go to on the way to one) when it closed, it isn't following anyone and carries straight on with that loop. A real follower, one its leader was walking, still goes back to its leader.

## 0.8.170

- **Go to looks first instead of giving up.** Straight after coming back in, MudPilot doesn't know which room you're in until it sees one, even when the map still shows where you were. A Go to then logged "Can't route: current room unknown. Press Enter to look first." and did nothing else. A paladin, going from the Rocky Trail to the Iron House entrance, needed three tries. Now Go to sends `pro` (or a look, on boards without it) and starts walking as soon as the room is known, like Rego already did. If it still can't tell after 15 seconds, it says so.

## 0.8.169

- **A follower's @ok goes out as soon as their confusion or blindness clears, even if the party is split.** The druid, confused by a terror beast in the Black Wasteland, told the mage `@wait (confused)`. The fear also split the party, and the confusion wore off while he was out of it, so his MudPilot never said `@ok`. The mage then held a Go to to the Pharaoh for 2 minutes until the @wait ran out. The @ok now goes to whoever was told to wait, the moment the condition clears, in a party or not.
- **Poison no longer stops the run on the timed pyramid levels.** On level 2, a bee's poison landed with the mage at 65% HP, under his 70% rest line. The walk stood still with "Poisoned — waiting for it to wear off before resting" while the clock ran. The timed levels allow no resting, so now there's no waiting for poison either. The same goes for anything else that switches resting off, such as a Messages rule like desert heat, or a room that drowns you. Elsewhere it still waits the poison out before resting, as before.
- **A Go to you start says when a member's @wait is holding it.** For example: "Your Go to waits on the druid @wait: confused — it goes when they send @ok (at most 74 s more). NoWait, or '.@ok', to go now". Before, the Go to just sat there with nothing on screen.

## 0.8.168

- **Fetching an item works when you start inside an area you avoid.** In the Negative Power Plane, which is on the mage's avoid list, a Go to the Pharaoh said there was "no known place to get" the golden lion key. The search for where to get an item stayed out of the avoided area even though he was standing in it, so nothing was in reach. Now it walks out the short way, as a Go to does, and goes to kill the floating key on level 3 for the key.
- **Followers leave the golden lion key to the leader.** When the mage, leading on PvP, killed the floating key, the druid, who was following and standing in 12/2005, @'d him to hand the key over. Followers now stay out of the floating-key job. If a follower picks the key up, the leader asks them for it.
- **The map keeps up when you're blind or in the dark.** Blind, the game answers each step with "You are blind." instead of the room. Those steps weren't counted, so after your `pro` put the map on 12/1993, `s s e e s s` left it six rooms behind. Now they're counted. In pitch-black rooms (level 2 of the pyramid), steps typed ahead each started from where you were when you typed them, and pressing Enter could use up a step's answer. That is how the map ended up a couple of rooms off in the northwest corner. Each answer now goes with its own command, and each step starts from where the last one landed.
- **The party's MudPilots share quest flags.** Each one tells the others its quest flags once a session, and then every time one changes. The other MudPilots log it, for example "Party sync: The druid's quest flag: DaoLordQuest 12 → 13", and can send a phone alert (new alert type "A teammate's quest flag went up", off unless you turn it on). When the leader types something that might finish a quest step (say, ask, give, push…), the others check their flags every 30 seconds for the next 10 minutes. A MegaMUD leader still gets the old `{Quest flag: …}` telepath.
- **Quest flags are read every time you enter the realm, but only in a quiet moment.** It waits at least 20 seconds after you get in, and then for a moment with nothing to fight, no strangers in the room, HP at 80% or more, and no resting or running. So it won't type `abil` straight after you hang up on PvP or come in hurt. If no quiet moment comes in 5 minutes, it says what it's waiting for.

## 0.8.167

- **Handing boats to the party now checks what the game says back.** Another character logged "Gave a wooden skiff to the druid" when the game had actually said "You cannot afford wooden skiff" and "You don't have wooden skiff to give!". Now, if it can't afford the boat, it goes to the bank if one is near, and otherwise doesn't set off. If the buy didn't happen, it buys again, up to three tries. "You give log raft to a paladin." counts as handed over. "<name> cannot accept your offer" means the member is too heavy, so they make room (`@makeroom`) and it gives again. That now works even when the prompt is on the same line.
- **A walk that can't get what it needs doesn't go, and says why.** Before, it said "asked twice already — walking on" and took the party across the river without boats, and after the crimson mist it stood idle at "no shop sells it". Now, if it's a boss hunt, the hunt is given up and the party goes back to its loop. If it's a Go to with a loop to return to, it goes back to the loop. Otherwise it stops and logs the reason. The same applies when an errand fails: it couldn't buy, had no cash, couldn't reach the place, or the drop never came.
- **Items with only a few uses are never spent automatically.** The token of Silvermere (5 uses a day) had been learned as a way from the Overgrown Shrine to the Pier after you used it by hand, and Go to then used it by itself. Now a command that spends an item with a few uses is never learned as a way, never planned, and never added as a teleport. Any such way already learned is dropped when the map loads. One-shot items the party's carry check buys, like the potion of levitation up to the catacombs, still plan as before.
- **A Go to you start switches Hands off off.** This covers the Goto button and dialog, a path's or loop's start, and `@goto`. It works the same way Rego does, and the log says so.
- **Making room for a raft.** A member who's too heavy for their raft (a stash pickup, a hand-over, or buying one themselves) drops copper, then silver, then gold until it fits. It never drops platinum or runic. Picking up a stashed raft tries up to 5 searches, which helps low-int characters.
- **Auto search stops once it finds something,** then sends a look so you can see what turned up.

## 0.8.166

- **The Search switch searches every room once, for hidden gold and items.** Before, it only searched rooms where the map data shows a hidden exit, and its description said so. Now it does one `search` in each room you walk into (Settings → "Search each room" sets how many), then looks again so the Get button picks up whatever turned up. Hidden exits on your way were never tied to this switch: a Go to or a loop searches for them (`search north` until it's found, with the party helping) whether it's on or off.
- **New Loot option: "Don't pick up coins once I'm Heavy (at 66% encumbrance)".** It's off unless you tick it. When ticked, coins are left on the floor once you're at that percentage or the game says Heavy. Swapping cheaper coins for a better pile still goes ahead, because that doesn't add weight. The game turns Heavy somewhere between 59% and 70% (traces show Medium at 58% and Heavy at 70%), so 66 is a guess you can adjust.
- **Trailing a scripter no longer stands about.** Another character stood at 17/1631 saying "lost sight" while Osiris was a room away. Now, once it's lost them, or they've left the area, the loop just carries on as normal. The next time you're in a room together, it picks the trail up again. In the room with them, it waits up to 15 seconds to see which way they go, then loops on if they stay put. If they run out while you're fighting, the fight comes first. It goes after them once the fight is over, as long as that's within 30 seconds.

## 0.8.165

- **The party picks up what you can't carry.** When something is too heavy for you, MudPilot asks the strongest party member standing with you (one running MudPilot) to pick it up for you: `/another character @do get platinum bracers`. If that one can't take it either, the next one is asked 20 seconds later. Each member is asked once per pile. The same goes for coins once you're full.
- **A `get` that didn't work isn't sent again on every look.** If the item is still lying there after the `get` (too heavy, its weight unknown, or your encumbrance out of date), MudPilot leaves it alone for 5 minutes and hands it to the party instead.
- **Trail someone who scripts on top of you (Settings → Health → On a loop, off unless you tick it).** Once someone is caught clearing the lairs just ahead of you, the leader leaves the loop and goes wherever they go. With your attack going in first, the kills are yours. It only follows them inside your loop's rooms. If they leave the area, it goes back to the loop, and it picks up the trail again if they come back within the hour. If you lose sight of them for 45 seconds, it goes back to the loop. The aim is to cut their exp until they go elsewhere. Meant for PVE; on PvP you'd just kill them.

## 0.8.164

- **Gear modes no longer take off your second ring, wristband or Worn item.** Finger, Wrist and Worn each hold two items, but a captured mode kept one item per slot. With a second item on, MudPilot decided the slot held the wrong thing: on the druid it took off the sunstone wristband and the sash of the arch-mage, then tried to `wear diamond emblem`, which was already on, and left both places empty. Two-item slots are now treated as two places. A worn item comes off only when another mode put it on, or when an item this mode wants needs its place. It never comes off just to leave the slot empty. Capturing a mode now saves both items in those slots. Modes captured before this keep working as they are.

## 0.8.163

- **Doors opened from two rooms: each action in its own room, in order.** On the walk to Ozrinom (17/2243), the way down from 17/2068 needs `twist hand` in the Family Tomb (17/2094) and *then* `twist sword` in the north Private Tomb (17/2076). The Go to walker went to the first room only, typed both there, and walked on, so nothing opened and it circled the mausoleum. It now walks to each room in turn, does that room's action, and comes back to go through. The same goes for the way down from 17/2126 (`push eye` in 17/2161, then `twist sword` in 17/2156). If it gets knocked off partway, it carries on from the next action instead of starting over, so a specific-order lock doesn't get reset. (Saved MegaMUD paths already did this.)
- **No more "Running for the gate" in the wrong place.** When the Go to walker re-planned, it kept the old plan's lever-gate step numbers, so it could stop fighting and walk out of a fight somewhere unrelated (it did, at 17/2094). Re-plans now carry their own. Running without fighting from the first lever to the gate is kept for the mummy's timed gate (1/1056 N). Other doors are walked round fighting as usual, as the party did at Ozrinom.

## 0.8.162

- **Parting ways means parting ways.** After the party split up with another player on purpose, they relogged and MudPilot treated them as a PVE leader's leader coming back. It sent `@where another player` for 10 minutes, then walked off to 17/1773 to fetch them right after your Go to Chancellor Annora. Now it stops trying to rejoin an old leader once you start your own Go to, or once you've led your own party without them for over a minute. It says "Not rejoining Bob — you've gone your own way" and cancels any walk it started to fetch them. A follower coming back from a restart still rejoins its leader as before.

- **"He bites into another player" isn't PvP.** In the Mausoleum, the vampire magus's follow-up line hung a PVE follower up as "PvP: He attacked another player", because "He" was read as a player's name. Pronouns (He, She, They…) are never player names now. Also, on a **PVE realm** (players can't hurt each other) a line that only *looks* like PvP no longer hangs up; it logs and alerts your phone instead. A real "Server PvP Message" still hangs up anywhere, and marks the realm PvP from then on. Your PvP characters (realm marked PvP) behave exactly as before.
- **Room actions only in their own room.** In the Mausoleum's Family Tomb (17/2094), MudPilot typed `twist hand` and then `twist sword` straight after it. The sword is in the north tomb (17/2076), so it had no effect, and in a specific-order lock a wrong action can reset it. On a Go to, an action that MME says is done in another room is now skipped and logged.
- **Sick: one gear swap, then sit tight.** After the rotting beholder's stench ("You feel nauseous!"), every "You retch uncontrollably!" broke the rest. MudPilot swapped the fighting gear back on, then the regen gear again, minute after minute. While you're sick (nausea, or confusion eating commands), the regen gear now goes on once and stays on through broken rests and rest/meditate switches, until "You feel less sick" or a fight.

- **A follower's stashed raft is remembered even when the party walks on.** A paladin and the druid hid their log rafts at 17/1631 ("You hid log raft."), but another character walked on before their 2-second inventory check, and moving off threw away the record. Next time they'd have bought new rafts and left the old ones on the floor. Once the `hide` has gone out, the raft is now recorded as stashed straight away; the pick-up still checks, and buys a new one if it has gone.
- **Rego waits until it knows where you are.** Just back in after a restart, a PVE leader's Rego of his Go to 13/785 said "Can't route: current room unknown". The room was confirmed 2 s later, but nothing carried on. Rego now looks first and carries on once the room is known. A walk you start in the meantime wins.
- **Go to plans much faster when there's an alignment gate.** A PVE leader's 87-room walk to Chancellor Annora took 70 s to plan, and the window lagged while it did. MudPilot didn't know his alignment, so the route through the alignment gate failed. It then tried a room with the same name and planned again as if it held every key, each a whole-map search, before checking `who`. Now:
  - It sends `who` as soon as an alignment gate is what stops the way.
  - A failed search stops after 2 whole-map passes instead of 8.
  - Your own alignment is saved in the player list, so after a restart it's already known and there's no `who` round at all.

  On this PC that Go to went from 10.7 s to under 3 s before the `who`.
- **Quest NPCs talking to you aren't monsters attacking you.** Turning in the Pastor's message, "The ghost gives you a stern look, "Be wary of these monsters…"" made MudPilot think a monster called *ghost* (an evil one in MME) had attacked you in the dark. It added one to the room, and a PVE leader cast magic missile at Justice Darkbane twice ("You are overcome with a feeling of guilt"). That check, meant for being hit by something you can't see, now ignores speech and gestures. It also no longer counts "the ghost" as a new monster when the Ghost of Justice Darkbane is already in the room.
- **Dark rooms aren't "left behind".** In the Frozen Cavern's Dark Hole, the druid said "The mage isn't here — left behind" and sent `@wait`, with the mage right there. A pitch-black room shows nobody. A follower no longer takes an empty dark room to mean the leader has gone.

## 0.8.161

- **The party's rafts get stashed even when the leader has none.** Another character leads the PVE party without a raft; a paladin and the druid carry them. Followers only stash when the leader sends `@stash`, and the leader only sent it when it hid a raft of its own, so theirs were never stashed. The leader now also sends `@stash` when it starts a new loop (just back in, it can't know what anyone carries) and when the party's `@have` round has just shown they carry rafts. A follower whose pack isn't read yet types `i` first, then stashes.

## 0.8.160

- **Rafts stashed after a restart too.** After 0.8.159 went out, another character logged back in and reached Rotting Glade Full 2 minutes later, still carrying his raft. His pack hadn't been read since the relog, so the stash saw nothing to hide. It now types `i` first and stashes once the pack has been read.

## 0.8.159

- **Checks its own pack before asking the party.** A paladin handed another character the glowing red amulet. Another character's Go to the Massive Chest then asked the druid and a paladin for one, heard nobody had one and stopped: its pack list was from before the hand-over. When a walk is missing something and the last inventory read is more than 10 s old, MudPilot now types `i` first. It only asks the party, or goes to get the item, if it's still missing.
- **Friendly NPCs aren't attacked for smiling at you.** Turning in the chalice, "The bishop smiles at you hopefully" counted as the bishop going for a paladin. A paladin fights back against anything that attacks it, whatever its alignment, so it went to `smash bishop`. Speech (anything in quotes) and friendly gestures (smiles, nods, gives you, bows…) no longer count as an attack. A real lunge or hit still does.
- **Boss hunts find their way back to the loop.** Another character stood at 17/183 from 00:51 to 03:10. It came from a chain of three bugs:
  - 3 minutes into the crimson mist walk, he paused for a second to ask the party about rafts. That counted as "the walk there stopped", so the hunt gave up. Now waiting on the party's answer, or on a raft errand, doesn't count, and "stopped" means standing still for 20 s.
  - The guardian golem came due on the walk back to the loop's start, and that hunt saved the walk, not the loop, as its way home. It now goes back to the loop.
  - The dropped walk's raft check answered late, in the golem's room, and started the crimson walk again ("lost and no route back to the path"). A new Go to now drops the old one's question.
- **Rafts get stashed after an errand or a hunt too.** The stash only ran when a new loop started. A raft bought for a Go to (a shop, a boss hunt) came back to the same loop and was carried all day, slowing every step. Rafts are now stashed whenever you go back on a loop that doesn't cross water.
- **A monster's lightning isn't PvP.** In the manscorpion king fight, "Lightning strikes you for 2 damage!" hung a PVE leader up as "PvP: attacked by Lightning". A line that starts with the first word of a monster or room spell (lightning, shards, poison, acid…) no longer counts as a player attacking. Three things still count: a player MudPilot has already seen by that name, someone standing in the room, and anyone who backstabs or sneaks up on you.

## 0.8.158

- **Rests no longer knock the loop off its path.** A PVE leader kept stopping on Tidepool with "knocked off the path 7 times in 5 min". After each rest or meditate the gear swap goes back on (`eq shawl^Meq pho^M…`), and when one of those lines does nothing the game says "Your command had no effect." That reply was taken as the path's own room command failing, so every rest meant a resync and a drift, and seven of those stopped the walk. For a few seconds after MudPilot sends its own swap lines, that reply is now ignored.

## 0.8.157

- **No more errand loop for your own items.** In the desert with no waterskin, "Go to 6/1335 General Store needs waterskin (sold: … 6/1335) — getting it first" repeated every 5 s and a paladin never moved: the errand's walk to the shop counted the waterskin it was going for as missing and planned a new errand. The errand's own walk no longer counts what it's fetching.
- **Already in the desert: no waterskin trip just to walk out of it.** The desert you're standing in doesn't count towards what a walk needs: only desert the way goes back into later does (walking out can't be helped by fetching a waterskin — that's more desert too). From 12/142, Go to Khazarad just walks. And when one is needed while you're in the desert, it's the nearest shop (Nekojin's Village Store, 12/49), not one on the way.
- **Rafts stashed at the loop, not rebought.** Arriving on a loop that doesn't cross water, the leader (or a solo character) hides its raft (canoe, skiff, punt) in the loop's room and tells the party `@stash`; each character remembers where its own is. When a walk needs one again, the stash comes before any shop: it goes there, `search`es, picks it up and tells the party `@unstash`, giving them a few seconds before asking who has one. A raft that's gone missing is bought, as before. Off with Settings `stash_rafts`.
- **Dark temple key: the three keys first.** Going to the Champion of Blood, another character walked to the Room of Change, put in keys it didn't have and stopped ("put the  in at Room Of Change"). The device takes the cross, runed and skull keys (MME `takeitem`, which MudPilot didn't read as a need). Now it gets each from its boss first, nearest first: the dark wizard (7/1258), the dark bishop (7/1227) and the master assassin (7/1283). Then it puts the keys in. Parts dropped by one boss or sold in a shop are fetched directly; parts with many droppers (the dragon key's fangs) are still farmed.
- **A blank Area spell works with your per-monster spells again.** A spell you chose for a monster (Game Data → Monsters) gives way to the area spell in a crowded room. That only worked when the Area spell box was filled in. Left blank ("best area spell I know") the per-monster pick won every time: The druid cast `fire` at full rooms of geists and nightshades. Blank now picks the best area spell you know there, as the box says.
- **No more 'dtch' from non-mages.** Right after a relog (before the game's `spells` list is read) the drain-heal assumed you knew deathtouch — a paladin, a Paladin, sent `dtch serpent` every round. It now goes by last session's spell list, else what your class can learn; and a spell the game just echoes back as `You say "dtch …"` counts as one you don't have, so it isn't tried again.
- **@rego waits for everyone stopped for a restart.** The druid came back first and sent @rego; a paladin set off while another character was still logging in. Now an @rego holds ("waiting for another character to get back first") and the walk carries on by itself once they're following again.
- **Followers heal and bless in the timed pyramid.** Bless upkeep and 'par' checks were off for everyone there, so party heals had no HP to go on. Followers keep both; the leader still skips blesses and checks 'par' every 15 s instead of never.
- **@mpsync stays off the game screen.** MudPilot-to-MudPilot sync (rests, levels, spell tuning — "The druid telepaths: @mpsync sk 3|90|…") is still read and kept in Conversations, just not shown in the game window.
- **The Dao Lord quest's next steps are right.** At DaoLordQuest 9 it said "talk to Orfeo" (who wants 11): the pharaoh and the Dao Lord move it on by dying, which MME keeps as death spells. Now: 9 → kill Pharaoh Rastep (12/2250), 10 → kill the Dao Lord (12/2251), 11 → Orfeo, 12 → done (no next step).
- **AFK doesn't answer bots.** Three AFK characters bounced `{AFK}` between each other: the AFK note no longer answers a `{…}` reply. And an `@flags` answer fits one telepath line (its tail went out alone as `{= 11}`).

## 0.8.156

- **A Go to that a quest flag blocks checks before it gives up.** A paladin wouldn't go to the pharaoh: he'd done the withered old man (DaoLordQuest 9 in the game) but MudPilot still had 8, and at 8 the Great Pyramid's level 4 arches throw you to a random room. Now, with no way there, it reads `abil` again once and plans again. The route memory also remembered routes by PhoenixQuest only, so a new DaoLordQuest value went unnoticed for 10 minutes; it now goes by every quest flag.
- **It says why, in words.** "blocked by … (Cast: pre-0, post-702)" now reads "it casts 'pyramid 4 arch fail' on you, which takes you somewhere else (your quest flags: DaoLordQuest (134) = 8 (next step: talk to withered old man about 'ale' at Small Pyramid, Storeroom (12/1182)))".
- **Leading: the party's quest flags are checked too.** Before leading the party down a way that a quest flag decides, it asks everyone `@flags <n>`. If someone's value wouldn't get through, it doesn't go: "Can't go to 12/2085 Great Pyramid: The druid is on DaoLordQuest 8 (you're on 9) — that doesn't get through." Members who don't answer (MegaMUD) are left to it.
- **No 25 s freeze** when a Go to tries again by itself (after `who` or `abil`): that's worked out in the background now, like one you start.
- **Followers fight in the timed pyramid.** Everyone gets "time is running out", so everyone ran past monsters and nobody attacked. Only the leader runs past them now; followers fight what's on them as they go.
- **Num Lock isn't Alt.** With Num Lock on, the activity log recorded every key as "pressed Alt+…" (on Windows Tk reports Num Lock with the bit read as Alt). Only the log was wrong; shortcuts weren't affected.

## 0.8.155

- **The round clock times rounds itself and keeps doing it.** A paladin's clock said rounds were 8.2 s while the druid's said 5. Replaying a paladin's own trace (1,946 rounds, nearly all 5 s apart) through the old clock left it at 8.23 s. Once it had a length it only refined itself against its own guess, and the saved one came back after every restart. Now the length is always measured from the last 40 gaps between rounds: the shortest gap that keeps coming back is one round, a longer gap counts as a whole number of rounds (rounds nothing happened in), and the length is total time over total rounds. Starting from a paladin's 8.25 s it's back to 5.05 s within a dozen rounds. Manual fight uses the timed round too, rather than a fixed 5 s.

## 0.8.154

- **The desert waterskin actually gets used.** A paladin's log said "using the waterskin" but the game got `use Windblade` ("You don't have Windblade."), so nobody drank and the author had to by hand. The item-spell shortcut for the waterskin is `#w`, which is Windblade's. A bot `use <item>` now only becomes a shortcut when that shortcut really is the item's.
- **The party is asked about everything that would do.** Into the Scorching Desert it asks `@have waterskin` *and* `@have sunstone wristband`, and someone with either is fine. The druid, who wears the wristband, got a waterskin bought for him.
- **No more stopping dead at the shop.** Walking to the Village Store to buy that waterskin asked the party again, which replaced the errand: "then on to 12/49 Village Store". It handed the waterskin over and stopped there. The errand's own walk no longer asks again, so it carries on to where you were going.
- **Auto-join on an invite from someone with @ commands.** "A paladin has invited you to follow him." is joined straight away when a paladin has any @ permissions on this character, without waiting for the `@join` telepath (a player without MudPilot never sends one). It doesn't join twice when the `@join` follows.
- **Peruse books says `.Books have been properly perused!`** (the leading `.` works with talk set slow), not `say …`.
- **The Loops list mirrors the toolbar's Loop picker.** Both now list the same loops, grouped by the same area folders, with Peruse books under Golden Spire in each. Folders open while you search.

## 0.8.153

- **Peruse books is in the Loops list.** Search "book" or "peruse" on the Loops tab and it's there: Run (or double-click) starts it, the same as `@loop peruse books`. 0.8.152 only had it under Window and `@loop`. Up to 100 goes at the red book now, and it won't start if quest flag 134 is already 7.

## 0.8.152
- **Spell efficiency counts the mana to kill, not the mana per round.** "Spell efficiency" steps down to a weaker spell only if it kills that monster (by its HP in MME) for at least 15% less mana. A quick spell like magma blast (5 mana, 6 casts a round) stops once the monster is dead, so on a 500 HP monster it's 30 mana in one round, against 50 mana over two rounds for sphere of implosion. A PVE leader was flipping between magma blast, sphere of implosion and forked lightning on the same monsters for no real saving and less damage; now he keeps magma blast.
- **A boss whose death line makes it vanish is counted as killed.** Another character's party killed the crimson mist twice ("The crimson mist suddenly solidifies and vanishes in a shower of blood!", then 100,000 exp), but the death line took it off the room list before the exp line came in, so it never counted as a kill. The Bosses tab still said "seen alive", and the hunt swept on through the other lairs and booked another check 7 h later. The kill now goes to the monster the death line named.
- **The Scorching Desert needs a waterskin (or the sunstone wristband).** The desert's rooms leave alone whoever has drunk from a waterskin, and the wristband covers you too, but MudPilot didn't know that: a Go to into the desert set off without asking the party or fetching anything. Now a walk through the desert counts like a river: each walker needs a waterskin or the wristband, the party is asked, and a waterskin is bought (25 copper) if someone has neither. In the desert each character uses their waterskin (`use waterskin`) when they come in (unless the last one, good for 600 seconds, is still working), and again only when "You suffer in the desert heat..." shows: a waterskin has 3 uses, so none are spent on a timer. Anyone wearing the wristband doesn't drink.
- **`@status` says what it's waiting on.** Besides the walk and the room, it now says why it's resting ("meditating (mana below 60% (20%))"), any condition it has (disease, poison, held…), a message rule it's waiting to wear off, and which party member it's waiting for and how far along they are.
- **`@hunt` on its own lists the bosses being hunted:** the one it's after now (and how many lairs it has checked), then each boss ticked for hunting with its clock, or when it looks again for one it has never caught. `@hunt off` stops hunting altogether, for when you take over leading: a hunt under way ends where it is, with no walk back to the loop, and nothing due starts. `@hunt on` turns it back on. `@hunt <name>` still starts a hunt.
- **`@flags`: ask a character for its quest flags.** Telepath `@flags` for the quest flags it holds, from its last `abil` read ("read 12m ago", or "from last session"). Asking also makes it read them again, so asking a second time gives fresh ones. `@flags <name or number>` gives that one flag and MME's next step for it, e.g. `/another character @flags 134`.
- **Peruse books (Golden Spire Secret Library, 12/2248).** `@loop peruse books`, or Window → Peruse books. It walks there (turning the stand to open the door), peruses the blue book once, then the red book over and over: a failed roll ("Despite countless minutes of painstaking translation…") goes straight again, otherwise every 15 s. When the pharaoh story comes, it says `Books have been properly perused!` in the room and stops, so you can see when an AFK character is done. It stops instead if the red book "makes no sense" 3 times running (quest flag 134 not at 6, blue book not done), after 100 goes, or on `@stop`. If quest flag 134 is already 7, it says so and doesn't go.

## 0.8.151
- **`@loop` still loops after picking up a straggler.** A paladin sent `@loop rotting glade full`; another character set off for the loop's start, stopped on the way to collect a paladin and the druid, then carried on to 17/183 — and stood there, because the "then loop" part was dropped when the walk was picked up again. All three sat resting at full for 18 minutes. The walk after a pickup now keeps what it was for.
- **A trap isn't a player.** "Spikes shoot out and stab the druid viciously!" (the trap below the docks) hung another character up as "PvP: attacked by Spikes". A trap line ("… shoot out", "… fly out", "… spring up") no longer counts as anyone attacking.
- **A hunt keeps going while it fetches what the way needs.** On the crimson mist hunt, another character reached the Pier for a log raft and stood still a moment to buy it. The hunt took that as "the walk there stopped", gave up, and walked him 96 rooms back, then the raft errand walked him to the Pier again. The hunt now waits while an item errand or bank trip is running, then carries on to the lairs.
- **A hunt goes back to your loop.** `@hunt` or Hunt now while you're not looping (stopped, or on a Go to) goes back to your last loop afterwards, the way a hunt started from the loop does, rather than to the room it started from. A restart's resume note can also say `"hunt": <monster number>` with a loop: the character logs back in, regroups, hunts, then loops.
- **A restart request is always cleared when it closes.** On the druid's PC the request file, just written over the network, could still be locked when MudPilot closed for an update. The delete failed silently and the leftover file made updates wait 7 minutes for another character. It now retries for a couple of seconds and logs it if the delete still fails.

## 0.8.150
- **Finds the log raft from behind locked doors.** From the guardian golem's rooms, `@hunt crimson mist` stopped with "you need a log raft… no known place to get one". The search for where to get an item only counted places reachable with the keys you carry. Now, if nothing is in reach, it looks again through doors you can pick or bash, the same as a Go to, and finds the boatman at the Pier.
- **No cash for it? The bank first.** If buying an item keeps failing, MudPilot goes to the nearest bank (the Bank of Godfrey, next to the Pier), withdraws plenty, then plans the trip again so it buys the item on the way. Shops mark prices up, so the raft is 3 gold in MME but 15 at the boatman. Before, it stopped with "couldn't buy the log raft (enough cash?)".

## 0.8.149
- **After a hunt, the way back to the loop gets through locked doors too.** Another character reached the guardian golem's room (behind doors he picks), found it wasn't up, and stopped with "lost and no route back to the path". The loop's own way back couldn't get through the locked doors. Now he takes a Go to back to the loop's start, picking the doors, and starts the loop when he arrives, the same as Rego.

## 0.8.148
- **Hunts get through locked doors.** `@hunt` and Hunt now plan the way the same as a Go to does: through doors you can pick or bash, and with keys fetched on the way. `@hunt guardian golem` said "no route" because the golem (1/1797) is behind the green metal and large iron key doors. Another character picks them.

## 0.8.147
- **A leader back from a restart waits for members who aren't in yet.** If the invite on logging back in finds nobody ("You don't see bob here"), the loop waits for that member the same way it waits for one who dropped (up to the Party tab's wait minutes). When they enter the Realm, the leader asks where they are, goes to get them and invites them. Before, another character got back from an update ahead of a paladin, invited him once, walked his loop, and left a paladin behind.
- **Hunt now.** On the Bosses tab, pick a boss and click **Hunt now**, or telepath `@hunt <boss>` (for example `/another character @hunt crimson mist`). It goes for the boss straight away, without waiting for its respawn clock. A boss that can be in several lairs (the crimson mist has 16 round the Ancient Ruin) gets the full sweep: nearest lair next, fighting it wherever it turns up. Afterwards it goes back to its loop, or to the room it started from. A long walk to the first lair counts towards the time before the hunt gives up. If the boss isn't in any lair, it looks again one respawn later (7 hours for the mist), and keeps doing that, from the loop, until it catches the boss. From then on the boss's own respawn clock takes over. This also applies to a boss you'd ticked Hunt on that wasn't there when it was due.
- **A boss's drops get picked up, chests left.** After a boss dies where you are (on a hunt, on a loop, or Alt+R'd in), MudPilot looks at the floor and picks up the items on that boss's drop list (MME's list plus what it has seen it drop). Chests are left behind because they're heavy, and so is anything else lying there. The "after a kill send" box still sends whatever you put in it, so clear it if it says `get all`.
- **Adding the crimson mist adds the right one.** MME has two crimson mists: the 300k boss with a 7-hour regen and an 11k one with none. Track and `@hunt` now take the one with the respawn time and don't ask for minutes for the other.
- **The Bosses tab fits any window.** On a short or narrow screen (the druid's), the buttons and the Track box were pushed out of sight. The buttons now wrap onto more lines, they and the Track box stay at the bottom, the boss list takes whatever height is left, and the long settings lines are shorter (hover a checkbox for the full explanation).

## 0.8.146
- **No more 300-room detours round one lair.** A Go to still walks round a lair that would maul you, but only when the way round is at most twice as long and no more than 30 rooms extra. A paladin's Go to from Eastern Road to the Frozen Cavern is back to 28 rooms (it planned 338), and his Pier trip is 157 rooms (it planned 261).
- **A lair's danger is measured on your own HP.** It used to be the weakest member's, against the damage *you* take, so a paladin's worst visit to the Dirt Path acid beasts (17/4) flagged it against another character's HP. A healer in the party now counts against the damage you've actually taken there, too. With the druid along, the Dirt Path isn't flagged; a paladin alone still would be.
- **A Go to no longer "arrives" on a chat line.** When it asked the board where it was (`pro`), any line with a room number counted as the answer, including the echo of its own telepath. Another character's "/a paladin {walking to Dragon's Teeth Hills (2/873)}" made him think he'd arrived, and he stopped 134 rooms short without saying why. Says, telepaths, gossips and your own sent lines are now ignored.
- **Party members' stats are remembered.** Each MudPilot keeps the last level, HP, AC and damage each teammate sent, across restarts, and uses them until a newer update arrives. A teammate who restarts and says hi gets your stats again. Before, a restarted member forgot the party and judged every fight as if it were alone.

## 0.8.145
- **Meditating stops at your mana target.** It no longer also waits for HP to reach rest-until (meditating barely heals), unless HP is under your rest-below line.
- **Below your mana rest %, it rests where it is.** The "don't rest in a lair, walk up to 3 rooms on" rule no longer walks you into the next fight short of mana.
- **Rafts for a member who's too heavy.** If the hand-over comes back "Another character cannot accept your offer", the leader asks them to `@makeroom log raft` and gives it again (up to 2 more tries, then stops and tells you). `@makeroom` buys 0 at the shop first, which swaps coins for bigger ones; only if that isn't enough does it drop copper, then silver, then gold. It never drops platinum or runic coins.
- **The Stop button says "Stopped" when he isn't going anywhere.** It reads Stop only while he's walking, and Rego when there's something to resume.
- **Reads max mana when it's marked with a `*`.** The stat sheet shows `Mana: * 336/346` when gear changes your max. MudPilot couldn't read that, so after a PVE leader died and came back without his mana gear it still thought his max was 579 and rested forever before a Go to.
- **No more swarm when you have a multi spell set.** With chaos storm as the multi spell, it's the only area spell the automatic picks use: the normal pick, the "magical, can't hurt it" fallback and the "nothing hurts it, cast something to join in" cast. Low mana was what kept tipping another character onto swarm.
- **Switches back to the big spell when mana returns.** Out of mana it falls back to magic missile, and the game repeats that every round. Before, MudPilot let it keep repeating even after the mana was back, and that killed a PVE leader on the crabs. Now it switches to the spell it wants once that does at least twice the damage.

- **@comeback without a room works.** MegaMUD sends it bare, so MudPilot now asks @where. If there's no answer, it walks back along its own trail, room by room, until it sees them. A bare `/Name @comeback` you type yourself has your room added, so a MudPilot leader knows straight away.
- **@comeback and @summon invite when they get there**, if the one who called isn't still in the party.
- **A follower whose leader logged off first still rejoins that leader after a restart.** In the 0.8.144 rollout, another character closed a few seconds before a paladin, so a paladin came back thinking he had no leader and was left behind.
- **Boss hunt sweeps roaming bosses.** A boss that can spawn in more than one lair (the crimson mist, any of 16 round the Ancient Ruin) is hunted by checking all of its lairs: where it was last killed first, then nearest next. MudPilot takes a quick look in each and fights it wherever it shows. It only gives up for that spawn after the whole round. Bosses with a single room work as before.
- **Nuke stays off; Combat and Heal come back on.** Arriving at a Go to used to switch Nuke back on along with Combat, Rest and Heal, so another character's Nuke came back after every Go to. Now Nuke is never switched on by itself. Combat, Heal and Rest still come on when a Go to arrives, and now also whenever a loop starts, even if you had them off on the way there.
- **Best spots doesn't bog MudPilot down.** The search (and Best case) runs at low priority and takes short pauses, so the game, the walk and the window keep getting their turn. Opening Best spots again within 30 minutes, with the same party, shows the last search straight away; "Search again" refreshes it.
- **Magical monsters: your multi spell first.** When single-target spells can't hit a monster and your multi spell can, it's used (chaos storm) rather than whatever rates highest (swarm).

## 0.8.144

- **Curses and boss spells stay out of normal fights.** Spells that sit on a monster for rounds (acid rain, burning aura) are curses, so MudPilot no longer picks them as attacks; another character had been casting acid rain on blood skeletons and missing the kills. Acid tempest is only picked when a boss is in the room. If you set one of these as your own spell for a monster, MudPilot still casts it.

## 0.8.143

- **Goto: your last 5 at the top.** The Goto window opens with a "Recent" folder: the last five places you went to (from Goto or the map) and loops you ran, newest first.
- **Rego with Hands off on now goes.** A paladin had Hands off switched on during the wheel trap, so Rego started the walk but nothing could go out and he stood there. Clicking Rego now switches Hands off off and says so in the log. A walk started any other way while Hands off is on says on the bottom bar that nothing will move until you switch it off.

## 0.8.142

- **The party searches too, and up to 20 tries.** A paladin (a half-ogre) searched for 10/275's hidden exit north 8 times, found nothing, and walked all the way back round through the Blackwood Forest, though the exit is there. Now, after 3 misses, the party's MudPilots in the room are asked to search with him (`@do search north` ×4 each, again every 20 s). MudPilot looks every few seconds, and as soon as anyone has found it, he walks through. He keeps searching himself up to **20** times (was 8).
- **Only then does it go round, and say why.** If the whole party has searched and nobody found it, the exit counts as a wall for 24 hours, saved to disk, so the next Go to doesn't climb up to it again. Searching alone, it's only avoided for 30 minutes as before. The bottom bar shows "Went round: searched north 20 times and found nothing…" in orange while it walks the long way.
- **@wait says why.** A follower's MudPilot now sends `@wait (confused)`, `@wait (meditating)`, `@wait (blind)` and so on, and says it again every minute while the reason lasts. The leader keeps the reason and shows it on the bottom bar, in `@status` and in the rest reason ("The druid @wait: confused"). A bare `@wait` from MegaMUD shows "no reason given" with that member's HP and mana from `par`.
- **Letting go of a stuck @wait.** Typing `@ok` in any form on the leader (`.@ok`, `.@do .@ok`, `.@party .@ok`, `/name @ok`) lets every @wait go. Followers now do `@do .@ok` and `@party .@ok`; `@ok` is the one @command an @do may pass on, and any party member may ask for it. A @wait that isn't said again within 2 minutes (was 5) is dropped. A real one comes back within a minute, so nothing is lost. A topped-up HP bar no longer ends a "confused" or "blind" wait.
- **A locked door that's the only way: bash it.** A paladin went to the Darkwood tree house (1/2305). The door west of 1/2304 (`[6 picklocks/strength]`) was locked. His strength hadn't been read yet, so he counted himself too weak and sent `open west` about 20 times while waiting for the druid and another character to bash it. They were never asked. Then he "went round" into a false "MME's map has no way into that area". Now unknown strength isn't "too weak", and he bashes it himself unless a stronger MudPilot was actually asked. When the door is the only way there, it isn't skipped; he keeps bashing (up to 40 more tries) instead of stopping.
- **Doors nobody can bash.** At the prismatic dragon's door (3/592 down, `[201 picklocks/strength]`), MudPilot no longer asks party members to bash a door their strength can't open. If your own strength isn't known yet it sends `st` first, and it doesn't bash a door that's beyond you and the whole party.

## 0.8.141

- **Someone clearing the loop just ahead: catch them up, never wait for them.** When two lairs in a few minutes are empty and the same other player was just in them, MudPilot used to stop and rest for up to 4 minutes to let them come round, then go on ahead of them. Another character did that for Plusone on the Overgrown Trail: Plusone never came round, and that lap took 5.8 minutes at 163k/hr. Now it always keeps going and skips refill waits until it has caught them up (up to the same 240 s), then shares their rooms. On a small loop that's a lap or two, and with your area spell taking most of each room, they're left with a quarter of the exp. The option is the same checkbox (Paths → lair pacing, "Someone clearing the lairs just ahead of me"), so no setting changed; only what it does.

## 0.8.140

- **Walking, `par` waits for a fight.** A `par` sent just before a move held the next room back: Another character's moves took 1.87 s with one and 1.74 s without, on 43% of steps. That was the whole difference from MegaMUD's step time (1.82 s against 1.75 s, about 12k exp/hr for the Overgrown Trail party). Nobody gets hurt between fights, so while walking with a party MudPilot now checks `par` once combat is engaged, then every 5 s (your setting) during a long fight. Out of combat it only sends one a minute, to catch poison and the like. Standing still, resting or waiting, it checks every 5 s as before. No setting changed.
- **A restart can't pick up an old Go to.** Starting any walk now drops a reconnect plan left over from an earlier relog. Another character came back from a restart and sent the party to 8/493, then on a key errand through the Dark-elf Prison, instead of carrying on with the loop it had been started on.

## 0.8.139

- **Coming back in after a low-HP hang-up doesn't hang up again.** Reconnecting, the hang-up check judged the HP it still had from before the hang-up (full), armed itself, and the first real prompt (38/208) hung up straight away — another character, back in an empty room and taking no damage, hung up again in a second. Now nothing's decided until the first HP prompt after logging in: back in under the line, it stays (and re-arms once HP is back over it); falling another 10% still hangs up.
- **The spell tuner stops costing kills.** It tries a party caster on a weaker spell to save mana, then judges it — after 6 kills of that monster, however long that took. The druid's trial on blood skeletons ran 28 minutes with kills at 3.5 s against 1.3 s. Now a trial that's clearly slower after 2 kills is called off there; a weaker spell is kept only if kills are within 15% (+0.3 s, was +1 s — at 1.3 s kills that let 2.5 s through); and one that lost isn't tried again for 6 hours (was 30 minutes).

## 0.8.138

- **Leading, the party walks as fast as MegaMUD's.** Every time our own followers walked in behind us ("A paladin walks into the room…"), MudPilot looked at the room again and waited for it before the next step — about a third of a second, every step. Another character leading the Overgrown Trail on MudPilot took 2.2 s a step against MegaMUD's 1.75 s: 698 rooms an hour against 1,177, and 284k/hr against 426k for the party. Party members arriving no longer cause a look; monsters and other players still do.

- **No more attack-spell loop.** Re-sending an attack spell (attack last re-attacks when someone joins the fight) makes the game print *Combat Off* then *Combat Engaged*. MudPilot took that *Combat Off* for the end of the fight and sent the spell again — which toggled it again: Another character sent `swar` 5 times for one bat. A *Combat Off* right after our own attack went out is now just the toggle; the fight carries on.
- **No casting into an empty room after a kill.** Right after something dies the monster list is from before the kill; MudPilot cast the area spell off it ("Your spell has no effect in this room!", 192 times in one of another character's runs). It now waits for the room to be shown again first.

- **Disband means disband for a minute.** Breaking a party up so someone else can lead used to be a race against auto-invite: the old leader invited everyone straight back. Now, after a disband you meant (typed by you, or a friend's `@do disband`), that character sends no automatic invites for 60 seconds, so the party can re-form under someone else. That covers invite-if-seen, re-invite after a reconnect, and comeback and rejoin invites. Invites you type, and an `@invite` someone asks for, still go. MudPilot's own disbands (to join someone) don't start the pause. MegaMUD's `@do disband party` works for this, and so does the new **`@disband`**.
- **Send a path or loop to another MudPilot.** Paths tab → right-click a path → **Send to a party member…**. It goes by telepath (the game is the only link between your PCs): the name, start room, every step, and the commands on the way (search, dig, levers). It's split into short pieces numbered "2/5" and so on, each short enough not to wrap. The other MudPilot builds the loop only when the last piece is in, checks it against its own map, saves it in a "Shared" folder, and answers `{got loop 'name' - 42 steps}`. It's only taken from someone in their party or allowed to move them. The pieces are party-sync traffic, so they stay out of the conversation box.
- **Conversation box: your answers, not the chatter.** 0.8.137 showed every @command and bot answer, including the MudPilots' own traffic: spell-tuning reports every fight (`@mpsync sk …`), the handshake (`@mpsync hi/me`, `{mpsync ok}`), `@rego`, `@invite`, `{AFK}`. That's hidden again by default. What you ask always shows, along with the answers: `/Name @exp` by telepath, and now `.@level` said to the room too, with everyone's "(to you)" answers. View → "@ commands / bot answers" still shows everything.

## 0.8.137

- **@ answers in the conversation box.** `@level`, `@exp`, `@status` and the rest, and the bots' `{answers}`, now show in the conversation box, so they don't scroll away on the game screen. This is on for existing profiles too. View → "@ commands / bot answers" turns it off.
- **Party sync keeps the leader up to date.** Each MudPilot tells its leader its strength, picklocks and Traps skill. It used to say so only once a session, before 'st' had been read, so the numbers could be blank. Now it says it again when they change or turn up.
- **Door help: pickers pick.** When the leader asks the party for help with a door, a member with the picklocks for it (but not the strength) is asked to pick it, not bash it.

## 0.8.136

- **Lair pacing is off.** Waiting for the next lair to refill was costing far more than it gained: A PVE follower spent about 4½ hours of Oct 31 standing at sentry lairs that would have been full by the next lap. It's switched off in the code, whatever each profile's setting says, until we come back to it.
- **A party member is never "another scripter".** Right after a restart the mage said "Letting the druid come round" and waited for his own partner: the party list was empty for a moment, so the druid counted as a stranger clearing the lairs ahead. Friends are skipped now: anyone in the party now or in the last half hour, MudPilot partners, and your friends and remote-control list.

## 0.8.135

- **In the fight even when you can't hurt it.** Blood skeletons are magical and have spell immunity 20, so nothing another character has (swarm is level 12) can damage them. Now:
  - If a spell would hurt the monster but you lack the mana, MudPilot casts it anyway.
  - If nothing would hurt it and you're in a party, it casts a spell anyway so you're in the fight and get your share of the kill: the spell you set to 0 mana first, then an area spell, then the cheapest. Alone, it doesn't waste the round.
  - Your own mana cost (Game Data → Spells) no longer gets lost when the game's spell list names the real cost.
- **Draw a loop on the map with the number pad.** On the Map window, click a room (or start from yours), click ● Record Loop (or Record Path), and walk a pen round the map with the number pad: 8 n, 2 s, 4 w, 6 e, 7/9/1/3 the diagonals, 0 up, . down, Backspace undoes. Nothing is sent to the game, so there's no waiting for fights or rests. Come back to the start and click ■ Stop / Save to name it, and it's a loop like any other.
- **The number pad walks from any MudPilot window** (not just the main one), except while you're typing in a box.

## 0.8.134

- **No more lost rounds after a bless.** A bless cast mid-fight (skin, star…) stops the attack spell the game was repeating, but MudPilot thought it was still going. Another character stood there being hit, "No attack of ours for 8–15 s while being hit", 188 times in one day. The attack now goes straight back in after the bless, as it already does after a heal.
- **Lair pacing uses your real lap time.** The sentries fix judged a lap at about 5 s a room. Another character's real laps took 0.8–1.5 min with the fights, so he still stopped at every sentry lair, and his rate fell from 332k/hr to 163k/hr. Pacing now goes by how long your recent laps actually took.
- **@goto by name, no room numbers.** `@goto bank of godfrey`, `@goto tree house`: the Goto list's names (your Rooms.md places, path ends, MME's shops and NPCs) are checked first, then room names and monsters as before. One place goes there, and the same name in several rooms goes to the nearest. Several different places get a reply listing them so you can say which. The Goto window still shows the numbers.
- **Alignment gates know your alignment.** A paladin (Good) got "No walkable route — blocked by the Temple Foyer (Alignment: Saint to Seedy)". MudPilot learns alignments from `who`, but it skipped your own line, so it never knew yours and every alignment gate looked shut. It now reads your own line (a blank one is Neutral). When a route is blocked only by an alignment gate and your alignment isn't known, it sends `who` and tries the route again.
- **The dragon key, made automatically.** The Iceforge needs a dragon key, and it isn't a quest item: you put a white, black, green, blue and red fang in the slot at the Unholy Temple (3/606) with the room clear. MudPilot now reads recipes like this from MME. When a walk needs the key it:
  1. Asks the party for the key, then for each fang. Anyone who has one hands it over.
  2. Farms the rest by looping the dragon serpent lairs and the prismatic dragon's room (3/560, 586, 588, 591, 593, 594, 595), fighting everything and picking the fangs up.
  3. Clears the Unholy Temple, puts the fangs in the slot in order, and takes the key.
  4. Carries on to where you were going.
  If the key turns up along the way, the farming stops. After 45 minutes without a fang, it stops and says so.
- **The bottom bar says why it isn't going.** When MudPilot won't do what you asked ("Not walking … you need a dragon key"), the full reason now shows in orange on the bottom bar until you ask for something else. Before, it was cut off after 26 characters.
- **A key nobody knows where to get: ask the party first.** A paladin's Go to the Iceforge stopped at "can't fetch dragon key automatically", because MME lists nowhere to get one, without asking anyone. Now MudPilot asks the party with @have. Whoever has one is asked to hand it over and the walk carries on. If nobody has one, it stops and says so.
- **"Waiting for another character" doesn't linger.** The status bar kept showing the leader's old wait for a member to rest up long after the walk had stopped. Stopping clears it, and it only shows while walking.
- **@status says what it's waiting for.** A paladin sat waiting for another character to rest up, and @status didn't say so. It now names the wait: a member resting up (with their HP and mana), someone joining, a lair refilling, another scripter, a door, or a trap being disarmed.
- **Whose party window is it?** Several MudPilots' party windows can be open on one screen, and the mage's sat over a paladin's looking like a paladin's party. The window's title and footer now name the character ("Party (a paladin)", "A paladin's party · 3 in party").
- **The party's trap-disarmer does the traps.** Each MudPilot now reads its Traps skill from 'st' and shares it over party sync. At a trapped exit, if a party member standing in the room is better at traps than the leader, the leader sends them "@do disarm trap <dir>". They disarm it and report back ("{trap north disarmed}" or "not disarmed"), and the leader waits for that before walking on. A failure gets another try, then the party goes through, the same rule as disarming it yourself. MME doesn't list how hard each trap is, so "better" means the higher Traps skill.
- **@have checks the pack first when it may have changed.** A paladin gave the druid a log raft, asked "@have log raft", and got "no": The druid answered from the inventory he'd read before the raft arrived. So a paladin bought and handed out another, twice for each of them. Now, if anything has come or gone since the last inventory look (handed over, picked up, bought, given, dropped), MudPilot reads it again before answering.
- **@have answers the same everywhere.** Another character said "{yes: 2}" where the druid said "{yes: 2 log raft}", because his inventory listing had wrapped between "2" and "log raft". Wrapped lines are joined now, so both say "yes: 2 log raft".
- **Room search on the map window, labelled.** The pop-up map's search box was marked only with a 🔍 icon. It's now labelled "Find room". Type "17 1626", "17/1626", a room name, a place or a monster and press Enter: the map shows the room without walking. Double-click it (or the Go to button) to walk there.
- **Never walks into a closed gate or door.** A paladin's Go to the Tree House went through the Slum Street Rusted Gate (1/1169 east), which nobody can pick or bash, and sent "e" into "The gate is closed!" about 80 times. Doors that nothing opens now cost 60 steps in planning, so routes go round them when there's any other way (the Great Pyramid's timed doors still work). And MudPilot never walks into a door shown closed until the game says it opened: it tries "open" (or pick or bash), and after about 2 minutes it goes round or stops and says why.
- **Game Data → Spells: click a spell to see what it does.** Level, mana, what it targets, damage or strength at your level, how long it lasts, what resists it, its effects, and where it's learned.
- **Your own mana cost per spell.** Select a spell and click "Set mana cost…" (or double-click it). Power-levelling: set a little character's spell to 0 and it casts anyway, so it engages and earns its share even though the spell never goes off. "MME's cost" puts it back, and a * in the Mana column marks your own costs.

## 0.8.133

- **Friendly fire: no more false hang-ups.** 0.8.131 and 0.8.132 hung the mage, the druid and a paladin up on each other. Every case was a false alarm: a party member's area spell ("moves to attack everyone in the room") or a heal ("The druid casts greater mend on you, healing 26 damage!" — the word "damage" is in a heal). From a party member, only "moves to attack you" or a hit on you "for N damage" that isn't a heal counts now. A stranger healing or curing you no longer counts as an attack either. Checked against every line of tonight's traces (about 218,000): no false hang-ups.

## 0.8.132

- **Fix: a party member's area spell isn't friendly fire.** 0.8.131 hung up on "The druid moves to attack everyone in the room.", which is his area spell and never hits the party. The mage and the druid hung each other up. Only an attack aimed at you counts now.
- **Someone else scripting your loop.** Sharing rooms with them is fine, since your area spell takes most of each room. What costs you is trailing them into lairs they cleared a moment ago. MudPilot now notes where other players are seen. When a lair that should be full is empty and one of them was just in it, twice within 5 minutes while you lead a loop:
  - **Just ahead** (they were there under a minute ago): no lair-pacing stops until you catch up and share their rooms.
  - **Further ahead:** rest until they come round to you (up to 4 min, Settings → Health → Lairs), then carry on ahead of them.
  Nothing changes when they're behind you or in the room with you, and party members never count.
- **Reset session stats, where you can see it.** The Session statistics window's reset button was at the very bottom, under a list that fills the window, so it was easy to miss. It's now first on a bar at the top ("Reset session stats", with Exp chart and Rest log). It resets everything the window shows, and so does @reset.

## 0.8.131

- **Auto-get in Game Data → Items, like MegaMUD.** Select items (Ctrl/Shift for several) and click Auto-get, Auto-get up to… (pick up until you have N), Never get, or Normal. Double-click toggles auto-get. A Get column shows each item's setting, and typing "auto" in Find lists the items you auto-get. It's the same list as Settings → Loot → Item rules. Right-clicking an item on the game screen also offers "Always pick up …".
- **Full means full.** At 100% encumbrance (another character: 3024/3024) MudPilot kept trying every pile of gold ("picked up 0 gold crown"). It now leaves coins alone until there's room again.
- **Pick the lock first.** If your picklocks cover what a door needs (e.g. "[41 picklocks/strength]" and you have 60), MudPilot picks it first: before using a key and before bashing. A PVE leader bashed doors it could pick, even with Pick locks ticked.
- Right-clicking a player on the game screen can now mark them **Friend**.
- **Friendly fire hangs up, and nothing else changes.** If someone in your party attacks you, MudPilot hangs up, like any other PvP hit (NoHang still overrides it). They stay a friend and keep their @ permissions: in a party it's nearly always an accident.
- **Friend in Game Data means friend.** A player marked Friend in Game Data → Players is never a PvP target, whatever they were before.

## 0.8.130

- **Never attacks its own party leader.** When another character reconnected, the party reshuffled and for a moment the druid wasn't on a paladin's party list. "The druid casts greater healing on another character!" was then read as the druid attacking another character, and a paladin went after the druid ("PvP: attacking the druid"). Now a cast only counts as an attack when it does damage, and MudPilot never picks a PvP fight with a friend: anyone in the party now or in the last half hour, your leader, a MudPilot partner, or anyone on your PvP friends or remote-control list. A target that turns out to be a friend is dropped.

## 0.8.129

- **Attack last answers everyone.** Re-attacks were spaced 1.5 s apart, so when another character joined a second after a paladin, the druid never answered him and wasn't the last to attack for about half the kills. Now every member who joins gets an answer straight away — but at most 5 re-attacks in any one round, so two characters that both have attack last on can't keep answering each other. And the *Combat Off* / *Combat Engaged* a re-attack shows is no longer taken as the fight ending (it was clearing who had already been answered).
- **No lair pacing where you lap faster than the regen.** In the dark-elf sentries (about a 30 s regen, 10 rooms at about a round each) every lair is full again by the next lap, but MudPilot kept stopping because the next lair "refills in 7 s". It now paces only when a lap is shorter than the lair's regen.
- **Lair pacing back as it was.** 0.8.128 only paced when you were below your rest settings; that walks you into a lair before it has refilled, and its spawn is lost for the lap. Waiting is time you spend anyway, so it meditates through it again (unless you're full).

## 0.8.128

- **Attack last means attack, then attack again.** The druid: "it's waiting for others to attack first — I want it to attack immediately, then attack again if someone attacks after me." Attack last no longer holds the attack back: it attacks at once, and when a party member joins the fight after it ("Another character moves to attack …"), it sends its attack again — once per member per fight — so it's the last to attack and the monster stays on it. (The "wait up to" setting is gone.)
- **No meditating for a lair when you're nearly full.** Waiting for the next lair to refill sat the druid down to meditate at 93% mana. Lair pacing now only stops you when you're below your rest settings anyway (Rest below HP % / MA %); otherwise it walks on.

## 0.8.127

- **No more invite and @where spam.** Waiting to rejoin its leader (after a restart or the leader coming back), a follower asked '@invite' every 15 s even when the leader was a map away — a paladin, dead in the temple, asked the druid over and over and got "not inviting yet: you're not in my room" each time, plus an @where every minute. Now it asks for an invite only when the leader is in its room (straight away, then at most every 30 s), and asks @where at most every 3 minutes — and not at all while it can't walk to them (dead, or Hands off).

## 0.8.126

- **A power cut can't lose your login any more.** `app.json` (which profile to open) was rewritten on every settings save, straight onto the disk; a power cut on the druid's PC left it as 25 zero bytes, MudPilot opened a blank Default profile — no login, no password, no realm or MajorMUD answers. Now it's only written when the profile changes, and like the profile itself it goes to a temp file, is flushed to the disk and swapped in — the old file or the new one, never nothing. And if it's ever unreadable, MudPilot opens the profile you saved most recently (with a login) instead of Default.

## 0.8.125

- **The Conversations box opens at a proper size.** It opened squeezed to a couple of lines over a huge map, every time: the split was set 0.3 s after start (while the window was still sizing itself) and saved on every close, restarts and minimised windows included — profiles had kept 14%. Now Conversations get 40% and the map 60% by default, the split is applied again while the window settles, it's only remembered when you drag it yourself, and it never opens below 30%. Saves under 30% move to 40% once.

## 0.8.124

- **A leader doesn't go looking for a member who's restarting.** A member that @stops the leader and logs off (a restart) comes back to the same room, so the leader stays put for them (up to 15 minutes, or until they follow again). The PVE leader used to set off to find another character; a paladin then logged back in where the party had been, walked alone through the dark elves to find it, and hung up on low HP.

## 0.8.123

- **A restart that can't connect keeps trying.** Opening by itself (a restart, auto-connect), a failed first connect showed a "Couldn't connect" box and stopped there — a paladin sat logged out after a restart. Now it's logged and retried every 60 s like a dropped line. Connecting by hand still shows the box.

## 0.8.122

- **A follower's restart doesn't strand the party in a lair room.** Restarting, a follower asked its leader to @stop first and then waited to be out of the (PvP) lair room — which the stopped party never left, so it stood there the full 6 minutes. Now it waits for the safe moment first, then asks the leader to @stop and closes 2 s later. And the PvP lair-room wait only applies while walking: standing still, it would never leave the room.
- **A called-off comeback trip doesn't replace the loop.** Stopped by a member's @stop, the leader set off to find them; when they came back the trip was called off — and Rego then carried on with that little trip instead of the loop (the party the mage stood idle at 17/1630). Rego now carries on with what it had before the search.

## 0.8.121

- **The leader doesn't stand while the healer tops someone up.** Settings → Party "wait if members below HP %" was 80% and, once waiting, held until they were back to 90% — the healer's minor-heal line, which is there to heal on the move. Now it's **70% by default**, and the walk carries on as soon as they're back over that line ("…until they're back to HP %": 0 = the line). @wait always holds. Saves still on the old 80/90 move to 70/0; your own numbers stay.

## 0.8.120

- **No more invite circle.** In the Ancient Ruin, the druid and a paladin each waited for the other to invite them: @invite both ways every 15 s, invites sent to a paladin from rooms away, and 18 disband/joins in one second. Now: @invite is answered only when they're in your room; someone asking you for an invite isn't your leader, so you stop waiting for theirs; "invite if seen" invites once as they show up, not every minute while they stand there; and "disband your own party first" gets one disband, not a burst.
- **Stop ends the chase.** After a paladin's @summon and a Stop, the druid set off for a paladin again in the same second (the rejoin), and again a minute later. Your Stop now ends all of it: comeback, rejoin, and going after anyone. For a minute after, someone walking off isn't chased either.
- **Corpse gear goes back on, even the first time.** The druid recovered his corpse and wore none of it for a couple of hours: MudPilot puts back what it remembers you wearing, and it hadn't seen him dressed since the update, so it remembered nothing. With nothing remembered, it now wears the armour that came out of the corpse (not weapons).
- **A party member who's strong enough bashes the door.** The chrome key door in the Ancient Ruin is bashable, but not on the leader's strength. MudPilots in the party now share their strength and picklocks; if someone in the party can bash or pick a door, the leader plans through it and asks them to bash it (only them), trying the door himself instead of bashing it for nothing. If they aren't in the room, it says so and waits for them.
- **Attack last, every fight.** The party opened on the first monster in a room, then the druid opened every next one himself (their attack on the first one still counted). Each fight now waits for the party again, and "A paladin moves to attack …" counts as them starting.
- **Serenity (nity) stopped recasting every 15 s.** Its start line had been learned as "Dark Corridor" (a room name), so the effects list never showed it up. Bless start lines now come from the Messages file (like the end lines), and a room name is never learned as one. Mana-regen blesses are kept up all the time, not just when mana's low.
- **Sleep at the end of the round.** Sleep only lasts until the round goes, so cast early it does nothing. Spells listed under Settings → Attack spells → *Cast late in the round* (default `slep`) are held for the last 2 s of the round.
- **Conversation text size:** − and + buttons right above Find Next.
- **Bash harder, and together.** A bashable door gets up to 20 bashes before MudPilot gives up (it was 3 — the Dark Passageway's door down, 8/433, '41 strength', 'won't open' after three unlucky rolls). Old saves still on 3 move to 20; your own number stays. Leading, the party's MudPilots standing in the room are asked to bash it too (4 each, every 20 s) — Settings switch `party_bash_help`.
- **Planning a route doesn't stutter the window.** Go to plans in the background, but the planner hogged Python's lock — the window still caught up in jerks. It now steps aside every few milliseconds (worst window gap while planning: 42 ms → 20 ms).
- **Short freezes are recorded.** The window-freeze log now also catches 1–8 s stalls (once per 30 s, no message), so a 2-second hitch on the druid's PC shows exactly what held it up.
- **The leader waits for everyone it invited.** "A paladin started to follow you." is the game saying they joined — that's what MudPilot goes by now (no 'par' needed). Until everyone invited has started to follow, the walk waits ("Waiting for a paladin to join", up to 40 s, @join resent as before) — a member who lagged out isn't left behind. And no @join is sent to someone already following.
- **Reconnect every 60 s, for as long as MudPilot is open.** After a dropped line (an internet outage, a board restart) MudPilot used to retry after 20 s, then 40, 80, 160, and every 5 minutes after that — when the author's internet came back after 20 minutes, the PVE characters sat out another few minutes waiting for the next try. Now it's every 60 s, no back-off, until you close it; it logs straight in and carries on with the loop as before. Old saves still on the 20 s default move to 60 (`reconnect_delay`).
- **Joining a party stops your own walk.** A paladin joined the druid's party with a Go to still running and ran off on it. "You are now following …" now stops any Go to or loop of your own, and while you're following someone, Rego (yours or their @rego) won't start a trip or old loop of your own — the leader walks.

## 0.8.119

- **@join just joins.** No "{joining the druid}" telepath back — it joins and checks the party (`par`).
- **A follower stops when it finds its leader.** A paladin walked into the druid on the way to where the druid had said he was, got the invite — and walked on past him. Walking to someone and they're right here: stop.
- **The leader checks the party when someone joins** — a `par`, and the walk waits a moment for it, before running off.
- **Followers don't start a party of their own after a restart.** A paladin came back and invited the druid (its leader) — which made a paladin a party leader, so every 'join the druid' got "You must disband your own party first!" and the two kept inviting each other. A follower's restart now gathers nobody, MudPilot never invites the leader it follows, and "disband your own party first" after a join → disband, then join.

## 0.8.118

- **@party go hole takes the whole party through.** The druid said '@party go hole' and went; a paladin and another character stood still (a follower's @party only sent 'par'), the party broke, they sent '@comeback 2/1306' and the druid walked back down for them. Now a follower does the command its leader @party's (never an @command — same rule as @do), and for 20 s after, the party breaking is expected: nobody sends or acts on @comeback. On the other side they ask to be invited back and rejoin.
- **Item blesses swap the weapon.** A paladin's corrosion bless sends 'use longsword' — with the longbow out: "You do not have shimmering longsword equipped." It now equips the longsword, uses it, and puts the longbow back (as '#sl' does).
- **A dry way when the party has no raft.** Rafts are heavy and the followers usually don't carry one: with a party, a Go to goes round the water — up to about twice as far — instead of across it, even if you have a raft yourself.
- **PvP: a restart doesn't log you out in a lair room.** It waits (up to 6 min) till the walk is out of a regen room.

- **A follower doesn't walk off on its own after a restart.** The mage came back while the druid lay dead in the temple, couldn't get to him (the temple's alignment gate), and went off looping the Glades solo. What a follower was walking now waits until it's back in its leader's party; never back in → it stays put and Rego carries on when you say.
- **After a death MudPilot never walks by itself.** No rejoin, comeback, errand, Rego or resuming a loop — back to the gear naked and solo it just dies again. It stays put ("Died — waiting for you"), even through a restart, until someone starts a walk: you (Go to, Loop, Rego in the window) or a friend's @goto / @summon / @comeback / @loop / @rego.
- **Corpse recovered → the floor too.** On PvP some of your things land outside the corpse every time; nearly everything on the floor of the corpse room is yours. After "You have recovered the corpse of …" MudPilot looks, picks up everything on the floor except copper farthings and silver nobles, then reads the pack and puts your gear back on.
- **@do never passes an @command on.** `@do /a paladin @goto …`, `@do say @rego`, `@do .@stop` and the like are refused (as MegaMUD does): otherwise anyone a friend trusts — an enemy you happen to share a friend with — could steer everyone who trusts that friend. Ordinary @do (go portal, eq, use, tel …) works as before.
- **Room numbers with a space:** `@goto 17 1626` and `@comeback 17 1626` (also `17,1626`, `map 17 room 1626`, and `17/1626` as before).
- **@death** — the last 3 deaths, from the 'Recent Deaths' rows at the bottom of `pro`: when, what killed it, and where ("10/20/2026 6:20 AM grimhound at Swamp of Tharollok, Small Path (13/2925) | …").

## 0.8.117

- **Go to the dark-elf prison with a low-level party.** The druid with a paladin (15) and another character (20): "the only way is through the Negative Power Plane — members of the party aren't big enough". Not true — there's a way on their level through the Black Steel Gate (the gate key, or a bash), but the 'too small' check ran before the way with keys was tried. Now the way with keys comes first; 'too small' only when there really is no way on the party's level.

## 0.8.116

- **Spell efficiency doesn't wander down to the weakest spell.** On purple worms the druid (set to let MudPilot decide) went soul rip → soulstrike → divine fury → god's wrath → holy force → godstrike, each 'barely slower' than the one before. Now a weaker spell is kept only if kills stay within 15% of the strongest spell's, and never more than two spells below it.
- **Attack last waits in every room.** Walking from one worm room into the next, the last room's fight still counted — the druid opened the new fight himself. Each room now has its own wait for the party.

- **A follower back with its leader has nothing left over to Rego.** After a restart a paladin and another character walked to the druid, rejoined — and still showed "Stopped — Rego carries on to 1/2342": an @rego would have sent them back to where the druid had been. Cleared once they're back in the party.

## 0.8.115

- **Spells that can actually hurt a magical monster.** The prismatic dragon is "Magical 2" in MME: only single-target spells of level 20+ (10 × its magic) hurt it, area spells always do. Another character cast vine strike and stonestrike at the serpents and never touched the dragon, with blaze (level 20) in his book. Now every spell choice skips spells that can't hurt the target — the scripted spell, your spell for that monster, the opener, the automatic pick — and when none of yours can, MudPilot casts the best one you know that can (area spells included) and says so in the log.
- **Biggest threat first.** In the dragon's arena every serpent died before the dragon. With more than one monster, MudPilot now attacks the one worth the most exp first (Settings → Party → Priority → "Biggest threat first", on by default; "Attack which monster" counts from it).

## 0.8.114

- **Route planning is about 100× faster, and remembered.** Go to Witch's Cave from the Blue Tower took minutes on the druid's PC (the window stuck at the boatman and right after logging in): finding where to get a log raft planned a separate route to every shop and lair room that has one (391 searches), and the danger check asked the party for everyone's HP for every exit looked at (8 million times). Now two searches cover every candidate, the danger check works its key out once every 2 s, and a route is remembered for 10 minutes — the same Go to again takes 0.03 s instead of 1.6 s. Forgotten when the map or you change (a learned way, a wall, a door that wouldn't open, quest flags).
- **Still fights, heals and runs while it plans.** Only walking and new Go tos wait for "Calculating route — one moment please…" (the author: locking up like that in PvP is dangerous).
- **'go hole' in the wrong room — fixed.** Five Dragon's Teeth Hills rooms look exactly like 2/487, where the hole is; a walk that drifted onto one (2/193) typed 'go hole' over and over ("Your command had no effect."). Now: before a room's own command (go hole, go path…) in a room that looks like others, MudPilot checks the room number with `pro` first; and "Your command had no effect." right after a path's step means "not where the path thinks" — it checks where it is and plans from there. Walked through the hole on the practice server from five rooms, including the drifted case.
- **A stopped Go to survives a restart, and @rego carries on with it.** The druid was stopped on the way to the Bank of Godfrey by a follower's @stop, restarted, and sat 'Idle' — nothing to Rego, @rego found 'nothing to resume'. The stopped Go to is kept, Rego / @rego carries on to it, and the status says why it's parked: "Stopped (a paladin's @stop) — Rego carries on to 1/297" (and @status says it too).
- **A restart during a rejoin carries it on** (a follower still on its way back to its leader).
- **The leader never walks off without a lost member.** Another character dropped out of the party; the druid went where another character said he was, didn't find him, and 20 s later carried on to the Bank of Godfrey without him. Now: invited and still not back → ask `@where` again (3 times), then stop and wait ("Stopped: lost another character… Rego carries on without them").
- **@where and @comeback send the right room number.** Another character said 8/847 from 8/16 — a look-alike Hilltop Fortress courtyard. In a room that looks like others, a member checks the board's room number (`pro`) before answering `@where` or asking its leader to `@comeback`.

## 0.8.113

- **A follower back from a restart walks to its leader before asking to rejoin.** 'invite' only works in the same room — a paladin and another character logged back in at 8/899 with the druid at 8/16 and asked for an @invite 22 times ("You don't see bob here."). Now: leader not in the room → `@where`, walk there, then `@invite` and `@rego`.

## 0.8.112

- **Random drops: the Warped Asylum and the Caves of Chaos.** Exits that drop you in a random room of a range — the asylum (anywhere in 9/1183–1206, the cells' corridors into a random north cell), the uninvited Ancient Darkwood portal at quest stage 4 (anywhere in the Caves of Chaos) — can now be routed through when there's no other way. The walk takes the drop, finds out where it landed and plans on; in the asylum that's the author's "n, s, n, s… until we see the old man" (5 drops on the practice server). Landing somewhere else in the range isn't counted as being knocked off the path. Every other route is planned exactly as before.
- **Phoenix feather quest simulation** (`tests/sim_phoenix.py`): every leg planned for a party whose lowest member is level 15 — no vortex (they need level 20+), the old man and the shadow guard now reachable.

## 0.8.111

- **Party window: a green ✓ after everyone running MudPilot** (you, and anyone whose party sync has been heard).
- **Buttons and levers done once each, in the right room.** MME lists some steps twice (the scorpion temple's 'push onyx', the Graveyard's 'push button' from both sides) — doing one twice resets the sequence, so each step is done once, from the exit's own room when there's a choice: Go to the Mausoleum Entrance and the Temple Colonnade now get there. A door opened by a lever in another room (the Black Fortress gatehouse: the lever's in the hidden room to the south) gets the walk there and back, instead of pulling at nothing in the gatehouse.
- **A follower whose leader comes back asks to rejoin.** When the leader you follow drops and comes back into the realm, MudPilot telepaths `/Leader @invite` at once (every 15 s, up to 5 minutes), joins on their invite and then sends `@rego` — a paladin stood in the druid's room for 8 minutes waiting to be invited.
- **Bash-only doors are walked through.** MME lists some doors with a key that doesn't exist ("Key: 1 [or 31 picklocks/strength]" — the Town Gates archway, 8/462 N): there's no key to fetch, so routes now go through and the door gets bashed or picked. `@goto bank of godfrey` from the Dark Corridor said "No walkable route".
- **`@status` says what's jamming it up.** Idle after a Go to that couldn't go → `idle - No walkable route from … blocked by …`, and `@goto` answers with the reason when the route fails after it's read your inventory.
- **Goto doesn't freeze the window any more.** The route is worked out in the background with "Calculating route — one moment please…" showing, instead of the window going white ("Not Responding") for up to 15 s. `@goto` from a party member plans the same way and answers when it's done.
- **Route questions go to whoever sent the @command.** A remote `@goto` whose way goes through an area you avoid asks the sender: "take Negative Power Plane? … reply y or n". They telepath back `y` or `n`; no answer in 90 s = no.
- **Goto finds monsters.** Type a monster's name ("sleazy shopkeeper") in Goto, in the Paths tab's Go to room, or in `@goto`, and it lists where it stands, spawns or lairs — pick one and go. Goto also lists MME's shops and NPCs built in, so it has rooms without MegaMUD's Rooms.md.
- **Hidden exits: keeps searching for low Intelligence.** After 3 searches find nothing, MudPilot looks to make sure it's in the right room and the exit is still hidden, then searches on (up to 8) — half-ogres and kang can need 4 or 5.
- **Settings opens again after adding an item bless.** Adding a bless from an item rebuilt the Settings window and left it broken: every click on Settings did nothing ("bad window path name"). It's built again when needed.
- **Goto Guardian Golem goes to the guardian golem.** 1/1797 is behind the green metal and large iron key doors; MudPilot decided it had "no way in" and went to 1/662 — another "Small Room" 1100 rooms away, through the sewers. A same-named stand-in room is now only used when nothing at all leads in, keys or not.
- **Combat isn't broken off a monster you're killing.** The "nothing to kill here — break combat" rule (for the pyramid's stone sphinx, 0 exp and 9999 HP) also fired on the floating key MudPilot was there to kill. It's only for what can't be killed now.
- **Stop/Rego on a key detour carries on to where you were going.** Goto the Pharoah needs the golden lion key, so MudPilot detours to 12/2005 for it; Stop and Rego on the way resumed only the detour — it got the key and stood there. Rego now goes on to the real destination (and fetches the key again if it's still needed).
- **The Log tab stays where you scrolled.** Scrolled up to read something, new lines no longer pull it to the bottom; a button shows how many came in and jumps down when you click it.
- **Stop stops resting too.** With nothing walking, Stop now means "stop resting": no auto rest (and no resting while waiting on the party) for 2 minutes, so you can take over — a paladin went on "Resting to full" through four Stops.
- **Timed lever gates: pull the levers, then run.** A gate opened by levers in other rooms (the mummy's crypt: levers in 1/1038 and 1/1044 open 1/1056 N) now gets each lever pulled in its own room, then a run to the gate — no stopping to fight or rest from the first lever until through. If it shut before we got there ("no exit in that direction"), back round the levers, up to 3 more times.

## 0.8.110

- **Your gear goes back on after you recover your corpse.** MudPilot remembers what you had on (saved, so it survives a restart) and after "You have recovered the corpse of …" puts back on everything of it that's in your pack — PVE recovered its corpse and walked on unarmoured, getting poisoned through the golden headdress that negates it. Logging in wearing 3+ pieces fewer than it remembers does the same; smaller differences (rest-gear swaps) are left alone.

## 0.8.109

- **A spell that has no effect isn't cast again.** "Your spell has no effect on surf elemental." → that spell is never cast at that monster again — the automatic pick, your choice for that monster, the opener and pre-attack spells all skip it. PVE died dtch'ing a surf elemental every round from 537 HP down.
- **No draining what can't be drained.** Drain heal (dtch) skips NonLiving monsters (elementals) as well as undead, and gives up on a monster when your HP keeps dropping across two drains.
- **Stopped for a restart, rego still works.** A leader that a follower `@stop`ped before its own restart, and then restarted itself, keeps the loop for `@rego` (party the mage sat idle after the druid's @rego).

## 0.8.108

- **Fight one by hand and MudPilot keeps out of it.** Type an attack or a spell at a monster (`dtch sc`, `a orc`) and that fight is yours: no attacks, re-engages or spell switches from MudPilot — it used to see *Combat Off* after each dtch and cast fork, so you took turns. `sc` is matched to the monster in the room (the game's "You reach out and touch large giant scorpion!" settles which). It hands back when the monster dies or leaves, or you do (MudPilot then fights what's next), or when combat's been off 2 rounds (~10 s) with nothing from you — a bless or `st` doesn't count, and one missed round is fine — or 4 rounds (~20 s) since your last attack; then MudPilot takes that monster over. Running away, hanging up, heals and cures still happen. A red **⚔ MANUAL: large giant scorpion (8 s)** shows on the toolbar with the time left; click it to hand back now. Settings → Combat: "Hands off a monster you attack…" (on).
- **Move the toolbar buttons.** Drag a toolbar button left or right to put it where you want; the order is saved with your character. Right-click the toolbar → Reset to default order.
- **Record Path / Record Loop (Map window).** Click one and walk it for real: every room change is a step (a move that fails isn't), door open/bash/unlock/pick commands go with the step through that door, and the route is drawn in red on the map as you go with ● REC and the step count. **Undo step** takes the last one off (walk back and carry on); **Stop / Save** asks for a name. A loop only saves once you're back where you started ("Not back at start" — keep recording, or throw it away). Saved like Path builder paths: Go to and the Loops list use it straight away, and it works in MegaMUD.
- **Paths and loops you make go in their area's folder.** Saving one (recorded, Path builder) puts it in the folder your other paths around its start room use — the treasure-digging loop by the Jungle Trail lagoon goes with Terra Fuego's loops, not into "MudPilot". Nothing around to go by → it asks which folder. Paths tab: right-click → **Move to area folder…** for one you've already got; the folder shows after each path's start room.
- **Map search: room numbers and Go to.** Just a room number (`345`) finds that room on your map first, then on the others; `12/345` and names as before. **Go to** next to the box walks to the room you found.
- **Click a room on the Map window** for a side panel: its name, number, area and exits, and every monster MME says can turn up there — its own lair list, the area's wandering groups, a boss's set room — with exp and HP; in your own room, what's standing there now. Click a monster for its MME sheet: HP, AC/DR, magic resistance, each attack (damage, how often, accuracy, what a hit casts), spells it casts, average damage a round, flags (undead, poison immunity, animal…), respawn time for set spawns, realm limit, drops with chances, your kills and what you've seen drop, and roughly how you'd do against it — with a button for the combat calculator. (MME has no level for monsters, or cash.)
- **Party "about me" goes once.** Each MudPilot tells a teammate its stats once a session (a level-up has its own short message) — no more telepath every time a bless moved AC.
- **"More ▾" on the Paths tab always shows** — in a narrow window the Go to / Loops / Paths buttons get squeezed instead (the druid's showed only the arrow).
- **Pyramid level 3: no walking into doors.** On a "doors creak and thump" level, a door you can pick or bash is picked/bashed at once; only the [1000 picklocks] timer doors are waited for. PVE walked into 12/2046 E and 12/2031 W five times each (~10 s each) before picking them first try.
- **Pyramid floating key: also when a Go to ends there.** Standing in the key room without the golden lion key (a Go to that ended there, or you walked in) now melees the floating key and grabs the key — it used to stand next to it.
- **Scattered party members get picked up.** Leading a walk, a member who's still in the party but hasn't been with you for 30 s (and 3+ rooms) gets an @where, and MudPilot walks to them — no re-invite needed — then carries on with the trip. For the Caves of Chaos on the phoenix feather quest: everyone's found before heading on to Morukai. Settings: `party_missing_secs` (30; 0 = off).
- **No more both-sitting-at-100%.** A follower that sent @wait now says @ok as soon as it's back at its own rest targets — even if it keeps topping up alongside the leader. Before, the leader rested because of the follower's @wait and the follower kept resting because the leader was (party sync), both at ~100% until a 45 s timeout broke it.
- **@exp and @level: short and straight.** "Level 15, can train to 17, 2.71M to 18 in 3.9 hours" — or "Level 47, 110.31M to 48 in 75 hours"; @exp adds "· made 1.52M at 1.48M/hr". @exp reads `exp` itself first if it has to — no more "type exp for needed".
- **A bless that drops is noticed at once.** Each bless's end line now comes from the Messages file instead of a guess: mageshield had learned "The effects of the poison wear off!" (so poison ending recast it, and mageshield really dropping went unnoticed) and blur had mageshield's "shimmers and fades". Fixed on the next start; lines you typed yourself are kept.
- **AC and DR blesses never lapse.** A bless that gives AC or DR is recast 5% of its duration before it runs out (magic armour: 37 s early, mageshield 23 s) instead of the usual 15 s — a lapsed AC bless is a lot more damage taken.

## 0.8.107

- **An unanswered route prompt takes the safe way.** "The short way goes through Negative Power Plane — go through it?" now counts down: no answer in 10 s (you're away from the keys) = No — the safe way round, never through the area (and if that's the only way, it doesn't go).
- **MudPilots in a party tell each other what they've got.** Level, class, max HP/mana, AC/DR and their best spell's damage go over party sync (`@mpsync me …`, when they team up and when it changes). The leader judges a lair by the party: the weakest member's HP is the line (a 52-HP a paladin died following into the orc barracks), and the party's combined damage counts — risky for one can be easy for three.
- **Webbed Mine is asked about for everyone,** like the Negative Power Plane and Black Wasteland (the author: rooms of wraith spiders — too much for a couple of level 45s, whatever the numbers say).
- **Routes know the danger.** Every route — Go to, errands, fetches — keeps out of lairs whose full spawn would cost you 60%+ of your HP (the Webbed Mine Chamber's wraith spiders for two level-45s), and if the only way goes through one it says so first ("careful — the only way goes through 8 dangerous lairs, e.g. … up to 9 wraith spiders, ~1460 damage"). Settings: `route_danger_pct` (60; 0 = off).
- **The cheapest way counts what it takes to get there.** A way that needs an item is weighed by what fetching it costs — a shop item is the walk to the shop, a rare drop is the extra kills (a 10% black star key ≈ 10 cultists). The flaming mammoths: buy a mine pass at the Miner's Guild and go down through Khazarad's mines, not the Black House door or the Old Mine jump.
- **Everyone gets their own mine pass.** Item-gated exits (the Iron Mine entrance) count like rafts: the leader asks the party `@have mine pass` and buys one for whoever hasn't.
- **Best spots: safe to get to, and what you'll need.** Areas you can only reach past dangerous lairs aren't offered (the Old Mine loop behind the spiders); areas behind a shop item are, with "needs mine pass (bought on the way)". When one nasty lair makes an area's loop 'deadly', it builds the loop without it (the mammoths without the horned demon). Unproven 'risky?' areas rank with the moderate ones; 20 shown.
- **How? (Paths tab).** Pick a loop or path and click How?: the areas it goes through in order (Black House → Fungus Forest → Cracked Plain → Old Mine → Webbed Mine → Diamond Mine…), on the way there and on the loop, each with a room number — a known room if the stretch has one, else one with monsters. Double-click one to see it on the map; dangerous or avoided places show in red. Pick one and click **Not safe: this room** or **Not safe: this whole area**: it goes on your avoid list (Settings → Other → Routing) and the way there is worked out again on the spot.

## 0.8.106

- **No bashing a door that can't be bashed.** "[or 100 picklocks]" with no strength in it isn't bashed (party the mage took damage bashing the Black House door 3×), and it isn't picked without the picklocks for it. When only the key will do: ask the party (`@have black star key` → `@do give…`), pick it up if it's lying there, else hunt what drops it — at its lairs if it has no spawn room (dark cultists: the regen rooms round the door).
- **Parties stay off chance jumps.** The Building Rooftops' `jump north` / `jump east` split the druid off. Each chance jump counts as ~100 extra rooms for a party, so it takes the way a key opens (the Black House door, fetching the key) instead of the rooftops.
- **Best case… (Best spots).** Pick an area and click Best case…: the gear from anything in the game that would make the most exp/hr there, slot by slot — what you wear, what to wear instead, and where it comes from (shop, drop, chest, quest). It scores each item by kill speed (spells or weapon), damage taken and the resting that costs, against that area's monsters, and shows the rough exp/hr gain and the stat changes (Spellcasting, AC, DR, mana regen). Only items your class, race, level and alignment can use.

## 0.8.105

- **Weakness doesn't stop the walk** unless the game says you're too heavy to move (it's over-encumbered, not held) — that, like "You are held!", makes it pause (not stop): it carries on by itself when the weakness wears off, and tries a step again every minute in case the wear-off line was missed.
- **Pyramid floating key: grab the golden lion key first.** With the key on the floor it's picked up before fighting anything else in the room (it cast at an undead priest and the key was gone). When the key room comes up empty it asks `pro` before stepping out and back — every room there looks alike and it spent minutes one room off — and its 6-try give-up now counts across the steps out.
- **Map search shows the whole name.** The box stays the same size; the list of hits drops down as wide as the longest one ("Rugged Shoreline, Tidepool — 13/430").
- **Avoided areas stay avoided when a key's missing.** Planning "as if you had the keys" (doors to pick or bash, keys to fetch) kept to your avoid list only half the time — 14 Go tos (Crimson Fortress, Rhudaur, the Dark-elf Queen…) went through Black Wasteland. Now they go round, or it asks when that's the only way (and doesn't go unattended). Item fetches keep out too.
- **Bash or pick the doors you can.** A key door that says "[or 91 picklocks/strength]" is checked against your picklocks and strength: if you can do it, no key run. Keys from an `ask` or a summoned monster (the gate key) are still fetched.
- **Takes shortcuts an item opens.** When fetching an item makes the trip much shorter, detour included, it fetches it: Seher'Sahham gets the king crab claw from the Sandbar (~226 rooms instead of 324). Not from a monster that could all but kill you.
- **Mages drain the last weak monster back up (dtch).** One monster left, HP under the rest line + 20 (60 → 80%), the monster hits for ≤6% of your HP a round, it isn't undead, and there's mana above your rest line: deathtouch it instead of the big spell, so you come out of the fight not needing a rest. Anything that hits harder still gets the hardest-hitting spell. Settings: `drain_heal` (on), `drain_spell` (dtch).
- **Treasure digging stops when you're out of spades.** "Nothing happens." after `dig` → it reads your inventory; no spade left → the dig loop stops and tells you (three "Nothing happens" in a row stop it anyway).
- **Best spots: size up each monster.** Select an area and its monsters are listed underneath — exp, HP, how many rounds you kill it in (and with what), how hard it hits you a round, how many rounds it would take to kill you, HP lost per kill, and a verdict (easy / fine / hurts / deadly). Double-click one for the full combat calculator, opened on that monster.
- **See who has @ control.** Game Data → Players has an **@** column: "all", "3/9", or blank. **@ all on/off** gives the selected player every @ command in one click (it asks first — that includes @do) or takes them all away; the player dialog has an **All / None** button too.

## 0.8.104

- **Each MudPilot window has its own dull colour** — the title bar (Windows 11) and a strip across the top: brown, plum, olive, tan, slate… picked from the data folder so the party, PVE and a paladin windows differ. Settings → General → Window colour to choose one.
- **Touch a statue, look at once.** `touch statue`, `touch hammer` and other commands that call a monster up (from MME) are followed straight away by a look, and "…animates, and attacks!" / "…comes to life!" make it look too — it used to stand there until you pressed Enter.
- **Fights what it can't see.** In a dark room, a monster that hits you or a party member ("The angry dark-elf sentry swings at the druid…"), or that a party member moves to attack, is taken as being in the room and fought — it used to stand there.
- **A follower stops its leader before an update.** Following someone else's party (a paladin with the druid and another character on MegaMUD) when a restart comes: it telepaths the leader `@stop`, restarts, then asks `@invite`, joins, and sends `@rego` — they don't walk off and leave it behind. Gives up after 5 minutes (and says the leader may still be stopped).
- **Search the map.** A search box on the Map tab and the pop-out map: a room name, `8/459`, a Rooms.md place, or a monster (shows where it spawns). Enter, pick a hit, the map centres there (yellow outline); double-click to walk.

## 0.8.103

- **Dark-Elf City: the gate key from the statue.** With the orb in hand, the way on goes through the Black Steel Gate — it fetches the gate key (`touch statue`, kill the obsidian statue) even for someone who could pick it, instead of saying "only way is through Black Wasteland" and stopping.
- **Dark room, unknown spot: asks `pro`.** It used to press Enter every 6 s in the dark. A `@summon` that comes before it knows where it is waits for the answer and then goes (no more "try again in a moment").
- **A picked or unlocked door is opened straight away.** "You successfully unlocked the door." → `open east` at once, then the step — not `e`, "The door is closed!", then `open`. Same after a key. A bashed door is already open.

## 0.8.102

- **Item spells are commands, like MegaMUD's `#etc`.** Every item that casts a spell with unlimited uses gets `#` + its initials: emerald-tipped crozier → `#etc`, large silvery cross → `#lsc`. Put one anywhere a spell goes (heal, attack, bless, typed: `#etc`, `#lsc orc`). MudPilot does the swap: takes off the off-hand item if the item is two-handed, equips it, uses it, then puts your weapon and off-hand item back — no message responses. Already holding it: just uses it. Wands and other limited-use items don't get one. After an `i`, the log lists the item spells you carry.
- **Dark-Elf City through the Fungus Tunnel (7/1405).** Go to takes the author's way in, not the Dragon's Teeth Hills one (no rusty iron key run either).
- **Detours aren't gangpathed.** "Detouring to … for …" stays in the log and is the answer to `@status` while it's on the errand — not broadcast to the whole gang.

## 0.8.101

- **Dark-Elf City the normal way.** Instead of going through the Negative Power Plane (or asking about it), Go to fetches what opens the normal way: the bloodstone orb (`ask commander orb` in the Commander's Office, 8/459) and the gate key (`touch statue` at the Black Steel Gate calls up the obsidian statue, which drops it), nearest first. A party never plans on the amber talisman (roof jumping splits the party).
- **Routes on the party's lowest level.** MudPilots tell each other their level (party sync). If the only way is through a level-gated area (NPP is 40) and someone's too low, it says "members of the party aren't big enough" — no asking, no running off.
- **Nearest place to get an item.** Every room of a shop counts (the raft shop is Arlysia's docks *and* the Silvermere pier — it always went to Arlysia), weighed by the whole detour. Monsters' talk ("ask X topic") that hands out an item counts as a source.
- **Says where it's detouring.** "Detouring to the Pier (1/1813) for a log raft — then on to …" in the log and to the party.
- **King Crab Go to lands on the crab.** A Rooms.md label that's a monster goes to where it spawns (16/287), not the nearest same-name room.

## 0.8.100

- **Prompt areas built in for everyone.** "Negative Power Plane" and "Black Wasteland" now prompt before routing through them for every character (dangerous for lower levels), on top of whatever each person adds. Avoid-prompt "no" sticks on automatic re-plans; a fresh Go to you're there for still asks.
- **The headless launcher can't freeze on the picker.** If nobody picks a character within 20 s (a mini PC with no screen), the launcher opens its own folder and carries on — this is what froze the party character for an hour.
- **@have / @wealth / @enc read `i` then answer; @lives reads `st`.** No more "type i first" — it gets the answer itself (like @level already did).

## 0.8.99

- **Import from MegaMUD.** The Connect box has an "Import from MegaMUD…" button: point it at a character's Chars\<name>.ini and MudPilot reads the UserID and saved password and logs in. The password goes straight into Windows Credential Manager (encrypted) — never shown, logged or copied out. Moving from MegaMUD, or to a new PC, is one click.
- **"Go through the avoided area?" stops nagging.** A No is remembered for the trip (no re-asking on every re-plan). When the only mapped way is through the area you avoid (Negative Power Plane), the Go to stops cleanly with a message instead of re-prompting or quietly fetching keys.
- **No looking at exits that aren't there.** "You hear movement to the up" in a room with no up exit no longer sends "l u" — that's a sound from beyond a vortex/portal.
- **An unlocked gate just opens.** "The gate was not locked." was read as locked (the trailing period matched), so it picked three times and bashed (costing HP). Now it opens and goes.
- **@join is resent if they don't join** — every 8 s, up to 5 times (a partner with no remotes yet won't be left un-joined).
- **Arrived where you were summoned but they're not here?** It verifies the room (pro) and @wheres them, then goes to find them.
- **@level:** "ready to train to 5, 29,750, 40 min until 6" — the highest level your banked exp covers and how long to the one after; part-way levels show "20,000 to 4, in 27 min".

## 0.8.98

- **The leader waits for its party after a restart.** On an update or reboot the leader used to run the loop solo before the followers were back in the realm (the mage looped off without a paladin; you had to @summon by hand). Now it holds the loop and re-invites the party it had — inviting whoever's in the room, waiting for the rest — until they're back, up to the comeback timeout (5 min default), then carries on. Restart order no longer matters.

## 0.8.97

- **@attack-last on / off works.** It was ignored — MegaMUD's way to let the party's tougher members start the fight and draw the monsters while this one joins in after.
- **@level looks it up.** Not known yet? It sends 'exp' and answers when it comes back, instead of "level unknown".
- **A wrong saved password is forgotten.** When the board rejects the login, MudPilot drops the saved password, so Connect asks again (☎ Connect skipped the box once a password was saved — even a wrong one).
- **Every launcher marks its character as open.** Launchers started before 0.8.96 didn't, so the character picker offered characters that were already running.

## 0.8.96

- **Pick the character when MudPilot opens.** With more than one character on the PC, opening MudPilot asks which: the ones already running are shown but can't be picked (opening the last one used logged in over the one that was playing), a click opens and logs in that one. "New character…" gives it its own folder (data-<Name>: settings, logs, restarts), with the board data and the BBS address copied in. One character: straight in, as before. Restarts and updates never ask.
- **Connect just connects.** With a saved password the ☎ Connect button logs straight in — the Connect box only comes up when nothing's saved.
- **Go to a room MME has no way into.** "King Crab" is 16/297, a Sandbar MME lists with no exits at all; Go to now heads for the Sandbar next to it (16/296) instead of "no walkable route".
- **No running into walls.** "There is no exit in that direction!" twice from a room it's sure of is a wall: it goes round it straight away, and the next Go to doesn't try it again (PVE hit 1/2104's south wall 16 times — a hidden exit that opens from a room you can't get to).
- **Round the water only when it's close.** A raft-free way is taken when it's at most half as long again (it was twice as long).
- **@level says how long.** "Level 54, 3,140,418,816 exp, 41,000,000 to 55, in 9h 12m at 4,450k/hr" — and when you can already train, how long to the level after.

## 0.8.95

- **No more "@mpsync st" telepaths.** Who's resting, their HP and mana are all in 'par' ("[H: 94%]R" resting, "M" meditating) — MudPilot reads it there. Only the one "@mpsync hi" per session is left.
- **Eco looks after the little guy.** A monster that's hitting a party member is a fight, not something to walk past (a level-1 paladin behind a level-55 mage got beaten to the ground by an orc lieutenant). And once you've stopped — resting, meditating, held by an @wait — eco doesn't skip anything: what's hostile in the room gets fought.
- **Good picklocks: no key runs.** With Picklocks 100+ on your 'st', a key door is one to pick (picking first, before bashing), so a Go to doesn't send you off for the green metal and large iron keys. An errand that does need a key picks up one, not the whole pile of 10.
- **Gates on typed commands are checked too.** On the way to the bank PVE walked into the Blue Tower and typed 'ask Jorah portal / teleport' 8 times — MME gates that teleport on ability 127 (a quest the mage hasn't done). Class, race, alignment and ability gates used to count only on 'restricted' exits; now on every exit.

## 0.8.94

- **Comeback calls itself off when the party's whole again.** At the pyramid top the druid stopped following, didn't answer @where in time, and MudPilot set off 313 steps back to the tomb where it last saw him — and kept going after he re-joined a second later. Now a member back in the party (a fresh 'par' or "started to follow you") ends the search and stops that walk; standing in the room with you, they're just invited back.
- **Go to goes round the water when it's not much longer.** Pier → Dragon's Teeth Hills (111 rooms, across a river) set off 220 rooms the other way to the only log-raft shop. The dry way is 133: it takes that ("Going round the water…") and only fetches a raft when there's no sensible way round.
- **Nothing left to kill → break combat.** Pyramid top: the stone sphinx (0 exp, 9999 HP) held combat after the area spell, so the game repeated esto at it every round — three casts, 210 mana, into the Pharaoh's tomb at 27%. Now MudPilot sends `bre` when only monsters it won't fight are left (never in a PvP fight). Anything MME has at 0 exp and 9999+ HP is never a target, even after it swings at you.
- **Pyramid level 3 doors.** "Doors on this level creak and thump!" made every door there a timer door, so the bashable east door in 12/2046 got `e` over and over. Now it gives a door ~5 s to open by itself, then bashes it; the [1000 picklocks] ones still just wait.
- **Key doors: key once, open, walk.** A path's `use lion key w` at a shut door used the key twice at once (the second "You don't have lion key"), walked into the still-closed door, and kept re-sending the crumbled key. Now: the key, wait for "unlocked", `open west`, then through.

## 0.8.93

- **A trap that splits the party gets them back.** Pyramid: 'push block', two rooms on a trap ("…and vanish!", down a shaft into the Scorched Cavern) — MudPilot blamed the block, asked the druid to '@do push block', waited 30 s and walked back up alone. Now a trap message means they're somewhere else: it holds the walk, asks them @where, walks there, invites them and carries on. And anyone who doesn't come through a portal in 30 s is fetched the same way instead of left.

## 0.8.92

- **Path builder: a loop of only commands stays in the room.** Add `dig` with no moves and save: a loop that digs, waits a round for the answer, digs again — it never walks, so 430% encumbrance with ten chests doesn't matter. Dig drops you in a Dark Pit (13/315–323)? It fights what's down there, climbs out (MME's exit back to 13/211) and carries on digging.
- **"You picked up 0 gold crown" with a pile of "40 gold crowns"** — the 0.8.87 skip compared the singular answer with the plural pile, so it asked again every look. It goes by coin type now.

## 0.8.91

- **Auto regen gear no longer rests in the fighting set.** The inventory read after the post-rest swap never cleared the "gear changed" flag, so in busy spots (Tidepool: fight → rest → fight, no idle moment) the next rest skipped the swap and sat in the faded shawl (−100 HP regen): 9 rests of ~310 s instead of ~75 s over six hours, about 3.4M/hr instead of 4M+. The "You are carrying…" answer clears it now, and if it's still stale when a rest is due MudPilot reads `i` and waits a moment before sitting.
- **Settings and tool windows say whose they are.** With two or three MudPilots open, the title bar reads "The mage — Settings - MudPilot", and opening one from the taskbar brings its own main window up right behind it.
- **Path builder: your own commands.** "Command here" + Add command puts dig, search, a spell… into a path or loop. It's sent in that room before the next move; on a loop, commands at the end go before the first step so every lap does them (a one-room dig loop: dig, step out, step back).

## 0.8.90

- **Auto regen gear: a rest always goes for HP regen** (mana only breaks ties). You get up when HP is back, so that's what you wait on — weighting by what was short kept the faded shawl (−100 HP regen) on with mana at 9% and made a 233 s rest. Meditating still goes for mana.

## 0.8.89

- **Auto regen gear re-reads the inventory after any gear change** ("You are now wearing…" — a post-rest line, or you typing eq). 0.8.88 planned the next rest from the inventory read before the post-rest swap, so it left the faded shawl on to rest. Until the fresh read comes back it doesn't swap.

## 0.8.88

- **Auto regen gear reads your inventory first.** 0.8.87 skipped the swap when the inventory hadn't been read since MudPilot started (PVE rested in its fighting gear, faded shawl's −100 HP regen and all: 5-minute rests). It now sends `i` once early when the inventory isn't known, and logs it if a rest comes before that.

## 0.8.87

- **Auto regen gear** (Settings → Health, under the rest/meditate commands). Sitting down to rest, MudPilot puts on the best HP-regen gear in your pack, slot by slot, from MME's item stats; meditating, the best mana-regen gear. Your fighting set (whatever you had on) goes back on when you get up. On the author's mage it picks his own hand-made swaps: sparkling pendant, white gold ring and runed cape to rest (the faded shawl's −100 HP regen comes off), the rainbow stone to meditate. The weapon and quest trinkets are never touched. The old Pre/Post boxes still work for anything else.
- **'pro' right after 'st'** (post-rest commands end in st): "Lives/CP: 9/5" was read as the room and it walked east into a wall. The Location: line wins now, and st lines and the deaths list are never read as a room.
- **'You picked up 0 gold crown'** (too heavy): reads the inventory once and leaves that pile for 5 minutes instead of asking for it on every look.
- **Keypad moves: one per press.** Holding a number-pad key (or Windows auto-repeat while the game sat a round on 'dig treasure') sent 30 'w's.
- **Eco counts the pack.** One locust nibbling at you is still walked past, but when what eco is walking past hits you for 5% of your max HP or more in a round, MudPilot stops and clears the room (area spell and all). It goes by the damage you actually take, so at level 50 a room of orc rogues that mostly miss doesn't stop you. Settings → Eco: "…or a pack hits ≥ % HP a round" (0 = off).

## 0.8.86

- **Rafts, boats and the golden idol for the whole party.** The map's room spells say where you drown without a raft (rivers, seas, the ocean) and where the golden idol teleport checks for the idol. Go to and paths now count those as needed items: MudPilot buys its own raft first, then, leading a party, asks everyone `@have log raft`. Whoever says no, or doesn't answer in 15 s, gets one bought and handed over (`give log raft to the druid`) before the walk starts. Items no shop sells (the idol) stop the walk with a note saying who needs one.
- **Into the Necromancer's catacombs (Paradigm):** MME has no way in. The author: drink a potion of levitation in Mossy Cave, Waterfall (3/1) and it lifts you to 9/1009. Go to now routes that way, and everyone in the party needs their own potion (the gnome alchemist sells them; MudPilot can't buy from him yet, so it stops and says who needs one). Inside, the catacomb doors need a titanium fork and the barrier a magical quartz rod, carried by the leader.
- **Quest flags reach the leader.** MudPilot reads `abil` again a few seconds after a quest-style command (say, ask, give, push, press…) and every half hour. A new or changed quest flag is logged and, when you're following, telepathed to the party leader.

## 0.8.85

- **A dropped member who doesn't answer @where** (MegaMUD in the dark doesn't): MudPilot walks back to the room it last saw them in, then up to 4 rooms further back along its trail, and invites them when they're there.
- **Eco walks past monsters a party member is fighting again** (0.8.84 stopped for them; the author: the party kills the little ones that follow on the run). What left the druid behind was being knocked flat — that still holds the walk.

## 0.8.84

- **Keeping the party together:** a party member 'knocked flat' (Paradigm's wording) counts as can't-move, so the leader waits; and a member who says '@wait (can't move)' + '@comeback' is walked to, not waited for (the two used to deadlock).
- **Finding a dropped member from a MegaMUD @where:** the room name + exits are matched to the latest room on our own trail first (they were following us), then the nearest look-alike.

## 0.8.83

- **Doors: unlocked isn't open.** After a key or a successful pick the door still has to be opened - MudPilot now sends 'open <dir>' next, on every door ("You successfully unlocked the door." used to count as open, so the move hit "The door is closed!" and it gave up with the key already used). A bashed door is open as before.
- **Keys go by their last two words** ('use lion key w'): 'use key west' was ambiguous with a keyring.
- **Asking a party member for a key** says 'give <key> to <you>' (MegaMUD answered ok and gave nothing without 'to').

## 0.8.82

- **'pro' typed by you counts:** its answer moves the map to the right room (it only counted when MudPilot asked, so the map stayed one room off).
- **Floating key:** a party member who picks up the golden lion key (MegaMUD auto-loot) is asked for it ('@do give golden lion key <you>'); the out-and-back to bring the floating key back no longer trips the 'move isn't getting anywhere' stop.
- **Doors that open and shut by themselves** ('Doors on this level creak and thump!') are waited on and retried like a timed door.
- **Recordings:** the recover password from 'pro' is hidden in the trace files too.

## 0.8.81

- **Floating key (pyramid level 3):** when the Go to fetching the golden lion key ends in 12/2005 and the floating key dies without dropping it, MudPilot now steps out and back in to bring it back (it stood there waiting before - only a path walking on through 12/2005 did that), and steps back in by itself.

## 0.8.80

- **Timed pyramid levels run flat out:** while the 'time is running out' timer is on, no party checks, no bless / abil / st upkeep and no periodic re-looks — the 4-minute run was losing time to 41 'par's, 14 'abil 145's, 5 'st's and 61 re-looks (1.6 s a step; the five block pushes and ~150 steps need ~1.2).

## 0.8.79

- **A restart carries on a Go to too**, not just loops and paths — including a Go to that's off fetching a key first (Great Pyramid → golden lion key). Before, MudPilot came back idle with nothing said.

## 0.8.78

- **Top sphinx (12/2085):** Paradigm's answer is 'ask sphinx E' (capital E), not stock MajorMUD's 'time' that 0.8.77 used.

## 0.8.77

From a review of pMUD (a year of live testing):

- **Great Pyramid:** on levels 3-5, the '[1000 picklocks/strength]' doors that never open (12/2004 south and the like — where every Go to to the top got stuck retrying) are now shut for routing. Only the four that open on a timer (12/2004 N, 12/2017 E, 12/2022 S, 12/2032 S) and the doors on the author's walked level 3 are used.
- **Pyramid level 4 maze:** it passes 12/2052 twice; MudPilot now remembers how far through it you are, so a replan on the second visit carries on with the last 8 moves instead of starting the maze over.
- **Top sphinx:** see 0.8.78.
- **Stall watchdog:** in a fight, still being hit but no attack of ours for 8 s (a repeating spell can stop without *Combat Off*) — attack again. Setting `stall_secs`.
- **Mid-fight blesses and minor heals** may go any time except the last 1.6 s before the next round (pMUD's late-cast guard), instead of only the first 1.5-2 s. Setting `late_cast_guard`.
- **Round clock:** the game's rounds are one server-wide beat. Once learned, the round length is refined over a long stretch and its phase carried across walking, resting and restarts (data\round_clock.json), so the first round of every fight is timed too.

## 0.8.76

- **Max casts in a row really stops the rerolling.** After using up its casts, a bless chasing a roll (mana flux +110) used to start a fresh set a minute later — 8 flux casts in 95 s, ~160 mana. Now it keeps the roll it has until it wears off, then starts fresh.

## 0.8.75

- **PVE realm: other players don't block the area spell.** AoE safety (no area spells while someone outside the party is in the room) only applies on a PvP realm, where an area spell can count as an attack. On PVE, a player passing through Tidepool no longer turns esto off.

## 0.8.74

- **The area spell wins in a crowded room.** A per-monster pick in Game Data → Monsters (e.g. drooling geist → dfir) used to beat the area spell too, so Full Glades never cast esto even with 3-4 geists in the room. Now a single-target pick only applies below your area-spell count; melee-only picks still mean melee.
- **The area spell isn't re-sent every round.** MajorMUD repeats it by itself; re-sending only toggled combat off and on. It's cast again after *Combat Off* if the room is still crowded.
- **Solo: no `par` checks** once the game says you're not in a party, until you invite, join or follow someone (or someone joins you).
- **NoHang on a PVE realm** shows as a steady label, not flashing.
- **PvP realm detection:** a BBS menu that lists both realms ("Game 1 PVE", "Game 2 PVP") no longer marks the character PvP.
- **Boards without bless timers in `st`** (stock MajorMUD): after two readings without them MudPilot stops the extra `st` reads and goes by spell durations.

## 0.8.73

- **A second character from the same install.** `MudPilot.bat --data PVE` (or the launcher with `--data PVE`) runs MudPilot on its own data folder, `data-PVE\`: its own settings, profile, logs, traces and control folder. Both characters run the same program, so every update reaches both, and the two never touch each other's files. Your MudPilot shortcuts aren't changed by the second one.
- **Bless lengths go by the level the game shows** (`st` / `exp`), not the level saved in settings, so they're relearned when you level even if the setting is out of date.

## 0.8.72

- **Blesses go up mid-fight without losing a round.** Any bless that's due (Bless during combat, on by default) is cast in the first 1.5 s after a combat round goes off, then the attack is armed again straight away, so it fires on the very next round. Until now a non-Priority bless never went up while monsters were in the room. Before the first round of a fight, the attack still goes first.
- **Heals too:** mid-fight minor heals (yours and the party's) go out in the first 2 s after a round, then the attack is re-armed. Major heals don't wait. Settings: `bless_round_window`, `heal_round_window`.
- **Bless timers from `st`:** Paradigm's `st` shows each bless's time left ("You feel protected! (216s)"). MudPilot now reads `st` a few seconds after casting a bless and every 3 minutes, learns how long each bless really lasts at your level (relearned after a level-up), and uses that for the recast instead of MME's estimate. MME had mageshield ending well before it really did.
- **A damaged map file heals itself on Windows too:** the file stayed open after the read failed, so Windows couldn't move it aside to fall back to the last good copy.

## 0.8.71

- **Restart and update without anyone at the PC (control folder).** MudPilot now opens through a small launcher (the shortcuts and MudPilot.bat switch to it by themselves). Dropping a `restart.request` file into `data\control` makes MudPilot stop at a safe moment (never mid-fight), note the loop and the party, and close. The launcher then installs any newer `MudPilot-x.y.z.zip` from Downloads (never touching `data\`), waits while `data\control\hold` exists, and opens MudPilot again. MudPilot logs back in, re-invites the party and carries on with the loop, just as after a dropped line. Only files named like that do anything, and nothing in them is ever run. A version that crashes within a minute of being installed is rolled back and skipped. Closing MudPilot yourself still closes it for good. `data\control\status.json` shows what it's doing every 30 s.
- **Bless wear-offs:** a line that's already another bless's wear-off ("The effects of magic armour wear off!") isn't learned for a second one, and a line naming a bless's spell (its MME name) goes to that bless.

## 0.8.70

- **A wear-off line that names a bless goes to that bless.** "The mana flux dissipates rapidly." was learned as mageshield wearing off, because mageshield was the bless that had been up long enough. A line that names one of your blesses (by its name or its spell's name) is now only ever learned for that one.

## 0.8.69

- **Bless messages aren't learned from the wrong lines.** A hit like "A fire elemental appears and scorches … for 300 damage, then vanishes!" was taken as a bless wearing off (because of "vanishes"), and was saved as the wear-off message for mshi, blur and Mana flux. And blur's "You are blurred!" arriving just after a flux cast was saved as Mana flux's start message. Damage lines are never wear-offs now, and a line that's already another bless's start message isn't learned for a second one.

## 0.8.68

- **@ok while resting is heard again.** When you're resting or meditating, the game can leave several `[HP=..]: (Resting)` prompts in front of a party member's telepath. Only the first one was being stripped, so "The druid telepaths: @ok" wasn't recognised and the party held 45–67 s for the "they look ready" fallback instead of moving on when the @ok arrived (often 4–20 s). In the 0.8.67 log this happened on almost every @wait: about 15% of the Full Glades loop. The same fix applies to any game line that arrives behind resting prompts.

## 0.8.67

- **"Weakness" doesn't stop the party any more.** The Messages file MudPilot ships with (pMUD's) says "You feel weak and powerless" means can't-move-and-wait-for-it-to-wear-off — so in the glades MudPilot stood still ~45 s every time a geist weakened you, several times a lap. Shipped rules no longer make the walk wait; a shipped "can't move" only holds you when it really is a hold (entangled, webbed, paralysed, held, bola…) or when the game then refuses a move ("You are held!"). Your own Messages rules still work exactly as you set them.

## 0.8.66

- **Pyramid level 3, the way that actually works.** MME's map has shortcuts across level 3 through doors that never open (east from 12/2045, south from 12/2048, east from 12/2044…), so MudPilot never knew the way. The author's route is now built in (board_fixes.py, used only on a map where every move fits): from 12/2002 s e s s e e e e e n w n n w w to 12/2005; kill the **floating key** there — melee only, spells don't touch it — and grab its **golden lion key** the moment it drops; if it's missed (or the key isn't up), step east and back so it respawns; then e s, `use lion key w`, w w s e u up to the sphinx and level 4. Routes that start part-way across, or go to a room on it (12/2005), follow it too. The 1000-strength doors on the way are waited on (they open by themselves); the ordinary ones are bashed.

## 0.8.65

- **What you click is logged.** Every button you click, menu item you pick, shortcut key you press (Alt+R, Esc, F-keys…), Goto / Loop entry you choose (and what you'd typed to find it), and setting you change (old → new) goes into the log as "You: …". So a Report a problem bundle shows what you did next to what MudPilot did — e.g. "You: picked 'Great Pyramid-12 2071' in Goto". Passwords are never written.

## 0.8.64

- **The underwater passage, found: 'pro' got learned as a way.** The tracker relocating after a `pro` was saved as "type pro at 12/124 to get to 12/129", and every route through the passage then stood in 12/124 typing `pro` until you drowned. `pro` (and look / par / spells / other non-moves) are never learned as ways now, and old ones are thrown out at start-up. In a drowning room, `pro` is only used if MudPilot is truly lost.
- **Room commands that open doors.** MME's "turn stand" opens the Golden Spire library's north door (1000 picklocks/strength — no bash or pick will ever do it). Door commands like that are now part of the route: it turns the stand and walks through, and if the door's still shut it turns it again — never bashes, picks, or mistakes it for a timed pyramid door.
- **Closed doors: bash first.** Across the board, a closed door is bashed straight away (a key you carry still goes first), then picked, and plain `open` is the last thing tried. Doors that can't be bashed or picked are routed round instead of hammered. (Settings: bash_doors_first.)
- **Stop before a boss only when it's a real threat.** The rakshasha sage stopped two near-50 casters (and they sat resting). Now MudPilot only stops before a boss expected to do at least 40% of your max HP (boss_stop_pct); anything less it walks straight in on, and says so in the log. The Dao Lord still stops you. And every boss you get stopped before now shows on the Bosses tab, so you can untick its **Stop** box to never stop for it.

## 0.8.63

- **Rest off means no resting.** With the Rest button off, MudPilot still sat down "to top up" while waiting — stopped before a boss, waiting on the party, or because the druid was resting (party sync). Now nothing rests while Rest is off.

## 0.8.62

- **Never stand still where you drown.** In the Muddy Underwater Passage MudPilot stopped and kept asking `pro` where it was until you both drowned. Rooms that kill you if you stay (the underwater passage to start with; any room where "You are drowning!" shows is learned and remembered) now get: no `pro` checks, no resting, no @wait / held / regroup holds, no stopping for fights, and no "this exit isn't shown" stops — just keep walking. If you're drowning while stopped, MudPilot carries on with the trip (Rego) or goes back out the way you came.

## 0.8.61

- **Goto list rebuilt clean from MegaMUD's rooms.** It's now just your Rooms.md (MegaMUD's Goto list), one entry per room number — the number in each name decides the room — and no longer mixes in every path's start and end names (where most of the doubles came from).
- **Make it yours:** **Add this room** (in the Goto window) saves the room you're standing in under a name and folder you choose; **right-click** an entry to **Rename** or **Remove** it. Your changes are kept per board and survive re-importing Rooms.md.

## 0.8.60

- **No doubled party commands.** Regroup, Game Data's "invite if seen", comeback and the reconnect re-invite could each invite the same member in the same second. Now one `invite`, one `@join`, one `@party …`, `@do` or `@where` goes out; the same one again within 8 s is dropped (what you type always goes). Regroup's 15 s re-invite still works.
- **Moving by hand cancels the trip properly.** Walking back a couple of rooms yourself (to fetch the druid at the chained apparition) stopped the Go to — but a party fetch that was going on was still set to "carry on to" the trip afterwards and dragged you back. Moving by hand now also cancels that, and anything else queued to restart the trip.
- **Goto list: one entry per place.** Names with the room number written different ways ("Vortex+3 681", "Vortex)3 669", "Vortex-8 978-8 958") are read properly, and a place listed both with and without its number in Rooms.md shows once, at the numbered room — the vortexes, the Chaotic Vortex, the NPP vortex and the rest.
- **The log doesn't print the same line twice in a row** ("Eco: walking past …" ×2).

## 0.8.59

- **"Below Pharoah" listed once, for real.** The second entry came from your Rooms.md (MegaMUD's room list), whose name for it also ends in "-12 2085" but whose room hash fits the look-alike 12/1808. Rooms.md names that carry a room number now go to that room, so Goto shows just 12/2085.

## 0.8.58

- **Darts aren't PvP.** "Darts …" on pyramid level 2 is a room spell, not a player — it hung you up. Lines that start with the name of one of MME's room/trap spells (darts, poison darts…) are never taken for a player attacking you. A real player hitting you still hangs up.
- **One Goto entry per room.** "Great Pyramid (Below Pharoah)" showed three times (12/2085, 12/1808, 12/1915): your paths' labels say 12 2085, but their MegaMUD room hashes matched look-alike pyramid rooms. The room number in a label now wins, so it's listed once, at 12/2085.
- **Pyramid timed doors: "s", not "south".** Waiting on a door that opens by itself, the retry typed the long word, which this board answers with "Your command had no effect". It types the short direction now.
- **Who started a Go to** is logged now when it isn't you ("Go to 12/2071 — started by …"), to pin down the trips to 12/2071 that started by themselves after arriving at a firepit; and stopping clears anything a trip had queued so it can't restart later.

## 0.8.57

- **New Go to walker (pMUD's way).** Every step it works out where you really are, then plans the next move from there — no step counter to fall out of line. Land somewhere unexpected (a fight dragged you, a twin room, a skipped step) and it simply plans again from that room. In look-alike areas (the pyramid) it asks the board (`pro`) when it can't be sure — after a teleport, or starting in a twin room — and what `pro` says always wins. Push-block style actions are walked to, done, and walked back from; if the wall's shut again it goes back and redoes it. Fights, Eco, party regroup, vortexes, doors and the pyramid timer all work as before. Loops and imported MegaMUD paths still use the old walker for now. Switch: Settings → Other → "New Go to walker" (on; the old one goes away once this one's proven).

## 0.8.56

- **The sphinx shortcut can't come back.** 0.8.55 forgot it — and then re-learned it from your MegaMUD pyramid path at start-up (its room hashes matched the look-alike dead end). Now no way is ever learned between two rooms that both look like other rooms, from a path or from walking, and one that failed stays forgotten for the session.
- **Pyramid timer.** "You have a strange feeling that time is running out!" → until you reach level 3: no resting for HP or mana, `@wait` and the leader's wait-for-hurt-members are ignored, and monsters are run past (unless your HP is under the Eco HP %). The party is still kept together: a member who's held (says `@held`, or is knocked down / held in the room) still holds the walk until their `@ok` (30 s at most), and a broken party still regroups. Everything goes back to normal at level 3, or when you leave the pyramid.

## 0.8.55

- **The pyramid dead end, found.** Every Go to up the pyramid walked north at 12/1828 into the 12/1830 dead end and asked the sphinx there. The cause: last night MudPilot "learned" that asking the sphinx in 12/1830 takes you to 12/1920 — a guess between two rooms that look exactly alike (Great Pyramid, exit south only). Routes then used that made-up shortcut. Now:
  - a way is only learned when the room you land in is one nothing else looks like;
  - learned ways between look-alike rooms are thrown out when MudPilot starts (your learned list is cleaned);
  - a learned way that fails ("You don't see sphinx fire here", "no exit") is forgotten on the spot and the Go to is planned again without it.
- **`pro` beats the path's guess.** Once the board says which room you're in, the path can't "place" you somewhere else a second later (it kept putting you at 12/1921 after `pro` said 12/1830).

## 0.8.54

- **NoWait** (toolbar): ignores `@wait` from the party and the leader stops waiting for hurt members — for timed lairs like pyramid level 1, where stopping dumps you back in the desert. It's dangerous, so it flashes a red banner while it's on (click the banner to turn it off), and it's always off when MudPilot starts.
- **Hands off** (toolbar): switches everything automatic off — no fighting, walking, spells, resting, looting, party replies or timed commands; only what you type goes out. Low-HP / PvP hang-ups and reconnect still work. Flashes an amber banner; off at start-up.
- **Eco takes the whole room.** When something in the room is worth stopping for (the saracen leader), the rest of the room is fought too — so the area spell goes out instead of one magma blast on the leader while four raiders swing at you. Anything that's swinging at you counts as worth it.
- **Wrong room in the pyramid → ask the board.** "You don't see sphinx fire here" after a path action, or "There is no exit in that direction!" while walking, now sends your room-number command (`pro`) and carries on from the room it really is in, instead of asking the sphinx (that isn't there) over and over.
- **The area spell keeps a mana floor.** It won't cast esto if that takes you under half your Rest below MA % (unless the fight's dangerous) — it was going from ~130 down to 25 mid-fight.

## 0.8.53

- **The party breaks → regroup before another step.** Going through a portal or vortex that disbands the party, MudPilot now waits on the far side until everyone's there, invites each one back, and doesn't move until they've all joined ("The druid started to follow you"); it re-invites every 15 s while they're standing there. It used to see the druid arrive and walk off without him in the party.
- **"The druid appears in a flash of light!"** (or steps out of / walks in) while it's waiting for him: it looks straight away, so the invite goes out at once.

## 0.8.52

- **Vortex steps actually go through.** A step written as `@party go vortex` (learned from an earlier trip, or in a MegaMUD path) used to only *say* it, so the druid went and the mage stood there. Now MudPilot says `@party go vortex` and then goes through itself, then checks the party made it. Learned ways are stored as the real command ("go vortex"), and old `@...` ones in your learned list are cleaned up on load.
- **"Yes" to an avoided area sticks.** Say yes to the Negative Power Plane route and the walk keeps using it for 3 hours — it no longer turns round halfway and goes the long way through the Darkwood vortex.
- **Go to doesn't turn hang-ups off.** NoHang is never one of the switches a mode turns on (and an old setting that did is removed). Eco is on by default now.
- **You move by hand → it stops until Rego.** Type a move while it's walking a path or Go to and it stops ("Paused: you moved by hand"); click Rego and it carries on from wherever you are. Switch: Other tab → Timing.
- **Running ahead by hand doesn't lose the map.** Typing 5–8 moves before the game answers: each room is matched from the one before it, not from where you started.
- **Fewer stops overnight.** Catching up a few rooms on a path isn't counted as drifting off it, a second drift holds and finds where you are instead of stopping, and leftover `look`s no longer time a step out. Auto-tune says when it's paused rather than silently standing there.

## 0.8.51

- **Train stats / the character editor look right.** Full-screen pages are drawn by moving the cursor around; MudPilot used to print them as scrambled lines. Now it keeps a real 80×25 screen and shows it over the MUD window while the page is up (the field you're on highlighted), until you're back at a game prompt. While it's up, keys go straight to the game one at a time like a terminal — Space toggles a choice, arrows / Tab / Enter move, Backspace fixes a typo.
- **Vortexes that break the party.** Leading: when a portal command (typed or on a path) breaks the party — "The druid is no longer following you" — MudPilot asks each one left behind to step through (`/the druid @do go vortex`), waits for them, and invites them back. Following: when your leader steps through a portal and the party breaks, MudPilot goes through after them (and joins again when invited).
- **Lost in the Great Pyramid, fixed for real.** When a Go to path was knocked off for a moment (a fight dragged you a room over), MudPilot used to "re-anchor" it by matching the room's MegaMUD hash — and in the pyramid every room looks the same, so it decided you were 150 steps further on, at the sphinx, and kept asking a sphinx that wasn't there. A path planned on MME's map now only ever matches its own rooms; off it, it walks back.
- **"Your party has been disbanded" = someone got left.** A room spell flinging you into the desert, a warded archway, a trap: when the party breaks while you walk, MudPilot now holds the walk — Go to's too, not just loops — asks the one who's missing where they are (`@where`), goes and gets them or invites them back, then carries on to where it was going. It checks the party at the start of every trip, and someone who's just rejoined ("started to follow you") isn't invited a second time.
- **Knocked flat on your back** ("You are knocked off your feet… You are flat on your back!") stops the walk until you're up, and tells the party `@held` — then `@ok` when you get back on your feet.
- **Room commands that are magic get the party first.** "dive sinkhole", "go vortex" — MME marks them as teleports, and followers don't follow those — get `@party dive sinkhole` before you go, then a check that everyone made it (go path / go hole / go crack, which followers do follow, are just checked).
- **Doors don't stall the walk.** After `open` / `bash` / `pick` MudPilot now waits for the game's answer before moving (it used to walk into the door before hearing it was locked), and once a door's bashed or opened — by you or your partner — it walks straight through instead of trying to open it again.
- **Eco's threshold grows with you.** The automatic "worth stopping for" is now level × 50 (2,350 at 47) or half a minute of your exp/hr, whichever is more — a lone sandworm doesn't stop two level-47s any more. Set your own on the Combat tab (Eco: "Still fight if worth ≥").
- **Combat off mid-fight walks on.** Switch Combat off while fighting on a path and MudPilot walks on out instead of standing there finishing it.
- **NoHang flashes a red banner** in the toolbar while it's on (click it to turn NoHang off), like the PvP reminder.
- **New loading screen art** (the author's): the gold bar painted into the picture is the real progress bar now, with what's loading written under it.

## 0.8.50

- **The server tick.** MudPilot learns when MajorMUD's ~5-second clock goes off (from combat rounds and from your HP/mana going up by themselves) and uses it for:
  - **Enter on tick** (Other tab, on): entering the realm just after a tick gives you a whole round before anything acts.
  - **Commands timed to the tick** (Other tab): one per line, e.g. `0.3 resting look` sends `look` 0.3 s after every tick while resting. Modes: any, combat, resting, idle, pvp.
- **Stop on danger** (Other tab, on): after a low-HP hang-up MudPilot doesn't relog by itself, even with "Relog instead of hanging" — that would walk straight back into what nearly killed you.
- **Rules for the bot's own info commands** (Other tab, pMUD's Gather settings): for `par`, `i`, `stat`, `exp`, `abil` — at most every N seconds, not in combat, not while walking. A held one waits and goes out once it's allowed, so whatever asked still gets its answer. Shows how many went out / were held. All off by default (nothing changes until you set one).
- **Macros on any key** (Game Data → Macros): Ctrl+a letter or digit (Ctrl+Shift too), Home / End / Insert / Page Up / Page Down / Pause / Delete, as well as the F-keys and number pad. "Press a key…" captures it. Ctrl+C / V / X / A / Z stay copy, paste and friends.
- **Damaged map data fixes itself.** If a board's map file gets damaged (a crash or power cut mid-write), MudPilot puts it aside, uses the last good copy, and re-imports in the background — instead of failing to start. Two MudPilots re-importing at the same moment can't step on each other any more.
- Rest / meditate gear swaps now happen for the short rests too (waiting on the party, pacing for a lair).
- **Flagged players** (Game Data → Players → a player): "Alert when this player shows up" now reaches your phone too; new **Auto-track**: when they come on and you're idle, MudPilot tracks them down. (Hang up on them = mark them Enemy, as before.)

## 0.8.49

- **Timers for any monster** (Bosses tab → "Track a boss or any monster"). Not just MME's bosses: put any monster on the list, give it a respawn time if MME doesn't have one, and it's tracked like a boss (kills, next spawn, Hunt).
- **Set kill time… / Set next spawn… / Respawn time…** — enter a kill you missed (someone else got it, or it died before you logged on): "2h 15m ago", "back in 40m".
- **Shared timers (@spawn).** `@spawn <monster>` answers in pMUD's format ("Ice Queen: dead - Next spawn: 2h 5m"), so MudPilot and pMUD bots can ask each other. "Ask the party (@spawn)" sends it to your party; their answers fill in your timers. (It's a Status/query command: allowed only for players you've given that on the Remote tab.)
- **Quest guide** (Window → Quest guide): every quest flag MME knows, step by step for your class — done ✓, your next step ►, needs level N, later — where each step happens (click the room to walk there), and what it needs (items, with where they drop or who sells them; other quest flags; cash). "Hide finished quests". Read your flags with the button (it sends `abil`).

## 0.8.48

- **More from MME (map data v9 — boards you imported re-import by themselves):**
  - Shops: type (banks are type 7), class limits (guild shops only for their class), level limits, markup and stock. Shop trips skip a guild shop that isn't yours.
  - Items: Not Droppable (Item rules won't keep trying to drop one), Destroy On Death, uses.
  - Key doors that only say "or 151 picklocks" on one side now have it on both (10 on Paradigm's map 15) — the other side was routed round for no reason.
- **Banks are safe rooms** (PvP tab: "and every bank", on): no fights started in a bank — pMUD's defaults.
- **Combat summary** (Window → Combat summary): per monster your hit %, hits, misses, crits, backstabs, average and min–max hit, damage per round and spell damage; what each one did to you (hits, misses, % avoided, average and max); each spell's casts, hits, hit % and damage; and the last 10 rounds (done / taken / HP). Reset button.
- **What monsters drop** (Game Data → Monsters, pick one): MME's drop list with %, next to what actually turned up after *your* kills (counted, with when it last dropped — kept per board).
- **Item history** (Window → Item history): everything picked up, dropped, sold, given or stashed this session — time, room, a Copy button — plus the coins you've dropped or stashed and your total with them.

## 0.8.47

- **Same-name monsters told apart by room.** 130-odd names in Paradigm belong to monsters that really differ (a zombie worth 70 exp and one worth 500). Once MudPilot knows the room, it takes the one that lairs there, or on that map — so danger checks, Eco, spell choice, exp/hr and bosses use the right one.
- **Party cures.** Your cures (Health tab) go on party members too: poison from the P after their health in `par`, blind / held / diseased when they say `@blind`, `@held`, `@diseased` (pMUD and MudPilot both say these). Anyone's "casts cure poison on the druid", a clean `par`, or two minutes without a repeat clears it. And when *you* go blind / held / diseased in a party and can't cure it yourself, MudPilot says it for your healer. (Health tab: two new boxes, both on.)
- **Party window shows conditions** — Poisoned, Blind, Held, Diseased, Resting, Meditating — in red when something's wrong.
- **Target priority** (Party tab → Priority): attack the first, second, third or last monster in the room list, so two bots can split a room.
- **NoHang** toolbar switch: one click overrides every automatic hang-up — PvP, low HP, Enemy, message rules — for a boss or a corpse run. It says what it would have hung up for, and Alt+H / the Hang up button still work. It's never left on from last time.
- **Confusion isn't a wall.** "You fumble in confusion" / retch / look around stupidly ate the command — the walker tries again instead of counting the exit as failed and routing round it.
- **Only lines about you set conditions.** "Vexx casts poison bolt upon you" comes before the roll; a resisted spell no longer marks you poisoned.
- **Your stat effects are the truth.** A blind / held / stunned / confused that the `st` effects list doesn't show any more is cleared (we missed the wear-off line) — no more stalling for minutes on a stale "held".
- **Players found hiding.** "You see Sneaky hiding in the shadows" — a search found a player in your room: added to the room's players, logged, and the Enemy hang-up applies.

## 0.8.46

- Great Pyramid, for real this time: MME says the 'push block' that opens a wall is done in a *different* room (push the block in 12/1808 and the north wall of 12/1811 opens). Paths now walk over to that room, push, come back and go through — 44 exits like that across the realm. Pushing in the wrong room ('Your command had no effect') is gone.

## 0.8.45

The rest of the first pMUD sweep:

**Combat & spells**
- Spells are timed to the game's round: once the round has ticked over since your last spell, the next can
  go — buffs and heals no longer wait a fixed 4 s.
- The `st` effects list is the truth for blesses: one that isn't listed is down (a dispel, a missed
  wear-off message) and gets recast. Durations like `(1:52)` and `(2m 5s)` are read too.
- A monster winding up a spell ("makes a quick grasping gesture", "speaks a vile word"…) keeps the round
  free of blesses for a moment.
- Spells tab → "Cheapest spell for monsters under N exp": trash gets the cheap spell, the big one is for
  what's worth it.
- No sitting down to rest while poisoned (the stings break it) — unless you have a cure set, which goes
  first.
- MA ↔ KAI prompts are separate pools (the max starts over when it switches).

**Party & safety**
- 20 s of silence in the middle of a fight = the line's dead → reconnect (was 90 s).
- A big hit on the druid asks `par` straight away, so heals land sooner.
- The druid knocked down / stunned / held → the walk waits 12 s for him.
- You type a move yourself → the bot keeps its hands off for 6 s.
- Hanging up on PvP telepaths the party "*Attacked* at 12/335 — … — hanging up!" first.
- Hang up on monsters: right-click one on the screen → "Hang up whenever … shows up" (PvP tab list).
- Safe rooms: right-click → "Safe room: never start a fight here" (it still fights back).

**Walking & data**
- Restarting remembers the room you were in, so look-alike rooms aren't a guess.
- "No exit" in a dark room → asks the board where you are instead of guessing again.
- **↶ Back** button (and Alt+B): one step back the way you came.
- A closed or locked door on screen helps tell look-alike rooms apart.
- The Golden Phoenix maze's fake links aren't walked.
- What you carry stays current between `i`s: picked up, dropped, sold, worn, removed.
- Your quest flags are read once a session (`abil`) and kept for next time, so routing knows which quest
  gates you've opened before it plans.
- Combat tab: "backstab weapon" — wielded for a `bs`, then your usual weapon again.

**From the second look at pMUD (Great Pyramid and friends)**

- Go to no longer gives up when the only way in is an exit that failed earlier (e.g. the Great Pyramid's 'push block' wall): it tries it again, and a push that didn't work is retried with MME's next wording ('push square block', 'move block').
- Great Pyramid level 4 walks the 22-move path that actually works (`w w n n n n e e s w s s e s e e n n n w
  s u`) — the maze changes as you go, so MME's shortcut doesn't.
- The level 2 doors that "need 1000 picklocks" are timed doors: MudPilot waits and tries again each
  second (up to 2 minutes) instead of picking, bashing and giving up.
- Sea rooms (they throw you somewhere random) are never walked into — the boats are the way across.
- "You lose N experience" comes off the session's exp; "You don't see X here!" means look again.

## 0.8.44

- **Goto by room number.** Type it in the Goto box and press Enter: `12/2002`, `12 2002`,
  `map 12 room 2002`, or just `2002` (the room on the map you're on comes first, the same number on other
  maps listed under it).
- **Goto a party member.** Type the start of their name (`rev`) in the Goto box: MudPilot telepaths them
  `@where` and walks to the room they answer with (works with MegaMUD's answer too).

## 0.8.43

- **Rooms left, counting down.** The step counter in the status bar now shows how many rooms are left
  (Go to: until you get there; a loop: left this lap), and the status says "Going to … — 212 rooms to go".
- **Loading screen.** MudPilot opens on a moonlit keep with a gold progress bar and what it's loading
  (settings, the map, your paths…), builds the window behind it, and then opens full-screen
  (Settings → Other to open it windowed).

## 0.8.42

- **The Great Pyramid routes.** MME has the sphinx answers — they're talk topics on the stone sphinxes
  that open the way up (`ask sphinx fire`, `ask sphinx sun`, `ask sphinx stars`, `ask sphinx e`). MudPilot
  now reads every monster you can talk to the same way (`ask <monster> <topic>`): what opens an exit
  becomes that exit's action, what takes you somewhere becomes a way to go. ~3,300 more rooms reachable.
- **Fixed:** MME's `remoteaction <room> … <exit>` — the last number is *which exit* (0 = N … 8 = up),
  not a map. Room commands now open the right exit.
- **Level 4's arches:** an exit that casts something on you that teleports you away (the pyramid's
  "fail" arch, the Ebon Blade's gloomy teleport) isn't walked; a quest-gated "pass" arch is, if your
  quest flag lets you through.
- **Left behind:** "The druid is no longer following you" now always holds the walk and goes to get him
  — even if he's still in the room that second (he usually isn't for long). MegaMUD's @where answer
  (`{Eastern Road (Exits: N,NW)}`, no room number) is placed on the map by name and exits, nearest first.
- **No more '@party go path' by default:** MegaMUD followers follow a typed exit by themselves, so saying
  it as well sent the druid straight back out. Now it's only said for a command a follower didn't follow
  last time (learned), and MudPilot goes to fetch them that time.
- **Hang up on enemies, not everyone.** "Users" (hang up when any player shows up) is off — it had come on
  through the Auto/Manual mode defaults; your saved setting is switched off once. MudPilot hangs up only on
  players marked **Enemy**: right-click their name on the game screen → "Enemy (hang up when they show
  up)", or Game Data → Players.
- **Conversations:** a `/name @where` you type yourself, and the answer to it, show even with bot traffic
  hidden.

## 0.8.41

- **Actions in the Conversations box:** socials — "You spit.", "The druid grins at you!", "Bob waves at
  The druid" — show there too (orange), from the game's 64 actions and how each is worded for you,
  someone else and a target. Filters → Actions turns them off.

## 0.8.40

Debugging tools, so a bug can be found from a recording instead of a pasted log (from pMUD):

- **Session recordings.** Every session is quietly recorded to `data\traces` — what the board sent, what
  you and MudPilot sent, the log, and MudPilot's decisions. Passwords never get in: anything typed at a
  password prompt, your saved password, and any password the game prints are written as (hidden); the
  settings copy has your user name, passwords and tokens taken out. Kept to 8 files / 150 MB.
  Settings → Other to turn it off.
- **Help → Save debug bundle (zip for Claude)…** — the last two recordings, today's log, errors, a freeze
  report if any, the diagnostics and your settings (cleaned), in one zip to attach in the chat.
- **Replay.** A recording can be run back through MudPilot offline (`python -m mudpilot.replay <file>`),
  on a virtual clock, and what it sends this time is compared with what it sent then. The same bytes can
  also be fed a line at a time or all at once, to catch bugs that only show up on lag.
- **Fixtures.** A slice of a recording plus what should (or shouldn't) be sent becomes a test that's
  replayed on every test run — a bug fixed from a log stays fixed.
- **Decisions in Copy diagnostics:** the last 25 things MudPilot decided and why — which spell and why,
  each step sent (from, to, how sure of the room), ways round, Eco skips, walls.
- **Window-freeze report:** if the window stops answering for 8 s, where every part of MudPilot was stuck is
  written to `data\ui_freeze.log`, and MudPilot says so when it comes back.
- The log says how long MudPilot took to start.

**And the rest of the pMUD list:**
- **Boats.** MME's paid passages (`secure passage to terra fuego` at 14/759, and the other Tal'kiran
  routes) are routed through: the fare is checked, the voyage counts as its time at sea, and while you're
  aboard the walk waits instead of thinking it's lost — then carries on from the landing.
- **Traps:** Settings → Other → "Disarm traps…" (thieves): `disarm trap <dir>` before a trapped exit,
  wait for "successfully disarmed" (two tries), else walk on through.
- **Bank run for tolls:** short for a toll gate on the path? Off to the nearest bank, withdraw the
  difference, back on the path (once per path per 10 min).
- **Protective gear:** walking into a room MME says casts something nasty on you, while carrying an item
  that negates it → it's put on first.
- **Item rules** (Loot tab → Item rules…): per item `max N`, `keep N`, `drop`, `never`, `get` — and
  nothing is picked up that would put you over your encumbrance.
- **Corpse recovery:** finding your own corpse → `recover corpse <you>`.
- **Quest steps from MME:** every textblock that raises a quest flag is indexed (who to talk to, what to say,
  what it needs). Window → Quests lists your quest flags against them with the next step, and "No route"
  names the step that opens a quest gate. "Read them from the game" also checks your flags (`abil`).
- **Paste box:** pasting several lines into the command line asks where they go (say / gossip / gangpath /
  broadcast / as commands) and sends them one at a time, split at the game's 127-character limit.
- **Right-click the game screen:** Copy, Copy this line, Go to a room the line names (`10/23`,
  `Location: 10,23`), Never attack a monster the line names.
- Remote replies are split at 127 characters (the game cuts longer lines).
- Map data v8 (room spells, items that negate them) — re-imports itself on first start.

## 0.8.39

From a line-by-line comparison with pMUD (all ~476k lines of it), tiers 1 and 2:

**Fixes**
- A prompt someone types into chat (`Vel gossips: [HP=5/MA=0]:`) is no longer read as your HP.
- No reconnect while you're in train stats / the character editor, browsing the BBS menus yourself, or with
  auto-enter off — only a login that's really stuck.
- Spell learning counts every round of a fight, not just the first (the game repeats the spell by itself),
  so MudPilot learns which spells work about 5–10× faster.
- Flux: a late or lost `abil` reply means "don't know yet", never "flux is down" — no more rerolling a good
  flux. A fizzle doesn't count toward "max casts in a row".
- Heals, cures and party blesses wait for the next round instead of colliding with this round's spell.
- Detours have retry limits: a move that fails twice is routed round; an unplaceable room after a move means
  look / `pro`, not the old move again. The way back onto a path honours the avoid list and your keys.
- Hidden exits: `search`, wait for "You found an exit…", search again (3 tries), then go round.
- Ability names like `Conquest1(208)` and `Damage(-MR)(17)` are read.
- After a death, your old inventory is forgotten until the next `i`.
- "Bob moves to attack you!" counts as PvP — the earliest warning there is (your own party's area attacks
  don't).
- Leading: the party check never lapses on a long walk, and MudPilot won't walk on an old one.

**New**
- **Keys:** a locked door with its key in your pack gets `use key <dir>` first, then pick, then bash.
- **Ways round:** a door that won't open, a search that keeps missing or a move that goes nowhere is
  remembered for 30 minutes and routes go round it instead of stopping.
- **Portals with the party:** leading through `go portal` / `dive sinkhole`, MudPilot says
  `@party <command>` first, then waits (up to 30 s) for everyone to turn up on the far side.
- **Aid:** `aid <name>` when a party member drops to the ground bleeding.
- **Party wait** for mana too (below 20% → until 60%), and once waiting, until they're well back up
  (HP to 90%) — no more stop-start. Settings → Party.
- **Another healer's heal** is noticed: no double heal off an old `par`.
- **Stunned:** everything holds until it wears off, then starts fresh.
- **Spell immunity** from MME (immune below level N, nonliving) — no mana thrown at monsters a spell can't
  touch. "Your weapon has no effect" is remembered: no swinging forever.
- **Look-alike rooms:** the twin with an exit back to where you just were, or whose lair holds the monsters
  standing there, wins.
- **Sleep:** if MudPilot was paused for 45 s+ (the PC slept), it drops the line and comes back in fresh
  instead of acting on an old screen.
- **Light ahead:** once you've had to light a dark room, MudPilot lights up *before* walking into rooms MME
  says are that dark.
- **Best spots** uses MME's lair refill delay per lair until it has timed them itself.
- Map data v7 (lair delays) — re-imports itself on first start.

## 0.8.38

- **Best spots tells the truth about bosses.** A boss on a regen timer (Tasloi Village's massive fanged
  spider, 3 h) no longer counts as a kill every lap — it's worth its exp ÷ regen hours, at half that since
  you won't get every spawn. A monster MME limits to one in the realm (the Farmstead Scarecrow,
  GameLimit 1) counts once a lap however many lairs could hold it. Farmstead and Tasloi drop from
  26M and 14M/hr to what you'd really make. The loop builder uses the same numbers.
- **"Starts at" column** in Best spots: the room number and name each loop starts from, to look up in MME.
- **Best spots is about 50× faster** (seconds, not minutes): it was re-reading your whole spell list for
  every lair. Fights pick spells faster too.
- The search window updates safely from the background search, and if the search fails it says so instead
  of staying blank.
- Map data is v6 (monster GameLimit); a board you imported yourself re-imports itself on first start.

## 0.8.37

- **No more double-casting.** The game repeats your attack spell every round, so MudPilot never sends it
  again while it's working: an area spell (esto) keeps going until the fight ends, and a single-target
  spell keeps going while its monster is still here — even if the room list comes back in a different
  order or someone walks in. Before the fight starts, one cast and then a wait for *Combat Engaged*,
  whatever the picker thinks next. (Sending it twice was toggling *Combat Off* / *Combat Engaged* and
  losing the round.)
- Party sync only asks once: a party member on MegaMUD answers `@mpsync hi` with "{command invalid or not
  allowed}" — MudPilot now remembers that for a week instead of asking every session. If they start using
  MudPilot, theirs says hi to yours and syncing starts straight away.

## 0.8.36

- Fix: 0.8.35 wouldn't start once MudPilot had learned an exit from your walking (it wrote to the log
  before the log existed).

## 0.8.35

- **Everything MME's textblocks say is on the map.** A room's commands are now read the way the game runs
  them, all the way down the chain (`text N`, `random N`) — so a command that *casts* a teleport counts too.
  `dive sinkhole` at Scorching Desert, Sinkhole (12/1075) casts *sinkhole* (teleport to 12/2224, level 20+):
  that's the way into the Crumbling Temple, and Go to uses it. 275 command-teleports on Paradigm; from
  Silvermere the router can now reach about 51,000 of 57,600 rooms (it was about 23,000). What's left is
  behind class / race / alignment / quest gates or keys. Needs: level, class, race, items, quest abilities
  and cash are checked; a skill roll or random outcome counts as "a few tries".
- **"No route" explains more:** "opened by typing 'lift portcullis' in 3/909 first", "'go courtyard' needs
  level 60+, ability 126 ≥ 50", and monsters that take you somewhere when you talk to them.
- **Exits read right:** "Level: 64 to 0" means 64 and up (was: never); Ticket/Item exits need the ticket;
  Cast exits (a spell cast on you as you pass) are walked, a little dearer.
- **No more typing into walls.** If a step says `e` but the room on screen has no east exit (48 rooms called
  Rocky Trail…), MudPilot asks the board where it is (`pro`), then takes the map's way to where that step goes.
- **Set talk slow.** "Your command had no effect." after saying `@party go portal` → said again as
  `.@party go portal`, and from then on with the `.`. If the `.` gets said out loud, it's dropped again.
  `pro`'s "Talking speed: Slow" sets it too.
- **Eco travel** (the **Eco** button, Settings → Combat): on the way somewhere (Go to, or a path that isn't a
  loop) walk past bandits, thugs and little spiders. Still fights anything worth the exp (level × 20 by
  default — sandworms at 47, yes; bandits, no), anything that hits harder than 8% of your max HP, and
  everything on you once HP drops below 60%.
- The recover password `pro` prints is shown as (hidden) on screen as well as in logs
  (Settings → Other to show it).
- Map data is v5 — the bundled maps are already updated, and a board you imported yourself re-imports
  itself in the background on first start (about 30 seconds).

## 0.8.34

- **Ways MME's map doesn't have** (the Small Pyramid / Crumbling Temple: MME has no exit in at all): MegaMUD paths that walk them now match anyway — the move MME is missing is bridged to the room the path says comes next — and that move goes on the map, so Go to can use it. Walk one by hand (type the command, end up somewhere MME has no way to) and MudPilot learns it too. Saved per board (`learned_exits.json`). "No route" with nothing blocking now says MME has no way into the area and how to teach it.
- **Named holds** (from pMUD): everything that stops the walk — @wait, a dropped member, a message rule (held), mortally wounded, drift — is held by name, and only that thing lets go. Copy diagnostics lists each one.
- **Arrival placed by the path**: after a step, if the room shown (name + exits) fits the room the path said comes next, that's where we are — look-alike rooms can't send the tracker to a twin. (Not when the tracker saw we stayed put.)
- **Drift policy**: knocked off the path more than 6 times in 5 min (or the same detour 3 times) → stop moving 10 s, look properly, carry on; again within 10 min → stop and say so. Replans at most every 0.8 s.
- **Never re-sent**: a party command (`.@party go portal`) or a toll/fare move that got no answer stops instead of going out again (twice through a portal / paying twice).
- **Doors opened first**: "closed door east" in the exits → `open east` before walking into it; a locked one goes to the pick / bash tries.
- **Kills credited by their own death line**: each exp line goes to the monster named in the death line above it (and that one leaves the room list), so an area spell's three kills land on three monsters, not all on the target.

## 0.8.33

- **MME room commands**: rooms whose hidden exit opens with a command (Small Pyramid, Living Area: `say gazmuldduhaz`) now route — MudPilot says the word and walks through. Map data v4 (re-imports itself; bundled boards updated).
- **Quest-ability exits** ("Ability: 134 w/value 9 to 9999"): when a route is blocked by one, MudPilot asks the game (`abil 134` …) and plans again with your real values. The No route message says what yours is.
- **Mana throttle never drops to a toy spell**: saving mana still picks the cheapest damage per mana, but only among spells doing at least half of the hardest one's damage (no more magic missile at level 47). Spell efficiency gets the same floor, and goes at most 2 steps down (Spells tab).
- **No spell switch mid-fight**: once a spell is going on a monster, a mana-throttle flip doesn't change it (that sent a second cast, restarted the fight with *Combat Off* and lost a round); the new choice starts with the next monster.
- **Resync to the nearest step**: after a hiccup in a loop through look-alike rooms (Rotting Glade, Trail…) it picks the matching step closest to where it was, not one 20 steps back.
- "Rest: up on the tick" no longer fills the log 25 times a second.

## 0.8.32

- **Two MudPilots tune spells together:** when a party member runs MudPilot too (0.8.32+, party sync on), they stop tuning separately. One decides: the party leader if it runs MudPilot, else the first by name. It changes **one caster at a time**: whoever is doing the most damage tries one step weaker for 6 kills while everyone else keeps their spell. It judges the whole party: kill time, and mana per kill added up across both of you (the other MudPilot reports its mana quietly by telepath). Kills nearly as fast for at least 10% less party mana → keep it. Slower → back up, and that step is off the table for 30 min for that caster. When you're both nuking and things die in about a round, that counts as overkill too. In testing it settled on dfir + dfir where magm + magm was overkill, and stayed there. If the other MudPilot leaves or goes quiet, each goes back to tuning alone; a party change starts again from the hardest spells.

- **Spell efficiency reads Paradigm's spell lines properly:** "A withering blast of dragonfire sears drooling geist for 343 damage!" doesn't say whose it is. It now belongs to whoever just gestured ("You make a complex circling gesture!" / "The druid makes a sweeping gesture!"). Before, dragonfire kills weren't counted at all, so a monster that had been tried on dfir never got judged.
- **Monster variants learn together:** large / nasty / tall … versions ("nasty drooling geist", "large drooling geist") share one tuning, so each step needs about 12 kills of the kind instead of 12 of every variant.
- **No double cast at the start of a fight:** a second `dfir geist` before *Combat Engaged* came back restarted the fight (*Combat Off*) and lost a round. Same for melee.
- **Your spell per monster** (Game Data → Monsters, double-click): pick the spell to hit it with, or melee only, optionally for all its variants. Your choice beats the automatic pick and the learning. A "My spell" column shows what you've set; tick "Only monsters I've set a spell for" to list just those.
- Copy diagnostics shows where spell efficiency stands for each monster.

### Ideas from pMUD (Phrixas's client)

- **Boss hunting / boss farm** (Bosses tab): tick **Hunt** on a boss and MudPilot goes to kill it when its respawn time comes, sends `get all` once it's dead, then goes back to what it was doing (the loop, the path, or the spot it was standing). Several due at once → it does them all, nearest first, before going back. Once per spawn, never more than N steps away, and Stop always wins. New columns: Kills and Next spawn, plus "Next ticked boss: … due in …".
- **Gear modes** (Loot tab): capture what you're wearing as Base / Combat / Rest / Meditate / PvP; MudPilot swaps it by itself (mana-regen gear while meditating, and so on).
- **Bank and shop trips** (Loot tab): at the end of a lap, deposit when carrying N copper, sell listed items at the nearest shop that trades in them, restock supplies ("healing potion 3-10"), then back to the loop.
- **Party comeback** (Party tab): a member drops → the loop waits (5 min by default); when they log back in MudPilot asks them @where, walks there, invites them again and goes back to the loop. Following and the party breaks → you ask the leader `@comeback <your room>`.
- **MegaMUD Messages** (Game Data → Messages): MegaMUD's messages file works in MudPilot. Blind / confused / poisoned / held / diseased come from it (held = no walking until it wears off); "ends combat", "last action failed", "check the room", "wait for it to wear off", "rest to full", "don't rest" and hang-up rules all act. Ships with the 841-entry file pMUD imported (its replies and hang-ups stay off until you press Make them mine or import your own). Death lines MudPilot didn't know land in **Needs review**.
- **Area-spell safety** (Combat tab): no area spells while a player outside the party is in the room, while it isn't sure who's here, or for 5 s after the party breaks. "You have already cast a spell this round!" now waits for the next round.
- **Smarter routes**: class / race / alignment / ability exit gates (when you lead, a class gate has to let the whole party through), toll exits you can afford, traps cost extra so the way round is taken when it's close, spell traps only when much shorter (off by default). Settings → Other → routing.
- **Conversations** redone like pMUD's Chatter: View / Filters / Actions / Font / Colors menus, a Search box with Find Next, timestamps, and a line to type into with **Split ;**.
- **Extras**: sounds per event (Phone alerts tab), scheduled actions (log on/off, relog, go to, loop, command — Window menu), track a player with `trac` (Window menu), XP leaderboard of everyone's exp/hr from `top 200`, quests pages (`? questlist`, `? questflags`), and a Magic 8-Ball for gossip (off by default).

### Fixes from pMUD's year of real-game testing

- Party rows with no mana bar (Kai classes), negative HP or `[Invited]` no longer wipe the whole party list; "Your party has been disbanded." and "X is no longer following you." update it.
- "Another player*" in *Also here* is the party member another player (the `*` made him look like a stranger — area spells were always blocked and "hang up on players" could hang up on him).
- A failed `look <dir>` no longer swallows the next real move.
- Exit lists that wrap onto a second line are read whole; a dark room with no title keeps the place the move led to.
- Refused moves also include "A strange power holds you back", "You fumble in confusion!", "You look around stupidly…" — no more false steps.
- The party-follow line "-- Following your Party leader north --" moves a follower's map with the leader.
- Sneak: a move that arrives without "Sneaking..." means sneak was lost; "You don't think you're sneaking." too.
- Chat can't fake the game any more ("Bob gossips: you have been killed" isn't your death); 0-exp lines aren't kills; every exp line triggers a fresh look.
- Negative-HP prompts (mortally wounded) are read; jail ("dragged off to jail") drops the planned move.
- More monster arrivals/departures noticed ("thunders in from the east", "suddenly forms beside you", "out of the room to the west").
- Party damage no longer counts as your spell's damage when learning spell damage; "Bob casts merciful grace upon you!" isn't PvP; invites "to follow him" are invites; "You took …" counts as a pick-up; the who list drops the trailing V/S flag from gangs.
- Quiet line check: a minute with nothing coming in → a bare Enter; no answer in 20 s → reconnect. Stuck at the menu 45 s → reconnect.
- A death clears every queued goto, detour, errand, summon, boss hunt, trip, re-invite and comeback.

## 0.8.31

- **Invite → @join uses the full name:** after `invite re`, MudPilot waits for "You have invited the druid to follow you." and telepaths `/the druid @join`, so a short name can't land on the wrong player (Reveal).
- **Spell efficiency** (Combat → Spells, on by default): every monster starts on your hardest-hitting spell. When you're doing ≥75% of the damage (the party hardly gets a swing in because things die to your nuke), it tries the next weaker spell on that monster for 6 kills. Nearly as fast (≤15% slower) for ≥10% less mana → it keeps it, and may try weaker still. Slower → back up, and that spell is left alone for 30 min. Dangerous fights, bosses and a party change always go back to the hardest spell. The Log says each switch and why.
- **One move at a time:** after a step goes out, MudPilot waits for the game to answer (new room, or "you can't go that way") before sending anything else — at most 10 s, then it looks and carries on. Fixes `go hole` being sent 10× on a laggy realm. If the same move from the same room gets nowhere 4 times it looks around; 8 times, it stops and says so.
- **Low-HP hang-up fires once:** coming back in still under the line doesn't hang up again straight away; it re-arms once HP is back over it (falling another 10% meanwhile still hangs up).
- **PvP covers the whole party:** A player hitting anyone in your party ("Bob backstabs the druid for 400 damage!") hangs you up too — before the next combat round. If they killed him, MudPilot sends `get all` (PvP tab, "Party member killed: grab first") and then hangs up, still before the next round.
- **@pvp on / @pvp off** (from a party member, Settings permission): on = fight back and defend the party, no PvP hang-up (the low-HP hang-up still works); off = hang up on PvP against anyone in the party. `@pvp` alone says which.
- **Re-invites your party** after a drop or hang-up (Connection tab, on by default): whoever was following you gets `invite`, then the @join telepath.
- **Locked doors you can bash** (green metal key…) no longer block Go to/loops when you don't carry the key — it walks and bashes. Off: Settings → Other → routing.
- **No more `sn` spam** with monsters in the room (the game won't let you sneak then).
- **Help → Copy diagnostics** (Ctrl+Shift+D): one paste with why it isn't moving, the route, log and screen (passwords hidden).

## 0.8.30

- **Go to reads your keys first:** if MudPilot hasn't seen your inventory yet, it types `i` before planning, so doors your keys open (Thrag's green metal key…) count. Before, it could give up on the spot.
- **No route = a pop-up saying why** (which exit, which key), not just a log line.
- **MME's odd action counts** ("Needs 1278 Actions" on the Gigantic Cavern passage) no longer lock an exit whose action is listed (pull switch).
- A closed Path builder can't swallow Go to clicks any more; any error planning a route pops up instead of failing silently.

## 0.8.29

- **Fix — map data upgrade on Windows:** the check that swaps in the new map data could misread the version on paths with spaces (e.g. "Claude projects") and skip the upgrade, so goto/loop still couldn't get out of Rotting Glade. It reads the file header now, and an old map re-imports itself in the background if its MME file is still around. The Log tab says which map data is in use ("Map data: … data v3, 299 exit actions").
- **Analyze a loop** (Paths → right-click a loop, or More → Analyze selected loop…): room by room, what spawns, how much it could hurt you, HP needed, risk, bosses/traps/locked exits, exp/hr.
- **Best spots for me** (Paths → More): ranks the hunting areas you can reach for your character and party, builds a loop in each, calibrated on your own loops. Build loop & go.
- **@where** always says map and room number; **@ac** reports AC/DR from `stat all` (vs evil/good, blesses on).
- **`pro` → yellow "You are in map 1 room 1810 — name" line in Conversations.**
- **Passwords the game prints (`pro` shows Recover Password) are never kept** in the timeline, death replays or reports.

## 0.8.28

- **Fix — Go to from Rotting Glade (and ~190 other places):** MME keeps the action that opens some hidden exits (e.g. *pull lever* at Small Chamber 10/4) in a spare column; MudPilot now imports those, routes through them and types the action first. The bundled Paradigm/Stock map data is rebuilt (your old copy is kept as world.db.old).
- **No route?** It now says so on screen and names the exit in the way, instead of sitting idle.
- **Goto list:** each room once (no more "Bank of Godfrey-1 297-1 297").

- **Auto-tune is a fair test now:** each trial starts in the loop's first room at full HP and mana (getting there and topping up isn't timed), runs whole laps (when time's up it finishes the lap), and whatever it ends short of full is charged as resting time. Rotation pauses during a test.
- **Help → Remote @ commands:** every @ command with an example.

## 0.8.26

- **Loop builder** (Paths → More → Build a loop from the map…): loops through the best lairs near a room, straight from the MME map, with a rough exp/hr each. Save, or save and run.
- **Danger check** (Combat tab, on): learns what each lair really costs you in HP; before a lair it rests to enough HP first (optionally stops if even full isn't enough). MME's numbers alone only give a heads-up.
- **Dangerous fight opener** (Combat tab): curse first (e.g. `mist`) when a fight looks dangerous — expected damage ≥ X% of your HP, 3+ monsters, or a boss — then the hardest-hitting spells.
- **Loop advisor:** every 10 laps, and at the top of Loop stats: better loops at your level, this loop's trend, empty lairs, deaths, what a built loop could do.
- **Gear upgrade alerts** (Loot tab): armour better than yours, seen or picked up; optional pick up / wear.
- **Party sync** (Party tab, on): MudPilots in a party share rest/HP/mana and rest together.
- **Timeline** (Window → Timeline): what it was doing minute by minute, events, click for the screen at that moment.
- **Death replays** (Window → Deaths): HP over the last minute, who hit you, and what might have saved it.
- **Sync between PCs** (General tab): characters, settings, paths and everything learned, merged through a shared folder.
- **Command line:** `;` = Enter (`e;mist;.@do sand;simp dragon`), `;;` = a real `;`. Also works in the conversation box. `@do` with `^M` runs each part.
- **Fix:** your own telepaths show their text in Conversations even when you shorten the name (`/phrix …`).

## 0.8.25

- **Auto-tune resting** (Health tab → Auto-tune resting…): tries your rest settings, "rest less often", "rest longer" and both, 30 min of looping each, and keeps the one that made the most exp/hr. Safe HP floor; a death or closing MudPilot mid-test restores your own settings.
- **Lair pacing** (Health tab → On a loop): learns how long each lair takes to refill; if the next one isn't ready and you're not full, rests here meanwhile.
- **Loop rotation** (Paths → More → Loop rotation…): rotate between loops when a lap's lairs come up mostly empty, or every N laps. Exp/hr keeps counting.
- **Lag meter:** 10-minute average / worst board response in Stats; a log note when the board's been slow.
- **Phone control** (Phone alerts tab, off by default): type status, stop or hang up in the ntfy app.
- **After a death** (Health tab): stop and stay put, or hang up. Never walks the loop again by itself; your phone gets where and what killed you.
- **History** (Window → History): exp/hr by day and by loop, with a chart.
- **@summon** (needs "Move me" on the Talk tab for that player): `@summon 10 297` sends a MudPilot there; plain `/Name @summon` adds your room automatically.

## 0.8.23 — overnight runs

- **Auto-reconnect** after a dropped line: reconnects in the background (no frozen window), backs off up to 5 min between tries, logs in, enters the realm and carries on with the loop. A line that goes silent (sent a command, no reply for 90 s) is dropped and reconnected too. Never after a hang-up or Disconnect. Settings → BBS.
- **Rest diagnosis:** every rest is logged — why it sat down (HP / mana / waiting on someone), how long, what it got back, why it got up. Stats → *Why it rested* and *Rest log…*; also in reports.
- **Smarter resting** (Health tab): learns the regen tick; gets up on the tick when it's only a sliver short; solo, takes one more tick when that fills you up.
- **Mana throttle** (Health tab, on): near the mana rest line it uses the most mana-efficient spells (0.8.207: it still stops at the line).
- **Attack on room entry** (Combat tab, on): walking into hostile monsters, the attack goes out first.
- **Leader watch** (Party tab, on): following someone who drops/logs off, or getting left behind — waits, rests up and tells your phone.
- **Phone alerts tab:** all ntfy alerts in one place, plus the **stuck watchdog** (off by default), the **morning summary** (off by default) and **boss due back** warnings.
- **Daily log file** in `data\logs` (kept two weeks).

## 0.8

- **Bundled boards:** Paradigm (default) and Stock MME data come with MudPilot (`MME data\` has the original files). Put MegaMUD paths in `data\boards\Paradigm\paths` (or `Stock\paths`); subfolders are fine.
- **Layout:** MUD window two-thirds of the width; conversations top-right and map bottom-right, half each. Drag to resize (remembered), **Minimize** the map panel, pop the map into its own window, Window → Reset layout.
- **Fonts:** Options → Font… for the MUD window and the conversation box.
- **Map:** regen rooms red, trap rooms with a yellow **!**; hover for spawns and trap damage.
- **Conversations:** MegaMUD colours and wording, enter/exit/disconnect lines, every channel toggleable.
- **Status bar:** path file, step, lag, what it's doing (resting/meditating to full, waiting for a party member, fighting), loop and lap, exp/hr and mana per tick. The Party box marks the leader (★) and who the leader is waiting on.
- **Responses (Settings → Responses):** team commands such as `br nuke`, `br bs Bob`, sneak, hide, hold, track and attack, triggered by your party/Friends only by default; track alerts tell the team (broadcast, gangpath, say or party telepath) when you track players.
- **Combat calculator (Window menu):** your melee and spells against a monster, how hard it hits you (MME's monster attack simulator) and rounds to kill or be killed.
- **Cat-proof keyboard:** keys pressed on the MUD screen or map go to the command line. Nothing stops the bot or the output.

## 0.7: MegaMUD's Spells, Party, Talk, Auto-roam and Other tabs

- **Spells tab:** minor and major heal (each with its own HP %), HP regen (cast when you rest), mana regen (cast when you meditate), a spell for when HP or mana tops out, max attack casts per fight, and cures for blindness, poison, disease and being held (Freedom), plus room light. MudPilot cures when the game says you're poisoned, blind, diseased or held; there are ignore boxes and "cures before minor heal".
- **Bless timing:** a timer bless recasts at the spell's real duration from MME minus 15 s (adjustable), e.g. blur lasts 210 s, so it's recast every 195 s. MudPilot learns each spell's start message the first time you cast it and its wear-off message the first time it wears off, so it knows when a bless is really up. You can edit both. **Re-import your MME file once** (File → Import MME database) to get spell durations.
- **Party tab:** party heals (minor/major at a %, and an area heal when N members are below a %), heal-first priority players, request healing, Party Bless 1–4 (blank seconds = duration − margin, `{name}` = bless each member), and MegaMUD's options: heal party over self, rest healing applies to party, area over major, par after combat, attack in reverse order, attack what the leader attacks, attack last, defend party when PvP, auto-share cash, help leader bash, say/ignore @panic, ignore @party / @wait, max monsters/exp in a party, leader waits for hurt members (for at most N minutes), `par` every 5 s (default), @wait / @ok.
- **PvP spells:** a list cast in order, one per round, at the player you're fighting, each recast every N rounds. Example: mystic mist every 25 rounds, then sleep every round; melee when nothing's due. MudPilot fights back when attacked if "fight back" is on and PvP hang-up is off, defends the party if that's ticked, or you can start a fight from the PvP tab.
- **Talk tab:** log conversations, greet new players, disallow all remote control or only from gangpaths, keep N conversation lines, auto-AFK after N minutes or when minimized, typing cancels AFK, AFK reply and refused-command reply.
- **Auto-roam:** wander through the exits you tick (doors opened where allowed), with optional commands for special rooms. Start it from the tab or make it the default task.
- **General:** back up settings files (one copy a day), show or hide the toolbar.
- **Path builder** (Window menu, or Paths tab → Path builder): build MegaMUD paths and loops from the map without walking them. Add rooms by number, by name or by double-clicking the map; legs are routed through MME's exits; then save as a normal .mp file.
