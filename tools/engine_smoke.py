#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Engine boot + map-load smoke in FS-UAE (CHIM-DEV3-MAPLOAD-CRASH-36).

Puts an engine binary into a FRESH copy of a finished image's boot disk and runs that copy in FS-UAE (68040, the
accelerated JIT preset by default) in a throwaway offline container: boot to the console, load a map with the music
on and play, check the music stream reads, `dbg music off`, load a second map, `dbg music on`, check it reads again.
The emulator dying, the game clock stopping or any step missing fails the smoke (exit 1).

Nothing of the image is changed: the boot disk is copied (sparse) into a scratch folder of a Docker volume, the world
disk is mounted read-only from the image, and the scratch folder is removed afterwards (also on failure).

Usage (paths inside VOLUME are relative to its root):
  engine_smoke.py --engine FILE --volume VOLUME --image-dir DIR --scratch DIR --roms HOST_DIR --out HOST_DIR
                  [--prof jit|interp] [--fast-mb 32] [--map seyda] [--tp "-21800 -12300"] [--play 10] [--repeat 3]
                  [--builder-image IMAGE] [--fsuae-image IMAGE] [--cpus 2] [--cpu-shares N] [--name NAME]
The builder image needs xdftool (amitools) at /opt/amiwind-tools/venv/bin/xdftool; the FS-UAE image (emulator side: PROBE below) needs fs-uae,
Xvfb, xdotool and ffmpeg. Images are used as present (--pull never); containers run with --network none.
Exit: 0 pass, 1 smoke failed, 2 setup failed. The last output line is "smoke-exit=N" and the line before it the result.
"""
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from boot_order import HDF_BOOT_PRIORITY

HERE = Path(__file__).resolve().parent
XDF = '/opt/amiwind-tools/venv/bin/xdftool'
IDE_CYLINDER_BYTES = 16 * 63 * 512      # an IDE port reads whole cylinders (IMAGE-IDE-CYLINDER-TAIL-59)
# The maintainer, 2026-10-27 17:24 +0200 / 2026-10-27 15:24 UTC:"WE RUN AT 32MB FAST BY DEFAULT FROM NOW ON" (the game's minimum)
DEFAULT_FAST_MB = 32
# Keys the smoke sets itself: an --emu-option (or a script's "emu KEY=VALUE" line) may not change the machine under test
# (memory, disks, ROM, CPU, the JIT profile, the monitor the stall check needs, the screenshot paths). One pattern for
# the Python side (EMU_MANAGED) and the probe's grep (@EMU_MANAGED@ in PROBE).
# Warp is one of them (17 November 2026, the maintainer's rule: warp is off for every performance and bench test): an
# extra option or a script line can never switch it on, so no smoke and no session is a warp run by accident; a session
# runner asks for it with WARP=1 (PROBE), and the run's result line then says so (WARP_MARK).
EMU_MANAGED_PATTERN = (r'amiga_model|cpu|fpu|uae_cpu_24bit_addressing|chip_memory|slow_memory|fast_memory|'
                       r'zorro_iii_memory|kickstart_file|hard_drive_.*|floppy_.*|joystick_port_.*|fullscreen|'
                       r'window_.*|console_debugger|screenshots_output_dir|base_dir|jit_compiler|uae_cpu_speed|'
                       r'warp_mode|uae_warp.*')
# What a warp run's result line ends with: its checks of the game's state hold, its times never do
WARP_MARK = ' [warp run: no timing verdict]'
# What FS-UAE 3.1.66 logs when it took deterministic=1 (od-fs/libamiga.cpp amiga_set_deterministic_mode): the proof
# judge.py emucheck and the probe's own check look for (@EMU_PROOF_DETERMINISTIC@ in JUDGE_PY and PROBE)
EMU_PROOF_LINE = 'libamiga enabling net play mode'

# The emulator side, written to OUT/probe.sh and run with sh inside the FS-UAE container.
PROBE = r'''#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Engine boot + map-load smoke, emulator side (tools/engine_smoke.py starts it in a throwaway offline FS-UAE container).
# Mounts: /w = the run's fresh boot-disk copy (play-boot.hdf), /img = the image folder (world disk, read-only),
# /roms = the maintainer's Kickstart folder (read-only), /out = this run's output folder.
# Env: WORLD (world disk file name in /img, may be empty), PROF jit|interp, KICK (Kickstart file name in /roms),
# FASTMB (Zorro III Fast RAM in MiB, default 32 = the game's minimum since 27 October 2026, the maintainer's order; 128 = a playtest's default),
# MAP1 (first map, default seyda), REPEAT (how many times the TP map change runs, default 3), AFTER (after it loads: a console command, or key:NAME, e.g. key:Return for a MiniWind), TP (second load as "dbg tp X Y", default Balmora), PLAY (seconds of play, 10).
# TP "same X Y": a one-area image; teleport inside MAP1 and stay in it (no second map). TP "view X Y Z": noclip and
# aw_view to a local point of MAP1; the client's view origin must arrive there (wide network coordinates).
# START enter: press Enter on a MiniWind startup screen and through its quick character pages instead of "map MAP1";
# with MAP1 any the map the image starts on is taken, whichever it is.
# Steps, each judged: boot to the remote-control console; load MAP1 with the music on and play; the music stream
# reads (aw_music_status reads=); dbg music off (no more reads, the game goes on); a second load (TP) with the music
# off; dbg music on (reads again). Any emulator exit, stall or missing step fails. Last line: "smoke RESULT ...".
R=/out; mkdir -p $R/logs $R/shots $R/home $R/awctl
PROF=${PROF:-jit}; MAP1=${MAP1:-seyda}; TP=${TP:--21800 -12300}; PLAY=${PLAY:-10}; REPEAT=${REPEAT:-3}; KICK=${KICK:-kickstart-3.1-a1200.rom}; FASTMB=${FASTMB:-32}
N=$((60 + $(od -An -N1 -tu1 /dev/urandom)))
cat > $R/smoke.fs-uae <<CFG
[config]
amiga_model = A1200
cpu = 68040-NOMMU
fpu = 68040
uae_cpu_24bit_addressing = false
chip_memory = 2048
slow_memory = 0
fast_memory = 0
zorro_iii_memory = $((FASTMB * 1024))
kickstart_file = /roms/$KICK
hard_drive_0 = /w/play-boot.hdf
hard_drive_0_type = hdf
hard_drive_0_controller = ide0
hard_drive_0_priority = @HDF_BOOT_PRIORITY@
joystick_port_1 = none
floppy_drive_volume = 0
fullscreen = 0
window_width = 800
window_height = 600
initial_input_grab = 0
automatic_input_grab = 0
console_debugger = 1
modifier_key = key_lalt
screenshots_output_dir = $R/shots
base_dir = $R/home
CFG
# REMOTE=0 (--remote off, experiment E2 of CHIM-SEYDA-BALMORA-LOAD-HANG-43): no remote-console folder (AWCTL) at all,
# as in a player's game; the route then runs from the play copy's autoexec and is judged by screenshots
[ "${REMOTE:-1}" = 0 ] || printf 'hard_drive_2 = %s\nhard_drive_2_label = AWCTL\nhard_drive_2_priority = -128\n' "$R/awctl" >> $R/smoke.fs-uae
if [ -n "${WORLD:-}" ]; then
  printf 'hard_drive_1 = /img/%s\nhard_drive_1_type = hdf\nhard_drive_1_read_only = 1\nhard_drive_1_controller = ide1\n' "$WORLD" >> $R/smoke.fs-uae
fi
K=1
if [ "$PROF" = interp ]; then printf 'jit_compiler = 0\nuae_cpu_speed = max\n' >> $R/smoke.fs-uae; K=3
else printf 'jit_compiler = 1\nuae_cpu_speed = max\n' >> $R/smoke.fs-uae; fi
# ILLEGAL=1: FS-UAE logs the 68k PC of every access to unmapped memory (use with PROF interp; JOB_PREAMBLE 53)
[ "${ILLEGAL:-0}" = 1 ] && printf 'uae_log_illegal_mem = 1\n' >> $R/smoke.fs-uae
# "emu KEY=VALUE" lines of a session script (SCRIPT below) are extra emulator lines too, as --emu-option, so a scripted
# session asks for them itself and the tool that runs it need not know them (the load stall's way out: deterministic=1
# runs the directory drives on the emulator thread, CHIM-SEYDA-BALMORA-LOAD-HANG-43). Taken only when the run brought no
# emu-options.txt; checked in the start-up log like the others (emucheck). A malformed line, or a key the smoke sets
# itself (the machine under test), ends the run before the emulator starts.
if [ ! -s $R/emu-options.txt ] && [ -s $R/script.txt ] && grep -q '^emu ' $R/script.txt; then
  sed -n 's/^emu  *//p' $R/script.txt | sed 's/ *= */=/' > $R/emu-script.txt
  bad=$(grep -v -E '^[a-z][a-z0-9_]*=[A-Za-z0-9_.:/+-]+$' $R/emu-script.txt; cut -d= -f1 $R/emu-script.txt | grep -E '^(@EMU_MANAGED@)$')
  if [ -n "$bad" ]; then : > $R/finished; echo "$(date -u +%T) smoke RESULT FAIL the script's emu line is malformed or names a key the smoke sets itself: $(echo $bad)" | tee -a $R/logs/steps.log; exit 0; fi
  sed 's/=/ = /' $R/emu-script.txt > $R/emu-options.txt
fi
# deterministic = 1 for every run that does not name it itself (decided 22 November 2026, CHIM-SEYDA-BALMORA-LOAD-HANG-43,
# LOAD-HANG-INVESTIGATE-66): the remote-console folder's requests then complete on the emulator thread, so the lost wake
# that stopped about one test load in a hundred cannot occur (test loads so far: 80 with it and 0 stops, 76 without it and
# 2 stops). A measurement keeps the emulator's own mode with "deterministic = 0" (an emu line, or the run's own options):
# that is the emulator's default, so the line is dropped here, with nothing to add and nothing to prove.
grep -q '^deterministic = ' $R/emu-options.txt 2>/dev/null || printf 'deterministic = 1\n' >> $R/emu-options.txt
sed -i '/^deterministic = 0$/d' $R/emu-options.txt
# --emu-option KEY=VALUE (experiment E3: e.g. deterministic=1): extra emulator lines, checked in the start-up log
[ -s $R/emu-options.txt ] && cat $R/emu-options.txt >> $R/smoke.fs-uae
# WARP=1 (a session runner's warp switch, 17 November 2026): FS-UAE warp mode, the config's last line (no option can
# take it back). Warp runs the emulated machine without frame pacing or sound: the run's checks of the game's state
# hold, its times, frame rates, audio and music never do, and its result line says so (@WARP_MARK@). WARPLIMIT=N (with
# WARP=1, digits only): at most N emulated frames a second (FS-UAE's warp limit; 50 is a PAL machine's own pace), so each
# emulated frame keeps 1/N s of the host for the processor; without it warp leaves the processor almost no time per
# frame and the game's frames take seconds of its own clock (EMU-WARP-STARVES-GAME-CPU-67).
WM=; if [ "${WARP:-0}" = 1 ]; then printf 'warp_mode = 1\n' >> $R/smoke.fs-uae; WM='@WARP_MARK@'; case "${WARPLIMIT:-}" in ''|*[!0-9]*) ;; *) printf 'uae_warp_limit = %s\n' "$WARPLIMIT" >> $R/smoke.fs-uae;; esac; fi
export HOME=$R/home DISPLAY=:$N LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe SDL_AUDIODRIVER=dummy
Xvfb :$N -screen 0 1024x768x24 -nolisten tcp > $R/logs/xvfb.log 2>&1 &
XP=$!; sleep 2
# FS-UAE on a pseudo-terminal with its monitor (console_debugger) fed from a FIFO: a stalled load is examined in
# place (stall.py, CHIM-SEYDA-BALMORA-LOAD-HANG-43). Without script(1) it runs as before, without the monitor.
rm -f $R/dbg.in; mkfifo $R/dbg.in
if command -v script >/dev/null; then (exec 7<>$R/dbg.in; exec script -qfc "fs-uae --stdout $R/smoke.fs-uae" $R/logs/fsuae.log <&7 >/dev/null 2>&1) &
else fs-uae $R/smoke.fs-uae > $R/logs/fsuae.log 2>&1 & fi
FP=$!
log(){ echo "$(date -u +%T) $*" | tee -a $R/logs/steps.log; }
alive(){ kill -0 $FP 2>/dev/null; }
win(){ xdotool search --name "FS-UAE" 2>/dev/null | head -1; }
con(){ W=$(win); xdotool windowfocus --sync $W 2>/dev/null; xdotool key --clearmodifiers F10; sleep 1
  xdotool type --clearmodifiers --delay 40 -- "$1"; sleep 0.3; xdotool key --clearmodifiers Return; }
key(){ W=$(win); xdotool windowfocus --sync $W 2>/dev/null; xdotool key --clearmodifiers "$1"; }
# xdo ARGS: raw xdotool steps in the emulator window (mouse buttons, held qualifiers), e.g.
# "keydown Super_L mousedown 1 mousemove_relative 0 120 mouseup 1 keyup Super_L"
xdo(){ W=$(win); xdotool windowfocus --sync $W 2>/dev/null; xdotool $1; }
# rc TEXT: one remote-control command. The game takes the previous one first; one it has not taken in RC_WAIT
# seconds (60, a loaded host's margin) means the game stopped answering: examined as a stall (SMOKE-MUSIC-REREAD-
# FLAKY-57: gates 5037, 5044, 5092 and 5093 had the game stop writing its state and taking commands a few seconds after
# a load, and the next check, the music's, failed with a misleading message).
rc(){ i=0; while [ -e $R/awctl/cmd.txt ] && [ $i -lt $((${RC_WAIT:-60}*2*K)) ]; do sleep 0.5; i=$((i+1)); done
  [ -e $R/awctl/cmd.txt ] && stall "the game stopped taking commands: '$(cat $R/awctl/cmd.txt)' not taken in ${RC_WAIT:-60} s, before '$1' (state last written $(date -u -r $R/awctl/state.txt +%T 2>/dev/null), map $(st map))"
  printf '%s\n' "$1" > $R/awctl/cmd.txt.tmp && mv $R/awctl/cmd.txt.tmp $R/awctl/cmd.txt; log "cmd $1"; }
# status: a fresh aw_music_status answer's reads= value: waits (up to 30 s) for a NEW status line, never takes the
# previous one (a loaded host answers late); empty when no new line came
status(){ n0=$(grep -c 'reads=' $R/awctl/console.log 2>/dev/null); rc "aw_music_status" >/dev/null; s=0   # log() tees: keep its line out of the value
  while [ $s -lt $((30*K)) ]; do [ "$(grep -c 'reads=' $R/awctl/console.log 2>/dev/null)" -gt "${n0:-0}" ] && { reads; return 0; }
    sleep 1; s=$((s+1)); done; }
# advance FROM: fresh status answers until reads pass FROM, over a window of MUSIC_WAIT seconds (45: a loaded host);
# the last value (or empty) when they never did. Strict: the stream must read on; only the waiting is longer.
advance(){ until_t=$(( $(date +%s) + ${MUSIC_WAIT:-45}*K )); v=
  while [ $(date +%s) -lt $until_t ]; do v=$(status); [ -n "$v" ] && [ "$v" -gt "${1:-0}" ] && break; sleep $((2*K)); done
  echo "$v"; }
shot(){ ffmpeg -loglevel error -y -f x11grab -draw_mouse 0 -video_size 1024x768 -i :$N -frames:v 1 $R/shots/$1.png 2>/dev/null; }
# rec NAME / recstop: an H.264 clip of the screen (shots/NAME.mp4, RECFPS frames a second, RECCRF quality; no
# audio: the emulator's sound goes to the dummy driver) while the script goes on; finish stops it.
# SESSION-CLIP-UNPLAYABLE-ON-STALL-67: the clip is a fragmented MP4 with a keyframe every second (-g = the frame rate), so a
# recording cut off by a stall or by the container going plays up to the cut (a file made for fast start gets its index
# only on a clean stop: "moov atom not found"); recstop asks ffmpeg to end, waits up to 5 s, and only then ends it hard.
RP=
rec(){ [ -z "$RP" ] || recstop; ffmpeg -loglevel error -y -f x11grab -draw_mouse 0 -framerate ${RECFPS:-15} -video_size 1024x768 -i :$N \
  -c:v libx264 -preset veryfast -crf ${RECCRF:-30} -g ${RECFPS:-15} -pix_fmt yuv420p -flush_packets 1 -movflags +frag_keyframe+empty_moov+default_base_moof $R/shots/$1.mp4 < /dev/null > $R/logs/rec-$1.log 2>&1 &
  RP=$!; log "rec $1"; }
recstop(){ [ -n "$RP" ] || return 0; kill -INT $RP 2>/dev/null; w=0
  while [ $w -lt 25 ] && kill -0 $RP 2>/dev/null; do sleep 0.2; w=$((w+1)); done
  kill -0 $RP 2>/dev/null && { kill -KILL $RP 2>/dev/null; log "rec did not end in 5 s: ended hard"; }
  wait $RP 2>/dev/null; RP=; log "rec stopped"; }
# st KEY: one value of the game's state file. The game rewrites the file in place, so a read can catch it half
# written (gate 1907: "realtime 62.10 -> " empty). Only a copy that ends with its "end" line counts; else read again
# (up to 20 times, 0.2 s apart) before giving up with an empty value.
st(){ i=0; while [ $i -lt ${STATE_TRIES:-20} ]; do cp $R/awctl/state.txt $R/state.read 2>/dev/null
    if [ "$(tail -n 1 $R/state.read 2>/dev/null)" = end ]; then
      awk -v k="$1" '$1==k{$1="";sub(/^ /,"");print}' $R/state.read; return 0; fi
    sleep 0.2; i=$((i+1)); done; }
reads(){ grep -o 'reads=[0-9]*' $R/awctl/console.log 2>/dev/null | tail -1 | cut -d= -f2; }
# The engine's efrag safety net keeps the game running; a smoke still fails when it was used (CHIM-FRAME-EDGE-EFRAG-CRASH-36).
# From 32 MB of Fast RAM no CHIM chunk may wait for room in the zone (CHIM-ZONE-BUDGET-33: 0 in Seyda Neen, Balmora and
# Vivec at 32 MB since v0.0.51; at 16 MB the retries are the known cost). ZONEFULL=allow (--allow-zone-full) only counts.
zonefull(){ grep -c "CHIM: .*zone full" $R/awctl/console.log 2>/dev/null; }
# BALMORA-LF5-CACHE-32MB-73: from 32 MB of Fast RAM the game heap is at least 13 MiB (aw_heapsize.h AW_HEAP_FLOOR_MB) and
# no map leaves the Hunk under its 2 MiB gap safety (zone.c: "hunk-gap safety below 2 MiB"). v0.0.73-dev5 started with
# 11 MiB and printed that warning 36 times in its smoke, which passed; dev6's then failed a Balmora load (LF5). Both
# decide the run from 32 MB, no allow switch: heapsize is the first console "Heap ... / BYTES" total, hunkgap the count.
heapsize(){ awk '/^Heap /{for(i=1;i<NF;i++) if($i=="/"){v=$(i+1); sub(/,$/,"",v); print v; exit}}' $R/awctl/console.log 2>/dev/null; }
hunkgap(){ grep -c 'hunk-gap safety below 2 MiB' $R/awctl/console.log 2>/dev/null; }
# ENGINE-REGRESSION-GUARDS-67: the engine's known failure lines fail a run wherever they show in its console: an entity
# update that overflowed the client's message (the old "packet overflow", the fixed engine's "Message overflow caught"),
# a frame update the client dropped or could not read ("Frame update dropped", "Illegible server message"), and any
# Host_Error (the game ended), and the message buffer's own overflow line (SZ_GetSpace, printed with developer 1 since
# the fix; before it, the line of the bad message). ENGERR=allow (--allow-engine-errors) only counts them, for a run
# that shows one on purpose.
# SMOKE-FORCED-ERROR-LINES-FAIL-RUN-74: a test aid's forced error (dbg loadfail, dbg hosterror, dbg mempurge test) prints
# its Host_Error line as well, and the state file counts it apart (errors_forced); the AW-RECOVER rule in finish (the
# test aids' errors never fail a run) held for the counts but not for these lines, so every session of a test aid
# failed here. When the state file counts no error of the run's own (errors 0) and at least one forced, the Host_Error
# lines are the test aids' and are left out; with an error of its own, or no state read, they count as before, and
# every other line always does.
ENGERR_RE='packet overflow|Message overflow|Frame update dropped|Illegible server message|Host_Error|SZ_GetSpace'
ENGERR_AID_RE='packet overflow|Message overflow|Frame update dropped|Illegible server message|SZ_GetSpace'
engerr_re(){ ef=$(st errors_forced); ee=$(st errors)
  case "$ef" in ''|*[!0-9]*) ef=0;; esac; case "$ee" in ''|*[!0-9]*) ee=1;; esac
  if [ "$ee" -eq 0 ] && [ "$ef" -gt 0 ]; then echo "$ENGERR_AID_RE"; else echo "$ENGERR_RE"; fi; }
engerr(){ grep -E -m 1 "$(engerr_re)" $R/awctl/console.log 2>/dev/null | cut -c1-160; }
engerrs(){ grep -c -E "$(engerr_re)" $R/awctl/console.log 2>/dev/null; }
# netover: the first dbg netstat reading in the console (aw_netstat, NET-VIVEC-ENTITY-PACKET-OVERFLOW-66; the smoke reads
# it at each of its stops, a script with "cmd aw_netstat") whose fullest frame since the map started wanted more bytes
# than the game's own connection carries (the ceiling its line names), or that counts a frame update not sent; empty
# when every reading is clean or none was taken. Judged with the engine error lines (ENGERR=allow only logs it).
# SMOKE-NETSTAT-READING-NEVER-READ-71 (v0.0.71): the engine's reading since v0.0.67-dev3 is "Method ... receive buffer
# N ...", "Last frame on MAP: ..." and "Since then: ... the fullest frame N bytes ...; N frame messages not sent"
# (sv_main.c SV_NetStat_f); judged the same way: a frame message not sent, or the fullest frame over the receive
# buffer. The first engine's lines ("Frame update on", "Since the map started") are still read.
netover(){ awk '/^Frame update on /{c=""; m=$4; sub(/:$/,"",m); if (match($0,/own connection up to [0-9]+/)) c=substr($0,RSTART+21,RLENGTH-21)}
  /^Since the map started: /{w=""; d=""; if (match($0,/the fullest wanted [0-9]+/)) w=substr($0,RSTART+19,RLENGTH-19)
    if (match($0,/; [0-9]+ frame updates not sent/)) {d=substr($0,RSTART+2,RLENGTH-2); sub(/ .*/,"",d)}
    if (d+0>0 || (c!="" && w+0>c+0)) {printf "%s: the fullest frame wanted %s bytes against the ceiling %s, %s frame updates not sent\n", m, w, c, d; exit}}
  /^Method /{b=""; if (match($0,/receive buffer [0-9]+/)) b=substr($0,RSTART+15,RLENGTH-15)}
  /^Last frame on /{m=$4; sub(/:$/,"",m)}
  /^Since then: /{w=""; d=""; if (match($0,/the fullest frame [0-9]+/)) w=substr($0,RSTART+18,RLENGTH-18)
    if (match($0,/; [0-9]+ frame messages not sent/)) {d=substr($0,RSTART+2,RLENGTH-2); sub(/ .*/,"",d)}
    if (d+0>0 || (b!="" && w+0>b+0)) {printf "%s: the fullest frame %s bytes against the receive buffer %s, %s frame messages not sent\n", m, w, b, d; exit}}' \
  $R/awctl/console.log 2>/dev/null; }
# finish RESULT: the first result stands; a finish reached inside $( ) (rc in status/advance) ends only that subshell,
# so the outer script's own finish afterwards must not write a second result over it
# SMOKE-INPLAY-UNSAMPLED-63: every stop is examined (stall.py) before the run ends and before any retry, whichever
# check stopped it; a stop that went through stall() already was examined there ($R/examined).
# SMOKE-IDE-TRACE-LOG-63: the emulator package logs every IDE transfer (compiled in, about a million lines a run);
# the kept logs drop those lines unless IDETRACE=1 (--ide-trace), and say how many went.
idetrim(){ [ "${IDETRACE:-0}" = 1 ] && return 0; for f in "$@"; do [ -f "$f" ] || continue
    n=$(grep -c -E '^IDE[0-9]* ' "$f" 2>/dev/null); grep -v -E '^IDE[0-9]* ' "$f" > "$f.trim" 2>/dev/null; mv "$f.trim" "$f"
    log "ide trace: ${n:-0} lines left out of $(basename $f) (--ide-trace keeps them)"; done; }
finish(){ [ -e $R/finished ] && exit 0; : > $R/finished
  recstop   # first: the examination below can take long, and a clip must be closed before anything can take the container
  case "$1" in FAIL*) [ -e $R/examined ] || ! alive || { : > $R/examined
      log "examined at the stop: $( (python3 $R/stall.py 5 || echo 'STALL unknown: stall check could not run') 2>>$R/logs/stall-errors.txt | tail -n 1)"; };; esac
  [ "${REMOTE:-1}" = 0 ] || case "$1" in PASS*) b=$(st efrags_bad); [ -n "$b" ] && [ "$b" != 0 ] && set -- "FAIL efrag safety net used $b times (console: Efrag safety net)"
    # AW-RECOVER (docs/LOAD_ERRORS.md): the game stays in play after an error, but a run with one fails so the cause
    # is fixed; the test aids' forced errors (errors_forced) never fail it
    e=$(st errors); [ -n "$e" ] && [ "$e" != 0 ] && set -- "FAIL an error in play was recovered $e times; the game stayed in play (console: Recovery, Error in play, Load failed)"
    d=$(st net_dropped); [ -n "$d" ] && [ "$d" != 0 ] && set -- "FAIL a frame message was dropped $d times (console: Message overflow caught, Frame update dropped)"
    z=$(zonefull); [ "${z:-0}" -gt 0 ] && [ "$FASTMB" -ge 32 ] && [ "${ZONEFULL:-fail}" != allow ] && case "$1" in PASS*)
      if grep -q 'CHIM cache off (skipped for this start)' $R/awctl/console.log 2>/dev/null; then
        set -- "FAIL CHIM zone full $z times at $FASTMB MB of Fast RAM, with the CHIM cache skipped for this start by a key the smoke sent onto the startup logo (SMOKE-M-KEY-SKIPS-CHIM-CACHE-57)"
      else set -- "FAIL CHIM zone full $z times at $FASTMB MB of Fast RAM (none allowed from 32 MB: CHIM-ZONE-BUDGET-33)"; fi;; esac
    [ "$FASTMB" -ge 32 ] && case "$1" in PASS*) hs=$(heapsize); hg=$(hunkgap)
      if [ -n "$hs" ] && [ "$hs" -lt 13631488 ]; then
        set -- "FAIL game heap $hs bytes ($((hs/1048576)) MiB) at $FASTMB MB of Fast RAM, under the 13 MiB the 32 MiB minimum keeps (BALMORA-LF5-CACHE-32MB-73)"
      elif [ "${hg:-0}" -gt 0 ]; then
        set -- "FAIL hunk-gap safety under 2 MiB $hg times at $FASTMB MB of Fast RAM (console: hunk-gap safety below 2 MiB; BALMORA-LF5-CACHE-32MB-73)"; fi;; esac
    [ "$(st screen)" = game ] || set -- "FAIL the run ended outside play: screen $(st screen) (map $(st map))";; esac
  [ "${REMOTE:-1}" = 0 ] || [ "${ENGERR:-fail}" = allow ] || case "$1" in PASS*) e=$(engerr)
    [ -n "$e" ] && set -- "FAIL $(engerrs) engine error lines in the console (ENGINE-REGRESSION-GUARDS-67), the first: $e";; esac
  [ "${REMOTE:-1}" = 0 ] || [ "${ENGERR:-fail}" = allow ] || case "$1" in PASS*) e=$(netover)
    [ -n "$e" ] && set -- "FAIL dbg netstat in $e (ENGINE-REGRESSION-GUARDS-67)";; esac
  recstop; cp $R/home/Cache/Logs/fs-uae.log.txt $R/logs/fs-uae.log.txt 2>/dev/null
  grep -E "Caught illegal|Fault address|Suspicious" $R/logs/fs-uae.log.txt 2>/dev/null | tail -12 > $R/logs/emulator-faults.txt
  cp $R/awctl/console.log $R/logs/console.log 2>/dev/null; alive && shot final
  kill $FP 2>/dev/null; sleep 2; kill $XP 2>/dev/null; idetrim $R/logs/fs-uae.log.txt $R/logs/fsuae.log
  rm -f $R/home/Cache/Logs/fs-uae.log.txt; log "smoke RESULT $1${WM:-}"; exit 0; }
# emucheck: every --emu-option line must show in the emulator's start-up log (judge.py emucheck), else the run fails:
# a count with an option the emulator never took would prove nothing
emucheck(){ [ -s $R/emu-options.txt ] || return 0
  if [ -f $R/judge.py ]; then v=$(python3 $R/judge.py emucheck $R/emu-options.txt $R/home/Cache/Logs/fs-uae.log.txt $R/logs/fsuae.log 2>&1 | tail -n 1)
  else v=$(emucheck_sh); fi; log "$v"
  case "$v" in "EMUOPT ok"*) ;; *) finish "FAIL the emulator did not take its extra options: ${v#EMUOPT }";; esac; }
# the same check without judge.py (a session tool that writes probe.sh and stall.py alone, and takes its emulator lines
# from the script's emu lines); the proof line of deterministic=1 is the one judge.py knows
emucheck_sh(){ m=; while IFS= read -r l; do k=${l%% = *}; v=${l#* = }
    if [ "$k" = deterministic ] && [ "$v" = 1 ]; then p='@EMU_PROOF_DETERMINISTIC@'; else p="^$k *= *$v *\$"; fi
    grep -q -E -- "$p" $R/home/Cache/Logs/fs-uae.log.txt $R/logs/fsuae.log 2>/dev/null || m="$m $k=$v"
  done < $R/emu-options.txt
  if [ -n "$m" ]; then echo "EMUOPT missing$m (not in the emulator log)"
  else echo "EMUOPT ok $(sed 's/ = /=/' $R/emu-options.txt | tr '\n' ' ')taken (emulator log)"; fi; }
# play S: S seconds of game time; the emulator must stay up and the game clock must move. A window open (screen not
# "game": inventory, journal, rest, dialogue, ...) whose realtime stood still while the engine's ticks moved is long
# work inside one frame, not a stall (LOAD-STALL-SESSIONS-59); with neither moving it is a stall as before.
# SESSION-STALL-EMPTY-STATE-READ-67: st gives an empty value when the state file (rewritten in place) stayed half written
# for all its tries; an empty reading is no verdict. stre KEY reads again (EMPTY_RETRIES rounds of 1 s, 10) until it has a value.
stre(){ v=$(st $1); e=0; while [ -z "$v" ] && [ $e -lt ${EMPTY_RETRIES:-10} ]; do sleep 1; e=$((e+1)); v=$(st $1); done; echo "$v"; }
play(){ r1=$(stre realtime); t1=$(stre ticks); s=0
  while [ $s -lt $(($1*K)) ]; do alive || finish "FAIL emulator exited during $2 (map $(st map))"; sleep 1; s=$((s+1)); done
  r2=$(stre realtime); t2=$(stre ticks); w=$(st screen)
  # SESSION-STALL-AFTER-LONG-FRAME-62: neither realtime nor ticks moved over the wait. The game writes its state file
  # between frames and on the long-work heartbeat only, so one frame of several seconds without a heartbeat (file
  # reads for a script command, a long console print) reads the same as a dead game over a short wait: a session was
  # called stalled 1 s into such a frame. STALL_GRACE seconds (30) for either to move before any verdict; when one
  # does, the frame is logged and the checks below judge the new reading.
  if [ "$t1" = "$t2" ] && { [ -z "$r2" ] || [ "$r1" = "$r2" ]; }; then r3=; t3=; g=0
    while [ $g -lt $((${STALL_GRACE:-30}*K)) ]; do alive || finish "FAIL emulator exited during $2 (map $(st map))"
      sleep 1; g=$((g+1)); r3=$(st realtime); t3=$(st ticks)
      [ -n "$r3" ] && { [ "$r3" != "$r1" ] || [ "$t3" != "$t1" ]; } && break; done
    [ -n "$r3" ] && { [ "$r3" != "$r1" ] || [ "$t3" != "$t1" ]; } && { log "long frame during $2: realtime $r1 and ticks $t1 stood for $1 s and $g s more, then went on (realtime $r3, ticks $t3)"; r2=$r3; t2=$t3; w=$(st screen); }; fi
  [ -n "$r2" ] && [ "$r1" = "$r2" ] && [ -n "$t2" ] && [ "$t1" != "$t2" ] && [ -n "$w" ] && [ "$w" != game ] &&
    { log "window $w during $2: realtime $r1 -> $r2, ticks $t1 -> $t2 (the engine runs)"; return 0; }
  # ARRIVAL-LONG-FRAME-DEV6-59: realtime standing on the game screen while the ticks move is long work inside one
  # frame (the engine's busy heartbeat), not a disk stall: it gets BUSY_GRACE seconds (60) for the frame to end and is
  # named "long frame (busy)"; a stop with the ticks standing too goes on to the stall examination below as before
  if [ -n "$r2" ] && [ "$r1" = "$r2" ] && [ -n "$t2" ] && [ "$t1" != "$t2" ]; then g=0
    while [ $g -lt $((${BUSY_GRACE:-60}*K)) ] && [ "$(st realtime)" = "$r1" ]; do alive || finish "FAIL emulator exited during a long frame in $2"; sleep 1; g=$((g+1)); done
    r2=$(st realtime)
    [ -n "$r2" ] && [ "$r2" != "$r1" ] && { log "long frame (busy) during $2: realtime stood at $r1 for $1 s and $g s more while the engine ran (ticks $t1 -> $t2)"; return 0; }
    finish "FAIL long frame (busy) during $2: realtime stood at $r1 for $1 s and ${BUSY_GRACE:-60} s more while the engine ran (ticks $t1 -> $t2), not a disk stall"; fi
  # still no realtime reading after the re-reads, but the ticks moved: the engine runs; the empty value is not a stall
  [ -z "$r2" ] && [ -n "$t2" ] && [ "$t1" != "$t2" ] && { log "no realtime reading during $2 (state file unreadable), ticks $t1 -> $t2: the engine runs"; return 0; }
  [ -n "$r2" ] && [ "$r1" != "$r2" ] || finish "FAIL game stalled during $2 (realtime $r1 -> $r2)"; }
# inplay WHAT: the map is in play, not only loaded under a menu (SMOKE-PASSES-WITHOUT-MAP-36): the client has its
# world (signon 4, world leaves) and the screen is the game. An engine without these state lines fails.
# SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76: the wait is no longer a fixed 30 s after the server's map. In the v0.0.76-dev2
# main quest sessions (four run side by side) one client signon took 37 s, 33 s of it one frame of disk reads
# (its loading bar 44.3 s; the three others were in play 23 to 25 s after the map command), and the fixed 30 s ran out
# while that load still moved: the stop's own reading was already in play. Now the wait goes on while the load moves:
# a change of the state file's signon or world leaves, or of its ticks while the client's load is not finished (signon
# not 4 or no world yet: inside a load's long frame the busy heartbeat moves the ticks, aw_remote.c AW_RemoteBusy; once
# the world is in, the ticks are only the game's own frames, a map under a menu, and no longer count).
# INPLAY_WAIT seconds (30) in which none of it moves end the wait, as the fixed window did for a load that stands
# still. INPLAY_CEILING seconds (150) end it in any case: the smoke's own load limit (loaded() gives the server 150 s,
# the route's frozen-clock judge FROZEN 150 s), about five times the longest in-play wait measured (about 30 s after
# the server's map, that session's). The 30 s of standing still are more than that load's longest stretch without a
# move of its loading bar (22.6 s) and of its heartbeat (8.6 s, the mixer's longest gap in the long frame). An extended
# wait is logged (how long, what moved), and the stop's line says how the wait ended. The stop is examined (stall,
# SMOKE-INPLAY-UNSAMPLED-63); when the state read after the examination has the map in play, the stop was the load's
# end meeting the wait's end, not a stall: logged, and the run goes on (an emulator disk stall never passes so).
inplay_now(){ [ "$(st screen)" = game ] && [ "$(st signon)" = 4 ] && [ "$(st world_leafs)" -gt 0 ] 2>/dev/null; }
# inplay_load: the reading whose change is a move of the load ("TICKS SIGNON LEAVES", the ticks "-" once the world is
# in); nothing when the state file gave no ticks or signon (no reading: neither a move nor a reason to wait longer)
inplay_load(){ set -- "$(st ticks)" "$(st signon)" "$(st world_leafs)"; [ -n "$1" ] && [ -n "$2" ] || return 0
  if [ "$2" = 4 ] && [ "${3:-0}" -gt 0 ] 2>/dev/null; then echo "- $2 $3"; else echo "$1 $2 ${3:-0}"; fi; }
inplay_moved(){ echo "ticks ${ipt:-?} -> $(st ticks), signon ${ipg:-?} -> $(st signon), world leaves ${ipf:-?} -> $(st world_leafs)"; }
inplay(){ ips=0; ipq=0; ipm=; ipt=$(st ticks); ipg=$(st signon); ipf=$(st world_leafs); ipl=$(inplay_load)
  ipw=$((${INPLAY_WAIT:-30}*K)); ipc=$((${INPLAY_CEILING:-150}*K))
  while :; do alive || finish "FAIL emulator exited before $1 was in play"
    inplay_now && { [ $ips -gt $ipw ] && log "in-play wait extended: $1 in play after $ips s, $((ips-ipw)) s past the window of $ipw s, while the load moved ($(inplay_moved))"
      log "in play: $1 (map $(st map), $(st world_leafs) leaves, local $(st local))"; return 0; }
    [ $ipq -lt $ipw ] && [ $ips -lt $ipc ] || break
    sleep 1; ips=$((ips+1)); ipq=$((ipq+1))
    ipv=$(inplay_load); [ -n "$ipv" ] && [ "$ipv" != "$ipl" ] && { ipl=$ipv; ipq=0; ipm=$ips; }
  done
  if [ $ipq -ge $ipw ]; then ipy="the load stood still for $ipw s ($ips s of waiting)"
  else ipy="the wait reached its ceiling of $ipc s while the load moved (the last move $((ips-${ipm:-0})) s before)"; fi
  [ $ips -gt $ipw ] && log "in-play wait extended: $1 not in play after $ips s, $((ips-ipw)) s past the window of $ipw s; the load moved ($(inplay_moved)), the last move at ${ipm:-0} s"
  # SMOKE-INPLAY-UNSAMPLED-63: examined like a load that never finished (gate 9950's stop was not sampled)
  stall "$1 is not in play: screen $(st screen), signon $(st signon), world leaves $(st world_leafs) (map $(st map)); $ipy" inplay; }
# stall: a load that does not finish is examined with the FS-UAE monitor (stall.py): an emulator disk stall (the
# processor idle, the game's file request taken by a handler and never answered, CHIM-SEYDA-BALMORA-LOAD-HANG-43)
# is named as such; the launcher retries such a run once on a fresh play copy.
# stall.py's stderr (a traceback when the examination fails) is kept in logs/stall-errors.txt, never dropped: the repeat4
# examination of 15 November 2026 failed after its break-in and nothing said why (STALL-PROBE-PROMPT-LOG-LINE-66)
# stall WHAT inplay (inplay's stop, SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76): when the state read after the examination has
# the map in play (screen game, signon 4, world leaves), the load ended as the wait ran out: no stall. It is logged and
# stall returns; the examined mark goes, so a later stop is examined again. An emulator disk stall is never passed so
# (the game stopped in a file call; its state file can still hold its last reading). With the live feed the tile showed
# the examination as stalled; the session's next step moves it on.
stall(){ : > $R/examined; S=$( (python3 $R/stall.py 5 || echo 'STALL unknown: stall check could not run') 2>>$R/logs/stall-errors.txt | tail -n 1); log "$S"
  [ "${2:-}" = inplay ] && [ "${S#STALL emulator-disk}" = "$S" ] && inplay_now && { rm -f $R/examined
    log "in play at the examination: map $(st map), $(st world_leafs) leaves, local $(st local); the stop at the end of the in-play wait ($1) was the load ending as the wait ran out, not a stall"; return 0; }
  case "$S" in "STALL emulator-disk"*) finish "FAIL emulator disk stall (CHIM-SEYDA-BALMORA-LOAD-HANG-43) $1: ${S#STALL emulator-disk: }";;
    "STALL busy"*) finish "FAIL long frame (busy) $1: ${S#STALL busy: }";; esac
  finish "FAIL $1 ($S)"; }
# loaded SERVER: wait (max 150 s) for the map to run
loaded(){ s=0; while [ $s -lt $((150*K)) ]; do alive || finish "FAIL emulator exited loading $1";
  [ "$(st server)" = "$1" ] && return 0; sleep 1; s=$((s+1)); done; stall "$1 did not load (server $(st server))"; }
t0=$(date +%s)
sleep $((9*K))
# ROUTE-OFF-BEGIN
# REMOTE=0 (experiment E2, CHIM-SEYDA-BALMORA-LOAD-HANG-43): no remote console, nothing typed. The play copy's
# autoexec turns the debug HUD on and runs the route itself (map MAP1, then dbg tp TP and map MAP1 in turn, a fixed
# number of frames apart). A screenshot every SHOTEVERY s for ROUTESECS s; each is kept with its SHA-256 in
# frames.txt. The HUD clock and frame counter change every few seconds in play, so the same picture for FROZEN s
# (150, the smoke's own load limit) is a frozen clock: a stop, examined like any other (stall.py) and failed.
if [ "${REMOTE:-1}" = 0 ]; then
  log "remote console off: the route runs from the play copy's autoexec; a screenshot every ${SHOTEVERY:-10} s for ${ROUTESECS:-600} s, a stop = the same picture for ${FROZEN:-150} s"
  : > $R/frames.txt; i=0; until_t=$(( $(date +%s) + ${ROUTESECS:-600}*K ))
  while [ $(date +%s) -lt $until_t ]; do alive || finish "FAIL emulator exited on the route, remote console off ($(( $(date +%s) - t0 )) s)"
    i=$((i+1)); f=$(printf 'route-%03d' $i); shot $f
    [ -s $R/shots/$f.png ] && echo "$(( $(date +%s) - t0 )) $(sha256sum $R/shots/$f.png | cut -c1-64) $f" >> $R/frames.txt
    [ $i = 1 ] && emucheck
    v=$(python3 $R/judge.py live $R/frames.txt ${FROZEN:-150} 2>&1 | tail -n 1)
    case "$v" in STOP*) stall "frozen clock on the route, remote console off: ${v#STOP }";; esac
    sleep $((${SHOTEVERY:-10}*K)); done
  v=$(python3 $R/judge.py final $R/frames.txt ${FROZEN:-150} 2>&1 | tail -n 1)
  case "$v" in PASS*) finish "PASS remote console off, route ${v#PASS }";; STOP*) stall "frozen clock on the route, remote console off: ${v#STOP }";;
    *) finish "FAIL remote console off, route ${v#* }";; esac
fi
# ROUTE-OFF-END
# BOOT-WAIT-BEGIN
# The loop waits for the state file to EXIST, not for its size: the game rewrites it in place twice a second
# (aw_remote.c write_state: fopen "w" empties it, its lines follow a frame or two later through the emulator's folder
# drive), so a size look can find it empty at any moment while the remote runs (GATE-SMOKE-NO-REMOTE-CONTROL-60);
# remote_up below judges what is in it.
n=0; while [ ! -e $R/awctl/state.txt ] && [ $n -lt $((${BOOT_WAIT:-120}*K)) ]; do
  # Escape first: the start-up logo takes every key, and its memory notice reads M as "not now" (the CHIM cache off
  # for this start): the m of "aw_remote" typed onto the logo failed gate smokes with the zone full
  # (SMOKE-M-KEY-SKIPS-CHIM-CACHE-57). Escape ends the logo before anything is typed.
  # PERSISTING 2026-11-03: on a busy host the game was still loading when that Escape came, the logo started after it
  # and the typed m still skipped the cache (gates 5916, 6201, 6202, 6222, 6262: "remote up after 21-22 s"). The play
  # copy's id1/autoexec.cfg already turns the remote on, so the smoke now only presses Escape while it waits, and types
  # "aw_remote 1" only as a late fallback, after 90 s, when any logo is long gone.
  # REGRESSION 2026-11-04 (gate 6418, a from-scratch build on all cores): the logo came after 90 s and the late
  # fallback's m skipped the cache again. No timing is safe, so the smoke types NOTHING before the game's own remote
  # answers: the play copy's id1/autoexec.cfg turns the remote on, and the remote's state file is the ready signal.
  # No key at all while waiting: gate 6810 showed that an Escape sent before the game runs lands in the AmigaDOS
  # window's start-up preflight ("Starting in 2 s...") as typed input and holds it there, so the game never starts.
  # BOOT_WAIT bounds the wait; no remote by then fails as "no remote control", never by typing onto the screen. 120 s,
  # from the measured boots (counted 25 December 2026): 1,609 gate smokes and 2,116 scripted sessions logged "boot:
  # remote up" within 51 s, 99.8 % of them within 30 s (that time includes the 6 s of Escapes below); 120 s is about
  # 2.3 times the slowest. It was 300 s, so a boot that never answers cost five minutes before it was named.
  alive || finish "FAIL emulator exited during boot ($(( $(date +%s) - t0 )) s)"
  # FS-UAE takes a Zorro III Fast RAM size only as a power of two (16, 32, 64, 128 MB and up): any other size it logs
  # and drops to none, the game's preflight then refuses to start, and the wait ran out with nothing said (a 48 MB
  # session, v0.0.74-dev7: 320 s). Named at once.
  grep -q 'Unsupported Zorro III fastmem size' $R/home/Cache/Logs/fs-uae.log.txt 2>/dev/null && finish "FAIL the emulator refused $FASTMB MB of Zorro III Fast RAM (FS-UAE takes a power of two: 16, 32, 64, 128 MB and up) and runs without Fast RAM, so the game does not start ($(( $(date +%s) - t0 )) s)"
  sleep $((2*K)); n=$((n+2*K)); done
# BOOT-WAIT-END
# The game runs now (its remote answers): Escape ends a start-up logo that is still up or comes later; Escape never
# answers the logo's memory notice (only M does), so it is safe at any time after this point.
# remote_up: the remote answers when a copy of its state file ends with the "end" line (as st() reads it). The game
# rewrites the file in place once per aw_remote_period (0.5 s by default, rounded up to its frame), and the file is
# empty for a frame or two of each rewrite. GATE-SMOKE-NO-REMOTE-CONTROL-60: the earlier check looked at the file's
# size 10 times 0.5 s apart, the same period as the rewrite, so once one look fell into the empty moment the next nine
# fell there too; gate and session smokes failed "no remote control" at 15, 20 and 22 s while the game ran (its state
# file read whole by a sampler in the same seconds, its main menu on screen). The looks here are 0.37 s apart, which
# is no multiple of the rewrite period, so consecutive looks fall at different points of it; 27 looks (about 10 s,
# two rewrites even at the slowest period, 5 s) before the remote is called absent, and then the failure says which
# side was silent: no state file at all, a state file never whole, or the emulator gone.
remote_up(){ REMOTE_LOOKS=0; REMOTE_NONE=0; REMOTE_EMPTY=0; REMOTE_PART=0
  while :; do REMOTE_LOOKS=$((REMOTE_LOOKS+1))
    if [ ! -e $R/awctl/state.txt ]; then REMOTE_NONE=$((REMOTE_NONE+1))
    else cp $R/awctl/state.txt $R/state.read 2>/dev/null || : > $R/state.read
      [ "$(tail -n 1 $R/state.read 2>/dev/null)" = end ] && return 0
      if [ -s $R/state.read ]; then REMOTE_PART=$((REMOTE_PART+1)); else REMOTE_EMPTY=$((REMOTE_EMPTY+1)); fi; fi
    [ $REMOTE_LOOKS -lt $((${REMOTE_TRIES:-27}*K)) ] || return 1
    alive || return 1
    sleep 0.37; done; }
remote_console(){ [ -e $R/awctl/console.log ] || { echo absent; return 0; }
  echo "$(wc -l < $R/awctl/console.log | tr -d ' ') lines, the last: $(tail -n 1 $R/awctl/console.log | cut -c1-100)"; }
remote_why(){ alive || { echo "the emulator exited"; return 0; }
  if [ -e $R/awctl/state.txt ]; then
    echo "the state file was never whole in $REMOTE_LOOKS looks over about $(( (REMOTE_LOOKS*37+50)/100 )) s ($REMOTE_EMPTY empty, $REMOTE_PART without its end line, $REMOTE_NONE absent): the game started its remote and stopped finishing the file (last written $(date -u -r $R/awctl/state.txt +%T 2>/dev/null) UTC; console log $(remote_console))"
  else
    m=no; grep -q "mounted virtual unit [A-Z0-9]* ($R/awctl)" $R/home/Cache/Logs/fs-uae.log.txt 2>/dev/null && m=yes
    echo "no state file in the remote-console folder after $((${BOOT_WAIT:-120}*K)) s: the game never started its remote (console log $(remote_console); the emulator log shows the folder mounted: $m)"
  fi; }
remote_ok(){ [ $REMOTE_LOOKS -gt 1 ] || return 0
  log "boot: the state file read whole at look $REMOTE_LOOKS ($REMOTE_EMPTY empty, $REMOTE_PART without its end line, $REMOTE_NONE absent before it)"; }
[ -e $R/awctl/state.txt ] || finish "FAIL no remote control after boot ($(( $(date +%s) - t0 )) s): $(remote_why)"
remote_up || finish "FAIL no remote control after boot ($(( $(date +%s) - t0 )) s): $(remote_why)"
remote_ok
for i in 1 2 3; do key Escape; sleep $((2*K)); done
remote_up || finish "FAIL no remote control after boot ($(( $(date +%s) - t0 )) s, after the start-up Escapes): $(remote_why)"
remote_ok
log "boot: remote up after $(( $(date +%s) - t0 )) s"; shot menu; emucheck
if [ "${START:-map}" = enter ] || [ "${START:-map}" = auto ]; then  # a MiniWind image starts its own scene; Enter through its quick character pages
  [ "${START:-map}" = auto ] || key Return
  # MAP1 any: the map the image starts on, whichever it is (a MiniWind holds one; TEST-HARNESS-MINIWIND-62: a session
  # that named another map waited for it and stopped on the character name page)
  if [ "$MAP1" = any ]; then s=0; v=; while [ $s -lt $((150*K)) ]; do alive || finish "FAIL emulator exited loading the image's start map"
      v=$(st server); [ -n "$v" ] && [ "$v" != none ] && break; sleep 1; s=$((s+1)); done
    [ -n "$v" ] && [ "$v" != none ] || stall "the image's start map did not load (server $(st server))"; MAP1=$v; log "start map from the game: $MAP1"; fi
  loaded "$MAP1"; i=0  # until the view renders (local origin not 0 0 0), at most 20 pages
  while [ "${START:-map}" != auto ] && [ $i -lt 20 ] && { [ "$(st map)" = none ] || [ "$(st local)" = "0 0 0" ]; }; do sleep $((2*K)); key Return; i=$((i+1)); done
  sleep $((2*K)); [ "$(st map)" != none ] && [ "$(st local)" != "0 0 0" ] || finish "FAIL $MAP1 runs but the game never started (client map $(st map))"
  log "in game after $i Enter presses: local $(st local)"
else rc "map $MAP1"; loaded "$MAP1"; case "$AFTER" in key:*) sleep $((3*K)); key "${AFTER#key:}"; log "after load: key ${AFTER#key:}";; ?*) rc "$AFTER"; log "after load: $AFTER";; esac; fi
inplay "$MAP1"
play $PLAY "$MAP1 (music on)"; shot map1
# SWEEP (ENTITY-SWEEP-AB): dbg sweep on the loaded area, its SWEEP RESULT line logged with the time it took; fail = a
# FAIL result (or no result) fails the smoke; report (default) only logs it; off skips it
if [ "${SWEEP:-report}" != off ]; then
  rc "aw_sweep"; sleep $((4*K)); sw=$(grep -o 'SWEEP RESULT.*' $R/awctl/console.log 2>/dev/null | tail -1)
  log "sweep: ${sw:-no SWEEP RESULT line}"
  [ "${SWEEP:-report}" = fail ] && { case "$sw" in *"RESULT ok"*) ;; *) finish "FAIL dbg sweep: ${sw:-no result line}";; esac; }
fi
# WALKER-STEPS-BEGIN (JOURNEY-WALK-DIALOGUE-DESYNC-66): script steps that wait for the game and stop the run at the
# first wrong turn, instead of key counts that run on blind (the v0.0.66-dev2 journey pressed Enter into the clerk's
# persuasion list and every later step ran in the wrong window):
#   walkto X Y SECS     walk to the map-local point (aw_view walk X Y) until the engine says it is reached; a message
#                       box that comes up on the way is answered with Enter (logged); not reached in SECS = FAIL
#   waitfor KEY SECS T  the state value KEY holds the text T within SECS seconds (screen dialogue, map census, ...)
#   boxes               Enter on every message box showing (at most 8), logged
#   mark / saw SECS T   a console line holding T printed after the last mark, within SECS seconds
#   topic T             the dialogue window is open: T typed into its Find box (spaces left out, as the box ignores
#                       them) and Enter: the topic or answer chosen by its name, never by a count of keys; the box
#                       is cleared after it (a topic the speaker does not offer yet, such as Sellus Gravius' duties
#                       before his Morrowind answer names them, leaves its name there)
#   ask N T             topic T asked again and again, at most N times, while the dialogue window stays open, a
#                       picture after each (askNN); the window shutting ends the step, never the run (a person who
#                       attacks ends the conversation: persuasion_in_play's taunts), and its count is logged; still
#                       open after N is logged and left to the next steps (an "until screen game" fails it). The
#                       window must be open for the first ask (topic's FAIL otherwise). Before it, a fixed row of
#                       "topic T" steps stopped the run with "the dialogue window is not open" at the very end its
#                       script expected (PERSUASION-SESSION-ATTACK-REPORTED-FAIL-74)
#   face X Y Z          turn the view to a map-local point from where the eye stands now (aw_aim yaw pitch)
#   lookat REF          turn the view to a placed item the map does not draw itself (aw_placed look N, the game's own
#                       test aim at the Nth nearest such item) until it names REF; else FAIL (a small item on a table,
#                       the crab meat on its plate, which neither the pick nor the printed focus rows name)
#   aimed REF [SECS]    the use key would go to the placed reference REF: the game's own focus row (aw_placed aim) or
#                       the crosshair's pick (aw_inspect) names it, else FAIL (a flat scroll on a desk: the pick hits
#                       the desk while the focus is on the scroll). A focus row on REF counts only while the game's
#                       own "use goes to" line does not name an actor: with a body or a person in front of a door
#                       the use key searches or talks instead (JOURNEY-DOOR-USE-GOES-TO-ACTOR-66), and a message
#                       box still showing is answered first, so the use key is not taken as its button
clines(){ n=$(wc -l < $R/awctl/console.log 2>/dev/null); echo "${n:-0}" | tr -d ' '; }
since(){ tail -n +$((${1:-0}+1)) $R/awctl/console.log 2>/dev/null; }
walk_to(){ n0=$(clines); rc "aw_view walk $1 $2"; s=0
  while [ $s -lt $((${3:-30}*K)) ]; do alive || finish "FAIL emulator exited walking to $1 $2"
    sleep 1; s=$((s+1))
    since "$n0" | grep -q 'Walk to: reached' && { log "walkto $1 $2: reached after $s s at local $(st local)"; return 0; }
    [ "$(st screen)" = messagebox ] && { key Return; log "walkto $1 $2: a message box on the way, Enter"; }
  done
  rc "aw_view walk off"; sleep 1; shot "walkto-stuck-$1_$2"
  finish "FAIL walkto $1 $2: not reached in ${3:-30} s; the player stands at local $(st local) (screen $(st screen), map $(st map))"; }
wait_for(){ k=$1; secs=$2; shift 2; s=0
  while [ $s -lt $((secs*K)) ]; do alive || finish "FAIL emulator exited waiting for $k $*"
    case "$(st $k)" in *"$*"*) log "waitfor $k $*: after $s s"; return 0;; esac
    sleep 1; s=$((s+1)); done
  shot "waitfor-$k"; finish "FAIL waitfor $k $*: read '$(st $k)' after $secs s (map $(st map), screen $(st screen), local $(st local))"; }
boxes(){ i=0; while [ $i -lt 8 ] && [ "$(st screen)" = messagebox ]; do key Return; i=$((i+1)); log "boxes: Enter on message box $i"; sleep $((2*K)); done; }
saw(){ secs=$1; shift; s=0
  while [ $s -lt $((secs*K)) ]; do alive || finish "FAIL emulator exited waiting for the console line '$*'"
    since "${M0:-0}" | grep -F -q -- "$*" && { log "saw '$*' after $s s"; return 0; }
    sleep 1; s=$((s+1)); done
  shot saw-missing; finish "FAIL saw: no console line '$*' within $secs s of the mark (map $(st map), screen $(st screen), local $(st local))"; }
topic(){ [ "$(st screen)" = dialogue ] || { shot topic-no-window; finish "FAIL topic $*: the dialogue window is not open (screen $(st screen), map $(st map))"; }
  t=$(printf '%s' "$*" | tr -d ' '); xdo "type --delay 60 $t"; sleep 1; key Return; log "topic $* (typed $t, Enter)"; sleep $((2*K))
  # a name the list does not hold leaves it in the search box ("(no topics)"); an asked topic empties it: either way
  # the box is cleared so the next topic starts from an empty search (BackSpace on an empty search does nothing)
  i=0; while [ $i -lt ${#t} ]; do key BackSpace; i=$((i+1)); done; }
ask(){ askn=$1; shift; aski=0
  while :; do
    if [ $aski -gt 0 ] && [ "$(st screen)" != dialogue ]; then
      log "ask $*: the dialogue window shut after ask $aski of $askn (screen $(st screen))"; return 0; fi
    [ $aski -ge $askn ] && { log "ask $*: the dialogue window still open after $askn asks"; return 0; }
    aski=$((aski+1)); topic "$*"; sleep $((1*K)); shot "ask$(printf '%02d' $aski)"
  done; }
# JOURNEY-AIM-RETRY-YAW-66: every aim is computed from the eye as it is NOW (read back with st local), never from a
# remembered one: the v0.0.66-dev5 journey turned to the door from local 247 9 70, the player then stood at 266 36 70
# (the restored game had moved it), and the thirteen retries ran round the old turn (yaw 45) while the door lay at 227.7.
# aim_calc TX TY TZ EX EY EZ prints "yaw pitch" (pitch clamped as the engine allows) and "raw" pitch before the clamp.
# PLAYER-LOOK-RANGE-ORIGINAL-76: the engine's look range, 89 up and 89 down (engine/aga/src/aw_look.h; 70 up and 80 down
# until v0.0.76-dev4), here and in the aim's nudges below; tests/test_look_range.py holds them equal.
aim_calc(){ echo "$1 $2 $3 $4 $5 $6" | awk '{dx=$1-$4; dy=$2-$5; d=sqrt(dx*dx+dy*dy); y=atan2(dy,dx)*57.29578
    if(y<0)y+=360; if(y>=359.95)y=0; p=atan2($6-$3,d)*57.29578; if(p>89)p=89; if(p<-89)p=-89; printf "%.1f %.1f", y, p}'; }
# aim_reach TX TY TZ EX EY EZ: "close" when the target is nearer than AIM_MIN_DIST units on the floor plane (default 2) or
# needs a pitch the view cannot take (more than 89 down or 89 up): the player first steps back from it
aim_reach(){ echo "$1 $2 $3 $4 $5 $6 ${AIM_MIN_DIST:-2}" | awk '{dx=$1-$4; dy=$2-$5; d=sqrt(dx*dx+dy*dy); p=atan2($6-$3,d)*57.29578
    if(d<$7 || p>89 || p<-89) print "close"; else print "ok"}'; }
face(){ AIMX=$1; AIMY=$2; AIMZ=$3; e=$(st local)
  if [ "$(aim_reach $1 $2 $3 $e)" = close ]; then
    # a point 12 units away from the target on the floor plane (straight back along -x when the eye is right under it)
    w=$(echo "$1 $2 $e ${AIM_STEP_BACK:-12}" | awk '{dx=$3-$1; dy=$4-$2; d=sqrt(dx*dx+dy*dy); if(d<0.01){dx=-1; dy=0; d=1}
      printf "%.1f %.1f", $3+dx/d*$6, $4+dy/d*$6}')
    log "face $1 $2 $3: too close or too steep from local $e, stepping back to $w"; walk_to $w 15; e=$(st local); fi
  a=$(aim_calc $1 $2 $3 $e); rc "aw_aim $a"; FACE_EYE=$e; log "face $1 $2 $3 from local $e: aw_aim $a"; sleep 1; }
aimed(){ aimed_run "$@"; AIMX=; }
aimed_run(){ ref=$1; secs=${2:-3}; set -- $(st angles); bp=${1:-0}; by=${2:-0}; n=0; lrow=; lpick=; lwho=; ldoor=
  # JOURNEY-DOOR-USE-GOES-TO-ACTOR-66 (the v0.0.66-dev4 journey): a message box still up (the release's "Press J"
  # notice) takes the use key as its button, and the step then waits for a load it never asked for
  [ "$(st screen)" = messagebox ] && { key Return; log "aimed $ref: a message box was up, Enter"; sleep $((2*K)); }
  # as a player nudges the mouse until the prompt shows: the aim as it is, then small turns around it (degrees of
  # pitch and yaw); the v0.0.66-dev2 papers answered at 319.6 29.4 and not at 317.8 28.7 from almost the same spot.
  # After a face the aim is the one to the faced point from the CURRENT eye, re-read before every try, and the turns are
  # centred on that; without a face it is the view as it is.
  for d in "0 0" "1.5 0" "-1.5 0" "0 1.5" "0 -1.5" "3 0" "-3 0" "0 3" "0 -3" "1.5 1.5" "1.5 -1.5" "-1.5 1.5" "-1.5 -1.5"; do
    set -- $d; n=$((n+1))
    if [ -n "${AIMX:-}" ]; then
      e=$(st local); set -- $(aim_calc $AIMX $AIMY $AIMZ $e) $d; by=$1; bp=$2; shift 2
      if [ "$e" != "${FACE_EYE:-}" ]; then
        log "aimed $ref: the eye moved from ${FACE_EYE:-?} to $e since the turn, aiming again: aw_aim $by $bp"; rc "aw_aim $by $bp"; FACE_EYE=$e; sleep 1; fi
    fi
    if [ "$1" != 0 ] || [ "$2" != 0 ]; then
      a=$(echo "$bp $by $1 $2" | awk '{p=$1+$3; y=$2+$4; if(y<0)y+=360; if(y>=360)y-=360; if(p>89)p=89; if(p<-89)p=-89
        printf "%.1f %.1f", y, p}'); rc "aw_aim $a"; sleep 1; fi
    M0=$(clines); rc "aw_placed aim"; rc "aw_inspect"; s=0; dask=
    while [ $s -lt $((secs*K)) ]; do alive || finish "FAIL emulator exited checking the aim at $ref"
      sleep 1; s=$((s+1)); out=$(since "$M0")
      row=$(echo "$out" | sed -n 's/.*aimed row \([0-9][0-9]*\).*/\1/p' | tail -n 1); [ -n "$row" ] && lrow=$row
      pick=$(echo "$out" | sed -n 's/^source ref: //p' | tail -n 1); [ -n "$pick" ] && lpick=$pick
      rowline=; [ -n "$row" ] && rowline=$(echo "$out" | grep "^ *$row [A-Za-z] " | head -n 1)
      # JOURNEY-DOOR-USE-GOES-TO-ACTOR-66: the game's own verdict on the use key (FOCUS-NPC-OVERRIDES-ITEM-62): when it
      # goes to an actor, the focus row is not what E takes (the v0.0.66-dev6 journey: the Guard killed a step before
      # lay in front of the census door, the focus row was the door, and E searched the body; the journey then waited
      # 45 s for a load and the stop was counted as the load hang)
      who=$(echo "$out" | sed -n 's/^aw_placed aim: use goes to the actor; actor \(.*\) box .*/\1/p' | tail -n 1)
      # a load or a hinged door has no aimed row: the use key's focus on it is the door's use box, which the placed
      # rows do not carry (the v0.0.75-dev2 lockpicking journey at Arrille's Tradehouse back door 113836: "aimed row
      # -1", "focus the load door", the use line on the door, and all 13 tries failed). There the frame's own focus is
      # asked by reference, once a try: dbg door security names the door the use key and a pick would act on
      if [ -z "$who" ] && echo "$out" | grep -E -q '^aw_placed aim: focus the (load|hinged) door;'; then
        [ -z "$dask" ] && { rc "dbg door security"; dask=1; }
        if echo "$out" | grep -E -q "^Security: (load|hinged) door $ref "; then
          log "aimed $ref: the frame's focus is the door, named by dbg door security, try $n"; return 0; fi
        d=$(echo "$out" | awk '/^Security: (load|hinged) door [0-9]+ /{print $4}' | tail -n 1); [ -n "$d" ] && ldoor=$d
      fi
      # the focus row, when the report prints it, is what the use key takes: it decides (the v0.0.66-dev2 journey's
      # pick named the crab meat while the focus, and E, took the silver plate under it)
      if [ -n "$rowline" ]; then
        case "$rowline" in *" $ref "*)
          if [ -n "$who" ]; then lwho=$who; log "aimed $ref: the focus row $row is on it, but the use key goes to the actor $who standing in front of it, try $n"; break; fi
          log "aimed $ref: the use key's focus row $row (aw_placed aim), try $n"; return 0;; esac
        [ -n "$pick" ] && break
      elif echo "$out" | grep -E -q "source ref: $ref( /|$)"; then
        log "aimed $ref: the crosshair's pick (aw_inspect; the focus row ${row:-none} not in the report), try $n"; return 0
      fi
      [ -n "$row" ] && [ -n "$pick" ] && break
    done
  done
  shot "aimed-missing-$ref"
  [ -n "$lwho" ] && finish "FAIL aimed $ref: the use key goes to the actor $lwho standing in front of it (the focus row ${lrow:--} is on it) in $n tries around pitch $bp yaw $by (local $(st local)); the use key would search or talk, not use it"
  [ -n "$ldoor" ] && finish "FAIL aimed $ref: the frame's focus is the door $ldoor (dbg door security), not it, in $n tries around pitch $bp yaw $by (local $(st local))"
  finish "FAIL aimed $ref: neither the use key's focus (aw_placed aim, aimed row ${lrow:--}) nor the crosshair's pick (aw_inspect: ${lpick:--}) is on it in $n tries around pitch $bp yaw $by (local $(st local))"; }
look_at(){ k=0; seen=
  while [ $k -lt 10 ]; do alive || finish "FAIL emulator exited turning to $1"
    M0=$(clines); rc "aw_placed look $k"; s=0; got=
    while [ $s -lt $((3*K)) ] && [ -z "$got" ]; do sleep 1; s=$((s+1))
      got=$(since "$M0" | sed -n 's/.*aw_placed look: reference \([0-9][0-9]*\) at.*/\1/p' | tail -n 1)
      since "$M0" | grep -q 'aw_placed look: [0-9]* drawn placed items near here' && got=none; done
    [ "$got" = "$1" ] && { log "lookat $1: the nearest drawn placed item number $k"; sleep 1; return 0; }
    [ "$got" = none ] && break
    seen="$seen ${got:-?}"; k=$((k+1)); done
  shot "lookat-missing-$1"; finish "FAIL lookat $1: not among the nearest drawn placed items (saw:${seen:- none}; local $(st local))"; }
# UNTIL-STEPS (ACCELERATED-PLAYTHROUGH-66, 17 November 2026): waits by condition instead of a fixed number of seconds,
# each with a limit in seconds, so a session waits only as long as the game needs (a fixed "wait N" is host seconds,
# too long on a quiet machine and too short on a loaded one; the opening journey held 579 s of them):
#   until map NAME SECS      the client's map holds NAME (as waitfor map); "until screen" and "until server" alike
#   until loaded SECS        after a map change: the map is in play (signon 4, its world, the game or a message box on
#                            the screen) and has settled: the game clock moved SETTLE seconds (2) since it was first
#                            seen in play, and the last frame took under 100 ms; a box on arrival is left for "boxes"
#   until journal QUEST N SECS   the quest's journal index is N or more (getjournalindex, asked about once a second)
until_step(){ k=$1; shift
  case "$k" in
    map|screen|server) wait_for "$k" "$2" "$1";;
    loaded) until_loaded "$1";;
    journal) until_journal "$1" "$2" "$3";;
    *) finish "FAIL until $k: not a condition (map, screen, server, loaded, journal)";;
  esac; }
until_loaded(){ s=0; r0=
  while [ $s -lt $((${1:-60}*K)) ]; do alive || finish "FAIL emulator exited waiting for the map to load"
    w=$(st screen)
    if [ "$(st signon)" = 4 ] && [ "$(st world_leafs)" -gt 0 ] 2>/dev/null && { [ "$w" = game ] || [ "$w" = messagebox ]; }; then
      r=$(st realtime); f=$(st frame_ms)
      if [ -z "$r0" ]; then r0=$r
      elif echo "$r0 $r $f ${SETTLE:-2}" | awk 'NF==4 && $2-$1>=$4 && $3<100 {ok=1} END{exit !ok}'; then
        log "until loaded: $(st map) after $s s (game clock $r0 -> $r, frame $f ms, screen $w)"; return 0; fi
    else r0=; fi
    sleep 1; s=$((s+1)); done
  shot until-loaded
  stall "the map did not load and settle in ${1:-60} s: screen $(st screen), signon $(st signon), world leaves $(st world_leafs), map $(st map)"; }
until_journal(){ q=$1; want=$2; s=0; v=
  while [ $s -lt $((${3:-30}*K)) ]; do alive || finish "FAIL emulator exited waiting for the journal of $q"
    M0=$(clines); rc "getjournalindex $q"; t=0; a=
    while [ $t -lt $((5*K)) ]; do sleep 1; t=$((t+1)); s=$((s+1))
      a=$(since "$M0" | grep -i 'dbg mwscript call journal' | tail -n 1); [ -n "$a" ] && break; done
    case "$a" in *"no such quest"*) finish "FAIL until journal $q $want: $a";; esac
    v=$(echo "$a" | sed -n 's/.*call journal: [^ ]* \(-\{0,1\}[0-9][0-9]*\).*/\1/p')
    [ -n "$v" ] && [ "$v" -ge "$want" ] 2>/dev/null && { log "until journal $q $want: index $v after $s s"; return 0; }
  done
  finish "FAIL until journal $q $want: read '${v:-no answer}' after ${3:-30} s (map $(st map), screen $(st screen))"; }
# WALKER-STEPS-END
# STANCE-STEPS-BEGIN (PLAYER-READY-MOVEMENT-39): the third-person stance after a blow. From
# v0.0.66-dev4 to v0.0.71-dev1 a damaging blow on the player left every looping stance of a drawn weapon on its first
# frame for as long as the player's fight sheet lived: the body glided as it walked, and crouched it did not crouch.
# Nothing in the smoke covered it. STANCE=check (the default; --stance, AW_SMOKE_STANCE), on the plain route from Seyda
# Neen after the Hors preset: third person, an axe drawn, a blow (dbg combat hit: the state a damaging blow leaves,
# without a fight), then a walk forward and a crouched walk forward, each read from dbg camera about a second apart, and
# three readings judged, counted from the first that shows the body in the gait (at most two readings before it are
# left out and logged; SMOKE-STANCE-SAMPLE-CATCHES-BLOW-75 at stance_gait). Each must show: the weapon stance playing
# (aw_player_stances 1) a walk (or run) group, a sneak group crouched; the body's frame taking two or more values inside
# that group's frames (its clock runs); the stance not picked again every frame (at most 6 picks over the readings);
# the blow's recovery played. A miss fails the smoke, and
# so do an engine without the stance clock readout (before the fix) and one without dbg combat hit. A walk that meets a
# wall is tried again in the next of four directions. report: logged, never failing; off: skipped. An image before the
# parts-assembled body (v0.0.59) is not checked: the gate's smoke image (v0.0.54) skips it, the delivery's runs it.
# stance_judge MARK GAIT [REACHED]: one line, "OK ...", "NOGAIT ..." (the group is no GAIT group: a wall) or "BAD ...",
# from the last three readings; REACHED 0 = no reading showed the body in the gait (stance_gait), named in a BAD verdict
stance_judge(){ since "$1" | awk -v gait="$2" -v reached="${3:-1}" '
  /^Weapon stance: / { n++; ws[n] = $0 }
  /^Body animation: frame / { b++; split($4, f, "/"); fr[b] = f[1] + 0 }
  /^Stance clock: / { c++; sc = $0 }
  END {
    if (c == 0) { print "BAD no Stance clock line from dbg camera: an engine without the stance clock of the fix"; exit }
    if (n < 3 || b < 3) { print "BAD " n " weapon stance readings and " b " body frames, not 3 of each"; exit }
    for (i = n - 2; i <= n; i++) if (ws[i] !~ /^Weapon stance: playing \(aw_player_stances 1\)/) {
      print "BAD the weapon stance is not playing: " substr(ws[i], 16, 140); exit }
    last = ws[n]; g = ""
    if (match(last, /, group [^ ]+ /)) g = substr(last, RSTART + 8, RLENGTH - 9)
    if (index(g, gait) != 1 && !(gait == "walk" && index(g, "run") == 1)) { print "NOGAIT the group is " g ", not a " gait " group"; exit }
    lo = -1; hi = -1
    if (match(last, /frames -?[0-9]+\.\.-?[0-9]+/)) { split(substr(last, RSTART + 7, RLENGTH - 7), r, "\\.\\."); lo = r[1] + 0; hi = r[2] + 0 }
    p1 = -1; p3 = -1
    if (match(ws[n - 2], /[0-9]+ picks$/)) p1 = substr(ws[n - 2], RSTART, RLENGTH - 6) + 0
    if (match(last, /[0-9]+ picks$/)) p3 = substr(last, RSTART, RLENGTH - 6) + 0
    d = 0; out = ""; bad = 0
    for (i = b - 2; i <= b; i++) { out = out (out == "" ? "" : " ") fr[i]; if (fr[i] < lo || fr[i] > hi) bad = 1
      if (!(fr[i] in seen)) { seen[fr[i]] = 1; d++ } }
    if (bad) { why = (reached == 0) ? (": the body did not reach that group in " b " readings about a second apart") : ""
      print "BAD the body frames " out " are not in the frames " lo ".." hi " of " g why; exit }
    if (d < 2) { print "BAD the body showed one frame of " g " (" out ", frames " lo ".." hi ") in three readings about a second apart: its clock did not run"; exit }
    if (p1 < 0 || p3 < 0 || p3 - p1 > 6) { print "BAD the stance was picked " (p3 - p1) " times over the readings: picked again every frame"; exit }
    if (sc !~ /hit played yes/) { print "BAD the recovery of the blow has not played: " substr(sc, 1, 160); exit }
    print "OK " g " frames " out " of " lo ".." hi ", picks +" (p3 - p1) ", hit played yes"
  }'; }
# stance_ingait MARK GAIT: the newest dbg camera reading since MARK: "yes" when the body is in the gait (the weapon
# stance's group is a GAIT group, a walk may be a run, and the body's frame is inside its frames), else "no GROUP frame N"
stance_ingait(){ since "$1" | awk -v gait="$2" '
  /^Weapon stance: / { n++; ws = $0 }
  /^Body animation: frame / { b++; split($4, f, "/"); fr = f[1] + 0 }
  END {
    g = "-"; if (match(ws, /, group [^ ]+ /)) g = substr(ws, RSTART + 8, RLENGTH - 9)
    lo = 0; hi = -1
    if (match(ws, /frames -?[0-9]+\.\.-?[0-9]+/)) { split(substr(ws, RSTART + 7, RLENGTH - 7), r, "\\.\\."); lo = r[1] + 0; hi = r[2] + 0 }
    in_gait = index(g, gait) == 1 || (gait == "walk" && index(g, "run") == 1)
    if (b > 0 && n == b && in_gait && fr >= lo && fr <= hi) { print "yes"; exit }
    at = "-"; if (b > 0) at = fr
    print "no " g " frame " at
  }'; }
# stance_gait GAIT [KEYS]: the gait held (+forward), dbg camera read about a second apart, three readings judged; up to
# four directions; the verdict in SKV (never in a $( ): rc and log write to stdout)
# SMOKE-STANCE-SAMPLE-CATCHES-BLOW-75: the three judged readings start at the first reading that shows the body in the
# gait. The move can start a little late: in the v0.0.75 release delivery's smoke the crouched walk's first reading, a
# second after +forward, still showed the standing crouch (idlesneak, body frame 2697 of 2679..2700, speed 0) and only
# the next two sneakforward2c (1866, 1872), and the smoke failed. So the readings go on until three are in hand from
# the first one in the gait, which must come within the first three readings (at most two left out, each logged with
# its group and frame); the judge reads those three by the same rule as before. When none of the first three shows the
# body in the gait, those three are judged as before (a wall: the next direction; otherwise the failure, which then
# says that the body did not reach the group). A glide, a body that leaves the gait again, a stance picked every frame
# or a missing recovery still fail on the judged readings.
stance_gait(){ skg=$1; skd=0; set -- $(st angles); sky0=${2:-0}; SKV=
  while [ $skd -lt 4 ]; do
    skm=$(clines); rc "+forward"; sleep $((1*K)); ski=0; skf=0; skl=
    while :; do rc "aw_camera"; sleep $((1*K)); ski=$((ski+1))
      if [ $skf -eq 0 ]; then skr=$(stance_ingait "$skm" "$skg")
        case "$skr" in yes) skf=$ski;; *) skl="${skl:+$skl, }${skr#no }";; esac; fi
      if [ $skf -gt 0 ]; then [ $((ski-skf)) -ge 2 ] && break; elif [ $ski -ge 3 ]; then break; fi
    done
    [ $skf -gt 1 ] && log "stance: $skg: the body was in a $skg group from reading $skf on; left out before it: $skl"
    rc "-forward"; sleep $((1*K)); SKV=$(stance_judge "$skm" "$skg" "$skf")
    case "$SKV" in NOGAIT*) ;; *) return 0;; esac
    skd=$((skd+1)); sky=$(echo "$sky0 $skd" | awk '{y = $1 + 90 * $2; while (y >= 360) y -= 360; printf "%.1f", y}')
    log "stance: $skg: ${SKV#NOGAIT } (a wall ahead?): turning to yaw $sky"; rc "aw_aim $sky 0"; sleep $((1*K))
  done; }
stance_fail(){ if [ "${STANCE:-check}" = report ]; then log "stance (report only, not failing): $1"; else finish "FAIL $1"; fi; }
stance_end(){ rc "impulse 202"; rc "aw_combat_cmd calm"; rc "aw_setpov off"; rc "aw_camera first"; sleep $((2*K)); }
stance_check(){ [ "${STANCE:-check}" = off ] && { log "stance: off (--stance off)"; return 0; }
  skv=$(python3 -c 'import json, re, sys
v = str(json.load(open(sys.argv[1], encoding="utf-8")).get("version", ""))
m = re.match(r"(\d+)\.(\d+)\.(\d+)", v)
print(("old " if m and tuple(map(int, m.groups())) < (0, 0, 59) else "new ") + v)' "${IMGJSON:-/img/build.json}" 2>/dev/null)
  case "$skv" in "old "*) log "stance: not checked: the image is v${skv#old }, before the parts-assembled body (v0.0.59)"; return 0;; esac
  skv=${skv#new }
  # the body is assembled at its first draws in third person: asked up to 6 times, a second apart
  skm=$(clines); rc "aw_setpov 3"; ski=0; skb=
  while [ $ski -lt 6 ]; do sleep $((1*K)); rc "aw_camera"; sleep $((1*K)); skb=$(since "$skm" | grep '^Assembled body:' | tail -n 1)
    case "$skb" in "Assembled body: "[0-9]*|*"unavailable in this image"*) break;; esac; ski=$((ski+1)); done
  case "$skb" in "Assembled body: "[0-9]*) ;; *) stance_end
    stance_fail "stance: the third-person body is not assembled: ${skb:-no answer to dbg camera} (image v${skv:-?})"; return 0;; esac
  rc "dbg give adamantium_axe"; sleep $((1*K)); rc "aw_inventory equip adamantium_axe"; sleep $((2*K)); rc "impulse 202"; sleep $((3*K))
  skm=$(clines); rc "aw_combat_cmd hit"; sleep $((3*K))
  since "$skm" | grep -q '^Combat: you take a blow' || { stance_end
    stance_fail "stance: dbg combat hit took no blow (an engine before it; its answer: $(since "$skm" | grep -i -m 1 'combat' | cut -c1-120))"; return 0; }
  stance_gait walk; skw=$SKV
  case "$skw" in OK*) log "stance: the walk with an axe drawn after a blow: ${skw#OK }";; *) stance_end
    stance_fail "stance: the walk with an axe drawn after a blow (PLAYER-READY-MOVEMENT-39): ${skw#* }"; return 0;; esac
  rc "+aw_sneak"; rc "-aw_sneak"; sleep $((1*K))
  stance_gait sneak; sks=$SKV
  rc "+aw_sneak"; rc "-aw_sneak"; stance_end
  case "$sks" in OK*) log "stance: the crouched walk with an axe drawn after a blow: ${sks#OK }";;
    *) stance_fail "stance: the crouched walk with an axe drawn after a blow (PLAYER-READY-MOVEMENT-39): ${sks#* }"; return 0;; esac
  log "stance: PASS, third person after a blow, the axe drawn: walk ${skw#OK }; crouched ${sks#OK }"
  SKP=", the third-person stance after a blow walks and crouches"; }
# STANCE-STEPS-END
# BATCH-STEPS-BEGIN (CONSOLE-HOST-CHANNEL-FAST-73): "batch ID [onerror stop|continue] [timeout S] [hang S]
# [expect K=STATE ...]", then the steps one a line, then "end". The steps are console lines as typed, or the game's own
# "sleep S" (a timed wait) and "waitfor loaded|map NAME|screen NAME|line TEXT|clock HH:MM [timeout S]"; "#" lines are
# left out. They go to the game ONCE as one command file (awbatch begin ... awbatch end); the game runs them on its own
# frames and writes one result line a step, the state file's "batch ID STATE K N" line and its trace
# (awctl/exec-trace.txt, copied to logs/batch-ID.trace). Every step must end completed, except a step named by
# "expect K=STATE" (an invalid command tried on purpose: expect 7=failed); a refused batch, a step in another state, a
# step that ran twice, or no end within the batch's timeout plus a minute fails the run. A batch is never sent again.
# REP: the steps that may run more than once (a "retry N" line, the steps and the end of an "until" block); their
# last end line is their result. Any other step that ran twice fails the run.
batch_judge(){ awk -v id="$1" -v n="$2" -v want="$3" -v rep="${4:-}" '
  BEGIN { m = split(want, w, " "); for (i = 1; i <= m; i++) if (split(w[i], kv, "=") == 2) ex[kv[1] + 0] = kv[2]
          m = split(rep, r, " "); for (i = 1; i <= m; i++) again[r[i] + 0] = 1 }
  $1 == "awx1" && $2 == id {
    split($3, kn, "/"); k = kn[1] + 0
    if (k == 0 || $4 == "screen" || $4 == "event") next   # a screen record or an event line during step K, not its end
    if ($4 == "running") { ran[k]++; next }
    fin[k] = $4; took[k] = substr($7, 6)
    split($0, part, " \\| "); text[k] = part[2]; detail[k] = part[3]; heard[k] = part[4]
  }
  END {
    bad = ""; c = 0
    for (k = 1; k <= n; k++) {
      e = (k in ex) ? ex[k] : "completed"
      printf "STEP %d/%d %s took=%s: %s (%s) sounds %s\n", k, n, (k in fin) ? fin[k] : "no-result", took[k], text[k], detail[k], heard[k]
      if (ran[k] > 1 && !(k in again) && bad == "") bad = "step " k " ran " ran[k] " times: " text[k]
      if (!(k in fin)) { if (bad == "") bad = "step " k " has no result in the trace" }
      else if (fin[k] != e && bad == "") bad = "step " k " " fin[k] ", expected " e ": " text[k] " (" detail[k] ")"
      if ((k in fin) && fin[k] == e) c++
    }
    if (bad != "") print "BAD " bad; else print "OK " c " of " n " steps as expected"
  }' $R/logs/batch-$1.trace; }
batch_run(){ bid=$1; shift; bopt=; bexp=
  while [ $# -gt 0 ]; do case "$1" in expect) bexp="$bexp ${2:-}"; shift; [ $# -gt 0 ] && shift;; *) bopt="$bopt $1"; shift;; esac; done
  # the block ends at a bare "end" outside the steps' own if/until blocks (bd: their depth; bu: the until's depth)
  bf=$R/batch-$bid.txt; : > $bf.steps; bn=0; bd=0; bu=0; brep=
  while IFS= read -r bl <&3; do bl=$(printf '%s' "$bl" | sed 's/^ *//')
    [ "$bl" = end ] && [ $bd -eq 0 ] && break
    case "$bl" in ''|'#'*) continue;; esac
    printf '%s\n' "$bl" >> $bf.steps; bn=$((bn+1))
    case "$bl" in
      'until '*) bd=$((bd+1)); bu=$bd;;
      'retry '*) brep="$brep $bn";;
      *) if [ $bu -gt 0 ]; then brep="$brep $bn"; fi
         case "$bl" in
           'if '*) bd=$((bd+1));;
           end|endif) if [ $bd -gt 0 ]; then if [ $bd -eq $bu ]; then bu=0; fi; bd=$((bd-1)); fi;;
         esac;;
    esac; done
  { printf 'awbatch begin %s steps %s%s\n' "$bid" "$bn" "$bopt"; cat $bf.steps; printf 'awbatch end %s\n' "$bid"; } > $bf
  [ "$(wc -c < $bf)" -le 4096 ] || finish "FAIL batch $bid: its file is $(wc -c < $bf) bytes, over the command file's 4096"
  i=0; while [ -e $R/awctl/cmd.txt ] && [ $i -lt $((${RC_WAIT:-60}*2*K)) ]; do sleep 0.5; i=$((i+1)); done
  [ -e $R/awctl/cmd.txt ] && stall "the game stopped taking commands: '$(cat $R/awctl/cmd.txt)' not taken in ${RC_WAIT:-60} s, before batch $bid"
  cp $bf $R/awctl/cmd.txt.tmp && mv $R/awctl/cmd.txt.tmp $R/awctl/cmd.txt; bt0=$(date +%s); log "batch $bid sent: $bn steps$bopt"
  bto=$(printf '%s\n' "$bopt" | sed -n 's/.* timeout \([0-9]*\).*/\1/p'); s=0; bst=
  while [ $s -lt $(( (${bto:-600}+60)*K )) ]; do alive || finish "FAIL emulator exited running batch $bid (its state: ${bst:-none})"
    grep -q "^batch $bid refused: " $R/awctl/console.log 2>/dev/null && finish "FAIL $(grep -m 1 "^batch $bid refused: " $R/awctl/console.log)"
    bst=$(st batch); set -- $bst
    if [ "${1:-}" = "$bid" ]; then case "${2:-}" in accepted|running|submitted|'') ;; *) break;; esac; fi
    sleep 1; s=$((s+1)); done
  grep "^awx1 $bid " $R/awctl/exec-trace.txt > $R/logs/batch-$bid.trace 2>/dev/null
  set -- $bst; [ "${1:-}" = "$bid" ] && case "${2:-}" in accepted|running|submitted|'') false;; *) true;; esac ||
    { shot "batch-$bid-no-end"; finish "FAIL batch $bid: no end in $(( $(date +%s) - bt0 )) s (state: ${bst:-none}; map $(st map), screen $(st screen))"; }
  log "batch $bid done: $bst after $(( $(date +%s) - bt0 )) s"
  batch_judge "$bid" "$bn" "$bexp" "$brep" > $R/logs/batch-$bid.verdict
  while IFS= read -r bv; do case "$bv" in STEP\ *) log "batch $bid ${bv#STEP }";; esac; done < $R/logs/batch-$bid.verdict
  bv=$(tail -n 1 $R/logs/batch-$bid.verdict)
  case "$bv" in OK*) log "batch $bid: PASS, ${bv#OK }";; *) shot "batch-$bid-fail"; finish "FAIL batch $bid: ${bv#BAD }";; esac; }
# CHANNEL BENCHMARK (CONSOLE-HOST-CHANNEL-FAST-73; every transport is measured the same way): "rtt folder|batch N TAG"
# sends N harmless commands one at a time, each once the game took the one before, and times each from the moment its
# file is in place to its acknowledgement, on the host's clock in nanoseconds, looking every 20 ms: folder = today's
# command file (its acknowledgement is its echo in console.log, which the game appends at its next poll); batch = a
# one-step batch each (its acknowledgement is the batch's done line in the trace, "0/1 completed": its completion
# marker, written in the frame after its step's end; the next batch sent before it is refused, one at a time). "bulk
# folder|batch N TAG": N commands in ONE submission (folder: N lines in one command file, all run in one frame; batch:
# N steps sent with "frame 8", up to eight command steps a frame), timed to the last acknowledgement. The times go to logs/rtt-TAG.txt ("K MS TAKEN_MS" a
# command) and logs/bulk-TAG.txt ("N MS TAKEN_MS"), TAKEN_MS being when the game took the file (its poll), read by
# tools/console_step_gaps.py channel; a summary line goes to steps.log.
bench_ack(){ if [ "$1" = batch ]; then grep -q "^awx1 $2 $3 completed " $R/awctl/exec-trace.txt 2>/dev/null
  else grep -q "^$2 *\$" $R/awctl/console.log 2>/dev/null; fi; }   # Quake's echo ends each word with a space
bench_send(){ i=0; while [ -e $R/awctl/cmd.txt ] && [ $i -lt $((1200*K)) ]; do sleep 0.05; i=$((i+1)); done
  [ -e $R/awctl/cmd.txt ] && stall "the game stopped taking commands: '$(cat $R/awctl/cmd.txt)' not taken in 60 s, before $1"
  mv $R/awctl/cmd.txt.tmp $R/awctl/cmd.txt; }
# waits for the acknowledgement; tk = when the game took the file (it removes it at its poll: the wait for the game's
# look, apart from the run and the reply)
bench_wait(){ i=0; tk=; while ! bench_ack "$1" "$2" "$3"; do [ -z "$tk" ] && [ ! -e $R/awctl/cmd.txt ] && tk=$(date +%s%N)
  [ $i -ge $((1500*K)) ] && return 1
  i=$((i+1)); [ $((i%50)) = 0 ] && { alive || finish "FAIL emulator exited waiting for the acknowledgement of $2"; }
  sleep 0.02; done; [ -z "$tk" ] && tk=$(date +%s%N); :; }
bench_sum(){ sort -n -k${2:-2} "$1" | awk -v c=${2:-2} '{v[NR]=$c; s+=$c} END {if (!NR) {print "no commands"; exit}
  m = (NR % 2) ? v[(NR+1)/2] : (v[NR/2] + v[NR/2+1]) / 2; p = int(NR*0.9) + 1; if (p > NR) p = NR
  printf "median %s ms, p90 %d ms, worst %d ms, %d commands in %d ms: %.2f a second\n", m, v[p], v[NR], NR, s, s ? NR*1000/s : 0}'; }
rtt_run(){ bm=$1; bn=$2; bt=$3; bo=$R/logs/rtt-$bt.txt; : > $bo; k=1
  while [ $k -le $bn ]; do w=rtt-$bt-$k
    if [ "$bm" = batch ]; then printf 'awbatch begin %s steps 1\necho %s\nawbatch end %s\n' $w $w $w > $R/awctl/cmd.txt.tmp
    else printf 'echo %s\n' $w > $R/awctl/cmd.txt.tmp; fi
    bench_send $w; bs0=$(date +%s%N)
    bench_wait $bm $w 0/1 || finish "FAIL rtt $bt: no acknowledgement of $w in 30 s"
    bs1=$(date +%s%N); echo "$k $(( (bs1-bs0)/1000000 )) $(( (tk-bs0)/1000000 ))" >> $bo; k=$((k+1)); done
  log "rtt $bt ($bm, $bn commands one at a time): $(bench_sum $bo); taken by the game after $(bench_sum $bo 3 | sed 's/, [0-9]* commands in .*//')"; }
bulk_run(){ bm=$1; bn=$2; bt=$3; w=bulk-$bt; k=1; : > $R/awctl/cmd.txt.tmp
  if [ "$bm" = batch ]; then printf 'awbatch begin %s steps %s frame 8\n' $w $bn >> $R/awctl/cmd.txt.tmp; fi   # 8 steps a frame
  while [ $k -le $bn ]; do printf 'echo %s-%s\n' $w $k >> $R/awctl/cmd.txt.tmp; k=$((k+1)); done
  if [ "$bm" = batch ]; then printf 'awbatch end %s\n' $w >> $R/awctl/cmd.txt.tmp; fi
  [ "$(wc -c < $R/awctl/cmd.txt.tmp)" -le 4096 ] || finish "FAIL bulk $bt: its file is $(wc -c < $R/awctl/cmd.txt.tmp) bytes, over the command file's 4096"
  bench_send $w; bs0=$(date +%s%N)
  if [ "$bm" = batch ]; then bench_wait batch $w 0/$bn; else bench_wait folder $w-$bn; fi ||
    finish "FAIL bulk $bt: no acknowledgement of its last command in 30 s"
  bs1=$(date +%s%N); ms=$(( (bs1-bs0)/1000000 )); echo "$bn $ms $(( (tk-bs0)/1000000 ))" > $R/logs/bulk-$bt.txt
  if [ "$bm" = batch ]; then grep "^awx1 $w " $R/awctl/exec-trace.txt > $R/logs/batch-$w.trace 2>/dev/null; fi
  log "bulk $bt ($bm, $bn commands in one submission): $ms ms to the last acknowledgement, $(awk -v n=$bn -v ms=$ms 'BEGIN {printf "%.2f", ms ? n*1000/ms : 0}') a second"; }
# BATCH-STEPS-END
# MACRO-STEPS-BEGIN (MACRO-LIBRARY-73; tests/macros/README.md): the macro library's run path, the lines
# tools/macro_library.py session NAME writes (engine_smoke.py --macro NAME). "awdbg NAME N": the script's next N lines,
# as they stand, become the remote folder's awdbg/NAME.awdbg, where dbgscript looks for a script first; "awrec NAME N"
# the same for a recorded macro's recording, awdbg/NAME.awr (its text form; the game's recorder reads it there);
# "awpoint waypoints/NAME N" a waypoint file its macros name, awdbg/waypoints/NAME.awpoint, where dbg goto waypoint
# looks first (DBG-READMAP-ROUTE-77).
# "script NAME [timeout S] [continue]": "dbgscript run NAME" as typed at the console; a refusal of it, a run that does
# not end "done: completed" or no end within S seconds (600) and a minute fails the run. The game's result file
# (awctl/NAME.awdbg.result, "/" written as "-") is copied to logs/script-NAME.result and its done line logged. A result
# an earlier run of the same name left is moved aside first (NAME.awdbg.result.before-LINE), and that second run is then
# judged by its new result file only: the console is written apart from the file, so the first run's done line can still
# come after the second was sent (SESSION-SCRIPT-STALE-RESULT-79).
macro_name(){ case "$1" in ''|/*|*/|*..*|*//*|*[!A-Za-z0-9_/-]*) return 1;; esac; [ ${#1} -le 57 ]; }
awdbg_file(){ an=$1; ac=$2; ax=${3:-awdbg}; macro_name "$an" || finish "FAIL awdbg: not a script name: $an"
  case "$ac" in ''|*[!0-9]*) finish "FAIL awdbg $an: the line count is not a number: $ac";; esac
  af=$R/awctl/awdbg/$an.$ax; mkdir -p "$(dirname "$af")"; : > "$af"; ai=0
  while [ $ai -lt "$ac" ] && IFS= read -r al <&3; do printf '%s\n' "$al" >> "$af"; ai=$((ai+1)); done
  [ $ai -eq "$ac" ] || finish "FAIL awdbg $an: the script ended after $ai of its $ac lines"
  log "awdbg $an: $ac lines in awdbg/$an.$ax"; }
script_run(){ mn=$1; shift; mto=600; mco=; macro_name "$mn" || finish "FAIL script: not a script name: $mn"
  while [ $# -gt 0 ]; do case "$1" in
    timeout) mto=${2:-}; shift; [ $# -gt 0 ] && shift
      case "$mto" in ''|*[!0-9]*) finish "FAIL script $mn: timeout takes whole seconds";; esac;;
    continue) mco=" --continue"; shift;;
    *) finish "FAIL script $mn: not an option: $1";; esac; done
  mf=$(printf '%s' "$mn" | tr / -); mr=$R/awctl/$mf.awdbg.result; mm=$(clines); mt0=$(date +%s); md=
  mown=
  if [ -e "$mr" ]; then mown=1; mb=$mr.before-$mm; mi=2
    while [ -e "$mb" ]; do mb=$mr.before-$mm-$mi; mi=$((mi+1)); done
    mv "$mr" "$mb" 2>/dev/null
    [ ! -e "$mr" ] || finish "FAIL script $mn: the result of its earlier run could not be moved aside"; fi
  rc "dbgscript run $mn$mco"; log "script $mn sent (timeout $mto s)"; s=0
  while [ $s -lt $(( (mto+60)*K )) ]; do alive || finish "FAIL emulator exited running script $mn"
    mx=$(since "$mm" | grep -m 1 -e '^dbgscript: not ' -e '^dbgscript: a script or batch is running' -e "^dbgscript $mn.awdbg refused: ")
    [ -n "$mx" ] && { shot "script-$mf-refused"; finish "FAIL script $mn: $mx"; }
    if [ -z "$mown" ]; then md=$(since "$mm" | grep -m 1 "^dbgscript $mn.awdbg done: "); fi
    [ -n "$md" ] && break
    if grep -q '^end$' "$mr" 2>/dev/null; then md=$(grep -m 1 "^dbgscript $mn.awdbg done: " "$mr"); break; fi
    sleep 1; s=$((s+1)); done
  cp "$mr" $R/logs/script-$mf.result 2>/dev/null
  [ -n "$md" ] || { shot "script-$mf-no-end"; finish "FAIL script $mn: no end in $(( $(date +%s) - mt0 )) s (map $(st map), screen $(st screen))"; }
  log "script $mn: $md"
  case "$md" in *" done: completed ("*) log "script $mn: PASS after $(( $(date +%s) - mt0 )) s";;
    *) shot "script-$mf-fail"; finish "FAIL script $mn: $md";; esac; }
# MACRO-STEPS-END
# SCRIPT: a scripted session instead of the music and second-load steps (evidence shots, replays). One step per line:
# "cmd TEXT" console command, "key NAME" key press, "xdo ARGS" raw xdotool steps (mouse, held keys), "wait S" S seconds of game time (the game must keep running),
# "shot NAME" screenshot shots/NAME.png, "rec NAME" starts the clip shots/NAME.mp4, "recstop" ends it,
# "state KEY" logs that state value, "examine NAME" logs the stall examination of the running game (a baseline),
# "until map|screen|server NAME SECS", "until loaded SECS", "until journal QUEST N SECS" wait by condition (UNTIL-STEPS);
# "batch ID ... / steps / end" one batch of steps the game runs on its own frames (BATCH-STEPS above);
# "rtt folder|batch N TAG" and "bulk folder|batch N TAG" the channel benchmark (BATCH-STEPS above);
# "awdbg NAME N" / "awrec NAME N" / "script NAME [timeout S] [continue]" a script of the macro library run by name
# (MACRO-STEPS above);
# other lines are comments. Ends PASS
# when the game survives the whole script.
if [ -s $R/script.txt ]; then
  while IFS= read -r line <&3 || [ -n "$line" ]; do  # fd 3: ffmpeg (shot) reads stdin
    case "$line" in
    cmd\ *) rc "${line#cmd }";;
    key\ *) key "${line#key }"; log "key ${line#key }";;
    xdo\ *) xdo "${line#xdo }"; log "xdo ${line#xdo }";;
    wait\ *) play "${line#wait }" "script ($(st map))";;
    shot\ *) shot "${line#shot }"; log "shot ${line#shot } at local $(st local)";;
    rec\ *) rec "${line#rec }";;
    recstop) recstop;;
    state\ *) log "state ${line#state }: $(st ${line#state })";;
    # examine NAME: the stall examination on a game that runs (stall.py breaks in a few times, the game goes on): a
    # baseline of the tasks' waits and the handlers for a later stop to be read against (CHIM-SEYDA-BALMORA-LOAD-HANG-43)
    examine\ *) S=$( (python3 $R/stall.py 5 || echo 'STALL unknown: stall check could not run') 2>>$R/logs/stall-errors.txt | tail -n 1); log "examine ${line#examine }: $S";;
    walkto\ *) set -- ${line#walkto }; walk_to "$1" "$2" "$3";;
    waitfor\ *) set -- ${line#waitfor }; wait_for "$@";;
    boxes) boxes;;
    mark) M0=$(clines); log "mark at console line $M0";;
    saw\ *) set -- ${line#saw }; saw "$@";;
    topic\ *) topic "${line#topic }";;
    ask\ *) set -- ${line#ask }; ask "$@";;
    face\ *) set -- ${line#face }; face "$1" "$2" "$3";;
    aimed\ *) set -- ${line#aimed }; aimed "$1" "$2";;
    lookat\ *) look_at "${line#lookat }";;
    until\ *) set -- ${line#until }; until_step "$@";;
    batch\ *) set -- ${line#batch }; batch_run "$@";;
    rtt\ *) set -- ${line#rtt }; rtt_run "$@";;
    bulk\ *) set -- ${line#bulk }; bulk_run "$@";;
    awdbg\ *) set -- ${line#awdbg }; awdbg_file "$@";;
    awrec\ *) set -- ${line#awrec }; awdbg_file "$1" "$2" awr;;
    awpoint\ *) set -- ${line#awpoint }; awdbg_file "$1" "$2" awpoint;;
    script\ *) set -- ${line#script }; script_run "$@";;
    esac
    alive || finish "FAIL emulator exited after script step: $line"
  done 3< $R/script.txt
  [ "$(st screen)" = game ] && [ "$(st signon)" = 4 ] && [ "$(st world_leafs)" -gt 0 ] 2>/dev/null ||
    finish "FAIL scripted run ended outside play: map $(st map), signon $(st signon), world leaves $(st world_leafs)"
  finish "PASS script, $(st map) running, $(( $(date +%s) - t0 )) s"
fi
# GUARDS-BEGIN (ENGINE-REGRESSION-GUARDS-67, SAVE-AUTOSAVE-REGRESSED-67): SAVES=check, the default on the plain route
# from Seyda Neen (a full image, the gate's smoke): a character for the run first (the Hors preset in play, as
# dbg aw hors 0 makes it: released, so a map change may save), then every map change of the route must write its
# autosave within AUTOSAVE_WAIT s (30) of the map being in play, and at the end the save status must hold nothing back.
# The outdoor creatures are counted at Seyda Neen (the town map's, creatures) and at the wild stops (WILDS, region frame
# maps, and a walk from the first: the creatures near the player, sent and drawn, near_creatures; v0.0.71): none fails
# (CREATURES=known-gap only logs the count). Each stop takes a dbg netstat reading, which finish judges with the engine
# error lines (netover). SAVES=off skips all of it.
SAVES=${SAVES:-check}
{ [ "$MAP1" = seyda ] && [ "${START:-map}" = map ]; } || SAVES=off
case "$TP" in same\ *|view\ *|map:*) SAVES=off;; esac
# autosaved SINCE WHERE [fight-ok]: with fight-ok (the wild stops) a fight that holds the autosave is calmed and the
# autosave waited for again (fight_calm below); any other hold, and any hold without fight-ok, fails as before
autosaved(){ [ "$SAVES" = check ] || return 0; s=0
  while [ $s -lt $((${AUTOSAVE_WAIT:-30}*K)) ]; do alive || finish "FAIL emulator exited waiting for the autosave after $2"
    since "$1" | grep -q '^Saved Autosave' && { log "autosave after $2: $(since "$1" | grep '^Saved Autosave' | tail -n 1)"; return 0; }
    sleep 1; s=$((s+1)); done
  h=; if [ "$3" = fight-ok ]; then held "$2"
    if [ "$h" = "a fight is on" ]; then fight_calm "the autosave after $2"; s=0
      while [ $s -lt $((${AUTOSAVE_WAIT:-30}*K)) ]; do alive || finish "FAIL emulator exited waiting for the autosave after $2"
        since "$1" | grep -q '^Saved Autosave' && { log "autosave after $2 once the fight was calmed: $(since "$1" | grep '^Saved Autosave' | tail -n 1)"; fight_back "$2"; return 0; }
        sleep 1; s=$((s+1)); done
      held "$2"; fi; fi
  finish "FAIL no autosave within ${AUTOSAVE_WAIT:-30} s after $2 (ENGINE-REGRESSION-GUARDS-67)${h:+; the save status: held by $h}; the last save line: $(since "$1" | grep -E '^Save|^Saved|^Saves:' | tail -n 1)"; }
# SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71 (v0.0.71): at a wild stop of a full image creatures may attack on sight (the
# v0.0.71-dev2 delivery: three slaughterfish at the Bitter Coast stop), and the engine holds the autosave while a fight
# is on (aw_save.c autosave_hold), as it should; the gate's smoke image has no hostiles there, so only a delivery met it.
# held WHERE: what holds the autosave now, the save status's "Held by:" line (dbg save status), into h.
# fight_calm WHAT: notarget on (the aggro on sight, every second, skips a notarget player: aw_combat.c AW_CombatAggro, so
# the calm holds through the save's 3 s settle), then aw_combat_cmd calm as the stance case does; logged. fight_back
# WHERE: notarget off again once the save is written (only when fight_calm put it on), so the walk and the next stop
# meet their creatures as before. The creatures near the player are counted before (near_creatures): the fight is
# evidence of them.
held(){ hm=$(clines); rc "aw_save_status"; hs=0; h=
  while [ $hs -lt $((15*K)) ]; do alive || finish "FAIL emulator exited reading the save status at $1"; sleep 1; hs=$((hs+1))
    h=$(since "$hm" | sed -n 's/^Held by: //p' | tail -n 1); [ -n "$h" ] && break; done; }
fight_calm(){ fm=$(clines); rc "notarget"; rc "aw_combat_cmd calm"; sleep $((2*K))
  nt=$(since "$fm" | sed -n 's/^notarget //p' | tail -n 1)
  log "$1 is held: a fight is on (creatures attacked on sight); calmed: notarget ${nt:-no answer}, $(since "$fm" | grep '^Combat: everyone calms down' | tail -n 1 | sed 's/^Combat: //'); the autosave waited for again (SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71)"; }
fight_back(){ [ "$nt" = ON ] || return 0; fm=$(clines); rc "notarget"; sleep $((1*K)); nt=
  log "notarget again after $1: $(since "$fm" | grep '^notarget ' | tail -n 1)"; }
# The actors of an arrival join from a queue, a few a tick, nearest first (aw_actors.c SpawnQueued): gate 11306 counted
# 0 alive one second after the arrival in Seyda Neen with 53 actors still queued. So the count is asked again every
# 5 s until one is alive or CREATURES_WAIT s (60) have passed.
# creatures WHERE [GAP]: with GAP (a register id) the count is a known gap: asked for 10 s at most, logged, never failing;
# a count above none says the gap passes now (the register to check)
creatures(){ [ "$SAVES" = check ] || return 0; m=$(clines); rc "chim actors table"; rc "aw_sweep actors"
  s=0; n=; t=; w=; cw=${CREATURES_WAIT:-60}; [ -n "$2" ] && cw=10
  while [ $s -lt $((cw*K)) ]; do alive || finish "FAIL emulator exited counting the creatures at $1"
    [ $((s % (5*K))) = 0 ] && rc "chim actors creatures on"; sleep 1; s=$((s+1))
    n=$(since "$m" | sed -n 's/^Creatures on: \([0-9][0-9]*\) alive.*/\1/p' | tail -n 1)
    t=$(since "$m" | sed -n 's/.* queued \([0-9][0-9]*\),.* levelled \([0-9][0-9]*\) (kept picks [0-9]*, nothing \([0-9][0-9]*\).*/\2 levelled, \3 rolled nothing, \1 actors queued/p' | tail -n 1)
    w=$(since "$m" | sed -n 's/^ *actors: \(map [0-9]*, live [0-9]*\);.*/\1/p' | tail -n 1)
    [ -n "$n" ] && [ "$n" -gt 0 ] 2>/dev/null && [ -n "$t" ] && break; done
  log "creatures at $1: ${n:-no answer} alive after $s s; the actor table: ${t:-no answer}; dbg sweep actors: ${w:-no answer} ($(since "$m" | grep '^SWEEP RESULT' | tail -n 1 | cut -d' ' -f3-4))"
  if [ -n "$2" ]; then
    if [ "${n:-0}" -gt 0 ] 2>/dev/null; then log "known gap $2 passes now at $1: check the register"
    else log "known gap $2 at $1: still no creature alive"; fi; return 0; fi
  [ "${CREATURES:-check}" = known-gap ] && return 0
  [ -n "$n" ] || finish "FAIL no answer to chim actors creatures at $1"
  [ "$n" -gt 0 ] || finish "FAIL no outdoor creature alive at $1 within ${CREATURES_WAIT:-60} s (ENGINE-REGRESSION-GUARDS-67, OUTDOOR-CREATURES-MISSING-66); the actor table: ${t:-no answer}"; }
# near_creatures WHERE (OUTDOOR-CREATURES-MISSING-66, SMOKE-WILD-STOP-IN-TOWN-71; v0.0.71): a wild stop is a region
# frame map (vf*: a town map's cells are not the wild), and there at least one creature is alive within NEAR local units
# of the player (2048, one cell), was sent to the client in the last frame message and is in its draw list: the engine's
# "chim actors creatures near" (aw_actors.c CreaturesNear), asked every 5 s until one is drawn or CREATURES_WAIT s (60)
# have passed (the queue spawns a few a tick, the nearest first). CREATURES=known-gap only logs the count.
near_creatures(){ [ "$SAVES" = check ] || return 0
  case "$(st server)" in vf[0-9]*) ;; *) finish "FAIL $1 is not in the wild: the map $(st server) is not a region frame map (SMOKE-WILD-STOP-IN-TOWN-71)";; esac
  m=$(clines); s=0; nl=; na=; ns=; nd=; cw=${CREATURES_WAIT:-60}
  while [ $s -lt $((cw*K)) ]; do alive || finish "FAIL emulator exited counting the creatures near the player at $1"
    [ $((s % (5*K))) = 0 ] && rc "chim actors creatures near ${NEAR:-2048}"; sleep 1; s=$((s+1))
    nl=$(since "$m" | grep '^Creatures near: ' | tail -n 1)
    na=$(echo "$nl" | sed -n 's/^Creatures near: \([0-9][0-9]*\) alive within .*/\1/p')
    ns=$(echo "$nl" | sed -n 's/.* units of the player (\([0-9][0-9]*\) sent to the client in the last frame, .*/\1/p')
    nd=$(echo "$nl" | sed -n 's/.* in the last frame, \([0-9][0-9]*\) in its draw list).*/\1/p')
    [ -n "$nd" ] && [ "$nd" -gt 0 ] 2>/dev/null && break; done
  log "creatures near the player at $1 after $s s: ${nl:-no answer}"
  [ "${CREATURES:-check}" = known-gap ] && return 0
  [ -n "$na" ] && [ -n "$ns" ] && [ -n "$nd" ] || finish "FAIL no answer to chim actors creatures near at $1 (OUTDOOR-CREATURES-MISSING-66)"
  [ "$na" -gt 0 ] || finish "FAIL no creature alive within ${NEAR:-2048} units of the player at $1 within $cw s (OUTDOOR-CREATURES-MISSING-66): ${nl#Creatures near: }"
  [ "$ns" -gt 0 ] || finish "FAIL $na creatures alive near the player at $1, none sent to the client (OUTDOOR-CREATURES-MISSING-66): ${nl#Creatures near: }"
  [ "$nd" -gt 0 ] || finish "FAIL $ns creatures near the player at $1 sent to the client, none in its draw list (OUTDOOR-CREATURES-MISSING-66): ${nl#Creatures near: }"; }
# walk_north UNITS WHERE: the player walks UNITS map-local units north from where it stands (noclip on, so no slope or
# wall stops it; the engine's own walk, aw_view walk), as a player who leaves the arrival: the CHIM window joins the cells
# ahead as it moves. North, because east of the Bitter Coast stop lies the Seyda Neen town map (gate 14791 walked into
# it). Up to 90 s (gate 14791: 46 s for 2048 units); where it got to is logged (the count after it is the check)
walk_north(){ set -- "$1" "$2" $(st local); m=$(clines); rc "noclip"; sleep 1
  rc "aw_view walk ${3%.*} $(( ${4%.*} + $1 ))"; s=0
  while [ $s -lt $((90*K)) ]; do alive || finish "FAIL emulator exited walking from $2"; sleep 1; s=$((s+1))
    since "$m" | grep -q 'Walk to: reached' && break; done
  rc "aw_view walk off"; rc "noclip"; log "walk from $2: $1 units north from local $3 $4 in $s s, now local $(st local) ($(st server))"; }
# netstat_at WHERE: a dbg netstat reading at a stop (its fullest frame and its frame messages not sent are judged by
# finish, netover); logged with the stop's name. SMOKE-NETSTAT-READING-NEVER-READ-71 (v0.0.71): the engine prints
# "Since then: ..." (sv_main.c SV_NetStat_f, since v0.0.67-dev3); the smoke looked for "Since the map started", a line
# no engine since prints, so every reading logged empty and netover judged nothing
netstat_at(){ [ "$SAVES" = check ] || return 0; m=$(clines); rc "aw_netstat"; sleep $((2*K))
  log "netstat at $1: $(since "$m" | grep '^Since then: ' | tail -n 1 | cut -c1-220)"; }
# tp_to X Y WHAT: dbg tp to a wild point, until the server runs another map than now (150 s)
tp_to(){ was=$(st server); rc "dbg tp $1 $2"; s=0; while [ $s -lt $((150*K)) ]; do alive || finish "FAIL emulator exited after dbg tp $1 $2"
    [ "$(st server)" != "$was" ] && [ -n "$(st server)" ] && [ "$(st server)" != none ] && break; sleep 1; s=$((s+1)); done
  [ $s -lt $((150*K)) ] || stall "dbg tp $1 $2 ($3) did not load a map (server $(st server))"; inplay "$3 ($(st server))"; }
if [ "$SAVES" = check ]; then
  # the creatures of Seyda Neen as the map's first load joins them, then again after the test character's preset reloads
  # the same map: a hard check since the engine joins a map spawned again under its own name (gates 11306 and 11307
  # found none after the reload, ACTOR-TABLE-SAME-MAP-RELOAD-67, logged as a known gap until the fix)
  creatures "Seyda Neen"
  M=$(clines); rc "aw_debug_hors 0"; s=0
  while [ $s -lt $((150*K)) ]; do alive || finish "FAIL emulator exited making the Hors preset"
    since "$M" | grep -q '^Scene ready: seyda' && break; sleep 1; s=$((s+1)); done
  since "$M" | grep -q '^Created Hors' || finish "FAIL dbg aw hors 0 made no character: $(since "$M" | grep -i hors | tail -n 1)"
  inplay "Seyda Neen as Hors"; autosaved "$M" "the Hors preset's arrival in Seyda Neen"
  creatures "Seyda Neen after the preset's reload"
  netstat_at "Seyda Neen"
  # PLAYER-READY-MOVEMENT-39: the third-person stance after a blow (STANCE-STEPS above), outside the census office
  stance_check
fi
# GUARDS-END
a=$(status); [ -n "$a" ] || stall "no answer to aw_music_status in $MAP1"
sleep $((5*K)); b=$(advance "$a")
[ -n "$a" ] && [ -n "$b" ] && [ "$b" -gt "$a" ] || finish "FAIL music not reading in $MAP1 (reads $a -> $b over ${MUSIC_WAIT:-45} s)"
log "music on: reads $a -> $b"
rc "aw_music_status off"; sleep $((3*K)); grep -q "Background music off" $R/awctl/console.log || finish "FAIL dbg music off not confirmed"
play 5 "music off"; e=$(status); [ -n "$e" ] || stall "no answer to aw_music_status with the music off"
case "$TP" in
same\ *)  # a one-area image (MiniWind of one CHIM frame): teleport inside MAP1 (e.g. past the narrow +/-4,096 range)
  rc "dbg tp ${TP#same }"; sleep $((10*K)); alive || finish "FAIL emulator exited after dbg tp ${TP#same }"
  [ "$(st server)" = "$MAP1" ] || finish "FAIL dbg tp ${TP#same } left $MAP1 (server $(st server))";;
view\ *)  # a one-area image: noclip and aw_view to a LOCAL point X Y Z of MAP1; the client view must arrive there,
  # through the network coordinates (a narrow engine wraps past +/-4,096)
  set -- ${TP#view }; rc "noclip"; sleep $((2*K)); rc "aw_view $1 $2 $3 ${4:-0} 0"; sleep $((10*K))
  alive || finish "FAIL emulator exited after aw_view $1 $2 $3"
  [ "$(st server)" = "$MAP1" ] || finish "FAIL aw_view left $MAP1 (server $(st server))"
  set -- $1 $2 $(st local); dx=$(( $3 - $1 )); dy=$(( $4 - $2 ))
  [ ${dx#-} -le 64 ] && [ ${dy#-} -le 64 ] || finish "FAIL view at local $3 $4, not $1 $2 (network coordinates)"
  log "view: local $3 $4 (asked $1 $2)";;
map:*)  # a one-town image: the second load is another map it holds
  rc "map ${TP#map:}"; s=0; while [ $s -lt $((150*K)) ]; do alive || finish "FAIL emulator exited after map ${TP#map:}";
  [ "$(st server)" != "$MAP1" ] && [ -n "$(st server)" ] && [ "$(st server)" != none ] && break; sleep 1; s=$((s+1)); done
[ $s -lt $((150*K)) ] || stall "map ${TP#map:} did not load a map (server $(st server))";;
*)
# REPEAT: the map change runs REPEAT times (back to MAP1 with "map MAP1" in between), so an intermittent hang
# fails the smoke instead of passing on a lucky run (CHIM-SEYDA-BALMORA-LOAD-HANG-43).
r=1; while :; do
M=$(clines); rc "dbg tp $TP"; s=0; while [ $s -lt $((150*K)) ]; do alive || finish "FAIL emulator exited after dbg tp $TP (load $r of $REPEAT)";
  [ "$(st server)" != "$MAP1" ] && [ -n "$(st server)" ] && [ "$(st server)" != none ] && break; sleep 1; s=$((s+1)); done
[ $s -lt $((150*K)) ] || stall "dbg tp $TP did not load a map (server $(st server), load $r of $REPEAT)"
[ $r -ge $REPEAT ] && break
inplay "the second load ($(st server), load $r of $REPEAT)"; autosaved "$M" "the load of $(st server) ($r of $REPEAT)"; sleep $((3*K)); r=$((r+1))
M=$(clines); rc "map $MAP1"; loaded "$MAP1"; inplay "$MAP1 again (before load $r of $REPEAT)"; autosaved "$M" "$MAP1 again (before load $r of $REPEAT)"; sleep $((3*K))
done; log "map change ran $r times";;
esac
inplay "the second load ($(st server))"; autosaved "${M:-0}" "the last load of $(st server)"; netstat_at "$(st server)"
M2=$(st server); play $PLAY "$(st server) (music off)"; shot map2
c=$(status); [ -n "$c" ] || stall "no answer to aw_music_status after the second load"
[ "$c" = "$e" ] || finish "FAIL music read while off (reads $e -> $c)"
rc "aw_music_status on"; sleep $((3*K)); d=$(advance "$c")
[ -n "$d" ] && [ "$d" -gt "${c:-0}" ] || finish "FAIL music did not read again after dbg music on (reads $c -> $d over ${MUSIC_WAIT:-45} s)"
play 5 "music on again"
# ENGINE-REGRESSION-GUARDS-67, OUTDOOR-CREATURES-MISSING-66 (v0.0.71): the wild stops, after the music's checks in the
# second map. The one stop before (-13677 -61720, cell -2 -8) lay inside the Seyda Neen town map and its count was every
# creature edict of that map, so a build with no creature near the player in the wild passed (SMOKE-WILD-STOP-IN-TOWN-71;
# the maintainer met none on v0.0.70-dev7 while every smoke said "creatures alive outdoors"). Now each stop of WILDS
# (global x y pairs; default the Bitter Coast, cell -4 -9, and the Ascadian Isles spot of the maintainer's v0.0.70-dev7
# game, cell -2 -6, on dry land: gate 14792's second stop by Pelagiad landed in the water, where no autosave is written)
# must load a region frame map, and
# there, and again after a walk of WALK local units north from the first stop (2048, one cell; 0: none), creatures must be
# alive near the player, sent to the client and in its draw list (near_creatures); then the stop's autosave and its
# dbg netstat reading. The creatures are counted before the autosave is waited for: creatures that attack on sight hold
# the autosave while the fight is on, and the stop calms that fight for the save (SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71).
if [ "$SAVES" = check ]; then set -- ${WILDS:--27852 -70431 -9817 -48542}; ws=1
  while [ $# -ge 2 ]; do M=$(clines); tp_to "$1" "$2" "wild stop $ws"; shift 2
    near_creatures "wild stop $ws ($(st server))"; autosaved "$M" "wild stop $ws ($(st server))" fight-ok
    if [ $ws = 1 ] && [ "${WALK:-2048}" != 0 ]; then walk_north "${WALK:-2048}" "wild stop 1"
      near_creatures "wild stop 1 after a walk of ${WALK:-2048} units north ($(st server))"; fi
    netstat_at "wild stop $ws"; ws=$((ws+1)); done; fi
# ENGINE-REGRESSION-GUARDS-67: at the end nothing may hold the autosave back (dbg save status, SAVE-AUTOSAVE-REGRESSED-67);
# a fight the last wild stop's creatures started is calmed first, as at the stops (SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71)
if [ "$SAVES" = check ]; then m=$(clines); held "the end"
  if [ "$h" = "a fight is on" ]; then fight_calm "the save status at the end"; m=$(clines); held "the end"; fight_back "the end"; fi
  log "save status at the end: held by ${h:-no answer}; $(since "$m" | grep -E '^autosaves -> |^Last save:' | tr '\n' ' ')"
  [ "$h" = nothing ] || finish "FAIL the save status at the end: held by ${h:-no answer} (ENGINE-REGRESSION-GUARDS-67)"; fi
finish "PASS boot, $MAP1 and ${M2:-$(st server)} loaded, music reads $a -> $b, off (reads stayed $c), on again ($c -> $d)$([ "$SAVES" = check ] && echo ", $((ws-1)) wild stops and a walk with creatures alive near the player and drawn (the last in $(st server)), an autosave on every map change")${SKP:-}, $(( $(date +%s) - t0 )) s"
'''


# The emulator side of a stalled load (CHIM-SEYDA-BALMORA-LOAD-HANG-43), written to OUT/stall.py and run by PROBE's
# stall step with the FS-UAE monitor on: break in (Alt+D), sample the program counter once a second, walk exec's
# task lists and look for the file-system request the game waits on. One line on stdout:
# "STALL <class>: <details>"; class "emulator-disk" = every sample in Kickstart's idle loop (STOP) and the game
# process waiting on SIGF_DOS with its request taken by a file-system handler that never answered.
STALL_PY = r'''#!/usr/bin/env python3
import os, re, subprocess, sys, time
R = '/out'
LOG = R + '/logs/fsuae.log'
FIFO = R + '/dbg.in'
IDLE = (0xF81460, 0xF81480)     # Kickstart 3.1 exec idle loop (STOP)
PROMPT = re.compile(r'(?:^|\r?\n)>(.*)')


def tail_from(pos):
    with open(LOG, 'rb') as f:
        f.seek(pos)
        return f.read().decode('latin-1', 'replace')


def size():
    try:
        return os.path.getsize(LOG)
    except OSError:
        return 0


def prompts(text, sent=None):
    """STALL-PROBE-PROMPT-LOG-LINE-66 (repeat3, 15 November 2026): the debugger's prompts in text, every line that
    starts with '>'. The emulator's own log lines can follow a prompt on the same line (">need_metadata_file 6
    WF_ALWAYS WF_EXISTS" did), so the prompt is not required to end the text; the echo of the command just sent
    (">d") is not a prompt."""
    return [m for m in PROMPT.finditer(text) if sent is None or m.group(1).strip() != sent.strip()]


def wait_prompt(pos, timeout=20, sent=None):
    end = time.time() + timeout
    while time.time() < end:
        text = tail_from(pos)
        if prompts(text, sent):
            return text
        time.sleep(0.15)
    return None


def cmd(text, timeout=20):
    pos = size()
    with open(FIFO, 'w') as f:
        f.write(text + '\n')
    return wait_prompt(pos, timeout, sent=text) or ''


paused = False      # the emulator is stopped in its debugger (a break-in answered); main() resumes it whatever happens


def break_in():
    """Alt+D into the emulator's debugger; True when its prompt answered. When the debugger did activate (its log
    line is there) and no prompt could be read, the emulator is resumed before giving up: the repeat3 examination
    left it paused in the debugger for the rest of the session, which then read as a stop of the game."""
    global paused
    w = subprocess.run(['xdotool', 'search', '--name', 'FS-UAE'], capture_output=True, text=True).stdout.split()
    if not w:
        return False
    pos = size()
    for a in (['windowfocus', '--sync', w[0]], ['keydown', 'Alt_L'], ['key', '--delay', '150', 'd'], ['keyup', 'Alt_L']):
        subprocess.run(['xdotool'] + a, capture_output=True)
    if wait_prompt(pos) is not None:
        paused = True
        return True
    if 'Activated debugger' in tail_from(pos):
        paused = True
        resume()
    return False


def state_values():
    """realtime and ticks from the game's state file, or None when it has no end line (a write in progress, or one
    that never finished). The file's content is the measure of a running game; its modification time is not: through
    the emulator container's bind mount the time lagged by minutes in repeat3 (STALL-PROBE-PROMPT-LOG-LINE-66)."""
    try:
        lines = open(R + '/awctl/state.txt', encoding='latin-1').read().splitlines()
    except OSError:
        return None
    if not lines or lines[-1].strip() != 'end':
        return None
    v = dict(l.split(None, 1) for l in lines if ' ' in l)
    return v.get('realtime', '?'), v.get('ticks', '?')


