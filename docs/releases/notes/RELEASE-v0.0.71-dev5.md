# AmiWind v0.0.71-dev5 (in development)

_Last updated with AmiWind v0.0.71-dev5 (1 December 2026)._

Development snapshot, 1 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.70: Weather The Storm](RELEASE-v0.0.70.md); previous snapshot: [v0.0.71-dev4](RELEASE-v0.0.71-dev4.md).

The fifth snapshot of v0.0.71 (title to come). It takes one fault of the whole game: the werewolf form drew no
reaction from the people around it. A player in werewolf form, or known as a werewolf, was neither attacked on sight nor
fled from; a guard came to arrest it and opened the talk of an arrest, and that talk could clear the bounty the change
of form had raised. People now react to a werewolf everywhere in the game, as the original's rules have it: they attack
it on sight, the weaker ones flee, and no guard arrests or talks to it. The change is fixed in the source, covered by
tests and the gate of its commit, and its console figures were checked in a scripted session in seven places on the
previous snapshot's image with the fixed engine; it is still to be seen in play on this snapshot's image, which is the
first to carry the alarm line, and the checklist lists what to look at. The snapshot also holds a tool that prunes the
build cache to what the kept build runs use. Its emulator presets, `AmiWind-v0.0.71-dev5-FS-UAE.fs-uae` and
`AmiWind-v0.0.71-dev5-WinUAE.uae`, both start with 32 MB of Fast RAM, which the game needs.

## New since v0.0.71-dev4

### The werewolf among people

