"""Simulate (Map window → room panel → Simulate…): your character against what spawns in one room.

Planned in CLAUDE.md after 0.8.108 (Dan): "runs the current character (stats, MudPilot's combat spells/attacks, gear)
against that room's spawns: rounds to kill, damage dealt/taken a round, mana per kill, can it win without resting,
exp/hour with respawn times; tweak inputs (attack spell, party members, number of mobs) without touching saved
settings."

How it works (rough, and says so — the same building blocks as the combat calculator and Best spots):
  * per monster: your damage a round (the spell MudPilot would pick — Spells tab, area spell at N+ mobs, Spellcasting
    counts — or your weapon when no spell is worth casting), its damage a round to you (MME's monster attack
    simulator at your AC / DR / magic resist), rounds to kill, mana and HP per kill;
  * the room: a few hundred full spawns drawn from the lair list (MME "(Max N)"), fought round by round the way the
    bot fights — area spell while enough are standing, else the target, melee once the mana's gone — every monster
    still standing hitting you;
  * exp an hour camping it = exp a clear over max(fight + rest + a step out and back, its respawn time).
    Rest rates are Best case's rough ones. Party members are counted as copies of you: they add damage, share the
    hits and split the exp.
Nothing here changes a setting: the window's inputs live only in the window.
"""
from __future__ import annotations

import math
import random

from . import gearcalc as G

ROUND_SECS = 5.0            # a combat round
STEP_SECS = 6.0             # a step out and back in between clears (camping one room)
SAMPLES = 300               # full spawns drawn for the room numbers
ROW_SAMPLES = 200           # rolled fights per monster for its row
TICK_SECS = 30.0            # the server's mana tick when MudPilot hasn't timed it yet (Paradigm: 29.99 s)
FISTS = {"name": "fists", "abils": {}, "Speed": 1000, "Min": 1, "Max": 4, "StrReq": 0, "Accy": 0}


def defaults(session) -> dict:
    """The window's starting inputs, from what MudPilot knows about you (stat, inventory, Spells tab)."""
    st, cfg = session.state, session.settings
    from .gamestate import wielded
    try:
        v = st.abil_value(145, "total")
        mreg = float(v[0]) if v else 0.0
    except Exception:
        mreg = 0.0
    return {"level": int(st.level or cfg.char_level or 30), "hp": int(st.max_hp or 300), "ma": int(st.max_ma or 0),
            "spc": int(st.spellcasting or cfg.spellcasting or 0), "ac": int(getattr(st, "ac", 0) or 0),
            "dr": int(getattr(st, "dr", 0) or 0), "mr": int(getattr(st, "magic_res", 0) or 50),
            "mreg": mreg, "hreg": 0.0,
            "class": st.char_class or cfg.char_class or "",
            "weapon": wielded(getattr(st, "carrying", "") or "") or "",
            "spell": "",                        # "" = what MudPilot would pick, "melee", or a spell's short name
            "area": cfg.multi_spell or "", "area_min": int(cfg.multi_min_mobs or 3) if cfg.use_area_min else 0,
            "party": 1, "mobs": 0,              # 0 = the lair's own Max
            "rest_below": int(cfg.rest_below_hp or 0),
            "dodge": your_dodge(session), "prot_evil": _abil_total(st, 24),
            "agility": int(st.agility or 50), "strength": int(st.strength or 50),
            "encum": int(st.enc[3]) if getattr(st, "enc", None) else 33}


def _abil_total(st, aid) -> int:
    """What 'abil' last showed for this ability, gear + spells + granted (0 = not read)."""
    try:
        v = st.abil_value(aid, "total")
        return int(v[0]) if v else 0
    except Exception:
        return 0