def state_note(before, after):
    """One phrase on the state file over the examination: moving = the game runs."""
    if before is None and after is None:
        return 'state file unreadable (no end line: a write in progress or never finished)'
    if before is None or after is None:
        return 'state file %s during the examination' % ('appeared' if before is None else 'went unreadable')
    moved = before != after
    return 'state file realtime %s -> %s, ticks %s -> %s over the examination (%s)' % (
        before[0], after[0], before[1], after[1], 'the game runs' if moved else 'unchanged: the game is stopped')


def resume():
    global paused
    with open(FIFO, 'w') as f:
        f.write('g\n')
    paused = False


def mread(addr, n):
    out = bytearray()
    for line in cmd('m $%08X !%d' % (addr, (n + 15) // 16)).splitlines():
        parts = line.split()
        if not parts or not re.fullmatch(r'[0-9A-Fa-f]{8}', parts[0]):
            continue
        for p in parts[1:]:
            if not re.fullmatch(r'[0-9A-Fa-f]{4}', p):
                break
            out += bytes.fromhex(p)
    return bytes(out[:n])


def be32(b, o):
    return int.from_bytes(b[o:o + 4], 'big') if len(b) >= o + 4 else 0


ACTIONS = {8: 'LOCATE_OBJECT', 15: 'FREE_LOCK', 16: 'DELETE_OBJECT', 23: 'EXAMINE_OBJECT', 24: 'EXAMINE_NEXT',
           29: 'PARENT', 82: 'READ', 87: 'WRITE', 1004: 'FINDUPDATE', 1005: 'FINDINPUT', 1006: 'FINDOUTPUT',
           1007: 'END', 1008: 'SEEK', 1022: 'SET_FILE_SIZE', 1027: 'IS_FILESYSTEM'}


def pending(game, queues):
    """SMOKE-INPLAY-UNSAMPLED-63 / SMOKE-STALL-LABEL-INFERRED-60: the game's file request read from the ports, not
    inferred from its stack. game: the game task tuple (node at [1]); queues: {port owner name: [(packet, dp_Port,
    dp_Type, dp_Arg1)]}, the game's own reply port under 'Initial CLI'. Returns (handler or None, text)."""
    if not game:
        return None, 'game task not found'
    reply = game[1] + 0x5C
    back = [q for q in queues.get('Initial CLI', [])]
    if back:
        p = back[0]
        return 'Initial CLI', 'the reply to %s (arg1 $%08X) is on the game\'s port but the game still waits: ' \
            'the completion signal was lost' % (ACTIONS.get(p[2], 'type %d' % p[2]), p[3])
    for name, msgs in sorted(queues.items()):
        for p in msgs:
            if name != 'Initial CLI' and p[1] == reply:
                return name, 'request %s (arg1 $%08X, packet $%08X) queued on %s\'s port, not taken' % (
                    ACTIONS.get(p[2], 'type %d' % p[2]), p[3], p[0], name)
    return None, 'no request of the game queued on any handler port (taken by a handler, or the call is not a file call)'


def task_state(t):
    """'wait', 'ready' or 'running' for a task tuple: its 5th element (STALL-PROBE-RUNNING-GAME-66); a 4-tuple came
    from the Wait list, as every task did before the running task was read."""
    return t[4] if len(t) > 4 else 'wait'


def handler_states(tasks, labels=None):
    """STALL-PROBE-RUNNING-GAME-66: what every other process waits on, from its wait mask against its packet port's
    signal bit (the 6th tuple element, None when not read): 'idle on its port' = it waits for new packets, so it holds
    none of the game's; 'busy (waits $MASK, not its port bit N)' = it has taken a request and waits for something else
    (its device, or the emulator's host-side worker behind a directory drive); 'running' or 'ready' = it works. The
    whole mask is printed when more than the port bit is in it (the emulator's directory-drive handler waits for its
    port AND the host side's completion signal, so "on its port" alone cannot tell packets from a host reply: the
    repeat2 stop of 15 November 2026). labels: {unit name: what it serves} from the emulator's log. A waiting task
    whose received signals (the 7th element) include a waited one was signalled and not woken: said so."""
    out = []
    for t in tasks:
        if not t[3] or t[0] == 'Initial CLI' or len(t) < 6 or t[5] is None:
            continue
        name = t[0] + (' (%s)' % labels[t[0]] if labels and t[0] in labels else '')
        state = task_state(t)
        if state != 'wait':
            out.append('%s %s' % (name, state))
            continue
        bit = 1 << t[5]
        if t[2] == bit:
            s = '%s idle on its port' % name
        elif t[2] & bit:
            s = '%s idle on its port (waits $%08X)' % (name, t[2])
        else:
            s = '%s busy (waits $%08X, not its port bit %d)' % (name, t[2], t[5])
        recvd = t[6] if len(t) > 6 else 0
        if recvd & t[2]:
            s += ' SIGNALLED BUT ASLEEP ($%08X received)' % (recvd & t[2])
        out.append(s)
    return out[:10]


def stack_packet(s, base, reply):
    """CHIM-SEYDA-BALMORA-LOAD-HANG-43 (the repeat2 stop of 15 November 2026: every traced call finished, so the stuck
    call was one the wrappers do not see): the game's DOS packet read off its own stack bytes s (read from address
    base). dos.library builds a StandardPacket there: sp_Msg (20 bytes) then sp_Pkt, with sp_Msg.ln_Name = &sp_Pkt,
    dp_Link = &sp_Msg and dp_Port = the caller's reply port. Returns (type, res1, res2, arg1, arg2, arg3) or None."""
    for o in range(20, len(s) - 32, 2):
        if be32(s, o) == base + o - 20 and be32(s, o - 20 + 10) == base + o and be32(s, o + 4) == reply:
            return tuple(be32(s, o + k) for k in (8, 12, 16, 20, 24, 28))
    return None


def stack_message_status(s, base, reply):
    """The second word of the game's StandardPacket message (sp_Msg + 4, found as stack_packet finds the packet), or
    None. The emulator's directory-drive handler keeps a command's state there while the command is on its own queue
    (FS-UAE filesys.asm, FSML_Enqueue): 0 = handed to the host side, 1 = queued unstarted, -1 = the host side finished
    it (filesys.cpp filesys_iteration) and it waits for the handler's reply pass, which a dummy message from the
    interrupt starts. CHIM-SEYDA-BALMORA-LOAD-HANG-43: a stop with the results filled in and -1 here is the host side's
    completion whose interrupt request was lost (the word uae_int_requested, written without atomic operations by the
    host thread and the emulator thread in FS-UAE 3.1.66)."""
    for o in range(20, len(s) - 32, 2):
        if be32(s, o) == base + o - 20 and be32(s, o - 20 + 10) == base + o and be32(s, o + 4) == reply:
            v = be32(s, o - 20 + 4)
            return v - (1 << 32) if v & 0x80000000 else v
    return None


def status_text(status):
    """One phrase for stack_message_status; '' for None."""
    if status is None:
        return ''
    if status == -1:
        return ("; the handler's word for it is -1: the emulator's host side finished the request and the handler was "
                "never told (the directory drive's lost interrupt request, CHIM-SEYDA-BALMORA-LOAD-HANG-43)")
    if status == 0:
        return "; the handler's word for it is 0: handed to the emulator's host side, not finished"
    if status == 1:
        return "; the handler's word for it is 1: queued by the handler, not started"
    return "; the handler's word for it is $%08X (not a directory-drive queue word)" % (status & 0xFFFFFFFF)


def name_addr(pk):
    """The address of the name an open, lock or delete packet carries (pk from stack_packet), or None for other
    packets: LOCATE_OBJECT and DELETE_OBJECT name it in arg2, the FIND* opens in arg3. Both are BCPL pointers (the byte
    address divided by 4), so the address is the value times 4. CHIM-SEYDA-BALMORA-LOAD-HANG-43: until 16 November
    2026 the raw value was read as the address, so the stop of the A/B (FINDINPUT, arg3 $106D9863) printed no name."""
    if not pk or pk[0] not in (8, 16, 1004, 1005, 1006):
        return None
    return ((pk[4] if pk[0] in (8, 16) else pk[5]) << 2) & 0xFFFFFFFF


def bstr(b):
    """The text of a BCPL string read as bytes b (a length byte, then the characters); None when empty, or when the
    length runs past the bytes read (not a string)."""
    if not b or not b[0] or 1 + b[0] > len(b):
        return None
    return b[1:1 + b[0]].decode('latin-1', 'replace')


def packet_text(pk, name=None, status=None):
    """One phrase for the packet stack_packet found; name: the BSTR an open, lock or delete names (read separately);
    status: stack_message_status (the handler's word for the command, None when not read)."""
    if not pk:
        return None
    signed = lambda v: v - (1 << 32) if v & 0x80000000 else v
    return "the game's packet on its stack: %s%s (arg1 $%08X, arg2 $%08X, arg3 %d; res1 %d, res2 %d)%s" % (
        ACTIONS.get(pk[0], 'type %d' % pk[0]), " of '%s'" % name if name else '', pk[3], pk[4], signed(pk[5]),
        signed(pk[1]), signed(pk[2]), status_text(status))


def unit_labels(text):
    """{unit: what it serves} from the emulator's start-up log: FS-UAE mounts a host folder as a virtual unit named
    DHn ("FS: mounted virtual unit DH2 (/out/awctl)"), so the remote-console folder's handler is DHn, not AWCTL."""
    return {m.group(1): 'the remote-console folder %s' % m.group(2)
            for m in re.finditer(r'FS: mounted virtual unit (\w+) \((/\S*awctl\S*)\)', text)}


def classify(pcs, tasks, stack, queues=None, running=None, state_age=None, labels=None, packet=None):
    """pcs: sampled program counters; tasks: [(name, node, sigwait, is_process[, list, port signal bit, received])];
    stack: the game's stack words; queues: the message ports read (see pending), None when they could not be read;
    running: the name of ExecBase's ThisTask at the examination (None when not read); state_age: seconds since the
    game last wrote its state file (None when unknown); labels: unit_labels(); packet: packet_text() of the game's
    packet found on its stack. Returns (class, details)."""
    idle = [p for p in pcs if IDLE[0] <= p < IDLE[1]]
    game = next((t for t in tasks if t[0] == 'Initial CLI'), None)
    lists = {t[1] + 0x5C + 0x14: t[0] for t in tasks if t[3] and t[0] != 'Initial CLI'}
    holder = next((lists[w] for w in stack if w in lists), None)
    named, text = pending(game, queues) if queues is not None else (None, 'ports not read')
    # STALL-PROBE-RUNNING-GAME-66: a task waits only while it sits in exec's Wait list. The running task is in no list
    # (ExecBase's ThisTask names it) and a ready one is between two frames; on both, tc_SigWait is the mask of its LAST
    # wait, so "waits on SIGF_DOS" read from it alone was false (the v0.0.66-dev4 and dev6 journey stops: the processor
    # in game code in every sample, the state file moving, and the game read as waiting or as a missing task).
    waiting = False
    if game and task_state(game) == 'wait':
        waiting = bool(game[2] & 0x100)
        what = 'waits on SIGF_DOS' if waiting else 'waits on $%08X, not in a file call' % game[2]
        if len(game) > 6 and game[6] & game[2]:
            what += ' SIGNALLED BUT ASLEEP ($%08X received)' % (game[6] & game[2])
    elif game:
        what = ('is the running task' if task_state(game) == 'running' else 'is ready to run') + ', not in a file call'
    elif running == 'Initial CLI':
        what, text = 'is the running task, not in a file call', 'the game runs; no request pending'
    else:
        what = "task not found in exec's lists"
    parts = ['pc %d of %d samples in exec idle' % (len(idle), len(pcs)), 'game %s' % what, 'pending: %s' % text,
             'stack scan (inferred): request held by %s' % (holder or 'none found')]
    if packet:
        parts.append(packet)
    if isinstance(state_age, str):
        parts.append(state_age)
    elif state_age is not None:
        parts.append('state file written %.0f s before the examination' % state_age)
    handlers = handler_states(tasks, labels)
    if handlers:
        parts.append('handlers: ' + ', '.join(handlers))
    details = '; '.join(parts)
    # the stall proper: nothing computes, the game sleeps in a file call, and someone holds its request: the stack's
    # word, a port's queue, or a handler that waits on something other than its own packet port (the device below it)
    if pcs and len(idle) == len(pcs) and waiting and (holder or named or any(' busy ' in h for h in handlers)):
        return 'emulator-disk', details
    # ARRIVAL-LONG-FRAME-DEV6-59: three samples or more and none in exec idle: the processor is working (a long run of
    # file and game work inside one frame), not a request nobody answers
    if len(pcs) >= 3 and not idle:
        return 'busy', details
    return 'unknown', details


LT_OPS = {1: 'open', 2: 'read', 3: 'seek', 4: 'close', 5: 'write'}
LT_HEADER, LT_ENTRY = 24, 64


def ring_lines(raw):
    """LOAD-HANG-WATCHDOG-62: the engine's load trace ring (aw_loadtrace.c layout) read from memory -> (lines oldest
    first, the unfinished calls). Header: AWLTRACE, count, entries, entry size, started; entry: t0, t1 (0xFFFFFFFF
    not finished), bytes, result, op, stage[11], name[36]."""
    if len(raw) < LT_HEADER or raw[:8] != b'AWLTRACE':
        return [], []
    count, entries, size = be32(raw, 8), be32(raw, 12), be32(raw, 16)
    if size != LT_ENTRY or not 0 < entries <= 1024:
        return [], []
    lines, open_ = [], []
    for seq in range(max(1, count - entries + 1), count + 1):
        o = LT_HEADER + ((seq - 1) % entries) * LT_ENTRY
        e = raw[o:o + LT_ENTRY]
        if len(e) < LT_ENTRY:
            break
        t0, t1, nbytes, result = be32(e, 0), be32(e, 4), be32(e, 8), be32(e, 12)
        nbytes -= (nbytes >> 31) << 32
        result -= (result >> 31) << 32
        stage = e[17:28].split(b'\x00')[0].decode('latin-1', 'replace')
        name = e[28:64].split(b'\x00')[0].decode('latin-1', 'replace')
        head = 'LT %d %s %s %s %d bytes' % (seq, stage, LT_OPS.get(e[16], '?'), name, nbytes)
        if t1 == 0xFFFFFFFF:
            lines.append('%s, at %d ms, NOT FINISHED' % (head, t0))
            open_.append(lines[-1])
        else:
            lines.append('%s -> %d, at %d ms, %d ms' % (head, result, t0, (t1 - t0) & 0xFFFFFFFF))
    return lines, open_


def load_trace():
    """The ring named by the console's last "Load trace on: ring at $ADDR" line, read with the monitor (the game is
    stopped); its lines go to logs/loadtrace-at-stop.txt. Returns the summary for the STALL line ('' when off).
    Read whenever the console names a ring (a session script's "aw_loadtrace 1" turns it on as well as --load-trace,
    which also sets LOADTRACE=1; STALL-PROBE-RUNNING-GAME-66)."""
    try:
        text = open(R + '/awctl/console.log', encoding='latin-1').read()
    except OSError:
        text = ''
    found = re.findall(r'Load trace on: ring at \$([0-9A-Fa-f]{8})', text)
    if not found:
        return '; load trace: no ring address on the console' if os.environ.get('LOADTRACE') == '1' else ''
    raw = mread(int(found[-1], 16), LT_HEADER + 128 * LT_ENTRY)
    lines, open_ = ring_lines(raw)
    with open(R + '/logs/loadtrace-at-stop.txt', 'w') as f:
        f.write('\n'.join(lines) + '\n')
    if not lines:
        return '; load trace: ring at $%s not readable' % found[-1]
    return '; load trace: %d calls kept, last %s; not finished: %s' % (
        len(lines), lines[-1], ' | '.join(open_[-3:]) or 'none')


def main():
    """The examination, crash-proof (the repeat4 session of 15 November 2026: it failed after a break-in, its error
    went to /dev/null, and the emulator stayed paused in the debugger): whatever fails, a paused emulator is resumed in
    the end, the failure is one STALL line that names the exception, and the traceback goes to stderr, which the probe
    keeps in logs/stall-errors.txt (STALL-PROBE-PROMPT-LOG-LINE-66)."""
    try:
        examine()
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('STALL unknown: the examination failed after %s: %s: %s (logs/stall-errors.txt has the traceback)'
              % ('a break-in' if paused else 'no break-in', type(e).__name__, e))
    finally:
        if paused:
            try:
                resume()
            except Exception:
                pass


def examine():
    pcs = []
    state_before = state_values()
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 5):
        if not break_in():
            continue
        m = re.search(r'^([0-9A-Fa-f]{8}) ', cmd('d').strip(), re.M)
        if m:
            pcs.append(int(m.group(1), 16))
        resume(); time.sleep(1)
    tasks, stack, running, labels, packet = [], [], None, {}, None
    time.sleep(1)   # the game writes its state file twice a second: its content moving tells a running game from a stopped one
    state_age = state_note(state_before, state_values())
    try:   # the emulator's mount lines come at start-up: the first part of its log is enough
        with open(LOG, 'rb') as f:
            labels = unit_labels(f.read(4 << 20).decode('latin-1', 'replace'))
    except OSError:
        pass
    if break_in():
        eb = be32(mread(4, 4), 0)
        base = mread(eb, 0x1B0)

        def task_tuple(node, state):
            t = mread(node, 0x60)
            if not be32(t, 0):
                return None, t
            np = be32(t, 10)
            name = mread(np, 32).split(b'\x00')[0].decode('latin-1', 'replace') if np else ''
            proc = len(t) > 8 and t[8] == 13
            port = mread(node + 0x5C, 0x18) if proc else b''       # pr_MsgPort: mp_SigBit at +0x0F
            # tc_SigWait at +22, tc_SigRecvd at +26: a received signal that is also waited on was never woken
            return (name, node, be32(t, 22), proc, state, port[0x0F] if len(port) > 0x0F else None, be32(t, 26)), t
        # STALL-PROBE-RUNNING-GAME-66: the task running at the break (ExecBase ThisTask, in neither list) comes first;
        # its stack pointer is live, not saved, so no stack scan of a running game
        this = be32(base, 0x114)
        if this:
            tup, _t = task_tuple(this, 'running')
            if tup:
                running = tup[0]
                tasks.append(tup)
        for off, state in ((0x196, 'ready'), (0x1A4, 'wait')):
            node, k = be32(base, off), 0
            while node and k < 40:
                tup, t = task_tuple(node, state)
                if not tup:
                    break
                tasks.append(tup)
                if tup[0] == 'Initial CLI':
                    sbase = be32(t, 54) & ~1
                    s = mread(sbase, 3072)
                    stack = [be32(s, i) for i in range(0, len(s) - 3, 2)]
                    pk = stack_packet(s, sbase, node + 0x5C)
                    a = name_addr(pk)       # LOCATE / DELETE name arg2, FIND* name arg3: BCPL pointers, times 4
                    pname = bstr(mread(a, 256)) if a else None
                    # the handler's word for the command (-1 = finished by the host side, the reply pass never came)
                    packet = packet_text(pk, pname, stack_message_status(s, sbase, node + 0x5C))
                node, k = be32(t, 0), k + 1
        # every process's message port (pr_MsgPort at +0x5C, its list at +0x14): the packets queued there
        queues = {}
        for tup in tasks:
            name, node, proc = tup[0], tup[1], tup[3]
            if not proc:
                continue
            lst = node + 0x5C + 0x14
            msg, k, got = be32(mread(lst, 4), 0), 0, []
            while msg and msg != lst + 4 and k < 8:
                m = mread(msg, 14)
                pk = be32(m, 10)          # mn_Node.ln_Name = the DosPacket of a StandardPacket
                if pk:
                    d = mread(pk, 24)
                    got.append((pk, be32(d, 4), be32(d, 8), be32(d, 20)))
                msg, k = be32(m, 0), k + 1
            if got:
                queues[name] = got
        trace = load_trace()      # LOAD-HANG-WATCHDOG-62: the last file calls, read while the game is stopped
        resume()
    else:
        queues, trace = None, ''
    kind, details = classify(pcs, tasks, stack, queues, running, state_age, labels, packet)
    print('STALL %s: %s; pc %s%s' % (kind, details, ' '.join('%08X' % p for p in pcs[:5]), trace))


if __name__ == '__main__':
    main()
'''


# The emulator side's judge (OUT/judge.py, run with python3 in the FS-UAE container), experiments E2 and E3 of
# CHIM-SEYDA-BALMORA-LOAD-HANG-43. Standard library only; the same functions are loaded here for the unit tests.
#   judge.py live|final FRAMES FROZEN: FRAMES = lines "SECONDS SHA256 NAME" (one per screenshot). A stop = the same
#     picture (debug HUD clock and frame counter included) over FROZEN seconds or more. live: only the newest run of
#     equal pictures counts; final: any run, and a route that never moved fails. One line: "STOP ...", "PASS ...",
#     "RUN ..." (live, nothing yet) or "FAIL ...".
#   judge.py emucheck OPTIONS LOG...: every "key = value" line of OPTIONS must show in one of the logs. One line:
#     "EMUOPT ok ..." or "EMUOPT missing ...".
JUDGE_PY = r'''#!/usr/bin/env python3
import re, sys

# what the emulator writes when it took an option (FS-UAE 3.1.66 source: od-fs/libamiga.cpp
# amiga_set_deterministic_mode); any other key must appear as "key = value" in a log
EMU_PROOF = {'deterministic': ('1', '@EMU_PROOF_DETERMINISTIC@')}


def judge_frames(frames, frozen, final=False, min_distinct=3):
    """frames: [(seconds, digest)] in time order. Returns (verdict, details)."""
    if not frames:
        return ('FAIL' if final else 'RUN'), 'no screenshot taken'
    runs, start = [], 0
    for i in range(1, len(frames) + 1):
        if i == len(frames) or frames[i][1] != frames[start][1]:
            runs.append((frames[start][0], frames[i - 1][0], i - start))
            start = i
    longest = max(runs, key=lambda r: r[1] - r[0])
    look = runs if final else runs[-1:]
    for t0, t1, n in look:
        if t1 - t0 >= frozen:
            return 'STOP', 'the same picture from %d s to %d s (%d shots, %d s; limit %d s)' % (t0, t1, n, t1 - t0, frozen)
    distinct = len(set(d for _t, d in frames))
    summary = '%d shots over %d s, %d different pictures, longest still %d s' % (
        len(frames), frames[-1][0] - frames[0][0], distinct, longest[1] - longest[0])
    if not final:
        return 'RUN', summary
    if distinct < min_distinct:
        return 'FAIL', 'the picture hardly moved: ' + summary
    return 'PASS', summary


def read_frames(path):
    out = []
    for line in open(path, encoding='utf-8', errors='replace'):
        p = line.split()
        if len(p) >= 2 and p[0].isdigit():
            out.append((int(p[0]), p[1]))
    return out


def emu_check(options, logs):
    """options: [(key, value)]; logs: the emulator's log texts. Returns the keys not shown as taken."""
    text = '\n'.join(logs)
    missing = []
    for key, value in options:
        proof = EMU_PROOF.get(key)
        if proof and proof[0] == value:
            ok = proof[1] in text
        else:
            ok = re.search(r'(?m)\b%s\s*=\s*%s\s*$' % (re.escape(key), re.escape(value)), text) is not None
        if not ok:
            missing.append('%s=%s' % (key, value))
    return missing


def main(argv):
    if argv[0] in ('live', 'final'):
        verdict, details = judge_frames(read_frames(argv[1]), int(argv[2]), final=argv[0] == 'final')
        print('%s %s' % (verdict, details))
        return 0
    if argv[0] == 'emucheck':
        opts = []
        for line in open(argv[1], encoding='utf-8'):
            if '=' in line:
                k, v = line.split('=', 1)
                opts.append((k.strip(), v.strip()))
        logs = []
        for p in argv[2:]:
            try:
                logs.append(open(p, encoding='utf-8', errors='replace').read())
            except OSError:
                pass
        missing = emu_check(opts, logs)
        print('EMUOPT missing %s (not in the emulator log)' % ', '.join(missing) if missing
              else 'EMUOPT ok %s taken (emulator log)' % ', '.join('%s=%s' % o for o in opts))
        return 0
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
'''.replace('@EMU_PROOF_DETERMINISTIC@', EMU_PROOF_LINE)
_JUDGE = {'__name__': 'judge'}
exec(compile(JUDGE_PY, 'judge.py', 'exec'), _JUDGE)
judge_frames = _JUDGE['judge_frames']
emu_check = _JUDGE['emu_check']

EMU_MANAGED = re.compile('^(%s)$' % EMU_MANAGED_PATTERN)
PROBE = PROBE.replace('@EMU_MANAGED@', EMU_MANAGED_PATTERN).replace('@EMU_PROOF_DETERMINISTIC@', EMU_PROOF_LINE) \
    .replace('@WARP_MARK@', WARP_MARK).replace('@HDF_BOOT_PRIORITY@', str(HDF_BOOT_PRIORITY))

# THE LIVE FEED (TOOLKIT-LIVE-TEST-VIEW-73, docs/LIVE_FEED.md; --live DIR): the session's step, its result, the place
# and the screen go to the live folder the Toolkit's Live Feed page shows (the writer tools/live_feed.py, copied beside
# stall.py). These lines go into the probe only with --live: without it the probe is PROBE as it was, byte for byte.
# Every write is best effort: a failed one is said in logs/live-errors.txt and never fails the run. The stall report and
# the end name the run (--expect-run, --expect-started, --expect-start-id: what the start printed), since each
# live_feed.py call is a writer of its own; a session whose start was not written sends nothing more.
LIVE_HEAD = r'''# LIVE FEED (TOOLKIT-LIVE-TEST-VIEW-73, docs/LIVE_FEED.md): with LIVE_ID set and the live folder mounted (/live, or
# LIVE_DIR), the session's step, result, place and screen go to the live folder the Toolkit's Live Feed page shows. Best
# effort: never fails the run. A step is a script line of the verbs below (an awdbg or awrec line's own lines are not).
LIVE_DIR=${LIVE_DIR:-/live}
live(){ LIVE_OUT=; [ -n "${LIVE_ID:-}" ] && [ -d "$LIVE_DIR" ] || return 0; lc=$1; shift
  LIVE_OUT=$(python3 $R/live_feed.py "$lc" --live "$LIVE_DIR" --session "$LIVE_ID" "$@" 2>>$R/logs/live-errors.txt) || LIVE_OUT=; }
LIVE_VERBS='^(cmd|key|xdo|wait|shot|rec|recstop|state|examine|walkto|waitfor|boxes|mark|saw|topic|ask|face|aimed|lookat|until|batch|rtt|bulk|awdbg|awrec|awpoint|script)( |$)'
LIVE_N=0; LIVE_OF=$(awk -v re="$LIVE_VERBS" 'skip>0{skip--;next} $0~re{n++} /^(awdbg|awrec|awpoint) /{skip=$3+0} END{print n+0}' $R/script.txt 2>/dev/null); LIVE_OF=${LIVE_OF:-0}
# the HUD's facing and tilt (aw_hud.c, dbg hud on) from the state file's angles (PITCH YAW, the engine's): the facing a
# compass heading, 0 north and clockwise, from the engine's yaw (0 east, counter-clockwise), (90 - yaw) mod 360; the
# tilt the pitch as it is, down positive (the HUD's P:); whole degrees as the HUD cuts them
live_view(){ [ -n "${1:-}" ] && [ -n "${2:-}" ] || return 0
  awk -v p="$1" -v y="$2" 'BEGIN{h=90-y+360; h=h-360*int(h/360); if(h<0)h+=360; printf "--facing %d --tilt %d\n", int(h), int(p)}'; }
# one still of the screen every LIVE_EVERY seconds until the session ends (LIVE_TESTSRC: an ffmpeg test pattern instead
# of the screen, for a dry run of these lines)
live_grab(){ if [ -n "${LIVE_TESTSRC:-}" ]; then set -- --input "$LIVE_TESTSRC" --input-format lavfi; else set -- --input :$N --size 1024x768; fi
  exec python3 $R/live_feed.py grab --live "$LIVE_DIR" --session "$LIVE_ID" "$@" --width 512 --every "${LIVE_EVERY:-2}" >/dev/null 2>>$R/logs/live-errors.txt; }
# LIVE_VIDEO=1: the session can be watched as video on the Live Feed page; the stream is made only while someone watches
# (live_feed.py video, started by the relay). Picture only: the session's sound goes to the dummy driver (above).
LV=; [ "${LIVE_VIDEO:-0}" = 1 ] && LV='--video --video-size 1024x768'
live start --macro "${LIVE_MACRO:-session}" --who "${LIVE_WHO:-engine_smoke}" --steps "$LIVE_OF" \
  --version "${LIVE_VERSION:-}" --stall-after "${LIVE_STALL:-300}" --print-run --strict $LV
# the stall report and the end name this run: its id, start time and start id, as the start printed them ("RUN STARTED
# START_ID"); a start that is not on the feed (the session folder could not be locked or written) sends nothing more there
LIVE_EXPECT=; case "$LIVE_OUT" in ?*' '?*' '?*) LR=${LIVE_OUT% *}
  LIVE_EXPECT="--expect-run ${LR% *} --expect-started ${LR##* } --expect-start-id ${LIVE_OUT##* }";; esac
