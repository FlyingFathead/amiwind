# DemoWind: the effects test kit

_Last updated with AmiWind v0.0.79-dev3 (1 January 2027)._

DemoWind is a test kit of cheap animated effects: no world and no game, only the effect, fullscreen on AGA, browsed
one after another, each with its cost on screen (milliseconds a frame and bytes). Effects that win go into the game.

## Running it

- In any image: `dbg demowind` (or `dbg demowind on`). The world is not drawn while it is on.
- The MiniWind preset `--miniwind-demowind` boots straight into it (`config/recipes/miniwind/demowind.json`), on the
  storm sprites since v0.0.70 (effect 5 in the blight storm, `dbg demowind storm 1`); Left goes back to effects 1 to 4.
- Keys: Right / N next effect, Left / P previous, Up / Down the distance step (the storm in effects 5 to 9), Esc off.
- Console: `dbg demowind next`, `prev`, `effect 1-14`, `dist 0-7`, `storm 0-2`, `efx 1-5`, `status`, `off`.
  `dbg demowind storm` goes straight to the storm sprites (effect 5, or the look shown) and `storm 0`, `1`, `2` picks
  the ash storm, the blight storm or the blizzard. `dbg demowind efx` goes straight to the effect kinds (effect 10, or
  the kind shown) and `efx 1` to `5` picks the waterfall mist, the water spray, steam, smoke or bubbles.
- Every effect logs one `DEMOWIND COST` line per distance step (per storm in effects 5 to 9) after 32 frames: the
  average milliseconds a frame, the bytes, the bake time and the screen size. Run it at 32 MB Fast RAM, the game's
  requirement. `dbg demowind status` lists every look's milliseconds and pixels a frame in each storm shown so far,
  and every effect kind's at each distance shown so far.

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

10. **Effect kinds**, effects 10 to 14 (v0.0.72): the original's effect activators, the models that hold only a
    particle system, one effect per kind, each drawn by the game's own code: 10 the waterfall mist, 11 the water spray,
    12 steam, 13 smoke, 14 bubbles. The builder makes one design for each kind from that kind's own model and its
    particle system (birth rate, life, speed, spread, wind, growth, colour and texture), and every place the original
    puts that kind uses that design. There are three looks. The mist and the spray are a plume of particles thrown out
    and pulled back down, baked into a few frames that cycle. Steam and smoke are puffs that rise, grow and thin out,
    the same method as the chimney smoke. Bubbles are the system's live bubbles, rising and growing.
    A row of the kind's emitters (six plumes, or four of the others: as many as the game draws at most) stands across
    the view. Up / Down moves the row from arm's length (step 0, 24 units) to far off (step 7, 560 units).
    It stands in front of a still backdrop of our own (not timed).
    On the screen: the milliseconds a frame of the emitters and the drawing together, the sprites, the pixels visited
    a frame against the budget (6,000), the sprites thinned or left out past it, and every kind measured so far at that
    distance (MST, SPR, STM, SMK, BUB). The budget is the game's rule ([below](#effect-kinds-in-the-game)): each kind its
    own share, spread over all its sprites, so a kind near the view is thinned as a whole and not cut to its nearest
    sprite. Each sprite is hidden behind nearer surfaces pixel by pixel. The bytes include the designs as loaded.

Effect 2 is in the game from v0.0.55: the sky turns red by the distance to Red Mountain
([the Red Mountain sky](DAY_NIGHT_AND_SKY.md#region-weather-20-october-2026)). Effects 3 and 4 need the image's curtain
table (`id1/world/curtain.awc`, written by the builder); without it they say so. Effects 10 to 14 need the image's
effect designs (`id1/world/efx.dat` and their frames `id1/world/efx.spr`, written by the builder from v0.0.72); without
them they say so.

## Effect kinds in the game

From v0.0.72-dev5 the game draws the effect kinds wherever the original places them, on by default
(EFFECT-ACTIVATORS-DRAWN-72):

| Where | What | From |
| --- | --- | --- |
| Rooms | the waterfall mist, the bubbles, the steam of the steam activators and the Dwemer pipes, the smoke of the lava vents: one row a plume, or one an emitter of the model | the room map's effect rows ([the rooms' effects](chim/INTERIOR_STORE.md#the-rooms-effects-v0072)), read with the map: nothing is opened on room entry |
| Rooms, from v0.0.72 | the mist statics of tombs and caves, the censer lights, the steam of the cave pools and of the Dwemer pipes and machines (models the rooms keep as scenery): each look a variant of its kind, a design of its own; the falling sparks of the Sotha Sil lights, a variant of the spray whose design moves as the original's particles (thrown all round 30 degrees off straight down, pulled down, shrinking over their last second); the lava river steam's three spark systems, the same sparkle variants as outdoors (below) | the same effect rows, the variant a fifth number (the Sotha Sil sparks' and the lava river steam's sparks' rows at their emitters); DemoWind and a row without a variant draw the kind's own design. From v0.0.79 the mist statics are drawn as haze: scattered see-through dots in the mist's colour by the room's light at the mist, fewer towards its edges and with the distance |
| Outdoors | the waterfalls' mist, the Mournhold pavilion's spray (effects of particles only) | the image's effect placement table (`id1/world/efxplace.dat`), the cells around the view, read when the view enters a cell |
| Outdoors, from v0.0.72 | the ash mires' bubbles and the rising particles of the five Solstheim ritual parts: each a variant of the bubbles, a design of its own that moves as the original's particles (born across the system's start box, thrown up at its speed give or take its spread, pulled by its winds, shrinking over its fade; a mire's bubbles stop drawing once they fall back below their birth height, under the mud); the lava sparks (statics), two variants of the sparkle thrown all round far off their axis (72 degrees off straight down, 88 off straight up), pulled up by a wind, their additive dots drawn as glints: each dot of the texture bright enough is a texel of the frame, in its own colour; the lava river steam's three spark systems (its steam the smoke table's), three more sparkle variants each made from its own system, with no wind | the same placement table, a row at each placement's emitter carrying its variant (the mires' mud stays their drawn model; the lava river steam a row at each of its spark emitters); the effect table's version 2 holds the motion (version 1 is still read, its designs without motion; a throw past 45 degrees keeps its angle, byte 39's wide flag) |
| Outdoors | the volcanoes' steam, the chimneys' smoke | their own smoke table: the same puff rule, the smoke's own frames, drawn see-through in each emitter's colour by the same drawing from v0.0.72 |

