"""Where every setting lives in the Settings window: Basic, then Advanced's 12 topics, each split into sections that
start folded (docs/settings-reorg/PROPOSAL.md, approved 12-30). Data only: settings_advanced draws it, and the search
box, the "more…" links, the green "changed" dots and "Reset this section" all read this one table.

Key names never change and nothing here rewrites a saved file. A merged control (section 4 of the proposal) reads the
old keys and writes them only when the player changes it (settings_editors).

Rows (each lists the setting keys it shows, for search / dots / reset):
  chk(key, label)                         a tick box
  spin(key, label, lo, hi, after, hint)   label [n] after   hint
  ent(key, label, width, hint)            label [text]      hint
  cmb(key, label, values, width, hint)    label [▾]         (values may be (value, shown) pairs)
  radio(key, label, choices)              label (•) a ( ) b
  line(part, …)                           several on one line: "text", C(key, label), S(key, lo, hi), E(key, width),
                                          K(key, values, width), H("grey hint"), B("button", "editor function")
  ed(name, keys, text)                    a special editor from settings_editors (tables, lists, merged controls)
  note(text)                              a grey note
Options on any row: tip= (else the first key's tip from settings_tips), needs= (key, on, why): greyed unless that
setting is on (on=True) / off (on=False).
"""


def _row(kind, keys, label="", **o):
    d = {"kind": kind, "keys": [k for k in keys if k], "label": label}
    d.update(o)
    return d


def chk(key, label, **o):
    return _row("check", [key], label, **o)


def spin(key, label, lo=0, hi=999, after="", hint="", width=6, inc=None, **o):
    return _row("spin", [key], label, lo=lo, hi=hi, after=after, hint=hint, width=width, inc=inc, **o)


def ent(key, label, width=14, hint="", **o):
    return _row("entry", [key], label, width=width, hint=hint, **o)


def cmb(key, label, values, width=12, hint="", free=False, **o):
    return _row("combo", [key], label, values=values, width=width, hint=hint, free=free, **o)


def radio(key, label, choices, **o):
    return _row("radio", [key], label, choices=choices, **o)


def C(key, label):
    return ("c", key, label)


def S(key, lo=0, hi=999, width=5, inc=None):
    return ("s", key, lo, hi, width, inc)


def E(key, width=12):
    return ("e", key, width)


def K(key, values, width=12, free=False):
    return ("k", key, values, width, free)


def H(text):
    return ("h", text)


def B(text, fn):
    return ("b", text, fn)


def line(*parts, **o):
    keys = [p[1] for p in parts if isinstance(p, tuple) and p[0] in "cesk"]
    text = " ".join(p if isinstance(p, str) else (p[2] if p[0] == "c" else p[1] if p[0] in "hb" else "")
                    for p in parts).strip()
    return _row("line", keys, o.pop("label", None) or " ".join(text.split()), parts=parts, **o)


def ed(name, keys, text, **o):
    return _row("editor", list(keys), text, name=name, **o)


def note(text):
    return _row("note", [], text)


def sec(title, summary, *rows, sid=None):
    return {"id": sid or title, "title": title, "summary": summary, "rows": list(rows)}


OVERKILL = (("off", "the same spell"), ("cheaper", "a cheaper spell"), ("melee", "melee"))
SNEAK_MODES = (("smart", "only into lairs, or solo"), ("always", "every step"))
TARGET_PRIORITY = (("first", "1st"), ("second", "2nd"), ("third", "3rd"), ("last", "last"))
SPELL_PICK = (("damage", "most damage"), ("damage per mana", "most damage per mana"))
GEAR_ORDER = ("Three gear swaps can be on at once. In a fight the backstab weapon wins (Combat → Melee & backstab); "
              "for a rest, regen gear wins (Healing & resting → Regen spells & gear); then the Gear modes table.")