if [ -n "${LIVE_ID:-}" ] && [ -d "$LIVE_DIR" ] && [ -z "$LIVE_EXPECT" ]; then
  echo "live feed: the start was not written: this run sends nothing more to it" >>$R/logs/live-errors.txt; LIVE_ID=; fi
LGP=; if [ -n "${LIVE_ID:-}" ] && [ -d "$LIVE_DIR" ]; then ( live_grab ) & LGP=$!; fi
'''
LIVE_STEP = r'''    if [ -n "${LIVE_ID:-}" ] && printf '%s\n' "$line" | grep -qE "$LIVE_VERBS"; then LIVE_N=$((LIVE_N+1)); live update --n $LIVE_N --of $LIVE_OF --text "$line"; fi
'''
LIVE_RESULT = r'''    if [ $LIVE_N -gt 0 ] && [ -n "${LIVE_ID:-}" ]; then
      if [ "${REMOTE:-1}" = 0 ]; then live update --result "$(tail -n 1 $R/logs/steps.log | cut -c10-)"
      else set -- $(st angles); live update --result "$(tail -n 1 $R/logs/steps.log | cut -c10-)" \
        --map "$(st server)" --local "$(st local)" --global "$(st global)" $(live_view "${1:-}" "${2:-}"); fi; fi
