# Pictures in books, scrolls and notes

_Last updated with AmiWind v0.0.76-dev3 (23 December 2026)._

Some books carry pictures: the maps in the guides to the regions and the provinces, the Morag Tong seal on the writs,
and the drawings in a few illustrated books. The original game draws each picture in the text, stretched to the size
its tag asks for. A small picture fits the reader's page at that size, and since v0.0.76 it is drawn in the text as
the original draws it: the Morag Tong seal on the sixteen writs. A larger one shrunk to the page at 320 x 200 would not
be readable (the place names of a map blur into the drawing), so AmiWind shows a card in its place and opens the
picture full screen.

## On the page

**A picture in the text.** A picture is drawn in the text, at the width and height its tag asks for, when it fits the
page at that size: at most 127 pixels wide (the narrowest text column, a book's left page; the right page is 129 and a
scroll's page 271) and at most 138 pixels high (ten rows of text, a scroll's whole page), its texture asked for at one
size only, and not a map with a label table (a map opens lettered, below). The writs' seal is 96 x 96. It takes as many
rows of the text as its height needs, from 2 pixels above its first row's letters, and keeps the same 4-pixel gap to
the next line's letters as a card does (a 26-pixel picture takes two rows, the seal seven). It is aligned in its column
as the original aligns it: by its paragraph's alignment, left unless the paragraph says centre or right (the writs'
seal is centred). It is never split: one that does not fit below a page's last line starts the next page, whole. Its
clear pixels show the paper; its own pixels were reduced for the paper it lies on (the edge of a picture whose texture
fades out is mixed toward the colour of the book's or the scroll's paper), on colours outside the paper's own, so it
shows as made on the paper.

When a picture in the text cannot be shown, its place shows a frame with its text and why: "Not in this image" (the
image has no file for it, or the file is not that picture) or "No memory to show it" (the frame of a picture under 26
pixels shows its text alone).

**A card.** Every other picture shows a framed card of two lines in its place: what the picture is ("Map: The Empire",
"Picture") and the key that opens it. The card sits in its page's text column, as wide as the column: on a book's two
open pages each page shows its own cards, and a scroll or note shows its cards on its one page
([the paper](PAPER_FONT_OPTIONS.md#books-and-scrolls-on-the-paper)). A card is never split over two pages either.

| Key | What it does |
| --- | --- |
| Tab | shows the first picture of the pages shown full screen (a book's left page before its right page), a card's or one in the text |
| a click on a card or a picture in the text | shows that picture; a click elsewhere on a page turns the pages, as without a picture |

With no picture on the pages shown, Tab does nothing in the reader, as before the cards. The pages, their number and
the reader's buttons (Prev, Take or Steal, Close, Next) stay as they were. The view keys are keys the reader takes by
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

**Original art.** Every picture, a picture in the text too, and a lettered map after Tab, can be seen at its own size,
one texture pixel to one screen pixel, on the game's colours. A picture larger than the screen starts centred and
moves with the arrow keys or the wheel.

## What is read when

Nothing of a picture is kept in memory while it is not shown. A picture in the text is read when its page is drawn
and freed when the page turns, when a picture opens full screen and when the book closes, so at most the pictures of
the pages shown are kept (the seal: 9 KiB). A picture shown full screen is read from the image when its view opens,
and freed when the view or the book closes. The region maps are 512 x 256 (128 KiB while one is shown), the largest
picture is the Bloodmoon stone map at 512 x 512 (256 KiB), and a lettered map is 320 x 200 (about 63 KiB).

When a picture cannot be shown full screen, the page stays and the card says why: "Not in this image" (the image has
no file for it, or the file is not a picture) or "No memory to show it". The information box of a carried book shows a
card, and a picture in the text, as its text in brackets.

## How the pictures are made

| Step | What it does |
| --- | --- |
| the books stage (`tools/prepare_books.py`) | resolves each picture of a book as the original game does (`.dds` first, then the file itself, then the name with the tag's size), writes the picture's line into the text (the picture in the text with its size and alignment when it fits, else the card), and writes the texture at its own size beside the texts; a picture whose texture the game data does not have is left out, as the original leaves it out |
| the image (`tools/build_aga.py`, the books step) | puts every picture on the image's final palette as its original art (`id1/bookart/NNN.awi`); for a map with a table the lettered map (`id1/bookart/NNN.awm`) from the image's own fonts; for a picture in the text that picture at its tag's size (`id1/bookart/NNN.awd`), reduced for the paper it lies on |
| the reader (`engine/aga/src/aw_reader.c`) | draws the pictures in the text and the cards, and reads a picture when its page is drawn or its view opens |

A picture in the text is made by `tools/book_pictures.py`: its texture is area-averaged once to the tag's size, a
pixel that is then almost clear (under 8 of 255) is left clear, and every other pixel is laid over the paper's colour (the median of the
book's or the scroll's paper art, read from the image on the paper's palette) and set to the nearest colour of the
game palette outside the paper's bank and the reader's inks.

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
on a page half. `tests/aga_reader_inline_test.c` runs it with pictures in the text: their places centred, right and
left, the next page for one that does not fit, the memory they hold page by page, and each refusal (no file, the wrong
file, no memory, too wide, too high).

In the game, `tests/macros/mechanics/books/picture_books.awdbg` opens The Firmament where it lies in the census office
and shows The Warrior, then the Guide to Balmora (its lettered map and the original) and a Morag Tong writ (the seal in
the text and full screen), with a still after each.

## Console

`dbg reader status` names the open book's page, a line per picture of the pages shown and the picture shown. A picture
in the text says where it is and whether it is drawn:
`reader: picture 1 of the page: "Picture" (picture 019), in the text 96x96 at 112,20, drawn` (or `not drawn yet`,
`not drawn: no memory to show it`, `not drawn: not in this image`). `dbg reader view N` shows the Nth picture of the
pages shown, `dbg reader original` a shown map's original art, `dbg reader back` the pages again. `dbg inventory use
ITEM` opens a carried book in the reader with the inventory window's own keys
([AMIWIND_CONSOLE_COMMANDS.md](AMIWIND_CONSOLE_COMMANDS.md)).

## Not yet

- The larger drawings (The Firmament's three signs and the other illustrated books, 240 x 240 on the page, one 242 x
  242) are cards. Drawing them in the text, reduced to the column or at their size, is a choice still open.
- A card shows no preview of its picture in proportion.
- A picture whose texture the game data does not have is left out, as in the original (one note of the expansions
  names such a texture).
