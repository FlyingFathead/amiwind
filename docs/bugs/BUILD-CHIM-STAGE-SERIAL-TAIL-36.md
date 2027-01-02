# BUILD-CHIM-STAGE-SERIAL-TAIL-36: After the parallel world build the chim stage ran its validation, heap gate and zone walk on one core (about 10 minutes of the 270-frame coast build)

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 25 times; something has to be done

- Reported with v0.0.36-dev3 at 2026-10-11 01:43 +0300: maintainer via the Monitor: chim 19.0-29.1 min on about 1 core in the 270-frame coast build; validation 8 min, heap gate and zone walk 1 min each (file times)
- Reported with v0.0.36-dev4 at 2026-10-11 10:20 +0300: perf guard seed: CHIM heap gate 295 s on 0.94 of 12 cores in the dev4 whole-city Vivec MiniWind (e7a8e82); the chim-speed repair has not reached the line
- Reported with v0.0.41-dev5 at 2026-10-16 (time not recorded): dev5, 726 frames: validation on 1 core for over half of its 6 min, heap gate 2.9 cores, zone walk 1 core between frames (fixlist B1-B4)
- Reported with v0.0.46-dev1 at 2026-10-20 14:48 +0300: dev1 try 2: validation 8m at 13.6 cores; zone walk 1.0-5.3 of 24 cores for 60-125 s with up to 1351 units queued (many 1-3 s units: batch per worker); stats 1m41s at 1.2 cores
- Reported with v0.0.48-dev2 at 2026-10-23 (time not recorded): dev2 try8: CHIM validation 468 s on 2.1 of 13.8 cores; cause: the world read decoded each chunk's terrain record again in the parent
- Reported with v0.0.49-dev1 at 2026-10-24 11:40 +0300: PERSISTING: CHIM validation on 5.45 of 23 cores for 1 min 50 s (perf guard FIX-NOW), and the CHIM world pack on 1 core for 1 min 41 s
- Reported with v0.0.51-dev1 at 2026-10-25 (time not recorded): dev1 perf guard FIX-NOW: CHIM validation 121 s on 4.99 of 22 usable cores with independent frames (the only failed section; the stages passed)
- Reported with v0.0.51-dev3 at 2026-10-25 09:25 +0200: dev3 build summary: chim ran under half its cores with units queued (1 time); the CHIM world was rebuilt for the interior sunlight
- Reported with v0.0.52-dev3 at 2026-10-26 14:00 +0200: PERSISTING: dev3 perf guard FIX-NOW: CHIM validation 107s on 5.60 of 23 cores (independent frames); the waiver expired 2026-10-14
- Reported with v0.0.54-dev1 at 2026-10-27 17:10 +0200: PERSISTING (27 October 2026): the CHIM zone walk gate ran 100 s on 0.83 of 7 usable cores in the combat playground MiniWind (run 155a523); its waiver expired on 14 October 2026. Owner the builder worker.
- Reported with v0.0.53-dev3 at 2026-10-27 17:51 +0200: PERSISTING (27 October 2026, the persisting worker): the v0.0.53-dev3 validation took 2 min 15 s on 4.86 of 13 cores, and the world pack took 2 min 58 s on 0.99 of a core. The fix rides the batched world rebuild.
- Reported with v0.0.54-dev1 at 2026-10-28 01:48 +0200: PERSISTING (27 October 2026 evening): the CHIM zone walk gate ran 77 s on 0.96 of 7 cores; its waiver had expired on 14 October 2026, so the perf guard failed a MiniWind. Passed to the builder worker.
- Reported with v0.0.54-dev2 at 2026-10-28 04:51 +0200: The builder's detector: chim ran on 7.4 of 24 cores for 150 s with 1351 units queued and 0 running, between the far-terrain and cut-group phases; chim's end 166 s on one core.
- Reported with v0.0.59-dev3 at 2026-11-02 02:43 +0200: Seen again in 2026_11_02_v0.0.59-dev3_full-v0.0.59-dev3_0ce2752: the chim stage ran 17m38s at 15.1 of 23.5 cores, under half its cores with units queued twice, longest 3m31s. Its resource plan held it to 18 of 24 workers for memory (about 775 MiB each beside a 20 GiB parent).
- Reported with v0.0.62-dev1 at 2026-11-07 (time not recorded): Seen again in the v0.0.62-dev1 build: the CHIM validation ran 298 s on 3.49 of 24 cores; its waiver expired on 2026-11-03.
- Reported with v0.0.63-dev3 at 2026-11-09 15:12 +0200: Seen again in the v0.0.63-dev3 build (run 2026_11_09_v0.0.63-dev3_full-v0.0.63-dev3-try2_6e68096), the first full CHIM world rebuild since the waiver expired on 3 November: the perf guard stopped the build's perf check on "CHIM validation: 172 s on 3.75 of 24 usable cores with independent frames" (the build itself passed and was delivered). The same step took 7m16s on 14.5 cores in the v0.0.63-dev1 build, so the validation is faster but still mostly serial. Then the zone walk gate (about 70 s) and the room actor cache read run on few cores too.
- Reported with v0.0.64-dev4 at 2026-11-11 01:51 +0200: v0.0.64-dev4 full build: the CHIM validation ran 269 s on about 3 cores while the units around it ran wide; the waiver for this entry ended on 2026-11-03, so the perf guard counted it.
- Reported with v0.0.68-dev8 at 2026-11-23 06:54 +0200: Seen again: in a build that had to rebuild the CHIM world stage, its packing and validation ran slower and on fewer cores than in the build before.
- Reported with v0.0.72-dev1 at 2026-12-03 23:10 +0200: The full world build still packs its frames on one core for about four minutes (terrain records about 107 s).
- Reported with v0.0.72-dev3 at 2026-12-04 18:51 +0200: Seen again in the v0.0.72-dev3 build: the pack step of the world stage spent about 100 s writing the terrain records on one core and about 55 s on the texture ids, so the stage ran well under its cores for about five minutes. Builder speed only; the build output is unaffected.
- Reported with v0.0.74 at 2026-12-17 15:02 +0200: Seen again in the v0.0.74 release build: the CHIM world stage ran several minutes on a few of its cores in its serial phases.
- Reported with v0.0.77-dev4 at 2026-12-27 12:21 +0200: In a development build of v0.0.77 the pack step of the world stage again ran on about one core for about ten minutes after the parallel part, most of it writing the terrain records.
- Reported with v0.0.77-dev4 at 2026-12-27 13:10 +0200: The performance check of a development build of v0.0.77 again failed on the world stage's validation, which ran on about five of 23 cores for almost four minutes although its frames are independent.
- Reported with v0.0.79-dev3 at 2027-01-01 16:04 +0200: Seen again in the v0.0.79-dev3 build: after the visibility pass (173 s at 11.6 cores) the textures are numbered one by one (217 s on one core), and the packing of the world takes 608 s at about one core, 350 s of it writing the land.
- Reported with v0.0.79-dev3 at 2027-01-01 17:19 +0200: Seen in the v0.0.79-dev3 build: the world validation ran 277 seconds on 5 of 24 cores, and the build's own speed check failed on it. All build stages passed.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 11 October 2026, in v0.0.36-dev3 |
| Last checked | 1 January 2027 15:19 UTC, in v0.0.79-dev3, a report |
| Status reason | Seen within the last 3 releases: last seen 1 January 2027, in v0.0.79-dev3. |
| Filed | By the maintainer, on 11 October 2026, time not recorded, in v0.0.36 |
| Closed | Not closed |
| Where | tools/chim/validate.py validate, chim/heap.py ring_peak, chim/zone_sim.py walk |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 11 October 2026, in v0.0.36-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.36-dev3, v0.0.49-dev1, v0.0.50-dev1 (last seen) |
| Severity | high: About 10 minutes of one-core work in every chim stage of the coast build, on 24 held workers, redone on every build |
| Family | Build speed (`build-speed`) |
| Feature | The builder, its caches and the gates (`builder`) |
| Deferred by the maintainer | 2026-11-03: accepted for v0.0.59 as an exception: about 2.5 min of one-core CHIM work per full build (96 s terrain records), builder speed only; terrain records onto the pool in v0.0.60 |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | v0.0.36-dev3 |
| From commit | source 3b5e7a9, engine 3b5e7a9, CHIM world 3b5e7a9 |
| CHIM engine version | CHIM 0.1.0, engine 3b5e7a9, world format 0.7 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-11 01:43 +0300 | v0.0.36-dev3 | seen again | - | - | - | - | - | maintainer via the Monitor: chim 19.0-29.1 min on about 1 core in the 270-frame coast build; validation 8 min, heap gate and zone walk 1 min each (file times) |
| 2026-10-11 | v0.0.36 | filed | - | - | - | - | the maintainer | - |
| 2026-10-11 | v0.0.36-dev3 | noticed | v0.0.36-dev3 | - | - | - | maintainer | - |
| 2026-10-11 10:20 +0300 | v0.0.36-dev4 | seen again | - | - | - | - | - | perf guard seed: CHIM heap gate 295 s on 0.94 of 12 cores in the dev4 whole-city Vivec MiniWind (e7a8e82); the chim-speed repair has not reached the line |
| 2026-10-16 | v0.0.41-dev5 | seen again | - | - | - | - | - | dev5, 726 frames: validation on 1 core for over half of its 6 min, heap gate 2.9 cores, zone walk 1 core between frames (fixlist B1-B4) |
| 2026-10-20 14:48 +0300 | v0.0.46-dev1 | seen again | - | - | - | - | - | dev1 try 2: validation 8m at 13.6 cores; zone walk 1.0-5.3 of 24 cores for 60-125 s with up to 1351 units queued (many 1-3 s units: batch per worker); stats 1m41s at 1.2 cores |
| 2026-10-23 | v0.0.48-dev2 | seen again | - | - | - | - | - | dev2 try8: CHIM validation 468 s on 2.1 of 13.8 cores; cause: the world read decoded each chunk's terrain record again in the parent |
| 2026-10-24 11:40 +0300 | v0.0.49-dev1 | seen again | - | - | - | - | - | PERSISTING: CHIM validation on 5.45 of 23 cores for 1 min 50 s (perf guard FIX-NOW), and the CHIM world pack on 1 core for 1 min 41 s |
| 2026-10-25 | v0.0.51-dev1 | seen again | - | - | - | - | - | dev1 perf guard FIX-NOW: CHIM validation 121 s on 4.99 of 22 usable cores with independent frames (the only failed section; the stages passed) |
| 2026-10-25 09:25 +0200 | v0.0.51-dev3 | seen again | - | - | - | - | - | dev3 build summary: chim ran under half its cores with units queued (1 time); the CHIM world was rebuilt for the interior sunlight |
| 2026-10-26 14:00 +0200 | v0.0.52-dev3 | seen again | - | - | - | - | - | PERSISTING: dev3 perf guard FIX-NOW: CHIM validation 107s on 5.60 of 23 cores (independent frames); the waiver expired 2026-10-14 |
| 2026-10-27 17:10 +0200 | v0.0.54-dev1 | seen again | - | - | - | - | - | PERSISTING (27 October 2026): the CHIM zone walk gate ran 100 s on 0.83 of 7 usable cores in the combat playground MiniWind (run 155a523); its waiver expired on 14 October 2026. |
| 2026-10-27 17:51 +0200 | v0.0.53-dev3 | seen again | - | - | - | - | - | PERSISTING (27 October 2026, the persisting worker): the v0.0.53-dev3 validation took 2 min 15 s on 4.86 of 13 cores, and the world pack took 2 min 58 s on 0.99 of a core. |
| 2026-10-28 01:48 +0200 | v0.0.54-dev1 | seen again | - | - | - | - | - | PERSISTING (27 October 2026 evening): the CHIM zone walk gate ran 77 s on 0.96 of 7 cores; its waiver had expired on 14 October 2026, so the perf guard failed a MiniWind. |
| 2026-10-28 04:51 +0200 | v0.0.54-dev2 | seen again | - | - | - | - | - | The builder's detector: chim ran on 7.4 of 24 cores for 150 s with 1351 units queued and 0 running, between the far-terrain and cut-group phases; chim's end 166 s on one core. |
| 2026-11-02 02:43 +0200 | v0.0.59-dev3 | seen again | - | - | - | - | - | Seen again in 2026_11_02_v0.0.59-dev3_full-v0.0.59-dev3_0ce2752: the chim stage ran 17m38s at 15.1 of 23.5 cores, under half its cores with units queued twice, longest 3m31s. |
| 2026-11-07 | v0.0.62-dev1 | seen again | - | - | - | - | - | Seen again in the v0.0.62-dev1 build: the CHIM validation ran 298 s on 3.49 of 24 cores; its waiver expired on 2026-11-03. |
| 2026-11-09 15:12 +0200 | v0.0.63-dev3 | seen again | - | - | - | - | - | Seen again in the v0.0.63-dev3 build (run 2026_11_09_v0.0.63-dev3_full-v0.0.63-dev3-try2_6e68096), the first full CHIM world rebuild since the waiver expired on 3 November: the perf guard stopped the build's perf check on "CHIM validation ... |
| 2026-11-11 01:51 +0200 | v0.0.64-dev4 | seen again | - | - | - | - | - | v0.0.64-dev4 full build: the CHIM validation ran 269 s on about 3 cores while the units around it ran wide; the waiver for this entry ended on 2026-11-03, so the perf guard counted it. |
| 2026-11-23 06:54 +0200 | v0.0.68-dev8 | seen again | - | - | - | - | - | Seen again: in a build that had to rebuild the CHIM world stage, its packing and validation ran slower and on fewer cores than in the build before. |
| 2026-12-03 23:10 +0200 | v0.0.72-dev1 | seen again | - | - | - | - | - | The full world build still packs its frames on one core for about four minutes (terrain records about 107 s). |
| 2026-12-04 18:51 +0200 | v0.0.72-dev3 | seen again | - | - | - | - | - | Seen again in the v0.0.72-dev3 build: the pack step of the world stage spent about 100 s writing the terrain records on one core and about 55 s on the texture ids, so the stage ran well under its cores for about five minutes. |
| 2026-12-17 15:02 +0200 | v0.0.74 | seen again | - | - | - | - | - | Seen again in the v0.0.74 release build: the CHIM world stage ran several minutes on a few of its cores in its serial phases. |
| 2026-12-27 12:21 +0200 | v0.0.77-dev4 | seen again | 2026_12_27_v0.0.77-dev4_full-v0.0.77-dev4-try2_38497c6 | - | - | - | build | In a development build of v0.0.77 the pack step of the world stage again ran on about one core for about ten minutes after the parallel part, most of it writing the terrain records. |
| 2026-12-27 13:10 +0200 | v0.0.77-dev4 | seen again | 2026_12_27_v0.0.77-dev4_full-v0.0.77-dev4-try2_38497c6 | - | - | - | build | The performance check of a development build of v0.0.77 again failed on the world stage's validation, which ran on about five of 23 cores for almost four minutes although its frames are independent. |
| 2027-01-01 16:04 +0200 | v0.0.79-dev3 | seen again | - | - | - | - | - | Seen again in the v0.0.79-dev3 build: after the visibility pass (173 s at 11.6 cores) the textures are numbered one by one (217 s on one core), and the packing of the world takes 608 s at about one core, 350 s of it writing the land. |
| 2027-01-01 17:19 +0200 | v0.0.79-dev3 | seen again | - | - | - | - | build | Seen in the v0.0.79-dev3 build: the world validation ran 277 seconds on 5 of 24 cores, and the build's own speed check failed on it. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-11: reported in v0.0.36-dev3
- 2026-10-11: BUILD-CHIM-STAGE-SERIAL-TAIL-36 and CHIM-STAIR-GATE-WORLD-RELOAD-36 repaired in source: BUILD-CHIM-STAGE-SERIAL-TAIL-36: after the parallel world build the chim stage validated, heap-gated and zone-walked its 273 frames on one core (about ...
- 2026-10-11: BUILD-IMAGE-STAIR-WALK-SERIAL-36, BUILD-IMAGE-FRAME-MAP-HEAP-SERIAL-36, BUILD-IMAGE-HASH-UNDERUSED-36 and BUILD-IMAGE-HEAP-AUDIT-UNDERUSED-36: the perf guard: BUILD-PROFILER-NO-WASTE-ALARM-36 PERSISTING: the image stair walk ran on 1.7 of ...
- 2026-10-11 01:43 +0300: seen again in v0.0.36-dev3: maintainer via the Monitor: chim 19.0-29.1 min on about 1 core in the 270-frame coast build; validation 8 min, heap gate and zone walk 1 min each (file times)
- 2026-10-11 10:20 +0300: seen again in v0.0.36-dev4: perf guard seed: CHIM heap gate 295 s on 0.94 of 12 cores in the dev4 whole-city Vivec MiniWind (e7a8e82); the chim-speed repair has not reached the line
- 2026-10-16: seen again in v0.0.41-dev5: dev5, 726 frames: validation on 1 core for over half of its 6 min, heap gate 2.9 cores, zone walk 1 core between frames (fixlist B1-B4)
- 2026-10-16: Register audit: open means open: Two proposed closures were not applied because the bug was reported again after the audit: BUILD-CHIM-STAGE-SERIAL-TAIL-36 and BUILD-PROGRESS-ETA-BASIS-36 (both again in v0.0.41-dev5).
- 2026-10-20 14:48 +0300: seen again in v0.0.46-dev1: dev1 try 2: validation 8m at 13.6 cores; zone walk 1.0-5.3 of 24 cores for 60-125 s with up to 1351 units queued (many 1-3 s units: batch per worker); stats 1m41s at 1.2 cores
- 2026-10-23: seen again in v0.0.48-dev2: dev2 try8: CHIM validation 468 s on 2.1 of 13.8 cores; cause: the world read decoded each chunk's terrain record again in the parent
- 2026-10-24 11:40 +0300: seen again in v0.0.49-dev1: PERSISTING: CHIM validation on 5.45 of 23 cores for 1 min 50 s (perf guard FIX-NOW), and the CHIM world pack on 1 core for 1 min 41 s
- 2026-10-25: seen again in v0.0.51-dev1: dev1 perf guard FIX-NOW: CHIM validation 121 s on 4.99 of 22 usable cores with independent frames (the only failed section; the stages passed)
- 2026-10-25 09:25 +0200: seen again in v0.0.51-dev3: dev3 build summary: chim ran under half its cores with units queued (1 time); the CHIM world was rebuilt for the interior sunlight
- 2026-10-26 14:00 +0200: seen again in v0.0.52-dev3: PERSISTING: dev3 perf guard FIX-NOW: CHIM validation 107s on 5.60 of 23 cores (independent frames); the waiver expired 2026-10-14
- 2026-10-27 17:10 +0200: seen again in v0.0.54-dev1: PERSISTING (27 October 2026): the CHIM zone walk gate ran 100 s on 0.83 of 7 usable cores in the combat playground MiniWind (run 155a523); its waiver expired on 14 October 2026.
- 2026-10-27 17:51 +0200: seen again in v0.0.53-dev3: PERSISTING (27 October 2026, the persisting worker): the v0.0.53-dev3 validation took 2 min 15 s on 4.86 of 13 cores, and the world pack took 2 min 58 s on 0.99 of a core.
- 2026-10-28 01:48 +0200: seen again in v0.0.54-dev1: PERSISTING (27 October 2026 evening): the CHIM zone walk gate ran 77 s on 0.96 of 7 cores; its waiver had expired on 14 October 2026, so the perf guard failed a MiniWind.
- 2026-10-28 04:51 +0200: seen again in v0.0.54-dev2: The builder's detector: chim ran on 7.4 of 24 cores for 150 s with 1351 units queued and 0 running, between the far-terrain and cut-group phases; chim's end 166 s on one core.
- 2026-11-02 02:43 +0200: seen again in v0.0.59-dev3: Seen again in 2026_11_02_v0.0.59-dev3_full-v0.0.59-dev3_0ce2752: the chim stage ran 17m38s at 15.1 of 23.5 cores, under half its cores with units queued twice, longest 3m31s.
- 2026-11-03: deferred by the maintainer: accepted for v0.0.59 as an exception: about 2.5 min of one-core CHIM work per full build (96 s terrain records), builder speed only; terrain records onto the pool in v0.0.60
- 2026-11-07: seen again in v0.0.62-dev1: Seen again in the v0.0.62-dev1 build: the CHIM validation ran 298 s on 3.49 of 24 cores; its waiver expired on 2026-11-03.
- 2026-11-09 15:12 +0200: seen again in v0.0.63-dev3: Seen again in the v0.0.63-dev3 build (run 2026_11_09_v0.0.63-dev3_full-v0.0.63-dev3-try2_6e68096), the first full CHIM world rebuild since the waiver expired on 3 November: the perf guard stopped the build's perf check on "CHIM validation ...
- 2026-11-11 01:51 +0200: seen again in v0.0.64-dev4: v0.0.64-dev4 full build: the CHIM validation ran 269 s on about 3 cores while the units around it ran wide; the waiver for this entry ended on 2026-11-03, so the perf guard counted it.
- 2026-11-23 06:54 +0200: seen again in v0.0.68-dev8: Seen again: in a build that had to rebuild the CHIM world stage, its packing and validation ran slower and on fewer cores than in the build before.
- 2026-12-03 23:10 +0200: seen again in v0.0.72-dev1: The full world build still packs its frames on one core for about four minutes (terrain records about 107 s).
- 2026-12-04 18:51 +0200: seen again in v0.0.72-dev3: Seen again in the v0.0.72-dev3 build: the pack step of the world stage spent about 100 s writing the terrain records on one core and about 55 s on the texture ids, so the stage ran well under its cores for about five minutes.
- 2026-12-17 15:02 +0200: seen again in v0.0.74: Seen again in the v0.0.74 release build: the CHIM world stage ran several minutes on a few of its cores in its serial phases.
- 2026-12-27 12:21 +0200: seen again in v0.0.77-dev4: In a development build of v0.0.77 the pack step of the world stage again ran on about one core for about ten minutes after the parallel part, most of it writing the terrain records.
- 2026-12-27 13:10 +0200: seen again in v0.0.77-dev4: The performance check of a development build of v0.0.77 again failed on the world stage's validation, which ran on about five of 23 cores for almost four minutes although its frames are independent.
- 2027-01-01 16:04 +0200: seen again in v0.0.79-dev3: Seen again in the v0.0.79-dev3 build: after the visibility pass (173 s at 11.6 cores) the textures are numbered one by one (217 s on one core), and the packing of the world takes 608 s at about one core, 350 s of it writing the land.
- 2027-01-01 17:19 +0200: seen again in v0.0.79-dev3: Seen in the v0.0.79-dev3 build: the world validation ran 277 seconds on 5 of 24 cores, and the build's own speed check failed on it.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.61-dev1 (5 November 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 25 times; something has to be done](#persisting-reported-25-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 3 November 2026 (v0.0.59)](#status-3-november-2026-v0059)
- [Status: 23 October 2026 (v0.0.48)](#status-23-october-2026-v0048)
- [Status: 16 October 2026](#status-16-october-2026)
- [Status: 11 October 2026](#status-11-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 3 November 2026 (v0.0.59)

Open. In the v0.0.59-dev3 full build (1,351 frames) the stage's under-half stretches were:

- the CHIM world pack: 2 min 14 s on one core (1 min 45 s to 4 min 36 s in every full build since v0.0.57), with
  the aprons step (12 s, one core) and the source and receipt step (18 s, 3.2 cores) beside it. The builder's
  detector counted about 3 minutes here with no unit running;
- the CHIM validation: 1 min 48 s on 6.0 of 23 cores (main-process work, as in the 25 October status).

The stats, heap gate and zone walk were not among them (18.3, pool and 19.8 cores).

Tried on branch v0.0.59-chimtail: the pack now takes each record's place in its sector file from the record sizes
instead of building the file and parsing it again (and building it twice with terrain references), and writes each
placement record once per frame instead of once per chunk it reaches. Same files
(`tests/test_chim_pack_layout.py` compares both methods byte for byte). Measured on the Seyda MiniWind (one town
frame): the pack took 2.2 s, the same as before (2.0 to 2.2 s), so those steps are not where its time goes. The
pack's time has to be profiled in a full build before the next change; the order of ids (handed out as the walk
first meets them) still keeps it on one core.

Changed on the same branch, not yet measured in a full build:

- The pack is split in two passes. A first walk hands out the texture ids in the same order (so every id and every
  record's home stay the same); then each frame's terrain and model images, with their texture ids filled in and
  their SHA-256, are made on the worker pool, frame by frame in pack order, while the walk packs the frames before
  it. The walk keeps the id order, the records, the sector files and the index. Its files are compared and written
  on threads. `AMIWIND_CHIM_PACK_IMAGES=serial` keeps the method before.
- The pack prints its parts: `CHIM world: pack texture ids` (time, cores), then one `CHIM world: pack` line with
  the seconds of each part, slowest first (waiting for images, terrain images, model images and ids, placement,
  chunk and terrain records, sector files, frame files), then `CHIM world: pack index and write`.
- Validation: the chunks' visibility rows are decoded with each frame's cross-checks on the workers instead of in
  the main process, and the cross-check results are handed back as they finish and put in frame order from a plain
  table, without the in-order map's scan of every held result (BUILD-ORDERED-MAP-SCAN-51). Its main process prints
  each part as a timed phase (load world, texture and model checks, variant audit, source ownership and chunk
  checks, frame set-up, cross-checks with the time spent waiting for the workers, whole-world checks).
- Same output: `tests/test_chim_pack_layout.py` builds three frames, and frames with terrain references, in all
  three ways (one walk, both passes in one process, both passes on two workers) and compares every file and the
  receipt; `tests/test_chim_check_pool.py` compares the serial and pool validation reports byte for byte and checks
  that a broken visibility row keeps its failure in place.

A one-frame MiniWind cannot show these steps (the pack of one town frame takes about 2 s). The next full build's log
gives the parts and their cores; the bug stays open until it shows the pack and the validation off one core.

Fixed in part. CHIM validation was timed phase by phase on the v0.0.51-dev1 world (22 cores, 1,351 frames): its
main process did about 96 s of its 116 s.

- The largest piece was packing the frame cross-check tasks for the workers: 716 MB, 9 s, of which 441 MB were the
  chunk trees, one small array per node. The workers waited (about 4 cores). The trees now go between the processes
  as three arrays (float32 planes, int32 children: the file's own sizes, so no value changes): the tasks are 436 MB,
  the cross-check phase 39 to 18 s, the main process 115 to 76 s of CPU (the same container, no unit cache on either
  side, 0 failures both).
- Every chunk's visibility row was decoded bit by bit in the main process (308,754 rows); they are read by their set
  bits only.
- The file rules walked the world with 184,236 stat calls; one os.scandir pass took that set-up from about 8 to 5 s.

With a warm unit cache, as a build runs it: 116 s, then 103 s after the packed trees, then 94 s, 0 failures. The
v0.0.51-dev2 build's perf guard passed (validation on 17.5 of 23 cores with a cold cache, its key having changed).

Left: the cross-check phase's main process is now the in-order map's own scanning of its held futures
([BUILD-ORDERED-MAP-SCAN-51](../BUGS.md), about 16 s, fixed only behind a key form change); a few
serial seconds of set-up; and the CHIM world pack on one core (1 min 56 s in dev1: model, texture and terrain ids are
handed out in the order the walk meets them, so it needs a redesign, profiled first).

## Status: 23 October 2026 (v0.0.48)

Fixed for v0.0.48. The last serial tail, the validation's whole-world read decoding every chunk's terrain record
again in the parent (468 s on 2.1 of 13.8 cores in dev2 try 8), is repaired on the v0.0.48 line (branch
v0.0.48-fix-build-speed: load 139 s on one core -> 32 s, the same world). The dev2 try 9 report (chim 1.75 of 11 cores
for 1 min 16 s) is not a tail of the stage's work: try 9 reused the chim stage from try 8, and its 78 s were the reuse
apply, which links and hashes the stage's 69,510 files (9.35 GB) again. That is disk-bound (read-only on the same
files: 23 to 25 s at 8 threads, 31 s at 24) and registered on its own: BUILD-REUSE-VERIFY-DISK-48. The CHIM stats
after the validation run on the pool too (BUILD-STATS-SERIAL-36).

## Status: 16 October 2026

PERSISTING in v0.0.41-dev5 (726 frames): the stage's final checks still ran in long one-core stretches between
pool phases (maintainer's measurement over the 46 minutes of the stage: validation 10.3 cores on average and on one
core for over half of its 6 minutes, the heap gate 2.9 cores, the zone walk dropping to one core between frames;
the world conversion's pools dropped from 20-24 to 4-8 cores every 1-3 minutes). Repaired in source on
v0.0.42-chim-pool, not shipped at the time of writing. What still held the checks on one core:

- every map started and stopped its own worker pool (one per phase and part of a phase);
- the walk measurement read every model of the world again for each of the 364 frames with doors, and the stats
  scanned every chunk of the world once per frame (quadratic in a world of 726 frames);
- the per-frame cross-checks (owners, reach copies, drawn boxes and their leaves, PVS and placement rows), the
  variant audit and the ownership sidecar checks ran one frame or mesh after another in the stage process;
- the "met before?" test of the pack-walk home rule searched a list for every model of every frame;
- the heap gate scanned its big frames one after another before the small frames, and every gate read and
  decoded the whole world again (about 13 s each);
- the zone walk pickled the world's model and texture tables into each of its 726 routes, and sized every
  chunk of the world in the stage process.

Repair (fixlist B1-B4, B9): `build_parallel.stage_pool` keeps ONE worker pool for the whole CHIM step (`chim_build
--pool stage`, the default; `--pool batch` keeps the method before); the cross-checks, the variant audit and the
ownership checks are frame and mesh units on it; a big frame's chunk checks go out in runs of 256 chunks; the heap
gate's big-frame slices and small frames are one map, largest first; the gates after the validation use the world
it read; the zone walk's workers read the tables once and size their own frame; one progress line per frame in
the validation, the heap gate, the zone walk and the world frames; the scheduler's heartbeat names a stage's live
worker count.

Measured on the finished dev5 world (read-only copy, 24 workers, one container, quiet machine, no pass cache):

| Phase | before (batch) | after (stage pool) | report SHA-256 |
| --- | --- | --- | --- |
| Validation | 353.6 s, 11.3 cores, 53 % of the time under 2 cores | 212.8 s, 18.5 cores, 16 % under 2 | identical (`42941178...`) |
| Heap gate | 33.8 s, 2.7 cores, 55 % under 2 | 12.3 s, 3.3 cores, 12 % under 2 | identical (`68c73e13...`) |
| Zone walk | 57.9 s, 7.6 cores, 67 % under 2 | 43.5 s, 13.0 cores, 45 % under 2 | identical (`53c50577...`) |
| Total | 445 s | 269 s (-40 %) | |

The pool started once for the three phases (6 maps, about 2,700 tasks). Left: loading the world (about 13 s), the
chunk-record part of the per-frame checks and the source ownership comparison (about 10 s) are still one core;
the zone walk's last stretch is its largest routes. `tests/test_chim_check_pool.py` and `tests/test_stage_pool.py`
compare both methods byte for byte (passing and failing worlds) and check the progress lines and the largest-first
order.

## Status: 11 October 2026

Open; repaired in source on v0.0.36-chim-speed (not shipped). Measured on the finished world of the dev3 build
(read-only, in a throwaway container, 16 workers on a loaded machine). A build of the repaired head will confirm it.

## Symptom

In `2026_10_10_v0.0.36-dev3_full-coast-chim-regions-270-compiled-hull_3b5e7a9` the chim stage built its 273
frames on the worker pool in 16.5 minutes, then ran on about one core from minute 19 to minute 29 of the build.
The file times show the order: world written, validation report 8 minutes later, heap gate report 1 minute after
that, zone walk report 1 minute after that. The build held 12 to 24 workers at the time.

## Where

- `tools/chim/validate.py` `validate`: the brush checks of every model and every chunk, the world subtree of every
  chunk, the ground coverage and the hull seams of every chunk ran one after another in the stage process.
- `tools/chim/heap.py` `ring_peak`: its own process pool, sized once from the stage's start share (8 workers in
  dev3; the stage held 24 later).
- `tools/chim/zone_sim.py` `walk`: one frame after another.

## How it happened

The world conversion moved onto the worker pool (BUILD-CHIM-STAGE-IDLE-START-36) and its per-frame checks moved
early (BUILD-CHIM-VALIDATE-LATE-36), but the whole-world checks after it were written for worlds of one to three
frames. With 273 frames they became a serial tail. The early frame checks and the final validation also ran the
same ground and seam checks on the same chunks.

## Why it was not caught

No phase timing in the chim stage until BUILD-PROFILE-SECTIONS-MISSING-36; the tail only showed in the Monitor's
trace sections and the report files' times.

## Reproduction

Always: any chim stage with many frames.

## Repair

On the shared layer, for every caller:

- `validate()` takes `jobs`: the model checks (64 models per task) and the per-chunk checks (one frame per task,
  largest first) run on `build_parallel.ordered_map`, which follows the stage's live worker allowance. Results
  are put back in the serial order, so the failure list and the world are the same.
- Each of those units, the early frame checks and each frame's zone walk is keyed by SHA-256 of exactly what it
  reads (chunk images, places, the frame's source section, model images, the zone library's bytes, the sizes and
  settings) in the stage's hashed pool (`pass_cache`, AMIWIND_PASS_CACHE). A rerun with nothing changed computes
  none of them again.
- The heap gate's frames run on `ordered_map` (largest first, live allowance) instead of a fixed pool.
- The zone walk's frames run on `ordered_map`.
- `chim_build.py` hands the stage's workers to the validation, the heap gate and the zone walk.

## Verification

On the dev3 world, 16 workers, loaded machine:

| Phase | dev3 (serial) | repaired, first run | repaired, nothing changed |
| --- | --- | --- | --- |
| Validation | about 8 min | 160 s | 28 s (317 of 317 units reused) |
| Heap gate | about 1 min | 36 s | 24 s |
| Zone walk | about 1 min (77 s) | 32 s | 15 s (273 of 273 frames reused) |

Heap gate and zone walk reports are byte-identical to dev3's. The validation report is identical between 1 worker
and 16 (byte compare); against dev3's report it differs only by a check added after dev3 was built.
`tests/test_chim_stage_speed.py`: 1 worker equals several for validation, stair gate and zone walk; a rerun with
nothing changed recomputes no validation, early-check or zone-walk unit.

## Prevention

`tests/test_chim_stage_speed.py` keeps the checks on the shared pool and the reuse by hash. BUILD-UNDERUSE-GATE-36
lists any phase over 30 s on under half its stage's workers as a fix item.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Build speed (`build-speed`). Every stage on the shared worker pool; per-stage time and CPU in the build profile. See [families](README.md#families).

- [ACTOR-CONTACT-NEW-BODY-62](ACTOR-CONTACT-NEW-BODY-62.md): With the v0.0.62 character bake one cave resident (Breves Omoril in Kunirai) no longer fits his floor: the actor placement gate stopped the release build late in the image step
- [ACTOR-STORM-ATRONACH-REBAKED-EVERY-BUILD-73](ACTOR-STORM-ATRONACH-REBAKED-EVERY-BUILD-73.md): Every build that re-runs the actor library bakes the storm atronach's model again (about 25 seconds), while every other creature and NPC comes from the unit cache
- [AW-CONCURRENT-BUILDS-OVERSUBSCRIBE-36](AW-CONCURRENT-BUILDS-OVERSUBSCRIBE-36.md): Concurrent master-builder builds oversubscribe the machine: a gate step fails with 'cp: Cannot allocate memory'
- [AW-LEASE-DEAD-CONTAINER-54](AW-LEASE-DEAD-CONTAINER-54.md): A core lease whose build was killed keeps its cores and memory for 24 hours
- [AW-LEASE-MEMORY-DEADLOCK-36](AW-LEASE-MEMORY-DEADLOCK-36.md): Memory leases deadlocked builds: a 44 GiB build never fit while any gate held its 6 GiB, so builds queued for hours
- [AW-LEASE-NO-GROW-36](AW-LEASE-NO-GROW-36.md): A running build's core lease did not grow back when gates ended, and its worker pools never grow
- [AW-QUEUE-DEAD-TICKET-54](AW-QUEUE-DEAD-TICKET-54.md): A requester killed while queued leaves its queue ticket at the head of the strict FIFO: every build machine-wide waited
- [BUILD-ACTOR-CENSUS-ALLOW-LATE-69](BUILD-ACTOR-CENSUS-ALLOW-LATE-69.md): A wrong allowance of the placed actor census stops a build only in its last stage, after the world stages
- [BUILD-ACTOR-LIBRARY-SHARE-RACE-67](BUILD-ACTOR-LIBRARY-SHARE-RACE-67.md): The actor library stage's two pools wrote their worker share through one temporary file name: a write found its file gone
- [BUILD-ACTOR-LIBRARY-UNDERUSED-54](BUILD-ACTOR-LIBRARY-UNDERUSED-54.md): The actor-library stage ran at 2.69 of 8 allowed cores with 130 units queued and 7 running
- [BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72](BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72.md): The actor library waits for world stages that only replay cached work, because its reused town stages wait for other stages to rewrite their files
- [BUILD-AFTER-IMAGE-FRAMES-WALK-ONE-THREAD-77](BUILD-AFTER-IMAGE-FRAMES-WALK-ONE-THREAD-77.md): After the image step the builder walks the region frame folders on one thread for several minutes
- [BUILD-AGA-AT-TEXT-LIMIT-60](BUILD-AGA-AT-TEXT-LIMIT-60.md): tools/build_aga.py is 7 bytes under the release text size limit: the next change to it fails the gate unless a stage is split out
- [BUILD-BALMORA-KEY-PALETTE-OVERBROAD-68](BUILD-BALMORA-KEY-PALETTE-OVERBROAD-68.md): A scene palette change re-bakes every Balmora interior room and resident although about half the rooms and all residents come out byte for byte the same
- [BUILD-BODY-BAKE-SLOWER-44](BUILD-BODY-BAKE-SLOWER-44.md): The image step's player body bake ran 42 % slower than its baseline with the same 40 bodies
- [BUILD-CACHE-ABSOLUTE-PATHS-33](BUILD-CACHE-ABSOLUTE-PATHS-33.md): Stage fingerprints contain absolute paths, so a moved workspace or checkout reuses nothing
- [BUILD-CACHE-CHIM-UNITS-33](BUILD-CACHE-CHIM-UNITS-33.md): The chim stage's fingerprint changes whenever the CHIM unit cache gains units, so the stage is never reused
- [BUILD-CACHE-CLOSURE-WIDE-33](BUILD-CACHE-CLOSURE-WIDE-33.md): Stage fingerprints count every module any imported module could import, so unrelated edits rebuild most stages
- [BUILD-CACHE-NO-CUTOFF-33](BUILD-CACHE-NO-CUTOFF-33.md): A rebuilt stage whose outputs come out unchanged still rebuilds every stage after it
- [BUILD-CACHE-OVERBROAD-33](BUILD-CACHE-OVERBROAD-33.md): CHIM builds rerun the scene chain after merges that cannot change its outputs
- [BUILD-CACHE-PER-WORKSPACE-33](BUILD-CACHE-PER-WORKSPACE-33.md): Per-file caches live in each build workspace, so a build on a new volume with --reuse-from converts everything again (MiniWind media 1,195 s instead of seconds)
- [BUILD-CACHE-TEMP-NAME-SAME-PID-79](BUILD-CACHE-TEMP-NAME-SAME-PID-79.md): Two builds in separate containers can leave an empty entry in a shared build cache
- [BUILD-CACHE-TRACE-PYTHONPATH-33](BUILD-CACHE-TRACE-PYTHONPATH-33.md): The stage read trace refused reuse of a reused run when another checkout was on PYTHONPATH
- [BUILD-CELL-PROGRESS-UNDECLARED-OUTPUT-67](BUILD-CELL-PROGRESS-UNDECLARED-OUTPUT-67.md): The tracker data stage (cell-progress) writes flora-support.json at the run folder's top, outside its declared outputs, so a later build refuses to reuse the stage
- [BUILD-CENSUS-PHASE-UNDERUSED-68](BUILD-CENSUS-PHASE-UNDERUSED-68.md): A fresh census stage ran on under 4 of 22 cores for about 6 minutes before its worker pool started
- [BUILD-CHECK-EARLIER-CHECKOUT-KEYS-ONE-CORE-73](BUILD-CHECK-EARLIER-CHECKOUT-KEYS-ONE-CORE-73.md): The build's reuse check spends about a minute on one core for each earlier build in the reuse chain before it plans any stage, although the analysis of each of those builds is taken from its store
- [BUILD-CHECK-ONE-CORE-66](BUILD-CHECK-ONE-CORE-66.md): The build's reuse check runs about six minutes on one core, and every snapshot runs it twice before its build starts
- [BUILD-CHECK-REPEATED-AFTER-PASSED-CHECK-68](BUILD-CHECK-REPEATED-AFTER-PASSED-CHECK-68.md): Before building, the builder checks the plan again even when an identical check passed a few minutes earlier
- [BUILD-CHIM-CACHED-REBUILD-PARENT-BOUND-74](BUILD-CHIM-CACHED-REBUILD-PARENT-BOUND-74.md): When the CHIM stage reruns over cached area units, its 24 pool workers wait on the main process and the stage uses about a third of its cores
- [BUILD-CHIM-CONVERTER-CHANGE-FULL-REBUILD-46](BUILD-CHIM-CONVERTER-CHANGE-FULL-REBUILD-46.md): A change in the shared collision converter rebuilds every CHIM frame and everything after it, even where the output is identical
- [BUILD-CHIM-FRAME-SWAP-LATE-36](BUILD-CHIM-FRAME-SWAP-LATE-36.md): The image step builds 335 legacy maps of cells already on CHIM, then removes them before packing
- [BUILD-CHIM-KEY-SKY-OVERLAY-TABLE-59](BUILD-CHIM-KEY-SKY-OVERLAY-TABLE-59.md): The CHIM world stage and its ocean units are keyed by the whole sky palette overlay module, so a new image file extension rebuilds the CHIM world
- [BUILD-CHIM-KEY-SOURCE-UNITS-ENV-68](BUILD-CHIM-KEY-SOURCE-UNITS-ENV-68.md): The source catalogue cache of the CHIM areas puts the settings of several unrelated modules into the CHIM world stage's key
- [BUILD-CHIM-MAIN-MEMORY-46](BUILD-CHIM-MAIN-MEMORY-46.md): The CHIM stage main process holds so much memory that the memory guard starves its own workers
- [BUILD-CHIM-POOL-MEMORY-THROTTLE-59](BUILD-CHIM-POOL-MEMORY-THROTTLE-59.md): A CHIM stage rebuild runs its area pool on 8 of 24 workers because the stage's parent and the stages beside it hold most of the build's memory
- [BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76](BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76.md): A ground change recomputes the whole world's visibility rows, about ten hours instead of minutes
- [BUILD-CHIM-REGION-FRAMES-TAIL-43](BUILD-CHIM-REGION-FRAMES-TAIL-43.md): The CHIM region-frame step runs its last frames on one worker while the other cores sit idle
- [BUILD-CHIM-REPORT-FLOODS-LOG-73](BUILD-CHIM-REPORT-FLOODS-LOG-73.md): When the CHIM stage is rebuilt, its validation prints the whole per-frame report into the build log as indented JSON (50 to 100 MB), and the stage waits on that printing at a fraction of its cores
- [BUILD-CHIM-SERIAL-SECTIONS-44](BUILD-CHIM-SERIAL-SECTIONS-44.md): The CHIM stage runs several sections on one core while units wait: visibility rows starve their workers
- [BUILD-CHIM-SOURCE-REPEAT-41](BUILD-CHIM-SOURCE-REPEAT-41.md): The CHIM stage parsed the whole master and read the same models again for every area: 723 source stages took 24,500 CPU seconds
- [BUILD-CHIM-STAGE-IDLE-START-36](BUILD-CHIM-STAGE-IDLE-START-36.md): The chim stage of the 270-frame coast build spends its first 35-45 minutes on 1-4 cores while it holds 12-24 workers
- [BUILD-CHIM-STAIR-JOBS-AT-LAUNCH-42](BUILD-CHIM-STAIR-JOBS-AT-LAUNCH-42.md): In-stage pools of the CHIM step stay at the --jobs the stage was launched with: the v0.0.42 final's stair gate walked on 2 workers with an allowance of 12
- [BUILD-CHIM-STAIR-NO-REUSE-42](BUILD-CHIM-STAIR-NO-REUSE-42.md): The v0.0.42 final walked all 1,118 frames again: the walks of the passed dev1 build carry no check mark, because its launcher never promotes them
- [BUILD-CHIM-STATS-SERIAL-TAIL-36](BUILD-CHIM-STATS-SERIAL-TAIL-36.md): The chim stage ended with its statistics validating the whole CHIM world a second time, on one core with no output (7 min 44 s on 273 frames)
- [BUILD-CHIM-UNIT-HULL-KEY-33](BUILD-CHIM-UNIT-HULL-KEY-33.md): CHIM unit cache ignores the standing-hull form: a --model-hull chain build reused routed-hull model units
- [BUILD-CHIM-VIS-ROWS-KEY-BROAD-46](BUILD-CHIM-VIS-ROWS-KEY-BROAD-46.md): The CHIM visibility rows are keyed on the frames' whole collision, so every collision change redoes 75,904 units, and each frame took 4 times longer
- [BUILD-CHIM-VIS-ROWS-SERIAL-42](BUILD-CHIM-VIS-ROWS-SERIAL-42.md): The CHIM visibility rows of a build with many new frames run on one worker at a time and print nothing for half an hour or more
- [BUILD-CHIM-WORLD-FRAMES-SERIAL-69](BUILD-CHIM-WORLD-FRAMES-SERIAL-69.md): The main world stage writes all of its frames one at a time on one core, even when every unit comes from the cache and only one town's frames changed
- [BUILD-CHIM-WORLD-POOL-BROKEN-64](BUILD-CHIM-WORLD-POOL-BROKEN-64.md): The first full build with routed standing hulls stopped in the CHIM world step: a converter worker ended abruptly
- [BUILD-CHIM-WORLD-SERIAL-TAIL-41](BUILD-CHIM-WORLD-SERIAL-TAIL-41.md): After the region frames the CHIM world conversion prepared the towns one after another and worked out 723 frames' visibility rows in turn: about 7 minutes on 1 to 5 of 24 cores
- [BUILD-CLEAN-REFUSED-BY-OWN-EARLY-CHECKS-71](BUILD-CLEAN-REFUSED-BY-OWN-EARLY-CHECKS-71.md): A clean build in a new, empty workspace is refused before its first stage: the builder's own early checks fill the cache it requires to be empty
- [BUILD-DEV1-TAIL-STAGES-HALF-CORES-75](BUILD-DEV1-TAIL-STAGES-HALF-CORES-75.md): A development build ran on about 10 of its 24 cores for six minutes across its engine, tracker data and room stages
- [BUILD-DIGEST-SUMMARY-DROPS-30S-RULE-77](BUILD-DIGEST-SUMMARY-DROPS-30S-RULE-77.md): The build summary says no stage time changed by more than 20 %, while its rule also needs a change of 30 s, so stages that changed by more than 20 % go unmentioned
- [BUILD-DIRECT-START-CELL-LATE-57](BUILD-DIRECT-START-CELL-LATE-57.md): A MiniWind with --direct-to-game-map cell:X,Y outside its maps fails only in the image step, 12 minutes in
- [BUILD-DOOR-CHECK-LATE-54](BUILD-DOOR-CHECK-LATE-54.md): The door engine check reads only the CHIM world's collision but runs in image finalize, hours into a full build
- [BUILD-DOOR-REACH-CPU-PER-UNIT-77](BUILD-DOOR-REACH-CPU-PER-UNIT-77.md): The door reach check used more CPU time per unit than in earlier builds
- [BUILD-DOOR-REACH-CPU-PER-UNIT-BUSY-HOST-77](BUILD-DOOR-REACH-CPU-PER-UNIT-BUSY-HOST-77.md): In a build with the serial link left out, the image's door check ran again and took 57 % more processor time per frame than before while other work ran beside it, so the speed check failed
- [BUILD-DOOR-REFERENCE-SERIAL-33](BUILD-DOOR-REFERENCE-SERIAL-33.md): The door step reads the whole master once per destination cell
- [BUILD-ENGINE-SOURCE-KEY-BROAD-36](BUILD-ENGINE-SOURCE-KEY-BROAD-36.md): Any engine source edit changes the keys of the chim and world-flora stages
- [BUILD-ENGINE-STAGE-TWO-CORES-75](BUILD-ENGINE-STAGE-TWO-CORES-75.md): The engine stage of a build uses about two of its planned cores
- [BUILD-ENGINE-STAGE-UNDERUSED-73](BUILD-ENGINE-STAGE-UNDERUSED-73.md): The engine stage uses 6 of 24 workers when it runs alone
- [BUILD-ENGINE-TWO-JOBS-IN-REUSE-BUILD-74](BUILD-ENGINE-TWO-JOBS-IN-REUSE-BUILD-74.md): A build that reuses almost every stage compiles the engine with two compiler jobs while the other cores wait
- [BUILD-ENV-FINGERPRINT-GLOBAL-33](BUILD-ENV-FINGERPRINT-GLOBAL-33.md): The stair rule setting invalidates the reuse cache of every build stage, including stages that never read it
- [BUILD-ETA-CHIM-STALE-48](BUILD-ETA-CHIM-STALE-48.md): The build ETA said the CHIM world had about 4 minutes left for over 20 minutes while 40 % of its frames remained
- [BUILD-ETA-CLOCK-UTC-ONLY-46](BUILD-ETA-CLOCK-UTC-ONLY-46.md): The build ETA printed its finish time on the container clock (UTC) only: 12:53 read as three hours ago on a +03:00 host
- [BUILD-ETA-FRAME-SCALING-63](BUILD-ETA-FRAME-SCALING-63.md): The build progress scales one-frame test builds up to the whole island: a 34-hour chim estimate
- [BUILD-ETA-MULTISET-STAGE-73](BUILD-ETA-MULTISET-STAGE-73.md): The build's time estimate stays at the same value while a stage that makes several sets of units runs, because it counts only the set it is on
- [BUILD-EXCLUDE-STAGE-CLOSURE-33](BUILD-EXCLUDE-STAGE-CLOSURE-33.md): The quick test build table entered every conversion stage's fingerprint through the stage scheduler
- [BUILD-FIGHTER-BAKE-SLOWER-62](BUILD-FIGHTER-BAKE-SLOWER-62.md): The image step's arena fighter bake took 130 s in the v0.0.62 release build against 44 s before (+198 %) with the same 4 units
- [BUILD-FINAL-HDF-HASH-SERIAL-77](BUILD-FINAL-HDF-HASH-SERIAL-77.md): A full build hashed its finished disk image only at the very end, after the counts: about 80 s of reading on its own
- [BUILD-FLORA-FALLBACK-RETRY-35](BUILD-FLORA-FALLBACK-RETRY-35.md): The routed-hull fallback of a flora overlay could not retry: the failed try's candidate folder was looked up from the wrong place
- [BUILD-GAME-MAP-ONE-WORKER-77](BUILD-GAME-MAP-ONE-WORKER-77.md): The builder's game map stage runs on one worker for several minutes although it is given twelve
- [BUILD-HAND-CATALOG-SERIAL-32](BUILD-HAND-CATALOG-SERIAL-32.md): The hand-catalog stage bakes every race and sex one after another
- [BUILD-HAND-CATALOG-SLOW-BESIDE-ACTORS-69](BUILD-HAND-CATALOG-SLOW-BESIDE-ACTORS-69.md): The hand catalog build stage runs about seven times slower than its usual time while the creature models bake beside it
- [BUILD-HEAP-GATE-AFTER-STAIRS-46](BUILD-HEAP-GATE-AFTER-STAIRS-46.md): The 12-second CHIM heap gate runs after the two-hour stair walk, so an over-budget frame fails the build late
- [BUILD-HULL-EARLY-CHECK-FEW-CORES-73](BUILD-HULL-EARLY-CHECK-FEW-CORES-73.md): The early check that measures the outer hull of every reused actor model runs for about two and a half minutes on four processes while the build holds every core
- [BUILD-IDLE-STAGES-33](BUILD-IDLE-STAGES-33.md): Scene-chain stages leave most of the workers they hold idle
- [BUILD-IMAGE-AFTER-OPTIMIZER-SERIAL-68](BUILD-IMAGE-AFTER-OPTIMIZER-SERIAL-68.md): After its optimizer check the image step ran on one of 22 cores for more than six minutes, with no named section
- [BUILD-IMAGE-AUDIO-SERIAL-36](BUILD-IMAGE-AUDIO-SERIAL-36.md): The image step puts the audio payload in one file at a time while 22 of 24 cores sit idle
- [BUILD-IMAGE-CHIM-MAPS-SERIAL-36](BUILD-IMAGE-CHIM-MAPS-SERIAL-36.md): The image step writes the CHIM region cells' .chim maps one by one on half a core, silently
- [BUILD-IMAGE-FINALIZE-UNDERUSED-48](BUILD-IMAGE-FINALIZE-UNDERUSED-48.md): The image step ran on about 4 of 24 cores for 85 s after the player view (serial steps, then finalize at 2.6 cores), and the underused warning named no sub-step
- [BUILD-IMAGE-FRAME-MAP-HEAP-SERIAL-36](BUILD-IMAGE-FRAME-MAP-HEAP-SERIAL-36.md): The image step's CHIM frame-map heap check runs on one core: 66 s to 4.5 min per build while 23 cores idle
- [BUILD-IMAGE-FRAMEMAP-HEAP-SERIAL-76](BUILD-IMAGE-FRAMEMAP-HEAP-SERIAL-76.md): The image stage measures every frame map's heap one after another on one core before its parallel part
- [BUILD-IMAGE-HASH-UNDERUSED-36](BUILD-IMAGE-HASH-UNDERUSED-36.md): The image step hashes 34,592 payload files on 3 of 24 cores (one file per pool task)
- [BUILD-IMAGE-HEAP-AUDIT-UNDERUSED-36](BUILD-IMAGE-HEAP-AUDIT-UNDERUSED-36.md): The image step's world map heap audit estimates 170 maps on 5.3 of 24 cores
- [BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66](BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66.md): The image step of the v0.0.66-dev9 build wrote its partitions in 107 seconds where the earlier build took 67
- [BUILD-IMAGE-NOT-INCREMENTAL-33](BUILD-IMAGE-NOT-INCREMENTAL-33.md): The image step redoes every per-map pass and the whole pack on every build
- [BUILD-IMAGE-NPC-CHECKS-LATE-44](BUILD-IMAGE-NPC-CHECKS-LATE-44.md): The image step's player body and guard torch bakes fail only at the end of a full build instead of before the expensive stages
- [BUILD-IMAGE-REGION-MAPS-SERIAL-43](BUILD-IMAGE-REGION-MAPS-SERIAL-43.md): The image step's CHIM frame-map phases run on one core: the world read six times, ground traces on whole frames
- [BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52](BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52.md): The image step scans maps on about one core and runs the actor ground check under half the pool
- [BUILD-IMAGE-SERIAL-32](BUILD-IMAGE-SERIAL-32.md): The image step runs on one core for about 23 minutes per pass
- [BUILD-IMAGE-SOURCE-MANIFEST-REPARSED-47](BUILD-IMAGE-SOURCE-MANIFEST-REPARSED-47.md): The image step parses the 694 MB CHIM source manifest three times, on one core each (16.0 s, 18.5 s, 17.1 s)
- [BUILD-IMAGE-STAGE-HALF-JOBS-78](BUILD-IMAGE-STAGE-HALF-JOBS-78.md): The image step runs with half the build's job count and has a section that runs on one core
- [BUILD-IMAGE-STAIR-WALK-CORES-43](BUILD-IMAGE-STAIR-WALK-CORES-43.md): The image step's stair walk used 45 % of its cores in the v0.0.43-dev3 build (95 % before): the perf guard failed its walk_unit section
- [BUILD-IMAGE-STAIR-WALK-SERIAL-36](BUILD-IMAGE-STAIR-WALK-SERIAL-36.md): The image step's stair walk runs one map per worker: a single heavy room keeps one core busy for 13-19 minutes while the others sit idle
- [BUILD-IMAGE-STARVED-BY-GATES-73](BUILD-IMAGE-STARVED-BY-GATES-73.md): A build's image stage ran at about a quarter of its cores while three gate suites ran at the same time
- [BUILD-IMAGE-UNDERUSED-32](BUILD-IMAGE-UNDERUSED-32.md): Parts of the image step still run serially or leave most CPUs idle
- [BUILD-IMAGE-WORLD-READ-FRAMES-47](BUILD-IMAGE-WORLD-READ-FRAMES-47.md): The image step CHIM world read ran its frame-read pool at 2.96 of 24 cores for 102 s (91 units): perf guard FIX-NOW
- [BUILD-INPUTCHECK-SLOW-32](BUILD-INPUTCHECK-SLOW-32.md): The game data reference check takes over 12 minutes through Docker
- [BUILD-INPUTS-LOCK-TMP-RACE-54](BUILD-INPUTS-LOCK-TMP-RACE-54.md): Two MiniWinds started together race on the input lock: one fixed temp name, so the first build dies at start
- [BUILD-INTERIORS-UNDERUSED-62](BUILD-INTERIORS-UNDERUSED-62.md): The Balmora interiors stage ran at 2.46 of 12 allowed cores with 16 units queued in the v0.0.62 release build
- [BUILD-INTRO-ACTOR-BAKE-FEW-CORES-73](BUILD-INTRO-ACTOR-BAKE-FEW-CORES-73.md): When the intro stage's actors are rebaked, the stage runs about one worker per actor (10) and tails off to a few cores for several minutes while the other cores of the build wait
- [BUILD-INTRO-LOW-CORES-72](BUILD-INTRO-LOW-CORES-72.md): The opening stage ran for well over a minute on under half the cores the build gave it
- [BUILD-JOBS-RESOLVE-PER-STAGE-32](BUILD-JOBS-RESOLVE-PER-STAGE-32.md): With automatic jobs, stages of one build plan can get different worker counts
- [BUILD-KIT-SOURCE-COPY-ONE-CORE-67](BUILD-KIT-SOURCE-COPY-ONE-CORE-67.md): The source copy of a release kit writes 4.5 GB on about one core and takes about eighteen minutes
- [BUILD-LARGE-ROOMS-CHECK-LATE-66](BUILD-LARGE-ROOMS-CHECK-LATE-66.md): The large-rooms table check runs about an hour and a half into a build instead of in its first minute
- [BUILD-LAYOUT-PARTITION-SLOWER-78](BUILD-LAYOUT-PARTITION-SLOWER-78.md): Taking the world partition from the cache ran 30 % slower than in the previous release build
- [BUILD-M68K-ICE-SKEL-PARSE-52](BUILD-M68K-ICE-SKEL-PARSE-52.md): The m68k compiler crashed on the animation table parse (internal compiler error in patch_jump_insn); the host tests compile it with the host compiler only
- [BUILD-MEMPLAN-CHIM-5-OF-22-68](BUILD-MEMPLAN-CHIM-5-OF-22-68.md): The build's memory plan runs the outdoor world stage on 5 of 22 workers, taking about an hour instead of about half that, because it counts a 25 GB parent process
- [BUILD-MINIWIND-FINGERPRINT-ENGINE-33](BUILD-MINIWIND-FINGERPRINT-ENGINE-33.md): Every build stage's source fingerprint took in the engine sources through the MiniWind module
- [BUILD-MINIWIND-STAGE-CLOSURE-33](BUILD-MINIWIND-STAGE-CLOSURE-33.md): The MiniWind plan puts the CHIM builder modules into every conversion stage's fingerprint
- [BUILD-MODEL-CENSUS-WHOLE-FILE-KEY-76](BUILD-MODEL-CENSUS-WHOLE-FILE-KEY-76.md): The model census after the image measures every model again when any line of its fifteen code files changes
- [BUILD-NESTED-POOL-ALLOWANCE-33](BUILD-NESTED-POOL-ALLOWANCE-33.md): Pool workers open their own pools sized to the whole stage's allowance
- [BUILD-NEW-WORK-NOT-FIRST-66](BUILD-NEW-WORK-NOT-FIRST-66.md): The builder does not run the work that is new in a build first, so a failure in new content can show hours in
- [BUILD-NO-STALL-ALERT-66](BUILD-NO-STALL-ALERT-66.md): A build reports no progress before its first stage and has no stall alert: an idle or one-core start-up or a stalled stage goes unnoticed unless someone watches the monitor
- [BUILD-NPC-GALLERY-KEY-NEUTRAL-READ-47](BUILD-NPC-GALLERY-KEY-NEUTRAL-READ-47.md): The NPC gallery stage is never reused: making its model keys reads tools/chim/units.py, which the stage key leaves out
- [BUILD-NPC-GALLERY-REBUILT-46](BUILD-NPC-GALLERY-REBUILT-46.md): The NPC gallery (3,551 models, 36 minutes) is rebuilt after a change in collision code that its models do not use
- [BUILD-NPCLOD-PATH-ARG-34](BUILD-NPCLOD-PATH-ARG-34.md): The first --npc-lod on build stopped at its area stage: a Path in the command broke build-state.json
- [BUILD-OOM-TIP-WIDTH-BLIND-73](BUILD-OOM-TIP-WIDTH-BLIND-73.md): The memory-stop advice judges whether a stage is one process from the width of the build that measured it, so a stage measured at fewer workers is called one process even when its workers hold most of its memory at full width
- [BUILD-OPTIMIZER-CACHE-KEY-BROAD-36](BUILD-OPTIMIZER-CACHE-KEY-BROAD-36.md): Regression: the image step's BSP optimizer pass cache reused 13 of 2,658 maps; its key covers the whole image tool, so any image-code change redoes every map
- [BUILD-OPTION-RECORD-KEYS-STAGES-47](BUILD-OPTION-RECORD-KEYS-STAGES-47.md): A new builder option entry rebuilds the CHIM, town, flora, engine and image stages: their keys counted all of config/
- [BUILD-ORDERED-MAP-SCAN-51](BUILD-ORDERED-MAP-SCAN-51.md): The pool map that hands results back in input order scans every held future on each turn: the main process works O(n squared) while large maps run
- [BUILD-ORDERED-WINDOW-33](BUILD-ORDERED-WINDOW-33.md): The ordered worker pool idles behind one slow item, and hands long items out last
- [BUILD-PACK-FIRST-FILL-ONE-CORE-79](BUILD-PACK-FIRST-FILL-ONE-CORE-79.md): The builder packs the game's files on one to two cores the first time, however many it may use
- [BUILD-PARTITION-GROWTH-UNGATED-36](BUILD-PARTITION-GROWTH-UNGATED-36.md): Nothing gates the number of world partitions or the growth of the image
- [BUILD-PASS-KEY-TOP-BROAD-43](BUILD-PASS-KEY-TOP-BROAD-43.md): A pass key counts a reached module's whole import-time code: a new constant in chim/models.py rekeyed all 1,295 region frame maps
- [BUILD-PERF-GUARD-BUSY-HOST-CORES-61](BUILD-PERF-GUARD-BUSY-HOST-CORES-61.md): The perf guard fails a build on a lower core share even when it has marked the run as a busy host
- [BUILD-PIPELINE-UNDERUTILIZATION-36](BUILD-PIPELINE-UNDERUTILIZATION-36.md): Umbrella: several builder phases run on one core while the rest of the machine idles, and some do work the build no longer needs
- [BUILD-PLAN-AT-RISK-CASCADE-64](BUILD-PLAN-AT-RISK-CASCADE-64.md): The start-up resource plan counts a stage whose reuse is at risk as reused, so a rebuilt stage that writes different files makes the build run much longer than planned
- [BUILD-PLAN-BESIDE-STALE-48](BUILD-PLAN-BESIDE-STALE-48.md): The resource plan held a reuse build at 1 of 24 room batch workers against memory that stages it no longer runs held in the measured run
- [BUILD-PLAN-HISTORY-ROW-CORRUPT-54](BUILD-PLAN-HISTORY-ROW-CORRUPT-54.md): The resource plan refuses every 16 GiB build: the mwscript stage is priced at 32,412 MiB from one corrupt history row, while its largest process measured 277 MiB
- [BUILD-PLAN-PESSIMISTIC-48](BUILD-PLAN-PESSIMISTIC-48.md): The start-up resource plan predicts hours for stages that run in minutes: it sums every stage that could run beside one at full speed
- [BUILD-PLAN-UNIT-KEY-UNREADABLE-67](BUILD-PLAN-UNIT-KEY-UNREADABLE-67.md): The build's stage plan cannot read the creature-model unit keys: it prints '? of 97 units (key unreadable)' beside '0 of 97 from the cache'
- [BUILD-PLAYER-PARTS-HALF-CORES-71](BUILD-PLAYER-PARTS-HALF-CORES-71.md): A full rebake of the third-person body parts ran on about half of the build's cores
- [BUILD-PLAYER-VIEW-FP-PARTS-WAIT-ON-SERIAL-BAKES-76](BUILD-PLAYER-VIEW-FP-PARTS-WAIT-ON-SERIAL-BAKES-76.md): The player view stage runs its few remaining player-part bakes on one core while its first-person parts wait, all of them queued and none running
- [BUILD-PLAYER-VIEW-ORPHAN-DONE-KEYERROR-72](BUILD-PLAYER-VIEW-ORPHAN-DONE-KEYERROR-72.md): The build stops in the player view when a later fitting try finishes in the same wait as the decision that stops it
- [BUILD-PLAYER-VIEW-REBUILT-ON-REUSE-72](BUILD-PLAYER-VIEW-REBUILT-ON-REUSE-72.md): A build reusing an earlier run makes the player view again although its outputs come out the same
- [BUILD-PLAYER-VIEW-UNDERUSED-48](BUILD-PLAYER-VIEW-UNDERUSED-48.md): The image step player view remade all 80 player bodies in every build on four fresh worker pools (2m05s at 16.2 of 24 cores)
- [BUILD-PLAYER-VIEW-UNITS-REKEYED-66](BUILD-PLAYER-VIEW-UNITS-REKEYED-66.md): The layer-view unit keys re-keyed every player view unit: the first dev2 build baked all 80 again
- [BUILD-POOL-COST-HISTORY-NEVER-WRITTEN-72](BUILD-POOL-COST-HISTORY-NEVER-WRITTEN-72.md): Four worker pools never write their cost history: their callers read the results beside a list, which leaves the pool unfinished before it records the times
- [BUILD-POOL-MEMORY-PEAK-48](BUILD-POOL-MEMORY-PEAK-48.md): The CHIM and room stages ran side by side at 42 of 44 GiB and were both throttled to one worker for over ten minutes
- [BUILD-POOL-TINY-UNITS-48](BUILD-POOL-TINY-UNITS-48.md): Stages hand their pools units too small to keep the cores busy (CHIM slices, the town stages)
- [BUILD-POST-COUNTS-SERIAL-77](BUILD-POST-COUNTS-SERIAL-77.md): The counts after a passed image build ran one after another on one or two cores: about eight minutes of a full build
- [BUILD-POSTIMAGE-CHECKS-ONE-CORE-78](BUILD-POSTIMAGE-CHECKS-ONE-CORE-78.md): The builder's checks after the image step run one after another on about one core
- [BUILD-PREFLIGHT-EARLIER-CHECKOUTS-SERIAL-77](BUILD-PREFLIGHT-EARLIER-CHECKOUTS-SERIAL-77.md): The check before a build works out earlier runs' source analyses one after another on one core
- [BUILD-PREFLIGHT-SERIAL-REPEATED-66](BUILD-PREFLIGHT-SERIAL-REPEATED-66.md): The build's unit reuse preflight runs on one core for about ten minutes, and the build runs it again in full right after its own check did
- [BUILD-PREFLIGHT-SETTING-VALUES-64](BUILD-PREFLIGHT-SETTING-VALUES-64.md): The reuse check counted unit caches by their code digest only: a changed setting value could still bake every unit again after a clean check
- [BUILD-PRERENDERED-PRUNE-ORDER-33](BUILD-PRERENDERED-PRUNE-ORDER-33.md): Prerendered store prune picks the superseded entry by folder name when two entries share a timestamp
- [BUILD-PROFILE-JOBS-START-ONLY-33](BUILD-PROFILE-JOBS-START-ONLY-33.md): The build profile compares a stage's cores with the workers it started with, not the ones it held
- [BUILD-PROFILE-REAPED-CHILD-DOUBLE-COUNT-42](BUILD-PROFILE-REAPED-CHILD-DOUBLE-COUNT-42.md): The build profiler's sampled timeline counts a finished child process twice
- [BUILD-PROFILE-SECTIONS-MISSING-36](BUILD-PROFILE-SECTIONS-MISSING-36.md): Long builder phases printed no elapsed time and recorded no sections: the chim stage's 44-minute stair gate was visible only from cache file times
- [BUILD-PROFILER-NO-WASTE-ALARM-36](BUILD-PROFILER-NO-WASTE-ALARM-36.md): No profiler, perf ledger or gate flagged idle cores, work done for maps that are removed, or growth of the image
- [BUILD-PROGRESS-ETA-BASIS-36](BUILD-PROGRESS-ETA-BASIS-36.md): The live build progress took a stage's expected time from earlier runs of any size: dev3's chim stage was expected at 154 s and ran 1 h 48 min
- [BUILD-PROGRESS-FALLS-BACK-ON-COUNTED-STAGE-73](BUILD-PROGRESS-FALLS-BACK-ON-COUNTED-STAGE-73.md): On a from-scratch build the progress percent falls back by about a quarter and the time left grows by hours when long counted stages start, because they had no expected time before
- [BUILD-PROGRESS-TMP-REFUSES-STAGE-RECORD-70](BUILD-PROGRESS-TMP-REFUSES-STAGE-RECORD-70.md): A stage's results can be refused for reuse when the build's own progress file is being rewritten at the moment the stage finishes
- [BUILD-PVS-RECOMPUTE-UNANNOUNCED-64](BUILD-PVS-RECOMPUTE-UNANNOUNCED-64.md): The visibility step of the CHIM world ran almost from scratch after a world-wide hull change, unannounced
- [BUILD-PY-TEXT-LIMIT-52](BUILD-PY-TEXT-LIMIT-52.md): tools/build.py is a few bytes under the release text size limit: the next change to it fails the gate unless it is split
- [BUILD-REGION-KEY-NO-LEGACY-64](BUILD-REGION-KEY-NO-LEGACY-64.md): The world flora and scenery region caches lost every stored region when their key changed form
- [BUILD-RESIDENT-BAKE-CPU-18X-67](BUILD-RESIDENT-BAKE-CPU-18X-67.md): The town stages' resident bake costs about 18 to 20 times the CPU per resident of its earlier builds (Vivec: 39 residents at about 140 s each, was 7 s), on the v0.0.67-dev3 line
- [BUILD-RESIDENT-BAKE-SLOWER-52](BUILD-RESIDENT-BAKE-SLOWER-52.md): The skeletal resident bake of the town stages is 74 to 149 % slower than its baseline with the same residents
- [BUILD-RESIDENT-HAIR-SLOWER-54](BUILD-RESIDENT-HAIR-SLOWER-54.md): build_resident ran 87 to 159 percent slower with the same units in the v0.0.54-dev2 town stages
- [BUILD-RESIDENT-KEY-TOOLKIT-PAGE-64](BUILD-RESIDENT-KEY-TOOLKIT-PAGE-64.md): An edit to a Toolkit page changed the key of every baked resident
- [BUILD-RESIDENT-MAP-SLOWER-46](BUILD-RESIDENT-MAP-SLOWER-46.md): The resident-map step of the area and balmora-interiors stages ran 55 to 60 percent slower than its baseline with the same units
- [BUILD-RESOURCE-PLAN-CHIM-ESTIMATE-44](BUILD-RESOURCE-PLAN-CHIM-ESTIMATE-44.md): The resource plan estimated the CHIM stage at 2 workers and 6 h 13 min; it ran on 24 workers in about 75 min
- [BUILD-RESOURCE-PLAN-MINIWIND-FULL-PARENT-52](BUILD-RESOURCE-PLAN-MINIWIND-FULL-PARENT-52.md): A MiniWind build is refused by the resource plan: its one-area CHIM stage is estimated from the full build's island-wide chim parent (19,868 MiB) and labelled a stair walk although the walk is off
- [BUILD-RESOURCE-PLAN-UNIT-REUSE-66](BUILD-RESOURCE-PLAN-UNIT-REUSE-66.md): The build's resource plan estimates the wall time as if every unit cache held, while the reuse guard finds them all stale
- [BUILD-REUSE-APPLY-SERIAL-41](BUILD-REUSE-APPLY-SERIAL-41.md): A reused stage staged its files one at a time: world terrain, scenery and flora took 8 to 12 seconds each, one after another, at the start of every reuse build
- [BUILD-REUSE-CHECK-ONE-CORE-59](BUILD-REUSE-CHECK-ONE-CORE-59.md): The reuse check phase runs on one core for several minutes on every full build
- [BUILD-REUSE-KEYS-TOO-BROAD-35](BUILD-REUSE-KEYS-TOO-BROAD-35.md): A whole build reused no stage, and the cost was not visible before the build started
- [BUILD-REUSE-STOP-WHOLE-STAGE-64](BUILD-REUSE-STOP-WHOLE-STAGE-64.md): The reuse preflight lets a long stage run again in full without a stop when its key changed
- [BUILD-REUSE-TMP-UNDECLARED-33](BUILD-REUSE-TMP-UNDECLARED-33.md): A stage that runs while a reused stage is copied becomes non-reusable
- [BUILD-REUSE-VERIFY-DISK-48](BUILD-REUSE-VERIFY-DISK-48.md): Reusing the chim stage reads and hashes all 9.35 GB of its outputs again: 78 s at 1.7 of 11 cores, counted as an underused stage
- [BUILD-REUSE-VERIFY-UNDER-CORES-72](BUILD-REUSE-VERIFY-UNDER-CORES-72.md): Taking over a large reused stage checks its 12.7 GB of stored files on 8 threads and about 1.5 cores, holding the build for about 5 minutes
- [BUILD-ROOM-ACTOR-KEY-SWITCH-64](BUILD-ROOM-ACTOR-KEY-SWITCH-64.md): The image step fitted all 2,342 room residents again: the room-actor cache key moved and the reuse preflight did not see that cache
- [BUILD-ROOM-BATCHES-UNDERUSED-54](BUILD-ROOM-BATCHES-UNDERUSED-54.md): The chim-room-batches stage ran 43.5 minutes at 9 of 24 cores in the v0.0.54-dev2 full build
- [BUILD-ROOM-MODELS-WHOLE-PACKS-70](BUILD-ROOM-MODELS-WHOLE-PACKS-70.md): The builder takes a CHIM room's models out of whole packs: one pass over a full image's rooms reads about 300 GB for a few megabytes
- [BUILD-SCHEDULER-EVEN-SHARE-33](BUILD-SCHEDULER-EVEN-SHARE-33.md): The stage scheduler splits the workers evenly between running stages, so the longest stage gets no more than the shortest (MiniWind media on 1 of 4 workers for 1,195 s)
- [BUILD-SCHEDULER-JOBSHARE-32](BUILD-SCHEDULER-JOBSHARE-32.md): The stage scheduler fixes a stage's worker share when it starts
- [BUILD-SCHEDULER-LOWBUDGET-33](BUILD-SCHEDULER-LOWBUDGET-33.md): With a small --jobs budget the stage scheduler starts nothing when more branches are ready than the budget (busy loop)
- [BUILD-SCHEDULER-MEMORY-STARVED-42](BUILD-SCHEDULER-MEMORY-STARVED-42.md): The scheduler's memory guard held the v0.0.42 final's chim stage on 1 of its 6 workers for over an hour, and nothing said so before or while it happened
- [BUILD-SETUP-ONE-CORE-66](BUILD-SETUP-ONE-CORE-66.md): A full build spends about five minutes on one core before its first stage starts
- [BUILD-SEYDA-BSP-CARRIER-48](BUILD-SEYDA-BSP-CARRIER-48.md): Stages pass data through a legacy map file: seyda.bsp's entities and compiled room.bsp files carry what JSON could
- [BUILD-SEYDA-ENTITY-BUS-48](BUILD-SEYDA-ENTITY-BUS-48.md): Four scene stages still pass Seyda Neen's entities through the seyda.bsp carrier's entity lump
- [BUILD-SILENT-PHASES-36](BUILD-SILENT-PHASES-36.md): Builder phases run silent: no start/end timing, no progress, no heartbeat; the CHIM stats step is a single-core tail
- [BUILD-SIZE-GUARD-LATE-48](BUILD-SIZE-GUARD-LATE-48.md): The size guard judges only after the image is built: an rc that grew for a known reason stops after 32 minutes of image work, and the rerun assembles the whole image again
- [BUILD-SIZE-GUARD-OLD-BASELINE-45](BUILD-SIZE-GUARD-OLD-BASELINE-45.md): The size guard compared a release build with an older release's record: v0.0.45, every folder the size of v0.0.44's, failed on 0.44 GiB of CHIM world growth against v0.0.41
- [BUILD-SOLSTHEIM-STAGE-TAIL-UNDERUSED-73](BUILD-SOLSTHEIM-STAGE-TAIL-UNDERUSED-73.md): The builder's Solstheim stage uses well under half of the cores it is given: its running units wait, and it ends on one long unit
- [BUILD-STAGE-ALLOWANCE-STUCK-43](BUILD-STAGE-ALLOWANCE-STUCK-43.md): A build stage's worker allowance stays at 1 after the other stages finish, so the CHIM stage runs on one core
- [BUILD-STAGE-INTERRUPT-ABSORBED-36](BUILD-STAGE-INTERRUPT-ABSORBED-36.md): The stage wrapper absorbed Ctrl-C: a stage that handled the interrupt and returned 0 counted as passed, and the build went on
- [BUILD-STAGE-SHARE-NOT-RETURNED-73](BUILD-STAGE-SHARE-NOT-RETURNED-73.md): While one build stage tails off, the stage beside it keeps its starting share of workers, so the build runs on about half its cores although work is left
- [BUILD-STAGE-START-SHARE-33](BUILD-STAGE-START-SHARE-33.md): A pooled stage that starts while others run gets one worker as its start value
- [BUILD-STAIR-GATE-OOM-42](BUILD-STAIR-GATE-OOM-42.md): The CHIM stair gate runs a whole-Vivec MiniWind out of memory: its worker pool breaks
- [BUILD-STAIR-MESH-UNIT-SLOW-67](BUILD-STAIR-MESH-UNIT-SLOW-67.md): One stair collision unit of a Mournhold district model takes 8 to 12 minutes on one core
- [BUILD-STAIR-WALK-BORDER-COPIES-41](BUILD-STAIR-WALK-BORDER-COPIES-41.md): The CHIM stair gate walks every frame's whole border, so each cell's flights are walked many times and unreachable copies can fail a build
- [BUILD-STAIR-WALK-OFF-46](BUILD-STAIR-WALK-OFF-46.md): Every build walked the island stairs (about 1.5 million steps per release cycle); the stair walk is now off by default
- [BUILD-STAIR-WALK-SCOPE-KEY-46](BUILD-STAIR-WALK-SCOPE-KEY-46.md): Development builds walk every step of the island again after any collision change: the CHIM gate ignored the walk scope and keyed each frame by all of its collision
- [BUILD-STAIR-WALK-SLOW-33](BUILD-STAIR-WALK-SLOW-33.md): The image step's stair walk spent most of its time in interpreted collision traces and brute-force headroom tests (1,751 s of the rc1c image step)
- [BUILD-START-LOW-CORES-75](BUILD-START-LOW-CORES-75.md): A build that reuses almost every stage spends about fourteen minutes before its first stage, on about a quarter of its cores
- [BUILD-STARVED-BY-WORKER-SANDBOXES-76](BUILD-STARVED-BY-WORKER-SANDBOXES-76.md): A running build gets about half its cores while development sandboxes run their tests at the same priority
- [BUILD-STATS-SERIAL-36](BUILD-STATS-SERIAL-36.md): The CHIM stats step runs serially and silently on one core
- [BUILD-STORAGE-DUPLICATES-33](BUILD-STORAGE-DUPLICATES-33.md): Build storage keeps full duplicate copies of images, stage outputs and packages, and nothing removes them
- [BUILD-TESTER-32GB-OOM-67](BUILD-TESTER-32GB-OOM-67.md): A tester's build on a machine with 32 GB of memory ran out of memory after about 32 hours
- [BUILD-TOWN-ACTOR-FIT-SERIAL-64](BUILD-TOWN-ACTOR-FIT-SERIAL-64.md): The Vivec town stage fits its residents onto the frame collision on one core after the resident bake
- [BUILD-TOWN-RESIDENTS-REBAKED-73](BUILD-TOWN-RESIDENTS-REBAKED-73.md): When a town stage runs again because an earlier stage changed, it bakes every resident's model again instead of taking the unchanged ones from a cache, so its resident step costs many times its usual CPU
- [BUILD-UNDERUSE-GATE-36](BUILD-UNDERUSE-GATE-36.md): The profiler did not flag long underused phases: 7 min 44 s of CHIM statistics on 1 of 24 cores and 77 s of zone walk on 1 core showed nowhere
- [BUILD-UNIT-KEYS-REACH-64](BUILD-UNIT-KEYS-REACH-64.md): New collision settings re-keyed the NPC, creature, player-body and resident unit caches, which never read them
- [BUILD-WINDOWS-DOCKER-SLOW-31](BUILD-WINDOWS-DOCKER-SLOW-31.md): Docker builds and disk-image steps on Windows folders are slow
- [CHIM-BUDGET-RERUN-SERIAL-48](CHIM-BUDGET-RERUN-SERIAL-48.md): When one CHIM unit is over the brush image budget, every unit of its kind runs again one by one on one core to name it
- [CHIM-EMPTY-MODEL-REPORT-40](CHIM-EMPTY-MODEL-REPORT-40.md): Terrain-only CHIM validation crashes while reporting the largest scenery model
- [CHIM-INTERIORS-UNDERUSED-48](CHIM-INTERIORS-UNDERUSED-48.md): The CHIM interiors stage ran at 8.6 of 24 cores for 1 min 11 s
- [CHIM-LEGACY-CHAIN-33](CHIM-LEGACY-CHAIN-33.md): CHIM builds still run the legacy exterior chain: frame maps read the legacy region maps, and the open world is built
- [CHIM-MESH-STAIR-UNIT-SLOW-67](CHIM-MESH-STAIR-UNIT-SLOW-67.md): One stair collision unit of a Solstheim glacier cell takes 19.5 minutes on one core, and its second over 25
- [CHIM-PVS-SLOW-33](CHIM-PVS-SLOW-33.md): Seyda Neen's CHIM visibility rows take 5.5 minutes and are rebuilt whenever the worker count changes
- [CHIM-REBUILD-NOT-IDENTICAL-68](CHIM-REBUILD-NOT-IDENTICAL-68.md): The CHIM world rebuilt from unchanged inputs wrote files that differ from the cached build, so the stages after it ran again
- [CHIM-ROOM-FAIL-STAGE-48](CHIM-ROOM-FAIL-STAGE-48.md): One CHIM room that cannot be made failed the whole CHIM interiors stage (HOLD-LEVEL with every room batch by default)
- [CHIM-ROOM-OVER-BUDGET-RETRY-48](CHIM-ROOM-OVER-BUDGET-RETRY-48.md): A model over the image budget is tried whole again on every run before its cached tiles are used: its room runs on one core
- [CHIM-SOL-FLORA-PATH-64](CHIM-SOL-FLORA-PATH-64.md): The Solstheim test frame converts its trees as full models, not through the world flora cards Vvardenfell uses
- [CHIM-STAGE-QUEUED-IDLE-68](CHIM-STAGE-QUEUED-IDLE-68.md): The world stage runs on about 2 of 24 cores for over 5 minutes while many units wait in its queue
- [CHIM-STAIR-GATE-WORLD-RELOAD-36](CHIM-STAIR-GATE-WORLD-RELOAD-36.md): The CHIM stair gate's workers read the whole CHIM world again every time they switch frames (about 14.5 s per read on the 273-frame world)
- [CHIM-STAIR-UNIT-MADE-PER-FRAME-72](CHIM-STAIR-UNIT-MADE-PER-FRAME-72.md): The outdoor converter makes a shared stair collision unit again in every frame that uses its model, side by side, whenever no cached copy exists yet
- [CHIM-STAIRGATE-SLOW-33](CHIM-STAIRGATE-SLOW-33.md): The CHIM stair gate takes over 10 minutes on the Balmora and Vivec Arena world
- [CHIM-TOWN-VIVEC-STAGE-SLOWER-72](CHIM-TOWN-VIVEC-STAGE-SLOWER-72.md): The Vivec town stage of a full build is slower than every earlier build and ends on one core
- [CHIM-TOWNS-TAIL-UNDER-CORES-72](CHIM-TOWNS-TAIL-UNDER-CORES-72.md): The town CHIM stage runs a long tail on about one core
- [DELIVER-TOOLKIT-COPY-38MIN-74](DELIVER-TOOLKIT-COPY-38MIN-74.md): The delivery step that copies a build's maps and world stores for the Toolkit takes about 38 minutes on one core and holds the release route behind it
- [DEV-CHAIN-BUILD-CHECK-AFTER-GATE-69](DEV-CHAIN-BUILD-CHECK-AFTER-GATE-69.md): The snapshot route learns that the build needs expected rebuilds named only after the gate and publish have run
- [EMU-SLOT-HELD-DURING-LEASE-WAIT-77](EMU-SLOT-HELD-DURING-LEASE-WAIT-77.md): An emulator test session keeps its emulator slot while it waits for a processor lease, so higher-priority checks wait behind a session that is not running
- [EXPANSION-READER-ONE-MASTER-64](EXPANSION-READER-ONE-MASTER-64.md): Most builder readers load only the base game file; the roadmap calls the readers master-list readers
- [GATE-IMAGE-REMOVED-52](GATE-IMAGE-REMOVED-52.md): A cleanup removed the image the gate s Linux host-parity step runs: the in-use check looked at containers only
- [GATE-PRIVACY-NOT-IN-PREGATE-52](GATE-PRIVACY-NOT-IN-PREGATE-52.md): The privacy word check runs only in the full gate: the quick pre-gate checks passed text the gate then refused
- [GATES-BESIDE-FULL-BUILD-OVERSUBSCRIBED-69](GATES-BESIDE-FULL-BUILD-OVERSUBSCRIBED-69.md): Test runs started beside a full build share its cores, so the build runs on a third of its planned cores
- [GC-RUN-WALK-ONE-CORE-68](GC-RUN-WALK-ONE-CORE-68.md): The garbage collector walks the run folders one after another on one core (about six minutes on a large build volume)
- [GUARD-TORCH-SCRATCH-SERIAL-67](GUARD-TORCH-SCRATCH-SERIAL-67.md): From scratch, the guard torch step bakes the six boat guard models one after another only to skip every one of them
- [HARVEST-CHIM-COVERAGE-ONE-AREA-48](HARVEST-CHIM-COVERAGE-ONE-AREA-48.md): The image step harvest coverage check failed on every CHIM world of one area (every MiniWind sandbox of one town)
- [HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72](HEART-TABLE-RATE-IDLE-OVER-LAYOUT-72.md): The build cannot bake the Heart of Lorkhan when its table runs at 24 frames a second: its idle is longer than a group can take
- [IMAGE-BIGGER-THAN-ORIGINAL-62](IMAGE-BIGGER-THAN-ORIGINAL-62.md): The game image (3,022 MB in v0.0.62) is bigger than the original game data it is made from (1.93 GB)
- [IMAGE-FORMAT-EFFECTS-AWE-66](IMAGE-FORMAT-EFFECTS-AWE-66.md): The image step's format check did not know the active-effect icon file, and stopped the build at its end
- [IMAGE-GUARD-TORCHES-SLOW-66](IMAGE-GUARD-TORCHES-SLOW-66.md): The image step's torch guards bake took 3.4 times as long, and the step ran on under half its cores
- [IMAGE-PLAYER-PARTS-ONE-CORE-SLOWER-72](IMAGE-PLAYER-PARTS-ONE-CORE-SLOWER-72.md): The image step's player parts install took 3 min 45 s on one core in the v0.0.72-dev8 build, against 28 s in v0.0.72-dev7, with every body part already cached
- [IMAGE-ROOM-ACTOR-BAKE-REFIT-66](IMAGE-ROOM-ACTOR-BAKE-REFIT-66.md): The image step's CHIM room actor bake fitted all 2,594 room residents again in the v0.0.66-dev3 build, where the v0.0.66-dev2 run had every one of them cached
- [IMAGE-ROOM-HEAP-ONE-CORE-66](IMAGE-ROOM-HEAP-ONE-CORE-66.md): The image step's room heap check measures every room on one core
- [IMAGE-ROOM-RESIDENTS-CACHED-ONE-CORE-66](IMAGE-ROOM-RESIDENTS-CACHED-ONE-CORE-66.md): The image step's CHIM room actor bake takes about two minutes on one core when every room resident is already cached
- [IMAGE-SPLIT-AT-LAUNCH-SHARE-77](IMAGE-SPLIT-AT-LAUNCH-SHARE-77.md): The image step's door check cut the source manifest and the masters for the workers the stage had at its start: half the ranges, about twice the time
- [IMAGE-TORCHES-GUARD-3X-BASELINE-68](IMAGE-TORCHES-GUARD-3X-BASELINE-68.md): The image step's torch check takes about three times its recorded time with the same six units
- [IMAGE-WRITE-LAYOUT-CPU-DOUBLED-77](IMAGE-WRITE-LAYOUT-CPU-DOUBLED-77.md): The image step's layout write took twice the processor time per unit of the previous release
- [INTRO-STAGE-SERIAL-NPC-BAKE-69](INTRO-STAGE-SERIAL-NPC-BAKE-69.md): The opening-scene stage bakes its eight people one after another on a few cores
- [KIT-ROUTE-CLONES-SLOW-75](KIT-ROUTE-CLONES-SLOW-75.md): The release kit's source archive and kit validation each clone the whole repository over a shared folder, taking about 50 and 30 minutes
- [MINIWIND-NO-INTERIOR-SCOPE-42](MINIWIND-NO-INTERIOR-SCOPE-42.md): A MiniWind of one room built the whole town: no scope converted only the start room
- [MINIWIND-NOT-MINUTES-33](MINIWIND-NOT-MINUTES-33.md): A reused MiniWind build took about two hours instead of minutes
- [MINIWIND-NPCS-ONE-WORKER-64](MINIWIND-NPCS-ONE-WORKER-64.md): The npcs stage of a MiniWind sandbox build runs alone on 1 of its 8 workers
- [MINIWIND-SCENE-CHAIN-WEIGHT-42](MINIWIND-SCENE-CHAIN-WEIGHT-42.md): Every MiniWind bakes all playable races and the opening rooms, and walks its whole frame stairs
- [MODEL-CENSUS-RANKS-SOURCE-FACES-NOT-INSTALLED-77](MODEL-CENSUS-RANKS-SOURCE-FACES-NOT-INSTALLED-77.md): The model census ranks Mournhold's street lamps by an estimate from the source cell (457 faces each) instead of the faces the game stores for them (448, cut into frames), so the ranking order is wrong
- [NPC-BAKE-ROUNDS-REDO-WHOLE-BAKE-76](NPC-BAKE-ROUNDS-REDO-WHOLE-BAKE-76.md): An NPC bake that needs several rounds of trims, regrowth or seam fallbacks rebuilds every part of the model again in every round, so an armoured resident costs several times the CPU of a plain one
- [NPC-BAKE-STAGES-OVERRUN-62](NPC-BAKE-STAGES-OVERRUN-62.md): The new seam and floor character bake made every stage that bakes characters run far past its history: room batches about 2 h 40 min, actor library about 40 min, player bodies 35+ min
- [NPC-BAKED-WHOLE-DUPLICATION-33](NPC-BAKED-WHOLE-DUPLICATION-33.md): Every NPC appearance is baked whole: shared body parts are converted again for each actor, and equipment cannot change
- [NPC-LIBRARY-NO-UNIT-CACHE-63](NPC-LIBRARY-NO-UNIT-CACHE-63.md): The NPC appearance bakes of the actor library stage had no unit cache, so every rebuild of the stage baked all 418 appearances again (about 45 minutes)
- [PARTITION-CACHE-FIXED-WORKERS-66](PARTITION-CACHE-FIXED-WORKERS-66.md): The new partition cache hashed its files on a fixed eight threads instead of the stage's own allowance
- [PERF-DB-FOLDER-CONFLICT-67](PERF-DB-FOLDER-CONFLICT-67.md): A folder ingest of the performance database stops at the first changed file
- [PERF-GUARD-BASIS-BY-COUNT-66](PERF-GUARD-BASIS-BY-COUNT-66.md): The performance guard judges the image step's partition write by the number of partitions and not by their size, so a slowdown back to the old time would pass
- [PERF-GUARD-RESIDENT-BASELINE-STALE-72](PERF-GUARD-RESIDENT-BASELINE-STALE-72.md): The performance guard judged the towns' resident bake against seven-week-old measurements and failed a build that was faster than the recent ones
- [PERF-GUARD-RESIDENT-BUSY-HOST-57](PERF-GUARD-RESIDENT-BUSY-HOST-57.md): The dev5 full build's perf guard failed chim-town-balmora and chim-town-vivec_city build_resident as slower (129 s, was 52 s; 147 s, was 62 s) while two other builds ran beside it: contention, not code
- [PERF-GUARD-TORCH-BASIS-SERIAL-73](PERF-GUARD-TORCH-BASIS-SERIAL-73.md): The performance guard fails the image step's torch guards on CPU per model against a baseline from before their candidate bakes ran in parallel, though the step now finishes faster
- [PLAYER-PARTS-KNOWN-FAILURES-REBAKED-76](PLAYER-PARTS-KNOWN-FAILURES-REBAKED-76.md): The image step bakes the Ten Pace Boots' two player body parts again in every build, though they always fail the same way and are listed as known missing
- [PLAYER-VIEW-SKIN-ROWS-STOP-62](PLAYER-VIEW-SKIN-ROWS-STOP-62.md): The image step's player view stopped the v0.0.62 final build after 1 h 13 min: an Alias skin rows overflow ended it instead of trying the next smaller body
- [PLAYER-VIEW-STAGE-ONE-CORE-74](PLAYER-VIEW-STAGE-ONE-CORE-74.md): The first-person parts stage runs for about a minute and a half on one core when one of its models changes
- [RELEASE-GUARD-SLOW-CLONE-51](RELEASE-GUARD-SLOW-CLONE-51.md): The release guard, the fail-fast first step of a release, took 6 minutes on about 0.14 of a core: its release check clones the whole repository through the Windows-mounted drive
- [RELEASE-SUITE-RECORD-SERIAL-51](RELEASE-SUITE-RECORD-SERIAL-51.md): The release's suite record runs the whole test suite again on one core for about 22 minutes, right after the gate ran the same tests in about 2 minutes
- [REUSE-POOL-LINK-LIMIT-68](REUSE-POOL-LINK-LIMIT-68.md): A stage's reuse was refused because one shared file had reached the file system's hard link limit, so the whole CHIM world stage was rebuilt
- [REUSE-VERIFY-SLOW-BESIDE-MODULE-STAGES-68](REUSE-VERIFY-SLOW-BESIDE-MODULE-STAGES-68.md): Reusing the room batches of an earlier build took about 37 seconds where earlier reuses took 5
- [ROOM-BAKE-FOOTPRINT-SLOW-48](ROOM-BAKE-FOOTPRINT-SLOW-48.md): The room actor bake's footprint rule with the collision-box test is more than 100 times slower
- [ROOM-BATCH-CORES-49](ROOM-BATCH-CORES-49.md): The room batches stage ran on about two of its eight cores for minutes before its first room, and kept few of its finished rooms when stopped
- [ROOM-BATCH-VIVEC-ONE-CORE-72](ROOM-BATCH-VIVEC-ONE-CORE-72.md): The Vivec room batch runs on one core for about five minutes before its rooms run side by side
- [ROOM-RESIDENTS-KEY-SERIAL-49](ROOM-RESIDENTS-KEY-SERIAL-49.md): The room residents step opens its unit cache once per resident: 233 s on one core before any cached resident is restored
- [SHELL-ORPHAN-STARVES-GATE-66](SHELL-ORPHAN-STARVES-GATE-66.md): A leftover process in the shell container starved a gate; nothing in the master builder noticed the stall
- [SLOW-STAGE-ALERT-BASELINE-BELOW-RUNS-70](SLOW-STAGE-ALERT-BASELINE-BELOW-RUNS-70.md): The slow-stage alert reports a normal reuse of a stage as a stall: it compares it with a recorded time lower than any recent reuse of that stage
- [SOL-MODULE-CONVERSION-HALF-CORES-68](SOL-MODULE-CONVERSION-HALF-CORES-68.md): Solstheim's world stage converted on about half of its cores
- [SOL-STAGE-ASSEMBLY-SERIAL-68](SOL-STAGE-ASSEMBLY-SERIAL-68.md): The Solstheim stage, rebuilt with every CHIM unit taken from the cache, spends about six minutes of its world assembly on one core
- [STALL-SLOW-STAGE-VS-REUSE-TIME-68](STALL-SLOW-STAGE-VS-REUSE-TIME-68.md): The builder's slow-stage warning compared a stage that had to run with the few seconds an earlier build took to reuse it, and so called a normal run eight times too slow
- [STALL-ZERO-CORES-WHILE-POOLS-BUSY-68](STALL-ZERO-CORES-WHILE-POOLS-BUSY-68.md): The build's stall check reported no cores in use while a stage's worker pools were running
- [TOWN-STAGE-SERIAL-RESIDENT-BAKE-69](TOWN-STAGE-SERIAL-RESIDENT-BAKE-69.md): The town stages bake their residents one after another on a single core
- [TRIBUNAL-STAGE-UNDERUSED-68](TRIBUNAL-STAGE-UNDERUSED-68.md): The builder's Tribunal stage uses fewer than half of the cores it is given
- [UNDERUSED-ALARM-SHORT-REUSED-STEP-71](UNDERUSED-ALARM-SHORT-REUSED-STEP-71.md): The idle-cores warning fires for a step that was reused and finished in under two seconds on its one worker
- [UNIT-CACHE-STORE-ERRORS-SILENT-63](UNIT-CACHE-STORE-ERRORS-SILENT-63.md): A unit that the unit cache failed to store was reported as stored: a cache folder the build user could not write lost every unit without a word
- [UNIT-KEY-WHOLE-FILE-63](UNIT-KEY-WHOLE-FILE-63.md): The resident and room unit caches keyed every unit on the whole of their tool files, so an unrelated edit to tools/prepare_area.py re-keyed all 1,769 residents and every room, and the v0.0.63-dev1 build baked them all again
- [UNIT-STORED-AT-MAP-END-62](UNIT-STORED-AT-MAP-END-62.md): The image step's player view stored its finished bodies only when its whole pool map ended: a step stopped midway kept none of them, so every resume baked every player body again

<!-- END GENERATED CATEGORY -->