'''
LIVE_STALLED = r'''  live stalled --text "$S" $LIVE_EXPECT
'''
# a library script (one step of the session that can run for an hour: a whole quest) says where it is every 10 s, so
# its tile moves on and is not shown as stalled while the script runs
LIVE_SCRIPT_WAIT = r'''    if [ -n "${LIVE_ID:-}" ] && [ $((s % 10)) -eq 9 ]; then set -- $(st angles)
      live update --map "$(st server)" --local "$(st local)" --global "$(st global)" $(live_view "${1:-}" "${2:-}"); fi
'''
LIVE_FINISH = r'''  [ -s $R/shots/final.png ] && live frame --file $R/shots/final.png
  case "$1" in PASS*) live finish --state passed --text "$1" $LIVE_EXPECT;; *) live finish --state failed --text "$1" $LIVE_EXPECT;; esac
  [ -n "${LGP:-}" ] && kill $LGP 2>/dev/null
'''
# THE WATCH PROFILE (--watch, TOOLKIT-LIVE-TEST-VIEW-73): the game paced for a person to follow (dbg watchpace on, the
# windows' scripted keys and the pointer's glides at dbg menudelay MS), the emulator at its own speed (never warp); also
# only with --watch. Both settings are not saved (a load and New Game set them off), so the probe sends them at the
# session start and again whenever the game's state file says they are off (its pace line, aw_remote.c).
WATCH_HEAD = r'''# WATCH (--watch, TOOLKIT-LIVE-TEST-VIEW-73, docs/FS-UAE-DEVELOPMENT.md "A watchable pace"): dbg watchpace on and dbg
# menudelay MENUDELAY ms, sent at the session start and again whenever the state file's pace line (aw_remote.c: pace
# ON MS) says a load or New Game set them off; no pace line (an engine without them, or no state read now): nothing
watch_keep(){ set -- $(st pace); [ -n "${1:-}" ] || return 0
  [ "$1" = 1 ] && [ "${2:-}" = "${MENUDELAY:-300}" ] && return 0
  rc "dbg watchpace on"; rc "dbg menudelay ${MENUDELAY:-300}"; log "watch: dbg watchpace on, dbg menudelay ${MENUDELAY:-300} (the game had pace $1 ${2:-})"; }
