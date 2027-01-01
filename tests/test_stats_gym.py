# SPDX-License-Identifier: GPL-3.0-only
"""The stats gym (STATS-GYM-73, DBG-GYM-KITS-73; docs/STATS_GYM.md).

The engine side read as source: the gym is entered and left as the same character, its hooks cost one pointer test
each while it is off, its driver goes through the game's own paths (the strike key's pick and probe, the use key's
open) and never works out a result itself, its log writes no float through the C library, its New Game reset is
registered, and the room the image step builds matches the engine's numbers. The reference model
(tools/gym_reference.py) passes a log made by the rules and fails each deliberately broken one: a result against its
roll, a missing or extra skill use, a wrong progress gain, a wrong chance, a biased roll stream, a state that changed on
the way back, a cut log; no log and missing game values are UNVERIFIED, never a pass. The room compiles where the BSP
tools are (ERICW_BIN). The formula check (FormulaCheck) holds the engine's skill-gain and level-progress functions to
the actions a point and a level take by the original's rules, and fails each of four deliberately wrong rules. The kits
(Kits) run the kits' rules on the kits file and made-up rows and on the masters' armour against the reference's sets,
and tell three deliberately wrong rules apart; the engine gives gym copies only, worn by the game's own equip rule with
its sounds. The kits file (KitsFile, config/gym-kits.txt) is read from the disk when a kit command runs and freed when it
ends, nothing of it resident: the engine's reader and tools/gym_kits.py read the shipped file the same way and refuse the
same made-up files at the same line, and the builder refuses a file they refuse."""
import math
import os
import random
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import gym_kits  # noqa: E402
import gym_reference as ref  # noqa: E402

SRC = ROOT / 'engine/aga/src'
TOOLS = Path(os.environ['ERICW_BIN']) if os.environ.get('ERICW_BIN') else None


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


VALUES = {'gmst': {'fPickLockMult': -1.0, 'fTrapCostMult': 0.0, 'fFatigueBase': 1.25, 'fFatigueMult': 0.5,
                   'fMajorSkillBonus': 0.75, 'fMinorSkillBonus': 1.0, 'fMiscSkillBonus': 1.25,
                   'fSpecialSkillBonus': 0.8},
          'skills': {'18': {'specialization': 2, 'use': [2.0, 1.0, 0.0, 0.0]}}}
CLASS_SKILLS = [8, 18, 22, 21, 23, 24, 20, 19, 17, 4]   # Security (18) at an odd place: a major skill


def make_log(tries=400, seed=7, level=10, bias=0, mode='gym', fatigue=(300.0, 300.0), arrive_health=None):
    """A gym log as the engine writes it, its numbers made by the rules (the reference's, written out again here)."""
    rng = random.Random(seed)
    lines = ['# AWGYM1,stats gym log', '# engine,v0.0.73-test', '# image,test', '# tag,unit', '# seed,7,dbg gym seed',
             '# setting,fPickLockMult,-1.000000', '# class,test_class,2,' + ' '.join(map(str, CLASS_SKILLS))]
    seq = [0]

    def row(kind, *fields):
        seq[0] += 1
        lines.append(','.join([kind, str(seq[0]), '%.4f' % (seq[0] / 1000.0), mode] + [str(f) for f in fields]))

    def state(tag, checksum, security, progress, health=100.0):
        row('state', tag, 1, 0, checksum, '40 40 40 40 40 40 40 40', ' '.join(['5'] * 18 + [str(security)] + ['5'] * 8),
            '%.6f' % progress, '%.1f' % health, '50.0', '300.0')
    skill, progress, uses_left = 15, 0.0, 25
    state('enter', '0000aaaa', skill, progress, 93.0 if arrive_health is not None else 100.0)
    if arrive_health is not None:
        state('arrive', '0000aaaa', skill, progress, arrive_health)
    term = 1.25 - 0.5 * (1 - fatigue[0] / fatigue[1])
    for _ in range(tries):
        chance = (0.2 * 40 + 0.1 * 40 + skill) * 1.0 * term - level
        roll = min(99, max(0, rng.randrange(100) - bias))
        result = 'impossible' if chance <= 0 else 'success' if roll <= chance else 'fail'
        row('try', 'pick', 'aw_gym_pick_apprentice_01', '1.0000', uses_left, 25, 16776960, level, '', 0,
            '40.000', '40.000', '%.3f' % skill, '%.6f' % term, '%.3f' % fatigue[0], '%.3f' % fatigue[1],
            '%.5f' % chance, roll, result)
        uses_left = uses_left - 1 if uses_left > 1 else 25
        if result == 'success':
            if skill >= 100:
                row('skilluse', 18, 1, '1.000', skill, '%.6f' % progress, skill, '%.6f' % progress, -1, 1)
                continue
            need = (skill + 1) * 0.75 * 0.8                                  # major, and Stealth is the class's own
            before, after = progress, progress + 1.0 / need
            raised = after >= 1
            skill, progress = (skill + 1, 0.0) if raised else (skill, after)
            row('skilluse', 18, 1, '1.000', skill - raised, '%.6f' % before, skill, '%.6f' % progress, int(raised), 1)
    state('leave', '0000bbbb', skill, progress)
    row('event', 'leave', 'back to seyda_neen, with a comma')
    state('back', '0000bbbb', skill, progress)
    state('reload', '0000bbbb', skill, progress)
    lines.append('# end,0000bbbb,%d' % (len(lines) + 1))
    return '\n'.join(lines) + '\n'


GYM_TOOLS = {'pick': ('aw_gym_pick_apprentice_01', '1.0000', 25), 'probe': ('aw_gym_probe_bent', '0.2500', 5)}
# GYM-PICK-COPY-SWITCH-UNCHECKED-74: the v0.0.74-dev2 A4 session's both workout (lock 20, trap trap_shock00; 12 picks and
# 44 probes, every one full), its pick and probe turns as the log has them (tool, tries), lines 1242 to 1503
DEV2_TURNS = [('probe', 6), ('pick', 2), ('probe', 4), ('pick', 9), ('probe', 13), ('pick', 3), ('probe', 20), ('pick', 2),
              ('probe', 7), ('pick', 1), ('probe', 5), ('pick', 2), ('probe', 6), ('pick', 4), ('probe', 2), ('pick', 2),
              ('probe', 20), ('pick', 1), ('probe', 14), ('pick', 2), ('probe', 1), ('pick', 1), ('probe', 8), ('pick', 15),
              ('probe', 4), ('pick', 7), ('probe', 3), ('pick', 7), ('probe', 17), ('pick', 7), ('probe', 1), ('pick', 4)]
# the log's picks, uses before each try: a copy put away comes back with its own uses (23 at line 1446 after the last
# fresh one, 16 at line 1502 after a copy's last use), where the reference of v0.0.74-dev2 failed it
DEV2_PICK_USES = [25, 24, 25, 24, 23, 22, 21, 20, 19, 18, 17, 25, 24, 23, 25, 24, 25, 25, 24, 25, 24, 23, 22, 25, 24, 25,
                  25, 24, 25, 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14, 13, 12, 11, 23, 22, 21, 20, 19, 18, 17, 16,
                  15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 16, 15]


def workout_tries(turns, given):
    """The tries of a lock workout as the engine makes them (aw_inventory.c slot_wear, aw_security.c use_spent): each
    turn takes a copy of its tool, a plain copy (all its uses) made its own copy with the next serial while one is left,
    else the first copy put away; a try spends one use of it; its last use takes it out. A list of (tool, uses before,
    copy)."""
    serial, plain, kept, out = [0], dict(given), {tool: [] for tool in given}, []
    for tool, tries in turns:
        held = None
        for _ in range(tries):
            if held is None:
                if plain[tool]:
                    plain[tool] -= 1
                    serial[0] += 1
                    held = [serial[0], GYM_TOOLS[tool][2]]
                    kept[tool].append(held)
                else:
                    held = kept[tool][0]
            out.append((tool, held[1], held[0]))
            held[1] -= 1
            if not held[1]:
                kept[tool].remove(held)
                held = None
    return out


def copy_log(tries, named=True, events=None):
    """A gym log of TRIES (tool, uses before, copy), each a failed try (no skill use), with the copy column or without
    it (as a log of v0.0.74-dev3 or older); EVENTS {index: what}: an event row before that try."""
    lines = ['# AWGYM1,stats gym log', '# engine,v0.0.74-test', '# image,test', '# tag,unit', '# seed,7,dbg gym seed',
             '# setting,fPickLockMult,-1.000000', '# class,test_class,2,' + ' '.join(map(str, CLASS_SKILLS)),
             '# columns,try,' + ','.join(ref.LAYOUTS['try'][1 if named else 0])]
    seq = [0]

    def row(kind, *fields):
        seq[0] += 1
        lines.append(','.join([kind, str(seq[0]), '%.4f' % (seq[0] / 1000.0), 'gym'] + [str(f) for f in fields]))
    states = ('1', '0', '0000aaaa', '40 40 40 40 40 40 40 40', ' '.join(['5'] * 18 + ['15'] + ['5'] * 8), '0.000000',
              '100.0', '50.0', '300.0')
    row('state', 'enter', *states)
    for at, (tool, before, copy) in enumerate(tries):
        if events and at in events:
            row('event', events[at], 'unit')
        rid, quality, full = GYM_TOOLS[tool]
        level, trap = (20, '') if tool == 'pick' else (0, 'trap_shock00')
        chance = (0.2 * 40 + 0.1 * 40 + 15) * float(quality) * 1.25 - level
        row('try', tool, rid, quality, before, full, 16776960, level, trap, 0, '40.000', '40.000', '15.000', '1.250000',
            '300.000', '300.000', '%.5f' % chance, 99, 'fail', *([copy] if named else []))
    row('state', 'leave', *states)
    lines.append('# end,0000aaaa,%d' % (len(lines) + 1))
    return '\n'.join(lines) + '\n'


# GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: pick tries whose chance is within a float's step of 0, rested (fatigue term
# 1.25), (Agility, Luck, Security, quality as logged, lock level, the chance as the game works it out in single precision,
# security.cpp 51-53). 'at' is the v0.0.74-dev6 gym's both workout: exactly 0, too complex. Worked out without rounding
# between the steps (an emulator's JIT FPU running the 68040 code), the same inputs gave 0.000000186 at, 0.000000358 below
# and -0.00000097 for the master's pick; in double precision 'above' gives 0.
EDGE = {'below': (82, 28, 16, '1.0000', 44, -3.814697265625e-06), 'at': (30, 40, 6, '1.0000', 20, 0.0),
        'above': (20, 84, 6, '1.0000', 23, 1.9073486328125e-06),
        'above, master': (84, 22, 5, '1.3000', 39, 3.814697265625e-06)}


def edge_log(tries, nine=True):
    """A gym log of TRIES (tool, uses before, copy, EDGE key, roll, result, logged chance or None for the rule's), the
    probes on the box's trap (a bent probe, a chance of 8.4375, roll 99: a fail); the fatigue term and chance to 9
    decimals as the engine logs them now (NINE), or to 6 and 5 as in older logs. A success has its skill use."""
    lines = ['# AWGYM1,stats gym log', '# engine,v0.0.74-test', '# image,test', '# tag,unit', '# seed,7,dbg gym seed',
             '# setting,fPickLockMult,-1.000000', '# class,test_class,2,' + ' '.join(map(str, CLASS_SKILLS)),
             '# columns,try,' + ','.join(ref.LAYOUTS['try'][1])]
    seq = [0]

    def row(kind, *fields):
        seq[0] += 1
        lines.append(','.join([kind, str(seq[0]), '%.4f' % (seq[0] / 1000.0), 'gym'] + [str(f) for f in fields]))
    states = ('1', '0', '0000aaaa', '40 40 40 40 40 40 40 40', ' '.join(['5'] * 18 + ['15'] + ['5'] * 8), '0.000000',
              '100.0', '50.0', '300.0')
    term, chance_format = ('1.250000000', '%.9f') if nine else ('1.250000', '%.5f')
    row('state', 'enter', *states)
    for tool, before, copy, key, roll, result, logged in tries:
        rid, quality, full = GYM_TOOLS[tool]
        if tool == 'probe':
            row('try', tool, rid, quality, before, full, 16776960, 0, 'trap_shock00', 0, '40.000', '40.000', '15.000',
                term, '300.000', '300.000', chance_format % 8.4375, 99, 'fail', copy)
            continue
        agility, luck, security, quality, level, chance = EDGE[key]
        row('try', tool, 'aw_gym_pick_apprentice_01' if quality == '1.0000' else 'aw_gym_pick_master', quality, before,
            full, 16776960, level, '', 0, '%.3f' % agility, '%.3f' % luck, '%.3f' % security, term, '300.000', '300.000',
            chance_format % (chance if logged is None else logged), roll, result, copy)
        if result == 'success':
            gain = 1.0 / ((security + 1) * 0.75 * 0.8)                       # major, and Stealth is the class's own
            row('skilluse', 18, 1, '1.000', security, '0.000000', security, '%.6f' % gain, 0, 1)
    row('state', 'leave', *states)
    lines.append('# end,0000aaaa,%d' % (len(lines) + 1))
    return '\n'.join(lines) + '\n'


FALL_VALUES ={'fFallDamageDistanceMin': 400.0, 'fFallDistanceBase': 0.0, 'fFallDistanceMult': 0.07,
               'fFallAcroBase': 0.25, 'fFallAcroMult': 0.01}
VALUES_ALL = {'gmst': {**VALUES['gmst'], **FALL_VALUES},
              'skills': {**VALUES['skills'], '8': {'specialization': 0, 'use': [0.5, 1.0, 0.0, 0.0]},
                         '20': {'specialization': 2, 'use': [0.15, 0.5, 0.0, 0.0]},
                         '10': {'specialization': 1, 'use': [1.0, 0.0, 0.0, 0.0]},
                         '26': {'specialization': 2, 'use': [1.0, 0.0, 0.0, 0.0]},
                         '0': {'specialization': 0, 'use': [2.5, 0.0, 0.0, 0.0]},
                         '21': {'specialization': 2, 'use': [1.0, 0.0, 0.0, 0.0]},
                         '23': {'specialization': 2, 'use': [1.0, 1.0, 1.0, 1.0]}}}   # Marksman (the masters' SKIL 23)


def fall_rule(height, acrobatics, term=1.25):
    """The original's landing (OpenMW 0.53 character.cpp 282-311, 2243-2277) with FALL_VALUES, written out again here:
    (the health lost, the knockdown)."""
    damage = 0.0 if height < 400 else 0.07 * max(0.0, height - 400 - 1.5 * acrobatics) * (0.25 + 0.01 * (100 - acrobatics))
    return (damage * (1 - 0.25 * term) if damage > 0 else 0.0), damage > 0 and damage > acrobatics * term


def station_log(laps=3, jumps=4, casts=400, blows=300, seed=3, broken=None, falls=6, shots=300, fight_seeds=False):
    """A gym log of the run, the jumps, the casting station, the ring, the fall shaft and the shooting line as the engine
    writes them, the skill uses made by the rules; BROKEN names one deliberate fault. FIGHT_SEEDS: an unseeded run's
    log (dbg gym seed random, GYM-SEED-RANDOM-75), a "fight seed" event row as each ring station's fight begins."""
    rng = random.Random(seed)
    lines = ['# AWGYM1,stats gym log', '# engine,v0.0.73-test', '# image,test', '# tag,stations', '# seed,3,dbg gym seed',
             '# class,test_class,2,' + ' '.join(map(str, CLASS_SKILLS))]
    klass = ref.header_class({'class': ['test_class,2,' + ' '.join(map(str, CLASS_SKILLS))]})
    seq, skills = [0], {8: [30, 0.0], 20: [30, 0.0], 10: [30, 0.0], 26: [30, 0.0], 0: [30, 0.0], 21: [30, 0.0],
                        23: [30, 0.0]}

    def row(kind, *fields):
        seq[0] += 1
        lines.append(','.join([kind, str(seq[0]), '%.4f' % (seq[0] / 1000.0), 'gym'] + [str(f) for f in fields]))

    def state(tag):
        row('state', tag, 1, 0, '0000cccc', '40 40 40 40 40 40 40 40', ' '.join(['5'] * 27), '0.000000', '100.0', '50.0',
            '300.0')

    def use(skill, kind=0):
        base, before = skills[skill]
        after = before + VALUES_ALL['skills'][str(skill)]['use'][kind] / ref.requirement(VALUES_ALL, klass, skill, base)
        raised = after >= 1
        skills[skill] = [base + 1, 0.0] if raised else [base, after]
        row('skilluse', skill, kind, '1.000', base, '%.6f' % before, skills[skill][0], '%.6f' % skills[skill][1],
            int(raised), 1)
    state('enter')
    row('event', 'move start', 'run laps %d' % laps)
    for lap in range(laps):
        use(8)
        use(8)
        row('event', 'lap', 'lap %d: 2.10 s, 2 Athletics uses' % (lap + 1))
        if lap < laps - 1:
            if broken == 'walk back':
                use(8)                                                       # running back trains: never allowed
            row('event', 'return', "recalled to the lane's start: a teleport, no skill use")
    row('event', 'move end', 'run, %d of %d laps, %d skill uses, 6.3 s (done)' % (laps, laps, 2 * laps))
    def landing(height, health=100.0, lost=None):
        loss, knock = fall_rule(height, skills[20][0])
        logged = loss if lost is None else lost
        row('fall', '%.3f' % height, '%.3f' % skills[20][0], '0.000', '300.000', '300.000', '%.5f' % logged, int(knock),
            '%.3f' % health, '%.3f' % max(0.0, health - logged))
        return loss, knock
    row('event', 'move start', 'jumps %d' % jumps)
    for _ in range(jumps):
        use(20, 1 if broken == 'jump as fall' else 0)
        landing(78.0)                                                        # a jump's landing: judged, no health lost
    row('event', 'move end', 'jump, %d of %d jumps, %d skill uses, 3.0 s (done)' % (
        jumps + (broken == 'jump count'), jumps, jumps))
    row('event', 'cast start', '%d tries, magicka back by resting' % casts)
    dropped = extra = False
    for i in range(casts):
        chance = 30.5 + (i % 40)
        roll = rng.randrange(100)
        if broken == 'cast bias':
            roll = max(0, roll - 15)
        ok = ref.cast_succeeds(chance, roll)
        logged = (not ok) if broken == 'cast result' and i == 7 else ok
        row('cast', 0, 10, 'Fire Bite', 5, '%.5f' % chance, roll, 'success' if logged else 'fail', '45.0')
        if ok and broken == 'cast no use' and not dropped:
            dropped = True
            continue
        if ok:
            use(10)
        elif broken == 'failed cast uses' and not extra:
            extra = True
            use(10)
        if i % 10 == 9:
            row('event', 'restore', 'aw_rest_hours 8')
    row('event', 'cast end', 'cast, %d of %d tries (done)' % (casts, casts))

    def blow(attacker, victim, skill, chance, block_chance, lands, at):
        roll = rng.randrange(100)
        if broken == 'hit bias':
            roll = max(0, roll - 15)
        blocked_roll = rng.randrange(100)
        outcome = 'miss' if roll >= chance else 'blocked' if blocked_roll < block_chance else lands
        logged = 'health' if broken == 'blow result' and at == 5 and outcome == 'miss' else outcome
        row('blow', attacker, victim, 1, skill, '1.000', chance, roll, block_chance, blocked_roll, logged,
            '0.000' if outcome in ('miss', 'blocked') else '4.500', 0, 0, 0, 1, '80.0', '200.0')
        return outcome
    # the strike role: the player's fists on a partner with a shield (its block rolled at every blow past the chance)
    row('event', 'ring start', 'strike %d, partner imperial guard at health 80 of 80, fatigue 200' % blows)
    if fight_seeds:
        row('event', 'fight seed', '15808476; encounter 1; drawn')
    missed = unblocked = False
    for i in range(blows):
        outcome = blow('you', 'imperial guard', 26, 60, 30, 'fatigue', i)
        if outcome == 'blocked' and broken == 'blocked blow no use' and not unblocked:
            unblocked = True                                                 # AmiWind before: no use on a block
            continue
        if outcome != 'miss':
            use(26)                                                          # past the hit chance: its weapon's skill
        elif broken == 'miss uses' and not missed:
            missed = True
            use(26)
    row('event', 'ring end', 'strike, %d of %d blows (done)' % (blows, blows))
    # the block role: the partner's blade on the player with a shield and light armour
    row('event', 'ring start', 'block %d, partner imperial guard at health 80 of 80, fatigue 200' % blows)
    if fight_seeds:
        row('event', 'fight seed', '6300542; encounter 2; drawn')
    dropped = extra = False
    for i in range(blows):
        lands = 'fatigue' if broken == 'fatigue blow armour' else 'health'
        outcome = blow('imperial guard', 'you', 5, 55, 40, lands, i)
        if outcome == 'blocked':
            if broken == 'block no use' and not dropped:
                dropped = True
            else:
                use(0)                                                       # Block_Success
        elif outcome == 'health':
            use(21)                                                          # the light armour struck
        elif outcome == 'fatigue' and broken == 'fatigue blow armour' and not extra:
            extra = True
            use(21)                                                          # a fatigue blow trains no armour
    row('event', 'ring end', 'block, %d of %d blows (done)' % (blows, blows))
    # the fall shaft: low, middle and high in turn (worked out from the Acrobatics then, as the engine's fall_plan), a
    # rest when a drop would leave under a third of the health; then one asked drop past a knockdown, one under any loss
    health, broke = [100.0], set()

    def drop(height, word, n, want):
        row('event', 'drop', 'drop %d of %d: %d original units over the floor (%s): put at the top, a teleport, no climb'
            % (n, want, round(height), word))
        if broken == 'fall lost drop' and 'lost' not in broke:
            broke.add('lost')
            return 0
        fell = height + (40.0 if broken == 'fall climb' and n == 2 else 0.0)
        lost = None
        if broken == 'fall loss' and n == 2:
            lost = fall_rule(fell, skills[20][0])[0] * 1.5
        loss, knock = landing(fell, health[0], lost)
        health[0] = max(0.0, health[0] - (loss if lost is None else lost))
        uses = 0
        if loss > 0 and not knock:
            if broken == 'fall no use' and 'no use' not in broke:
                broke.add('no use')
            else:
                use(20, 1)
                uses += 1
        elif knock and broken == 'fall knockdown uses':
            use(20, 1)
            uses += 1
        if broken == 'fall other use' and n == 1:
            use(8)
        return uses

    def edges(acrobatics):
        h0 = 400 + 1.5 * acrobatics
        return h0, h0 + acrobatics * 1.25 / (0.07 * (0.25 + 0.01 * (100 - acrobatics)))
    row('event', 'fall start', 'falls %d, low, middle and high in turn; at Acrobatics %d health is lost from %d, a '
        'knockdown from %d' % ((falls, skills[20][0]) + tuple(round(e) for e in edges(skills[20][0]))))
    done = uses = rests = 0
    for n in range(falls):
        h0, hk = edges(skills[20][0])
        margin = max(4.0, (hk - h0) / 20)
        kind = n % 3
        height = (h0 + margin, (h0 + hk) / 2, hk - margin)[kind]
        if (health[0] - fall_rule(height, skills[20][0])[0]) * 3 < 100:
            row('event', 'restore', 'aw_rest_hours 8')
            rests += 1
            health[0] = 100.0
        got = drop(height, ('low', 'middle', 'high')[kind], n + 1, falls)
        uses += got
        done += 1
    if broken == 'fall stray use':
        use(20, 1)                                                           # a fall use without its landing
    row('event', 'fall end', 'fall, %d of %d falls, %d hurt, 0 knocked down, %d skill uses, %d rests (done)' % (
        done - (broken == 'fall lost drop') + (broken == 'fall count'), falls, done, uses, rests))
    health[0] = 100.0
    row('event', 'fall start', 'falls 2 from 1300 original units; at Acrobatics %d health is lost from %d, a knockdown '
        'from %d' % ((skills[20][0],) + tuple(round(e) for e in edges(skills[20][0]))))
    knocked = drop(1300.0, 'asked', 1, 2)
    health[0] = 100.0
    knocked += drop(300.0, 'asked', 2, 2)
    row('event', 'fall end', 'fall, 2 of 2 falls, 1 hurt, 1 knocked down, %d skill uses, 0 rests (done)' % knocked)
    # the shooting line (GYM-MARKSMAN-STATION-74): the bow at a partner held in place, each shot loosed, then rolled (a
    # hit, the first of no effect, trains Marksman use 0; a miss none) or stopped on the wall (none); one lost in flight
    row('event', 'ring start', 'shoot %d, partner mudcrab at health 25 of 25, fatigue 50' % shots)
    if fight_seeds:
        row('event', 'fight seed', '11058447; encounter 3; drawn')
    rolled = hits = misses = stopped = lost = uses = 0
    dropped = extra = resisted = blocked = False
    # GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: the partner's blow that was under way when the line began lands on the
    # player and trains Light Armor: one of the line's other uses, named apart from its Marksman uses ('shot other as
    # marksman' counts it among them; 'shot other stray' is a Light Armor use with no blow before it)
    if broken != 'shot other stray':
        row('blow', 'mudcrab', 'you', 2, -1, '0.120', 32, 29, 0, -1, 'health', '1.000', 0, 0, 0, 0, '15.0', '400.0')
    use(21)
    others = 1
    # GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: 'shot as fists' is the sheet without the bow, as the engine had it (weapon 0)
    bow = 0 if broken == 'shot as fists' else 10
    for i in range(shots):
        row('shot', 'loosed', bow, 23, '1.000', '-', -1, -1, '-', '0.000', 0, 0, '-1.0', '-1.0')
        if i == 7:                                                           # on the wall: no roll, no use
            row('shot', 'stopped', -1, -1, '1.000', 'world', -1, -1, '-', '0.000', 0, 0, '-1.0', '-1.0')
            row('event', 'ring stall', 'a shot stopped short of the partner')
            stopped += 1
            if broken == 'shot stop uses':
                use(23)
                uses += 1
            continue
        if i == 11:                                                          # cleared in flight: no end
            if broken != 'shot unended':
                row('event', 'ring stall', 'a shot loosed and never ended (cleared in flight)')
                lost += 1
            continue
        chance = 55
        roll = rng.randrange(100)
        if broken == 'shot bias':
            roll = max(0, roll - 15)
        outcome = 'miss' if roll >= chance else 'health'
        no_effect = 0
        if outcome != 'miss' and not resisted:
            resisted, no_effect = True, 1                                    # a hit of no effect: it trains too
        logged = outcome
        if broken == 'shot result' and i == 5:
            logged = 'health' if outcome == 'miss' else 'miss'
        if broken == 'shot blocked' and outcome != 'miss' and i > 20 and not blocked:
            logged, blocked = 'blocked', True                                # a shot is never blocked
        row('shot', 'rolled', bow, 23, '1.000', 'mudcrab', chance, roll, logged,
            '0.000' if outcome == 'miss' or no_effect else '6.500', 0, no_effect, '20.0', '50.0')
        rolled += 1
        if outcome != 'miss':
            hits += 1
            if broken == 'shot hit no use' and no_effect and not dropped:
                dropped = True                                               # the use of a hit of no effect dropped
                continue
            use(23)
            uses += 1
        else:
            misses += 1
            if broken == 'shot miss uses' and not extra:
                extra = True
                use(23)
                uses += 1
    if broken == 'shot stray use':
        use(23)                                                              # a Marksman use without its shot
    if broken == 'shot other as marksman':
        uses, others = uses + 1, 0                                           # the blow's use counted as a shot's
    row('event', 'ring end', 'shoot, %d of %d shots, %d hits, %d missed, %d stopped short, %d lost, %d Marksman uses, '
        '%d other skill uses, 0 partner resets (done)' % (rolled + (broken == 'shot count'), shots, hits, misses, stopped,
                                                          lost, uses, others))
    spar(row, state, use, blow, broken)
    state('leave')
    lines.append('# end,0000cccc,%d' % (len(lines) + 1))
    return '\n'.join(lines) + '\n'


