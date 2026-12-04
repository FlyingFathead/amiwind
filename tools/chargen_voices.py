#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The class step's voices and window texts, for the class questions stage (tools/prepare_chargen.py;
CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71).

The class step as in the original (OpenMW 0.51 apps/openmw/mwgui/charactercreation.cpp and class.cpp, read for the
rules): the officer's EnableClassMenu opens the choice of the three ways first; the questions are asked one at a time,
each read aloud (showClassQuestionDialog plays the question's sound); the class they give is shown in its own window.
With the game data the questions stage also writes
  - each question's voice line (the ini's Sound line: Vo\\Misc\\CharGen QA<N>.wav, shipped as .mp3 in Data Files/Sound),
    converted as the opening's lines are (tools/prepare_intro.py voice_convert: 11025 Hz unsigned 8-bit mono, its mouth
    envelope beside it): id1/sound/intro/chargenqa<N>.wav and .lip, the question's text as its subtitle
    id1/intro/chargenqa<N>.txt (NUL-ended), so the engine plays it through the opening's speech path (aw_intro.c, the
    officer's role); a Sound line whose file is not in the game data is refused;
  - the windows' texts, the original's game settings read from the master (never typed): the three ways
    (sClassChoiceMenu1-3), sBack, and the generated class window's line and buttons (sMessageQuestionAnswer1-3).

