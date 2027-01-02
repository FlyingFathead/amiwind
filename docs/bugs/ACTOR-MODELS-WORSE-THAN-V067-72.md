# ACTOR-MODELS-WORSE-THAN-V067-72: 60 reduced actor models measure worse in the outer-hull check than in v0.0.67: more open edges, more of their joins open, thinner limbs or a changed extent

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.72-dev6 at 2026-12-07 02:28 +0200: The pack guar (creature/r/guar_withpack.nif) measures worse than its v0.0.72-dev1 row in the outer-hull check in the v0.0.72-dev5 and dev6 builds: 5 lost pieces against 2. The development builds ran the check in warning mode, so it did not stop them; with the default mode the build stops after the actor library on this model.
- Reported with v0.0.72-dev7 at 2026-12-07 03:18 +0200: Seen again in v0.0.72-dev7: with the outer-hull check left at its default, the build stopped after the actor library because the guar with its pack lost 5 pieces where its recorded row allows 2. Of 106 measured actor models, 102 do not keep the original's outer measures. The build does not go on until this is settled.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 21 December 2026, in v0.0.75 |
| Last checked | 7 December 2026 01:18 UTC, in v0.0.72-dev7, a report |
| Status reason | Not seen or checked since v0.0.72-dev7 (7 releases); the last look: a sighting, 7 December 2026. |
| Filed | By someone not recorded, on 4 December 2026, time not recorded, in v0.0.72-dev2 |
| Closed | Not closed |
| Where | the actor library, the room batches and the Balmora and Vivec town stages: the reduced creature and character models |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 4 December 2026, in v0.0.72-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.72-dev1 (last seen) |
| Severity | medium: more open seams and thinner limbs on 60 actor models, seen in play as gaps and stick limbs; the build check that stops a model worse than its row was not yet on this line |
| Family | Mesh converter geometry (`converter-geometry`) |
| Feature | The builder, its caches and the gates (`builder`) |
| Playtest version | v0.0.72-dev1 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-04 | v0.0.72-dev2 | filed | - | - | - | - | someone not recorded | - |
| 2026-12-04 | v0.0.72-dev1 | noticed | v0.0.72-dev1 | - | - | - | audit | - |
| 2026-12-07 02:28 +0200 | v0.0.72-dev6 | seen again | - | - | - | - | - | The pack guar (creature/r/guar_withpack.nif) measures worse than its v0.0.72-dev1 row in the outer-hull check in the v0.0.72-dev5 and dev6 builds: 5 lost pieces against 2. |
| 2026-12-07 03:18 +0200 | v0.0.72-dev7 | seen again | 2026_12_07_v0.0.72-dev7_full-v0.0.72-dev7_6d65849 | - | - | - | build | Seen again in v0.0.72-dev7: with the outer-hull check left at its default, the build stopped after the actor library because the guar with its pack lost 5 pieces where its recorded row allows 2. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-04: reported in v0.0.72-dev1
- 2026-12-07 02:28 +0200: seen again in v0.0.72-dev6: The pack guar (creature/r/guar_withpack.nif) measures worse than its v0.0.72-dev1 row in the outer-hull check in the v0.0.72-dev5 and dev6 builds: 5 lost pieces against 2.
- 2026-12-07 03:18 +0200: seen again in v0.0.72-dev7: Seen again in v0.0.72-dev7: with the outer-hull check left at its default, the build stopped after the actor library because the guar with its pack lost 5 pieces where its recorded row allows 2.