def spar(row, state, use, blow, broken=None, rounds=3, seconds=120):
    """The spar's rows as aw_gym.c writes them (GYM-MENU-SPAR-PICKER-75): a free fight with a mudcrab, SECONDS or ROUNDS
    asked; the player's fists (Hand-to-hand) and the mudcrab's claws by the ring's rules, each blow 4.5 health; a round
    ends when a side is under a third of its health (in the second the player only takes blows, so he is the one to
    fall), the next round's mudcrab a new one and the player's health given back. BROKEN: 'spar round blows' (a round
    counts a blow more than its window), 'spar wrong side' (the round names the side still standing), 'spar rounds short'
    (ended on the rounds before them), 'spar time short' (ended on the time before it), 'spar miss uses' (a missed blow
    trains Hand-to-hand), 'spar block stray' (a Block use with no blow after the first round); 'spar runs' is no fault: a
    second of running (Athletics) between two blows, as the player trains it in play."""
    def whole(value):
        return int(math.floor(value + 0.5))
    row('event', 'spar start', 'mudcrab; hostile; %d s or %d rounds; you 100 of 100; it 25 of 25' % (seconds, rounds))
    state('spar start')
    row('event', 'spar fight', 'round 1: its own attack on sight')
    fought = rounds - 1 if broken == 'spar rounds short' else rounds
    mine = theirs = 0
    elapsed, you, it, missed = 0.0, 100.0, 25.0, False
    for n in range(fought):
        you, it, by_you, by_it, began = 100.0, 25.0, 0, 0, elapsed
        while you * 3 >= 100 and it * 3 >= 25:
            if n != 1:
                outcome = blow('you', 'mudcrab', 26, 70, 0, 'health', -1)
                if outcome != 'miss':
                    use(26)                                                  # past the hit chance: Hand-to-hand
                    it -= 4.5
                elif broken == 'spar miss uses' and not missed:
                    missed = True
                    use(26)
                by_you += 1
            if broken == 'spar runs' and not missed:
                missed = True
                use(8)                                                       # Athletics: a second of running
            outcome = blow('mudcrab', 'you', -1, 60, 30, 'health', -1)
            if outcome == 'blocked':
                use(0)
            elif outcome == 'health':
                use(21)                                                      # the light armour struck
                you -= 4.5
            by_it += 1
            elapsed += 1.5
        why = {(True, False): 'you fell', (False, True): 'it fell', (True, True): 'both fell'}[(you * 3 < 100, it * 3 < 25)]
        if broken == 'spar wrong side' and n == 0:
            why = 'you fell' if why == 'it fell' else 'it fell'
        row('event', 'round', '%d; %.1f s; blows %d by you, %d by it; you %d of 100; it %d of 25; %s' % (
            n + 1, elapsed - began, by_you + (broken == 'spar round blows' and n == 0), by_it, whole(you), whole(it), why))
        state('round')
        if broken == 'spar block stray' and n == 0:
            use(0)
        mine, theirs = mine + by_you, theirs + by_it
        if n < fought - 1:
            row('event', 'spar restore', 'round %d: you 100 of 100 (dbg restorestats); a new mudcrab at 25' % (n + 2))
            row('event', 'spar fight', 'round %d: its own attack on sight' % (n + 2))
    row('event', 'spar end', '%d rounds; %.1f s; blows %d by you, %d by it; you %d of 100; it %d of 25; %s' % (
        fought, elapsed, mine, theirs, whole(you), whole(it), 'the time' if broken == 'spar time short' else 'the rounds'))
    state('spar end')
    row('event', 'despawn', "the partner taken away at the spar's end")
    return fought, mine, theirs, elapsed


class Stations(unittest.TestCase):
    """The verdict per station (STATS-GYM-73): a log made by the rules passes every station it holds; each deliberately
    broken one fails its own station and the log."""
    def judge(self, text):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'gym-002.csv'
            path.write_text(text, encoding='utf-8', newline='\n')
            return ref.judge(path, VALUES_ALL)

    def test_stations_made_by_the_rules_pass(self):
        report = self.judge(station_log())
        stations = report['stations']
        self.assertEqual({k: v['verdict'] for k, v in stations.items()},
                         {'security': 'unverified', 'run': 'pass', 'jump': 'pass', 'cast': 'pass', 'ring': 'pass',
                          'fall': 'pass', 'shoot': 'pass', 'spar': 'pass'}, stations)
        sparred = stations['spar']
        # GYM-MENU-SPAR-PICKER-75: one spar of three rounds; its blows each way the log's, its blow-made uses matched
        self.assertEqual((sparred['stations'], sparred['rounds']), (1, 3), sparred)
        self.assertEqual(sparred['by_you'] + sparred['by_it'], sparred['blows'])
        self.assertGreater(sparred['skilluses'], 20)
        shoot = stations['shoot']
        # 300 loosed: 298 rolled on the partner, one stopped on the wall, one lost in flight; a use for every hit only
        self.assertEqual((shoot['stations'], shoot['loosed'], shoot['rolled'], shoot['stopped']), (1, 300, 298, 1), shoot)
        self.assertEqual(shoot['skilluses'], shoot['hits'])                  # a hit trains, one of no effect too
        self.assertGreater(shoot['misses'], 50)
        self.assertEqual(shoot['hits'] + shoot['misses'], 298)
        self.assertLess(abs(shoot['hit_z']), ref.Z_LIMIT)
        fall = stations['fall']
        # 6 drops of the turn (low, middle, high twice) and 2 asked (a knockdown, one under any loss), 4 jump landings
        self.assertEqual((fall['stations'], fall['drops'], fall['landed'], fall['falls']), (2, 8, 8, 12), fall)
        self.assertEqual((fall['hurt'], fall['knockdowns'], fall['skilluses']), (7, 1, 6), fall)
        self.assertEqual((stations['run']['laps'], stations['run']['returns'], stations['run']['skilluses']), (3, 2, 6))
        self.assertEqual(stations['jump']['skilluses'], 4)
        self.assertGreater(stations['cast']['successes'], 100)
        self.assertLess(abs(stations['cast']['z']), ref.Z_LIMIT)
        ring = stations['ring']
        self.assertEqual((ring['stations'], ring['blows']), (2, 600))
        self.assertGreater(ring['blocks'], 50)
        self.assertLess(abs(ring['hit_z']), ref.Z_LIMIT)
        self.assertLess(abs(ring['block_z']), ref.Z_LIMIT)
        self.assertEqual(report['mechanical']['faults'], 0, report['mechanical'])
        self.assertNotEqual(report['verdict'], 'fail')

    def test_an_unseeded_runs_fight_seed_rows_judge_the_same(self):
        # GYM-SEED-RANDOM-75: an unseeded run (dbg gym seed random) logs a "fight seed" event row as each fight begins;
        # the reference judges its stations as it judges a seeded run's, and still fails a broken one beside them
        plain, seeded = self.judge(station_log()), self.judge(station_log(fight_seeds=True))
        self.assertEqual({k: v['verdict'] for k, v in seeded['stations'].items()},
                         {k: v['verdict'] for k, v in plain['stations'].items()})
        self.assertEqual(seeded['stations']['ring']['blows'], plain['stations']['ring']['blows'])
        self.assertEqual(seeded['mechanical']['faults'], 0, seeded['mechanical'])
        broken = self.judge(station_log(broken='miss uses', fight_seeds=True))
        self.assertEqual(broken['stations']['ring']['verdict'], 'fail')

    def test_the_blow_rules(self):
        row = {'roll': 59, 'chance': 60, 'blocked_roll': 29, 'block_chance': 30}
        self.assertEqual(ref.blow_outcome(row), 'blocked')
        self.assertEqual(ref.blow_outcome({**row, 'roll': 60}), 'miss')                # at the chance: a miss
        self.assertEqual(ref.blow_outcome({**row, 'blocked_roll': 30}), 'landed')      # at the block chance: lands
        self.assertEqual(ref.blow_outcome({**row, 'blocked_roll': -1}), 'landed')      # no shield faced it
        self.assertIsNone(ref.blow_outcome({**row, 'roll': -2}))                        # the dice off
        blocked = {'attacker': 'you', 'victim': 'guard', 'skill': 26, 'outcome': 'blocked', 'damage': 0}
        self.assertEqual(ref.blow_uses(blocked), [('weapon', 26)])                     # a blocked blow trains too
        resisted = {**blocked, 'skill': 5, 'outcome': 'health', 'no_effect': 1}
        self.assertEqual(ref.blow_uses(resisted), [('weapon', 5)])                    # and one of no effect
        self.assertEqual(ref.blow_uses({**blocked, 'outcome': 'miss'}), [])
        on_you = {'attacker': 'guard', 'victim': 'you', 'skill': 5, 'outcome': 'health', 'damage': 4.5}
        self.assertEqual(ref.blow_uses(on_you), [('armour', None)])
        self.assertEqual(ref.blow_uses({**on_you, 'outcome': 'fatigue'}), [])         # a fist's fatigue blow: none
        self.assertEqual(ref.blow_uses({**on_you, 'outcome': 'blocked', 'damage': 0}), [('block', 0)])

    def test_the_shot_rules(self):
        # GYM-MARKSMAN-STATION-74: OpenMW 0.53 combat.cpp projectileHit 224-276: a roll 0..99 at or over the hit chance
        # misses and returns before the use; past it the Marksman use (Weapon_SuccessfulHit) comes with or without damage;
        # a shot that struck no actor makes none
        row = {'roll': 54, 'chance': 55}
        self.assertEqual(ref.shot_outcome(row), 'hit')
        self.assertEqual(ref.shot_outcome({**row, 'roll': 55}), 'miss')                  # at the chance: a miss
        self.assertIsNone(ref.shot_outcome({**row, 'roll': -2}))                          # the dice off
        self.assertEqual(ref.MARKSMAN, 23)
        self.assertEqual(ref.COLUMNS['shot'][3:], ('event', 'weapon', 'skill', 'strength', 'target', 'chance', 'roll',
                                                   'outcome', 'damage', 'critical', 'no_effect', 'health', 'fatigue'))
        # the melee ring's windows leave the shooting line out, and the shooting line's take only it
        rows = [{'kind': 'event', 'what': 'ring start', 'detail': 'strike 1, partner x', 'line': 1},
                {'kind': 'skilluse', 'line': 2},
                {'kind': 'event', 'what': 'ring end', 'detail': 'strike, 1 of 1 blows', 'line': 3},
                {'kind': 'event', 'what': 'ring start', 'detail': 'shoot 1, partner x', 'line': 4},
                {'kind': 'skilluse', 'line': 5},
                {'kind': 'event', 'what': 'ring end', 'detail': 'shoot, 1 of 1 shots', 'line': 6}]
        self.assertEqual([[r['line'] for r in inside] for inside, _ in ref.windows(rows, 'ring')], [[2]])
        self.assertEqual([[r['line'] for r in inside] for inside, _ in ref.windows(rows, 'shoot')], [[5]])

    def test_the_strike_role_passes_with_blocked_blows_that_train(self):
        # MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74: the strike role against a partner with a shield, made by the rules: the
        # player's blocked blows each followed by the weapon's use, and the ring passes; without that use it fails
        text = station_log()
        rows = [line.split(',') for line in text.splitlines() if line.startswith('blow,')]
        blocked = [r for r in rows if r[4] == 'you' and r[13] == 'blocked']   # attacker, outcome (ref.COLUMNS)
        self.assertGreater(len(blocked), 20)
        self.assertEqual(self.judge(text)['stations']['ring']['verdict'], 'pass')
        self.assertEqual(self.judge(station_log(broken='blocked blow no use'))['stations']['ring']['verdict'], 'fail')

    def test_each_broken_station_fails(self):
        for broken, station in (('walk back', 'run'), ('jump as fall', 'jump'), ('jump count', 'jump'),
                                ('cast result', 'cast'), ('cast no use', 'cast'), ('failed cast uses', 'cast'),
                                ('cast bias', 'cast'), ('blocked blow no use', 'ring'), ('miss uses', 'ring'),
                                ('blow result', 'ring'), ('hit bias', 'ring'), ('block no use', 'ring'),
                                ('fatigue blow armour', 'ring'), ('fall knockdown uses', 'fall'), ('fall no use', 'fall'),
                                ('fall loss', 'fall'), ('fall climb', 'fall'), ('fall other use', 'fall'),
                                ('fall stray use', 'fall'), ('fall lost drop', 'fall'), ('fall count', 'fall'),
                                ('shot miss uses', 'shoot'), ('shot hit no use', 'shoot'), ('shot stop uses', 'shoot'),
                                ('shot result', 'shoot'), ('shot blocked', 'shoot'), ('shot bias', 'shoot'),
                                ('shot stray use', 'shoot'), ('shot unended', 'shoot'), ('shot count', 'shoot'),
                                ('shot as fists', 'shoot'), ('shot other as marksman', 'shoot'),
                                ('shot other stray', 'shoot'), ('spar round blows', 'spar'), ('spar wrong side', 'spar'),
                                ('spar rounds short', 'spar'), ('spar time short', 'spar'), ('spar miss uses', 'spar'),
                                ('spar block stray', 'spar')):
            report = self.judge(station_log(broken=broken))
            self.assertEqual(report['stations'][station]['verdict'], 'fail', (broken, report['stations'][station]))
            self.assertEqual(report['verdict'], 'fail', broken)
            others = [k for k, v in report['stations'].items() if v['verdict'] == 'fail' and k != station]
            self.assertEqual(others, [], broken)                               # the fault is told apart

    def test_the_cast_roll_is_against_the_whole_chance(self):
        self.assertFalse(ref.cast_succeeds(40.9, 40))                          # 40.9 cut to 40: a roll of 40 fails
        self.assertTrue(ref.cast_succeeds(40.9, 39))
        self.assertTrue(ref.cast_succeeds(100.0, 99))
        self.assertFalse(ref.cast_succeeds(0.5, 0))
        self.assertEqual(ref.station_verdict([], 0), 'unverified')               # no rows: never a pass

    def test_no_station_rows_is_unverified(self):
        stations = self.judge(make_log(tries=50))['stations']
        self.assertEqual(stations['security']['verdict'], 'pass')
        for name in ('run', 'jump', 'cast', 'ring', 'fall', 'shoot', 'spar'):
            self.assertEqual(stations[name]['verdict'], 'unverified', name)

    def spar_log(self, broken=None, rounds=3, seconds=120, end=None):
        """A log of one spar alone (GYM-MENU-SPAR-PICKER-75), the uses made by the rules; END rewrites its end row's
        reason (and time, when given as (reason, seconds))."""
        rng, lines, seq = random.Random(5), ['# AWGYM1,stats gym log', '# engine,v0.0.75-test', '# image,test',
                                              '# tag,spar', '# seed,5,dbg gym seed',
                                              '# class,test_class,2,' + ' '.join(map(str, CLASS_SKILLS))], [0]
        klass = ref.header_class({'class': ['test_class,2,' + ' '.join(map(str, CLASS_SKILLS))]})
        skills = {0: [30, 0.0], 8: [30, 0.0], 21: [30, 0.0], 26: [30, 0.0]}

        def row(kind, *fields):
            seq[0] += 1
            lines.append(','.join([kind, str(seq[0]), '%.4f' % (seq[0] / 1000.0), 'gym'] + [str(f) for f in fields]))

        def state(tag):
            row('state', tag, 1, 0, '0000cccc', '40 40 40 40 40 40 40 40', ' '.join(['5'] * 27), '0.000000', '100.0',
                '50.0', '300.0')

        def use(skill, kind=0):
            base, before = skills[skill]
            after = before + VALUES_ALL['skills'][str(skill)]['use'][kind] / ref.requirement(VALUES_ALL, klass, skill, base)
            raised = after >= 1
            skills[skill] = [base + 1, 0.0] if raised else [base, after]
            row('skilluse', skill, kind, '1.000', base, '%.6f' % before, skills[skill][0], '%.6f' % skills[skill][1],
                int(raised), 1)

        def blow(attacker, victim, skill, chance, block_chance, lands, at):
            roll, blocked_roll = rng.randrange(100), rng.randrange(100)
            outcome = 'miss' if roll >= chance else 'blocked' if blocked_roll < block_chance else lands
            row('blow', attacker, victim, 1, skill, '1.000', chance, roll, block_chance, blocked_roll, outcome,
                '0.000' if outcome in ('miss', 'blocked') else '4.500', 0, 0, 0, 1, '80.0', '200.0')
            return outcome
        state('enter')
        made = spar(row, state, use, blow, broken, rounds, seconds)
        if end is not None:
            last = next(i for i in range(len(lines) - 1, -1, -1) if lines[i].startswith('event,') and
                        ',spar end,' in lines[i])
            reason, at = end if isinstance(end, tuple) else (end, None)
            head, _, _ = lines[last].rpartition('; ')
            if at is not None:
                head = re.sub(r'; [\d.]+ s;', '; %.1f s;' % at, head, count=1)
            lines[last] = head + '; ' + reason
        state('leave')
        lines.append('# end,0000cccc,%d' % (len(lines) + 1))
        return '\n'.join(lines) + '\n', made

    def test_the_spar_rules(self):
        # GYM-MENU-SPAR-PICKER-75: the reference reads the spar's length as aw_gym_rules.c AW_GymSparLength writes it,
        # its line is the engine's (a third: AW_GYM_SPAR_LINE), and a side within a point of the line may be either
        header = (SRC / 'aw_gym_rules.h').read_text(encoding='latin-1')
        self.assertEqual(int(re.search(r'#define AW_GYM_SPAR_LINE (\d+)', header)[1]), ref.SPAR_LINE)
        for text, want in (('60 s', ('60', None, None)), ('1 round', (None, '1', None)), ('3 rounds', (None, '3', None)),
                           ('120 s or 3 rounds to the death', ('120', '3', ' to the death'))):
            got = ref.SPAR_LENGTH.match(text)
            self.assertEqual((got['seconds'], got['rounds'], got['death']), want, text)
        self.assertEqual(ref.spar_down(32, 100, False), (True, False))          # under 32.5 x 3 = 97.5: surely under
        self.assertEqual(ref.spar_down(33, 100, False), (False, False))         # 32.5 to 33.5: either side
        self.assertEqual(ref.spar_down(34, 100, False), (False, True))          # 33.5 x 3 = 100.5: surely over
        self.assertEqual(ref.spar_down(8, 25, False), (False, False))           # 7.5 to 8.5 of 24.5 to 25.5: either
        self.assertEqual(ref.spar_down(7, 25, False), (True, False))            # 7.5 x 3 = 22.5: surely under
        self.assertEqual(ref.spar_down(1, 100, True), (False, True))            # to the death: only a death
        self.assertEqual(ref.spar_down(0, 100, True), (True, False))
        # a spar by rounds passes; asked for 3 and ended after 2, or more rounds fought than asked, fails
        text, (fought, mine, theirs, elapsed) = self.spar_log()
        report = self.judge(text)['stations']['spar']
        self.assertEqual((report['verdict'], report['rounds'], report['by_you'], report['by_it']),
                         ('pass', 3, mine, theirs), report)
        self.assertLess(elapsed, 120)                                        # so 'spar time short' ends before its time
        two = self.judge(self.spar_log(rounds=2)[0])['stations']['spar']
        self.assertEqual((two['verdict'], two['rounds']), ('pass', 2), two)
        more = self.judge(text.replace('120 s or 3 rounds', '120 s or 2 rounds'))['stations']['spar']
        self.assertEqual(more['verdict'], 'fail')                            # three fought, two asked
        self.assertIn('3 rounds fought of 2 asked', ' '.join(more['faults']))
        # a spar by time: three rounds fought in 120 s asked with no rounds; its end on the time passes once the time
        # has gone and fails before it
        text = self.spar_log(seconds=50, end=('the time', 50.0))[0].replace('50 s or 3 rounds', '50 s')
        self.assertEqual(self.judge(text)['stations']['spar']['verdict'], 'pass', self.judge(text)['stations']['spar'])
        text = self.spar_log(seconds=50, end=('the time', 49.9))[0].replace('50 s or 3 rounds', '50 s')
        self.assertEqual(self.judge(text)['stations']['spar']['verdict'], 'fail')
        # stopped by hand (dbg gym stop) ends it on no length: the window still has to add up
        self.assertEqual(self.judge(self.spar_log(end='stopped')[0])['stations']['spar']['verdict'], 'pass')
        # a free fight: the player's other skills train as in play (a second of running between blows); a use only a
        # blow makes never without one (a Block use after the round, 'spar block stray')
        self.assertEqual(self.judge(self.spar_log(broken='spar runs')[0])['stations']['spar']['verdict'], 'pass')
        self.assertEqual(self.judge(self.spar_log(broken='spar block stray')[0])['stations']['spar']['verdict'], 'fail')

    def test_the_fall_rule(self):
        # GYM-FALL-STATION-74: OpenMW 0.53 character.cpp getFallDamage 282-311 and the landing 2243-2277, with the
        # masters' settings; at Acrobatics 35 and full fatigue (term 1.25): nothing under 452.5, a knockdown past 43.75
        gmst = VALUES_ALL['gmst']
        row = {'height': 460.0, 'acrobatics': 35.0, 'jump': 0.0, 'fatigue': 200.0, 'fatigue_max': 200.0}
        damage, loss, knock, use, _ = ref.fall_outcome(gmst, row)
        self.assertAlmostEqual(damage, 0.07 * 7.5 * 0.9, places=6)
        self.assertAlmostEqual(loss, damage * (1 - 0.25 * 1.25), places=6)
        self.assertEqual((knock, use), (False, True))
        self.assertEqual(ref.fall_outcome(gmst, {**row, 'height': 452.0})[:4], (0.0, 0.0, False, False))  # under: none
        self.assertEqual(ref.fall_outcome(gmst, {**row, 'height': 1300.0})[2:4], (True, False))   # knocked down: no use
        self.assertEqual(ref.fall_outcome(gmst, {**row, 'jump': 10.0, 'height': 462.0})[:4], (0.0, 0.0, False, False))
        tired = ref.fall_outcome(gmst, {**row, 'height': 1000.0, 'fatigue': 0.0})              # term 0.75: a lower line
        self.assertEqual(tired[2], True)
        self.assertFalse(ref.fall_outcome(gmst, {**row, 'height': 1000.0})[2])
        # the engine's own numbers (tests/aga_jump_test.c section 9: 800 and 1300 at Acrobatics 35)
        self.assertAlmostEqual(ref.fall_outcome(gmst, {**row, 'height': 800.0})[1], 15.0511, places=3)
        self.assertAlmostEqual(ref.fall_outcome(gmst, {**row, 'height': 1300.0})[1], 36.7073, places=3)

    def test_the_fall_station_needs_the_fall_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'gym-003.csv'
            path.write_text(station_log(), encoding='utf-8', newline='\n')
            report = ref.judge(path, VALUES)                                   # no fall settings
        self.assertEqual(report['stations']['fall']['verdict'], 'unverified')
        self.assertIn('fFallDistanceMult', report['stations']['fall']['note'])


