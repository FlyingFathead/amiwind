# PLAYER-MOVEMENT-FRAME-SKIP-39: Third-person Nord and Khajiit fast movement loses smooth foot animation

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 4 times; something has to be done

- Reported with v0.0.39-rc1 at 2026-10-13 (time not recorded): Maintainer identifies v0.0.38 as last known good fast gait. RC1 has few poses; sample coverage and speed-linked playback both need repair checks. Maintainer comparison, not independent acceptance.
- Reported with v0.0.39-rc1 at 2026-10-13 (time not recorded): Source candidate: two male bodies retain full8/6 gait plus punch within512 KiB;83 affected tests pass. Target/native/visual/all-appearance/RC2-package acceptance pending.
- Reported with v0.0.39-rc2 at 2026-10-13 (time not recorded): All 20 body pairs pass binary checks; prior bake failure retained. Full 8/6 gait declarations do not establish speed-linked smoothness or native/package/maintainer acceptance.
- Reported with v0.0.39-rc2 at 2026-10-14 (time not recorded): Maintainer repeats poor third-person running and asks whether frames were removed. Historical RC1 loss confirmed; sealed RC2: all 20 distinct 8/6 poses verified. Displayed gait still unaccepted.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 17 October 2026, in v0.0.42 |
| Last checked | 14 October 2026, in v0.0.39-rc2, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.39-rc2 (40 releases); the last look: a sighting, 14 October 2026. |
| Filed | By the maintainer, on 14 October 2026, time not recorded, in v0.0.39 |
| Closed | Not closed |
| Where | Third-person Nord and Khajiit walking/running, fists lowered and readied |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 13 October 2026, in v0.0.39-rc1 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.39-rc1, v0.0.39-rc2 (last seen) |
| Severity | high: Visible RC1 player/NPC presentation failure reported by the maintainer. |
| Family | First-person hands and torch (`torch-hands`) |
| Feature | Player movement (`movement`) |
| Playtest version | v0.0.39-rc1 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | Maintainer named RC1; the exact running image and binary were not independently read back for this report. |
| Platform or emulator | unknown (Emulator not restated for this specific observation.) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-13 | v0.0.39-rc1 | noticed | v0.0.39-rc1 | - | - | - | maintainer | - |
| 2026-10-13 | v0.0.39-rc1 | seen again | - | - | - | - | - | Maintainer identifies v0.0.38 as last known good fast gait. |
| 2026-10-13 | v0.0.39-rc1 | seen again | - | - | - | - | - | Source candidate: two male bodies retain full8/6 gait plus punch within512 KiB;83 affected tests pass. |
| 2026-10-13 | v0.0.39-rc2 | seen again | - | - | - | - | - | All 20 body pairs pass binary checks; prior bake failure retained. |
| 2026-10-14 | v0.0.39 | filed | - | - | - | - | the maintainer | - |
| 2026-10-14 | v0.0.39-rc2 | seen again | - | - | - | - | - | Maintainer repeats poor third-person running and asks whether frames were removed. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-13: reported in v0.0.39-rc1
- 2026-10-13: seen again in v0.0.39-rc1: Maintainer identifies v0.0.38 as last known good fast gait.
- 2026-10-13: seen again in v0.0.39-rc1: Source candidate: two male bodies retain full8/6 gait plus punch within512 KiB;83 affected tests pass.
- 2026-10-13: seen again in v0.0.39-rc2: All 20 body pairs pass binary checks; prior bake failure retained.
- 2026-10-13: DOCS-CHANGELOG-STALE-39 and DOCS-RC1-PREFLIGHT-39: PLAYER-MOVEMENT-FRAME-SKIP-39 (2026-10-13, RC2 follow-up): Open RC1 repeat and RC2 blocker: fast movement appears to use only a couple of poses rather than the earlier rapid foot ...
- 2026-10-14: seen again in v0.0.39-rc2: Maintainer repeats poor third-person running and asks whether frames were removed.
- 2026-10-14: PLAYER-MOVEMENT-FRAME-SKIP-39: original reference and measurement labels: Original Nord male/Barbarian/Steed physical lowered/ready gait controls are recorded with matching displayed attributes and original clothes.
- 2026-10-14: Development audit: PLAYER-MOVEMENT-FRAME-SKIP-39: sealedRC2 actual vertices/declarations show8walk/ 6run poses in all20normal bodies and matching ready gait.
- 2026-10-15: 15 October 2026 - complete carrier and expanded contact findings: PLAYER-MOVEMENT-FRAME-SKIP-39: All 243 current-source player resources pass independent serialized readback.
- 2026-10-15: NPC-ANIMATION-OFFSET-40: rotating simplification offsets: v0.0.40-dev2 source correction: simplified actor vertices now carry their rest-pose offsets with the source triangle's rotation and scale.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 4 times; something has to be done](#persisting-reported-4-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Current-source asset readback: 15 October 2026](#current-source-asset-readback-15-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [RC1 maintainer evidence, 13 October 2026](#rc1-maintainer-evidence-13-october-2026)
- [Pose coverage and speed-linked playback, 13 October 2026](#pose-coverage-and-speed-linked-playback-13-october-2026)
- [Earlier all-appearance failure, 13 October 2026](#earlier-all-appearance-failure-13-october-2026)
- [Corrected RC2 all-body result and seam limits, 13 October 2026](#corrected-rc2-all-body-result-and-seam-limits-13-october-2026)
- [Post-pin RC2 package observation, 14 October 2026](#post-pin-rc2-package-observation-14-october-2026)
- [Development audit, 14 October 2026](#development-audit-14-october-2026)
- [Nord gait diagnostic, 14 October 2026](#nord-gait-diagnostic-14-october-2026)
- [Original gait reference and measurement correction, 14 October 2026](#original-gait-reference-and-measurement-correction-14-october-2026)
- [Animation transfer defect, 15 October 2026](#animation-transfer-defect-15-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Current-source asset readback: 15 October 2026

The complete player conversion and independent serialized checks pass for
20 appearances across normal, torch, swimming and inventory companions.
All 243 files (100 models) match their producer hashes and metadata. The
Argonian male retains 122 frames, including eight walk and six run samples
in both ordinary and ready movement. These bytes match the preceding checked
asset set; no frames were removed by this source follow-up. Native gait,
physical input and matched original-game acceptance remain open.

## Symptom

Fast third-person movement no longer has the earlier quick foot animation and looks like skipped frames. The maintainer additionally describes the run as two frames.

## Where

Third-person Nord and Khajiit walking/running, fists lowered and readied. Reported on 13 October 2026 in v0.0.39-rc1.

## How it happened

Replay of the RC1 player-body frame fitter with actual geometry counts reduces requested normal walk/run from eight/six poses to two/two for Nord and Khajiit. Ready walk/run remain eight/six. Draw/lower action grids multiply the normal movement counts, so the budget fitter preferentially removes their poses. The inherited alias renderer selects supplied frames; it cannot restore absent poses.

## Why it was not caught

Earlier model-budget and scoped native checks did not demonstrate this exact
appearance and behavior. Passing file/layout validation is not visual acceptance.

## Reproduction

Capture Nord and Khajiit at walk and fast run, lowered and readied, with the same speed and normal emulator pacing. Read actual body MDL/ANM counts; compare previous working body and matched OpenMW. Also check draw/lower, punch, jump, camera switches and leg proportions.

## Repair

Source candidate compacts upper-body action grids while preserving normal walk8/run6 and ready walk8/run6, plus authored punch layers. The isolated Nord/Khajiit male output actually contains those groups; this corrects source sample loss without proving target smoothness. Retain movement-speed-linked playback and compare the maintainer-reported v0.0.38 control at normal emulator pacing.

## Verification

Source candidate uses compact draw/lower/punch layer grids while retaining full normal and ready gait. Isolated Nord and Khajiit male bakes/readbacks pass under the exact RC1 budget environment: normal walk8/run6, ready walk8/run6 and authored punch layers;105 frames each,512x96 atlas. Nord has357 triangles and520,564 bytes; Khajiit358 triangles and521,876 bytes, each below512 KiB. Eighty-three affected automated checks pass. These were the first two isolated source-candidate controls; the corrected all-body binary result below extends file coverage. Actual native/visual repair, complete RC2 package readback and maintainer acceptance remain pending.

The maintainer explicitly confirms that the RC1 fight-ready posture is good and must be preserved. This is a scoped posture control; torch holding, leg shape, fast gait and punch acceptance remain separate. The maintainer-reported v0.0.38 working gait remains a comparison requirement, not independent candidate acceptance.

## Prevention

Check the actual extracted package, original identity and normal-speed animation
in addition to model/layout budgets. Preserve earlier working controls.

## RC1 maintainer evidence, 13 October 2026

The original images remain private. Rounded HUD readings are location aids,
not exact source/package bindings or proof of motion.

- Text report: run animation looks like two frames. Source fitter replay independently yields two normal walk/run poses for Nord and Khajiit.

## Pose coverage and speed-linked playback, 13 October 2026

The maintainer reiterates that faster movement previously hastened the foot animation and explicitly identifies v0.0.38 as the last known good comparison. This is maintainer-reported comparison evidence, not an independently reproduced native control. RC1 appears to show only a couple of frames. The source fitter replay independently confirms two normal walk and two normal run samples for Nord and Khajiit. Restoring samples and making playback follow actual movement speed are separate checks: a faster clock cannot restore missing poses. Source presence alone does not establish baked coverage. The isolated two-male-body readback below now confirms restored samples for those bodies; normal-speed native smoothness, other appearances and complete package acceptance remain pending. Check slow walk, ordinary run and convenient debug-fast movement, lowered/readied states and both appearances against the original and exact v0.0.38 control.

## Earlier all-appearance failure, 13 October 2026

The earlier isolated RC2 body run failed on Breton female: the 480 attempt could not fit and the lower-budget retries failed the leg-section guard. Preserve this failure under [BUILD-PLAYER-BODY-BUDGET-FALLBACK-39](BUILD-PLAYER-BODY-BUDGET-FALLBACK-39.md) as historical evidence. The corrected all-body result below supersedes its incomplete-set limit without providing native/visual or package acceptance.

## Corrected RC2 all-body result and seam limits, 13 October 2026

The corrected isolated candidate now passes actual-format model/layout checks for all 20 race/sex body pairs under the unchanged 512 KiB limit. Sixteen exact prior pairs were reused with provenance checks; High Elf, Nord, Orc and Redguard female models were newly baked/read back at 523,464, 522,164, 520,864 and 520,864 bytes respectively, with 104 frames each. Full normal/ready walk 8/run 6 and authored punch declarations are retained. These are body-file checks, not a complete RC2 image or package.

The anatomical leg-section guard now uses labelled leg parts 17–22 in both compared meshes, excluding Khajiit tail part 26 from the width test. Its 75% threshold and the actual model/alias budgets remain unchanged. Thirty-three focused automated checks pass against the exact corrected source snapshot, including the tail/narrow-leg regression. The earlier 83 affected body/animation checks remain separate evidence, not a rerun of the latest full suite.

Read-only section audits still identify possible knee/calf gaps in five fallback bodies. Part extrema extend up to 0.415 units beyond authored bounds; knee/calf 2D section Hausdorff distance increases from about 0.45–0.58 to 1.17–1.83 units. Plain 384 simplification causes most of that increase; contour adjustment adds 0–0.13 units. These are geometry metrics, not proof of a visible hole or an accepted repair. Native silhouette/seam inspection, matched v0.0.38 gait and RC1 ready controls, original-game comparison, memory/performance, exact package and maintainer acceptance remain pending.

## Post-pin RC2 package observation, 14 October 2026

Full gait samples are present in the read-back RC2 body assets, but package presence and scoped punch/water footage do not establish normal-speed fast-gait timing, original speed-linked playback or maintainer acceptance. Preserve the maintainer-reported v0.0.38 comparison and good RC1 ready posture.

These observations were recorded after source pin b6d759052f908f134ad2eaee1abb85c3aba7ca2d. This documentation continuation does not rewrite the sealed source archive, Linux update kit or inspection package. Maintainer acceptance and final v0.0.39 clearance remain pending.


## Development audit, 14 October 2026

A direct read-only audit of the sealed RC2 HDF found eight distinct walk poses and six distinct run poses in all 20 normal bodies, with matching ready-gait counts. This checks actual vertex frames as well as declarations. Historical RC1 full action grids reduced normal gait to two walk/two run poses; compact RC2 grids restored the samples. The speed/root-speed clock and clamp are unchanged from v0.0.38. High speed with low rendering FPS can skip displayed poses, but that possibility is not a diagnosed new regression. Normal-speed matched gait and maintainer acceptance remain open.

## Nord gait diagnostic, 14 October 2026

Test source `90ba44c2cc079de50e50b8e1a8cde76dd2bcf318`, engine SHA-256 `166ffbecbcd399f9d9fe3ed2d5f3bdc259bf17a0bfe7f1e933a1222bf264b2a2`, with the previously delivered v0.0.40-dev1 world. This is an unreleased diagnostic, not a new package or acceptance. The original emulator frames were retained; warp was visibly disabled before recording.

Male Nord physical W input for three seconds moved the readied character while the camera eye changed from local (0,-59,72) to (0,28,79); Shift+W from the same verified camera start reached (-2,405,85). These rounded remote readings describe the camera eye, not the actor or feet. Normal dry WALK movement was verified separately. Lowered walking used the same start, but the lowered run started from the walk endpoint, so it is not an exact paired comparison. Three decoded ready-run frames show changing leg/arm poses and world translation; this is not complete-video smoothness acceptance.

Initial ready captures remained at an endpoint and are excluded as movement evidence. A subsequent placement attempt was rejected inside solid; corrected captures used the existing scene reset and a start-position guard. The sampled clock read 09:31. The remote daynight field describes the separate midday-hold override, not the automatic clock-step setting, so its on value does not show that the requested clock stop failed. Exact original-game alignment and the full normal-speed comparison with the historical v0.0.38 control are still pending. No all-appearance, anatomy, hit/damage, blocking or swimming acceptance follows.

The run closed normally and passed its separate post-exit resource readback. Its played disk is diagnostic evidence only. All related gameplay reports remain open.

## Original gait reference and measurement correction, 14 October 2026

An OpenMW 0.51.0 reference records physical W and Shift+W for three seconds
with fists lowered and drawn. The displayed Nord male, Barbarian, The Steed
attributes match the diagnostic: 60,30,40,30,75,50,30,40; health55 and fatigue180.
The original common shirt, pants and shoes match the body recipe. Hair00 matches;
the reference uses head06 while the prebuilt body uses head01.

The exact compiled coordinate table maps Seyda local coordinates by adding
(-2816,-17920,0) and multiplying by4. The native initial camera eye is rounded
to (-11264,-71915,286); the settled reference eye is
(-11264,-71913.5547,294.2199). Horizontal heading and pitch are zero in original
coordinates; vertical FOV is50.8154 degrees at the matching scene aspect ratio.
The approximately8.2-unit eye-height difference, different travelled positions,
head, weather, active NPCs and rendering differences remain explicit limits.
The reference holds09:31. Do not treat a camera sample as an actor position or
the remote daynight label as the automatic clock-step setting.

Unaltered ready-run frames show raised arms and changed leg poses in both
engines. This is a scoped reference, not an exact frame match, a complete
motion-quality judgement or acceptance of the reported failure. No new
implementation or package is claimed. Next compare motion at measured actual
speeds and phases, preserving the historical v0.0.38 control and these limits.

## Animation transfer defect, 15 October 2026

A separate [converter defect](NPC-ANIMATION-OFFSET-40.md) is reproduced: a
rest-pose simplification offset remains fixed in space while its source limb
rotates. The source correction passes nine focused synthetic checks. This
neither establishes the cause of this playtest report nor verifies a rebuilt
body in game. Preserve the existing ready-pose control, original and historical
comparisons, and the open visual acceptance gates.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: First-person hands and torch (`torch-hands`). First-person hands, punches and the carried torch. See [families](README.md#families).

- [AW-20260928-18](AW-20260928-18.md): Punch blocked after Census office exit
- [BLOCK-HIDES-WEAPON-79](BLOCK-HIDES-WEAPON-79.md): In first person the weapon disappears from the right hand while the shield is raised
- [DEBUG-GALLERY-TIMING-29](DEBUG-GALLERY-TIMING-29.md): Hands unavailable in the combat and torch test rooms
- [DEBUG-TORCH-64](DEBUG-TORCH-64.md): The debug torch no longer lights with V: the console says no light is equipped
- [DEBUG-TORCH-OUT-IN-WATER-73](DEBUG-TORCH-OUT-IN-WATER-73.md): The debug torch goes out in water and is removed from the inventory
- [FIRST-PERSON-BLOCK-ITEM-TABLE-59](FIRST-PERSON-BLOCK-ITEM-TABLE-59.md): The first-person shield block refuses a shield whose model comes from the shared item model table
- [FIRST-PERSON-WEAPON-SETS-MISSING-54](FIRST-PERSON-WEAPON-SETS-MISSING-54.md): First-person hands have only 4 of the 103 original animation groups: no weapon stance or attack, spellcast, hit, swim or storm
- [FP-ARMS-CUT-62](FP-ARMS-CUT-62.md): In first person, looking down shows the forearms ending in mid-air, with no upper arms or shoulders behind them
- [FP-ARMS-LANTERN-NOT-DRAWN-HANDSIMAGE-67](FP-ARMS-LANTERN-NOT-DRAWN-HANDSIMAGE-67.md): On a test build of the per-race first-person hands, the first-person arms, the held lantern and its light are not drawn at all, looking ahead or down; the same walk on the earlier build showed the arm, the lantern and its light
- [FP-ARMS-NO-MODEL-SLOT-67](FP-ARMS-NO-MODEL-SLOT-67.md): After the race or sex is changed several times in one place, the first-person arms turn into an old hand model with holes and the held lantern is not drawn
- [FP-BARE-HAND-OTHER-SKIN-67](FP-BARE-HAND-OTHER-SKIN-67.md): In first person the bare hand of some races has another race's skin and looks gloved, unlike the arm
- [FP-FINGER-COLOUR-79](FP-FINGER-COLOUR-79.md): In first person an Argonian's bare fingers are grey and glitter like metal beside the brown arm
- [FP-FISTS-LUMP-67](FP-FISTS-LUMP-67.md): Drawing the fists in first person shows a lump in the top left corner of the view instead of the fists
- [FP-FOREARMS-BELOW-VIEW-61](FP-FOREARMS-BELOW-VIEW-61.md): In first person only the hands show: the forearms and the sleeves worn on them stay below the view
- [FP-GAUNTLET-BARE-WRIST-79](FP-GAUNTLET-BARE-WRIST-79.md): In first person the bare wrist shows through the cuff of worn gauntlets
- [FP-GUARD-ARMS-BARE-79](FP-GUARD-ARMS-BARE-79.md): In first person the arms are bare while the shield is raised, whatever gauntlets or sleeves are worn
- [FP-HANDS-PER-RACE-67](FP-HANDS-PER-RACE-67.md): In first person the Nord man, the Imperial woman and the Dark Elf and Redguard men show another race's or sex's hand, as the game's records name it, and the skin steps at the wrist
- [FP-KHAJIIT-ARM-RED-79](FP-KHAJIIT-ARM-RED-79.md): In first person a Khajiit man's arm is redder than the game's own picture of it
- [FP-WEAPON-SWAY-60](FP-WEAPON-SWAY-60.md): The weapon in first-person view moves more while walking than in the original
- [HAND-IDLE-BLINK-29](HAND-IDLE-BLINK-29.md): Fists disappear once per idle breathing cycle
- [HAND-PUNCH-COVERAGE-29](HAND-PUNCH-COVERAGE-29.md): Near-plane opening at maximum punch extension
- [HAND-PUNCH-TRANSITION-29](HAND-PUNCH-TRANSITION-29.md): Hands briefly disappear when changing into the punch animation
- [HELD-LIGHT-ALWAYS-TORCH-61](HELD-LIGHT-ALWAYS-TORCH-61.md): Any carried light held in the hand is drawn and lit as a torch
- [HELD-LIGHT-NOT-IN-HAND-65](HELD-LIGHT-NOT-IN-HAND-65.md): An equipped candlestick is not held in the hand; readying shows only the fists
- [HELD-WEAPON-NEAR-CUT-78](HELD-WEAPON-NEAR-CUT-78.md): A long weapon held in first person loses the part nearest to the eye
- [LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67](LIGHT-AND-WEAPON-REPLACE-EACH-OTHER-67.md): With a light and a one-handed weapon equipped together, the two held items replace each other and the light shines from no visible model
- [LIGHT-NOT-PUT-AWAY-BY-KEY-72](LIGHT-NOT-PUT-AWAY-BY-KEY-72.md): A carried light that was put out stays in the hand; only the inventory puts it away
- [LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73](LOOKBOOK-CANDLE-BURNS-OUT-AT-ONCE-73.md): A held Iron Candlestick goes out at once, which fails the look book's held-light page
- [PICKPROBE-DRAWN-EMPTY-HAND-70](PICKPROBE-DRAWN-EMPTY-HAND-70.md): A lockpick or probe held in the hand is drawn as the empty hand and the hands play the punch
- [PLAYER-3P-HELD-ITEM-STALE-65](PLAYER-3P-HELD-ITEM-STALE-65.md): After a new weapon is given and readied, the third-person body still holds the light that was equipped before
- [PLAYER-BODY-LEG-SHAPE-39](PLAYER-BODY-LEG-SHAPE-39.md): Nord player legs appear abnormally thin in RC1
- [PLAYER-EQUIPMENT-NOT-WORN-54](PLAYER-EQUIPMENT-NOT-WORN-54.md): The player body shows no chosen head or hair, no worn clothing or armour and no weapon: it is baked per race and sex with fixed new-game looks
- [PLAYER-LIGHT-WATER-NOT-OUT-73](PLAYER-LIGHT-WATER-NOT-OUT-73.md): A light the player holds stays lit and is kept when the player swims; the original puts it out and takes it from the inventory
- [PLAYER-PARTS-BAKE-REFUSED-59](PLAYER-PARTS-BAKE-REFUSED-59.md): Two body part meshes are refused by the assembled player body's parts library
- [PLAYER-PARTS-HAIR-FALSE-STOP-67](PLAYER-PARTS-HAIR-FALSE-STOP-67.md): The player-view stage stops on two of Tribunal's own Dark Elf hairs, calling them another race's part: their mesh names write the race without its space
- [PLAYER-PUNCH-THIRDPERSON-39](PLAYER-PUNCH-THIRDPERSON-39.md): Third-person punches have no visible player-body attack animation
- [PLAYER-READY-THIRDPERSON-38](PLAYER-READY-THIRDPERSON-38.md): Third-person player lacks fists-up and weapon-draw animation
- [PLAYER-TORCH-THIRDPERSON-38](PLAYER-TORCH-THIRDPERSON-38.md): Player torch and holding pose disappear in third person while light remains
- [TORCH-ACTIVATE-CRASH-25](TORCH-ACTIVATE-CRASH-25.md): Raising the fists and pressing V crashed the game: a dynamic light was marked through a negative collision root
- [TORCH-FLAME-VISIBILITY-29](TORCH-FLAME-VISIBILITY-29.md): Torch flame not visible after changing styles
- [TORCH-FUEL-29](TORCH-FUEL-29.md): Torch never burns out; no unlit or fuel state
- [TORCH-HAND-NORD-29](TORCH-HAND-NORD-29.md): Detached-looking left grip fragment in dev4
- [TORCH-HAND-SEPARATION-29](TORCH-HAND-SEPARATION-29.md): Torch grip and hand appear to break during idle and running
- [TORCH-HAND-TO-HAND-64](TORCH-HAND-TO-HAND-64.md): With a torch equipped the fists cannot fight, raising them brings the torch back and V cannot put it away
- [TORCH-INPUT-29](TORCH-INPUT-29.md): F cannot raise hands; V only prints torch state
- [TORCH-INVENTORY-PICTURE-64](TORCH-INVENTORY-PICTURE-64.md): Unequipping the torch in the inventory still shows a torch in the hand
- [WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73](WEREWOLF-FIRST-PERSON-PAWS-GONE-AFTER-VIEW-SWITCH-73.md): In werewolf form, switching to third person and back to first person leaves the werewolf paws undrawn
- [WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74](WEREWOLF-FIRST-PERSON-SNEAK-PAWS-MISSING-74.md): In werewolf form, sneaking in first person with the claws put away shows no paws, while the original shows them
- [WEREWOLF-FP-CLAWS-NOT-GREY-74](WEREWOLF-FP-CLAWS-NOT-GREY-74.md): In werewolf form the first-person claws are drawn reddish-brown, while the original's first-person texture gives them a neutral dark grey

Related bugs in other categories:

- [NPC-ANIMATION-OFFSET-40](NPC-ANIMATION-OFFSET-40.md): Simplified actor vertices keep a fixed offset while limbs rotate
- [PLAYER-MOVEMENT-STATS-PARITY-39](PLAYER-MOVEMENT-STATS-PARITY-39.md): Walking/running use fixed debug speeds and do not apply original stats or running fatigue
- [PLAYER-READY-MOVEMENT-39](PLAYER-READY-MOVEMENT-39.md): Third-person player cannot move with fists drawn

<!-- END GENERATED CATEGORY -->