'''
WATCH_START = r'''  watch_keep
'''
WATCH_STEP = r'''    watch_keep
'''
WATCH_SCRIPT_WAIT = r'''    watch_keep
'''
WATCH_SCRIPT_TIMEOUT = r'''  mto=$((mto*3))   # the watch pace: turns, reading pauses and the windows' pace take longer than full speed
'''
# THE FAILURE CLIPS (RUN-FAILURE-CLIP-AUTO-77, docs/FAILURE_CLIPS.md; clips=True): tools/failure_clip.py, copied beside
# stall.py, follows the game console while the session runs (the first stall of each step and the failure, with their
# times) and, with RING=1, keeps the last minute of the screen in a rolling buffer for a run that records no whole-run
# video. finish tells it how the run ended (fc_stop, at its start) and, after a failed run, cuts the clip of the first
# stall and the clip of the final failure and writes the notice (fc_cut, after the console is copied). These lines go
# into the probe only with clips: without it the probe is PROBE as it was, byte for byte. Best effort: what goes wrong is
# written in failclip/watch.log or failclip/cut.log and never fails the run. FAILCLIP_RUN_ID names the run for the
# Toolkit's links (the run folder is /out in here); FAILCLIP_WATCH_ARGS and FAILCLIP_CUT_ARGS (empty) take more options
# of the two commands (a dry run's shorter segments and window).
CLIPS_HEAD = r'''# FAILURE CLIPS (RUN-FAILURE-CLIP-AUTO-77, docs/FAILURE_CLIPS.md): failure_clip.py watch follows the game console and,
# with RING=1, keeps the last minute of the screen in a rolling buffer (RING_TESTSRC: an ffmpeg test pattern instead of
# the screen, for a dry run); fc_stop tells it how the run ended; fc_cut makes the clips and the notice of a failed run
FCW=; FCD=$R/failclip
if [ -s $R/failure_clip.py ]; then mkdir -p $FCD; FCR=
  if [ "${RING:-0}" = 1 ]; then
    if [ -n "${RING_TESTSRC:-}" ]; then FCR="--ring --testsrc $RING_TESTSRC"; else FCR="--ring --display :$N"; fi
    FCR="$FCR --fps ${RINGFPS:-10} --crf ${RINGCRF:-30}"; fi
  python3 $R/failure_clip.py watch --run $R $FCR ${FAILCLIP_WATCH_ARGS:-} >> $FCD/watch.log 2>&1 & FCW=$!; fi