def your_dodge(session) -> int:
    """Your dodge, added up the way the game does (rough): Level / 5, (AGI - 50) / 3, (CHA - 50) / 5, plus Dodge(34)
    from gear, spells and granted as 'abil' last showed it (or your worn gear's, if it hasn't been read).
    (sim_calibrate 2026-12-01: with dodge 0 the crabs at Tidepool were predicted to hit Miserable PVE on 42% of
    swings; the traces showed 15% hits and 27% dodges, which this sum — about 96 with blur and manashield up —
    reproduces.)"""
    st = session.state
    lvl = int(st.level or session.settings.char_level or 0)
    agi, cha = int(st.agility or 0), int(st.charm or 0)

    def tz(a, b):                                   # the game truncates toward zero
        return a // b if a >= 0 else -((-a) // b)
    d = lvl // 5 + (tz(agi - 50, 3) if agi else 0) + (tz(cha - 50, 5) if cha else 0)
    try:
        v = st.abil_value(34, "total")
    except Exception:
        v = None
    if v:
        d += int(v[0])
    else:
        try:
            d += sum(int((g.get("abils") or {}).get(34, 0) or 0)
                     for g in G.worn_items(session.world, getattr(st, "carrying", "") or "").values())
        except Exception:
            pass
    return max(0, d)


class _Model:
    """Your numbers vs monsters, cached per monster / room mix."""

    def __init__(self, session, o: dict):
        self.s, self.o, self.w = session, o, session.world
        cfg = session.settings
        self.thr = (cfg.spell_min_pct or 0) / 100
        self.bonus = cfg.spell_dmg_bonus or 0
        self.book = session.spellbook
        try:
            # the spells the bot would pick from: every attack spell you know only with 'Choose spells
            # automatically' on, else just the Spells tab's list (sim_calibrate 2026-12-01: Buddy has it off and
            # only smashes, but Simulate had him casting godstrike)
            self.cands = list(session.spell_candidates()) if cfg.auto_spells else \
                [sp for sp in (self.book.find(x) for x in cfg.attack_spells or []) if sp]
        except Exception:
            self.cands = []
        cname = (o.get("class") or "").lower()
        c = next((c for c in self.w.classes.values() if (c.get("Name") or "").lower() == cname), {})
        self.fighter = G.Fighter(level=o["level"], combat=max(int(c.get("CombatLVL") or 3) - 2, 0),
                                 agility=o.get("agility", 50), strength=o.get("strength", 50),
                                 encum_pct=o.get("encum", 33))
        wn = (o.get("weapon") or "").lower()
        self.weapon = next((g for g in self.w.gear.values() if (g.get("name") or "").lower() == wn), None) or FISTS
        self.kind = G.attack_kind(cfg.attack_cmd)
        self.forced = self._find(o.get("spell"))
        self.area = self._find(o.get("area"))
        self._hit, self._melee, self._pick = {}, {}, {}
        self._swings = None

    def _find(self, short):
        short = (short or "").strip()
        if not short or short.lower() == "melee":
            return None
        return self.book.find(short)

    # ---- it -> you
    def hit(self, mon) -> float:
        """Its average damage a round to you (MME's attack simulator at your defences)."""
        n = mon["num"]
        if n not in self._hit:
            avg = None
            try:
                from . import monattack
                o = self.o
                user = {"ac": o["ac"], "dr": o["dr"], "dodge": o.get("dodge", 0), "mr": o["mr"], "rfir": 0,
                        "rcol": 0, "rlit": 0, "rsto": 0, "rwat": 0, "antimagic": False,
                        "prot_evil": o.get("prot_evil", 0)}
                r = monattack.simulate(self.w, n, user, rounds=400, seed=1,
                                       greatermud=(self.s.settings.exp_formula == "greatermud"))
                avg = r["avg"] if r else None
            except Exception:
                avg = None
            if avg is None:
                avg = float((mon.get("attack_data") or {}).get("mme_avg") or 0)
            self._hit[n] = float(avg)
        return self._hit[n]

    # ---- you -> it
    def melee_roll(self, mon, rng, party=1) -> float:
        """A round of your weapon, rolled: each swing min..max around melee()'s average (the maul's 20-70 came out
        150-540 on Buddy's smashes, 0.44-1.56 x its average). party: copies of you, each swinging."""
        avg = self.melee(mon)
        lo, hi = int(self.weapon.get("Min") or 0), int(self.weapon.get("Max") or 0)
        if not avg or hi <= 0 or lo > hi:
            return avg
        mid = (lo + hi) / 2
        if self._swings is None:
            try:
                self._swings = G.weapon_round(self.weapon, self.fighter, mon, self.kind).swings or 1
            except Exception:
                self._swings = 1
        n = max(1, party) * max(1, round(self._swings))
        return avg * sum(rng.uniform(lo / mid, hi / mid) for _ in range(n)) / n

    def melee(self, mon) -> int:
        n = mon["num"]
        if n not in self._melee:
            try:
                self._melee[n] = int(G.weapon_round(self.weapon, self.fighter, mon, self.kind).round_dmg)
            except Exception:
                self._melee[n] = 0
        return self._melee[n]

    def pick(self, alive: list):
        """What you'd do this round with these monsters standing (target first): (spell or None, {num: dmg},
        mana). An area spell hits every one standing; melee and single-target spells the target only."""
        from .spells import calc, spell_kind
        key = tuple(m["num"] for m in alive)
        if key in self._pick:
            return self._pick[key]
        o, lvl, spc = self.o, self.o["level"], self.o["spc"]
        tgt = alive[0]
        sp = None
        if (o.get("spell") or "").strip().lower() == "melee":
            sp = None
        elif self.forced:
            sp = self.forced
        else:
            if self.area and o.get("area_min") and len(alive) >= o["area_min"]:
                sp = self.area
            else:
                try:
                    p = self.book.auto_pick(self.cands, alive, lvl, 10 ** 6, self.thr, spc, self.bonus,
                                            area_min=o.get("area_min") or 0)
                    sp = p[0] if p else None
                except Exception:
                    sp = None
        out = None
        if sp:
            kind = spell_kind(sp) or "single"
            c = calc(sp, lvl, tgt, spc, self.bonus)
            mana = int(c.mana or 0)
            if kind == "single":
                dmg = {tgt["num"]: c.round_dmg}
            else:
                per = {m["num"]: calc(sp, lvl, m, spc, self.bonus).round_dmg for m in alive}
                if kind == "divided":
                    per = {k: v / len(alive) for k, v in per.items()}
                dmg = per
            out = (sp, dmg, mana)
            if sum(dmg.values()) <= 0 and not self.forced:
                out = None
        if out is None:
            out = (None, {tgt["num"]: self.melee(tgt)}, 0)
        self._pick[key] = out
        return out

    def roll(self, sp, alive: list, rng) -> dict:
        """This round's damage from sp, rolled the way the game does: each cast lands at your cast chance and rolls
        min..max (an area spell's one roll hits every one standing, then each one's resists). Averages pick()'s
        numbers, but a spell whose average just kills a monster leaves it standing on a low roll.
        (sim_calibrate 2026-12-01: chai averages 609 on 540-HP crabs, so the average said one round a room; the
        game rolled 400-868 and the traces showed 1.44 rounds a room.)"""
        from .spells import calc, spell_kind
        o = self.o
        kind = spell_kind(sp) or "single"
        tgts = alive if kind != "single" else alive[:1]
        c0 = calc(sp, o["level"], tgts[0], o["spc"], self.bonus)
        mult = 1 + round(self.bonus / 100, 2) if self.bonus > 0 else 1
        lo, hi = c0.min * mult, c0.max * mult
        rolls = [rng.uniform(lo, hi) if rng.random() * 100 < c0.cast_chance else 0.0 for _ in range(max(1, c0.casts))]
        mid = (lo + hi) / 2 or 1
        out = {}
        for m in tgts:
            c = calc(sp, o["level"], m, o["spc"], self.bonus)
            keep = (c.per_cast / mid) * (1 - c.full_resist / 100) if c.per_cast else 0.0
            d = sum(rolls) * keep
            out[m["num"]] = d / len(tgts) if kind == "divided" else d
        return out


