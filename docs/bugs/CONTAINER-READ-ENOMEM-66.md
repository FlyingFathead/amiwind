# CONTAINER-READ-ENOMEM-66: In the development container, reads of the repository files sometimes fail with "Cannot allocate memory"; a retry works, so a check that hits it can report an unrelated failure

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 68 times; something has to be done

- Reported with v0.0.54 at 2026-10-27 18:21 +0200: Seen first in v0.0.54 (not registered then): the tests of gates 4250 and 4252 failed with "Cannot allocate memory" in the gate's compiler wrapper while several gates, builds and an emulator session ran.
- Reported with v0.0.66-dev10 at 2026-11-16 (time not recorded): Seen again under load: a pregate run failed every check with "Cannot allocate memory" while a long build check ran.
- Reported with v0.0.66-dev12 at 2026-11-16 (time not recorded): Seen again during the v0.0.66-dev12 delivery with the build from scratch running beside it: the package step stopped on a write error ("Cannot allocate memory") while writing the playtest ZIP, with memory available; the delivery was resumed from that step (DELIVER-RESUME-OWN-OUTPUT-66).
- Reported with v0.0.66-dev12 at 2026-11-16 18:58 +0200: Seen again on the v0.0.66-dev12 line: a run of about 230 test modules from a worktree, eight at a time in a development container, had 14 modules fail on Cannot allocate memory reads of the repository while a build check ran beside it; run again two at a time beside the full build, every read of the bind mount failed the same way; the same modules from a copy of the committed tree inside the container read nothing over the mount.
- Reported with v0.0.67-dev1 at 2026-11-17 (time not recorded): Seen again on 17 November 2026 under load: a pregate run read the release file list with grep, the read ended with "Cannot allocate memory", and the check then counted a listed test file as missing and refused the gate; the same branch passed the same pregate by itself minutes before, and the next gate of the same commit ran. A read error in that check is reported as a missing file.
- Reported with v0.0.67-dev1 at 2026-11-17 (time not recorded): Seen again on 17 November 2026 while a full build of the v0.0.67-dev1 line ran: a pregate of a branch failed six checks at once (the contents lists, the register, the coordinate audit, the resident registry, the CHIM features page and the tracker version check, whose traceback ends in OSError ENOMEM, Cannot allocate memory, on a plain file read). The same branch's pregate before the build started failed only on a docs index the branch did change. The checks were not run again until the build ended.
- Reported with v0.0.67-dev1 at 2026-11-17 (time not recorded): Seen again in a pre-gate run while a full v0.0.67-dev1 build was running: about 74 reads of the release file list failed with Cannot allocate memory (so 74 listed tests read as missing from it) and the public wording tests failed in their 1 GB container; run alone a minute later, both checks passed (8 wording tests OK, the files listed).
- Reported with v0.0.67-dev1 at 2026-11-17 17:12 +0200: Seen again in a gate's test container on 17 November 2026 while three gates shared the machine: the compiler wrapper of the native tests could not list its own folder (Cannot allocate memory), so test_chim_engine_native failed before compiling; the same commit had passed that test, and it is gated again.
- Reported with v0.0.67-dev2 at 2026-11-18 (time not recorded): Seen again on 2026-11-18 with its cause measured: a gate's pregate failed with "Cannot allocate memory" on a docs read while the build volume's collector (tools/build_gc.py plan, run with --delete for a listed set of old runs) held about 23 GiB of the Docker machine's 51 GiB for its scan of the whole volume. The collector scans the volume again for the delete after its dry run; until that scan is lighter or the dry run's plan is reused, it is not run beside gates.
- Reported with v0.0.67-dev2 at 2026-11-18 (time not recorded): Seen again on a gate of the expansions branch: the pregate the gate runs refused it on five checks whose file reads ran out of memory (a docs index page read: Cannot allocate memory), a minute after the same pregate had passed on the same commit; the next gate of that commit was started.
- Reported with v0.0.67-dev3 at 2026-11-19 03:21 +0200: Seen again on the v0.0.67-dev3 line: while a full test build ran, reads of the project files from the shell container failed with an out-of-memory error several times within an hour and worked again minutes later.
- Reported with v0.0.68-dev2 at 2026-11-21 03:52 +0200: Seen again: test runs in throwaway containers that read the repository over a bind mount failed at interpreter start with an out-of-memory error from the file system while other gates ran; a rerun of the same modules passes.
- Reported with v0.0.68-dev3 at 2026-11-21 04:37 +0200: Seen again: the gate's boot smoke step stopped on an out-of-memory read error from the file system after every other part of the gate had passed; the same commit is gated again.
- Reported with v0.0.68-dev3 at 2026-11-21 05:47 +0200: Seen again on 21 November 2026: a pre-gate check in a container failed every check at once with out-of-memory errors on reading the repository files while a full build ran beside it; the same check passed minutes earlier.
- Reported with v0.0.68 at 2026-11-21 07:18 +0200: In the shell container, two start-ups of the register tool failed with an out-of-memory error while reading files, while the virtual machine's page cache held almost all of its memory; a retry ran.
- Reported with v0.0.68-dev3 at 2026-11-21 09:43 +0200: A file read inside a container failed with out of memory again, this time in a tracker step, while a build plan check ran.
- Reported with v0.0.68-dev3 at 2026-11-21 10:34 +0200: Seen again on v0.0.68-dev3 after a day of builds; clearing the build machine's file cache once restored the reads.
- Reported with v0.0.68-dev5 at 2026-11-22 02:09 +0200: Seen again: a release kit's validation could not clone the source in its container while the build machine's memory was fragmented with no large free blocks; it is retried.
- Reported with v0.0.68-dev5 at 2026-11-22 02:45 +0200: Seen again: a release kit's validation could not read the source repository in its container (cannot allocate memory) while the machine's memory was fragmented; the one-shot cache drop restored large free blocks and the validation was retried.
- Reported with v0.0.68-dev7 at 2026-11-22 12:46 +0200: Seen again while three sets of test modules ran side by side in the development container: one test ended with the read error and passed when run again alone.
- Reported with v0.0.68-dev7 at 2026-11-22 16:21 +0200: Seen again: a gate ended in its first check with a memory error while reading files inside the container; the same check had passed by hand on the same commit minutes earlier.
- Reported with v0.0.68-dev7 at 2026-11-22 16:24 +0200: A gate's suite and its Linux host-parity part failed again because reading files ran out of memory (two native compiles, the source copy); the engine and the boot smoke passed.
- Reported with v0.0.68-dev7 at 2026-11-22 16:24 +0200: Seen again: reads in the shell container failed for lack of memory blocks while a gate and a build ran; a one-shot cache drop restored them at once.
- Reported with v0.0.68-dev8 at 2026-11-22 20:31 +0200: Seen again during the v0.0.68-dev8 build: register writes and a pre-check inside the containers failed with out-of-memory reads while the virtual machine held 27 GB of file cache and almost no large free blocks; dropping the cache and compacting memory cleared it.
- Reported with v0.0.68-dev8 at 2026-11-23 02:35 +0200: Seen again: two reads of the register in a test container failed for want of memory while plenty was available but fragmented; after the virtual machine's caches were dropped the large free blocks came back and the read succeeded.
- Reported with v0.0.68-dev8 at 2026-11-23 09:39 +0200: Seen again in a gate smoke step: a read failed with Cannot allocate memory while a full build ran beside it; the smoke passed.
- Reported with v0.0.69-dev1 at 2026-11-25 13:36 +0200: Seen again on v0.0.69-dev1: register writes in the shell container failed with a memory error while a build ran, and went through after it.
- Reported with v0.0.69-dev5 at 2026-11-26 09:44 +0200: During the v0.0.69-dev5 build a register page render failed with a memory error on a file read; it passed when run again after the build.
- Reported with v0.0.69-dev6 at 2026-11-27 03:42 +0200: Seen again: a register write in the development container printed a memory error once while reading a build receipt; the entry was written whole, with its build facts left as unknown.
- Reported with v0.0.69-dev6 at 2026-11-27 07:10 +0200: Reads inside the shell container failed now and then with an out-of-memory error during a full build; each read passed when repeated.
- Reported with v0.0.69-dev6 at 2026-11-27 09:13 +0200: Reads inside the shell container failed with an out-of-memory error during a full build while the virtual machine's memory was fragmented by its file cache; dropping the cache restored the large free blocks.
- Reported with v0.0.70-dev3 at 2026-11-29 05:36 +0200: Seen again during the v0.0.70-dev3 build: reads in the build containers failed for a few minutes with an out-of-memory error while plenty of memory was free; every retry passed.
- Reported with v0.0.70-dev5 at 2026-11-29 14:59 +0200: Seen again: a tracker write in the shell container ended with the out-of-memory read error after its writes; the writes were whole
- Reported with v0.0.70-dev4 at 2026-11-29 15:01 +0200: A gate's test run failed when the compiler could not read a header from the shared folder (out of memory in the container); the same tests passed when run again.
- Reported with v0.0.70-dev5 at 2026-11-29 15:11 +0200: Seen again during a development build with three gates: reads failed with an out-of-memory error while most memory was cache; dropping the cache and compacting memory restored the large free blocks
- Reported with v0.0.70-dev5 at 2026-11-29 19:00 +0200: Seen again in the register's render and check: a page read failed with Cannot allocate memory; a retry rendered it.
- Reported with v0.0.70-dev5 at 2026-11-29 19:27 +0200: Reads in the build tool container failed again with an out-of-memory error after a few hours of builds and gates; a cache drop of the container machine cleared it.
- Reported with v0.0.70-dev6 at 2026-11-29 19:27 +0200: Seen again in v0.0.70-dev6: the test runner of a gate stopped after 672 of 934 test modules when writing its log failed with Cannot allocate memory; no test had failed, and the same commit was gated again. Generated pages of the same snapshot hit it in three of four tries, on a file read.
- Reported with v0.0.70-dev5 at 2026-11-29 20:14 +0200: Seen again in v0.0.70-dev5: a gate's test suite stopped on three native compile tests whose compiler wrapper could not read its folder (out of memory error); the change under test was a builder change to the image step.
- Reported with v0.0.70-dev6 at 2026-11-29 23:17 +0200: Copying a large disk image onto the shared drive failed with an out-of-memory error again; the container machine's memory is held by file cache from builds' large reads and is fragmented, not used by programs.
- Reported with v0.0.70 at 2026-11-30 09:29 +0200: Seen again once during a release build: a read failed for lack of memory and the retry passed.
- Reported with v0.0.71-dev3 at 2026-12-01 05:02 +0200: A documentation layout check in the development container failed on a file read with a memory error; the other checks of the same run passed and the check was run again.
- Reported with v0.0.71-dev4 at 2026-12-01 12:55 +0200: Seen again while a read-only walk of the whole build cache ran beside the checks: plain file reads in the development container failed with an out-of-memory error although most memory was page cache.
- Reported with v0.0.71-dev4 at 2026-12-01 13:26 +0200: In the v0.0.71-dev4 kit's validation a container read failed with out of memory, and two kit checks failed with it.
- Reported with v0.0.71 at 2026-12-04 01:55 +0200: Seen again with v0.0.71: two reads in the register tool failed with this error in one night, once after a closure step was written and once in the check after an entry was added.
- Reported with v0.0.72-dev5 at 2026-12-05 17:33 +0200: A register write in the build container failed once with an out-of-memory read error while several build checks ran at the same time; it went through on a retry.
- Reported with v0.0.72-dev6 at 2026-12-06 16:52 +0200: A gate's suite failed one native compile test when the compiler wrapper's folder could not be listed (Cannot allocate memory); the change under test was documentation only, and the gate was run again.
- Reported with v0.0.72-dev7 at 2026-12-06 17:18 +0200: A register write in the build container stopped once with an out-of-memory read error while plenty of memory was free; running it again succeeded.
- Reported with v0.0.72-dev6 at 2026-12-06 18:29 +0200: Seen again: a build-key check reading a source file in the shell container stopped with a memory error while a parallel table bake ran beside it; a second run follows.
- Reported with v0.0.72-dev7 at 2026-12-07 02:19 +0200: Reads in the development containers failed again with out-of-memory errors while analysis jobs without a memory limit held most of the container memory; the analysis jobs now run with an explicit memory limit.
- Reported with v0.0.73-dev2 at 2026-12-11 04:35 +0200: A gate's engine step stopped with a Cannot allocate memory error while three gates ran at once; the change under test touched no engine file, so the smoke behind it did not run.
- Reported with v0.0.73-dev8 at 2026-12-13 08:27 +0200: Seen again during a delivery's register step while a build ran beside it: a file read in the shell container failed once with an out-of-memory error and passed on the retry.
- Reported with v0.0.74-dev3 at 2026-12-15 04:44 +0200: Seen again: a register write inside the shell container failed once with an out-of-memory error while most of the memory was free but fragmented, and worked when run again.
- Reported with v0.0.74-dev6 at 2026-12-16 01:01 +0200: The kit validation's mirror clone of the repository failed once with an out-of-memory error while reading the object folder, with ample memory free; the kit is being made again.
- Reported with v0.0.75-dev2 at 2026-12-18 13:59 +0200: Seen again during a busy period: a register read failed once with a memory allocation error and a page sync failed once with an invalid argument error; both passed on a retry a minute later with plenty of memory free.
- Reported with v0.0.75-dev3 at 2026-12-18 15:37 +0200: A read or write of a page in a working copy failed once with an invalid argument error from the build container while the machine was under heavy load; a retry passed.
- Reported with v0.0.75-dev3 at 2026-12-18 21:07 +0200: Seen again on the third development snapshot's line: rewriting a generated page in the shared folder failed with an invalid-argument error four to five times in a row before it succeeded.
- Reported with v0.0.75-dev11 at 2026-12-20 19:09 +0200: A copy from a shared folder into a work container failed once with an out-of-memory read error while the system's file cache held most of the memory; the copy was repeated and verified.
- Reported with v0.0.76-dev1 at 2026-12-22 19:06 +0200: Seen again during a full build with many side containers running: a container read failed for lack of free memory while most of the memory was page cache; dropping the cache freed it and the reads worked again.
- Reported with v0.0.76-dev3 at 2026-12-23 09:55 +0200: Seen again: a whole bug register check that reads about 10,500 files through the shared folder mount of a container failed with Errno 12 (Cannot allocate memory) while reading a report page, under a high machine load.
- Reported with v0.0.76-dev4 at 2026-12-24 19:01 +0200: Seen again on 24 December 2026 in v0.0.76-dev4: a gate's test compile and a page service both failed with a memory allocation error while reading the shared work folder; freeing the virtual machine's file cache brought the large free memory blocks back, and the gate was run again.
- Reported with v0.0.77-dev2 at 2026-12-26 10:17 +0200: A gate's copy of the tree for the Windows build-host check stopped on a directory read that ran out of memory, so one test could not find the engine source it reads; every other gate step passed on the same commit.
- Reported with v0.0.77-dev3 at 2026-12-27 00:43 +0200: The container's file reads failed again for lack of memory while many files were read at once; dropping the virtual machine's file cache cleared it again.
- Reported with v0.0.77-dev3 at 2026-12-27 05:10 +0200: Seen again: a test suite's file read in a container failed with out of memory while the machine was busy; a retry follows.
- Reported with v0.0.77-dev6 at 2026-12-29 00:34 +0200: A read of the game data inside a build container failed again with an out-of-memory error during a progress tracker ingest; the step is retried.
- Reported with v0.0.78-dev1 at 2026-12-30 04:23 +0200: Seen again during a development build: a large file copy out of a build container failed with an out-of-memory error while the host memory was mostly page cache; a retry a minute later succeeded.
- Reported with v0.0.78-dev4 at 2026-12-30 19:43 +0200: Seen again while v0.0.78-dev4 was prepared: a few reads, and for the first time one write, of repository files failed and went through on the next try.
- Reported with v0.0.79-dev3 at 2027-01-02 00:44 +0200: Seen again on 1 January 2027: the full test of the blended roads passed all of its tests, and its boot test ended with two read errors, Cannot allocate memory, and an empty copy of the console log. The run counts as failed and is repeated. The test runner kept only the last two lines of the output, so its summary showed the read errors alone.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 16 November 2026, in v0.0.66-dev10 |
| Last checked | 1 January 2027 22:44 UTC, in v0.0.79-dev3, a report |
| Status reason | Seen within the last 3 releases: last seen 2 January 2027, in v0.0.79-dev3. |
| Filed | By the developer, on 16 November 2026, time not recorded, in v0.0.66-dev11 |
| Closed | Not closed |
| Where | the development container: file reads of the register tool, the pregate and the native tests |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 16 November 2026, in v0.0.66-dev10 |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | v0.0.54, v0.0.66-dev10 (last seen) |
| Severity | medium: a gate or pregate run can fail on a check the change does not touch, and the failure moves from run to run |
| Family | Gates, CI and tests (`tests-ci`) |
| Feature | Containers (`containers`) |
| Playtest version | 2026_11_16_v0.0.66-dev10_full-v0.0.66-dev10_f446092 |
| From commit | source f446092, engine f446092, CHIM world f446092 |
| CHIM engine version | CHIM unknown, engine f446092, world format unknown |
| Unknown because | a development tooling fault; no game build is involved |
| Platform or emulator | the development container (Linux) reading the repository over its bind mount |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-27 18:21 +0200 | v0.0.54 | seen again | - | - | - | - | - | Seen first in v0.0.54 (not registered then): the tests of gates 4250 and 4252 failed with "Cannot allocate memory" in the gate's compiler wrapper while several gates, builds and an emulator session ran. |
| 2026-11-16 | v0.0.66-dev11 | filed | - | - | - | - | the developer | - |
| 2026-11-16 | v0.0.66-dev10 | noticed | 2026_11_16_v0.0.66-dev10_full-v0.0.66-dev10_f446092 | - | - | - | developer | - |
| 2026-11-16 | v0.0.66-dev10 | seen again | - | - | - | - | - | Seen again under load: a pregate run failed every check with "Cannot allocate memory" while a long build check ran. |
| 2026-11-16 | v0.0.66-dev12 | seen again | - | - | - | - | - | Seen again during the v0.0.66-dev12 delivery with the build from scratch running beside it: the package step stopped on a write error ("Cannot allocate memory") while writing the playtest ZIP, with memory available; the delivery was ... |
| 2026-11-16 18:58 +0200 | v0.0.66-dev12 | seen again | - | - | - | - | - | Seen again on the v0.0.66-dev12 line: a run of about 230 test modules from a worktree, eight at a time in a development container, had 14 modules fail on Cannot allocate memory reads of the repository while a build check ran beside it; run ... |
| 2026-11-17 | v0.0.67-dev1 | seen again | - | - | - | - | - | Seen again on 17 November 2026 under load: a pregate run read the release file list with grep, the read ended with "Cannot allocate memory", and the check then counted a listed test file as missing and refused the gate; the same branch ... |
| 2026-11-17 | v0.0.67-dev1 | seen again | - | - | - | - | - | Seen again on 17 November 2026 while a full build of the v0.0.67-dev1 line ran: a pregate of a branch failed six checks at once (the contents lists, the register, the coordinate audit, the resident registry, the CHIM features page and the ... |
| 2026-11-17 | v0.0.67-dev1 | seen again | - | - | - | - | - | Seen again in a pre-gate run while a full v0.0.67-dev1 build was running: about 74 reads of the release file list failed with Cannot allocate memory (so 74 listed tests read as missing from it) and the public wording tests failed in their ... |
| 2026-11-17 17:12 +0200 | v0.0.67-dev1 | seen again | - | - | - | - | - | Seen again in a gate's test container on 17 November 2026 while three gates shared the machine: the compiler wrapper of the native tests could not list its own folder (Cannot allocate memory), so test_chim_engine_native failed before ... |
| 2026-11-18 | v0.0.67-dev2 | seen again | - | - | - | - | - | Seen again on 2026-11-18 with its cause measured: a gate's pregate failed with "Cannot allocate memory" on a docs read while the build volume's collector (tools/build_gc.py plan, run with --delete for a listed set of old runs) held about ... |
| 2026-11-18 | v0.0.67-dev2 | seen again | - | - | - | - | - | Seen again on a gate of the expansions branch: the pregate the gate runs refused it on five checks whose file reads ran out of memory (a docs index page read: Cannot allocate memory), a minute after the same pregate had passed on the same ... |
| 2026-11-19 03:21 +0200 | v0.0.67-dev3 | seen again | - | - | - | - | - | Seen again on the v0.0.67-dev3 line: while a full test build ran, reads of the project files from the shell container failed with an out-of-memory error several times within an hour and worked again minutes later. |
| 2026-11-21 03:52 +0200 | v0.0.68-dev2 | seen again | - | - | - | - | - | Seen again: test runs in throwaway containers that read the repository over a bind mount failed at interpreter start with an out-of-memory error from the file system while other gates ran; a rerun of the same modules passes. |
| 2026-11-21 04:37 +0200 | v0.0.68-dev3 | seen again | - | - | - | - | - | Seen again: the gate's boot smoke step stopped on an out-of-memory read error from the file system after every other part of the gate had passed; the same commit is gated again. |
| 2026-11-21 05:47 +0200 | v0.0.68-dev3 | seen again | - | - | - | - | - | Seen again on 21 November 2026: a pre-gate check in a container failed every check at once with out-of-memory errors on reading the repository files while a full build ran beside it; the same check passed minutes earlier. |
| 2026-11-21 07:18 +0200 | v0.0.68 | seen again | - | - | - | - | - | In the shell container, two start-ups of the register tool failed with an out-of-memory error while reading files, while the virtual machine's page cache held almost all of its memory; a retry ran. |
| 2026-11-21 09:43 +0200 | v0.0.68-dev3 | seen again | - | - | - | - | - | A file read inside a container failed with out of memory again, this time in a tracker step, while a build plan check ran. |
| 2026-11-21 10:34 +0200 | v0.0.68-dev3 | seen again | - | - | - | - | - | Seen again on v0.0.68-dev3 after a day of builds; clearing the build machine's file cache once restored the reads. |
| 2026-11-22 02:09 +0200 | v0.0.68-dev5 | seen again | - | - | - | - | - | Seen again: a release kit's validation could not clone the source in its container while the build machine's memory was fragmented with no large free blocks; it is retried. |
| 2026-11-22 02:45 +0200 | v0.0.68-dev5 | seen again | - | - | - | - | - | Seen again: a release kit's validation could not read the source repository in its container (cannot allocate memory) while the machine's memory was fragmented; the one-shot cache drop restored large free blocks and the validation was ... |
| 2026-11-22 12:46 +0200 | v0.0.68-dev7 | seen again | - | - | - | - | - | Seen again while three sets of test modules ran side by side in the development container: one test ended with the read error and passed when run again alone. |
| 2026-11-22 16:21 +0200 | v0.0.68-dev7 | seen again | - | - | - | - | - | Seen again: a gate ended in its first check with a memory error while reading files inside the container; the same check had passed by hand on the same commit minutes earlier. |
| 2026-11-22 16:24 +0200 | v0.0.68-dev7 | seen again | - | - | - | - | - | A gate's suite and its Linux host-parity part failed again because reading files ran out of memory (two native compiles, the source copy); the engine and the boot smoke passed. |
| 2026-11-22 16:24 +0200 | v0.0.68-dev7 | seen again | - | - | - | - | - | Seen again: reads in the shell container failed for lack of memory blocks while a gate and a build ran; a one-shot cache drop restored them at once. |
| 2026-11-22 20:31 +0200 | v0.0.68-dev8 | seen again | - | - | - | - | - | Seen again during the v0.0.68-dev8 build: register writes and a pre-check inside the containers failed with out-of-memory reads while the virtual machine held 27 GB of file cache and almost no large free blocks; dropping the cache and ... |
| 2026-11-23 02:35 +0200 | v0.0.68-dev8 | seen again | - | - | - | - | - | Seen again: two reads of the register in a test container failed for want of memory while plenty was available but fragmented; after the virtual machine's caches were dropped the large free blocks came back and the read succeeded. |
| 2026-11-23 09:39 +0200 | v0.0.68-dev8 | seen again | - | - | - | - | - | Seen again in a gate smoke step: a read failed with Cannot allocate memory while a full build ran beside it; the smoke passed. |
| 2026-11-25 13:36 +0200 | v0.0.69-dev1 | seen again | - | - | - | - | - | Seen again on v0.0.69-dev1: register writes in the shell container failed with a memory error while a build ran, and went through after it. |
| 2026-11-26 09:44 +0200 | v0.0.69-dev5 | seen again | - | - | - | - | - | During the v0.0.69-dev5 build a register page render failed with a memory error on a file read; it passed when run again after the build. |
| 2026-11-27 03:42 +0200 | v0.0.69-dev6 | seen again | - | - | - | - | - | Seen again: a register write in the development container printed a memory error once while reading a build receipt; the entry was written whole, with its build facts left as unknown. |
| 2026-11-27 07:10 +0200 | v0.0.69-dev6 | seen again | - | - | - | - | - | Reads inside the shell container failed now and then with an out-of-memory error during a full build; each read passed when repeated. |
| 2026-11-27 09:13 +0200 | v0.0.69-dev6 | seen again | - | - | - | - | - | Reads inside the shell container failed with an out-of-memory error during a full build while the virtual machine's memory was fragmented by its file cache; dropping the cache restored the large free blocks. |
| 2026-11-29 05:36 +0200 | v0.0.70-dev3 | seen again | - | - | - | - | - | Seen again during the v0.0.70-dev3 build: reads in the build containers failed for a few minutes with an out-of-memory error while plenty of memory was free; every retry passed. |
| 2026-11-29 14:59 +0200 | v0.0.70-dev5 | seen again | - | - | - | - | - | Seen again: a tracker write in the shell container ended with the out-of-memory read error after its writes; the writes were whole |
| 2026-11-29 15:01 +0200 | v0.0.70-dev4 | seen again | - | - | - | - | - | A gate's test run failed when the compiler could not read a header from the shared folder (out of memory in the container); the same tests passed when run again. |
| 2026-11-29 15:11 +0200 | v0.0.70-dev5 | seen again | - | - | - | - | - | Seen again during a development build with three gates: reads failed with an out-of-memory error while most memory was cache; dropping the cache and compacting memory restored the large free blocks |
| 2026-11-29 19:00 +0200 | v0.0.70-dev5 | seen again | - | - | - | - | - | Seen again in the register's render and check: a page read failed with Cannot allocate memory; a retry rendered it. |
| 2026-11-29 19:27 +0200 | v0.0.70-dev5 | seen again | - | - | - | - | - | Reads in the build tool container failed again with an out-of-memory error after a few hours of builds and gates; a cache drop of the container machine cleared it. |
| 2026-11-29 19:27 +0200 | v0.0.70-dev6 | seen again | - | - | - | - | - | Seen again in v0.0.70-dev6: the test runner of a gate stopped after 672 of 934 test modules when writing its log failed with Cannot allocate memory; no test had failed, and the same commit was gated again. |
| 2026-11-29 20:14 +0200 | v0.0.70-dev5 | seen again | - | - | - | - | - | Seen again in v0.0.70-dev5: a gate's test suite stopped on three native compile tests whose compiler wrapper could not read its folder (out of memory error); the change under test was a builder change to the image step. |
| 2026-11-29 23:17 +0200 | v0.0.70-dev6 | seen again | - | - | - | - | - | Copying a large disk image onto the shared drive failed with an out-of-memory error again; the container machine's memory is held by file cache from builds' large reads and is fragmented, not used by programs. |
| 2026-11-30 09:29 +0200 | v0.0.70 | seen again | - | - | - | - | - | Seen again once during a release build: a read failed for lack of memory and the retry passed. |
| 2026-12-01 05:02 +0200 | v0.0.71-dev3 | seen again | - | - | - | - | - | A documentation layout check in the development container failed on a file read with a memory error; the other checks of the same run passed and the check was run again. |
| 2026-12-01 12:55 +0200 | v0.0.71-dev4 | seen again | - | - | - | - | - | Seen again while a read-only walk of the whole build cache ran beside the checks: plain file reads in the development container failed with an out-of-memory error although most memory was page cache. |
| 2026-12-01 13:26 +0200 | v0.0.71-dev4 | seen again | - | - | - | - | - | In the v0.0.71-dev4 kit's validation a container read failed with out of memory, and two kit checks failed with it. |
| 2026-12-04 01:55 +0200 | v0.0.71 | seen again | - | - | - | - | - | Seen again with v0.0.71: two reads in the register tool failed with this error in one night, once after a closure step was written and once in the check after an entry was added. |
| 2026-12-05 17:33 +0200 | v0.0.72-dev5 | seen again | - | - | - | - | - | A register write in the build container failed once with an out-of-memory read error while several build checks ran at the same time; it went through on a retry. |
| 2026-12-06 16:52 +0200 | v0.0.72-dev6 | seen again | - | - | - | - | - | A gate's suite failed one native compile test when the compiler wrapper's folder could not be listed (Cannot allocate memory); the change under test was documentation only, and the gate was run again. |
| 2026-12-06 17:18 +0200 | v0.0.72-dev7 | seen again | - | - | - | - | - | A register write in the build container stopped once with an out-of-memory read error while plenty of memory was free; running it again succeeded. |
| 2026-12-06 18:29 +0200 | v0.0.72-dev6 | seen again | - | - | - | - | - | Seen again: a build-key check reading a source file in the shell container stopped with a memory error while a parallel table bake ran beside it; a second run follows. |
| 2026-12-07 02:19 +0200 | v0.0.72-dev7 | seen again | - | - | - | - | - | Reads in the development containers failed again with out-of-memory errors while analysis jobs without a memory limit held most of the container memory; the analysis jobs now run with an explicit memory limit. |
| 2026-12-11 04:35 +0200 | v0.0.73-dev2 | seen again | - | - | - | - | - | A gate's engine step stopped with a Cannot allocate memory error while three gates ran at once; the change under test touched no engine file, so the smoke behind it did not run. |
| 2026-12-13 08:27 +0200 | v0.0.73-dev8 | seen again | - | - | - | - | - | Seen again during a delivery's register step while a build ran beside it: a file read in the shell container failed once with an out-of-memory error and passed on the retry. |
| 2026-12-15 04:44 +0200 | v0.0.74-dev3 | seen again | - | - | - | - | developer | Seen again: a register write inside the shell container failed once with an out-of-memory error while most of the memory was free but fragmented, and worked when run again. |
| 2026-12-16 01:01 +0200 | v0.0.74-dev6 | seen again | - | - | - | - | - | The kit validation's mirror clone of the repository failed once with an out-of-memory error while reading the object folder, with ample memory free; the kit is being made again. |
| 2026-12-18 13:59 +0200 | v0.0.75-dev2 | seen again | - | - | - | - | - | Seen again during a busy period: a register read failed once with a memory allocation error and a page sync failed once with an invalid argument error; both passed on a retry a minute later with plenty of memory free. |
| 2026-12-18 15:37 +0200 | v0.0.75-dev3 | seen again | - | - | - | - | - | A read or write of a page in a working copy failed once with an invalid argument error from the build container while the machine was under heavy load; a retry passed. |
| 2026-12-18 21:07 +0200 | v0.0.75-dev3 | seen again | - | - | - | - | - | Seen again on the third development snapshot's line: rewriting a generated page in the shared folder failed with an invalid-argument error four to five times in a row before it succeeded. |
| 2026-12-20 19:09 +0200 | v0.0.75-dev11 | seen again | - | - | - | - | - | A copy from a shared folder into a work container failed once with an out-of-memory read error while the system's file cache held most of the memory; the copy was repeated and verified. |
| 2026-12-22 19:06 +0200 | v0.0.76-dev1 | seen again | - | - | - | - | - | Seen again during a full build with many side containers running: a container read failed for lack of free memory while most of the memory was page cache; dropping the cache freed it and the reads worked again. |
| 2026-12-23 09:55 +0200 | v0.0.76-dev3 | seen again | - | - | - | - | - | Seen again: a whole bug register check that reads about 10,500 files through the shared folder mount of a container failed with Errno 12 (Cannot allocate memory) while reading a report page, under a high machine load. |
| 2026-12-24 19:01 +0200 | v0.0.76-dev4 | seen again | - | - | - | - | - | Seen again on 24 December 2026 in v0.0.76-dev4: a gate's test compile and a page service both failed with a memory allocation error while reading the shared work folder; freeing the virtual machine's file cache brought the large free ... |
| 2026-12-26 10:17 +0200 | v0.0.77-dev2 | seen again | - | - | - | - | gate | A gate's copy of the tree for the Windows build-host check stopped on a directory read that ran out of memory, so one test could not find the engine source it reads; every other gate step passed on the same commit. |
| 2026-12-27 00:43 +0200 | v0.0.77-dev3 | seen again | - | - | - | - | - | The container's file reads failed again for lack of memory while many files were read at once; dropping the virtual machine's file cache cleared it again. |
| 2026-12-27 05:10 +0200 | v0.0.77-dev3 | seen again | - | - | - | - | gate | Seen again: a test suite's file read in a container failed with out of memory while the machine was busy; a retry follows. |
| 2026-12-29 00:34 +0200 | v0.0.77-dev6 | seen again | - | - | - | - | - | A read of the game data inside a build container failed again with an out-of-memory error during a progress tracker ingest; the step is retried. |
| 2026-12-30 04:23 +0200 | v0.0.78-dev1 | seen again | - | - | - | - | - | Seen again during a development build: a large file copy out of a build container failed with an out-of-memory error while the host memory was mostly page cache; a retry a minute later succeeded. |
| 2026-12-30 19:43 +0200 | v0.0.78-dev4 | seen again | source | - | - | - | session | Seen again while v0.0.78-dev4 was prepared: a few reads, and for the first time one write, of repository files failed and went through on the next try. |
| 2027-01-02 00:44 +0200 | v0.0.79-dev3 | seen again | - | - | - | - | session | Seen again on 1 January 2027: the full test of the blended roads passed all of its tests, and its boot test ended with two read errors, Cannot allocate memory, and an empty copy of the console log. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-27 18:21 +0200: seen again in v0.0.54: Seen first in v0.0.54 (not registered then): the tests of gates 4250 and 4252 failed with "Cannot allocate memory" in the gate's compiler wrapper while several gates, builds and an emulator session ran.
- 2026-11-16: reported in v0.0.66-dev10
- 2026-11-16: seen again in v0.0.66-dev10: Seen again under load: a pregate run failed every check with "Cannot allocate memory" while a long build check ran.
- 2026-11-16: seen again in v0.0.66-dev12: Seen again during the v0.0.66-dev12 delivery with the build from scratch running beside it: the package step stopped on a write error ("Cannot allocate memory") while writing the playtest ZIP, with memory available; the delivery was ...
- 2026-11-16 18:58 +0200: seen again in v0.0.66-dev12: Seen again on the v0.0.66-dev12 line: a run of about 230 test modules from a worktree, eight at a time in a development container, had 14 modules fail on Cannot allocate memory reads of the repository while a build check ran beside it; run ...
- 2026-11-17: seen again in v0.0.67-dev1: Seen again on 17 November 2026 under load: a pregate run read the release file list with grep, the read ended with "Cannot allocate memory", and the check then counted a listed test file as missing and refused the gate; the same branch ...
- 2026-11-17: seen again in v0.0.67-dev1: Seen again on 17 November 2026 while a full build of the v0.0.67-dev1 line ran: a pregate of a branch failed six checks at once (the contents lists, the register, the coordinate audit, the resident registry, the CHIM features page and the ...
- 2026-11-17: seen again in v0.0.67-dev1: Seen again in a pre-gate run while a full v0.0.67-dev1 build was running: about 74 reads of the release file list failed with Cannot allocate memory (so 74 listed tests read as missing from it) and the public wording tests failed in their ...
- 2026-11-17: v0.0.67-dev1: Seen a second time the same day: in another pregate run every check of its main container failed at once, one of them with "OSError: [Errno 12] Cannot allocate memory" on listing the tools folder; the checks print nothing else, so each was ...
- 2026-11-17 17:12 +0200: seen again in v0.0.67-dev1: Seen again in a gate's test container on 17 November 2026 while three gates shared the machine: the compiler wrapper of the native tests could not list its own folder (Cannot allocate memory), so test_chim_engine_native failed before ...
- 2026-11-18: seen again in v0.0.67-dev2: Seen again on 2026-11-18 with its cause measured: a gate's pregate failed with "Cannot allocate memory" on a docs read while the build volume's collector (tools/build_gc.py plan, run with --delete for a listed set of old runs) held about ...
- 2026-11-18: seen again in v0.0.67-dev2: Seen again on a gate of the expansions branch: the pregate the gate runs refused it on five checks whose file reads ran out of memory (a docs index page read: Cannot allocate memory), a minute after the same pregate had passed on the same ...
- 2026-11-19 03:21 +0200: seen again in v0.0.67-dev3: Seen again on the v0.0.67-dev3 line: while a full test build ran, reads of the project files from the shell container failed with an out-of-memory error several times within an hour and worked again minutes later.
- 2026-11-21 03:52 +0200: seen again in v0.0.68-dev2: Seen again: test runs in throwaway containers that read the repository over a bind mount failed at interpreter start with an out-of-memory error from the file system while other gates ran; a rerun of the same modules passes.
- 2026-11-21 04:37 +0200: seen again in v0.0.68-dev3: Seen again: the gate's boot smoke step stopped on an out-of-memory read error from the file system after every other part of the gate had passed; the same commit is gated again.
- 2026-11-21 05:47 +0200: seen again in v0.0.68-dev3: Seen again on 21 November 2026: a pre-gate check in a container failed every check at once with out-of-memory errors on reading the repository files while a full build ran beside it; the same check passed minutes earlier.
- 2026-11-21 07:18 +0200: seen again in v0.0.68: In the shell container, two start-ups of the register tool failed with an out-of-memory error while reading files, while the virtual machine's page cache held almost all of its memory; a retry ran.
- 2026-11-21 09:43 +0200: seen again in v0.0.68-dev3: A file read inside a container failed with out of memory again, this time in a tracker step, while a build plan check ran.
- 2026-11-21 10:34 +0200: seen again in v0.0.68-dev3: Seen again on v0.0.68-dev3 after a day of builds; clearing the build machine's file cache once restored the reads.
- 2026-11-22 02:09 +0200: seen again in v0.0.68-dev5: Seen again: a release kit's validation could not clone the source in its container while the build machine's memory was fragmented with no large free blocks; it is retried.
- 2026-11-22 02:45 +0200: seen again in v0.0.68-dev5: Seen again: a release kit's validation could not read the source repository in its container (cannot allocate memory) while the machine's memory was fragmented; the one-shot cache drop restored large free blocks and the validation was ...
- 2026-11-22 12:46 +0200: seen again in v0.0.68-dev7: Seen again while three sets of test modules ran side by side in the development container: one test ended with the read error and passed when run again alone.
- 2026-11-22 16:21 +0200: seen again in v0.0.68-dev7: Seen again: a gate ended in its first check with a memory error while reading files inside the container; the same check had passed by hand on the same commit minutes earlier.
- 2026-11-22 16:24 +0200: seen again in v0.0.68-dev7: A gate's suite and its Linux host-parity part failed again because reading files ran out of memory (two native compiles, the source copy); the engine and the boot smoke passed.
- 2026-11-22 16:24 +0200: seen again in v0.0.68-dev7: Seen again: reads in the shell container failed for lack of memory blocks while a gate and a build ran; a one-shot cache drop restored them at once.
- 2026-11-22 20:31 +0200: seen again in v0.0.68-dev8: Seen again during the v0.0.68-dev8 build: register writes and a pre-check inside the containers failed with out-of-memory reads while the virtual machine held 27 GB of file cache and almost no large free blocks; dropping the cache and ...
- 2026-11-23 02:35 +0200: seen again in v0.0.68-dev8: Seen again: two reads of the register in a test container failed for want of memory while plenty was available but fragmented; after the virtual machine's caches were dropped the large free blocks came back and the read succeeded.
- 2026-11-23 09:39 +0200: seen again in v0.0.68-dev8: Seen again in a gate smoke step: a read failed with Cannot allocate memory while a full build ran beside it; the smoke passed.
- 2026-11-25 13:36 +0200: seen again in v0.0.69-dev1: Seen again on v0.0.69-dev1: register writes in the shell container failed with a memory error while a build ran, and went through after it.
- 2026-11-26 09:44 +0200: seen again in v0.0.69-dev5: During the v0.0.69-dev5 build a register page render failed with a memory error on a file read; it passed when run again after the build.
- 2026-11-27 03:42 +0200: seen again in v0.0.69-dev6: Seen again: a register write in the development container printed a memory error once while reading a build receipt; the entry was written whole, with its build facts left as unknown.
- 2026-11-27 07:10 +0200: seen again in v0.0.69-dev6: Reads inside the shell container failed now and then with an out-of-memory error during a full build; each read passed when repeated.
- 2026-11-27 09:13 +0200: seen again in v0.0.69-dev6: Reads inside the shell container failed with an out-of-memory error during a full build while the virtual machine's memory was fragmented by its file cache; dropping the cache restored the large free blocks.
- 2026-11-29 05:36 +0200: seen again in v0.0.70-dev3: Seen again during the v0.0.70-dev3 build: reads in the build containers failed for a few minutes with an out-of-memory error while plenty of memory was free; every retry passed.
- 2026-11-29 14:59 +0200: seen again in v0.0.70-dev5: Seen again: a tracker write in the shell container ended with the out-of-memory read error after its writes; the writes were whole
- 2026-11-29 15:01 +0200: seen again in v0.0.70-dev4: A gate's test run failed when the compiler could not read a header from the shared folder (out of memory in the container); the same tests passed when run again.
- 2026-11-29 15:11 +0200: seen again in v0.0.70-dev5: Seen again during a development build with three gates: reads failed with an out-of-memory error while most memory was cache; dropping the cache and compacting memory restored the large free blocks
- 2026-11-29 19:00 +0200: seen again in v0.0.70-dev5: Seen again in the register's render and check: a page read failed with Cannot allocate memory; a retry rendered it.
- 2026-11-29 19:27 +0200: seen again in v0.0.70-dev5: Reads in the build tool container failed again with an out-of-memory error after a few hours of builds and gates; a cache drop of the container machine cleared it.
- 2026-11-29 19:27 +0200: seen again in v0.0.70-dev6: Seen again in v0.0.70-dev6: the test runner of a gate stopped after 672 of 934 test modules when writing its log failed with Cannot allocate memory; no test had failed, and the same commit was gated again.
- 2026-11-29 20:14 +0200: seen again in v0.0.70-dev5: Seen again in v0.0.70-dev5: a gate's test suite stopped on three native compile tests whose compiler wrapper could not read its folder (out of memory error); the change under test was a builder change to the image step.
- 2026-11-29 23:17 +0200: seen again in v0.0.70-dev6: Copying a large disk image onto the shared drive failed with an out-of-memory error again; the container machine's memory is held by file cache from builds' large reads and is fragmented, not used by programs.
- 2026-11-30 09:29 +0200: seen again in v0.0.70: Seen again once during a release build: a read failed for lack of memory and the retry passed.
- 2026-12-01 05:02 +0200: seen again in v0.0.71-dev3: A documentation layout check in the development container failed on a file read with a memory error; the other checks of the same run passed and the check was run again.
- 2026-12-01 12:55 +0200: seen again in v0.0.71-dev4: Seen again while a read-only walk of the whole build cache ran beside the checks: plain file reads in the development container failed with an out-of-memory error although most memory was page cache.
- 2026-12-01 13:26 +0200: seen again in v0.0.71-dev4: In the v0.0.71-dev4 kit's validation a container read failed with out of memory, and two kit checks failed with it.
- 2026-12-04 01:55 +0200: seen again in v0.0.71: Seen again with v0.0.71: two reads in the register tool failed with this error in one night, once after a closure step was written and once in the check after an entry was added.
- 2026-12-05 17:33 +0200: seen again in v0.0.72-dev5: A register write in the build container failed once with an out-of-memory read error while several build checks ran at the same time; it went through on a retry.
- 2026-12-06 16:52 +0200: seen again in v0.0.72-dev6: A gate's suite failed one native compile test when the compiler wrapper's folder could not be listed (Cannot allocate memory); the change under test was documentation only, and the gate was run again.
- 2026-12-06 17:18 +0200: seen again in v0.0.72-dev7: A register write in the build container stopped once with an out-of-memory read error while plenty of memory was free; running it again succeeded.
- 2026-12-06 18:29 +0200: seen again in v0.0.72-dev6: Seen again: a build-key check reading a source file in the shell container stopped with a memory error while a parallel table bake ran beside it; a second run follows.
- 2026-12-07 02:19 +0200: seen again in v0.0.72-dev7: Reads in the development containers failed again with out-of-memory errors while analysis jobs without a memory limit held most of the container memory; the analysis jobs now run with an explicit memory limit.
- 2026-12-11 04:35 +0200: seen again in v0.0.73-dev2: A gate's engine step stopped with a Cannot allocate memory error while three gates ran at once; the change under test touched no engine file, so the smoke behind it did not run.
- 2026-12-13 08:27 +0200: seen again in v0.0.73-dev8: Seen again during a delivery's register step while a build ran beside it: a file read in the shell container failed once with an out-of-memory error and passed on the retry.
- 2026-12-15 04:44 +0200: seen again in v0.0.74-dev3: Seen again: a register write inside the shell container failed once with an out-of-memory error while most of the memory was free but fragmented, and worked when run again.
- 2026-12-16 01:01 +0200: seen again in v0.0.74-dev6: The kit validation's mirror clone of the repository failed once with an out-of-memory error while reading the object folder, with ample memory free; the kit is being made again.
- 2026-12-18 13:59 +0200: seen again in v0.0.75-dev2: Seen again during a busy period: a register read failed once with a memory allocation error and a page sync failed once with an invalid argument error; both passed on a retry a minute later with plenty of memory free.
- 2026-12-18 15:37 +0200: seen again in v0.0.75-dev3: A read or write of a page in a working copy failed once with an invalid argument error from the build container while the machine was under heavy load; a retry passed.
- 2026-12-18 21:07 +0200: seen again in v0.0.75-dev3: Seen again on the third development snapshot's line: rewriting a generated page in the shared folder failed with an invalid-argument error four to five times in a row before it succeeded.
- 2026-12-20 19:09 +0200: seen again in v0.0.75-dev11: A copy from a shared folder into a work container failed once with an out-of-memory read error while the system's file cache held most of the memory; the copy was repeated and verified.
- 2026-12-22 19:06 +0200: seen again in v0.0.76-dev1: Seen again during a full build with many side containers running: a container read failed for lack of free memory while most of the memory was page cache; dropping the cache freed it and the reads worked again.
- 2026-12-23 09:55 +0200: seen again in v0.0.76-dev3: Seen again: a whole bug register check that reads about 10,500 files through the shared folder mount of a container failed with Errno 12 (Cannot allocate memory) while reading a report page, under a high machine load.
- 2026-12-24 19:01 +0200: seen again in v0.0.76-dev4: Seen again on 24 December 2026 in v0.0.76-dev4: a gate's test compile and a page service both failed with a memory allocation error while reading the shared work folder; freeing the virtual machine's file cache brought the large free ...
- 2026-12-26 10:17 +0200: seen again in v0.0.77-dev2: A gate's copy of the tree for the Windows build-host check stopped on a directory read that ran out of memory, so one test could not find the engine source it reads; every other gate step passed on the same commit.
- 2026-12-27 00:43 +0200: seen again in v0.0.77-dev3: The container's file reads failed again for lack of memory while many files were read at once; dropping the virtual machine's file cache cleared it again.
- 2026-12-27 05:10 +0200: seen again in v0.0.77-dev3: Seen again: a test suite's file read in a container failed with out of memory while the machine was busy; a retry follows.
- 2026-12-29 00:34 +0200: seen again in v0.0.77-dev6: A read of the game data inside a build container failed again with an out-of-memory error during a progress tracker ingest; the step is retried.
- 2026-12-30 04:23 +0200: seen again in v0.0.78-dev1: Seen again during a development build: a large file copy out of a build container failed with an out-of-memory error while the host memory was mostly page cache; a retry a minute later succeeded.
- 2026-12-30 19:43 +0200: seen again in v0.0.78-dev4: Seen again while v0.0.78-dev4 was prepared: a few reads, and for the first time one write, of repository files failed and went through on the next try.
- 2027-01-02 00:44 +0200: seen again in v0.0.79-dev3: Seen again on 1 January 2027: the full test of the blended roads passed all of its tests, and its boot test ended with two read errors, Cannot allocate memory, and an empty copy of the console log.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.66-dev11 (16 November 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 68 times; something has to be done](#persisting-reported-68-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 16 November 2026](#status-16-november-2026)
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

## Status: 16 November 2026

Open. Seen in v0.0.54 and in v0.0.66-dev10. The cause is not looked at yet; the fix to try is a memory lease for the
containers of gates and pregates, as builds and emulator sessions already take one.

## Symptom

A read of a repository file in the development container fails with OSError ENOMEM ("Cannot allocate memory"), and the
same read works when it is tried again. A check that hits it fails although the change under test does not touch it, and
the failing check moves from run to run:

- In the night of 15 to 16 November 2026 and twice on 16 November, with no build running: two pregate runs of one branch
  each failed one different check the branch does not touch ("C warnings new" in files it did not change, then "contents
  lists stale"), and both checks passed when run directly.
- On 27 October 2026 (v0.0.54), the tests of gates 4250 and 4252 failed with "Cannot allocate memory" in the gate's
  compiler wrapper while several gates, builds and an emulator session ran. It was not registered then.
- On 16 November 2026, under load: a pregate run failed every one of its checks with "Cannot allocate memory" while a
  long build check ran.

## Where

The development container that runs the register tool, the pregate and the gates' tests, reading the repository over
its bind mount. A fault of the development tools: no game build is involved.

## How it happened

Not known yet. It is not the shortage of concurrent builds (`AW-CONCURRENT-BUILDS-OVERSUBSCRIBE-36`, fixed by the master
builder's leases): the first sightings came with no build running. It comes both with nothing else running and under
load.

## Why it was not caught

A failed read surfaces as the failure of whatever check made it, so each sighting looked like a fault of that check;
the v0.0.54 sighting was noted as a gate failure under load and not registered.

## Reproduction

Not on demand. Seen in pregate and gate runs; a check that fails on a part of the tree the change does not touch is run
again once before the failure is believed.

## Repair

None yet. To try: a memory lease for the gates' and pregates' containers, so that they wait for memory as builds and
emulator sessions do; then a look at the container's and the mount's memory when it happens.

## Verification

Pending. The repair is verified by pregate and gate runs beside builds and emulator sessions with no read failing.

## Prevention

Pending with the repair.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Gates, CI and tests (`tests-ci`). A check that is skipped, tests the wrong tree or depends on the host is not a check; skips fail loudly. See [families](README.md#families).

- [ALCHEMY-WINDOW-TEST-LINK-AFTER-NPC-POTIONS-74](ALCHEMY-WINDOW-TEST-LINK-AFTER-NPC-POTIONS-74.md): The alchemy window's native test does not link once the fighters' potion drinking is merged: the test's sources lack the parts that code calls
- [ANCESTRY-CHANGED-START-SAVE-CREDITED-77](ANCESTRY-CHANGED-START-SAVE-CREDITED-77.md): The save history check could credit an uninterrupted chain through a starting save altered after its parent run
- [ANCESTRY-OTHER-SAVE-LOAD-CREDITED-77](ANCESTRY-OTHER-SAVE-LOAD-CREDITED-77.md): The save history check could credit a run that loaded a save from another slot, profile or earlier session
- [ANCESTRY-TITLE-ONLY-COUNTS-AS-NEW-GAME-77](ANCESTRY-TITLE-ONLY-COUNTS-AS-NEW-GAME-77.md): The save history check counted a run that only visited the title menu as one started from a new game
- [ARRIVAL-CHECK-EMPTY-65](ARRIVAL-CHECK-EMPTY-65.md): The image's arrival check passes while it checks no door arrival
- [AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74](AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74.md): A scripted conversation step stops with topic not found when the topic is offered but sorted below the rows the topic list shows
- [AW-RESULT-RECIPE-SAVED-36](AW-RESULT-RECIPE-SAVED-36.md): The master builder's result of a failed build from a requested recipe does not validate (recipe.saved left in)
- [AW-RUN-NAME-LONG-REASON-36](AW-RUN-NAME-LONG-REASON-36.md): aw gate refuses a long --reason after leasing the gate number: the run name, used as the request id, passes 128 characters
- [BATCH-NEXT-RUNG-ON-SCRIPT-NOT-VERDICT-75](BATCH-NEXT-RUNG-ON-SCRIPT-NOT-VERDICT-75.md): A chain of scripted main quest runs went on to the next step when the step's script finished although its quest verdict failed
- [BUILD-ACTOR-SPEC-EXPANSIONS-66](BUILD-ACTOR-SPEC-EXPANSIONS-66.md): With the expansions selected, the image stage stopped on the actor spec check: its room counts were not like for like, and the places the build sets aside counted as missing
- [BUILD-CHECKLIST-JSON-CELLS-39](BUILD-CHECKLIST-JSON-CELLS-39.md): Exterior checklist rejects JSON cell coordinates before scenery conversion
- [BUILD-DEV1-EMULATOR-PRESETS-39](BUILD-DEV1-EMULATOR-PRESETS-39.md): Version bump omitted the matching dev1 emulator presets
- [BUILD-EMPTY-ACTOR-GATE-38](BUILD-EMPTY-ACTOR-GATE-38.md): Actor contact gate rejects a MiniWind exterior without residents
- [BUILD-EMPTY-RESIDENT-POOL-38](BUILD-EMPTY-RESIDENT-POOL-38.md): Town conversion starts a zero-worker pool when no residents are present
- [BUILD-EXECUTABLES-LIST-UNGATED-36](BUILD-EXECUTABLES-LIST-UNGATED-36.md): A file committed executable but missing from tools/release.py EXECUTABLES (tools/engine_smoke.py) broke the source ZIP only at kit time
- [BUILD-FACE-KEY-FORM-TEST-48](BUILD-FACE-KEY-FORM-TEST-48.md): The face key test tied the gallery face keys to the stage key form; stage keys in form 3 failed it (the faces rightly keep form 2)
- [BUILD-FAILURE-REPORT-66](BUILD-FAILURE-REPORT-66.md): Requested: a failed build writes one report file with everything needed to find its cause; the intro stage failure of a build of v0.0.64 and v0.0.65 outside the project came with its traceback, but without the build settings, the versions, which copy of the game data or the stage plan
- [BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73](BUILD-FLORA-CHECK-INDEX-ORDER-FAIL-73.md): The image step's flora support check stopped a build on the world index's model order while the same index reads correctly
- [BUILD-GATE-SHORT-SHA-67](BUILD-GATE-SHORT-SHA-67.md): A release build was refused as ungated right after its gate passed: the gate recorded the commit with nine digits and the build looked for eight
- [BUILD-LAVA-CORE-BOUNDS-38](BUILD-LAVA-CORE-BOUNDS-38.md): Lava sandbox bounds are not divisible by its core size
- [BUILD-LAVA-PRESET-FIXTURE-38](BUILD-LAVA-PRESET-FIXTURE-38.md): Lava sandbox addition omitted the preset inventory fixture
- [BUILD-METHOD-TABLE-REKEYS-STAGES-73](BUILD-METHOD-TABLE-REKEYS-STAGES-73.md): An edit of the character bake table's bookkeeping re-keyed every build stage that reads the table, and the character method stage would have baked every character again
- [BUILD-SEYDA-CARRIER-VOICE-DIR-40](BUILD-SEYDA-CARRIER-VOICE-DIR-40.md): Fresh Seyda carrier cannot publish a resident voice without an inherited sound directory
- [BUILD-SHADOWED-WORLD-MAPS-38](BUILD-SHADOWED-WORLD-MAPS-38.md): Full image retains BSP maps shadowed by higher-priority world routes
- [BUILD-TOOLKIT-VERSION-40](BUILD-TOOLKIT-VERSION-40.md): Development source retains the prior Toolkit release label
- [BUILD-VERSION-EMULATOR-PRESETS-38](BUILD-VERSION-EMULATOR-PRESETS-38.md): Version bump omitted matching emulator presets
- [BUILD-WORLD-FINGERPRINT-RETIRED-38](BUILD-WORLD-FINGERPRINT-RETIRED-38.md): Content fingerprint requires an explicitly retired exterior BSP
- [BUILD-WORLD-PACK-RETIRED-38](BUILD-WORLD-PACK-RETIRED-38.md): World disk packer requires explicitly omitted exterior BSP maps
- [CFG-OVER-COMMAND-BUFFER-68](CFG-OVER-COMMAND-BUFFER-68.md): The game's default settings file outgrew the engine's command buffer and was dropped whole, so none of the defaults ran and no outdoor creatures appeared
- [CHAIN-SKIP-GATE-SKIPS-PUBLISH-73](CHAIN-SKIP-GATE-SKIPS-PUBLISH-73.md): A development build chain started for an already gated commit skips recording the new working version, and the build is refused
- [CHAIN-SOURCE-STEP-ON-BUILD-COMMIT-73](CHAIN-SOURCE-STEP-ON-BUILD-COMMIT-73.md): A development snapshot's delivery stopped at its public source archive when the previous snapshot was pushed while the build ran: the archive was made from the build commit, which does not contain the new push
- [CHECKS-NO-WILD-WALK-67](CHECKS-NO-WILD-WALK-67.md): The delivery checks never walk through the open world and never fail on engine error lines in the console, so the packet overflow reached the release
- [CHIM-SEYDA-RECEIPT-TEXT-40](CHIM-SEYDA-RECEIPT-TEXT-40.md): New Seyda metadata and carrier writers omit explicit UTF-8 and LF
- [CI-01](CI-01.md): Windows short aliases mismatch resolved discovery paths in tests
- [CI-ACTIONS-CACHE-NODE20-54](CI-ACTIONS-CACHE-NODE20-54.md): The GitHub workflow pinned actions/cache v4.2.3, which runs on Node 20, a runtime GitHub retires
- [CI-APT-INSTALL-OVER-STEP-LIMIT-77](CI-APT-INSTALL-OVER-STEP-LIMIT-77.md): Hosted test run stopped before its tests when the system package install ran over the setup's five-minute limit
- [CI-BOOTSTRAP-NUMPY-32](CI-BOOTSTRAP-NUMPY-32.md): The public CI tool bootstrap fails: tools/build.py imports numpy before the tools exist
- [CI-DOCKER-BUILDER-FAILED-DEV8-74](CI-DOCKER-BUILDER-FAILED-DEV8-74.md): The hosted CI's container builder check failed on the v0.0.74-dev8 snapshot after 49 seconds, before its image was built
- [CI-DRYRUN-CANCELLED-DEV3-67](CI-DRYRUN-CANCELLED-DEV3-67.md): The public CI's dry-run build of the v0.0.67-dev3 snapshot ran past its 20-minute limit and was cancelled; it took about two minutes before
- [CI-ERICW-SKIP-31](CI-ERICW-SKIP-31.md): Torch test room test never runs in hosted CI or the builder image
- [CI-HOSTDEPS-30](CI-HOSTDEPS-30.md): Host CI job fails: scenery export needs the NIF reader for non-NIF test data
- [CI-JOBS-UNNAMED-53](CI-JOBS-UNNAMED-53.md): The six test jobs of the v0.0.53 CI split shipped with no names, and the maintainer was not told the new job list
- [CI-NEW-BUILDER-RULES-35](CI-NEW-BUILDER-RULES-35.md): Hosted CI failed on v0.0.35: the previous-release check refused the one-commit checkout and the run-name rule refused the Docker check's run name
- [CI-PREFETCH-KEPT-KEY-DIFFERS-SHARD4-76](CI-PREFETCH-KEPT-KEY-DIFFERS-SHARD4-76.md): A check of the kept build analysis fails in one part of the parallel test suite because the analysis key of the same checkout differs between two reads
- [CI-SCHEDULED-SHARD-ONE-RED-72](CI-SCHEDULED-SHARD-ONE-RED-72.md): A scheduled CI run of the v0.0.72-dev7 snapshot failed the first test shard after nearly eleven minutes, while the push run of the same commit passed every job
- [CI-SHARD-ONE-TOOLS-STEP-FAILS-73](CI-SHARD-ONE-TOOLS-STEP-FAILS-73.md): On the push of v0.0.73-dev4 the first test shard of the hosted CI failed in its tools setup step after about four minutes, before any test ran, while the other five shards passed the same step
- [CI-SHARD-TOOLS-SETUP-HANG-61](CI-SHARD-TOOLS-SETUP-HANG-61.md): A CI test shard hung in its tools setup step until the 30-minute job timeout cancelled it
- [CI-SKIPS-UNGUARDED-31](CI-SKIPS-UNGUARDED-31.md): Hosted CI does not fail on skipped tests; JavaScript test coverage unpinned
- [CI-SOURCE-JOB-TIMEOUT-52](CI-SOURCE-JOB-TIMEOUT-52.md): The GitHub source check of v0.0.52 was cancelled at its 25-minute limit: the source-and-dry-run job outgrew it
- [CI-SUITE-TWICE-33](CI-SUITE-TWICE-33.md): Hosted CI runs the full test suite twice per revision
- [CI-TAG-RUN-DUPLICATE-54](CI-TAG-RUN-DUPLICATE-54.md): The release tag push ran the whole CI test suite again on a commit main had already passed
- [CI-TEST-SHARD-ONE-SLOW-53](CI-TEST-SHARD-ONE-SLOW-53.md): The first test shard of the v0.0.53 GitHub run took six times as long as the others
- [CI-TEST-SHARDS-UNBALANCED-73](CI-TEST-SHARDS-UNBALANCED-73.md): The six parallel test suite parts are unbalanced: one part takes three times its earlier time and the slowest runs three times as long as the fastest
- [CI-TOOLS-FROM-NOTHING-BOOTSTRAP-HANG-75](CI-TOOLS-FROM-NOTHING-BOOTSTRAP-HANG-75.md): The release CI job that bootstraps every public tool from nothing hung for its whole 60-minute limit on the v0.0.75 tag
- [CLIP-CAPTION-WALKING-WHILE-IDLE-73](CLIP-CAPTION-WALKING-WHILE-IDLE-73.md): A 10-second test clip captioned as a resident walking shows him standing; he walked in 10 of 65 sampled seconds
- [COMPLETE-GAME-CHECK-MISSES-PRIVATE-IDS-70](COMPLETE-GAME-CHECK-MISSES-PRIVATE-IDS-70.md): The roadmap data's check passed a feature line that named an internal work item; only the gate's test caught it
- [COMPLETE-GAME-SYNC-ERRNO22-74](COMPLETE-GAME-SYNC-ERRNO22-74.md): The feature table's refresh after a register change can fail with an invalid-argument error when two changes are filed at the same time
- [COMPLETENESS-PLAN-TOWN-CELLS-MISSING-68](COMPLETENESS-PLAN-TOWN-CELLS-MISSING-68.md): The plan-time completeness report counts the 61 cells inside the towns' frames and their 556 load doors as missing, which would refuse a release candidate
- [CONTAINER-COUNT-LOOSE-ROOM-PATH-68](CONTAINER-COUNT-LOOSE-ROOM-PATH-68.md): The build's container count report stops on a room it looks for as a loose file, while the image keeps its rooms in the room store
- [DBG-INTERACT-BEING-SAME-ID-FALLBACK-75](DBG-INTERACT-BEING-SAME-ID-FALLBACK-75.md): The debug interaction could take another person or creature of the same kind nearby for the one it was given
- [DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75](DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75.md): The debug interaction judged an object out of reach by the plain use distance while Telekinesis was running
- [DELIVER-SMOKE-SIBLING-MODULE-77](DELIVER-SMOKE-SIBLING-MODULE-77.md): The delivery's boot smoke stops before the emulator starts when the smoke script imports a helper module that the delivery does not copy beside it
- [DELIVERY-JOURNEY-STILLS-GALLERY-REFUSED-77](DELIVERY-JOURNEY-STILLS-GALLERY-REFUSED-77.md): The delivery check keeps its journey stills and clips outside the folders the gallery accepts, so the gallery step refuses every one of them and they never reach the gallery
- [DELIVERY-LEAVES-LINE-UNCLEAN-66](DELIVERY-LEAVES-LINE-UNCLEAN-66.md): A snapshot delivery wrote the cell tracker page into the release line's working copy, so the line's next gate was not clean and could not be published
- [DELIVERY-RERUN-STOPS-ON-OWN-OUTPUT-66](DELIVERY-RERUN-STOPS-ON-OWN-OUTPUT-66.md): A second delivery of a snapshot stopped on what the first one left: its source package folder, then its Pi image, reported as a failed upload although the upload had gone through
- [DEV-LINE-HEAD-UNGATED-AFTER-MERGES-74](DEV-LINE-HEAD-UNGATED-AFTER-MERGES-74.md): Two changes that each passed the gate were merged into the development line, and together they left a native test that no longer linked
- [DIALOGUE-OPENMW-AB-MISSING-67](DIALOGUE-OPENMW-AB-MISSING-67.md): Missing: the A/B of the dialogue against headless OpenMW 0.51 (the same speakers, topics and states give the same answers)
- [DOCS-NEXT-SNAPSHOT-LABEL-72](DOCS-NEXT-SNAPSHOT-LABEL-72.md): Pages and comments of the effect kinds named the next development snapshot (v0.0.72-dev6) as their version while the change ships in v0.0.72-dev5
- [DOCS-PUBLIC-CHAT-QUOTES-56](DOCS-PUBLIC-CHAT-QUOTES-56.md): Public bug pages and code comments carried the maintainer's chat words and swearing
- [DOCS-PUBLIC-PRIVATE-CHANNEL-66](DOCS-PUBLIC-PRIVATE-CHANNEL-66.md): Public register text, code comments and test data named the private channel a report came through
- [DOCS-REGENERATE-ALL-MISSING-67](DOCS-REGENERATE-ALL-MISSING-67.md): A change that touches the bug register leaves several generated documents stale, and the checks find them one at a time: each full test run fails on the next stale page
- [DOCS-TITLE-TO-COME-AFTER-NAMED-73](DOCS-TITLE-TO-COME-AFTER-NAMED-73.md): The main page, roadmap, changelog and snapshot notes said the version's title was still to come after it was decided
- [DOOR-CHECK-DOORWAY-STAGES-68](DOOR-CHECK-DOORWAY-STAGES-68.md): The door check lets the first door of a doorway answer for every door the scripts switch between there: three entrances counted as not usable both ways
- [DOOR-CHECK-NO-SWIM-CASE-68](DOOR-CHECK-NO-SWIM-CASE-68.md): The build's door check has no case for an entrance reached by swimming: the Stahlman's Gorge entrance under the Mortrag Glacier stops the image stage
- [DOOR-ENTRANCE-AUDIT-51](DOOR-ENTRANCE-AUDIT-51.md): Requested: an entrance check in every build: each exterior entrance of the original must have a door that leads into its interior, found from the map, missing ones listed
- [EMU-SESSIONS-SERIAL-DESPITE-SLOTS-74](EMU-SESSIONS-SERIAL-DESPITE-SLOTS-74.md): The development session launcher runs only one scripted emulator session at a time although it has several slots
- [EMU-SLOT-NO-PRIORITY-73](EMU-SLOT-NO-PRIORITY-73.md): A priority gate's boot check waits behind other emulator sessions for a free emulator slot
- [EMULATOR-SESSION-BESIDE-SMOKE-53](EMULATOR-SESSION-BESIDE-SMOKE-53.md): A scripted FS-UAE evidence session ran beside a gate boot smoke (one emulator at a time)
- [ENGINE-O2-STRNCPY-WARNINGS-36](ENGINE-O2-STRNCPY-WARNINGS-36.md): At -O2 the engine build printed four -Wstringop-truncation warnings for bounded strncpy copies
- [ENGINE-SMOKE-PREP-KILLED-52](ENGINE-SMOKE-PREP-KILLED-52.md): The engine smoke's play-copy step is killed on and off: copying the 4 GiB boot disk through the page cache fills its 2 GiB container
- [ENGINE-STRICT-WARNINGS-36](ENGINE-STRICT-WARNINGS-36.md): The engine builds warning-free only under -Wall -Wno-unused; stricter flags show 482 warnings
- [ENGINE-WARNING-ROOM-PREGROW-54](ENGINE-WARNING-ROOM-PREGROW-54.md): RoomPreGrow in chim_room.c compares signed with unsigned and broke the warning-free engine build
- [ENTITY-TRACKER-CELL-CHECK-LAYERS-66](ENTITY-TRACKER-CELL-CHECK-LAYERS-66.md): With the expansions selected, the entity tracker's per-cell loss check is skipped without a word
- [EXEC-DEATH-EVENT-ON-MAP-LOAD-73](EXEC-DEATH-EVENT-ON-MAP-LOAD-73.md): In the first frames after a map loads, before the player has spawned, a test batch reports the player's death
- [EXEC-IN-PLAY-WHILE-DEAD-76](EXEC-IN-PLAY-WHILE-DEAD-76.md): From the player's death ("You have died.") until the death box appears, the test script executor counts the game as in play, so a wait for the game to be loaded or for a map holds over a dead player
- [EXEC-WAITFOR-REPLY-LOST-IN-LOAD-73](EXEC-WAITFOR-REPLY-LOST-IN-LOAD-73.md): A test batch step that waits for the reply of a command which loads a map misses the reply when the load prints more than about 2 KB after it
- [FLY-PLANNER-NO-RISE-OVER-RIM-75](FLY-PLANNER-NO-RISE-OVER-RIM-75.md): The playtest flight finds no route off a roof walled by a rim higher than the player, such as Tel Naga's walkway
- [FLY-PLANNER-NO-SHAFT-CLIMB-75](FLY-PLANNER-NO-SHAFT-CLIMB-75.md): Debug flight cannot climb a narrow vertical shaft (Tel Branora, Therana's Chamber)
- [GALLERY-LINK-FROM-LIVE-FEED-EMPTY-75](GALLERY-LINK-FROM-LIVE-FEED-EMPTY-75.md): The Live Feed's link to a finished run's recording opened the Gallery without finding the run, and the tile showed its version with a doubled v
- [GATE-EMBERS-31](GATE-EMBERS-31.md): Ember commit broke native torch tests and a header format check
- [GATE-HOSTPARITY-TEMP-RACE-33](GATE-HOSTPARITY-TEMP-RACE-33.md): Two gates running at once share the host-parity step's log file, so one gate can report the other's error
- [GATE-NODE-MISSING-31](GATE-NODE-MISSING-31.md): The local gate never runs the inspector JavaScript tests (no Node.js in the Docker images)
- [GATE-NUMPY-PATH-SCRATCH-33](GATE-NUMPY-PATH-SCRATCH-33.md): The gate's NumPy and Pillow import folder lived in a temporary per-session folder, so gates broke once it was removed
- [GATE-PLUMBING-TEST-MISSED-ROOM-ROOF-PATH-76](GATE-PLUMBING-TEST-MISSED-ROOM-ROOF-PATH-76.md): The collision plumbing test refuses the room roof rule's own collision path, which it was not told about
- [GATE-PRE-PHASE-ONE-CORE-SLOW-70](GATE-PRE-PHASE-ONE-CORE-SLOW-70.md): A gate's pre-check phase took 11 minutes on about one core for a commit with about 600 changed register pages (4 minutes for the previous gate), repeating the pre-check that had just passed on the same tree, and no watch flagged it
- [GATE-PRIVACY-NAMES-SWEARING-57](GATE-PRIVACY-NAMES-SWEARING-57.md): The gate checked assistant names only in changed lines, never in file or folder names or the whole tree, and swearing in public text not at all
- [GATE-PRIVACY-SCAN-33](GATE-PRIVACY-SCAN-33.md): The source preflight does not scan file contents for tool or model names and private path prefixes
- [GATE-PRIVATE-ID-IN-CODE-71](GATE-PRIVATE-ID-IN-CODE-71.md): A work-list id that is no register entry passed the gate in a test, a builder comment and a stage message
- [GATE-SHARED-SOURCE-32](GATE-SHARED-SOURCE-32.md): The local gate always tested the main checkout, in one shared folder
- [GATE-SMOKE-IMAGE-REMOVED-54](GATE-SMOKE-IMAGE-REMOVED-54.md): Every gate failed its smoke part: the image it boots lived in an old build run that the automatic Docker cleanup retired
- [GATE-SMOKE-NO-REMOTE-CONTROL-60](GATE-SMOKE-NO-REMOTE-CONTROL-60.md): Gate boot smokes sometimes fail with no remote control after boot
- [GATE-SOURCE-RACE-33](GATE-SOURCE-RACE-33.md): The local gate copies the working tree after its clean check, so edits during the copy reach the tested source
- [GATE-STAGES-DIRTY-WORKTREE-54](GATE-STAGES-DIRTY-WORKTREE-54.md): A gate copies the worktree as it is when it starts, not the commit it was launched for
- [GATE-SUITE-WRITABLE-32](GATE-SUITE-WRITABLE-32.md): The test suite needs a writable source copy and an executable /tmp; the documented command does not say so
- [GATE-UNEXPECTED-SKIPS-ROOF-ESCORT-76](GATE-UNEXPECTED-SKIPS-ROOF-ESCORT-76.md): Three gate tests are skipped unexpectedly because the game data and the room export they read are not there
- [GYM-HELP-READ-AS-FIXED-KEY-74](GYM-HELP-READ-AS-FIXED-KEY-74.md): The stats gym's help line for the seed read as a fixed key hint to the test that keeps fixed key letters out of the game's texts
- [GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74](GYM-SECURITY-BOTH-IMPOSSIBLE-LOGGED-FAIL-74.md): The stats gym's combined lock and trap workout logs a pick try with no chance as a failure instead of impossible, except on a fresh pick
- [GYM-TOUR-LOG-NOT-KEPT-74](GYM-TOUR-LOG-NOT-KEPT-74.md): The gym tours' runs lose the gym log the reference check reads, and pass on their script steps alone
- [HAIR-CHECK-BLIND-TO-HAIR-TEXTURE-77](HAIR-CHECK-BLIND-TO-HAIR-TEXTURE-77.md): The hair check counts hair coverage only, so a character whose hair carries the wrong texture still passes it
- [HARNESS-NEWGAME-BOX-STALL-54](HARNESS-NEWGAME-BOX-STALL-54.md): An FS-UAE session stalled at the Start a new game box before any map load: the probe sent its key on a fixed delay
- [HORS-AFTER-HALLOWEEN-STAYS-ARENA-58](HORS-AFTER-HALLOWEEN-STAYS-ARENA-58.md): dbg aw hors after the Halloween scene no longer crashes on the v0.0.58-dev5 image but leaves the player in the Arena Pit instead of Seyda Neen
- [INTAKE-LEAVES-FEATURE-SYNC-FAILING-76](INTAKE-LEAVES-FEATURE-SYNC-FAILING-76.md): Filing a fault against a hand-kept feature that plays as the original leaves the feature pages failing their check until the feature is moved back by hand
- [JOURNEY-AIM-RETRY-YAW-66](JOURNEY-AIM-RETRY-YAW-66.md): The gameplay journey aimed at a door from an eye position that had changed: its thirteen retries ran round the wrong direction
- [JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72](JOURNEY-AUTOSAVE-HELD-BY-FIGHT-FAILS-72.md): The opening journey test fails its autosave check when a fight on arrival in Seyda Neen holds the autosave
- [JOURNEY-CLIP-AUDIO-ENDS-EARLY-77](JOURNEY-CLIP-AUDIO-ENDS-EARLY-77.md): A recorded journey clip's sound stops about 16 seconds before its picture ends
- [JOURNEY-CONTAINERS-SHIP-REFS-WRONG-69](JOURNEY-CONTAINERS-SHIP-REFS-WRONG-69.md): The containers journey names the prison ship's shell and an empty crate as the travel lantern and the bottle it checks, so its first step cannot aim at them
- [JOURNEY-CRAB-WALK-POINT-AT-TABLE-EDGE-68](JOURNEY-CRAB-WALK-POINT-AT-TABLE-EDGE-68.md): In the opening journey, the walk to the crab meat in the census office's back room can stop against the table just outside the walk's reach, so the journey stops in its second step
- [JOURNEY-DOCK-NOCLIP-UNSTUCK-RACE-68](JOURNEY-DOCK-NOCLIP-UNSTUCK-RACE-68.md): In the opening journey's walk to the plank, the player is often moved out of a solid to the town start when the walk switches flying off, and the end-of-opening map and journal messages then show on the pier
- [JOURNEY-DOOR-USE-GOES-TO-ACTOR-66](JOURNEY-DOOR-USE-GOES-TO-ACTOR-66.md): The opening journey's use key at the census street door went to the body of the guard killed a step before, or to a message box still showing, and the step then waited for a load it had never asked for
- [JOURNEY-JUDGE-ACCEPTS-BLANK-ANSWERS-77](JOURNEY-JUDGE-ACCEPTS-BLANK-ANSWERS-77.md): The opening journey's judge can pass a step whose state answer is blank or whose stolen-goods answer is missing or incomplete
- [JOURNEY-JUDGE-PASSES-MISSING-PART-77](JOURNEY-JUDGE-PASSES-MISSING-PART-77.md): The opening journey's judge can pass a split log with a part's markers or result line missing
- [JOURNEY-PART-B-SAVE-NOT-CARRIED-66](JOURNEY-PART-B-SAVE-NOT-CARRIED-66.md): The gameplay journey's second part never loaded the first part's save: the save was written where the session does not carry it
- [JOURNEY-SHOT-LINE-WITHOUT-CAPTURE-77](JOURNEY-SHOT-LINE-WITHOUT-CAPTURE-77.md): The test sessions log a screenshot as taken even when the capture failed and no picture was written
- [JOURNEY-STEP1-FLIGHT-NOCLIP-TOGGLE-68](JOURNEY-STEP1-FLIGHT-NOCLIP-TOGGLE-68.md): The opening journey's first step reaches the pier only about half the time: its free-flight switch is a toggle and sometimes turns the mode off
- [JOURNEY-STEP6-VICTIM-NEAREST-66](JOURNEY-STEP6-VICTIM-NEAREST-66.md): The opening journey's step 6 killed the nearest resident, which could be the guard by the census office's street door, whose body then took the use key instead of the door
- [JOURNEY-STEP7-FIGHT-UNREACHABLE-66](JOURNEY-STEP7-FIGHT-UNREACHABLE-66.md): The gameplay journey fight in step 7 took no health: the nearest resident was inside the census office, could not reach the player and fled
- [JOURNEY-STEP7-FIGHTER-NEAREST-66](JOURNEY-STEP7-FIGHTER-NEAREST-66.md): The opening journey's step 7 fights the nearest resident, which can be Fargoth, who fights unarmed, so the health may stay as it was
- [JOURNEY-WALK-DIALOGUE-DESYNC-66](JOURNEY-WALK-DIALOGUE-DESYNC-66.md): The gameplay journey lost its way in the census office: its key presses talked to the clerk and chose Persuasion instead of taking the papers, and every later step ran in that window
- [KIT-CI-JOBS-SPLIT-53](KIT-CI-JOBS-SPLIT-53.md): The release kit did not know the split CI workflow: its job check refused it and its publisher waited for the old job names
- [KIT-ROAD-CHECK-NO-TESTS-73](KIT-ROAD-CHECK-NO-TESTS-73.md): The release kit's roadmap check reported the proof test files as missing
- [LADDER-CONSOLE-ANSWER-CASE-75](LADDER-CONSOLE-ANSWER-CASE-75.md): The main quest ladder's Woad stage expects the effect read with a capitalised command name, which the console never prints, so a real run fails there
- [LINUX-VALID-02](LINUX-VALID-02.md): Linux test fixtures failed to link (missing stubs)
- [LOOKBOOK-JOURNEY-PAGE-NEVER-JUDGED-68](LOOKBOOK-JOURNEY-PAGE-NEVER-JUDGED-68.md): The look book's journey page is not judged on the delivered development images, and the result still reads as a full pass
- [LOOKBOOK-NO-COLOUR-CHECK-68](LOOKBOOK-NO-COLOUR-CHECK-68.md): The look book checks only numbers on its pages, so a palette change that alters the colours of every confirmed look cannot fail any page
- [MACRO-LIBRARY-REFUSES-DEV3-LINE-76](MACRO-LIBRARY-REFUSES-DEV3-LINE-76.md): The macro library check refuses five entries of the current line: each lacks a browser title row, one also takes an undeclared shortcut
- [MACRO-NPCATTACK-LIMIT-BELOW-FLOOR-74](MACRO-NPCATTACK-LIMIT-BELOW-FLOOR-74.md): Several actor-health test macros fail on their own steps: a fight length the engine refuses, a target out of sight, a fight too long to win
- [MACRO-SMOKE-IN-PLAY-COLON-SPLIT-74](MACRO-SMOKE-IN-PLAY-COLON-SPLIT-74.md): The in-play smoke macro waits for a console line that is printed with an extra space, so it always times out
- [MAP-CROSSING-FALSE-ALARMS-77](MAP-CROSSING-FALSE-ALARMS-77.md): The map's crossing check flags bridges and overhead walkways on drawn routes, and an unchanged save looks refused
- [MWAD-NAME-CLASH-66](MWAD-NAME-CLASH-66.md): tools/mwad.py has the name of the src/mwad package and hides it for any process with tools before src
- [MWAD-TEXT-WRITER-LF-35](MWAD-TEXT-WRITER-LF-35.md): Some JSON and text writers do not pin LF and UTF-8
- [NEXT-DEV-BUILD-WAITS-PREVIOUS-KIT-74](NEXT-DEV-BUILD-WAITS-PREVIOUS-KIT-74.md): A development build cannot start until the previous snapshot's release kit has been checked
- [NOTES-MOURNHOLD-WAY-STALE-67](NOTES-MOURNHOLD-WAY-STALE-67.md): The development notes of v0.0.67 said the way to Mournhold was not in the build, while the trip to Mournhold and back already worked
- [OPENING-SWEEP-BEFORE-STAMP-69](OPENING-SWEEP-BEFORE-STAMP-69.md): The image step's opening item check read the prison ship's room maps before their room numbers were written and stopped the build on 79 items the game can take
- [OPS-GATE-UNLISTED-TESTS-36](OPS-GATE-UNLISTED-TESTS-36.md): The gate runs only the tests listed in the public file list, and nothing checked that every test file is listed
- [PI-STICK-PUSH-HUNG-NO-DEADLINE-74](PI-STICK-PUSH-HUNG-NO-DEADLINE-74.md): A stalled copy of the playtest image to the Pi test machine ran for two hours with no time limit
- [PLACE-ROWS-MAP-ORIGIN-75](PLACE-ROWS-MAP-ORIGIN-75.md): Exterior place rows of several main quest macros and tests give local positions that do not match their map's origin
- [PLACE-ROWS-VIVEC-CELL-FRAME-75](PLACE-ROWS-VIVEC-CELL-FRAME-75.md): Six exterior place rows on Vivec's map give their local position in the cell's own frame instead of the map's
- [PLAYTEST-SHIPPED-WITHOUT-SMOKE-36](PLAYTEST-SHIPPED-WITHOUT-SMOKE-36.md): The v0.0.36-dev3 private playtest package was published with an engine that dies on every map load: no ship step or gate booted it
- [PREGATE-C-CHECK-PARTIAL-73](PREGATE-C-CHECK-PARTIAL-73.md): The quick check before a full test run skips engine files past the first forty and never compiles the native test programs
- [PREGATE-GLOBAL-SHADOW-58](PREGATE-GLOBAL-SHADOW-58.md): Pregate C check misses global shadowing; the engine build fails on it
- [PREGATE-MISSES-MEMORY-FIGURES-PIN-73](PREGATE-MISSES-MEMORY-FIGURES-PIN-73.md): The quick pre-gate check passes while the full gate then fails on build memory figures older than the previous release; after a release built from cached results, every gate of the next version waits for that release's from-scratch build
- [PREGATE-MISSES-PRESCAN-WHITESPACE-78](PREGATE-MISSES-PRESCAN-WHITESPACE-78.md): The pre-check passes a change whose changed files hold trailing whitespace on untouched lines; the gate's first scan then fails it
- [PREGATE-NEW-SKIP-NOT-CHECKED-70](PREGATE-NEW-SKIP-NOT-CHECKED-70.md): A new test that skips in the gate fails the test run only after the whole suite has run: the quick pre-check does not look at new skips
- [PREGATE-SYNTAX-SKIP-SILENT-57](PREGATE-SYNTAX-SKIP-SILENT-57.md): The pre-gate C syntax check skipped itself without failing on worktrees in the per-version folder layout
- [PREGATE-WORDING-ERRORS-HIDDEN-68](PREGATE-WORDING-ERRORS-HIDDEN-68.md): The pregate's public wording step refused a gate with four test errors and printed no error text; the same tests passed on a rerun
- [PUBLIC-GUARD-SPELLS-TOOL-NAMES-67](PUBLIC-GUARD-SPELLS-TOOL-NAMES-67.md): The public privacy check spells the private words it refuses, split in pieces, in its own code
- [PUBLIC-PROGRESS-SNAPSHOT-STALE-68](PUBLIC-PROGRESS-SNAPSHOT-STALE-68.md): The public progress tracker still counts Solstheim's land as not in the game, while the build's own tracker counts all of it as built
- [QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75](QUEST-CHART-TELEPORT-RUNS-SHOWN-PASSED-75.md): The main quest chart shows steps as passed in play whose recorded runs teleported for part of the way
- [QUEST-LADDER-MAP-IDS-NOT-SHIPPED-74](QUEST-LADDER-MAP-IDS-NOT-SHIPPED-74.md): The main quest's scripted playthrough checks six Vivec rooms by map names the image does not ship
- [QUEST-LADDER-PASSES-HELPED-RUN-79](QUEST-LADDER-PASSES-HELPED-RUN-79.md): The quest judge credits a run with help switched on outside its script, and a kept save by checks made before its load
- [QUEST-VERDICT-CAST-EFFECT-UNREAD-76](QUEST-VERDICT-CAST-EFFECT-UNREAD-76.md): The main quest ladder holds eight casts as played from the item's use line and the place, without reading the spell's effect
- [QUEST-VERDICT-FIGHT-KILLER-UNREAD-76](QUEST-VERDICT-FIGHT-KILLER-UNREAD-76.md): The main quest ladder holds a fight stage as fought when the foe was engaged and read dead after, without reading who dealt the death
- [README-REST-LEVELUP-CONDITIONS-68](README-REST-LEVELUP-CONDITIONS-68.md): The front page states the level-up on resting and the attacks on a rest as if they always happen, without their conditions
- [RECALL-WATCH-NO-BEAT-DURING-SCAN-75](RECALL-WATCH-NO-BEAT-DURING-SCAN-75.md): The local search index stops reporting that it is alive while it rescans, so a long rescan reads as a stopped index
- [RECORDED-SAMPLE-RUN-BY-ITS-STEPS-74](RECORDED-SAMPLE-RUN-BY-ITS-STEPS-74.md): The macro library runs a recorded macro whose recording holds no save by its own steps, which the recorder refuses without a save
- [RECORDER-CHECKPOINT-ITEMS-TOTAL-ONLY-75](RECORDER-CHECKPOINT-ITEMS-TOTAL-ONLY-75.md): A recorded macro's checkpoint compared only the total count of carried items, so a different inventory of the same size passed
- [REGISTER-FIXED-STEP-STALE-PAGES-68](REGISTER-FIXED-STEP-STALE-PAGES-68.md): Recording a fix in both trackers wrote the work list but refused the bug register while another job was writing the register at the same moment
- [REGISTER-INTAKE-QUEUE-HOUR-LONG-76](REGISTER-INTAKE-QUEUE-HOUR-LONG-76.md): Tracker writes queue for about an hour when several writers file at once, because each write holds the register for several minutes
- [REGISTER-WRITE-EINVAL-67](REGISTER-WRITE-EINVAL-67.md): The register tool stops now and then with "Invalid argument" while it writes docs/BUGS.md, after it has already saved the entry
- [REGRESSION-GUARD-MISSING-67](REGRESSION-GUARD-MISSING-67.md): Things the maintainer had confirmed working in play come back broken in later builds: no check kept them proven after their fix
- [RELEASE-CHECK-NOTES-LATE-66](RELEASE-CHECK-NOTES-LATE-66.md): The release check of the notes' core-use claims ran only when the snapshot package was made, after the build and its play tests, and read a sentence about allowed workers as a claim
- [RELEASE-CONNECT-STEP-SKIPPED-53](RELEASE-CONNECT-STEP-SKIPPED-53.md): After v0.0.52 and v0.0.53 were published the release's connect-it-fully step was skipped: the pinned previous release and the size baseline stayed at v0.0.51
- [RELEASE-EARLY-CORES-CLAIM-MISREAD-68](RELEASE-EARLY-CORES-CLAIM-MISREAD-68.md): The release notes check took a known-fault line about idle cores for a claim of full core use, and only the gate ran it
- [RELEASE-GATE-COMPLETENESS-LOST-67](RELEASE-GATE-COMPLETENESS-LOST-67.md): The release check passes with rooms of a shipped expansion missing and without checking the expansions' doors
- [RELEASE-INCLUSION-CHECK-LATE-48](RELEASE-INCLUSION-CHECK-LATE-48.md): The release guard does not check the CHIM inclusion ledger: the v0.0.48 kit stopped in its source step after the guard and the full suite had passed
- [RELEASE-KIT-NO-REPAIR-MODE-35](RELEASE-KIT-NO-REPAIR-MODE-35.md): The release kit has no repair mode for a commit already pushed
- [RELEASE-KIT-PUSH-BEFORE-CI-45](RELEASE-KIT-PUSH-BEFORE-CI-45.md): The release kit pushes to main before CI has passed
- [RELEASE-KIT-RETRY-REUSES-CI-45](RELEASE-KIT-RETRY-REUSES-CI-45.md): A kit retry after a CI failure reads the same failed run again
- [RELEASE-LAVA-IMAGE-ALLOWLIST-38](RELEASE-LAVA-IMAGE-ALLOWLIST-38.md): Lava documentation images were listed without image-type approval
- [RELEASE-LIST-MISSING-ROUTE-WALK-TEST-76](RELEASE-LIST-MISSING-ROUTE-WALK-TEST-76.md): A new route test is missing from the release file list, so the release file test fails
- [RELEASE-PATCH-SIZE-33](RELEASE-PATCH-SIZE-33.md): The release preflight refuses the whitespace baseline of v0.0.33-dev1 as oversized text
- [RELEASE-PATCH-TARGET-VERSION-39](RELEASE-PATCH-TARGET-VERSION-39.md): RC1 publication baseline lacks its target version
- [RELEASE-PREFLIGHT-FAILWATCH-SCAN-BUSY-72](RELEASE-PREFLIGHT-FAILWATCH-SCAN-BUSY-72.md): The release pre-check stops a release when a failure watcher scan happens to run at the same moment
- [RELEASE-TEST-GIT-WORKTREE-LINK-76](RELEASE-TEST-GIT-WORKTREE-LINK-76.md): The release file test fails in a linked checkout whose git link uses a Windows drive path when it runs on Linux
- [REMOTE-SCREEN-HIDES-BOX-OVER-WINDOW-72](REMOTE-SCREEN-HIDES-BOX-OVER-WINDOW-72.md): The test state's screen value names the inventory or talk window under a message box instead of the box, so a test step that waits for or answers a box does not see a box raised over a window
- [ROAD-POINT-CHECK-RULE-DIFFERS-78](ROAD-POINT-CHECK-RULE-DIFFERS-78.md): The road point check and the game disagree on when a walked point counts as reached: four points on steep ground are refused by the check and accepted by the game
- [ROOM-SCENE-TRACES-HULL-NOT-TABLE-76](ROOM-SCENE-TRACES-HULL-NOT-TABLE-76.md): Route tests judge a walk on a tilted room model by its rotated hull, where the game itself uses the model's piece table
- [ROOM-TRACE-VISIT-GUARD-48](ROOM-TRACE-VISIT-GUARD-48.md): Long downward traces on the Hall of Processing's collision raise the trace visit guard (Cyclic or excessive collision tree)
- [ROUTE-PREFLIGHT-OWN-PROOFS-STOP-67](ROUTE-PREFLIGHT-OWN-PROOFS-STOP-67.md): The release route's final preflight stops on the proof sessions of its own release image
- [SERIAL-RUN-METER-FALSE-PASS-77](SERIAL-RUN-METER-FALSE-PASS-77.md): The serial regression runner reported a pass when the frame timing readings of one run contradicted each other between polls
- [SESSION-AIM-STALE-FACE-POINT-70](SESSION-AIM-STALE-FACE-POINT-70.md): A test session's aim step turns to the point of an earlier face step after the script has moved the view or the player elsewhere
- [SESSION-BATCH-SKIPPED-STEP-FAILS-79](SESSION-BATCH-SKIPPED-STEP-FAILS-79.md): A test session fails when a batch holds an if block whose condition is false, because the steps it leaves out are judged as not completed
- [SESSION-CLIP-MUSIC-CRACKLE-68](SESSION-CLIP-MUSIC-CRACKLE-68.md): The music crackles in one of two emulator session recordings made in the same session
- [SESSION-CLIP-UNPLAYABLE-ON-STALL-67](SESSION-CLIP-UNPLAYABLE-ON-STALL-67.md): The screen recording of an emulator session that stalls cannot be opened: the recorder is cut off before it writes the index of the MP4 file, so the clip of the session that showed the stall is lost
- [SESSION-END-CLOCK-CHECK-ACCEPTS-EMPTY-OR-BACKWARD-77](SESSION-END-CLOCK-CHECK-ACCEPTS-EMPTY-OR-BACKWARD-77.md): The emulator test run's end check passed when its first clock reading was empty or when the clock went backwards
- [SESSION-ENGINE-NOT-A-FILE-67](SESSION-ENGINE-NOT-A-FILE-67.md): An emulator session given an engine path that is not a file runs the image with no engine and waits 320 s for the remote control, instead of refusing at once
- [SESSION-GALLERY-MAP-CHIM-ONLY-74](SESSION-GALLERY-MAP-CHIM-ONLY-74.md): The emulator session runner lists stills taken in a test room under the session's start map
- [SESSION-MENU-ROWS-COUNTED-79](SESSION-MENU-ROWS-COUNTED-79.md): Four test sessions opened Options where they meant Load Game after the pause menu gained an Extras row
- [SESSION-MINIWIND-START-STOPS-IN-CHARGEN-72](SESSION-MINIWIND-START-STOPS-IN-CHARGEN-72.md): A scripted emulator session on a MiniWind playtest build stops in the quick character creation's birthsign window, so the build's own setup line never runs
- [SESSION-PASS-DEAD-ENGINE-57](SESSION-PASS-DEAD-ENGINE-57.md): The scripted test session reported PASS while the engine had crashed
- [SESSION-SAME-JOB-NAME-CLASH-68](SESSION-SAME-JOB-NAME-CLASH-68.md): A second emulator session with the same job name fails to start on the container name, and its journey reports every check failed
- [SESSION-SAVES-IN-RUN-FOLDER-SILENT-74](SESSION-SAVES-IN-RUN-FOLDER-SILENT-74.md): An emulator session given an earlier session's output folder as its starting saves loads no save, says nothing, and fails five minutes later when the load never happens
- [SESSION-SLOT-HELD-WHILE-WAITING-68](SESSION-SLOT-HELD-WHILE-WAITING-68.md): A test session that waits for another emulator run holds an emulator slot meanwhile, and a gate's smoke waits for it
- [SESSION-STALL-CENSUS-QUICKSTART-58](SESSION-STALL-CENSUS-QUICKSTART-58.md): On the v0.0.58-dev6 image a session that quick-starts into the Census and Excise Office at 135 172 64 stalls before its first still: the runner reports game stalled with the game clock frozen at 23.23 s
- [SESSION-STALL-EMPTY-STATE-READ-67](SESSION-STALL-EMPTY-STATE-READ-67.md): A scripted test session ends as a game stall when one read of the game's state comes back empty, although the game runs on
- [SESSION-WAIT-FRACTION-KILLS-RUN-74](SESSION-WAIT-FRACTION-KILLS-RUN-74.md): The emulator session runner accepts a fractional wait, then stops at it mid-run and still reports success
- [SESSION-WAITFOR-SCREEN-STALE-STATE-75](SESSION-WAITFOR-SCREEN-STALE-STATE-75.md): A scripted session's wait for the game screen can pass on a state written before its last key press
- [SESSION-WAYPOINT-SAVE-LOST-NO-SAVES-OUT-74](SESSION-WAYPOINT-SAVE-LOST-NO-SAVES-OUT-74.md): A scripted emulator session that writes a waypoint save can end without keeping it
- [SMOKE-DELIVERY-OLD-COPY-58](SMOKE-DELIVERY-OLD-COPY-58.md): The playtest delivery ran an old copy of the boot smoke: the v0.0.58 release smoke failed four times on a working image
- [SMOKE-END-CONSOLE-TOGGLE-OUTSIDE-PLAY-64](SMOKE-END-CONSOLE-TOGGLE-OUTSIDE-PLAY-64.md): A scripted session whose last step closes the console is judged as ended outside play while the game is in play
- [SMOKE-FORCED-ERROR-LINES-FAIL-RUN-74](SMOKE-FORCED-ERROR-LINES-FAIL-RUN-74.md): A session that forces an error with a test aid (dbg loadfail, dbg hosterror, dbg mempurge test) fails on that error's own console line, though the forced error is counted apart and the game recovered
- [SMOKE-IDE-TRACE-LOG-63](SMOKE-IDE-TRACE-LOG-63.md): The gate smoke runs the emulator with its IDE trace log on, about 41 MB per two-minute run
- [SMOKE-INPLAY-UNSAMPLED-63](SMOKE-INPLAY-UNSAMPLED-63.md): The boot smoke never examines a stop where the game does not get into play after a load
- [SMOKE-KEY-DURING-LOGO-52](SMOKE-KEY-DURING-LOGO-52.md): The engine smoke can type its console command while the logo is still up: the m of map is the logo s not-now key for the extra Fast RAM, so the start runs without the CHIM cache and the 32 MB zone check fails falsely
- [SMOKE-M-KEY-SKIPS-CHIM-CACHE-57](SMOKE-M-KEY-SKIPS-CHIM-CACHE-57.md): The gate's boot smoke sometimes fails with the CHIM zone full: an M typed while the startup memory notice shows turns the CHIM cache off for that start
- [SMOKE-MUSIC-REREAD-FLAKY-57](SMOKE-MUSIC-REREAD-FLAKY-57.md): The boot smoke's music check fails now and then: music is not read again after dbg music on (reads 35 -> 35), a rerun passes
- [SMOKE-NETSTAT-READING-NEVER-READ-71](SMOKE-NETSTAT-READING-NEVER-READ-71.md): The smoke check's frame-message reading is never read: it looks for lines the game no longer prints, so a frame message over its room would pass
- [SMOKE-PASSES-WITHOUT-MAP-36](SMOKE-PASSES-WITHOUT-MAP-36.md): The engine boot smoke passed while its first map ran under the title menu: a loaded server was taken for a played map
- [SMOKE-PROBE-ARRIVAL-LOAD-NOT-STARTED-64](SMOKE-PROBE-ARRIVAL-LOAD-NOT-STARTED-64.md): The session probe reports a MiniWind as never started while the preset's own arrival step is loading a room, and runs none of the session script
- [SMOKE-SEYDA-AGAIN-NOT-IN-PLAY-58](SMOKE-SEYDA-AGAIN-NOT-IN-PLAY-58.md): The boot smoke failed once with 'seyda again (before load 3 of 3) is not in play'; the rerun on the same commit passed
- [SMOKE-STALL-LABEL-INFERRED-60](SMOKE-STALL-LABEL-INFERRED-60.md): The boot smoke names a stop an emulator disk stall without checking the pending disk request
- [SMOKE-STANCE-SAMPLE-CATCHES-BLOW-75](SMOKE-STANCE-SAMPLE-CATCHES-BLOW-75.md): The smoke test's stance check can sample the end of the blow instead of the crouched walk
- [SMOKE-TALK-BOX-BLOCKS-REMOTE-57](SMOKE-TALK-BOX-BLOCKS-REMOTE-57.md): The boot smoke failed with a talk box (Yes?) open in Seyda Neen right after the load: the remote commands went unanswered and the music check read nothing
- [SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71](SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71.md): The boot smoke failed at its first open-country stop because a fight that creatures started on arrival held the map change's autosave
- [SMOKE-WILD-STOP-IN-TOWN-71](SMOKE-WILD-STOP-IN-TOWN-71.md): The smoke check's wild stop lands in the Seyda Neen town map and counts every creature of that map, so it passes while the wild has no creatures near the player
- [STALL-PROBE-NAME-BPTR-66](STALL-PROBE-NAME-BPTR-66.md): The stall examination showed no file name for a stuck open, lock or delete: it read the name at the raw BCPL pointer instead of the pointer times 4
- [STALL-PROBE-PROMPT-LOG-LINE-66](STALL-PROBE-PROMPT-LOG-LINE-66.md): The stall examination missed the debugger's prompt when an emulator log line followed it on the same line, never resumed the emulator, and the paused session read as a stop of the game
- [STALL-PROBE-RUNNING-GAME-66](STALL-PROBE-RUNNING-GAME-66.md): The stall examination read a running game as a missing task or as waiting on a file reply: it walked only the ready and waiting task lists and took the wait mask of a task that was not waiting
- [START-LINES-NOT-IN-SESSION-LOG-72](START-LINES-NOT-IN-SESSION-LOG-72.md): The start-up console lines (the grown game heap's size, the boot hunk line) are missing from the test session's console log
- [SUITE-NUMPY-MODULE-CRASH-SIGSEGV-75](SUITE-NUMPY-MODULE-CRASH-SIGSEGV-75.md): A test module of the suite crashed once while working out a map picture
- [SWEEP-DOORS-UNLINKED-MINIWIND-UNIT-72](SWEEP-DOORS-UNLINKED-MINIWIND-UNIT-72.md): The in-play sweep on a MiniWind effects test unit, which has no rooms, reports every one of Balmora's 70 doors as a door without a link and ends with a failing result
- [TEST-ACTOR-GROUND-SLICED-POOL-LOAD-67](TEST-ACTOR-GROUND-SLICED-POOL-LOAD-67.md): The actor ground fit identity test stopped once with a broken process pool while other test runs and gates loaded the machine; it passed when run again alone
- [TEST-ACTOR-LIBRARY-OFF-PLAN-48](TEST-ACTOR-LIBRARY-OFF-PLAN-48.md): test_actor_library StageTests.test_on_by_default_off_selectable fails on the interiors line: the actor-library stage stays in the plan with --chim-actor-table off
- [TEST-BUG-TRACKER-STALLS-ON-MOUNT-69](TEST-BUG-TRACKER-STALLS-ON-MOUNT-69.md): The bug tracker test module stalls when run on a bind-mounted checkout outside the gate
- [TEST-BUILD-PROFILE-WRAPPER-TIMING-UNDER-LOAD-76](TEST-BUILD-PROFILE-WRAPPER-TIMING-UNDER-LOAD-76.md): A build profile test fails on a busy machine: its wall-clock limit of half a second is exceeded under load
- [TEST-BUILD-STALL-STARTUP-TIMING-67](TEST-BUILD-STALL-STARTUP-TIMING-67.md): The build stall test of a startup watch (test_a_watch_started_before_the_run_name_writes_once_it_has_one) failed once in a gate on a busy machine: it allows the watch 0.2 s to write
- [TEST-CENSUS-CONTRACTS-40](TEST-CENSUS-CONTRACTS-40.md): Three quick-character expected failures lack reconciled contracts
- [TEST-CHIM-BIG-FRAME-TIMEOUT-33](TEST-CHIM-BIG-FRAME-TIMEOUT-33.md): The Balmora-sized CHIM world test times out on a loaded machine
- [TEST-CHIMPORT-POOL-COPY-REUSE-48](TEST-CHIMPORT-POOL-COPY-REUSE-48.md): test_chimport_pool test_copy_mode_reuses_by_verified_copy fails on the interiors branch head
- [TEST-CONSOLE-FILE-POLL-SLOW-73](TEST-CONSOLE-FILE-POLL-SLOW-73.md): Test sessions send console commands through a file the game looks for twice a second, one command at a time, so each step waits about a second or more
- [TEST-COST-ORDER-LOAD-33](TEST-COST-ORDER-LOAD-33.md): The scheduler cost-order test fails on a fully loaded machine (start times compared within a fraction of a second)
- [TEST-EARLY-READS-TOWN-RACE-72](TEST-EARLY-READS-TOWN-RACE-72.md): A builder test of the actor library's early start fails when the town stage that runs in the build finishes before the reused one
- [TEST-EARLY-READS-TOWN-RUNS-FLAKY-72](TEST-EARLY-READS-TOWN-RUNS-FLAKY-72.md): The early-reads scheduler test (a town that runs in this build keeps the library waiting) failed once in a gate on a busy machine: the library's step record named early copies of both towns, while the same commit passed the test in the gate before
- [TEST-ENV-LEAK-HULL-33](TEST-ENV-LEAK-HULL-33.md): A sequential run of the suite fails the CHIM unit fingerprint test: an earlier in-process test leaves AMIWIND_MODEL_HULL set
- [TEST-FACT-ROWS-WAITING-51](TEST-FACT-ROWS-WAITING-51.md): The register's page test did not know the optional Waiting on and Deferred fact rows: the first bug page with a waiting reason failed the gate
- [TEST-FAILURE-CLIP-DRYRUN-UNDER-LOAD-77](TEST-FAILURE-CLIP-DRYRUN-UNDER-LOAD-77.md): The failure-clip probe's dry run test counts fixed waits that run out on a loaded machine
- [TEST-FIXTURE-GIT-ENV-LEAK-72](TEST-FIXTURE-GIT-ENV-LEAK-72.md): A release test's scratch repository inherits the caller's git environment and can re-initialise the caller's repository
- [TEST-GODMODE-UNLISTED-36](TEST-GODMODE-UNLISTED-36.md): The dbg godmode test was never run by the gate (missing from the public file list) and its escape check failed
- [TEST-HEAP-WATCHER-UNDER-LOAD-66](TEST-HEAP-WATCHER-UNDER-LOAD-66.md): The heap watcher native test failed in a full gate run and passed when run alone
- [TEST-MWAD-MODULE-SHADOW-48](TEST-MWAD-MODULE-SHADOW-48.md): test_room_late_passes fails to import when test_optimize_world_maps runs before it in the same process: tools/mwad.py hides the mwad package
- [TEST-NATIVE-STALE-IMPORT-33](TEST-NATIVE-STALE-IMPORT-33.md): Native engine tests run alone generate their version headers with the builder image's old tools copy
- [TEST-NATIVE-TMPDIR-32](TEST-NATIVE-TMPDIR-32.md): A native test overflows a 64-byte name buffer when the temp path is long
- [TEST-PARALLEL-ORDER-FLAKY-36](TEST-PARALLEL-ORDER-FLAKY-36.md): test_processes_keep_order_and_limit_nested_threads is timing-sensitive and fails now and then
- [TEST-PARALLEL-ORDER-LOAD-33](TEST-PARALLEL-ORDER-LOAD-33.md): The process-pool order test fails on a fully loaded machine (one worker process takes every item)
- [TEST-PARALLEL-SHARE-TIMING-36](TEST-PARALLEL-SHARE-TIMING-36.md): The fair-share scheduler test watched the freed budget for a fixed 4 s and failed on a loaded machine
- [TEST-POOL-LIVE-GROWTH-FLAKY-64](TEST-POOL-LIVE-GROWTH-FLAKY-64.md): The pool live growth test fails once in a full suite run while the machine is busy and passes when run alone
- [TEST-POOL-LONGEST-FIRST-LOAD-66](TEST-POOL-LONGEST-FIRST-LOAD-66.md): The pool test of longest-first ordering failed once in a gate run while two other gates shared the machine, and passes when run alone
- [TEST-POOL-QUEUE-REFILL-TIMING-64](TEST-POOL-QUEUE-REFILL-TIMING-64.md): The pool queue refill test (test_longest_first) failed once in a gate on a busy machine and passed on the rerun of the same commit
- [TEST-POOL-QUEUE-REFILL-TIMING-68](TEST-POOL-QUEUE-REFILL-TIMING-68.md): The pool queue test that checks the longest units start first fails now and then on a loaded machine
- [TEST-POOL-RESUME-SHELL-CONTAINER-58](TEST-POOL-RESUME-SHELL-CONTAINER-58.md): A stage-key test fails when run on its own in the shell container: a pool-mode resume reuses the scene-chain stage it should rerun
- [TEST-POOL-SCENE-RESUME-ENV-64](TEST-POOL-SCENE-RESUME-ENV-64.md): A stage-key test fails when run directly in the shell container but passes in the gate
- [TEST-PORT-01](TEST-PORT-01.md): Focused tests depended on repo root and Windows UTF-8 mode
- [TEST-PORTABILITY-01](TEST-PORTABILITY-01.md): Pre-release test fixtures assumed host features and links
- [TEST-PROFILE-OVERHEAD-SAMPLES-36](TEST-PROFILE-OVERHEAD-SAMPLES-36.md): The profiler overhead test sampled for a fixed 2 s and got too few samples on a loaded machine
- [TEST-PROFILE-SECTION-CPU-32](TEST-PROFILE-SECTION-CPU-32.md): The build profile section test fails on a loaded machine (CPU time read in clock ticks)
- [TEST-PROFILE-STAGE-WALL-32](TEST-PROFILE-STAGE-WALL-32.md): The build profile stage test needs an idle machine (wall time compared with CPU time)
- [TEST-PROFILE-TIMELINE-BOUND-33](TEST-PROFILE-TIMELINE-BOUND-33.md): A profiler test bounds the sampled CPU too tightly and fails on a loaded machine
- [TEST-PROFILE-TIMELINE-SUM-33](TEST-PROFILE-TIMELINE-SUM-33.md): The build profile test's sampled-timeline check fails on a loaded machine (timeline CPU above the stage's own CPU)
- [TEST-RC1-INTEGRATION-CONTRACTS-39](TEST-RC1-INTEGRATION-CONTRACTS-39.md): RC1 regression tests assume the old fingerprint location and a separate class cache unit
- [TEST-REUSE-RUN-READS-PASSED-OVER-ORDER-76](TEST-REUSE-RUN-READS-PASSED-OVER-ORDER-76.md): A reuse test of passed-over builds fails in about half its runs
- [TEST-ROUTE-TESTS-FAIL-ON-RELEASE-68](TEST-ROUTE-TESTS-FAIL-ON-RELEASE-68.md): Tests of the Solstheim test route stop the gate when the version is a release
- [TEST-RUNS-ALONE-TIMING-FLAKY-72](TEST-RUNS-ALONE-TIMING-FLAKY-72.md): The resource-plan scheduler test (a stage that runs alone) failed once in a gate on a busy machine: the light stage started about a second after the survey stage ended, where the test expects it beside
- [TEST-SAVED-EQUIPMENT-NATIVE-FLAKY-64](TEST-SAVED-EQUIPMENT-NATIVE-FLAKY-64.md): The saved equipment native test errors once in a full suite run while the machine is busy and passes when run alone
- [TEST-SERIAL-RECEIPTS-DEADLINE-UNDER-LOAD-77](TEST-SERIAL-RECEIPTS-DEADLINE-UNDER-LOAD-77.md): A serial runner test timed out under heavy machine load after the batch had already finished
- [TEST-SKEL-NATIVE-FLAKY-UNDER-LOAD-60](TEST-SKEL-NATIVE-FLAKY-UNDER-LOAD-60.md): Native test test_skel_native (left_arm_takes_the_layer_frame) fails once under host load
- [TEST-SPAWN-SCAN-DOCSTRING-KEY-48](TEST-SPAWN-SCAN-DOCSTRING-KEY-48.md): The spawn contract scan read a docstring example in hand_metadata.py as a map key named key
- [TEST-STALL-GUARD-TIMING-UNDER-LOAD-74](TEST-STALL-GUARD-TIMING-UNDER-LOAD-74.md): The step watcher's test for a progressing step can stop that step under heavy parallel test load
- [TEST-TOWN-BOUNDS-40](TEST-TOWN-BOUNDS-40.md): Town expansion left recovery fixtures and coordinate audit stale
- [TEST-TRACKER-SLOW-48](TEST-TRACKER-SLOW-48.md): Bug register render, contents check and tracker tests take 5 to 6 minutes on one core
- [TEST-WORKER-SYSPATH-32](TEST-WORKER-SYSPATH-32.md): Pool workers started from tests import tools/mwad.py instead of the mwad package
- [TESTS-HEAD-REDUCER-BYTES-CI-45](TESTS-HEAD-REDUCER-BYTES-CI-45.md): A byte-exact head reducer test fails on some GitHub runners
- [TESTS-SUPERVISOR-ORDERED-MAP-CLOCK-74](TESTS-SUPERVISOR-ORDERED-MAP-CLOCK-74.md): A second scheduler test compares the start times worker processes read and can fail when one of them starts late
- [TESTS-SUPERVISOR-START-CLOCK-46](TESTS-SUPERVISOR-START-CLOCK-46.md): A scheduler test sorted units by the clock each worker read, and failed when the host delayed a thread
- [TOOLKIT-LIVE-TEST-FIRST-BYTE-UNDER-LOAD-76](TOOLKIT-LIVE-TEST-FIRST-BYTE-UNDER-LOAD-76.md): A live stream test failed on a busy machine: its first video bytes came 0.4 seconds past a 15 second limit
- [TOOLKIT-TEST-POINTERLOCK-31](TOOLKIT-TEST-POINTERLOCK-31.md): Inspector test left pointer lock set, breaking later drag checks
- [TOOLS-UNPINNED-WRITER-ATMOS-54](TOOLS-UNPINNED-WRITER-ATMOS-54.md): tools/particle_emitters.py wrote JSON without pinned line endings
- [TRACKER-BUGS-PAGE-SIZE-58](TRACKER-BUGS-PAGE-SIZE-58.md): docs/BUGS.md lists every bug with its whole status, archived ones too, so the archive rotation cannot keep it under its size limit: it reached 95.06 % of 1 MiB
- [VERSION-BUMP-TOOLKIT-HEADER-67](VERSION-BUMP-TOOLKIT-HEADER-67.md): A version opening leaves the Toolkit header, the previous-release pin and the size baseline at the old release, and the gate checks none of them
- [WORKER-PRECHECK-SKIPS-STATIC-MEMORY-76](WORKER-PRECHECK-SKIPS-STATIC-MEMORY-76.md): A branch's engine pre-check passes while the gate's engine build refuses the same branch for a grown static buffer

Related bugs in other categories:

- [DELIVER-RESUME-OWN-OUTPUT-66](DELIVER-RESUME-OWN-OUTPUT-66.md): A resumed delivery stopped on the package outputs of its own failed try
- [PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73](PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73.md): The private performance sampler read the whole hardware log every 30 seconds, taking up to 7 GB of memory once the log had grown large

<!-- END GENERATED CATEGORY -->