class Reference(unittest.TestCase):
    def judge(self, text):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'gym-001.csv'
            path.write_text(text, encoding='utf-8', newline='\n')
            return ref.judge(path, VALUES)

    def test_a_log_made_by_the_rules_passes(self):
        report = self.judge(make_log())
        self.assertEqual(report['verdict'], 'pass', report)
        self.assertEqual(report['mechanical']['faults'], 0)
        self.assertGreater(report['mechanical']['successes'], 20)
        self.assertEqual(report['mechanical']['successes'], report['mechanical']['skilluses'])
        self.assertEqual([c['check'] for c in report['persistence']['checks']], ['leave = back', 'back = reload'])
        self.assertEqual(report['gym_world']['verdict'], 'unverified')        # no try at a real lock in this log

    def test_a_result_against_its_roll_fails(self):
        text = make_log()
        bad = re.sub(r'^(try,.*,)(\d+),fail$', lambda m: m.group(1) + m.group(2) + ',success', text, count=1, flags=re.M)
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_missing_skill_use_fails(self):
        text = make_log()
        bad = re.sub(r'^skilluse,.*\n', '', text, count=1, flags=re.M)
        report = self.judge(bad)
        self.assertEqual(report['mechanical']['verdict'], 'fail')
        self.assertTrue(any('without its skill use' in f for f in report['mechanical']['first_faults']))

    def test_a_wrong_progress_gain_fails(self):
        text = make_log()

        def tenth(m):
            return '%s%.6f%s' % (m.group(1), float(m.group(2)) * 1.1 + 0.001, m.group(3))
        bad = re.sub(r'^(skilluse,(?:[^,]*,){9})([0-9.]+)(,0,1)$', tenth, text, count=1, flags=re.M)
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_wrong_chance_fails(self):
        text = make_log(level=10)
        bad = text.replace(',10,,0,40.000', ',30,,0,40.000', 1)                # the lock level logged is not the one used
        self.assertNotEqual(bad, text)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    def test_a_tool_that_spends_no_use_fails(self):
        bad = make_log().replace(',aw_gym_pick_apprentice_01,1.0000,24,', ',aw_gym_pick_apprentice_01,1.0000,25,', 1)
        self.assertEqual(self.judge(bad)['mechanical']['verdict'], 'fail')

    # GYM-PICK-COPY-SWITCH-UNCHECKED-74: each copy keeps its uses (OpenMW 0.53 security.cpp 74-76 and 125-127: one use a
    # try, the copy removed with its last; containerstore.cpp 397-400: a partly used copy never stacks again), so a copy
    # put away may come back after others. The v0.0.74-dev2 reference allowed only the same copy or a full one.
    def test_the_dev2_workouts_copies_are_the_engines_rule(self):
        tries = workout_tries(DEV2_TURNS, {'pick': 12, 'probe': 44})
        self.assertEqual([before for tool, before, copy in tries if tool == 'pick'], DEV2_PICK_USES)
        # the probes never ran out of full ones: each turn starts a new one (5), as in the log
        probes = [(before, copy) for tool, before, copy in tries if tool == 'probe']
        self.assertEqual(len(probes), sum(n for tool, n in DEV2_TURNS if tool == 'probe'))
        for (before, copy), (prior, prior_copy) in zip(probes[1:], probes):
            self.assertTrue(before == 5 or (copy == prior_copy and before == prior - 1), (before, prior))

    def test_copies_put_away_and_taken_back_pass_by_uses_and_by_name(self):
        tries = workout_tries(DEV2_TURNS, {'pick': 12, 'probe': 44})
        for named, method in ((False, 'by uses'), (True, 'by name')):
            report = self.judge(copy_log(tries, named=named))['mechanical']
            self.assertEqual(report['verdict'], 'pass', report)
            self.assertTrue(report['copies'].startswith(method), report['copies'])
            self.assertEqual(report['tries'], len(tries))

    def judge_tries(self, tries, named, events=None):
        return self.judge(copy_log(tries, named=named, events=events))['mechanical']

    def changed(self, tries, at, before=None, copy=None):
        tool, b, c = tries[at]
        return tries[:at] + [(tool, b if before is None else before, c if copy is None else copy)] + tries[at + 1:]

    def test_a_try_that_spends_no_use_or_two_fails_by_uses_and_by_name(self):
        tries = workout_tries(DEV2_TURNS, {'pick': 12, 'probe': 44})
        picks = [i for i, t in enumerate(tries) if t[0] == 'pick']
        second = picks[1]                                   # 24: the first copy's second try in the same hand
        back = next(i for i in picks if tries[i][1] == 23 and tries[i - 1][0] == 'probe')   # line 1446 of the dev2 log
        for named in (False, True):
            for at, before, why in ((second, 25, 'no use'), (second, 23, 'two uses'),
                                    (back + 1, 23, 'no use after a copy came back'),
                                    (back + 1, 21, 'two uses after a copy came back')):
                report = self.judge_tries(self.changed(tries, at, before), named)
                self.assertEqual(report['verdict'], 'fail', (named, why))
                self.assertTrue(any('one use a try' in f for f in report['first_faults']), (named, why, report))

    def test_a_copy_that_comes_back_with_other_uses_fails(self):
        tries = workout_tries(DEV2_TURNS, {'pick': 12, 'probe': 44})
        back = next(i for i, t in enumerate(tries) if t[0] == 'pick' and t[1] == 23 and tries[i - 1][0] == 'probe')
        # by uses: 20 is neither a new copy nor one put away (they were put away at 23, 16, 22, 23, 24, 23, 21, ...)
        rest = [(t, b - 3, c) if c == tries[back][2] and i >= back else (t, b, c) for i, (t, b, c) in enumerate(tries)]
        for named in (False, True):
            report = self.judge_tries(rest, named)
            self.assertEqual(report['verdict'], 'fail', named)
        # by name: a copy that lost a use while it was put away (22, though the copy named was put away at 23) fails,
        # even where another copy was put away at 22 (by uses the account cannot tell them apart)
        lost = [(t, b - 1, c) if c == tries[back][2] and i >= back else (t, b, c) for i, (t, b, c) in enumerate(tries)]
        report = self.judge_tries(lost, True)
        self.assertEqual(report['verdict'], 'fail')
        self.assertTrue(any('had 23 uses left' in f for f in report['first_faults']), report)

    def test_a_copy_used_up_or_a_part_used_new_copy_fails_by_name(self):
        tries = workout_tries(DEV2_TURNS, {'pick': 12, 'probe': 44})
        last = next(i for i, t in enumerate(tries) if t[0] == 'pick' and t[1] == 1)        # a copy's last use
        gone = tries[last][2]
        again = self.changed(tries, last + 1, before=tries[last + 1][1], copy=gone)
        report = self.judge_tries(again, True)
        self.assertEqual(report['verdict'], 'fail')
        self.assertTrue(any('was used up at line' in f for f in report['first_faults']), report)
        fresh = next(i for i, t in enumerate(tries) if t[0] == 'pick' and t[1] == 25 and i > 10)   # a later new copy
        report = self.judge_tries(self.changed(tries, fresh, before=20), True)
        self.assertEqual(report['verdict'], 'fail')
        self.assertTrue(any('first in the hand, has 20 of its 25 uses' in f for f in report['first_faults']), report)

    def test_a_loaded_game_starts_the_account_again(self):
        tries = [('pick', 25, 1), ('pick', 24, 1), ('probe', 5, 2), ('pick', 23, 1), ('pick', 25, 1)]
        for named in (False, True):
            self.assertEqual(self.judge_tries(tries, named)['verdict'], 'fail', named)
            # a load between gives the copy the uses of the saved game
            self.assertEqual(self.judge_tries(tries, named, events={4: 'load'})['verdict'], 'pass', named)

    def test_a_leave_takes_every_gym_copy_out(self):
        # by uses: after a leave, a gym copy put away earlier is gone, and a copy with its uses is not taken back
        tries = [('pick', 25, 1), ('pick', 24, 1), ('probe', 5, 2), ('pick', 23, 1)]
        self.assertEqual(self.judge_tries(tries, False)['verdict'], 'pass')
        self.assertEqual(self.judge_tries(tries, False, events={3: 'leave'})['verdict'], 'fail')
        self.assertEqual(self.judge_tries(self.changed(tries, 3, 25), False, events={3: 'leave'})['verdict'], 'pass')

    def test_the_try_columns_are_the_logs_own(self):
        tries = [('pick', 25, 1), ('pick', 24, 1)]
        text = copy_log(tries, named=True)
        self.assertEqual(self.judge(text)['mechanical']['copies'], 'by name')
        # a row without the column its header names is a cut log, never a pass
        cut = re.sub(r'^(try,.*),1$', r'\1', text, count=1, flags=re.M)
        self.assertNotEqual(cut, text)
        self.assertEqual(self.judge(cut)['verdict'], 'unverified')
        # an unknown layout is refused; a log with no try columns line has the layout before the copy column
        odd = text.replace(',result,copy\n', ',result,copy,more\n')
        self.assertIn('not a known layout', self.judge(odd)['error'])
        plain = copy_log(tries, named=False).replace('# columns,try,' + ','.join(ref.COLUMNS['try']) + '\n', '')
        self.assertEqual(self.judge(plain)['mechanical']['copies'], 'by uses (a log without the copy column)')

    def test_a_biased_roll_stream_fails_the_statistics_only(self):
        report = self.judge(make_log(tries=1500, bias=12))
        self.assertEqual(report['mechanical']['verdict'], 'pass')
        self.assertEqual(report['statistical']['verdict'], 'fail')
        self.assertEqual(report['verdict'], 'fail')

    def test_a_changed_state_on_the_way_back_fails(self):
        text = make_log()
        lines = text.split('\n')
        at = next(i for i, line in enumerate(lines) if line.startswith('state,') and ',back,' in line)
        lines[at] = lines[at].replace('0000bbbb', '0000cccc')
        report = self.judge('\n'.join(lines))
        self.assertEqual(report['persistence']['verdict'], 'fail')
        self.assertEqual(report['verdict'], 'fail')

    def test_the_arrival_keeps_the_entry_health(self):
        # entered at 93 of 100: an arrival at 93 passes, an arrival at the maximum (the sheet's value) fails
        report = self.judge(make_log(arrive_health=93.0))
        self.assertEqual(report['persistence']['verdict'], 'pass', report['persistence'])
        self.assertIn('enter = arrive', [c['check'] for c in report['persistence']['checks']])
        report = self.judge(make_log(arrive_health=100.0))
        self.assertEqual(report['persistence']['verdict'], 'fail')
        self.assertEqual(report['verdict'], 'fail')
        check = next(c for c in report['persistence']['checks'] if c['check'] == 'enter = arrive')
        self.assertEqual(check['differ'], ['health'])

    def test_a_cut_log_fails_and_no_log_is_unverified(self):
        text = make_log()
        cut = text[:text.index('# end,')]
        self.assertEqual(self.judge(cut)['integrity']['verdict'], 'fail')
        self.assertEqual(ref.judge(Path('/nonexistent/gym-404.csv'), VALUES)['verdict'], 'unverified')
        self.assertEqual(self.judge('not a log\n')['verdict'], 'unverified')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'gym-001.csv'
            path.write_text(text, encoding='utf-8')
            self.assertEqual(ref.judge(path, {'gmst': {}, 'skills': {}})['verdict'], 'unverified')

    def test_tired_tries_use_the_fatigue_term(self):
        self.assertEqual(self.judge(make_log(fatigue=(75.0, 300.0)))['verdict'], 'pass')
        self.assertAlmostEqual(ref.fatigue_term(VALUES['gmst'], 0.4, 0.5), 1.25)   # a maximum under 1 counts as full

    # GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74: the class of a try near a chance of 0 (impossible, or a roll) is the
    # original's single precision chance's, for a fresh copy and a used one, in a pick workout and a both workout.
    @staticmethod
    def edge_tries(rows, both):
        """ROWS (EDGE key, roll, result, logged chance or None) as pick tries of a workout: a copy's two tries each (its
        first, fresh, 25 uses; its second, used, 24), after a probe's turn on the trap each in a both workout."""
        turns = [t for _ in rows for t in ((('probe', 1),) if both else ()) + (('pick', 2),)]
        picks = iter([row for row in rows for _ in (0, 1)])
        return [(tool, before, copy) + (next(picks) if tool == 'pick' else (None, 99, 'fail', None))
                for tool, before, copy in workout_tries(turns, {'pick': len(rows), 'probe': len(rows)})]

    def edge_report(self, rows, both, nine=True):
        tries = self.edge_tries(rows, both)
        report = self.judge(edge_log(tries, nine))['mechanical']
        self.assertEqual(report['tries'], len(tries))
        self.assertEqual([before for tool, before, copy, *_ in tries if tool == 'pick'], [25, 24] * len(rows))
        return report

    def test_the_rule_is_single_precision_near_0(self):
        def rule(key, term=1.25):
            agility, luck, security, quality, level, _ = EDGE[key]
            return ref.chance_of(VALUES['gmst'], {'tool_kind': 'pick', 'agility': agility, 'luck': luck,
                                                  'security': security, 'quality': float(quality), 'level': level}, term)
        for key, (*_, chance) in EDGE.items():
            self.assertEqual(rule(key), chance, key)
        self.assertEqual((0.2 * 20 + 0.1 * 84 + 6) * 1.0 * 1.25 - 23, 0.0)     # 'above' in double precision: 0
        # probeTrap 103: x *= quality x fatigue term, in that order (a journeyman's probe, fatigue 30 of 100)
        probe = {'tool_kind': 'probe', 'agility': 20, 'luck': 20, 'security': 34, 'quality': 0.75, 'cost': 0}
        self.assertEqual(ref.chance_of(VALUES['gmst'], probe, ref.fatigue_term(VALUES['gmst'], 30, 100)),
                         26.9999980926513671875)

    def test_tries_near_0_by_the_rules_pass_fresh_and_used_copies(self):
        rows = [('below', 0, 'impossible', None), ('at', 0, 'impossible', None), ('at', 89, 'impossible', None),
                ('above', 0, 'success', None), ('above', 50, 'fail', None), ('above, master', 1, 'fail', None)]
        for both in (False, True):
            report = self.edge_report(rows, both)
            self.assertEqual((report['verdict'], report['faults']), ('pass', 0), (both, report['first_faults']))
            self.assertEqual(report['undecided'], 0)

    def test_the_jit_fpus_classes_near_0_fail(self):
        # the chances an arithmetic unrounded between its steps logs: each is a step off 0 on the wrong side, a roll
        # where the original's is too complex and too complex where it is a roll; the reference before this change read
        # the logged chance and passed them all
        rows = [('at', 89, 'fail', 1.86264515e-07), ('at', 0, 'success', 1.86264515e-07),
                ('below', 50, 'fail', 3.57627869e-07), ('above, master', 50, 'impossible', -9.70438123e-07)]
        for both in (False, True):
            report = self.edge_report(rows, both)
            self.assertEqual(report['verdict'], 'fail')
            tries = self.edge_tries(rows, both)
            text = edge_log(tries)
            wrong = [i + 1 for i, line in enumerate(text.split('\n')) if line.startswith('try,') and ',pick,' in line]
            self.assertEqual(report['fault_lines'], wrong, (both, report['first_faults']))
            self.assertTrue(all('(the rule\'s, near 0)' in f for f in report['first_faults']), report['first_faults'])

    def test_a_log_of_five_decimals_near_0(self):
        # the v0.0.74-dev6 gym's both workout: Agility 30, Luck 40, Security 6 at lock 20, exactly 0; its first pick try
        # impossible, the next logged fail at 0.00000: the fails are faults, a fresh copy's and a used one's alike
        rows = [('at', 89, 'impossible', None), ('at', 89, 'fail', None), ('at', 3, 'fail', None)]
        for both in (False, True):
            tries = self.edge_tries(rows, both)
            text = edge_log(tries, nine=False)
            report = self.judge(text)['mechanical']
            lines = [i + 1 for i, line in enumerate(text.split('\n')) if line.startswith('try,') and ',pick,' in line]
            self.assertEqual(report['fault_lines'], lines[2:], (both, report['first_faults']))
        # a roll the original makes at a step above 0 shows as 0.00000: a fault before this change; the six decimals of
        # the fatigue term leave it either side of 0 (1.2499995 gives too complex), so it is undecided, never a fault;
        # one below 0 stays too complex at both ends
        rows = [('above', 50, 'fail', None), ('above', 0, 'success', None), ('below', 50, 'impossible', None)]
        for both in (False, True):
            report = self.edge_report(rows, both, nine=False)
            self.assertEqual((report['verdict'], report['faults']), ('pass', 0), (both, report['first_faults']))
            self.assertEqual(report['undecided'], 4)

    def test_the_plan_sizes_a_run(self):
        self.assertEqual(ref.plan(None, 0.05), math.ceil(3.29 ** 2 * 0.25 / 0.0025))
        self.assertEqual(ref.plan(0.2, 0.05), math.ceil(3.29 ** 2 * 0.16 / 0.0025))
        self.assertEqual(ref.success_probability(23.75), 0.24)
        self.assertEqual(ref.success_probability(0), 0.0)
        self.assertEqual(ref.success_probability(150), 1.0)