def _fight(model: _Model, mobs: list, mana_left: float, party: int, hp_max: float = 0, rng=None):
    """One fight, round by round: (rounds, HP you lost, mana spent, won). Party members are copies of you.
    Ends when they're all down, you're dead (lost >= hp_max) or nothing you have hurts what's left.
    rng: roll each cast's damage (_Model.roll) instead of using the average."""
    from .spells import spell_kind
    hp = [float(m.get("hp") or 0) for m in mobs]
    rounds, lost, spent = 0, 0.0, 0.0
    while any(v > 0 for v in hp) and rounds < 200:
        rounds += 1
        alive_i = [i for i, v in enumerate(hp) if v > 0]
        alive = [mobs[i] for i in alive_i]
        sp, dmg, mana = model.pick(alive)
        can = dmg                                   # what it does on average (a missed cast isn't "can't hurt it")
        if sp is not None and mana > mana_left:
            sp, dmg, mana = None, {alive[0]["num"]: model.melee(alive[0])}, 0     # out of mana: the weapon
            can = dmg
            if rng is not None:
                dmg = {alive[0]["num"]: model.melee_roll(alive[0], rng, party)}
        elif sp is not None and rng is not None:
            rolled = [model.roll(sp, alive, rng) for _p in range(party)]   # each copy of you rolls its own
            dmg = {k: sum(r.get(k, 0) for r in rolled) / party for k in rolled[0]}   # (x party below)
        elif rng is not None:
            dmg = {alive[0]["num"]: model.melee_roll(alive[0], rng, party)}
        mana_left -= mana
        spent += mana
        # about half their swings in a round come before yours: what you kill this round only gets that half in
        # (sim_calibrate 2026-12-01: Tidepool crabs got ~0.8 swings each before Miserable PVE's first cast and
        #  ~1.6 a full round after; counting a whole round for crabs killed by the first cast doubled the damage)
        lost += sum(model.hit(m) for m in alive) / party / 2
        area = sp is not None and spell_kind(sp) in ("full", "divided")
        hits = alive_i if area else alive_i[:1]
        for i in hits:
            hp[i] -= dmg.get(mobs[i]["num"], 0) * party
        lost += sum(model.hit(mobs[i]) for i in alive_i if hp[i] > 0) / party / 2   # the rest, from those left
        if sum(can.get(mobs[i]["num"], 0) for i in hits) <= 0 or (hp_max and lost >= hp_max):
            break                                                     # can't hurt it / you're dead
    return rounds, lost, spent, all(v <= 0 for v in hp) and not (hp_max and lost >= hp_max)