fc_stop(){ [ -n "$FCW" ] || return 0; if alive; then fa=alive; else fa=gone; fi
  printf '%s %s %s\n' "$(date +%s.%N)" "${1%% *}" "$fa" > $FCD/stop.part && mv $FCD/stop.part $FCD/stop; }
fc_cut(){ [ -n "$FCW" ] || return 0; fw=0
  while [ $fw -lt 80 ] && kill -0 $FCW 2>/dev/null; do sleep 0.25; fw=$((fw+1)); done
  kill -0 $FCW 2>/dev/null && { kill $FCW 2>/dev/null; log "failure clips: the watcher did not end in 20 s: ended"; }
  case "$1" in FAIL*) python3 $R/failure_clip.py cut --run $R --result "$1" ${FAILCLIP_RUN_ID:+--run-id "$FAILCLIP_RUN_ID"} ${FAILCLIP_CUT_ARGS:-} >> $FCD/cut.log 2>&1
    log "failure clips: $(tail -n 1 $FCD/cut.log 2>/dev/null | cut -c1-300)";; esac; }
'''
CLIPS_STOP = r'''  fc_stop "$1"   # the failure clips: the rolling buffer goes on 5 s after a failure, the examination below meanwhile
'''
CLIPS_CUT = r'''  fc_cut "$1"
'''
# Where each part goes: (the probe's own line it follows, the part); each line is in PROBE exactly once
_WIN = '''win(){ xdotool search --name "FS-UAE" 2>/dev/null | head -1; }\n'''
_LOOP = '''  while IFS= read -r line <&3 || [ -n "$line" ]; do  # fd 3: ffmpeg (shot) reads stdin\n'''
_AFTER_STEP = '''    alive || finish "FAIL emulator exited after script step: $line"\n'''
_STALL = ('''stall(){ : > $R/examined; S=$( (python3 $R/stall.py 5 || echo 'STALL unknown: stall check could not run') '''
          '''2>>$R/logs/stall-errors.txt | tail -n 1); log "$S"\n''')
