# Paper font conversion options

_Last updated with AmiWind v0.0.76-dev3 (23 December 2026)._

<!-- contents start -->
## Contents

- [Selection and defaults](#selection-and-defaults)
- [Font-source selection](#font-source-selection)
- [Command line and JSON](#command-line-and-json)
- [Exact approved treatment](#exact-approved-treatment)
- [Validation scope](#validation-scope)
- [Font option 2 (the default)](#font-option-2-the-default)
  - [What stays the same](#what-stays-the-same)
  - [How the build makes it](#how-the-build-makes-it)
  - [In the game](#in-the-game)
  - [Larger letters](#larger-letters)
- [The reading screens' paper](#the-reading-screens-paper)
  - [In the engine](#in-the-engine)
  - [Books and scrolls on the paper](#books-and-scrolls-on-the-paper)
- [dev2 maintainer feedback / dev3 recommendation](#dev2-maintainer-feedback--dev3-recommendation)

<!-- contents end -->

The preferred Magic Cards TTF path remains unchanged. The bitmap paper correction
is a separate build choice, not storefront detection or a global font filter.
Books, scrolls, notes and the journal also have two lettering options in the
game; font option 2 is the default (see [Font option 2](#font-option-2-the-default)).

## Selection and defaults

| Actual reading source | Default | With `--bitmap-paper-ink original` |
| --- | --- | --- |
| Usable BookArt/Magic Cards.ttf | Existing TTF conversion | Same TTF conversion |
| Missing/unusable TTF, complete Bethesda FNT+TEX pair | Filled paper candidate | Original bitmap paper rendering |
| Neither source usable | Clear build error | Clear build error |

Both bitmap modes leave dialogue and menu glyphs unchanged, including the 12px
small-text character UI. TTF parsing failures are reported before the same bitmap
fallback is used. Output errors such as a full disk remain build failures.

## Font-source selection

Selection is automatic in both the guided build and native-image assembly.
A usable TTF wins; otherwise the complete corresponding FNT/TEX pair is used.
There is no `--font-source` switch in this checkpoint. `--bitmap-paper-ink`
controls bitmap paper coverage only and does not force the bitmap path when a
usable TTF exists. Testing a bitmap-only installation requires a separate input
copy without the loose BookArt TTFs; keep the owned installation unchanged.

## Command line and JSON

Append either option to the normal guided build command:

```sh
./build.sh --bitmap-paper-ink filled
./build.sh --bitmap-paper-ink original
```

These examples show the option only; existing data/workspace/tool options are
still required in noninteractive builds. The standalone reading stage accepts
the same switches.

The shipped default is in `config/build-defaults.json`:

```json
{
  "bitmap_paper_ink": "filled"
}
```

An external JSON file can override that default without editing public source:

```sh
./build.sh --build-config /path/to/local-build.json
```

Precedence is CLI > selected JSON > shipped defaults. This checkpoint's JSON
schema accepts only `bitmap_paper_ink`; unknown keys, malformed JSON and invalid
values fail before setup/build execution. A selected empty object inherits the
shipped value. This is a build-time option, not an in-game console toggle.

## Exact approved treatment

The original BOX resampling, glyph dimensions, bearings, advances and three-shade
AWF1 packing remain unchanged. After resampling, filled mode assigns coverage
0/85/170/255 at alpha cutoffs 43/80/190. The transparent cutoff stays at 43,
matching original mode; medium and solid ink are selected earlier. All 256
input-alpha values are checked by a synthetic test.
It does not dilate glyphs, close counters or alter line wrapping. The
nearest-neighbour operation used in the review image enlarged the preview only;
it is not the conversion correction.

The reading stage writes the filled candidate as private `gfx/paper12.awf`.
Native paper rendering prefers that optional asset. Normal `book12.awf` and
`magic12.awf` remain the small-UI sources, so character menus do not inherit the
correction. TTF/original builds omit the paper candidate. A rerun removes only
stale generated book/paper assets owned by this conversion stage; original game
files and ordinary UI assets are not changed.

A paper-specific font is loaded once on first paper use. Its allocation is the
actual validated byte count, bounded by the existing font capacity; the supplied
Magic Cards candidate is 4,535 bytes, plus allocator overhead. No new allocation
is made when the asset is absent. Missing, invalid or unallocatable candidates
retain the original reading font and cannot break the dialogue/menu font cache.
This resident cache lasts for the process lifetime, like the existing UI caches.

Since v0.0.75-dev13 the menu font (`gfx/magic12.awf`, `magic14.awf` or
`magic16.awf`, or their `magicclear` versions) and the original reading font
(`gfx/book12.awf`, or `magic12.awf` without it) are held the same way: each in
an allocation of its file's length, at most 26,624 bytes. Before, each had a
fixed 26,624-byte buffer for the whole game, and choosing a menu font read the
file into a third one on the stack first. With the game's own fonts (4,932 bytes
at 12, 5,915 at 14 and 6,873 at 16; `book12.awf` 4,932) the default menu size 14
and the reading font hold 10,847 bytes instead of 53,248, plus allocator
overhead. A new menu font is read and checked in its own allocation before the
one in use is freed, so a missing, invalid or unallocatable file keeps the font
in use; the readable fallback (no font file) holds none. Without memory for the
reading font, the console says so once and the reading screens use the menu
font.

The build prints the effective source, treatment and runtime asset. The private
`gfx/paper-font-conversion.json` records input/output hashes and the requested and
effective mode. The top-level build receipt records the resolved setting and
config-file hashes. These records are local build outputs, not public game assets.

## Validation scope

Synthetic tests exercise defaults, JSON/CLI precedence, invalid values, TTF
preference, failed-TTF fallback, missing sources, stale-output cleanup, unchanged
UI bytes and unchanged metrics. The actual native C UI is compiled for the host
with undefined-behavior checks and synthetic font files: candidate isolation,
cache reuse and missing/corrupt/wrong-size/truncated/oversized/allocation-failure
fallbacks are checked. This is not a physical Amiga or emulator playtest.

Private tests on the supplied font sources preserve all 256 metrics. The
preview title and four body lines match the approved two-times-enlarged candidate
pixel-for-pixel in a host-side comparison. All twelve ordinary bitmap family/size outputs
remain byte-identical to dev5. No source or converted font files are distributed.

## Font option 2 (the default)

Since v0.0.75 the reading screens (books, scrolls, notes and the journal) have
two lettering options. Dialogue, the HUD and the menus keep their own fonts.

| Option | What the reading screens draw |
| --- | --- |
| Font option 1 | The reading font chosen above (`gfx/book12.awf`, `gfx/paper12.awf` or `gfx/magic12.awf`): three ink shades over the paper; since v0.0.75-dev13 its two edge shades are a third and two thirds of the ink mixed with the page colour under them, as option 2's edges (before, two fixed greys on every page) |
| Font option 2 (default) | The same font at 16 coverage levels (`gfx/reading12.awp`). Each edge pixel is a mix of the ink and the page colour under it, for brown, gold and blue lettering as well as black |

Font option 2 is always the default, and the Options menu offers no choice of
reading font. Font option 1 is kept for comparison and can be chosen only in the
console, for this session only: `dbg ui readingfont 1` (or `aw_reading_font 1`);
`dbg ui readingfont 2` goes back. Without an argument the command prints the
setting and which font is drawn. The choice (`aw_reading_font_session`, default 2)
is not saved: every new session starts with font option 2. A saved configuration
from an earlier v0.0.75 build that holds `aw_reading_font_option 1` still loads,
and the reading screens draw font option 2.

### What stays the same

Every letter's advance and the 14-pixel line are option 1's, byte for byte. The
game refuses a file whose advances differ from the option 1 font beside it, and
both options place text by option 1's metrics. Pages therefore wrap at the same
words, centred titles sit in the same place, and the journal's topic links keep
their click boxes.

### How the build makes it

The reading stage writes `gfx/reading12.awp` beside option 1, from the same
inputs (`tools/reading_font_aa.py`, the AWP1 format: AWF1's layout with 4-bit
coverage, two pixels to a byte):

- **Letters from the TrueType font.** Each outline is drawn at 16 times the size,
  and each output pixel takes the coverage over its own area. The vertical grid
  keeps option 1's cap line, x-height line and descender line and moves the
  baseline down one row, so the lowercase body is 6 rows instead of 5. The grid's
  source lines are the tuned values for Magic Cards when the font's measured lines
  are within half a pixel of them; any other font uses its measured lines. Each
  letter is fitted inside its own advance, centred, and the sharpest of five small
  sideways shifts is kept.
- **Accented letters.** The option 2 letter with the original accent at the
  original distance, using the same rule as option 1.
- **Ornaments, signs the TrueType font lacks, and every glyph on the bitmap path.**
  The bitmap glyph option 1 draws, at the same place and size. Its coverage is kept
  at 16 levels inside option 1's own pixels; no pixel is added around it.
- One curve over all coverage strengthens thin strokes and keeps the counters of
  e, a, o and s open.

With the game's fonts every inked glyph is at 16 levels. On the TrueType path that
is 144 outlines, 24 composed accented letters and 20 other signs taken from the
bitmap font; on the bitmap path it is all 188 glyphs. The conversion report
(`gfx/paper-font-conversion.json`, key `option2`) records the source mode, the
grid and its source lines, the hashes, the glyph counts, and each glyph kept at
option 1 with the reason. If the file cannot be made, the build prints a warning,
leaves no `reading12.awp`, and the game draws option 1.

### In the game

The file is read once, at the first page, into its own allocation: 7,503 bytes from
the TrueType font and 9,408 from the bitmap font (option 1: 4,932 and 5,780).
Each paper and ink pair gets a 16-entry colour table: entry 0 is the paper,
entry 15 the ink, and the fourteen between are the palette's nearest colours to
their mix (skipping the colours the interface reserves). Since v0.0.75-dev13 each
pixel of a letter uses the table of the paper under that pixel, so letters over a
textured page blend into each part of it. Where a letter reaches into the one
before it, the pixel already holding that ink is mixed with the new coverage
instead of being overwritten by a lighter edge. Before, each glyph used one table,
taken from the paper under its first inked pixel. Font option 1 uses the same
tables: its two edge shades are levels 5 and 10 of 15. Sixty-four tables are kept
(32 before v0.0.75-dev13), about 1.9 KB together with the copy of the palette they
were made from. A flat page needs one per ink. The journal on the original's open
book needs 39 to 43, measured by the real renderer on the host (see "In the engine"
below); an earlier host simulation had put it at 11 to 21. Not yet measured in the
game. A new pair costs 14 nearest-colour searches, and a palette change empties the
tables.

A missing file means option 1, silently. A file that cannot be read, does not fit,
or does not match option 1's advances is reported in one console line, and option 1
is drawn.

The synthetic tests (`tests/test_reading_font.py`, and
`tests/aga_reading_font_test.c` with the real renderer and the journal's own link
boxes) cover:

- the format, every advance and the line;
- the 16 levels inside option 1's pixels;
- the refusal of a font the inputs do not make;
- the file written and removed by the build step;
- the default and the saved setting;
- option 1's letters placed and wrapped as before;
- one table per paper and ink, matching the palette;
- each pixel mixed toward its own paper, in both options, over a page of two
  papers in turn, and a pixel of the same ink composited, never lightened;
- the clipping and the link widths;
- every fallback.

The Options row is tested in `tests/aga_menu_test.c`. Not yet measured on the
target machine: the draw time of a page.

### Larger letters

Since v0.0.75-dev13 a few letters are also made larger than the body's 12 pixels,
for the journal index's layout (docs/WORLD_MAP_AND_JOURNAL.md, setting 5): the
capitals **A** to **Z** at 15 pixels, the letters of **Topics** and **Quests** at
14, and those of **Cancel** and **Back** at 13. One list in
`tools/reading_font_aa.py` (`READING_SETS`) names them; the build makes font
option 2 at each of those sizes in memory, from the same font and in the same way
as the body's, and keeps only those letters, cut to their ink, each size in its own
small file: `gfx/reading-letters13.awr`, `reading-letters14.awr` and
`reading-letters15.awr`. A whole option 2 font at 13 or 14 would be 8,371 or 9,286
bytes; the three files are 310, 455 and 1,815 bytes from the TrueType font (2,580
in all) and 255, 353 and 1,645 from the bitmap font (2,253). The body's
`reading12.awp` is unchanged.

Since v0.0.76-dev3 the size 13 also holds the letters of a scroll's buttons:
**Take**, **Close**, **Next**, **Prev**, an owned scroll's **Steal**, and the
opening notes' **Duties** and **Accept** (`SCROLL_BUTTON_WORDS`, see "Books and
scrolls on the paper" below). Its file has 23 letters instead of 8, 937 bytes from
the TrueType font and 781 from the bitmap font (3,207 and 2,779 for the three
files).

The game reads a size's file when a reading screen first asks for it (the journal
index's first drawing reads all three), each into its own allocation at its own
length, counted with the screen's paper in `dbg ui palette`, and frees them when
the screen closes; nothing is read again while it stays open, and nothing is held
while no reading screen is open. A word is drawn at its size only when every one of
its letters is in that size's file, and only while font option 2 draws the body;
otherwise, or when a file is missing, cannot be read or finds no memory (one console
line for the last two), the whole word is drawn at 12 in the same place. Any reading
screen may use them; a book's pages do not, a scroll's buttons do. Adding a word
means one line in `READING_SETS`.

`tests/test_reading_font.py` checks the files against option 2 at each size and the
build step's files and report; `tests/aga_reading_font_test.c` draws every letter
and word with the real renderer (placement, mixing, clipping, the file checks, the
memory held and freed, each fallback); `tests/test_journal_index_font.py` places the
game's own letters in the index's cells and boxes, and a scroll's button words in
their boxes. Not yet measured on the target
machine: the time to read the three files, and the memory allocator's own cost per
allocation.

## The reading screens' paper

Since v0.0.75-dev13 the reading step (`tools/prepare_reading.py`) writes the
reading screens' paper from the original's art, as the original lays it out:

| File | Size | From |
| --- | --- | --- |
| `reading/spread.awi` | 320 x 200, 64,008 bytes | the open book (`tx_menubook`): the journal and bound books, two pages |
| `reading/index.awi` | 142 x 184, 26,136 bytes | the bookmark (`tx_menubook_bookmark`) over the right page, drawn at x 165 for the journal's index |
| `reading/scroll.awi` | 320 x 200, 64,008 bytes | the scroll (`scroll`): scrolls and notes |
| `reading/btn_WORD.awi` | 26 to 56 wide, 30 to 42 rows, 866 to 1,688 bytes | the word pictures (Prev, Next, Close, Take, Journal, Topics, Quests, Cancel, Options, Show Active, Show All): idle, over and pressed stacked |
| `reading/paper-bank.txt` | 26 lines, about 400 bytes | the reading palette's colours |

Each page is sampled down by area, with the art's transparent edges over a dark
back, then flattened toward a plain paper so that small letters stay legible:
the page 41 %, the bookmark 49 % and the scroll 56 % of the way, faded in over
8 or 9 pixels from the edges. `PAPER_FLATTENING` is the one strength: 1.0 is the
default, 0.0 the art as it is. A word picture is scaled as the original's window
is to the screen. A pixel less than half covered is left to the page (entry 240
marks it). Where a word picture is missing, the screen keeps the text button.
The English Next picture has a 7-pixel strip of garbage on its right edge, cut
as OpenMW cuts it.

The game palette has no warm cream near the paper. Its nearest colours are greys
and the status-bar colours, so quantized onto it the page turns salmon: 72 % of
the spread's page lands on status-bar entries, a mean distance of 19 from the
wanted colour. A reading screen covers the status bars, so the 26 status-bar
entries that are not window inks (225 to 253 without 236, 240 and 253) are given
other colours while it is open. Entries 250, 251 and 252 show three of the
journal's colours exactly: the index's tab red (145,31,21) and hover red
(170,32,18), and the pressed link colour (112,126,207). The other 23 get the
paper's own colours, fitted over the three pages and the word pictures. The rest
of the palette stays the one in use.
The art is quantized onto that palette by the interface's own rule, so a window
ink or a palette ramp's entry is never used.

Measured on the game's art and the v0.0.75-dev11 palette, over each page's area
(distance from the wanted colour to the shown one):

| Page | Default strength: mean / 95th percentile | On the fitted entries | Full art strength: mean / 95th percentile |
| --- | --- | --- | --- |
| Open book | 5.0 / 21.2 | 94.1 % | 6.4 / 20.1 |
| Bookmark (index) | 6.4 / 18.5 | 86.6 % | 8.8 / 19.1 |
| Scroll | 3.1 / 9.2 | 95.8 % | 5.0 / 10.3 |

On the game palette alone the same pages measure 19.0, 19.9 and 17.3 (means).
With 25 fitted entries, before the index's two reds were fixed, the default
strength measured 4.7 / 17.1, 6.1 / 16.3 and 2.9 / 8.7; fixing one red alone
costs the same as fixing both.

With the paper shown, the journal's own colours stay as close as before, or come
closer. The heading red and the two link colours are window inks, so they are
shown exactly. The pressed link colour is shown exactly through entry 252; on the
v0.0.75-dev11 palette alone its nearest entry is 54 away. The index's two reds are
shown exactly through 250 and 251. The palette's own reds are bank entries, so
without them both reds were drawn as a brown (96,67,36), 63 and 84 away. The rest are within 35
of their wanted colour, on the v0.0.75-dev11 palette. The farthest is the scrollbar's
gold, at 34.4 with the paper and 30.3 without.

Tested in `tests/test_reading_paper.py` with synthetic art: the strength, the
transparent edges, the bookmark patch, the scroll's back, the quantizing rule,
the fitted entries (at least 85 % of each page on them, no window ink), and the
word pictures' size, key, states, Next's cut and a missing picture.

### In the engine

The interface (`aw_ui.c`, `AW_UIPaperOpen` to `AW_UIPaperClose`) holds the paper
for a reading screen while it is open. Since v0.0.75-dev13 the journal draws it:
its open book, the bookmark under its index, and its buttons as the word
pictures (docs/WORLD_MAP_AND_JOURNAL.md). The book and scroll reader draws it
too (see "Books and scrolls on the paper" below).

- **Shown palette.** The screen's palette hook returns the palette in use with
  the bank's 26 entries and the screen's window inks written in
  (`AW_UIPaperPaletteInto`). The palette in use itself is never written, so the
  palette shown before comes back exactly when the hook stops returning it.
- **Colour picks.** While the bank is shown, an interface colour pick lands on it
  only where a bank entry shows exactly the colour asked (the pressed link
  colour). The colours the interface keeps picked are made again when the screen
  opens and when it closes. The interface's text gold is a status-bar entry on
  the v0.0.75-dev11 palette.
- **Cursor and frame.** The pointer and the window frame art use status-bar
  entries (227 and 233; 227, 233 and 243 on the v0.0.75-dev11 image). While the
  bank is shown, each such pixel is drawn as the nearest entry outside the bank
  to its own colour, so neither takes a paper colour. The console's letters use
  none of them.
- **Lettering.** The reading font's tables mix each letter against the shown
  palette: the fitted entries in their paper colours count as levels. A table is
  kept per paper and ink pair. The journal on the open book asks for 39 to 43
  pairs a frame (its dated pages and its index; 27 for the quests, 3 on the plain
  pages), measured by the real renderer on the host with the game's art, the
  converter's paper and the v0.0.75-dev11 palette. With the 32 tables kept
  before, 43 to 71 tables were made again every frame, each 14 nearest-colour
  searches. 64 are kept since v0.0.75-dev13 (576 bytes more), and a page that
  does not change makes none after its first frame.
- **Memory.** The bank and its remap (620 bytes) are read when the screen opens.
  Each picture is read the first time it is drawn, into its own allocation, and
  everything is freed when the screen closes. The journal's open book, bookmark
  and its word pictures together held 100,023 bytes with every view drawn (the
  converter's files for the game's art), and 0 after the journal closed.
  `dbg ui palette` names the bank and the bytes held; with the journal open its
  first line reads "game palette (unshifted) with the reading paper's 26 entries
  (225-253) and the journal's header red, ...".
- **Fallbacks.** An image without the files draws the plain pages silently. A
  bad bank file, or no memory for it, shows no art at all, because the art's
  colours are the bank's, and says so in one console line. A picture that is bad
  or has no memory leaves the screen's flat page or text button, with one line.

Tested in `tests/aga_reading_paper_test.c` (through
`tests/test_aga_native_source.py`) on the real renderer with fixture files:

- the bank shown exactly, with the palette in use unchanged;
- no pick on the bank while it is shown, and its entries the interface's again
  after close;
- the cursor and frame with no pixel in a paper colour, each within the nearest
  pick's distance of its own colour;
- the lettering tables judged in the shown palette;
- the pictures drawn and clipped;
- the bytes held, and 0 after close;
- seven bad banks, a missing bank, and no memory for the bank or for the page art.

The journal on the paper is tested in `tests/aga_reading_font_links.c` (through
the reading font test) on fixture files, and in `tests/aga_worldui_test.c`:

- the open book's and the bookmark's pixels where no text or button is drawn;
- each button's picture inside its click area, at rest, under the pointer and
  pressed; a missing picture drawn as its text;
- the palette shown: the game's, the bank's entries as the bank file gives them,
  the window inks exact, and none at all from the first frame of the console, a
  load or a crossing; the game palette unchanged after close;
- `dbg ui palette`'s two lines with the journal open;
- no reading table made again on a page that does not change;
- the bytes held while open and 0 after close; no memory for the open book: the
  plain pages, said once;
- the paper taken when the journal opens and let go however it closes (J,
  Escape, a load or crossing, the console), never by the map;
- a button acting when let go over it, and not when let go elsewhere.

### Books and scrolls on the paper

Since v0.0.75-dev13 the reader (`aw_reader.c`) lays its text out as the journal
does. Up to v0.0.75-dev12 a book, a scroll and a note were one white page of 8
lines, 274 pixels wide, with boxed text buttons.

| Text | Paper | Text area | Lines (baselines) |
| --- | --- | --- | --- |
| A book | `spread.awi`, two pages a screen | left page from x 22, 127 pixels wide; right page from x 171, 129 wide | a page's first line at 26, the first page's too; 14 apart, 9 more after a blank line; none below 166 |
| A scroll, letter or note | `scroll.awi`, one page a screen | from x 25, 271 pixels wide | a page's first line at 31, the first page's too; none below 158 |

A book keeps the journal's margins: 9 pixels inside the left page's paper (x 13
to 154) and 8 inside the right page's (x 165 to 308). The scroll's paper,
measured the same way, runs from x 16 to 304 and from row 17 to 166. It is 3
pixels narrower on the left and 4 on the right than the open book, so its text
keeps the same 9 and 8 pixel margins from its own edges, and its rows start 5
pixels lower and end 8 pixels higher, as its paper does. A blank line never
starts a page, and one that does not fit ends the page.

Whether a text is a scroll is the game record's own flag (the third field of its
book data). The book stage writes it into `books.awb` as the top bit of the
index entry's length. A `books.awb` written before has the bit clear, so the
reader shows all of its texts as books. The opening's notes (the generic reader)
are always scrolls.

Since v0.0.76-dev3 no book or scroll shows its name above its text. The
original's book and scroll windows draw the record's text only, and many texts
begin with their own title, so the name was shown twice (for example *Lives of the
Saints*). Counted on the v0.0.76-dev2 build's `books.awb`, case and markup
ignored:

| The name in the text | Texts | Books | Scrolls |
| --- | --- | --- | --- |
| its first line | 143 | 123 | 20 |
| the first line starts with it, or with a part of it | 18 | 15 | 3 |
| a line among the next three | 5 | 3 | 2 |
| somewhere else | 14 | 12 | 2 |
| nowhere | 321 | 166 | 155 |
| all | 501 | 319 | 182 |

A text without its name loses nothing the original shows: the name stays on the
pointer's prompt, in the inventory and in `dbg reader status`. The same holds for
the opening's release papers, made from a book record. The old opening's two
notes of the captain keep his name above his words, as the original's dialogue
window names its speaker. A first page now starts at its first line's row, so it
holds one line more than before (two when the name took two lines). The screen
counts below were measured with the name shown.

The buttons stand in the journal's places: Prev at x 14 and Next at x 270 while
there is a page that way, Take at x 60 and Close at x 196. On a book they are the
word pictures, each centred in its box, lit under the pointer and pressed while
the left button is held on it. Steal, Duties and Accept have no picture and are
drawn as text, Steal in the index's hover red. A missing picture is drawn as its
word.

On a scroll the buttons are words since v0.0.76-dev3. The pictures are the same
on both (Take 27 by 11 pixels with 66 pixels of ink, Close 28 by 12 with 76, Next
26 by 11 with 74, Prev 26 by 11 with 71), but the scroll's paper ends at row 166
and its buttons' row lies on its dark back (drawn as 25,23,17; mean luminance 0.009 under
the four boxes, against 0.49 to 0.54 on the book's pages). Their brown letters
with light, paper-mixed edges read there as hollow outlines. The original's
scroll has no such row: its Take and Close sit on the scroll art at the top. So a
scroll draws each button's word in the reading letters at 13, the journal
buttons' size, with its ink centred in the same box and its baseline at 183 (rows
172 to 187, above the line of keys). It uses the dialogue window's golds for text
on a dark window:

| State | Colour | Contrast on the back |
| --- | --- | --- |
| unlit | 202,165,96 (the original's `color_normal`) | 7.7 to 1 |
| under the pointer | 238,221,170 | 13.3 to 1 |
| held | 243,237,221 (`color_normal_pressed`) | 15.3 to 1 |
| Steal, unlit | 200,60,30 (`color_negative`) | 3.5 to 1 |

The old text buttons' brown was 2.0 to 1 and the book's Steal red 2.5 to 1 there.
The game palette has 238,221,170 (the menus' cream); the other three are window
inks while a scroll is shown, with the paper's bank or without it. Without the
reading letters at 13 the word is drawn at 12, centred the same way. The click
boxes are unchanged. A click acts when pressed, as before, so a held button shows
only while a page button stays down after its page turned.

A line in the console's letters below names the screen ("Page 1/2" counts screens,
two book pages each), the use key's Take or Steal, and Esc's Close. A click on a
button is its key. Elsewhere on the page, the left half turns back and the right
half turns on. The reader's palette hook shows the paper's bank while a text is
open, and nothing otherwise. Without the paper files the same places are drawn on
plain pages of the paper's shape.

A picture in the text is a card ([BOOK_PICTURES.md](BOOK_PICTURES.md)): a frame
two rows high in its page's text column, as wide as the column, from 2 pixels
above its first row's letters. Each page of a book shows its own cards, and a
card that does not fit below a page's last row starts the next page whole. Tab
shows the first picture of the pages shown, the left page's before the right
page's, and Page Up and Page Down go through the others. A click on a card shows
its picture and turns no page. The picture is shown on the game's colours, and
the paper's are shown again when the reader goes back to the pages. The base
game's texts carry 40 cards in 29 texts: 6 books and 23 scrolls.

Screen counts against the v0.0.75-dev12 reader (8 lines of 274 pixels a screen,
a card two lines), measured with the base game's texts, their cards and the
book font's advances (text defines not filled in):

| Texts | Fewer screens | Same | More | Screens before | Screens after |
| --- | --- | --- | --- | --- | --- |
| 299 books | 277 | 22 | 0 | 4,817 | 3,485 |
| 146 scrolls | 52 | 94 | 0 | 627 | 531 |

The longest, `bk_realbarenziah5`, goes from 123 screens to 88 (176 pages).
`dbg reader status` still counts pages.

Tested in `tests/aga_reader_paper_test.c` (through
`tests/test_aga_native_source.py`) with the real reader on synthetic texts:

- each side's place, wrap width and rows, the paragraph gap and the last row;
- no name above a book's, a scroll's or a book record note's text, a speaker's
  name above his words, the name in `dbg reader status`;
- a `books.awb` of before the flag read as books, the flag giving the scroll;
- a book's word pictures in their three states or their text, Steal's red;
- a scroll's words at 13 in their boxes in each state's gold, Steal's
  `color_negative`, the inks in its palette, the fallback at 12;
- the paper opened on every opening and closed on every closing;
- the palette hook only while a text is open.

`tests/test_reading_font.py` ties `SCROLL_BUTTON_WORDS` to the reader's own words
and size; `tests/test_journal_index_font.py` places them, in the game's own
letters, inside their boxes and above the line of keys.

`tests/aga_reader_cards_test.c` (through `tests/test_book_pictures.py`) checks
the cards on the paper: a card on a book's left page, one on its right page, one
on a scroll, and a click on a card against a click on a page half.
`tests/test_book_texts.py` checks the flag in the book stage.


## dev2 maintainer feedback / dev3 recommendation

The supplied Sellus Gravius paper capture still shows rough, broken-looking
bitmap strokes with the current filled-ink treatment. Prefer conversion using
usable owned TTFs for papers and dialogue; this remains the recommended visual
path. The bitmap build is retained for compatibility and comparison, without a
claim of equivalent text quality or a new glyph-quality fix in dev3.
