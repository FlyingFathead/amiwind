# Dev Tracker: the bug register as one table

_Last updated with AmiWind v0.0.76 (23 December 2026)._

<!-- contents start -->
## Contents

- [Using the page](#using-the-page)
- [The columns](#the-columns)
- [Views, sort and filters](#views-sort-and-filters)
- [The entry panel](#the-entry-panel)
- [The maintainer's notes](#the-maintainers-notes)
- [Copying a ticket line](#copying-a-ticket-line)
- [What to show](#what-to-show)
- [Work items of your own](#work-items-of-your-own)
  - [Fixes inbound](#fixes-inbound)
  - [Who worked on it](#who-worked-on-it)
- [What the server serves](#what-the-server-serves)

<!-- contents end -->

The [AmiWind Toolkit](AMIWIND_TOOLKIT.md#dev-tracker)'s Dev Tracker page shows the [bug register](BUGS.md) as one table:
every entry, with its type, its status and since when, its priority, its area, when it was last updated, how long it
has been open, how often it was reported, when it was last seen and whether it came back after a fix. The newest
changes come first. The table sorts by any two columns and filters by status, type, priority, area and text, so what
is still to do is one click away. The eye at the left of a row opens the entry itself, its report page drawn as a page
([The entry panel](#the-entry-panel)). A server may add work items of its own to the same table
([Work items of your own](#work-items-of-your-own)).

## Using the page

```sh
python3 tools/toolkit_serve.py --port 8031
```

then open the Toolkit and pick **Dev Tracker** in the top menu (after Playtest), or open
`http://127.0.0.1:8031/amiwind-toolkit/tracker.html` directly. Any server of the Toolkit serves the page; it reads the
repository's own register (`docs/bugs/bugs.json` with its archives) through the register's own code
(`tools/bug_register.py`), so the table always shows what the register says. `--tracker-register DIR` shows another
register folder instead (one holding `bugs.json`, `families.json` and the `ID.md` report pages).

The page asks the server again every minute while it is in view; the server answers "not changed" until the register
changes, so a new entry or a new sighting shows without a reload. Each bug's id opens its report page. A server that
was started before the page was updated answers without the newer fields; the line above the table then says to
restart the Toolkit, and the page still fills the Type itself.

**Read only, or the maintainer's notes.** Started as above, the page only shows the register: a quiet line under the
heading says so ("Read-only: showing this repository's bug register. Filing reports or notes needs maintainer
access."), the entry panel has no notes side and no field to type in, and the server takes nothing (every POST to
`/tracker/` answers 404). `--maintainer-dir DIR` names the maintainer's own notes folder (an existing folder outside the
repository); the line then reads "Maintainer notes: on", each row gets a wrench under its eye and the entry panel gets
its notes side ([The maintainer's notes](#the-maintainers-notes)). The folder is never in the repository and never
served to the page.

## The columns

Every value comes from the register's own typed rows, as the register's code reads them; nothing is typed for the
page.

| Column | What it shows |
| --- | --- |
| (eye, wrench, copy) | The eye opens the entry ([The entry panel](#the-entry-panel)); with the maintainer's notes on, the wrench under it opens the same panel at the maintainer's comment box ([The maintainer's notes](#the-maintainers-notes)); the clipboard copies the row's ticket line ([Copying a ticket line](#copying-a-ticket-line)). A small count on the eye's corner counts the maintainer's notes on the entry: with a clock while one awaits an answer, a tick when every one is answered, amber when an answer asks him a question. His tags show small under the title |
| Type | Bug, or Regression when the entry came back after a fix (it has a reopening); a work item is "TODO, fault" when it names register entries, else "TODO, work" |
| ID | The entry's id, a link to its report page when it has one; in a narrow typewriter font, two lines at most (it breaks only at a hyphen) |
| Title | The entry's title (a work item: its public line) |
| Status | Open, Unknown (judged), Stale (an open entry the register counts as stale: unseen for too long), Fixed in source, Fix shipped, Fixed or Closed; the pointer shows since when and why (the register's Status row). An open entry reported two times or more (the register's own line) carries a warning triangle and the word **Persisting**. When the newest closure step is newer than the status, it follows in small text: "fixed in source in v0.0.76-dev3 (commit), date". A finished entry has one small dim line under its status: the version it was done or fixed in ("v0.0.75-dev13"; a work item: the first delivered build that holds it, from its shipped_in), "in source" while no delivered build holds it yet, or why it was closed ("dup of ID", "superseded by ID", "not a bug", "outdated"). Its pointer shows the done or closing time in full, the commit, a check in play when one is recorded and the builds that carried it; with the maintainer's notes on, also the whole commit id and the gate. An entry with a fix inbound carries the yellow **Fix inbound** badge and under it a very small arrow to where the fix lands, "→ v0.0.76-dev3" ("→ in progress" while a worker still has it) ([Fixes inbound](#fixes-inbound)) |
| Priority | P0 to P3; a bug's severity: critical is P0, high P1, medium P2, low P3. Red (a P0) and amber (a P1) only while the entry is open, in progress, waiting or came back. A finished entry (Done, Fixed, Closed) shows its priority as dim grey text with the word under it, "P0" over "(Done)", and its whole row is greyed out, the status pill kept at reduced colour; the entry panel's header the same. A fix that waits for its check in play (Fixed in source, Fix shipped) shows its priority as plain text with where the fix is under it: "in source", or the version it shipped in. A reopened entry is open again and red again. A sort by priority is the same; an equal priority lists the open entry first |
| Area | The feature of the game the entry names (`docs/complete-game.json`) |
| Last updated | How long ago the entry's newest dated step was: its first notice, a sighting, a return, a check, a closure step, its Closed record, a judgement of its status or a history line. Shown as "1h1min ago", "1d12h ago", "10d12h ago", "a month ago" (two units at most; past 30 days in months); the pointer shows the full stamp, the local time first, "2026-12-23 04:30 +0200 / 2026-12-23 02:30 UTC", and what the step was |
| Open for | Days since it was first noticed, counted when it is served; a fixed or closed bug shows how long it was open |
| Times reported | How many times it was reported (a work item: how many times it was pointed out) |
| Family | The register family it belongs to (hidden at first) |
| First seen | The date and version it was first noticed (hidden at first) |
| Last seen | How long ago the fault was last seen (hidden at first; the pointer shows the full stamp) |
| Came back | How often it came back after a fix (hidden at first) |
| Owner, Pointed out, Bugs named, Work list | Work items only: who has it and whether that worker is running, how often it was asked for, the bug entries it names, the work list it comes from |
| Fix inbound | How far a fix of the entry got ([Fixes inbound](#fixes-inbound); hidden at first; the Status column shows the same badge) |

A time without a time zone (an older row that holds a date only) counts as that day; it shows as "Nd ago" or "today".
An entry with no dated step shows nothing and sorts last.

## Views, sort and filters

The view buttons above the table sort and filter at once:

- **Last updated** (the default): everything but the closed entries, the newest change first, then by priority.
- **Open first**: the entries still to do first (open, in progress, waiting, unknown, stale), then by priority.
- **Open P0 first**: only what is still to do, by priority, then the most reported.
- **Oldest first**: only what is still to do, the longest open first.
- **Most reported first** and **Recently seen**: by the number of reports or by the newest sighting.
- **By area**: grouped by area.
- **Came back after a fix**: only the regressions.
- **Fixes inbound** (only when there is one): the entries with a fix inbound, grouped by how far it got, the newest
  first, each group with its count.
- **Flagged first** (with the maintainer's notes on, only when an entry is flagged): the flagged entries, the strongest
  flag first, then by priority ([The maintainer's notes](#the-maintainers-notes)).
- **Commented first** (with the maintainer's notes on, only when an entry has his notes): the entries he wrote on, those
  with a note still awaiting an answer first, then by the newest note or answer; the rest follow. It hides nothing.
- **Needs your review**, **Questions for you** and **Maintainer timeline** (with the maintainer's notes on, each only
  when it has entries): the entries where an answer to him is the newest record (he wrote nothing since, not even a
  reaction); where an answer asks him a question; and every entry he wrote on. Each shows every status, newest note or
  answer first. The panel's filters hold the same two ("Your notes") and "Has your tag": the entries with one of his
  tags, listed or his own, each with its count.

**The status chips** right above the table hold one chip per status with its count (under the other filters): a click
shows or hides that status, and a hidden status shows as a dimmed, struck-through chip. Closed is hidden at first. The
chips work by keyboard too (Tab to a chip, then Space or Enter). When there are fixes inbound, a **Fix inbound** chip
follows them: a click shows only the entries with a fix inbound, a second click shows every entry again. The maintainer
confirmed these chips as they are, and a test keeps their look, order and counts
([look book](LOOKBOOK.md)).

**Sorting by two columns.** Under each heading are two small chips, **1** and **2**: 1 makes the column the primary
sort, 2 the secondary sort (the order of the rows that tie on the primary). The chosen chips are lit and show the
direction; a click on a lit chip turns its direction, a second click turns it off. A column takes a rank from the column
that had it, and the other chip of a sorted column makes the primary and the secondary change places. A click on a heading sorts by
that column (the earlier primary becomes the secondary), a second click turns the direction; Shift and a click on a
heading makes it the secondary. With every sort turned off the rows come in id order.

The search field filters by every word typed, in the id, title, area, family, owner, type and status ("persisting"
finds the persisting entries). While it holds text, an X inside its left edge ("Clear the search") empties it and shows
the table again with the focus kept in the field; Esc in the field does the same. The line above the table says how
many rows are shown, what is hidden and filtered, and how the table is sorted.

## The entry panel

The eye at the left of each row (the same eye with the cogwheel pupil as the one beside the search field, drawn small:
the overseer taking a look) opens the entry in a panel over the table. Its address is the page's own, `#entry=bug/ID`
or `#entry=todo/ID`, so a link to it opens it, Back closes it, and a link inside it to another entry opens that one.
The x, Esc or a click beside the panel closes it, and the focus goes back to the eye it was opened from.

On the left, read only, the entry as a page:

- **The facts**, the status first, then the place rows (where, map, coordinates), made by the register's own facts table
  from the record, the same rows its report page shows (also for an entry without a page). A small lock marks what the
  tools write (filed, closed, last checked, first noticed and the like): it is never changed by hand.
- **The report and its closing** (a fixed or closed entry): the report (A) beside its closing (B), row by row; a row
  that changed is shaded, and one that needs a look is amber (no approval or explanation recorded, a fix without a
  commit, a sighting after the closing).
- **The timeline**, the persisting block, **the report** (the text of its report page, drawn as a page: headings,
  lists, tables, code), the related entries and the rest of its family, each id a link to that entry.
- **Work so far**, under the facts (a work item: under its next step): how much the entry was worked on, counted
  from its own records. A register entry: filed; seen (the first notice, each sighting and return: how many times, the
  first and the newest); checked without seeing it; came back; fixed in source and shipped (how often, in which
  versions); closed (each closing with its kind); the commits and gates its records name; the notes in its record; and
  how long it is, or was, open. A work item: its commits (and the newest), the gates and branches they name, and the
  builds that carried it. With a gallery, both: the stills and clips that name it and the scripted play runs among
  them (how many passed or failed). With the maintainer's notes on, also the workers that had it, from when to when,
  how often they handed it back and how much of it a development line holds (from the work-item file's `spans`). A
  row whose record is missing says **no record** (its pointer says which record), never a guess; "none" means the
  record is there and holds nothing yet. Times are UTC with the version beside them; a record with a version and no
  time says "no time recorded".
- **Pictures and clips** (with a gallery on the server): the gallery's stills and clips whose entry names this id as
  its TODO item or register entry, the newest first (at most 24; the rest in the gallery), each with its preview (a
  placeholder until the preview is made), whether it is a still or a clip, its UTC time and version, its description
  and a scripted run's result. A click opens the file itself; **In the gallery** opens the gallery page filtered to the
  entry.
- **Copy .md** copies the report page exactly as the file has it, **Save .md** saves those bytes, and **Save the record
  (.json)** saves the entry's record as the register holds it. An entry without a report page says so.

A work item shows its fields: its public line, title, state, priority, owner, branch, commit, gate, commits, the bug
entries it names (links), the builds that carried it, its trace and when it was updated, and its next step drawn as
text. **Copy .json** and **Save .json** give the item exactly as the work-item file has it.

Every text is escaped: what a page or an item holds is shown, never run. With the maintainer's notes on, the right side
of the panel is the maintainer's; read only, the panel has that side not at all. On a narrow screen the two sides stand
one under the other.

## The maintainer's notes

With `--maintainer-dir DIR` the maintainer comments on an entry from its panel (the row's eye, or the wrench under it,
which opens the panel at the comment box). A note changes nothing in the register or the work items: it is kept in the
folder for a reviewer, who answers it.

- **His notes and their answers** stand first, oldest first, each with its id (`MN-YYYYMMDD-NNN`, numbered per day),
  its full stamp (the server's local time, then UTC), "latest public version at the time of writing", who wrote it,
  what it is (comment, request, added, asked to reopen) and his tags. An answer (a plain answer, or a verdict: accepted,
  partly accepted, rejected, or a question back, each with its text) stands under the note it answers, with the
  tickets it filed. A note still without an answer shows a clock, "awaiting an answer". **Add to this** writes an
  addition to that note or answer (it nests under it); **Copy** copies a text as it was written. While the panel is
  open, an answer that comes in shows by itself at the next round of the page, unless a note is being written there.
- **Internal comment**: first what it is, **Comment** (something seen or thought about the entry) or **Request**
  (something wanted done; it needs its text), then the text (an entry id in it becomes a link to that entry), then the tags: Stale, Fixed, Closed,
  Open, Still seen, Same as…, Accept the closing, Reopen, Raise priority, Lower priority, Park, Needs a picture, Check in
  play, Wrong area, Question, each one a click on or off; a tag of his own is typed in the field after them (Enter adds
  it, one line of at most 40 characters; typing a listed tag's name picks that tag). A comment needs its text or a tag; a
  status tag (Stale, Fixed, Closed, Open, Reopen, Park) needs the reason in the text. Stale and Fixed together ask
  "both?"; saving works either way.
- **OK** (or Ctrl+Enter) asks once more on one line, "Save this comment on ID?", and **Save** writes it; OK stays
  disabled until there is something to save, and Enter alone never saves. **Cancel** (or Esc) folds the box and keeps
  the draft in this browser only; **Clear all** empties the box and saves nothing. After a save the box folds, the note
  shows in the list and the row's count changes.
- **On a finished entry** (Done, Fixed, Closed) OK first opens a warning: "This is already Fixed", since when and in
  which version. **Cancel** is the default (Esc); **Comment anyway** saves the comment with that warning recorded;
  **Report it seen again (reopen)** (a work item: **Reopen**) sends the text as the reason to look at it again, and needs
  that text. The warning comes once per entry while the page is open.
- **The speech bubble** in a row's Status, a riveted brass plate, shows that the entry has notes: an amber outline with
  a dot while his newest waits for an answer, a bronze plate once they were answered (talked about), solid amber when an
  answer asks him a question. The number
  counts the messages; its pointer says how many came from each side and the newest one's stamp and who. A click opens
  the entry at its notes.
- **The Comments chip** after the status chips (after Flagged) counts the entries he wrote anything on (a comment, a
  request, a flag, a reaction) and how many of them still await an answer: "Comments 3 (1 awaiting)". A click shows
  only those entries, a second click every entry again; the line above the table then says "only commented".
- **Marked closed**: an entry he tagged **Closed** or **Accept the closing** (or with his own tag "closed") is left out
  of the table from then on, before the register closes it. His newest note that says closed or open decides: a later
  note tagged **Open**, **Reopen** or **Still seen**, or a reopening asked for, brings it back (a withdrawn note does
  not count). It also stays in when an answer since his closing note rejects it, and while an answer asks him a
  question. The **Marked closed** chip after Comments counts the ones left out, "Marked closed 4 (hidden)"; a
  click shows them, a second click leaves them out again. The panel's "Your notes" filters hold the same as a
  checkbox, "Leave out the entries you marked closed" (on at first, and the choice is kept), and the line above the
  table says "without the 4 you marked closed". Choosing Closed or Accept the closing under "Has your tag" shows them.
- **File a new issue**: the parchment with a brass cog and a plus, beside the eye at the top (only where he may write
  notes), opens a form over the page. First what it is, one click: **Bug**, **Regression**, **TODO**, **Comment** or
  **Question**. Then a title (one line) and the text, both needed (an entry id in the text becomes a link); a priority
  (optional); an area, picked from the list of the register's and the work items' areas as it is typed, or typed new
  (the line under it says which: "An area of the list" or "A new area, kept as typed"); where in the game, each row
  optional (map id, interior or exterior, cell or room, global and local XYZ, the camera's facing and tilt, and what was
  clicked in the debug HUD); his own tags; attachments. For a bug or a regression without the map id, XYZ, facing and
  tilt the form reminds him that they tell where, and files it all the same. **File it** (or Ctrl+Enter in the text)
  asks once more, "File this bug: TITLE?"; **Cancel** (or Esc) closes it with the draft kept in this browser; **Clear
  all** empties it. A filed issue gets its id and stamp like a note and waits for a reviewer, who files it into the
  trackers and answers it there.
- **Filed from here**, under the form: every issue filed from the page, newest first, each folded to one line (its id,
  what it is, its title, its stamp, and "awaiting an answer" or the newest answer). Opened, it shows the text, the
  version at the time of writing, its priority, area, place, tags and attachments, and the answers with the tickets they
  filed. The parchment's pointer counts them and how many await an answer.
- **Attachments**, in the new issue's form and in the comment box: pictures (png, jpg, gif, webp), clips (mp4, mov,
  webm, mkv) and text files (txt, log, md, json, csv), at most 200 MB each and ten to a note. The paperclip picks them;
  dropping them on the form or on the notes side of the panel, or pasting them (Ctrl+V), works too. Each file's kind is
  read from its first bytes, as the server reads it (a text file's from its name); one that is not taken says why. A
  file is sent at once, and the note can be saved once every file is sent; the x beside a file leaves it out. On the
  server's own machine a saved note's attachments are links, pictures shown small; elsewhere their names and sizes.
- **Flags**, under the comment box: a skull (a show-stopper), a cog with a crack through it (a breakage or regression),
  a riveted warning triangle (urgent), a dial with ?! (needing urgent looking into), an hourglass (why is this not done
  yet). A click asks on one line first: to set one, with an optional reason (Enter
  or **Set the flag**); to clear a set one (**Clear it**); **Cancel** or Esc takes the question back. On a finished
  entry the warning comes first, with **Flag it anyway**. A set flag shows in the row under the status, strongest
  first; its pointer says "Marked as urgent by the maintainer", when, why and the answer (or "Awaiting an answer"), and
  a click opens the entry at its notes. A setting and a clearing each stand in the thread, and a set flag waits for an
  answer like a note. With flags set, a **Flagged** chip follows the status chips (a click shows only the flagged
  entries) and the view **Flagged first** sorts by the strongest flag ("Flag level"), then by priority.
- **Reactions** under each answer: 👍 👎 ❓ ✅ ❤️ 🖕, each a click on or off, his own lit. A thumbs down, a question mark
  or the middle finger asks for a look again and waits for an answer; the others are kept as they are.
- **Propose a priority**, under the flags: P0 to P3 (the one it has now cannot be picked). A click asks on one line for
  the reason, which is needed; **Propose it** (or Enter) sends it. Until it is answered, the row shows "→ P0?" small and
  grey under its priority, its pointer saying from what to what and when.
- **Mark as a duplicate**: **Same as…** opens a search of the table (an id or words of its title; the best 20, open
  entries before finished ones). Enter or a click picks one, the down arrow goes through the results; then an optional
  reason and **Mark it**. Until it is answered the row shows "dup of ID?" small and grey under its status; a click opens
  the entry at its notes.
- **The closing**, on a finished entry: **Accept the closing** (with an optional note; it carries the "Accept the
  closing" tag) or **Reject it**, which asks to reopen the entry and needs the reason. Both answer the finished entry's
  warning by themselves. On an entry that is not finished the row says there is no closing yet.
- **Suggest a change**: a small speech bubble beside each field the server takes a suggestion for (a register entry's
  title, where, map, coordinates, reproduction, severity, family and feature; a work item's public line, title, owner,
  area and next step); never beside a locked field. A click opens the suggestion under the flags: the value now, the new
  value (Ctrl+Enter sends it) and an optional reason. The thread shows it as "field: old → new".
- **Mention an entry…** in the comment box: the same search; a pick puts the entry's id into the text where the caret
  was, and the server records the entry as mentioned.
- Every one of these is a note of its own, answered like a comment; on a finished entry the warning comes first (with
  **Propose it anyway**, **Mark it anyway** or **Suggest it anyway**). In the thread each says what it is ("proposed a
  priority", "marked it as the same as another", "suggested a change") with its details.

His tools are drawn in brass line work, one set at the top of the page that every place uses by name: the wrench (a
cog-toothed jaw with a glowing hub), the speech bubble (in the rows and on the Comments chip), the dial and the tick in
the count on the eye, the five flags, the Flagged chip's pennant, the parchment with its cog and plus that files a new
issue, and the paperclip. Each takes its colours from where it stands (the flag's level gives its glowing core:
red for a show-stopper, the regression colour for a breakage, amber for urgent and ?!), in the dark and the light
colours alike. The reactions stay the emoji themselves.

Who wrote a note ("maintainer"), its id, stamp and versions are filled in by the server; a note that carries any of
them is refused. The folder holds `edits.jsonl` (his notes, one JSON object per line, appended, never rewritten; only
the server writes it), `applied.jsonl` (the answers, appended by the reviewer's own tool, never by the server),
`history.jsonl` (earlier lines about an entry, written by a tool of the maintainer's own; shown under its notes as
**Earlier words on this entry**, oldest first, each with its stamp, what it was and its text, folded when there are
more than five) and `tags.json` (the tags offered,
`{"tags": [{"id", "label", "description", "status"}]}`; without it the list above). Each file has one writer, and the
server reads both again whenever either changes. An answer line:

```json
{"format": "aw-tracker-review-1", "id": "MR-20261223-001", "note": "MN-20261223-001", "outcome": "answer",
 "why": "The text of the answer", "stamp": "2026-12-23 06:20 +0200 / 2026-12-23 04:20 UTC", "epoch": 1797999600,
 "who": "developer", "who_label": "The name shown", "public_version": "v0.0.76", "filed": ["one line per ticket"]}
```

`outcome` is answer, accept, partly, reject or question; every one but accept needs its text in `why`. A line that
does not fit is left out. A history line:

```json
{"format": "aw-tracker-history-1", "entry_id": "BUG-ID-01", "source": "ask", "ref": "the id of what it came from",
 "stamp": "2026-12-23 06:20 +0200 / 2026-12-23 04:20 UTC", "epoch": 1797999600, "text": "What was written"}
```

`source` is ask (a message of the maintainer's), comment, change (with `from` and `to`) or register.

**Who may write.** A browser on the server's own machine reads and writes the notes. `--maintainer-allow NET` (a network
such as `192.168.1.0/24`, never every address) lets browsers there in with the access key: the server makes it once,
in the folder's `access-key` file (only its owner reads it), and prints where it is, never the key. Such a browser is
asked for the key once; a right key is kept as a cookie of the page, ten wrong keys in ten minutes lock that address
out for ten minutes. `--maintainer-local ADDR` names an address that only this machine reaches the server from (a
container's host-side address, for instance). Every write also carries the page's own token and comes from the page's own
address. Attachments are shown on the server's own machine only.

**The versions.** "Latest public version at the time of writing" comes from `--public-version-file FILE`, else the
repository's `VERSION`, else the newest release of `docs/CHANGELOG.md`; `--line-version-file FILE` (a plain version, or
a JSON object with a `version` field, else its first field named `..._version`) records the version of the line being made beside it. `--stamp-zone NAME` sets the stamps' time
zone (default: the server's). `--review-contract FILE` (JSON with `outcomes` and `why_required_for`) replaces the
answers' outcomes and the rule which of them need a reason.

## Copying a ticket line

The clipboard icon at the left of each row (under the eye) copies the entry as one line, to paste it where the entry is
talked about:

```text
ID | type | status | priority | title | docs/bugs/ID.md
```

(a work item: `ID | TODO | state | priority | public line`). A tick shows for a moment when it is copied. Shift and a
click copies every row shown, one line each; the icon is a button, so Tab to it and Enter copies too. The report page
is named only when the entry has one.

## What to show

The eye button beside the search field (its pupil is a cogwheel; "What to show") opens a panel:

- **Columns and their order**: tick a column to show it, the arrows move it left or right in the table.
- **Sort**: the primary and the secondary sort, each ascending or descending (the same as the chips 1 and 2).
- **Filters**: the statuses shown (the same as the status chips, with their counts), type, priority, area or family.
- **Reset to default** goes back to the default view and the default columns.

What is chosen is kept in this browser (its local storage) for the next visit; nothing is sent to the server. A browser
that keeps nothing (a private window, blocked site data) shows the page the same way and starts from the default each
time. The page is drawn in the Toolkit's dark colours; `tracker.html?theme=light` shows it in light colours.

## Work items of your own

`--tracker-todo FILE` adds work items to the table: a JSON file a program of your own writes, in the format
`aw-dev-tracker-todo-1`, which the server reads again whenever it changes (its folder must exist; the file need not
exist yet when the server starts). Without the option there are no work items and `/tracker/todo.json` answers "not
available".

```json
{"format": "aw-dev-tracker-todo-1", "written": 1797768000,
 "items": [{"id": "WORK-ITEM-01", "public": "One plain line", "title": "The item's own words (shown on pointing only)",
            "state": "in_progress", "priority": "P0", "owner": "a-worker", "running": true, "updated": 1797768000,
            "pointed_out": 3, "register": ["BUG-ID-01"], "file": "plan.json", "area": "doors-travel",
            "next": "The next step", "branch": "v0.0.76-a-fix", "commit": "0123abc", "commits": ["0123abc gate 7"],
            "gate": 7, "shipped_in": ["v0.0.76-dev1"], "trace": {"head": "0123abc"}}]}
```

`state` is open, in_progress, waiting, done or moved; `priority` P0 to P3 (none: P2); `updated` and `written` are
seconds since 1970 (`updated` is the item's Last updated); `register` names the bug entries it is about (an item that
names one is "TODO, fault"); `next`, `branch`, `commit`, `commits`, `gate`, `shipped_in` and `trace` are shown only in
the item's entry panel; every field but `id`, `public` and `state` is optional. An item that does not fit is left out,
and the page says how many were left out and why (`tools/dev_tracker.py` holds the full rules).

### Fixes inbound

A fix inbound is a recorded fix that is in no release yet. Two sources feed it, and nothing is typed on the page:

- the register's own closure steps: an open entry fixed in source, or shipped, in a development version that no
  release note names yet (from the version and commit its closure step records);
- the same work-item file, in a `fixes` list beside `items`:

```json
"fixes": [{"entry": "BUG-ID-01", "stage": "line", "version": "v0.0.76-dev3", "workers": ["a-worker"],
           "branch": "v0.0.76-a-fix", "head": "0123456789ab", "at": 1797768000, "building": false}]
```

`entry` is a bug or work-item id; `stage` how far the fix got: `sandbox` (a worker has it, not merged yet), `line` (in
the development line `version`), `build` (in a build of that line; `building` true while it is being made) or `shipped`
(in a published development snapshot `version`, not in a release yet). Every field but `entry` and `stage` is optional,
and `version` is needed past `sandbox`. The row's Status shows the furthest fix of the entry: the yellow badge **Fix
inbound** (a lighter yellow while a worker has it, a darker one from the development line on) and under it a very
small arrow to where it lands, "→ v0.0.76-dev3", or "→ in progress" while a worker still has it. The Fix inbound column
says where it is: "in a worker's sandbox", "in the v0.0.76-dev3 line", "in the v0.0.76-dev2 build (building now)" or
"shipped in v0.0.76-dev1, not in a release yet".

Of two fixes in the same place, the earlier version shows (in the dev2 and the dev3 line: dev2). The pointer on the
arrow lists every fix of the entry, the furthest first. Read only, it says where each fix is and in which version;
with the maintainer's notes on, also who has it, the branch, the commit and when it got there (as a full stamp, the
local time first). An entry that is already fixed, fixed in a shipped release, closed or done shows no fix badge. The
program that writes the file decides which fixes it names; one that names only work that is still going on keeps the
badges true.

### Who worked on it

The same file may hold a `spans` list beside `items`: who worked on an entry, from when to when. The entry panel's
**Work so far** shows them only with the maintainer's notes on; `/tracker/todo.json` never carries them.

```json
"spans": [{"entry": "BUG-ID-01", "worker": "a-worker", "from": 1797760000, "to": 1797768000, "state": "ended",
           "handbacks": 3, "merged": 2}]
```

`entry` is a bug or work-item id; `worker` a name of lower-case letters, digits and `-`; `from` and `to` seconds since
1970 (`to` null while it runs, never before `from`); `state` running or ended; `handbacks` how often the worker handed
its work back and `merged` how many of its branches a development line holds (both optional). A span that does not fit
is left out and counted in the answer's `span_errors`.

## What the server serves

From `tools/toolkit_serve.py`, read only but for the notes:

| Path | What |
| --- | --- |
| `/tracker/bugs.json` | Every register entry as a row (format `aw-dev-tracker-bugs-1`), with the statuses, types, priorities, areas and families, and whether the maintainer's notes are on; an ETag and gzip, made again only when a register file or the day changes |
| `/tracker/todo.json` | The work items and fixes of `--tracker-todo FILE`; 404 "not available" without it |
| `/tracker/page/ID.md` | A bug's report page as text, its bytes exactly as the file has them |
| `/tracker/entry/bug/ID.json` | One register entry as the entry panel shows it, with its work so far and (with a gallery) the stills and clips that name it; 404 "no such entry" for an id the register does not have |
| `/tracker/entry/todo/ID.json` | One work item as the entry panel shows it, the same; 404 without `--tracker-todo FILE` |
| `/tracker/notes/state.json` | Whether this browser may write notes; with that: the page's token, the tags, the versions, the fields a suggestion may name per kind and every entry's notes summary (with a "same as" and a priority proposed and not answered yet). 404 without `--maintainer-dir` |
| `/tracker/notes/thread/ID.json` | An entry's notes and their answers as threads, and its timeline |
| `/tracker/notes/filed.json` | The new issues filed from the page (on no entry), newest first, with their answers |
| `/tracker/notes/file/NOTE/NAME` | One attachment of a note, as it was sent; the server's own machine only |
| POST `/tracker/notes/add` | A note (JSON); the answer is the note as written, with its id and stamp |
| POST `/tracker/notes/upload` | An attachment's bytes (its name in `X-File-Name`), kept for the note that names it in `uploads`; one no note takes within six hours is moved aside |
| POST `/tracker/notes/key` | The access key of a browser of `--maintainer-allow` |

Without `--maintainer-dir` every POST to `/tracker/` answers 404.