_FINISH_SHOT = '''  cp $R/awctl/console.log $R/logs/console.log 2>/dev/null; alive && shot final\n'''
_SCRIPT_START = '''if [ -s $R/script.txt ]; then\n'''
_SCRIPT_SENT = '''  mf=$(printf '%s' "$mn" | tr / -); mr=$R/awctl/$mf.awdbg.result; mm=$(clines); mt0=$(date +%s); md=\n'''
_SCRIPT_WAIT = '''    [ -n "$md" ] && break\n'''
_FINISH_START = ('''  recstop   # first: the examination below can take long, and a clip must be closed before anything can take '''
                 '''the container\n''')


def probe_text(live=False, watch=False, clips=False):
    """The probe for this run: PROBE as it is, plus the Live Feed's lines with LIVE, the watch profile's with WATCH
    (TOOLKIT-LIVE-TEST-VIEW-73) and the failure clips' with CLIPS (RUN-FAILURE-CLIP-AUTO-77). Raises ValueError when a
    line a part follows is not in PROBE exactly once."""
    parts = []
    # each part goes right after its line, so a later one comes before an earlier one there: the watch's first, so a
    # step's live result is read before the watch logs a line of its own
    if watch:
        parts += [(_WIN, WATCH_HEAD), (_SCRIPT_START, WATCH_START), (_AFTER_STEP, WATCH_STEP),
                  (_SCRIPT_SENT, WATCH_SCRIPT_TIMEOUT), (_SCRIPT_WAIT, WATCH_SCRIPT_WAIT)]
    if live:
        parts += [(_WIN, LIVE_HEAD), (_LOOP, LIVE_STEP), (_AFTER_STEP, LIVE_RESULT), (_STALL, LIVE_STALLED),
                  (_FINISH_SHOT, LIVE_FINISH), (_SCRIPT_WAIT, LIVE_SCRIPT_WAIT)]
    if clips:   # after the live parts, so the clips are cut before the Live Feed is told the run ended
        parts += [(_WIN, CLIPS_HEAD), (_FINISH_START, CLIPS_STOP), (_FINISH_SHOT, CLIPS_CUT)]
    text = PROBE
    for anchor, part in parts:
        if PROBE.count(anchor) != 1 or text.count(anchor) != 1:
            raise ValueError('the probe line %r is not there once' % anchor.strip()[:60])
        at = text.index(anchor) + len(anchor)
        text = text[:at] + part + text[at:]
    return text


def live_id(out, given=''):
    """The Live Feed's session id: GIVEN, else the run's output folder's name; a stall retry's (OUT/retry) gets -retry
    on the end, a session of its own. Letters, digits and . _ - only, at most 81 (tools/live_feed.py)."""
    retry = out.name == 'retry'
    name = (given or (out.parent.name if retry else out.name)) + ('-retry' if retry else '')
    name = re.sub(r'[^A-Za-z0-9._-]', '-', name)[:81]
    if not re.fullmatch(r'[A-Za-z0-9._-]{1,81}', name):
        raise ValueError('--live-id: no session id from %r' % (given or out.name))
    return name


def image_version(image_dir):
    """The version an image folder's name carries (v0.0.75-dev3), or ''."""
    found = re.search(r'v\d+\.\d+\.\d+(?:-[A-Za-z]+\d*)?', image_dir or '')
    return found.group(0) if found else ''


def parse_emu_options(items):
    """--emu-option KEY=VALUE values -> [(key, value)]; raises ValueError on a bad or a managed key. ['none'] = []."""
    if list(items) == ['none']:
        return []
    out = []
    for item in items:
        key, sep, value = item.partition('=')
        key, value = key.strip(), value.strip()
        if not sep or not re.fullmatch(r'[a-z][a-z0-9_]*', key) or not re.fullmatch(r'[A-Za-z0-9_.:/+-]+', value):
            raise ValueError('emulator option %r: KEY=VALUE, a lower-case key and a plain value' % item)
        if EMU_MANAGED.match(key):
            raise ValueError('emulator option %r: the smoke sets %s itself' % (item, key))
        out.append((key, value))
    return out


def pass_fail_options(options, plain=False):
    """The run's emulator lines with the pass/fail default the probe also applies: deterministic=1 unless the run names
    deterministic itself (CHIM-SEYDA-BALMORA-LOAD-HANG-43, decided 22 November 2026). plain (--emu-option none: a
    measurement, the plain side of --alternate emu) = deterministic=0, the emulator's own mode; the probe drops that
    line, so it is only on the run's record (engine.txt)."""
    if any(key == 'deterministic' for key, _ in options):
        return list(options)
    return list(options) + [('deterministic', '0' if plain else '1')]


def emu_config_lines(options):
    """The lines appended to the emulator config (OUT/emu-options.txt)."""
    return ''.join('%s = %s\n' % kv for kv in options)


def script_emu_options(text):
    """The KEY=VALUE items of a session script's "emu KEY=VALUE" lines: extra emulator lines a scripted session asks
    for itself, as --emu-option does (parse_emu_options checks them). The probe derives the same lines when a run brings
    no emu-options.txt, so a session tool that only copies the script need not know them (CHIM-SEYDA-BALMORA-LOAD-HANG-43:
    tests/sessions/load_repeat_hops_det.txt asks for deterministic=1)."""
    return [re.sub(r'\s*=\s*', '=', line[4:].strip()) for line in text.splitlines() if line.startswith('emu ')]


ROUTE_WAIT_CHUNK = 50