# ---------------------------------------------------------------------------------------------------- Advanced
TOPICS = [
    ("Combat", "Fighting with weapons and with spells, in one place. Your everyday picks are on Basic.", [
        sec("Melee & backstab", "backstab weapon, shields, run if it misses",
            line("Backstab command", E("bs_cmd", 14), "only with", S("bs_max_mobs", 0, 20), "monsters or fewer",
                 H("0 = any")),
            line("Backstab weapon", E("backstab_weapon", 16), "Normal weapon", E("main_weapon", 16),
                 H("blank = what I hold")),
            line("Shield with it", E("bs_shield", 16), "Normal shield", E("main_shield", 16), H("blank = none")),
            line(C("bs_remove_shield", "Take my shield off to backstab"), C("bs_run_on_fail", "Run if the backstab misses")),
            chk("bs_smart", "Skip the backstab on monsters it rarely lands on"),
            chk("bs_weapon_for_spells", "Normal weapon back on before an attack spell"),
            chk("auto_weapon_swap", "My weapon can't hurt it? Swap to one I carry that can")),
        sec("Attack spells", "how spells are picked, saving mana, opening spell",
            radio("spell_pick", "Pick spells by", SPELL_PICK),
            line(C("spell_efficiency", "Save mana: drop to a cheaper spell when the big one overkills —"), "at most",
                 S("spell_eff_max_steps", 0, 6, 3), "steps down, to one doing at least", S("spell_eff_floor_pct", 0, 100),
                 "% of its damage"),
            spin("spell_cheap_below_exp", "Cheapest spell for monsters worth under", 0, 10_000_000, "exp", "0 = off",
                 width=9),
            spin("spell_min_pct", "Skip spells it resists down to under", 0, 100, "% damage"),
            chk("spell_fallback_melee", "No spell worth casting? Melee"),
            line("Nearly dead (at", S("overkill_pct", 1, 100), "% HP or less): finish it with",
                 K("overkill_mode", OVERKILL, 14)),
            ed("mana_floor", ["spell_mana_reserve_pct"], "Keep % mana back — no attack spells under it"),
            line("Opening spell", E("pre_attack_spell", 10), "with at least", S("pre_attack_min_mobs", 1, 20),
                 "monsters", H("the PreAttack button")),
            ent("late_round_spells", "Cast these in the last seconds of a round", 12, "e.g. slep"),
            chk("aoe_safety", "No area spells near a player who isn't in my party"),
            line(C("drain_heal", "Low HP, last weak monster: drain it to heal with"), E("drain_spell", 8),
                 H("mages: dtch")),
            line(C("auto_scrolls", "After a level-up, buy and read scrolls for new spells"),
                 B("Look for scrolls now", "look_for_scrolls")),
            spin("spellcasting", "My Spellcasting stat", 0, 500, "", "0 = assume every cast lands"),
            spin("spell_dmg_bonus", "Extra spell damage %", 0, 300),
            spin("char_level", "Level until the game shows it", 0, 255, "", "0 = spell cap"),
            ed("spell_table", [], "Spells I know and how they do against this room · Re-read spells")),
        sec("Which monster first", "biggest threat, splitting a room, leader's target",
            ed("attack_first", ["target_biggest", "attack_reverse"],
               "Attack first: the biggest threat / the first listed / the last listed"),
            line("Two MudPilots in one room: I take the", K("target_priority", TARGET_PRIORITY, 6), "monster",
                 H("give each bot a different one")),
            chk("attack_leaders_target", "Following: attack what the leader attacks")),
        sec("Which monsters", "how many, neutral / good, never / only lists, luring",
            spin("min_mobs", "Only fight when at least", 1, 20, "monsters are here"),
            line("More than", S("lure_above", 0, 20), "monsters: pull a few out to fight", H("0 = off")),
            line("…in a party, more than", S("lure_above_party", 0, 20), "monsters", H("0 = never in a party")),
            chk("defend_out_of_range", "Always fight back when attacked, whatever the numbers"),
            chk("attack_on_entry", "Attack as soon as I walk in on hostile monsters"),
            chk("skip_zero_exp", "Leave monsters worth 0 exp alone (shopkeepers, guards)"),
            chk("attack_neutral", "Also attack neutral monsters (turkeys, shopkeepers…)"),
            chk("attack_good", "Also attack good monsters (guards — costs alignment)"),
            ent("ignore_mobs", "Never attack these", 34, "comma list"),
            ent("only_mobs", "Only attack these", 34, "blank = everything"),
            spin("party_max_mobs", "In a party, skip rooms with more than", 0, 999, "monsters", "0 = same as solo"),
            spin("party_max_mob_exp", "In a party, skip monsters worth more than", 0, 10 ** 9, "exp", "0 = no limit",
                 width=10)),
        sec("Dangerous fights", "rest before a lair, curse first, bosses",
            chk("danger_check", "Before a lair: rest up first if it could hurt too much"),
            chk("danger_stop", "…and stop the loop if even full HP isn't enough"),
            ent("danger_opener_spell", "Dangerous fight: cast this first", 12, "e.g. a curse — blank = off"),
            line("“Dangerous” = expected to cost", S("danger_opener_pct", 10, 200), "% of my HP, or",
                 S("danger_opener_mobs", 0, 20, 3), "monsters or more, or a boss"),
            chk("danger_big_spells", "Dangerous fight: hardest-hitting spells, forget saving mana"),
            chk("boss_big_spell", "Bosses: always the hardest-hitting spell")),
        sec("Travelling past monsters (Eco)", "what's still worth a fight on a Go to",
            chk("eco_travel", "On a Go to, walk past small fry (the Eco button)"),
            spin("eco_min_exp", "…still fight anything worth", 0, 10_000_000, "exp", "0 = auto", width=9),
            spin("eco_max_hit", "…or that hits for", 0, 5000, "or more", "0 = auto"),
            spin("eco_pack_pct", "…or a room adding up to", 0, 100, "% of my HP a round", "0 = off"),
            chk("eco_fight_holders", "In a party, still fight what can hold or stun"),
            spin("eco_hp_pct", "Fight back anything on me below", 0, 100, "% HP"), sid="Eco"),
        sec("When I take over", "leave my fight to me, damage line",
            chk("manual_override", "When I attack something myself, leave that fight to me"),
            chk("show_round_damage", "Show my damage after each round")),
    ]),
    ("Healing & resting", "HP heals, mana, cures and resting — for me and for the party.", [
        sec("Heal spells", "minor / big / biggest, mana limits",
            ed("heal_table", ["heal_cmd", "heal_pct", "major_heal_cmd", "major_heal_pct", "greater_heal_cmd",
                              "greater_heal_pct"], "Minor / Big / Biggest heal spell below HP %"),
            line("Only heal with mana above: in a fight", S("heal_min_ma_fight", 0, 100), "%   otherwise",
                 S("heal_min_ma_rest", 0, 100), "%", H("anyone under 30% HP: always")),
            chk("heal_before_run", "At the run line, try one heal before running")),
        sec("Healing the party", "party heal spells, group heal, who first",
            chk("party_heal", "Heal party members (the Heal button)"),
            ed("party_heal_table", ["party_heal_cmd", "party_heal_pct", "party_major_cmd", "party_major_pct",
                                    "party_greater_cmd", "party_greater_pct"],
               "Party heal spells: minor / big / biggest, below HP %"),
            line("Group heal", E("party_area_cmd", 10), "when", S("party_area_count", 2, 9, 3), "members are below",
                 S("party_area_pct", 1, 100), "% HP"),
            chk("area_over_major", "Prefer the group heal over a big heal"),
            ent("party_heal_priority", "Heal these people first", 24, "names, comma between"),
            line("…treating them as", S("party_priority_bonus", 0, 100), "% more hurt than they are"),
            line(C("heal_party_over_self", "Heal a member before myself if they're worse off"),
                 C("rest_heal_party", "Keep healing the party while I rest")),
            ed("party_heal_mana", ["party_heal_ma_same", "party_heal_min_ma_fight", "party_heal_min_ma_rest"],
               "Party heals use my mana limits — or their own: in a fight / out of a fight, above mana %"),
            spin("request_heal_pct", "Ask for a heal below", 0, 100, "% HP", "0 = off"),
            chk("party_cures", "Cure party members too"),
            chk("report_conditions", "Tell the party when I'm blind / held and can't cure it"),
            chk("aid_party", "'aid' a member who is bleeding on the ground")),
        sec("Cures", "poison, disease, blindness, held",
            ent("cure_poison_cmd", "Cure poison spell", 10, "blank = off"),
            ent("cure_disease_cmd", "Cure disease spell", 10, "blank = off"),
            ent("cure_blind_cmd", "Cure blindness spell", 10, "blank = off"),
            ent("freedom_cmd", "Free from “held” spell", 10, "blank = off"),
            chk("cures_first", "Cure before healing"),
            line(C("ignore_poison", "Don't bother curing poison"), C("ignore_blindness", "…blindness"),
                 C("ignore_confusion", "…confusion"))),
        sec("Resting & mana", "rest outside lairs, meditate first, stretch mana",
            line("Walk up to", S("safe_rest_steps", 0, 10, 3), "steps to rest outside a lair", H("0 = rest anywhere")),
            chk("meditate_first", "Healers: meditate while mana isn't full (heals do the HP)"),
            line(C("mana_throttle", "Near the mana line: cheaper spells instead of stopping, from"),
                 S("mana_throttle_band", 0, 50, 3), "% above it"),
            chk("rest_up_on_tick", "Get up on the tick when only a sliver short"),
            chk("rest_smart_full", "Solo: one more tick when it fills me right up"),
            chk("rest_on_tick", "Solo: wait for the mana tick when just over the line"),
            chk("rest_on_tick_walk", "Under the mana line: keep walking until the tick"),
            line(C("smart_rest", "Smart resting: pick the quickest way back to full — but heal at once below"),
                 S("smart_rest_safe_hp", 0, 90, 3), "% HP"),
            ed("rest_info", [], "What the mana lines leave me · regen tick · Auto-tune resting…")),
        sec("Regen spells & gear", "flux / ntap / nity, regen gear, before / after commands",
            ent("hp_regen_cmd", "Cast when I start resting", 10),
            ent("ma_regen_cmd", "Cast when I start meditating", 10),
            ent("hp_full_cmd", "Cast once at full HP", 10),
            ent("ma_full_cmd", "Cast once at full mana", 10),
            ed("regen_button", [], "Keep mana regen up… (flux / ntap / nity)"),
            chk("auto_regen_gear", "Wear my best regen gear to rest / meditate"),
            line(C("rest_swap_on", "Rest: send before"), E("pre_rest_cmd", 22), "after", E("post_rest_cmd", 22)),
            line(C("med_swap_on", "Meditate: send before"), E("pre_med_cmd", 22), "after", E("post_med_cmd", 22)),
            note("^M between commands sends several, e.g. eq sparkling ring^Mremove platinum ring")),
        sec("When it goes wrong", "lives left, out of mana, how to run",
            line("Back in with fewer than", S("min_lives", 0, 99, 3), "lives: stay put", H("0 = off")),
            chk("mana_backoff", "Out of mana mid-fight: back off a room and rest"),
            spin("run_distance", "Run this many rooms", 1, 20),
            chk("go_back_if_running", "Run back the way I came"),
            chk("break_before_running", "Break off combat before running")),
    ]),
    ("Blesses", "Your own blesses and the party's, side by side, with one set of timing rules.", [
        sec("My blesses", "cast on me",
            ed("my_blesses", ["buffs"], "My blesses: spell, seconds, priority, min mana % · Ability-check rules · "
                                        "Add a bless from one of my items")),
        sec("Party blesses", "cast on everyone in the party",
            ed("party_blesses", ["party_blesses"], "Party blesses: spell, seconds, min mana %")),
        sec("Timing & mana", "how early, when, mana floor",
            line("Recast", S("bless_margin_secs", 0, 300), "seconds before a bless runs out"),
            line(C("bless_while_resting", "Also while resting / meditating"), C("bless_in_combat", "Also during fights")),
            line("Don't bless below", S("bless_min_mana_pct", 0, 100), "% mana    party blesses below",
                 S("party_bless_min_mana_pct", 0, 100), "%", H("0 = same as mine"))),
    ]),
    ("Party", "Leading, following and keeping in touch. Party heals are under Healing & resting, party blesses "
              "under Blesses.", [
        sec("Leading", "waits, @wait / @panic, portals, comebacks",
            line("Wait for anyone below", S("party_wait_pct", 0, 100), "% HP, until", S("party_wait_until_pct", 0, 100),
                 "%", H("0 = the line before")),
            line("Also wait for anyone below", S("party_wait_ma_pct", 0, 100), "% mana, until",
                 S("party_wait_ma_until", 0, 100), "%", H("0 = off")),
            spin("party_wait_mins", "Wait at most", 0, 999, "minutes"),
            line(C("say_panic", "Tell the party @panic when I run"), C("ignore_wait_leading", "Don't stop for @wait (careful)")),
            chk("party_teleport_bring", "Through a portal / sinkhole: bring the party and wait"),
            line(C("party_comeback", "Someone drops out: wait"), S("comeback_wait_mins", 0, 999), "min and go get them"),
            chk("party_bash_help", "My party's MudPilots bash doors with me"),
            chk("attack_last", "Tanking: attack first, again after the party joins in"),
            ed("tank_area", ["attack_last_where", "attack_last_areas"], "…where tanking counts: everywhere / only in "
                                                                       "these areas / everywhere except · Add this area"),
            chk("party_reset_on_loop", "Starting a loop: reset each member"),
            ent("invite_join_cmd", "After an invite, send", 16, "blank = off")),
        sec("Following", "leader watch, @panic / @party, doors",
            chk("leader_watch", "Notice the leader dropping out or leaving me behind"),
            line(C("ignore_panic_following", "Ignore @panic"), C("ignore_party_following", "Ignore @party commands")),
            ed("bash_help", ["follower_bash_help"], "Help bash a door the leader or a party member is bashing"),
            chk("use_leader_stash", "Stash in my leader's stash room")),
        sec("Keeping in touch", "'par' how often, share coins, re-invite",
            spin("party_check_secs", "Check the party ('par') every", 0, 999, "seconds", "0 = off"),
            chk("par_after_round", "Also check after each combat round"),
            chk("share_cash", "Share coins I pick up"),
            chk("reinvite_after_reconnect", "Back in after a drop: invite my party again")),
    ]),
    ("Loot & money", "Coins, items, the stash, the bank, shops, training and gear.", [
        sec("Coins", "which coins, until what level, getting heavy",
            ed("cash_table", ["cash_rules", "stash_coins"], "Coin table: pick up each coin until level … · stash it"),
            line(C("drop_small_coins", "Getting heavy: drop cheap coins for better ones from"),
                 S("drop_coins_enc", 0, 100, 4), "% encumbrance"),
            chk("drop_unwanted_coins", "Drop coins I've stopped collecting"),
            line(C("coins_not_heavy", "Stop picking up coins at"), S("coins_heavy_pct", 10, 100, 4), "% encumbrance")),
        sec("Items", "never pick up, item rules, cheap loot, chests",
            ent("loot_never", "Never pick up", 34, "comma list"),
            ed("item_rules", ["item_rules"], "Item rules… (keep at most / drop / never, per item)"),
            line(C("loot_drop_cheap", "Leave loot a shop pays under"), S("loot_drop_below_gold", 1, 10 ** 6, 7),
                 "gold for"),
            line(C("drop_default_junk", "Drop the usual junk (stones, crimson scales…)"), B("List…", "junk_list")),
            ed("dig_row", ["dig_open_chests", "dig_then_loop"],
               "Treasure digging, out of spades: open the chests, then start this loop")),
        sec("Stash", "stash room, what to stash, each lap, daily cleanup",
            ed("stash_room_row", ["stash_room"], "Stash room (for loops without their own) · Use the room I'm in"),
            chk("stash_loop_start", "No stash room? Use the loop's first room"),
            ent("stash_items", "Stash these items", 40, "comma list (coins: the coin table)"),
            chk("stash_hide", "Hide what I stash"),
            line(C("stash_each_lap", "End of a lap: go stash when carrying ≥"), S("stash_min_copper", 0, 10 ** 7, 9),
                 "copper"),
            spin("stash_max_steps", "Never walk more than", 0, 999, "steps to stash", "0 = no limit"),
            chk("hide_stash_missing", "Hide the game's “missing from your stash” lines"),
            line(C("cleanup_stash_on", "Before the daily cleanup, move the stash to room"), E("cleanup_stash_room", 9),
                 B("this room", "cleanup_here"), S("cleanup_stash_mins", 5, 240, 4), "min before",
                 C("cleanup_stash_hide", "and hide it there")),
            ent("cleanup_time", "The realm's daily cleanup is at", 6, "HH:MM, this PC's clock")),
        sec("Bank, shops & training", "deposits, selling, restocking, trainers",
            line(C("auto_deposit_on", "Bank coins when carrying ≥"), S("deposit_at_copper", 0, 10 ** 9, 10),
                 "copper, at", B("", "bank_dropdown")),
            line(C("auto_sell_on", "Sell these at the nearest shop"), E("auto_sell_items", 40)),
            chk("auto_sell_party_full", "…only once the whole party is full"),
            line(C("auto_buy_on", "Restock"), E("auto_buy", 40), H("e.g. healing potion 3-10")),
            spin("trip_max_steps", "Shop / bank trips: at most", 5, 400, "steps away"),
            chk("toll_bank_run", "Short of a toll or fare: fetch it from the bank"),
            line(C("auto_train", "Train at the nearest trainer when a level is banked — keep"),
                 S("train_keep_levels", 0, 50, 4), "levels banked, never above level", S("train_max_level", 0, 999),
                 H("0 = no cap")),
            line(C("train_low", "Low levels: train by myself below level"), S("train_low_below", 0, 999, 4),
                 "when a trainer is within", S("train_low_steps", 1, 300, 4), "steps"),
            line(C("train_stats", "Spend CP after training, by this plan"), E("train_stats_plan", 36),
                 H("e.g. 10: STR 60 AGL 50")),
            chk("party_train", "Take my MudPilot party members training too")),
        sec("Gear", "upgrades, charges, gear modes",
            note(GEAR_ORDER),
            line(C("gear_watch", "Tell me about armour better for"), K("gear_goal", "gear_goals", 20), "by at least",
                 S("gear_min_gain", 0.1, 50, 5, 0.5)),
            line(C("gear_grab_upgrades", "Pick upgrades up"), C("gear_auto_wear", "…and wear them")),
            chk("gear_watch_weapons", "Also tell me about better weapons"),
            chk("item_charges_on", "Count wand / per-day item charges"),
            chk("gear_modes_on", "Swap gear for walking / fighting / resting / PvP (the table below)"),
            ed("gear_modes", [], "Gear modes: capture what I'm wearing for each mode")),
    ]),
    ("Moving & routes", "Doors, routes, sneaking and light, loops and auto-roam.", [
        sec("Doors & traps", "pick or bash, traps, doors without a key",
            chk("pick_locks", "Pick locks instead of bashing"),
            line("Try bashing", S("attempt_bash", 0, 999), "times, picking", S("attempt_pick", 0, 999), "times"),
            chk("disarm_traps", "Disarm traps before walking into them (thieves)"),
            chk("bash_key_doors", "No key for a door? Pick or bash it anyway")),
        sec("Planning a route", "risky areas, keys and items, tolls, tokens, sys goto",
            cmb("avoid_mode", "Routes through risky areas", (("ask", "ask me"), ("avoid", "avoid them"),
                                                              ("allow", "allow them")), 12),
            ent("avoid_names", "Risky areas: room names containing", 40, "comma list"),
            ent("avoid_rooms", "Never walk through these rooms", 40, "map/room, e.g. 3/606, 12/40"),
            chk("check_needed_items", "Check I have the keys / items a route needs"),
            chk("auto_get_items", "Missing one? Go and get it first"),
            chk("route_pay_tolls", "Use toll exits I can afford"),
            chk("route_spell_traps", "Walk through spell traps when it saves 25+ steps"),
            line(C("route_tokens", "Use a teleport token when it saves ≥"), S("route_token_min_save", 0, 999), "rooms"),
            line(C("sys_gotos", "This realm has 'sys goto' — these ones:"), E("sys_goto_cmds", 30)),
            line(C("hazard_counters", "Buy a cheap item that stops room damage (cold, magma…), costing at most"),
                 S("hazard_counter_cap", 0, 100000, 7), "gold"),
            chk("hazard_wear", "Wear one I carry just for those rooms"),
            chk("hazard_party", "Leading: get one for everyone"),
            ent("char_alignment", "My alignment", 10, "blank = read from 'who'"),
            chk("arrive_auto_on", "Arriving / starting a loop: switch combat, rest, heal, bless back on")),
        sec("Sneaking, hiding, light", "sneak, light, darkness, search",
            cmb("sneak_mode", "Sneak (the Sneak button)", SNEAK_MODES, 22),
            chk("dont_move_unless_sneaking", "Never step without sneaking",
                needs=("auto_sneak", True, "only with the Sneak button on")),
            chk("light_dim_rooms", "Light dimly lit rooms too"),
            chk("auto_light_items", "Ready a carried torch / lantern before dark rooms"),
            line("Down to", S("light_restock_at", 0, 50, 4), "torches: buy", S("light_restock_qty", 0, 99, 4), "more",
                 H("0 = off")),
            line(C("dark_hold", "A lit room goes dark (darkness spell): stop for up to"), S("dark_hold_secs", 5, 600),
                 "seconds"),
            spin("search_count", "Search each room", 0, 99, "times (the Search button)")),
        sec("Loops", "empty lairs, pacing, someone clearing ahead",
            spin("lair_wait_secs", "Wait in an empty lair up to", 0, 120, "seconds", "0 = keep walking"),
            line(C("lair_pace", "Next lair not back yet (due within"), S("lair_pace_max", 5, 300, 4), "s)? Rest till it is"),
            line(C("scripter_wait", "Someone clearing lairs ahead: let them get ahead, up to"),
                 S("scripter_wait_max", 30, 900), "s"),
            chk("scripter_trail", "…or follow them round my loop")),
        sec("Walking", "moving by hand, the walker, the shared map",
            chk("stop_on_typed_move", "I move by hand: stop until I click Rego"),
            chk("pilot_goto", "New Go to walker"),
            chk("look_not_enter", "Look with 'l' instead of Enter (shows the full room description)"),
            chk("shared_map_file", "Share the route map with my other MudPilots (less memory)")),
        sec("Auto-roam", "which exits, doors, special rooms",
            ed("roam_box", ["roam_dirs", "roam_open_dirs", "roam_rooms"],
               "Directions it may roam · doors it may open · special rooms (room = commands)")),
    ]),
    ("Safety & PvP", "Hang-ups, fighting players, safe rooms and listening. Your everyday hang-ups are on Basic.", [
        sec("Hanging up", "players, monsters, safe rooms, after a hang-up",
            chk("hangup_on_enemy", "Hang up when a player marked Enemy shows up"),
            chk("pvp_tell_party", "Tell the party first (“*Attacked*… hanging up!”)"),
            ent("hangup_monsters", "Hang up when these monsters show up", 30, "comma list"),
            line("Safe rooms (never start a fight here)", E("safe_rooms", 30), C("banks_safe", "…and every bank")),
            ent("pvp_friends", "Never hang up for these players", 36, "comma list"),
            ed("after_hangup", ["relog_instead_of_hang", "hangup_stay_offline"],
               "After a hang-up: stay off, then log back in after N min / log straight back in / stay off until I "
               "reconnect"),
            chk("hangup_if_naked", "Hang up if I'm suddenly wearing nothing"),
            chk("allow_hangup_not_afk", "Let my team @hangup me when I'm not AFK"),
            chk("allow_hangup_all_off", "…and when everything automatic is off"),
            chk("sys_goto_escape", "Realms with sys goto: escape with it instead of hanging up"),
            chk("hangup_items_drop", "This board drops items when I hang up — pick them back up"),
            spin("hangup_items_count", "…it drops this many", 0, 100),
            ed("last_hangup", [], "Last hang-up")),
        sec("Fighting players", "defend the party, fight back, curses",
            chk("defend_party_pvp", "Attack a player who attacks my party"),
            chk("pvp_auto_fight", "Fight back when a player attacks me",
                needs=("hangup_on_pvp", False, "needs 'Hang up when a player attacks me' off")),
            ed("pvp_spells", ["pvp_spells"], "PvP curses, in order: spell, tries, recast after rounds · Fight player"),
            ent("pvp_loot_cmds", "Party member killed: grab this first", 24)),
        sec("Listening", "look toward sounds",
            chk("look_on_sound", "Look toward movement I hear (the Listen button)"),
            spin("look_ignore_secs", "…not the same way again for", 0, 60, "s")),
    ]),
    ("Talk & remote", "Who may drive me, my responses, chat and AFK.", [
        sec("Remote control", "who may use @commands on me",
            ed("remote_on", ["remote_enabled"], "Let other players control me with @commands"),
            chk("disallow_gangpath_remote", "…but never from gangpaths"),
            line(C("remote_warn_denied", "Reply when I refuse a command, with"), E("remote_fail_msg", 30)),
            chk("trust_my_characters", "My other characters here may use every @command"),
            ed("remote_table", ["remote_players", "remote_channels"],
               "Who may do what · listen on telepath / say / gangpath / broadcast · Add player")),
        sec("Responses & tracking", "answers to messages, track alerts",
            chk("responses_on", "Answer messages with my responses (list below)"),
            ed("responses_table", [], "Responses: message → response · Add the starter set"),
            chk("track_alert", "When tracking finds players, tell my team…"),
            line("…on", K("track_alert_channel", ("broadcast", "gangpath", "say", "party"), 12),
                 C("track_hangup", "…and hang up myself")),
            ent("track_alert_msg", "…saying", 40, "{names} {room} {roomname}"),
            ent("track_pattern", "Track pattern", 40, "blank = built-in")),
        sec("Chat & AFK", "chat log, greetings, AFK",
            chk("log_chat", "Save conversations to a file"),
            line(C("greet_players", "Greet players the first time I see them, with"), E("greet_cmd", 16)),
            chk("learn_players", "Look at players once a day (learn their gear)"),
            chk("eightball_on", "Magic 8-Ball on gossip"),
            chk("share_telepaths", "Show my other characters' telepaths here"),
            spin("chat_keep_lines", "Keep the last", 50, 5000, "conversation lines"),
            spin("auto_afk_mins", "Go AFK after", 0, 240, "idle minutes", "0 = never"),
            line(C("afk_when_minimized", "Go AFK when minimised"), C("input_cancels_afk", "Typing ends AFK")),
            ent("afk_message", "AFK reply", 20)),
        sec("Paged back in", "after a low-HP hang-up in a party",
            chk("page_back", "After a low-HP hang-up in a party: wait for a page to come back"),
            chk("page_back_first", "Go straight to waiting (no look first)"),
            chk("auto_bringback", "Leading: page a member back in once the room is clear"),
            spin("page_wait_mins", "Wait up to", 5, 480, "minutes")),
    ]),
    ("Alerts & events", "Phone alerts, sounds and chat flags on this PC, and your events.", [
        sec("Phone", "ntfy alerts, phone control, phone page, watchdog, summary",
            ed("ntfy_box", ["ntfy_on", "ntfy_server", "ntfy_kinds"], "Phone alerts (ntfy): topic, server, which alerts"),
            ed("phone_control", ["ntfy_control"], "Let me send status / stop / hang up from the phone"),
            ed("web_box", ["web_on", "web_bind", "web_control", "web_no_pair"],
               "Phone page (Headscale / Tailscale): run it, pair a phone"),
            line(C("watchdog_on", "Stuck for"), S("watchdog_mins", 1, 120, 4), "min: try to get going, then tell me"),
            line(C("summary_on", "Morning summary at"), E("summary_time", 6), H("24-hour"), B("Preview", "summary_preview")),
            spin("boss_warn_mins", "Warn me", 0, 120, "min before a boss respawns", "0 = only when due")),
        sec("On this PC", "sounds, chat keywords",
            ed("sounds", ["sounds_on", "sound_events"], "Play sounds for… (table)"),
            line(C("chat_alerts_on", "Flag chat lines with these words:"), E("chat_alert_words", 40))),
        sec("Events", "timers, text triggers, boss hunts",
            ed("events_list", ["events"], "Events: timers, text triggers, boss hunts · Add / Edit / Run now")),
    ]),
    ("Connection & login", "The BBS, the line, its menus and what happens on entering the game.", [
        sec("BBS & password", "saved BBS list, address, user-ID, password",
            ed("bbs_pick", ["bbs_name"], "BBS list: use this BBS · save this one · one copy for all my characters"),
            ent("host", "BBS address", 28, "name or IP, no telnet://"),
            spin("port", "Port", 1, 65535, "", "usually 23"),
            ent("username", "User-ID", 20),
            ed("password", [], "Password (kept in Windows Credential Manager)"), sid="BBS"),
        sec("Line", "reconnecting, dead line",
            spin("reconnect_delay", "Try again every", 0, 3600, "seconds"),
            spin("dead_line_secs", "Line is dead after", 0, 900, "silent seconds", "0 = off"),
            chk("resume_after_reconnect", "Back in: carry on with the loop")),
        sec("BBS menus", "logon steps, prompts, entering the realm",
            ed("logon_steps", ["logon_steps"], "Logon steps: when this text appears, type that"),
            chk("learn_logon", "Learn menu answers I type before entering"),
            chk("answer_pagers", "Answer “-- More --” / “Press Enter” by myself"),
            ent("user_prompt", "Username prompt", 40, "blank = the usual ones"),
            ent("pass_prompt", "Password prompt", 40, "blank = the usual ones"),
            line(C("auto_enter_realm", "Enter the realm by myself at"), E("enter_realm_prompt", 14), "by typing",
                 E("enter_realm_cmd", 4))),
        sec("In the game", "entry / exit commands, 'who', corpse, what to do at start",
            ent("game_entry_cmd", "Type when I enter the game", 18),
            ent("game_exit_cmd", "Type before leaving", 18),
            chk("enter_on_tick", "Enter just after the server tick"),
            chk("who_on_entry", "Type 'who' on entering (learn who's online)"),
            chk("recover_corpse", "Recover my corpse when I find it"),
            ed("default_task", ["default_task", "default_loop"],
               "When MudPilot opens: do nothing / start a loop / auto-roam")),
    ]),
    ("Game commands", "The commands MudPilot types. Change them only if your BBS words things differently: {target}, "
                      "{item}, {qty}, {dir}, {name}… are filled in for you.", [
        sec("Fighting & moving", "cast, break, sneak, hide, light, doors, room number",
            ent("cast_cmd", "Cast", 20, "{short} {target}"),
            ent("break_cmd", "Break off combat", 10),
            ent("sneak_cmd", "Sneak", 10),
            ent("hide_cmd", "Hide", 10),
            ent("light_cmd", "Light", 16, "blank = a torch / lantern I carry"),
            ent("bash_cmd", "Bash a door", 12, "{dir}"),
            ent("pick_cmd", "Pick a lock", 12, "{dir}"),
            ent("locate_cmd", "Room-number command", 10, "blank = off")),
        sec("Resting", "rest, meditate",
            ent("rest_cmd", "Rest", 10),
            ent("meditate_cmd", "Meditate", 10)),
        sec("Items & coins", "get, drop, stash, deposit, share",
            ent("get_item_cmd", "Pick up an item", 16, "{item}"),
            ent("get_cash_cmd", "Pick up coins", 16, "{qty} {item}"),
            ent("drop_cmd", "Drop", 16, "{qty} {item}"),
            ent("stash_cmd", "Stash (drop)", 16, "{qty} {item}"),
            ent("stash_hide_cmd", "Stash (hide)", 16, "{qty} {item}"),
            ent("deposit_cmd", "Deposit", 18, "{copper}"),
            ent("share_cmd", "Share coins", 18, "{qty} {item}")),
        sec("Party & pages", "rank, heal requests, @wait / @ok, pages",
            ent("rank_cmd", "Party rank", 12, "{rank}"),
            ent("request_heal_cmd", "Ask for a heal", 30, "{hp}"),
            ent("party_wait_msg", "Party: wait", 12),
            ent("party_resume_msg", "Party: carry on", 12),
            ent("leader_gone_wait_cmd", "Left behind: send", 20, "{name}"),
            ent("party_reset_cmd", "New loop: send each member", 20, "{name}"),
            ent("page_cmd", "Send a page", 26, "{userid} {message}"),
            ent("page_recv", "A page looks like", 44, "{userid} {where} {message}")),
        sec("Typing", "the command splitter",
            ent("command_splitter", "Command splitter (what you type)", 4, "e.g. ;")),
    ]),
    ("App & screen", "How MudPilot looks and behaves on this PC.", [
        sec("Window", "full-screen, toolbar, colour, font, back-scroll",
            line(C("start_maximized", "Open full-screen the first time"), C("show_toolbar", "Show the toolbar"),
                 B("Customize…", "customize_toolbar")),
            chk("toolbar_icons", "Icon buttons (off = text; from the next start)"),
            ed("window_colour", ["window_colour"], "Window colour — a dull colour per MudPilot, to tell them apart"),
            line("Back-scroll", S("scrollback_lines", 100, 10 ** 6, 8), "lines"),
            chk("cp437_terminal", "BBS art font (CP437)"),
            chk("taskbar_by_bbs", "One taskbar button per BBS (from the next start)")),
        sec("Toolbar switch defaults", "what the buttons do when a loop starts or stops",
            ed("mode_defaults", ["mode_defaults"], "Buttons while I'm driving / while a loop runs: on / off / "
                                                   "don't switch")),
        sec("Data & updates", "recordings, backups, update my other MudPilots, sync",
            chk("record_sessions", "Record sessions for bug reports (passwords removed)"),
            chk("backup_settings", "Back up settings when they change"),
            chk("show_recover_password", "Show the recover password"),
            chk("update_others", "When one of my MudPilots updates, update this one too"),
            spin("delete_players_days", "Forget unknown players after", 0, 999, "days", "0 = never"),
            ed("sync_box", [], "Where this PC keeps its characters · sync between PCs (shared folder)")),
        sec("Expert", "commands timed to the tick, info-command limits",
            ed("tick_cmds", ["tick_cmds"], "Commands timed to the tick"),
            ed("info_cmds", ["info_cmd_rules"], "Info commands (par, i, stat, exp, abil): how often")),
    ]),
]

