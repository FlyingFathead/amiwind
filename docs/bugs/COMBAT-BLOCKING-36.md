# COMBAT-BLOCKING-36: Requested: blocking in combat - NPCs block by their Block skill with a block animation, the player blocks with the right mouse button

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.39-rc2 at 2026-10-14 (time not recorded): Maintainer repeats missing block presentation in both views. Eligible shield control guards but shows fists/Guard HUD and low third-person arms. Original shield eligibility preserved.
- Reported with v0.0.40-dev1 at 2026-10-14 (time not recorded): Target FPU gate recurrence in block orientation; safe-math repair and focused pose checks pass, linked target/native gates pending.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 19 October 2026, in v0.0.43 |
| Last checked | 14 October 2026, in v0.0.40-dev1, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.40-dev1 (39 releases); the last look: a sighting, 14 October 2026. |
| Filed | By the maintainer, on 11 October 2026, time not recorded, in v0.0.36 |
| Closed | Not closed |
| Where | Engine and QuakeC: combat blocking, block animations, input bindings |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 11 October 2026, in v0.0.36-dev5 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.36-dev5, v0.0.39-rc2 (last seen) |
| Severity | high: Maintainer repeatedly sees no block presentation in either view; a shield-equipped control also lacks the expected visible shield pose. |
| Family | Game logic (QuakeC) and saves (`game-logic`) |
| Feature | Weapons (`melee-ranged`) |
| Playtest version | v0.0.36-dev5 |
| From commit | source 6c29a23, engine 6c29a23, CHIM world 6c29a23 |
| CHIM engine version | CHIM 0.1.0, engine 6c29a23, world format 0.7 |
| Build note | run 2026_10_11_v0.0.36-dev5_full-coast-arena-seyda-dev5_6c29a23 (playtest v0.0.36-dev5) |
| Platform or emulator | FS-UAE, JIT (dev5 playtest build) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-11 | v0.0.36 | filed | - | - | - | - | the maintainer | - |
| 2026-10-11 | v0.0.36-dev5 | noticed | v0.0.36-dev5 | - | - | - | maintainer | - |
| 2026-10-14 | v0.0.39-rc2 | seen again | - | - | - | - | - | Maintainer repeats missing block presentation in both views. |
| 2026-10-14 | v0.0.40-dev1 | seen again | - | - | - | - | - | Target FPU gate recurrence in block orientation; safe-math repair and focused pose checks pass, linked target/native gates pending. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-11: reported in v0.0.36-dev5
- 2026-10-11: CAMERA-THIRDPERSON-COMBAT-NPC-HIDDEN-36, COMBAT-BLOCKING-36 and the platform field: From the maintainer's dev5 playtest on FS-UAE with JIT.
- 2026-10-14: seen again in v0.0.39-rc2: Maintainer repeats missing block presentation in both views.
- 2026-10-14: seen again in v0.0.40-dev1: Target FPU gate recurrence in block orientation; safe-math repair and focused pose checks pass, linked target/native gates pending.
- 2026-10-14: UI-INVENTORY-INTEGRATION-40: scoped native equipment: UI-INVENTORY-INTEGRATION-40/INVENTORY-CATALOG-LOOKUP-40: actual names/icons, equip, modal pause and Russula persistence scoped; missing resources separate.
- 2026-10-14: ENGINE-FPU-UNIMPL-31: target pass and native inventory limits: ENGINE-FPU-UNIMPL-31: subsequent dev1 Amiga target and linked68040 gate pass without allowlist expansion.
- 2026-10-14: UI-INVENTORY-INTEGRATION-40: integration and placement boundaries: UI-INVENTORY-INTEGRATION-40: fixed-hull, edict quarantine and reserve findings yield bounded point/hull0 placement and pre-transfer guards:32 carried IDs/32 drops/16 new ...
- 2026-10-14: COMBAT-BLOCKING-36: first-person source candidate: COMBAT-BLOCKING-36: dev1 alias renderer integrates original left-arm block plus actual shield;2Nord appearances/15 checks pass.
- 2026-10-14: Development audit: COMBAT-BLOCKING-36: earlier Orc test-sheet physical RMB guards, body25/104, GuardHUD but no first/third shield.
- 2026-10-14: PLAYER-READY-MOVEMENT-39: disabled-combat lock: COMBAT-BLOCKING-36 (14 October 2026, v0.0.40-dev1): Inventory-backed actual shield identity now feeds the first-person block bridge and per-frame third-person alias attachments.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Historical source plan: 11 October 2026](#historical-source-plan-11-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Renewed maintainer failure and shield control, 14 October 2026](#renewed-maintainer-failure-and-shield-control-14-october-2026)
- [Development audit, 14 October 2026](#development-audit-14-october-2026)
- [Inventory-backed equipment candidate, 14 October 2026](#inventory-backed-equipment-candidate-14-october-2026)
- [Integration gate follow-up, 14 October 2026](#integration-gate-follow-up-14-october-2026)
- [Target FPU gate recurrence, 14 October 2026](#target-fpu-gate-recurrence-14-october-2026)
- [Subsequent native inventory failure, 14 October 2026](#subsequent-native-inventory-failure-14-october-2026)
- [Scoped subsequent actual-shield observation, 14 October 2026](#scoped-subsequent-actual-shield-observation-14-october-2026)
- [Third-person hold selects the start sample, 14 October 2026](#third-person-hold-selects-the-start-sample-14-october-2026)
- [Actual incoming-hit block control, 14 October 2026](#actual-incoming-hit-block-control-14-october-2026)
- [Authored-hit source correction and producer limits, 14 October 2026](#authored-hit-source-correction-and-producer-limits-14-october-2026)
- [Blocking balance and recovery scope, 14 October 2026](#blocking-balance-and-recovery-scope-14-october-2026)
- [Scoped later third-person native control, 14 October 2026](#scoped-later-third-person-native-control-14-october-2026)
- [Selected legacy block exception, 14 October 2026](#selected-legacy-block-exception-14-october-2026)
- [Later exact diagnostic mechanic and selected-body observations, 14 October 2026](#later-exact-diagnostic-mechanic-and-selected-body-observations-14-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Historical source plan: 11 October 2026

Open feature request from the maintainer on 11 October 2026, after playing the v0.0.36-dev5 playtest build on FS-UAE with JIT (widened the same day). Target: v0.0.37 or later.
Repaired in source on v0.0.36-blocking for v0.0.36-rc1 (maintainer order: into rc1), not yet in a build.

## Symptom

Block is a Morrowind skill, but in AmiWind the player cannot block on purpose and has no block button, and
NPCs seemed never to block: no block animation was seen in a fight.

## Where

Engine: the combat code (`engine/aga/src/aw_combat.c`, `aw_combat_rules.c`), the input (`cl_input.c`,
`config/keymaps.cfg`, the Controls menu in `aw_menu.c`), the third-person body (`aw_view.c`,
`tools/prepare_player_view.py`) and the HUD (`aw_ui.c`).

## How it happened

The original game has no block button: blocking is automatic whenever a shield is equipped (UESP Block page;
OpenMW `combat.cpp` blockMeleeAttack has no input). The v0.0.35 combat merge implemented that automatic rule
for every fighter, with the NPC block animation of the animation kit, and kept the right mouse button for a
held block that was not built. The rule only lets fighters with a shield and a one-handed weapon block, at
10 to 50 %, and only after the attacker's hit roll succeeded: most residents carry no shield, and the new
character has none, so blocks were rare and the player never saw one.

## Why it was not caught

A missing feature (the held block), and a rare event on the NPC side, not a fault: no smoke counted blocks.

## Reproduction

Always: start a fight. The right button does nothing in a fight, and an NPC without a shield never blocks.

## Repair

- Update, 7 November 2026: the automatic block is the default again and hold to block is an option.
- Hold to block (an AmiWind extension, the default by project decision until then, `aw_combat_block 1`): the right mouse
  button (the Block action in Options > Controls) raises the shield while it is held. Each blow is still
  decided by the original formula and settings (Block skill, Agility, Luck, swing, fatigue, facing, the
  10..50 % clamp); the button decides when the player blocks. No swing while guarding. Without a usable shield
  the console says so. `aw_combat_block 0` (Blocking: Automatic) keeps the original automatic block
  (DON'T DELETE ANY METHOD). Console: `dbg combat block hold|auto`; `dbg combat` counts the blocks.
- Visible: the third-person body now carries the original block animation (base_anim "shield: block start"
  to "block stop") and plays it while guarding (held at the block's hit key) and after a blocked blow; first
  person shows "Guard" under the crosshair, the shield's sound and a view kick on a block. A first-person
  shield model is a later step.
- NPCs: unchanged, the original automatic rule with their block animation and the shield's sound.
- Fidelity: the stand-still block bonus now follows the forward key, as in the original (`combat.cpp`:
  movement forward <= 0), not any movement.
- Companion pick: unchanged; pick mode takes the left button and the right button, and outside pick mode the
  right button blocks.

## Verification

`tests/aga_combat_test.c` (the engine layer with a synthetic server, 40 blows each): blocks while held, none
while not held under hold-to-block, blocks without the button under the automatic rule, no guard without a
shield, the attack masked while guarding. `tests/test_combat.py`
`test_blocking_hold_to_block_default_and_original_kept` pins the default, the bindings, the menu, the body
group and the docs. Pending: the gate with its boot smoke, a MiniWind fight with the `sword_shield` loadout
counting BLOCKED lines, and the maintainer's playtest.

## Prevention

The default bindings and the block default are pinned by tests; `dbg combat` reports blocks per fight so a
smoke can count them.

## Renewed maintainer failure and shield control, 14 October 2026

The maintainer reports absent blocking animation in both first and third person in
RC2. The earlier source plan below is historical implementation evidence, not
current visible acceptance. The first-person shield model was explicitly left
unimplemented; the Guard HUD alone does not satisfy a visible blocking pose.

The exact RC2 baseline initially has no shield and reports that there is no
shield to block with. That control cannot validate shield animation. A separate
shield-equipped loadout reaches guarding from physical RMB: first person shows
ordinary fists and Guard HUD without a raised shield; the third-person body
keeps its arms low. This is a scoped presentation failure, with exact repair
and matched original/native/maintainer checks pending.

Keep the original usable-shield and one-handed-weapon eligibility rule.
Unarmed blocking is not requested. Verify no-shield refusal, eligible held and
automatic blocking, shield/body pose and first-person presentation separately;
successful block mechanics or a HUD word does not accept the visual behavior.


## Development audit, 14 October 2026

The new diagnostic Orc-female control reaches the guard state with an eligible shield test sheet and physical RMB. The third-person body selects frame 25 of 104 while the Guard HUD is shown, but no shield model appears. First person also lacks visible shield presentation. This verifies input/state selection only; a guard label and frame selection do not accept the visible blocking repair.


The first combined target compile linked successfully but failed its warning-free
gate on two adjacent clamp statements (-Wmisleading-indentation). They are now
on separate lines with unchanged conditions. The failed compile receipt is
retained; a new candidate must pass the target gate before native testing.

## Inventory-backed equipment candidate, 14 October 2026

The v0.0.40-dev1 [inventory source candidate](../INVENTORY.md) supplies the actual
owned, equipped shield ID/model to the first-person block bridge. Its
third-person held aliases reuse frame-matched AW_Items bone tags. Real
equip/drop updates cached combat equipment and preserves item condition, health,
fatigue and knockdown; a diagnostic preset alone is not real inventory admission.

Focused transaction, save, decoder and UI tests and selected source asset
readback pass. The subsequent complete Amiga target and linked instruction
gate pass; native visible shield/block alignment remains pending. No owner-case resolution or acceptance is claimed; original shield and
one-handed weapon eligibility remains required.

## Integration gate follow-up, 14 October 2026

The v0.0.40-dev1 source names the existing eight-frame AWB1 first-person
presentation contract independently of legacy actor-frame layouts. Normal
catalogue preparation retains block resources and explicit UTF-8/LF report
writes. Corrected host lighting stubs preserve the real block implementation
in its own fixtures. Focused integration checks pass. The subsequent complete
Amiga target passes; visible native block acceptance remains pending. No player-body animation frames are removed.

## Target FPU gate recurrence, 14 October 2026

The v0.0.40-dev1 target linked but failed the mandatory 68040 reachability check
through first-person block orientation and library trigonometry. The dedicated
recurrence is tracked under [ENGINE-FPU-UNIMPL-31](ENGINE-FPU-UNIMPL-31.md).

The candidate now uses the engine's safe Q_SinCosDeg/Q_atan2 and nonnegative
horizontal-length square root, with stable near-pole roll extraction. An
independent executable orientation oracle fails before and passes after the
change across 1,925 cases; 21 affected host checks pass. A single target object
has no unsupported library trig references. The subsequent exact candidate
passes the complete linked Amiga target and mandatory 68040 instruction gate.
Its full suite ran 4,072 checks, with 4,066 passes, no unexpected failures or
errors, three Windows skips and three tracked expected failures. Visible
native blocking remains pending. Existing shield eligibility,
eight-frame AWB1 and unchanged player-body frames are preserved; no asset
rebake or maintainer-case acceptance is claimed.

## Subsequent native inventory failure, 14 October 2026

The first physical-I diagnostic shows unavailable metadata/icons and overlapping
inventory text with a rear-facing initial preview. These are tracked under
[INVENTORY-CATALOG-LOOKUP-40](INVENTORY-CATALOG-LOOKUP-40.md) and
[UI-INVENTORY-LAYOUT-40](UI-INVENTORY-LAYOUT-40.md).
Both actual sword/shield grants are refused. Consequently that run's nominal
shield captures do not validate actual equipped blocking in either view.

The ordered inventory comparator and bounded layout source repairs are now
integrated, with four affected automated checks passing. Their rebuilt target
and repaired native inventory/equipment checks remain pending. The original
shield and one-handed-weapon eligibility rules remain unchanged.

## Scoped subsequent actual-shield observation, 14 October 2026

Unlike the preceding failed-grant run, the subsequent exact native diagnostic
successfully grants and physically equips the actual Steel Longsword and Steel
Shield. Physical RMB visibly raises that shield in first person. The actual
item admission/equip precondition is established for this later control.

Third-person blocking posture remains unaccepted. Visible first-person raising
does not establish the original block formula, every appearance, pacing,
package completeness or maintainer acceptance. The issue stays open; shield and
one-handed-weapon eligibility remains unchanged.

## Third-person hold selects the start sample, 14 October 2026

The inherited Nord body metadata declares block:25:2:0.6667:0.250. In
body_block_frame, the guarded hold index is int(hit_fraction*(count-1)+0.5).
With two samples and hit fraction 0.25, this rounds to zero: the guard holds
the block-start frame 25. The real block-hit pose is absent from those two
baked endpoints. The exact native third-person capture shows the upright body
and low shield, consistent with that selection; it is not a third-person pass.

A repair must bake the real authored block-hit sample and select it for the
hold, preserving normal body frames and the original eligibility rules.
A bounded repair and executable regression are in progress; all-appearance
body/tag regeneration and actual native pose validation are still pending.
No repaired body output or maintainer acceptance is established here.
The separate actual first-person shield-raise observation remains valid.

## Actual incoming-hit block control, 14 October 2026

The exact v0.0.40-dev1 female-Nord native diagnostic uses actual inventory-
equipped Steel Longsword and Steel Shield, original combat/dice enabled, and
physical RMB held for seven seconds against Eldafire. The readout records
"Eldafire -> you: chance 55 roll 33 BLOCKED (block 27/50)" and the player's
credited block count increases from zero to one.

Other recorded attacks deal 6.1 and 10.0 fatigue, or miss. Lines labelled
"miss (blocks)" are not counted as successful blocks. Health remains 50 because
this opponent attacks unarmed; the control does not establish armed health
damage. The original game/audio clip and exact state receipt remain private.

This is positive held-block mechanic evidence for one actual equipped case.
The separately observed first-person shield raise remains valid. Third-person
guard presentation still holds the wrong start pose and fails visible
acceptance; real-hit sampling/all-appearance repair is pending. Do not turn
this scoped mechanic result into all-appearance, package or maintainer acceptance.

## Authored-hit source correction and producer limits, 14 October 2026

The player converter's uniform five-sample block plan and compact fitter kept
START and the 40-percent sample. Runtime rounding of the authored 25-percent
hit fraction over two samples then held START. The integrated player-only plan
now retains exact START/HIT; runtime reaches HIT at hit fraction times the
original clip duration and holds it. Larger groups retain exact hit timing and
their follow-through. The existing AmiQuake alias selector and frame-matched
equipment tags are reused, without a companion model or guard-triggered disk
read/allocation. NPC sampling and normal/ready gait, swim and torch resources
are outside this correction.

Six focused tests pass, including the real extracted C selector for two- and
five-frame groups before/at the hit, held, recoil and release. Nord readback
preserves headers, quantization, skin, UVs, topology and all 104 unrelated frames;
only held frame 26 and its matching attachment tag change.

A full twenty-body producer run completed, but output adoption is held:
sixteen human outputs preserve geometry/skin/header/animation layout and gaits
apart from that held sample/tag. Four beast outputs require review: female
global-X quantization expands; male outputs have broader fitting differences
also present in unchanged-source controls. They must not be described as twenty
byte-equivalent accepted bodies. No regenerated body has been injected into the
native disk. Engine and verified matching aliases/tags must be adopted together;
the older two-sample assets do not satisfy the new semantic contract.

The new source and HUD change still need their exact combined full suite,
Amiga target/FPU gate, staged readback and matched normal-speed native check.
The previous first-person raise and incoming-block mechanic evidence remains
scoped; the older third-person pose is still a failure. All appearances,
packaging and maintainer acceptance remain pending.

## Blocking balance and recovery scope, 14 October 2026

The maintainer asks that shield-block testing also account for losing grounding and
stagger while blocking. The one credited incoming block does not establish
balance, stagger, knockdown, recovery or every incoming weapon case.

Compare the applicable original behavior in a matched OpenMW control before
selecting or claiming a formula. Verify actual eligibility, chance/outcome,
reaction pose and duration, movement/attack restrictions and return to control
separately. Reuse the existing AmiQuake combat/reaction state machinery where
suitable; any needed behavior change remains unimplemented. No new native
stagger or recovery result is claimed by this requirement.

## Scoped later third-person native control, 14 October 2026

The subsequent exact diagnostic passes its linked Amiga/FPU target and full
suite: 4,078 checks run, 4,072 pass, no unexpected failure/error, three Windows
skips and three tracked expected failures. In its male-Nord actual inventory-
equipped Steel Longsword/Shield control, physical RMB enters a visibly raised
third-person shield/arm pose and release returns it, at normal speed.

This is scoped visible hold/release evidence, not an incoming block in that
sequence. The earlier female-Nord incoming BLOCKED control is separate.
All appearances, balance/stagger/knockdown/recovery, detailed asset quality,
packaging and maintainer acceptance remain pending. Male beast guarded fits retain
gait counts/timing but production adoption needs texture/jump/death comparison;
other group and fitting differences must not be hidden.

The maintainer also rejects the normal HUD's temporary centre Guard label. Its new
source removal changes only the draw call; guard logic and debug readout remain.
Real pixel and actual combat controls pass, while the preceding HUD fails the
new pixel regression. This change and the separate no-dice readout repair
postdate that native control and need their own target/native verification.

## Selected legacy block exception, 14 October 2026

The selected dev1 payload uses nineteen current bodies plus the previously
packaged 122-frame Argonian male body/layout and its matching 122-row item tags.
This retains more hit/death/jump sampling than the fresh fit; it is not a new
all-appearance exact-hit bake or an anatomy repair.

That Argonian's legacy five-frame block holds frame 31, sampled approximately
66.7 milliseconds before the authored hit. Start and hold geometry/shield tags
change, but exact-hit fidelity and matched native/original acceptance remain
pending. The selected target passes; the new Argonian native check is active,
and earlier Nord evidence does not accept it. Keep this retained-asset exception
and known anatomy-guard limit visible under
[BUILD-PLAYER-BODY-BUDGET-FALLBACK-39](BUILD-PLAYER-BODY-BUDGET-FALLBACK-39.md).

## Later exact diagnostic mechanic and selected-body observations, 14 October 2026

The exact later Amiga target/FPU gate and corrected nonroot full suite pass:
4,079 checks run, 4,073 pass, no unexpected failures/errors, three Windows skips
and three tracked expected failures. The recorded source/pin remains unchanged.

With an actual inventory-equipped steel weapon and shield, normal dice and
physical blocking, the Nord control records two incoming Fargoth BLOCKED
outcomes, with block rolls 7/45 and 15/49; the credited count is two. Miss lines
are excluded. Final health 55/55 and fatigue 180/180 are an end snapshot after
recovery, not proof that every earlier blow caused no fatigue damage. The normal
HUD no longer paints centre Guard text and keeps the NPC target name in its
usual location.

The actual character menu subsequently selects Argonian male. The selected
legacy 122-frame body with matching tags visibly raises the shield while held
and returns on release in separate original captures. Normal WALK3 movement
with fists readied changes local position from (16,44,60) to (7,-42,60) and
(-108,-55,43). Physical punch footage is retained; closer pose review is pending.

This does not verify death/jump clips, complete anatomy, matched gait, all
appearances or full acceptance. The legacy held sample remains approximately
66.7 ms before the authored hit. Fists plus a shield are ineligible under the
existing weapon rule; their refusal is an expected control, not a new defect.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Game logic (QuakeC) and saves (`game-logic`). QuakeC entities, saves and game state. See [families](README.md#families).

- [ACTOR-ALWAYS-ACTIVE-PARALYZE-WALKS-76](ACTOR-ALWAYS-ACTIVE-PARALYZE-WALKS-76.md): A person or creature whose own spell list carries an always-active Paralyze (Hisin Deep-Raed's Witchwither) still walks its wander
- [ACTOR-ANIM-GROUPS-NEVER-PLAYED-76](ACTOR-ANIM-GROUPS-NEVER-PLAYED-76.md): People, women, dancers and the werewolf in third person never play some groups their animation tables hold: the wander idles, sneaking, jumping, the spell stance and its turns
- [ACTOR-DROWNING-NOT-CARRIED-67](ACTOR-DROWNING-NOT-CARRIED-67.md): People and creatures under water never run out of breath or drown; only the player does, so the flood that drowns the Black Dart gang in Old Mournhold: Temple Sewers West cannot work once the water moves
- [ACTOR-HELLO-CLAMPED-61](ACTOR-HELLO-CLAMPED-61.md): An actor's Hello value is cut to 255 although the record holds it in 16 bits (up to 300 in the game data)
- [ACTOR-LEVELLED-ITEMS-BUILD-PICK-70](ACTOR-LEVELLED-ITEMS-BUILD-PICK-70.md): A person's or creature's levelled carried items are picked once when the game is built, by the actor's own level and always the same entry; the original rolls them at random by the player's level when the actor is first met
- [ACTOR-LOAD-NOT-COUNTED-66](ACTOR-LOAD-NOT-COUNTED-66.md): The carried load of NPCs and creatures was not counted in their fights
- [ACTOR-MAGIC-ON-ACTOR-COUNTED-AS-PLAYER-73](ACTOR-MAGIC-ON-ACTOR-COUNTED-AS-PLAYER-73.md): A harmful spell or enchantment that one actor casts on another actor is counted as the player's attack
- [ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76](ACTOR-PARALYSED-WALKS-OUT-OF-FIGHT-76.md): A character or creature under Paralyze that is in no fight keeps walking its wander or travel route
- [ACTOR-RANGED-RATING-MELEE-REACH-74](ACTOR-RANGED-RATING-MELEE-REACH-74.md): An actor weighing its ranged weapon judges itself beyond the enemy's reach by the enemy's melee reach, even when the enemy holds a bow
- [ACTOR-STATS-FAR-FALLBACK-61](ACTOR-STATS-FAR-FALLBACK-61.md): A being outside the loaded areas still reads its stats from the island-wide actor table
- [ACTOR-STATS-SCATTERED-61](ACTOR-STATS-SCATTERED-61.md): Actor stats are kept in five separate copies, each covering only some beings and some stats
- [ACTOR-THROWN-WEAPON-KEEPS-CONDITION-74](ACTOR-THROWN-WEAPON-KEEPS-CONDITION-74.md): An actor's thrown weapon keeps the record's condition on its fight sheet, so its shots wear it and its damage falls
- [ACTOR-WATER-WALKING-NOT-APPLIED-75](ACTOR-WATER-WALKING-NOT-APPLIED-75.md): Water Walking holds only the player on the water: an NPC or creature with the effect walks into the sea
- [ACTORS-TOWN-ROOM-RETURN-59](ACTORS-TOWN-ROOM-RETURN-59.md): A town resident killed before entering a room is alive again on the way back out
- [ADDSOULGEM-FIRST-GEM-73](ADDSOULGEM-FIRST-GEM-73.md): The first AddSoulGem of a game adds the soul but no gem to the inventory
- [ALCHEMY-MISSING-61](ALCHEMY-MISSING-61.md): Alchemy is missing: no alchemy window, potions cannot be drunk and ingredients cannot be eaten
- [ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70](ALWAYS-ACTIVE-SPELLS-PARTS-LEFT-70.md): A vampire's Sun Damage never hurts, Corprus never worsens, and the abilities in a character's own spell list in the game data do not change its attributes and skills
- [ARENA-DUEL-GUEST-ON-OWN-BODY-78](ARENA-DUEL-GUEST-ON-OWN-BODY-78.md): A cable duel between two games stops in its first step: the host reads Host movement refused and the guest Lost peer
- [ARENA-DUEL-NO-ANIMATIONS-78](ARENA-DUEL-NO-ANIMATIONS-78.md): A cable duel between two games is fought unseen: no swing, hit or fall on either screen, no sound, full health bars and fists instead of the sword
- [ARENA-LOADOUT-WEAPON-LOST-78](ARENA-LOADOUT-WEAPON-LOST-78.md): The Vivec Arena practice fighter stands with bare hands whatever weapon loadout is chosen
- [ARENA-MERGE-54](ARENA-MERGE-54.md): Requested: one arena mode: the main game's arena minigame and the combat playground merged, with NPC against NPC fights to watch
- [ARMOUR-PIECE-NO-WEAR-73](ARMOUR-PIECE-NO-WEAR-73.md): Worn armour pieces other than the shield never lose condition when the wearer is struck
- [ATTACK-TYPE-ANIMS-62](ATTACK-TYPE-ANIMS-62.md): With a sword and best attack off, slash, chop and thrust play the same attack animation
- [AW-20260928-10](AW-20260928-10.md): Interior door animation and sound missing
- [AW-20260928-12](AW-20260928-12.md): Downstairs interior doors cannot open
- [AW-20260928-19](AW-20260928-19.md): Courtyard barrel incorrectly says empty
- [AW-STATE-32-SLOTS-48](AW-STATE-32-SLOTS-48.md): The game state table holds 32 globals, 32 quests and 32 items; the game has 143 globals and 318 journal topics
- [AW25-06](AW25-06.md): Quicksave shown as empty; save ordering confusing
- [AZURA-RING-NOT-IN-WORLD-72](AZURA-RING-NOT-IN-WORLD-72.md): After Azura's spirit ends the main quest in the Facility Cavern, the Ring of Azura is not there: it is not drawn and cannot be taken
- [BALMORA-STRIDER-TOWN-TABLE-ONLY-75](BALMORA-STRIDER-TOWN-TABLE-ONLY-75.md): Balmora's silt strider offers only the ride back to Seyda Neen, not his own destinations
- [BAR-FLAP-MELDOR-NO-FOCUS-74](BAR-FLAP-MELDOR-NO-FOCUS-74.md): The counter flap in Meldor's armour shop in Balmora cannot be aimed at: the use key finds nothing on it
- [BARTER-ESCAPE-CLOSES-WHOLE-TALK-75](BARTER-ESCAPE-CLOSES-WHOLE-TALK-75.md): Escape on a merchant's Barter page ends the whole conversation instead of returning to it
- [BARTER-MERCHANT-MISC-KINDS-ONE-FLAG-75](BARTER-MERCHANT-MISC-KINDS-ONE-FLAG-75.md): A merchant with any one miscellaneous Barter flag showed and bought every miscellaneous kind in the Barter window, keys included
- [BARTER-PRICE-WEAR-CAP-CREATURE-75](BARTER-PRICE-WEAR-CAP-CREATURE-75.md): Barter prices ignore an item's wear, have no cap against the base value, and price creature merchants as people
- [BARTER-SELL-PAGE-HIDES-WORN-KIND-75](BARTER-SELL-PAGE-HIDES-WORN-KIND-75.md): The barter Sell page leaves out a worn thing and every other carried copy of the same kind
- [BARTER-STOCK-OWNED-CONTAINERS-MISSING-75](BARTER-STOCK-OWNED-CONTAINERS-MISSING-75.md): A merchant's Barter page offers only what the merchant carries, not the things in the containers it owns in its shop
- [BC-TREE-FLOATING-60](BC-TREE-FLOATING-60.md): A Bitter Coast tree near cell -2,-8 floats above the ground
- [BODY-SEARCH-NOT-ACTOR-RECORD-70](BODY-SEARCH-NOT-ACTOR-RECORD-70.md): A body's search shows the person's things from the game data and earlier searches only: what a script, a conversation or Companion Share gave the person (a mercenary's contract gold) is missing from the body, and what a script took from it is still there
- [BOOK-READ-IN-COMBAT-70](BOOK-READ-IN-COMBAT-70.md): A book or scroll in the inventory can be read during a fight; the original refuses it with its own line and opens nothing
- [BOOK-USE-SKIPS-SCRIPT-70](BOOK-USE-SKIPS-SCRIPT-70.md): A book or scroll read from the inventory opens at once without asking its script: the sealed papers show no seal, the council books start no topics
- [BRIBE-GOLD-NOT-GIVEN-TO-NPC-75](BRIBE-GOLD-NOT-GIVEN-TO-NPC-75.md): Gold paid in a successful bribe disappears instead of going to the person bribed
- [CAPTAIN-EXIT-DOOR-DEAD-AFTER-REENTRY-66](CAPTAIN-EXIT-DOOR-DEAD-AFTER-REENTRY-66.md): The census office's two scripted doors of the captain's wing open only once: used a second time, E does nothing (the exit door to Seyda Neen, and the courtyard door into his room)
- [CARRIED-RECORDS-SEARCH-PER-KIND-61](CARRIED-RECORDS-SEARCH-PER-KIND-61.md): With hundreds of kinds of item carried, a place load takes up to a minute: one catalogue search per kind
- [CARRY-CAPACITY-DROPS-GODMODE-72](CARRY-CAPACITY-DROPS-GODMODE-72.md): With god mode on, the player's carry capacity keeps falling (125 to 95) near Dagoth Ur
- [CAST-ANIM-THIRD-PERSON-62](CAST-ANIM-THIRD-PERSON-62.md): The player's third-person body plays no spellcasting animation when casting
- [CAST-LOOK-AFTER-RELEASE-66](CAST-LOOK-AFTER-RELEASE-66.md): A spell's look and cast sound start only when the spell leaves, after the cast animation, and the look is off in a default game
- [CENSUS-CRAB-PLATE-FOCUS-66](CENSUS-CRAB-PLATE-FOCUS-66.md): Census back room: looking at the crab meat on the table, the use key goes to the silver plate under it, so E steals the plate instead of taking the crab meat
- [CENSUS-DOOR-STUCK-29](CENSUS-DOOR-STUCK-29.md): Player stuck after opening Census Office hall door
- [CENSUS-INTRO-NOT-SCRIPTED-62](CENSUS-INTRO-NOT-SCRIPTED-62.md): Opening: the Census and Excise Office and its courtyard run on hand-written story steps, not the game's own character-creation scripts
- [CENSUS-INTRO-SCRIPTS-62](CENSUS-INTRO-SCRIPTS-62.md): The opening in the Census and Excise Office and its courtyard runs on hand-written rules, not on the game's own character-creation scripts
- [CENSUS-OFFICE-HOLDS-OFF-64](CENSUS-OFFICE-HOLDS-OFF-64.md): In the census office the clerk's message boxes do not show and the player is not held during his talk
- [CENSUS-OFFICE-NO-EXIT-64](CENSUS-OFFICE-NO-EXIT-64.md): The player cannot leave the census office after the registration
- [CENSUS-TABLE-TAKE-GRAB-HIM-62](CENSUS-TABLE-TAKE-GRAB-HIM-62.md): Census and Excise Office: taking an item from the table in front of Sellus Gravius makes a guard call out a theft line
- [CENSUS-THEFT-NO-ARREST-65](CENSUS-THEFT-NO-ARREST-65.md): A theft in the census office after the papers brings no guard and no arrest talk
- [CHARGEN-INVENTORY-LOCKED-60](CHARGEN-INVENTORY-LOCKED-60.md): After character creation the inventory key does not open the inventory
- [CHARGEN-NO-STARTING-CLOTHES-60](CHARGEN-NO-STARTING-CLOTHES-60.md): The player has no starting clothes after character creation, also after leaving the Census and Excise Office
- [CHARGEN-TUTORIAL-ITEM-MESSAGES-59](CHARGEN-TUTORIAL-ITEM-MESSAGES-59.md): Character creation: taking the bread, crab meat, candle, lockpick, whiskey, note or dagger in the Census Office shows no tutorial message
- [CHARGENSTATE-START-VALUE-63](CHARGENSTATE-START-VALUE-63.md): A new game sets the CharGenState global to 1, where the original opening script sets it to 10
- [CHIM-COURT-BARREL-USE-33](CHIM-COURT-BARREL-USE-33.md): Census courtyard on CHIM: Fargoth's ring barrel cannot be used, so the opening cannot proceed
- [CHIM-FRAME-SOURCE-CONVERSION-59](CHIM-FRAME-SOURCE-CONVERSION-59.md): On CHIM frame maps the conversion to the game's coordinates says no for most engine callers
- [CLOCK-01](CLOCK-01.md): Automatic clock dropped fractional milliseconds each frame
- [COLLECT-CAPACITY-REJECTED-60](COLLECT-CAPACITY-REJECTED-60.md): After looting a corpse, picking up items fails with an inventory or state capacity message
- [COMBAT-ATTACK-DELAY-CUT-BY-THINK-74](COMBAT-ATTACK-DELAY-CUT-BY-THINK-74.md): A fighter's attack delay is partly used up before it starts: the next swing can come almost at once
- [COMBAT-CHASE-CHIM-STUCK-46](COMBAT-CHASE-CHIM-STUCK-46.md): Actors spawned on a CHIM frame without a baked ground point stay in the air: the spawn floor snap runs before the streamed ground under them is collidable (the chase itself works)
- [COMBAT-CHASE-SPEED-FIXED-66](COMBAT-CHASE-SPEED-FIXED-66.md): Every fighter chased, fled and flew at one fixed speed instead of its own Speed and Athletics
- [COMBAT-DAEDROTH-NO-HIT-51](COMBAT-DAEDROTH-NO-HIT-51.md): A daedroth outside the Azura s Coast stronghold cannot be punched: the blows pass through it; its runtime health reads 0.0
- [COMBAT-FATIGUE-HEALTH-DAMAGE-39](COMBAT-FATIGUE-HEALTH-DAMAGE-39.md): Clarify Eldafire bare-fist fatigue damage versus armed guard health damage
- [COMBAT-FIGHT-CARRIED-TO-NEW-MAP-67](COMBAT-FIGHT-CARRIED-TO-NEW-MAP-67.md): After a map change, the actors of the new place who take the places of the last place's fighters in memory attack the player at once
- [COMBAT-FIST-BLOCK-33](COMBAT-FIST-BLOCK-33.md): A fighter with a shield blocks while fighting with fists
- [COMBAT-FLEE-RULE-PARTIAL-66](COMBAT-FLEE-RULE-PARTIAL-66.md): Fleeing by the Flee rating was off by default and left out the werewolf case and a spell as the best action
- [COMBAT-HIT-CHANCE-EFFECTS-62](COMBAT-HIT-CHANCE-EFFECTS-62.md): The melee hit chance leaves out Fortify Attack, Blind, Sanctuary, Chameleon and Invisibility, and the player's attributes are counted without their Fortify and Damage
- [COMBAT-HIT-CONTACT-CONE-62](COMBAT-HIT-CONTACT-CONE-62.md): The player's melee swing strikes only the actor exactly under the crosshair, not the nearest one in the original's hit cone, so flyers and small creatures are hard to reach
- [COMBAT-HIT-RECOVERY-33](COMBAT-HIT-RECOVERY-33.md): Fatigue hits did not stagger, and knockdowns lasted half a second too long
- [COMBAT-MISS-SIDESTEP-OFF-LEDGE-75](COMBAT-MISS-SIDESTEP-OFF-LEDGE-75.md): A missed blow's sidestep carries the player off a ledge into the water below, after which the fighter above flees as if he stood straight below it
- [COMBAT-NO-AGGRO-SHOWN-51](COMBAT-NO-AGGRO-SHOWN-51.md): Punching a worshipper shows no hostility when the first blow lands
- [COMBAT-NO-CONDITION-33](COMBAT-NO-CONDITION-33.md): Weapon and shield condition were ignored in combat
- [COMBAT-NODICE-READOUT-40](COMBAT-NODICE-READOUT-40.md): No-dice combat readout labels living targets already down
- [COMBAT-NOT-SAVED-33](COMBAT-NOT-SAVED-33.md): Combat state and NPC deaths are not saved
- [COMBAT-PARALYSED-PUNCH-66](COMBAT-PARALYSED-PUNCH-66.md): A paralysed victim of a punch took fatigue damage only and kept its evasion and block
- [COMBAT-PLAYER-ATTACK-TYPE-33](COMBAT-PLAYER-ATTACK-TYPE-33.md): The player's attack type and swing strength were random
- [COMBAT-PLAYER-DEATH-FALL-33](COMBAT-PLAYER-DEATH-FALL-33.md): The player does not collapse on death
- [COMBAT-PLAYER-KNOCKDOWN-33](COMBAT-PLAYER-KNOCKDOWN-33.md): The player's knockdown and knockout exist only in the combat rules
- [COMBAT-RESUMED-FIGHT-TARGETS-PLAYER-68](COMBAT-RESUMED-FIGHT-TARGETS-PLAYER-68.md): A fight between two actors comes back as a fight against the player after a load or when their area joins again
- [COMBAT-SETUP-DICE-BLOCK-33](COMBAT-SETUP-DICE-BLOCK-33.md): The Arena setup offers no dice/style choice before a fight, and there is no block button
- [COMBAT-SHIELD-EFFECT-NO-ARMOR-61](COMBAT-SHIELD-EFFECT-NO-ARMOR-61.md): A Shield effect on the player does not lower the damage of the blows that land on the player
- [COMBAT-SKILL-ROW-WORDS-READ-AS-ZERO-78](COMBAT-SKILL-ROW-WORDS-READ-AS-ZERO-78.md): A fighter's skill row that holds a word is read as skills of zero
- [COMBAT-STYLE-PRESETS-62](COMBAT-STYLE-PRESETS-62.md): Requested: combat style presets for fights, such as the dice and best-attack choices, chosen before a fight
- [COMBAT-THINK-COST-68040-54](COMBAT-THINK-COST-68040-54.md): On the slow 68040 preset one combat decision step (think) costs 34 ms with one fighter and 44 ms with four
- [COMBAT-WEAPON-CHOICE-SKILL-66](COMBAT-WEAPON-CHOICE-SKILL-66.md): The weapon a fighter took into a fight ignored its skills: the highest maximum damage won
- [CONSOLE-ADDITEM-PLACED-CONTAINER-69](CONSOLE-ADDITEM-PLACED-CONTAINER-69.md): The console's AddItem on a placed container named by its id adds nothing, so a container such as Fargoth's hiding place cannot be filled by hand for a check
- [CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66](CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66.md): The console's player->getitemcount answers "no such item id" for an item the player carries when no script and no actor names it (the census iron dagger)
- [CONTAINER-BRUSH-ROWS-67](CONTAINER-BRUSH-ROWS-67.md): The containers of the Imperial Prison Ship and the Census and Excise Office cannot be opened: drawn as brushes of their own, their use rows are skipped
- [CONTAINER-ITEM-OWN-STATE-LOST-72](CONTAINER-ITEM-OWN-STATE-LOST-72.md): An item put into a container loses its own condition and charge: a container keeps only a count per kind of item, so a damaged weapon or a spent enchanted item comes back as new
- [CONTAINER-KEY-ONLY-LOCK-OPENS-75](CONTAINER-KEY-ONLY-LOCK-OPENS-75.md): A chest locked by its key alone (lock level 0 with a key) opens without the key
- [CONTAINER-LEVELLED-CONTENTS-EMPTY-59](CONTAINER-LEVELLED-CONTENTS-EMPTY-59.md): Containers whose contents are levelled lists open empty
- [CONTAINER-SCRIPT-ACTIVATE-67](CONTAINER-SCRIPT-ACTIVATE-67.md): Containers whose script takes the activation open directly, without their script
- [CONTAINER-STRIP-OPEN-MANY-KINDS-61](CONTAINER-STRIP-OPEN-MANY-KINDS-61.md): With hundreds of kinds of item carried, opening a body or a container holds the game for about 10 seconds
- [CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67](CONTAINER-WINDOW-SURVIVES-PLACE-CHANGE-67.md): The container window stays open when the player is moved to another place: it still shows the first container, and a take from it changes that container
- [CORPSE-DISPOSE-MISSING-65](CORPSE-DISPOSE-MISSING-65.md): A corpse's loot window has no way to dispose of the body, so bodies pile up
- [CORPSE-INVENTORY-NOT-OPENABLE-59](CORPSE-INVENTORY-NOT-OPENABLE-59.md): Bodies of dead NPCs and creatures cannot be opened to take what they carried
- [CORPSE-LOOT-ONCE-ONLY-78](CORPSE-LOOT-ONCE-ONLY-78.md): A corpse can be searched only once: after the first loot window closes the body shows no action
- [CREATURE-ANIM-TABLE-MISSING-76](CREATURE-ANIM-TABLE-MISSING-76.md): The storm atronach has no skeletal animation table, and the god Vivec and the default werewolf have no model or table in the build
- [CREATURE-BIPED-ANIMS-62](CREATURE-BIPED-ANIMS-62.md): An actor without walk or attack animations glides and does not fight back (ash slave, corprus stalker, the arena NPC Zennammu)
- [CREATURE-HOSTILE-FLEES-67](CREATURE-HOSTILE-FLEES-67.md): A hostile scrib in the wild runs away from the player instead of attacking
- [CRIME-FINE-GOLD-NOT-TAKEN-62](CRIME-FINE-GOLD-NOT-TAKEN-62.md): Paying a guard's fine clears the bounty but takes no gold: the answer's RemoveItem of the bounty's worth of gold leaves the purse as it was
- [CRIME-KILL-BOUNTY-65](CRIME-KILL-BOUNTY-65.md): Killing a guard puts only 80 gold of bounty on the player
- [CRIME-ONLY-THEFT-62](CRIME-ONLY-THEFT-62.md): Only a theft was a crime: attacking or killing someone in front of witnesses raised no bounty, guards never came to arrest, and the guards' answers to pay the fine or go to jail did nothing
- [CRIME-SAVE-PURSUERS-62](CRIME-SAVE-PURSUERS-62.md): The marks a crime leaves on people are lost on loading a save: guards forget a pursuit, the Alarmed mark and the crime's disposition change go, and a murder is no longer known
- [CURE-BLIGHT-CURES-CORPRUS-70](CURE-BLIGHT-CURES-CORPRUS-70.md): A Cure Blight Disease also cures Corprus, which the original's cure never touches
- [DAMAGE-RED-HUE-67](DAMAGE-RED-HUE-67.md): Requested: the screen takes a red hue when the player takes damage, as in the original
- [DBG-ARENA-PICKER-62](DBG-ARENA-PICKER-62.md): Requested: dbg arena offers a choose-your-opponent list of every NPC and creature
- [DBG-SUBWORD-ROUTE-DROPPED-62](DBG-SUBWORD-ROUTE-DROPPED-62.md): dbg camera fpview/hands/parts and dbg cast casting/now/ready/spell/start/strike reach their command without their own word
- [DBG-SUPERSPEED-62](DBG-SUPERSPEED-62.md): A bare dbg superspeed does not toggle it, and stamina drains while it is on
- [DBG-WEREWOLF-CHANGES-COUNTS-CALLS-68](DBG-WEREWOLF-CHANGES-COUNTS-CALLS-68.md): The debug werewolf status line counts every werewolf call of a script as a change of form, so a script calling it each frame makes the number climb by thousands
- [DBG-WEREWOLF-STATUS-ARMS-MISREAD-68](DBG-WEREWOLF-STATUS-ARMS-MISREAD-68.md): The werewolf status printed an empty first-person arms set as the player's own, which read as the wrong arms drawn
- [DEAD-BODY-FALLS-72](DEAD-BODY-FALLS-72.md): A dead body stays where its death played even when the ground under it goes away (it hangs in the air)
- [DEBUG-MAP-SAVE-VALIDATION-32](DEBUG-MAP-SAVE-VALIDATION-32.md): After a debug map load of an open-world map the autosave fails validation; two of three also report Interior spawn blocked
- [DETECT-ANIMAL-DEAD-STILL-MARKED-72](DETECT-ANIMAL-DEAD-STILL-MARKED-72.md): Detect Animal keeps marking a creature after it is killed, for the rest of the spell
- [DIALOGUE-ADDON-TOPICS-NOT-PLAYABLE-67](DIALOGUE-ADDON-TOPICS-NOT-PLAYABLE-67.md): Missing: the Tribunal and Bloodmoon dialogue (topics, answers, changes to Morrowind) cannot be played: their speakers and places are not all in the game
- [DIALOGUE-AGGRO-62](DIALOGUE-AGGRO-62.md): A robber whose answer ends in a threat does nothing once the talk closes
- [DIALOGUE-ANSWER-VOICE-MISSING-67](DIALOGUE-ANSWER-VOICE-MISSING-67.md): Missing: an answer with a sound file does not play it
- [DIALOGUE-BACKGROUND-EMPTY-RANK-67](DIALOGUE-BACKGROUND-EMPTY-RANK-67.md): Hul in Balmora answers Background with "I am Hul, Pauper and  of the  ." : the rank and faction words are empty
- [DIALOGUE-CELL-FILTER-SEVERAL-CELLS-68](DIALOGUE-CELL-FILTER-SEVERAL-CELLS-68.md): A voice or greeting line with a place filter is never said by a speaker placed in several places or placed by a script
- [DIALOGUE-CHOICES-62](DIALOGUE-CHOICES-62.md): Dialogue choices are not shown as rows to pick, and the branch after a pick is not filtered as in the original
- [DIALOGUE-CLEARINFO-SPEAKER-TABLE-FULL-77](DIALOGUE-CLEARINFO-SPEAKER-TABLE-FULL-77.md): Once answers from 1024 different speakers have been recorded, an answer that its script clears can stay recorded with no speaker and can no longer be cleared
- [DIALOGUE-COMPANION-SHARE-MISSING-68](DIALOGUE-COMPANION-SHARE-MISSING-68.md): Missing: the talk window has no Companion Share entry for a companion, and there is no share window
- [DIALOGUE-CONDITIONS-PARTIAL-67](DIALOGUE-CONDITIONS-PARTIAL-67.md): Incomplete: the dialogue conditions PcVampire, PcCorprus and PcClothingModifier read their start value, and RankRequirement is not checked in game
- [DIALOGUE-CREATURE-SPEAKERS-66](DIALOGUE-CREATURE-SPEAKERS-66.md): Creatures that speak have no rows in the dialogue table, so their lines cannot be said: Almalexia, Vivec, ghosts, a draugr and rieklings among them
- [DIALOGUE-CRIME-DISPOSITION-KEPT-75](DIALOGUE-CRIME-DISPOSITION-KEPT-75.md): Persuading a person who witnessed an unpaid crime makes the crime's temporary disposition change part of that person's own disposition
- [DIALOGUE-DISPOSITION-CHARM-ZERO-67](DIALOGUE-DISPOSITION-CHARM-ZERO-67.md): Incomplete: a Charm effect adds nothing to an NPC disposition in a conversation: it is read as 0
- [DIALOGUE-GLOBAL-NAMES-CLASH-59](DIALOGUE-GLOBAL-NAMES-CLASH-59.md): Dialogue conditions on a global could read the wrong global name table
- [DIALOGUE-KNOWN-TOPICS-NOT-CHECKED-67](DIALOGUE-KNOWN-TOPICS-NOT-CHECKED-67.md): Incomplete: the topics a talk teaches (an answer, AddTopic) are not checked in a built game: learned, saved, loaded and listed again
- [DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75](DIALOGUE-PC-ATTRIBUTE-CONDITIONS-BASE-75.md): Dialogue answers that test the player's attributes compare the base value, so a Fortify or Drain Attribute does not change which answer is given
- [DIALOGUE-RANK-WITHOUT-FACTION-67](DIALOGUE-RANK-WITHOUT-FACTION-67.md): An answer that asks for a faction rank without naming a faction is given to people without a faction: every one of them answers Background with the faction members' line
- [DIALOGUE-RING-DISPOSITION-CHECK-60](DIALOGUE-RING-DISPOSITION-CHECK-60.md): Disposition after handing Fargoth his ring needs checking against the original
- [DIALOGUE-TEXT-DEFINES-PARTIAL-67](DIALOGUE-TEXT-DEFINES-PARTIAL-67.md): Incomplete: the text defines %PCCrimeLevel, %PCClothingModifier and the global-variable defines are not filled in an answer
- [DIALOGUE-TOPIC-WHO-60](DIALOGUE-TOPIC-WHO-60.md): Shargam gro-Shagdub answers "Who?" about Ralen Hlaalo right after naming him in his rumors
- [DIALOGUE-WEREWOLF-CONDITIONS-UNANSWERED-69](DIALOGUE-WEREWOLF-CONDITIONS-UNANSWERED-69.md): Dialogue lines whose conditions ask whether someone is a werewolf, or how many people the player killed as a werewolf, are not judged by those conditions
- [DISPOSITION-PRICES-BASE-PERSONALITY-75](DISPOSITION-PRICES-BASE-PERSONALITY-75.md): A Fortify Personality or Fortify Luck on the player changes neither disposition, prices nor persuasion: their base values are used
- [DISTRICT-NEW-FIGHT-ATTACKERS-ON-SAME-MAP-RELOAD-67](DISTRICT-NEW-FIGHT-ATTACKERS-ON-SAME-MAP-RELOAD-67.md): After a teleport inside Plaza Brindisi Dorom the guards and high ordinators attack the player together with the fabricants
- [DISTRICT-PLACED-THINGS-NO-ROW-67](DISTRICT-PLACED-THINGS-NO-ROW-67.md): In Mournhold's districts no container, item, activator or door sign can be aimed at: their rows are keyed as a room's, and the game outdoors asks for the cells around the player
- [DOCK-GREETING-OUT-OF-REACH-67](DOCK-GREETING-OUT-OF-REACH-67.md): Since v0.0.67 the dock guard waits at the plank out of the greeting's reach of where the opening walk stops, and the race menu does not open
- [DOCK-GUARD-WALK-HELD-AT-PIECE-JOINT-68](DOCK-GUARD-WALK-HELD-AT-PIECE-JOINT-68.md): The dock guard's first walk of a new game can be held about 10 units short of the foot of the plank, where two dock pieces meet
- [DOOR-LOAD-DISABLED-STILL-USED-68](DOOR-LOAD-DISABLED-STILL-USED-68.md): A load door switched off by its script still shows its prompt and can be used
- [DOOR-LOAD-LOCKS-MISSING-51](DOOR-LOAD-LOCKS-MISSING-51.md): Load doors ignore the original game's locks: every door into a room opens, locked or not
- [DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75](DOOR-OWNER-OPEN-IN-DATA-NOT-CARRIED-75.md): An owned door that the data leave unlocked and untrapped has no owner in the door table, so picking it after a script or the Lock effect locks it is no trespass
- [DOOR-TRAPS-NOT-SPRUNG-55](DOOR-TRAPS-NOT-SPRUNG-55.md): Trapped doors and containers open without their trap
- [DREMORA-STUCK-ON-ROCK-78](DREMORA-STUCK-ON-ROCK-78.md): A Dremora in the Ashlands stays on top of a rock while it fights
- [DROP-CHIM-REFUSED-59](DROP-CHIM-REFUSED-59.md): Dropping an item on a streamed outdoor map is refused: Cannot place items in this area yet
- [DROP-ONLY-WHAT-IS-CARRIED-68](DROP-ONLY-WHAT-IS-CARRIED-68.md): A scripted Drop puts on the ground what the actor holds of the item and no more; OpenMW makes up the rest (a freed slave leaves one bracer, not two)
- [DROP-REFUSED-CENSUS-ROOM-67](DROP-REFUSED-CENSUS-ROOM-67.md): Dropping an item in the first room of the Census and Excise Office is refused with "Cannot place items in this area yet; kept."
- [DROP-ROOM-BRUSH-ENTITY-59](DROP-ROOM-BRUSH-ENTITY-59.md): Dropping an item in a converted room is refused: Item path or footprint obstructed
- [DROP-STACK-ONE-ROW-PER-UNIT-59](DROP-STACK-ONE-ROW-PER-UNIT-59.md): Dropping a stack drops one piece per key press, each its own ground item, so the map's ground item limit (32) fills with single coins
- [DROPPED-LIGHT-NO-EFFECTS-61](DROPPED-LIGHT-NO-EFFECTS-61.md): A carriable light that is dropped shows no flame and gives no light where it lies
- [DROWNING-FACTS-NEVER-LEAVE-SAVE-79](DROWNING-FACTS-NEVER-LEAVE-SAVE-79.md): Every actor that was once under water leaves an entry in the saved game that is never removed
- [DRUM-WAIT-UNSTUCK-REPEATED-72](DRUM-WAIT-UNSTUCK-REPEATED-72.md): In Akulakhan's Chamber the player standing inside the exit drum is moved out of a solid twelve times in about 17 seconds as its inner doors turn back
- [EFFECT-FIXED-FLAGS-MISSING-73](EFFECT-FIXED-FLAGS-MISSING-73.md): Spellmaking and Enchanting offer every range for every effect and show magnitude or duration on effects that have none
- [ENCUMBRANCE-INCOMPLETE-61](ENCUMBRANCE-INCOMPLETE-61.md): Carry weight is only half there: no burden shown, no message over the limit, Burden and Feather do nothing, and the kinds of item are capped
- [ENDGAME-CHAMBER-COLLAPSE-63](ENDGAME-CHAMBER-COLLAPSE-63.md): The ending in the Heart Chamber cannot play: the heart cannot play its death animation and the chamber's collapse is not animated
- [ENEMY-HEALTH-BAR-62](ENEMY-HEALTH-BAR-62.md): In a fight with a cliff racer the HUD shows no enemy health bar
- [ENGINE-ANGLEMOD-RANGE-35](ENGINE-ANGLEMOD-RANGE-35.md): anglemod returned 360 for -360 and passed NaN and out-of-range values on
- [ENGINE-QC-ARGS-SYSERROR-35](ENGINE-QC-ARGS-SYSERROR-35.md): Bad QuakeC sound arguments stopped the program; lightstyle had no range check
- [EQUIP-ACTION-REGRESSION-62](EQUIP-ACTION-REGRESSION-62.md): Some weapons, armour and clothing show no Equip action in the inventory (the census office dagger reads "Actions unavailable for this item")
- [EQUIP-SHARDAXE-REFUSED-61](EQUIP-SHARDAXE-REFUSED-61.md): Equipping the iron shardaxe is refused while the iron longsword can be equipped
- [ESCORT-RUNS-WHERE-ORIGINAL-WALKS-76](ESCORT-RUNS-WHERE-ORIGINAL-WALKS-76.md): An escort runs while it leads the player instead of walking
- [ESS-IMPORT-CLOCK-GLOBAL-NONFINITE-UNNAMED-77](ESS-IMPORT-CLOCK-GLOBAL-NONFINITE-UNNAMED-77.md): Importing an original-game save whose calendar or clock value is not a finite number stops with an unclear error naming only a key
- [ESS-IMPORT-NONFINITE-CHARGE-77](ESS-IMPORT-NONFINITE-CHARGE-77.md): Importing an original-game save with an impossible item charge value left a half-written report and blocked a retry
- [EXPANSION-SCRIPTS-NOT-ATTACHED-66](EXPANSION-SCRIPTS-NOT-ATTACHED-66.md): The scripts of the people, creatures and objects that Tribunal and Bloodmoon place are not attached, also in the expansion rooms the image holds
- [FABRICANTS-STAY-DRAWN-IN-FIGHT-67](FABRICANTS-STAY-DRAWN-IN-FIGHT-67.md): Two verminous fabricants that a script keeps out of the world stay drawn while they fight
- [FACTION-EXPEL-MESSAGE-64](FACTION-EXPEL-MESSAGE-64.md): An expulsion from a faction shows no message to the player
- [FACTION-STATS-PAGE-64](FACTION-STATS-PAGE-64.md): The stats page shows no factions, ranks, reputation or bounty
- [FALL-LANDING-KNOCKDOWN-62](FALL-LANDING-KNOCKDOWN-62.md): A hard landing does not knock the player or an actor down, and an NPC's landing plays no landing sound
- [FARGOTH-STASH-STUMP-69](FARGOTH-STASH-STUMP-69.md): Fargoth's hiding place, the hollow treestump in Seyda Neen, is drawn but cannot be opened, so the stash of the quest cannot be found
- [FIGHT-STANCE-KEY-IGNORED-WHILE-RUNNING-67](FIGHT-STANCE-KEY-IGNORED-WHILE-RUNNING-67.md): While the run key is held, the key that readies the fight stance does nothing
- [FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72](FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72.md): When Dagoth Ur's first form dies in the Facility Cavern, the death sparkles his script enables and plays do not appear
- [FIRST-KILL-SPHERES-STILL-BLOCK-72](FIRST-KILL-SPHERES-STILL-BLOCK-72.md): After Dagoth Ur's first form dies, the two spherical doors turn open but still block the player: the Heart Ring behind them cannot be reached or taken
- [FOCUS-EYE-INSIDE-ACTOR-BOX-68](FOCUS-EYE-INSIDE-ACTOR-BOX-68.md): The use key goes to a creature instead of the door under the crosshair when the player stands inside the creature's use box: the Unmarked Shipwreck's trapdoor cannot be used while a dreugh is near
- [FOCUS-IGNORES-SNEAK-EYE-74](FOCUS-IGNORES-SNEAK-EYE-74.md): While sneaking, the use key's focus was worked out from the standing eye height, not from the lower eye the view is drawn from
- [FOLLOW-DONE-READS-AS-TRAVEL-74](FOLLOW-DONE-READS-AS-TRAVEL-74.md): A finished follow order reads as a finished travel order to scripts
- [FOLLOWER-ARRIVES-IN-PLAYER-WAY-74](FOLLOWER-ARRIVES-IN-PLAYER-WAY-74.md): A follower carried through a door into a narrow corridor arrives in front of the player and blocks the way on
- [FOLLOWER-FALLS-BEHIND-ON-WALK-74](FOLLOWER-FALLS-BEHIND-ON-WALK-74.md): A follower can fall far behind the player on a walk through a busy corridor and is then left behind at the next door
- [FOLLOWER-SPEED-NOT-FROM-STATS-76](FOLLOWER-SPEED-NOT-FROM-STATS-76.md): A follower walks and runs at one fixed speed instead of its own
- [FOLLOWER-STANDS-AFTER-DOOR-74](FOLLOWER-STANDS-AFTER-DOOR-74.md): A follower carried through a door with the player stops following once it arrives in the new area
- [GETANGLE-PLAYER-Z-READS-OBJECT-AXIS-67](GETANGLE-PLAYER-Z-READS-OBJECT-AXIS-67.md): A script reading the player's angle on the z axis gets a value 90 degrees off the view
- [GETEFFECT-TABLE-84-OF-143-68](GETEFFECT-TABLE-84-OF-143-68.md): GetEffect knew 84 of the game's 143 magic effects, three of them by another name than their game setting id
- [GETPCSLEEP-NOT-CARRIED-OUT-67](GETPCSLEEP-NOT-CARRIED-OUT-67.md): Resting never wakes the scripts that wait for the player's sleep: the Dark Brotherhood never attacks a resting player
- [GETWATERLEVEL-COLUMN-NOT-ROOM-67](GETWATERLEVEL-COLUMN-NOT-ROOM-67.md): GetWaterLevel reads the water in the player's column, not the room's own level, so it reads 0 in Old Mournhold: Temple Sewers West, whose water lies under every placement: the Black Dart gang's script then sets their health to 0 on arrival and the lit torches switch to burned out
- [GODMODE-COMBAT-DAMAGE-61](GODMODE-COMBAT-DAMAGE-61.md): With god mode on, a fight's blows still take the player's health and kill the player
- [GODMODE-LAVA-DEATH-62](GODMODE-LAVA-DEATH-62.md): The player can die in a lava pool with god mode on
- [GOLD-PILE-TAKEN-AS-ONE-ITEM-75](GOLD-PILE-TAKEN-AS-ONE-ITEM-75.md): A pile of gold taken from the world is carried as one item of its own and does not add to the player's gold
- [GUARD-RESIST-ARREST-NOTHING-61](GUARD-RESIST-ARREST-NOTHING-61.md): Choosing to resist arrest in a guard's conversation does nothing: the guard does not attack
- [HAND-TO-HAND-NO-HIT-64](HAND-TO-HAND-NO-HIT-64.md): Fists rarely land and do almost nothing, even after the stats are raised during the fight
- [HANDS-KEY-LOST-IN-AUTOSAVE-FRAME-74](HANDS-KEY-LOST-IN-AUTOSAVE-FRAME-74.md): The hands-up key pressed while an autosave is written can be lost, so a carried light stays unlit
- [HANDS-STATE-LOST-THROUGH-DOORS-67](HANDS-STATE-LOST-THROUGH-DOORS-67.md): A readied spell stance turns into a weapon or fists stance after the player goes through a door into a building
- [HEART-TAKES-NO-BLOW-75](HEART-TAKES-NO-BLOW-75.md): Akulakhan's Chamber: the player's blows do not reach the Heart of Lorkhan, while Dagoth Ur can be struck
- [INTRO-CAMERA-GATING-38](INTRO-CAMERA-GATING-38.md): Opening vanity and third-person cameras expose an unselected default race
- [INVENTORY-CATALOG-LOOKUP-40](INVENTORY-CATALOG-LOOKUP-40.md): Inventory catalogue lookup and name sorting use an equality-only comparison
- [INVENTORY-CATALOGUE-PARTIAL-54](INVENTORY-CATALOGUE-PARTIAL-54.md): The item catalogue holds Morrowind items only: no lockpicks, probes, repair tools, apparatus or carried lights
- [INVENTORY-EQUIP-KINDS-NOT-YET-67](INVENTORY-EQUIP-KINDS-NOT-YET-67.md): Arrows and bolts, lockpicks and probes cannot be equipped from the inventory, and repair tools cannot be used
- [INVENTORY-ITEM-MODEL-PATH-59](INVENTORY-ITEM-MODEL-PATH-59.md): The inventory catalogue refuses every item whose world model comes from the item model table (progs/items/)
- [INVENTORY-LOAD-RISES-ON-DROP-72](INVENTORY-LOAD-RISES-ON-DROP-72.md): The carried load rises while items are dropped from the inventory (877 shown)
- [INVENTORY-OPEN-COST-MANY-KINDS-61](INVENTORY-OPEN-COST-MANY-KINDS-61.md): With hundreds of kinds of item the inventory takes seconds to open, and every Tab reads the item file again
- [INVISIBILITY-NEVER-BROKEN-75](INVISIBILITY-NEVER-BROKEN-75.md): The player's Invisibility lasts its whole duration even through casting, attacking and using or taking items
- [ITEM-ADDED-COPIES-TAKE-ONE-COPYS-WEAR-74](ITEM-ADDED-COPIES-TAKE-ONE-COPYS-WEAR-74.md): Copies added to an item whose only copy is partly used or damaged take that copy's wear
- [ITEM-AIM-UNDER-OTHERS-69](ITEM-AIM-UNDER-OTHERS-69.md): The Iron Dagger on the Census and Excise Office table is hard to aim at: the items around and over it take the aim
- [ITEM-LAST-COPY-WORN-AS-WHOLE-74](ITEM-LAST-COPY-WORN-AS-WHOLE-74.md): A partly used or damaged copy that becomes an item's only copy is worn as a whole one
- [ITEM-NAMELESS-NO-NAME-SHOWN-69](ITEM-NAMELESS-NO-NAME-SHOWN-69.md): A takeable item whose record has no name shows an empty title when aimed at and gives no notice when taken, where OpenMW shows its record id
- [ITEM-NAMELESS-NOT-TAKEN-69](ITEM-NAMELESS-NOT-TAKEN-69.md): Takeable items whose record has no name (the burned-out torches of the Temple Sewers West in Old Mournhold) cannot be aimed at or taken
- [ITEM-SCRIPT-RUNS-TWICE-72](ITEM-SCRIPT-RUNS-TWICE-72.md): With Wraithguard worn, Keening can hurt the player after an area change: the worn item's script also runs a second time without its worn state
- [ITEM-SPELL-CASTING-NO-DROP-72](ITEM-SPELL-CASTING-NO-DROP-72.md): The item "FOR SPELL CASTING" cannot be dropped from the inventory
- [JOURNAL-BOOK-32-QUESTS-59](JOURNAL-BOOK-32-QUESTS-59.md): The journal book lists only the quests of the old 32-slot table, although every quest's stage is now kept
- [JOURNAL-LOWER-INDEX-ENTRY-64](JOURNAL-LOWER-INDEX-ENTRY-64.md): A Journal command at or below the quest index adds no entry, no finished or restart mark and no notice
- [JOURNAL-NO-ROW-NOTICE-76](JOURNAL-NO-ROW-NOTICE-76.md): A quest stage without its own journal text still brings up the journal notice and adds a blank dated entry
- [JOURNAL-TOPICS-NOT-FROM-SAVED-ENTRIES-78](JOURNAL-TOPICS-NOT-FROM-SAVED-ENTRIES-78.md): The journal's topics index from an imported save shows only topics met after the start, though the save's dated entries are all there
- [JOURNEY-STEP7-FIGHT-NO-DAMAGE-71](JOURNEY-STEP7-FIGHT-NO-DAMAGE-71.md): In the opening journey's fight step the summoned guard fights but takes no health off the player, since v0.0.71-dev2
- [KEY-ONLY-LOCK-PICKABLE-75](KEY-ONLY-LOCK-PICKABLE-75.md): A lock held by its key alone (lock level 0 with a key) can be picked; the original allows only the key or an Open spell
- [LAVA-NO-DAMAGE-63](LAVA-NO-DAMAGE-63.md): Lava does no damage and is not drawn in the Red Mountain lava pool
- [LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74](LIGHTHOUSE-SKILL-BOOK-NO-FOCUS-74.md): In the Seyda Neen lighthouse the Unarmored skill book on the table cannot be aimed at: the use key finds nothing at its spot
- [LOAD-JOINS-READ-OLD-LIST-REROLL-75](LOAD-JOINS-READ-OLD-LIST-REROLL-75.md): Loading a saved game during play rolls levelled creature points again: the cells around the player join while the previous game's change list is still in use, so points that gave nothing get creatures whose rolls are not kept
- [LOADED-ITEMS-NOT-WEIGHED-61](LOADED-ITEMS-NOT-WEIGHED-61.md): After loading a save of another character the carried weight reads 0 until the next place load
- [LOADOUT-LIGHT-AND-ARENA-RETURN-78](LOADOUT-LIGHT-AND-ARENA-RETURN-78.md): A practice loadout leaves the light in the left hand to the character's own weapon, and an Arena visit switches the loadout off
- [LOCKED-CONTAINERS-NEVER-OPEN-67](LOCKED-CONTAINERS-NEVER-OPEN-67.md): Locked containers never open: no key, lockpick or Open spell works on them
- [LOOT-STACK-TAKEN-ONE-BY-ONE-76](LOOT-STACK-TAKEN-ONE-BY-ONE-76.md): Taking a stack from a body's loot window with the mouse takes the items one at a time
- [MAGIC-ABSORB-CASTER-GAINS-NOTHING-72](MAGIC-ABSORB-CASTER-GAINS-NOTHING-72.md): An Absorb effect takes from its target but gives the one who cast it nothing
- [MAGIC-ACTIVE-EFFECTS-CAP-32-75](MAGIC-ACTIVE-EFFECTS-CAP-32-75.md): Only 32 magic effects can be active on the player at once: a potion drunk or a lasting spell received beyond them does nothing, without a word
- [MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74](MAGIC-ACTOR-MAGICKA-NOT-LOWERED-74.md): Damage, Drain and Absorb Magicka cast on another character leave its Magicka unchanged
- [MAGIC-BOUND-ITEMS-NOT-GIVEN-72](MAGIC-BOUND-ITEMS-NOT-GIVEN-72.md): The Bound spells give no weapon or armour
- [MAGIC-COMMAND-ON-PERSON-74](MAGIC-COMMAND-ON-PERSON-74.md): The Scroll of Greater Domination is used up without either effect landing on a person, and Command Creature stays on a person
- [MAGIC-DAMAGE-ATTRIBUTE-SHORT-74](MAGIC-DAMAGE-ATTRIBUTE-SHORT-74.md): A Damage Attribute spell or scroll cast on another character lowers the attribute far less than its magnitude over its duration
- [MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72](MAGIC-DEAD-CASTER-SPELLS-KEEP-ACTING-72.md): A spell cast by a person or creature keeps acting on its target after the caster dies; only an Absorb ends
- [MAGIC-EFFECTS-17TH-ACTOR-NOT-AGED-75](MAGIC-EFFECTS-17TH-ACTOR-NOT-AGED-75.md): When more than 16 people and creatures have a spell effect at once, the effects on the 17th and later ones do not run down
- [MAGIC-PARALYZE-DOES-NOT-HOLD-72](MAGIC-PARALYZE-DOES-NOT-HOLD-72.md): A Paralyze effect does not hold its target: the paralysed player still moves, attacks and casts, and a paralysed person or creature keeps moving and fighting
- [MAGIC-SELECT-ITEM-NOT-EQUIPPED-75](MAGIC-SELECT-ITEM-NOT-EQUIPPED-75.md): Selecting a Cast When Used item in the Magic window does not put it on
- [MAGIC-SHELL-ORB-NOT-EGG-67](MAGIC-SHELL-ORB-NOT-EGG-67.md): A spell effect on the player shows the dotted orb instead of the upright egg-shaped shell, and it does not draw properly in first person
- [MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76](MAGIC-STRIKE-TOUCH-AREA-NO-BURST-76.md): An On Strike enchantment or a Touch spell with an area affects only the one struck, not the others in its area around the hit
- [MAGIC-SWIFT-SWIM-NO-EFFECT-72](MAGIC-SWIFT-SWIM-NO-EFFECT-72.md): Swift Swim lands on the player but the swim speed stays the same
- [MAGIC-TOUCH-AREA-ON-OBJECT-NO-BURST-76](MAGIC-TOUCH-AREA-ON-OBJECT-NO-BURST-76.md): A Touch spell with an area cast at a door, a container or an item, with no one in reach, lands on no one around it
- [MAP-CHANGE-TOLD-BY-MODEL-SLOT-68](MAP-CHANGE-TOLD-BY-MODEL-SLOT-68.md): After a map change in a long session, the scripted animations, the animation pickers and the Halloween scene's model names can keep the last map's state, because they tell a new map only by its world model's slot
- [MAP-MENU-BLOCKED-COURTYARD-65](MAP-MENU-BLOCKED-COURTYARD-65.md): In the opening the courtyard announces the map, but the map key stays blocked until the opening ends
- [MAP-PLACES-SHOWN-UNVISITED-67](MAP-PLACES-SHOWN-UNVISITED-67.md): The map shows places the player has never visited (Pelagiad, the Moonmoth Legion fort)
- [MARKS-SUMMON-CARRIERS-NOT-LIVE-63](MARKS-SUMMON-CARRIERS-NOT-LIVE-63.md): The guarded items whose taking summons a guardian are not live references, so the summon never comes
- [MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74](MELEE-BLOCKED-BLOW-NO-WEAPON-USE-74.md): A blocked or fully resisted melee blow of the player trains no weapon skill
- [MERCHANT-RESTOCK-WARES-RUN-OUT-75](MERCHANT-RESTOCK-WARES-RUN-OUT-75.md): A merchant's restocking wares run out after enough purchases and never come back
- [MODREGION-KEEPS-UNGIVEN-CHANCES-68](MODREGION-KEEPS-UNGIVEN-CHANCES-68.md): ModRegion with fewer than ten chances kept the region's own chances for the other weathers and allowed a chance over 100
- [MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68](MWSCRIPT-ABILITY-EFFECTS-NOT-APPLIED-68.md): The attribute, skill, health, magicka and fatigue effects of an ability, disease or curse a script adds are not applied, and GetEffect and GetSpellEffects do not see such always-active effects (GetEffect asks only about the player)
- [MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68](MWSCRIPT-ACTOR-SETTINGS-NOT-USED-68.md): SetHello, SetFlee and ModFlee keep their value but nothing uses it: the greeting distance and the decision to flee stay those of the game data
- [MWSCRIPT-ADDITEM-NO-EQUIP-68](MWSCRIPT-ADDITEM-NO-EQUIP-68.md): A person given an item by a script or a dialogue result does not put it on when it is better than what it wears
- [MWSCRIPT-AIWANDER-NOT-SAVED-68](MWSCRIPT-AIWANDER-NOT-SAVED-68.md): A wander a script gives an actor is not kept in a saved game and is centred on the placed spot; after a follow or escort ends the package reads as travel; Face turns at once
- [MWSCRIPT-CAST-PARTIAL-68](MWSCRIPT-CAST-PARTIAL-68.md): A script's Cast lands on the player only for stat and cure spells, with no resistance to its damage and no bolt; ExplodeSpell sends no bolt for Target effects
- [MWSCRIPT-CASTPENALTY-SIGN-74](MWSCRIPT-CASTPENALTY-SIGN-74.md): GetCastPenalty returns the Sound effect's magnitude as a positive value
- [MWSCRIPT-CELLCHANGED-ATTACH-OUTSIDE-MAP-CHANGE-76](MWSCRIPT-CELLCHANGED-ATTACH-OUTSIDE-MAP-CHANGE-76.md): An object's script attached outside a map change (a placed or moved actor, a creature that interrupts a rest) reads CellChanged as 1 on its first run
- [MWSCRIPT-CELLCHANGED-ON-LOAD-75](MWSCRIPT-CELLCHANGED-ON-LOAD-75.md): After a save is loaded, every script reads CellChanged as 1 on its first run, so an untaken Ring of Azura in the Facility Cavern disables itself on a reload
- [MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68](MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68.md): CellChanged does not read 1 when the player walks from one outdoor cell into the next within the same map
- [MWSCRIPT-CELLCHANGED-PCADD-FIRST-RUN-76](MWSCRIPT-CELLCHANGED-PCADD-FIRST-RUN-76.md): An item's script started from the player's inventory reads CellChanged as 1 on its first run in any frame
- [MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76](MWSCRIPT-CELLCHANGED-STARTSCRIPT-FIRST-RUN-76.md): A script started by another script or a dialogue answer reads CellChanged as 1 on its first run, where the original reads 1 only when the player's cell changed in that frame
- [MWSCRIPT-CELLCHANGED-VOLATILE-54](MWSCRIPT-CELLCHANGED-VOLATILE-54.md): CellChanged made the sound-marker scripts volatile: 85 percent of Vivec's per-frame script work
- [MWSCRIPT-COMBAT-MARKS-PLAYER-ONLY-68](MWSCRIPT-COMBAT-MARKS-PLAYER-ONLY-68.md): GetAttacked, HitOnMe, HurtStandingActor and HurtCollidingActor count only what the player does or where the player stands, not other people and creatures
- [MWSCRIPT-CONSOLE-LOCAL-NAMES-63](MWSCRIPT-CONSOLE-LOCAL-NAMES-63.md): Show and ShowVars cannot name a script's local variables: Show reads globals only, ShowVars lists the locals by slot number, and ToggleScripts flips the saved scripts switch
- [MWSCRIPT-DATA-UNKNOWN-NAMES-48](MWSCRIPT-DATA-UNKNOWN-NAMES-48.md): Four Bloodmoon scripts read names declared nowhere in the game data and do not compile
- [MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68](MWSCRIPT-DERIVED-MAXIMA-NOT-FOLLOWED-68.md): Maximum magicka and maximum fatigue do not follow an attribute a script changes (Intelligence; Strength, Willpower, Agility, Endurance)
- [MWSCRIPT-DISABLE-LOST-LEDGER-FULL-66](MWSCRIPT-DISABLE-LOST-LEDGER-FULL-66.md): When the world change list is full, a script's Disable or SetDelete is not done
- [MWSCRIPT-FATIGUE-KNOCKOUT-FIGHT-ONLY-68](MWSCRIPT-FATIGUE-KNOCKOUT-FIGHT-ONLY-68.md): An actor whose fatigue a script takes below zero falls unconscious only while it fights, and a script's change of the player's fatigue is lost while he fights
- [MWSCRIPT-FORCED-STANCE-ACTORS-68](MWSCRIPT-FORCED-STANCE-ACTORS-68.md): ForceSneak and ForceRun on a person or creature change only part of its behaviour: no sneaking stance or speed, and no run while following or escorting
- [MWSCRIPT-FORCEGREETING-TALK-RULES-68](MWSCRIPT-FORCEGREETING-TALK-RULES-68.md): A script's ForceGreeting opens no conversation with a creature or with a person who is fighting, knocked down or has nothing to say
- [MWSCRIPT-FORCERUN-ACTOR-NO-RUN-69](MWSCRIPT-FORCERUN-ACTOR-NO-RUN-69.md): ForceRun on a person or creature does not make it run: the flag is kept and read back, but it walks its packages at walking speed
- [MWSCRIPT-GETPOS-OTHER-PLACE-ZERO-69](MWSCRIPT-GETPOS-OTHER-PLACE-ZERO-69.md): GetPos and GetAngle read 0 for an object that is in another place than the player's, where the original reads where it stands there
- [MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72](MWSCRIPT-GETPOS-STALE-AFTER-POSITION-72.md): GetPos on a person still reads the old place after Position has moved them
- [MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69](MWSCRIPT-HURTCOLLIDING-TRAPS-NO-HARM-69.md): The spikes, dicers and tenderizers of the Clockwork City do no harm: the script call that hurts whoever touches an object works only on objects with their own entity, and these are drawn as scenery
- [MWSCRIPT-INERT-SEEN-62](MWSCRIPT-INERT-SEEN-62.md): Scripts whose only effect is a message box, a door or item use they take over, or a local the dialogue reads were left out of the build as doing nothing
- [MWSCRIPT-INTERIOR-PLACEMENTS-48](MWSCRIPT-INTERIOR-PLACEMENTS-48.md): Scripted placements in rooms that have no edict are not attached: the engine has no room identity to match them (3,612 of 4,907 bindings are in rooms)
- [MWSCRIPT-LATER-MASTER-SCRIPT-61](MWSCRIPT-LATER-MASTER-SCRIPT-61.md): An object placed in Vvardenfell whose record gets its script from a later master is not attached
- [MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69](MWSCRIPT-MAIN-RANDOM100-NOT-ROLLED-69.md): The global Random100 is never rolled: the game's main script sets it to a new number from 0 to 100 every frame, and a script that reads it always reads 0
- [MWSCRIPT-MEMBER-LOOKUP-COST-66](MWSCRIPT-MEMBER-LOOKUP-COST-66.md): A script reading or writing another object's variable walks the instance table and the parking store for the object: with the tables sized for the whole game the walk grows to hundreds of instances and thousands of parked objects, in 307 every-frame operations
- [MWSCRIPT-MEMBER-QUIET-READER-66](MWSCRIPT-MEMBER-QUIET-READER-66.md): A script that reads another object's variable can sleep through a change that object's own script makes to it: such a change does not wake quiet scripts
- [MWSCRIPT-MEMBER-READS-ID-AS-SCRIPT-66](MWSCRIPT-MEMBER-READS-ID-AS-SCRIPT-66.md): A script's read or write of another object's local variable finds nothing: the engine takes the object row's id as its script, so the read gives 0 and the write is dropped (Dagoth Ur's shield never follows the Heart's count)
- [MWSCRIPT-MISSING-FUNCTIONS-63](MWSCRIPT-MISSING-FUNCTIONS-63.md): Game scripts call MWScript functions the interpreter does not carry out yet: those calls do nothing and read 0 (69 scripts after the first v0.0.63 batch, most of them in Mournhold and Solstheim)
- [MWSCRIPT-MOVED-ACTOR-PLACE-LOST-79](MWSCRIPT-MOVED-ACTOR-PLACE-LOST-79.md): A person or creature a script moves outdoors stands at the old place again after the area has been left
- [MWSCRIPT-MOVER-TURN-WRONG-AXIS-70](MWSCRIPT-MOVER-TURN-WRONG-AXIS-70.md): A script's Rotate or SetAngle about x or y turns a scripted object drawn as scenery about the wrong axis: a bar counter flap twists about its length instead of lifting on its hinge
- [MWSCRIPT-NPC-STATS-SKIP-FIGHT-68](MWSCRIPT-NPC-STATS-SKIP-FIGHT-68.md): An attribute or skill a script sets or changes on an NPC or creature does not reach its fighting, which keeps the game data's values
- [MWSCRIPT-OLD-CONFIG-OFF-57](MWSCRIPT-OLD-CONFIG-OFF-57.md): An install whose saved config holds aw_mwscript 0 keeps compiled scripts off after the default turned on
- [MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76](MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76.md): Loading a saved game where Dagoth Gares is dead shows his death message box again
- [MWSCRIPT-ONPCHITME-NEVER-SET-68](MWSCRIPT-ONPCHITME-NEVER-SET-68.md): The script variable OnPCHitMe is never set: a script that waits for the player to strike its actor never sees the blow
- [MWSCRIPT-PACKAGE-DONE-UNWIRED-69](MWSCRIPT-PACKAGE-DONE-UNWIRED-69.md): A script's GetAIPackageDone always reads not done and GetCurrentAIPackage none, so a script walk that waits for each AITravel leg never goes past its first
- [MWSCRIPT-PACKAGE-END-NO-FALLBACK-69](MWSCRIPT-PACKAGE-END-NO-FALLBACK-69.md): After a scripted travel, follow or escort has ended, the actor stands where it is and still reports that package, where the original returns it to its own wander
- [MWSCRIPT-PLACE-NO-MODEL-62](MWSCRIPT-PLACE-NO-MODEL-62.md): A script cannot place an NPC or a creature whose record has no placed reference in Vvardenfell
- [MWSCRIPT-PLACE-OTHER-KINDS-62](MWSCRIPT-PLACE-OTHER-KINDS-62.md): A script cannot place an activator, a container or a levelled creature list yet
- [MWSCRIPT-PLACE-ROOM-CREATURE-NOTHING-70](MWSCRIPT-PLACE-ROOM-CREATURE-NOTHING-70.md): A script's PlaceAtPC or PlaceAtMe of a creature the game places only in rooms makes nothing: the Dremora Lord of the cursed shrine offerings, the dwarven ghost of the cursed coins, the ancestor ghosts of Ibar-Dad and the ash zombie that attacks a sleeping player never appear
- [MWSCRIPT-PLAYBINK-SKIP-FLAG-68](MWSCRIPT-PLAYBINK-SKIP-FLAG-68.md): A video started by a script can always be skipped, also the ones the original plays to the end without a skip
- [MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68](MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68.md): PlayGroup and LoopGroup play only on a person or creature with a converted skeleton: animated objects and the player do not play the group, and the start mode is not read
- [MWSCRIPT-PLAYGROUP-FRAME-OBJECTS-68](MWSCRIPT-PLAYGROUP-FRAME-OBJECTS-68.md): A script's PlayGroup or LoopGroup on an object drawn as a placement of an outdoor frame (Mournhold's districts) changes nothing: Azura in the Temple Courtyard keeps her placed look through her appearance and departure at the end of Tribunal's main quest
- [MWSCRIPT-POSITION-ROOM-ROTATION-68](MWSCRIPT-POSITION-ROOM-ROTATION-68.md): A script's Position ignores its rotation argument and always moves the player to the outdoor point, also from inside a room
- [MWSCRIPT-POSITIONCELL-NPC-62](MWSCRIPT-POSITIONCELL-NPC-62.md): A script or a dialogue answer that moves an NPC or a creature to another place (PositionCell) does nothing
- [MWSCRIPT-POSITIONCELL-OUTDOOR-62](MWSCRIPT-POSITIONCELL-OUTDOOR-62.md): An NPC or a creature a script sends outdoors appears there only while its home area is loaded
- [MWSCRIPT-REFUSED-SCRIPT-COUNT-58](MWSCRIPT-REFUSED-SCRIPT-COUNT-58.md): The compiled game scripts are refused at load since the dialogue result scripts joined the file: no script runs
- [MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68](MWSCRIPT-REPUTATION-DISPOSITION-PARTIAL-68.md): ModReputation changes only the player's reputation, not a person's, and GetDisposition reads the base value without the race, faction, reputation and personality terms
- [MWSCRIPT-RESURRECT-LIVING-AND-ROOM-69](MWSCRIPT-RESURRECT-LIVING-AND-ROOM-69.md): Resurrect also resets a living person or creature to its game data, and one brought back inside a room is gone until the room is entered again, then stands where the game data puts it
- [MWSCRIPT-RESURRECT-LOADED-ONLY-68](MWSCRIPT-RESURRECT-LOADED-ONLY-68.md): Resurrect brings back only an NPC or creature loaded in the player's map, not one elsewhere and not the player
- [MWSCRIPT-ROTATE-NO-ENTITY-59](MWSCRIPT-ROTATE-NO-ENTITY-59.md): A script's Rotate on a streamed outdoor object without an entity is not carried out: the object does not turn
- [MWSCRIPT-ROTATE-PLACED-ITEM-72](MWSCRIPT-ROTATE-PLACED-ITEM-72.md): A script's Rotate on a loose item drawn in the world does nothing: the Ring of Azura does not spin
- [MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66](MWSCRIPT-SETHEALTH-ZERO-NO-DEATH-66.md): A script's SetHealth 0 leaves the actor alive: its health reads 0 but it stays standing and fighting (Dagoth Ur after the end script, the dreamer workers after the Heart)
- [MWSCRIPT-SETPCCRIMELEVEL-FIGHTS-GO-ON-69](MWSCRIPT-SETPCCRIMELEVEL-FIGHTS-GO-ON-69.md): A crime level a script sets to 0 clears the bounty, but the people who attacked the player for the crime go on fighting and stay alarmed
- [MWSCRIPT-SMALL-DIFFERENCES-68](MWSCRIPT-SMALL-DIFFERENCES-68.md): Small differences of script functions: GetPCTraveling always 0, GetWeaponType for lockpicks and probes, GetInterior in the Mournhold districts, GetDetected by creatures, PlayBink always skippable, PCExpell without its message, PayFine keeps the weapon out, SetPCCrimeLevel 0 keeps witness marks
- [MWSCRIPT-SOUND-NO-ENTITY-72](MWSCRIPT-SOUND-NO-ENTITY-72.md): A script's 3D sound on a named object that has no entity of its own (a scripted door or other scenery) is not played
- [MWSCRIPT-STANDING-NOT-SAVED-57](MWSCRIPT-STANDING-NOT-SAVED-57.md): The players standing the scripts change (crime level, reputation, faction ranks, expelled marks, faction reputation) is not in saved games
- [MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68](MWSCRIPT-STARTCOMBAT-FOUR-FIGHTERS-68.md): A script's StartCombat is refused once four fighters are in the fight, and an actor not loaded near the player starts no fight
- [MWSCRIPT-STARTSCRIPT-NO-TARGET-68](MWSCRIPT-STARTSCRIPT-NO-TARGET-68.md): A global script started from an object's script or a conversation does not take that object or speaker as its own, so its calls that name no object act on nothing
- [MWSCRIPT-STATE-NOT-SAVED-48](MWSCRIPT-STATE-NOT-SAVED-48.md): The compiled scripts' values (globals, object and script locals, journal indexes) are not in saved games
- [MWSCRIPT-STOPCOMBAT-OTHER-SIDE-68](MWSCRIPT-STOPCOMBAT-OTHER-SIDE-68.md): A script's StopCombat ends only the actor's own fight: the actor it fought and that actor's allies go on attacking it
- [MWSCRIPT-STOPCOMBAT-UNWIRED-62](MWSCRIPT-STOPCOMBAT-UNWIRED-62.md): A script's StopCombat never ended a fight: the combat layer's end of one actor's fight was never connected to it
- [MWSCRIPT-TELEPORT-LEVITATE-SWITCHES-UNREAD-68](MWSCRIPT-TELEPORT-LEVITATE-SWITCHES-UNREAD-68.md): Disable/EnableTeleporting and Disable/EnableLevitation are kept and saved but nothing reads them: the engine has no Mark, Recall, Intervention or Levitate for them to stop
- [MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69](MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69.md): The scripts' time of day and date never follow the game clock, so night events such as Fargoth's walk to his hiding place never start
- [MWSCRIPT-UNPLACED-RECORD-SCRIPTS-61](MWSCRIPT-UNPLACED-RECORD-SCRIPTS-61.md): Scripts of records that are never placed in a cell (items carried, given or sold, actors from levelled lists) are compiled but never run
- [MWSCRIPT-WATER-LEVEL-STATIC-67](MWSCRIPT-WATER-LEVEL-STATIC-67.md): The water levers of Old Mournhold do not move the water: SetWaterLevel and ModWaterLevel are not carried out, because a room's water is fixed in its converted map
- [NEWGAME-OPENING-UNRESTRICTED-64](NEWGAME-OPENING-UNRESTRICTED-64.md): After New Game the opening runs as a free game: the dock guard stays idle on the pier, the race menu never opens, the pier and the census office hold nothing
- [NEWGAME-STATE-RESET-62](NEWGAME-STATE-RESET-62.md): A New Game started from the menu after playing leaves the fireplace of the Census and Excise Office unlit
- [NIGHT-EYE-DETECT-NO-EFFECT-71](NIGHT-EYE-DETECT-NO-EFFECT-71.md): Night Eye and the Detect effects have no effect: the view does not brighten and the map shows nothing detected, also for the werewolf's own vision
- [NPC-FACTION-REPUTATION-NOT-DERIVED-75](NPC-FACTION-REPUTATION-NOT-DERIVED-75.md): A faction member's reputation is the stored value instead of the one worked out from the faction rank
- [NPC-GEAR-CONDITION-NOT-KEPT-73](NPC-GEAR-CONDITION-NOT-KEPT-73.md): Other characters' worn armour pieces never lose condition when struck, and their weapon and shield are back at full condition every time they are loaded for a fight
- [NPC-NO-STORM-FACE-SHIELD-76](NPC-NO-STORM-FACE-SHIELD-76.md): Other people do not shield their faces in a storm; only the player's character does
- [OBJECT-ENABLE-NOT-DRAWN-65](OBJECT-ENABLE-NOT-DRAWN-65.md): Objects switched back on by a script stay invisible: the release papers in the census office can be read but are not drawn on the table
- [ONPCEQUIP-NOT-RESET-OFF-SLOT-70](ONPCEQUIP-NOT-RESET-OFF-SLOT-70.md): A worn item's script still reads it as worn after another item takes its slot or it is dropped: only the Unequip action told it
- [ONPCHITME-PEACEFUL-ACTOR-FIGHTS-BACK-68](ONPCHITME-PEACEFUL-ACTOR-FIGHTS-BACK-68.md): An actor whose script answers the player's blow and whose Fight is 0 fights back when struck, where the original leaves the answer to the script
- [OPENING-CAPTAIN-HINT-SUBTITLE-63](OPENING-CAPTAIN-HINT-SUBTITLE-63.md): The hint about talking to the captain shows as a subtitle instead of the original message box with an Ok button
- [OPENING-FIGHTING-ON-BEFORE-PAPERS-66](OPENING-FIGHTING-ON-BEFORE-PAPERS-66.md): In the opening, fighting is already switched on before the release papers are taken; the original keeps it off from the ship until the papers
- [OPENING-HOLDS-OFF-NEWGAME-64](OPENING-HOLDS-OFF-NEWGAME-64.md): A New Game clears the opening's state right after setting it: the dock guard does not meet the player and no race can be chosen
- [OPENING-SHIP-BLOCKER-NOT-CONVERTED-63](OPENING-SHIP-BLOCKER-NOT-CONVERTED-63.md): The invisible blocker inside the prison ship, one of the opening's 23 blockers, is not converted; the 22 outdoor ones are
- [OPENING-SHIP-GUARD-STEPS-63](OPENING-SHIP-GUARD-STEPS-63.md): On the prison ship the guard waits for the cellmate's warning before he speaks, and the movement hint is a box to close with Enter instead of the original message box
- [OPENING-VANITY-CAMERA-64](OPENING-VANITY-CAMERA-64.md): The idle camera orbit and the view switch run on the prison ship and the pier before the race is chosen
- [OPENING-WEATHER-NOT-CLOUDY-63](OPENING-WEATHER-NOT-CLOUDY-63.md): A new game does not start with the Bitter Coast weather set to cloudy, as the original opening script does
- [OUTDOOR-CONTAINER-AIM-66](OUTDOOR-CONTAINER-AIM-66.md): Containers outdoors (sacks, barrels, crates, chests by the huts and camps) cannot be aimed at, so they never open
- [OUTDOOR-ITEM-CHIM-COPY-STAYS-69](OUTDOOR-ITEM-CHIM-COPY-STAYS-69.md): Outdoors, a takeable item that the world's scenery also places is drawn twice at the same spot, and its scenery copy stays after the item is taken
- [OWN-LIST-REGEN-NOT-ACTING-70](OWN-LIST-REGEN-NOT-ACTING-70.md): The regenerations in a character's own spell list in the game data do not act: some creatures and people never regenerate
- [OWNED-FACTION-RANK-GLOBAL-IGNORED-67](OWNED-FACTION-RANK-GLOBAL-IGNORED-67.md): A faction-owned container or item is free to take for any member of the faction, whatever rank its placement asks, and a placement freed by a global variable stays owned
- [PERSUASION-BROKEN-62](PERSUASION-BROKEN-62.md): Persuasion in dialogue does nothing: Admire and Intimidate return to the topic list, Taunt shows nothing
- [PHYSICS-GRAVITY-SCALE-36](PHYSICS-GRAVITY-SCALE-36.md): Gravity is Quake's 800 although the world is scaled 0.25: jumps and falls are several times faster than the original
- [PICKUP-PLACED-E-NO-TAKE-58](PICKUP-PLACED-E-NO-TAKE-58.md): The activate key on a placed item in reach takes nothing
- [PIT-DUEL-TAP-LOST-78](PIT-DUEL-TAP-LOST-78.md): A quick attack tap by the guest in a cable duel could be lost when its press and release both arrived before the host's next step
- [PLACED-ITEMS-OUTDOORS-FIRST-FRAME-59](PLACED-ITEMS-OUTDOORS-FIRST-FRAME-59.md): Outdoors no placed items are drawn after a teleport or load: the table is read before the player stands at the arrival
- [PLACED-ITEMS-ROOM-RESET-59](PLACED-ITEMS-ROOM-RESET-59.md): Entering a room with placed items drawn resets the machine to the boot screen
- [PLACED-PIT-AXE-NO-FOCUS-61](PLACED-PIT-AXE-NO-FOCUS-61.md): The iron shardaxe in the Seyda Neen pit is drawn but shows no item box and cannot be taken
- [PLANT-BOX-AIM-69](PLANT-BOX-AIM-69.md): The plants that open as containers outdoors can only be aimed at their centre point; with a box of their own they would hide what stands inside them
- [PLAYER-ANIM-GROUPS-NOT-PLAYED-66](PLAYER-ANIM-GROUPS-NOT-PLAYED-66.md): The player body does not play every animation group of the original player files
- [PLAYER-DEATH-LIMBO-35](PLAYER-DEATH-LIMBO-35.md): After the player dies there is no way out: the game stays in a limbo with no reload or retry
- [PLAYER-FIRST-BLOW-STRUCK-TWICE-74](PLAYER-FIRST-BLOW-STRUCK-TWICE-74.md): The player's first blow on someone in no fight, while no other fight is on, is struck twice: a second roll at no strength follows at once (with a bow, a second arrow at no draw)
- [PLAYER-FORTIFY-END-AS-DAMAGE-61](PLAYER-FORTIFY-END-AS-DAMAGE-61.md): When a Fortify Attribute effect on the player ends, the character sheet keeps it as a raised modifier and records the drop as damage
- [PLAYER-HEALTH-OVER-MAX-63](PLAYER-HEALTH-OVER-MAX-63.md): The player starts with health above its maximum (100 of 40) and restoring the stats keeps it there
- [PLAYER-HITS-WEAK-AT-MAX-72](PLAYER-HITS-WEAK-AT-MAX-72.md): With the player's attributes at their maximum, a "Spriggan" and a wolf on Solstheim still take many hits to kill
- [PLAYER-JUMP-ORIGINAL-RULES-48](PLAYER-JUMP-ORIGINAL-RULES-48.md): The jump height and in-air control are still Quake's, not the original's Acrobatics, load and fatigue rules
- [PLAYER-JUMP-THIRDPERSON-38](PLAYER-JUMP-THIRDPERSON-38.md): Third-person player jump animation is missing
- [PLAYER-MELEE-MISSES-LOW-CREATURE-73](PLAYER-MELEE-MISSES-LOW-CREATURE-73.md): Standing, the player's melee blows miss a low creature such as a kwama forager; crouched they hit
- [PLAYER-MOVEMENT-STATS-PARITY-39](PLAYER-MOVEMENT-STATS-PARITY-39.md): Walking/running use fixed debug speeds and do not apply original stats or running fatigue
- [PLAYER-RANGED-SHOT-MISSING-70](PLAYER-RANGED-SHOT-MISSING-70.md): The player cannot shoot a bow, a crossbow or a thrown weapon: the attack does nothing
- [PLAYER-READY-MOVEMENT-39](PLAYER-READY-MOVEMENT-39.md): Third-person player cannot move with fists drawn
- [PLAYER-READY-WATER-MOVEMENT-38](PLAYER-READY-WATER-MOVEMENT-38.md): Readied weapon or torch appears to allow walking on water
- [PLAYER-SHOT-RELEASE-AT-SWING-HIT-70](PLAYER-SHOT-RELEASE-AT-SWING-HIT-70.md): The player's shot leaves at the swing's hit moment instead of at the bow, crossbow or throw group's own release moment
- [PLAYER-SHOT-ROLLED-AS-HAND-TO-HAND-74](PLAYER-SHOT-ROLLED-AS-HAND-TO-HAND-74.md): The player's bow shot is rolled with Hand-to-hand and a hit does a fist's fatigue damage instead of the arrow's damage
- [PLAYER-SHOT-ROUND-NOT-KEPT-70](PLAYER-SHOT-ROUND-NOT-KEPT-70.md): A round the player shoots into an actor never turns up in that actor's inventory
- [PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74](PLAYER-SHOT-ROUND-ORDINARY-NOT-READ-74.md): The player's shot judges only the bow or crossbow as an ordinary weapon, never the arrow or bolt
- [PLAYER-SNEAK-NOT-HELD-69](PLAYER-SNEAK-NOT-HELD-69.md): The sneak key no longer keeps the player crouched, and the third-person player body shows no crouch animation
- [PLAYER-SPELLS-NOT-SAVED-70](PLAYER-SPELLS-NOT-SAVED-70.md): The player's spells beyond those character creation gives (bought, given by a script, a disease caught) are lost when a saved game is loaded
- [PLAYER-START-SPELLS-NOT-KNOWN-61](PLAYER-START-SPELLS-NOT-KNOWN-61.md): Character creation never puts the race, birthsign and class spells and abilities on the player record, so they cannot be cast or apply
- [PLAYER-WALK-SPEED-SLOW-51](PLAYER-WALK-SPEED-SLOW-51.md): The starting walk speed feels very slow; check it against the original and OpenMW
- [POSITIONCELL-PLAYER-POINT-IGNORED-72](POSITIONCELL-PLAYER-POINT-IGNORED-72.md): The player moved by PositionCell into a room arrives at the room's own arrival point, not at the point given
- [POWER-COOLDOWN-NOT-SAVED-66](POWER-COOLDOWN-NOT-SAVED-66.md): Power cooldowns are not saved and not reset by a new game: a save and reload makes a used power ready again
- [PRISON-SHIP-ITEMS-TAKEABLE-65](PRISON-SHIP-ITEMS-TAKEABLE-65.md): On the prison ship the spoons, plates and other dishes can be taken with the activate key
- [QC-AW-FLAME-SPAWN-32](QC-AW-FLAME-SPAWN-32.md): Every aw_flame entity prints load errors: the game logic has no aw_flame spawn function or aw_flame_size/aw_flame_shape fields
- [QUICKLOAD-EMPTY-ROOM-SPAWN-BLOCKED-67](QUICKLOAD-EMPTY-ROOM-SPAWN-BLOCKED-67.md): A quick load into a room without scenery reports a blocked spawn although the player is restored in place
- [QUICKSAVE-FAILURE-NOT-ON-SCREEN-79](QUICKSAVE-FAILURE-NOT-ON-SCREEN-79.md): A failed quick save leaves no message on the picture, only a console line
- [RACE-RESIST-NOT-ON-SPELL-DAMAGE-64](RACE-RESIST-NOT-ON-SPELL-DAMAGE-64.md): A race ability that resists an element does not reduce spell damage of that element
- [RANDOM-STREAMS-SAME-EVERY-BOOT-67](RANDOM-STREAMS-SAME-EVERY-BOOT-67.md): Every session rolls the same fight dice and script random numbers, because the game's random streams start from fixed values at each start of the game
- [READY-MAGIC-SHOWS-WEAPON-65](READY-MAGIC-SHOWS-WEAPON-65.md): Readying magic (R by default) raises the equipped weapon instead of the spell-casting hands
- [REGION-INDEX-BASE-ONLY-68](REGION-INDEX-BASE-ONLY-68.md): In an image with the expansions, a script's ChangeWeather and ModRegion changed another region than the one it names: the end of the main quest changed the Grazelands' weather instead of Red Mountain's, and Mournhold's weather lines did nothing
- [RENDER-METADATA-29](RENDER-METADATA-29.md): Native renderer metadata warns as an unknown QuakeC field
- [REPAIR-HELD-GEAR-UNDONE-BY-FIGHT-SHEET-75](REPAIR-HELD-GEAR-UNDONE-BY-FIGHT-SHEET-75.md): A repair of the weapon in hand or the worn shield is undone by the next swing, change of gear or save while the fight's sheet is still kept (in a fight, a weapon readied, or fatigue not yet full)
- [REPAIR-ROW-CONDITION-POINT-LOST-73](REPAIR-ROW-CONDITION-POINT-LOST-73.md): The repair lists show a piece's condition one point below its information box, and a successful repair can lose a point of what it adds
- [REPAIR-WORN-COPY-NOT-LISTED-70](REPAIR-WORN-COPY-NOT-LISTED-70.md): With two or more copies of a weapon or armour piece carried, the worn copy's wear is not shown or mended by the repair list
- [RESIST-NORMAL-WEAPONS-61](RESIST-NORMAL-WEAPONS-61.md): Ghosts and other creatures that resist normal weapons take full damage from ordinary weapons, with no "no effect" message
- [REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75](REST-AGGRESSIVE-NEARBY-NOT-REFUSED-75.md): A rest or wait is allowed next to an aggressive actor that has not started fighting the player yet
- [REST-BED-RENT-GLOBAL-NOT-READ-75](REST-BED-RENT-GLOBAL-NOT-READ-75.md): A rented room's bed stays someone else's after the rent: the rest rule does not read the global the rent sets
- [REST-CENSUS-NO-CELL-ID-61](REST-CENSUS-NO-CELL-ID-61.md): The rest window offers Rest in the Census and Excise Office, a cell the game marks as no sleeping
- [REST-CUT-NO-CREATURE-67](REST-CUT-NO-CREATURE-67.md): A wilderness rest that is cut short brings no creature and no message
- [REST-CUT-TOO-OFTEN-67](REST-CUT-TOO-OFTEN-67.md): Wilderness rests are cut short by a creature far more often than the original's one in four
- [REST-HOURS-NPC-EFFECTS-NOT-RUN-75](REST-HOURS-NPC-EFFECTS-NOT-RUN-75.md): The hours of a training (and of a rest, wait, ride or jail stay) run only the player's timed effects: a summoner's 60-second summon still fights after a training's two hours
- [REST-OWNED-BED-ALWAYS-REFUSED-62](REST-OWNED-BED-ALWAYS-REFUSED-62.md): Someone else's bed was always refused; in the original sleeping in it is a crime only when someone sees it
- [REST-REFUSED-AT-ANY-DISTANCE-76](REST-REFUSED-AT-ANY-DISTANCE-76.md): Resting is refused while any fighter is anywhere in the area, however far away, where the original only counts enemies nearby
- [ROOM-AIM-ROWS-OUTDOORS-AFTER-COURTYARD-68](ROOM-AIM-ROWS-OUTDOORS-AFTER-COURTYARD-68.md): After a visit to the courtyard, the Census and Excise Office's back room answers the use key with the town's outdoor rows, so its items have no focus row
- [ROOM-CONTAINER-AXIS-BOX-TAKES-AIM-75](ROOM-CONTAINER-AXIS-BOX-TAKES-AIM-75.md): In a room, a turned container stacked on another takes the use key and the overlay while the crosshair is on the side of the container below it
- [ROOM-HALL-OF-MINISTRY-RATS-NOT-DISABLED-67](ROOM-HALL-OF-MINISTRY-RATS-NOT-DISABLED-67.md): Mournhold Temple: Hall of Ministry holds seven Infected Rats at the start of a new game, and one attacks: their script should keep them away until the Crimson Plague quest
- [ROOM-NORENEN-DUR-ATRONACHS-DIE-67](ROOM-NORENEN-DUR-ATRONACHS-DIE-67.md): Norenen-dur, Basilica of Divine Whispers: two of its three atronachs are dead seconds after they attack, without the player striking
- [ROOM-SCRIPTED-ACTIVATOR-NO-USE-68](ROOM-SCRIPTED-ACTIVATOR-NO-USE-68.md): Inside a room a scripted activator drawn as a room placement shows its name but takes no use: the Halls of Penumbra's ice wall cannot be used with the Flaming Eye, so The Ritual of the Sun cannot go on
- [SAVE-ACTOR-BLOCK-OVERFLOW-59](SAVE-ACTOR-BLOCK-OVERFLOW-59.md): A full actor record pool (128 actors) can exceed the save's 32 KB actor block, which would refuse the save (calculated, not measured)
- [SAVE-ACTOR-ROWS-BOUND-UNDER-GAME-66](SAVE-ACTOR-ROWS-BOUND-UNDER-GAME-66.md): The world change list holds at most 8,192 actor rows while the game places about 13,800 actor references
- [SAVE-ACTOR-ROWS-EXPANSION-ROOMS-66](SAVE-ACTOR-ROWS-EXPANSION-ROOMS-66.md): A save is refused once an NPC was in a room of an expansion: the saved actor rows took place numbers up to the base game's rooms only, and the expansions' rooms are numbered after them
- [SAVE-AUTOSAVE-NOT-WRITTEN-67](SAVE-AUTOSAVE-NOT-WRITTEN-67.md): Autosaves are not written at all in a played game of the v0.0.66 release
- [SAVE-CHANGES-FULL-REFUSES-SAVE-59](SAVE-CHANGES-FULL-REFUSES-SAVE-59.md): When the world change list is full (2,048 entries for all actors and objects), the whole save is refused and the previous one kept
- [SAVE-CONTENT-ID-OMITS-SCRIPT-TABLE-76](SAVE-CONTENT-ID-OMITS-SCRIPT-TABLE-76.md): The save's content id does not cover the script and actor tables, so a build that changed only them reads an earlier save's row-keyed parts as its own rows
- [SAVE-CRIME-MARKS-32-ROWS-66](SAVE-CRIME-MARKS-32-ROWS-66.md): The crime marks table holds 32 NPCs, the 33rd witness takes a bystander's row, and a save keeps at most those 32
- [SAVE-EFFECTS-BLOCK-SIZE-61](SAVE-EFFECTS-BLOCK-SIZE-61.md): Loading a save with a spell effect active loses the effects and the made spells, enchanted items, soul gems and other blocks saved after them
- [SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72](SAVE-EFFECTS-V4-LOST-IN-OLDER-BUILD-72.md): A game saved while an Absorb with a caster is active loses its spell effects and every saved part after them when loaded in an earlier build
- [SAVE-EQUIPMENT-29](SAVE-EQUIPMENT-29.md): Quickload returns with hands and torch put away
- [SAVE-EXPORT-FAILURE-ACCEPTED-65](SAVE-EXPORT-FAILURE-ACCEPTED-65.md): A save is written as good although the changed actors or script values failed to go into it
- [SAVE-INSIDE-SCRIPT-STEP-66](SAVE-INSIDE-SCRIPT-STEP-66.md): A save requested from the console or a menu during a running script step is taken at once instead of at a settled point
- [SAVE-ITEM-INSTANCES-ONE-PER-KIND-66](SAVE-ITEM-INSTANCES-ONE-PER-KIND-66.md): The player's items are saved per kind with one condition and charge, so two copies of the same item cannot keep different states
- [SAVE-ITEM-SCRIPT-LOCALS-66](SAVE-ITEM-SCRIPT-LOCALS-66.md): The script values of items were not saved, and a worn item lost them at every map change
- [SAVE-LAVA-DEATH-LOOP-38](SAVE-LAVA-DEATH-LOOP-38.md): Lava fall can leave an autosave that reloads into repeated death
- [SAVE-LOAD-ACTOR-ROWS-GROW-75](SAVE-LOAD-ACTOR-ROWS-GROW-75.md): After loading a save, the actor change table holds more rows than the save did (97 saved, 114 after the load in Seyda Neen)
- [SAVE-LOAD-TURNS-VIEW-ONE-STEP-79](SAVE-LOAD-TURNS-VIEW-ONE-STEP-79.md): Loading a save turns the view by up to 2.4 degrees
- [SAVE-LOCALS-BOUND-UNDER-GAME-66](SAVE-LOCALS-BOUND-UNDER-GAME-66.md): The saved script locals are bounded at 8,192 values while the base game alone declares 7,388
- [SAVE-MADE-RECORDS-64-CAP-66](SAVE-MADE-RECORDS-64-CAP-66.md): Made spells, enchanted items, potions and filled soul gems are capped at 64 each in the saved game
- [SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76](SAVE-OTHER-BUILD-DROPS-ACTOR-RECORDS-76.md): A save made with another build loses every actor's record and dead count at the load
- [SAVE-PACKAGES-LOAD-READS-64-75](SAVE-PACKAGES-LOAD-READS-64-75.md): A saved game with more than 64 actor travel, follow or escort packages loads with none: the load reads at most 64 packages while the save writes all of them, and refuses the whole block
- [SAVE-REFUSED-MESSAGE-WRONG-REASON-70](SAVE-REFUSED-MESSAGE-WRONG-REASON-70.md): A save refused while the player is in noclip, has a book open or waits for a load says "Save unavailable: complete registration and release first, and check the writable save folder."
- [SAVE-REFUSED-VALUE-RANGE-NIBANI-75](SAVE-REFUSED-VALUE-RANGE-NIBANI-75.md): A save after Nibani Maesa's test in the Urshilaku Camp is refused as a value out of range
- [SAVE-REVEALED-PLACES-128-CAP-66](SAVE-REVEALED-PLACES-128-CAP-66.md): The places a script reveals on the map stop at 128 while the dialogue results alone call ShowMap 249 times
- [SAVE-SCRIPT-ROW-HINT-ONLY-65](SAVE-SCRIPT-ROW-HINT-ONLY-65.md): A saved script's values are matched to the compiled script only by its row: a rebuild in another order drops them
- [SAVE-SELECTED-SPELL-NOT-KEPT-77](SAVE-SELECTED-SPELL-NOT-KEPT-77.md): The selected spell or magic item is not kept in a save, and a load keeps the selection of the game that was running
- [SAVE-STATE-FIXED-CAPS-66](SAVE-STATE-FIXED-CAPS-66.md): The save keeps the changes since a new game in fixed-size parts that are too small for the game, so a save can lose state or be refused
- [SAVE-TAKEN-DISABLED-ONE-FLAG-59](SAVE-TAKEN-DISABLED-ONE-FLAG-59.md): A taken object and an object a script disabled share one flag in the save, so one cannot be told from the other
- [SAVE-TELEPORT-CHECKPOINT-38](SAVE-TELEPORT-CHECKPOINT-38.md): Successful teleport needs a safe destination checkpoint
- [SAY-NO-ENTITY-SILENT-70](SAY-NO-ENTITY-SILENT-70.md): A script's spoken line from a door or other object drawn without an entity of its own is neither heard nor shown
- [SCRIPT-ENABLED-ACTOR-NOT-DRAWN-62](SCRIPT-ENABLED-ACTOR-NOT-DRAWN-62.md): An actor a script enables in a loaded area is not drawn: the falling mage near Seyda Neen falls and dies unseen, his body searchable but invisible
- [SCRIPT-GAINS-PAST-QUEUE-LOST-72](SCRIPT-GAINS-PAST-QUEUE-LOST-72.md): Items the player gains past the eighth in one frame do not start their scripts until the next area change: after the endgame debug start Keening's and Sunder's scripts never write their journal entry
- [SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61](SCRIPT-LOOP-SOUND-DISABLED-OBJECT-61.md): A looping script sound keeps playing after a script disables its object
- [SCRIPTED-EVENT-FALLING-MAGE-61](SCRIPTED-EVENT-FALLING-MAGE-61.md): The falling mage north of Seyda Neen does not fall: he is in the world from the start and his scripted fall does not run
- [SCRIPTED-EVENT-PAST-DRAW-DISTANCE-62](SCRIPTED-EVENT-PAST-DRAW-DISTANCE-62.md): The falling mage near Seyda Neen plays out past the default draw distance: on his platform and for most of his fall he is too far up to be drawn from anywhere the player can stand when his event starts
- [SCRIPTED-PLACED-BODY-NOT-SEARCHED-79](SCRIPTED-PLACED-BODY-NOT-SEARCHED-79.md): A scripted body placed dead in the world does not open when searched
- [SCROLL-CAST-MISSING-64](SCROLL-CAST-MISSING-64.md): Scrolls cannot be cast: a scroll opens like a book and its spell never takes effect
- [SELLUS-GRAVIUS-GREETING-ONLY-64](SELLUS-GRAVIUS-GREETING-ONLY-64.md): Using Sellus Gravius gives only his greeting line instead of his dialogue
- [SERVER-FRAME-ARRIVAL-33](SERVER-FRAME-ARRIVAL-33.md): The server frame costs about 226 ms per frame at the Balmora arrival camera on a slow 68040
- [SERVICE-REFUSAL-UNCLOTHED-60](SERVICE-REFUSAL-UNCLOTHED-60.md): Arrille refuses to barter at disposition 80 (player without clothes)
- [SETPOS-MOVER-NO-ENTITY-68](SETPOS-MOVER-NO-ENTITY-68.md): SetPos does nothing on a scripted object drawn as a room placement without its own entity: the floating crates of Old Mournhold, Forgotten Sewer stay on the floor when the water rises
- [SKILL-BOOKS-MISSING-62](SKILL-BOOKS-MISSING-62.md): Reading a skill book does not raise its skill: the original raises it by one on the first read
- [SKILL-RAISE-NOT-SEEN-62](SKILL-RAISE-NOT-SEEN-62.md): In a playtest of v0.0.61 no skill was ever seen to rise: no skill-increased line and no sound in normal play
- [SNEAK-VIEW-DROP-NOT-ORIGINAL-74](SNEAK-VIEW-DROP-NOT-ORIGINAL-74.md): Sneaking lowers the first person view about four times as far as the original game does
- [SOLSTHEIM-SL0070-SCRIPT-FRAMES-SLOW-77](SOLSTHEIM-SL0070-SCRIPT-FRAMES-SLOW-77.md): On one Solstheim map near Bjorn, script work fills most frames for half a second or longer
- [SPELL-DAMAGE-NO-DEATH-FIGHTS-OFF-72](SPELL-DAMAGE-NO-DEATH-FIGHTS-OFF-72.md): With fights switched off for debugging, a creature hit by a damage spell strong enough to kill it stays standing
- [SPELL-DOT-KILL-NOT-PLAYERS-76](SPELL-DOT-KILL-NOT-PLAYERS-76.md): An actor killed by a damage-over-time spell the player cast does not count as killed by the player
- [SPELL-EFFECTS-TABLE-CUT-64](SPELL-EFFECTS-TABLE-CUT-64.md): Game spells cast nothing: the actor table read only the first 32 sections of the compiled scripts file
- [SPELL-RESISTED-NO-MESSAGE-78](SPELL-RESISTED-NO-MESSAGE-78.md): A spell resisted in full shows no message
- [STEAL-WITNESS-NO-ATTACK-69](STEAL-WITNESS-NO-ATTACK-69.md): NPCs who see the player steal shout but often do not turn hostile; the reaction differs from NPC to NPC and does not follow the original crime rule
- [STEAL-WITNESSED-NO-CRIME-60](STEAL-WITNESSED-NO-CRIME-60.md): Taking an owned item in full view of its owner or other people has no consequence
- [STOLEN-GOODS-SOLD-BACK-TO-OWNER-75](STOLEN-GOODS-SOLD-BACK-TO-OWNER-75.md): An item stolen from a merchant can be sold back to him without consequence
- [STORM-WALK-NOT-SLOWED-68](STORM-WALK-NOT-SLOWED-68.md): Walking into an ash storm, blight storm or blizzard is not slowed, the weathers have no sounds, and guards put their torches away in ash storms
- [SWEEP-ARENA-PIT-TWO-FAIL-54](SWEEP-ARENA-PIT-TWO-FAIL-54.md): dbg sweep reports two failing entities in the Vivec Arena Pit (map vai000) in every session of the Arena Pit images
- [SWIM-PLAYER-DOES-NOT-STAY-AT-DEPTH-68](SWIM-PLAYER-DOES-NOT-STAY-AT-DEPTH-68.md): A player placed deep in the water does not stay at that depth: moments later the player is near the surface or above the water
- [TAKEN-LIGHT-FLAME-STAYS-60](TAKEN-LIGHT-FLAME-STAYS-60.md): Picking up a lit candle leaves its flame floating where it stood
- [TAKEN-LIGHT-OUTDOOR-EFFECTS-UNLINKED-61](TAKEN-LIGHT-OUTDOOR-EFFECTS-UNLINKED-61.md): The flames and night lights of carriable lights outdoors are not tied to the item
- [TAKEN-LIGHT-OUTDOORS-NOT-TAKEN-61](TAKEN-LIGHT-OUTDOORS-NOT-TAKEN-61.md): A carriable light placed outdoors (a lantern in Seyda Neen) cannot be taken
- [TALK-IGNORED-4S-AFTER-WINDOW-74](TALK-IGNORED-4S-AFTER-WINDOW-74.md): Using a person within four seconds of a conversation window opening does nothing
- [TALK-PROMPT-NOT-TALKABLE-54](TALK-PROMPT-NOT-TALKABLE-54.md): The Talk prompt shows for any target with a voice string: hostile, dead, knocked out or without dialogue
- [TAXMAN-BODY-NO-GROUND-UNDER-IT-73](TAXMAN-BODY-NO-GROUND-UNDER-IT-73.md): Processus Vitellius' body in Seyda Neen finds no ground under it, so the game keeps it waiting to fall for as long as the town is loaded
- [TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74](TELEKINESIS-COURTYARD-BARREL-NO-RANGE-74.md): With Telekinesis active, the ring barrel in the Seyda Neen census courtyard cannot be used from farther than the normal reach
- [TELEKINESIS-OUTDOOR-PLANTS-NO-RANGE-74](TELEKINESIS-OUTDOOR-PLANTS-NO-RANGE-74.md): With Telekinesis active, outdoor plants can still only be harvested from the normal reach
- [THIRDPERSON-ANIMS-AUDIT-62](THIRDPERSON-ANIMS-AUDIT-62.md): Third-person actions are not all mapped to the original's animation groups
- [TORCH-HIDES-HELM-62](TORCH-HIDES-HELM-62.md): Holding a torch makes the worn helm disappear from the third-person body and the inventory figure; it returns when the torch is put away
- [TOWN-OUTDOOR-SCRIPTS-NOT-ATTACHED-66](TOWN-OUTDOOR-SCRIPTS-NOT-ATTACHED-66.md): On a town map, scripted objects without an entity are never attached, so their scripts do not run (the falling mage's journal near Seyda Neen)
- [TP-BEING-TRIBUNAL-FALLS-THROUGH-67](TP-BEING-TRIBUNAL-FALLS-THROUGH-67.md): Teleporting to a character in some Tribunal interiors drops the player through the floor (the pawnbroker Ten-Tongues Weerhat, the Assassin)
- [TP-DRAW-WEAPON-LAGS-67](TP-DRAW-WEAPON-LAGS-67.md): In third person, drawing or sheathing the weapon or fists starts late, also when the player stands still
- [TRAINING-TRAVEL-HOURS-NO-REST-75](TRAINING-TRAVEL-HOURS-NO-REST-75.md): Training and paid travel move the clock without the rest those hours give in the original
- [TRAPPED-URN-NO-FOCUS-BOX-72](TRAPPED-URN-NO-FOCUS-BOX-72.md): A trapped urn under the aim shows no name box and no "Trapped" line in a debug session
- [TRAVEL-FARE-NOT-AS-ORIGINAL-75](TRAVEL-FARE-NOT-AS-ORIGINAL-75.md): Travel fares ignore disposition, Mercantile and travelling companions, and the old town-to-town strider ride took no fare
- [TRAVEL-MENU-AFTER-CONVERSATION-75](TRAVEL-MENU-AFTER-CONVERSATION-75.md): The travel menu opens only after the conversation ends, so persuading the provider cannot change the fare
- [TRAVEL-SERVICES-CHIM-51](TRAVEL-SERVICES-CHIM-51.md): Silt strider rides between towns do not work: travel knows only the old Seyda Neen and Balmora town maps, not the CHIM world, and none of the other routes
- [UI-HUD-TOGGLE-KEY-51](UI-HUD-TOGGLE-KEY-51.md): Requested: a key combination (for example Ctrl+Alt+H) that hides and shows the whole HUD in game, the crosshair with it
- [UI-INVENTORY-INTEGRATION-40](UI-INVENTORY-INTEGRATION-40.md): Inventory integration and safe world placement remain incomplete
- [UNDERWATER-BREATH-62](UNDERWATER-BREATH-62.md): Underwater there is no breath meter and no drowning, and Water Breathing is not applied
- [VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72](VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72.md): After switching to third person and back, the first-person view draws the player's own body around the camera and the weapon without arms
- [VIEW-VANITY-UNDOES-SET-VIEW-67](VIEW-VANITY-UNDOES-SET-VIEW-67.md): A turn of the view the game makes while the idle camera orbits is undone: the view goes back to where it faced when the orbit began
- [WAIT-DURING-COMBAT-36](WAIT-DURING-COMBAT-36.md): Waiting is allowed in the middle of a fight
- [WAIT-FEET-IN-WATER-36](WAIT-FEET-IN-WATER-36.md): Waiting is allowed with the feet in water (the original refuses it)
- [WALK-SLOWER-VIEW-TILTED-76](WALK-SLOWER-VIEW-TILTED-76.md): On the ground the player walks and runs slower the more the view is tilted up or down, up to 13 % at the view's limit
- [WALK-WEDGED-BALMORA-CAIUS-77](WALK-WEDGED-BALMORA-CAIUS-77.md): A scripted walk into Balmora gets wedged between a house wall and the hillside short of Caius Cosades's house
- [WATER-GAMEPLAY-PARITY-38](WATER-GAMEPLAY-PARITY-38.md): Water gameplay lacks complete original behavior verification
- [WATER-RIPPLES-UNDER-ACTORS-MISSING-68](WATER-RIPPLES-UNDER-ACTORS-MISSING-68.md): No ripples on the water: a swimmer at the surface or a player walking on water leaves no rings of ripples, which the original draws
- [WATER-WALKING-DEEP-CAST-NOT-REFUSED-68](WATER-WALKING-DEEP-CAST-NOT-REFUSED-68.md): Water Walking cast deep under the water is applied and lifts the player to the surface, where the original refuses the effect
- [WATER-WALKING-NOT-ON-SURFACE-68](WATER-WALKING-NOT-ON-SURFACE-68.md): Water Walking does not hold the player on the water: the effect is in the effects table, but the movement does not read it, so the player swims as without it
- [WEAPON-STRIKE-ENCHANT-NOT-CAST-61](WEAPON-STRIKE-ENCHANT-NOT-CAST-61.md): A weapon's Cast When Strikes enchantment is not cast when the weapon hits
- [WEATHER-STATE-NOT-SAVED-66](WEATHER-STATE-NOT-SAVED-66.md): The current weather and its change in progress are not saved: a load rolls the weather again
- [WEREWOLF-BODY-NOT-DRAWN-63](WEREWOLF-BODY-NOT-DRAWN-63.md): A player turned into a werewolf by a script keeps his own body: the werewolf model is not drawn
- [WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md): In werewolf form the player can still take items, open containers, read books and use activators, the view keeps his own eye height with no werewolf overlay or field of view, the HUD shows no werewolf icon, and the game's werewolf lines are not in the image
- [WEREWOLF-KILLS-NOT-RESET-69](WEREWOLF-KILLS-NOT-RESET-69.md): The werewolf's kill count does not start again at zero when the player changes into the werewolf, so a script that asks for this night's kills reads every kill since the first change
- [WEREWOLF-PLAYER-NO-ATTACK-73](WEREWOLF-PLAYER-NO-ATTACK-73.md): In werewolf form the player cannot attack in first or third person
- [WEREWOLF-ROBE-STATS-ONLY-SPEED-70](WEREWOLF-ROBE-STATS-ONLY-SPEED-70.md): Wearing the werewolf robe given by the debug command raises only Speed in the statistics window; what the original gives for wearing it is not yet checked
- [WEREWOLF-RUN-SPEED-63](WEREWOLF-RUN-SPEED-63.md): A player in werewolf form runs at his normal run speed: the werewolf run multiplier is not applied
- [WEREWOLF-SET-KEPT-WITH-TORCH-68](WEREWOLF-SET-KEPT-WITH-TORCH-68.md): With a torch carried, taking the werewolf robe off by hand kept the werewolf's body and arms in memory until the torch was put away
- [WEREWOLF-STATS-FORTIFY-ON-TOP-69](WEREWOLF-STATS-FORTIFY-ON-TOP-69.md): In werewolf form a fortified attribute stays fortified on top of the werewolf's value: with a birthsign's Speed bonus the werewolf's Speed read 115 where the game's settings give 90
- [WEREWOLF-TABLES-STAY-LOADED-68](WEREWOLF-TABLES-STAY-LOADED-68.md): After the change back from the werewolf form its two animation tables stay loaded until the game is closed
- [WEREWOLF-TRANSFORM-RULES-PARTIAL-68](WEREWOLF-TRANSFORM-RULES-PARTIAL-68.md): Turning into a werewolf changes only the stats and takes the gear off: health, the readied spell, temporary effects, the closed windows and the witnesses of the change are not carried
- [WORLD-BUTTONS-62](WORLD-BUTTONS-62.md): Buttons and levers that should act do nothing, for example the Ghostgate gate buttons on both sides
- [WORLD-OBJECT-STATE-NOT-SAVED-59](WORLD-OBJECT-STATE-NOT-SAVED-59.md): World objects taken or moved are not remembered: they come back when the cell or room reloads, and saves do not keep them

Related bugs in other categories:

- [CONSOLE-COMMAND-SHADOWED-BY-CVAR-36](CONSOLE-COMMAND-SHADOWED-BY-CVAR-36.md): dbg combat and dbg animkit options never ran: their console commands share a name with a cvar, so Quake refused the command and the cvar answered
- [ENGINE-FPU-UNIMPL-31](ENGINE-FPU-UNIMPL-31.md): Every-frame math traps on a real 68040 (sin+cos become cexp)

<!-- END GENERATED CATEGORY -->
