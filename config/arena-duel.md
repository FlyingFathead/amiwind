# The Duel page's picture

`arena-duel.awb` is the picture of the Duel page (Extras > Vivec Arena > Host duel or Join duel; the engine's
`engine/aga/src/aw_arena_page.c`), version 3.1.

Original artwork by FlyingFathead

It is fan tribute artwork, made for AmiWind. No file of the original game is in it.

## The file

- 64,776 bytes, SHA-256 `e9f3397f5577761ae49460b4cb700ddc17fa6618235bbbace9d9aa47eaf6d9bd`.
- `AWB2`, the width 320 and the height 200 (two bytes each, the low byte first), 256 colours of three bytes, then
  64,000 bytes, one a pixel.
- The game shows it as it is, in its own colours. Host Duel is painted lit. When another button is chosen, the page
  redraws only that button and Host Duel, from the picture's own pixels and colours.
- The builder copies it into the image as `id1/arena-duel.awb` and stops on any other file (`tools/build_aga.py`), as the
  source package does (`tools/release.py`). `tests/test_arena_page.py` checks the four screens byte for byte.

## Font notice

The picture came with a drawing module whose lettering uses the DejaVu fonts, and with their notice, which is kept here.
No font file and no letter table of that module is in AmiWind.

DejaVu fonts, <https://dejavu-fonts.github.io/>. Copyright (c) 2003 by Bitstream, Inc. All Rights Reserved. Bitstream Vera
is a trademark of Bitstream, Inc. DejaVu changes are in public domain.

> Permission is hereby granted, free of charge, to any person obtaining a copy of the fonts accompanying this license
> ("Fonts") and associated documentation files (the "Font Software"), to reproduce and distribute the Font Software,
> including without limitation the rights to use, copy, merge, publish, distribute, and/or sell copies of the Font
> Software, and to permit persons to whom the Font Software is furnished to do so, subject to the following conditions:
>
> The above copyright and trademark notices and this permission notice shall be included in all copies of one or more of
> the Font Software typefaces.
>
> The Font Software may be modified, altered, or added to, and in particular the designs of glyphs or characters in the
> Fonts may be modified and additional glyphs or characters may be added to the Fonts, only if the fonts are renamed to
> names not containing either the words "Bitstream" or the word "Vera".
>
> This License becomes null and void to the extent applicable to Fonts or Font Software that has been modified and is
> distributed under the "Bitstream Vera" names.
>
> The Font Software may be sold as part of a larger software package but no copy of one or more of the Font Software
> typefaces may be sold by itself.
>
> THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
> ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF COPYRIGHT, PATENT,
> TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL BITSTREAM OR THE GNOME FOUNDATION BE LIABLE FOR ANY CLAIM, DAMAGES OR
> OTHER LIABILITY, INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL DAMAGES, WHETHER IN AN ACTION
> OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM OTHER
> DEALINGS IN THE FONT SOFTWARE.
>
> Except as contained in this notice, the names of Gnome, the Gnome Foundation, and Bitstream Inc., shall not be used in
> advertising or otherwise to promote the sale, use or other dealings in this Font Software without prior written
> authorization from the Gnome Foundation or Bitstream Inc., respectively. For further information, contact: fonts at
> gnome dot org.