def _tick_up(session, o) -> float:
    """Mana a server tick gives you up and about (statbreaks.mana_tick: level, your casting stat, ManaRgn%)."""
    try:
        from .statbreaks import mana_tick
        st, w = session.state, session.world
        cname = (o.get("class") or "").lower()
        c = next((c for c in w.classes.values() if (c.get("Name") or "").lower() == cname), {})
        return float(mana_tick(o["level"], int(st.intellect or 0), int(st.willpower or 0), int(st.charm or 0),
                               int(c.get("MageryType") or 0), int(c.get("MageryLVL") or 0), int(o.get("mreg") or 0),
                               para="para" in (session.settings.board or "").lower()))
    except Exception:
        return 0.0


def run(session, room, opts: dict | None = None) -> dict:
    """Simulate this room with these inputs (defaults(session), changed by any opts). Nothing is saved."""
    from .danger import lair_spawn
    from .lair_camp import respawn_secs, realm_of
    o = defaults(session)
    o.update(opts or {})
    o["party"] = max(1, int(o.get("party") or 1))
    w = session.world
    room = tuple(room)
    r = w.room(room)
    if not r:
        return {"error": f"No room {room[0]}/{room[1]} on this map."}
    spawns = w.room_spawns(room)
    if not spawns:
        return {"error": "Nothing spawns here in MME."}
    model = _Model(session, o)
    # ---- one row per monster that can turn up
    rows = []
    for mon, how in spawns:
        if not mon.get("hp"):
            continue
        sp, dmg, mana = model.pick([mon])
        d = dmg.get(mon["num"], 0) * o["party"]
        hit = model.hit(mon) / o["party"]
        rounds = math.ceil(mon["hp"] / d) if d > 0 else None
        hp_kill = round(hit * rounds) if rounds else None
        if rounds:
            # rolled, not the average: a spell that kills it on an average roll doesn't on a low one
            rr = random.Random(2)
            fs = [_fight(model, [mon], 10 ** 9, o["party"], 0, rng=rr) for _ in range(ROW_SAMPLES)]
            rounds = round(sum(f[0] for f in fs) / ROW_SAMPLES, 1)
            hp_kill = round(sum(f[1] for f in fs) / ROW_SAMPLES)
        rows.append({"num": mon["num"], "name": mon["name"], "how": how, "hp": int(mon["hp"]),
                     "exp": float(mon.get("exp") or 0),
                     "with": (sp.get("Short") or sp.get("Name")) if sp else "melee",
                     "dealt": d, "taken": round(hit, 1), "rounds": rounds,
                     "mana_kill": round(mana * rounds) if rounds else None,
                     "hp_kill": hp_kill,
                     "regen_h": float(mon.get("regen_h") or 0)})
    # ---- the room: full spawns from the lair list, fought the way the bot fights
    n_max, lair = lair_spawn(w, room)
    lair = [m for m in lair if m.get("hp") and not m.get("regen_h")]
    pool = lair or [mon for mon, how in spawns if mon.get("hp")]
    n = int(o.get("mobs") or 0) or n_max or 1
    out = {"room": room, "name": r.name, "rows": rows, "inputs": o, "mobs": n, "lair_max": n_max,
           "pool": len(pool)}
    if not pool:
        return out
    rng = random.Random(1)
    tot = {"rounds": 0.0, "lost": 0.0, "mana": 0.0, "exp": 0.0}
    worst, wins, dies, broke = 0.0, 0, 0, 0
    # (calc_tools 2026-12-06: every sample, even one monster of one kind — the fights are rolled since sim_calibrate,
    #  so a single sample was one lucky or unlucky roll: rotting beholder 17/2019 said "wins every spawn" for Miserable
    #  PVE where 82% of rolls lose)
    samples = SAMPLES
    for _ in range(samples):
        mobs = [rng.choice(pool) for _i in range(n)]
        rounds, lost, spent, won = _fight(model, mobs, float(o["ma"]) if o["ma"] else 0.0, o["party"],
                                          float(o["hp"] or 0), rng=rng)
        tot["rounds"] += rounds
        tot["lost"] += lost
        tot["mana"] += spent
        tot["exp"] += sum(float(m.get("exp") or 0) for m in mobs) if won else 0
        worst = max(worst, lost)
        wins += won
        dies += lost >= o["hp"]
        broke += bool(o["ma"]) and spent >= o["ma"]
    k = float(samples)
    fight = {x: v / k for x, v in tot.items()}
    hp_max, ma_max = max(1, o["hp"]), o["ma"]
    # rest: Best case's rough rates (bestcase.exp_hr), or the mana tick MudPilot has timed; mana also comes back
    # while you fight and walk, so only what that doesn't cover needs a rest. The first round lands about half a
    # round after you attack. (sim_calibrate 2026-12-01, Miserable PVE at Tidepool: rest was predicted at ~14 s a
    # lair and fights at 7.4 s; the logs showed ~5 s of rest and ~5 s of fighting a lair, ~4.8 mana/s coming back
    # while up.)
    hreg = max(0.2, hp_max * 0.004 + o.get("hreg", 0) / 50)
    mreg = max(0.05, max(ma_max, 1) * 0.004 + o.get("mreg", 0) / 50)
    up = 0.0
    if ma_max:
        rc = getattr(getattr(session, "bot", None), "regen", None)
        try:
            per = float(rc.srv_period or 0) if rc else 0.0
            if per and rc.srv_tick_gain("rest"):
                mreg = rc.srv_tick_gain("rest") / per
            up = (rc.srv_tick_gain("walk") / per) if per else 0.0
        except Exception:
            up = 0.0
        if not up:
            up = _tick_up(session, o) / TICK_SECS
    fight_secs = max(fight["rounds"] - 0.5, 0.5) * ROUND_SECS if fight["rounds"] else 0.0
    rest = max(fight["lost"] / hreg,
               (max(0.0, fight["mana"] - up * (fight_secs + STEP_SECS)) / mreg) if ma_max else 0)
    busy = fight_secs + rest + STEP_SECS
    resp = respawn_secs(getattr(r, "delay", 0), realm_of(session)) if n_max else None
    if not n_max:
        boss_h = max((float(m.get("regen_h") or 0) for m in pool), default=0)
        resp = boss_h * 3600 if boss_h else None
    cycle = max(busy, resp or 0)
    # clears before you'd rest: down to the Rest-below HP mark, or out of mana
    room_hp = hp_max * (1 - (o.get("rest_below") or 0) / 100)
    by_hp = room_hp / fight["lost"] if fight["lost"] > 0 else float("inf")
    by_ma = ma_max / fight["mana"] if (ma_max and fight["mana"] > 0) else float("inf")
    out.update(fight_rounds=fight["rounds"], hp_lost=fight["lost"], hp_lost_worst=worst, mana=fight["mana"],
               exp_clear=fight["exp"], win_pct=100 * wins / k, die_pct=100 * dies / k, mana_out_pct=100 * broke / k,
               no_rest=(worst < hp_max and broke == 0 and wins == samples),
               clears_per_rest=min(by_hp, by_ma), rest_secs=rest, busy_secs=busy, respawn_secs=resp,
               cycle_secs=cycle,
               exp_hr=(fight["exp"] * 3600 / cycle) if (resp and cycle) else None,
               exp_hr_you=(fight["exp"] * 3600 / cycle / o["party"]) if (resp and cycle) else None,
               # a loop of rooms like this one, each full when you walk in: the fight and rest are the limit (the
               # step out and back is camping's; the summary says walking isn't counted)
               exp_hr_loop=fight["exp"] * 3600 / (busy - STEP_SECS) if busy > STEP_SECS else None)
    return out


