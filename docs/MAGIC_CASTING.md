# The casting tracker

_Last updated with AmiWind v0.0.74-dev8 (16 December 2026)._

<!-- contents start -->
## Contents

- [The results](#the-results)
- [What a try reads](#what-a-try-reads)
- [The batches](#the-batches)
- [The ledger](#the-ledger)
- [Commands](#commands)

<!-- contents end -->

The casting tracker checks every spell, power and scroll of the three masters (924 spells, 20 powers and 134
scrolls) against what its effects should do. It is checked in automated runs of the game in the
[stats gym](STATS_GYM.md), never by hand. Each run reads what the game shows before, during and after a cast. A tool
turns the run's console log into one sealed row per try, and the pages below are generated from those rows.

- The results: [scrolls](magic-casting/scrolls.md), [spells](magic-casting/spells.md),
  [powers](magic-casting/powers.md), and by school: [Alteration](magic-casting/school-alteration.md),
  [Conjuration](magic-casting/school-conjuration.md), [Destruction](magic-casting/school-destruction.md),
  [Illusion](magic-casting/school-illusion.md), [Mysticism](magic-casting/school-mysticism.md),
  [Restoration](magic-casting/school-restoration.md).
- The effect table ([Magic effects](MAGIC_EFFECTS.md), `docs/magic-parity.json`) takes its "seen in play" from
  these rows: an effect that passed is a sighting, one that failed is a part known missing.

## The results

Each effect of a try gets one of three results, and the try as a whole the worst of them:

- **PASS**: everything the measure reads was read, and every number is what the original's rules give.
- **FAILED**: something was read and does not match, with the reason and the numbers.
- **NOT MEASURABLE YET**: something the measure needs was not read, or the effect has no reader yet. This is never
  a pass.

The cast's own rule is judged too:

- A scroll is used up by its cast: 1 carried before, 0 after.
- A spell pays its cost from the magicka, and a failed roll pays it too. A cast is refused when the cost is over
  the magicka.
- A power can be used once a day: a second cast at once is refused.

## What a try reads

The measures follow the original's rules as OpenMW carries them out (`apps/openmw/mwmechanics/spelleffects.cpp`,
`spellcasting.cpp`, `apps/openmw/mwworld/worldimp.cpp`). Each row names its source line.

| Effect | Read | Passes when |
| --- | --- | --- |
| Fortify, Drain, Absorb (a skill or an attribute) | the value before, during and after (`assert skill NAME`, `assert attribute NAME`) | it moves by the magnitude that landed while the effect runs, and is back after its end |
| Damage (a skill or an attribute) | the value before and after | it fell by the magnitude for each second of the effect, or to 0 |
| Fortify Health, Magicka, Fatigue | the bar's current value and maximum | the maximum rises by the magnitude (the current value too) and is back after its end |
| Fortify Maximum Magicka | the magicka maximum and Intelligence | the maximum rises by a tenth of the magnitude times Intelligence, and is back after |
| Restore Health, Magicka | the bar, lowered by 30 first | it rises by the magnitude for each second, up to the maximum |
| Restore Attribute, Restore Skill on the partner | the value before and after a helper cast that lowers it (a Damage Attribute, a Drain Skill of the game's own spells), then after the Restore | it rises by the magnitude for each second, up to what the helper took off |
| Cure Common Disease, Cure Blight Disease | the disease, given to the target first (`AddSpell`), read before and after (`GetCommonDisease`, `GetBlightDisease`) | the disease is gone after the cast; a disease that was not given leaves it not measurable |
| Damage, Drain, Absorb on the partner | the value before, during and after, and the resistance counts of `dbg cast spell` around the cast | it moves by the magnitude less the resistance the original gives the partner (its own Resist, Weakness and shield, a Nord's Resist Frost 100 and Resist Shock 50 among them); resisted in full where the original resists it in full. Never by more than the value had: only a Drain of Health, Magicka or Fatigue can take it below 0. Several effects of one cast on the same value are judged together, against the sum of what each takes after its own resistance, and share the verdict. A cast that rolled no resistance on anyone and moved nothing is a miss, not measurable |
| A harmful effect not on the partner | the resistance counts of `dbg cast spell` around the cast | resisted in full where the original resists it in full; it fails when it met the partner without being resisted in full, or was resisted in full where the original takes less; a cast that met no one is a miss, not measurable |
| Soultrap on the partner, a person | whether it is on the partner (`vori->GetEffect 58`) | never a pass: OpenMW drops it at once on a person |
| Bound items | the item count | the item is given while the effect runs and taken back at its end |
| The effects the script functions read (the resistances and weaknesses, Chameleon, Invisibility, Water Breathing, Water Walking, Swift Swim, Jump, Levitate, Shield, Silence, Blind, Paralyze, Fortify Attack, Sanctuary) | the function's answer before, during and after (`player->GetChameleon`, `GetResistFire` and so on) | never on this read alone: the function reads the magnitude on the actor, not what it does. The try fails when the answer does not rise by the magnitude that landed (a weakness lowers the resistance) or is not back after the end |
| Paralyze on the partner, for 8 seconds or more | the partner's swings at the player while it is held, in a wait of its own, and after it | no swing while it holds, and swings after it (a partner that never swings is not measurable) |
| An effect for the other kind of actor on the partner, a person: Command, Calm, Frenzy, Demoralize and Rally Creature, Turn Undead (and the Humanoid ones and Charm on a creature) | whether it is on the partner (`vori->GetEffect N`) | never a pass: OpenMW drops it at once on that kind of actor, so it fails when it stays, and is not measurable when it does not |
| Any other effect on self | the active effect list (`dbg cast spell`) | not judged yet: whether it landed and ended is written down |
| On touch or target | the gym partner's values (`vori->GetHealth`, `vori->GetChameleon`, `vori->GetEffect N`) | Fortify, Restore and the script functions' effects: as above; whether the effect is on the partner during and after |

A try whose spell was never selected (the spell is not in the build) or whose scroll was never given is not judged:
what its reads show belongs to the cast before it, or to none.

What is not read yet, and stays NOT MEASURABLE YET:

- Restore Fatigue: fatigue comes back by itself each second.
- The effects with no value to read (Cure Poison, Cure Paralyzation, Dispel, Lock and Open, Light, Night Eye, the
  detections, the summons and others). Their landing and their end are written down.
- A Restore Attribute on self: no attribute is lowered before it yet.
- The elemental shields. OpenMW and the engine add them to `GetResistFire`, `GetResistFrost` and `GetResistShock`;
  their landing is written down, and a cast that carries a shield and a resistance of the same element leaves that
  resistance not measurable.
- Sound. Its `GetCastPenalty` is minus its magnitude in OpenMW and plus it in the engine; until that is settled,
  its landing is written down.
- A harmful effect on the partner whose resistance the partner's own roll decides: an effect with no magnitude
  (Paralyze, Silence) is resisted all or nothing by that roll, so a full resist of it is not measurable unless the
  partner's Willpower and Luck were set to 0 and read back. Fatigue comes back by itself, so a loss of it is not
  judged. When several resistible effects of one cast met the partner, the counts do not tell which one was resisted.
- The end of an effect that lasts longer than 240 seconds. A round does not wait for it, and the effect is taken
  off after the read (`RemoveSpellEffects`).

## The batches

`tools/magic_casting.py` writes the sessions, one batch file at a time. A batch starts a new game, goes to the
stats gym and turns god mode off. Each round of tries then runs:

- every try's steps one after the other;
- a wait until the longest effect has ended;
- a last read of every try.

Tries share a round only when they read and change nothing in common. A batch runs about 15 minutes. The Scroll of
Icarian Flight comes first: Acrobatics +1000 for 7 seconds, and back.

| Group | Tries | Kept in the tree |
| --- | --- | --- |
| `scrolls-self-N` | the scrolls cast on self | yes, `tests/magic/batches/` |
| `scrolls-partner-N` | the scrolls with an effect on touch or target | yes |
| `spells-self-N`, `spells-partner-N` | the spells | written on demand |
| `powers-N` | the powers | written on demand |
| `retry-dev6-N` | the casts whose effect rows the v0.0.74-dev6 runs left failed once judged again, cast again on a new image | yes |

- **A spell or power try.** The spell is learnt (`dbg give spell`) and selected. Every spell of the masters is in
  the game's spell table, so each one can be given, cast and saved (since v0.0.74; before, the 286 of the 1,065
  that no character, script, trap, birthsign or starting rule names were missing). Its counts of casts, failures and
  refusals, and the magicka, are read around the cast. Every skill and attribute is at 100 first (`dbg maxstats`).
  A spell that costs more than 100 is cast in god mode, so its effects are read; its magicka and roll are not. A
  try that the round's earlier casts leave short of magicka has it topped up first (`ModCurrentMagicka`).
- **A try on touch or target.** A new gym partner is spawned first (`dbg gym spawn vori`: a peaceful person with no
  script). God mode is off for the cast only. When the original would resist an effect of the cast, the partner's
  Willpower and Luck are set to 0 and read back first, so that its roll adds nothing and the resistance is its own
  Resist, Weakness and shield (OpenMW `apps/openmw/mwmechanics/spellresistance.cpp`). Before a Restore, helper casts
  lower each value it raises.
- **The first read of the partner.** A spell's partner is first read 4 seconds after its cast (3 for the cast, 1 once
  god mode is back on), a power's 7 (its second cast) and a scroll's 1 after it is used up. An effect that lasts no
  longer is over by then, so its absence at that read says nothing. A spell or power with such an effect of 2
  seconds or more reads the partner 1 second after its cast instead, and its plan records it. The verdict then judges
  a Damage by the value before and after, and a Drain, an Absorb or a Fortify that acts once only by its end: back
  where it was, or not measurable yet when its run read it after its end (the v0.0.74-dev6 runs: the traps, Weeping
  Wound, Wounding Touch, Wild Strain, Shockbite, Viperbolt and Spider Touch were failed as never on the partner).
- **The retry batches.** `retry-dev6-N` casts the 35 spells and scrolls whose effect rows failed in the
  v0.0.74-dev6 runs once judged again: Damage Attribute, the Damage, Drain and Absorb of an actor's magicka, and the
  effects over before their first read. The tries start, like every batch, from the gym's standing place, map gym,
  Interior, local -36 0 16, facing east (090), pitch 0.

Each session runs from the Seyda Neen map at 32 MB Fast RAM with the remote console on. A script line is never over
255 characters, comments included: the generator refuses to write a batch the engine would refuse.

## The ledger

`tests/magic/casts.json` holds one row per try, written only by the tool from a run folder. A row carries:

- the cast, its kind, batch and try;
- the build, the version, the commit, the date and time;
- the place, from the run's own position line;
- the stills;
- the SHA-256 of the console log;
- each effect's result with its numbers and its source.

The seal is the SHA-256 of the row without it. `tools/magic_casting.py check` refuses:

- a row whose seal does not hold;
- a result that does not follow from its parts;
- the same try twice;
- a file not in the form the tool writes.

A run in which no step of a batch ran (a script the engine refused) is no try, and nothing is written from it. Nor
is any try that a stopped run never reached.

## Commands

Run inside the project containers:

| Command | What it does |
| --- | --- |
| `tools/magic_casting.py catalog --data-files DIR` | the catalog of every spell, power and scroll from the game's data, `config/magic-casting-catalog.json` |
| `tools/magic_casting.py measures` | every effect's measure and its source |
| `tools/magic_casting.py batches` | the plan: every batch, its tries and its expected time |
| `tools/magic_casting.py batch NAME [--out FILE]` | one batch's session file |
| `tools/magic_casting.py write` | the batch files kept in the tree |
| `tools/magic_casting.py verdict RUN` | the verdict of a run folder, without writing anything |
| `tools/magic_casting.py try RUN --version V --commit C` | the run's tries sealed into the ledger, and the pages rendered |
| `tools/magic_casting.py rejudge RUN` | a sealed run judged again from its own folder by today's verdict: its rows sealed anew in their places, with their own version, commit and date |
| `tools/magic_casting.py render` | the pages from the ledger |
| `tools/magic_casting.py check` | the catalog, the batch files, the ledger and the pages |
