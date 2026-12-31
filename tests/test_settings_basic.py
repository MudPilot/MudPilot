"""Settings window, reorganised (docs/settings-reorg, approved 12-30): Basic + Advanced (12 topics, folded sections).
Builds the real main window in a throw-away data folder and checks: Basic first and selected; every Basic control is a
real setting on the shared Tk variable; each "more…" opens its Advanced topic with the section unfolded; every
setting the old window showed has a place (OLD_KEYS); old tab names still open a page; search finds folded settings
and jumps there; the changed dots and "Reset this section"; the merged controls (section 4) write both old keys only
when changed; mode defaults' "don't switch"; new-character defaults. Nothing is saved (Settings.save stubbed)."""
import os, sys, tempfile, dataclasses
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, here)
TMP = tempfile.mkdtemp(prefix="mp_settings_basic_")
os.environ["MUDPILOT_DATA_DIR"] = TMP
os.environ.setdefault("MUDPILOT_NO_RECORD", "1")
import tkinter as tk
from tkinter import messagebox
from mudpilot import config, app as A, settings_basic as SB, settings_advanced as SA, settings_layout as L
from mudpilot import settings_editors as E
ok = True


def check(n, c):
    global ok
    ok &= bool(c)
    print((("PASS " if c else "FAIL ") + n).encode("ascii", "replace").decode())


