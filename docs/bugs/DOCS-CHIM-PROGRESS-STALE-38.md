# DOCS-CHIM-PROGRESS-STALE-38: main README progress map is stale

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 21 October 2026, in v0.0.47-dev3 |
| Last checked | 13 October 2026, in v0.0.38, a report (time not recorded) |
| Status reason | Fixed in v0.0.46; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the maintainer, on 14 October 2026, time not recorded, in v0.0.39 |
| Closed | By someone not recorded, on 21 October 2026, time not recorded, in v0.0.47-dev3; the maintainer's approval not recorded; fixed |
| Where | Main README: CHIM progress map image, caption, counts and release-plan legend |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 13 October 2026, in v0.0.38 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.46 |
| Severity | medium: The main project page presents old coverage and release plans beside the current release. |
| Family | Development tooling, receipts and packaging (`tracker-tooling`) |
| Playtest version | v0.0.38 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | Documentation report; running game image is not relevant. |
| Platform or emulator | not in game (Documentation source inspection; no game runtime involved.) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-13: reported in v0.0.38
- 2026-10-13: DOCS-CHIM-PROGRESS-STALE-38: DOCS-CHIM-PROGRESS-STALE-38: Maintainer reports the main README map is stale.
- 2026-10-13: UI-DEATH-DAMAGE-TINT-38, candidate: DOCS-CHIM-PROGRESS-STALE-38 (2026-10-13): prepared a current reference-derived README map and coherent coverage guide; corrected historical plan/lava/lighting figures.
- 2026-10-14: DOCS-CHIM-PROGRESS-STALE-38: final shipment wording recurrence: DOCS-CHIM-PROGRESS-STALE-38/DOCS-RELEASE-EVIDENCE-SCOPE-39: reconcile README/map guide with final039 delivery07:15:35UTC; earlier Nord views are historical.
- 2026-10-14: Renewed RC2 gameplay reports: DOCS-CHIM-PROGRESS-STALE-38: 13 October 2026, v0.0.39 final preparation: the maintainer approved RC1 as the final-release basis.
- 2026-10-14: DOCS-RELEASE-EVIDENCE-SCOPE-39 - final source reconciliation: DOCS-CHIM-PROGRESS-STALE-38: final source retains the exact RC2 coverage and remaining tracker display limitation.
- 2026-10-15: 15 October 2026 - ring plan and public image selection: DOCS-CHIM-PROGRESS-STALE-38: Refreshed the reference and progress map from the canonical 06:48 UTC snapshot.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Exact RC1 evidence, 13 October 2026](#exact-rc1-evidence-13-october-2026)
- [Post-pin RC2 package observation, 14 October 2026](#post-pin-rc2-package-observation-14-october-2026)
- [Shipment-status recurrence, 14 October 2026](#shipment-status-recurrence-14-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom

The v0.0.38 main README still embeds the v0.0.36 progress map dated 11 October,
with 1,021 of 1,292 land cells and gold rings described as planned for v0.0.36.
Those historical conversion figures do not describe current packaged coverage.

## Where

The main README's CHIM progress map section: image, alternative text, caption,
counts and legend. The maintainer reported the mismatch on 13 October 2026.

## How it happened

The release documentation kept an older frozen map while newer conversion and
package inclusion evidence was recorded elsewhere.

## Why it was not caught

Source and link checks do not establish whether an embedded progress image
agrees with the intended release and its package manifest.

## Reproduction

Read the main README's CHIM progress map section. Its image and caption name
v0.0.36 and 11 October alongside the newer release information.

## Repair

Candidate documentation regenerates the map directly from the sanitized
public reference and replaces the README image, caption and evidence table.
The earlier 12 October snapshot separated 1,185 converted cells and the
1,265-cell audit milestone. The 13 October 14:04 UTC snapshot records
1,190 converted cells (including 15 failing audits), 99 empty-sea cells and
three not converted, with an audit milestone of 1,274 of 1,292. It retains
scoped native evidence and the earlier 360-region-cell package
record. Exact RC1 compact-image readback and delivery passed; the final image
requires its own receipt. No old release plan is
promoted into current coverage. The guide also corrects old hull, lava and
lighting counts. Historical images and sealed packages remain unchanged.
This documentation change does not use or change an AmiQuake engine mechanism.
The required Toolkit metadata bump records these documentation/inclusion changes
as Toolkit 0.1.3, last updated with AmiWind v0.0.39. It adds no inspection behavior.

## Verification

The current image is rendered from the 13 October public reference: 1,274
audit-milestone cells out of 1,292, with no release-plan overlay. Visual review checked the title, timestamp,
legend and bounds; the old image is retained. The package count comes from the
separate existing ledger. Python syntax and diff formatting checks passed;
the integrated RC1 source passed its reference-input and documentation checks
on 13 October 2026. Final-source checks remain separate.
At that earlier checkpoint the README correction was prepared for final publication.
Exact RC1 compact-image checks had passed; final-source publication and final-image
validation were still pending. The shipment-status recurrence below supersedes
that dated pending state; current issue status remains in the register.

## Prevention

Bind map generation to a dated data snapshot and release inclusion manifest.
Verify image, legend and caption against those inputs before documentation
handoff; link historical maps as historical.

## Exact RC1 evidence, 13 October 2026

The exact RC1 image and independently extracted package contain 360 verified
whole regional cells, including Tel Uvirith (10,1). Six selected cells
(-3,-11), (-2,-11), (-1,-11), (0,-11), (5,-14) and (6,-14) overlap packaged
town frames only partially and are excluded from that whole-cell count.
All 9,360 frame/chunk files for the 360 cells and all 9,774 CHIM payload files
remain byte-identical to the verified predecessor. The index and four named
town frame maps are present; town coverage and interiors are separate counts.
The 135 town-owned routing-only BSPs are absent under the validated checklist;
required map/dependency readback passed. Native boundary routing remains open.

The exact HDF comparison removes 142,235,493 payload bytes across 212 files:
135 redundant BSP maps and 77 orphan harvest catalogues. No map additions or
unexpected map removals are reported. The independently extracted RC1
playtest ZIP is 2,060,379,345 bytes. Payload savings and compressed archive
size are distinct measurements; these figures do not identify a final039 ZIP.

RC1 package and matching source delivery finalized on 13 October 2026 at
18:06:05 UTC (21:06 in Finland), with source `57a8699` and image `fbf9a6c`
kept distinct. The six partial overlaps remain outside the shipped whole-cell
count. The maintainer approved RC1 on 13 October 2026 as the basis for final
v0.0.39. This release-level approval does not supply universal gameplay
acceptance or close unrelated issues; final-image checks remain separate.

Conversion/audit data is the unchanged 13 October 2026, 14:04:49 UTC snapshot:
1,190 converted cells including 15 failed audits, 99 empty sea, three not
converted, and 1,274/1,292 audit milestones. The package layer was reconciled
at 17:45 UTC and its local served data was read back. The 865 ocean cells are
outside the denominator. Converted and packaged per-type actor/gameplay
counts remain unknown; the original reference census is preserved. Planned
cells are not included cells and package presence does not prove gameplay.

## Post-pin RC2 package observation, 14 October 2026

RC2 full disk readback and independent extraction verify360 whole regional CHIM cells; six partial town overlaps remain excluded. The exact inspection package and matching source artifacts were finalized at 2026-10-13T22:15:44Z. Conversion/audit/native-cell coverage and maintainer acceptance are unchanged. Historical empty RC1 plan remains incorrectly selected as next by the existing selector; no supported historical flag permits a truthful metadata-only correction.

These observations were recorded after source pin b6d759052f908f134ad2eaee1abb85c3aba7ca2d. This documentation continuation does not rewrite the sealed source archive, Linux update kit or inspection package. At that RC2 checkpoint maintainer acceptance and final v0.0.39 clearance were pending;
final shipment is recorded in the later recurrence below without inferring maintainer acceptance.

## Shipment-status recurrence, 14 October 2026

The main README and progress guide retained held/preparation wording after
final v0.0.39 delivery finalized at 07:15:35 UTC. The obsolete lines survived
because link, syntax and prior scoped scene checks did not compare current
release prose against the completed shipment record.

The documentation correction names that finalization and labels preceding
RC1/RC2 scene diagnostics as historical. Renewed
[third-person punching](PLAYER-PUNCH-THIRDPERSON-39.md),
[movement with fists drawn](PLAYER-READY-MOVEMENT-39.md),
[blocking](COMBAT-BLOCKING-36.md) and
[swimming](WATER-GAMEPLAY-PARITY-38.md) remain open.
Shipment, independent fresh-download verification and maintainer gameplay
acceptance are distinct. No coverage count or runtime source changes.

The correction is prepared for integration; this report's historical pending
statements describe their dated checkpoints. Current status remains in the
canonical register. Prevention: reconcile README, progress guide, release
notes and issue status against the exact finalization receipt before each
handoff, then check generated records and affected links.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.46: the README section "Where AmiWind stands (20 October 2026)" gives live tracker figures (1,409 cells, 1,292 land) and links the tracker; no v0.0.36 snapshot is left in it.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Development tooling, receipts and packaging (`tracker-tooling`). Receipts, packaging, development tools and the tracker itself. See [families](README.md#families).

- [ACTOR-METHODS-BASE-MASTER-72](ACTOR-METHODS-BASE-MASTER-72.md): The actor methods tool run by hand leaves out every expansion creature: it plans from the base game file alone
- [ACTOR-MODEL-ERROR-UNNAMED-48](ACTOR-MODEL-ERROR-UNNAMED-48.md): The actor model decoder's stops name neither the model nor the refused field
- [ACTOR-RECEIPT-01](ACTOR-RECEIPT-01.md): Windows actor-audit receipt hash did not match the CRLF-written file
- [AFTER-PUSH-KIT-REF-MISSING-78](AFTER-PUSH-KIT-REF-MISSING-78.md): The after-push step marked no fixes shipped for a development snapshot packaged straight from its development line
- [ASKS-LEDGER-FILING-OVERWRITTEN-70](ASKS-LEDGER-FILING-OVERWRITTEN-70.md): A request filed while the request ledger was being collected was written over and showed as unfiled again
- [AW-CHIMPORT-ONE-NEGATIVE-CELL-68](AW-CHIMPORT-ONE-NEGATIVE-CELL-68.md): A CHIM import request for one cell whose coordinate starts with a minus sign is refused: the converter reads the cell as an option
- [AW-CHIMPORT-REGION-NO-PALETTE-66](AW-CHIMPORT-REGION-NO-PALETTE-66.md): aw chimport-region passes a palette, qbsp and SDK the builder image does not hold: every cell fails in seconds
- [AW-CHIMPORT-REGION-PASSED-ALL-FAILED-66](AW-CHIMPORT-REGION-PASSED-ALL-FAILED-66.md): aw chimport-region reports passed when every cell of the run failed
- [AW-CHIMPORT-REGION-POOL-COPY-67](AW-CHIMPORT-REGION-POOL-COPY-67.md): aw chimport-region copies the units it reuses from the shared pool instead of linking them
- [AW25-07](AW25-07.md): Python FS-UAE launcher not executable after extraction
- [BUILD-END-USER-LAUNCHERS-36](BUILD-END-USER-LAUNCHERS-36.md): Requested: the builder's simple mode writes a Python launcher, an FS-UAE config and a WinUAE config for the end user, matching the build
- [BUILD-FAILURE-NO-DETAILS-66](BUILD-FAILURE-NO-DETAILS-66.md): Requested: a failed build shows its failure details: the monitor showed only the percentage done and the word failed, and the failed stage's error line came without its traceback
- [BUILD-GATE-CHECK-PARTS-MISSING-70](BUILD-GATE-CHECK-PARTS-MISSING-70.md): The build launcher counted a gate whose last parts never reported as a passed gate
- [BUILD-MOJIBAKE-32](BUILD-MOJIBAKE-32.md): A builder error message contains mojibake
- [BUILD-NAME-MOJIBAKE-32](BUILD-NAME-MOJIBAKE-32.md): A builder error message shows mojibake
- [BUILD-PY-AT-TEXT-LIMIT-49](BUILD-PY-AT-TEXT-LIMIT-49.md): tools/build.py stands at 99.6 % of the 256 KiB release text limit: a 1.2 KB builder change failed the gate preflight
- [BUILD-REPAIR-01](BUILD-REPAIR-01.md): Image-repair retry omitted region-ownership files
- [BUILD-REPAIR-02](BUILD-REPAIR-02.md): Retry assertion rejected an empty failure list as a failure
- [BUILD-RESIDENT-BUDGET-CAPS-DROPPED-64](BUILD-RESIDENT-BUDGET-CAPS-DROPPED-64.md): Raising the resident registry budget dropped the command cap block and its note from the budget file
- [BUILD-SCRATCH-DISK-GROWTH-32](BUILD-SCRATCH-DISK-GROWTH-32.md): Build scratch volumes grow the container disk image on the system drive
- [BUILD-STALE-BSP-CONFIG-48](BUILD-STALE-BSP-CONFIG-48.md): Docs and config still described things that ship as .chim as .bsp maps
- [BUILD-SUMMARY-INTERIOR-COUNTS-48](BUILD-SUMMARY-INTERIOR-COUNTS-48.md): The build summary and the inclusion ledger do not say how many interiors a build includes
- [CELL-PROGRESS-SOURCE-UNREADABLE-SILENT-67](CELL-PROGRESS-SOURCE-UNREADABLE-SILENT-67.md): The CHIM Progress Tracker's result and ingest steps write the tracker data without any remembered input they cannot read, with no error: a step run without one of those inputs drops the mapping quality, the limits, the place names, the build history or the rooms in the game
- [CENSUS-DISTRICT-CONTAINERS-AS-ROOMS-67](CENSUS-DISTRICT-CONTAINERS-AS-ROOMS-67.md): The container count still reads a Mournhold district as a room: its 171 containers would be counted as having no row once their rows are keyed outdoors
- [CHAIN-PINGED-SUPERSEDED-KIT-72](CHAIN-PINGED-SUPERSEDED-KIT-72.md): A development snapshot delivery announced a source hand-over as ready after a newer one had replaced it
- [CHAIN-REASKED-STANDING-BAKE-DECISION-73](CHAIN-REASKED-STANDING-BAKE-DECISION-73.md): A development snapshot's build waited for a decision that had already been made for every snapshot of the version
- [CHANGES-LOG-STAMP-LOCAL-ONLY-68](CHANGES-LOG-STAMP-LOCAL-ONLY-68.md): The archive move tool writes its change-log lines with the local time only, without the UTC half
- [CHIMPORT-CLI-MWAD-SHADOW-66](CHIMPORT-CLI-MWAD-SHADOW-66.md): chimport.py run stops on a fresh run folder: stair_walk puts tools/ first, so tools/mwad.py loads in place of the package mwad
- [CHIMPORT-DOOR-MARKER-AUDIT-36](CHIMPORT-DOOR-MARKER-AUDIT-36.md): The CHIMport door audit counted marker DOOR records (PrisonMarker) as missing door links: 6 cells failed door_links, Seyda Neen among them
- [CHIMPORT-LAYER-CELL-EMPTY-67](CHIMPORT-LAYER-CELL-EMPTY-67.md): CHIM import counts a cell only an expansion holds as empty: it is built as flat ground with nothing placed
- [CHIMPORT-STATUS-STALE-41](CHIMPORT-STATUS-STALE-41.md): The CHIM regions preflight refuses cells on old CHIMport audits without saying how old they are or how to measure them again
- [CONNECT-WORKTREE-ADMIN-NAME-70](CONNECT-WORKTREE-ADMIN-NAME-70.md): The release connect step attached its new worktree to an older worktree's git data when the folder name was already taken
- [DBG-HORS-TUTORIAL-BOX-LEFT-72](DBG-HORS-TUTORIAL-BOX-LEFT-72.md): The debug command that puts the player in the state after the census office leaves the arrival tutorial message on screen, waiting for an answer
- [DBG-HORS0-TUTORIAL-BOXES-AT-CENSUS-DOOR-73](DBG-HORS0-TUTORIAL-BOXES-AT-CENSUS-DOOR-73.md): After the debug start at Seyda Neen's centre (dbg aw hors 0), walking near the census office door shows some of the opening's tutorial messages again
- [DBG-NPCATTACK-NO-SWINGS-73](DBG-NPCATTACK-NO-SWINGS-73.md): The automated fight command stays beside a mudcrab in shallow water for 80 seconds without swinging once while the mudcrab keeps attacking
- [DEBUG-TP-ROOM-ENTRANCE-50](DEBUG-TP-ROOM-ENTRANCE-50.md): dbg tp <room map> finds a batch room s entrance only in Balmora s door list: rooms entered from Seyda Neen, Vivec or a region frame say No converted entrance
- [DELIVER-OUTPUT-NAMES-LATE-59](DELIVER-OUTPUT-NAMES-LATE-59.md): deliver_dev.py checks that its output names are free only after the smoke and hops
- [DELIVER-RESUME-OWN-OUTPUT-66](DELIVER-RESUME-OWN-OUTPUT-66.md): A resumed delivery stopped on the package outputs of its own failed try
- [DELIVERY-UPLOAD-SKIPPED-ON-RESUME-75](DELIVERY-UPLOAD-SKIPPED-ON-RESUME-75.md): A resumed delivery skipped the upload of the development snapshot to the playtest file host and reported it as done before
- [DEV-KIT-REGISTER-DOCS-STALE-72](DEV-KIT-REGISTER-DOCS-STALE-72.md): A development snapshot's source hand-over was built with an older copy of the bug register and without a finished docs page
- [DEV-NOTES-TITLE-COMMA-BALMORA-LINE-73](DEV-NOTES-TITLE-COMMA-BALMORA-LINE-73.md): Release notes of v0.0.73-dev2 to dev6 have a stray comma after the version title, and the dev6 notes leave out the Balmora memory fix that dev6 carries
- [DEV-TRACKER-CHIPS-ZERO-UNDER-FILTERS-77](DEV-TRACKER-CHIPS-ZERO-UNDER-FILTERS-77.md): With other filters on, the Dev Tracker's status buttons count only the filtered rows and read 0, so the tracked entries look gone
- [DEV-TRACKER-REGISTER-FOLDER-SKIPS-ARCHIVES-76](DEV-TRACKER-REGISTER-FOLDER-SKIPS-ARCHIVES-76.md): Given a register folder of its own, the Dev Tracker shows only that folder's live entries and leaves out its archived ones
- [DEV-TRACKER-STALEMATE-REVIEW-HIDDEN-77](DEV-TRACKER-STALEMATE-REVIEW-HIDDEN-77.md): The Dev Tracker's stalemate review is hidden when the page reads the live register, and its record of applied proposals stays empty
- [DIALOGUE-FEATURES-ADDONS-ROW-STALE-72](DIALOGUE-FEATURES-ADDONS-ROW-STALE-72.md): Out of date: the dialogue feature page marks the add-on dialogue as absent from the game, although the built table holds every add-on topic and their speakers stand in the world
- [DOC-STATE-01](DOC-STATE-01.md): Published release documentation retained stale candidate/current-version claims
- [DOC-TOC-BLANK-LINE-AT-EOF-67](DOC-TOC-BLANK-LINE-AT-EOF-67.md): The contents list added to a long report page that has only generated sections ends the file with a blank line, which the whitespace check of every commit refuses
- [DOCS-BARILZAR-FILE-NAME-69](DOCS-BARILZAR-FILE-NAME-69.md): The dev7 release notes, the changelog, the roadmap, the actor records page and one register entry named the lich Barilzar after his model file instead of his game name
- [DOCS-BUGS-FOLDER-OVER-1000-64](DOCS-BUGS-FOLDER-OVER-1000-64.md): The bug report folder holds more than 1,000 files, so the GitHub folder view leaves some out
- [DOCS-CELL-COUNTS-44](DOCS-CELL-COUNTS-44.md): Cell counts in the docs and tracker are stated without saying what they count
- [DOCS-CHANGELOG-STALE-39](DOCS-CHANGELOG-STALE-39.md): Maintained changelog stops at v0.0.35 while current development reaches v0.0.39-rc1
- [DOCS-CHIMPORT-EXPANSIONS-67](DOCS-CHIMPORT-EXPANSIONS-67.md): The CHIMport page described the base game only: how the expansions' cells are read, checked and crossed was missing
- [DOCS-DEAD-ANCHORS-32](DOCS-DEAD-ANCHORS-32.md): Seven documentation links point at headings that no longer exist
- [DOCS-PROGRESS-TRACKER-STALE-64](DOCS-PROGRESS-TRACKER-STALE-64.md): The CHIM Progress Tracker page carried the newest version in its last-updated line while its current state stopped at v0.0.48 and listed its builds oldest first
- [DOCS-RC1-PREFLIGHT-39](DOCS-RC1-PREFLIGHT-39.md): RC1 documentation changes omit export and generated-document requirements
- [DOCS-RELEASE-EVIDENCE-SCOPE-39](DOCS-RELEASE-EVIDENCE-SCOPE-39.md): Release notes conflate earlier image evidence and open bug identities
- [DOCS-ROADMAP-IMPLEMENTATION-39](DOCS-ROADMAP-IMPLEMENTATION-39.md): Roadmap retains obsolete implementation and coverage claims
- [DOCS-TOC-RENDER-FIGHT-33](DOCS-TOC-RENDER-FIGHT-33.md): The contents-list writer and the bug register renderer move each other's blocks on bug pages
- [DOOR-GRAPH-CELL-TEST-AS-TELEPORT-67](DOOR-GRAPH-CELL-TEST-AS-TELEPORT-67.md): The door graph marks two Tribunal cells as reached by script because a script tests the player's cell name, although nothing moves the player there
- [DOOR-GRAPH-MWAD-SHADOW-48](DOOR-GRAPH-MWAD-SHADOW-48.md): tools/door_graph.py fails to start when PYTHONPATH names both src and tools
- [DRYRUN-LIBS-LABEL-32](DRYRUN-LIBS-LABEL-32.md): A dry-run image built with --amiga-libs still says it contains no game assets or ROMs only
- [ESTIMATE-EVR-BELOW-CUR-31](ESTIMATE-EVR-BELOW-CUR-31.md): World estimate: "everything" comes out below "current content" in some regions
- [EVIDENCE-STAMPS-TYPED-53](EVIDENCE-STAMPS-TYPED-53.md): Evidence script headers carried hand-typed times instead of copies of the stamp tool
- [EXPANSION-COUNTS-MISS-FRAME-STORES-68](EXPANSION-COUNTS-MISS-FRAME-STORES-68.md): The build's record of the expansions' actors and the script tracker leave out what the frame stores of the image hold: actors there count as not placed, Solstheim's built cells as missing, its attached scripts as outside the image, and scripts that only declare dialogue variables as not attached
- [GALLERY-PLACE-MISSES-MACRO-MAP-CHANGE-76](GALLERY-PLACE-MISSES-MACRO-MAP-CHANGE-76.md): A gallery still or clip taken after a macro teleported is labelled with the session's start map instead of the map it shows
- [GALLERY-PLACE-START-MAP-73](GALLERY-PLACE-START-MAP-73.md): A test session's gallery entries name the session's start map for stills taken after the session moved to another map
- [GATE-NUMBER-RACE-53](GATE-NUMBER-RACE-53.md): Two workers started gate 4074 at the same moment: the gate scripts number-is-free check is not atomic
- [HANDBACK-MERGED-STEPS-UNFILED-76](HANDBACK-MERGED-STEPS-UNFILED-76.md): A worker's fix can be merged into a development line while its register entries keep showing no fix
- [HANDOFF-WRAPPER-01](HANDOFF-WRAPPER-01.md): Source handoff wrapper reused an existing extraction directory
- [HEALTH-ALERT-TOP-PROCESSES-IDLE-72](HEALTH-ALERT-TOP-PROCESSES-IDLE-72.md): The temperature alert lists idle system processes as its top processes
- [HOOKS-SIDE-SESSION-GETS-OTHERS-ALARMS-70](HOOKS-SIDE-SESSION-GETS-OTHERS-ALARMS-70.md): A second session working in the project folder was given another session's alarms, and its receipts listed tracker entries that other sessions had filed
- [IMAGE-HDF-COPY-SPARSE-JDRIVE-59](IMAGE-HDF-COPY-SPARSE-JDRIVE-59.md): Copying a padded HDF from the build volume onto a mounted folder fails with Permission denied
- [INDEX-ROWS-STALE-TRACKER-VIEW-69](INDEX-ROWS-STALE-TRACKER-VIEW-69.md): The tracker view counted its flags against an older development line's register, because the line it reads from was not moved on at the later version changes
- [INTAKE-AUTOPLAY-WHERE-UNCHECKED-77](INTAKE-AUTOPLAY-WHERE-UNCHECKED-77.md): The tracker intake added the reproduction line to a fault's public location after its privacy check, so a private path reached a register page
- [INTAKE-LINK-HOMES-FIXED-ENTRY-OPEN-77](INTAKE-LINK-HOMES-FIXED-ENTRY-OPEN-77.md): Linking a new bug entry to an old fixed one made an open work item for the fixed entry, and the tracker check before every gate then refused
- [INTAKE-PUBLIC-FIELDS-NOT-PRIVACY-CHECKED-76](INTAKE-PUBLIC-FIELDS-NOT-PRIVACY-CHECKED-76.md): The register intake accepts private words in an entry's public fields; only the release privacy check catches them later
- [KIT-BASE-LABEL-NAMES-RELEASE-TAG-69](KIT-BASE-LABEL-NAMES-RELEASE-TAG-69.md): A development pre-push kit labels its base commit with the newest release's version and tag, though the base is a later push
- [KIT-LINK-NOT-IN-CODE-BLOCK-72](KIT-LINK-NOT-IN-CODE-BLOCK-72.md): A ready kit's path was handed over as plain text instead of a code block
- [KIT-READY-PING-MISSES-ANSWER-71](KIT-READY-PING-MISSES-ANSWER-71.md): The repeating release-ready alert keeps repeating after the maintainer has answered, because another reader takes the answer first
- [LADDER-START-SAVE-FROM-SHORTCUT-CHAIN-76](LADDER-START-SAVE-FROM-SHORTCUT-CHAIN-76.md): A main quest ladder batch started a rung from a save that an older run with shortcuts had kept, so the rung stopped at its start check
- [LIVE-FEED-STOPPED-SESSION-SHOWN-STALLED-77](LIVE-FEED-STOPPED-SESSION-SHOWN-STALLED-77.md): A playtest session stopped by ending its emulator stays shown as stalled on the live feed
- [LOOKBOOK-COUNT-READS-REGISTER-TREE-70](LOOKBOOK-COUNT-READS-REGISTER-TREE-70.md): The confirmed-pages reminder counts the look book pages of an older worktree, not of the line being made
- [MAINTAINER-PICTURES-NOT-KEPT-72](MAINTAINER-PICTURES-NOT-KEPT-72.md): Pictures sent with bug reports were not kept, and the locations shown on their debug overlay were not written into the register entries
- [MAP-DRAW-STRAY-FIRST-POINT-77](MAP-DRAW-STRAY-FIRST-POINT-77.md): A route drawn on the Toolkit map started with a point on Red Mountain, far from where the route was drawn in Balmora, and the save gave no warning about it
- [MAP-EMPTY-WITH-UNSAVED-PATHS-77](MAP-EMPTY-WITH-UNSAVED-PATHS-77.md): The Toolkit map stays empty after a reload when unsaved drawn paths are restored
- [MAP-EXAMPLE-NAME-TOO-LONG-77](MAP-EXAMPLE-NAME-TOO-LONG-77.md): The Toolkit map refuses to save an example whose place names make a file name over 39 characters
- [MAP-EXAMPLE-NO-SUGGESTIONS-77](MAP-EXAMPLE-NO-SUGGESTIONS-77.md): The Toolkit map's example dialog gives no place suggestions
- [MAP-EXAMPLE-PLACE-CHARS-REFUSED-77](MAP-EXAMPLE-PLACE-CHARS-REFUSED-77.md): The Toolkit map refuses to save an example whose place name holds brackets or other punctuation
- [MAP-FAILED-X-TELLS-NOTHING-77](MAP-FAILED-X-TELLS-NOTHING-77.md): The Toolkit map's failed-walk mark is not joined to the route and its reason is unreadable
- [MAP-PLACE-CHECK-FLAGS-LANDMARKS-77](MAP-PLACE-CHECK-FLAGS-LANDMARKS-77.md): The map's place-name check flags named landmarks and ordinary title words as unknown places
- [MAP-ROUTE-CHECK-FLORA-ROCKS-UNSEEN-77](MAP-ROUTE-CHECK-FLORA-ROCKS-UNSEEN-77.md): The map page's route check misses rocks whose models are filed with the flora
- [MAP-ROUTE-LEG-LATTICE-RAMP-STOP-77](MAP-ROUTE-LEG-LATTICE-RAMP-STOP-77.md): The straight-leg route check stops at the end of a bridge ramp that the game walks over
- [MAP-SAME-START-END-REFUSED-77](MAP-SAME-START-END-REFUSED-77.md): The Toolkit map refuses to save an example route whose start and end are the same place
- [MAP-SCUM-DRAWN-AS-SOLID-77](MAP-SCUM-DRAWN-AS-SOLID-77.md): The map draws the Bitter Coast swamp scum as solid pale squares that hide the ground and look like buildings
- [MAP-SEA-ROCKS-DRAWN-AT-SEABED-77](MAP-SEA-ROCKS-DRAWN-AT-SEABED-77.md): The map draws rocks in the sea with their whole underwater base, so swimming routes look as if they cross solid rock
- [MAP-SUBMIT-ALL-READS-SELECTED-PATH-LATE-77](MAP-SUBMIT-ALL-READS-SELECTED-PATH-LATE-77.md): Submit all can file the example, the save or the commit of a different path than the one submitted
- [MAP-WALKS-NOT-READ-BACK-77](MAP-WALKS-NOT-READ-BACK-77.md): The Toolkit map kept showing older route walk results because newer walks were not read back into its walk record
- [MESH-EXPORT-FULL-67](MESH-EXPORT-FULL-67.md): tools/mesh_export.py writes no texture names in its material file and no texture coordinates
- [MONITOR-WARNINGS-ROW-54](MONITOR-WARNINGS-ROW-54.md): Requested: the Toolkit build monitor gathers every warning of a build in one yellow row, Warnings: N with a view of the lines
- [MWSCRIPT-TRACKER-ADDON-NO-FUNCTION-NOT-IN-IMAGE-69](MWSCRIPT-TRACKER-ADDON-NO-FUNCTION-NOT-IN-IMAGE-69.md): The script tracker lists two add-on scripts as placed only in cells the image does not carry, although their cells are in the image: scripts with no function have no binding, and only bindings were counted
- [MWSCRIPT-TRACKER-EFFECT-ROWS-STALE-69](MWSCRIPT-TRACKER-EFFECT-ROWS-STALE-69.md): The script tracker's effect table still describes a function as it was before its fix
- [MWSCRIPT-TRACKER-MAIN-INERT-63](MWSCRIPT-TRACKER-MAIN-INERT-63.md): The script tracker called Main named by nothing, although the game always starts it and AmiWind carries its work
- [NOTES-MWSCRIPT-MEASURE-NO-IMAGE-72](NOTES-MWSCRIPT-MEASURE-NO-IMAGE-72.md): A snapshot's notes step measured the script feature page without the previous build's image, so the add-on scripts read as not in the image and the gate's script feature test failed
- [NOTES-NONE-SEEN-IN-PLAY-STALE-73](NOTES-NONE-SEEN-IN-PLAY-STALE-73.md): The README and the development notes said that nothing in the snapshot had been seen in a running build, while several of its changes had been confirmed in play with pictures and clips
- [NOTIFY-REFUSED-MESSAGE-SHOWN-SENT-70](NOTIFY-REFUSED-MESSAGE-SHOWN-SENT-70.md): The notification tool reported a refused message as sent
- [OPENING-WORKER-BASE-RELEASE-VERSION-TRACKER-REFUSAL-70](OPENING-WORKER-BASE-RELEASE-VERSION-TRACKER-REFUSAL-70.md): Worker branches of a newly opened development line were stopped at the pre-gate check by tracker changes made after the release, because their base still carried the release version and the release's copy of the register
- [PACKAGE-PORTABILITY-28](PACKAGE-PORTABILITY-28.md): Rebundled ZIPs lost exec modes; Windows path aliases accepted
- [PERF-DB-CHIMPORT-NO-WALL-67](PERF-DB-CHIMPORT-NO-WALL-67.md): The performance database records the master builder's CHIM import runs without their times, so it cannot answer how long such a run takes
- [PKG-STALE-RUNTIME-32](PKG-STALE-RUNTIME-32.md): The sealed v0.0.31 playtest contains a stale launcher preset folder
- [PLAYTEST-KNOWN-ISSUES-STALE-54](PLAYTEST-KNOWN-ISSUES-STALE-54.md): The v0.0.54 playtest package's KNOWN-ISSUES list was made from the register of the build commit, older than the release's register
- [PLAYTEST-PUBLISH-SLIM-ZIP-UNHASHED-78](PLAYTEST-PUBLISH-SLIM-ZIP-UNHASHED-78.md): The playtest publish step checks the full Pi image's checksum but uploads the slim Pi image on its recorded metadata alone, without hashing its bytes
- [PLAYTHROUGH-PROGRESS-NOT-IN-TRACKER-77](PLAYTHROUGH-PROGRESS-NOT-IN-TRACKER-77.md): The automated playthrough's progress is not shown in the tracker, and a batch run's results reach the tries ledger only when filed by hand
- [PREFLIGHT-DISK-FIGURE-53](PREFLIGHT-DISK-FIGURE-53.md): The release preflight does not check the shipped disk figure, so the final commit failed its gate on it (gate 4078)
- [PREFLIGHT-PERSISTING-PARSE-53](PREFLIGHT-PERSISTING-PARSE-53.md): The release preflight counted only persisting bugs whose line ended in NOT SCHEDULED, so lapsed deferrals printed 0 bugs and half a list
- [PROGRESS-NEWEST-BUILD-TIE-WRONG-72](PROGRESS-NEWEST-BUILD-TIE-WRONG-72.md): The CHIM progress page names an older development build as the newest ingested one when several builds reuse the same world
- [PROGRESS-SNAPSHOT-TAKES-RAW-RUN-DATA-68](PROGRESS-SNAPSHOT-TAKES-RAW-RUN-DATA-68.md): The public progress snapshot accepts a build's raw tracker data without readiness counts and writes rooms 0 of 0 and no build history
- [PUBLIC-REFERENCE-SCREENSHOT-40](PUBLIC-REFERENCE-SCREENSHOT-40.md): Original-game reference screenshot included in the public source list
- [PUBLISH-GUARD-IGNORES-FAST-KIT-76](PUBLISH-GUARD-IGNORES-FAST-KIT-76.md): The next development snapshot's publish step was refused when the previous snapshot's kit had been made early
- [README-STATUS-STALE-SCATTERED-68](README-STATUS-STALE-SCATTERED-68.md): The main page's status section is stuck at the previous release and several of its claims no longer match the bug tracker
- [RECALL-BACKUP-BLOCKS-SCAN-73](RECALL-BACKUP-BLOCKS-SCAN-73.md): The private search index stops scanning for about half an hour while its 12-hourly backup is compressed
- [RECALL-INDEX-REDACTS-PROSE-70](RECALL-INDEX-REDACTS-PROSE-70.md): The project's search index blanked ordinary words that followed words such as secret, token or password
- [RECALL-QUERY-CRASH-COPIES-COUNT-72](RECALL-QUERY-CRASH-COPIES-COUNT-72.md): A query of the project's search index stopped once with an error while counting the copies of a hit; the same query answered when it was repeated
- [RECALL-QUEUE-WAITS-BEHIND-SCAN-78](RECALL-QUEUE-WAITS-BEHIND-SCAN-78.md): The search index watcher reads newly edited files only after its full scan and binary hashing finish, so edits wait over ten minutes behind a long scan
- [RECALL-WATCH-NO-BEAT-DURING-SCAN-76](RECALL-WATCH-NO-BEAT-DURING-SCAN-76.md): The search index watcher is restarted in the middle of its long scans because it writes no heartbeat while scanning
- [RECALL-WATCH-REPLACE-DENIED-73](RECALL-WATCH-REPLACE-DENIED-73.md): The search index watcher stops on a briefly refused file write and waits two minutes behind its own lock before restarting
- [REGISTER-ADD-NO-RELEASE-ROW-48](REGISTER-ADD-NO-RELEASE-ROW-48.md): bug_register.py add does not list a new report page in tools/release-files.json or write its contents list: the v0.0.48 final gate failed on both
- [REGISTER-CONCURRENT-WRITE-LOST-67](REGISTER-CONCURRENT-WRITE-LOST-67.md): Two register writes at the same time in one checkout lose an entry: the later writer saves the register from a copy read before the earlier writer's change
- [REGISTER-CONFIRMED-NEVER-CLOSED-75](REGISTER-CONFIRMED-NEVER-CLOSED-75.md): Register entries stay open after their fix is confirmed in play: the confirmation step does not move the entry's state, and nothing reports the mismatch
- [REGISTER-COPY-DROPS-MERGED-README-70](REGISTER-COPY-DROPS-MERGED-README-70.md): Copying the register's pages into a release line replaced the bug tracking page whole and dropped a rule paragraph that a merged branch had added to it
- [REGISTER-DEFERRAL-EXPIRES-53](REGISTER-DEFERRAL-EXPIRES-53.md): A maintainer deferral naming a release (deferred to v0.0.52) still counted as a reason inside that release, so deferrals never expired
- [REGISTER-IDS-ARCHIVE-UNREAD-CHECKS-75](REGISTER-IDS-ARCHIVE-UNREAD-CHECKS-75.md): Two documentation checks refused ids of fixed entries that had moved into the register's archive
- [REGISTER-LIST-PAGES-REINDENT-72](REGISTER-LIST-PAGES-REINDENT-72.md): Listing a new report page rewrites the whole release file list in a different indent
- [REGISTER-MERGE-DROPS-LOOKBOOK-GUARDS-73](REGISTER-MERGE-DROPS-LOOKBOOK-GUARDS-73.md): Merging the bug register into a development line drops the look-book guards of two entries
- [REGISTER-REGRESSION-HANDLER-52](REGISTER-REGRESSION-HANDLER-52.md): Requested: a bug that comes back after it was fixed or closed must be found and reopened as a regression, never registered again as new
- [REGISTER-REPORT-PERSISTS-STALE-64](REGISTER-REPORT-PERSISTS-STALE-64.md): bug_register.py report records a new sighting but leaves the versions the bug persists in unchanged
- [REGISTER-STALE-HIDES-FIX-STEP-77](REGISTER-STALE-HIDES-FIX-STEP-77.md): An open entry fixed in source or shipped in the newest version still shows as stale when its last check is older than three releases
- [REGISTER-STATUS-SINCE-NOT-SHOWN-72](REGISTER-STATUS-SINCE-NOT-SHOWN-72.md): A bug page does not say at the top whether the bug is open, fixed or closed or since when, and fixed or closed bugs still head their page and the register's list as persisting
- [REGISTER-STEP-RENDERS-ALL-PAGES-68](REGISTER-STEP-RENDERS-ALL-PAGES-68.md): Every single closure step or field change in the bug register rewrites all of its generated pages, so a batch of steps for a handful of entries takes half an hour
- [REGISTER-WRITE-EINVAL-68](REGISTER-WRITE-EINVAL-68.md): Writing the bug tracker's files sometimes fails with an invalid-argument error and leaves them half written
- [RELEASE-CHECKS-DROP-SPEC-POINTS-72](RELEASE-CHECKS-DROP-SPEC-POINTS-72.md): The v0.0.72-dev5 in-game check for dbg vanish leaves out its no-damage and fly-through-walls parts and asks for a lock to be picked, although vanish opens locks without a pick
- [RELEASE-PREFLIGHT-STOPPED-DEVRUN-INGEST-76](RELEASE-PREFLIGHT-STOPPED-DEVRUN-INGEST-76.md): The release check's world map step disagrees with its tracker step when the reused build stopped before its image
- [RELEASE-ROUTE-NO-LOOKBOOK-69](RELEASE-ROUTE-NO-LOOKBOOK-69.md): The release route did not run the look book of confirmed behaviour on the release image, though every development snapshot's delivery does
- [RELEASE-ROUTE-REGISTER-COPY-STALE-70](RELEASE-ROUTE-REGISTER-COPY-STALE-70.md): A finding filed while the release route runs makes the route's second check stop: the release tree's copy of the bug register is older than the work list
- [RELEASE-ROUTE-SHIPPED-STEP-SILENT-SKIP-69](RELEASE-ROUTE-SHIPPED-STEP-SILENT-SKIP-69.md): The release route skipped the step that records which work items a release carries, without a message, when it was started without that step's two arguments
- [RELEASE-ROUTE-SOURCE-UNPINNED-78](RELEASE-ROUTE-SOURCE-UNPINNED-78.md): The release script chose the source archive for the playtest upload by a file name pattern, so an older version's archive could have been uploaded
- [RELEASE-STALL-HELD-QUESTION-77](RELEASE-STALL-HELD-QUESTION-77.md): A ready release waited for hours on a question that was held unsent overnight and could have been decided by the release coordination itself
- [RELEASE-WORKING-VERSION-ISOLATION-39](RELEASE-WORKING-VERSION-ISOLATION-39.md): Publishing an earlier release reads the next development version record
- [RELEASE-WS-BASELINE-VERSION-33](RELEASE-WS-BASELINE-VERSION-33.md): Every new VERSION failed the whitespace preflight until a docs/PATCH-v<VERSION>.json was made by hand
- [REVIEWER-HANDOFFS-NOT-PICKED-UP-77](REVIEWER-HANDOFFS-NOT-PICKED-UP-77.md): Changes handed in for review as patch files were not picked up, and several of them are missing from the v0.0.77-dev6 line
- [ROADMAP-HEADLINE-SPACES-DROPPED-ON-FAULT-72](ROADMAP-HEADLINE-SPACES-DROPPED-ON-FAULT-72.md): The road's first line stops saying that every space is in the game when an open fault holds a land row at partial
- [ROADMAP-MOVE-MEASURE-LOOP-73](ROADMAP-MOVE-MEASURE-LOOP-73.md): The road's measure and a feature row's move back each refused until the other had run, when a fault on a playing row was filed beside others
- [ROADMAP-WORLDS-ROWS-OVERLAP-73](ROADMAP-WORLDS-ROWS-OVERLAP-73.md): The roadmap's world rows count the same places twice and call five of them finished while their faults sit on the other rows
- [ROOM-RESIDENTS-NOT-CACHED-48](ROOM-RESIDENTS-NOT-CACHED-48.md): The room stages bake every resident again on every run: 26 s of a 39 s rerun with every room unit reused
- [ROUTE-CHECKS-TWO-WRITERS-77](ROUTE-CHECKS-TWO-WRITERS-77.md): The route checks list was rewritten by two tools that disagree: one checked against an older map without rocks, the other dropped the debug-help label of walked routes
- [ROUTE-UPLOAD-AFTER-PUSH-67](ROUTE-UPLOAD-AFTER-PUSH-67.md): The release route's upload to the download site is refused when the release was published on the code host first
- [ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77](ROUTE-WALK-DEATH-CAUSE-NOT-NAMED-77.md): A failed route walk reports a death without naming what caused it
- [ROUTE-WALK-DETOUR-LEAVES-LINE-77](ROUTE-WALK-DETOUR-LEAVES-LINE-77.md): The route checker's way around an obstacle can leave the drawn line by hundreds of units
- [ROUTE-WALK-RESUMED-HELP-NOT-READ-77](ROUTE-WALK-RESUMED-HELP-NOT-READ-77.md): A resumed route walk could be recorded as a plain pass when debug help was switched on between its attempts
- [ROUTE-WALK-SWIM-POINT-NO-WAY-77](ROUTE-WALK-SWIM-POINT-NO-WAY-77.md): The route checker finds no way to the first point in the water off the Khuul dock, so swimming routes stop there
- [SANDBOX-GUARD-SAME-COMMIT-SECOND-CLONE-76](SANDBOX-GUARD-SAME-COMMIT-SECOND-CLONE-76.md): The sandbox check reports work beyond a sandbox's branch when a second clone lists that same branch at the same commit
- [SCRIPT-EDITOR-SAVEAS-OVERFLOW-OVERWRITES-77](SCRIPT-EDITOR-SAVEAS-OVERFLOW-OVERWRITES-77.md): Save As in the script editor can write over the original file when the new name is longer than the field allows
- [SERIAL-DISCONNECT-DROPS-QUEUED-COMMAND-78](SERIAL-DISCONNECT-DROPS-QUEUED-COMMAND-78.md): Closing the Toolkit's serial link right after queuing a console command can drop that command without sending it or saying so
- [SERIAL-LOG-GAP-ENDS-SESSION-78](SERIAL-LOG-GAP-ENDS-SESSION-78.md): A burst of console output that the game has already dropped from its memory ends the serial session instead of leaving a marked gap
- [SERIAL-QUEUED-NOTICE-STAYS-78](SERIAL-QUEUED-NOTICE-STAYS-78.md): After a link that drops right behind an accepted command the page goes on naming that command as waiting
- [SERIAL-RELOAD-LOSES-PAIRING-78](SERIAL-RELOAD-LOSES-PAIRING-78.md): Reloading the Serial page leaves its helper bound to the page that is gone, and no other page can take over
- [SESSION-AW-VIEW-IN-SOLID-54](SESSION-AW-VIEW-IN-SOLID-54.md): The session tooling's aw_view puts the camera outside the room or inside a wall without a warning
- [SESSION-CONFIG-END-KEY-IS-HELP-77](SESSION-CONFIG-END-KEY-IS-HELP-77.md): Test sessions map the End key to Amiga Help because their emulator configuration leaves out the preset's key lines
- [SETTLEMENT-SWEEP-TABLE-VERSION-68](SETTLEMENT-SWEEP-TABLE-VERSION-68.md): The settlement sweep check reads only the first version of the teleport place table, so it refuses the table every image has written since v0.0.66
- [SHORTCUT-SCAN-MISSES-SPELLINGS-77](SHORTCUT-SCAN-MISSES-SPELLINGS-77.md): The playthrough shortcut scan could miss a debug command written with extra spaces or quotes
- [SHOWSTOPPER-HOOK-EARLY-CHECK-ALARM-69](SHOWSTOPPER-HOOK-EARLY-CHECK-ALARM-69.md): A by-hand early release check that reported its expected problems was sent to the maintainer as a blocked, waiting-for-him alarm with speech, though nothing waited on him
- [SHOWSTOPPER-HOOK-READ-TEXT-AS-RELEASE-STOP-70](SHOWSTOPPER-HOOK-READ-TEXT-AS-RELEASE-STOP-70.md): The show-stopper hook took release-failure lines found in a file read in the session (its own test cases) as a stopped release and asked for a wake-up alarm, though no release ran
- [SHOWSTOPPER-HOOK-WITHDRAWN-BOX-LOOPS-70](SHOWSTOPPER-HOOK-WITHDRAWN-BOX-LOOPS-70.md): A next-step question box withdrawn later in the same turn kept the session's turn end refused, and the refusal repeated on every retry, so the session was held for many turns
- [SMOKE-START-ENTER-MENU-52](SMOKE-START-ENTER-MENU-52.md): An engine smoke script started with START enter can stay in the main menu: its Return skipped the intro movie instead
- [STALL-HOOK-WAKER-DOWN-AFTER-REARM-70](STALL-HOOK-WAKER-DOWN-AFTER-REARM-70.md): Right after each re-arm the session's stall hook reported the waker as down, with a heartbeat age of about 57 years
- [STALL-WATCH-LEFTOVER-AGE-WRONG-69](STALL-WATCH-LEFTOVER-AGE-WRONG-69.md): The development process watch reported a short-lived test compile as running for decades and as a leftover to end
- [STUCK-WATCH-NIGHT-BY-HOUR-ONLY-68](STUCK-WATCH-NIGHT-BY-HOUR-ONLY-68.md): The stall watcher judged night only by the clock, so an alert the session had not yet acknowledged still reached the maintainer after night mode was switched on in the evening
- [TEST-CHIMPORT-POOL-COPY-MODE-48](TEST-CHIMPORT-POOL-COPY-MODE-48.md): test_chimport_pool's copy-mode reuse test fails in the gate container: the units are computed again
- [TEST-TOOLKIT-LINE-TIED-VERSION-49](TEST-TOOLKIT-LINE-TIED-VERSION-49.md): The Toolkit fold test tied the Toolkit line (Last updated with AmiWind vX) to VERSION: the v0.0.50-dev1 bump failed gate 3840 although the Toolkit had not changed
- [TICKET-RECEIPT-REPEATS-WORKER-TICKET-73](TICKET-RECEIPT-REPEATS-WORKER-TICKET-73.md): The internal ticket receipt kept listing one helper's filing again at every later step
- [TODO-CHECK-SCRATCH-COPY-69](TODO-CHECK-SCRATCH-COPY-69.md): The work-list check kept the checked copy of a test list under the name of a real list, so a later check of a real list with that name would report items as lost
- [TODO-SHIPPED-COUNTS-REVERTED-MERGE-72](TODO-SHIPPED-COUNTS-REVERTED-MERGE-72.md): The tracker step of a delivery marks an item shipped when its merge is in the range even though the merge was reverted
- [TODO-STARTED-EMPTY-BLOCKS-START-72](TODO-STARTED-EMPTY-BLOCKS-START-72.md): Setting a work item in progress is refused when the item carries an empty start time
- [TOOLING-HEADLESS-BROWSER-31](TOOLING-HEADLESS-BROWSER-31.md): No headless browser in the Docker images: Toolkit screenshots cannot be made in Docker
- [TOOLKIT-COPY-ONE-CELL-57](TOOLKIT-COPY-ONE-CELL-57.md): The world map's copy-cells button is disabled when only one cell is clicked
- [TOOLKIT-CULL-DIAGNOSTICS-38](TOOLKIT-CULL-DIAGNOSTICS-38.md): Collision-only diagnostics disable terrain culling preview
- [TOOLKIT-ELIGIBLE-RELEASE-STALE-64](TOOLKIT-ELIGIBLE-RELEASE-STALE-64.md): The CHIM Progress Tracker headline says eligible for a release six versions old
- [TOOLKIT-GALLERY-PAGINATION-73](TOOLKIT-GALLERY-PAGINATION-73.md): The Toolkit gallery has no page buttons for a long list, only a Show more button at the bottom
- [TOOLKIT-HEADLINE-EXPANSIONS-NOT-STARTED-67](TOOLKIT-HEADLINE-EXPANSIONS-NOT-STARTED-67.md): The Toolkit headline calls Mournhold and Solstheim not started while the view switch above the map shows 89 of 96 Mournhold rooms and 99 of 101 Solstheim rooms in the game
- [TOOLKIT-HEADLINE-ROWS-INLINE-64](TOOLKIT-HEADLINE-ROWS-INLINE-64.md): The CHIM Progress Tracker headline shows its rows for each land and the build as one run-on line in Firefox
- [TOOLKIT-HEADLINE-ROWS-OVERFLOW-64](TOOLKIT-HEADLINE-ROWS-OVERFLOW-64.md): The CHIM Progress Tracker headline rows run off the right edge and its summary cannot be folded
- [TOOLKIT-HELP-BUTTON-INERT-64](TOOLKIT-HELP-BUTTON-INERT-64.md): The round question mark in the Toolkit header does nothing when clicked
- [TOOLKIT-INSPECTOR-EXPORT-VERSION-64](TOOLKIT-INSPECTOR-EXPORT-VERSION-64.md): The Polycount inspector JSON copy names program version 0.0.38 on every later release
- [TOOLKIT-LEGEND-STATES-UNCLEAR-48](TOOLKIT-LEGEND-STATES-UNCLEAR-48.md): The CHIM Progress Tracker legend is confusing: 15 status buttons, half of them always 0, and open ocean labelled not in the game for cells that are
- [TOOLKIT-LOCAL-CHIM-CELL-NO-MAP-67](TOOLKIT-LOCAL-CHIM-CELL-NO-MAP-67.md): On a CHIM cell in the game, the Toolkit offers no map: the World tab says the Local view is 2D only, the Local tab asks for its terrain file (island-cells.json) by hand, its map list is empty and its Show in 3D button does nothing
- [TOOLKIT-MAP-SCALING-36](TOOLKIT-MAP-SCALING-36.md): The CHIM Progress Tracker map scales badly: a small box in the middle with inner scrollbars, controls far away, the island cropped
- [TOOLKIT-MONITOR-BLIND-PHASES-36](TOOLKIT-MONITOR-BLIND-PHASES-36.md): The Toolkit Monitor shows nothing during silent build phases: no activity, no phases, no time since the last log line
- [TOOLKIT-MONITOR-FOLLOW-NOT-DEFAULT-49](TOOLKIT-MONITOR-FOLLOW-NOT-DEFAULT-49.md): The Toolkit Monitor did not follow the newest running build on a load or a reload: follow latest started off and the page link pinned the old run
- [TOOLKIT-MONITOR-NO-MEMORY-55](TOOLKIT-MONITOR-NO-MEMORY-55.md): Requested: the Toolkit build monitor shows the build's memory: RAM used and available, a memory curve beside the cores, the peak
- [TOOLKIT-NOW-RUNNING-STALE-RUNS-77](TOOLKIT-NOW-RUNNING-STALE-RUNS-77.md): The Toolkit header's running panel lists builds from weeks ago that ended without a result as still starting
- [TOOLKIT-OWN-VERSION-NO-GIT-UNCHECKED-73](TOOLKIT-OWN-VERSION-NO-GIT-UNCHECKED-73.md): In a source tree without git history the checks do not judge the Toolkit's own version: a Toolkit change that left its own version at the previous release's passes the test suite
- [TOOLKIT-PAINT-SEA-CELLS-48](TOOLKIT-PAINT-SEA-CELLS-48.md): Paint and the rectangle select on the World map skip sea cells, so their properties cannot be copied
- [TOOLKIT-PROGRESS-FILE-REFETCHED-64](TOOLKIT-PROGRESS-FILE-REFETCHED-64.md): The World Map fetches and parses the whole 109 MB tracker file every 10 seconds
- [TOOLKIT-RELOAD-WORLD-55](TOOLKIT-RELOAD-WORLD-55.md): A reload of the Toolkit always opened the World tab instead of the tab that was open
- [TOOLKIT-RESULTS-NO-OPEN-55](TOOLKIT-RESULTS-NO-OPEN-55.md): Requested: a build in the monitor's Recent builds and gates list opens that run with one click
- [TOOLKIT-SERVE-SOCKET-BUFFER-57](TOOLKIT-SERVE-SOCKET-BUFFER-57.md): The Toolkit server stops for good on one transient socket error while heavy builds run
- [TOOLKIT-SERVED-COPY-WHOLE-AGAIN-74](TOOLKIT-SERVED-COPY-WHOLE-AGAIN-74.md): The Toolkit's served copy of a build writes every file again, one at a time, although most are unchanged since the previous copy
- [TOOLKIT-STALE-DOT-FOR-INGESTED-DATA-48](TOOLKIT-STALE-DOT-FOR-INGESTED-DATA-48.md): The World map status dot says stale for finished ingested data
- [TOOLKIT-STATUS-STALE-BY-CLOCK-64](TOOLKIT-STATUS-STALE-BY-CLOCK-64.md): The World Map status strip says stale for data that covers the newest delivered build
- [TOOLKIT-TIMELINE-CORES-TOP-48](TOOLKIT-TIMELINE-CORES-TOP-48.md): Toolkit Monitor stage timeline: the top of the cores line ran into its label, so the peaks could not be seen
- [TOOLKIT-VERSION-CHECK-NO-GIT-64](TOOLKIT-VERSION-CHECK-NO-GIT-64.md): The Toolkit version check passes in a source tree without git history, so the gate lets a stale Toolkit version line through and the dev delivery stops after the build
- [TOOLKIT-WORLD-MAP-FRAME-LOOP-64](TOOLKIT-WORLD-MAP-FRAME-LOOP-64.md): The World Map vanished in Firefox after the frame was sized to its own content
- [TOOLKIT-WORLD-MAP-NESTED-SCROLL-64](TOOLKIT-WORLD-MAP-NESTED-SCROLL-64.md): The World Map scrolls as separate boxes: the headline stays while the map frame scrolls, and the wheel over the map never scrolls the page
- [TRACK-AREA-HINT-OUTSIDE-KEYS-MISSING-70](TRACK-AREA-HINT-OUTSIDE-KEYS-MISSING-70.md): The intake's area hint named only the roadmap's feature lines, so the outside parts such as tooling and builder were never offered
- [TRACK-CONFIG-TREE-STALE-73](TRACK-CONFIG-TREE-STALE-73.md): The tracker checks read the feature rows of an old development line, so a row moved in the current one still counted as playing
- [TRACK-FIX-EVIDENCE-UNTESTED-GATE-70](TRACK-FIX-EVIDENCE-UNTESTED-GATE-70.md): The fix record accepted a gate that ran on the working folder instead of an export of the commit
- [TRACK-FIXED-CLOSES-BIG-HOME-74](TRACK-FIXED-CLOSES-BIG-HOME-74.md): Marking one register entry fixed closes its whole work item, even when the item holds other open work
- [TRACK-FIXED-CLOSES-UMBRELLA-HOME-69](TRACK-FIXED-CLOSES-UMBRELLA-HOME-69.md): The tracker's fix command marks a work item done when any one of its bugs is fixed
- [TRACK-FIXED-DONE-BEFORE-SHIPPED-69](TRACK-FIXED-DONE-BEFORE-SHIPPED-69.md): Recording a fix marks its work item done at once, while the bug entry waits for a shipped build, so the tracker check refuses every gate in between
- [TRACK-FIXED-STEPS-WHOLE-HOME-68](TRACK-FIXED-STEPS-WHOLE-HOME-68.md): Recording a fix of one register entry through its planning item marks every other entry of that item as fixed by the same commit
- [TRACK-FIXED-UMBRELLA-STEPS-ALL-67](TRACK-FIXED-UMBRELLA-STEPS-ALL-67.md): Marking one fault fixed through the tracker intake marked every fault of its plan item fixed when that item groups many
- [TRACK-HALF-FILED-NO-RECOVERY-70](TRACK-HALF-FILED-NO-RECOVERY-70.md): A filing stopped between its register half and its plan half had no named recovery, and running it again was refused
- [TRACK-INTAKE-QUEUE-TIMEOUT-69](TRACK-INTAKE-QUEUE-TIMEOUT-69.md): Filings into the bug tracker queue behind each other and are refused after fifteen minutes when several are made at once
- [TRACK-LOOKUP-RECALL-AGE-MINUTES-UNREAD-70](TRACK-LOOKUP-RECALL-AGE-MINUTES-UNREAD-70.md): The intake's look-up said the search index stated no age whenever the index was two minutes or more old
- [TRACK-NEW-REGISTER-BEFORE-TODO-68](TRACK-NEW-REGISTER-BEFORE-TODO-68.md): A fault filed through the tracker intake stays without its planning item while the register renders, and an item made by hand in that time makes the intake refuse its own item as a duplicate
- [TRACK-PROBE-NO-FEATURE-TREE-72](TRACK-PROBE-NO-FEATURE-TREE-72.md): A fault filed while the register is busy is refused because the form check cannot read the feature tree
- [TRACK-PROBE-SCRATCH-INDEXERROR-72](TRACK-PROBE-SCRATCH-INDEXERROR-72.md): The early check of a new bug report on a scratch copy of the register stopped with an index error for every report, so reports reached the register without that check
- [TRACK-RECEIPT-WORDS-HOLD-DESCRIPTIONS-70](TRACK-RECEIPT-WORDS-HOLD-DESCRIPTIONS-70.md): The end-of-turn tracker check held turns on plain descriptions of the trackers as if they claimed a filing without a ticket
- [TRACK-SEEN-AFTER-FIX-OLD-STEPS-70](TRACK-SEEN-AFTER-FIX-OLD-STEPS-70.md): A bug still open with the steps of its fix and seen again after that fix kept the old steps as its current fix
- [TRACK-SELFTEST-TICKETS-REACH-RECEIPT-70](TRACK-SELFTEST-TICKETS-REACH-RECEIPT-70.md): The tracker intake's self-test printed its test filings as real ticket lines, and the receipt check took them for real ones
- [TRACK-STEP-BATCH-SHARED-FILE-RACE-72](TRACK-STEP-BATCH-SHARED-FILE-RACE-72.md): Two batches of closure steps waiting for the register at the same time overwrote each other's list, so one batch's steps were applied under the other's name and one step was lost
- [TRACK-STEP-PRIVATE-PATH-NOT-REFUSED-69](TRACK-STEP-PRIVATE-PATH-NOT-REFUSED-69.md): A private folder path in a closure step's text reaches the public bug pages; only the release check stops it
- [TRACK-STEP-REFUSED-BUT-WRITTEN-72](TRACK-STEP-REFUSED-BUT-WRITTEN-72.md): The tracker intake reports a closure step as not written when the register tool failed after writing it
- [TRACK-STEP-TICKET-DONE-BESIDE-OPEN-73](TRACK-STEP-TICKET-DONE-BESIDE-OPEN-73.md): The tracker's confirmation step closed the work item, failed to set the bug fixed, and printed a ticket showing the item done beside the bug still open
- [TRACK-TODO-WRITE-NOT-FLUSHED-70](TRACK-TODO-WRITE-NOT-FLUSHED-70.md): Plan file writes were not flushed to the disk before the replace, and every write stored another full backup even when nothing changed
- [TRACK-TOOLS-CONTAINER-ROOT-RELATIVE-70](TRACK-TOOLS-CONTAINER-ROOT-RELATIVE-70.md): A tracker tool run inside the build tool container wrote its cache into a stray folder in the project root
- [TRACK-UPDATE-MOVED-ITEM-FIRST-68](TRACK-UPDATE-MOVED-ITEM-FIRST-68.md): Updating a work item whose id also exists as a moved copy in an older version file wrote the note into the old moved copy instead of the live item
- [TRACK-UPDATE-SET-LAST-ONLY-68](TRACK-UPDATE-SET-LAST-ONLY-68.md): The tracker intake's update command applied only the last of several field options and dropped the others without a message
- [TRACKER-AREA-CELLS-RUN-WIDE-42](TRACKER-AREA-CELLS-RUN-WIDE-42.md): The CHIM tracker gives every area of a build all of the build's cells: Balmora holds 811 cells, so an area or shipped-towns plan selector takes most of the island
- [TRACKER-CHECK-LOG-LOST-ARCHIVED-72](TRACKER-CHECK-LOG-LOST-ARCHIVED-72.md): The tracker check reports filed entries as lost when they were archived or renamed
- [TRACKER-CHIM-COUNT-STALE-44](TRACKER-CHIM-COUNT-STALE-44.md): The CHIM progress tracker still reports 1,193 of 1,436 cells after a build with every exterior cell: it counts audits over both islands, not what the build put on CHIM
- [TRACKER-CHIM-LINK-MERGE-33](TRACKER-CHIM-LINK-MERGE-33.md): A merge dropped the CHIM Engine tracker link from the register; the integration head fails a tracker test
- [TRACKER-CHIM-PAGE-REPORT-LINKS-55](TRACKER-CHIM-PAGE-REPORT-LINKS-55.md): The generated CHIM Engine tracker page links its report pages as bugs/bugs/<ID>.md: 45 links name no file
- [TRACKER-CHIM-PAGE-SIZE-48](TRACKER-CHIM-PAGE-SIZE-48.md): The generated CHIM tracker page reached 75 % of its 256 KiB release text limit
- [TRACKER-DISTRICTS-COUNTED-TWICE-67](TRACKER-DISTRICTS-COUNTED-TWICE-67.md): The progress tracker counts Mournhold's five districts twice: as their open-terrain cells in the game and again as rooms not started
- [TRACKER-ENTRIES-WITHOUT-PAGES-67](TRACKER-ENTRIES-WITHOUT-PAGES-67.md): Half of the live bug entries have no report page: the category lists and links name them without a page to open (643 of 1307, 517 of them open, 207 from v0.0.66 and v0.0.67)
- [TRACKER-FIXED-LEFT-OPEN-36](TRACKER-FIXED-LEFT-OPEN-36.md): Fixed work whose bug entry stayed open (LAVA-NOT-IMPLEMENTED-33)
- [TRACKER-GUARD-SHIPPED-STEP-68](TRACKER-GUARD-SHIPPED-STEP-68.md): The tracker write guard counts the delivery chain's step that records what a build shipped as a write outside the intake
- [TRACKER-IN-GAME-SEA-LABELLED-OCEAN-48](TRACKER-IN-GAME-SEA-LABELLED-OCEAN-48.md): The cell tracker calls cells that are in the game ocean: cell -15,-8 stands alone in the sea on the World map
- [TRACKER-INCLUSION-NOT-RUN-SINCE-44-48](TRACKER-INCLUSION-NOT-RUN-SINCE-44-48.md): The inclusion ledger was not refreshed after v0.0.44-dev1 and the Toolkit headline still names v0.0.41
- [TRACKER-INTERIORS-IN-GAME-COUNT-64](TRACKER-INTERIORS-IN-GAME-COUNT-64.md): The tracker data counts 59 of 1,123 Vvardenfell interior rooms as in the game on CHIM rooms, while the builds since v0.0.48 convert almost all of them
- [TRACKER-INTERIORS-NOT-SHOWN-48](TRACKER-INTERIORS-NOT-SHOWN-48.md): The CHIM Progress Tracker does not show the interiors: no room list, no counts per island and state, and 16 rooms with no entrance area left out of every batch
- [TRACKER-MAP-BLANK-31](TRACKER-MAP-BLANK-31.md): World progress map vanished when the mouse moved over it
- [TRACKER-OCEAN-CELL-ISLAND-BASE-ONLY-68](TRACKER-OCEAN-CELL-ISLAND-BASE-ONLY-68.md): An open-sea cell measured by the CHIM import is always counted as Vvardenfell's, so Solstheim's open-sea cells get the wrong island in the progress tracker
- [TRACKER-OCEAN-COUNTED-DONE-36](TRACKER-OCEAN-COUNTED-DONE-36.md): The tracker counts the 867 open-ocean cells as done, although the engine does not place the ocean chunk yet
- [TRACKER-OPEN-ENTRIES-STALE-41](TRACKER-OPEN-ENTRIES-STALE-41.md): Register entries stayed open after their fixes shipped: 738 of 842 entries open before the audit of 16 October 2026
- [TRACKER-PRESENTED-CELLS-UNKNOWN-67](TRACKER-PRESENTED-CELLS-UNKNOWN-67.md): The CHIM tracker knew none of Mournhold's presented cells: with no LAND record and no census row they were not in its data, and their conversion results were ignored
- [TRACKER-REGISTER-LINK-MERGE-33](TRACKER-REGISTER-LINK-MERGE-33.md): An integration merge dropped the CHIM Engine tracker link from the bug register
- [TRACKER-REGISTER-SIZE-33](TRACKER-REGISTER-SIZE-33.md): The bug register outgrew the release text-file size limit
- [TRACKER-REGISTER-SIZE-36](TRACKER-REGISTER-SIZE-36.md): The live register bugs.json reached 75 % of its 1 MiB release text limit; the size warning was raised to 85 % until a second archive rotation
- [TRACKER-RELEASE-HEADROOM-MISSING-42](TRACKER-RELEASE-HEADROOM-MISSING-42.md): The CHIM tracker keeps no memory headroom per cell from a full build, and older CHIMport results replace a newer full build's audits: every headroom figure dates from the v0.0.36-v0.0.40 builders
- [TRACKER-ROOM-MAPS-NOT-READY-67](TRACKER-ROOM-MAPS-NOT-READY-67.md): The progress tracker counts the two opening rooms (the prison ship and the Census and Excise Office) as not ready although both are in the game
- [TRACKER-SEA-CELL-LAND-GREEN-57](TRACKER-SEA-CELL-LAND-GREEN-57.md): The world map paints in-game sea cells land-green in its build view: a lone tile at -15,-8 looks like leftover land
- [TRACKER-SEA-CELL-SET-36](TRACKER-SEA-CELL-SET-36.md): The CHIM tracker's island view leaves out 37 land cells that hold only terrain and sea; one is labelled Solstheim
- [TRACKER-STAMP-BLOCKS-WORKER-GATES-68](TRACKER-STAMP-BLOCKS-WORKER-GATES-68.md): After the main line takes a new development version, every other branch's pre-check is refused until that version is published
- [TRACKERS-COUNT-MOURNHOLD-OUT-67](TRACKERS-COUNT-MOURNHOLD-OUT-67.md): The script tracker and the CHIM progress tracker still count Mournhold as not in the game: 187 Tribunal scripts are listed as add-on only and Mournhold's exterior shows 0
- [VERSION-BUMP-TOOLKIT-VERSION-SEPARATE-71](VERSION-BUMP-TOOLKIT-VERSION-SEPARATE-71.md): A version change updates the Toolkit's version file without moving the Toolkit's own version, so the dev chain stops at its first check
- [WAKE-INBOX-TORN-LINE-BLINDS-READERS-70](WAKE-INBOX-TORN-LINE-BLINDS-READERS-70.md): A record cut off at the end of a line-per-record list file swallowed the next record, and one such line left the list empty for every reader
- [WIN-02](WIN-02.md): Cancelled Windows stage leaves child workers alive
- [WORKER-HANDBACKS-LEFT-OUT-OF-LINE-73](WORKER-HANDBACKS-LEFT-OUT-OF-LINE-73.md): Two finished and checked debug command branches were left out of the development line

<!-- END GENERATED CATEGORY -->
