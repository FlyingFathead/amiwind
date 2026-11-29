# What the world's sounds cost a frame

_Last updated with AmiWind v0.0.70-dev5 (29 November 2026)._

Since v0.0.70 the game plays the sounds of the world on a route of its own: the area sounds (the sound markers, the
scripted objects, the placed lights, the animated objects' own sounds and the regions' random sounds) and the weathers'
sounds ([the area sounds](../MWSCRIPT_BYTECODE.md#the-area-sounds-v0070),
[the weathers' sounds](../MWSCRIPT_BYTECODE.md#the-weathers-sounds-v0070)). Every frame the engine chooses which of the
sounds heard at the player are mixed (never more than six) and mixes them. This page keeps what that costs, measured,
one line for each build and machine, so a later change is compared with the line before it. The first recorded line
below is of the v0.0.70-dev4 image, before the animated objects' calls, the regions' random sounds and the feet
channel; what those cost is recorded on the second line.

## What is timed

`dbg areasounds status` prints, since its last call, the number of frames, the time spent choosing the sounds to mix
("the choice") and the time spent mixing them, each in all and per frame. The weather's frame call is inside the
choice's time. On the emulator the table gives the range over the places visited; on the Raspberry Pi each line is a pair taken at
one place in one session, with the setting on and then off, so that only the sounds differ. Each Pi reading window ran
from the reset call to the reading call through the key bridge's typing (the console opened, the lines typed at about
four keys a second): about 56 seconds, the same on and off, of which 20 seconds with the console closed.

## Recorded measurements

### AmiWind v0.0.70-dev4 (commit 2937213cd), 29 November 2026: the area sounds and the weathers' sounds

- Setup, emulator: FS-UAE, A1200 AGA, 68040 with FPU, JIT, warp off, 32 MB Fast RAM, preset
  `AmiWind-v0.0.70-dev4-FS-UAE.fs-uae`; the v0.0.70-dev4 image; the median frame 16.5 ms.
- Setup, Raspberry Pi 4B: the same image, 32 MB Fast RAM, the Pi's own preset.
- Previous recorded line: none (the first measurement of the sounds' mixing).
- Both settings (`aw_area_sounds`, `aw_weather_sounds`) stay on by default.

On the emulator, per frame:

| What | Mixing | Choosing |
| --- | ---: | ---: |
| The area sounds, over the places visited | 14 to 34 us | 1 to 4 us |
| The busiest place (32 sources, 5 heard at once) | about 20 us | |
| The weathers' sounds | 24 to 38 us | 2 to 33 us |
| The weathers' sounds while a thunderstorm comes in | | 112 to 191 us |

What it shows: the mixing is a few tens of microseconds in a frame of 16.5 ms, at most about a fifth of a percent, and the
choice of the sounds a few microseconds. The one cost that stands out is the choice while a thunderstorm comes in: each
thunder's sample is read from the disk inside the frame in which it is chosen
([AMBIENT-SOUND-READ-IN-FRAME-68](../bugs/AMBIENT-SOUND-READ-IN-FRAME-68.md)); it is open, and a frame of 112 to 191 us
is still small beside the frame.

On the Raspberry Pi 4B, the same image, the same place and window with the sounds on and off:

| Place | Sounds | Mixing a frame | Choosing a frame | Frames in the window |
| --- | --- | ---: | ---: | ---: |
| Arkngthand's Hall of Centrifuge (32 sources, 5 heard) | area sounds on | 245 us | 16 us | 1,047 |
| Arkngthand's Hall of Centrifuge | area sounds off | | | 1,053 |
| Seyda Neen in a thunderstorm | weather's sounds on | 174 us | 13 us | 862 |
| Seyda Neen in a thunderstorm (the dock's marker still playing) | weather's sounds off | 164 us | | 863 |

What it shows: the window was about 56 seconds, the same with the sounds on and off. In it the Hall of Centrifuge runs
about 18 to 19 frames a second (the arrival shot's frame counter reads 17.6), and 245 us of mixing and 16 us of choosing
are about 0.5 % of a frame; the window holds 1,047 frames with the sounds on and 1,053 with them off, so the sounds do
not show in the frame rate. In the thunderstorm, at about 15 frames a second (the arrival shot reads 14.4), the
weather's sounds add about 10 us of mixing a frame (174 against 164 us, the dock's marker playing in both), 174 us being
about 0.25 % of a frame, and the frames of the window are 862 and 863.

### AmiWind v0.0.70-dev5 (a test image of the line), 29 November 2026: the animated objects' calls and the regions' random sounds

- Setup, emulator: FS-UAE, A1200 AGA, 68040 with FPU, JIT, warp off, 32 MB Fast RAM; a test image of the
  v0.0.70-dev5 line (the session `dev5-worldsounds`, the cost lines of `dbg areasounds status`).
- Previous recorded line: the v0.0.70-dev4 line above.
- Not yet measured on the Raspberry Pi 4B.

On the emulator, per frame:

| What | Mixing | Choosing |
| --- | ---: | ---: |
| By Seyda Neen's silt strider | 38 to 52 us | 7 to 51 us |
| In the Ashlands, over 60 seconds | 10 us | 74 us |
| The first seconds after an arrival | | up to 216 to 263 us |

What it shows: the choice costs a few tens of microseconds in a frame of 16.5 ms. The first seconds after an arrival
cost more, because the region's next sound is read from the disk in the frame in which it is chosen, the same cause as
the thunder's ([AMBIENT-SOUND-READ-IN-FRAME-68](../bugs/AMBIENT-SOUND-READ-IN-FRAME-68.md), open).