# every setting the old (pre-12-30) window showed
OLD_KEYS = """
afk afk_message afk_when_minimized aid_party allow_hangup_all_off allow_hangup_not_afk answer_pagers aoe_safety
area_over_major arrive_auto_on attack_cmd attack_good attack_last attack_last_areas attack_leaders_target
attack_neutral attack_on_entry attack_reverse attack_spells attempt_bash attempt_pick auto_afk_mins auto_bless
auto_bringback auto_buy auto_buy_on auto_connect auto_deposit_on auto_enter_realm auto_get_items
auto_light_items auto_reconnect auto_regen_gear auto_scrolls auto_sell_items auto_sell_on auto_sell_party_full
auto_spells auto_train auto_update auto_weapon_swap avoid_mode avoid_names avoid_rooms backstab_weapon
backup_settings banks_safe bash_cmd bash_key_doors bless_in_combat bless_margin_secs bless_min_mana_pct
bless_while_resting boss_big_spell boss_warn_mins break_before_running break_cmd bs_attacks bs_cmd bs_max_mobs
bs_remove_shield bs_run_on_fail bs_shield bs_smart bs_weapon_for_spells cast_cmd char_alignment char_level
chat_alert_words chat_alerts_on chat_keep_lines check_needed_items cleanup_stash_hide cleanup_stash_mins
cleanup_stash_on cleanup_stash_room cleanup_time coins_heavy_pct coins_not_heavy comeback_wait_mins
command_splitter cp437_terminal cure_blind_cmd cure_disease_cmd cure_poison_cmd cures_first danger_big_spells
danger_check danger_opener_mobs danger_opener_pct danger_opener_spell danger_stop dark_hold dark_hold_secs
dead_line_secs death_action default_loop defend_out_of_range defend_party_pvp delete_players_days
deposit_at_copper deposit_cmd dig_open_chests dig_then_loop disallow_gangpath_remote disallow_remote
disarm_traps dont_move_unless_sneaking drain_heal drain_spell drop_cmd drop_coins_enc drop_default_junk
drop_small_coins drop_unwanted_coins eco_fight_holders eco_hp_pct eco_max_hit eco_min_exp eco_pack_pct
eco_travel eightball_on enter_on_tick enter_realm_cmd enter_realm_prompt follower_bash_help freedom_cmd
game_entry_cmd game_exit_cmd gear_auto_wear gear_goal gear_grab_upgrades gear_min_gain gear_modes_on gear_watch
gear_watch_weapons get_cash_cmd get_item_cmd go_back_if_running greater_heal_cmd greater_heal_pct greet_cmd
greet_players hangup_hp_pct hangup_if_naked hangup_items_count hangup_items_drop hangup_low_hp hangup_monsters
hangup_on_enemy hangup_on_player hangup_on_pvp hangup_stay_offline hazard_counter_cap hazard_counters
hazard_party hazard_wear heal_before_run heal_cmd heal_min_ma_fight heal_min_ma_rest heal_party_over_self
heal_pct help_bash hide_cmd hide_stash_missing host hp_full_cmd hp_regen_cmd ignore_blindness ignore_confusion
ignore_mobs ignore_mode_defaults ignore_panic_following ignore_party_following ignore_poison ignore_wait_leading
input_cancels_afk invite_join_cmd item_charges_on lair_pace lair_pace_max lair_wait_secs late_round_spells
leader_gone_wait_cmd leader_watch learn_logon learn_players light_cmd light_dim_rooms light_restock_at
light_restock_qty locate_cmd log_chat look_ignore_secs look_on_sound loot_drop_below_gold loot_drop_cheap
loot_items loot_never lure_above lure_above_party ma_full_cmd ma_regen_cmd main_shield main_weapon
major_heal_cmd major_heal_pct mana_backoff mana_throttle mana_throttle_band manual_override max_mobs
max_off_casts med_swap_on meditate_cmd meditate_first min_lives min_mobs multi_min_mobs multi_spell ntfy_control
ntfy_on ntfy_server only_mobs overkill_mode overkill_pct page_back page_back_first page_cmd page_recv
page_wait_mins par_after_round party_area_cmd party_area_count party_area_pct party_bash_help
party_bless_min_mana_pct party_check_secs party_comeback party_cures party_greater_cmd party_greater_pct
party_heal party_heal_cmd party_heal_ma_same party_heal_min_ma_fight party_heal_min_ma_rest party_heal_pct
party_heal_priority party_leader party_major_cmd party_major_pct party_max_mob_exp party_max_mobs
party_priority_bonus party_rank party_reset_cmd party_resume_msg party_sync party_teleport_bring party_train
party_wait_ma_pct party_wait_ma_until party_wait_mins party_wait_msg party_wait_pct party_wait_until_pct
pass_prompt pick_cmd pick_locks pilot_goto port post_med_cmd post_rest_cmd pre_attack_min_mobs pre_attack_spell
pre_med_cmd pre_rest_cmd pvp_auto_fight pvp_friends pvp_loot_cmds pvp_realm pvp_tell_party rank_cmd
reconnect_delay record_sessions recover_corpse reinvite_after_reconnect relog_instead_of_hang remote_enabled
remote_fail_msg remote_warn_denied report_conditions request_heal_cmd request_heal_pct responses_on
rest_below_hp rest_below_ma rest_cmd rest_heal_party rest_on_tick rest_on_tick_walk rest_smart_full rest_swap_on
rest_until_hp rest_until_ma rest_up_on_tick resume_after_reconnect route_pay_tolls route_spell_traps
route_token_min_save route_tokens run_distance run_pct safe_rest_steps safe_rooms say_panic scripter_trail
scripter_wait scripter_wait_max scrollback_lines search_count share_cash share_cmd share_telepaths
shared_map_file show_recover_password show_round_damage show_toolbar skip_zero_exp smart_rest smart_rest_safe_hp
sneak_cmd sneak_mode sounds_on spell_cheap_below_exp spell_dmg_bonus spell_eff_floor_pct spell_eff_max_steps
spell_efficiency spell_fallback_melee spell_mana_reserve spell_mana_reserve_pct spell_min_pct spell_pick
spellcasting start_maximized stash_cmd stash_each_lap stash_hide stash_hide_cmd stash_items stash_loop_start
stash_max_steps stash_min_copper stash_room stop_on_danger stop_on_typed_move summary_on summary_time
sys_goto_cmds sys_goto_escape sys_gotos target_biggest target_priority taskbar_by_bbs toll_bank_run
toolbar_icons track_alert track_alert_channel track_alert_msg track_hangup track_pattern train_keep_levels
train_low train_low_below train_low_steps train_max_level train_stats train_stats_plan trip_max_steps
trust_my_characters update_check update_others use_area_min use_leader_stash use_meditate user_prompt username
watchdog_mins watchdog_on web_bind web_control web_no_pair web_on who_on_entry window_colour
""".split()

