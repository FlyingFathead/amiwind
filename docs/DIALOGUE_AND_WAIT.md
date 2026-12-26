# Dialogue, character confirmation and waiting — v0.0.23-dev4

_Last updated with AmiWind v0.0.76 (24 December 2026)._

<!-- contents start -->
## Contents

- [Dialogue display](#dialogue-display)
- [Wait and game time](#wait-and-game-time)
- [Ship ambience](#ship-ambience)

<!-- contents end -->

## Dialogue display

Options → Interface exposes UI font, voice identity, dialogue style, aimed NPC
names, NPC placement and object placement. These are archived settings.

**Default: `aw_voice_dialogue_display_style 2` — Aim only.** Sampled speech never
shows a speaker header in this mode, overriding all four dialogue methods and
`aw_show_speaker_name_during_voiceovers`. The freed row holds dialogue text.
During sampled speech, including the opening ship scene, a close, unobstructed
aiming ray identifies the NPC under the pointer, even if the ordinary aim-name toggle is off. Looking
away removes that identification. NPC placement still selects the label position;
name-entry, character-selector and menu gates still apply. Unvoiced messages retain their method.

`aw_voice_dialogue_display_style 1` restores the configured behaviour: the saved
`aw_show_speaker_name_during_voiceovers` switch (default 0) controls speaking
names. Set both style 1 and that switch to 1 to show them. The Interface row
cycles **Aim only → On → Off → Aim only**, with no additional panel.

### Box geometry (independent of speaker placement)

`aw_dialogue_box_layout 3` is the new default, also `dbg ui layout 3`.
Wrap text first, measure visible glyph bounds, then size the box to the widest
line and the complete block height plus **eight pixels on each side**. Each line
is horizontally centered; the complete block is vertically centered. Spaces are
not stretched. The box remains centered at the bottom of the screen and uses
existing border artwork and slide animation. A short “Yes?” gets a compact box.
Measurement is bounded integer work; there is no allocation per frame. The lower
HUD strip is cleared during dialogue, as the old full-width panel covered it,
so fragments of bars/action hints do not appear beside a compact box.

| Layout | Geometry |
| --- | --- |
| `1` | Previous full-width, fixed-height, left-aligned body |
| `2` | Full width with centered text; shorter single-line panel |
| `3` (default) | Content width and height, equal padding, centered text |

### Text box type (how the box appears)

`aw_text_box_type` (Options → Prefs → **Text box: type 1 / type 2**, also
`dbg ui textbox 1|2`; saved; default **2**) applies to every spoken line, greeting,
notice and skill raise:

| Type | Behaviour |
| --- | --- |
| `1` | The box rises in over about a sixth of a second and the whole strip under the view is cleared first, as described above (health, magicka and fatigue are hidden while a line shows) |
| `2` (default) | The same box in the same place, drawn at once with no animation, and nothing outside the box itself is cleared: the stat bars beside it stay visible. The status strip is repainted every frame, so nothing is left behind when the box goes |

The classic name-inside speaker method 1 deliberately retains its original
geometry and spacing. Other speaker methods use the selected box layout.
At the reference viewport, ordinary default-font speech wraps to two rows before
paging; compact font permits three. Each page is measured separately.

| Method | Speaker name | Body |
| --- | --- | --- |
| `aw_dialogue_box_display_method 1` | Inside panel, previous layout | Previous paging/spacing |
| `aw_dialogue_box_display_method 2` (default) | Above left edge, no filled background | Two rows at 14/16 px; three at 12 px or fallback |
| `aw_dialogue_box_display_method 3` | No speaker name; use optional aim label only | Same body capacity as method 2 |
| `aw_dialogue_box_display_method 4` | Speaking name at upper right over the viewport | Same body capacity as method 2 |

`dbg ui dialogue 1/2/3/4` selects the method. `dbg ui font 12/14/16/fallback`
selects font size. Long lines wrap and paginate; long names are bounded to screen
width. When enabled for the current message type, the speaker is identified independently
of where the player is looking (except target-only method 3).
Name-entry and movement prompts are not speakers: their label and input remain
inside the existing panel, without a stale speaker label above them.

The separate `dbg ui targetnames on/off` option defaults on. After Census review
(stage Papers onward), or in the inspection demo, it shows the NPC under the
centre aiming point. Upper right is the default, with these placement options:
| Position | NPC aim label | Object/interaction label |
| --- | --- | --- |
| Right below viewport | `dbg ui targetplace below` | `dbg ui labels below` (default) |
| Top right over viewport | `dbg ui targetplace topright` (default) | `dbg ui labels topright` |
| Left above status bars | `dbg ui targetplace hudleft` | `dbg ui labels hudleft` |

Archived parameters `aw_target_name_style` and `aw_interaction_label_style` use
1, 2 and 3 respectively. Labels have no filled background. A method-4 speaking
name takes priority over a target/object name in the same upper-right position.
Lower-strip labels are covered while the dialogue panel occupies that strip.
Method 3 never displays a speaker identity. The target-name toggle controls
ordinary identification; voice style 2 overrides it while a sampled subtitle is active.

### Name labels: AmiWind or Morrowind

Options > Prefs > **Name labels** (saved setting `aw_name_labels`, console `dbg ui namelabels amiwind|morrowind`)
chooses how the thing under the crosshair is named. It covers doors, people and creatures, items, containers, plants
and the other things the activate key uses.

- **AmiWind** (default, `aw_name_labels 1`): the title and the way to use the target ("(E: Talk)", "(E: Open)",
  "(E: Take)", "(E: Pick)", "(E: Enter)") show only below the viewport, on the right. No box is drawn over the view.
  Every such line names its key first, the one bound to Activate in Options > Controls (E by default): rebound to F,
  the lines read "(F: Talk)", "(F: Take)"; with nothing bound, "(Use: Take)" (v0.0.75; before, a fixed "E", and a
  load door's "(Enter: E)" had the key last).
  A locked or trapped door or container also gets a status line under the action, in the words of the Morrowind
  box: "(Locked, level 50)", "(Trapped)" or "(Locked, level 50, trapped)" (v0.0.75; the original shows both whatever
  the player's Security). When there is room below the view for the action line only, the status line is left out.
  Since v0.0.75 the action line of such a door or container names the key first and then one word, as every other
  prompt: "(E: Open)" (a hinged door that stands open: "(E: Close)"; before, "(Open: E)", "(Close: E)" and a bare
  "(Locked)"), "(E: Unlock)" while the player carries its key (its use unlocks it and disarms its trap), and the attack
  key's "(Mouse1: Pick lock)" with a lockpick readied on a locked one or "(Mouse1: Disarm trap)" with a probe readied
  on a trapped one (both keys named as bound in Options > Controls: E and Mouse1 by default). An unlocked load door
  reads "(E: Enter)".
  An item that can be taken or stolen has its weight and value after its action on the same row, the weight first, in
  the words of the Morrowind box: "(E: Take)  Weight: 0.5  Value: 1", "(E: Steal)  Weight: 3.0  Value: 17" (v0.0.76;
  before, the action alone). The weight shows at least one decimal, and a weight or a value of 0 is left out, as the
  original's tooltip leaves it out. Only the action is red when taking the item is theft. The row stays right of the
  weapon and magic boxes, and right of the active-effect icons when they stand at its height (the debug HUD puts them
  there); a weight or value that does not fit is left out whole, from the end, and the action always shows. In the
  console's normal 8-pixel font (`aw_console_size normal`) the row has room for 21 characters, so an item's row is its
  action alone. People, doors and containers keep the rows described above.
- **Morrowind** (`aw_name_labels 0`): only the original's framed box over the view, for every kind of target, with an
  item's or container's weight, value and lock level; nothing is drawn below the view. The box is sized from the
  measured width of its text in the font it is drawn with, plus padding, and a line wider than the screen wraps onto
  the next row, so a name is never cut.

The two styles never show in the same frame.

Reset to defaults (Options > Controls) sets the AmiWind style again.

Targeting uses a 96-unit solid-world/entity ray,
not the broad greeting cone. Walls and other solid entities block it. Menus,
reading and character selectors suppress it. Identification is independent of speech availability/cooldowns; `(E: Talk)` is
shown only when a supported manual greeting can target that same NPC.

The name-entry caret is a drawn vertical line. In the appearance screen, click
the head preview to rotate it (`LMB: rotate`); bracket keys also remain available.

Pier appearance, Census choices and final review require confirmation: **Really choose this
character?** The overlay shows the selected race/sex and face/hair or class/birthsign.
Go back is selected initially. Esc/N returns to review, preserving
edits; choose the right button then Enter, click it, or press Y to accept.

## Wait and game time

**T** opens the wait selector after character registration/release, while alive
and standing on dry ground, with no character menu, reading screen or speech
active. Select 1–24 hours with arrows/A/D, Enter to wait, Esc to cancel. The modal
uses the existing single-player menu pause; music remains serviced. Waiting is
an immediate, bounded clock advance; it does not run hours of native frames.

The clock starts at 09:00 on 16/08/427, matching the base master's GameHour,
Day, Month and Year globals. Normal play advances at 30 game seconds per real
second (`aw_timescale`, 30 by default). Menus, loading work and locked character
creation do not consume game time. Dates use a twelve-month, 365-day calendar.
Time is held in three bounded persistent globals and travels with ordinary saves
and scene changes. Earlier saves without those fields initialize at the start
value; malformed existing clock values are not silently reset.

`dbg timeofday` reports the current time and date. Named settings:

| Name | Hour |
| --- | --- |
| morning | 09:00 |
| night | 00:00 |
| midday | 12:00 |
| day | 14:00 |
| evening | 18:00 |
| sunset | 19:00 |
| sunrise | 06:00 |

A numeric value in [0,24), including fractions, is also accepted. Debug changes
keep the current date; waiting across midnight advances it. These are diagnostic
presets, not a season-dependent astronomical model.

The game's scripts and dialogue read the clock through the time globals GameHour,
Day, Month, Year and DaysPassed, as in the original (v0.0.69): before any script
runs in a frame the clock's values go into them, written once a game minute (two
seconds of play at the time scale 30; GameHour in whole minutes), so a script that
waits for the night or counts days sees the time pass. A script's or the console's
write of one of them moves the clock: GameHour the time of day (past 24 the days
after it), DaysPassed the days since the start, Day, Month and Year the date (a day
past the month's end runs into the next month). The date and the days passed are
one clock here, so a write of the date moves the days passed with it. Up to
v0.0.69-dev7 nothing wrote them and every script read nine in the morning of the
first day for ever: night events such as Fargoth's walk to his hiding place in
Seyda Neen never started (MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69). `dbg mwscript`
prints the five as the scripts read them.

Sky rendering still uses the existing renderer. Sun disc, directional sunrise/
sunset gradients, night sky, weather, NPC schedules, rest healing and fatigue
recovery remain pending. This is waiting, not a claim of full Morrowind rest rules.
The original's wait and rest rules, studied from its data and OpenMW's source: [WAIT_AND_REST.md](WAIT_AND_REST.md).

**F1** opens AmiWind quick help with the logo and a paged console-font list of
actual current bindings. Arrows/PageUp/PageDown change pages. Customized bindings
are reflected immediately and can be changed in the console: `bind <key> <command>`, e.g.
`bind g aw_wait`. Config saving persists them. A graphical binding editor is not
implemented. The help action remains reachable via a bound function key during
character input without typing into the name field.

## Ship ambience

Only `env/boat_hull.wav` receives a host-side `volume=-5dB` filter. Each conversion
reads the original owned asset; it never uses a previously attenuated build as
input. The output remains mono 11025 Hz unsigned 8-bit PCM with one loop cue.
The two authored emitters, spatial falloff, speech and music gain are unchanged.
The conversion receipt records source/output hashes and gain. Quantization gives
-4.99 dB RMS versus the previous converted sample; repeat conversion produces
identical bytes. Listening feedback should guide further mix changes.