<!-- END GENERATED TIMELINE -->

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
- [What was measured](#what-was-measured)
- [Next](#next)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## What was measured

The outer-hull check of the actor models (tools/actor_hull_check.py, the measures of section 7 of
[MODEL_REDUCTION.md](../MODEL_REDUCTION.md)) was run on every actor stage of the v0.0.72-dev1 build (source commit
d47fca2) against the rows of the v0.0.67 release (config/outer-hull-baseline.json at that time). 60 models that fail
the check measure worse than their v0.0.67 row: 12 in the actor library (4 creatures, 8 NPC library models), 19 in the
room batches, 12 in the Balmora town stage and 17 in the Vivec town stage. The models changed between v0.0.67 and
v0.0.72-dev1; the change that made them worse is not named yet. A build that stops on a model worse than its row would
have stopped after each of those stages.

The baseline was then written again from the v0.0.72-dev1 build, so that nothing drifts further from it, and the check
keeps stopping a build on a worse model.

Before and after, per model ("open": open edges of the welded model the original does not have; "joins open": the
share of the joins between parts that are open; "girth": the least girth of a part against the original; "hull": the
share of the original's surface within one unit; "extent": the size per axis against the original):

| Stage | Model | v0.0.67 (before) | v0.0.72-dev1 (after) | Worse in |
| --- | --- | --- | --- | --- |
| actor-library | creature/r/cavemudcrab.nif | open 24, joins 0 % open, girth 0.71, hull 99.7 %, extent 1.00/0.96/1.01 | open 25, joins 0 % open, girth 0.77, hull 99.7 %, extent 1.00/0.98/1.01 | new open edges 25 (baseline 24) |
| actor-library | creature/r/netch_betty.nif | open 125, joins 0 % open, girth 0.94, hull 98.4 %, extent 1.01/1.01/1.00 | open 136, joins 0 % open, girth 0.98, hull 98.6 %, extent 1.01/1.00/1.00 | new open edges 136 (baseline 125) |
| actor-library | creature/r/netch_bull.nif | open 102, joins 69 % open, girth 0.00, hull 69.2 %, extent 1.00/1.00/0.86 | open 102, joins 83 % open, girth 0.00, hull 69.4 %, extent 1.00/1.00/0.86 | 83 % of the seams open (baseline 69 %) |
| actor-library | creature/r/sphere_centurions.nif | open 204, joins 0 % open, girth 0.09, hull 83.8 %, extent 1.00/1.00/1.01 | open 211, joins 0 % open, girth 0.04, hull 82.6 %, extent 1.00/1.01/1.01 | new open edges 211 (baseline 204); hull 82.6 % (baseline 83.8 %); least girth 0.04 (baseline 0.09) |
| actor-library | npc/0e25be585b20dedd | open 47, joins 8 % open, girth 0.14, hull 98.3 %, extent 0.97/0.90/1.00 | open 46, joins 20 % open, girth 0.14, hull 98.4 %, extent 0.97/0.87/1.00 | extent 0.97/0.87/1.00 (baseline 0.97/0.90/1.00); 20 % of the seams open (baseline 8 %) |
| actor-library | npc/697b5e43f14e5f56 | open 16, joins 8 % open, girth 0.01, hull 99.2 %, extent 0.90/0.99/1.00 | open 20, joins 8 % open, girth 0.00, hull 99.1 %, extent 0.90/0.96/1.00 | new open edges 20 (baseline 16) |
| actor-library | npc/795b72e8da35d80f | open 7, joins 18 % open, girth 0.11, hull 100.0 %, extent 0.96/0.99/1.01 | open 7, joins 18 % open, girth 0.00, hull 100.0 %, extent 0.96/1.00/1.01 | least girth 0.00 (baseline 0.11) |
| actor-library | npc/9fe098b045577d29 | open 20, joins 48 % open, girth 0.00, hull 98.5 %, extent 0.99/1.02/1.00 | open 20, joins 47 % open, girth 0.00, hull 98.6 %, extent 0.99/1.04/1.00 | extent 0.99/1.04/1.00 (baseline 0.99/1.02/1.00) |
| actor-library | npc/abfd45f16d6f0ddf | open 106, joins 23 % open, girth 0.00, hull 97.7 %, extent 0.99/1.04/1.00 | open 110, joins 23 % open, girth 0.00, hull 97.5 %, extent 0.99/1.05/1.00 | new open edges 110 (baseline 106) |
| actor-library | npc/c2e2081969790099 | open 40, joins 45 % open, girth 0.32, hull 98.9 %, extent 1.00/0.91/0.98 | open 42, joins 45 % open, girth 0.31, hull 98.9 %, extent 1.00/0.88/0.98 | new open edges 42 (baseline 40); extent 1.00/0.88/0.98 (baseline 1.00/0.91/0.98) |
| actor-library | npc/e2c94e11eda17074 | open 13, joins 32 % open, girth 0.08, hull 98.2 %, extent 0.92/0.90/0.99 | open 15, joins 34 % open, girth 0.14, hull 98.2 %, extent 0.92/0.91/0.99 | new open edges 15 (baseline 13) |
| actor-library | npc/ef778a0799a8053d | open 40, joins 10 % open, girth 0.42, hull 95.8 %, extent 0.93/0.95/1.00 | open 40, joins 15 % open, girth 0.45, hull 95.7 %, extent 0.93/0.96/1.00 | 15 % of the seams open (baseline 10 %) |
| chim-room-batches | resident/aleri aren | open 25, joins 18 % open, girth 0.28, hull 98.9 %, extent 0.91/0.90/1.00 | open 25, joins 20 % open, girth 0.28, hull 99.0 %, extent 0.91/0.92/1.00 | 20 % of the seams open (baseline 18 %) |
| chim-room-batches | resident/bolvus ieneth | open 3, joins 25 % open, girth 0.11, hull 99.5 %, extent 0.95/0.96/0.99 | open 3, joins 19 % open, girth 0.06, hull 99.3 %, extent 0.95/0.98/0.99 | least girth 0.06 (baseline 0.11) |
| chim-room-batches | resident/daglin selarar | open 18, joins 0 % open, girth 0.48, hull 99.2 %, extent 1.00/0.99/1.00 | open 20, joins 0 % open, girth 0.53, hull 99.2 %, extent 1.00/1.00/1.00 | new open edges 20 (baseline 18) |
| chim-room-batches | resident/faldan | open 28, joins 11 % open, girth 0.58, hull 99.8 %, extent 0.97/0.92/1.00 | open 26, joins 15 % open, girth 0.54, hull 99.8 %, extent 0.97/0.93/1.00 | least girth 0.54 (baseline 0.58); 15 % of the seams open (baseline 11 %) |
| chim-room-batches | resident/fryfnhild | open 20, joins 36 % open, girth 0.12, hull 99.8 %, extent 0.98/0.99/1.00 | open 20, joins 40 % open, girth 0.14, hull 99.8 %, extent 0.98/1.02/1.00 | extent 0.98/1.02/1.00 (baseline 0.98/0.99/1.00); 40 % of the seams open (baseline 36 %) |
| chim-room-batches | resident/garry | open 14, joins 0 % open, girth 0.34, hull 99.5 %, extent 1.00/0.95/1.00 | open 15, joins 0 % open, girth 0.35, hull 99.6 %, extent 1.00/0.92/1.00 | new open edges 15 (baseline 14); extent 1.00/0.92/1.00 (baseline 1.00/0.95/1.00) |
| chim-room-batches | resident/garvs ramarys | open 30, joins 43 % open, girth 0.20, hull 99.9 %, extent 0.93/0.98/1.00 | open 30, joins 46 % open, girth 0.20, hull 99.9 %, extent 0.93/0.96/1.00 | 46 % of the seams open (baseline 43 %) |
| chim-room-batches | resident/milara vedran | open 20, joins 40 % open, girth 0.42, hull 99.8 %, extent 0.98/1.02/0.98 | open 21, joins 40 % open, girth 0.42, hull 99.8 %, extent 0.98/1.01/0.98 | new open edges 21 (baseline 20) |
| chim-room-batches | resident/moghakh gro-bagdub | open 65, joins 25 % open, girth 0.17, hull 98.0 %, extent 1.00/1.01/0.98 | open 64, joins 25 % open, girth 0.16, hull 98.3 %, extent 1.00/1.03/0.98 | extent 1.00/1.03/0.98 (baseline 1.00/1.01/0.98) |
| chim-room-batches | resident/nitterius rato | open 20, joins 6 % open, girth 0.30, hull 99.9 %, extent 1.00/1.00/1.00 | open 20, joins 6 % open, girth 0.04, hull 99.8 %, extent 1.00/1.01/1.00 | least girth 0.04 (baseline 0.30); extent 1.00/1.01/1.00 (baseline 1.00/1.00/1.00) |
| chim-room-batches | resident/rernel arano | open 15, joins 9 % open, girth 0.17, hull 99.5 %, extent 1.00/0.97/1.00 | open 13, joins 9 % open, girth 0.17, hull 99.5 %, extent 1.00/0.94/1.00 | extent 1.00/0.94/1.00 (baseline 1.00/0.97/1.00) |
| chim-room-batches | resident/rilasi ralvayn | open 70, joins 22 % open, girth 0.00, hull 99.6 %, extent 0.99/0.97/1.00 | open 71, joins 22 % open, girth 0.00, hull 99.6 %, extent 0.99/0.99/1.00 | new open edges 71 (baseline 70) |
| chim-room-batches | resident/rithrannir | open 56, joins 34 % open, girth 0.60, hull 98.7 %, extent 0.96/1.02/1.00 | open 57, joins 30 % open, girth 0.57, hull 98.6 %, extent 0.96/0.94/1.00 | new open edges 57 (baseline 56); least girth 0.57 (baseline 0.60); extent 0.96/0.94/1.00 (baseline 0.96/1.02/1.00) |
| chim-room-batches | resident/satyana | open 54, joins 27 % open, girth 0.58, hull 99.3 %, extent 1.01/0.94/1.01 | open 53, joins 28 % open, girth 0.46, hull 99.1 %, extent 1.01/0.96/1.01 | least girth 0.46 (baseline 0.58) |
| chim-room-batches | resident/sonummu zabamat | open 18, joins 3 % open, girth 0.53, hull 99.3 %, extent 1.00/1.03/0.98 | open 20, joins 0 % open, girth 0.52, hull 99.3 %, extent 1.00/0.99/0.98 | new open edges 20 (baseline 18) |
| chim-room-batches | resident/thaden ralas | open 19, joins 16 % open, girth 0.00, hull 99.5 %, extent 0.94/1.02/0.99 | open 20, joins 18 % open, girth 0.00, hull 99.6 %, extent 0.94/0.99/0.99 | new open edges 20 (baseline 19) |
| chim-room-batches | resident/urtisa romayn | open 23, joins 29 % open, girth 0.00, hull 98.5 %, extent 0.97/0.91/0.98 | open 23, joins 31 % open, girth 0.00, hull 98.7 %, extent 0.97/0.92/0.98 | 31 % of the seams open (baseline 29 %) |
| chim-room-batches | resident/velsa orethi | open 116, joins 12 % open, girth 0.18, hull 96.4 %, extent 0.94/0.96/1.00 | open 114, joins 12 % open, girth 0.02, hull 96.2 %, extent 0.94/0.96/1.00 | least girth 0.02 (baseline 0.18) |
| chim-room-batches | resident/zebdusipal mantiti | open 8, joins 32 % open, girth 0.08, hull 97.3 %, extent 0.92/1.01/0.99 | open 8, joins 35 % open, girth 0.00, hull 97.3 %, extent 0.92/0.95/0.99 | least girth 0.00 (baseline 0.08); 35 % of the seams open (baseline 32 %) |
| chim-town-balmora | resident/balyn omavel | open 6, joins 41 % open, girth 0.11, hull 97.4 %, extent 0.92/0.94/1.00 | open 6, joins 41 % open, girth 0.00, hull 97.4 %, extent 0.92/0.96/1.00 | least girth 0.00 (baseline 0.11) |
| chim-town-balmora | resident/dralcea arethi | open 21, joins 14 % open, girth 0.07, hull 100.0 %, extent 0.91/0.91/1.00 | open 24, joins 15 % open, girth 0.23, hull 100.0 %, extent 0.91/0.92/1.00 | new open edges 24 (baseline 21) |
| chim-town-balmora | resident/dranas dradas | open 29, joins 57 % open, girth 0.00, hull 99.2 %, extent 0.99/0.98/1.00 | open 29, joins 66 % open, girth 0.00, hull 99.3 %, extent 0.99/1.02/1.00 | extent 0.99/1.02/1.00 (baseline 0.99/0.98/1.00); 66 % of the seams open (baseline 57 %) |
| chim-town-balmora | resident/dreamer_talker01 | open 9, joins 3 % open, girth 0.52, hull 100.0 %, extent 1.00/0.95/1.00 | open 9, joins 3 % open, girth 0.53, hull 100.0 %, extent 1.00/0.92/1.00 | extent 1.00/0.92/1.00 (baseline 1.00/0.95/1.00) |
| chim-town-balmora | resident/ernil omoran | open 18, joins 26 % open, girth 0.38, hull 98.3 %, extent 0.94/0.99/1.00 | open 18, joins 21 % open, girth 0.24, hull 98.3 %, extent 0.94/0.97/1.00 | least girth 0.24 (baseline 0.38) |
| chim-town-balmora | resident/heddvild | open 67, joins 24 % open, girth 0.03, hull 96.7 %, extent 0.98/0.94/0.99 | open 67, joins 24 % open, girth 0.04, hull 96.8 %, extent 0.98/0.91/0.99 | extent 0.98/0.91/0.99 (baseline 0.98/0.94/0.99) |
| chim-town-balmora | resident/llandras belaal | open 0, joins 8 % open, girth 0.33, hull 99.9 %, extent 0.99/1.06/1.00 | open 0, joins 8 % open, girth 0.30, hull 99.9 %, extent 0.99/1.08/1.00 | least girth 0.30 (baseline 0.33); extent 0.99/1.08/1.00 (baseline 0.99/1.06/1.00) |
| chim-town-balmora | resident/rararyn radarys | open 67, joins 0 % open, girth 0.12, hull 100.0 %, extent 0.94/1.00/1.00 | open 67, joins 0 % open, girth 0.06, hull 100.0 %, extent 0.94/0.98/1.00 | least girth 0.06 (baseline 0.12) |
| chim-town-balmora | resident/selvil sareloth | open 29, joins 25 % open, girth 0.03, hull 98.4 %, extent 0.94/1.00/1.01 | open 23, joins 39 % open, girth 0.08, hull 98.4 %, extent 0.94/0.98/1.01 | 39 % of the seams open (baseline 25 %) |
| chim-town-balmora | resident/shargam gro-shagdulg | open 6, joins 0 % open, girth 0.47, hull 98.8 %, extent 0.94/0.98/0.98 | open 8, joins 0 % open, girth 0.52, hull 99.0 %, extent 0.94/0.99/0.98 | new open edges 8 (baseline 6) |
| chim-town-balmora | resident/stargel | open 4, joins 4 % open, girth 0.26, hull 96.3 %, extent 0.97/0.92/1.00 | open 4, joins 0 % open, girth 0.26, hull 96.2 %, extent 0.97/0.89/1.00 | extent 0.97/0.89/1.00 (baseline 0.97/0.92/1.00) |
| chim-town-balmora | resident/tedryn brenur | open 22, joins 24 % open, girth 0.00, hull 99.7 %, extent 0.96/0.99/1.00 | open 15, joins 22 % open, girth 0.00, hull 99.7 %, extent 0.96/1.01/1.00 | extent 0.96/1.01/1.00 (baseline 0.96/0.99/1.00) |
| chim-town-vivec_city | resident/adondasi sadalvel | open 0, joins 0 % open, girth 0.40, hull 100.0 %, extent 0.99/1.03/1.00 | open 0, joins 24 % open, girth 0.40, hull 100.0 %, extent 0.99/1.05/1.00 | extent 0.99/1.05/1.00 (baseline 0.99/1.03/1.00); 24 % of the seams open (baseline 0 %) |
| chim-town-vivec_city | resident/alvela saram | open 46, joins 51 % open, girth 0.00, hull 98.1 %, extent 1.00/0.95/0.98 | open 41, joins 54 % open, girth 0.00, hull 98.2 %, extent 1.00/0.97/0.98 | 54 % of the seams open (baseline 51 %) |
| chim-town-vivec_city | resident/aren maren | open 11, joins 3 % open, girth 0.38, hull 96.5 %, extent 0.91/0.76/1.00 | open 9, joins 3 % open, girth 0.32, hull 96.4 %, extent 0.91/0.70/1.00 | least girth 0.32 (baseline 0.38); extent 0.91/0.70/1.00 (baseline 0.91/0.76/1.00) |
| chim-town-vivec_city | resident/dalse adren | open 9, joins 0 % open, girth 0.33, hull 96.9 %, extent 0.88/0.76/1.00 | open 7, joins 0 % open, girth 0.41, hull 96.7 %, extent 0.88/0.73/1.00 | extent 0.88/0.73/1.00 (baseline 0.88/0.76/1.00) |
| chim-town-vivec_city | resident/daroso sethri | open 35, joins 20 % open, girth 0.21, hull 98.8 %, extent 0.90/0.99/1.00 | open 35, joins 20 % open, girth 0.21, hull 98.7 %, extent 0.90/1.05/1.00 | extent 0.90/1.05/1.00 (baseline 0.90/0.99/1.00) |
| chim-town-vivec_city | resident/devas irano | open 9, joins 3 % open, girth 0.38, hull 96.5 %, extent 0.91/0.76/1.00 | open 7, joins 3 % open, girth 0.32, hull 96.4 %, extent 0.91/0.70/1.00 | least girth 0.32 (baseline 0.38); extent 0.91/0.70/1.00 (baseline 0.91/0.76/1.00) |
| chim-town-vivec_city | resident/ian | open 18, joins 22 % open, girth 0.30, hull 96.9 %, extent 0.96/0.89/0.99 | open 18, joins 24 % open, girth 0.38, hull 96.7 %, extent 0.96/0.91/0.99 | 24 % of the seams open (baseline 22 %) |
| chim-town-vivec_city | resident/irvama othrelas | open 25, joins 5 % open, girth 0.31, hull 99.5 %, extent 0.99/1.00/0.99 | open 26, joins 5 % open, girth 0.30, hull 99.6 %, extent 0.99/1.02/0.99 | new open edges 26 (baseline 25); extent 0.99/1.02/0.99 (baseline 0.99/1.00/0.99) |
| chim-town-vivec_city | resident/maline masolaude | open 12, joins 21 % open, girth 0.00, hull 99.8 %, extent 0.96/0.95/1.00 | open 12, joins 18 % open, girth 0.00, hull 99.8 %, extent 0.96/0.91/1.00 | extent 0.96/0.91/1.00 (baseline 0.96/0.95/1.00) |
| chim-town-vivec_city | resident/mivul urvon | open 78, joins 34 % open, girth 0.00, hull 99.3 %, extent 0.99/1.06/0.99 | open 81, joins 41 % open, girth 0.00, hull 99.4 %, extent 0.99/1.07/0.99 | new open edges 81 (baseline 78); 41 % of the seams open (baseline 34 %) |
| chim-town-vivec_city | resident/nalosi alari | open 40, joins 51 % open, girth 0.32, hull 98.9 %, extent 1.00/0.91/0.98 | open 42, joins 49 % open, girth 0.31, hull 98.9 %, extent 1.00/0.88/0.98 | new open edges 42 (baseline 40); extent 1.00/0.88/0.98 (baseline 1.00/0.91/0.98) |
| chim-town-vivec_city | resident/olfin gro-logrob | open 54, joins 57 % open, girth 0.08, hull 98.5 %, extent 0.98/0.94/0.99 | open 52, joins 74 % open, girth 0.34, hull 98.5 %, extent 0.98/0.91/0.99 | extent 0.98/0.91/0.99 (baseline 0.98/0.94/0.99); 74 % of the seams open (baseline 57 %) |
| chim-town-vivec_city | resident/ordinator wander | open 40, joins 45 % open, girth 0.32, hull 98.9 %, extent 1.00/0.91/0.98 | open 42, joins 45 % open, girth 0.31, hull 98.9 %, extent 1.00/0.88/0.98 | new open edges 42 (baseline 40); extent 1.00/0.88/0.98 (baseline 1.00/0.91/0.98) |
| chim-town-vivec_city | resident/ordinator_high fane | open 40, joins 45 % open, girth 0.32, hull 98.9 %, extent 1.00/0.91/0.98 | open 42, joins 45 % open, girth 0.31, hull 98.9 %, extent 1.00/0.88/0.98 | new open edges 42 (baseline 40); extent 1.00/0.88/0.98 (baseline 1.00/0.91/0.98) |
| chim-town-vivec_city | resident/talsi uvayn | open 8, joins 0 % open, girth 0.33, hull 97.5 %, extent 0.88/0.76/1.00 | open 8, joins 0 % open, girth 0.41, hull 97.3 %, extent 0.88/0.73/1.00 | extent 0.88/0.73/1.00 (baseline 0.88/0.76/1.00) |
| chim-town-vivec_city | resident/vedran balen | open 16, joins 2 % open, girth 0.32, hull 99.6 %, extent 0.98/0.99/0.99 | open 15, joins 6 % open, girth 0.32, hull 99.6 %, extent 0.98/0.96/0.99 | extent 0.98/0.96/0.99 (baseline 0.98/0.99/0.99); 6 % of the seams open (baseline 2 %) |
| chim-town-vivec_city | resident/vilamon | open 0, joins 0 % open, girth 0.46, hull 100.0 %, extent 1.00/0.94/1.00 | open 0, joins 0 % open, girth 0.42, hull 99.9 %, extent 1.00/0.95/1.00 | least girth 0.42 (baseline 0.46) |

## Next

Find the change between v0.0.67 and v0.0.72-dev1 that made these models worse (a few of them baked with each
release's code: resident/nitterius rato, girth 0.30 to 0.04; resident/balyn omavel, 0.11 to 0.00; creature
r/netch_bull.nif, joins 69 % to 83 % open; resident/adondasi sadalvel, joins 0 % to 24 % open), fix it, and add a test
that fails on the old behaviour.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Mesh converter geometry (`converter-geometry`). Converted faces must be planar, wound to their plane, non-degenerate and within engine ranges; checked by the face validator. See [families](README.md#families).

- [ACTOR-BAKE-GATE-WARN-ONLY-72](ACTOR-BAKE-GATE-WARN-ONLY-72.md): A normal build only warns about actor models with openings, broken joins or thinned limbs, so they reach the game unchecked
- [ACTOR-BAKE-NO-SEAM-STOP-68](ACTOR-BAKE-NO-SEAM-STOP-68.md): The creature library's default bake route and the residents' bake run no seam check, so models with open seams and thinned limbs reach the image unjudged
- [ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72](ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72.md): Creature models: each drawn vertex is rounded to one step of the model's whole pose box (about 0.17 to 0.25 units on the black bear), so a part less than five steps across cannot keep four fifths of its width or depth in every pose, even unreduced
- [ACTOR-ENCODING-IDENTITY-FAILS-VERDICT-77](ACTOR-ENCODING-IDENTITY-FAILS-VERDICT-77.md): The unreduced guar, put through the 8-bit pose encoding alone, already fails the actor shape check on its hands, forearm and upper arm
- [ACTOR-HULL-CHECK-UNREAD-PASSES-72](ACTOR-HULL-CHECK-UNREAD-PASSES-72.md): The actor model check after a stage lets a model it cannot read through even in its strictest mode, and by default does not measure a model that has no recorded baseline
- [ACTOR-VERDICT-END-OTHER-SURFACE-72](ACTOR-VERDICT-END-OTHER-SURFACE-72.md): The whole-model check can count another surface near a part as that part's end, and pass a shortened part in one pose
- [ACTOR-VERDICT-TEAR-UNMATCHED-JOINS-77](ACTOR-VERDICT-TEAR-UNMATCHED-JOINS-77.md): The actor verdict could pass a reduced model with a new opening at one join when a different join opens wider in the original
- [AKULAKHAN-PALE-PANELS-TEXTURE-75](AKULAKHAN-PALE-PANELS-TEXTURE-75.md): In Akulakhan's Chamber some faces of Akulakhan's frame show flat pale grey-pink panels instead of their texture
- [ASH-TREE-HOLES-62](ASH-TREE-HOLES-62.md): The reduced-polygon ash tree in the Ashlands shows holes in its surface
- [ASTIUS-STAIRS-VERTICAL-PLANE-69](ASTIUS-STAIRS-VERTICAL-PLANE-69.md): Astius Hanotepelus' House, Balmora: a dark vertical plane stands across the staircase where the steps should be
- [ATRONACH-FLAME-MESH-62](ATRONACH-FLAME-MESH-62.md): The flame atronach's reduced mesh is broken and it has no flames
- [AW-20260928-21](AW-20260928-21.md): Exterior Census door/wall overlap
- [AW25-02](AW25-02.md): Dry valleys and rises rendered as flooded after coarse terrain conversion
- [BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75](BAKE-TELARUHN-ARCH-FLOOR-ABOVE-RAMP-75.md): The collision built for Tel Aruhn's great arch stands about 55 units above the spiral ramp where the ramp passes through it, higher than a step
- [BALMORA-GROUND-DENTS-51](BALMORA-GROUND-DENTS-51.md): Sharp V-shaped dents in Balmora s ground beside the canal wall (cell -3,-2), reported by the maintainer as back
- [BALMORA-TEMPLE-GEOMETRY-29](BALMORA-TEMPLE-GEOMETRY-29.md): Balmora Temple lower rooms: missing walls and floors, collision holes
- [BSP-LIGHT-01](BSP-LIGHT-01.md): Vodunius face lightmap range exceeded its lighting lump
- [BUILD-INTERIOR-INDEX-ROUTED-33](BUILD-INTERIOR-INDEX-ROUTED-33.md): Full build stops in the interior stage: the prison ship collision index expects a convex-piece chain, but the converter now routes large standing hulls
- [BUILD-SEYDA-OCEAN-FLOOR-40](BUILD-SEYDA-OCEAN-FLOOR-40.md): Expanded Seyda ocean terrain collapses onto the fixed BSP seal
- [BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76](BUILD-SOLSTHEIM-LAND-FIT-GROUND-HOLE-76.md): The terrain fit left one point of Solstheim's ground without a ground face, and the build stopped
- [CANDLESTICK-CANDLES-FLOAT-67](CANDLESTICK-CANDLES-FLOAT-67.md): The candles of the three-candle Silver Candlestick do not touch the holder and seem to float
- [CAVERN-SHRINE-WHITE-COLUMN-72](CAVERN-SHRINE-WHITE-COLUMN-72.md): In the Facility Cavern a solid white column is drawn above the Sixth House shrine, where a blue-green steam and a mist are placed
- [CENSUS-SHELF-PLATE-BAKED-67](CENSUS-SHELF-PLATE-BAKED-67.md): Census and Excise Office: a plate on the bookshelf is drawn as part of the room and cannot be taken, although in the original it is a separate item
- [CHIM-CAVE21-NONCONVEX-FACE-48](CHIM-CAVE21-NONCONVEX-FACE-48.md): The cave piece shared by in_moldcave_21, in_mudcave_21, in_pycave_21 and in_lavacave_21 has a non-convex face, so its collision falls back to the piece chain in every room that uses it
- [CHIM-COLLISION-ROOM-FILLED-54](CHIM-COLLISION-ROOM-FILLED-54.md): One convex collision piece fills the room above a floor of the same mesh: seven trapdoors and a Redoran hut door cannot be used
- [CHIM-DOCK-TERRAIN-SEAM-47](CHIM-DOCK-TERRAIN-SEAM-47.md): A pale sliver gap shows where a dock end meets the ground (Bitter Coast, cell -5,-6)
- [CHIM-DOOR-TERRAIN-COARSE-54](CHIM-DOOR-TERRAIN-COARSE-54.md): The 128-unit terrain tiles bridge the dip a door sits in: two Dwemer doors have ground 170 to 190 units above the threshold
- [CHIM-ROCKS-OPEN-SHELLS-43](CHIM-ROCKS-OPEN-SHELLS-43.md): Several rock meshes on CHIM do not close up: open faces where the rock should be solid
- [CHIM-ROOM-LAVA-TOP-ROUNDING-48](CHIM-ROOM-LAVA-TOP-ROUNDING-48.md): A lava room was kept as a room map: the pool top compared rounded (record -66.55, brush -66.56)
- [CHIM-STRIDER-SCALED-SEAMS-36](CHIM-STRIDER-SCALED-SEAMS-36.md): Seyda Neen's silt strider (scale 0.89 variant) still shows open seams; Balmora's (scale 1.0) is closed
- [CHIM-TERRAIN-DIAGONAL-40](CHIM-TERRAIN-DIAGONAL-40.md): Terrain triangle diagonals differ from the OpenMW 0.48 reference
- [CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72](CHIMNEY-CLEAR-TEXTURE-DRAWN-GREY-72.md): Two Caldera chimneys draw grey steam puffs, although the original's particle texture for their smoke decodes as fully transparent, so the original may show no smoke there
- [CONVERT-COLLISION-FALLBACK-32](CONVERT-COLLISION-FALLBACK-32.md): Five Balmora meshes fall back to a collision union in qbsp
- [CONVERT-DEGENERATE-FACES-32](CONVERT-DEGENERATE-FACES-32.md): The converter writes degenerate faces (no area, slivers, repeated vertices)
- [CONVERT-FACE-PLANE-32](CONVERT-FACE-PLANE-32.md): Converter takes a merged face's plane from its first three vertices
- [CONVERT-FACE-WINDING-32](CONVERT-FACE-WINDING-32.md): Six prison faces are wound opposite to their plane side
- [CONVERT-MERGE-NONPLANAR-32](CONVERT-MERGE-NONPLANAR-32.md): Merged polygons can be slightly non-planar (up to about 0.05 units)
- [CONVERT-QHULL-FLAT-32](CONVERT-QHULL-FLAT-32.md): Collision building fails on a flat mesh (chitin shortbow)
- [CONVERT-TEXCOORD-RANGE-32](CONVERT-TEXCOORD-RANGE-32.md): Converter does not check the 16-bit texture-coordinate range
- [CRASH-BMODEL-NO-EDGES-CAVERN-72](CRASH-BMODEL-NO-EDGES-CAVERN-72.md): The game stops with "no edges in bmodel" when Dagoth Ur is struck down in the Facility Cavern
- [CREATURE-MESH-HOLES-62](CREATURE-MESH-HOLES-62.md): The Alit model has a hole in its upper torso, and the inspect line shows health 0.0 while it fights
- [EXPANSION-ROOMS-REFUSED-66](EXPANSION-ROOMS-REFUSED-66.md): Seven expansion rooms are not converted: the room stage refuses them
- [EXTENT-RATIO-ROUNDED-BEFORE-LIMIT-77](EXTENT-RATIO-ROUNDED-BEFORE-LIMIT-77.md): The outer measures check rounded the size ratios before comparing them with the limit
- [EXTENTS-RULE-OLD-INTERIORS-32](EXTENTS-RULE-OLD-INTERIORS-32.md): The v0.0.32 extent rule breaks the lightmaps of interiors converted before the grid fix
- [GEO-01](GEO-01.md): Giant mushroom cap gaps after material-wise mesh reduction
- [GEO-03](GEO-03.md): Canonical clipping stored reversed-winding fragments
- [GHOSTFENCE-NO-ANIMATION-46](GHOSTFENCE-NO-ANIMATION-46.md): The Ghostfence's shimmering curtain does not move: its texture scroll is dropped by the converter
- [HAIR-VERDICT-NO-END-MEASURE-72](HAIR-VERDICT-NO-END-MEASURE-72.md): The hair check of the model bake has no length measure, so a hair shortened by less than one unit passes it
- [HAMMOCK-CANVAS-NOT-DRAWN-70](HAMMOCK-CANVAS-NOT-DRAWN-70.md): In the Ulummusa mine the hammocks are drawn as their frame only: the cloth between is missing
- [HEAD-CULL-DROPS-PARTLY-SEEN-FACE-77](HEAD-CULL-DROPS-PARTLY-SEEN-FACE-77.md): A facial triangle with an exposed strip under the hair could be removed, leaving a hole the seam stop passed
- [HELD-BLADE-EDGE-ON-61](HELD-BLADE-EDGE-ON-61.md): A held weapon seen edge-on from behind in third person shows only its hilt: the thin blade draws no pixels
- [HORS-SUPER-SEAMS-OPEN-78](HORS-SUPER-SEAMS-OPEN-78.md): With the super test preset loaded, open seams show on the character
- [HULL-RATCHET-MISSES-SEAM-CLEARANCE-77](HULL-RATCHET-MISSES-SEAM-CLEARANCE-77.md): The actor hull comparison could pass a model whose seams opened wider or whose clearance shrank
- [INLAND-SHORE-29](INLAND-SHORE-29.md): v0.0.29-dev1: Angular/jagged inland shoreline
- [INTERIOR-HULL-CHAIN-33](INTERIOR-HULL-CHAIN-33.md): The Arena Pit's main structure collides through one chain of 36,545 clipnodes; every trace in the room walks it
- [LAVA-POOL-NOT-LAVA-NAMED-66](LAVA-POOL-NOT-LAVA-NAMED-66.md): The hot-oil pools of two Sotha Sil rooms were refused as lava pools without upward lava faces, so both rooms were not converted
- [LIGHTMAP-GRID-31](LIGHTMAP-GRID-31.md): Some baked lightmaps sit one sample row or column off
- [LIGHTMAP-TAIL-31](LIGHTMAP-TAIL-31.md): Interior lightmap: the last face points past the end of the lighting lump
- [MESH-EBONHEART-DRAGON-PEDESTAL-42](MESH-EBONHEART-DRAGON-PEDESTAL-42.md): Ebonheart: the Imperial dragon statue floats; its converted model starts 236 units above its origin, nothing below
- [MESH-EXTENT-GRID-31](MESH-EXTENT-GRID-31.md): Grid-exact mesh faces exceed the 256-texel surface limit on the 68040
- [MESH-LOD-OPEN-SEAMS-33](MESH-LOD-OPEN-SEAMS-33.md): Static mesh reduction pulls open parts apart: the Silt Strider's hull shows the sky through its shell seams
- [MESH-LOD-TORN-MESHES-33](MESH-LOD-TORN-MESHES-33.md): Island-wide seam audit: 49 reduced meshes tear their seams (town flora, rocks, the arrival ship)
- [MESH-MUCKSPUNGE-SEAM-43](MESH-MUCKSPUNGE-SEAM-43.md): A muckspunge shows a black six-sided seam line across its top
- [MESH-REDUCTION-SEAMS-62](MESH-REDUCTION-SEAMS-62.md): Reduced actor models lose seams and thin their limbs, and nothing compared them with the original
- [MESH-VIVEC-CAP-GAP-38](MESH-VIVEC-CAP-GAP-38.md): Vivec giant mushroom cap has a visible opening
- [MESHOPT-SEAM-GATE-RETURNS-FAILING-77](MESHOPT-SEAM-GATE-RETURNS-FAILING-77.md): The mesh reducer's whole-model seam check can keep a reduced result with a new opening when the reduction removed the points where another part was attached
- [MIST-STATIC-WHITE-SCREEN-79](MIST-STATIC-WHITE-SCREEN-79.md): In a dark tomb the mist is drawn as upright screens of bright white dots
- [NPC-GALLERY-SPIKE-33](NPC-GALLERY-SPIKE-33.md): One gallery model has a vertex 12 units outside its source shape (simplifier spike)
- [NPC-HAIR-STRAND-BYTE-GRID-72](NPC-HAIR-STRAND-BYTE-GRID-72.md): Resident models: a hair strand thinner than one step of the model's vertex grid loses part of its outline after the encoding, even unreduced, because the rounding turns some of its triangles over
- [NPC-HEAD-FLOOR-DROPPED-SILENTLY-72](NPC-HEAD-FLOOR-DROPPED-SILENTLY-72.md): Character bake: when a head's minimum share does not fit beside a hair kept whole, the bake splits the budget again without the minimum and the head falls to a few dozen triangles, with no message
- [NPC-JOINT-GAPS-33](NPC-JOINT-GAPS-33.md): NPC bodies open at the joints: each body part is reduced on its own and pulls back from the part it meets
- [NPC-WAIST-GEOMETRY-69](NPC-WAIST-GEOMETRY-69.md): Sugar-Lips Habasi's hip and waist are drawn as a stiff flat many-sided plate instead of the body and clothing shape
- [OUTER-HULL-DEAD-POSE-AGAINST-STANDING-72](OUTER-HULL-DEAD-POSE-AGAINST-STANDING-72.md): The actor model check after a stage measures a body that starts dead, baked lying in its death pose, against the original standing, so every such body fails on the check's own fault
- [PRISON-SHIP-TABLE-DARK-TRIANGLE-67](PRISON-SHIP-TABLE-DARK-TRIANGLE-67.md): A large dark triangle lies across the table in the prison ship hold
- [REDUCE-FALLBACK-UNLOCKS-SEAMS-72](REDUCE-FALLBACK-UNLOCKS-SEAMS-72.md): When the protected seams of an actor model part exceed its face budget, some fallback paths of the reduction drop the seam locks and retry, and the later checks only warn, accept a recorded failure or allow an override
- [REDUCE-TWO-SIDED-SHEET-KEPT-WHOLE-72](REDUCE-TWO-SIDED-SHEET-KEPT-WHOLE-72.md): Coupled actor reduction: a part whose triangles are all repeated with the opposite winding is never reduced, so the black bear's head keeps its 2,568 faces and the body is cut from 970 faces to 104
- [ROCK-DRAWN-LOWER-THAN-ITS-SHAPE-79](ROCK-DRAWN-LOWER-THAN-ITS-SHAPE-79.md): Large rocks outdoors are drawn lower than the original's shape, so people and creatures on them stand in the air
- [ROOM-EFFECT-MODEL-NO-TRIANGLES-66](ROOM-EFFECT-MODEL-NO-TRIANGLES-66.md): A summoning effect model without drawn triangles refused the whole Dome of Sotha Sil room
- [ROUTED-HULL-NODE-ORDER-33](ROUTED-HULL-NODE-ORDER-33.md): A routed standing hull can start above nodes it reaches; the engine stops with "SV_RecursiveHullCheck: bad node number"
- [SEAM-AUDIT-IGNORES-RIM-TEARS-54](SEAM-AUDIT-IGNORES-RIM-TEARS-54.md): The seam audit reports meshes with torn rims as ok
- [SEAM-STOP-ACCEPTS-THINNED-LIMB-72](SEAM-STOP-ACCEPTS-THINNED-LIMB-72.md): The seam check of the actor model reduction passes a limb pinched to a tenth of its thickness, although another measurement of the same check reports the thinning
- [SEAM-STOP-ENTRY-BYPASSES-FAIL-72](SEAM-STOP-ENTRY-BYPASSES-FAIL-72.md): A model with an extra-faces entry passes the seam check whatever its geometry, even when the check is set to fail
- [SEYDA-GROUND-BRIDGES-PONDS-69](SEYDA-GROUND-BRIDGES-PONDS-69.md): The coarse terrain of the town map fills in small ponds and dips around the Bitter Coast town, so some lily pads and roots are hidden
- [SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md): Some houses and huts of Seyda Neen lack outside windows and other facade details after their models were reduced
- [SHIP-HULL-STRIPS-WRONG-PLANE-79](SHIP-HULL-STRIPS-WRONG-PLANE-79.md): Narrow plank edges of the prison ship's hull have a wrong stored plane, so they can show through the deck as thin lines
- [SKY-GROUND-28](SKY-GROUND-28.md): Rebuilt LAND faces invisible; clouds scroll too fast
- [SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md): Outdoor smoke and steam puffs are drawn as opaque blue-grey blobs of one sprite, without the see-through fade of the original and without each emitter's own colour
- [SOL-GLACIER-ICE-BROWN-SHEER-68](SOL-GLACIER-ICE-BROWN-SHEER-68.md): The Mortrag Glacier's ice draws brown instead of white and shows a sheer vertical drop where the original slopes
- [TEL-NAGA-LOWER-DOOR-SET-DOWN-ABOVE-GROUND-76](TEL-NAGA-LOWER-DOOR-SET-DOWN-ABOVE-GROUND-76.md): Tel Naga Great Hall's lower door sets the player down about 160 units above the ground, and no walk reaches the door
- [TOOL-ALIAS-FRAMES-33](TOOL-ALIAS-FRAMES-33.md): The alias model writer refuses more than 32 frames
- [TOOL-SIMPLIFY-MANIFOLD-32](TOOL-SIMPLIFY-MANIFOLD-32.md): Mesh reduction can return open or non-manifold meshes
- [TOWN-PAVEMENT-WEDGE-62](TOWN-PAVEMENT-WEDGE-62.md): A wedge of pavement sticks up from the street in Suran, the same kind of fault as once seen in Balmora
- [VERDICT-EMBEDDED-LIMB-BODY-RING-72](VERDICT-EMBEDDED-LIMB-BODY-RING-72.md): The actor verdict's width and depth at a cut measure the body's ring, not the limb's, where the limb's faces are a patch of one closed skin
- [VERDICT-END-LIMIT-ABSOLUTE-72](VERDICT-END-LIMIT-ABSOLUTE-72.md): Actor geometry verdict: a part's end may fall up to 1.0 unit short whatever the part's length, so a small claw can lose a fifth of its length and pass
- [VERDICT-END-ROW-PATCH-SLIVER-77](VERDICT-END-ROW-PATCH-SLIVER-77.md): The actor check can report a limb's end as too short when its own labelled faces end in a thin sliver inside a neighbouring part, though the surface there is intact
- [VERDICT-FLAT-LIMB-GIRTH-UNJUDGED-72](VERDICT-FLAT-LIMB-GIRTH-UNJUDGED-72.md): Actor geometry verdict: a limb part whose every cut reads flat on both cross axes has no width or depth judged, and the verdict still counts it as passing
- [VERDICT-IDENTITY-OWN-POSE-BOX-72](VERDICT-IDENTITY-OWN-POSE-BOX-72.md): Model checks: the identity calibration rounds the unreduced source on its own vertex grid, not on the model's, so a thin part can read thinned on the model and kept on the identity by rounding alone
- [VERDICT-INPUTS-UNREAD-MODELS-72](VERDICT-INPUTS-UNREAD-MODELS-72.md): Actor geometry verdict: 51 of a build's actor models cannot be read and stay unverified (33 creatures with an appended humanoid animation table, 13 corpse death poses, a creature without a keyframe file, three residents without a standard skeleton, a person whose hair has no geometry)
- [VERDICT-LIMITED-IGNORES-MAGNITUDE-72](VERDICT-LIMITED-IGNORES-MAGNITUDE-72.md): Whole-model check: a failure the identity calibration also fails at the same measure is called encoding-limited however far below the identity the model is, so a part that is gone reads as the encoding's limit
- [VERDICT-NEIGHBOUR-LOOP-IN-MODEL-RING-77](VERDICT-NEIGHBOUR-LOOP-IN-MODEL-RING-77.md): The actor geometry check counted a neighbouring part's surface into a part's ring, so a thinned torso could pass beside an attached arm
- [VERDICT-RATIO-ROUNDED-BEFORE-LINE-72](VERDICT-RATIO-ROUNDED-BEFORE-LINE-72.md): Actor geometry verdict: a part kept at 79.96 to 79.99 % of the original's width or depth passes the 80 % line, because the share is rounded to three decimals before the comparison
- [VERDICT-REFERENCE-ON-TABLE-SKELETON-77](VERDICT-REFERENCE-ON-TABLE-SKELETON-77.md): The actor check compares a reduced creature with its source posed on the reduced skeleton, so changes from the skeleton reduction are never judged
- [VERDICT-RING-SELECTION-DROPS-SMALL-PART-72](VERDICT-RING-SELECTION-DROPS-SMALL-PART-72.md): Actor geometry verdict: at a cut through a part under about two grid steps across, the drawn outline selection drops segments the encoder's rounding moved toward a neighbouring surface, so the unreduced model fails its own measure there
- [VERDICT-WHOLE-MODELS-NEVER-JUDGED-77](VERDICT-WHOLE-MODELS-NEVER-JUDGED-77.md): Creature models kept whole are never judged by the actor check at the end of the creature bake
- [VERDICT-WINDOW-PLANE-PICKED-BY-CANDIDATE-72](VERDICT-WINDOW-PLANE-PICKED-BY-CANDIDATE-72.md): Actor geometry verdict: each candidate's cut is compared with the original at whichever of nine nearby planes suits it best, so a thinned cut on a tapering part can pass
- [WEREWOLF-FP-CLAWS-CUT-BACK-74](WEREWOLF-FP-CLAWS-CUT-BACK-74.md): In werewolf form the first-person model has nine of its ten claws cut back to the fingertips, and the reduction check passes it
- [WEREWOLF-HEAD-NOT-REDUCED-68](WEREWOLF-HEAD-NOT-REDUCED-68.md): The outer-measures reduction leaves the werewolf's head whole at every target and reports that as a pass
- [WOLVERINE-BANK-LAND-BAKE-75](WOLVERINE-BANK-LAND-BAKE-75.md): West of Wolverine Hall's water door in Sadrith Mora, the built land of the bank differs from the original: faces of 54 to 60 degrees where the original is 42 to 50, and a band of 33 degrees, 10 to 35 units above the original, that a player can stand on up to the dock's corner

Related bugs in other categories:

- [ACTOR-UNITS-FRESH-BAKE-DIFFERS-72](ACTOR-UNITS-FRESH-BAKE-DIFFERS-72.md): An actor model baked fresh by the current code differs from the model the image carries from the unit cache

<!-- END GENERATED CATEGORY -->
