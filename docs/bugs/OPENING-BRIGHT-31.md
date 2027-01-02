# OPENING-BRIGHT-31: the prison ship hold is brighter than the original

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 7 October 2026, in v0.0.31-dev2, a report (time not recorded) |
| Status reason | Fixed in v0.0.33; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the maintainer, on 8 October 2026, time not recorded, in v0.0.31 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | Prison ship hold lighting (opening scene) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 October 2026, in v0.0.31-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.33 |
| Severity | medium: Opening scene 1.2 to 2.5 times brighter than the original; no gameplay effect. |
| Family | Lighting, lamps and night (`lighting-night`) |
| Playtest version | v0.0.31-dev2 |
| From commit | source and engine unknown |
| CHIM engine version | none: legacy engine |
| Unknown because | the build receipt records no source commit (builds before v0.0.32-dev1 were assembled from earlier images, not by the repository builder) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-07: reported in v0.0.31-dev2
- 2026-10-09: OPENING-BRIGHT-31, OPENING-JIUB-LANTERN-32 and NPC-LIGHT-COHERENCE-32: the opening scene's light: The maintainer reports on CHIM Preview 1 (v0.0.32 content): the start end of the prison ship should be about half as bright with a yellow ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 9 October 2026](#status-9-october-2026)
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

## Status: 9 October 2026

Open: repaired in source (branch v0.0.33-ship-light), not yet in a built image. Proven in FS-UAE
on the v0.0.32 image with the prison ship map re-baked by the changed converter functions (see
"Verification"). Earlier status (7 October 2026): measured against the original, no repair.

## Symptom

The opening scene is "too bright"; it should be murky (maintainer, 7 October: about 0.4 of luma too
bright at the back of the hold, about 0.6 wanted there), with a warm lantern toward Jiub. Again on
CHIM Preview 1 (v0.0.32 content), 9 October: "we need current luma at that very end of the ship
where you're at with Jiub to ~0.5 of what it is and a yellow hue to the lamp above Jiub" (the
lantern is [OPENING-JIUB-LANTERN-32](OPENING-JIUB-LANTERN-32.md)).

## Where

The prison ship map's baked light (`tools/prepare_interior.py`, `tools/interior_lighting.py`).
Correction of the earlier note: the ship is not excluded from the interior luma setting; `dbg
luma` reports 1.2 in effect there (measured on the v0.0.32 image).

## How it happened

The ship's placed objects are baked by AmiWind's own offline bake (the map's own brushes are only
the dark sealing box; there are no light entities for the light compiler to use). That bake added
the cell's ambient (luma 64) everywhere and each lantern linearly to its radius, with no facing
term, and the interior luma setting 1.2 multiplies it at run time. Measured with headlamp off at
the same start pose (local 0 -35, clock 12:00), v0.0.32 against the original (OpenMW): the 3D
view is 1.67 to 2.42 times brighter (looking north 25.3 against 15.2 mean luma, at the lantern
31.5 against 13.0, at Jiub 27.3 against 14.6). v0.0.31-dev2 measured 1.2 to 2.5 times.

## Why it was not caught

The ship was never compared light by light with the original.

## Reproduction

New Game (or `dbg tp prisonship`), headlamp off; compare the hold with OpenMW at the same
position, heading and time.

## Repair

A per-cell bake profile (`interior_lighting.CELL_PROFILES`, used by every interior converter
through `cell_lighting`; cells without an entry bake byte for byte as before). The ship's entry:

- the original attenuation (`falloff: original`, [LIGHT-FALLOFF-31](LIGHT-FALLOFF-31.md): a third
  at the radius, fading out by twice the radius) and the facing term (a face turned away from a
  lamp gets none of it, as in the original);
- two box zones at the start end of the hold (local y below 0, soft edge 24 units): all light at
  0.71 and the ambient at a further 0.35, so the lanterns stand out of a darker hold. The 0.71
  was chosen from an in-game sweep of the static light multiplier on the re-baked map;
- warm faces and glowing lantern glass ([OPENING-JIUB-LANTERN-32](OPENING-JIUB-LANTERN-32.md)).

The wood colour asked for on 7 October (a warm table for the whole hold from its ambient colour)
is not part of this repair: only lantern-lit faces take the warm table.