# The masters' values the formula check uses, as Morrowind.esm holds them (Tribunal and Bloodmoon change none of them):
# the game settings and the SKIL records' governing attribute, specialization and four use values of Athletics (8),
# Security (18) and Acrobatics (20). The single-precision numbers are written as the doubles they are.
MASTER_VALUES = {
    'gmst': {'fMajorSkillBonus': 0.75, 'fMinorSkillBonus': 1.0, 'fMiscSkillBonus': 1.25,
             'fSpecialSkillBonus': 0.800000011920929, 'iLevelupTotal': 10, 'iLevelupMajorMult': 1,
             'iLevelupMinorMult': 1, 'iLevelupMajorMultAttribute': 1, 'iLevelupMinorMultAttribute': 1,
             'iLevelupMiscMultAttriubte': 1, 'iLevelupSpecialization': 1},
    'skills': {'8': {'attribute': 4, 'specialization': 0, 'use': [0.019999999552965164, 0.029999999329447746, 1.0, 1.0]},
               '18': {'attribute': 1, 'specialization': 2, 'use': [3.0, 2.0, 1.0, 1.0]},
               '20': {'attribute': 0, 'specialization': 2, 'use': [0.15000000596046448, 3.0, 1.0, 1.0]}}}


def master_files():
    """The game's masters when this machine has them (AMIWIND_DATA_FILES, or the game data folder of the project
    containers), else []."""
    for folder in (os.environ.get('AMIWIND_DATA_FILES'), '/owned'):
        if folder and Path(folder, 'Morrowind.esm').is_file():
            return [Path(folder, n) for n in ('Morrowind.esm', 'Tribunal.esm', 'Bloodmoon.esm') if Path(folder, n).is_file()]
    return []


class FormulaCheck(unittest.TestCase):
    """The check that decides (STATS-GYM-73): the actions a skill point and a level take for Acrobatics, Athletics and
    Security, worked out by tools/gym_reference.py formula_table from the original's rules (OpenMW 0.53
    playerskillhandlers.lua 20-38, 40-68, 70-117 and 154-171, skillhandlers.lua 59-71, loadskil.hpp 65-77) and the
    masters' values, against the engine's own AW_LevelupSkillUsed, AW_LevelupSkillRaise and AW_LevelupDue
    (tests/aga_gym_formula_test.c): every case for a major, minor and miscellaneous skill, in a class of the skill's
    own specialization and of another, at skill values 5 to 99. Each of four deliberately wrong rules must fail."""

    def test_the_values_are_the_masters(self):
        # never a skip: the committed values are whole; with the masters on this machine they are what the masters say
        for name in ref.FORMULA_SETTINGS:
            self.assertIn(name, MASTER_VALUES['gmst'])
        for skill in ref.FORMULA_SKILLS:
            row = MASTER_VALUES['skills'][str(skill)]
            self.assertEqual(len(row['use']), 4)
            self.assertIn(row['specialization'], (0, 1, 2))
        files = master_files()
        if files:
            read = ref.read_masters(files)
            self.assertEqual({n: read['gmst'][n] for n in ref.FORMULA_SETTINGS}, MASTER_VALUES['gmst'])
            self.assertEqual({str(s): read['skills'][str(s)] for s in ref.FORMULA_SKILLS}, MASTER_VALUES['skills'])

    def test_the_reference_by_hand(self):
        rows = {(r['skill'], r['use'], r['place'], r['matched'], r['base']): r for r in ref.formula_table(MASTER_VALUES)}
        self.assertEqual(len(rows), 3 * 2 * 3 * 2 * len(ref.FORMULA_BASES))
        # Security, a pick, major in a Stealth class, at 15: (15 + 1) x 0.75 x 0.8 / 2 = 4.8 picks: the 5th raises it;
        # the next level from 15 (10 points of a major skill at 1 each, iLevelupTotal 10) takes 66 or 67 picks
        r = rows[18, 1, 'major', True, 15]
        self.assertAlmostEqual(float(r['exact']), 4.8, places=6)
        self.assertEqual(r['bounds'], (5, 5))
        self.assertEqual((r['level_progress'], r['attribute_count'], r['specialization_count']), (1, 1, 1))
        self.assertEqual(r['level'], (10, 66, 67))
        # Acrobatics, a jump, miscellaneous in a class of another specialization, at 5: 6 x 1.25 / 0.15 = 50 jumps
        # (0.15 as the master stores it is a hair above 0.15, so the 50th jump lands a hair below 1 in exact numbers:
        # a single-precision count may be 50 or 51); no level progress from a miscellaneous skill
        r = rows[20, 0, 'misc', False, 5]
        self.assertEqual(math.ceil(r['exact']), 50)
        self.assertEqual(r['bounds'], (50, 51))
        self.assertEqual((r['level_progress'], r['level']), (0, None))
        # Athletics, a second of running, major in a Combat class, at 30: 31 x 0.75 x 0.8 / 0.02 = 930 seconds
        r = rows[8, 0, 'major', True, 30]
        self.assertEqual(r['bounds'], (930, 931))
        # Acrobatics, a fall, minor in another class, at 50: 51 x 1 / 3 = 17 falls (that cost health and do not knock
        # down); a level from 50 takes 188 to 192 such falls
        r = rows[20, 1, 'minor', False, 50]
        self.assertEqual((r['exact'], r['bounds'], r['level']), (17, (17, 18), (10, 188, 192)))
        # Athletics, a second of swimming, miscellaneous, at 99: 100 x 1.25 / 0.03 = 4166.7 seconds; the single
        # precision sum is then good to about a second either way
        r = rows[8, 1, 'misc', False, 99]
        self.assertEqual(r['bounds'], (4166, 4168))

    def test_each_wrong_rule_changes_the_table(self):
        rows = ref.formula_table(MASTER_VALUES)
        counts = {m: ref.disjoint(rows, ref.formula_table(MASTER_VALUES, mutant=m)) for m in ref.MUTANTS}
        self.assertEqual(counts, {'major and minor swapped': 144, 'no specialization bonus': 105,
                                  'use types swapped': 214, 'misc skills count for the level': 72})
        self.assertEqual(ref.disjoint(rows, ref.formula_table(MASTER_VALUES)), 0)
        with self.assertRaises(ValueError):
            ref.formula_values(MASTER_VALUES, 'no such rule')

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_the_engine_counts_as_the_formula(self):
        import test_aga_native_source as native
        rows = ref.formula_table(MASTER_VALUES)
        with tempfile.TemporaryDirectory() as temp:
            good = Path(temp, 'formula.txt')
            good.write_text(ref.formula_lines(MASTER_VALUES, rows), encoding='utf-8', newline='\n')
            runs = [(str(good),)]
            for at, mutant in enumerate(ref.MUTANTS):
                wrong = ref.formula_table(MASTER_VALUES, mutant=mutant)
                path = Path(temp, 'wrong-%d.txt' % at)
                path.write_text(ref.formula_lines(MASTER_VALUES, wrong), encoding='utf-8', newline='\n')
                runs.append((str(path), 'mismatch', str(ref.disjoint(rows, wrong))))
            native.NativeSourceTests().compile_run('aga_gym_formula_test.c', [SRC / 'aw_levelup_rules.c'],
                                                   cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                                                   argument_sets=runs)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class SparAndLengthRules(unittest.TestCase):
    """The spar's and the menu's length box rules (GYM-MENU-SPAR-PICKER-75, engine/aga/src/aw_gym_rules.c) run on the
    host (tests/aga_gym_rules_test.c): the spar's words read and written back, its length said, a round's end at the line
    (a third, just under and at it) and at a death, its end by the rounds before the time; the count box's kinds per
    station, its rows, labels and the console words each row runs."""
    def test_the_rules(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_gym_rules_test.c', [SRC / 'aw_gym_rules.c'],
                                               cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])


class Kits(unittest.TestCase):
    """The gym kits' rules (DBG-GYM-KITS-73, engine/aga/src/aw_gym_kits.c) run on the host: on the kits file and made-up
    catalogue rows (tests/aga_gym_kits_test.c), and on the masters' armour, where the set each class kit gives must be the
    one tools/gym_reference.py works out again by the same rule, and three deliberately wrong rules must be told apart."""
    def run_native(self, *argument_sets):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_gym_kits_test.c', [SRC / 'aw_gym_kits.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                                               argument_sets=list(argument_sets))

    def test_the_rules_on_made_up_rows(self):
        # with the shipped kits file (its kits found, searched and taken as the rules read them) and without it
        self.run_native((str(gym_kits.PUBLIC),), ())

    def test_the_masters_sets(self):
        masters = master_files()
        if not masters:
            self.skipTest("requires the tester's own Morrowind data")   # AMIWIND_DATA_FILES or /owned
        rows, settings = ref.read_armour(masters)
        sets = ref.kit_sets(rows, settings)
        # what the rule gives with the game's records: Netch Leather, Bear and Iron, a piece in each of the nine slots
        self.assertEqual([sets[c]['word'] for c in (0, 1, 2)], ['netch', 'bear', 'iron'])
        self.assertEqual([sets[c]['total'] for c in (0, 1, 2)], [137, 660, 266])
        for c in (0, 1, 2):
            self.assertNotIn(None, sets[c]['pieces'])
            self.assertLess(sets[c]['sets'], ref.SETS_MAX)       # the engine's table holds every set of the masters
        self.assertEqual(sets[2]['pieces'][6], 'iron_bracer_left')  # the cheaper of a bracer and a gauntlet
        with tempfile.TemporaryDirectory() as temp:
            table, expect = ref.kit_lines(rows, settings)
            Path(temp, 'rows.txt').write_text(table, encoding='cp1252', errors='replace', newline='\n')
            Path(temp, 'expect.txt').write_text(expect, encoding='utf-8', newline='\n')
            runs = [(str(Path(temp, 'rows.txt')), str(Path(temp, 'expect.txt')))]
            for at, mutant in enumerate(ref.KIT_MUTANTS):
                wrong = ref.kit_lines(rows, settings, mutant)[1]
                self.assertNotEqual(wrong, expect, mutant)          # each wrong rule gives another set somewhere
                path = Path(temp, 'wrong-%d.txt' % at)
                path.write_text(wrong, encoding='utf-8', newline='\n')
                runs.append((str(Path(temp, 'rows.txt')), str(path), 'differ'))
            self.run_native(*runs)
        with self.assertRaises(ValueError):
            ref.kit_sets(rows, settings, 'no such rule')

    def test_the_class_rule_reads_the_settings(self):
        settings = {'iHelmWeight': 5, 'iCuirassWeight': 30, 'iPauldronWeight': 10, 'iGreavesWeight': 15,
                    'iBootsWeight': 20, 'iGauntletWeight': 5, 'iShieldWeight': 15, 'fLightMaxMod': 0.6000000238418579,
                    'fMedMaxMod': 0.8999999761581421}
        # a helmet: light up to 3 (5 x 0.6), medium up to 4.5, heavy above; the 0.0005 of the rule at the edge
        self.assertEqual([ref.armour_class(0, w, settings) for w in (3.0, 3.0004, 3.001, 4.5, 4.501, 15)], [0, 0, 1, 1, 2, 2])
        self.assertEqual(ref.armour_class(9, 1.5, settings), 0)  # a bracer by the gauntlets' setting
        self.assertIsNone(ref.armour_class(11, 1, settings))
        self.assertEqual([ref.set_word(n) for n in ('Left Glass Bracer', 'Netch Leather Boots', 'R  Iron', 'Left')],
                         ['glass', 'netch', 'iron', None])


def kits_cases():
    """Made-up kits files and what both readers must make of them: (bytes, kits or -1, the line refused, what)."""
    kit = b'abc|g|18|tools|-|h|w'
    long_kit = b'abc|g|18|tools|-|' + b'h' * (gym_kits.LINE_LIMIT - 19) + b'|w'
    many = b'AWGK1\n' + b''.join(b'k%d|g|1|tools|-|h|w\n' % k for k in range(gym_kits.KITS_MAX + 1))
    most = many[:many.index(b'k%d|' % gym_kits.KITS_MAX)]
    size = bytearray(b'#' * (gym_kits.FILE_LIMIT + 1))
    size[:26] = b'AWGK1\nabc|g|1|tools|-|h|w\n'
    for at in range(26, len(size), 200):
        size[at] = 10
    return [
        (b'AWGK1\r\n# a comment | with bars\n\n' + kit + b'\r\nxyz9|armour|21|set|heavy|a set|\nhands|weapons|26|strip|'
         b'hand|nothing|fists', 3, 0, 'comments, an empty line, \\r\\n, no last line end'),
        (b'AWGK1\nabc|g|0|weapons|-|h|w\n', 1, 0, 'a weapons kit'),
        (b'AWGK1\nabc|g|07|strip|armour|h|w\n', 1, 0, 'a skill with a leading 0'),
        (b'AWGK2\n' + kit, -1, 1, 'another format'),
        (b' AWGK1\n' + kit, -1, 1, 'the format word with a space'),
        (kit + b'\n', -1, 1, 'no format line'),
        (b'\n' + kit, -1, 1, 'an empty first line'),
        (b'AWGK1\n', -1, 0, 'no kit'),
        (b'AWGK1\n# only a comment\n\n', -1, 0, 'a comment only'),
        (b'', -1, 0, 'an empty file'),
        (b'AWGK1\nabc|g|18|tools|-|h\n', -1, 2, 'six fields'),
        (b'AWGK1\n' + kit + b'|x\n', -1, 2, 'eight fields'),
        (b'AWGK1\nAbc|g|18|tools|-|h|w\n', -1, 2, 'a capital in a name'),
        (b'AWGK1\nab_c|g|18|tools|-|h|w\n', -1, 2, 'another character in a name'),
        (b'AWGK1\n|g|18|tools|-|h|w\n', -1, 2, 'no name'),
        (b'AWGK1\n' + b'a' * 16 + b'|g|18|tools|-|h|w\n', -1, 2, 'a name of 16'),
        (b'AWGK1\n' + b'a' * 15 + b'|g|18|tools|-|h|w\n', 1, 0, 'a name of 15'),
        (b'AWGK1\nabc||18|tools|-|h|w\n', -1, 2, 'no training type'),
        (b'AWGK1\nabc|' + b'g' * 32 + b'|18|tools|-|h|w\n', -1, 2, 'a training type of 32'),
        (b'AWGK1\nabc|' + b'g' * 31 + b'|18|tools|-|h|w\n', 1, 0, 'a training type of 31'),
        (b'AWGK1\nabc|g|27|tools|-|h|w\n', -1, 2, 'skill 27'),
        (b'AWGK1\nabc|g|26|tools|-|h|w\n', 1, 0, 'skill 26'),
        (b'AWGK1\nabc|g||tools|-|h|w\n', -1, 2, 'no skill'),
        (b'AWGK1\nabc|g|1a|tools|-|h|w\n', -1, 2, 'a skill that is no number'),
        (b'AWGK1\nabc|g|-1|tools|-|h|w\n', -1, 2, 'a skill below 0'),
        (b'AWGK1\nabc|g|100|tools|-|h|w\n', -1, 2, 'a skill of three digits'),
        (b'AWGK1\nabc|g|18|tool|-|h|w\n', -1, 2, 'another source'),
        (b'AWGK1\nabc|g|18|Tools|-|h|w\n', -1, 2, 'a source in capitals'),
        (b'AWGK1\nabc|g|21|set|-|h|w\n', -1, 2, 'a set without its class'),
        (b'AWGK1\nabc|g|21|set|hand|h|w\n', -1, 2, 'a set with a strip word'),
        (b'AWGK1\nabc|g|17|strip|light|h|w\n', -1, 2, 'a strip with a class'),
        (b'AWGK1\nabc|g|18|tools|light|h|w\n', -1, 2, 'a tools kit with a class'),
        (b'AWGK1\nabc|g|5|weapons||h|w\n', -1, 2, 'a weapons kit without its -'),
        (b'AWGK1\nabc|g|18|tools|-||w\n', -1, 2, 'nothing it holds'),
        (b'AWGK1\n' + kit + b'\n\nabc|g|1|tools|-|h|w\n', -1, 4, 'the same name twice'),
        (b'AWGK1\n' + kit + b'\n# a\ttab\n', -1, 3, 'a tab in a comment'),
        (b'AWGK1\nabc|g|18|tools|-|h\r|w\n', -1, 2, 'a \\r inside a line'),
        (b'AWGK1\n' + kit + b'\r\r\n', -1, 2, 'two \\r before a line end'),
        (b'AWGK1\n' + kit + b'\x7f\n', -1, 2, 'a byte past 126'),
        (b'AWGK1\n' + kit + 'é'.encode('utf-8') + b'\n', -1, 2, 'a byte past 127'),
        (b'AWGK1\n' + long_kit + b'\r\n', 1, 0, 'a line of the most characters'),
        (b'AWGK1\n' + long_kit + b'h\r\n', -1, 2, 'a line one character longer'),
        (most, gym_kits.KITS_MAX, 0, 'the most kits'),
        (many, -1, gym_kits.KITS_MAX + 2, 'a kit past the most'),
        (bytes(size[:-1]), 1, 0, 'a file of the most bytes'),
        (bytes(size), -1, 0, 'a file one byte over'),
    ]


def python_verdict(raw):
    try:
        return len(gym_kits.parse(raw)), 0
    except gym_kits.KitsError as error:
        return -1, error.line


class KitsFile(unittest.TestCase):
    """The kits file (config/gym-kits.txt, id1/gym-kits.txt on the disk) instead of a table kept in memory: the engine
    reads it when dbg gym kits, give or ditch runs and frees it when the command ends (aw_gym.c kits_read), its reader
    (aw_gym_kits.c AW_GymKitsParse) and tools/gym_kits.py read the shipped file the same way and refuse the same made-up
    files at the same line, and the builder stages it checked."""
    def test_the_shipped_file(self):
        kits = gym_kits.parse(gym_kits.PUBLIC.read_bytes())
        self.assertEqual(len(kits), 15)
        self.assertEqual(len({kit['name'] for kit in kits}), 15)
        self.assertEqual([kit['name'] for kit in kits], [
            'lightarmor', 'mediumarmor', 'heavyarmor', 'unarmored', 'block', 'shortblade', 'longblade', 'blunt', 'axe',
            'spear', 'marksman', 'handtohand', 'security', 'armorer', 'alchemy'])
        import contextlib
        import io
        shown = io.StringIO()
        with contextlib.redirect_stdout(shown):
            self.assertEqual(gym_kits.main([]), 0)
        self.assertIn('15 kits', shown.getvalue())
        self.assertLessEqual(len(gym_kits.PUBLIC.read_bytes()), gym_kits.FILE_LIMIT)

    def test_the_python_reader_refuses_with_the_line(self):
        for raw, rows, line, what in kits_cases():
            with self.subTest(what):
                self.assertEqual(python_verdict(raw), (rows, line if rows < 0 else 0))
        with self.assertRaisesRegex(gym_kits.KitsError, 'line 2: the source'):
            gym_kits.parse(b'AWGK1\nabc|g|18|tool|-|h|w\n')

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_both_readers_read_the_same(self):
        import test_aga_native_source as native
        with tempfile.TemporaryDirectory() as temp:
            runs = []
            for at, (raw, rows, line, what) in enumerate(kits_cases()):
                path = Path(temp, 'case-%02d.txt' % at)
                path.write_bytes(raw)
                runs.append(('parse', str(path), str(rows), str(line)))
            expect = Path(temp, 'expect.txt')
            expect.write_text(''.join(gym_kits.row_line(kit) + '\n'
                                      for kit in gym_kits.parse(gym_kits.PUBLIC.read_bytes())),
                              encoding='ascii', newline='\n')
            runs.append(('same', str(gym_kits.PUBLIC), str(expect)))
            # a reference that differs in one field must be told apart
            wrong = Path(temp, 'wrong.txt')
            wrong.write_text(expect.read_text(encoding='ascii').replace('|18|0|', '|19|0|', 1), encoding='ascii',
                             newline='\n')
            self.assertNotEqual(wrong.read_text(encoding='ascii'), expect.read_text(encoding='ascii'))
            runs.append(('same', str(gym_kits.PUBLIC), str(wrong), 'differ'))
            native.NativeSourceTests().compile_run('aga_gym_kits_test.c', [SRC / 'aw_gym_kits.c'],
                                                   cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'],
                                                   argument_sets=runs)

    def test_the_builder_stages_it_checked(self):
        import build_aga
        import release
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'config').mkdir()
            for name in ('debug-commands.txt', 'shroompicker.txt', 'camera-marks.txt', 'teleport-names.txt',
                         'mwconsole-help.txt', 'mwconsole-functions.txt', 'gym-kits.txt', 'amiwind-credits.txt',
                         'hors-super.aws', 'arena-duel.awb'):
                shutil.copyfile(ROOT / 'config' / name, root / 'config' / name)
            staged, refused = root / 'id1', root / 'id1-refused'
            staged.mkdir()
            refused.mkdir()
            with patch.object(build_aga, 'ROOT', root):
                receipt = build_aga.stage_debug_catalogues(staged)
                self.assertEqual((staged / 'gym-kits.txt').read_bytes(), gym_kits.PUBLIC.read_bytes())
                self.assertEqual(receipt['gym-kits.txt']['bytes'], len(gym_kits.PUBLIC.read_bytes()))
                (root / 'config/gym-kits.txt').write_bytes(b'AWGK1\nabc|g|18|tool|-|h|w\n')
                with self.assertRaisesRegex(ValueError, 'Invalid gym kits: line 2'):
                    build_aga.stage_debug_catalogues(refused)
                self.assertEqual(list(refused.iterdir()), [])          # nothing staged from a refused set
        self.assertIn('config/gym-kits.txt', release.DEBUG_CATALOGUES)


