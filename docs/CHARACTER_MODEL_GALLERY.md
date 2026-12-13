# Character Model Gallery

_Last updated with AmiWind v0.0.73-dev7 (13 December 2026)._

<!-- contents start -->
## Contents

- [NPC Gallery v2.0 (the default since v0.0.54)](#npc-gallery-v20-the-default-since-v0054)
- [Looking at a model from every side](#looking-at-a-model-from-every-side)
- [Views for stills](#views-for-stills)
  - [The record line](#the-record-line)
  - [From a pixel to the model and back](#from-a-pixel-to-the-model-and-back)
  - [A script's lines for one character](#a-scripts-lines-for-one-character)
  - [Stills of many characters](#stills-of-many-characters)
- [Controls](#controls)
- [Memory and return state](#memory-and-return-state)
- [Dialogue and coverage boundaries](#dialogue-and-coverage-boundaries)
- [Model identity and inspection ledger](#model-identity-and-inspection-ledger)
- [Optional per-model geometry allowance](#optional-per-model-geometry-allowance)
- [Per-model budget exceptions](#per-model-budget-exceptions)
- [Default NPC gallery: required unless explicitly disabled](#default-npc-gallery-required-unless-explicitly-disabled)
- [RC3 conversion coverage and authored poses](#rc3-conversion-coverage-and-authored-poses)
  - [Special large models](#special-large-models)
- [rc9 preservation check](#rc9-preservation-check)

<!-- contents end -->

## NPC Gallery v2.0 (the default since v0.0.54)

The maintainer, 27 October 2026: the gallery should no longer use the pre-baked models but the project's latest
models, it should not bake or render any extra characters that have not been built already, and it keeps the
existing features so that NPCs can still be looked up. NPC Gallery v2.0 is that gallery:

- **Nothing is baked for it.** The builder has no `npc-gallery` stage any more. At the end of the image step
  `tools/gallery_v2.py` reads the actor rows the finished maps already carry (towns, CHIM frames, interiors) and the
  CHIM actor table's bases, keeps one row per NPC or creature record and writes one file, `gallery/actors.txt`.
- **The game's own actors.** The gallery spawns the chosen actor from its row with the engine's own spawn path, so
  it shows exactly the model, skeleton, animation table, carried items and voice the game uses. A fix to an actor
  shows in the gallery at once.
- **Look-up and browsing as before**, plus race, class and cell: type keywords in the browser (Tab) to filter by
  name, record ID, number, race, class or the first cell that places the actor. The info panel shows the ID, race
  and class (or "Creature"), the cell, the size and the model.
- **Animations.** G plays every animation group of the actor's table once (`dbg animkit cycle`); `dbg animkit
  groups` lists them and `dbg animkit play <group>` plays one. T turns the actor round (turntable). E talks to the
  actor as in the game.
- **A full turn.** R turns the camera 360 degrees round the model on show, - and + make it slower and faster, H
  hides the HUD: [Looking at a model from every side](#looking-at-a-model-from-every-side).
- **What it lists** is what the image holds: an NPC or creature that no map of the image places is not in the
  gallery (the build report `npc-gallery-v2-not-built.json` lists them).

| | Baked gallery (to v0.0.53) | NPC Gallery v2.0 |
| --- | --- | --- |
| Build stage | `npc-gallery`: 23 to 57 minutes when its cache missed, 13 to 40 s on a full cache hit | none; the catalogue takes about 5 s in the image step |
| Image payload | 7,107 files, 234 MB (v0.0.53) | one catalogue file, about 1.4 MB, and the inspection room |
| Models shown | its own copy of every record (3,551 models) | the game's own actors (2,697 records in the v0.0.53 image) |

The baked gallery stays selectable for comparison: `--npc-gallery-method baked` brings the `npc-gallery` stage back,
and the engine reads its `gallery/catalog.txt` when an image has no v2 catalogue. A MiniWind leaves the gallery out
unless `--npc-gallery-method v2` is given. The sections below describe the baked gallery.

rc10 adds [verified persistent NPC model reuse](NPC_MODEL_CACHE.md). Full gallery
coverage and protected model quality remain mandatory.

**Outside approval is required for any exception affecting either gallery.**
Neither the NPC gallery nor the upcoming static-asset gallery may be disabled,
reduced or bypassed, including model/asset generation, catalogue coverage,
quality and validation, without a specific documented case or scenario **and
explicit approval from the project maintainer**. A builder or contributor cannot
approve its own exception. Build time, disk pressure and convenience do not
supply that approval. An opt-out flag is a mechanism for an approved exceptional
debugging case, not permission to choose that exception independently.

All NPCs and other game assets must remain intact, packaged and loadable by the
engine for the complete game to function properly. Skipping their creation
alongside either gallery is pointless and counterproductive: the final product
requires those assets anyway. An exceptional debug build must be labelled
incomplete and cannot redefine the complete game's required content. Runtime
loading may be on demand; this does not require every asset to reside in RAM
simultaneously. The static-asset gallery is still planned, not implemented.

**First prerequisite: sufficient build capacity.** Before starting, verify
usable space for all required models/content, intermediates, staging copies,
temporary images, final outputs, verification copies and a safety margin. Check
the actual output filesystem and quota. RAM-backed scratch also consumes the
process/container memory budget; it is not extra independent disk capacity.
If space is insufficient, provide capacity before expensive conversion begins.
Do not skip NPC models or gallery creation to make the build fit.

**All NPCs must be included and loadable by the engine for the game to be complete.
NPC gallery creation MUST NOT be skipped except for exceptional, explicitly
requested debugging purposes. Build time and disk usage are not reasons to omit it.**

Skipping NPC model creation together with the gallery is pointless and
counterproductive for a complete build: all character models are still required
in the final product. Exceptional debugging may temporarily isolate the gallery;
it cannot reduce the final game's required content.

The gallery is an isolated debug inspection scene. It loads one selected model
and its footprint square, at source scale, on a finite fogged plane. Its purpose
is to reveal conversion problems before actors are added to more towns.

**Build requirement: normal game builds and image recovery MUST include the NPC
gallery. Do not skip it, change the default, or silently reduce its catalogue to
save conversion time or disk space. Missing inputs/models are build failures.**

A complete Morrowind implementation requires all original NPCs and creatures,
with their required assets available to the engine. The gallery is the required
way to inspect and regression-test that content; omitting it is not a valid
content optimization. Share/cache converted assets with verified dependencies
instead of removing coverage. The current demake does not yet place every original world reference.

Only the maintainer's explicit `--no-npc-gallery` permits a **debugging-only** build
without the inspection gallery. It must never remove required game NPCs, models,
placements, dialogue or dependencies, and must never become the normal default.
Such an image carries `id1/npc-gallery-disabled.txt`; the gallery commands
(`dbg npcgallery`, `dbg gallery`, `dbg modelgallery`, `dbg combattest`,
`dbg torchtest npc ...`) then print "This build was made without the NPC gallery
(quick playtest build). To include it, build without --no-npc-gallery." instead
of failing.
The future static-asset gallery must follow the same rule once implemented.

## Looking at a model from every side

R in the gallery turns the camera a full 360 degrees round the model on show and keeps turning until R is pressed
again (or Esc). It works for every model the gallery shows: characters, creatures and the baked gallery's models
alike. It is the way to judge a model and its textures from every side (seams, holes, a wrong texture, a spike):
one model at a time, one full turn, the HUD hidden.

The camera is the debug orbit's (`dbg cam orbit`, [CAMERA_MARKS.md](CAMERA_MARKS.md#orbit)), not a second one. It
frames the whole model: it circles the middle of the model's whole drawn box (the box every frame and pose of the
model is drawn in, followed if the model moves), from the side the view is on, at the distance where all of that box
stays in the picture from every side and at every height of the camera, so a cliff racer's raised wing or a long tail
never leaves the frame. It pulls in in front of walls; while it turns the player is held where it stood, and the end
puts the view back as it was.

| Key | What it does |
| --- | --- |
| R | starts the turn; R again, or Esc, ends it |
| - / + | slower / faster by 6 degrees a second a press (= and the keypad's - and + work too). The turn starts at 36 degrees a second, one turn in 10 seconds; 0 holds it still, below 0 it turns the other way. The speed is kept for the next turn until the gallery is left |
| H | hides and shows the HUD and the gallery's own text (the same switch as Ctrl+Alt+H). Leaving the gallery shows the HUD again when H hid it |
| Mouse, wheel | while it turns: the mouse moves the camera round the model (higher or lower), the wheel brings it closer or further |

While it turns, Shift+N and Shift+P still change the model; the turn stops while the next model loads, and R turns
that one. The console says which model turns, by its game name and record ID, for example
`Gallery turn: Fargoth (fargoth), #5; R stops it, - / + slower / faster, H hides the HUD.`, and the orbit's own
lines give the speed and the time of one turn. A clip of one full turn: `dbg npcgallery ID`, R, H, then 15 seconds
of recording (one and a half turns at the starting speed).

In the gallery R is the turn; outside it R readies magic as before. T keeps the NPC Gallery v2.0 turntable, which
turns the actor itself (a quarter turn every two seconds) instead of the camera; it now turns with the HUD hidden
and in photo mode as well.

## Views for stills

`dbg npcgallery view body|face|left|right|off [fov]` gives the gallery a still camera for automated stills: one model
at a time, framed the same way every time, and one console line that holds everything needed to turn a pixel of the
still back into a ray in the world and a point on the model.

| View | What it frames | From where | fov when none is given |
| --- | --- | --- | --- |
| `body` | the whole model | straight in front of it, level with the middle of the model | 40 |
| `face` | the head | straight in front of the head, level with it | 20 |
| `left` | the head | 90 degrees round, on the model's own left side | 20 |
| `right` | the head | 90 degrees round, on the model's own right side | 20 |
| `off` | the gallery's own camera again, and the fov in use before the view | | |

A fov of 10 to 170 after the view's name replaces its default (`dbg npcgallery view face 12`). `dbg npcgallery view`
alone prints the record of the view on screen again, or what the view is waiting for.

- **The head is measured on the model as it is drawn.** For a character on the humanoid skeleton the head is the set
  of vertices on the head bone alone (a vertex shared with the neck is not in it), posed by the bones of the frame on
  screen and taken through the model's own scale, the model the renderer draws (its near or far model included). It is
  never a fixed height or a share of the model's box, so a tall or a short race, a raised arm or a tall hat does not
  move the frame off the face. A model without that head bone (a creature, another skeleton, a model of the baked
  gallery) frames the top quarter of its height instead, and its record says `part=top`.
- **The camera** is level (no tilt), aims at the middle of the framed part's box, and stands at the distance where
  every corner of that box is inside 80 % of the view's width and of its height, never nearer than 8 units.
- **The front** is the side a character faces, the side the gallery's own camera looks at it from; left and right are
  its own left and right side. A model of the baked gallery is seen from the gallery camera's side.
- **The actor stands still** on the first frame of its idle animation group, turned as it spawned: no turntable and no
  animation while the view is on (G, T or `dbg animkit` put it back on that frame and frame it again). A model without
  an idle group keeps the frame it has, and its record says `pose=as-spawned`.
- **The same light every time.** While a view is on, every model in the gallery room is drawn with ambient light 128
  and shading 64 from the renderer's fixed light direction, whatever the player's torch, spell lights or Night Eye. The
  baked gallery's own models keep the room's flat light (200, no shading).
- **Nothing of the game over the picture**: the HUD, the gallery's text and the crosshair are hidden (the camera's full
  view) and the console's lines at the top of the screen are cleared once the view is framed. The view's own lines
  never show there. Other console lines printed later (a batch's step lines among them) show for a few seconds; with
  `dbg consolestream off` they reach the script and the logs without showing over the picture.
- **Kept from model to model**: the view stays on through `dbg npcgallery NAME`, next and previous, and a method
  change, until `view off`, R, Esc or a camera command (which end the still camera), leaving the gallery, or a New
  Game. It can be set before entering the gallery: the first model shown takes it up. It does not run in the combat,
  torch or light tests or in the arena. The gallery's help, name prompt and browser are not drawn over a view, so
  their keys (F1, Enter, Tab, the middle button, B) turn the view off first and then open them.
- **Cost**: nothing while no view is set (one test a frame and one a spawn). A view measures each model once, with the
  bone matrices of its frame in a 3 KB block that is given back at once, and keeps a few numbers.

### The record line

Once the camera has drawn two frames unchanged, the console prints one line (also with the console text off, as a
reply a script waits for), in this form (one line in the console, wrapped here):

```
Gallery view face: ID #N model=FILE lod=L frame=F pose=idle part=head bone=B points=K from=posed
 aim=X,Y,Z cam=X,Y,Z angles=PITCH,YAW,ROLL dist=D fov=FOVX,FOVY hfov=H vfov=V vrect=X,Y,W,H vid=W,H
 center=CX,CY scale=SX,SY aspect=A uv=S origin=X,Y,Z actor_angles=PITCH,YAW,ROLL axis_scale=X,Y,Z
 mdl_scale=X,Y,Z mdl_origin=X,Y,Z box=X0,Y0,Z0,X1,Y1,Z1 light=AMBIENT,SHADE
```

| Field | What it holds |
| --- | --- |
| `ID #N` | the record id and the gallery number of the model on show |
| `model`, `lod` | the model file the renderer draws; `lod=1` when that is the actor's near or far model, not its own |
| `frame`, `pose` | the frame drawn; `idle`: the first frame of its idle group, `as-spawned`: the frame it had |
| `part`, `bone`, `points`, `from` | what is framed: `head` (the vertices of bone `bone` alone), `top` (the top quarter; `bone=-1`: no head bone) or `whole`; how many vertices; `posed` (by the bones of the frame drawn) or `frame` (the frame's stored vertices) |
| `aim` | the point the camera aims at: the middle of the framed part's box, in world units |
| `cam`, `angles`, `dist` | the camera: the view's origin the still was drawn from, its pitch, yaw and roll in degrees, its distance from `aim` |
| `fov`, `hfov`, `vfov` | the horizontal and vertical fov in degrees; the spans the projection uses: `hfov` = 2 tan(horizontal fov / 2), `vfov` = `hfov` / (width x `aspect` / height) |
| `vrect`, `vid` | the 3D view's place and size on the screen (x, y, width, height) and the screen's size, in pixels |
| `center`, `scale`, `aspect`, `uv` | the projection's centre and scale in pixels (the centre includes the view's x and y) and the pixel aspect; the model renderer uses the centre and the scale times `uv` (1 in a normal view) |
| `origin`, `actor_angles`, `axis_scale` | the actor as drawn: its position, its pitch, yaw and roll (a yaw of 270 arrives as -90), its scale on its x, y and z |
| `mdl_scale`, `mdl_origin` | the model file's own grid scale and origin |
| `box` | the framed part's box in world units: the smallest x, y, z, then the largest |
| `light` | the ambient light and the shading the model was drawn with |

A view that cannot be shown prints `Gallery view V: ID #N not shown: REASON.` instead (no model on show, no vertices
of the part, its pose not drawn within 15 seconds), and one whose camera was ended prints
`Gallery view V off: its camera was ended (...)`.

### From a pixel to the model and back

With `angles` = (p, y, r), the camera's forward, right and up vectors are those of the engine's `AngleVectors`:
F = (cos p cos y, cos p sin y, -sin p), R = (-sin r sin p cos y + cos r sin y, -sin r sin p sin y - cos r cos y,
-sin r cos p), U = (cos r sin p cos y + sin r sin y, cos r sin p sin y - sin r cos y, cos r cos p). A view's camera is
level (p = r = 0): F = (cos y, sin y, 0), R = (sin y, -cos y, 0), U = (0, 0, 1). With (cx, cy) = `center`,
(sx, sy) = `scale`, `cam` the camera and d = P - `cam`:

- **A point to a pixel**: a world point P is drawn at u = cx + sx (d . R) / (d . F), v = cy - sy (d . U) / (d . F),
  counted from the screen's top left; the renderer puts a model's vertex on the whole pixel the fractions are cut
  from.
- **A pixel to a ray**: the pixel (u, v) of the still (its middle at u + 0.5, v + 0.5) is the ray from `cam` along
  F + ((u - cx) / sx) R - ((v - cy) / sy) U.
- **A model point to the world**: a vertex's grid position g (a frame's stored bytes; for a skeletal model the point
  posed by the frame's bones, minus the block's pose origin, divided by its pose step) is
  m = `axis_scale` x (g x `mdl_scale` + `mdl_origin`) on the model's own axes, and the world point
  P = `origin` + m.x Fa - m.y Ra + m.z Ua, where Fa, Ra and Ua are the vectors of `actor_angles` with the pitch's sign
  turned (as the model renderer turns a model). A character faces its own +y.

The record's numbers are checked against the renderer's own drawing (`tests/test_gallery_view_native.py`): every
vertex of a test model is drawn at the pixel these formulas give, the head's vertices to the pixel, and the ray of
that pixel passes through the vertex.

### A script's lines for one character

A session script ([FS-UAE-DEVELOPMENT.md](FS-UAE-DEVELOPMENT.md#batches)) takes the four stills of one character
like this, reading each record from the console log or the batch's trace:

```
batch face_fargoth timeout 120
dbg consolestream off
dbg npcgallery view face
dbg npcgallery fargoth
waitfor line Gallery view face: fargoth timeout 90
end
shot fargoth_face
batch left_fargoth
dbg npcgallery view left
waitfor line Gallery view left: fargoth timeout 30
end
shot fargoth_left
batch right_fargoth
dbg npcgallery view right
waitfor line Gallery view right: fargoth timeout 30
end
shot fargoth_right
batch body_fargoth
dbg npcgallery view body
waitfor line Gallery view body: fargoth timeout 30
end
shot fargoth_body
```

The line to wait for names the record id as the record prints it. Each further character runs the same four batches
with its own name and batch names. `dbg npcgallery view off`, then `dbg npcgallery exit`, ends the run.

### Stills of many characters

`tools/face_gallery.py` writes those scripts for many characters at once, gathers the stills with their record lines
into one index, and turns a pixel of a still back into the model. The Toolkit's
[Faces page](AMIWIND_TOOLKIT.md#faces) shows the index, one card a character, to rank and mark them. Python standard
library only (a skeletal model's triangles are posed with `tools/skeletal_actor.py`, which needs numpy).

**1. The scripts.** From an image's NPC Gallery v2.0 catalogue (`gallery/actors.txt`):

```sh
python3 tools/face_gallery.py scripts --image IMAGE --out SET/scripts \
    --ids "fargoth,dralcea arethi,j'zhirr" \
    --master Morrowind.esm --master Tribunal.esm --master Bloodmoon.esm
```

- `--image IMAGE` (its `boot/id1/gallery/actors.txt`) or `--actors FILE`.
- `--ids` takes record ids, gallery numbers or exact names, in the order given (an id that matches no row is named,
  and the command ends with 1). Without `--ids`: every NPC (`--kind creature` or `all` for the others), narrowed by
  `--race RACE` (repeatable), `--sex female|male` and `--limit N`.
- `--master` (repeatable, in load order) adds each NPC's sex, head and hair parts from the masters' NPC records (the
  catalogue holds neither); the Faces page filters by them.
- `--chunk N` characters a script (25); `--fov-body` (40) and `--fov-head` (20, the face, left and right views);
  `--settle S` whole seconds of play between a view's record line and its still (1).
- `--aw-commands` writes the engine's own commands (`aw_charplane ...`, `aw_consolestream 1`) instead of the debug
  words, for an image whose `debug-commands.txt` does not have their rows yet.

It writes `faces-01.txt`, `faces-02.txt`, ... and `faces-plan.json` (each character's row, sex, head, hair, script and
still names). Each script turns the console text off over the picture, then for each character: the body view with the
character shown by its gallery number (`dbg npcgallery N`, exact even when two share a name), then the face, left and
right views; each view waits for its record line `Gallery view V: ID #N` (a "not shown" line counts too, so a model the
gallery cannot frame does not stop the run; the index says why), plays `--settle` seconds and takes its still
(`shots/<id>_<view>.png`). The last batch turns the view off.

**2. The sessions.** Each script runs as one test session ([FS-UAE-DEVELOPMENT.md](FS-UAE-DEVELOPMENT.md#batches)),
32 MB Fast as always, into a folder of the set (`SET/chunk01`, ...): a session folder holds `script.txt`, `shots/` and
`logs/console.log`.

**3. The index.**

```sh
python3 tools/face_gallery.py collect --plan SET/scripts/faces-plan.json --out SET SET/chunk01 SET/chunk02
```

Each still is paired with its record line in the session's console log: the line of its own view, character and
number before the next still's (a view framed twice gives its later record). `SET/faces.json` (format
`amiwind-faces-1`, [config/schemas/amiwind-faces-1.json](../config/schemas/amiwind-faces-1.json)) holds per character
its catalogue row, sex, head and hair, and per view: the still (relative to the set), its size, its status (`shown`,
`not shown` with the reason, `no record`, `missing`), the record line as printed, its fields as numbers, and where the
game's screen is in the still. A session's still is a grab of the emulator's 1024 x 768 screen with the game picture at
x 155, y 98, 712 x 446 (the session tool's crop; not measured on each still); a still of another size is taken whole;
`--screen X,Y,W,H` gives the rectangle. Session folders outside the set are refused unless `--copy` copies their stills
into `SET/stills/`. A still found in two sessions is taken from the last folder given.

**4. Back to the model.** A pixel of a still, or every mark the Faces page saved:

```sh
python3 tools/face_gallery.py unproject --index SET/faces.json --id fargoth --view face --at 512,330 --id1 IMAGE/boot/id1
python3 tools/face_gallery.py unproject --index SET/faces.json --rankings SET/rankings.json --id1 IMAGE/boot/id1 --json
```

Each point (the still's own pixels, from its top left, the middle of pixel *i* at *i* + 0.5) is taken to the game's
screen through the still's rectangle, then to a ray from `cam` by [the formulas above](#from-a-pixel-to-the-model-and-back).
With `--id1` (the image's `id1` folder) the drawn model is read as the image stores it (a name of the file-alias table,
a shared shape put back; [PAYLOAD_SHARING.md](PAYLOAD_SHARING.md)) and its triangles the ray meets are listed, nearest
first, with the distance and the point. A frame model is read at the record's `frame`; a skeletal model is posed at the
record's `frame` of its animation table by the table alone (`engine_pose`: an entity's blended or extra layers are not
applied), so the listed triangles are those of that pose. A body view's record frames the whole model, and the output
then says how far the model read spans from the record's `box` (a check that the pose read is the one drawn). Without
`--id1`, or when the model cannot be read, it says so and lists no triangles. `--record LINE --still-size W,H` takes a
record line itself instead of the index.

`tests/test_face_gallery.py` checks the script lines (both forms), the pairing on a session folder, the record read
back against the pixels the real renderer drew (the fixture of `tests/test_gallery_view_native.py`), a ray meeting a
model's triangle as the image stores it, and the Faces page's saving.

## Controls

| Action | Control |
| --- | --- |
| Enter the gallery | `dbg gallery`, `dbg aw charplane`, `dbg modelgallery`, `dbg npcgallery` |
| Browse friendly names | Tab, B or middle-click |
| Search the browser | Type case-insensitive keywords; Enter applies the filter |
| Move through results | Arrows, wheel, Page Up/Down; Shift+Up/Down on classic Amiga keyboards |
| Show a browser result | Enter after selecting it, or click its row |
| Scroll with the pointer | Click or drag the right-hand scrollbar |
| Close the browser | Tab, Escape or middle-click |
| Next / previous model | Wheel down/up or Shift+N / Shift+P |
| Equipped / base body | Shift+B |
| Exact source ID, display name or conversion number | Enter in the gallery |
| Preview an available converted greeting | E |
| A 360 turn of the camera round the model | R; R again, or Escape, ends it ([Looking at a model from every side](#looking-at-a-model-from-every-side)) |
| The turn slower / faster | - / + (also = and the keypad's - and +) |
| Hide / show the HUD and the gallery's text | H (the Ctrl+Alt+H switch) |
| A still camera on the head or the body, with its record line | `dbg npcgallery view face`, `left`, `right`, `body`; `view off` ends it ([Views for stills](#views-for-stills)) |
| Gallery-only help | F1; F1 or Escape closes it |
| Return to the captured game | Ctrl+X or F10, then `dbg gallery exit` |

The selected name stays at the bottom right below the viewport. The Talk hint
appears only for entries with a converted greeting. Repeated friendly names may
represent different original records; the browser shows IDs and stable
conversion numbers as well. Exact-name lookup reports ambiguity and chooses the
first stable number. Use the original ID to select a particular variant.

The browser draws its own cursor and captures mouse motion from the camera.
Wheel scrolling works in the browser and cycles models in the inspection view.
The current preset sets `middle_click_ungrab = 0`; use F12+G to release mouse
capture. See [FS-UAE middle-button settings](https://fs-uae.net/docs/options/middle-click-ungrab/). The FS-UAE preset explicitly maps host
PageUp/PageDown to raw navigation codes 0x68/0x69; its unmodified classic layout
maps those host keys to keypad ')' and Right Amiga instead. The engine also
accepts standard extended Amiga page-key codes 0x48/0x49. See
[FS-UAE keyboard mapping](https://fs-uae.net/docs/keyboard-mapping/).

## Memory and return state

The catalogue stays on disk. Opening the browser allocates at most eight rows;
opening, applying a filter or changing pages scans it one line at a time. Typing
and drawing do not reread the catalogue. Closing the browser frees those rows.
Normal gameplay performs no gallery catalogue scans. Selecting another character
replaces the inspection scene rather than keeping earlier models resident.

Entry captures a temporary snapshot of the supported save state: actor positions
and greeting counters, character data, story, inventory/global/journal state,
world clock, scene, player position and view. Health, movement mode and hand state
are restored as well. This uses no normal save slot and is not a crash-recovery
save. A missing return map retains the snapshot and reports the problem. A new
game or unrelated explicit map load abandons the excursion; use the gallery exit
command when you want to return. State outside the current save implementation,
such as future combat or schedules, needs corresponding snapshot support.

## Dialogue and coverage boundaries

The current E action previews the bounded greetings already converted for
playable residents. It is not a complete original dialogue-tree interpreter.
The same one-character scene is intended for future topic, condition and result
script testing; those tests should start from a declared state and roll back on
exit. Long dialogue and topic menus need reusable vertical scrolling.

A complete source-record inventory is distinct from complete visual acceptance.
Keep failed conversions in the catalogue with an explicit error, preserve their
original identities in the private audit, and never silently omit them from
coverage counts. Native model-load and visual checks are required before claiming
that every creature renders correctly. Equipped and base-body views do not imply
working equipment removal in normal gameplay.

## Model identity and inspection ledger

`gallery/inspection.tsv` is a generated private conversion table. Every row links
an original `NPC_` or `CREA` record, friendly name and gallery number to an
equipped/base-body asset, its SHA-256, conversion result and inspection status.
Gallery numbers are deterministic for the same base-master inventory; they are
AmiWind numbers, not original Morrowind placed-reference numbers. The source ID
remains authoritative if the master inventory changes.

Inspect a distinct model once and reuse that decision for records whose converted
asset is byte-identical. Do not conflate character identity with appearance:
shared names can have different outfits, and many distinct residents can share
one appearance. Dialogue and world placement still need their own checks.

An optional private `--reviews` JSON maps a model key to `sha256`, `status`
(`accepted` or `rejected`) and any maintainer notes. Only a matching content checksum
carries the decision into the next table. A changed asset returns to `unreviewed`;
conversion success alone never means visual acceptance.

## Optional per-model geometry allowance

The original software alias renderer permits 2,000 vertices. The existing
face-local texture layout consumes three vertices per triangle, so ordinary
conversions retain their previous 666-triangle budget. The gallery converter can
allow up to 1,024 triangles (3,072 face-local vertices) for a recorded model;
this does not force every model to grow. The original 777 trial is retained as
a selectable restrictive cap.

The engine defaults to `aw_allow_poly_budget_over true` and
`aw_poly_budget_over_cap auto` to use each
listed model's recorded allowance. A numeric cap (666–1,024) adds
an overall ceiling; for example `aw_poly_budget_over_cap 777`.
Both settings persist. Existing shared-vertex models within 2,000 vertices keep
their original allowance. Invalid cap values are rejected through the console;
programmatic invalid values cannot enable an oversized render.

The ordinary draw path retains 2,000-vertex work arrays. Only an extended model
uses the expanded draw frame: 47,168 additional bytes (about 46.1 KiB) for vertex
work arrays, plus that asset's additional model/skin data. The 11 MiB engine arena
is unchanged. The measured native draw frames are 88,044 bytes for the original path and
135,212 bytes for the extended path, within the unchanged 300,000-byte task
stack. Focused native checks pass; physical-hardware performance remains open. The pre-experiment engine source is retained separately with a
checksum so the exact original implementation remains recoverable.

## Per-model budget exceptions

The host-side `tools/audit_gallery_budgets.py` finds failed oversized conversions,
optionally retries them under the tested larger budget, and emits the private
`model-budgets.txt` table. Successful ordinary models are retained. Each exception
contains its model path, exact vertex/triangle counts, file length and CRC-32;
the private audit also records SHA-256, source records and the reason. The runtime
checks the matching bytes once on load. It does not scan this table during an
ordinary model's load or in the draw loop. CRC-32 detects stale/mismatched bytes;
it is not a security signature. Build/readback verification uses SHA-256.

The runtime requires all three: the opt-in switch, a matching model-specific
exception, and a sufficient numeric cap (or `auto`). A changed model cannot reuse
a stale exception. Models beyond the current tested renderer ceiling remain
reported failures. Neither automatic exception generation nor a higher polygon
count constitutes visual acceptance; the inspection ledger remains authoritative.

## Default NPC gallery: required unless explicitly disabled

Every normal AGA game build and image recovery includes the NPC/creature gallery.
It is a debugging and regression-inspection tool, not optional content selected
silently by the builder. A missing catalogue, selected model, footprint,
inspection map or budget receipt fails the default build.

Only the maintainer's explicit `--no-npc-gallery` flag permits an exceptional
debugging build without it, for example to isolate a gallery-specific failure.
This must not be used as a time/space optimization. The build receipt, final
summary and image metadata record the choice; the console explains
that the gallery was disabled. The separate asset-free CI/dry-run recipe does not
contain owned game assets and therefore cannot include the game catalogue.

The `npc-gallery` stage converts the complete source catalogue and compiles
`charplane.bsp`, with bounded model-budget retries and byte-specific allowances.
It reads the reserved scene palette after Census; its own files live in a separate
output tree. World-terrain waits for it, exposing failures before the expensive
island pass. Image assembly checks the required file inventory and every checksum,
stages existing greetings, then verifies the final filesystem payload on readback.
A gallery visual inspection is still required; conversion success is not visual
approval of every model.

Recovery reuses terrain and music but creates the missing gallery in the new run.
The first recovery with this fix therefore has a substantial additional conversion
stage. An older image's missing catalogue never implies an opt-out. rc10 uses a verified persistent model cache across runs while still assembling
each new output independently. See [cache identity, compatible rc9 import and
capacity checks](NPC_MODEL_CACHE.md).

## RC3 conversion coverage and authored poses

The base master contains 2,935 NPC/creature records (260 creature records),
sharing 3,551 distinct equipped/base assets. All 3,551 convert in RC3; 29 require
the opt-in allowance. The preceding RC2 had 25 failed conversions and three
smaller trial allowances. No missing entry is hidden or replaced with a generic
actor. Conversion success remains separate from individual visual acceptance.

**Dagoth Ur keeps his whole original model; every humanoid NPC keeps its
original head.** A humanoid's head keeps every original triangle and its body
keeps its silhouette (`--npc-head-detail`; in the game the original head ships
in the near NPC level, the map model stays the budget bake:
[NPC-HEAD-DECIMATION-33](bugs/NPC-HEAD-DECIMATION-33.md); numbers in
[the NPC model cache notes](NPC_MODEL_CACHE.md#original-heads)).

`config/gallery_model_quality.json` records targeted profiles. Dagoth Ur (both
records, `dagoth_ur_1` and `dagoth_ur_2`, share `r/dagothr.nif`) uses the
shared-vertex encoding (`npc_geometry.shared_vertex_mdl`): all 2,254 original
triangles on their 1,741 original vertices, his three original textures packed
into one 416 x 256 skin, 170,532 bytes. Under 2,000 vertices the renderer's
original alias path draws it with no triangle cap, so the engine is unchanged
([NPC-DAGOTH-BODY-DECIMATION-33](bugs/NPC-DAGOTH-BODY-DECIMATION-33.md)). The
previous mask profile (903 triangles, mask, crest and neck piece exact) is kept
under `previous_profiles`.

### Special large models

- Dagoth Ur: done, shared-vertex encoding (above).
- Heart of Lorkhan: to be decided; measurements below.

Gallery models receive steady daylight
for inspection; normal scene lighting is unchanged. Skin-tone table repairs
are documented in [the conversion journal](IMPLEMENTATION_JOURNAL.md#j027--pale-faces-mapped-back-to-sky-grey).

Vivec uses the authored crossed-leg idle-loop key; the cliff racer uses its
authored airborne idle entry. `gallery/poses.txt` carries their source-derived
height offsets. The selected model reads that small table only when loaded;
normal gameplay does not scan it. Nonlinear animation curves are accepted only
at an exact authored key, outside the key range, or on a constant interval;
other samples fail explicitly. These two static poses do not implement flight,
scripted falls, AI or the full animation set. Other creatures retain their rest
mesh until an inspected pose profile is added.

The startup command `aw_gallery_migrate` enables the previously disabled shipped
allowance once. The archived `aw_gallery_defaults` marker preserves subsequent
explicit opt-outs. Exact model-byte checks and the 1,024-triangle ceiling still apply.

**Warning: gallery omission is for debugging builds only. All NPCs and their
required assets remain necessary for a complete game. `--no-npc-gallery` skips
inspection-only conversion/packaging; it must never remove world NPC placements,
models, dialogue or other gameplay dependencies, or be advertised as a complete
content profile. Normal builds include the NPC gallery for debugging and
regression inspection. This requirement does not claim that every original
world NPC has already been converted or placed by the current demake.**

## rc9 preservation check

Dagoth Ur's `dagoth-mask-v1` profile, gallery converter, budget-audit tool and
shared bake/MDL encoder remain unchanged from rc8. Re-conversion with the old
and new source on the same owned input/palette produced byte-identical Dagoth Ur
models: 903 triangles, 2,709 face-local vertices, 16-pixel atlas tiles. The mask,
mask-part and neck minimums remain 240, 47 and 30 faces. Runtime allowance defaults,
the `auto` cap and the 1,024-triangle ceiling are unchanged. The private SHA-256
comparison is recorded in the rc9 validation receipt. Target visual retesting is
still required, and no historical inspection approval is invented.
