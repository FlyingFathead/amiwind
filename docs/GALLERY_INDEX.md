# Your own gallery: the gallery index format

_Last updated with AmiWind v0.0.73-dev2 (11 December 2026)._

<!-- contents start -->
## Contents

- [The parts](#the-parts)
- [Start a gallery](#start-a-gallery)
- [The description](#the-description)
- [An entry](#an-entry)
- [Automated runs](#automated-runs)
- [Nothing missed](#nothing-missed)
- [Filling it from what is there](#filling-it-from-what-is-there)
- [Looking it up](#looking-it-up)
- [The page](#the-page)
- [Sharing the ones worth showing](#sharing-the-ones-worth-showing)
- [The previews](#the-previews)

<!-- contents end -->

Keep the stills and clips you take of AmiWind (by hand, or from your own automated test runs) in a gallery of your own,
and look at them in the [AmiWind Toolkit](AMIWIND_TOOLKIT.md#gallery) as a table: a thumbnail, the time and date, what it
shows, who took it, where in the game, why, the version and commit, and links. Videos play in the browser with seeking.
The page reads the index again whenever it changes, so a run that adds files shows them without a reload.

Your gallery stays yours: the index and the files live in folders you choose, and nothing in it goes anywhere unless you
copy it. The project's own public screenshots are on the [gallery page](GALLERY.md).

## The parts

| Part | What it is |
| --- | --- |
| The index | One JSON file, format `amiwind-gallery`, `"schema": 1`. Its JSON schema: [config/schemas/amiwind-gallery-1.json](../config/schemas/amiwind-gallery-1.json). |
| The media folder | Any folder holding your stills (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`) and clips (`.mp4`, `.webm`, `.mkv`, `.avi`; browsers play `.mp4` and `.webm`, the others open as a download). Entries name files by their path inside it. Files kept elsewhere come from extra, named folders: `--media-root NAME=DIR` for the tool and `--gallery-media NAME=DIR` for the server, and the index names their files `@NAME/path`. Only the main folder is looked through for unindexed files. |
| `tools/gallery_index.py` | Adds entries (checked against the format, written under a lock), makes thumbnails with ffmpeg when it is installed, checks an index, lists entries, lists the files that have none and exports the entries marked for sharing; with `tools/gallery_intake.py`, imports records of older files, fills entries for the files that have none, looks up a task's stills and clips, checks a report for files without an entry and writes a text digest ([Filling it](#filling-it-from-what-is-there), [Looking it up](#looking-it-up)). Python standard library only. |
| The Toolkit's Gallery tab | `tools/toolkit_serve.py --gallery INDEX --gallery-media DIR`, then the Gallery tab of the Toolkit (`amiwind-toolkit/gallery.html`). Read only. |

## Start a gallery

```sh
# one still, by hand
python3 tools/gallery_index.py add --index ~/aw-gallery/index.json --media-root ~/aw-shots \
  --media ~/aw-shots/balmora-bridge.png --who me --what "The bridge in Balmora at dusk" \
  --where-map balmora --where-space exterior --where-cell "Balmora (-3,-2)" \
  --where-global "-22000 -15000 800" --where-facing 90 --where-tilt -5 \
  --why-todo my-lighting-check --repo .

# look at it
python3 tools/toolkit_serve.py --gallery ~/aw-gallery/index.json --gallery-media ~/aw-shots
# then open the Toolkit address it prints and choose the Gallery tab

# or keep its place in the Toolkit's settings file (full paths), so a server started without --gallery serves it
python3 tools/gallery_index.py settings --index /home/me/aw-gallery/index.json --media-root /home/me/aw-shots
```

`--repo .` fills the version from the checkout's `VERSION` file and the commit from its HEAD; `--version`, `--commit`
and `--build` give them directly. The time is always the clock's (or `--epoch` for a file added later).

## The description

The page's table shows the thumbnail, the date, the time, the DESCRIPTION, the version and the commit; everything else
of an entry is behind the row's "Details". So the description is the main text, one or two sentences in this order:

1. what it shows;
2. what it was for: the task or bug in words, with its ID;
3. where in the game;
4. which job, run or session made it.

For example: "Repair window listing a worn cuirass, taken to confirm repair in play for MY-REPAIR-CHECK; Seyda Neen,
Arrille's Tradehouse; the repair run's session."

Without a typed `--description`, `gallery_index.py` writes one from the structured fields in that pattern
(`what`, `going_on` and the `why` IDs, the place, `who` with its run or session) and marks it `description_composed`.
The structured fields stay in the entry either way: they drive the filters and the details.

## An entry

| Field | Typed or automatic | Meaning |
| --- | --- | --- |
| `media` | typed | The still or clip, inside the media folder. One entry per file; `--update` replaces an entry. |
| `description` | typed, or written from the fields | The main text, as above. Never empty. |
| `what` | typed, required | What it shows: the feature or the action. |
| `who` | typed, required | Who took it: you, a job name, a test run. |
| `where` | typed, required | The place: `map`, `space` (interior or exterior), `master`, `cell`, `region`, `global` and `local` (x y z), `facing` and `tilt` (degrees), `clicked` (the object selected), `screen`; or `none` with the reason it has no place (a menu). |
| `why` | typed, required | `todo` (your task IDs) and `register` (bug IDs); at least one, plus an optional `note`. |
| `going_on` | typed | What is going on (what it was taken to check), used in a written description. |
| `run`, `macro`, `result` | typed | For automated runs: the run's id, the macro or script it played, and its result as the run states it. |
| `session` | typed | `id` and `folder` of the session the file came from. |
| `links` | typed | `LABEL=FILE` for a file in the media folder (a receipt, a log: the page opens it as text), or `LABEL=reference` for anything else (a source line, a page). |
| `public` | typed | `caption` and `publish` (true or false): a clean caption for an entry you may want to share. Only this caption and the file leave the gallery in an export ([Sharing](#sharing-the-ones-worth-showing)); every other field stays. |
| `when` | automatic | `epoch`, `stamp` (local and UTC), `media_epoch` (the file's time), `version`, `build`, `commit`, `commit_from`. Never typed: the tool refuses a form that carries it. |
| `id`, `kind`, `bytes`, `sha256`, `duration_s`, `thumb`, `added_by`, `description_composed` | automatic | The entry's id (kept when it is replaced), still or clip, the file's size and SHA-256, a clip's length, the thumbnail beside the index, the tool that wrote it, and whether the description was written from the fields. |
| `provenance` | typed | For entries made from older records: `by` (what catalogued it), `confidence`, `group`, `flags`, and `sources` (each field to where it was read). The time of such an entry is given with `--epoch` / `--stamp`: `when.epoch` is when it was taken, `when.added` when the entry was written. |
| `incomplete` | automatic | For automated runs (`--allow-incomplete`): the fields the run could not fill. The page shows "description missing" instead of leaving the file out; for an entry made from older records (with a `provenance`) it shows those fields as N/A. |
| `indexed_by`, `was_unindexed`, `auto_filled` | typed by an auto-filler | An auto-filler is a tool that makes entries for files that had none, from what is on disk (folder names, the session's logs, the times). Its entries say `indexed_by: "auto-filler"`, `was_unindexed: true` and `auto_filled` (`tagger`: the tool and its version, `at`: when it ran, `sources`: each field it filled and how it was found). It only adds: the tool refuses an auto-filler entry over a written one. |
| `first_indexed_by` | automatic | A written entry put over an auto-filled one (`--update`) is `indexed_by: "written"` and keeps `first_indexed_by: "auto-filler"`, `was_unindexed` and `auto_filled`, so the page still says how the file was first indexed. |

The tool refuses an entry without `what`, `where` or `why` (unless `--allow-incomplete`), a file outside the media folder,
a file that does not exist, a name the page cannot serve (letters, digits, spaces and `. _ + = , @ ( ) [ ] ' ~ & -`), and an
entry marked for publishing without its caption. Several entries go in at once with `--form FILE.json` (a list of
objects with the typed fields); nothing is written when one of them is refused.

Older files go in as a batch with a time of their own each: `--form` given `{"forms": [...], "auto": [...]}`, one object
of `epoch`, `stamp`, `version`, `version_from`, `build`, `commit` and `commit_from` per form. A session's files go in with
one object for all, `{"forms": [...], "auto": {"version": ..., "commit": ...}}`: each file then takes its own time, the
moment it was written. A field the records do not
know is written `N/A` (`who`, or `where.none` starting with `N/A`) and never put into a written description.
`--skip-existing` leaves a file that has an entry as it is, so an import run again adds nothing twice, and `--keep-going`
lists a form that is refused ("GALLERY REFUSED") and adds the others.

## Automated runs

A script that takes stills and clips adds each file it writes as it goes, for example:

```sh
python3 tools/gallery_index.py add --index "$GALLERY" --media-root "$SHOTS" --media "$SHOTS/run-42/step-3.png" \
  --who my-test-runner --run run-42 --macro open-every-door --result pass \
  --session-id run-42 --session-folder "$SHOTS/run-42" --where-map seyda-neen --where-global "$X $Y $Z" \
  --allow-incomplete --repo "$CHECKOUT"
```

`--allow-incomplete` records what the run could not know (no task ID, no description) as incomplete instead of refusing;
the run's id and macro keep its files together on the page (the "Who, run or macro" filter).

## Nothing missed

The page lists, at the top, every still and clip in the media folder that has no entry and changed in the last three
days (`--gallery-days N`), marked "Unindexed". `gallery_index.py unindexed` prints the same list, and
`gallery_index.py check` checks every entry (its fields, its file, duplicates).

## Filling it from what is there

A gallery started late has many files already. Two commands give them entries without anyone typing each one.

**Records of older files.** When something already noted what each file shows (a test run's receipts, a list kept by
hand, the words that came with pictures someone sent), write those notes as records and import them:

```sh
python3 tools/gallery_index.py import --index INDEX --media-root DIR [--media-root NAME=DIR] RECORDS.jsonl ...
```

A record file has one JSON object per line. Each field is `{"value": ..., "source": "where it was read"}`, and a value no
record knows is `"N/A"`: `media` (the file), `when` (`2026-12-04 14:31:10 +02:00 (message time)`, a time without an offset
being this machine's local time, or `file time ...` for the file's own time), `who`, `what`, `description`, `where` (as
text: `map id seyda; local XYZ 1 2 3; facing 90; tilt -5; interior/exterior interior; cell ...; clicked object ...`),
`why` (task and bug IDs, comma-separated or a list), `version`, `build`, `commit`, `links`, and for the entry's
provenance `confidence`, `group`, `flags` and `by` (who wrote the record; default `--by` and the record file's name). Every
source goes into the entry's `provenance.sources`. The newest go in first, in batches, so the page shows them at once.

A file that has an entry is left as it is, so an import run again adds nothing twice. `--over-auto` lets a record write
over an entry the auto-filler made (below); the entry then says it was first auto-filled. `--refresh` writes an entry
again when the record it was made from now says something else (its what, who, why or a written description), for
records that are kept up to date. A file named by two records goes in by the first. `--copies-from NAME`: a record of a
file in the extra folder NAME (pictures received elsewhere) whose links name a copy in the main folder goes in under the
copy, the received file kept as a link. `--max-minutes N` ends a long import after the batch that passes N minutes (exit
3); the next run goes on where it stopped. `--log FILE` keeps every refusal.

**The auto-filler.** For every still and clip that still has no entry:

```sh
python3 tools/gallery_index.py autofill --index INDEX --media-root DIR [--hints HINTS.json] [--write]
```

It looks at nothing but what is on disk, in this order: the path (a version folder `v0.0.73`, a build run folder
`2026_12_10_v0.0.73-dev2_..._<commit>`, the job folder after the version folder), the session's own records beside it
(`SESSION-REPORT.json` with its `tag`, `job`, `map`, `result` and `image`; `session-places.json`, below, which places
each shot; the first comment line of `script.txt`, what the session was for), the hints, and git (the commit that added
the file, for files in a checkout). It reads no log: a fact it needs is written into a record by the session tool that
knows it. Without `--write` it only counts what it would fill and what it could not; with it, the entries go in marked
`indexed_by: "auto-filler"`, each field with how it was found. It never writes over an entry.

The places record, `session-places.json` in the session folder, is written by the tool that ran the session: the
console commands, the places and the shots in the order they happened. A shot is placed by its own event (the map of the
last `in play` event before it unless it names one), the still `map1` by the first `in play` event, the stills `final`
and `saw-missing` by the last place named before them; a shot without a place falls back to the report's `map`.

```json
{"format": "amiwind-session-places", "version": 1,
 "events": [{"kind": "command", "at": "12:00:01", "command": "coc seyda"},
            {"kind": "in play", "at": "12:00:05", "map": "seyda", "map_file": "maps/seyda-chim.chim", "local": [1, 2, 3]},
            {"kind": "command", "at": "12:00:09", "command": "dbg hud on"},
            {"kind": "shot", "at": "12:00:10", "name": "dock", "local": [4, 5, 6.5]},
            {"kind": "place", "at": "12:00:30", "map_file": "maps/seyda-chim.chim", "local": [7, 8, 9]}]}
```

`at` is the session's clock; `local` is three numbers; `name` is the still's file name without its extension; an event
the auto-filler cannot read (another kind, a place without three numbers) is passed over.

The hints file says who works where and when, all parts optional:

```json
{"folders": {"my-pictures": "me", "@received": "me"},
 "jobs": [{"name": "nightly-run", "who": "nightly-run", "keys": ["nightly"], "since": 1765400000, "until": 1765403600,
           "items": ["MY-CHECK-1"], "source": "the job list"},
          {"name": "repair", "keys": ["repair"], "version": "0.0.73", "items": ["MY-REPAIR-CHECK"], "source": "the plan"}],
 "builds": [{"since": 1765400000, "until": 1765401000, "who": "me", "run": "build-12"}]}
```

`folders`: the files under a first folder (or an extra folder, `@NAME`) are that person's. `jobs`: a job folder of a path
is looked up by `keys` (with and without a two-digit end, `repair73` finding `repair`); a job with a `who` names who took
it and gives its `items` as the why, one without (a written plan) gives its items, the one of the path's `version` first.
A file that no path or session names is given the jobs and builds that ran when it was written (`since` and `until`,
epochs): one is "inferred from the time", several are "one of: ...". `--skip-records FILE` leaves the files a record file
names to an import still running; `--report FILE` keeps the counts.

## Looking it up

```sh
python3 tools/gallery_index.py item --index INDEX --media-root DIR MY-REPAIR-CHECK [--first-who me] [--few 3]
python3 tools/gallery_index.py receipt --index INDEX --media-root DIR [--names shots] "the run's report text"
python3 tools/gallery_index.py digest --index INDEX --out DIR [--every 600] [--page URL]
```

`item` prints, for a task or bug ID, how many stills and clips name it, the newest, and then up to `--few` of one
person's (`--first-who`, marked FIRST) and of the others, each with its time, what it shows, its place and its file: what
to look at before working on that task. `receipt` reads a text (a report, `-` for stdin) for the stills and clips of the
main media folder it names, by its path or another way of writing it (`--names`), a file or a whole folder, and lists the
ones without an entry (exit 1), so a report cannot point at files the gallery does not know. `digest` writes one Markdown
page per version into DIR, one line per still or clip with what it shows, where and the IDs it is for (never the
provenance), for a plain text search; it writes only when the index changed and at most every `--every` seconds, and
only the pages whose text changed.

## The page

A table: thumbnail, date, time, description, version, commit; under each description a "who" line (with how it was
found) and "Details", which opens the entry's what, who (with run, macro and session), where, why, links and stamp. At
the top, **View All / Images / Videos** with their counts and **Sort** newest or oldest first by the time a still or clip
was taken; **Unindexed on top** keeps the files without an entry first (cleared, they sit among the rest by their file
time). The browser remembers these three. Filters by task or bug ID, by who, run or macro, by version, by how it was
indexed (written, auto-filler, unindexed) and by any words. An auto-filled row says "Was unindexed; indexed by the
auto-filler on ..." and how its fields were found (from the path, the session, the time, git). Click a thumbnail: the
still full size, or the clip played with seeking; the arrow keys step through the rows. Above it, **Download** (key D)
saves the file under its own name, **Open file** shows the file itself in a new tab, and the file name in the caption
links to it; when the page is opened from the same machine (localhost), **Copy path** (key P) copies the file's path as
that machine names it (`local_path` in the rows, the media folder joined with the path), ready for an upload dialog. An
entry that breaks the format is shown as a red error row naming what is wrong. The page asks the server every five
seconds whether the index, the media folder or the previews changed and reads the rows again when they did; the rows are
redrawn in place (a row that did not change keeps its picture and its open details), and an update waits while the
full-size view is open or the page is being scrolled. It loads nothing from outside the Toolkit server and writes
nothing to it: every request is a plain GET.

## Sharing the ones worth showing

Your gallery stays private; an entry you want to share carries a `public` block: a clean caption written for anyone
(what it shows and the version; no names, no paths) and `"publish": true` (`--public-caption TEXT --publish` when
adding). Then

```sh
python3 tools/gallery_index.py export --index INDEX --media-root DIR --out SHARE/images \
  [--page SHARE/GALLERY.md] [--title "New in v0.0.73"]
```

copies only those files into `--out`, each under a public name (`amiwind-v<version>-<the caption's first words>-<6 hex
digits>.png`), writes `gallery-export.json` beside them (format `amiwind-gallery-export`, schema 1: per file its caption,
kind, version, size and SHA-256) and, with `--page`, a Markdown section of the captions and pictures between the
`<!-- gallery export start -->` and `<!-- gallery export end -->` markers (written again on every export; the rest of the
page is kept). Nothing else of an entry leaves: not who took it, where, why, its links, its session or its path. A file
already there with the same content is left as it is; one with other content is refused and nothing is copied.

## The previews

The table shows a picture for every row, never a playing video: a clip plays only in the full-size view. Each still and
clip gets a small JPEG, its **poster**, in the `thumbs` folder beside the index: a still scaled to 320 pixels wide, a
clip's frame at half a second. Its name comes from the file's path, size and time (`p-<20 hex digits>.jpg`), so a changed
file gets a new one, and the server sends it with a long cache time: the browser keeps it, and a row scrolled away and
back shows it at once. A row whose poster is not made yet shows a plain placeholder, and the status line counts them.

**The Toolkit server makes them itself.** With a gallery set (`--gallery`, or one set in the settings file by
`tools/gallery_index.py settings`, [the Toolkit's Gallery](AMIWIND_TOOLKIT.md)), the server
runs the poster maker on a thread of its own: after the index or the media folders change it makes the missing posters,
then waits 30 seconds before it looks again, using the scan of the media folders it already keeps for the page (nothing
is listed twice). The cache is the `thumbs` folder beside the index, so it survives restarts and nothing is made twice.
It needs ffmpeg on the PATH (or `--gallery-ffmpeg PATH`) and a `thumbs` folder it can write; without ffmpeg the server
says so once and the page's status line names it. `--gallery-posters SECONDS` sets the wait, `--gallery-poster-jobs N`
the number made at once (half the cores by default), and `--gallery-posters 0` turns it off. The same settings can be kept
in the settings file (`~/.amiwind-toolkit/settings.json`, or `--settings FILE`): `"gallery_posters": {"every": 60,
"jobs": 2}`, or `"gallery_posters": false` for off; the command line wins.

To make them without the server, or ahead of time:

```sh
python3 tools/gallery_index.py posters --index INDEX --media-root DIR [--media-root NAME=DIR] [--watch 60]
```

makes the missing posters on every core, in the order the page shows the rows first (the recent files without an entry,
then the entries newest first, then the older files), and with `--watch` looks for new files again every N seconds. It
uses ffmpeg (and Pillow for stills when it is installed). A file neither can read (a recording that was cut off before
its index was written, a broken picture) is named in its output as `POSTER FAILED` and kept in `thumbs/posters-failed.json`:
its row then says it cannot be read, and it is not tried again until the file changes (`--retry-failed` tries them all
again). A file written in place (a clip that is still growing) is looked at again on every round until it has been still
for an hour, so its poster follows its last version.
