# BUILD-IMAGE-UNDERUSED-32: Parts of the image step still run serially or leave most CPUs idle

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 45 times; something has to be done

- Reported with v0.0.32-dev at 2026-10-08 (time not recorded): BUILD-IMAGE-UNDERUSED-32: parts of the image step still serial
- Reported with v0.0.36-dev3 at 2026-10-11 00:43 +0300: audio payload and CHIM maps serial, stats on one core
- Reported with v0.0.45 at 2026-10-20 02:30 +0300: v0.0.45 perf guard FAILED: image bake_body 14.17/24 cores +50 percent, four image sections at about one core
- Reported with v0.0.46-dev1 at 2026-10-20 14:48 +0300: dev1 try 2: image 15m38s at 8.9 of 24; finalize 10m at 7.1; boot partition 50 s and CHIM volume 45 s at 1 core (xdftool one by one); a 281 s stall, 62 queued, 0 running
- Reported with v0.0.46 at 2026-10-20 20:02 +0300: v0.0.46 release image: CHIM world volume 43.4 s then boot partition 42.0 s, each on 1 core, one after the other; written at once on branch v0.0.46-span-what-we-need
- Reported with v0.0.47-dev1 at 2026-10-21 14:44 +0300: dev1 try 2: image 8m00s at 8.4 of 24, 4 windows (3m16s); finalize 3m19s at 2.95; preflight 16.0 s and 18.5 s at 1.1; partitions 36.9 s at 1.67 of 2
- Reported with v0.0.47-dev2 at 2026-10-21 17:30 +0300: dev2 try 3, FIX-NOW: frame-read pool 102 s on 2.96 of 24 cores, 91 units; see BUILD-IMAGE-WORLD-READ-FRAMES-47
- Reported with v0.0.48-dev2 at 2026-10-23 (time not recorded): dev2 try8 payload preflight 47 s on 1.6 of 24 cores; try5 bake_unit map 66 s on 0.0 of 24 (waits); image failed both runs
- Reported with v0.0.62-dev1 at 2026-11-07 (time not recorded): Seen again in the v0.0.62-dev1 build: the image stage ran on 6.3 of 24 cores for 81 s with 4 units queued and none running, so the scheduler left work waiting (tracker BUILD-IMAGE-QUEUE-STALL-62).
- Reported with v0.0.63-dev2 at 2026-11-09 13:44 +0200: v0.0.63-dev2 full build: image step 1,638 s. CHIM room actor bake 2,342 placements on 24 workers in 9 min 36 s (20.7 of 24 cores; the last 40 placements took the final 4 minutes). Guard torches: 6 models on 6 workers for 5 min 36 s (4.7 cores), all 6 ended as skips. CHIM frame maps 31 s on 2.9 cores (town frame maps one worker per map). Partitions 1 min 13 s on 1.5 cores. Underused lines: 4 queued / 0 running for 60 s; 2 queued / 0 running in the partitions. Fix on v0.0.63-imagequeue: the shared pools (completed_map, spread_map) start queued units between two results handed back (BUILD-IMAGE-QUEUE-STALL-62).
- Reported with v0.0.63-dev3 at 2026-11-09 15:10 +0200: Seen in the v0.0.63-dev3 build (run 2026_11_09_v0.0.63-dev3_full-v0.0.63-dev3-try2_6e68096): the CHIM room actor bake took all 2,342 placements from its unit cache room-actor (0 fitted), yet the step took 1m22s on 1.3 of 24 cores: the cached units are read one after another. The image stage itself went from 1,638 s (dev2, which filled the cache) to 544 s.
- Reported with v0.0.63 at 2026-11-10 02:34 +0200: Seen again in the v0.0.63 release build: the image step links its 7,181 media files one by one at about 2 of 24 cores.
- Reported with v0.0.64-dev4 at 2026-11-11 01:51 +0200: v0.0.64-dev4 full build: the image step wrote its disk layout in 122 s against 66 s before, two units on about 1.3 cores.
- Reported with v0.0.66 at 2026-11-17 (time not recorded): Seen again in the v0.0.66 from-scratch check (commit ac37e80b, 20 cores): the image step 50 min 17 s at 9.76 of 20 cores; its finalize 42 min 12 s at 8.98; the guard torches 17 min 16 s at 4.36, six models one after another, all skipped (GUARD-TORCH-SCRATCH-SERIAL-67); an underuse warning at 1.9 of 20 cores for 1,177 s with 7,181 units queued and none running (the media payload); the partitions step at 2.0 cores. The performance guard failed the run on one image section.
- Reported with v0.0.67-dev1 at 2026-11-17 13:59 +0200: Seen again in the v0.0.67-dev1 build (run 2026_11_17_v0.0.67-dev1_full-v0.0.67-dev1_6458e88, commit 6458e88): the image step's finalize took 10 min 36 s at 3.9 of 24 cores; the whole build took 15 min 44 s with 4.2 of 24 cores busy on average.
- Reported with v0.0.67-dev2 at 2026-11-18 (time not recorded): Seen again in the Mournhold test build of 58d58089 (2026-11-18): the image step's early phases ran one after another on 1 to 3 cores for about 4 minutes (the stall watcher: 1.0 of 24 cores for 5 min): torch 6.6 s, player view 15.0 s, world UI 28.3 s and first-person parts 9.6 s at 1.0 core, player parts 34.8 s at 2.3, two payload preflights of 17.7 s and 15.0 s at 3 cores.
- Reported with v0.0.67-dev2 at 2026-11-18 (time not recorded): Seen again in the Mournhold module test build of 104174ce (2026-11-18, resumed from the run before): the image step went through its 1348 CHIM region frame maps one after another on 1 of 24 planned cores for over 5 minutes. Every map was reused from the cache, so the time is a per-map copy or check that could run in parallel or as one batch.
- Reported with v0.0.67-dev3 at 2026-11-18 22:06 +0200: Seen again on the v0.0.67-dev3 line test build: the image step ran on 9.1 of 24 planned cores for 5 min; the builder's own underuse warning gave 4.3 of 24 cores for 176 s with 1291 units queued and 23 running in the finalize phase (held by the stage: its pools run fewer units than allowed), then the CHIM room actor bake (1317 rooms, 2612 NPC residents) on about one core.
- Reported with v0.0.67-dev3 at 2026-11-19 03:25 +0200: Seen again on a test build of the v0.0.67-dev3 line: the image step's actor record check ran on one core for about six minutes while the other cores sat idle.
- Reported with v0.0.67-dev3 at 2026-11-19 09:41 +0200: Seen again on the v0.0.67-dev3 build: the image step ran on one core for about six minutes while the other cores sat idle.
- Reported with v0.0.67-dev3 at 2026-11-19 10:07 +0200: The v0.0.67-dev3 image stage ran under half of its cores three times while units were queued (11 minutes 22 seconds at an average of 4.6 of 24 cores).
- Reported with v0.0.67 at 2026-11-19 16:41 +0200: Seen again in the v0.0.67 release build: the image step ran on one core for over six minutes while 23 stayed idle.
- Reported with v0.0.67 at 2026-11-20 13:48 +0200: Seen again in the v0.0.67 respin build: the image step ran its phase after the room batches on one of 24 cores for more than six minutes.
- Reported with v0.0.67 at 2026-11-20 13:50 +0200: Seen again in the v0.0.67 release build: the image step's room actor bake ran on one of 24 cores for more than six minutes.
- Reported with v0.0.68-dev7 at 2026-11-22 12:09 +0200: Seen again on v0.0.68-dev7: the image step's late checks ran one after another on about one of 24 cores for over five minutes.
- Reported with v0.0.68-dev8 at 2026-11-22 20:51 +0200: Seen again in the v0.0.68-dev8 build: the image step ran on one or two of 24 cores for minutes at a time (the actor ground check, the finalize phase, the room heap check measuring every room in turn); over its last six builds it averaged about 4 of 24 cores for 13.5 minutes.
- Reported with v0.0.68 at 2026-11-24 16:24 +0200: The v0.0.68 release build's image step again ran most of its 19 minutes on about 4 of 24 cores, its finishing part over 10 minutes of it.
- Reported with v0.0.69 at 2026-11-28 19:13 +0200: Seen again in the v0.0.69 release build: the image step took 14 min 33 s at 5.8 of 24 cores; its finalize section ran 11 min 5 s at 4.4 cores, the layout plan and the partitions 55 s and 48 s at 1.3 cores, the room actor bake 1 min 50 s at 1.3 cores, and the build flagged the step under half its cores with units queued 5 times; the v0.0.69 snapshot builds before it were the same.
- Reported with v0.0.70-dev1 at 2026-11-28 21:50 +0200: Seen again in the v0.0.70-dev1 build: the image stage ran on one core for about five minutes before its parallel work started.
- Reported with v0.0.70-dev2 at 2026-11-29 02:24 +0200: Seen again in the v0.0.70-dev2 build: the image stage ran on about a third of its cores for six minutes.
- Reported with v0.0.71-dev1 at 2026-11-30 15:51 +0200: Seen again in the v0.0.71-dev1 build: the image step ran on about half its cores for five minutes.
- Reported with v0.0.71-dev3 at 2026-12-01 05:06 +0200: In the v0.0.71-dev3 build the image stage ran on under two of its 24 cores for six minutes.
- Reported with v0.0.71-dev5 at 2026-12-01 18:16 +0200: Seen again in the v0.0.71-dev5 build: the image step ran on about 7 of 24 cores for 6 minutes, its player-parts table on 1.4 cores.
- Reported with v0.0.71-dev6 at 2026-12-02 01:23 +0200: Seen again in the v0.0.71-dev6 build: the image step ran on about 6 of 24 cores for 6 minutes.
- Reported with v0.0.71 at 2026-12-02 23:56 +0200: On the v0.0.71 release build that reuses the seventh snapshot, the image step ran on 5 of its 24 cores for six minutes.
- Reported with v0.0.71 at 2026-12-03 11:47 +0200: On the v0.0.71 release build from scratch, the image step ran on 6 of its 24 cores for six minutes during its per-map memory check.
- Reported with v0.0.72-dev3 at 2026-12-04 19:25 +0200: The early image steps ran one after another again (world UI alone took 22 seconds on one core), keeping the image step on about 7 of 24 cores for six minutes.
- Reported with v0.0.72-dev4 at 2026-12-04 22:36 +0200: The image stage of a development snapshot build that changed only the version ran on about one of its 24 planned cores for six minutes while it reused the first-person parts.
- Reported with v0.0.72-dev4 at 2026-12-05 09:28 +0200: Seen again in the v0.0.72-dev4 build: 746.5 s for the image step at an average of 5.75 cores. Passes below half the cores, longest first: the contact check of placed people (70 s, fixed on a branch since), the CHIM world read (51 s), disk layout and partitions (36 s), player body parts all reused (30 s), the actor record check (28 s), world interface tables (26 s), the partition tool (24 s), room door links and world doors (23 s), two payload preflights (23 s, 30 s), CHIM region frames from cache (19 s). The room heap check now runs on about 19 cores.
- Reported with v0.0.75-dev8 at 2026-12-20 06:47 +0200: Seen again in the v0.0.75-dev8 build: the image step ran on about one core for over five minutes before its worker pool started; over the last five builds it averaged about 5.5 of 24 cores for 10 to 15 minutes.
- Reported with v0.0.75 at 2026-12-22 01:43 +0200: Seen again in the v0.0.75 release build: the image step took 14.5 minutes, a quarter longer than the build before, at an average of 5.5 of 24 cores.
- Reported with v0.0.76-dev3 at 2026-12-24 10:41 +0200: Seen again on v0.0.76-dev3: with every world stage reused, the image step ran on about 4 of its 24 cores for several minutes while its small sub-steps ran one after another.
- Reported with v0.0.76 at 2026-12-25 22:11 +0200: Seen again in the v0.0.76 release build: the image stage averages about 6 of 24 cores over 822 s, with serial stretches in its final steps (expansion stores and effect links, the actor spec check, the CHIM world volume's readback and layout check, the drive assembly).
- Reported with v0.0.77 at 2026-12-29 05:40 +0200: The v0.0.77 release build's image stage again ran under half its cores with units queued (952 s, about 5 of 24 cores on average).
- Reported with v0.0.77 at 2026-12-29 06:25 +0200: Seen again in the v0.0.77 matched build without the serial link: the image stage ran on about one and a half of its cores for about five minutes before its room step.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 7 November 2026, in v0.0.62-dev1 |
| Last checked | 29 December 2026 04:25 UTC, in v0.0.77, a report |
| Status reason | Came back (reopened 1 time; last between v0.0.48 and v0.0.62-dev1). |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Reopened | &bull; 7 November 2026, time not recorded, version v0.0.62-dev1 |
| Where | image step passes (tools/build_aga.py) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.62-dev1, v0.0.67-dev1 (last seen) |
| Severity | high: Regressed in v0.0.62-dev1 (was medium): Several image passes run serially or leave most CPUs idle, slowing builds. |
| Family | Build speed (`build-speed`) |
| Feature | The builder, its caches and the gates (`builder`) |
| Deferred by the maintainer | 2026-12-31: moved to v0.0.80 at the v0.0.78 release, after a review of each entry (the maintainer can change it): the image stage of v0.0.78-dev5 took 849.5 s, most of it the final step; the time spent queued is measured apart from the disk time |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between v0.0.48 (commit not recorded) and v0.0.62-dev1 (commit not recorded) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-08 | v0.0.32-dev | noticed | - | - | - | - | audit | - |
| 2026-10-08 | v0.0.32-dev | seen again | - | - | - | - | - | BUILD-IMAGE-UNDERUSED-32: parts of the image step still serial |
| 2026-10-11 00:43 +0300 | v0.0.36-dev3 | seen again | - | - | - | - | - | audio payload and CHIM maps serial, stats on one core |
| 2026-10-20 02:30 +0300 | v0.0.45 | seen again | - | - | - | - | - | v0.0.45 perf guard FAILED: image bake_body 14.17/24 cores +50 percent, four image sections at about one core |
| 2026-10-20 14:48 +0300 | v0.0.46-dev1 | seen again | - | - | - | - | - | dev1 try 2: image 15m38s at 8.9 of 24; finalize 10m at 7.1; boot partition 50 s and CHIM volume 45 s at 1 core (xdftool one by one); a 281 s stall, 62 queued, 0 running |
| 2026-10-20 20:02 +0300 | v0.0.46 | seen again | - | - | - | - | - | v0.0.46 release image: CHIM world volume 43.4 s then boot partition 42.0 s, each on 1 core, one after the other; written at once on branch v0.0.46-span-what-we-need |
| 2026-10-21 14:44 +0300 | v0.0.47-dev1 | seen again | - | - | - | - | - | dev1 try 2: image 8m00s at 8.4 of 24, 4 windows (3m16s); finalize 3m19s at 2.95; preflight 16.0 s and 18.5 s at 1.1; partitions 36.9 s at 1.67 of 2 |
| 2026-10-21 17:30 +0300 | v0.0.47-dev2 | seen again | - | - | - | - | - | dev2 try 3, FIX-NOW: frame-read pool 102 s on 2.96 of 24 cores, 91 units; see BUILD-IMAGE-WORLD-READ-FRAMES-47 |
| 2026-10-23 | v0.0.48-dev2 | seen again | - | - | - | - | - | dev2 try8 payload preflight 47 s on 1.6 of 24 cores; try5 bake_unit map 66 s on 0.0 of 24 (waits); image failed both runs |
| 2026-11-07 | v0.0.62-dev1 | seen again | - | - | - | - | - | Seen again in the v0.0.62-dev1 build: the image stage ran on 6.3 of 24 cores for 81 s with 4 units queued and none running, so the scheduler left work waiting (tracker BUILD-IMAGE-QUEUE-STALL-62). |
| 2026-11-07 | v0.0.62-dev1 | came back | not recorded | - | - | - | someone not recorded | Came back between v0.0.48 (commit not recorded) and v0.0.62-dev1 (commit not recorded). |
| 2026-11-09 13:44 +0200 | v0.0.63-dev2 | seen again | - | - | - | - | - | v0.0.63-dev2 full build: image step 1,638 s. |
| 2026-11-09 15:10 +0200 | v0.0.63-dev3 | seen again | - | - | - | - | - | Seen in the v0.0.63-dev3 build (run 2026_11_09_v0.0.63-dev3_full-v0.0.63-dev3-try2_6e68096): the CHIM room actor bake took all 2,342 placements from its unit cache room-actor (0 fitted), yet the step took 1m22s on 1.3 of 24 cores: the ... |
| 2026-11-10 02:34 +0200 | v0.0.63 | seen again | - | - | - | - | - | Seen again in the v0.0.63 release build: the image step links its 7,181 media files one by one at about 2 of 24 cores. |
| 2026-11-11 01:51 +0200 | v0.0.64-dev4 | seen again | - | - | - | - | - | v0.0.64-dev4 full build: the image step wrote its disk layout in 122 s against 66 s before, two units on about 1.3 cores. |
| 2026-11-17 | v0.0.66 | seen again | - | - | - | - | - | Seen again in the v0.0.66 from-scratch check (commit ac37e80b, 20 cores): the image step 50 min 17 s at 9.76 of 20 cores; its finalize 42 min 12 s at 8.98; the guard torches 17 min 16 s at 4.36, six models one after another, all skipped ... |
| 2026-11-17 13:59 +0200 | v0.0.67-dev1 | seen again | - | - | - | - | - | Seen again in the v0.0.67-dev1 build (run 2026_11_17_v0.0.67-dev1_full-v0.0.67-dev1_6458e88, commit 6458e88): the image step's finalize took 10 min 36 s at 3.9 of 24 cores; the whole build took 15 min 44 s with 4.2 of 24 cores busy on ... |
| 2026-11-18 | v0.0.67-dev2 | seen again | - | - | - | - | - | Seen again in the Mournhold test build of 58d58089 (2026-11-18): the image step's early phases ran one after another on 1 to 3 cores for about 4 minutes (the stall watcher: 1.0 of 24 cores for 5 min): torch 6.6 s, player view 15.0 s, world ... |
| 2026-11-18 | v0.0.67-dev2 | seen again | - | - | - | - | - | Seen again in the Mournhold module test build of 104174ce (2026-11-18, resumed from the run before): the image step went through its 1348 CHIM region frame maps one after another on 1 of 24 planned cores for over 5 minutes. |
| 2026-11-18 22:06 +0200 | v0.0.67-dev3 | seen again | - | - | - | - | - | Seen again on the v0.0.67-dev3 line test build: the image step ran on 9.1 of 24 planned cores for 5 min; the builder's own underuse warning gave 4.3 of 24 cores for 176 s with 1291 units queued and 23 running in the finalize phase (held by ... |
| 2026-11-19 03:25 +0200 | v0.0.67-dev3 | seen again | - | - | - | - | - | Seen again on a test build of the v0.0.67-dev3 line: the image step's actor record check ran on one core for about six minutes while the other cores sat idle. |
| 2026-11-19 09:41 +0200 | v0.0.67-dev3 | seen again | - | - | - | - | - | Seen again on the v0.0.67-dev3 build: the image step ran on one core for about six minutes while the other cores sat idle. |
| 2026-11-19 10:07 +0200 | v0.0.67-dev3 | seen again | - | - | - | - | - | The v0.0.67-dev3 image stage ran under half of its cores three times while units were queued (11 minutes 22 seconds at an average of 4.6 of 24 cores). |
| 2026-11-19 16:41 +0200 | v0.0.67 | seen again | - | - | - | - | - | Seen again in the v0.0.67 release build: the image step ran on one core for over six minutes while 23 stayed idle. |
| 2026-11-20 13:48 +0200 | v0.0.67 | seen again | - | - | - | - | - | Seen again in the v0.0.67 respin build: the image step ran its phase after the room batches on one of 24 cores for more than six minutes. |
| 2026-11-20 13:50 +0200 | v0.0.67 | seen again | - | - | - | - | - | Seen again in the v0.0.67 release build: the image step's room actor bake ran on one of 24 cores for more than six minutes. |
| 2026-11-22 12:09 +0200 | v0.0.68-dev7 | seen again | - | - | - | - | - | Seen again on v0.0.68-dev7: the image step's late checks ran one after another on about one of 24 cores for over five minutes. |
| 2026-11-22 20:51 +0200 | v0.0.68-dev8 | seen again | - | - | - | - | - | Seen again in the v0.0.68-dev8 build: the image step ran on one or two of 24 cores for minutes at a time (the actor ground check, the finalize phase, the room heap check measuring every room in turn); over its last six builds it averaged ... |
| 2026-11-24 16:24 +0200 | v0.0.68 | seen again | - | - | - | - | - | The v0.0.68 release build's image step again ran most of its 19 minutes on about 4 of 24 cores, its finishing part over 10 minutes of it. |
| 2026-11-28 19:13 +0200 | v0.0.69 | seen again | - | - | - | - | - | Seen again in the v0.0.69 release build: the image step took 14 min 33 s at 5.8 of 24 cores; its finalize section ran 11 min 5 s at 4.4 cores, the layout plan and the partitions 55 s and 48 s at 1.3 cores, the room actor bake 1 min 50 s at ... |
| 2026-11-28 21:50 +0200 | v0.0.70-dev1 | seen again | - | - | - | - | - | Seen again in the v0.0.70-dev1 build: the image stage ran on one core for about five minutes before its parallel work started. |
| 2026-11-29 02:24 +0200 | v0.0.70-dev2 | seen again | - | - | - | - | - | Seen again in the v0.0.70-dev2 build: the image stage ran on about a third of its cores for six minutes. |
| 2026-11-30 15:51 +0200 | v0.0.71-dev1 | seen again | - | - | - | - | - | Seen again in the v0.0.71-dev1 build: the image step ran on about half its cores for five minutes. |
| 2026-12-01 05:06 +0200 | v0.0.71-dev3 | seen again | - | - | - | - | - | In the v0.0.71-dev3 build the image stage ran on under two of its 24 cores for six minutes. |
| 2026-12-01 18:16 +0200 | v0.0.71-dev5 | seen again | - | - | - | - | - | Seen again in the v0.0.71-dev5 build: the image step ran on about 7 of 24 cores for 6 minutes, its player-parts table on 1.4 cores. |
| 2026-12-02 01:23 +0200 | v0.0.71-dev6 | seen again | - | - | - | - | - | Seen again in the v0.0.71-dev6 build: the image step ran on about 6 of 24 cores for 6 minutes. |
| 2026-12-02 23:56 +0200 | v0.0.71 | seen again | - | - | - | - | - | On the v0.0.71 release build that reuses the seventh snapshot, the image step ran on 5 of its 24 cores for six minutes. |
| 2026-12-03 11:47 +0200 | v0.0.71 | seen again | - | - | - | - | - | On the v0.0.71 release build from scratch, the image step ran on 6 of its 24 cores for six minutes during its per-map memory check. |
| 2026-12-04 19:25 +0200 | v0.0.72-dev3 | seen again | - | - | - | - | - | The early image steps ran one after another again (world UI alone took 22 seconds on one core), keeping the image step on about 7 of 24 cores for six minutes. |
| 2026-12-04 22:36 +0200 | v0.0.72-dev4 | seen again | - | - | - | - | - | The image stage of a development snapshot build that changed only the version ran on about one of its 24 planned cores for six minutes while it reused the first-person parts. |
| 2026-12-05 09:28 +0200 | v0.0.72-dev4 | seen again | - | - | - | - | - | Seen again in the v0.0.72-dev4 build: 746.5 s for the image step at an average of 5.75 cores. |
| 2026-12-20 06:47 +0200 | v0.0.75-dev8 | seen again | - | - | - | - | - | Seen again in the v0.0.75-dev8 build: the image step ran on about one core for over five minutes before its worker pool started; over the last five builds it averaged about 5.5 of 24 cores for 10 to 15 minutes. |
| 2026-12-22 01:43 +0200 | v0.0.75 | seen again | - | - | - | - | - | Seen again in the v0.0.75 release build: the image step took 14.5 minutes, a quarter longer than the build before, at an average of 5.5 of 24 cores. |
| 2026-12-24 10:41 +0200 | v0.0.76-dev3 | seen again | - | - | - | - | - | Seen again on v0.0.76-dev3: with every world stage reused, the image step ran on about 4 of its 24 cores for several minutes while its small sub-steps ran one after another. |
| 2026-12-25 22:11 +0200 | v0.0.76 | seen again | - | - | - | - | - | Seen again in the v0.0.76 release build: the image stage averages about 6 of 24 cores over 822 s, with serial stretches in its final steps (expansion stores and effect links, the actor spec check, the CHIM world volume's readback and ... |
| 2026-12-29 05:40 +0200 | v0.0.77 | seen again | - | - | - | - | - | The v0.0.77 release build's image stage again ran under half its cores with units queued (952 s, about 5 of 24 cores on average). |
| 2026-12-29 06:25 +0200 | v0.0.77 | seen again | - | - | - | - | - | Seen again in the v0.0.77 matched build without the serial link: the image stage ran on about one and a half of its cores for about five minutes before its room step. |
| unknown | v0.0.48 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 7 November 2026, time not recorded | v0.0.62-dev1 | Came back between v0.0.48 (commit not recorded) and v0.0.62-dev1 (commit not recorded) | not recorded | Seen again in the v0.0.62-dev1 build: the image stage ran on 6.3 of 24 cores for 81 s with 4 units queued and none running, so the scheduler left work waiting (tracker BUILD-IMAGE-QUEUE-STALL-62). |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: seen again in v0.0.32-dev: BUILD-IMAGE-UNDERUSED-32: parts of the image step still serial
- 2026-10-08: Image-parallel follow-ups merged: Fixed in source on the v0.0.32 development line, not yet shipped (state stays open): BUILD-LIGHT-THREADS-32 (one light thread for every map through one helper; maps lit with several threads before now ...
- 2026-10-11 00:43 +0300: seen again in v0.0.36-dev3: audio payload and CHIM maps serial, stats on one core
- 2026-10-20 02:30 +0300: seen again in v0.0.45: v0.0.45 perf guard FAILED: image bake_body 14.17/24 cores +50 percent, four image sections at about one core
- 2026-10-20 14:48 +0300: seen again in v0.0.46-dev1: dev1 try 2: image 15m38s at 8.9 of 24; finalize 10m at 7.1; boot partition 50 s and CHIM volume 45 s at 1 core (xdftool one by one); a 281 s stall, 62 queued, 0 running
- 2026-10-20 20:02 +0300: seen again in v0.0.46: v0.0.46 release image: CHIM world volume 43.4 s then boot partition 42.0 s, each on 1 core, one after the other; written at once on branch v0.0.46-span-what-we-need
- 2026-10-21: v0.0.47-dev2: BUILD-IMAGE-WORLD-READ-FRAMES-47: the v0.0.47-dev2 build's frame-read pool on 3 of 24 cores: BUILD-IMAGE-WORLD-READ-FRAMES-47 (new): the image step's CHIM world read failed the perf guard of the v0.0.47-dev2 build (try 3) ...
- 2026-10-21: v0.0.47-dev1: v0.0.47-dev1 build: the CHIM and image sections under half their cores: The build summary of the v0.0.47-dev1 build (try 2, 41 minutes) listed `underused:chim` six times, `underused:image` four times and the perf guard failure of the body ...
- 2026-10-21 14:44 +0300: seen again in v0.0.47-dev1: dev1 try 2: image 8m00s at 8.4 of 24, 4 windows (3m16s); finalize 3m19s at 2.95; preflight 16.0 s and 18.5 s at 1.1; partitions 36.9 s at 1.67 of 2
- 2026-10-21 17:30 +0300: seen again in v0.0.47-dev2: dev2 try 3, FIX-NOW: frame-read pool 102 s on 2.96 of 24 cores, 91 units; see BUILD-IMAGE-WORLD-READ-FRAMES-47
- 2026-10-23: seen again in v0.0.48-dev2: dev2 try8 payload preflight 47 s on 1.6 of 24 cores; try5 bake_unit map 66 s on 0.0 of 24 (waits); image failed both runs
- 2026-11-07: seen again in v0.0.62-dev1: Seen again in the v0.0.62-dev1 build: the image stage ran on 6.3 of 24 cores for 81 s with 4 units queued and none running, so the scheduler left work waiting (tracker BUILD-IMAGE-QUEUE-STALL-62).
- 2026-11-07: came back in v0.0.62-dev1 (fixed in v0.0.48 before): Seen again in the v0.0.62-dev1 build: the image stage ran on 6.3 of 24 cores for 81 s with 4 units queued and none running, so the scheduler left work waiting (tracker BUILD-IMAGE-QUEUE-STALL-62).
- 2026-11-09 13:44 +0200: seen again in v0.0.63-dev2: v0.0.63-dev2 full build: image step 1,638 s.
- 2026-11-09 15:10 +0200: seen again in v0.0.63-dev3: Seen in the v0.0.63-dev3 build (run 2026_11_09_v0.0.63-dev3_full-v0.0.63-dev3-try2_6e68096): the CHIM room actor bake took all 2,342 placements from its unit cache room-actor (0 fitted), yet the step took 1m22s on 1.3 of 24 cores: the ...
- 2026-11-10 02:34 +0200: seen again in v0.0.63: Seen again in the v0.0.63 release build: the image step links its 7,181 media files one by one at about 2 of 24 cores.
- 2026-11-11 01:51 +0200: seen again in v0.0.64-dev4: v0.0.64-dev4 full build: the image step wrote its disk layout in 122 s against 66 s before, two units on about 1.3 cores.
- 2026-11-17: seen again in v0.0.66: Seen again in the v0.0.66 from-scratch check (commit ac37e80b, 20 cores): the image step 50 min 17 s at 9.76 of 20 cores; its finalize 42 min 12 s at 8.98; the guard torches 17 min 16 s at 4.36, six models one after another, all skipped ...
- 2026-11-17 13:59 +0200: seen again in v0.0.67-dev1: Seen again in the v0.0.67-dev1 build (run 2026_11_17_v0.0.67-dev1_full-v0.0.67-dev1_6458e88, commit 6458e88): the image step's finalize took 10 min 36 s at 3.9 of 24 cores; the whole build took 15 min 44 s with 4.2 of 24 cores busy on ...
- 2026-11-18: seen again in v0.0.67-dev2: Seen again in the Mournhold test build of 58d58089 (2026-11-18): the image step's early phases ran one after another on 1 to 3 cores for about 4 minutes (the stall watcher: 1.0 of 24 cores for 5 min): torch 6.6 s, player view 15.0 s, world ...
- 2026-11-18: seen again in v0.0.67-dev2: Seen again in the Mournhold module test build of 104174ce (2026-11-18, resumed from the run before): the image step went through its 1348 CHIM region frame maps one after another on 1 of 24 planned cores for over 5 minutes.
- 2026-11-18 22:06 +0200: seen again in v0.0.67-dev3: Seen again on the v0.0.67-dev3 line test build: the image step ran on 9.1 of 24 planned cores for 5 min; the builder's own underuse warning gave 4.3 of 24 cores for 176 s with 1291 units queued and 23 running in the finalize phase (held by ...
- 2026-11-19 03:25 +0200: seen again in v0.0.67-dev3: Seen again on a test build of the v0.0.67-dev3 line: the image step's actor record check ran on one core for about six minutes while the other cores sat idle.
- 2026-11-19 09:41 +0200: seen again in v0.0.67-dev3: Seen again on the v0.0.67-dev3 build: the image step ran on one core for about six minutes while the other cores sat idle.
- 2026-11-19 10:07 +0200: seen again in v0.0.67-dev3: The v0.0.67-dev3 image stage ran under half of its cores three times while units were queued (11 minutes 22 seconds at an average of 4.6 of 24 cores).
- 2026-11-19 16:41 +0200: seen again in v0.0.67: Seen again in the v0.0.67 release build: the image step ran on one core for over six minutes while 23 stayed idle.
- 2026-11-20 13:48 +0200: seen again in v0.0.67: Seen again in the v0.0.67 respin build: the image step ran its phase after the room batches on one of 24 cores for more than six minutes.
- 2026-11-20 13:50 +0200: seen again in v0.0.67: Seen again in the v0.0.67 release build: the image step's room actor bake ran on one of 24 cores for more than six minutes.
- 2026-11-22 12:09 +0200: seen again in v0.0.68-dev7: Seen again on v0.0.68-dev7: the image step's late checks ran one after another on about one of 24 cores for over five minutes.
- 2026-11-22 20:51 +0200: seen again in v0.0.68-dev8: Seen again in the v0.0.68-dev8 build: the image step ran on one or two of 24 cores for minutes at a time (the actor ground check, the finalize phase, the room heap check measuring every room in turn); over its last six builds it averaged ...
- 2026-11-24 16:24 +0200: seen again in v0.0.68: The v0.0.68 release build's image step again ran most of its 19 minutes on about 4 of 24 cores, its finishing part over 10 minutes of it.
- 2026-11-28 19:13 +0200: seen again in v0.0.69: Seen again in the v0.0.69 release build: the image step took 14 min 33 s at 5.8 of 24 cores; its finalize section ran 11 min 5 s at 4.4 cores, the layout plan and the partitions 55 s and 48 s at 1.3 cores, the room actor bake 1 min 50 s at ...
- 2026-11-28 21:50 +0200: seen again in v0.0.70-dev1: Seen again in the v0.0.70-dev1 build: the image stage ran on one core for about five minutes before its parallel work started.
- 2026-11-29 02:24 +0200: seen again in v0.0.70-dev2: Seen again in the v0.0.70-dev2 build: the image stage ran on about a third of its cores for six minutes.
- 2026-11-30 15:51 +0200: seen again in v0.0.71-dev1: Seen again in the v0.0.71-dev1 build: the image step ran on about half its cores for five minutes.
- 2026-12-01 05:06 +0200: seen again in v0.0.71-dev3: In the v0.0.71-dev3 build the image stage ran on under two of its 24 cores for six minutes.
- 2026-12-01 18:16 +0200: seen again in v0.0.71-dev5: Seen again in the v0.0.71-dev5 build: the image step ran on about 7 of 24 cores for 6 minutes, its player-parts table on 1.4 cores.
- 2026-12-02 01:23 +0200: seen again in v0.0.71-dev6: Seen again in the v0.0.71-dev6 build: the image step ran on about 6 of 24 cores for 6 minutes.
- 2026-12-02 23:56 +0200: seen again in v0.0.71: On the v0.0.71 release build that reuses the seventh snapshot, the image step ran on 5 of its 24 cores for six minutes.
- 2026-12-03 11:47 +0200: seen again in v0.0.71: On the v0.0.71 release build from scratch, the image step ran on 6 of its 24 cores for six minutes during its per-map memory check.
- 2026-12-04 19:25 +0200: seen again in v0.0.72-dev3: The early image steps ran one after another again (world UI alone took 22 seconds on one core), keeping the image step on about 7 of 24 cores for six minutes.
- 2026-12-04 22:36 +0200: seen again in v0.0.72-dev4: The image stage of a development snapshot build that changed only the version ran on about one of its 24 planned cores for six minutes while it reused the first-person parts.
- 2026-12-05 09:28 +0200: seen again in v0.0.72-dev4: Seen again in the v0.0.72-dev4 build: 746.5 s for the image step at an average of 5.75 cores.
- 2026-12-20 06:47 +0200: seen again in v0.0.75-dev8: Seen again in the v0.0.75-dev8 build: the image step ran on about one core for over five minutes before its worker pool started; over the last five builds it averaged about 5.5 of 24 cores for 10 to 15 minutes.
- 2026-12-22 01:43 +0200: seen again in v0.0.75: Seen again in the v0.0.75 release build: the image step took 14.5 minutes, a quarter longer than the build before, at an average of 5.5 of 24 cores.
- 2026-12-24 10:41 +0200: seen again in v0.0.76-dev3: Seen again on v0.0.76-dev3: with every world stage reused, the image step ran on about 4 of its 24 cores for several minutes while its small sub-steps ran one after another.
- 2026-12-25 22:11 +0200: seen again in v0.0.76: Seen again in the v0.0.76 release build: the image stage averages about 6 of 24 cores over 822 s, with serial stretches in its final steps (expansion stores and effect links, the actor spec check, the CHIM world volume's readback and ...
- 2026-12-29 05:40 +0200: seen again in v0.0.77: The v0.0.77 release build's image stage again ran under half its cores with units queued (952 s, about 5 of 24 cores on average).
- 2026-12-29 06:25 +0200: seen again in v0.0.77: Seen again in the v0.0.77 matched build without the serial link: the image stage ran on about one and a half of its cores for about five minutes before its room step.
- 2026-12-31: deferred by the maintainer: moved to v0.0.80 at the v0.0.78 release, after a review of each entry (the maintainer can change it): the image stage of v0.0.78-dev5 took 849.5 s, most of it the final step; the time spent queued is measured apart from the disk time

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.61-dev1 (5 November 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 45 times; something has to be done](#persisting-reported-45-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Seen again: 7 November 2026 (v0.0.62-dev1)](#seen-again-7-november-2026-v0062-dev1)
- [Status: 23 October 2026 (v0.0.48)](#status-23-october-2026-v0048)
- [Status: 8 October 2026](#status-8-october-2026)
- [Symptom](#symptom)
- [Remaining serial work (profile of 8 October 2026, after the image-step parallel work)](#remaining-serial-work-profile-of-8-october-2026-after-the-image-step-parallel-work)
- [v0.0.47-dev1 (21 October 2026)](#v0047-dev1-21-october-2026)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Possibly related](#possibly-related)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Seen again: 7 November 2026 (v0.0.62-dev1)

In the v0.0.62-dev1 build the image stage ran on 6.3 of 24 cores for 81 seconds while 4 units were queued and none was running, so the scheduler left work waiting. This entry was fixed before and is open again as a regression (tracker BUILD-IMAGE-QUEUE-STALL-62).

## Status: 23 October 2026 (v0.0.48)

Fixed for v0.0.48 on the branch v0.0.48-fix-serial-steps: the payload preflight, which the image step runs twice
(45 s at 1.6 cores in the dev2 try 9 build; 21.7 s and 23.5 s), and the room batch install.

Measured read-only on the try 9 staged payload (container of 12 cores, the whole `payload_preflight.run`, the same
report either way): 36 to 44 s with the method before, 10.5 to 12.6 s now. Per part:

- **Engine map limits** (`map_engine_limits.audit_maps`): 1,135 maps read and parsed one by one, 12.5 to 15 s at
  0.17 cores (waiting for the disk) -> 2.0 to 2.2 s on the worker pool, the report in map order as before. Also in
  finalize's own engine limits check.
- **The source manifest's sprite sections** (`chim.frame_map.region_source_sections`, the disk layout): the whole
  694 MB manifest parsed to keep three keys of each frame, 10.4 s on one core -> 2.1 s at 6.9 cores
  (`parallel_json.load_list`: each worker parses whole frames of its byte range; the same sections, SHA-256 compared).
- **The layout walk** (`layout_plan.walk`, the disk layout's file sizes): pathlib over 37,000 CHIM and 27,000 boot
  files, about 4 s on one core -> os.walk with string paths, the same list.
- **One interpreter lock.** The checks ran on threads of one process; the Python-bound ones (payload names, file
  formats, host paths, actor frame layouts: under 1 s each alone) took 8 to 18 s side by side. They now run in
  processes of their own (`build_parallel.Background`), and the disk layout starts beside them as soon as the music
  sizes are known instead of after all of them.
- **The room batch install** (`room_batches.install`): 13,141 files hashed twice and copied one by one, untimed (5 to
  14 s) -> hashed and copied on the stage's threads, and a timed phase "Image: room batches install".

The methods before stay behind `AMIWIND_MAP_LIMITS_POOL=off`, `AMIWIND_JSON_POOL=ordered`,
`AMIWIND_LAYOUT_WALK=pathlib`, `AMIWIND_PREFLIGHT_METHOD=threads` and `AMIWIND_ROOM_INSTALL_THREADS=1`. Tests:
`tests/test_image_preflight_pool.py`. Still on one core and under a minute: the torch conversion (7.5 s, its receipt
order) and the world UI (14.6 s, beside the combat data).

## Status: 8 October 2026

Open; tagged performance. Found by the image-parallel work after the
[BUILD-IMAGE-SERIAL-32](BUILD-IMAGE-SERIAL-32.md) repair.

## Symptom

One image pass on the dev1 inputs (16-CPU container, `--jobs 16`) still spends:

| Work | Time | CPU use |
| --- | --- | --- |
| Guard torches | 60 s | serial |
| Shared sky | 53 s | serial |
| DH0 readback | 41 s | about 1 busy CPU |
| Night lighting | 23 s | serial |
| Balmora's three rebuilds | 78 s | about 2 busy CPUs |
| Hidden-surface cull | 190 s | about 6 of 16 CPUs |

Update (8 October 2026, 517d548, not shipped at the time of writing): the hidden-surface cull's imbalance came from
the parent process rewriting a 4 MB progress receipt after every map, which starved the workers;
it now writes at most every 2 s, and the cull went from 186.5 s to 83.1 s (loaded machine). Drive
readback is now parallel (in slices). Still open: guard torch conversion stays serial (60 s)
because its receipt records assets in first-read order, so per-entry asset recording is needed
before it can run in parallel; shared sky, night lighting and the Balmora rebuilds are not yet
re-measured.

## Remaining serial work (profile of 8 October 2026, after the image-step parallel work)

Measured on a loaded machine (21-30 % of the machine used by other work), `--jobs 16`, 16-CPU container.
bake_ground, the Balmora repair, the cull hash checks, sky and gallery staging now use the pool
(bake_ground 102.3 s at 2.2 cores -> 24.8 s at 12.0 cores; repair 85.5 s at 1.9 cores -> 23-32 s at
about 5.7 cores; outputs byte for byte identical). Still serial:

- xdftool: 60 s on one core, eight batched writes into the boot FFS image. One image cannot be
  written in parallel, but the boot volume could be built while the world partitions are packed.
- rdbtool: 24 s on one core (two calls).
- night_lighting stage: 21.7 s on one core; town maps are classified one by one and could use the
  pool with one scenery-source cache per worker.
- World partition packing: 19.5 s at two cores (three partitions); readback 23 s at six cores.
- The cull runs at about 15.8 of 16 cores for most of its 80-90 s: CPU-bound, not idle.

## v0.0.47-dev1 (21 October 2026)

The image step of the v0.0.47-dev1 build (try 2) took 8 min 0 s at 8.4 of 24 cores and lists `underused:image` four
times (longest window 3 min 16 s). The sections under half their cores: finalize 3 min 19 s at 2.95; payload
preflight 16.0 s and 18.5 s at 1.1 (the same disk layout check, twice, each parsing the 694 MB CHIM source manifest:
[BUILD-IMAGE-SOURCE-MANIFEST-REPARSED-47](BUILD-IMAGE-SOURCE-MANIFEST-REPARSED-47.md), repaired in source); partitions
(all at once) 36.9 s at 1.67 of the 2 tasks it has (the boot partition and the CHIM volume, one disk-tool process
each: inherently serial per image file, the larger one sets the time); harvest 9.2 s at 1.0; actor ground check 9.7 s
at 5.4; the CHIM world read 13.0 s at 5.4 (one pass held for the readers); the entity tracker 7.6 s at 1.7; the media
payload (7,181 files) 3.0 s at 3.9. Perf guard: `bake_body` 137 s against 92 s
([BUILD-BODY-BAKE-SLOWER-44](BUILD-BODY-BAKE-SLOWER-44.md), cause found and repaired in source).

## Where

`tools/build_aga.py` image step.

## How it happened

Guard torch and shared sky conversion write one shared asset archive and were kept serial; the
rest was not yet split into independent pieces.

## Why it was not caught

Per-pass CPU use was first measured by the build profiler.

## Reproduction

The build profile of an image pass (per-pass time and busy CPUs).

## Repair

Not yet: split the shared-archive passes into parallel conversion plus one ordered write, read the
boot drive back in parallel, and find what keeps the cull and the Balmora rebuilds below their
share.

## Verification

`tests/test_hidden_surface_build.py` `test_progress_receipt_writes_are_throttled_and_final_receipt_complete`,
`tests/test_world_volumes_readback.py` `test_sliced_parallel_readback_equals_serial`. Remaining
passes pending; outputs must stay byte-identical to the serial code.

## Prevention

Idle-core warnings in the build profile ([BUILD_PROFILE.md](../BUILD_PROFILE.md)).

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Possibly related

Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own timeline. One listed here as fixed or closed may have come back: read its history and check its guard before calling this one new.

- Probable variant of the same fault: [BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52](BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52.md) (open): The image step scans maps on about one core and runs the actor ground check under half the pool. Why: Both are the image step running under half its cores. Of this entry's own parts the map scan section is gone and the actor ground check runs on 15 of 24 cores in the v0.0.69 release build; what is still seen is the image step's serial sections, the same as the other entry.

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
- [BUILD-CHIM-STAGE-SERIAL-TAIL-36](BUILD-CHIM-STAGE-SERIAL-TAIL-36.md): After the parallel world build the chim stage ran its validation, heap gate and zone walk on one core (about 10 minutes of the 270-frame coast build)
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

Related bugs in other categories:

- [BUILD-LIGHT-THREADS-32](BUILD-LIGHT-THREADS-32.md): ericw light is not byte-reproducible with more than one thread

<!-- END GENERATED CATEGORY -->
