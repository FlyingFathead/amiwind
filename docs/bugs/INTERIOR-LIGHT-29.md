# INTERIOR-LIGHT-29: brightness controls and performance coverage

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.31 (date not recorded) |
| Last checked | 4 October 2026, in v0.0.28, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.28 (51 releases); the last look: first noticed, 4 October 2026. |
| Filed | By the maintainer, on a date not recorded, in a version not recorded |
| Closed | Not closed |
| Where | Converted interiors (local light sources) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 4 October 2026, in v0.0.28 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.28, v0.0.29-rc2 (last seen) |
| Severity | low: Lowered by the maintainer on 2026-12-24: within what AGA hardware can show, interior lighting is close to the best it can be; the light sources across maps are followed by the light source parity sweep. |
| Family | Lighting, lamps and night (`lighting-night`) |
| Feature | Day, night and sky (`day-night`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-04: reported in v0.0.28
- 2026-10-04: INTERIOR-LIGHT-29: interiors lack convincing local light (OPEN): Priority/type: P2 fidelity/visual issue.
- 2026-10-04: LIGHT-GRADIENT-29: unsigned surface-light interpolation overflow: This establishes the arithmetic repair and a working synthetic surface-light path.
- 2026-10-06: Latest scoped RC2 playtest confirmations: The RC2 playtest was released on 6 October.
- 2026-10-06: v0.0.29-rc2: Latest v0.0.29-rc2 playtest report: These reports supersede conflicting current-status claims below while retaining their dated history.
- 2026-10-06: INTERIOR-LIGHT-29: RC2 measured checkpoint: Native menu changes and saved settings passed.
- 2026-10-06: v0.0.29-rc2: v0.0.29-rc2: Let There Be (Just a Bit More) Light: Recorded 2026-10-06T21:23:03+03:00.
- 2026-10-06: Live-console comparison completed: A single `--debug-luma` executable was used for all four values: 1.0, 1.1, 1.2 and 1.3.
- 2026-10-06: Debug-only luminosity checkpoint: The latest setting supersedes the earlier 1.2 default: normal builds omit the preview feature; `--debug-luma` builds include all gameplay-interior previews, starting at 1.0.
- 2026-10-06: Current RC1 regression checkpoint: Delivered playtest remains v0.0.29-rc1.
- 2026-10-06: Post-RC1 combined gate: The next candidate passes 1,046 Linux Docker checks, zero failures/errors, and four documented skips: three Windows-only checks and the JavaScript inspector check requiring Node.js.
- 2026-10-06: RC1 follow-up: building brightness and isolated inspection scenes: `dbg interiorluma [factor]`: archived `aw_interiorluma`, default 1.2, bounded 0..4.
- 2026-10-06: Current RC1 regression checkpoint: Consolidated RC1 reports, coordinates and scoped positive observations: RC1 playtest ledger (docs/history/feedback/RC1_PLAYTEST_LEDGER.md).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Latest visual feedback: 6 October 2026](#latest-visual-feedback-6-october-2026)
- [Measurement identity and method](#measurement-identity-and-method)
- [Remaining acceptance](#remaining-acceptance)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

Status: controls and bounded native checks pass in v0.0.29-rc2; broader
performance acceptance remains open. This measurement does not close other
lighting or Temple geometry issues. Publication is tracked separately.

## Latest visual feedback: 6 October 2026

During the RC2 playtest, the player reports that luma is much more tolerable
with the current settings and describes the game as more tolerable in luminance. The exact factor was not supplied. This supports
a subjective visual improvement without identifying a new default or closing
static-NPC sampling, broader performance, RAM or physical-hardware coverage.
The defaults remain interior 1.2x and exterior 1.0x.

## Measurement identity and method

Measured on 2026-10-06, 18:56:18-18:56:30 UTC. Engine SHA-256:
`c3a3a6243e01b0e96ce9b0a30aa39224d39601dd1a08d12b2e26b9d0af620194`.
Source-tree measurement identifier:
`33f643c5cc0c5e0ae3dc92081e60f8b6e241cc03e68f5579fc202f505bb6e5cc`.

FS-UAE ran the AGA/68040 executable at 320x200, using the ordinary Census
arrival (logged spawn local XYZ 3 -33 65), fixed clock 10:21, torch off,
unchanged pose and emulator settings, warp off and actual audio active.
Three pairs alternated 1.0x then 1.2x in one enabled executable. Each
`timerefresh` renders a 128-frame full rotation including video update.
This is a renderer workload, not the normal gameplay frame loop. A background
backup remained active; builds/compression were held during the sample.

| Pair | 1.0x rotation (s) | 1.2x rotation (s) |
| --- | ---: | ---: |
| 1 | 1.175745 | 1.195214 |
| 2 | 1.153869 | 1.189845 |
| 3 | 1.189768 | 1.148743 |
| Median | 1.175745 | 1.189845 |

Median relative increase: 1.199%; difference divided by 128: 0.110 ms/render.
Overlapping values and only three pairs limit the inference. These figures
are not physical-Amiga FPS, a statistical guarantee, or a zero-cost result.
They compare scaling factors in the same enabled build, not feature enablement.
No allocation measurement was made. A first overlong console batch was
truncated and excluded; the complete six-sample batch above was retained.

Reproduction: enter Census, hold clock/camera/torch and host workload steady,
then alternate `dbg luma interior 1.0; timerefresh` and
`dbg luma interior 1.2; timerefresh` three times using short console lines.
Capture the complete log, restore 1.2 interior / 1.0 exterior and normal clock,
quit cleanly, and read back saved settings. Keep original input assets fixed.
The live menu also demonstrated 1.2 -> 1.3 -> 1.2. Configuration readback
confirmed `aw_interiorluma "1.200000"` and `aw_exteriorluma "1"`.

## Remaining acceptance

- Compare normal gameplay frame times, cache rebuilds and worst cases across
  representative interiors, NPCs, moving torches and exterior night scenes.
- Compare the enabled build with `--no-luma-controls` under matched conditions.
- Measure on intended Amiga hardware and account for state/binary/RAM overhead.
- Preserve separate static-world, static-NPC and dynamic-torch behavior; avoid
  a second torch multiplier or unnecessary cache invalidation each frame.

The default remains interior 1.2x and exterior 1.0x. Both opt-out spellings
`--disallow-luma-controls` and `--no-luma-controls` remain supported. Older
building-only and debug-only proposals in dated notes are historical.

[Brightness controls](../INTERIOR_LIGHTING.md) |
[Raw samples](../benchmarks/interior-luma-rc2-20261006.json)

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