Each frame the 16 nearest rows in front of the view within the range emit, and a script that disables or removes an
activator takes its effect with it. A room's waterfall sheets, lava vents and steam pipes (their models have a drawn
shape) come back with the rooms' fine dressing, within each room's headroom.

The thrown particles (from v0.0.72): the rows whose design throws its particles all round its direction, the lava sparks
and the Sotha Sil lights' sparks, emit 16 particles each. Chosen among the 16 nearest rows they took the places and the
frame's 64 sprites of the steam, smoke and mist drawn before them: measured over every view of the rooms and outdoor
cells where more than 16 rows or 64 sprites can be in range, a row was left out in about half of the views of Akulakhan's
Chamber, and the steam of the Dome of Serlyn had no sprite in about two views of five. So they are chosen apart
(`aw_efx_apart 1`, the default): their 4 nearest rows emit into 64 sprites of their own (every thrown row that emitted
under the one choice is among those 4, since each takes 16 of the 64) and are drawn under a budget of their own, and
every other row is chosen, emits and is budgeted exactly as in a view without thrown rows; both are drawn together far to
near. A thrown design whose frames show nothing in a sprite of one or two pixels is not emitted past the depth where its
particles are that small (none of today's designs: their frames light a texel such a sprite samples). `aw_efx_apart 0`
keeps the one choice of before.

The budget, one rule per kind (the default, `aw_efx_rule 1`). DemoWind's sessions measured the first rule (the frame's
budget to the nearest sprites first): steam at arm's length visited 5,880 pixels against its 3,000, the spray at 96 units
drew 1 of its 6 plumes, and the mist and the spray at 24 units drew nothing. So each kind has a share of its own (pixels
visited a frame: mist 6,000, spray 6,000, steam 3,000, smoke 3,000, bubbles 1,000; cut in proportion when together they
pass the frame's budget, 6,000), and the share is spread over every sprite of the kind: the smallest first, each in the
densest of seven patterns that fits an equal part of what is left of the share (all its pixels; every other pixel;
every other row and every other pixel; every other row and every fourth pixel; every fourth row and every fourth pixel;
every fourth row and every eighth pixel; every eighth row and every eighth pixel; the sparser ones staggered from row to
row), the sparsest if none fits but the share still holds it, else left out. They are drawn far to near. A kind near the
view is thinned as a whole, never cut to its nearest sprite. The first rule stays as `aw_efx_rule 0`.

| Setting | Default | Means |
| --- | --- | --- |
| `aw_efx` | 1 | the effect kinds on (0 off) |
| `aw_efx_rule` | 1 | each kind its own share (0 the frame's budget to the nearest first) |
| `aw_efx_range` | 2048 | the range in the game's units (256 to 8192) |
| `aw_efx_pixels` | 6000 | the frame's budget of pixels visited (1000 to 64000) |
| `aw_efx_apart` | 1 | the thrown particles' rows chosen apart, with their own 4 places, 64 sprites and budget (0 among the nearest 16, as before) |

They are not saved; the image's default configuration states them. `dbg atmos status` prints the settings, the rows
where the view is and the designs, then since the last status the frames, the time a frame, the rows emitting, the
sprites drawn, thinned, left out and hidden, and the pixels visited and written a frame; then the thrown particles' line
(the setting, the rows a frame emitting apart, the rows a frame past the depth where they show nothing) and the
see-through colours of the puffs and the haze.

The textures are drawn by the engine from seeded noise when DemoWind starts: our own, no picture from any game.
A distance step bakes the new palette into the two layer tiles once, so the frame work of both effects is the same;
the numbers on screen are measured, not estimated. DemoWind allocates about 96,000 bytes on start (the five sky tiles,
the curtain's two, the storm sprites' 192 motes and three storms' colours), plus the effect designs as loaded (every
design of the image's table, the variants' too: 36,724 bytes on the v0.0.72-dev7 image, before the variants); the
start line in the console gives the exact number. It frees them on Esc.