TOPIC_NAMES = [t[0] for t in TOPICS]

# ---------------------------------------------------------------------------------------------------- Basic
MELEE_CMDS = ("a {target}", "bash {target}", "smash {target}", "jumpkick {target}", "kick {target}", "punch {target}")

# (title, column 0/1, the Advanced topic › section the "more…" link opens, rows)
BASIC = [
    ("Character & connection", 0, ("Connection & login", "BBS"), [
        ed("profile", [], "Character"),
        line("BBS address", E("host", 24), "Port", S("port", 1, 65535)),
        line("User-ID", E("username", 16), H("password: Windows Credential Manager")),
        line(C("auto_connect", "Connect when MudPilot opens"), C("auto_reconnect", "Reconnect if the line drops")),
        line(B("Import from MegaMUD .ini…", "import_megamud_char")),
    ]),
    ("Combat — melee and spells", 0, ("Combat", "Melee & backstab"), [
        ed("combat_mode", ["auto_combat", "sneak_by"], "When monsters are about: Fight / Sneak by / Run (combat off)"),
        cmb("attack_cmd", "Melee attack", MELEE_CMDS, 18, "{target} = the monster", free=True),
        chk("bs_attacks", "Open each fight with a backstab"),
        chk("auto_spells", "Pick attack spells for me (from the spells I know)"),
        line("Attack spell(s)", E("attack_spells", 12), S("max_off_casts", 0, 99, 3), "a fight, then melee",
             H("0 = no limit"), label="Attack spell(s) — spells per fight, then melee"),
        ed("area_row", ["auto_nuke", "multi_min_mobs"], "Use area spells at N or more monsters (the Nuke button)"),
        ent("multi_spell", "Area spell", 12, "blank = the best I know"),
        line("Skip rooms with more than", S("max_mobs", 0, 99), "monsters"),
    ]),
    ("Blesses — mine and the party's", 0, ("Blesses", "My blesses"), [
        chk("auto_bless", "Keep blesses up (the Bless button)"),
        ed("bless_summary", ["buffs", "party_blesses"], "My blesses · Party blesses · Edit…"),
        line(C("bless_while_resting", "Also while resting"), C("bless_in_combat", "Also in fights")),
    ]),
    ("Healing & resting — HP, mana, rest", 1, ("Healing & resting", "Heal spells"), [
        chk("auto_heal", "Heal myself (the Heal button)"),
        line("Heal spell", E("heal_cmd", 10), "below", S("heal_pct", 0, 100), "% HP"),
        line("Big heal", E("major_heal_cmd", 10), "below", S("major_heal_pct", 0, 100), "% HP"),
        line(C("party_heal", "Heal party members below"), S("party_heal_pct", 1, 100), "% HP"),
        ent("party_heal_cmd", "Party heal spell", 10, "blank = my heal spell + their name"),
        chk("auto_rest", "Rest when low (the Rest button)"),
        line("HP:   rest below", S("rest_below_hp", 0, 100), "%, get up at", S("rest_until_hp", 0, 100), "%"),
        line("Mana: rest below", S("rest_below_ma", 0, 100), "%, get up at", S("rest_until_ma", 0, 100), "%",
             H("0 = never for mana")),
        chk("use_meditate", "Meditate instead of resting when only mana is low"),
        spin("run_pct", "Run away below", 0, 100, "% HP", "0 = never"),
    ]),
    ("Party", 1, ("Party", "Leading"), [
        ent("party_leader", "Leader", 16, "blank = whoever is first in 'par'"),
        radio("party_rank", "My spot", (("", "leave it"), ("front", "front"), ("mid", "middle"), ("back", "back"))),
        spin("party_wait_pct", "Leading: wait for anyone below", 0, 100, "% HP"),
        chk("party_sync", "Rest together with my other MudPilots"),
    ]),
    ("Loot", 1, ("Loot & money", "Items"), [
        line(C("loot_cash", "Pick up coins"), C("auto_loot", "Pick up items")),
        ent("loot_items", "Items to pick up", 30, "comma list; * = everything"),
        chk("drop_default_junk", "Drop the usual junk (stones, scales…)"),
    ]),
    ("Safety", 1, ("Safety & PvP", "Hanging up"), [
        chk("pvp_realm", "This realm allows player killing (PvP)"),
        chk("hangup_on_pvp", "Hang up when a player attacks me or my party"),
        chk("hangup_on_player", "Hang up when any player shows up"),
        line(C("hangup_low_hp", "Hang up below"), S("hangup_hp_pct", 1, 99), "% HP"),
        radio("death_action", "If I die:", (("stay", "stop and stay put"), ("hangup", "hang up"))),
    ]),
    ("Updates", 1, ("App & screen", "Data & updates"), [
        chk("auto_update", "Install updates by myself, at a safe moment"),
        chk("update_check", "Tell me when a new MudPilot is out"),
    ]),
]

