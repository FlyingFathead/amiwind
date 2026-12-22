# Pictures in books, scrolls and notes

_Last updated with AmiWind v0.0.75-dev13 (21 December 2026)._

Some books carry pictures: the maps in the guides to the regions and the provinces, the Morag Tong seal on the writs,
and the drawings in a few illustrated books. The original game draws each picture in the text, stretched to the size
its tag asks for. At 320 x 200 a picture shrunk to the reader's page would not be readable (the place names of a map
blur into the drawing), so AmiWind shows a card in its place and opens the picture full screen.

## On the page

Where a picture sits in the text, the page shows a framed card of two lines: what the picture is ("Map: The Empire",
"Picture") and the key that opens it. The card sits in its page's text column, as wide as the column: on a book's two
open pages each page shows its own cards, and a scroll or note shows its cards on its one page
([the paper](PAPER_FONT_OPTIONS.md#books-and-scrolls-on-the-paper)). A card is never split over two pages: one that
does not fit below a page's last line starts the next page.

| Key | What it does |
| --- | --- |
| Tab | shows the first picture of the pages shown full screen (a book's left page before its right page) |
| a click on a card | shows that picture; a click elsewhere on a page turns the pages, as without a card |

With no card on the pages shown, Tab does nothing in the reader, as before the cards. The pages, their number and the
reader's buttons (Prev, Take or Steal, Close, Next) stay as they were. The view keys are keys the reader takes by
their names (Tab, Esc, Enter, the arrows, Page Up and Page Down), so no letter key is fixed here.

## The picture view

| Key | What it does |
| --- | --- |
| Esc, Enter or a click | back to the same pages, the book still open |
| Tab | a lettered map: switches between the lettered map and the original art |
| arrow keys, W A S D or the mouse wheel | moves a picture larger than the screen, 40 pixels a step (the original's scroll step) |
| Page Up / Page Down | the other pictures of the pages shown |

The keys are named at the foot of the screen (on a lettered map for its first moments only, so the map keeps the whole
screen). A key held down while the view closes does nothing more: the game sends one press for a held key. The view
is shown on the game's colours: the paper's own colours are shown again when it goes back to the pages.

**Lettered maps.** A map whose texture has a label table in `config/book-map-labels.json` opens as a lettered map: the
drawing is reduced once to the screen and its place names are set again at screen resolution, so every name reads.
This version letters every map the books carry: the Empire, the Balmora region, Red Mountain (shown by both books that
carry it), the Vivec cantons, the Ald'ruhn region, the Sadrith Mora region and, when the expansions are built, the
Bloodmoon stone map. The layouts are BookArt v2.3.0: the Empire, Balmora and the stone map keep the earlier v2.2
layouts it carries unchanged; Red Mountain, Vivec, Ald'ruhn and Sadrith Mora set their large names in the reading
font (option 2) and their place names in the console's letters, with leader lines out to the margins.

**Original art.** Every picture, and a lettered map after Tab, can be seen at its own size, one texture pixel to one
screen pixel, on the game's colours. A picture larger than the screen starts centred and moves with the arrow keys or
the wheel.

## What is read when

Nothing of a picture is kept in memory while it is not shown. The picture is read from the image when its view opens,
and freed when the view or the book closes. The region maps are 512 x 256 (128 KiB while one is shown), the largest
picture is the Bloodmoon stone map at 512 x 512 (256 KiB), and a lettered map is 320 x 200 (about 63 KiB).

When a picture cannot be shown, the page stays and the card says why: "Not in this image" (the image has no file for
it, or the file is not a picture) or "No memory to show it". The information box of a carried book shows a card as its
text in brackets.

## How the pictures are made

| Step | What it does |
| --- | --- |
| the books stage (`tools/prepare_books.py`) | resolves each picture of a book as the original game does (`.dds` first, then the file itself, then the name with the tag's size), writes the card line into the text, and writes the texture at its own size beside the texts; a picture whose texture the game data does not have is left out, as the original leaves it out |
| the image (`tools/build_aga.py`, the books step) | puts every picture on the image's final palette as its original art (`id1/bookart/NNN.awi`), and for a map with a table the lettered map (`id1/bookart/NNN.awm`) from the image's own fonts |
| the reader (`engine/aga/src/aw_reader.c`) | draws the cards, and reads a picture when its view opens |

The lettered map is made by `tools/book_pictures.py`. The map's own lettering is masked out of the texture's ink (a
coast, river or wall line a mask cuts is joined again by the table's short strokes), the drawing is area-averaged once
into the map's box on the screen, and each name from the table is set on it: the title and the large names in the
image's Magic Cards conversions (`gfx/magic16.awf`, `gfx/magicclear12.awf`) or in its reading font option 2
(`gfx/reading12.awp`, its 16 levels as they are, a heading a little heavier), the small names in the console's letters
(the 5 x 7 letters by default; a table may name the 3 x 5 ones, and a map may carry narrow letters of its own for a
name in a tight spot). A coloured map, such as the stone map, is read as one ink by its colour's lightness. The table
records each name's place and its measured box, and its leader lines (of any slope, drawn only on the bare page) and
their shade. The image refuses a lettered map, and keeps the original art alone with the
reason in its report, when a name lands on the map's ink, on a leader line or on another name, leaves the screen, or
measures differently from its recorded box (a changed font). `tools/book_pictures.py measure --id1 FOLDER` records the
boxes again with an image's fonts.

## Tests

`tests/aga_bookpictures_test.c` runs the real reader with the image's files: the cards laid out whole, the views, the
keys, the refusals and the allocations. `tests/aga_reader_cards_test.c` runs it on the paper, one case at a time (each
its own test in `tests/test_book_pictures.py`): a card on a book's left page, one on its right page (a card that does
not fit below the left page's last line starts the right page), one on a scroll, and a click on a card against a click
on a page half.

## Console

`dbg reader status` names the open book's page, a line per picture card on the pages shown and the picture shown.
`dbg reader view N` shows the Nth picture of the pages shown, `dbg reader original` a shown map's original art,
`dbg reader back` the pages again ([AMIWIND_CONSOLE_COMMANDS.md](AMIWIND_CONSOLE_COMMANDS.md)).

## Not yet

- Small pictures such as the Morag Tong seal are shown as a card too, not inline in the text.
- A picture whose texture the game data does not have is left out, as in the original (one note of the expansions
  names such a texture).