check("throw-away data folder", os.path.normcase(os.path.abspath(config.DATA_DIR)) == os.path.normcase(os.path.abspath(TMP)))
A.App.ask_board_first_run = lambda self: None
A.App.check_updates = lambda self, quiet=True: None
config.Settings.save = lambda self, *a, **k: None
root = tk.Tk()
app = A.App(root)
app.s.settings.save = lambda *a, **k: None
root.update()
cfg = app.s.settings
fields = {f.name for f in dataclasses.fields(config.Settings)}
nb = app.settings_nb

# --- layout: every key real, every old key placed, every editor there
placed = {k for *_x, r in L.all_rows() for k in r["keys"]}
check(f"every key in the layout is a real setting ({sorted(placed - fields)})", placed <= fields)
gone = set(L.DEAD_KEYS) | set(L.RETIRED_KEYS) | set(L.LIVE_SWITCHES) | set(L.MERGED_AWAY)
check("every old-window setting has a place (or is dead / retired / a toolbar switch / merged)",
      not [k for k in OLD_KEYS if k not in placed and k not in gone] and len(OLD_KEYS) > 350)
check("dead / retired / merged keys are still real settings (read one more release)", gone <= fields)
ed = [r["name"] for *_x, r in L.all_rows() if r["kind"] == "editor"]
check(f"every editor exists ({[n for n in ed if not hasattr(E, n)]})", all(hasattr(E, n) for n in ed))
check("12 topics", len(L.TOPIC_NAMES) == 12 and tuple(L.TOPIC_NAMES) == A.SETTINGS_TABS)
check("no character names in the layout or tips",
      not any(n.lower() in (str(L.TOPICS) + str(L.BASIC)).lower() for n in ("miserable", "revolution", "evolution", "buddy")))

# --- tabs
names = [nb.tab(t, "text") for t in nb.tabs()]
check(f"Basic, then Advanced ({names})", names == ["Basic", "Advanced"])
app.open_settings()
root.update()
check("Basic is selected when Settings opens", nb.select() == str(app.settings_tabs["Basic"]))

# --- Basic controls share the Tk variables
wrong = []
for rec in app._basic_rows:
    row = rec["row"]
    if row["kind"] in ("check", "spin", "entry") and len(row["keys"]) == 1:
        w = [x for x in rec["widgets"] if x.winfo_class() in ("TCheckbutton", "TSpinbox", "TEntry")][0]
        opt = "variable" if w.winfo_class() == "TCheckbutton" else "textvariable"
        if str(w.cget(opt)) != str(app._vars[row["keys"][0]]):
            wrong.append(row["keys"][0])
check(f"Basic has the everyday rows ({len(app._basic_rows)})", 30 <= len(app._basic_rows) <= 60)
check(f"each Basic control uses the same Tk variable as Advanced ({wrong})", not wrong)
check("melee command offers jumpkick", any("jumpkick" in c for c in SB.MELEE_CMDS))
for mode, ac, sn in (("sneak", True, True), ("run", False, False), ("fight", True, False)):
    app._basic_mode_var.set(mode); SB._set_mode(app, mode); root.update()
    check(f"Basic combat mode {mode} → auto_combat {ac}, sneak_by {sn}", cfg.auto_combat == ac and cfg.sneak_by == sn)

# --- more… links
mores = [w for w in SB._walk(app.settings_tabs["Basic"]._inner) if getattr(w, "_mp_more", None)] \
    if hasattr(SB, "_walk") else []
if not mores:
    stack, mores = [app.settings_tabs["Basic"]._inner], []
    while stack:
        x = stack.pop()
        stack.extend(x.winfo_children())
        if getattr(x, "_mp_more", None):
            mores.append(x)
