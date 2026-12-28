# Scripts and logs on a floppy image

_Last updated with AmiWind v0.0.77-dev6 (28 December 2026)._

<!-- contents start -->
## Contents

- [Held back in this snapshot: no save over an existing image](#held-back-in-this-snapshot-no-save-over-an-existing-image)
- [Making a floppy](#making-a-floppy)
- [Putting it in DF0: for a run](#putting-it-in-df0-for-a-run)
  - [FS-UAE](#fs-uae)
  - [Amiberry and WinUAE](#amiberry-and-winuae)
- [Taking it apart after the run](#taking-it-apart-after-the-run)
- [Boot code: never on an exchange disk](#boot-code-never-on-an-exchange-disk)
  - [The one command for the launchers](#the-one-command-for-the-launchers)
  - [The limit](#the-limit)
  - [A Gotek drive](#a-gotek-drive)
- [The contents: what an exchange disk carries](#the-contents-what-an-exchange-disk-carries)
- [What is checked, and what is not yet](#what-is-checked-and-what-is-not-yet)

<!-- contents end -->

A floppy image (`.adf`) in DF0: carries debug scripts into a session and logs out of it, as files, with nothing typed
line by line. `tools/adf_image.py` makes such a floppy, gives each run its own writable copy with the lines that put it
in the drive, and takes the copy apart again afterwards. It needs only Python 3 and its standard library.

## Held back in this snapshot: no save over an existing image

In this snapshot `tools/adf_image.py` never saves over an existing floppy image. A review found that the replace of an
opened image could, after an I/O error at one of its steps, leave the changed image or no file at all under the
image's name, while the tool said that the file was left as it was. Until that is fixed, every write that would put an
image under a name a file already has is refused before anything is written, with a `refused` line that names the
image and says why, and exit 1:

- `add` and `mkdir`, with or without `--write`;
- `create --force`, `clean --force` and `session --force`, also where nothing has the name yet;
- in Python, a save over the file the image was opened from (writable or read-only, with or without `new=True`), a save
  to a name that a file, a folder or a link has, and `clean` or `session_copy` with `force=True`: they raise
  `SaveOverHeldBack`.

The file under the name keeps every byte, and nothing is made beside it. What still works: reading (`list`, `info`,
`extract`, `pull`), `check` and `contents`, and a new image made only where nothing is: `create`, `clean` and `session`
without `--force`, and in Python a save to a name nothing has, made as with `new=True`, so a file that takes the name
meanwhile is never written over. `extract --force` and `pull --force` still replace files already in their host
folder (as described below); those are no floppy images. To change what a disk holds in this snapshot, make a new image
under a new name, for example with `create NEW.adf --from FOLDER`.

Where the sections below describe a save over an image's own file, `add` and `mkdir` with `--write`, or the `--force`
of `create`, `clean` and `session`, they describe that route as the code holds it: it is not reached in this snapshot.

## Making a floppy

```
python3 tools/adf_image.py create scripts.adf --name AWSCRIPTS --from my-scripts/
python3 tools/adf_image.py list scripts.adf
python3 tools/adf_image.py check scripts.adf
```

`--from` copies every file and folder of a folder into the new image, each with its own date (in the local time zone,
as the Amiga's clock keeps it); with `--date EPOCH` every date on the disk is that Unix time instead, written as UTC, so
the same folder gives the same image byte for byte on any machine and in any time zone. Scripts go in `awdbg/`,
laid out as in the game's own `awdbg/` folder that the script commands read (`dbg script`, docs/FS-UAE-DEVELOPMENT.md
"Scripts"); an empty `logs/` folder leaves room for logs. Files are added to an existing image with
`add scripts.adf FILE... --to awdbg --write` (held back in this snapshot, above: refused, the image left as it was):
an existing image opens read-only, and changes only with `--write`. The rest of this part, up to `create`, describes
the save over an existing image as the code holds it, unused in this snapshot. It is where the review found its two
faults: when the first look at the changed image, just moved off the name by a refusal, failed with an I/O error, the
refusal took that image for another program's file and gave it the image's name again; and when the move of the image
off its name went through and then reported an error, the name was left empty and the image under a `.old` name the
message did not give, while the message said that the file was left as it was.
An image that is not consistent is never changed: a block in use but marked free in the bitmap, a bitmap marked not
valid (a write cut short), a bad checksum or a lost block makes `--write` refuse it and leave every byte as it was,
since a block marked free by mistake would be given to the next file. `check` lists the findings; `pull` still takes
such an image apart. A save is also refused when the image file changed after it was opened, or is gone (an image is
never written as a new file in its place), and an image opened read-only is never saved over its own file, nor one
opened through a link on the host under the link's name (only under its file's own name). The new image is written
into a temporary file beside the old one and read back from it whole. It then replaces the old file only while that
file is still the one that was opened, over the whole replace and not only before it: the old file is read whole and
moved off its name in one step, and what was moved must be that same file with the bytes that were opened; the new
image is then given the name only where nothing has it, so a file another program put there meanwhile is never
replaced, and its temporary name `NAME.<letters>.tmp` stays meanwhile as a second name of it; the old file is read once
more, so a program that had it open and wrote into it meanwhile is seen as well; and last the name is read again (the
final check): it must be the new image, a plain file, holding every byte that was written, read through one open file
and looked at once more after the read while that file is still open, then read once more through the same open file,
with its size and its modification and change times the same from the open to the end, so a program that writes into
the new image in place is seen as well as one that replaces the name. Only then is the temporary name taken off, and
only when a look at it shows the file the final check has just seen under the name. The
old file is then kept beside the image as `NAME.<letters>.old`, never taken off, and the command says where:
nothing here can show that no other program has the image open, and a program that still has it open (an emulator)
goes on writing into that file, not into the new image under the name. Take the kept file off once no program has the
image open. A temporary file that does not read back as written leaves the old file as it is. Any change seen on the
way, and any error once the old file is off its name, is a refusal that takes the new image off the name again and
puts the old file back under it (the same file, not a copy) where nothing has the name. Where the file system makes
hard links it goes back as a second name of that file, and `NAME.<letters>.old` stays as well, kept and named: another
program may replace the image's name right after, and the old file would then have no other name. A second name is
no independent backup: both names are one file, so a write through either changes what both hold; it may also be the
file's last name, which is why it is kept and named and taken off only by hand. The new image it
takes off the name is kept beside it as `NAME.<letters>.new`, never taken off: while it had the name another program
could have written into it, and nothing here can show that none did. A file another program put under the name during
the save is never moved or written by the refusal while the new image is not under the name: when the final check
finds such a file there (a program that saved its own image over the name), it stays under the name as it is, and the
new image's temporary name `NAME.<letters>.tmp`, by then that image's only name left, is kept and named, so the change
is never lost with the name. A file another program put under the name, which the refusal moves off it, is kept from
that moment under the name it was moved to and named, whether it can be given the image's name back or not. A write
into the new image in place (an emulator writing through the name) is seen by the final check, before its read by
the bytes read, during or after it by the second read, the size or the times; the new image
then holds that program's bytes, not the change, under every name it has: a second name cannot keep the change from a
write in place, so the save is refused, the new image is kept as it was found and named, and the change itself is on
no file then: a program that called `save` still holds the image in memory and can save it again, while `add` or
`mkdir` on the command line is simply run again. The temporary name is protected from the save's own clean-up from
before it is given the image's name, so also while the refusal puts things back, and it is taken off only when a look
at it and at the file kept as `NAME.<letters>.new` both succeed and show one file. A look that fails (an I/O error),
even twice, is never taken as proof that a name is gone: the temporary name is then kept and named as one that could
not be looked at, since it may be the changed image's only name left; a kept file that cannot be looked at is named
the same way. An interrupt during the refusal's own steps takes nothing off: every name stays as those steps left it,
the temporary name included. The
message says what is under the name from a look at it once the refusal is done, never from a step that went through,
and names every file kept beside it. Between the move off and
the new name, the name holds no file for an instant, and a save killed outright in it leaves the old image beside its
name as `NAME.<letters>.old`. A file system without hard links (FAT, as on a USB stick) cannot give a name only where
nothing has it, except on Windows, where a move never replaces a file (the old file then goes back by a move, which
leaves no second name, and the new image's temporary name goes with its move onto the name: when another program
replaces the name before the final check, the changed image is left on no name, and the refusal says so); elsewhere
such an image is not saved over at all, and the changed image is written beside it
as a new file (`scripts.changed.adf` for `scripts.adf`, then `scripts.changed-2.adf` and on): made only where nothing
is and written through that new file itself, never moved onto the name, so when another file takes the name meanwhile,
that file is left as it is and the next name is used. Its read-back looks at the name again after the read too, so a
file moved onto that name while it is read is seen and left there, and the next name is used. A copy whose write
fails, that cannot be read back, that is written into in place while it is read back, or that does not read back as
written, is kept as it is under its name and named in
the message: it may be incomplete, or another program's file. Nothing a save leaves after a failure is taken off, by
its name or by its inode: check what the message names, then take it off by hand.

What a save, or any write here, can and cannot show: its last look at a name is the final check, the read through
one open file and the look at the name after it, then a second read of the same file and its size and its
modification and change times compared from the open to the end of the read-back. Those are the last things the
write sees: a program that replaces the name after that look, or writes into the file after the end of the
read-back, is not seen, and the write has already said what it found. Within the read-back the times limit what
can be seen: a write in place in its last instant (after the second read) that keeps the file's size is seen only
by the times, so not when it falls within one tick of the file system's clock (FAT keeps times to two seconds, some
others to a few milliseconds), nor when its writer sets the file's times back where the file system keeps no change
time apart from them (on Windows the "change time" a program reads is the creation time, which no write moves).
Nothing here can rule such changes out, since no lock is taken and none could be without one that every program
writing the folder honours (the hosts and emulators in use take none on these files). The file a save replaced, kept
beside the image, is where a program that kept the old file open goes on writing. Close the emulator before changing
its copy.

What a write takes off and what it keeps: a write's own temporary file is taken off when it never had a name other
programs use, and so is the empty placeholder a save made for a move that failed; once a write has given its new file
the name and its final check has seen that file whole under the name, its temporary name, by then a second name of
that file, is taken off as well, once a look at it shows that file. When the check fails, the temporary name is kept
and named whenever no successful look shows it to be a second name of a file kept beside the image (after a replace
of the image's name it is the new image's only name, and a look that fails proves nothing). After a save that went
through, a temporary name that cannot be looked at, holds another file, or whose file is no longer under the image's
name (the name replaced right after the final check, which leaves it the saved image's only name), is kept and named
as well. A temporary name that had a name other programs use, or that a move onto the image's name consumed, is taken
off with one removal, never a second: a second removal after one that went through would take off a file another
program put under that name meanwhile, and after one that failed it could take off the saved image's last name. A
removal that fails keeps the name, and the save names it among the files kept (`kept, never taken off: PATH` on the
command line), whether the save went through or was refused. That holds as long as no other
program uses the random names (`NAME.<letters>.tmp`, `.part`, `.old`, `.new`) in the folder. A random name that ever
held bytes from a name other programs use is evidence of what happened, and is kept and named: the old image moved off
its name (also as the second name a restore leaves), the changed image a refusal takes off the name, the new image's
temporary name when it is that image's only name left, and another program's file a refusal moves off it. `--force`
(`create`, `clean`, `extract`, `session`, `pull`) replaces a file whole and keeps no copy of the file it replaces; in
this snapshot the `--force` of `create`, `clean` and `session` is refused (above).

`create` never replaces an existing disk without `--force`. It refuses an `IMAGE` that is there already (a file, a
folder or a link, a link that leads nowhere included), and the image it then makes is given the name only where
nothing is, also when something takes the name while the image is being made: the bytes go whole into a temporary
file beside the name, are flushed to the disk, and take the name by a hard link, which fails when anything has the
name by then. A disk that another `create`, a copy or a run put there meanwhile keeps every byte; the create says
that it appeared, prints no `made` line, exits 1 and leaves nothing beside it, and a link that took the name is
neither replaced nor written through. Where the file system makes no hard links, the image is written straight under
the name, made only where nothing is, as for `session` below. `create --force` is the explicit replacement: a file at
`IMAGE` is replaced whole by the new image, through a temporary file beside it that then takes its name, so nothing
is written into the old file, and its `made` line says so. In this snapshot `create --force` is held back: it is
refused before anything is written, also where nothing has the name, exit 1.

The limits are those of the Amiga file system itself:

- a DD floppy holds 901,120 bytes in 1,760 blocks; after the boot block, the root and the bitmap, 1,756 blocks are
  free. Each file takes a header block, one block per 488 bytes of data (OFS) or 512 bytes (FFS), and one more block
  for every 72 data blocks after the first 72. A file that does not fit is refused before the image changes, with the
  numbers. `--hd` makes an HD image (twice the blocks, its root at block 1,760, which its boot block names), which
needs an HD drive in the emulator (below).
- a name has at most 30 characters, Latin-1, with no `:`, `/` or `\`. A longer name is refused, never cut; upper and
  lower case count as the same name. Each host file and folder name is checked as it is before it goes in, so a Linux
  file named `a\b` is refused (with nothing added) instead of being written as the file `b` of the folder `a`.
- `--fs ofs` (the default) is the original file system, which every Kickstart reads; `--fs ffs` stores more per
  block. `ofs-intl` and `ffs-intl` compare accented letters without case as well.

The image is never made bootable: its boot block carries no boot code and no valid boot checksum, and a disk that
carries them is refused (see "Boot code: never on an exchange disk" below). What its files are is a second, separate
question, which `contents` answers (see "The contents: what an exchange disk carries" below).

## Putting it in DF0: for a run

```
python3 tools/adf_image.py session scripts.adf --dir run1/ [--name NAME] [--as /path/to/session/awscripts.adf] [--json]
```

checks the image (a damaged one gets no copy, nor one with boot code), copies it into `run1/` as a writable file,
reads the copy back and prints the lines for the emulator. Each run gets its own copy, so the original stays as it
was for the next run.
`--as` names the copy's path as the emulator will see it, when the emulator runs in a container that mounts `run1/`
somewhere else; without it the lines name the copy where it is.

`--name` gives the copy another file name in `run1/` (by default it keeps the image's own name). It is one file name,
never a path: a name with a folder part, `..`, an absolute path or a name the host reads otherwise (a device name, a
trailing dot or space) is refused before anything is made. `run1/` itself must not be a link, so the copy is never
sent somewhere else; on Windows a junction is refused as well, where the Python in use can tell one
(`os.path.isjunction`, Python 3.12 and later; not tried on Windows). The folders above `run1/` may be links, as for
the `OUT` folder of `extract`: the copy goes into the real folder they lead to. The copy's path gets the same checks
as the files `extract` writes. These checks look at the paths, they do not hold them: `run1/` and the folders above
it must stay as they are while the copy is made.

Without `--force` the copy is made only where nothing is, and whole or not at all. The bytes go into a temporary file
beside the name and are flushed to the disk; then the temporary file is given the name by a hard link, which fails
when anything has taken the name meanwhile (a file, a folder or a link), so nothing there is written over and the name
never holds part of a copy. Where the file system makes no hard links (it refuses the link as not permitted or not
supported, as FAT does), the temporary file is taken off first, so the copy never needs room for two, and the copy is
written straight under the name, made only where nothing is. A write that fails there (a full disk, an I/O error)
takes nothing off: from the moment it is made the name is one other programs see, and what is under it then may be
another program's file or hold its bytes, which no check of the name or of its inode can rule out. It is kept as it
is: the command names it (`kept, never taken off: PATH`), prints no session lines and exits 1; an interrupted run
leaves it the same way. Either way, the name is read again before the copy counts as made: when it is not the file
made, with every byte written (another program put its own file under the name, or wrote into it), nothing is taken
off, the temporary file included, and the command names what it keeps, as for a failed write. A file's date (`extract`
and `pull` give each file its date on the disk) is set through the file's own handle where the host can, so another
file under the name never gets it (on Windows by its name, right after a look that the name is still that file). A
part copy is no whole image (`check` finds it is not one): check it, then take it off by hand or replace it with
`--force` (for `session` held back in this snapshot: give the run another folder or `--name`); until then `session`
without `--force` refuses the name. The same holds for every file a command writes
straight under its name: `create`, `clean`, the files `extract` and `pull` write (`pull` lists such a file as not
written whole) and the pull's receipt. Any other error of the link (no space, an I/O error, no permission) is reported
as it is, with nothing under the name, and exits 2; the same command run again makes the copy.

### FS-UAE

```
floppy_drive_0 = /path/to/session/awscripts.adf
writable_floppy_images = 1
floppy_drive_volume = 0
```

FS-UAE needs `writable_floppy_images = 1` for the game's writes to land in the image file. Without it FS-UAE writes
nothing back to the image: what the game writes goes into an overlay file of FS-UAE's own, and the image is left as it
was (FS-UAE's documentation, "Floppy overlays and writable floppy images"), so the logs would not be in it afterwards.
`floppy_drive_volume = 0` silences the drive sounds, as in the project's other session settings.
`floppy_drive_speed = 100` (the default) is the original drive speed.

FS-UAE test sessions also mount the remote folder as `AWCTL:` (`hard_drive_2 = FOLDER`, `hard_drive_2_label = AWCTL`,
`hard_drive_2_priority = -128`, tools/engine_smoke.py), which already carries files both ways. The floppy is for the
places where no such folder is mounted.

### Amiberry and WinUAE

```
floppy0=/path/to/session/awscripts.adf
floppy0type=0
floppy0wp=false
```

`floppy0type=0` is a 3.5-inch DD drive, `floppy0type=1` an HD drive (`session` writes 1 for an HD image);
`floppy0wp=false` leaves the disk writable. These are the option names of the UAE configuration code that WinUAE,
FS-UAE and Amiberry share; on the Raspberry Pi boot stick they go into the Amiberry settings file the stick starts with
(docs/PI_BOOT_IMAGE.md).

Amiberry and WinUAE have no overlay: by default the image file is opened for reading and writing, and what the game
writes goes straight into it. The disk is write-protected instead when the file itself is read-only, or with
`floppy0wp=true` or `floppy_write_protect=true` (both off by default). That is why `session` always makes its copy a
writable file, even of a read-only image.

## Taking it apart after the run

```
python3 tools/adf_image.py pull run1/awscripts.adf run1/pulled/
```

extracts every file and folder of the image into `run1/pulled/`, each with its date from the disk, checks the image,
and writes `run1/pulled/PULL.json`: the image's SHA-256 and size, the volume, every file with its bytes, SHA-256 and
date, the files that could not be read, and the check's findings. It exits 0 when everything came out clean, 1 when
the check found a problem or a file could not be read (the others are still pulled), 2 when the file is no floppy
image, and 3, with nothing pulled, when the copy came back with boot code (below). It never pulls into a folder that
already holds files unless given `--force`. Without `--force` each file and the receipt are made only where nothing
is: a file that something else put in the folder meanwhile is listed as not written, and a `PULL.json` that another
pull wrote there meanwhile is never written over; the pull then says so, writes no receipt of its own and exits 1.
With `--force` an earlier receipt is replaced whole. Pull a copy only after the emulator has closed it.

Nothing of a pull is written outside `run1/pulled/`, `--force` included. Every host path is checked before anything is
made. An entry is listed as not written, never followed, when:

- its name means something else on the host: `.`, `..`, a path separator, a character hosts refuse, a device name
  such as `CON`, or a trailing dot or space;
- it is a link on the disk;
- a link or a file of the host is in its way;
- it would land on another entry where the host ignores case;
- it would land on the image being pulled (by its name, or by another name of the same file), on a host file with
  more than one name (a hard link: writing it would change the others too), or on a folder where a file goes or the
  other way round.

Such a pull is partial: the receipt says `"ok": false`, every entry not written is listed with its reason (a name
the host cannot take is said to be no safe host name), and the exit is 1. The image, the target of a linked folder and
the files already written stay as they were. A name is judged twice, and apart: `check` judges it by the Amiga's
rules, so an entry named `..` or holding a backslash, with its hash and chain right, is no finding there; only the host
cannot take it, and `pull` and `extract` say so.

The receipt's own name counts as taken, so a disk file or folder named `pull.json` in any case is listed as not
written and the pull is not clean. A pull whose receipt would land on the image itself, a link or a hard-linked file
is refused before anything is written. `extract` uses the same checks, refuses an `OUT` that is itself a link, and
stops before making anything when one fails. A new file that fails to be written (a full disk, an I/O error), or whose
name does not read back as that file with every byte, is never taken off, as for `session` above: it is kept as it is
under its name, which may hold part of it or another program's file, and reported. The read-back reads the file
through one open file and looks at its name again after the read, while that file is open, so a file another program
moves onto the name during the read-back is seen too: the open file would still be the one written, the name no
longer. It then reads the file once more and compares its size and times from the open to the end, so a program that
writes into the same file in place during the read-back is seen as well (within the limits of the file system's
clock, below). Nothing removes a kept file by itself, and its name is not given to another file of the pull. `extract`
stops at it, keeps the files it made before it, names it (`kept, never taken off: PATH`) and exits 1; `pull` goes on
with the other files, lists it on an `UNREAD` line as not written whole and exits 1, with no SHA-256 of it in the
receipt.
A receipt that does not read back as written is reported the same way: no receipt of this pull is said to be written,
and both `PULL.json` as it is and the receipt's own `.PULL.json.<letters>.part`, a second name of the receipt's file,
are kept and named. After another program replaced `PULL.json`, the part file still holds what the pull wrote; after
a write into `PULL.json` in place it holds that write too, being the same file (no independent copy). A retry
therefore finds the name taken: without `--force`, `extract`
refuses it as there already and `pull` refuses the folder as not empty. Check the kept file, then take it off by hand or
replace it with `--force`. With `--force` a file that is there is replaced as a whole: the new bytes go into a temporary
file beside it, which then takes its name, so nothing is written into the old file and a write that fails leaves the old
file as it was. `session --force` replaces an earlier copy the same way and never writes through a link; in this
snapshot it is held back, refused with the earlier copy left as it is.

`extract IMAGE OUT [--path PATH]` takes out one file or folder; `info IMAGE` shows the volume, the counts and the free
space; `check IMAGE` lists every finding and exits 1 on any (3 on boot code, below). It checks checksums, hash
chains, every file block (on OFS each block's length against its place in the file), the bitmap, names and comments
as stored (a name longer than 30 characters is a finding, never cut short) and two names in one folder that AmigaDOS
reads as one. A new image gets 0 in the root's word -4. An existing disk keeps the 0 or its DOS type that AmigaDOS
leaves there when it is changed; any other value there is a finding, and such a disk is not opened for writing.

## Boot code: never on an exchange disk

A floppy's boot block is its first 1,024 bytes. When a machine starts or is reset with a floppy in DF0:, Kickstart
reads that block and, when its checksum is valid, runs the code from byte 12 on: before the game, before the hard
disk, before any file of the floppy. That is how a boot block virus spreads. One infected disk puts its code in
memory, the code survives a soft reset, and it writes itself onto the next writable disk that goes in a drive, so one
bad disk among many can spoil the rest. This was read in the UAE floppy code, which calls a disk with a valid boot
checksum bootable, and in the boot block reader of amitools; Kickstart itself was not run for it.

An AmiWind exchange disk holds data only:

- every disk `tools/adf_image.py` makes carries no boot code: bytes 12 to 1,023 are 0 and the checksum field is 0,
  which is never the valid checksum, so Kickstart does not start it;
- bytes 0 to 11 belong to the file system and are kept as they are: the `DOS` identification with its type byte
  (`DOS\0` to `DOS\7`), the checksum field and the root block's number;
- executable boot code is either of: a valid boot checksum (the disk would be started), or any byte from 12 to 1,023
  that is not 0 (code that anyone writing a valid checksum would start); this holds whatever bytes 0 to 3 say, so a
  floppy-sized image that is no disk this tool reads still counts;
- a disk with executable boot code is refused before any use: `list`, `info`, `extract`, `pull`, `session`, `add` and
  `mkdir` make nothing, leave the disk byte for byte as it was, print a `BOOT` line per finding and exit 3; a save
  never writes such a disk (in this snapshot `add` and `mkdir`, held back, refuse every disk before reading it, exit 1);
- `check` reports it, with the same `BOOT` lines, and exits 3.

The files are not lost with the disk:

```
python3 tools/adf_image.py clean infected.adf cleaned.adf [--keep-unexpected] [--force] [--json]
```

makes `cleaned.adf` freshly, without boot code, with the volume name, file system, size and volume dates of
`infected.adf`, and every file and folder that passes the content check (below) with its name, bytes, date,
protection bits and comment, then reads it back. Every entry it leaves out is named on a `LEFT OUT` line (and in the
`left_out` list of `--json`); `--keep-unexpected` copies those too, all but the ones it skips (below), and names each on
a `KEPT UNEXPECTED` line (`kept_unexpected`). `infected.adf` is only read and keeps every byte. A name this tool does
not write (one holding `\`, or `.` or `..`) is no name a game path takes either, so the content check reports it
unexpected, and `clean` leaves it out with everything inside it, each on a `LEFT OUT` line (exit 4): by default, like
any other unexpected entry. Only with `--keep-unexpected`, which would carry it across, is it listed as skipped: that is
a refusal of the write, not of the content, since the name would then be written onto the new disk and this tool
writes no such name. It is named on a `SKIPPED` line, with everything inside it, the new disk is made without it, and
the exit is 1.
A damaged disk is not cleaned: `check` lists what is wrong with it. That includes a link on the disk, which `check`
finds neither a file nor a folder: a disk with a link on it is not cleaned at all, with or without `--keep-unexpected`
(exit 1, nothing made). Nor is a directory-cache disk (`DOS\4`, `DOS\5`), which this tool reads but never writes; its
files can be taken off with another tool on a machine that is not started from it. `clean` never writes over the disk it
reads, a link or a hard-linked file, and writes over an earlier file only with `--force` (held back in this snapshot:
`clean --force` is refused and the earlier file left as it is). It exits 0 when every entry
passed and was copied, 1 when an entry was skipped or the disk is damaged, and 4 when entries were unexpected (left out,
or with `--keep-unexpected` copied and named). Taking the boot code away is all `clean` does about the disk's safety: it
is not a virus scan of the files.

### The one command for the launchers

Every launcher that puts a floppy image in a drive (an emulator session, a route walk or playtest runner, the boot
stick) asks before the disk goes in, and again after a run that could write it:

```
python3 tools/adf_image.py check IMAGE
```

| exit | what it means | may the disk go in a drive |
|---|---|---|
| 0 | a data disk: no boot code, and the structure checks clean | yes |
| 1 | no boot code, but the structure has a problem (`PROBLEM` lines) | no: pull it apart, clean it, or make it again |
| 2 | not a floppy image this tool reads (`DOS\6` and `DOS\7` included), or it cannot be read, and no boot code | no |
| 3 | boot code on the disk (`BOOT` lines), whatever kind of disk it is | never: `clean` copies the files of a disk this tool reads onto a fresh disk |

`session` makes no copy of a disk with boot code, so a session copy always starts as a data disk. When a run wrote
boot code onto it (a virus in the emulated machine's memory writes itself onto every writable disk), `check` on the
copy exits 3 and `pull` refuses it, exit 3 with nothing pulled: the run is caught and reported. `clean` then copies
its files onto a fresh disk, and that one is pulled.

### The limit

Nothing in the game can stop a disk that Kickstart starts: the boot block runs before AmiWind is loaded. What keeps
such code out is keeping it off the disks (the checks above) and keeping disks out of the drive while the machine
starts: an emulator is started with an empty floppy drive and the exchange disk is inserted once the game runs; on a
real Amiga floppies come out before a reset or a power-on. A disk made elsewhere, by another tool or on another
machine, is checked before it is used.

### A Gotek drive

On a Gotek with FlashFloppy, `write-protect = yes` in `FF.CFG` (on its USB stick) presents every image to the Amiga
as write-protected, so code in memory cannot write itself onto the images on the stick. It is turned off only for the
one disk a run has to write, and that disk is checked afterwards. Every image goes through `check` before it is put on
the stick. The option name is not checked against FlashFloppy's own documentation: none was at hand when this page
was written.

## The contents: what an exchange disk carries

Keeping boot code off a disk says nothing about its files: a disk that `check` passes (exit 0) can still carry a
program, a picture or a file of a game it was not made for. That is a second question, with its own command:

```
python3 tools/adf_image.py contents IMAGE [--json]
```

It judges every file and folder of the disk against what an AmiWind exchange disk carries, prints a `PASS` or an
`UNEXPECTED` line for each with its path, size and why, and changes nothing. It also reads a disk with boot code (it
says so on its last line): the boot block stays the verdict of `check`, the files are the verdict of `contents`. Each
rule below is read from the game's own source, and the tests read them there again, so the two cannot drift apart.

| kind | where on the disk | what its bytes must be |
|---|---|---|
| saved game | `saves/pXXXXXXXX/m00a.aws` to `m04b.aws` and `a01a.aws` to `a16b.aws` (a character's folder: `p` and eight lower-case hex digits, not all 0), and `saves/files/NAME.aws` (NAME 1 to 24 letters, digits, `-` and `_`) | `AWS1` to `AWS4`, its length field its size (760 bytes to 4 MiB), the CRC-32 checksum over byte 12 to the end its checksum field, and the head as the save list reads it (a generation and a character number, the place and the name, the position and view angles in range, a level of at least 1, a finite health, the named values whole); a save in a character's folder is that character's |
| the character's name | `saves/pXXXXXXXX/name.txt` | at most 31 bytes, no control character |
| dbgscript script | a `.awdbg` or `.txt` file anywhere a script path names one: no `..`, no name starting with a dot, none of `\ " * ? # \| ; < >` or a control character, the whole path at most 127 characters with `DF0:` | plain text in the game's character set: printable Latin-1 (bytes 32 to 126 and 160 to 255), the tab, the line ends LF and CR LF; at most 65,536 bytes, lines of at most 255 characters |
| the editor's copies | `aw-edit.new` (a draft) and `aw-edit.old` (the file before it), which an interrupted save leaves beside a script, in any folder a script path can name | the same as a script |
| an export | `NAME.log`, `NAME-f.csv` and `NAME-c.csv` at the top of the disk (NAME 1 to 26 letters, digits, `-` and `_`), and the export's `aw-export.tmp` left by an interrupted export | a log starts with its segment line (`=== Console log `) and holds no NUL byte; a table starts with the game's header row of `frames.csv` or `combat.csv`, and every row has its columns, the first the seconds as the game writes them (`12.34`) |
| a segment's log | `logs/NAME.log`, `logs/NAME/frames.csv`, `logs/NAME/combat.csv` | the same as the exports |
| the game's folders | `awdbg/` and every folder in it, `logs/`, `logs/NAME/`, `shots/`, `shots/NAME/`, `saves/`, the characters' folders and `saves/files/`, and any folder that holds a file that passes | |

Names are compared without regard to case, as AmigaDOS does, except a character's folder, which the game lists only
in lower case. Everything else is unexpected, with its own reason: an AmigaDOS program (its first longword is the hunk
header), a save outside the save folders or under a name the game does not give one, a log or a table that is not
where or how the game names one, a script holding a NUL byte or other control bytes, a file of no kind on this list.
The game itself writes some files that are not on it: recordings (`.awr`), routes and waypoints (`.route`,
`.awpoint`), the script menu's catalogue (`menu.idx`) and screenshots (`.pcx`); they are reported unexpected as well,
and `--keep-unexpected` carries them across.

A save passes only where the game keeps its own: a slot file in a character's folder `saves/pXXXXXXXX/` and a named
file `saves/files/NAME.aws`. Load game can also read a save from a path the player types on any drive (below), but
the check does not accept that: any other save on the disk, with the `.aws` suffix or without it, is reported
`UNEXPECTED` with its path, and `clean` leaves it out and names it on a `LEFT OUT` line, unless `--keep-unexpected`
carries it across and names it. The rule stays with the folders on purpose: a path the player types is a choice made
in the game, one file at a time, while an exchange disk is copied whole, and a valid header and checksum say nothing
of whether a save was meant to travel on it. `--keep-unexpected` is the override for a deliberate recovery: it carries
such saves (and every other unexpected entry) across byte for byte, each named on a `KEPT UNEXPECTED` line, and the
exit is still 4. For example, with the same save (the HORS preset, `config/hors-super.aws`) as `Hors`, `Hors.aws`,
`games/Hors.aws` and `saves/files/Hors.aws` on one disk, `clean` keeps only `saves/files/Hors.aws`, names the other
three on `LEFT OUT` lines and exits 4; with `--keep-unexpected` all four are on the new disk byte for byte, and the
exit is 4. The file named `Hors`, without a suffix, is no save Load game reads either: a typed name without a suffix
gets `.aws` added (`DF0:Hors` loads `DF0:Hors.aws`; `portable_path` in `engine/aga/src/aw_save.c`), so such a file is
an example for the content check only, reported `UNEXPECTED` and left out like the other two.

| exit | what it means |
|---|---|
| 0 | every file and folder passes |
| 1 | the structure has a problem (`PROBLEM` lines); the entries are judged as far as they can be read |
| 2 | not a floppy image this tool reads, or it cannot be read |
| 4 | an entry is unexpected (`UNEXPECTED` lines) |

`clean` copies only what passes (above): it names every entry it leaves out with its size and why, and
`--keep-unexpected` copies those too, each named, but skips a name this tool does not write (exit 1); a disk with a link
on it is not cleaned at all (above). The original is only read, in both cases.

This is not a virus scan. It checks the kinds, names, sizes and formats of the files the game reads and writes; it
does not look for what a file might hide (a log's text is not read for meaning), and it does not judge what a script's
steps will do: a script that passes is plain text the game can read, nothing more. What the game itself checks when it
loads one:

- a script is read from a disk only when it is named with its volume (`dbgscript run DF0:route.awdbg`, or the
  editor's Load); the path gets the same rules as above, a file over 64 KiB or a line over 255 characters is refused,
  and every step of a batch is checked before any of it runs; the editor refuses a file over 64 KiB or one holding a
  byte below 32 other than the tab and the line ends;
- a save is read from a floppy only when the player types its path: in Load game, F takes a path on any mounted
  drive (`DF0:Hors`, `DH1:games/Hors.aws`) and loads that file as a new local character, the drive only read
  ([docs/SAVEGAME_PLAN.md, "Saves on another drive"](SAVEGAME_PLAN.md#7-when-and-how-a-save-is-written);
  writing such a copy to another drive is held in this build). The slots and quick saves stay in the game's own
  `saves/` folder. A save is loaded the same way from either place, and one whose header, length, checksum or values
  the decoder does not take is refused;
- an export is only written to the disk, never read back by the game.

The content check is stricter than the game in two places: the editor also reads bytes 128 to 159 in a script,
which this check calls control bytes; and Load game reads a save from any path the player types, while this check
accepts saves only in the save folders (above).

## What is checked, and what is not yet

`tests/test_adf_image.py` round-trips a 60 KB script and a 300 KB log byte for byte on OFS and FFS, every size around
a block, a table and an extension block, a crowded folder, a full disk and a damaged image. Where amitools is
installed it also reads these images with the reader of `tools/ffs_readback.py`, runs amitools' own validator on them
(no error, no warning), and reads images amitools made. It checks that the lines on this page are the lines `session`
prints, and that `session` refuses a linked folder, a name that is a path and a name taken after its checks, with the
image and every file beside the folder unchanged. The failure paths of the copy are simulated. A link refused for
another reason than a missing link (an I/O error, no space, no permission, too many links) leaves the name free,
since nothing was ever under it: no session lines are printed, and the retry makes the whole copy. A fallback write
cut short by a full disk or an interrupt, and an `extract` write cut short, leave their part file under the name: it
is kept as it is and named (`kept, never taken off: PATH`), never removed by the tool, no session lines are printed,
and its name is not reused at once: a retry without `--force` refuses the name as there already, and only `--force`
(or taking the kept file off by hand) makes the whole copy there.

For `create` it puts another disk, a link or a folder at the name once the folder has been copied into the image,
and again right before the image's bytes are written, with and without hard links: the create exits 1 with no
`made` line, what arrived keeps every byte (a link is not written through) and nothing is left beside it, while
`create --force` in the same case replaces the disk whole and a reader of the old file keeps its bytes. A link at the
name, one that leads nowhere included, is refused without `--force`. A `PULL.json` that appears while a pull runs
keeps its bytes, as does a file that appears where the pull would write one, and a save of a changed image is
refused when the file changes right before the new image would take its place. For a save over the image's own file it
has another program replace the file, or write into it, before the save and at each step of the replace: while the new
image is read back, before its mode is set, before the old file is moved off its name, and before the new image is given
the name. The save is refused every time, and the file under the name is then the other program's, the same file with
the bytes it wrote. So a change between the save's read of the file and its move off the name is caught: the file moved
off must be the one read, and it is read whole once more after the new image has the name. Then the name itself is
read again, the final check. At the start of that last read of the old file, once the name is seen to hold exactly
the changed image, another program replaces the name with its own valid image, writes its own valid image into the
new one in place, or does both; the final read fails; or the name is replaced right after the final read's file is
opened, before it reads. The save is refused every time, never reported done: a file another program put under the
name stays there as it is, the new image's temporary name is kept and named when it is that image's only name left
(also across the save's own clean-up and an interrupt), a new image written into is taken off the name and kept, the
old file goes back under a free name, and the image counts as opened with the bytes it had. In the same way a pull's
file and its receipt, and a separate copy beside an image, have their name replaced right after their read-back opens
them: the file is listed as not written whole with no SHA-256, the receipt is reported not written with its `.part`
kept, and the separate copy leaves the other file under its name and uses the next one. Inside the final read-back,
after its first read and before its look at the name, or after its second read and before its end, another program
writes into the new image in place through a file of its own (a valid image of the same size, or the file cut to
1,024 bytes): the save is refused, the opened file goes back under the name, the written-into image is kept as
`.new`, and the image counts as opened with the bytes it had; the same write into a pull's file lists it as not
written whole with no SHA-256, into the receipt keeps its `.part` (holding that write too), and into a separate copy
keeps that copy and names it. The recovery's looks at the temporary name fail with an I/O error, once or twice, and
an interrupt cuts the recovery short at its look at that name, at its move of the new image off the name and at its
link that puts the opened file back: the temporary name is kept and named, or left in place by the interrupt, the
other program's file stays under the name, and every byte the folder held is still under some name in it. When the
name is replaced right after a final check that passed, the save is reported done (that is after its last look) and
its temporary name, then the saved image's only name, is kept and named. That is the verification boundary: the final check is the last look. What is left is what comes after it: a program that
still has the old
file open and writes into it after the save's last read of it: its bytes go into the old file, which is kept beside
the image and named, never into the new image under the name (tested with a writer that holds the image open through
a save); any replace of the name or write into the new image after the final check, which no check here sees; and,
in the final check's last instant, a write in place that keeps the size and that the file's times do not show (a
coarse clock, or times set back where none other is kept; above). The checks do not lock the image, so an image
changed in place (`add`, `mkdir`) counts on one writer at a time.

These tests of the save over an image's own file, and of the `--force` of `create`, `clean` and `session`, run with
the hold of this snapshot lifted, so the route stays tested as the code holds it. The review's two faults (above) are
not among them and are not fixed in this snapshot. For the hold itself it checks that every write that would save
over an existing image (`add` and `mkdir` with and without `--write`; the `--force` of `create`, `clean` and
`session`; in Python a save over the image's own file by any of its names, over another image, a second name of the
image, a link, a link that leads nowhere or a folder, and `clean` and `session_copy` with `force=True`) is refused
through the Python calls, the command line and the tool run as a program, with the exact `refused` line and exit 1,
the image byte for byte as it was under its name with the same inode, and nothing beside it; that the review's two
cases, injected at the same steps, write nothing because the save never reaches them; and that reading, `check`,
`contents`, a session copy, a clean copy and a new image where nothing is still work, the image as it was.

For the boot block it checks that every disk made here, on every file system and size, has a boot code area of 0 and
no valid checksum; that a disk with boot code (a valid checksum, code without one, a valid checksum alone, a byte
at 1,023) is refused by every command and by the reader, writable or not, with its bytes unchanged and nothing made
beside it, also when its first bytes name no disk this tool reads; that `check` exits 0 on a data disk and 3 on boot code; that a session copy whose boot block the run
writes is caught by `check` and refused by `pull`; that `clean` gives a data disk with the same files, folders,
dates, protection bits, comments, volume, file system and size, leaves the original unchanged, and refuses to write
over it, a link, a hard link or an existing file; and that a save never writes boot code. Where amitools is
installed, disks given its own install boot blocks (the 1.x one and the 2.x and 3.x one) are refused and cleaned, and
amitools' validator calls the clean copy not bootable.

For the contents it checks that a disk of the game's own files passes and is cleaned whole; that a program beside a
save and a script is reported unexpected, left out of the clean copy and named in its output and its `--json`, and
carried across and named with `--keep-unexpected`; that a `.txt` script passes like a `.awdbg` one; that the three
exports and a segment's log and tables pass, and that a log without its segment line, a table with another header, a
short row, a first field that is no time or a row cut short do not; that a path with `..`, a dot name, a refused
character or a path over 127 characters is unexpected; that a save with a wrong header, length, checksum, character
or head values, or in a place the game keeps none, is unexpected; that a script with a NUL, a control byte, a lone CR,
a line over 255 characters or over 64 KiB is unexpected, and one at those limits passes; the exit codes of `contents`,
also on a disk with boot code, with `check`'s exits unchanged; that the original is only read; and that every rule is
the one in the game's source. It does not decode a whole save (only its head, its length and its checksum), parse a
script's steps, or check that a save's place is on the map.

The emulator behaviour above was read, not run: FS-UAE's from its documentation, Amiberry's and WinUAE's from the UAE
floppy and configuration code (the copy FS-UAE carries; Amiberry's own copy was not read). Not checked yet: the game
reading and writing such a floppy in a running emulator, Amiberry on the boot stick, and that a machine started with
this data floppy in DF0: goes on to start from its hard disk as usual. The boot code rule was read in the UAE code
and amitools; no boot code was started on Kickstart for it. The launchers named above do not yet call `check`, nor
`contents`. The content check was not run against floppies the game wrote on a real Amiga or on the boot stick. The
copy's fallback was not run on a file system that really makes no hard links (the errors were simulated), and nothing
here was tried on Windows.