def summary(res: dict) -> list:
    """Plain-English lines for the window (and the test)."""
    if res.get("error"):
        return [res["error"]]
    o = res["inputs"]
    out = [f"{res['mobs']} at once" + (f" (the lair's Max {res['lair_max']})" if res['lair_max'] and
                                       res['mobs'] == res['lair_max'] else "")
           + f", drawn from {res['pool']} kinds" + (f", party of {o['party']}" if o["party"] > 1 else "") + "."]
    if "fight_rounds" not in res:
        return out
    out.append(f"A clear takes about {res['fight_rounds']:.1f} rounds; you lose ~{res['hp_lost']:.0f} HP "
               f"(worst {res['hp_lost_worst']:.0f} of {o['hp']}) and spend ~{res['mana']:.0f} mana.")
    if res["die_pct"] >= 1:
        out.append(f"You'd die in about {res['die_pct']:.0f}% of full spawns — don't stand in it at these numbers.")
    elif res["no_rest"]:
        c = res["clears_per_rest"]
        out.append("Wins every spawn from full without resting"
                   + (f"; about {c:.1f} clears before a rest." if c != float("inf") else "; never needs a rest."))
    else:
        why = []
        if res["hp_lost_worst"] >= o["hp"]:
            why.append("the worst spawns would kill you")
        if res["mana_out_pct"]:
            why.append(f"mana runs out in {res['mana_out_pct']:.0f}%")
        if res["win_pct"] < 100 and not why:
            why.append(f"you win {min(res['win_pct'], 99.0):.0f}%")
        out.append("Can't always win from full without resting: " + (", ".join(why) or "too close to call") + ".")
    if res["die_pct"] >= 50:
        return out
    if res.get("respawn_secs"):
        out.append(f"Camping it: ~{res['exp_clear']:,.0f} exp a clear, back every {res['respawn_secs'] / 60:.1f} min "
                   f"(busy {res['busy_secs']:.0f} s incl. rest) → ~{res['exp_hr']:,.0f} exp/hr"
                   + (f" (~{res['exp_hr_you']:,.0f} yours)" if o["party"] > 1 else "") + ".")
    else:
        out.append("No respawn time in MME for this room (wanderers): no camping exp/hr.")
    if res.get("exp_hr_loop") and res["die_pct"] < 1:
        out.append(f"A loop of rooms like it, full each time you walk in: ~{res['exp_hr_loop']:,.0f} exp/hr "
                   "(walking between them not counted).")
    return out