# Old tab names (before the 12-30 reorganisation, and before the 12-08 tidy) → where those settings live now, so
# guides, show_tab("Combat") and old links still land in the right place: a topic, or (topic, section)
OLD_TABS = {
    "General": ("App & screen", "Window"), "BBS": ("Connection & login", "BBS"),
    "Heal & rest": ("Healing & resting", "Heal spells"), "Health": ("Healing & resting", "Heal spells"),
    "Spells": ("Combat", "Attack spells"), "Bless": ("Blesses", "My blesses"), "Loot": ("Loot & money", "Coins"),
    "Moving": ("Moving & routes", "Planning a route"), "Auto-roam": ("Moving & routes", "Auto-roam"),
    "PvP": ("Safety & PvP", "Hanging up"), "Responses": ("Talk & remote", "Responses & tracking"),
    "Talk": ("Talk & remote", "Remote control"), "Remote": ("Talk & remote", "Remote control"),
    "Phone alerts": ("Alerts & events", "Phone"), "Events": ("Alerts & events", "Events"),
    "Other": ("App & screen", "Window"),
}

# Saved keys the window no longer shows (proposal section 4). Dead: nothing reads them. Retired: kept for one more
# release, then dropped. Live switches: the toolbar / Alt keys own them. Merged: a merged control writes them.
DEAD_KEYS = ("reconnect_max_delay", "stash_looted", "attack_last_wait", "chat_split")
RETIRED_KEYS = ("auto_cast", "sneak_by_rooms", "pvp_back_slot")
LIVE_SWITCHES = ("afk", "hands_off", "no_wait")
MERGED_AWAY = {"use_area_min": "auto_nuke", "spell_mana_reserve": "spell_mana_reserve_pct",
               "help_bash": "follower_bash_help", "disallow_remote": "remote_enabled",
               "stop_on_danger": "relog_instead_of_hang", "ignore_mode_defaults": "mode_defaults"}

