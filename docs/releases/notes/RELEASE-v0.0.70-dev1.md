# AmiWind v0.0.70-dev1 (in development)

_Last updated with AmiWind v0.0.70-dev1 (28 November 2026)._

Development snapshot, 28 November 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.69: Fix The World After You Put It Together](RELEASE-v0.0.69.md).

The first snapshot of v0.0.70 (title to come). It opens the line after v0.0.69 and takes the first of the open entries
of that version's list, the small game rules first: a Water Walking cast far below the surface is turned down, walking
into a storm's wind is slower and walking with it faster, and the journal's Topics open on the original's letter index.
It also records which entries of earlier versions were checked in play on the v0.0.69 build on 28 November 2026 and are
confirmed fixed. Its emulator presets, `AmiWind-v0.0.70-dev1-FS-UAE.fs-uae` and `AmiWind-v0.0.70-dev1-WinUAE.uae`, both
start with 32 MB of Fast RAM, which the game needs. Each of the three changes below is covered by tests and the gate of
its commit; none has been seen in play yet, and the checklist lists what to look at.

## New since v0.0.69

### Magic

- **A Water Walking cast is turned down when its target is far below the surface or cannot rise to it.** A Water Walking
  effect that lands on someone whose feet are more than 1.9 body heights under the water, or who has no way up to the
  surface (a roof, a ledge, ice), does not take: the player reads the game's own line, "You cannot cast this effect right
  now.", and the other effects of the same spell still land. Before, the effect was applied at any depth and lifted the
  player to the surface. The check runs once for each Water Walking effect that lands (a spell, a potion, a scroll, an
  enchanted item), on the player and on the people and creatures it lands on, never every frame
  ([WATER-WALKING-DEEP-CAST-NOT-REFUSED-68](../../bugs/WATER-WALKING-DEEP-CAST-NOT-REFUSED-68.md);
  [the rule](../../PLAYER_MOVEMENT.md#water-walking)).

### Weather

- **Walking into a storm's wind is slower and walking with it is faster.** Outdoors in an ash storm, a blight storm or a
  blizzard, every walking move is scaled by the original's rule: the speed times one plus a quarter of the cosine between
  the wind and the move, so about three quarters of the pace straight into the wind, a quarter more straight with it and
  the same across it. It holds for the player and for every walking actor, and not indoors. The ash and the blight blow
  away from Red Mountain and a blizzard blows north. The quarter is the game's own setting; a build whose settings file
  lacks it uses the game's value, and a player with the superspeed cheat on keeps the old movement untouched
  ([STORM-WALK-NOT-SLOWED-68](../../bugs/STORM-WALK-NOT-SLOWED-68.md);
  [the weather page](../../DAY_NIGHT_AND_SKY.md),
  [the movement page](../../PLAYER_MOVEMENT.md)). The weathers' own sounds are still missing (see Known). The entry's
  third point, the guards' torches in an ash storm, was settled in v0.0.69: the people who carry a light keep it lit at
  night in an ash storm, as the original does ([the v0.0.69 notes](RELEASE-v0.0.69.md)).

### The journal

- **The journal's Topics open on the original's letter index.** The Topics button (or T) shows the letters A to Z in two
  columns, A to M on the left page and N to Z on the right, as the original does; a letter lists the topics that start
  with it, and a topic opens its page with what was heard about it. Tab steps back from a topic to its letter and from the
  letter to the index. Before, every topic stood in one long scrolling list
  ([JOURNAL-TOPIC-LETTER-INDEX-68](../../bugs/JOURNAL-TOPIC-LETTER-INDEX-68.md);
  [the journal page](../../WORLD_MAP_AND_JOURNAL.md)).

## Checked and confirmed fixed

On 28 November 2026 the open entries carried from earlier versions were checked against the fixes that already shipped,
on the v0.0.69 build at 32 MB Fast RAM. These are confirmed fixed in play; each was fixed in the version its entry names,
and each carries the closing step that supports it:

- **The walking residents no longer snap back, and the standing ones walk** (fixed in v0.0.69-dev6). In Seyda Neen 66
  resident walks were counted with none ended stuck, where the earlier snapshot's build had 63 stuck of 83; over the
  census minutes of Balmora and Seyda Neen 431 walking samples of 17 residents, Indrele Rathryon and Eldafire among them,
  show no step turned back, and every resident whose wander package tried to walk did walk
  ([NPC-WALK-RUBBERBAND-69](../../bugs/NPC-WALK-RUBBERBAND-69.md),
  [NPC-WANDER-NOT-EXECUTED-35](../../bugs/NPC-WANDER-NOT-EXECUTED-35.md),
  [AMBIENT-WALK-STUCK-COLLISION-54](../../bugs/AMBIENT-WALK-STUCK-COLLISION-54.md)).
- **A voiced character moves his mouth with his lines** (v0.0.69-dev6): the census clerk's talk pose follows each line's
  level, and so does the hall guard's greeting
  ([NPC-TALK-MOUTH-STILL-69](../../bugs/NPC-TALK-MOUTH-STILL-69.md)).
- **The sneak key toggles** (v0.0.69-dev6): one press crouches and slows the walk (54 to 41), the second stands up again,
  and the crouched body walks at the pace of the player's exact speed
  ([PLAYER-SNEAK-NOT-HELD-69](../../bugs/PLAYER-SNEAK-NOT-HELD-69.md),
  [PLAYER-GAIT-RATE-VELOCITY-STEPS-69](../../bugs/PLAYER-GAIT-RATE-VELOCITY-STEPS-69.md)).
- **The outdoor creatures are there** (v0.0.66-dev2 for the towns' own creatures and v0.0.67-dev2 for the regions): in the wild and in the towns they spawn, are drawn and fight; the
  release build placed every outdoor creature and levelled point of its region, town and water cells, and Seyda Neen counts
  53 creatures alive in every opening run of the later builds
  ([OUTDOOR-CREATURES-REGRESSION-66](../../bugs/OUTDOOR-CREATURES-REGRESSION-66.md),
  [CHIM-EXTERIOR-ACTORS-MISSING-46](../../bugs/CHIM-EXTERIOR-ACTORS-MISSING-46.md)).
- **The opening's dock guard** (v0.0.67-dev3 and v0.0.68-dev7): he greets a player who comes down the plank, the race
  choice opens, and he walks his route to the player and back to his post without standing inside a pier post or walking
  against the office door, in all 15 opening runs of the builds from v0.0.68-dev8 to v0.0.69
  ([PIER-GUARD-WALKS-INTO-DOOR-65](../../bugs/PIER-GUARD-WALKS-INTO-DOOR-65.md),
  [DOCK-GREETING-OUT-OF-REACH-67](../../bugs/DOCK-GREETING-OUT-OF-REACH-67.md)).
- **The prison ship's dishes stay in the scene** (v0.0.67-dev2): before the release papers nothing on the ship shows a
  name or an action line, the weapons crate keeps its items after the use key, and every dish, bucket and pillow in reach
  is still in place after the use key
  ([PRISON-SHIP-ITEMS-TAKEABLE-65](../../bugs/PRISON-SHIP-ITEMS-TAKEABLE-65.md)).
- **God mode holds across a map change** (v0.0.64-dev4; checked on 27 November 2026 on the v0.0.69-dev7 build): switched
  on in Seyda Neen, it still held after a teleport to Vivec and a fight in the arena
  ([GODMODE-LOST-ON-MAP-CHANGE-64](../../bugs/GODMODE-LOST-ON-MAP-CHANGE-64.md)).
- **The Ghostgate gate switches work with the use key** (v0.0.64-dev4): at the Ghostgate the player stood by each gate
  switch, the aim showed its name, the use key pressed it, and the portcullis rose from its resting height of 1408 to
  1617, on the south side and on the north side ([WORLD-BUTTONS-62](../../bugs/WORLD-BUTTONS-62.md)).

One entry is partly proven and stays open. The two guards of the opening hold their spears and fight with them (the
held weapon grips of people were confirmed earlier); the people's ranged weapons and the armed creatures are still to be
checked ([NPC-WEAPON-MESH-33](../../bugs/NPC-WEAPON-MESH-33.md)).

One entry was found to work as the original and is closed. People who see the player steal all shout, but only a
witness whose alarm is high reports the theft and turns hostile, as in the original: a house owner whose alarm is zero,
such as Astius Hanotepelus, only complains, while the people of the South Wall Cornerclub, whose alarm is 90 to 100,
report and attack. The actor records carry the alarm unchanged and the crime rules use the original's terms
([STEAL-WITNESS-NO-ATTACK-69](../../bugs/STEAL-WITNESS-NO-ATTACK-69.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.69-dev9](RELEASE-v0.0.69-dev9.md#in-game-checklist-for-this-snapshot) stands. None of the
following has been seen in play yet:

- **Water Walking, far below and near the surface.** At sea, cast a Water Walking spell or read a Water Walking scroll
  while swimming far below the surface, deeper than about two body heights: the game answers "You cannot cast this effect
  right now." and the player does not rise; a spell with another effect beside Water Walking still lands its other
  effect. Cast it again near the surface: it holds, the player stands, walks and runs on the water, and when it ends the
  player drops in and swims.
- **A storm's wind on the walk.** In Ald'ruhn, force an ash storm with `dbg weather ash` and walk east and then west on
  the same street: the wind blows away from Red Mountain, which lies to the east, so the walk east is slower, about a
  quarter, and the walk west faster, about a quarter, than the same walk in clear weather. Walk north and south and the
  pace is the clear one. The same holds for the people who walk the street, and does not hold indoors. A blizzard on
  Solstheim blows north, so walking south is the slower walk there and walking north the faster.
- **The journal's Topics.** Open the journal and press Topics: the letters A to Z stand in two columns. Open a letter
  that has topics, then a topic: its page opens with its links. Tab steps back to the letter's list and to the index, and
  Back on the index returns to the dated journal. A letter without topics lists none.

## Known in this build

- **The weathers have no sounds:** no rain, thunder, ash storm, blight storm or blizzard sound plays
  ([WEATHER-SOUNDS-MISSING-68](../../bugs/WEATHER-SOUNDS-MISSING-68.md)).
- **NPC weapon use does not follow the original yet** in its stance, attack types, reach, blocking and bows; the people's
  ranged weapons are not drawn or used as the original does
  ([ACTOR-RANGED-WEAPON-NOT-HELD-69](../../bugs/ACTOR-RANGED-WEAPON-NOT-HELD-69.md),
  [ACTOR-SHOTS-ONLY-AT-PLAYER-69](../../bugs/ACTOR-SHOTS-ONLY-AT-PLAYER-69.md)). An armed creature with a shield swings in an odd way, with the shield drawn on the striking
  hand and the hand-to-hand swing used in place of its weapon's attack
  ([CREATURE-SHIELD-ON-STRIKING-HAND-69](../../bugs/CREATURE-SHIELD-ON-STRIKING-HAND-69.md),
  [CREATURE-ARMED-SWINGS-HANDTOHAND-69](../../bugs/CREATURE-ARMED-SWINGS-HANDTOHAND-69.md)).
- **A cliff racer is hard to hit and to aim at:** its body is drawn 50 to 90 units above the point it is placed at, so a
  view aimed at it shows only a thin line below it
  ([CREATURE-RACER-BODY-ABOVE-POSITION-69](../../bugs/CREATURE-RACER-BODY-ABOVE-POSITION-69.md)).
- **The same tutorial box is shown twice in a row** after the papers
  ([TUTORIAL-BOX-SHOWN-TWICE-65](../../bugs/TUTORIAL-BOX-SHOWN-TWICE-65.md)).
- **On the Seyda Neen pier the player can end up standing in a solid by the census office door:** for a few seconds in
  some opening runs, for good in one play session
  ([PIER-CENSUS-DOOR-PLAYER-STUCK-69](../../bugs/PIER-CENSUS-DOOR-PLAYER-STUCK-69.md)).
- **The talk window has no Companion Share entry** for a companion, and there is no share window
  ([DIALOGUE-COMPANION-SHARE-MISSING-68](../../bugs/DIALOGUE-COMPANION-SHARE-MISSING-68.md)).
- **The open entries of v0.0.69's list stand,** the game rules first. The
  [Known list of v0.0.69-dev9](RELEASE-v0.0.69-dev9.md#known-in-this-build) and the lists before it stand, except what is
  fixed above. Every other open entry is in the [bug tracker](../../BUGS.md).
