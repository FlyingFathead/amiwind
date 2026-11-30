# DemoWind: the effects test kit

_Last updated with AmiWind v0.0.70-dev7 (30 November 2026)._

DemoWind is a test kit of cheap animated effects: no world and no game, only the effect, fullscreen on AGA, browsed
one after another, each with its cost on screen (milliseconds a frame and bytes). Effects that win go into the game.

## Running it

- In any image: `dbg demowind` (or `dbg demowind on`). The world is not drawn while it is on.
- The MiniWind preset `--miniwind-demowind` boots straight into it (`config/recipes/miniwind/demowind.json`), on the
  storm sprites since v0.0.70 (effect 5 in the blight storm, `dbg demowind storm 1`); Left goes back to effects 1 to 4.
- Keys: Right / N next effect, Left / P previous, Up / Down the distance step (the storm in effects 5 to 9), Esc off.
- Console: `dbg demowind next`, `prev`, `effect 1-9`, `dist 0-7`, `storm 0-2`, `status`, `off`. `dbg demowind storm`
  goes straight to the storm sprites (effect 5, or the look shown) and `storm 0`, `1`, `2` picks the ash storm, the
  blight storm or the blizzard.
- Every effect logs one `DEMOWIND COST` line per distance step (per storm in effects 5 to 9) after 32 frames: the
  average milliseconds a frame, the bytes, the bake time and the screen size. Run it at 32 MB Fast RAM, the game's
  requirement. `dbg demowind status` lists every look's milliseconds and pixels a frame in each storm shown so far.

## Effects

1. **Plain sky**: Quake's own two-layer scrolling sky (a solid back layer and a holed cloud layer at another speed,
   composed into one 128x128 tile a frame, then one lookup a screen pixel), in the colours and cloud speed of the
   game's Clear weather.
2. **Red Mountain sky**: the same two layers with a dark blood-red back layer and fast, hard-edged blight and ash
   clouds. Up / Down steps the distance to the mountain (0 Seyda Neen .. 7 the crater): the palette shifts from the
   Clear weather to the Blight weather, the clouds speed up and cover more of the sky. The colours are the game's
   own weather data: the Red Mountain region's weather is Blight (100 %), and the Blight and Ash Storm weathers give
   the sky, fog and sun colours and the cloud speed (9 against Clear's 1.25).

3. **The Ghostfence curtain, rippling**: the curtain as the game draws it by default, filling the whole screen (the
   worst case of the curtain in view): Quake's turbulence over the curtain's texture, each pixel through the world's
   own span loop for it.
4. **The Ghostfence curtain, the original's layers**: the curtain's three layers of the original (two of one texture at
   two speeds, one of the other, each swaying) composed into one texture every frame and drawn straight, as the game
   draws it with `dbg curtain 1`. The difference between effects 3 and 4 is the cost of composing the layers.

5. **Storm sprites**, effects 5 to 9 (v0.0.70): the small sprites that fly almost horizontally along the wind in the game's ash
   storms, blight storms and blizzards ([the storm sprites](DAY_NIGHT_AND_SKY.md#region-weather-20-october-2026)), in
   their five looks, one effect each: 5 dots (after Quake's particles), 6 streaks (the game's default in blizzards), 7
   trails (after Quake II's trails and its see-through levels), 8 flurry (after Quake III's snow flurry), 9 sprites
   (after Quake's temporary sprite entities; the game's default in ash and blight storms). DemoWind shows every look
   whatever `dbg stormsprites` is set to. They fly across the screen from left to right, a little away from the eye, in front of
   a storm backdrop of our own (a gradient with drifting noise, not timed). Up / Down picks the storm: 0 the ash storm
   (grey-brown), 1 the blight storm (red-brown), 2 the blizzard (white and pale blue). The motes, the looks and the
   colours are the game's own code, through a 90-degree view; the count is the game's setting
   (`dbg stormsprites count N`, 0 each look's own: dots 160, streaks 128, trails 80, flurry 128, sprites 48), and the
   pixel budget the game's (4,096 a frame). On the screen: the milliseconds a frame of the step and the drawing
   together, the sprites flying and the pixels drawn a frame, and every look measured so far in that storm (DOT, STR,
   TRL, FLU, SPR). The bake is the storm's 1,024 see-through colours, built once a storm.

Effect 2 is in the game from v0.0.55: the sky turns red by the distance to Red Mountain
([the Red Mountain sky](DAY_NIGHT_AND_SKY.md#region-weather-20-october-2026)). Effects 3 and 4 need the image's curtain
table (`id1/world/curtain.awc`, written by the builder); without it they say so.

The textures are drawn by the engine from seeded noise when DemoWind starts: our own, no picture from any game.
A distance step bakes the new palette into the two layer tiles once, so the frame work of both effects is the same;
the numbers on screen are measured, not estimated. DemoWind allocates about 96,000 bytes on start (the five sky tiles,
the curtain's two, the storm sprites' 192 motes and three storms' colours; the start line in the console gives the
exact number) and frees them on Esc.
