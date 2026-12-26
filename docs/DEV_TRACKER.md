# Dev Tracker: the bug register as one table

_Last updated with AmiWind v0.0.77-dev1 (25 December 2026)._

<!-- contents start -->
## Contents

- [Using the page](#using-the-page)
- [The columns](#the-columns)
- [Views, sort and filters](#views-sort-and-filters)
- [The entry panel](#the-entry-panel)
- [The maintainer's notes](#the-maintainers-notes)
- [The stalemate review](#the-stalemate-review)
  - [The stalemate file](#the-stalemate-file)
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
register folder instead (one holding `bugs.json`, `families.json` and the `ID.md` report pages), with the frozen
archives under its own `archive/` when it has them, read under the register's file names and in its order.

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
| Status | Open, Unknown (judged), Stale (an open entry the register counts as stale: unseen for too long), Fixed in source, Fix shipped, Fixed or Closed; the pointer shows since when and why (the register's Status row). An open entry reported two times or more (the register's own line) carries a warning triangle and the word **Persisting**. When the newest closure step is newer than the status, it follows in small text: "fixed in source in v0.0.76-dev3 (commit), date", unless the lines below already say it. An entry that is finished or fixed (Done, Fixed, Closed as fixed, Fixed in source, Fix shipped) has two small dim lines under its status: where the work was made, "in source v0.0.74-dev6" (a bug: its newest fixed-in-source step; a work item: its `done_in`), and where it shipped, "shipped in v0.0.74" (the first version that carried it, and the first release among them when that is a later one; a bug: its shipped steps, a fixed bug its fixed-in version; a work item: its `shipped_in`), or "not shipped yet". A fact that is not recorded reads "version not recorded" ("in source, version not recorded"), never "in source" alone; so a done work item reads "Done, in source v0.0.74-dev6, shipped in v0.0.74". An entry closed without a fix shows instead why it was closed ("dup of ID", "superseded by ID", "not a bug", "outdated"). The pointer of these lines shows the done or closing time in full, where it was made with its date and commit, every version that carried it, and a check in play when one is recorded; with the maintainer's notes on, also the whole commit ids and the gates. A **Closed** entry has a grey lock before its pill, on the row and at the top of its panel; its pointer says "Closed: a new sighting reopens it". An entry with a fix inbound carries the yellow **Fix inbound** badge and under it a very small arrow to where the fix lands, "→ v0.0.76-dev3" ("→ in progress" while a worker still has it) ([Fixes inbound](#fixes-inbound)); a fix is inbound until it ships, and once shipped the entry is Fix shipped with the arrow to that version alone, never the badge too ([Once it ships](#once-it-ships)). With the maintainer's notes on, an entry he marked closed that the register has not closed yet shows **Close requested** under its status, with the note's id and since when ([The maintainer's notes](#the-maintainers-notes)) |
| Priority | P0 to P3; a bug's severity: critical is P0, high P1, medium P2, low P3. Red (a P0) and amber (a P1) only while the entry is open, in progress, waiting or came back. A finished entry (Done, Fixed, Closed) shows its priority as dim grey text with the word under it, "P0" over "(Done)", and its whole row is greyed out, the status pill kept at reduced colour; the entry panel's header the same. A fix that waits for its check in play (Fixed in source, Fix shipped) shows its priority as plain text with where the fix is under it: "in source v0.0.76-dev3" (or "in source, version not recorded"), or the first version it shipped in. A reopened entry is open again and red again. A sort by priority is the same; an equal priority lists the open entry first |
| Area | The feature of the game the entry names (`docs/complete-game.json`) |
| Last updated | How long ago the entry's newest dated step was: its first notice, a sighting, a return, a check, a closure step, its Closed record, a judgement of its status or a history line. Shown as "1h1min ago", "1d12h ago", "10d12h ago", "a month ago" (two units at most; past 30 days in months); the pointer shows the full stamp, the local time first, "2026-12-23 04:30 +0200 / 2026-12-23 02:30 UTC", and what the step was |
| Open for | Days since it was first noticed, counted when it is served; a fixed or closed bug shows how long it was open |
| Times reported | How many times it was reported (a work item: how many times it was pointed out) |
| Family | The register family it belongs to (hidden at first) |
| First seen | The date and version it was first noticed (hidden at first) |
| Last seen | How long ago the fault was last seen (hidden at first; the pointer shows the full stamp) |
| Came back | How often it came back after a fix (hidden at first) |
| Owner, Pointed out, Bugs named, Work list | Work items only: who has it and whether that worker is running, how often it was asked for, the bug entries it names, the work list it comes from |
| Fix inbound | How far a fix on its way got ([Fixes inbound](#fixes-inbound); hidden at first; the Status column shows the same badge; empty once the fix has shipped, which is Fix shipped) |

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
  first, each group with its count. A fix that has shipped is Fix shipped and not in it.
- **Flagged first** (with the maintainer's notes on, only when an entry is flagged): the flagged entries, the strongest
  flag first, then by priority ([The maintainer's notes](#the-maintainers-notes)).
- **Commented first** (with the maintainer's notes on, only when an entry has his notes): the entries he wrote on, those
  with a note still awaiting an answer first, then by the newest note or answer; the rest follow. It hides nothing.
- **Needs your review**, **Questions for you** and **Maintainer timeline** (with the maintainer's notes on, each only
  when it has entries): the entries where an answer to him is the newest record (he wrote nothing since, not even a
  reaction); where an answer asks him a question; and every entry he wrote on. Each shows every status, newest note or
  answer first. The panel's filters hold the same two ("Your notes") and "Has your tag": the entries with one of his
  tags, listed or his own, each with its count.

**The status chips** right above the table hold one chip per status with its whole count: a click shows or hides that
status, and a hidden status shows as a dimmed, struck-through chip. Closed is hidden at first. When another filter or
the search leaves fewer entries of a status, that count follows in small text, "Open 1781 (0 shown)" (a hidden status:
"Closed 176 (2 match)"), so a status with entries never reads 0 because of another filter. The
chips work by keyboard too (Tab to a chip, then Space or Enter). When there are fixes inbound, a **Fix inbound** chip
follows them, counting the fixes not shipped yet: a click shows only the entries with a fix inbound, a second click
shows every entry again. The maintainer
confirmed these chips as they are, and a test keeps their look, order and counts
([look book](LOOKBOOK.md)).

**The filters on.** While a filter or the search narrows the table beyond the default view, a line under the chips
names every filter that is on ("Filters on: only fixes inbound · only commented; and as by default: hidden: Closed"),
with one **Show everything** button: every status shown, no filter, no search, nothing left out, the columns and the
sort kept. Filters kept in the browser from an earlier visit are said so when the page opens ("Kept from your last
visit: only fixes inbound · only commented"), never applied without a word.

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
  Open, Still seen, Same as…, Related to…, Accept the closing, Reopen, Raise priority, Lower priority, Park, Needs a
  picture, Check in play, Wrong area, Question, each one a click on or off; a tag of his own is typed in the field after them (Enter adds
  it, one line of at most 40 characters; typing a listed tag's name picks that tag). A comment needs its text or a tag; a
  status tag (Stale, Fixed, Closed, Open, Reopen, Park) needs the reason in the text. Stale and Fixed together ask
  "both?"; saving works either way.
- **OK** (or Ctrl+Enter) asks once more: the question, "Save this comment on ID?" (a request: "Save this request on
  ID?", an addition: "Save this addition on ID?"), stands on its own line in a highlighted box, rimmed and tinted apart
  from the comment box around it, and under it **Save** and **Back** side by side, Save first. Save takes the focus
  and writes it; **Back** (or Esc) goes back to the text. OK stays disabled until there is something to save, and Enter
  alone in the text never saves. **Cancel** (or Esc) folds the box and keeps the draft in this browser only; **Clear
  all** empties the box and saves nothing. After a save the box folds, the note shows in the list and the row's count
  changes.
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
- **Finished or marked closed**: an entry he tagged **Closed** or **Accept the closing** (or with his own tag "closed")
  is left out of the table from then on, before the register closes it. His newest note that says closed or open
  decides: a later note tagged **Open**, **Reopen** or **Still seen**, or a reopening asked for, brings it back (a
  withdrawn note does not count). It also stays in when an answer since his closing note rejects it, and while an
  answer asks him a question. A finished entry (Done, Fixed, Closed) that he wrote on is left out the same way once
  every note of his on it is answered and no answer asks him a question: nothing waits on it. An entry with a note of
  his still awaiting an answer always stays in sight. The **Finished or marked closed** chip after Comments counts the
  ones left out, "Finished or marked closed 4 (hidden)"; a click shows them, a second click leaves them out again;
  they stay out of the other views too, "Needs your review" included, while they are hidden. The panel's "Your notes"
  filters hold the same as a checkbox, "Leave out the finished entries and those you marked closed" (on at first, and
  the choice is kept), and the line above the table says "without the 4 finished or marked closed". Choosing Closed
  or Accept the closing under "Has your tag" shows them.
- **Close requested**: while his closing note stands (the rule above: no later Open, Reopen or Still seen note or
  reopening asked for, no answer since that rejects it) and the register has not finished the entry, the entry is
  marked as asked for and not yet done. Its row shows **Close requested** under its status, with the note's id and
  since when ("MN-20261224-003, since 2026-12-24 16:15 +0200"; the pointer gives the full stamp and the register's
  status, and a click opens the entry at its notes), and the top of its panel shows the same with the full stamp. It
  shows wherever the entry shows: when he shows the ones he marked closed, after a question back to him, under "Has
  your tag". The search finds them by "close requested". Once the register closes the entry (Fixed, Closed, Done or
  Moved) only the register's status shows.
- **File a new issue**: the parchment with a brass cog and a plus, beside the eye at the top (only where he may write
  notes), opens a form over the page. First what it is, one click: **Bug**, **Regression**, **TODO**, **Comment** or
  **Question**. Then a title (one line) and the text, both needed (an entry id in the text becomes a link); a priority
  (optional); an area, picked from the list of the register's and the work items' areas as it is typed, or typed new
  (the line under it says which: "An area of the list" or "A new area, kept as typed"); where in the game, each row
  optional (map id, interior or exterior, cell or room, global and local XYZ, the camera's facing and tilt, and what was
  clicked in the debug HUD); his own tags; attachments. For a bug or a regression without the map id, XYZ, facing and
  tilt the form reminds him that they tell where, and files it all the same. **File it** (or Ctrl+Enter in the text)
  asks once more in the same highlighted box as the comment box, "File this bug: TITLE?", with **File it** (it takes
  the focus) and **Back** (or Esc) under it; **Cancel** (or Esc) closes it with the draft kept in this browser; **Clear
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
- **Link with another entry**: **Related to…** opens the same search for an entry that is related but not the same
  fault (the same place or system); the pick and an optional reason write a comment carrying the Related to… tag and
  naming that entry, so the two can be followed together.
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

## The stalemate review

The register's `stalemate.json` (in a clone, `docs/bugs/stalemate.json`) holds the stalemate hunter's results: a
triage pass over the stale entries that runs apart from the page and writes that one file
([the stalemate file](#the-stalemate-file); its schema is `docs/bugs/stalemate.schema.json`). The page reads it from
`/tracker/stalemate.json`, read again whenever the file changes. It is public as the register is: every browser sees
the whole review, a plain clone included, with or without the maintainer's notes. Without `--maintainer-dir`, or on a
browser that may not write the notes, the review is read-only: every card, count and history is there, and no button
to answer, tick or run. Without the file the page has no ⚙ marks, no ⚙ button and no review, and works as before.
`--stalemate-file FILE` reads another file instead of the register's.

- **The head** of the review: the rule that makes an entry stale ("open, no look in the last 3 final releases", with
  the newest final); the counts (stale, judged, answered, to judge, merges, links, nebulae), by verdict and by
  suggestion; the entries whose fault touches how others read ("affected by", with how many each touches); the last
  run; and when the file was made, by what, on which version and at which commit.
- **The ⚙ Stalemate review button**, in the header bar beside the page's name, opens the review at the cards not
  answered yet.
- **The ⚙ mark**, under the row's Type chip (no column of its own; with the Type column not shown it goes under the
  status, and with neither in the first column shown): on a Stale row the review has assessed, a badge with the gear,
  the verdict, **outdated**, **likely fixed**, **part of bigger**, **still live** or **needs a look**, and its leading
  score (the verdict's own score; for still live and needs a look the highest of the four). The pointer shows all four
  scores, Stale, Outdated, Likely fixed and Bigger picture, the suggestion and the stalemate-hunted mark; a click opens
  the review at that entry's card. A judged entry whose row is no longer stale (closed since, or looked at again)
  keeps a quiet **⚙ hunted** mark that opens its card. A row the file marks affected by another entry also says
  "affected by N"; affected by an entry whose fault can make the age wrong (`STALE_AFFECTED_NOTES` in
  `tools/dev_tracker.py` names them), it adds "age?": its age may be overstated, said again on its card. An entry the
  maintainer has answered already says **answered**, with its status. A row without an assessment leaves the cell
  empty.
- **The stalemate-hunted mark**, on every judged entry: on the row's pointer, at the top of its card and in its entry
  panel (with **Open its card in the stalemate review**). It says when and in which version the entry was hunted, the
  proposal, the maintainer's decision or "no decision yet", and always the entry's own status now from the table:
  "Stalemate-hunted 2026-12-23 in v0.0.76-dev3: proposal recheck with a still at the gate; no decision yet; the entry
  is open". The mark records a look and a proposal, not a fix: it has no tick and no colour of a fixed entry. It is
  the file's `hunted` record where the hunter wrote one, else it is made from the judgment (its time, the file's
  version, the verdict, the suggestion; the decision is the maintainer's answer when there is one).
- **A card per entry**: the suggestion as its heading (**Merge with ID**, **Close as outdated**, **Close as fixed,
  after the check**, **Keep as stale**, **Rehome under** an entry or the work, **Recheck with** the check, **Park
  it**), an entry a link; the entry's title and status; why, with its evidence (files, commits, entries, the work,
  stills, logs); the four scores as labelled bars; the signals: when it was last looked at and in which version, the
  days since with the finals, release candidates and dev snapshots counted apart, the finals without a look, the code it
  names (still there, removed from this code, or never in this code), the commits since, the work it belongs to, what it
  is affected by; when the code it names went: when, why, where and how; the lineage; the links the review found to
  other entries; the nebula it belongs to, a link to its card. The work is shown as its public line and its state,
  never as a planning id and never as a link. A name this code held and removed says "removed from this code", one its
  history never held, such as a reference source or a branch never merged, says "never in this code"; neither is a
  commit link. Under them stands the recommended note as the same tag buttons as the comment box, lit as recommended:
  any button may be lit or put out, the text changed, **Comment** or **Request** picked, and **Back to the recommended
  note** undoes it. **Agree** posts the lit note; **Disagree** says no to the suggestion, his words beside it saying
  why. The rationale has its own **Agree** and **Disagree** and a "why" field; they go into the same note as the answer
  to the suggestion, or alone with **Save the rationale answer alone**. Each alternative is a button that writes its
  note at once. **Link with ID** adds the Related to… tag naming that entry to the note. Enter on a card (the card
  itself in focus) agrees and brings up the next card; Tab stays inside the review and Esc closes it.
- **Duplicates**: a card whose suggestion is that its entry is the same as another shows the entry kept beside it (its
  id, title and status, a link, and why that one is kept) and its **Same as ID** button lit, so **Agree** ties the two
  together in one click. **Keep this one instead** writes the same tie the other way round: this entry kept and the
  other folded into it.
- **The lineage**, on every card the file gives it for: one strip of the steps the entry went through, oldest first,
  each with its date and version: filed (in which area, in which version), seen, linked, homed, merged, fixed (the
  commit and its stage: final, release candidate or dev snapshot) and came back (its window: closed in which version at
  which commit, seen again in which). The entry kept of a duplicate pair says "Also filed as ID" and folds that entry's
  steps into its own strip, each marked with its name, so one fault is followed through every name it had. A commit is
  shown as its short id, not a link: the commits of a development line are not the commits of the published history.
- **Answered by the maintainer**, at the end of the entries: the entries he has answered already, with the register's
  status; not judged again, nothing to answer.
- **Nebulae**, the second tab: first **Duplicates**, every pair the review suggests tying together, with why the one is
  kept, the other way round as the alternative, his answer and a way to its card; then a card per nebula, a cluster of
  entries that are one problem. It starts with its history ("Lingering 64 days over 3 finals, 1 release candidate, 12
  dev snapshots": since its first member was noticed, when and in which version; the releases it spans, the finals
  named; its sightings in all and per version, the last one; the commits on it; every fix attempt with its commit,
  version and stage, one a member came back after marked "came back" with the version), then the umbrella it would
  rehome them under (an entry, the work as its line and state, or both) or the new item it proposes, why, and the
  members with their verdicts. His answer is for the whole cluster: **Rehome all**, **Rehome the picked ones** (the
  members ticked) or **Disagree**, with his words. The finals, release candidates and dev snapshots are always counted
  apart, never summed as "releases".
- **History**, the third tab: what was done on the hunter's proposals (the file's `applied`), newest first. Each row:
  when, the version, the entry, what was done (merged into an entry, parked, a check step added, check passed and
  closed, check failed and kept open, rehomed, linked, closed as outdated, kept as stale) with its note and the
  proposal it carried out, the ticket it made, the commit that carried it, the decision, and the entry's status now. A
  filter by what was done and a search by id, ticket or commit. Above it the queue: what is proposed now, by kind.
  While the file has no row it says "Nothing applied yet.", the queue beside it.
- **Release record**, the fourth tab: the finals, release candidates and dev snapshots the release notes and the
  CHANGELOG know, the versions in the CHANGELOG without a release note, the release notes without a CHANGELOG line, and
  every version with its date, kind and both marks.
- **Filters and sorts**: by verdict, suggestion, area, nebula, and answered or decided or not (at first the cards not
  decided yet); sorted by the leading score, any of the four or the id; grouped by verdict, suggestion or nebula, or not
  at all. A card is decided by his answer on the page or by the decision its stalemate-hunted mark records (several
  proposals agreed at once). An answered card shows his answer and the reviewer's answer to it, and leaves the cards
  not answered yet.
- **The review's line**, beside its heading: how many assessments; how many are decided, the decisions the file
  records said apart from his answers on the page ("1448 decided (1448 agreed together on 2026-12-24, 0 one by one)");
  how many entries he had answered before the review, the file's own count ("28 answered earlier"); when the file was
  made, on which version and commit; what was left out.
- **The runs**: every run of the stalemate hunter the file records, newest first, with when, the version and commit it
  ran on, its scope and its counts; the newest is "The last run". With the notes: the scope, the stale entries not
  assessed yet (at first), every stale entry again, or the cards ticked, and **Request a run**, written as a note. A
  request is taken up by the run record that names it, else by the first run after it, and stays requested until
  then. One at a time: while a run is requested, the button shows that one, and the server refuses a second.

Every answer goes through the same route as his other notes (`POST /tracker/notes/add`; only the server writes the
notes) and names the assessment it answers: the entry, the assessment's stamp, its suggestion and its verdict. A newer
assessment of the same entry is a new card, not answered by an answer to the older one. The kinds:

| Kind | Fields |
| --- | --- |
| `stalemate-answer` | On the entry: `assessment` {`assessed`, `suggestion`, `verdict`}; `suggestion_verdict` agree or disagree and `rationale_verdict` agree or disagree (one or both), `rationale_why`; with agree the note agreed with: `draft` (recommended, alternative-1, alternative-2, changed or swapped), `action` (the proposal it decides: {`kind`, `target`, `check`}, the suggestion's, the alternative's, or merge-with the entry kept for the swapped draft), `as` (comment or request), `tags`, `text`, `same_as` with `keep` (other: the entry named is kept; this: this one is, the swapped draft), `related_to`, `area`, `priority`; `comment` (his words); `nebula` |
| `stalemate-nebula` | On no entry: `nebula`, `answer` (rehome-all, rehome-some or disagree), `members`, `umbrella` (the umbrella's entry, when it has one), `comment` |
| `stalemate-run` | On no entry: `scope` (unassessed, all-stale or ticked) and, for ticked, `ids` |

`/tracker/notes/state.json` carries his answers by entry and by nebula, the runs (the file's run records and his
requests, newest first) and the one requested now.

### The stalemate file

The stalemate hunter writes it; nothing on the page types it, and nothing private is in it. Format
`aw-stalemate-public-1` (in full: `docs/bugs/stalemate.schema.json`):

```json
{"schema": "aw-stalemate-public-1",
 "generated": {"by": "tools/stale_hunter.py write", "at": "2026-12-23T20:10:00Z",
               "line": {"version": "v0.0.76-dev3", "commit": "0123abc4567"}, "register_commit": "0123abc4567"},
 "rule": {"stale": "open, no look in the last 3 final releases", "window_finals": 3, "newest_final": "v0.0.75"},
 "counts": {"stale": 10, "answered": 1, "to_judge": 1, "judged": 8, "by_verdict": {"outdated": 2}, "by_suggestion": {"merge-with": 1},
            "merges": 1, "links": 3, "nebulae": 2, "affected_by": {"BUG-ID-07": 1}},
 "releases": {"finals": 3, "release_candidates": 1, "dev_snapshots": 4,
              "versions": [{"version": "v0.0.72-rc1", "date": "2026-11-28", "kind": "rc", "in_changelog": true, "has_note": false}],
              "changelog_without_note": ["v0.0.72-rc1"], "note_without_changelog_line": ["v0.0.71-dev2"]},
 "entries": {"BUG-ID-01": {
   "title": "...", "area": "doors-travel", "answered": null,
   "signals": {"last_look": {"date": "2026-12-10", "version": "v0.0.73-dev2", "what": "a sighting"}, "days_since_look": 14,
               "since_look": {"finals": 1, "release_candidates": 0, "dev_snapshots": 5, "from": "v0.0.73-dev2", "to": "v0.0.76-dev3"},
               "register_finals_without_look": 1, "affected_by": ["BUG-ID-07"],
               "code": {"existing": ["src/door.c"], "vanished": [], "outside_history": []}, "commits_since_look": 0},
   "lineage": {"filed": {"version": "v0.0.70", "date": "2026-11-01"},
               "sightings": [{"date": "2026-11-20", "version": "v0.0.72", "kind": "seen"}],
               "fixes": [{"commit": "abcdef1234", "version": "v0.0.71", "stage": "final", "when": "2026-11-10"}],
               "reopenings": [{"date": "2026-11-20", "version": "v0.0.72", "window": "closed in v0.0.71 at abcdef1234, seen in v0.0.72"}],
               "gone": {"when": "2026-11-30, in v0.0.72", "why": "...", "where": "...", "how": "..."}},
   "judgment": {"verdict": "part-of-bigger", "scores": {"stale": 60, "outdated": 20, "likely_fixed": 35, "bigger_picture": 77},
                "suggestion": {"kind": "merge-with", "target": "BUG-ID-02", "tags": ["same-as"], "note": "The same fault as BUG-ID-02."},
                "alternatives": [{"suggestion": {"kind": "rehome", "target": "the work's public line"}, "reason": "why"}],
                "rationale": ["Why, in plain words."],
                "evidence": [{"kind": "entry", "ref": "BUG-ID-02", "note": "what it shows"},
                             {"kind": "work", "ref": "the work's public line", "state": "open"}],
                "work": [{"work": "the work's public line", "state": "open"}],
                "links": [{"entry": "BUG-ID-03", "relation": "the same place", "reason": "why"}],
                "merge": {"keeper": "BUG-ID-02", "reason": "why that one is kept"}, "nebula": "NEB-1",
                "judged": {"by": "review", "at": "2026-12-23T20:01:00Z"}}},
  "BUG-ID-06": {"title": "...", "answered": {"status": "closed"},
                "judgment": {"verdict": "answered-by-maintainer", "judged": {"by": "review", "at": "2026-12-23T20:05:00Z"}}}},
 "nebulae": {"NEB-1": {"title": "...", "members": ["BUG-ID-01", "BUG-ID-03"],
   "umbrella": {"entry": "BUG-ID-02", "work": "the work's public line", "state": "open"}, "proposed_item": null,
   "rationale": ["Why they are one problem."],
   "history": {"age": {"first_noticed": "2026-10-20", "first_version": "v0.0.68", "days": 64,
                       "since_first": {"finals": 3, "release_candidates": 1, "dev_snapshots": 12}},
               "sightings": {"total": 4, "per_version": {"v0.0.68": 1}, "last": "2026-12-10", "last_version": "v0.0.73-dev2"},
               "fixes": [{"member": "BUG-ID-02", "commit": "abcdef1234", "version": "v0.0.71", "when": "2026-11-10",
                          "stage": "final", "came_back": "v0.0.72"}],
               "releases": {"from": "v0.0.68", "to": "v0.0.76-dev3", "finals": 3, "release_candidates": 1, "dev_snapshots": 12,
                            "finals_list": ["v0.0.68", "v0.0.71", "v0.0.72"]},
               "activity": {"commits": 17, "from": "2026-10-20", "to": "2026-12-20"}}}},
 "merges": [{"entry": "BUG-ID-01", "keeper": "BUG-ID-02", "reason": "why", "alternative": "the other way round, and why"}],
 "runs": [{"at": "2026-12-23T20:10:00Z", "line": {"version": "v0.0.76-dev3", "commit": "0123abc4567"}, "register_commit": "0123abc4567",
           "judged": "2026-12-23T20:06:00Z", "scope": "unassessed", "counts": {"judged": 8}}],
 "applied": [{"at": "2026-12-24T02:30:00Z", "version": "v0.0.76-dev3", "entry": "BUG-ID-01", "what": "merged", "target": "BUG-ID-02",
              "ticket": "the ticket line it made", "commit": "def5678abc9",
              "decision": {"status": "agreed", "asks": null, "note": "agreed by the maintainer"},
              "proposal": {"kind": "merge-with", "target": "BUG-ID-02", "check": null}, "note": "one plain line"}]}
```

An entry may carry its own stalemate-hunted mark, written by the hunter: `"hunted": {"at", "line": {"version",
"commit"}, "run" (the `at` of the run that judged it), "verdict", "proposal": {"kind", "target", "check"}, "decision"
(null while none is recorded, else {"status", "asks", "note"})}`. `applied` grows by one row each time a proposal is
carried out; `what` is merged, parked, check-added, check-passed-closed, check-failed-kept, rehomed, linked,
closed-outdated or kept-stale (another word is shown as written). `tools/stale_hunter.py applied --from-register DIR`
adds the rows the register's own records show, each once: for every proposal with a decision, the closings, the
passing steps of its checks and their sightings written after the file, each with its record's own time (the day
alone when the record holds only the day), version and the entry it names; a closing that is not the proposal, and a
link (the register keeps no time for one), are said and left out. A version and commit are read from `line` or, in an
older file, from `version` and `commit` beside it.

The four scores are 0 to 100. `verdict` is outdated, likely-fixed, part-of-bigger, still-live, needs-a-look or
answered-by-maintainer (an entry the maintainer answered already: `answered` gives the register's status, and the
judgment holds nothing else). `suggestion.kind` is merge-with (its `target` an entry), rehome (its `target` an entry
or the work's public line), close-outdated, close-fixed-after-check, keep-stale, recheck (with its `check`) or park. A
suggestion is made into the note it stands for (merge-with: Same as and the entry; close-outdated: Closed;
close-fixed-after-check: Fixed and Check in play; keep-stale: Stale; rehome: a request, Wrong area when it names an
`area`; recheck: Check in play; park: Park); its own `tags` and `note`, when it gives them, are the note. A tag the
tracker does not have is taken out and said on the card. A piece of evidence is a file (a path of the repository), a
commit (its short id), an entry (a register id), the work (a work item's public line, with its `state`), a still or a
log; a name in `signals.code.vanished` is shown as removed from this code, one in `outside_history` as never in this
code. No planning id is shown or linked: the work is its public line and its state. The finals, release candidates and
dev snapshots are given apart everywhere; `activity.commits` is counted from the history of the code. A row without
its four scores, its verdict, its suggestion, its rationale or its judged stamp is left out, as is a nebula of fewer
than two members or one under a key that is no nebula id (`NEB-` and letters, digits or -, at most 43 characters: the
hunter puts `NEB-` before a name the review gives, in `nebulae` and in each judgment's `nebula`, and its check refuses
any other key; `tools/stale_hunter.py nebula-ids` does that to a file written before), and the review's line says how
many and why; an entry not judged yet (`judgment` null) is counted
and keeps its marks on its row. `entries` may also be a list of rows, each with its `id`. A run record may name the
request note it took up (`request`).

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
            "gate": 7, "shipped_in": ["v0.0.76-dev1"], "trace": {"head": "0123abc"},
            "done_in": {"version": "v0.0.76-dev1", "commit": "0123abc", "gate": 7, "at": 1797768000}}]}
```

`state` is open, in_progress, waiting, done or moved; `priority` P0 to P3 (none: P2); `updated` and `written` are
seconds since 1970 (`updated` is the item's Last updated); `register` names the bug entries it is about (an item that
names one is "TODO, fault"); `next`, `branch`, `commit`, `commits`, `gate`, `done_in`, `shipped_in` and `trace` are
shown only in the item's entry panel; every field but `id`, `public` and `state` is optional. `done_in` says where the
work was made: `version` (needed, a version such as v0.0.76-dev1), and the `commit`, the `gate` that passed it and
`at` (seconds since 1970), each optional; no other key. With `shipped_in` it gives a done item its two lines under
the status, "in source v0.0.76-dev1, shipped in v0.0.76-dev2". An item that does not fit is left out,
and the page says how many were left out and why (`tools/dev_tracker.py` holds the full rules).

### Fixes inbound

**A fix is inbound until it ships; once shipped it is Fix shipped, never both.** A fix inbound is a recorded fix on its
way: in a worker's sandbox, in the development line or in a build of it. Once it ships in a published development
snapshot (not in a release yet) it is no longer a fix inbound anywhere on the page: see [Once it ships](#once-it-ships).
Two sources feed the fixes, and nothing is typed on the page:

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
and `version` is needed past `sandbox`. The row's Status shows the furthest fix of the entry: while it is inbound, the
yellow badge **Fix inbound** (a lighter yellow while a worker has it, a darker one from the development line on) and
under it a very small arrow to where it lands, "→ v0.0.76-dev3", or "→ in progress" while a worker still has it. The
Fix inbound column says where it is: "in a worker's sandbox", "in the v0.0.76-dev3 line" or "in the v0.0.76-dev2 build
(building now)".

#### Once it ships

When the furthest fix of an entry is `shipped`, or the register's own status of the entry is **Fix shipped**, the
entry is Fix shipped and not a fix inbound: no Fix inbound badge in its Status cell or its Fix inbound column, not
counted on the Fix inbound chip, not in the Fixes inbound view, its groups or its sort, and the search finds it by "fix
shipped", not by "fix inbound". Under its status stays the very small arrow to the version it shipped in, "→
v0.0.76-dev3", made from its shipped fix record; its pointer says "Fix shipped: shipped in v0.0.76-dev3, not in a
release yet". Nothing of it is set by hand: when a snapshot is pushed, the register's shipped step of the entry turns
its status into Fix shipped and its fix into the shipped one, and the page draws it so by itself. A fix in a worker's
sandbox, in the line or in a build keeps its badge and its count.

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
| `/tracker/stalemate.json` | The stalemate hunter's results, the register's `stalemate.json` (or `--stalemate-file FILE`), as the page shows them (with the verdicts, scores and suggestions named, and what was left out); an ETag and gzip, made again when the file changes; public as the register is, to every browser, with or without the notes; 404 while there is no file |
| `/tracker/page/ID.md` | A bug's report page as text, its bytes exactly as the file has them |
| `/tracker/entry/bug/ID.json` | One register entry as the entry panel shows it, with its work so far and (with a gallery) the stills and clips that name it; 404 "no such entry" for an id the register does not have |
| `/tracker/entry/todo/ID.json` | One work item as the entry panel shows it, the same; 404 without `--tracker-todo FILE` |
| `/tracker/notes/state.json` | Whether this browser may write notes; with that: the page's token, the tags, the versions, the fields a suggestion may name per kind and every entry's notes summary (with a "same as" and a priority proposed and not answered yet); with the stalemate file also his stalemate answers and the runs (the file's run records and his requests). 404 without `--maintainer-dir` |
| `/tracker/notes/thread/ID.json` | An entry's notes and their answers as threads, and its timeline |
| `/tracker/notes/filed.json` | The new issues filed from the page (on no entry), newest first, with their answers |
| `/tracker/notes/file/NOTE/NAME` | One attachment of a note, as it was sent; the server's own machine only |
| POST `/tracker/notes/add` | A note (JSON); the answer is the note as written, with its id and stamp. A stalemate answer on an entry or nebula the stalemate file has no card of (one the maintainer answered already included), and a run asked for while another is requested, are refused (409); without the stalemate file every stalemate note is (404) |
| POST `/tracker/notes/upload` | An attachment's bytes (its name in `X-File-Name`), kept for the note that names it in `uploads`; one no note takes within six hours is moved aside |
| POST `/tracker/notes/key` | The access key of a browser of `--maintainer-allow` |

Without `--maintainer-dir` every POST to `/tracker/` answers 404.
