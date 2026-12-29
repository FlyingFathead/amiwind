# Project state

_Last updated with AmiWind v0.0.77 (29 December 2026)._

This page says where the project stands and which page holds each part of the state. It carries no counts of its own: every
number lives on a page that is written from data and compared with a fresh render by the test suite, so it follows the
build. The older, dated versions of this page are kept as history, in [Project state up to
v0.0.69](history/superseded/PROJECT_STATE_v0.0.69.md).

## The newest release and the version in development

The newest release is [v0.0.77: And The Seventh Brings Return](releases/notes/RELEASE-v0.0.77.md), made on 29 December
2026. It runs on CHIM Engine v0.2.2 and needs 32 MB of Fast RAM. It is about the game keeping more of the player's state
in a save and about the tools around the game (the script editor, floppy exchange disks, the serial debug link, the
Toolkit's map and the automated route walks), and brings no new space of its own. What it changed, what is seen in play of each change and what is known to be wrong are in its release notes; the
front page, the [README](../README.md), summarises it.

The next version is v0.0.78, with no snapshot yet. The [changelog](CHANGELOG.md) lists every snapshot and release.

## Where each part of the state is kept

| What you want to know | Page | Kept by |
| --- | --- | --- |
| What is in the game, what is partly in and what is missing | [Game features](GAME_FEATURES.md) | generated from the feature tracker |
| What comes next, in order | [Roadmap](ROADMAP.md) | generated from the same tracker |
| Every change of every snapshot and release | [Changelog](CHANGELOG.md) and the [release index](releases/README.md) | written with each snapshot |
| Which places are built and how far | [CHIM Progress Tracker](chim/PROGRESS_TRACKER.md) | counted from the build data |
| What every magic effect does in the game | [Magic effects](MAGIC_EFFECTS.md) and the [casting tracker](MAGIC_CASTING.md) | computed from the masters, the engine and the tries |
| Which scripts run | [MWScript features](MWSCRIPT_FEATURES.md) | generated |
| What the automated playthroughs have tried | [Macro library](MACROS.md) | generated from the tries ledger |
| How far the main quest's automated playthrough has been played, rung by rung | [The main quest: tries and outcomes](macros/quest-main.md#the-chain-rung-by-rung) | generated from the tries ledger and the chain list |
| What is wrong, and since when | [Bug tracker](BUGS.md) | generated from the register |
| How the game runs on real Amiga hardware | [AmiWind on real hardware](REAL_HARDWARE.md) | written from testers' reports |
| How to build and play it | [Building and playing](BUILDING_AND_PLAYING.md) | written with the builder |
| Every document, by topic | [Documentation index](README.md) | generated |

## Earlier releases

The releases since v0.0.69, the last one the old page described, with their titles: v0.0.70 Weather The Storm (30 November 2026),
v0.0.71 The Wolf Is Loose (2 December 2026), v0.0.72 On The Roadmap Again (9 December 2026), v0.0.73 Enchant, Automate And
Repair (13 December 2026), v0.0.74 In Good Company (17 December 2026), v0.0.75 Waiting For The Nerevarine (21 December
2026), v0.0.76 Groove Is In The Heart Chamber (24 December 2026) and v0.0.77 And The Seventh Brings Return (29 December 2026). The release notes of each are in the [release index](releases/README.md).

## How this page is kept

Every public page has a kind in [config/docs-pages.json](../config/docs-pages.json), and `tools/docs_pages.py check` refuses
this page, and every other page that says what the project is now, when its last-updated version is older than the previous
release. The suite runs that check.