## Verification

FS-UAE, standard profile, headlamp off, clock 12:00, start pose (local 0 -35 5): v0.0.32 image
(A) against the same image with the changed engine and the re-baked ship map (C), and OpenMW at
the same pose. Mean luma of the 3D view:

| View from the start | A v0.0.32 | C repaired | C / A | OpenMW | C / OpenMW |
| --- | --- | --- | --- | --- | --- |
| North (`aw_aim 90 0`) | 25.3 | 14.3 | 0.57 | 15.2 | 0.94 |
| Lantern (`aw_aim 51 -20`) | 31.5 | 12.8 | 0.41 | 13.0 | 0.98 |
| Jiub (`aw_aim 76 0`) | 27.3 | 15.1 | 0.55 | 14.6 | 1.04 |
| East (`aw_aim 0 0`) | 20.5 | 9.9 | 0.48 | - | - |
| South (`aw_aim 270 0`) | 12.8 | 6.1 | 0.47 | - | - |
| West (`aw_aim 180 0`) | 17.6 | 9.1 | 0.51 | - | - |

Mean over the six start views: 0.50 of v0.0.32; the three views also captured in OpenMW are 0.94
to 1.04 of the original. Tests: `tests/test_ship_light.py` (the profile, the zones, the original
falloff and facing term, every other cell's bake unchanged against the previous bake over random
faces).

## Prevention