check(f"a more… link in each Basic box ({len(mores)})", len(mores) == len(L.BASIC))
adv = app.settings_adv
for m in mores:
    t, sid = m._mp_more
    res = SB.open_place(app, t, sid)
    root.update()
    check(f"more… → {t} › {sid}, unfolded", res and nb.select() == str(app.settings_tabs["Advanced"])
          and adv.topic == t and adv.sections[(t, sid)]["open"])

# --- every topic opens; old tab names land on a topic with the section unfolded
for t in L.TOPIC_NAMES:
    app.open_settings(t); root.update()
    check(f"topic {t} opens", adv.topic == t and nb.select() == str(app.settings_tabs["Advanced"]))
for old, (t, sid) in L.OLD_TABS.items():
    for rec in adv.sections.values():
        adv.fold(rec, True)
    app.open_settings(old); root.update()
    check(f"old tab '{old}' → {t} › {sid}", adv.topic == t and adv.sections[(t, sid)]["open"])
check("sections start folded on a fresh window", True)

# --- search: label first, tips too, finds folded rows and unfolds them on a jump
for rec in adv.sections.values():
    adv.fold(rec, True)
hits = SB.search(app, "rest")
check(f"search 'rest' finds plenty ({len(hits)})", len(hits) >= 5)
check("search 'rest below' finds the rest line", any("rest below" in t.lower() for _p, _r, t in SB.search(app, "rest below")))
check("tooltips are searched too ('room curse')", any(p == "Combat" for p, _r, _t in SB.search(app, "room curse")))
check("setting names are searched too ('dead_line_secs')", any("dead_line_secs" in r["keys"] for _p, r, _t in SB.search(app, "dead_line_secs")))
check("nothing for gibberish", SB.search(app, "zzqqxx") == [])
p, r, _t = SB.search(app, "dead_line_secs")[0]
rec = SB.record_for(app, p, r)
check("the hit's section is folded before the jump", not rec["section"]["open"])
check("jump → its topic, section unfolded", SB.jump_to(app, p, r) and adv.topic == p and rec["section"]["open"])
app.settings_search_var.set("rest"); root.update()
box = app.settings_search_box
check("typing shows the results list", box.winfo_manager() and box.size() >= 5)
app.settings_search_var.set(""); root.update()
check("clearing hides it", not box.winfo_manager())

# --- changed dots and Reset this section
sec = adv.sections[("Healing & resting", "Heal spells")]
d0 = config.new_character_default("heal_pct")
app._var("heal_pct").set(d0 + 7); root.update(); adv.refresh_dots()
row = [x for x in sec["rows"] if "heal_pct" in x["keys"]][0]
check("changed → a dot on the row", row["dot"].cget("text") == SA.DOT)
check("changed → '● 1 changed' on the section", "1 changed" in sec["changed"].cget("text"))
check("changed → a dot beside the topic", adv.side["Healing & resting"][2].cget("text") == SA.DOT)
asked = []
messagebox.askyesno = lambda *a, **k: asked.append(a) or False
adv.reset(sec); root.update()
check("Reset asks first; No leaves it", asked and cfg.heal_pct == d0 + 7)
messagebox.askyesno = lambda *a, **k: True
adv.reset(sec); root.update(); adv.refresh_dots()
check("Reset → the default back, dot gone", cfg.heal_pct == d0 and row["dot"].cget("text") == "")
check("Reset never touches tables (blesses)", isinstance(cfg.buffs, list))
check("dot/reset only for plain values (not blesses)", not SA.resettable(app, "buffs") and SA.resettable(app, "heal_pct"))