def route_autoexec(map1, tp, frames, load_trace=False):
    """The play copy's id1/autoexec.cfg for --remote off (experiment E2): debug HUD on (its clock is what the
    screenshots are judged by), then map MAP1 and dbg tp TP in turn, FRAMES frames apart, until the run ends."""
    if not re.fullmatch(r'[a-z0-9_]+', map1):
        raise ValueError('route map %r: a plain map name' % map1)
    if not re.fullmatch(r'-?\d+ -?\d+', tp):
        raise ValueError('route teleport %r: "X Y" (dbg tp)' % tp)
    if frames < 1:
        raise ValueError('route frames must be 1 or more')
    chunks = -(-frames // ROUTE_WAIT_CHUNK)
    lines = ['dbg all on', 'dbg coords on'] + (['aw_loadtrace 1'] if load_trace else []) + [
        'alias aw_e2w "%s"' % ';'.join(['wait'] * ROUTE_WAIT_CHUNK),
        'alias aw_e2p "%s"' % ';'.join(['aw_e2w'] * chunks),
        'alias aw_e2b "dbg tp %s;aw_e2p;aw_e2s"' % tp,
        'alias aw_e2s "map %s;aw_e2p;aw_e2b"' % map1,
        'aw_e2s']
    return '\n'.join(lines) + '\n'


def count_class(result):
    """A run's result line -> pass / stop / fail, for the alternating counts."""
    if result.startswith('PASS'):
        return 'pass'
    if re.search(r'emulator disk stall|frozen clock|stopped taking commands|is not in play|did not load|'
                 r'game stalled|no answer to aw_music_status', result):
        return 'stop'
    return 'fail'


def strip_options(argv, names):
    """argv without the options in NAMES (each with its value)."""
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
            continue
        if a in names:
            skip = True
            continue
        if any(a.startswith(n + '=') for n in names):
            continue
        out.append(a)
    return out


def alternate(args, argv):
    """--alternate remote|emu --runs N: N rounds of the two variants in turn, each its own smoke (no retry), and
    the counts. remote: remote console on, then off. emu: remote on without, then with the --emu-option lines."""
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    base = strip_options(argv, ('--alternate', '--runs', '--out', '--remote', '--name')) + ['--no-stall-retry']
    if args.alternate == 'remote':
        emu = []      # any --emu-option stays in base: both variants get it
        variants = [('remote-on', ['--remote', 'on']), ('remote-off', ['--remote', 'off'])]
    else:
        base = strip_options(base, ('--emu-option',))
        emu = []
        variants = [('plain', ['--remote', 'on', '--emu-option', 'none']),
                    ('emu', ['--remote', 'on'] + [x for o in args.emu_option for x in ('--emu-option', o)])]
    counts = {name: {'pass': 0, 'stop': 0, 'fail': 0} for name, _ in variants}
    table = out / 'counts.tsv'
    with open(table, 'a', encoding='utf-8', newline='\n') as f:
        f.write('# round\tvariant\tclass\tresult (%s)\n' % ' '.join(argv))
    for i in range(1, args.runs + 1):
        for name, extra in variants:
            sub = out / ('%02d-%s' % (i, name))
            print('=== ROUND %d/%d: %s ===' % (i, args.runs, name), flush=True)
            code = main(base + emu + extra + ['--out', str(sub), '--name', '%s-%s' % (args.name, name)])
            steps = sub / 'logs' / 'steps.log'
            lines = steps.read_text(encoding='utf-8', errors='replace').splitlines() if steps.is_file() else []
            result = next((l.split('smoke RESULT ', 1)[1] for l in reversed(lines) if 'smoke RESULT ' in l),
                          'FAIL no result line (exit %d)' % code)
            kind = count_class(result)
            counts[name][kind] += 1
            with open(table, 'a', encoding='utf-8', newline='\n') as f:
                f.write('%d\t%s\t%s\t%s\n' % (i, name, kind, result))
            print('round %d %s: %s: %s' % (i, name, kind, result), flush=True)
    line = 'COUNTS ' + '; '.join('%s: %d pass, %d stop, %d other fail of %d' % (
        n, c['pass'], c['stop'], c['fail'], args.runs) for n, c in counts.items())
    with open(table, 'a', encoding='utf-8', newline='\n') as f:
        f.write('# %s\n' % line)
    print(line)
    print('smoke-exit=0')
    return 0


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def docker(*args, check=True, capture=True):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    return subprocess.run(['docker', *args], env=env, check=check, text=True,
                          stdout=subprocess.PIPE if capture else None, stderr=subprocess.STDOUT if capture else None)


def remote_period(text):
    """--remote-period S: seconds from 0.05 to 5, the game's aw_remote_period range (CONSOLE-HOST-CHANNEL-FAST-73)."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError('not a number of seconds: %r' % text) from None
    if not 0.05 <= value <= 5:   # a NaN is not in it either
        raise argparse.ArgumentTypeError('must be from 0.05 to 5 seconds, not %r' % text)
    return value


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--engine', required=True, type=Path)
    ap.add_argument('--volume', required=True)
    ap.add_argument('--image-dir', required=True, help='image folder inside the volume (holds *.hdf)')
    ap.add_argument('--scratch', required=True, help='scratch folder inside the volume (created, then removed)')
    ap.add_argument('--roms', required=True, type=Path)
    ap.add_argument('--kickstart', default='kickstart-3.1-a1200.rom')
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--prof', choices=('jit', 'interp'), default='jit')
    ap.add_argument('--fast-mb', type=int, default=DEFAULT_FAST_MB, choices=(16, 32, 64, 128, 256, 512, 1024),
                    help='Zorro III Fast RAM in MiB (default 32: the game needs 32 MB of Fast RAM since 27 October '
                    '2026, the maintainer\'s order; 16 only to look at the old baseline; 128 = what a playtest starts with)')
    ap.add_argument('--map', default='seyda', help='the first map; with --start enter, "any" takes the map the image '
                    'starts on (a MiniWind holds one)')
    ap.add_argument('--tp', default='-21800 -12300',
                    help='second load as dbg tp X Y (default Balmora); "same X Y" for a one-area image: teleport inside --map; '
                         '"view X Y Z": noclip + aw_view to a local point of --map, checked on the client; map:NAME: a second map the image holds')
    ap.add_argument('--play', type=int, default=10)
    ap.add_argument('--no-stall-retry', action='store_true',
                    help='fail at once on an emulator disk stall instead of retrying the run once (used by the retry itself)')
    ap.add_argument('--allow-zone-full', action='store_true',
                    help='from 32 MB a CHIM "zone full" retry fails the smoke (CHIM-ZONE-BUDGET-33); with this it is '
                    'only counted (diagnostic runs)')
    ap.add_argument('--allow-engine-errors', action='store_true',
                    help='a packet overflow, Message overflow, Frame update dropped, Illegible server message or Host_Error '
                    'line in the console fails the smoke (ENGINE-REGRESSION-GUARDS-67); with this it is only counted (a '
                    'diagnostic run that shows one on purpose)')
    ap.add_argument('--repeat', type=int, default=3,
                    help='run the --tp map change this many times (back to --map in between), so an intermittent load hang '
                         'fails the smoke (CHIM-SEYDA-BALMORA-LOAD-HANG-43); default 3')
    ap.add_argument('--after-load', default='', help='sent once the first map is loaded: a console command, or key:NAME for a key press, '
                    'e.g. key:Return for a MiniWind image, which holds its startup screen until Enter')
    ap.add_argument('--log-illegal', action='store_true',
                    help='FS-UAE logs the 68k PC of every unmapped memory access (uae_log_illegal_mem; with --prof interp)')
    ap.add_argument('--ide-trace', action='store_true',
                    help='keep the emulator\'s IDE transfer trace in the saved logs (about a million lines a run; '
                         'left out by default: SMOKE-IDE-TRACE-LOG-63); for a disk investigation')
    # CONSOLE-HOST-CHANNEL-FAST-73 (the faster look): the game's look for the command file every S seconds instead of
    # its half second, from the play copy's autoexec; the harness's own waits are unchanged (docs/performance/
    # CONSOLE-CHANNEL.md "A faster look")
    ap.add_argument('--remote-period', type=remote_period, default=None, metavar='S',
                    help='the remote console looks for the command file every S seconds (0.05 to 5; the game\'s '
                         'default, without it: 0.5): aw_remote_period S in the play copy\'s autoexec, for measuring a '
                         'faster look against the earlier sessions')
    ap.add_argument('--load-trace', action='store_true', default=os.environ.get('AW_SMOKE_LOAD_TRACE') == '1',
                    help='turn the engine\'s load trace on in the play copy (aw_loadtrace 1; off by default, also '
                         'AW_SMOKE_LOAD_TRACE=1): every file call kept in memory, dumped to the console at each Scene '
                         'ready, and read from memory by the examination of a stop (logs/loadtrace-at-stop.txt)')
    ap.add_argument('--start', choices=('map', 'enter', 'auto'), default='map',
                    help='map: load --map from the console (default); enter: press Enter on a MiniWind startup screen, which starts '
                         'its own scene (--map names the map it must load)')
    ap.add_argument('--script', type=Path,
                    help='a scripted session after the first map (cmd/key/xdo/wait/shot/state lines) instead of the music '
                         'and second-load steps: evidence shots and replays')
    ap.add_argument('--macro', metavar='NAME',
                    help='an entry of the macro library (tests/macros/, MACRO-LIBRARY-73) by its name, in place of '
                         '--script: its session as tools/macro_library.py session NAME writes it (an .awdbg entry\'s '
                         'files go into the remote folder\'s awdbg/ and run as the console runs them); its start map '
                         'is the first map unless --map is given')
    ap.add_argument('--saves-in', type=Path, metavar='DIR',
                    help='a run\'s saves (a folder per character, p and eight hex digits, and the named save files '
                         'in files/, as --saves-out keeps them) written into the play copy\'s id1/saves before the '
                         'boot; with --macro an entry that starts from a save loads its character\'s quicksave, or '
                         'the named file its start row names, from them (tools/macro_library.py session)')
    ap.add_argument('--equiv', choices=('straight', 'reload'),
                    help='with --macro: the entry\'s save and load equivalence point run straight or around a save and '
                         'its load (tools/macro_library.py session NAME --equiv; tests/macros/README.md "Save and load '
                         'equivalence"); tools/save_equivalence.py compares the two runs\' logs/console.log')
    ap.add_argument('--saves-out', action='store_true',
                    help='the play copy\'s id1/saves read into OUT/saves after the run, its files/ of named saves '
                         'included (the saves another run starts from: a macro entry\'s saves row)')
    ap.add_argument('--sweep', choices=('report', 'fail', 'off'), default='report',
                    help='dbg sweep on the first map (ENTITY-SWEEP-AB): report (default) logs its SWEEP RESULT line, fail '
                         'fails the smoke on a FAIL result, off skips it')
    # PLAYER-READY-MOVEMENT-39: the third-person stance after a blow (PROBE STANCE-STEPS)
    ap.add_argument('--stance', choices=('check', 'report', 'off'), default=os.environ.get('AW_SMOKE_STANCE', 'check'),
                    help='the third-person stance after a blow on the route from Seyda Neen: check (default; also '
                         'AW_SMOKE_STANCE) fails the smoke when the body does not walk and crouch with an axe drawn after a '
                         'blow, report only logs it, off skips it')
    # CHIM-SEYDA-BALMORA-LOAD-HANG-43, experiments E2 and E3 (remote console off; extra emulator lines)
    ap.add_argument('--remote', default=os.environ.get('AW_SMOKE_REMOTE', 'on'),
                    help='on (default): the remote-console folder drives and reads the game; off (also AW_SMOKE_REMOTE=off): '
                         'no such folder, as in a player\'s game; the route (--map, then --tp and --map in turn) runs from the '
                         'play copy\'s autoexec and is judged by screenshots of the debug HUD clock (experiment E2)')
    ap.add_argument('--route-seconds', type=int, default=600, help='--remote off: how long the route runs (600 s)')
    ap.add_argument('--route-frames', type=int, default=400, help='--remote off: frames between two moves of the route (400)')
    ap.add_argument('--shot-every', type=int, default=10, help='--remote off: seconds between screenshots (10)')
    ap.add_argument('--frozen', type=int, default=150,
                    help='--remote off: the same picture this many seconds = a stop (150, the smoke\'s load limit)')
    ap.add_argument('--emu-option', action='append', default=None, metavar='KEY=VALUE',
                    help='an extra emulator config line, e.g. deterministic=1 (experiment E3); repeatable; also '
                         'AW_SMOKE_EMU_OPTION="k=v;k2=v2"; "none" = no extra lines; checked in the emulator\'s start-up '
                         'log (a run whose option the emulator did not take fails)')
    ap.add_argument('--alternate', choices=('remote', 'emu'),
                    help='run --runs rounds of two variants in turn and count stops: remote = remote console on, then '
                         'off; emu = without, then with the --emu-option lines (remote on); OUT/counts.tsv')
    ap.add_argument('--runs', type=int, default=20, help='--alternate: rounds (20)')
    ap.add_argument('--builder-image', default='amiwind-builder:v0.0.35-clean')
    ap.add_argument('--fsuae-image', default='amiwind-fsuae:3.1.66-ubuntu24.04-eval1')
    ap.add_argument('--cpus', default='2')
    ap.add_argument('--cpu-shares', default='')
    ap.add_argument('--name', default='aw-engine-smoke')
    # TOOLKIT-LIVE-TEST-VIEW-73 (docs/LIVE_FEED.md, docs/FS-UAE-DEVELOPMENT.md "A watchable pace")
    ap.add_argument('--live', type=Path, metavar='DIR',
                    help='the Live Feed folder the Toolkit serves: the session\'s step, result, place and screen are '
                         'written there while it runs (mounted at /live in the emulator\'s container); without it the '
                         'run is as before')
    ap.add_argument('--live-id', default='', metavar='ID',
                    help='--live: the session\'s id (letters, digits, . _ -; default the --out folder\'s name)')
    ap.add_argument('--live-who', default='', metavar='NAME', help='--live: who runs it (default --name)')
    ap.add_argument('--live-every', type=float, default=2.0, metavar='S',
                    help='--live: seconds between two stills of the screen (2)')
    ap.add_argument('--live-stall', type=int, default=300, metavar='S',
                    help='--live: seconds without a new step before the page says stalled (300)')
    ap.add_argument('--watch', action='store_true',
                    help='the watch profile, for a scripted session a person follows live: dbg watchpace on and dbg '
                         'menudelay MS sent at the session start and again after each load or New Game, the emulator at '
                         'its own speed (never warp), the scripts\' waits three times as long; the Live Feed too when '
                         '--live names its folder')
    ap.add_argument('--watch-menudelay', type=int, default=300, metavar='MS',
                    help='--watch: the dbg menudelay value (300 ms)')
    ap.add_argument('--failure-clips', action='store_true',
                    help='after a failed run, the clip of the first stall of the failing step and the clip of the final '
                         'failure, cut from the whole-run video, and failure-notice.json (tools/failure_clip.py, '
                         'docs/FAILURE_CLIPS.md)')
    ap.add_argument('--ring', action='store_true',
                    help='--failure-clips with a rolling buffer of the screen (the last 60 s, in 5 s segments), for a '
                         'run that records no whole-run video')
    args = ap.parse_args(argv)
    if not re.fullmatch(r'[A-Za-z0-9._/-]+', args.image_dir + args.scratch) or '..' in args.scratch \
            or not args.scratch.strip('/'):
        print('engine smoke: image dir and scratch must be plain relative paths')
        print('smoke-exit=2')
        return 2
    if not args.engine.is_file() or not (args.roms / args.kickstart).is_file():
        print('engine smoke: engine or Kickstart missing')
        print('smoke-exit=2')
        return 2
    try:
        if args.remote not in ('on', 'off'):
            raise ValueError('--remote (or AW_SMOKE_REMOTE) must be on or off, not %r' % args.remote)
        raw = args.emu_option if args.emu_option is not None else \
            [x for x in os.environ.get('AW_SMOKE_EMU_OPTION', '').split(';') if x.strip()]
        macro_text = None
        if args.equiv and not args.macro:
            raise ValueError('--equiv runs a macro entry\'s equivalence point: with --macro NAME')
        if args.macro:   # the macro library's one run path (tests/macros/README.md)
            if args.script:
                raise ValueError('--macro NAME writes the session from the library: not with --script')
            import macro_library
            try:
                lib = macro_library.Library()
                macro_text, start_map = lib.session_text(args.macro, saves=args.saves_in, equiv=args.equiv)
            except macro_library.MacroError as e:
                raise ValueError('--macro %s: %s' % (args.macro, e))
            given = list(sys.argv[1:] if argv is None else argv)
            if start_map and not any(a == '--map' or a.startswith('--map=') for a in given):
                args.map = start_map
        if args.saves_in is not None:
            if not args.saves_in.is_dir() or not [p for p in args.saves_in.iterdir()
                                                  if p.is_dir() and re.fullmatch(r'p[0-9a-f]{8}', p.name)]:
                raise ValueError('--saves-in %s: no saved character there (a folder p and eight hex digits, as '
                                 '--saves-out keeps a run\'s saves)' % args.saves_in)
            args.saves_in = args.saves_in.resolve()
        emu_options = parse_emu_options(raw)
        if args.script or macro_text is not None:
            # ENDGAME-HEART-SESSION-66: a noclip line says the state it wants (tools/journey_smoke.py noclip_toggles)
            import journey_smoke
            text = args.script.read_text(encoding='utf-8') if args.script else macro_text
            for no, line in journey_smoke.noclip_toggles(text):
                raise ValueError('%s line %d: %s' % (args.script or '--macro %s' % args.macro, no,
                                                     journey_smoke.noclip_toggle_reason(line)))
        if args.script:   # the script's own "emu KEY=VALUE" lines, checked like the options
            emu_options += parse_emu_options(script_emu_options(args.script.read_text(encoding='utf-8')))
        elif macro_text is not None:
            emu_options += parse_emu_options(script_emu_options(macro_text))
        autoexec = None
        if args.remote == 'off':
            if args.script or args.macro or args.start != 'map':
                raise ValueError('--remote off runs the plain route only (no --script or --macro, --start map)')
            if min(args.route_seconds, args.shot_every, args.frozen) < 1:
                raise ValueError('--route-seconds, --shot-every and --frozen must be 1 or more')
            autoexec = route_autoexec(args.map, args.tp, args.route_frames, args.load_trace)
        if args.live is not None:
            if not args.live.is_dir():
                raise ValueError('--live %s: not a folder' % args.live)
            args.live = args.live.resolve()
            if args.live_every <= 0 or args.live_stall < 1:
                raise ValueError('--live-every must be above 0 and --live-stall 1 or more')
            live_id(args.out.resolve(), args.live_id)   # a bad id refused before anything runs
        if args.watch:
            if args.remote != 'on' or not (args.script or args.macro):
                raise ValueError('--watch paces a scripted session: --script or --macro, with the remote console on')
            if not 0 <= args.watch_menudelay <= 10000:
                raise ValueError('--watch-menudelay is 0 to 10000 ms (dbg menudelay\'s range)')
        if args.alternate == 'emu' and not emu_options:
            raise ValueError('--alternate emu needs at least one --emu-option')
        if args.alternate and args.runs < 1:
            raise ValueError('--runs must be 1 or more')
        # deterministic=1 unless the run names it; --emu-option none keeps the emulator's own mode (pass_fail_options)
        emu_options = pass_fail_options(emu_options, plain=list(raw) == ['none'])
    except ValueError as e:
        print('engine smoke: %s' % e)
        print('smoke-exit=2')
        return 2
    if args.alternate:
        return alternate(args, list(sys.argv[1:] if argv is None else argv))
    want = sha256(args.engine)
    out = args.out.resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copyfile(args.engine, out / 'engine.AmiWind')
    clips = args.failure_clips or args.ring
    (out / 'probe.sh').write_text(probe_text(live=args.live is not None, watch=args.watch, clips=clips),
                                  encoding='utf-8', newline='\n')
    (out / 'stall.py').write_text(STALL_PY, encoding='utf-8', newline='\n')
    if args.live is not None:   # the Live Feed's writer, alone beside stall.py (it needs nothing else there)
        shutil.copyfile(HERE / 'live_feed.py', out / 'live_feed.py')
    if clips:                   # the failure clips' watcher and cutter, alone beside stall.py (standard library only)
        shutil.copyfile(HERE / 'failure_clip.py', out / 'failure_clip.py')
    (out / 'judge.py').write_text(JUDGE_PY, encoding='utf-8', newline='\n')
    if emu_options:
        (out / 'emu-options.txt').write_text(emu_config_lines(emu_options), encoding='utf-8', newline='\n')
    if autoexec is not None:
        (out / 'autoexec.cfg').write_text(autoexec, encoding='utf-8', newline='\n')
    if args.script:
        shutil.copyfile(args.script, out / 'script.txt')
    elif macro_text is not None:
        (out / 'script.txt').write_text(macro_text, encoding='utf-8', newline='\n')
    (out / 'engine.txt').write_text('engine sha256 %s\nimage %s\nprofile %s\nfast ram %d MiB\nremote console %s\n'
                                    'emulator options %s\n'
                                    % (want, args.image_dir, args.prof, args.fast_mb, args.remote,
                                       ' '.join('%s=%s' % o for o in emu_options) or 'none'),
                                    encoding='utf-8', newline='\n')
    shares = ['--cpu-shares', args.cpu_shares] if args.cpu_shares else []
    base = ['run', '--pull', 'never', '--rm', '--network', 'none', *shares]
    scratch = args.scratch.strip('/')
    # LOAD-HANG-WATCHDOG-62: --load-trace turns the engine's load trace on from the play copy's autoexec (off in a
    # shipped game); a stop's examination then reads its ring (logs/loadtrace-at-stop.txt)
    trace_line = 'aw_loadtrace 1\\n' if args.load_trace else ''
    # --remote-period S: the look's period (aw_remote_period, CONSOLE-HOST-CHANNEL-FAST-73), a plain number only
    period_line = 'aw_remote_period %s\\n' % format(args.remote_period, 'g') if args.remote_period is not None else ''
    # --remote off: the route autoexec written above (OUT/autoexec.cfg), no aw_remote line
    put_autoexec = ("printf 'aw_remote 1\\n{period_line}{trace_line}' > /tmp/autoexec.cfg".format(
                        period_line=period_line, trace_line=trace_line)
                    if autoexec is None else 'cp /t/autoexec.cfg /tmp/autoexec.cfg')
    # --saves-in: each character's folder (p and eight hex digits) into the play copy's id1/saves (made when the
    # image has none yet), and the named save files (saves/files, dbg savegame file NAME: engine/aga/src/aw_saveslot.h
    # AW_SAVE_FILE_FOLDER) when the run kept any; --saves-out reads the whole id1/saves back into OUT/saves before the
    # play copy goes, its files folder with it
    put_saves = ('$X $D open part=DH0 + makedir id1/saves 2>/dev/null || true\n'
                 'for P in /si/p*; do [ -d "$P" ] || continue; N=$(basename "$P"); '
                 '$X $D open part=DH0 + delete "id1/saves/$N" 2>/dev/null || true; '
                 '$X $D open part=DH0 + write "$P" "id1/saves/$N"; echo "saves-in=$N"; done\n'
                 'if [ -d /si/files ]; then $X $D open part=DH0 + delete id1/saves/files 2>/dev/null || true; '
                 '$X $D open part=DH0 + write /si/files id1/saves/files; echo "saves-in=files"; fi\n'
                 if args.saves_in is not None else '')
    saves_mount = ['-v', f'{args.saves_in.as_posix()}:/si:ro'] if args.saves_in is not None else []
    take_saves = (f'rm -rf /out/saves; {XDF} /vol/{args.scratch.strip("/")}/play-boot.hdf open part=DH0 + read '
                  f'id1/saves /out/saves >/dev/null 2>&1 || true; ' if args.saves_out else '')
    saves_out_mount = ['-v', f'{out}:/out'] if args.saves_out else []
    # The 4 GiB play copy past the page cache (direct I/O, holes kept): a cached copy filled the 2 GiB prep container
    # and the kernel killed it, on and off (ENGINE-SMOKE-PREP-KILLED-52)
    prep = f'''set -e
rm -rf /vol/{scratch}; mkdir -p /vol/{scratch}
B=$(ls /vol/{args.image_dir}/*.hdf | grep -v world | head -1); [ -n "$B" ]
for F in /vol/{args.image_dir}/*.hdf; do s=$(stat -c %s "$F"); if [ $((s % {IDE_CYLINDER_BYTES})) -ne 0 ]; then echo "ide-cylinders=FAILED $(basename "$F") $s"; exit 3; fi; done
echo "ide-cylinders=ok"
dd if="$B" of=/vol/{scratch}/play-boot.hdf bs=4M iflag=direct oflag=direct conv=sparse status=none; chmod u+w /vol/{scratch}/play-boot.hdf
W=$(ls /vol/{args.image_dir}/*world-01.hdf 2>/dev/null | head -1 || true); echo "world=$(basename "$W" 2>/dev/null)"
X={XDF}; D=/vol/{scratch}/play-boot.hdf
$X $D open part=DH0 + delete AmiWind + write /t/engine.AmiWind AmiWind
{put_autoexec}
$X $D open part=DH0 + delete id1/autoexec.cfg + write /tmp/autoexec.cfg id1/autoexec.cfg
{put_saves}$X $D open part=DH0 + read AmiWind /tmp/back
echo "readback=$(sha256sum /tmp/back | cut -d' ' -f1)"'''

    def cleanup():
        docker(*base, '--cpus', '1', '--memory', '256m', '--user', '1000:1000', '--name', args.name + '-clean',
               '-v', f'{args.volume}:/vol', *saves_out_mount, args.builder_image, 'sh', '-c',
               f'{take_saves}rm -rf /vol/{scratch}', check=False)
    try:
        r = docker(*base, '--cpus', '1', '--memory', '2g', '--user', '1000:1000', '--name', args.name + '-prep',
                   '-v', f'{args.volume}:/vol', '-v', f'{out}:/t:ro', *saves_mount, args.builder_image, 'sh', '-c',
                   prep, check=False)
        (out / 'prep.log').write_text(r.stdout, encoding='utf-8', newline='\n')
        bad = re.search(r'^ide-cylinders=FAILED (\S+) (\d+)', r.stdout, re.M)
        if bad:
            # IMAGE-IDE-CYLINDER-TAIL-59: the emulated IDE port hides the last blocks of such a drive; the load
            # then waits for ever on Kickstart's read-error requester. Refuse before booting.
            print('engine smoke: the smoke image drive %s is %s bytes, not whole IDE cylinders (a multiple of %d): '
                  'refused before boot (IMAGE-IDE-CYLINDER-TAIL-59); pad the fixture with zeros'
                  % (bad.group(1), bad.group(2), IDE_CYLINDER_BYTES))
            print('smoke-exit=2')
            return 2
        world = re.search(r'^world=(\S*)', r.stdout, re.M)
        back = re.search(r'^readback=([0-9a-f]{64})', r.stdout, re.M)
        if r.returncode or not back or back.group(1) != want:
            print('engine smoke: preparing the play copy failed (see prep.log)')
            print('smoke-exit=2')
            return 2
        # --live: the live folder and the session's names; --watch: the pace, never warp (only with them: without
        # either the run's command is as it was)
        live_args = []
        if args.live is not None:
            macro = args.macro or (args.script.name if args.script else 'smoke')
            live_args = ['-v', f'{args.live}:/live', '-e', f'LIVE_ID={live_id(out, args.live_id)}',
                         '-e', f'LIVE_MACRO={macro}', '-e', f'LIVE_WHO={args.live_who or args.name}',
                         '-e', f'LIVE_VERSION={image_version(args.image_dir)}', '-e', f'LIVE_EVERY={args.live_every:g}',
                         '-e', f'LIVE_STALL={args.live_stall}']
        if args.watch:
            live_args += ['-e', 'WATCH=1', '-e', f'MENUDELAY={args.watch_menudelay}', '-e', 'WARP=0']
        if args.ring:
            live_args += ['-e', 'RING=1']
        if clips:
            live_args += ['-e', 'FAILCLIP_RUN_ID=%s' % live_id(out, args.live_id)]
        docker(*base, '--cpus', args.cpus, '--memory', '3g', '--name', args.name + '-run', '--entrypoint', 'sh',
               *live_args,
               '-e', f'PROF={args.prof}', '-e', f'WORLD={world.group(1) if world else ""}', '-e', f'MAP1={args.map}',
               '-e', f'TP={args.tp}', '-e', f'PLAY={args.play}', '-e', f'REPEAT={max(1, args.repeat)}', '-e', f'START={args.start}', '-e', f'AFTER={args.after_load}', '-e', f'ILLEGAL={int(args.log_illegal)}', '-e', f'IDETRACE={int(args.ide_trace)}', '-e', f'LOADTRACE={int(args.load_trace)}', '-e', 'REMOTE=%d' % (args.remote == 'on'), '-e', f'ROUTESECS={args.route_seconds}', '-e', f'SHOTEVERY={args.shot_every}', '-e', f'FROZEN={args.frozen}','-e', f'KICK={args.kickstart}', '-e', f'FASTMB={args.fast_mb}', '-e', f'SWEEP={args.sweep}', '-e', f'STANCE={args.stance}', '-e', 'ZONEFULL=%s' % ('allow' if args.allow_zone_full else 'fail'), '-e', 'ENGERR=%s' % ('allow' if args.allow_engine_errors else 'fail'),
               '--mount', f'type=volume,src={args.volume},dst=/w,volume-subpath={scratch}',
               '--mount', f'type=volume,src={args.volume},dst=/img,volume-subpath={args.image_dir},readonly',
               '-v', f'{args.roms.resolve()}:/roms:ro', '-v', f'{out}:/out', args.fsuae_image, '/out/probe.sh',
               check=False, capture=False)
    finally:
        cleanup()
    steps = (out / 'logs' / 'steps.log')
    lines = steps.read_text(encoding='utf-8', errors='replace').splitlines() if steps.is_file() else []
    result = next((l for l in reversed(lines) if 'smoke RESULT' in l), 'smoke RESULT FAIL no result line')
    if 'FAIL emulator disk stall' in result and not args.no_stall_retry:
        # CHIM-SEYDA-BALMORA-LOAD-HANG-43: a file request the emulator never answered (seen only under heavy host
        # disk writes). Said as such and retried once on a fresh play copy (OUT/retry); a second stall fails.
        print('engine smoke: %s; retrying once on a fresh play copy' % result.split('smoke RESULT ', 1)[-1])
        again = list(sys.argv[1:] if argv is None else argv) + ['--out', str(out / 'retry'), '--no-stall-retry']
        return main(again)
    print(result.split('smoke RESULT ', 1)[1] if 'smoke RESULT ' in result else result)
    code = 0 if 'smoke RESULT PASS' in result else 1
    print('smoke-exit=%d' % code)
    return code


if __name__ == '__main__':
    sys.exit(main())