The ship's start poses are in the original-versus-AmiWind capture set; cell lighting choices live
in one tested table.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.33 (a8c4639): ship bake profile (original falloff, facing term, darkening zones); FS-UAE start views 0.94-1.04 of OpenMW.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Lighting, lamps and night (`lighting-night`). Morrowind lights become Quake light entities baked by the light compiler and animated with lightstyles; night tables and dynamic lights follow the original. See [families](README.md#families).

- [ACTOR-KEEPS-OLD-DAYLIGHT-STANDING-79](ACTOR-KEEPS-OLD-DAYLIGHT-STANDING-79.md): Outdoors a person standing still can keep the daylight of an earlier hour
- [ANIMKIT-TORCH-STANDING-35](ANIMKIT-TORCH-STANDING-35.md): With the animation kit, guards hold their torch only while standing; walking and running drop it
- [BALMORA-LAMPS-DIM-31](BALMORA-LAMPS-DIM-31.md): Balmora's street lamps are far too dim at night
- [BLIZZARD-FLAKES-SLOWER-THAN-ORIGINAL-70](BLIZZARD-FLAKES-SLOWER-THAN-ORIGINAL-70.md): In a blizzard the falling snow drifts slowly, while the original's flakes fall about three times as fast on a slant along the wind
- [CENSUS-OFFICE-BRIGHT-32](CENSUS-OFFICE-BRIGHT-32.md): The Census and Excise Office walls are about twice as bright as the original
- [CHIM-EXTERIOR-FLAMES-MISSING-48](CHIM-EXTERIOR-FLAMES-MISSING-48.md): CHIM exteriors draw no fire: campfires, braziers, fire pits and flame lamps outdoors have no flame animation
- [CHIM-MESHLESS-LIGHTS-33](CHIM-MESHLESS-LIGHTS-33.md): Exterior lights without a mesh have no CHIM light path: 2,284 placed lights give no light in a CHIM frame
- [CHIM-ROOM-LIGHT-FLAT-48](CHIM-ROOM-LIGHT-FLAT-48.md): CHIM rooms light each placement at one level: Temple arch trims and Rithleen walls look flat and brighter than the room maps baked light
- [DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md): The 80 lights of Mournhold's five districts (77 street lamps and lanterns, 3 light sources without a model) give no light: no light table of the build carries them
- [DLIGHT-MODEL-TRANSFORM-25](DLIGHT-MODEL-TRANSFORM-25.md): Dynamic lights on translated or rotated models (caves) were placed in world coordinates where the surfaces need model-local ones
- [DLIGHT-WALLS-31](DLIGHT-WALLS-31.md): Torches barely light town walls at night
- [EMISSIVE-UNSHIPPED-31](EMISSIVE-UNSHIPPED-31.md): Glowing lantern glass never reached the shipped maps (only the Temple has it)
- [ENGINE-FLAME-LIGHT-KEY-WARNING-51](ENGINE-FLAME-LIGHT-KEY-WARNING-51.md): Every Seyda Neen load prints "aw_flame_light is not a field" ten times: the fire rows key no QuakeC field
- [FLAME-RANGE-NEAREST-32](FLAME-RANGE-NEAREST-32.md): A hearth fire shows only up close when many candles are nearer
- [GUARD-COLD-28](GUARD-COLD-28.md): Night-guard torches not admitted on cold visits
- [GUARD-TORCH-ALDRUHN-CYCLE-56](GUARD-TORCH-ALDRUHN-CYCLE-56.md): Ald'ruhn's guards do not carry torches by the day and night cycle (beside the temple at least)
- [GUARD-TORCH-BRIGHT-31](GUARD-TORCH-BRIGHT-31.md): Hlaalu guard torches over-bright at night
- [GUARD-TORCH-CHIM-FRAMES-44](GUARD-TORCH-CHIM-FRAMES-44.md): Outdoor guards carry no torch at night: the torch step never read the CHIM frame maps
- [GUARD-TORCH-CYCLE-29](GUARD-TORCH-CYCLE-29.md): Guard torch intermittently absent during night-cycle observation
- [HEART-CHAMBER-COLOURS-TURN-BROWN-72](HEART-CHAMBER-COLOURS-TURN-BROWN-72.md): Akulakhan's Chamber turns brown-grey instead of red during the end fight
- [INTERIOR-BAKE-UNIFORM-32](INTERIOR-BAKE-UNIFORM-32.md): Some interior bakes are uniform (lights possibly missing)
- [INTERIOR-FOG-UNUSED-51](INTERIOR-FOG-UNUSED-51.md): Interiors have no fog: the cell's fog colour and density are never used, so misty caves and tinted rooms show none
- [INTERIOR-LIGHT-29](INTERIOR-LIGHT-29.md): Interiors lack convincing local illumination
- [INTERIOR-NPC-LIGHT-29](INTERIOR-NPC-LIGHT-29.md): Census Office characters appear too dark under room lighting
- [INTERIOR-SUNLIGHT-COLOUR-51](INTERIOR-SUNLIGHT-COLOUR-51.md): The cell sunlight is baked as brightness only: Akulakhan's Chamber is lit grey where the original lights it red
- [INTERIOR-SUNLIGHT-UNBAKED-51](INTERIOR-SUNLIGHT-UNBAKED-51.md): Interiors are baked without their cell sunlight: Akulakhan's Chamber is nearly black where the original is lit red
- [LAMPS-FLICKER-31](LAMPS-FLICKER-31.md): Night lamps switch on and off while turning or walking
- [LAMPS-RANGE-31](LAMPS-RANGE-31.md): Only the nearest lamps light up at night
- [LIGHT-ENTITIES-UNWIRED-33](LIGHT-ENTITIES-UNWIRED-33.md): Morrowind lights are never turned into Quake light entities, so the light compiler bakes nothing
- [LIGHT-EXTERIOR-JUMP-29](LIGHT-EXTERIOR-JUMP-29.md): Brightness discontinuity at the reported Seyda Neen shack
- [LIGHT-FALLOFF-31](LIGHT-FALLOFF-31.md): Interior lights stop dead at their radius
- [LIGHT-FLICKER-AND-LAMP-RADIUS-NOT-FROM-RECORD-76](LIGHT-FLICKER-AND-LAMP-RADIUS-NOT-FROM-RECORD-76.md): Indoor lights that flicker or pulse are drawn steady; outdoor lamps use one radius and flicker by their kind instead of their own record
- [LIGHT-GRADIENT-29](LIGHT-GRADIENT-29.md): Unsigned light gradients overflow during surface interpolation
- [LIGHT-NEGATIVE-31](LIGHT-NEGATIVE-31.md): Negative (darkening) lights bake as bright white light
- [LIGHT-OFF-31](LIGHT-OFF-31.md): Lights flagged Off by default would bake as lit
- [LIGHT-STYLES-UNDEFINED-33](LIGHT-STYLES-UNDEFINED-33.md): The flicker and pulse lightstyles of the light design are never defined, and styles below 32 dim with daylight
- [LIGHT-UV-DISTANCE-29](LIGHT-UV-DISTANCE-29.md): Texture scale changes dynamic-light reach on surfaces
- [MOONS-SHOWN-IN-RAIN-THUNDER-73](MOONS-SHOWN-IN-RAIN-THUNDER-73.md): In rain and thunderstorms at night the moons are still drawn, following the night sky's clock instead of the weather
- [NIGHT-0400-DARK-31](NIGHT-0400-DARK-31.md): Exterior suddenly much darker around 04:00
- [NIGHT-RUST-31](NIGHT-RUST-31.md): Night tint rounds dark colours to rust-red speckle
- [NPC-LIGHT-COHERENCE-32](NPC-LIGHT-COHERENCE-32.md): Characters are lit by the floor below them, not by the light where they stand
- [OPENING-JIUB-LANTERN-32](OPENING-JIUB-LANTERN-32.md): The lantern above Jiub gives no warm light and hides its candle
- [RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73](RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73.md): In rain and thunderstorm weather no rain is seen falling in first or third person, while the lightning, the sounds and the darker sky are there
- [RED-MOUNTAIN-MENACE-54](RED-MOUNTAIN-MENACE-54.md): Requested: the Red Mountain region, near and inside the Ghostfence, darker, redder and more menacing, from the game's own region and weather data
- [RED-TINT-FLOOR-ALL-ROOMS-72](RED-TINT-FLOOR-ALL-ROOMS-72.md): The red placement tint's floor applies in every room with red-lit surfaces, while it is meant for Akulakhan's Chamber only
- [SKY-MIDNIGHT-29](SKY-MIDNIGHT-29.md): Dense clouds still hide the midnight sky
- [SKY-REDMOUNTAIN-BLUE-44](SKY-REDMOUNTAIN-BLUE-44.md): Inside the Ghostfence at Red Mountain the sky and horizon are clear blue instead of the region's red ash weather
- [SKY-STAR-TWINKLE-LATE-42](SKY-STAR-TWINKLE-LATE-42.md): Star twinkle seen only late at night: before the midnight clearing the night clouds hide the few twinkling stars
- [TAKEN-LIGHT-BAKED-LIGHT-61](TAKEN-LIGHT-BAKED-LIGHT-61.md): A taken candle or lamp leaves its own light baked into the room around it
- [TERRAIN-LIGHT-UNIFORM-32](TERRAIN-LIGHT-UNIFORM-32.md): Open-world terrain lightmaps are nearly uniform
- [THIRALAS-HOUSE-RED-LIGHT-65](THIRALAS-HOUSE-RED-LIGHT-65.md): Draren Thiralas' house in Seyda Neen is lit all red and yellow inside
- [THUNDER-FLASH-NOT-DRAWN-70](THUNDER-FLASH-NOT-DRAWN-70.md): A thunderstorm's lightning strikes do not flash: the sky and the land stay as they are when the thunder sounds
- [TORCH-LIGHT-29](TORCH-LIGHT-29.md): Torch flames look weak and provide little immediate light
- [TORCH-NPC-LIGHT-29](TORCH-NPC-LIGHT-29.md): Nearby NPCs do not visibly respond to torchlight
- [TORCHTEST-DARKNESS-29](TORCHTEST-DARKNESS-29.md): Torch test room floor stays dim gray at zero light
- [WEATHER-AMBIENT-SUN-UNUSED-51](WEATHER-AMBIENT-SUN-UNUSED-51.md): Exteriors take only the sky and fog colours of the weather: its ambient and sun colours are never used, so the land under an ash or blight storm (Red Mountain) is lit neutral
- [WEATHER-CLOUD-TEXTURES-68](WEATHER-CLOUD-TEXTURES-68.md): Every weather shows the same clouds, recoloured: the original has a cloud texture per weather
- [WEATHER-FOG-CLOUDS-ONE-LOOK-68](WEATHER-FOG-CLOUDS-ONE-LOOK-68.md): Every weather drew the clear weather's fog distance and cloud speed: a blizzard looked as far and as calm as a clear day apart from its colour

<!-- END GENERATED CATEGORY -->