# Saved tables and lists an editor keeps in its own boxes: counted in "N options", never dotted or reset
NO_RESET = ("buffs", "party_blesses", "cash_rules", "stash_coins", "item_rules", "roam_dirs", "roam_open_dirs",
            "roam_rooms", "pvp_spells", "remote_players", "remote_channels", "ntfy_kinds", "sound_events", "events",
            "bbs_name", "logon_steps", "default_task", "mode_defaults", "tick_cmds", "info_cmd_rules", "responses")


def all_rows():
    """(topic, section id, section title, row) for every Advanced row; topic 'Basic' for the Basic page."""
    for name, _blurb, sections in TOPICS:
        for s in sections:
            for r in s["rows"]:
                yield name, s["id"], s["title"], r
    for title, _col, _more, rows in BASIC:
        for r in rows:
            yield "Basic", title, title, r


def place_of(key):
    """Where a setting is shown: [(topic, section title)], Advanced first."""
    out = [(t, st) for t, _sid, st, r in all_rows() if key in r["keys"] and t != "Basic"]
    return out + [(t, st) for t, _sid, st, r in all_rows() if key in r["keys"] and t == "Basic"]


def section_keys(topic, sid):
    for name, _b, sections in TOPICS:
        if name == topic:
            for s in sections:
                if s["id"] == sid:
                    return [k for r in s["rows"] for k in r["keys"]]
    return []


def resolve(name):
    """A topic, an old tab name or 'Topic › Section' → (topic, section id or None); None if unknown."""
    if not name:
        return None
    if name in ("Basic", "Advanced"):
        return (name, None)
    if name in TOPIC_NAMES:
        return (name, None)
    if name in OLD_TABS:
        return OLD_TABS[name]
    if "›" in name:
        t, s = (x.strip() for x in name.split("›", 1))
        for tn, _b, sections in TOPICS:
            if tn == t:
                for x in sections:
                    if s in (x["id"], x["title"]):
                        return (t, x["id"])
                return (t, None)
    return None