- **People attack a werewolf on sight, and the weaker ones flee.** A person's Fight rating toward the player in werewolf
  form, or once known as a werewolf (a witness of a change of form, or the game's own scripts, make him known), gains the
  game setting iWerewolfFightMod, 100 in Tribunal and in Bloodmoon, so anyone who sees him attacks whatever its own
  Fight. A person below iWereWolfLevelToAttack (20) then flees, by the rule the game already had. Creatures gain nothing,
  as in the original. Before, a person whose Fight could not reach 100 was dropped from the fights for good and none was
  ever started; such people are now tried again when the werewolf's Fight comes into force, three a second.
- **No guard arrests a werewolf or talks to one.** The pursuit of an arrest starts on seeing a bounty at the crime
  threshold; a werewolf with the bounty of its change of form (1,000) drew that pursuit, and the arrest talk, which
  clears a bounty in the prisoner state's way, opened and cleared it. No guard now sets out to arrest a werewolf, a guard
  already on its way holds the talk, and the bounty stays for the change back. A guard joins a fight against a character
  a script turned into a werewolf, as it joins one against a creature, and such a character is no crime's victim: a blow
  on it is no assault and its death no murder.
- **The image carries the form's settings and lines.** The builder writes the werewolf's settings
  (iWerewolfFightMod, fCombatDistanceWerewolfMod, fWereWolfHealth, iWereWolfBounty) and the lines of the alarm and the
  refusal from Bloodmoon, which it had not read, so the box "You have been detected as a known werewolf." shows when
  a person sees a change. Earlier images show no box.
- **The rules hold in every place.** Nothing is tied to a map: towns and their rooms, the wilderness, Mournhold and
  Solstheim alike. `dbg combat` prints the Fight the werewolf adds now, whether the player is in the form or known, the
  fights it started and the flee settings, `chim actors ambient` the people without a package watched for it, and
  `aw_placed crime` the arrests held back.
- **What was seen in the scripted session** (the previous snapshot's image with the fixed engine, the console as the
  proof, the pictures weak): people attacked on sight in Seyda Neen (7 fights), Balmora (14), Arrille's Tradehouse, Mournhold
  (the Royal Guard, level 50), Raven Rock (1, few people there so early), the Skaal Village (8) and Ahemmusa Camp; the
  people below level 20 fled; no arrest talk opened (the guards' sight checks skipped rose from 22 to 267, arrests 0); the
  bounty stayed 1,000 in the form; in his own form he was still known, and the change back seen added another 1,000. A change
  nobody saw added nothing. The rules are in [Combat](../../COMBAT.md#a-werewolf-among-people-v0071)
  ([WEREWOLF-FORM-NO-REACTION-71](../../bugs/WEREWOLF-FORM-NO-REACTION-71.md)).

### The build

- **The build cache can be pruned to what the kept build runs use.** The caches only grew, so removing old run folders
  freed only part of the space they held. `tools/cache_prune.py` lists every cache entry that no kept run uses (a dry run
  that writes the list and proves that nothing a kept run uses is on it), removes only a fresh list on request and checks
  again afterwards; run folders are never touched
  ([the build cache](../../BUILD_CACHE.md#pruning-the-cache-to-the-kept-runs)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.71-dev4](RELEASE-v0.0.71-dev4.md#in-game-checklist-for-this-snapshot) stands, with those of
[v0.0.71-dev3](RELEASE-v0.0.71-dev3.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev2](RELEASE-v0.0.71-dev2.md#in-game-checklist-for-this-snapshot), of
[v0.0.71-dev1](RELEASE-v0.0.71-dev1.md#in-game-checklist-for-this-snapshot), of v0.0.70 and of their snapshots. Switch on
the developer commands first (`developer 1`). The subject of this list is how people react to a werewolf, so the pictures
are in first person (`dbg setpov 1`), aimed at the people who attack or run; `dbg all on` shows the overlay,
`aw_combat_readout 1` the combat readout and `dbg headlamp on` a light. Each place below is checked by the console
about 20 seconds after the change, with people in view. Nothing in this list has been seen in play on this snapshot's
image:

- **Set up past the character creation.** `dbg aw hors 0`, in play or from the main menu, starts a new game as Hors after
  the census at Seyda Neen's centre, so the prisoner state is over and no greeting forgives the bounty. Then
  `dbg god on` (after `dbg aw hors 0`, which clears it), so the player survives the attacks; do not switch notarget on,
  which would stop every attack. A teleport typed while the player is dead is refused
  ([DBG-TP-WHILE-DEAD-NO-MAP-71](../../bugs/DBG-TP-WHILE-DEAD-NO-MAP-71.md)), so a death ends the session.
- **A town: Seyda Neen.** Look at `getpccrimelevel` (0), then `dbg werewolf on`. The box "You have been detected as a known
  werewolf." should show within a few seconds when a person sees the change, which only this snapshot's image can do.
  After 20 seconds: the console has a line "Werewolf: ... seen ... reported (bounty +1000)" once for each change seen,
  `getpccrimelevel` prints 1000 and does not return to 0 while the form holds, `dbg combat` prints "Werewolf on sight:
  people's Fight +100 against you now" with the fights it started above 0 where people saw him, and `aw_placed crime`
  prints "a werewolf is not arrested" with the arrest talks held back; no dialogue window opens between the change and
  `dbg werewolf off`. The townsfolk (level under 20: Fargoth, the people in the street) should run and the guards
  fight. Look at a person who attacks, and at one who runs, in first person.
- **A second town: Balmora** (`dbg tp balmora`, arriving already in the form): the same figures; the guards of Hlaalu
  fight.
- **An interior with people: Arrille's Tradehouse** (`dbg tp "seyda neen, arrille's tradehouse"`): the people inside
  attack or flee as in the street, and no arrest talk opens.
- **Tribunal: Mournhold** (`dbg tp mournhold`): the Royal Guard (level 50) fights the werewolf; the people of the
  districts below level 20 flee.
- **Bloodmoon: Solstheim.** `dbg tp ravenrock` (few people stand about so early, and a change nobody sees adds no bounty),
  then `dbg tp skaal` (the Skaal Village: the honor guards and the villagers fight).
- **The wilderness: Ahemmusa Camp** (`dbg tp "ahemmusa camp"`): the Ashlanders attack or flee; creatures around it are
  not affected, which is the original's rule, so the picture shows people and creatures apart. `chim actors ambient`
  prints "werewolf: people's Fight +100 now" and the people watched for it.
- **Back in his own form.** `dbg tp seydaneen`, then `dbg werewolf off`. After 20 seconds he is still known (people's Fight
  +100 still counts), `getpccrimelevel` stays at 1000 or more, and a change back that a person sees raises it by another
  1000; a guard in sight now attacks him, since he is known.
- **Report.** For each place: whether people attacked and whether the weaker ones fled, whether any guard talked to the
  player in the form, whether the alarm box showed, the bounty before the change, after it and after the change back, and
  the console lines of `dbg combat` and `aw_placed crime`. A place where nobody reacted, with those lines, is the finding.

## Known in this build

The [Known list of v0.0.71-dev4](RELEASE-v0.0.71-dev4.md#known-in-this-build) and the lists it names stand, except what
is fixed above. Still open, or found while fixing the fault above:

- **Night Eye and the Detect effects do nothing:** the view does not brighten and the map shows nothing detected, for a
  potion, a spell, an enchantment and the werewolf form's own vision (Night Eye 25, and Detect Animal 4000 that shows
  the people on the map). Found by reading the source, not seen in play
  ([NIGHT-EYE-DETECT-NO-EFFECT-71](../../bugs/NIGHT-EYE-DETECT-NO-EFFECT-71.md)).
- **The werewolf form does not yet refuse what the original refuses:** the player in the form can still take items,
  open containers, read books and use activators, the camera keeps his own eye height with no werewolf overlay or field of
  view, and the HUD shows no werewolf icon. The image now carries the refusal line from Bloodmoon
  ([WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69](../../bugs/WEREWOLF-FORM-REFUSALS-VIEW-LEFT-69.md)).
- **A debug teleport typed while the player is dead is refused** with a message that no map holds the place, for places the
  image holds ([DBG-TP-WHILE-DEAD-NO-MAP-71](../../bugs/DBG-TP-WHILE-DEAD-NO-MAP-71.md)).
- **After a death in the Ulummusa mine the list of visible objects filled up** and some objects were not drawn
  ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)); it was met once more in the werewolf
  session after a death.
- **The werewolf fix is still to be seen in play:** its checks ran on the console, with few usable pictures, and the
  alarm box needs this snapshot's image
  ([WEREWOLF-FORM-NO-REACTION-71](../../bugs/WEREWOLF-FORM-NO-REACTION-71.md)).
- **Nine gauntlet hand parts stand 2.0 to 3.5 units off the arm they are worn on in third person,** on some races, and two
  gloves draw their third-person hands with 45 to 60 triangles, over the 32 the builder allows a hand: both are fixed in
  the source as far as they can be and still to be seen in play
  ([PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71](../../bugs/PLAYER-3P-GAUNTLET-WRIST-AT-CAP-71.md),
  [PLAYER-3P-GLOVE-PART-OVER-CAP-71](../../bugs/PLAYER-3P-GLOVE-PART-OVER-CAP-71.md)). The other gloves and gauntlets
  were seen at the wrist in play on the v0.0.71-dev4 image, in first person on three races and in third person on an Orc.
- **A knocked-out person is drawn lying about 18 units from where it stands** and jumps back to its place when it gets
  up; on a slope its body lies in or over the ground, as the dead ones did before v0.0.71-dev2
  ([ACTOR-KNOCKOUT-DRAWN-AWAY-71](../../bugs/ACTOR-KNOCKOUT-DRAWN-AWAY-71.md)).
- **Outdoor see-through faces are drawn as before:** the setting that fixes the rooms is left at the world's origin
  outdoors until the outdoor pictures are seen
  ([FENCE-PLACED-ORIGIN-68](../../bugs/FENCE-PLACED-ORIGIN-68.md)).
- **The see-through parts of tapestries, lanterns and cobwebs in rooms (v0.0.71-dev3) are still to be seen in play.**
  The hammocks' cloth and a body resting on a slope were seen in play on the v0.0.71-dev3 image
  ([HAMMOCK-CANVAS-NOT-DRAWN-70](../../bugs/HAMMOCK-CANVAS-NOT-DRAWN-70.md),
  [CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md)).
- **No outdoor creatures were met while roaming on the v0.0.70-dev7 image,** and scripted sessions did not reproduce it
  ([OUTDOOR-CREATURES-REGRESSION-66](../../bugs/OUTDOOR-CREATURES-REGRESSION-66.md)).
- **The body of the Dark Brotherhood attacker killed outdoors was empty,** where the original leaves his armour and
  weapon on it ([BODY-SEARCH-NOT-ACTOR-RECORD-70](../../bugs/BODY-SEARCH-NOT-ACTOR-RECORD-70.md)).
- **The stance check of the boot smoke does not run at the gate,** only in the delivery: the gate's own smoke image is
  older than the assembled third-person body.
- **The Bitter Coast trees are flat pictures:** bracket fungi that grow from a trunk float beside the tree, and a
  luminous russula right beside a tree often cannot be picked
  ([FUNGI-FLOATING-62](../../bugs/FUNGI-FLOATING-62.md),
  [HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47](../../bugs/HARVEST-SEYDA-TREE-SPRITE-BLOCKS-PICK-47.md),
  [CHIM-BC-TREE-PYRAMID-BOX-47](../../bugs/CHIM-BC-TREE-PYRAMID-BOX-47.md)).
- **The third-person stances with a weapon drawn are fixed in the source and still to be seen in play**
  ([PLAYER-READY-MOVEMENT-39](../../bugs/PLAYER-READY-MOVEMENT-39.md)).
- **A person's or creature's levelled carried items are picked once when the game is built,** where the original rolls them
  by the player's level when the actor is first met
  ([ACTOR-LEVELLED-ITEMS-BUILD-PICK-70](../../bugs/ACTOR-LEVELLED-ITEMS-BUILD-PICK-70.md)).
- **Moved to v0.0.71 by the v0.0.70 release,** still open: the jagged inland shoreline
  ([INLAND-SHORE-29](../../bugs/INLAND-SHORE-29.md));
  the container window's Take All and Close buttons, with too little room above and below them
  ([LOOT-WINDOW-LAYOUT-60](../../bugs/LOOT-WINDOW-LAYOUT-60.md));
  a scripted test session that stops after a long frame, confirmed fixed once and waiting for a second confirming run
  ([SESSION-STALL-AFTER-LONG-FRAME-62](../../bugs/SESSION-STALL-AFTER-LONG-FRAME-62.md));
  the gate's boot smoke, which now and then gets no remote control after boot
  ([GATE-SMOKE-NO-REMOTE-CONTROL-60](../../bugs/GATE-SMOKE-NO-REMOTE-CONTROL-60.md));
  and seven of the builder: parts of the image step on few cores
  ([BUILD-IMAGE-UNDERUSED-32](../../bugs/BUILD-IMAGE-UNDERUSED-32.md)), its map scan and ground check
  ([BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52](../../bugs/BUILD-IMAGE-SCAN-GROUND-UNDERUSED-52.md)), the room batches under
  their cores ([BUILD-ROOM-BATCHES-UNDERUSED-54](../../bugs/BUILD-ROOM-BATCHES-UNDERUSED-54.md)), the player bodies'
  bake, fixed and waiting for a build that bakes them
  ([BUILD-PLAYER-VIEW-UNDERUSED-48](../../bugs/BUILD-PLAYER-VIEW-UNDERUSED-48.md)), the NPC appearances baked again
  without their unit cache ([NPC-LIBRARY-NO-UNIT-CACHE-63](../../bugs/NPC-LIBRARY-NO-UNIT-CACHE-63.md)), unit keys that
  reach more than a unit reads ([BUILD-UNIT-KEYS-REACH-64](../../bugs/BUILD-UNIT-KEYS-REACH-64.md)) and the memory
  leases that kept a large build waiting behind the gates
  ([AW-LEASE-MEMORY-DEADLOCK-36](../../bugs/AW-LEASE-MEMORY-DEADLOCK-36.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