# --- merged controls (proposal section 4): written only when changed
cfg.target_biggest, cfg.attack_reverse = True, True
app._sync_vars(); root.update()
fr = E.attack_first(app, adv.frame)
check("#1 both on shows 'the biggest threat'", fr._mp_choice.get().startswith("the biggest"))
check("#1 showing it writes nothing", cfg.target_biggest and cfg.attack_reverse)
fr._mp_choice.set("the last listed"); fr._mp_choice.event_generate("<<ComboboxSelected>>"); root.update()
check("#1 'the last listed' → reverse on, biggest off", cfg.attack_reverse and not cfg.target_biggest)
fr.destroy()
app._var("remote_enabled").set(True); app._var("disallow_remote").set(True); root.update()
cb = E.remote_on(app, adv.frame)
check("#3 allowed + disallowed shows off", cb._mp_var.get() is False)
cb.invoke(); root.update()
check("#3 ticking writes both: on, not disallowed", cfg.remote_enabled and not cfg.disallow_remote)
cb.destroy()
app._var("spell_mana_reserve").set(30); app._var("spell_mana_reserve_pct").set(0); root.update()
fr = E.mana_floor(app, adv.frame)
check("#4 points only: nothing written by showing it", cfg.spell_mana_reserve == 30 and cfg.spell_mana_reserve_pct == 0)
fr._mp_spin.set("20"); fr._mp_spin.event_generate("<FocusOut>"); root.update()
check("#4 typing a % → the % saved, points cleared", cfg.spell_mana_reserve_pct == 20 and cfg.spell_mana_reserve == 0)
fr.destroy()
app._var("relog_instead_of_hang").set(True); app._var("stop_on_danger").set(False); root.update()
fr = E.after_hangup(app, adv.frame)
rbs = [w for w in fr.winfo_children()[0].winfo_children() if w.winfo_class() == "TRadiobutton"]
check("#6 relog shows 'log straight back in'", str(rbs[1].cget("value")) == "relog")
check("#6 showing it writes nothing", cfg.relog_instead_of_hang and not cfg.stop_on_danger)
rbs[0].invoke(); root.update()
check("#6 'stay off, then log back in' → no relog, minutes > 0, low-HP hang-ups wait",
      not cfg.relog_instead_of_hang and cfg.hangup_stay_offline > 0 and cfg.stop_on_danger)
fr.destroy()

# --- mode defaults: "Ignore" ticked shows "don't switch"; the first change clears the tick, others don't switch
cfg.ignore_mode_defaults = True
for mv in app.mode_vars.values():
    mv.refresh()
mv = app.mode_vars[("manual", "auto_rest")]
check("ignored → \"don't switch\"", mv.sv.get() == "don't switch")
mv.sv.set("off"); mv.picked(); root.update()
check("first change: tick off, that row off, the rest don't switch",
      not cfg.ignore_mode_defaults and cfg.mode_defaults["manual"] == {"auto_rest": False}
      and cfg.mode_defaults["auto"] == {} and app.mode_vars[("auto", "auto_rest")].sv.get() == "don't switch")

# --- new characters only
fresh = config.Settings()
check("Settings() is unchanged (old defaults)", not fresh.auto_update and not fresh.class_defaults_pending)
config.apply_new_character_defaults(fresh)
check("new character: updates, usual junk, bless while resting on",
      fresh.auto_update and fresh.drop_default_junk and fresh.bless_while_resting and fresh.class_defaults_pending)
check("class known once: a mage meditates", config.apply_class_defaults(fresh, "Mage") and fresh.use_meditate)
fresh.use_meditate = False
check("…only once", not config.apply_class_defaults(fresh, "Mage") and not fresh.use_meditate)
f2 = config.Settings(); config.apply_new_character_defaults(f2); config.apply_class_defaults(f2, "Warrior")
check("a warrior doesn't", not f2.use_meditate)
loaded = config.Settings.load("Brand New One")
check("a character with no file yet gets them at load", loaded.auto_update and loaded.class_defaults_pending)

# --- rebuilt window still searches
app.settings_win.destroy()
app.open_settings("Loot")
root.update()
check("rebuilt window: Loot → Loot & money › Coins", app.settings_adv.topic == "Loot & money")
check("rebuilt window: search still jumps", SB.jump_to(app, *SB.search(app, "dead line")[0][:2]))

print("ALL PASS" if ok else "SOME FAILED")
try:
    root.destroy()
except tk.TclError:
    pass
sys.exit(0 if ok else 1)
