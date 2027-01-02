# SKY-STAR-TWINKLE-LATE-42: Star twinkle seen only late at night: before the midnight clearing the night clouds hide the few twinkling stars

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 20 October 2026, in v0.0.45 |
| Last checked | 17 October 2026, in v0.0.42-dev1, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.42-dev1 (37 releases); the last look: first noticed, 17 October 2026. |
| Filed | By the maintainer, on 17 October 2026, time not recorded, in v0.0.42 |
| Closed | Not closed |
| Where | r_sky.c R_NightPixel twinkle; midnight clearing window; night sky star roles |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 17 October 2026, in v0.0.42-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.42-dev1 (last seen) |
| Severity | low: Minor visual: the stars do twinkle, but only a few of them and only once the midnight clearing has opened the sky; no gameplay effect |
| Family | Lighting, lamps and night (`lighting-night`) |
| Feature | Day, night and sky (`day-night`) |
| Playtest version | 2026_10_17_v0.0.42-dev1_full-dev1-proof_5e043ad |
| From commit | source 5e043ad, engine 5e043ad, CHIM world 5e043ad |
| CHIM engine version | CHIM 0.2.1, engine 5e043ad, world format 0.7 |
| Platform or emulator | FS-UAE 3.1.66, JIT, A1200 68040 preset |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-17: reported in v0.0.42-dev1
- 2026-10-17: SKY-STAR-TWINKLE-LATE-42: SKY-STAR-TWINKLE-LATE-42: the maintainer saw no star twinkle early in a v0.0.42-dev1 night and some later on.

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
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom

On 17 October 2026 the maintainer, playing v0.0.42-dev1 at night under Masser, asked whether the small star
twinkle of earlier versions was gone: the stars looked static. A few minutes later, further into the night, he
saw some twinkling again and judged it fine: a minor visual item, possibly the sky veil.

## Where

- `engine/aga/src/r_sky.c`, `R_NightPixel`: the twinkle. Only stars marked in the night sky's star roles whose
  palette colour is bright (all three channels above 160) and whose sky texel passes `(ix*17+iy*13)%5==0` cool
  slightly and pulse by up to four fade levels over sixteen world-clock steps of 30 s (`sky_night_step`).
- The midnight clearing (`aw_nightsky_mode 1`, the default): the night clouds fade out from 23:00 to 00:00, the
  sky stays clear until 03:00 and the clouds return by 04:00.

## How it happened