class Engine(unittest.TestCase):
    def test_built_and_registered(self):
        self.assertIn('aw_gym.c aw_gym_kits.c aw_gym_rules.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        self.assertIn('AW_CycleItemsInit();AW_GymInit();', code('aw_debug.c'))
        gym = code('aw_gym.c')
        self.assertIn('Cmd_AddCommand("aw_gym",command);', gym)
        self.assertIn('AW_ResetRegister("gym",gym_reset,gym_digest);', gym)
        # the settings a New Game puts back (pace) are reset and in the digest
        reset = gym[gym.index('static void gym_reset('):]
        self.assertIn('pace=1;', reset[:reset.index('\n}\n')])
        digest = gym[gym.index('gym_digest('):]
        self.assertIn('=pace;', digest[:digest.index('\n}\n')])
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|gym|aw_gym|', catalogue)
        self.assertIn('`dbg gym`', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_off_costs_one_pointer_test_a_hook(self):
        self.assertIn('if(!aw_security_try)return;', code('aw_security.c'))
        self.assertIn('if(aw_levelup_use_seen)aw_levelup_use_seen(', code('aw_levelup.c'))
        self.assertIn('if(aw_gym_spawn)aw_gym_spawn(p);', code('aw_scene.c'))
        self.assertEqual(code('aw_animkit.c').count('if(aw_gym_frame)aw_gym_frame();'), 2)
        self.assertIn('aw_gym_key && aw_gym_key(key)', code('keys.c'))
        self.assertIn('if(!t)return aw_trap_extra?aw_trap_extra(reference):NULL;', code('aw_hinged_door.c'))
        self.assertIn('if(aw_inventory_gym_item && !strncmp(id,"aw_gym_",7))', code('aw_inventory.c'))
        gym = code('aw_gym.c')
        init = gym[gym.index('void AW_GymInit(void){'):]
        self.assertNotIn('chain()', init)                                    # the game's hooks chained at a visit only
        self.assertNotRegex(init, r'aw_\w+=(gym_spawn|frame|gym_key|on_try|on_use|box_trap|gym_item|own_rows);')
        arm = gym[gym.index('static void arm(void){'):gym.index('void AW_GymInit(void){')]
        self.assertIn('script_off=aw_spawn_seen && !aw_spawn_seen(id,key,e,full);', code('aw_mwhost.c'))
        for hook, when in (('aw_gym_spawn', 'session'), ('aw_gym_key', 'session'), ('aw_trap_extra', 'session'),
                           ('aw_inventory_gym_item', 'session'), ('aw_focus_own_rows', 'session'),
                           ('aw_spawn_seen', 'session'), ('aw_cast_seen', 'listen'), ('aw_combat_blow_seen', 'listen'),
                           ('aw_combat_ring', r'rg\.on'), ('aw_move_fall_seen', 'listen'),
                           ('aw_combat_shot_seen', 'listen'),
                           ('aw_gym_frame', 'listen'), ('aw_security_try', 'listen'), ('aw_levelup_use_seen', 'listen')):
            self.assertRegex(arm, r'%s=%s\?\w+:NULL;' % (hook, when))
        self.assertIn('int listen=wo.on || mv.on || cs.on || rg.on || fl.on || log_file;', arm)
        self.assertEqual(code('aw_move.c').count('if(aw_move_fall_seen)aw_move_fall_seen('), 1)   # a judged landing
        combat = code('aw_combat.c')
        self.assertIn('if(aw_combat_ring && (ring=aw_combat_ring(s->e))!=0){ring_think(s,p,ring,dt);return;}', combat)
        self.assertEqual(combat.count('if(aw_combat_blow_seen)aw_combat_blow_seen('), 2)   # the npc's and the player's
        # the player's shot: loosed, rolled, stopped (shot_stray); one pointer test each
        self.assertEqual(combat.count('if(aw_combat_shot_seen)aw_combat_shot_seen('), 3)
        for where in ('log_on', 'log_off', 'workout_start', 'world_start', 'workout_end', 'session_end', 'enter',
                      'gym_reset', 'move_start', 'move_end', 'cast_start', 'cast_end', 'ring_start', 'ring_end',
                      'fall_start', 'fall_end', 'spar_start', 'spar_end'):
            body = gym[re.search(r'static void %s\([^;{]*\)\{' % where, gym).start():]      # the definition
            body = body[:body.index('\n}\n')]
            self.assertIn('arm();', body, where)

    def test_the_strike_ring_owns_the_attack_button_under_the_inspect_hud(self):
        # GYM-RING-STRIKE-PINNED-BY-INSPECT-HUD-74: with the inspect HUD on, each press of the strike ring was a pin and
        # no blow came. In v0.0.74-dev2 the ring set itself as the button's owner (this test then read only that), but
        # its own queued dbg ready ran the stance request of aw_fight.c, whose arm() wrote "no owner" over the ring's
        # name. The route itself, in the game's order, is driven by tests/aga_inspect_test.c ring_strike_under_the_hud
        # (tests/test_aga_native_source.py); here: the ring takes and lets go of its own name through the inspect HUD's
        # list, each change of the ring goes through arm(), and no module writes the button's owner itself.
        gym = code('aw_gym.c')
        self.assertIn('#include "aw_inspect.h"', gym)
        arm = gym[gym.index('static void arm(void){'):gym.index('void AW_GymInit(void){')]
        self.assertIn('AW_InspectAttackOwn(ring_owner,rg.on && rg.role==RG_STRIKE);', arm)
        for where in ('ring_start', 'ring_end', 'gym_reset'):            # each change of the ring goes through arm()
            body = gym[gym.index('static void %s(' % where):]
            self.assertIn('arm();', body[:body.index('\n}\n')], where)
        # the ring's own dbg ready is queued (the command buffer runs it after ring_start, so after arm() took the button)
        start = gym[gym.index('static void ring_start('):]
        start = start[:start.index('\n}\n')]
        self.assertIn('if(role==RG_STRIKE)Cbuf_AddText(me.weapon?"aw_ready weapon\\n":"aw_ready fists\\n");', start)
        self.assertIn('arm();', start)
        # no engine source but aw_inspect.c writes who holds the button: the shared pointer the fight wrote over the ring's is gone
        writers = []
        for path in sorted(SRC.glob('*.[ch]')):
            text = code(path.name)
            if path.name != 'aw_inspect.c' and re.search(r'\battack_owners?\b\s*(\[[^]]*\])?\s*=(?!=)', text):
                writers.append(path.name)
            if 'aw_inspect_attack_owner' in text:
                writers.append(path.name + ' (the old shared pointer)')
        self.assertEqual(writers, [])
        fight = code('aw_fight.c')
        self.assertIn('AW_InspectAttackSwap(&button_owner,fight.on?command_names[fight.a.command]:heal.busy?heal_owner:NULL);',
                      fight)
        reset = fight[fight.index('static void fight_reset('):]
        self.assertIn('AW_InspectAttackSwap(&button_owner,NULL);', reset[:reset.index('\n}\n')])
        buttons = code('aw_inspect.c')
        buttons = buttons[buttons.index('static int buttons('):]
        self.assertLess(buttons.index('if(AW_InspectAttackOwner()){held=down;return bits;}'), buttons.index('if(enabled)'))

    def test_the_driver_goes_through_the_games_own_paths(self):
        gym = code('aw_gym.c')
        self.assertIn('AW_SecurityStrike();', gym)
        self.assertIn('"aw_placed container %u open"', gym)
        for rule in ('AW_SecurityPickChance', 'AW_SecurityProbeChance', 'AW_SecurityRoll', 'AW_Roll(',
                     'AW_LevelupSkillUsed', 'AW_LevelupRequirement', 'AW_LevelupUse('):
            self.assertNotIn(rule, gym)                                      # the gym never works out a result
        self.assertIn('int AW_SecurityStrike(void){return tool_strike();}', code('aw_security.c'))
        security = code('aw_security.c')
        self.assertLess(security.index('tried(it,t,0,s,roll,r,0);'), security.index('AW_LevelupUse(SKILL_SECURITY,USE_PICK_LOCK,1)'))
        self.assertLess(security.index('tried(it,t,1,s,roll,r,cost);'), security.index('AW_LevelupUse(SKILL_SECURITY,USE_DISARM_TRAP,1)'))

    def test_sound_parity_every_action_asks_for_its_sound(self):
        security = code('aw_security.c')
        self.assertIn('sound_at(r==AW_SEC_SUCCESS?S_OPEN:S_OPEN_FAIL,t->origin);', security)
        self.assertIn('sound_at(r==AW_SEC_SUCCESS?S_DISARM:S_DISARM_FAIL,t->origin);', security)
        self.assertIn('if(aw_trap_sound)aw_trap_sound(reference,1);', code('aw_hinged_door.c'))
        self.assertIn('if(aw_container_locked){', code('aw_inventory.c'))
        from prepare_security import SOUNDS
        for pair in (('open', 'Open Lock'), ('open_fail', 'Open Lock Fail'), ('disarm', 'Disarm Trap'),
                     ('disarm_fail', 'Disarm Trap Fail'), ('locked_chest', 'LockedChest')):
            self.assertIn(pair, SOUNDS)

    def test_the_log_is_written_without_c_library_floats_and_flushed_per_frame(self):
        gym = code('aw_gym.c')
        self.assertIn('Q_vsnprintf(line,sizeof(line),format,ap)', gym)
        self.assertNotRegex(gym, r'[^_]vsnprintf\(|[^_]sscanf\(')
        self.assertIn('"%s/gym-%03d.csv"', gym)
        self.assertIn('if(wo.on)workout_frame();\n    log_flush();', gym)
        joined = re.sub(r'"\s*\n\s*"', '', gym)                               # the C string literals joined
        for name, columns in ref.COLUMNS.items():                             # the engine's header names the same columns
            columns = ref.LAYOUTS.get(name, (columns,))[-1]                   # (the newest layout of a kind that has two)
            self.assertIn('"# columns,%s,%s\\n"' % (name, ','.join(columns)), joined)
        # GYM-PICK-COPY-SWITCH-UNCHECKED-74: the try row ends with the copy in the hand, the slot's instance serial
        self.assertIn('x.copy=aw_state.inventory.equipped_serial[AW_SLOT_RIGHT];', code('aw_security.c'))
        self.assertIn('%d,%s,%lu\\n",++log_seq', joined)
        self.assertIn('result_name[x->result]:"?",(unsigned long)x->copy);', joined)

    def test_the_station_lines_have_a_length_the_compiler_can_bound(self):
        # the build refuses a possible truncation (-Wformat-truncation): the stations' event lines print their times and
        # health as whole numbers (a %f of any double may be 300 characters, and links float printing), and the potion's
        # id is held short enough that its gym copy's id and every line naming it fit
        gym = code('aw_gym.c')
        self.assertIn('static long whole(double v){', gym)
        directive = re.compile(r'snprintf\([^;]*"[^"]*%[-+ #0-9.]*[eEfFgG]')
        for head in ('static int spawn_seen(', 'static void move_end(', 'static void move_frame(',
                     'static void cast_start(', 'static void cast_end(', 'static void cast_frame('):
            self.assertNotRegex(self.body(gym, head), directive, head)
        self.assertIn('"lap %d: %ld.%02ld s, %lu Athletics uses",mv.done,t/100,t%100,', gym)
        held = int(re.search(r'char potion\[(\d+)\];', gym)[1])
        prefix = re.search(r'#define AW_GYM_ITEM_PREFIX "([^"]*)"', (SRC / 'aw_gym.h').read_text(encoding='latin-1'))[1]
        self.assertGreater(held, 31)                                          # the game's longest ids
        self.assertLessEqual(len(prefix) + held - 1, 63)                      # the gym copy's id in an item's 64
        start = self.body(gym, 'static void cast_start(')
        self.assertLess(start.index('strlen(potion)>=sizeof(cs.potion)'), start.index('memset(&cs,0,sizeof(cs));'))

    def test_kits_are_gym_copies_and_taken_out(self):
        gym = code('aw_gym.c')
        self.assertIn('snprintf(name,sizeof(name),"Gym: %.80s",out->name);', gym)
        self.assertIn('out->value=0;', gym)
        for why in ('clean("leave");', 'clean("reset");', 'session_end("left",1);'):
            self.assertIn(why, gym)

    def body(self, gym, head):
        part = gym[gym.index(head):]
        return part[:part.index('\n}\n')]

    def test_every_kit_gives_gym_copies_worn_by_the_games_rule(self):
        gym = code('aw_gym.c')
        # every item a kit gives goes through give() (a gym copy, aw_gym_ + its id); nothing gives an original
        for head in ('static int give_tools(', 'static int give_set(', 'static int give_weapons('):
            body = self.body(gym, head)
            self.assertIn('give(', body, head)
            self.assertNotIn('AW_ItemAdd', body, head)
            self.assertNotIn('AW_InventoryGive', body, head)
        give = self.body(gym, 'static int give(')
        self.assertIn('gym_id(base,id,sizeof(id));', give)
        self.assertIn('it.health>0 && !KIT_NO_CONDITION(it)', give)
        # thrown weapons, arrows and bolts have no condition (OpenMW's weapon types without HasHealth): 12, 13, 14
        self.assertIn('#define KIT_NO_CONDITION(it) ((it).category==AW_INV_WEAPON && (it).weapon>=12 && (it).weapon<=14)',
                      gym)
        # worn only by the game's own equip rule (a beast race's refusal, a broken piece), the player's gear noted first
        wear = self.body(gym, 'static const char *wear(')
        self.assertLess(wear.index('AW_InventoryCanEquip(&it)'), wear.index('AW_InventoryEquip(&aw_state,&it)'))
        kit = self.body(gym, 'static void give_kit(')
        self.assertLess(kit.index('gear_remember();'), kit.index('switch(kit->source)'))
        self.assertIn('if(!AW_GymActive())', kit)
        # ditch takes out gym copies only (items_out walks the aw_gym_ rows) and puts the player's own gear back on
        out = self.body(gym, 'static long items_out(')
        self.assertIn('strncmp(x,AW_GYM_ITEM_PREFIX,PREFIX_LEN)', out)
        ditch = self.body(gym, 'static void ditch(')
        self.assertIn('items_out(', ditch)
        self.assertIn('gear_fill(&snd)', ditch)
        fill = self.body(gym, 'static int gear_fill(')
        self.assertIn('(stripped&(1U<<k))', fill)
        self.assertIn('AW_InventoryEquipConflict', fill)
        # the strip kits' slots are forgotten at a New Game, a load and the visit's end
        for head in ('static void gym_reset(', 'static void load_started(', 'static void gear_back('):
            self.assertIn('stripped=0;', self.body(gym, head), head)
        self.assertIn('s[5]=(int)stripped;', self.body(gym, 'static unsigned long gym_digest('))

    def test_kits_sound_as_the_game_equips(self):
        gym = code('aw_gym.c')
        self.assertIn('sound_add(snd,AW_InventoryItemSound(&it,1));', self.body(gym, 'static const char *wear('))
        self.assertIn('sound_add(snd,AW_InventoryItemSound(&it,0));', self.body(gym, 'static int strip('))
        self.assertIn('sound_add(snd,AW_InventoryItemSound(&it,1));', self.body(gym, 'static int gear_fill('))
        self.assertIn('if(aw_worldui_sound)aw_worldui_sound(s->id[i]);', gym)
        for head in ('static void give_kit(', 'static void ditch('):
            self.assertIn('sounds_play(&snd);', self.body(gym, head), head)

    def test_the_kits_rules_are_pure_and_every_kit_is_documented(self):
        kits = code('aw_gym_kits.c')
        self.assertEqual(re.findall(r'#include "([^"]+)"', kits), ['aw_gym_kits.h'])
        self.assertNotRegex(kits, r'\b(fopen|COM_FOpenFile|aw_state|Con_Printf|malloc)\b')
        # no kit table in the engine: the kits are the file's (KitsFile)
        self.assertNotRegex(kits, r'aw_gym_kit_t\s+\w+\s*\[')
        names = [kit['name'] for kit in gym_kits.parse(gym_kits.PUBLIC.read_bytes())]
        self.assertEqual(len(names), 15)
        page = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        for name in names:
            self.assertIn('`%s`' % name, page, name)
        self.assertIn('config/gym-kits.txt', page)

    def test_the_kits_file_is_read_per_command_and_freed(self):
        gym = code('aw_gym.c')
        read = self.body(gym, 'static aw_gym_kits_t *kits_read(')
        self.assertIn('COM_FOpenFile(AW_GYM_KITS_FILE,&f);', read)
        self.assertIn('AW_TryMalloc(sizeof(*table)+(size_t)size+1)', read)       # one block, a refusal is a line
        self.assertIn('AW_GymKitsParse(text,size,table,&bad)', read)
        # every return after the file is read and before it is handed on frees it
        self.assertEqual(read.count('return NULL;'), read.count('free(table);') + 2)
        for head in ('static void give_kit(', 'static void kits(', 'static void ditch('):
            body = self.body(gym, head)
            after = body[body.index('kits_read()))return;') + len('kits_read()))return;'):]
            self.assertIn('free(table);', after, head)
            for at in [m.start() for m in re.finditer(r'\breturn;', after)]:
                self.assertTrue(re.search(r'free\(table\);\s*$', after[:at]), '%s: a return without free' % head)
        # ditch all reads no file; the security workouts take their row without the file
        self.assertIn('if(Q_strcasecmp(word,"all")){', self.body(gym, 'static void ditch('))
        security = self.body(gym, 'static int security_tools(')
        self.assertNotIn('kits_read', security)
        self.assertIn('security.skill=18;security.source=AW_GK_TOOLS;', security)
        # nothing of it is kept between commands: no table or kit in a variable of the file's scope
        self.assertNotRegex(gym, r'(?m)^(static\s+)?(const\s+)?aw_gym_kits?_t\s+\*?\s*\w+\s*(;|=|\[)')

    def test_the_help_fits_its_box(self):
        gym = code('aw_gym.c')
        body = gym[gym.index('static const char help_text[]='):]
        text = ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', body[:body.index(';\n')])).replace('\\n', '\n')
        limit = int(re.search(r'#define AW_MSGBOX_TEXT (\d+)', (SRC / 'aw_msgbox.h').read_text(encoding='latin-1'))[1])
        self.assertLess(len(text), limit)                                    # the message box keeps the whole help
        self.assertIn('kits [WORD]', text)
        self.assertIn('give KIT [cond N] / ditch KIT|all', text)
        for word in ('spawn [ID [model]]', 'menu', 'run LAPS / jump TIMES', 'stop', 'fall TIMES [HEIGHT]',
                     'shoot [SHOTS] [bow|crossbow|thrown]', 'spar [ID] [SECONDS] [rounds R] [death]',
                     'Hostile / Not hostile', 'then how many'):
            self.assertIn(word, text)
        for line in text.splitlines():
            self.assertLessEqual(len(line), 100, line)                         # a line the console shows whole

    def test_the_movement_stations_go_through_the_games_own_movement(self):
        # STATS-GYM-73: Athletics by running (a use a second on the ground), Acrobatics by jumping (a use a jump), as the
        # game counts them in aw_move.c; the gym only holds the keys a player or a script would
        move = code('aw_move.c')
        self.assertIn('in->running=(in_speed.state&1)!=0 || aw_move_force_run;', move)
        self.assertIn('if(jumped)AW_LevelupUse(AW_LU_ACROBATICS,AW_USE_JUMP,1);', move)
        gym = code('aw_gym.c')
        start = self.body(gym, 'static void move_start(')
        self.assertIn('mv.force_run=aw_move_force_run;aw_move_force_run=1;Cbuf_AddText("+forward\\n");', start)
        self.assertIn('mv.force_jump=aw_move_force_jump;aw_move_force_jump=1;', start)
        self.assertIn('if(busy())', start)                                      # one station at a time
        self.assertIn('static int busy(void){return wo.on || mv.on || cs.on || rg.on || fl.on;}', gym)
        end = self.body(gym, 'static void move_end(')
        self.assertIn('if(mv.kind==MV_RUN){Cbuf_AddText("-forward\\n");aw_move_force_run=mv.force_run;}', end)
        self.assertIn('else aw_move_force_jump=mv.force_jump;', end)          # the script's own flags given back
        frame = self.body(gym, 'static void move_frame(')
        lap = frame.index('if(p->v.origin[0]>=AW_GYM_RUN_END_X){')
        recall = frame.index('put_player(p,AW_GYM_RUN_START_X,AW_GYM_RUN_Y,AW_GYM_STATION_Z,0,0);', lap)
        self.assertLess(frame.index('log_event("lap",d);', lap), recall)
        self.assertIn('log_event("return","recalled to the lane\'s start: a teleport, no skill use");', frame[recall:])
        self.assertIn('else if(realtime-mv.moved_at>3)move_end(', frame)       # a blocked run ends, never spins
        self.assertIn('else if(realtime-mv.lap_at>5)move_end(', frame)
        use = self.body(gym, 'static void on_use(')
        self.assertIn('(mv.kind==MV_RUN && sk==AW_LU_ATHLETICS) || (mv.kind==MV_JUMP && sk==AW_LU_ACROBATICS && use==AW_USE_JUMP)', use)
        self.assertIn('if(mv.on)move_frame();\n    if(cs.on)cast_frame();\n    if(rg.on)ring_frame();\n'
                      '    if(wo.on)workout_frame();', gym)
        for head in ('static void leave(', 'static void reset(', 'static void session_end('):
            self.assertIn('if(mv.on)move_end(', self.body(gym, head), head)
            self.assertIn('if(rg.on)ring_end(', self.body(gym, head), head)
        reset = self.body(gym, 'static void gym_reset(')
        self.assertLess(reset.index('aw_move_force_run=mv.force_run;'), reset.index('memset(&mv,0,sizeof(mv));'))
        self.assertIn('s[6]=mv.on;', self.body(gym, 'static unsigned long gym_digest('))
        self.assertNotIn('AW_LevelupMoveSeconds', gym)                         # never a use of its own

    def test_the_fall_shaft_goes_through_the_games_own_fall(self):
        # GYM-FALL-STATION-74 (STATS-GYM-73): Acrobatics by falling. The player is put up the shaft at the drop's height
        # (a teleport, logged as a drop) and the game's own fall (aw_move.c player_fall) takes him down: its height, its
        # health loss and knockdown by the original's rule, its Health Damage sound and its Acrobatics_Fall use; the gym
        # never sets a health or makes a use, and sees each landing after the hurt and before the use
        move = code('aw_move.c')
        fall = self.body(move, 'static void player_fall(')
        seen = fall.index('if(aw_move_fall_seen)aw_move_fall_seen(fall_height,in.acrobatics,jump,in.fatigue,'
                          'in.fatigue_max,loss,knockdown,')
        self.assertLess(fall.index('AW_CombatHurtPlayer(loss,"a fall");'), seen)
        self.assertLess(fall.index('AW_CombatSoundPlay(AW_SND_HEALTH);'), seen)
        self.assertLess(seen, fall.index('if(!knockdown)AW_LevelupUse(AW_LU_ACROBATICS,AW_USE_FALL,1);'))
        self.assertIn('loss=AW_MoveFallLoss(fall_height,in.acrobatics,jump,in.fatigue,in.fatigue_max,&knockdown);', fall)
        gym = code('aw_gym.c')
        self.assertIn('extern void (*aw_move_fall_seen)(', gym)
        start = self.body(gym, 'static void fall_start(')
        self.assertIn('if(busy())', start)                                      # one station at a time
        self.assertIn('if(AW_VanishFlags(p)&FL_GODMODE){', start)             # they hold the landing's damage
        self.assertIn('h>=1 && h<=AW_GYM_FALL_MAX', start)
        drop = self.body(gym, 'static void fall_drop(')
        self.assertIn('put_player(p,AW_GYM_FALL_X,AW_GYM_FALL_Y,fl.floor_z+h*AW_MOVE_UNIT_SCALE,0,0);', drop)
        self.assertLess(drop.index('put_player(p,AW_GYM_FALL_X'), drop.index('log_event("drop",d);'))
        self.assertIn('a teleport, no climb', drop)
        self.assertIn('Cbuf_AddText("aw_rest_hours 8\\n");log_event("restore","aw_rest_hours 8");', drop)  # dbg rest
        plan = self.body(gym, 'static float fall_plan(')
        self.assertIn('fl.kind=1+fl.done%3;', plan)                             # low, middle, high in turn
        for name in ('fall_drop', 'fall_frame', 'fall_start', 'fall_plan', 'fall_edge', 'on_fall'):
            body = self.body(gym, 'static %s %s(' % ('float' if name in ('fall_plan', 'fall_edge') else 'void', name))
            for never in ('health=', 'AW_LevelupUse(', 'AW_CombatHurtPlayer(', 'AW_CombatSoundPlay(', 'velocity'):
                self.assertNotIn(never, body.replace('health_rest=', '').replace('==', ''), (name, never))
        seen = self.body(gym, 'static void on_fall(')
        self.assertIn('log_line("fall,%lu,%.4f,%s,%.3f,%.3f,%.3f,%.3f,%.3f,%.5f,%d,%.3f,%.3f\\n"', seen)
        self.assertIn('if(!fl.on || fl.step!=FS_AIR)return;', seen)            # only its own drops counted
        self.assertIn('if(fl.on && sk==AW_LU_ACROBATICS && use==AW_USE_FALL)fl.uses++;', self.body(gym, 'static void on_use('))
        frame = self.body(gym, 'static void fall_frame(')
        self.assertIn('if(AW_RestSleeping()){fl.until=realtime+5;return;}', frame)   # the rest's hours, the game's way
        self.assertIn('if(p->v.health>fl.health_rest+.05f){fl.step=FS_READY;', frame)  # never a health set
        self.assertIn('if(++fl.stalls>=3){fall_end("three drops without a landing");return;}', frame)
        self.assertIn('if(fl.on)fall_frame();\n    if(mv.on)move_frame();', gym)
        for head in ('static void leave(', 'static void reset(', 'static void session_end('):
            self.assertIn('if(fl.on)fall_end(', self.body(gym, head), head)
        self.assertIn('else if(fl.on)fall_end("stopped");', self.body(gym, 'static void command('))
        self.assertIn('if(!Q_strcasecmp(w,"fall")){fall_start(', gym)
        self.assertIn('memset(&fl,0,sizeof(fl));', self.body(gym, 'static void gym_reset('))
        self.assertIn('s[9]=fl.on;', self.body(gym, 'static unsigned long gym_digest('))
        self.assertIn('# columns,fall,seq,hours,mode,height,acrobatics,jump,fatigue,fatigue_max,loss,knockdown,'
                      'health_before,"\n             "health_after', gym)
        self.assertEqual(ref.COLUMNS['fall'][3:], ('height', 'acrobatics', 'jump', 'fatigue', 'fatigue_max', 'loss',
                                                   'knockdown', 'health_before', 'health_after'))
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|gym fall|aw_gym|', catalogue)
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        for words in ('## The fall shaft', '`dbg gym fall [TIMES] [HEIGHT]`', '`fall` rows'):
            self.assertIn(words, doc)
        self.assertIn('`dbg gym fall', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_the_casting_station_goes_through_the_games_own_cast(self):
        # STATS-GYM-73: the selected spell cast by dbg cast now (its refusals, its roll at the release, its skill use);
        # the gym only sees the roll and asks for the magicka back the game's way
        cast = code('aw_cast.c')
        self.assertIn('void (*aw_cast_seen)(int school,int skill,const char *name,int cost,float chance,int roll,int ok,'
                      'float magicka);', cast)
        release = self.body(cast, 'static void cast_release(void){')
        seen = release.index('if(aw_cast_seen)aw_cast_seen(')
        self.assertLess(release.index('roll=AW_Roll(100);'), seen)
        self.assertLess(seen, release.index('if(roll>=(int)chance && chance<100){'))
        self.assertLess(seen, release.index('AW_LevelupUse(AW_CastSchoolSkill(spell.school),0,1);'))
        self.assertIn('!(roll>=(int)chance && chance<100),p->dyn_cur[1]);', release)   # the game's own verdict
        self.assertIn('return (float)spell.cost-p->dyn_cur[1];', self.body(cast, 'float AW_CastMagickaShort(void){'))
        self.assertIn('if(!Q_strcasecmp((char *)w,"now")){cast_now();return 1;}', cast)
        gym = code('aw_gym.c')
        frame = self.body(gym, 'static void cast_frame(')
        self.assertIn('Cbuf_AddText("aw_magicfx now\\n");', frame)             # dbg cast now
        self.assertIn('snprintf(line,sizeof(line),"aw_rest_hours 8\\n");', frame)   # dbg rest: sleep
        self.assertLess(frame.index('if(!give(cs.potion,1,-1))'),
                        frame.index('snprintf(line,sizeof(line),"aw_consume %s%s\\n",AW_GYM_ITEM_PREFIX,cs.potion);'))
        self.assertIn('log_event("restore",line);', frame)
        self.assertIn('if(sv.time<cs.until)return;', frame)                    # one cast at a time
        self.assertIn('#define CAST_GAP 1.0f', gym)
        self.assertGreater(1.0, float(re.search(r'#define CAST_SECONDS ([.\d]+)f', (SRC / 'aw_cast.c').read_text(
            encoding='latin-1'))[1]))
        seen = self.body(gym, 'static void on_cast(')
        self.assertIn('log_line("cast,', seen)
        self.assertIn("name[i]==',' ||", seen)                                   # a comma never breaks the row
        self.assertIn('if(cs.on && sk>=10 && sk<=15 && use==0)cs.uses++;', self.body(gym, 'static void on_use('))
        self.assertIn('if(cs.on)cast_frame();', self.body(gym, 'static void frame('))
        for head in ('static void leave(', 'static void reset(', 'static void session_end('):
            self.assertIn('if(cs.on)cast_end(', self.body(gym, head), head)
        self.assertIn('memset(&cs,0,sizeof(cs));', self.body(gym, 'static void gym_reset('))
        self.assertIn('s[7]=cs.on;', self.body(gym, 'static unsigned long gym_digest('))

    def test_the_menu_names_a_station_for_every_skill(self):
        gym = code('aw_gym.c')
        menu = self.body(gym, 'static void menu_command(')
        self.assertIn('menu_labels=(char *)AW_TryMalloc(MENU_ROWS*MENU_LABEL)', menu)   # made when it opens
        self.assertIn('s.closed=menu_closed;', menu)
        self.assertIn('free(menu_labels);menu_labels=NULL;', self.body(gym, 'static void menu_closed('))
        self.assertIn('#define MENU_ROWS 35', gym)
        self.assertIn('{"All","Combat","Magic","Stealth","Attributes"}', menu)
        stations = self.body(gym, 'static int skill_station(')
        # the stations built so far: Security, Athletics, Acrobatics and the fighting skills at the ring
        self.assertIn('case 18:return ST_SECURITY;', stations)
        self.assertIn('case AW_LU_ATHLETICS:return ST_RUN;', stations)
        self.assertIn('case AW_LU_ACROBATICS:return ST_JUMP;', stations)       # the jump spot or the fall shaft
        self.assertIn('dbg gym fall TIMES [HEIGHT] in the shaft', self.body(gym, 'static const char *station_words('))
        self.assertIn('case 10:case 11:case 12:case 13:case 14:case 15:return ST_CAST;', stations)
        ring = re.search(r'((?:case \d+:)+)return ST_RING;', stations)[1]
        self.assertEqual(sorted(int(n) for n in re.findall(r'\d+', ring)), [0, 2, 3, 4, 5, 6, 7, 17, 21, 22, 26])
        self.assertIn('case 23:return ST_SHOOT;', stations)                   # Marksman: the shooting line at the ring
        self.assertIn('dbg gym shoot SHOTS [bow|crossbow|thrown]', self.body(gym, 'static const char *station_words('))
        chosen = self.body(gym, 'static void menu_chosen(')
        for st, call in (('ST_SECURITY', 'station(p);'), ('ST_RUN', 'put_player(p,AW_GYM_RUN_START_X'),
                         ('ST_JUMP', 'put_player(p,AW_GYM_JUMP_X'), ('ST_RING', 'put_player(p,AW_GYM_RING_X'),
                         ('ST_CAST', 'put_player(p,AW_GYM_CAST_X'), ('ST_SHOOT', 'put_player(p,AW_GYM_RING_X')):
            self.assertIn('if(st==%s)%s' % (st, call), chosen)
        self.assertIn('log_event("menu",d);', chosen)
        self.assertIn('if(!Q_strcasecmp(w,"menu")){menu_command();return;}', gym)
        # no table of its own kept resident: the menu's only brace-initialised array is its five button names
        section = gym[gym.index('enum {ST_NONE,'):]
        section = section[:section.index('\n}\n', section.index('static void menu_command('))]
        self.assertEqual(re.findall(r'(\w+)\[[^\]]*\]=\{', section), ['names'])
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        for words in ('`dbg gym menu`', '`dbg gym run [LAPS]`', '`dbg gym jump [TIMES]`', '`dbg gym stop`', '## The menu',
                      '## The movement stations'):
            self.assertIn(words, doc)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        for word in ('menu', 'run', 'jump', 'stop', 'cast'):
            self.assertIn('PLAYTESTING|gym %s|aw_gym|' % word, catalogue)

    def test_the_ring_holds_both_in_place_and_leaves_the_blows_to_the_game(self):
        # STATS-GYM-73: the set moves; the partner's own choices off (aw_combat.c think), the player's keys only
        combat = code('aw_combat.c')
        think = self.body(combat, 'static void think(')
        hook = think.index('if(aw_combat_ring && (ring=aw_combat_ring(s->e))!=0){ring_think(s,p,ring,dt);return;}')
        # after the knockdown, the hit recovery, the block and the side step (the game's own), before every choice
        for own in ('if(s->state==S_KNOCK){', 'if(s->state==S_HIT){', 'if(s->state==S_DODGE){', 'AW_Vanished(p)'):
            self.assertLess(think.index(own), hook, own)
        # the action loop (v0.0.74): the sight test and the one weighing per reaction (action_turn: the potions, items,
        # weapon, spells and the flight) come after it too
        for choice in ('sight_update(s,p);', 'if(s->state==S_FLEE){', 'action_turn(s,p,gap,dz)', 'start_cast(s,p)',
                       'melee_swing(s);', 'AW_PathThink(&s->path'):
            self.assertLess(hook, think.index(choice), choice)
        for elsewhere in ('AW_CombatFleeDecisionVs(', 'choose_spell(', 'AW_CombatShootNow('):
            self.assertNotIn(elsewhere, think)
        self.assertIn('!(aw_combat_ring && aw_combat_ring(s->e))', think[think.index('if(s->state==S_DODGE){'):hook])
        ring = self.body(combat, 'static void ring_think(')
        self.assertIn('if(ring!=RING_STRIKE)return;', ring)                   # holding: never a blow of its own
        self.assertLess(ring.index('if(ring!=RING_STRIKE)return;'), ring.index('melee_swing(s);'))
        self.assertIn('if(gap>reach || dz>reach || dz<-reach || s->cooldown>0 || AW_AnimKitDrawing(s->e))return;', ring)
        for never in ('AW_ActorStep', 'AW_PathThink', 'start_cast', 'AW_CombatSwing', 'set_state(s,S_FLEE'):
            self.assertNotIn(never, ring)                                     # no step, no spell, no outcome of its own
        swing = self.body(combat, 'static void melee_swing(')
        self.assertIn('s->attack=(unsigned char)AW_CombatBestAttack(&s->f,&rng);', swing)
        self.assertIn('set_state(s,S_SWING,G_ATTACK);s->f.attacking=1;', swing)
        # the blow seen before its skill use, both ways
        npc = self.body(combat, 'static void npc_strike(')
        self.assertLess(npc.index('if(aw_combat_blow_seen)aw_combat_blow_seen(s->e,p,'), npc.index('AW_LevelupUse('))
        you = self.body(combat, 'static void player_strike(')
        self.assertLess(you.index('if(aw_combat_blow_seen)aw_combat_blow_seen(p,t,'), you.index('AW_LevelupUse('))
        gym = code('aw_gym.c')
        self.assertRegex(gym, r'#define GYM_RING_HOLD 1 ')
        self.assertRegex(gym, r'#define GYM_RING_STRIKE 2 ')
        self.assertIn('#define RING_HOLD 1\n#define RING_STRIKE 2\n', combat)  # the two values agree
        role = self.body(gym, 'static int ring_role(')
        self.assertIn('rg.role==RG_STRIKE?GYM_RING_HOLD:GYM_RING_STRIKE', role)   # only the partner, only while on
        self.assertIn('NUM_FOR_EDICT(e)==rg.partner', role)
        start = self.body(gym, 'static void ring_start(')
        self.assertIn('if(busy())', start)                                      # one station at a time
        self.assertIn('if(role==RG_BLOCK && (!me.shield || AW_TWO_HANDED(me.weapon)))', start)
        self.assertLess(start.index('ring_engage(e,why,sizeof(why))'), start.index('rg.on=1;'))
        self.assertIn('Cbuf_AddText(me.weapon?"aw_ready weapon\\n":"aw_ready fists\\n");', start)
        engage = self.body(gym, 'static int ring_engage(')
        self.assertIn('AW_CombatEngageCause("the stats gym\'s ring");', engage)
        self.assertIn('AW_CombatCannotFight(f,AW_ActorStationary(e)) || AW_COMBAT_RANGED(f->weapon)', engage)
        frame = self.body(gym, 'static void ring_frame(')
        # the player strikes with the attack key, held to the blow; the observer lets it go
        self.assertIn('Cbuf_AddText("+attack\\n");rg.pressed=1;', frame)
        self.assertIn('(int)v->_float!=2', frame)                               # only with the hands ready
        blow = self.body(gym, 'static void on_blow(')
        self.assertIn('if(by_you){Cbuf_AddText("-attack\\n");rg.pressed=0;', blow)
        # never healed in the middle: a worn or knocked-out partner is put back between blows, logged
        self.assertIn('if(f->knocked==2 || f->health*RING_WORN<f->health_max){ring_reset(', frame)
        self.assertLess(frame.index('ring_end("your health fell under a third'), frame.index('ring_reset('))
        reset = self.body(gym, 'static void ring_reset(')
        self.assertIn('log_event("partner reset",d);', reset)
        self.assertIn('partner_anew();', reset)
        self.assertIn('AW_SpawnCommand(id,NULL);', self.body(gym, 'static void partner_anew('))
        for heal in ('health=', 'health_max=', 'fatigue='):
            self.assertNotIn('f->' + heal, reset)
            self.assertNotIn('f->' + heal, frame)
        end = self.body(gym, 'static void ring_end(')
        self.assertIn('rg.on=0;arm();', end)
        self.assertLess(end.index('rg.on=0;arm();'), end.index('AW_CombatActorEnd(e);'))
        self.assertIn('if(rg.pressed)Cbuf_AddText("-attack\\n");', end)
        self.assertIn('if(rg.guard)Cbuf_AddText("-aw_alt\\n");', end)
        self.assertIn('if(!Q_strcasecmp(w,"ring") && argc>=3){', gym)
        self.assertIn('else if(rg.on)ring_end("stopped");', self.body(gym, 'static void command('))
        new_game = self.body(gym, 'static void gym_reset(')
        self.assertIn('memset(&rg,0,sizeof(rg));partner_num=0;partner_id[0]=0;', new_game)
        self.assertIn('s[8]=rg.on;', self.body(gym, 'static unsigned long gym_digest('))
        self.assertIn('partner_num=0;partner_id[0]=0;', self.body(gym, 'static void spawned_out('))
        self.assertIn('# columns,blow,seq,hours,mode,attacker,victim,attack,skill,strength,chance,roll,block_chance,', gym)
        self.assertEqual(ref.COLUMNS['blow'][-3:], ('shield', 'health', 'fatigue'))
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|gym ring|aw_gym|strike / take / block [BLOWS] in the stats gym:', catalogue)
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        for words in ('## The ring', '`dbg gym ring strike`', '`blow` rows'):
            self.assertIn(words, doc)

    def test_a_station_puts_back_a_partner_that_lies_dead(self):
        # GYM-RING-DEAD-PARTNER-74 (the v0.0.74-dev9 playtest wave, gym/tour_shoot): the bow line's tenth shot killed its
        # mudcrab and the line ended on its count, before the put-back a kill gets between shots; the crossbow line then
        # took the dead body as its partner, the fight refused the dead record (aw_combat.c AW_CombatEngage) and the
        # station never started ("its fight did not start"). A station puts a partner that lies dead back first, as
        # between blows, before its fight starts; the shooting line starts through the same ring_start.
        gym = code('aw_gym.c')
        start = self.body(gym, 'static void ring_start(')
        self.assertIn('if(AW_ActorIsDead(e)){', start)
        dead = start[start.index('if(AW_ActorIsDead(e)){'):]
        self.assertIn('log_event("partner reset",d);', dead[:dead.index('partner_anew();')])
        self.assertLess(dead.index('partner_anew();'), dead.index('if(!(e=partner()) || AW_ActorIsDead(e)){'))
        for later in ('rg.partner=NUM_FOR_EDICT(e);', 'ring_engage(e,why,sizeof(why))', 'ring_place(p,e);'):
            self.assertLess(start.index('partner_anew();'), start.index(later), later)
        self.assertLess(start.index('if(!e){'), start.index('if(AW_ActorIsDead(e)){'))   # no partner: refused as before
        anew = self.body(gym, 'static void partner_anew(')
        self.assertLess(anew.index('AW_MwscriptDespawnAll();'), anew.index('AW_SpawnCommand(id,NULL);'))
        self.assertIn('memcpy(id,partner_id,sizeof(id));', anew)          # the spawn names partner_id anew (spawn_seen)
        shoot = self.body(gym, 'static void shoot_start(')
        self.assertIn('ring_start(RG_STRIKE,want,1);', shoot)
        self.assertNotIn('ring_engage(', shoot)
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        self.assertIn('A partner that lies dead when a station starts', doc)

    def test_the_gym_seed_fixes_the_fights_rolls_too(self):
        # GYM-SEED-NOT-COMBAT-DICE-74 (the v0.0.74-dev9 wave, gym/tour_shoot): dbg gym seed seeded only the C library's
        # generator (srand: the game's own rolls, aw_roll.h); a fight rolls on its own generator (aw_combat_rules.c
        # xorshift32), seeded at each encounter from aw_combat_seed (aw_combat.c), else from the boot seed and the count
        # of encounters, so a seeded gym run did not repeat its fights. The command sets aw_combat_seed as the arena does
        # for its replays and names both seeds on its console line, its log row and the log's header; a gym run without
        # it leaves the fights' seeds as in play.
        gym = code('aw_gym.c')
        command = self.body(gym, 'static void command(')
        seed = command[command.index('if(!Q_strcasecmp(w,"seed") && argc>=3){'):]
        seed = seed[:seed.index('return;')]
        self.assertIn('srand((unsigned)seed_set);', seed)                         # the game's rolls, as before (aw_seed)
        # the fights': 24 bits, exact in the float cvar, never 0 (0 there is a new seed each fight)
        self.assertIn('Cvar_SetValue("aw_combat_seed",(float)fight_seed);', seed)
        self.assertIn('fight_seed=(unsigned long)seed_set&0xffffffUL;if(!fight_seed)fight_seed=1;', seed)
        self.assertIn('snprintf(d,sizeof(d),"%ld; fights %lu",seed_set,fight_seed);log_event("seed",d);', seed)
        printed = '"Gym: random seed %ld (as aw_seed); fight seed %lu (as dbg combat seed).\\n",seed_set,fight_seed'
        self.assertIn(printed, seed)
        # the macro's wait still matches the line (aw_exec.c: a waitfor line is found within a printed line)
        macro = (ROOT / 'tests/macros/gym/gym_enter.awdbg').read_text(encoding='utf-8')
        self.assertIn('waitfor line "Gym: random seed $2 (as aw_seed)"', macro)
        self.assertIn('Gym: random seed %ld (as aw_seed)', printed)
        # the seed command is the gym's only setter: no visit, station or log seeds the fights of an unseeded run
        self.assertEqual(gym.count('Cvar_SetValue("aw_combat_seed"'), 1)
        self.assertNotIn('aw_combat_seed', self.body(gym, 'static void enter('))
        # the log's header names the fight seed as the log opens (0: a new seed each fight)
        joined = re.sub(r'"\s*\n\s*"', '', gym)
        self.assertIn('log_line("# fight_seed,%ld,aw_combat_seed (dbg gym seed or dbg combat seed; 0: a new seed each '
                      'fight)\\n",(long)Cvar_VariableValue("aw_combat_seed"));', re.sub(r'\n\s+', '', joined))
        # the cvar is the one each encounter seeds its rolls from, and the arena's replays set
        combat = code('aw_combat.c')
        self.assertIn('static cvar_t seed_cvar={"aw_combat_seed","0"};', combat)
        self.assertIn('unsigned long seed=(unsigned long)seed_cvar.value;', combat)
        self.assertIn('AW_CombatSeed(&rng,seed);seed_used=seed;', combat)
        self.assertIn('Cvar_SetValue("aw_combat_seed",(float)replay_seed);', code('aw_arena.c'))
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        self.assertIn('as `dbg combat seed SEED`', doc)
        self.assertIn('Without this command each fight draws its own seed, as in play', doc)

    def test_gym_seed_random_draws_and_logs_each_fights_seed(self):
        # GYM-SEED-RANDOM-75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the blessed character's unrestricted fights in the gym,
        # unseeded, each fight's drawn seed logged): dbg gym seed random puts the fight seed back to 0 (each encounter
        # draws its own, aw_combat.c begin_encounter) and seeds nothing of the game's own generator; each encounter's
        # seed reaches the gym through one observer, set after the seed, and is written as a "fight seed" event row and,
        # when drawn, a console line naming the replay command. Before it "random" read as the number 0 (Q_atoi): a
        # seeded run with fight seed 1, every fight the same dice.
        gym = code('aw_gym.c')
        command = self.body(gym, 'static void command(')
        seed = command[command.index('if(!Q_strcasecmp(w,"seed") && argc>=3){'):]
        seed = seed[:seed.index('return;')]
        self.assertIn('int unseeded=!Q_strcasecmp(Cmd_Argv(2),"random");', seed)
        self.assertIn('if(unseeded){seed_set=-1;fight_seed=0;}', seed)
        self.assertLess(seed.index('if(unseeded){seed_set=-1;fight_seed=0;}'), seed.index('else{'))
        self.assertLess(seed.index('else{'), seed.index('srand((unsigned)seed_set);'))   # srand for a number only
        self.assertLess(seed.index('if(unseeded){seed_set=-1;fight_seed=0;}'),
                        seed.index('Cvar_SetValue("aw_combat_seed",(float)fight_seed);'))
        printed = 'Gym: random seed random (as aw_seed): unseeded'
        self.assertIn(printed, seed)
        # gym/gym_enter TAG random: its wait, with $2 as random, is found within that line (aw_exec.c)
        macro = (ROOT / 'tests/macros/gym/gym_enter.awdbg').read_text(encoding='utf-8')
        wait = re.search(r'waitfor line "([^"]*)"', macro.split('dbg gym seed $2', 1)[1]).group(1)
        self.assertIn(wait.replace('$2', 'random'), printed)
        self.assertIn('SEED random (GYM-SEED-RANDOM-75)', macro)
        # the observer: aw_combat.c sets it nowhere and calls it once, at the end of begin_encounter, after the seed
        combat = code('aw_combat.c')
        self.assertIn('void (*aw_combat_encounter_seen)(unsigned long seed,unsigned long encounter,int source);', combat)
        enc = self.body(combat, 'static void begin_encounter(')
        self.assertIn('int source=seed?1:0;', enc)
        self.assertIn('if(recorder_seed){recorder_fights++;seed=recorder_fight_seed();source=2;}', enc)
        self.assertLess(enc.index('AW_CombatSeed(&rng,seed);seed_used=seed;encounters++;'),
                        enc.index('if(aw_combat_encounter_seen)aw_combat_encounter_seen(seed,encounters,source);'))
        self.assertEqual(combat.count('aw_combat_encounter_seen('), 1)
        self.assertNotIn('aw_combat_encounter_seen=', combat)
        # not in aw_combat.h, which the CHIM world stage keys
        self.assertNotIn('aw_combat_encounter_seen', (SRC / 'aw_combat.h').read_text(encoding='latin-1'))
        # the gym's side: one row a fight, a console line for a drawn seed, wired with the other observers
        on = re.sub(r'\n\s+', '', self.body(gym, 'static void on_encounter('))
        self.assertIn('static const char *const from[3]={"drawn","aw_combat_seed","recorder"};', on)
        self.assertIn('snprintf(d,sizeof(d),"%lu; encounter %lu; %s",seed,encounter,f);log_event("fight seed",d);', on)
        self.assertIn('if(session && source==0)Con_Printf("Gym: fight seed %lu (encounter %lu, drawn; dbg combat seed '
                      '%lu replays it).\\n",seed,encounter,seed);', on)
        self.assertIn('aw_combat_encounter_seen=listen?on_encounter:NULL;', self.body(gym, 'static void arm(void){'))
        self.assertIn('seed NUM|random:', gym)
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg gym seed random` |', doc)
        self.assertIn('Any one fight of such a run replays with `dbg combat seed SEED`.', doc)

    def test_the_ring_aims_at_the_partners_centre_of_mass(self):
        # GYM-RING-AIM-CENTRE-MASS-74 (the maintainer's rule: aim for the centre of mass by default, turn and tilt; a
        # small creature below the view is tilted down to): the ring keeps the view on its partner through the view
        # follow (aw_aim follow: the one aim point, a person at three quarters of its drawn height or a creature's body
        # middle, every frame; AIM-LEVEL-WALK-CENTRE-MASS-74), from its start, after every partner put back,
        # and lets it go at its end; before, the view stayed level along +x over a mudcrab
        gym = code('aw_gym.c')
        aim = self.body(gym, 'static void ring_aim(')
        self.assertIn('if(!on){Cbuf_AddText("aw_aim follow off\\n");return;}', aim)
        self.assertIn('snprintf(c,sizeof(c),"aw_aim follow %s\\n",partner_id);Cbuf_AddText(c);', aim)
        self.assertIn('strpbrk(partner_id,";\\"\\n\\r")', aim)                  # no id ends the command
        self.assertIn('ring_place(p,e);ring_aim(1);', self.body(gym, 'static void ring_start('))
        frame = self.body(gym, 'static void ring_frame(')
        self.assertIn('ring_place(p,e);ring_aim(1);', frame[:frame.index('if(!e || NUM_FOR_EDICT(e)!=rg.partner')])
        end = self.body(gym, 'static void ring_end(')
        self.assertIn('ring_aim(0);', end)
        self.assertLess(end.index('rg.on=0;arm();'), end.index('ring_aim(0);'))
        # the follow aims at the one aim point, turned and tilted (aw_aimat.c, aw_aimpoint.c)
        aimat = code('aw_aimat.c')
        self.assertIn('V_StopPitchDrift();cl.viewangles[0]=pitch;cl.viewangles[1]=yaw;', aimat)

    def test_a_partner_killed_in_the_strike_ring_is_put_back(self):
        # GYM-RING-STRIKE-ENDS-AT-FIRST-KILL-74: in play (v0.0.74-dev1) a mudcrab killed by the first blow (a long blade's
        # 16.1, the werewolf's claws' 125) ended the strike ring at 1 of 10 blows; the strike role puts a killed partner
        # back as a worn one, take and block still end on a death, and it is never healed
        gym = code('aw_gym.c')
        frame = self.body(gym, 'static void ring_frame(')
        dead = 'if(f->dead){if(rg.role==RG_STRIKE){ring_reset("killed",f);return;}ring_end("the partner died");return;}'
        self.assertIn(dead, frame)
        self.assertLess(frame.index(dead), frame.index('if(f->knocked==2 || f->health*RING_WORN<f->health_max)'))
        self.assertLess(frame.index('if(!e || NUM_FOR_EDICT(e)!=rg.partner || !(f=AW_CombatFighter(e)))'), frame.index(dead))
        self.assertIn('if(++rg.resets>20){ring_end("twenty partner resets");return;}', self.body(gym, 'static void ring_reset('))
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        self.assertIn('in `strike`, killed by the player\'s blow', doc)

    def test_the_shooting_line_goes_through_the_players_own_shot(self):
        # GYM-MARKSMAN-STATION-74 (STATS-GYM-73): Marksman by the player's own shots at the ring's partner, held in place.
        # The shot is the game's (aw_combat.c player_shoot, player_shot_hit; OpenMW 0.53 combat.cpp projectileHit
        # 224-276): the gym presses the attack key, lets it go when the shot is loosed and sees each shot's end; it never
        # works out an outcome or makes a use. Before, Marksman had no station and no shot was logged.
        combat = code('aw_combat.c')
        self.assertIn('void (*aw_combat_shot_seen)(struct edict_s *p,struct edict_s *t,int event,float strength,'
                      'const aw_swing_t *out,\n                            const aw_fighter_t *a,const aw_fighter_t *v);',
                      combat)
        self.assertNotIn('aw_combat_shot_seen', (SRC / 'aw_combat.h').read_text(encoding='latin-1'))   # the world's key
        shoot = self.body(combat, 'static void player_shoot(edict_t *p) {')
        loosed = shoot.index('if(aw_combat_shot_seen)aw_combat_shot_seen(p,NULL,0,strength,NULL,&you,NULL);')
        self.assertLess(shoot.index('if(aw_combat_player_spend_round && !aw_combat_player_spend_round())return;'), loosed)
        self.assertLess(shoot.index('if(AW_Vanished(p)){vanish_blows++;return;}'), loosed)   # no shot, nothing seen
        hit = self.body(combat, 'static void player_shot_hit(edict_t *p,edict_t *t,float strength,'
                                'const unsigned char chop[2],const char *round) {')
        rolled = hit.index('if(aw_combat_shot_seen)aw_combat_shot_seen(p,t,1,strength,&out,&you,&s->f);')
        self.assertLess(hit.index('shot_swing(&you,chop,p,you.weapon_normal,&s->f,t,strength,&victim_before,&out);'), rolled)
        self.assertLess(hit.index('AW_CombatGodAttacker(&you,&you_before,&out);'), rolled)
        self.assertLess(rolled, hit.index('AW_LevelupUse(you.weapon?you.weapon_skill:AW_SK_MARKSMAN,0,1);'))
        self.assertEqual(hit.count('shot_stray(p,t,strength);return;'), 5)  # every stop without a roll is seen
        self.assertNotIn('{shots_missed++;return;}', hit)
        self.assertIn('if(AW_Vanished(p)){shots_missed++;vanish_blows++;return;}', hit)   # vanish: never seen, never logged
        stray = self.body(combat, 'static void shot_stray(edict_t *p,edict_t *t,float strength) {')
        self.assertIn('shots_missed++;', stray)
        self.assertIn('if(aw_combat_shot_seen)aw_combat_shot_seen(p,t && !t->free?t:NULL,2,strength,NULL,NULL,NULL);', stray)
        gym = code('aw_gym.c')
        self.assertIn('extern void (*aw_combat_shot_seen)(', gym)
        start = self.body(gym, 'static void shoot_start(')
        self.assertIn('if(busy())', start)                                      # one station at a time
        # GYM-SHOOT-RANGED-WEAPON-UNSEEN-74: the weapon in hand by the game's own ranged test and the right hand's item,
        # never the fight's sheet (which held melee weapons only, so every bow, crossbow and thrown weapon was refused)
        self.assertIn('if(!(hand=shoot_hand())){', start)
        self.assertIn('shoot_kind[hand-10]', start)
        self.assertNotIn('AW_CombatPlayerSheet(', start)
        self.assertNotIn('me.weapon', start)
        hand = self.body(gym, 'static int shoot_hand(void){')
        self.assertIn('!aw_combat_player_ranged || !aw_combat_player_ranged()', hand)   # what the attack key asks
        self.assertIn('AW_InventoryEquippedItem(AW_SLOT_RIGHT,&it)', hand)
        self.assertIn('!AW_INV_RANGED(it.weapon))return 0;', hand)
        strike = self.body(combat, 'static void player_strike(edict_t *p) {')
        self.assertIn('if(aw_combat_player_ranged && aw_combat_player_ranged()){player_shoot(p);return;}', strike)
        # and the fight's sheet takes the right hand's ranged weapon too (tests/aga_ammo_slot_test.c reads it)
        sheet = self.body(code('aw_inventory.c'), 'static void inv_combat(aw_fighter_t *sheet){')
        self.assertIn('item.weapon>=1 && item.weapon<=12 && item.weapon_skill>=0 && item.weapon_skill<27', sheet)
        self.assertIn('if(item.weapon!=12){', sheet)                           # a thrown weapon keeps no condition
        self.assertIn('!aw_combat_player_round(chop,&enchanted,&count) || count<1', start)   # a round to shoot
        self.assertIn('ring_start(RG_STRIKE,want,1);', start)                  # the strike ring with shots
        self.assertLess(start.index('AW_CombatEquipmentStore();'), start.index('why=shoot_wear(10+k,&snd);'))
        self.assertLess(start.index('why=shoot_wear(10+k,&snd);'), start.index('AW_CombatEquipmentChanged();sounds_play(&snd);'))
        wear = self.body(gym, 'static const char *shoot_wear(')
        self.assertIn('mk.skill=AW_SK_MARKSMAN;mk.source=AW_GK_WEAPONS;', wear)   # the marksman kit's own rule
        self.assertIn('ammo=AW_GymKitAmmo(weapon)', wear)                      # a bow's arrows, a crossbow's bolts
        self.assertIn('return wear(rows[j].id,snd);', wear)                    # by the game's equip rule, with its sound
        self.assertIn('rg.shoot=shoot!=0;', self.body(gym, 'static void ring_start('))
        seen = self.body(gym, 'static void on_shot(')
        self.assertIn('log_line("shot,%lu,%.4f,%s,%s,%d,%d,%.3f,%s,%d,%d,%s,%.3f,%d,%d,%.1f,%.1f\\n"', seen)
        self.assertIn('if(rg.pressed){Cbuf_AddText("-attack\\n");rg.pressed=0;}', seen)   # let go at the release
        for never in ('AW_LevelupUse(', 'ring_end(', 'ring_reset(', 'AW_CombatHurt', 'AW_CombatActorEnd('):
            self.assertNotIn(never, seen, never)                               # nothing decided, nothing ended inside
        self.assertNotRegex(seen, r'(out|v|a|t)->\w+(\.\w+|\[\w+\])*\s*([-+*/]?=[^=]|\+\+|--)')   # the shot's own data read only
        frame = self.body(gym, 'static void ring_frame(')
        self.assertIn('if(rg.shoot && rg.stalls>=3){ring_end(', frame)         # the ends come from the frame
        self.assertLess(frame.index('if(rg.flying){'), frame.index('if(rg.pressed){'))
        end = self.body(gym, 'static void ring_end(')
        self.assertIn('"shoot, %d of %d shots, %d hits, %d missed, %d stopped short, %d lost, %lu Marksman uses, "', end)
        self.assertTrue(ref.SHOT_END.match('shoot, 10 of 10 shots, 6 hits, 4 missed, 1 stopped short, 0 lost, 6 Marksman '
                                           'uses, 1 other skill uses, 0 partner resets (done)'))
        self.assertIn('aw_combat_shot_seen=listen?on_shot:NULL;', self.body(gym, 'static void arm(void){'))
        self.assertIn('s[10]=rg.shoot;', self.body(gym, 'static unsigned long gym_digest(void){'))
        self.assertIn('memset(&rg,0,sizeof(rg));', self.body(gym, 'static void gym_reset(int new_game){'))   # its new state
        self.assertIn('if(!Q_strcasecmp(w,"shoot")){', gym)
        self.assertIn('# columns,shot,seq,hours,mode,event,weapon,skill,strength,target,chance,roll,outcome,damage,'
                      'critical,"\n             "no_effect,health,fatigue', gym)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|gym shoot|aw_gym|', catalogue)
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        for words in ('## The shooting line', '`dbg gym shoot [SHOTS] [bow|crossbow|thrown]`', '`shot` rows'):
            self.assertIn(words, doc)
        self.assertNotIn('has no station yet', doc)
        self.assertIn('`dbg gym shoot', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))

    def test_the_shooting_line_shoots_the_partner_put_back_after_a_kill(self):
        # GYM-SHOOT-PARTNER-RESET-SHOTS-STOP-SHORT-74: in play (v0.0.74-dev4; the gym, interior, base game, at the ring:
        # local -60 80 16, facing E 090, tilt 33) the bow line's first arrow killed the mudcrab, the new one's fight was
        # started in the next frame, and the next three arrows stopped short: 1 of 10 shots. The cause, in the game's own
        # code: a spawned actor has no box and is not solid until its first think a tenth of a second later (world.qc
        # aw_npc, then aw_npc_floor), and a fight holds the actor's think until it ends (aw_combat.c AW_CombatEngage keeps
        # it, release gives it back). A fight now runs that first think before it holds it (aw_actors.c Stand, through the
        # combat layer's hook; proven natively in tests/aga_actors_test.c firstthink and tests/aga_combat_test.c). The
        # gym's put-back is the strike role's, unchanged: the new partner's fight starts in the next frame.
        qc = (ROOT / 'engine/aga/qc/world.qc').read_text(encoding='utf-8')
        npc = qc[qc.index('void() aw_npc = {'):]
        npc = npc[:npc.index('};')]
        self.assertIn('self.solid = 0;', npc)
        self.assertIn("setsize(self,'0 0 0','0 0 0');", npc)
        self.assertIn('self.think = aw_npc_floor;', npc)
        self.assertIn('self.nextthink = time + 0.1;', npc)
        floor = qc[qc.index('void() aw_npc_floor = {'):]
        self.assertIn('self.solid = 3;', floor[:floor.index('};')])
        combat = code('aw_combat.c')
        engage = self.body(combat, 'int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {')
        stand = 'if(!s && !engage_dead && aw_combat_actor_stand)aw_combat_actor_stand(e);'
        hold = 's->think=e->v.think;s->nextthink=e->v.nextthink;e->v.nextthink=0;'
        self.assertIn(hold, engage)
        self.assertLess(engage.index('if(!s && placed_dead(e))return 0;'), engage.index(stand))   # after its refusals
        self.assertLess(engage.index(stand), engage.index(hold))                 # before its think is held
        self.assertIn('alive->v.think=s->think;', self.body(combat, 'static void release(slot_t *s) {'))
        actors = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_actors.c').read_text(encoding='latin-1'), flags=re.S)
        self.assertIn('aw_combat_actor_stand = Stand;', self.body(actors, 'void AW_ActorsInit (void)\n{'))
        stood = self.body(actors, 'static void Stand (edict_t *e)\n{')
        for words in ('e->v.solid != SOLID_NOT || e->v.nextthink <= 0 || !e->v.think', 'ED_FindFunction ("aw_npc_floor")',
                      'e->v.think != first - pr_functions', 'PR_ExecuteProgram (e->v.think);',
                      'pr_global_struct->self = self;'):
            self.assertIn(words, stood)
        self.assertNotIn('aw_combat_actor_stand', (SRC / 'aw_combat.h').read_text(encoding='latin-1'))   # the stage's key
        gym = code('aw_gym.c')
        frame = self.body(gym, 'static void ring_frame(')
        back = frame[frame.index('if(!rg.partner){'):]
        back = back[:back.index('return;\n    }')]
        self.assertLess(back.index('rg.partner=NUM_FOR_EDICT(e);'), back.index('ring_engage(e,why,sizeof(why))'))
        self.assertLess(back.index('ring_engage(e,why,sizeof(why))'), back.index('ring_place(p,e);ring_aim(1);'))
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        self.assertIn('A partner killed by a shot is put back', doc)
        self.assertIn('local -60 80 16, facing east 090', doc)
        self.assertIn('runs that first think before it holds it', (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8'))

    def test_the_shooting_line_names_its_marksman_uses_apart(self):
        # STATS-GYM-73: the shooting line's end counted every ring skill use in one number, a blow of the partner's on the
        # player's armour too (v0.0.74-dev4, the bow line: 1 hit and 2 skill uses), so the check that Marksman's uses are
        # the hits failed on a line that trained right. The end names the Marksman uses apart from the other skill uses.
        gym = code('aw_gym.c')
        use = self.body(gym, 'static void on_use(')
        self.assertIn('if(rg.shoot && sk==AW_SK_MARKSMAN)rg.marksman++;', use)
        self.assertLess(use.index('rg.uses++;'), use.index('rg.marksman++;'))  # inside the ring's own use 0 test
        end = self.body(gym, 'static void ring_end(')
        self.assertIn('"%lu other skill uses, %d partner resets (%s)"', end)
        self.assertIn('rg.marksman,rg.uses-rg.marksman,rg.resets,why', end)
        self.assertIn('char d[256];', end)
        longest = max(re.findall(r'ring_end\("([^"]*)"\)', gym), key=len)   # the longest end: whole in the line
        line = ('shoot, 1000 of 1000 shots, 1000 hits, 1000 missed, 1000 stopped short, 1000 lost, 99999 Marksman uses, '
                '99999 other skill uses, 21 partner resets (%s)' % longest)
        self.assertLess(len(line), 256, line)
        told = ref.SHOT_END.match('shoot, 1 of 10 shots, 1 hits, 0 missed, 3 stopped short, 0 lost, 1 Marksman uses, 1 '
                                  'other skill uses, 1 partner resets (done)')
        self.assertEqual((told['marksman'], told['other'], told['every']), ('1', '1', None))
        old = ref.SHOT_END.match('shoot, 1 of 10 shots, 1 hits, 0 missed, 3 stopped short, 0 lost, 2 skill uses, 1 partner '
                                 'resets (done)')
        self.assertEqual((old['marksman'], old['every']), (None, '2'))        # a log of v0.0.74-dev4 still reads
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        self.assertIn('the Marksman uses apart from the other skill uses', doc)

    def test_a_fight_begun_during_a_swing_strikes_it_once(self):
        # GYM-SHOOT-LINE-END-EXTRA-SHOT-74, PLAYER-FIRST-BLOW-STRUCK-TWICE-74: in play (v0.0.74-dev4; the gym at the ring,
        # local -60 70 16, facing E 072, tilt 31) each shooting line's end let the partner go, its fight began again on
        # sight, and one more arrow left at no draw, not counted: a new encounter set the punch watch back while the swing
        # still played, so the same swing was struck again. Proven natively in tests/aga_combat_test.c
        # (test_combat.CombatNativeTests, its GYM-SHOOT-LINE-END-EXTRA-SHOT-74 block: one round for one draw, one blow for
        # the first punch that starts a fight; two each on the code before)
        combat = code('aw_combat.c')
        self.assertNotIn('punch_started', self.body(combat, 'static void begin_encounter(void) {'))
        watch = self.body(combat, 'static void watch_punch(edict_t *p) {')
        self.assertIn('if(state!=3){punch_started=-1;return;}', watch)        # a swing ends with the hands' punch only
        fixture = (ROOT / 'tests/aga_combat_test.c').read_text(encoding='utf-8')
        block = fixture[fixture.index('/* GYM-SHOOT-LINE-END-EXTRA-SHOT-74'):]
        block = block[:block.index('/* PLAYER-SHOT-RELEASE-AT-SWING-HIT-70')]
        self.assertIn('assert(AW_CombatEngage(resident,&b,NULL) && AW_CombatHostiles()==1);      /* on sight again', block)
        self.assertIn('assert(rounds_spent==1);', block)
        self.assertIn('assert(AW_CombatFighter(resident) && swings==1);', block)
        self.assertIn('One swing strikes once', (ROOT / 'docs/COMBAT.md').read_text(encoding='utf-8'))
        self.assertIn('no further shot leaves', (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8'))

    def test_the_arrival_keeps_the_health_he_came_with(self):
        # the health recorded on the way in is the one the first gym frame reads: the arrival sets the entity and the
        # sheet to it after the scene's spawn has set the sheet's health or its maximum (a map without a door)
        gym = code('aw_gym.c')
        enter = gym[gym.index('static void enter('):]
        self.assertIn('entry_health=p->v.health;', enter[:enter.index('\n}\n')])
        spawn = gym[gym.index('static void gym_spawn('):]
        spawn = spawn[:spawn.index('\n}\n')]
        arrival = spawn[spawn.index('if(!strcmp(sv.name,AW_GYM_MAP)){'):]
        arrival = arrival[:arrival.index('return;')]
        self.assertIn('if(entry_health>0){p->v.health=entry_health;if(aw_character.valid)aw_character.current[0]='
                      'entry_health;}', arrival)
        self.assertLess(arrival.index('p->v.health=entry_health;'), arrival.index('state_row("arrive");'))
        scene = code('aw_scene.c')
        self.assertLess(scene.index('p->v.health=aw_character.current[0]>0 && aw_character.current[0]<='),
                        scene.index('if(aw_gym_spawn)aw_gym_spawn(p);'))

    def test_a_spawn_in_the_gym_runs_no_script_and_goes_on_leaving(self):
        # GYM-SPAWN-ANY-ACTOR-73: dbg spawn's own path, told to the gym before the record's script attaches
        host = code('aw_mwhost.c')
        self.assertIn('int (*aw_spawn_seen)(const char *id,uint32_t key,edict_t *e,int full);', host)
        spawn = self.body(host, 'int AW_MwscriptSpawn(const char *id,int full)')
        told = spawn.index('script_off=aw_spawn_seen && !aw_spawn_seen(id,key,e,full);')
        self.assertLess(spawn.index('e=out && AW_ActorsPlaceRow('), told)            # the entity exists when told
        self.assertLess(told, spawn.index('if(full && script_off)how=", its script off (the stats gym)";'))
        self.assertLess(spawn.index('if(full && script_off)'), spawn.index('else if(full){'))
        self.assertLess(spawn.index('else if(full){'), spawn.index('attach_script(key,script,'))   # off: never attached
        gym = code('aw_gym.c')
        seen = self.body(gym, 'static int spawn_seen(')
        self.assertIn('if(!AW_GymActive())return 1;', seen)                          # outside the gym: as ever
        self.assertIn('log_event("spawn",d);', seen)
        self.assertTrue(seen.rstrip().endswith('return 0;'))                          # in the gym: the script off
        word = self.body(gym, 'static void spawn_command(')
        self.assertIn('if(!AW_GymActive() || !p)', word)
        self.assertLess(word.index('put_player(p,AW_GYM_RING_X,AW_GYM_RING_Y,AW_GYM_RING_Z,0,0);'),
                        word.index('AW_SpawnCommand(argc>=3?Cmd_Argv(2):NULL,argc>=4?Cmd_Argv(3):NULL);'))
        self.assertIn('if(!Q_strcasecmp(w,"spawn")){spawn_command(argc);return;}', gym)
        out = self.body(gym, 'static void spawned_out(')
        self.assertIn('if(!spawned_here || !AW_GymActive())return;', out)          # only on the gym's own map
        self.assertIn('AW_MwscriptDespawnAll();', out)
        leave = self.body(gym, 'static void leave(')
        self.assertLess(leave.index('spawned_out();'), leave.index('clean("leave");'))
        for head in ('static void session_end(', 'static void gym_reset('):
            self.assertIn('spawned_here=0;', self.body(gym, head), head)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|gym spawn|aw_gym|[ID [model]] in the stats gym:', catalogue)
        self.assertIn('`dbg gym spawn [ID [model]]`', (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8'))

    def test_the_room_matches_the_engine(self):
        from build_gym import BOX, BOX_REF, CAST_SPOT, HALF_X, HALF_Y, JUMP_SPOT, RING, RUN_LANE, SPAWN_AHEAD, STATION
        header = (SRC / 'aw_gym.h').read_text(encoding='latin-1')
        for axis, value in zip('XYZ', RING):
            self.assertRegex(header, r'#define AW_GYM_RING_%s \(?%d\)?\n' % (axis, value))
        for name, value in (('RUN_START_X', RUN_LANE[0][0]), ('RUN_END_X', RUN_LANE[1][0]), ('RUN_Y', RUN_LANE[0][1]),
                            ('JUMP_X', JUMP_SPOT[0]), ('JUMP_Y', JUMP_SPOT[1])):
            self.assertRegex(header, r'#define AW_GYM_%s \(?%d\)?\n' % (name, value))
        # the run lane and the jump spot: inside the room, clear of the box, the ring and each other
        self.assertEqual(RUN_LANE[0][1], RUN_LANE[1][1])
        for name, value in (('CAST_X', CAST_SPOT[0]), ('CAST_Y', CAST_SPOT[1])):
            self.assertRegex(header, r'#define AW_GYM_%s \(?%d\)?\n' % (name, value))
        for x, y in (RUN_LANE[0], RUN_LANE[1], JUMP_SPOT, CAST_SPOT):
            self.assertLess(abs(x) + 24, HALF_X)
            self.assertLess(abs(y) + 24, HALF_Y)
        self.assertGreater(abs(RUN_LANE[0][1]) - 16, BOX[1][1] + 16)               # the lane passes the box
        self.assertGreater(math.hypot(JUMP_SPOT[0] - RING[0] - SPAWN_AHEAD, JUMP_SPOT[1] - RING[1]), 60)
        # GYM-FALL-STATION-74: the fall spot under the shaft, the standing player (16 either side) inside its opening;
        # clear of the box, the ring's two, the jump spot and the run lane; the highest drop's top under the cap, and
        # the highest drop over the knockdown height at Acrobatics 100 and full fatigue by the masters' settings
        from build_gym import FALL_SHAFT, FALL_SPOT, FALL_TOP, HEIGHT
        for name, value in (('FALL_X', FALL_SPOT[0]), ('FALL_Y', FALL_SPOT[1]), ('FALL_TOP', FALL_TOP)):
            self.assertRegex(header, r'#define AW_GYM_%s \(?%d\)?\n' % (name, value))
        (sx0, sy0), (sx1, sy1) = FALL_SHAFT
        self.assertTrue(sx0 <= FALL_SPOT[0] - 16 and FALL_SPOT[0] + 16 <= sx1, FALL_SHAFT)
        self.assertTrue(sy0 <= FALL_SPOT[1] - 16 and FALL_SPOT[1] + 16 <= sy1, FALL_SHAFT)
        self.assertTrue(-HALF_X <= sx0 < sx1 <= HALF_X and -HALF_Y <= sy0 < sy1 <= HALF_Y)
        for x, y in (RING[:2], (RING[0] + SPAWN_AHEAD, RING[1]), JUMP_SPOT, CAST_SPOT, STATION[:2]):
            self.assertGreater(math.hypot(FALL_SPOT[0] - x, FALL_SPOT[1] - y), 56, (x, y))
        self.assertGreater(FALL_SPOT[1] - 16, RUN_LANE[0][1] + 16)
        self.assertGreater(FALL_SPOT[1] - 16, BOX[1][1])
        fall_max = int(re.search(r'#define AW_GYM_FALL_MAX (\d+)', header)[1])
        self.assertLess(fall_max * 0.25 + STATION[2] + 17, FALL_TOP)            # the origin 17 over the feet, the top 17
        self.assertLess(FALL_TOP + 16, 4096)                                    # in the map's coordinates
        self.assertGreater(FALL_TOP, HEIGHT)
        acrobatics, gmst = 100, FALL_VALUES
        knock = gmst['fFallDamageDistanceMin'] + 1.5 * acrobatics + (acrobatics * 1.25 / (
            gmst['fFallAcroBase'] + gmst['fFallAcroMult'] * (100 - acrobatics)) - gmst['fFallDistanceBase']) / \
            gmst['fFallDistanceMult']
        self.assertGreater(fall_max, knock)                                     # about 7,693: every band fits
        # the one spawned at the ring stands inside the room, clear of the Security room's box and its station
        self.assertIn('#define SPAWN_DISTANCE (%d*0.25f)' % (SPAWN_AHEAD * 4), code('aw_mwhost.c'))
        ahead = (RING[0] + SPAWN_AHEAD, RING[1])
        for x, y in (RING[:2], ahead):
            self.assertLess(abs(x) + 24, HALF_X)
            self.assertLess(abs(y) + 24, HALF_Y)
            self.assertGreater(abs(y - BOX[1][1]), 40)
            self.assertGreater(math.hypot(x - STATION[0], y - STATION[1]), 40)
        self.assertIn('#define AW_GYM_BOX_REF %du' % BOX_REF, header)
        centre = [(BOX[0][i] + BOX[1][i]) // 2 for i in range(3)]
        for axis, value in zip('XYZ', centre):
            self.assertRegex(header, r'#define AW_GYM_BOX_%s \(?%d\)?\n' % (axis, value))
        for axis, value in zip('XYZ', STATION):
            self.assertRegex(header, r'#define AW_GYM_STATION_%s \(?%d\)?\n' % (axis, value))
        self.assertEqual(float(BOX_REF), BOX_REF)
        self.assertLess(BOX_REF, 1 << 24)                                     # exact as an entity field
        self.assertGreaterEqual(BOX_REF, 3 << 22)                             # above every master's references
        build = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertLess(build.index('build_lighttest('), build.index('build_gym('))
        self.assertIn("'stats_gym':gym_report", build)
        self.assertIn("('torchtest', 'lighttest', 'gym')", build)
        self.assertIn('!strcmp(sv.name,"gym")', code('aw_scene.c'))          # a room, as the other test rooms

    def test_no_engine_header_includes_the_gym(self):
        # the CHIM world's stage keys follow the include closure of the engine files their readers name
        # (tools/build_cache.py C_HEADER_READERS; chim/chim_world.c): the headers the gym added to or changed are
        # included by .c files only
        for path in SRC.rglob('*.h'):
            for header in ('"aw_gym.h"', '"aw_security.h"', '"aw_gym_kits.h"', '"aw_gym_rules.h"'):
                self.assertNotIn(header, path.read_text(encoding='latin-1'), path.name)
        users = sorted(p.name for p in SRC.rglob('*.c') if '"aw_gym.h"' in p.read_text(encoding='latin-1'))
        self.assertEqual(users, ['aw_debug.c', 'aw_gym.c'])
        users = sorted(p.name for p in SRC.rglob('*.c') if '"aw_gym_kits.h"' in p.read_text(encoding='latin-1'))
        self.assertEqual(users, ['aw_gym.c', 'aw_gym_kits.c'])
        users = sorted(p.name for p in SRC.rglob('*.c') if '"aw_gym_rules.h"' in p.read_text(encoding='latin-1'))
        self.assertEqual(users, ['aw_gym.c', 'aw_gym_rules.c'])

    def test_the_spar_is_a_free_fight_through_the_games_own_combat(self):
        # GYM-MENU-SPAR-PICKER-75: nobody held, the partner's own fight on sight or by StartCombat's own path, a round
        # ended by the line and the next one stood up by a new spawn and dbg restorestats' path, never a health written
        gym = code('aw_gym.c')
        self.assertIn('if(!Q_strcasecmp(w,"spar")){spar_command(argc);return;}', gym)
        role = self.body(gym, 'static int ring_role(')
        self.assertIn('!rg.spar', role)                                         # nobody held in a spar
        frame = self.body(gym, 'static void ring_frame(')
        self.assertIn('if(rg.spar){spar_frame();return;}', frame)
        self.assertNotIn('+attack', frame[:frame.index('if(rg.spar){spar_frame();return;}')])   # no key pressed first
        end = self.body(gym, 'static void ring_end(')
        self.assertLess(end.index('if(rg.spar){spar_end(why);return;}'), end.index('rg.on=0;arm();'))
        start = self.body(gym, 'static void spar_start(')
        self.assertIn('if(busy())', start)                                      # one station at a time
        self.assertLess(start.index('AW_SpawnCommand(id,NULL);'), start.index('rg.spar=1;'))
        self.assertIn('rg.stance=AW_SpawnStanceOf(id);', start)                 # dbg spawn's stance, its one rule
        self.assertIn('log_event("spar start",d);', start)
        sparring = self.body(gym, 'static void spar_frame(void){')
        order = sparring.index('AW_MwscriptStartCombat(e,"the stats gym\'s spar")')
        self.assertLess(sparring.index('}else if(!rg.ordered && sv.time>=rg.order_at){'), order)
        self.assertIn('rg.order_at=sv.time+(rg.stance==AW_SPAWN_STANCE_HOSTILE?SPAR_SIGHT:0);',
                      self.body(gym, 'static void spar_round('))
        self.assertIn('AW_GymSparDown(spar_you(),spar_you_max(),rg.it_health,rg.it_max,AW_ActorIsDead(e),rg.length.death)',
                      sparring)
        self.assertIn('AW_GymSparOver(&rg.length,sv.time-rg.began,rg.rounds)', sparring)
        rounds = self.body(gym, 'static void spar_round_end(')
        self.assertIn('log_event("round",d);', rounds)
        self.assertLess(rounds.index('AW_MwscriptStopCombat(e);'), rounds.index('partner_anew();'))
        self.assertIn('Cbuf_AddText("aw_levelup restore\\n");', rounds)         # dbg restorestats' own path
        self.assertIn('if(!Q_strcasecmp((char *)w,"restore"))AW_LevelupRestore(&aw_character);', code('aw_levelup.c'))
        finish = self.body(gym, 'static void spar_end(const char *why){')
        self.assertLess(finish.index('rg.on=0;arm();'), finish.index('AW_MwscriptStopCombat(e);'))
        self.assertIn('log_event("spar end",d);', finish)
        self.assertIn('AW_MwscriptDespawnAll();', finish)                       # a hostile one would fight on
        # never a health written: the partner's is read (its sheet or AW_ActorHealth), the player's given back by the path
        for head in ('static void spar_start(', 'static void spar_end(const char *why){', 'static void spar_round(',
                     'static void spar_round_end(', 'static void spar_frame(void){'):
            self.assertNotRegex(self.body(gym, head), r'(->|\.)(health|health_max|fatigue)\s*=[^=]', head)
        self.assertEqual(self.body(gym, 'static float spar_you(').count('v.health'), 1)
        on_blow = self.body(gym, 'static void on_blow(')
        self.assertLess(on_blow.index('if(rg.spar){'), on_blow.index('ours='))  # counted, never pressed or released
        # StartCombat from code: the script function's own order and fight; StopCombat's own end
        host = code('aw_mwhost.c')
        begin = self.body(host, 'int AW_MwscriptStartCombat(edict_t *e,const char *cause)')
        self.assertIn('ok=fight_order(a,e,NULL,NULL);', begin)
        self.assertIn('AW_CombatEngageCause(cause);', begin)
        self.assertIn('(a->flags&AWL_DEAD)', begin)
        stop = self.body(host, 'void AW_MwscriptStopCombat(edict_t *e)')
        self.assertIn('AW_ActorOrder(a,0);', stop)
        self.assertIn('aw_mwscript_combat_end(e);combat_stops++;', stop)
        # New Game: the spar's asked length and the menu's box put back, and in the digest
        reset = self.body(gym, 'static void gym_reset(')
        self.assertIn('memset(&spar_asked,0,sizeof(spar_asked));length_skill=-1;', reset)
        digest = self.body(gym, 'static unsigned long gym_digest(')
        self.assertIn('s[11]=rg.spar;s[12]=length_skill;', digest)
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|gym spar|aw_gym|', catalogue)
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        for words in ('## Sparring', '`dbg gym spar [ID] [SECONDS] [rounds R] [death]`', '`spar start`', '`round`',
                      '`spar end`', 'Hostile', 'Not hostile'):
            self.assertIn(words, doc)

    def test_the_menu_asks_how_many_after_enter(self):
        # GYM-MENU-SPAR-PICKER-75: Enter on a skill moves the player to its station as before, then a box of its own asks
        # how many or how long; its choice runs the station's own console words, printed as they run; Escape starts
        # nothing; its labels are made into one buffer as the box asks, nothing held
        gym = code('aw_gym.c')
        chosen = self.body(gym, 'static void menu_chosen(')
        self.assertLess(chosen.index('log_event("menu",d);'), chosen.index('Cbuf_AddText("aw_gym menu count\\n");'))
        self.assertIn('if(AW_GymLengthKinds(st,row,kinds)>0){length_skill=row;', chosen)
        self.assertIn('if(Cmd_Argc()>=3){menu_next(Cmd_Argv(2));return;}', self.body(gym, 'static void menu_command('))
        step = self.body(gym, 'static void menu_next(const char *w){')
        self.assertIn('s.count=length_count*AW_GYM_LEN_ROWS;', step)
        self.assertNotIn('s.closed', step)                                      # Escape: nothing runs
        run = self.body(gym, 'static void length_run(')
        self.assertLess(run.index('Con_Printf("Gym: %s\\n",words);'), run.index('Cbuf_AddText(line);'))
        self.assertIn('log_event("menu length",d);', run)
        chose = self.body(gym, 'static void length_chosen(')
        self.assertIn('AW_GymLengthWords(length_skill,length_kind,c,0,length_words,sizeof(length_words))', chose)
        self.assertLess(chose.index('AW_GymLengthNeedsPartner(length_kind) && !partner()'), chose.index('length_run('))
        self.assertIn('AW_GymLengthLabel(length_kinds[k],c,s,sizeof(s))', self.body(gym, 'static const char *length_label('))
        self.assertNotIn('AW_TryMalloc', gym[gym.index('static int length_kinds['):gym.index('static void workout_end(')])
        doc = (ROOT / 'docs/STATS_GYM.md').read_text(encoding='utf-8')
        menu = doc[doc.index('## The menu'):]
        menu = menu[:menu.index('\n## ', 4)]
        for words in ('how many', 'Escape', '`dbg gym run 20`'):
            self.assertIn(words, menu)


@unittest.skipIf(os.name == 'nt', 'compiler checks run in Linux Docker')
@unittest.skipUnless(TOOLS and all((TOOLS / name).is_file() for name in ('qbsp', 'vis', 'light')),
                     'set ERICW_BIN to the cached BSP tools')
class Room(unittest.TestCase):
    @staticmethod
    def contents(data, hull, point):
        """The world model's contents at POINT in HULL (BSP29: hull 0 through the nodes and leafs, a clip hull through
        its clip nodes), as the engine's point contents walks them: -1 empty, -2 solid."""
        import struct
        head = struct.unpack_from('<4i', data[14], 36)[hull]

        def side(planenum):
            nx, ny, nz, dist = struct.unpack_from('<4f', data[1], planenum * 20)
            return nx * point[0] + ny * point[1] + nz * point[2] - dist >= 0
        num = head
        if hull == 0:
            while num >= 0:
                planenum, front, back = struct.unpack_from('<i2h', data[5], num * 24)
                num = front if side(planenum) else back
            return struct.unpack_from('<i', data[10], (-num - 1) * 28)[0]
        while num >= 0:
            planenum, front, back = struct.unpack_from('<i2h', data[9], num * 8)
            num = front if side(planenum) else back
        return num

    def test_compiled_lit_room_with_its_box(self):
        from build_gym import BOX_REF, build, validate
        from player_hull import lumps, pack_lumps
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            palette = root / 'palette.lmp'
            palette.write_bytes(bytes(v for i in range(256) for v in (i, i, i)))
            output = root / 'id1/maps/gym.bsp'
            report = build(palette, output, root / 'work', *(TOOLS / name for name in ('qbsp', 'vis', 'light')))
            data = lumps(output.read_bytes())
            self.assertTrue(data[8] and any(data[8]))                       # lit
            self.assertEqual(len(data[14]) // 64, 2)                         # the world and the box
            # GYM-FALL-STATION-74: the shaft is open in the compiled map: the standing player's hull (hull 1) fits at the
            # fall spot from the floor to the highest drop, its walls and cap close it (the player's box against them in
            # hull 1, the walls and the space beyond them solid in hull 0)
            from build_gym import FALL_SHAFT, FALL_SPOT, FALL_TOP, HEIGHT, STATION
            header = (SRC / 'aw_gym.h').read_text(encoding='latin-1')
            top = STATION[2] + int(re.search(r'#define AW_GYM_FALL_MAX (\d+)', header)[1]) * 0.25
            for z in (STATION[2], HEIGHT, (HEIGHT + top) / 2, top):
                self.assertEqual(self.contents(data, 1, (FALL_SPOT[0], FALL_SPOT[1], z)), -1, z)   # empty
                self.assertEqual(self.contents(data, 0, (FALL_SPOT[0], FALL_SPOT[1], z)), -1, z)
            middle = (HEIGHT + top) / 2
            self.assertEqual(self.contents(data, 1, (FALL_SHAFT[1][0] - 2, FALL_SPOT[1], middle)), -2)
            self.assertEqual(self.contents(data, 1, (FALL_SPOT[0], FALL_SPOT[1], FALL_TOP - 8)), -2)
            self.assertEqual(self.contents(data, 0, (FALL_SHAFT[1][0] + 40, FALL_SPOT[1], middle)), -2)
            self.assertEqual(self.contents(data, 0, (FALL_SPOT[0], FALL_SPOT[1], FALL_TOP + 40)), -2)
            self.assertEqual(self.contents(data, 0, (FALL_SPOT[0] - 80, FALL_SPOT[1], HEIGHT + 8)), -2)   # the ceiling
            self.assertEqual(report['fall_top'], FALL_TOP)
            self.assertIn(b'"aw_ref" "%d"' % BOX_REF, bytes(data[0]))
            self.assertEqual(report['box_reference'], BOX_REF)
            data[8] = bytearray(len(data[8]))
            with self.assertRaisesRegex(ValueError, 'must be lit'):
                validate(pack_lumps(data))


if __name__ == '__main__':
    unittest.main()
