# Project media

_Last updated with AmiWind v0.0.79 (2 January 2027)._

`resources/media/AmiWind_logo.png` is the AmiWind logo: the gold AmiWind name
under the line "An open-source RPG engine for the Commodore Amiga", on a
transparent background. It is the project's own logo, supplied by FlyingFathead
on 8 October 2026, and is stored with the pixels exactly as supplied (asset fixed on 11 October 2026).
The README shows it at a
reduced display width; the stored PNG is not resampled or replaced.

Dimensions: 2172 × 724 pixels, 8-bit RGBA.

SHA-256: `ee59ba43c7c47fd0df725ee7a55d36b7bf577944653d45991e7c2b5f93d8704a`.

These named project assets are included in the public source allowlist.
Converted Morrowind artwork, fonts, audio, movies and ROMs remain private build
inputs.

## Name-only logo and wordmark

`resources/media/AmiWind_logo_name_only.png` is the gold AmiWind name, framed
tightly around the letters. It heads the [AmiWind Toolkit](AMIWIND_TOOLKIT.md)
and is the source of the in-game menu logo.

Dimensions: 1813 × 309 pixels.

SHA-256: `3b20caefa58d8bd1056a71acba1413de8525ab35ac29005729a0b35f27f6f346`.

`resources/media/AmiWind_wordmark.png` is the gold AmiWind name under the line.
The image builder uses it for the startup screen.

## Front cover

<p align="center">
  <img src="../resources/media/AmiWind_cover.png" width="360" alt="The AmiWind front cover: the gold AmiWind name on black, with the red and white checkered ball and the line The Elder Scrolls III: Morrowind on Commodore Amiga">
</p>

`resources/media/AmiWind_cover.png` is the AmiWind front cover: the gold AmiWind name, the red and white checkered ball and the
words "The Elder Scrolls III: Morrowind on Commodore Amiga" on black. It has the shape of a game box, so it can serve as the
box picture in game launchers such as RetroArch. It was made for this project and supplied by the maintainer on
2 January 2027; the file holds the pixels exactly as supplied and no metadata. It holds no artwork of the original game,
whose name belongs to its owners. The game does not use it.

Dimensions: 1049 × 1500 pixels, 8-bit RGB.

SHA-256: `e58f59f313e26b7b8145735daae469ef8f7f6d581a6e7c88e34d4d2fadcd0c8a`.

## In the game

The image builder makes a private startup stream from the wordmark: fade
in from black, brief hold, fade out, with the two lines "An open-source RPG
engine" and "for the Commodore Amiga" drawn below it. Esc goes to the main menu.
The menus show a 200x40 copy of the name-only logo, without the line, made
during image creation; no extra runtime overlay buffer is needed. Its colours
come from the game palette's own gold entries (never the reserved status-bar
colours or the sky colour bank), so it matches the gold of the menu text
([UI-MENU-LOGO-32](bugs/UI-MENU-LOGO-32.md)). `build_aga.py image --menu-logo
legacy` still makes the previous version (the wordmark in nearest palette
colours) for comparison. The PNGs
in `resources/media/` remain the reusable masters.

## Use in media

The AmiWind logos in `resources/media/` are free to use in media about AmiWind:
articles, reviews, videos, streams and magazine coverage.