Nothing in the twinkle changed: `r_sky.c` is unchanged since v0.0.32, and the night sky has had its star roles
(AWN2) since v0.0.28. Measured on the shipped night sky files (an offline replay of the engine's test on each
build's night sky and palette):

| Build | Star texels | Bright (all channels > 160) | Twinkle texels on the whole sky |
| --- | ---: | ---: | ---: |
| v0.0.35, v0.0.36 | 163 | 22 | 4 |
| v0.0.41, v0.0.42-dev1 | 163 | 18 | 3 |

So the twinkle was always small: three or four stars of the whole sky dome, all between 10 and 25 degrees above
the horizon, where town walls, roofs and trees often stand in front of them. The palette of v0.0.41 cost one of
the four. Each of them still changes its shown colour over the sixteen steps at every brightness level.

What varies by the hour is the sky in front of them. The night strength is full from 21:00 (sky type 3), so the
brightness ramp is not the cause. Before 23:00 (and again from about 03:00) the night clouds and the dithered
cloud veil cover most of the sky, and the veil itself moves: in the by-hour clips (below) thousands of sky
pixels change every half second at 21:30, 23:00 and 03:00, and none at 00:00 or 01:00 with the sky clear. The
twinkle stars show only through gaps or once the midnight clearing has opened the sky, and the veil's own
movement at 23:00-00:00 and 03:00-04:00 can read as twinkling.

## Why it was not caught

The night checks (unit tests and the night gallery clips) hold the clock still, and a still clock never moves
the twinkle step; no test checked that a twinkle star changes over the steps.

## Reproduction

Always: at Balmora, any night before 23:00 with the default sky settings, look at the sky with the clock running;
the visible stars stay steady. After 00:00 look towards one of the three twinkle stars (for example yaw 258,
25 degrees up from the Balmora benchmark camera bm1) and it pulses slowly.

## Repair

No change to the look (decided for the project, 17 October 2026: "minor visual thing"). Added, as the maintainer
asked: `aw_star_twinkle` (saved, default 1; `dbg startwinkle on/off`): 1 keeps today's pulse, 0 keeps every star
at its own steady colour. The old behaviour is the default.

## Verification

- `tests/aga_daynight_test.c` (point star fixture): with `aw_star_twinkle 1` the zenith star changes its shown
  colour over the sixteen 30 s steps; with 0 it shows one steady bright colour at every step.
- By-hour clips (FS-UAE, JIT preset, a fresh play copy of the v0.0.42-dev1 proof image with the switch engine,
  Balmora camera bm1, still first-person camera, clock running, headlamp off, twinkle on and off at the same
  hour), pixels of the 3D view that change between 2 fps frames over 10 s:

  | Hour | View | Twinkle on | Twinkle off | What moves |
  | --- | --- | ---: | ---: | --- |
  | 21:30 | yaw 258, 25 degrees up | about 3,200 per 0.5 s | about 3,200 | the night clouds and their veil |
  | 23:00 | yaw 258, 25 degrees up | about 3,200 per 0.5 s | about 3,300 | the veil fading out |
  | 01:00 | yaw 258, 25 degrees up | 6 pixels (one star) | 0 | the one twinkle star in view, about 10 % brighter and dimmer |
  | 03:00 | yaw 258, 25 degrees up | about 1,200 per 0.5 s | about 1,300 | the clouds returning |

  Masser's edge, which moves with the clock, is left out of the counts. In the clear sky at 00:00 and 01:00 with
  the camera at yaw 113, 45 degrees up, no star twinkles: none of the three twinkle stars is in that view.

## Prevention

The twinkle test runs the clock through all sixteen steps, so a change that freezes or removes the pulse fails
the suite.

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
- [OPENING-BRIGHT-31](OPENING-BRIGHT-31.md): The prison ship hold is brighter than the original
- [OPENING-JIUB-LANTERN-32](OPENING-JIUB-LANTERN-32.md): The lantern above Jiub gives no warm light and hides its candle
- [RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73](RAIN-DROPS-NOT-DRAWN-BY-DEFAULT-73.md): In rain and thunderstorm weather no rain is seen falling in first or third person, while the lightning, the sounds and the darker sky are there
- [RED-MOUNTAIN-MENACE-54](RED-MOUNTAIN-MENACE-54.md): Requested: the Red Mountain region, near and inside the Ghostfence, darker, redder and more menacing, from the game's own region and weather data
- [RED-TINT-FLOOR-ALL-ROOMS-72](RED-TINT-FLOOR-ALL-ROOMS-72.md): The red placement tint's floor applies in every room with red-lit surfaces, while it is meant for Akulakhan's Chamber only
- [SKY-MIDNIGHT-29](SKY-MIDNIGHT-29.md): Dense clouds still hide the midnight sky
- [SKY-REDMOUNTAIN-BLUE-44](SKY-REDMOUNTAIN-BLUE-44.md): Inside the Ghostfence at Red Mountain the sky and horizon are clear blue instead of the region's red ash weather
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

Related bugs in other categories:

- [SKY-FLAT-PALETTE-DRIFT-41](SKY-FLAT-PALETTE-DRIFT-41.md): Exterior sky flat with no clouds: the sampled palette drifted and the shared cloud sky silently fell back to a one-colour placeholder

<!-- END GENERATED CATEGORY -->