# ---------------------------------------------------------------- window
def _window_cls():
    import tkinter as tk
    from tkinter import ttk

    MUTED, GOOD, BAD = "#8a94a6", "#5cff7a", "#ff6b6b"

    class SimulateWin(tk.Toplevel):
        """You vs this room. Change anything on the left; nothing is saved."""

        FIELDS = (("level", "Level"), ("hp", "Max HP"), ("ma", "Max mana"), ("spc", "Spellcasting"),
                  ("ac", "Armour class"), ("dr", "Damage resist"), ("dodge", "Dodge"),
                  ("prot_evil", "Prot. from evil"), ("mr", "Magic resist"),
                  ("party", "Party members"), ("mobs", "Monsters at once (0 = lair max)"),
                  ("area_min", "Area spell at"), ("rest_below", "Rest below HP %"))

        def __init__(self, app, room):
            super().__init__(app.root)
            self.app, self.s, self.room = app, app.s, tuple(room)
            r = self.s.world.room(self.room)
            self.title(f"Simulate {room[0]}/{room[1]} {r.name if r else ''} — MudPilot")
            self.configure(background="#161b22")
            self.geometry("900x570")
            d = defaults(self.s)
            self.v = {}
            fr = ttk.Frame(self, padding=10)
            fr.pack(fill="both", expand=True)
            left = ttk.LabelFrame(fr, text="You (this window only)", padding=8)
            left.pack(side="left", fill="y")
            right = ttk.Frame(fr)
            right.pack(side="left", fill="both", expand=True, padx=(10, 0))
            spells = ["", "melee"] + sorted({(sp.get("Short") or "") for sp in self._cands() if sp.get("Short")})
            for i, (k, lbl) in enumerate((("spell", "Attack (blank = MudPilot's pick)"), ("area", "Area spell"))):
                self.v[k] = tk.StringVar(value=str(d[k]))
                ttk.Label(left, text=lbl).grid(row=i, column=0, sticky="w")
                ttk.Combobox(left, textvariable=self.v[k], values=spells, width=10).grid(row=i, column=1, sticky="w",
                                                                                         pady=1)
            for i, (k, lbl) in enumerate(self.FIELDS, start=2):
                self.v[k] = tk.StringVar(value=str(d[k]))
                ttk.Label(left, text=lbl).grid(row=i, column=0, sticky="w")
                ttk.Spinbox(left, from_=0, to=99999, width=8, textvariable=self.v[k]).grid(row=i, column=1,
                                                                                          sticky="w", pady=1)
            n = len(self.FIELDS) + 2
            ttk.Button(left, text="Simulate", style="Accent.TButton", command=self.run).grid(
                row=n, column=0, columnspan=2, sticky="we", pady=(8, 0))
            ttk.Label(left, text="Filled from 'stat', your weapon and the Combat tab. Rough: party members count as "
                                 "copies of you; rest rates are estimates.", style="Muted.TLabel",
                      wraplength=240).grid(row=n + 1, column=0, columnspan=2, sticky="w", pady=(4, 0))
            self.d = d
            self.summary = ttk.Label(right, text="", style="Head.TLabel", justify="left", wraplength=560)
            self.summary.pack(anchor="w")
            cols = ("Monster", "How", "Exp", "HP", "With", "Dealt/rd", "Taken/rd", "Rounds", "Mana/kill", "HP/kill")
            self.t = ttk.Treeview(right, columns=cols, show="headings", height=12)
            for c, wd in zip(cols, (140, 70, 60, 45, 55, 60, 60, 50, 65, 55)):
                self.t.heading(c, text=c)
                self.t.column(c, width=wd, anchor="w")
            self.t.tag_configure("bad", foreground=BAD)
            self.t.pack(fill="both", expand=True, pady=(8, 0))
            self.after(50, self.run)

        def _cands(self):
            try:
                return list(self.s.spell_candidates())
            except Exception:
                return []

        def _opts(self):
            o = {}
            for k in self.v:
                val = self.v[k].get().strip()
                if k in ("spell", "area"):
                    o[k] = val
                    continue
                try:
                    o[k] = int(float(val))
                except (ValueError, OverflowError):     # ('1e999' / 'inf' typed in a box: the usual value)
                    o[k] = self.d[k]
            return o

        def run(self):
            try:
                res = run(self.s, self.room, self._opts())
            except Exception as ex:
                res = {"error": f"Couldn't simulate it: {ex}"}
            lines = summary(res)
            bad = bool(res.get("die_pct", 0) >= 1 or (res.get("rows") and not res.get("no_rest")))
            self.summary.configure(text="\n".join(lines), foreground=BAD if bad else (GOOD if res.get("rows") else
                                                                                       MUTED))
            self.t.delete(*self.t.get_children())
            hp = self._opts().get("hp") or 1
            for x in res.get("rows") or []:
                tag = ("bad",) if (x["hp_kill"] is None or x["hp_kill"] >= hp) else ()
                self.t.insert("", "end", tags=tag, values=(
                    x["name"], x["how"], f"{x['exp']:,.0f}", x["hp"], x["with"], f"{x['dealt']:.0f}",
                    f"{x['taken']:.0f}", x["rounds"] or "—", "—" if x["mana_kill"] is None else x["mana_kill"],
                    "—" if x["hp_kill"] is None else x["hp_kill"]))

    return SimulateWin


def open_window(app, room):
    return _window_cls()(app, room)