Format AWQ2 (the questions stage's default; little-endian):
  "AWQ2" u8 count (10, or 0 when the ini is missing or incomplete: the game then offers only the class list and the
  custom class)
  count x 5 strings (question, answer one, two, three, the voice line's stem or empty), each u16 length then that many
  cp1252 bytes (no NUL)
  u8 text count (len(WINDOW_TEXTS), or 0 without the game data) then that many strings in WINDOW_TEXTS order
The format before, AWQ1 (prepare_chargen.encode), stays selectable (--format awq1); the engine reads both.

A module of its own beside prepare_chargen.py, so the code other stages reach there (its ini reader, which
tools/prepare_levelup.py imports) keeps its cache key.
"""
import hashlib
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))      # ahead of tools/: src/mwad is the package (tools/mwad.py is its CLI)

FORMATS = ('awq2', 'awq1')
VOICE_STEM = 'chargenqa%d'    # the engine's intro stem of question N (aw_character.c reads it from the file)
# The windows' texts in the engine's order (aw_character.c WAY_TEXTS): the class choice's three ways and Back (OpenMW
# ClassChoiceDialog), the generated class window's line, its OK and its Back (GenerateClassResultDialog)
WINDOW_TEXTS = ('sClassChoiceMenu1', 'sClassChoiceMenu2', 'sClassChoiceMenu3', 'sBack',
                'sMessageQuestionAnswer1', 'sMessageQuestionAnswer2', 'sMessageQuestionAnswer3')
MAX_WINDOW_TEXT = 63  # bytes (the engine's bound: aw_character.c WAY_TEXT less its NUL)
VOICE_SECONDS = 120   # the speech envelope's own bound (tools/npc_faces.py envelope)


def sounds(sections, count):
    """The questions' Sound lines (as the ini writes them, '' where a question has none) from the ini's SECTIONS
    (prepare_chargen.ini_sections)."""
    return [(sections.get('question %d' % n) or {}).get('sound', '') for n in range(1, count + 1)]


def _string(raw):
    return len(raw).to_bytes(2, 'little') + raw


def encode_v2(rows, stems, texts):
    """AWQ2: each question with its voice line's stem (b'' none), then the windows' texts (WINDOW_TEXTS order)."""
    if len(stems) != len(rows) or len(texts) not in (0, len(WINDOW_TEXTS)):
        raise ValueError('one voice stem a question and every window text, or none')
    out = bytearray(b'AWQ2' + bytes([len(rows)]))
    for row, stem in zip(rows, stems):
        for part in row:
            out += _string(part)
        out += _string(stem)
    out += bytes([len(texts)])
    for text in texts:
        out += _string(text)
    return bytes(out)


def child_ci(folder, name):
    """FOLDER's entry NAME, matched without case (the game's own paths are written in any case: mwad.paths.child_ci);
    None when absent."""
    from mwad.paths import child_ci as found
    folder = Path(folder)
    return found(folder, name, required=False) if folder.is_dir() else None


def find_sound(data, name):
    """(path inside the game data, bytes) of the sound an ini line names (Vo\\Misc\\CharGen QA1.wav): a loose file under
    Data Files/Sound (the game ships the named .wav as .mp3), else the same in Morrowind.bsa; None when absent."""
    parts = ['sound'] + [p for p in name.replace('\\', '/').split('/') if p]
    if not name.strip() or any(p in ('.', '..') for p in parts):
        return None
    names = [parts[-1]]
    if parts[-1].casefold().endswith('.wav'):
        names.append(parts[-1][:-4] + '.mp3')
    for leaf in names:
        at, found = Path(data), []
        for part in parts[:-1] + [leaf]:
            at = child_ci(at, part)
            if at is None:
                break
            found.append(at.name)
        if at is not None and at.is_file():
            return '/'.join(found), at.read_bytes()
    bsa_path = child_ci(data, 'Morrowind.bsa')
    if bsa_path is not None and bsa_path.is_file():
        from mwad.audit import BSA
        bsa = BSA(bsa_path)
        for leaf in names:
            key = '/'.join(parts[:-1] + [leaf]).casefold()
            entry = bsa.entries.get(key)
            if entry:
                with bsa_path.open('rb') as f:
                    f.seek(entry['offset'])
                    return key, f.read(entry['bytes'])
    return None


def convert_voice(raw, target, ffmpeg='ffmpeg'):
    """RAW (the original's sound) as the opening's speech lines are kept: 11025 Hz unsigned 8-bit mono TARGET (.wav),
    its mouth envelope beside it (.lip, tools/npc_faces.py envelope). Returns (seconds, wav bytes, lip bytes)."""
    from npc_faces import envelope
    target.parent.mkdir(parents=True, exist_ok=True)
    # the source through ffmpeg's standard input: no file of it anywhere (nothing in the system's temp folder)
    subprocess.run([ffmpeg, '-v', 'error', '-y', '-i', 'pipe:0', '-ac', '1', '-ar', '11025', '-c:a', 'pcm_u8',
                    str(target)], input=raw, check=True)
    with wave.open(str(target)) as w:
        seconds = w.getnframes() / w.getframerate()
    if not 0 < seconds <= VOICE_SECONDS:
        raise ValueError('voice line out of range: %s (%.1f s)' % (target.name, seconds))
    lip = envelope(target)
    target.with_suffix('.lip').write_bytes(lip)
    return seconds, target.read_bytes(), lip


def window_texts(data):
    """The windows' texts (bytes, WINDOW_TEXTS order) from the master's game settings; a missing or unsupported one is
    refused (never a typed stand-in)."""
    from mwad.esm import records, subrecords, string
    from mwad.masters import master_bytes
    wanted = {name.casefold(): name for name in WINDOW_TEXTS}
    found = {}
    for tag, _flags, raw in records(master_bytes(Path(data))):
        if tag != 'GMST':
            continue
        fields = dict(subrecords(raw))
        name = string(fields.get('NAME', b'')).casefold()
        if name in wanted and 'STRV' in fields:
            found[name] = fields['STRV'].rstrip(b'\0')
    out = []
    for name in WINDOW_TEXTS:
        value = found.get(name.casefold())
        if value is None:
            raise ValueError('Game setting missing from the master: ' + name)
        if not value or len(value) > MAX_WINDOW_TEXT or any(b < 32 for b in value):
            raise ValueError('Unsupported text in game setting ' + name)
        out.append(value)
    return out


def awq2(rows, lines, data=None, out=None, ffmpeg='ffmpeg', log=None):
    """(payload, report fields) of the AWQ2 file for ROWS (prepare_chargen.questions) and their Sound LINES: with the
    game DATA, the windows' texts and each question's converted voice line, written under OUT (the stage folder)."""
    say = log or (lambda line: None)
    stems, voices, texts, report = [b''] * len(rows), {}, [], {}
    if data is not None:
        texts = window_texts(data)
        report['window_texts'] = {name: value.decode('cp1252') for name, value in zip(WINDOW_TEXTS, texts)}
        for n, (row, sound) in enumerate(zip(rows, lines), 1):
            if not sound:
                continue
            found = find_sound(data, sound)
            if found is None:
                raise ValueError('Question %d names a voice line that is not in the game data: %s' % (n, sound))
            source, raw = found
            stem = VOICE_STEM % n
            if out is None:
                raise ValueError('voice lines need the stage folder')
            wav = Path(out) / 'id1/sound/intro' / (stem + '.wav')
            seconds, wav_raw, lip_raw = convert_voice(raw, wav, ffmpeg)
            subtitle = row[0] + b'\0'
            (Path(out) / 'id1/intro').mkdir(parents=True, exist_ok=True)
            (Path(out) / 'id1/intro' / (stem + '.txt')).write_bytes(subtitle)
            voices[stem] = {'question': n, 'ini': sound, 'source': source,
                            'source_sha256': hashlib.sha256(raw).hexdigest(), 'seconds': round(seconds, 3),
                            'files': {'id1/sound/intro/%s.wav' % stem: hashlib.sha256(wav_raw).hexdigest(),
                                      'id1/sound/intro/%s.lip' % stem: hashlib.sha256(lip_raw).hexdigest(),
                                      'id1/intro/%s.txt' % stem: hashlib.sha256(subtitle).hexdigest()}}
            stems[n - 1] = stem.encode('ascii')
            say('[chargen] voice %d/%d: %s (%.1f s)' % (n, len(rows), stem, seconds))
    report['voices'] = voices
    return encode_v2(rows, stems, texts), report
