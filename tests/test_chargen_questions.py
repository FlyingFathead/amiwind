"""The class questions stage (CHARGEN-CENSUS-57 (c)): tools/prepare_chargen.py on hand-made ini text (no game data),
its place in the build (a stage of its own, depending on nothing, read by the image only) and the engine side.
CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: the AWQ2 file with each question's voice line and the class windows' texts, read
from a hand-made game data folder (a master with the game settings, the voice files), and their way into the image."""
import hashlib
import json
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tools'))

WINDOW = {'sClassChoiceMenu1': 'Way one', 'sClassChoiceMenu2': 'Way two', 'sClassChoiceMenu3': 'Way three',
          'sBack': 'Go back', 'sMessageQuestionAnswer1': 'You are a:', 'sMessageQuestionAnswer2': 'Take it',
          'sMessageQuestionAnswer3': 'Another'}


def ini(questions=10, drop=None, sound=True):
    lines = ['[General]', 'Something=1']
    for n in range(1, questions + 1):
        lines.append('[Question %d]' % n)
        for key in ('Question', 'AnswerOne', 'AnswerTwo', 'AnswerThree'):
            if (n, key) != drop:
                lines.append('%s=%s %d text' % (key, key, n))
        if sound:
            lines.append('Sound=Vo\\Misc\\CharGen QA%d.wav' % n)
    return '\r\n'.join(lines) + '\r\n'


def record(tag, *subs):
    body = b''.join(name.encode('ascii') + struct.pack('<I', len(data)) + data for name, data in subs)
    return tag.encode('ascii') + struct.pack('<III', len(body), 0, 0) + body


def game_data(folder, settings=WINDOW, voices=range(1, 11)):
    """A hand-made Data Files: a master of game settings (no other records) and the questions' voice files (.mp3, as
    the game ships them for the .wav the ini names), in other case than the ini writes them."""
    data = Path(folder) / 'Data Files'
    (data / 'Sound' / 'Vo' / 'Misc').mkdir(parents=True)
    raw = b''.join(record('GMST', ('NAME', name.encode('ascii') + b'\0'), ('STRV', value.encode('cp1252')))
                   for name, value in settings.items())
    (data / 'Morrowind.esm').write_bytes(record('TES3', ('HEDR', b'\0' * 300)) + raw)
    for n in voices:
        (data / 'Sound' / 'Vo' / 'Misc' / ('chargen qa%d.mp3' % n)).write_bytes(b'mp3 of question %d' % n)
    return data


def fake_convert(raw, target, ffmpeg='ffmpeg'):
    """chargen_voices.convert_voice without ffmpeg: a one-second line of the engine's format from the source bytes."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(target), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(1)
        w.setframerate(11025)
        w.writeframes((raw * 11025)[:11025])
    lip = b'AWL1' + raw[:8]
    target.with_suffix('.lip').write_bytes(lip)
    return 1.0, target.read_bytes(), lip


def strings(payload, at, count):
    out = []
    for _ in range(count):
        length = int.from_bytes(payload[at:at + 2], 'little')
        out.append(payload[at + 2:at + 2 + length])
        at += 2 + length
    return out, at


class QuestionStageTests(unittest.TestCase):
    def build(self, text, fmt='awq2', data=None, out=None):
        import prepare_chargen
        with tempfile.TemporaryDirectory() as tmp:
            path = None
            if text is not None:
                path = Path(tmp) / 'Morrowind.ini'
                path.write_bytes(text.encode('cp1252'))
            return prepare_chargen.build_questions(path, data, out, 'ffmpeg', fmt, None)

    def test_ten_questions_in_order(self):
        payload, report = self.build(ini(), fmt='awq1')
        self.assertEqual(payload[:5], b'AWQ1\x0a')
        self.assertEqual(report['questions'], 10)
        first = payload[5:]
        length = int.from_bytes(first[:2], 'little')
        self.assertEqual(first[2:2 + length], b'Question 1 text')
        self.assertNotIn(b'Sound', payload)

    def test_awq2_without_game_data_has_no_voices_and_no_window_texts(self):
        payload, report = self.build(ini())
        self.assertEqual(payload[:5], b'AWQ2\x0a')
        parts, at = strings(payload, 5, 50)
        self.assertEqual(parts[:5], [b'Question 1 text', b'AnswerOne 1 text', b'AnswerTwo 1 text',
                                     b'AnswerThree 1 text', b''])
        self.assertEqual(payload[at:], b'\x00')
        self.assertEqual(report['voices'], {})

    def test_missing_or_incomplete_ini_gives_no_questions(self):
        for fmt, empty in (('awq1', b'AWQ1\x00'), ('awq2', b'AWQ2\x00\x00')):
            for text in (None, ini(9), ini(drop=(4, 'AnswerTwo'))):
                payload, report = self.build(text, fmt=fmt)
                self.assertEqual(payload, empty)
                self.assertEqual(report['questions'], 0)

    def test_voices_and_window_texts_from_the_game_data(self):
        import chargen_voices
        with tempfile.TemporaryDirectory() as tmp, patch.object(chargen_voices, 'convert_voice', fake_convert):
            data = game_data(tmp)
            out = Path(tmp) / 'stage'
            payload, report = self.build(ini(), data=data, out=out)
            self.assertEqual(payload[:5], b'AWQ2\x0a')
            parts, at = strings(payload, 5, 50)
            # each question's fifth string: its voice line's stem
            self.assertEqual([parts[q * 5 + 4] for q in range(10)], [b'chargenqa%d' % n for n in range(1, 11)])
            self.assertEqual(payload[at], len(chargen_voices.WINDOW_TEXTS))
            texts, end = strings(payload, at + 1, len(chargen_voices.WINDOW_TEXTS))
            self.assertEqual(end, len(payload))
            self.assertEqual(texts, [WINDOW[name].encode('cp1252') for name in chargen_voices.WINDOW_TEXTS])
            # the line, its envelope and its subtitle (the question, NUL-ended), each in the receipt by its SHA-256
            voice = report['voices']['chargenqa3']
            self.assertEqual(voice['source'], 'Sound/Vo/Misc/chargen qa3.mp3')
            self.assertEqual((out / 'id1/intro/chargenqa3.txt').read_bytes(), b'Question 3 text\0')
            for relative, digest in voice['files'].items():
                self.assertEqual(hashlib.sha256((out / relative).read_bytes()).hexdigest(), digest, relative)
            self.assertEqual(sorted(voice['files']), ['id1/intro/chargenqa3.txt', 'id1/sound/intro/chargenqa3.lip',
                                                      'id1/sound/intro/chargenqa3.wav'])

    def test_a_named_voice_line_missing_from_the_game_data_is_refused(self):
        import chargen_voices
        with tempfile.TemporaryDirectory() as tmp, patch.object(chargen_voices, 'convert_voice', fake_convert):
            data = game_data(tmp, voices=[n for n in range(1, 11) if n != 7])
            with self.assertRaisesRegex(ValueError, 'Question 7 names a voice line'):
                self.build(ini(), data=data, out=Path(tmp) / 'stage')
            # a question without a Sound line has no voice: its stem is empty, nothing refused
            payload, report = self.build(ini(sound=False), data=data, out=Path(tmp) / 'stage2')
            self.assertEqual(report['voices'], {})
            parts, _ = strings(payload, 5, 50)
            self.assertEqual({parts[q * 5 + 4] for q in range(10)}, {b''})

    def test_a_missing_window_text_is_refused_never_typed(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = game_data(tmp, settings={k: v for k, v in WINDOW.items() if k != 'sBack'})
            with self.assertRaisesRegex(ValueError, 'sBack'):
                self.build(ini(), data=data, out=Path(tmp) / 'stage')

    def test_the_image_takes_the_voices_checked_against_the_receipt(self):
        import chargen_voices
        import build_aga
        with tempfile.TemporaryDirectory() as tmp, patch.object(chargen_voices, 'convert_voice', fake_convert):
            data = game_data(tmp)
            stage = Path(tmp) / 'stage'
            payload, report = self.build(ini(), data=data, out=stage)
            (stage / 'id1/character').mkdir(parents=True, exist_ok=True)
            (stage / 'id1/character/questions.awq').write_bytes(payload)
            (stage / 'chargen-receipt.json').write_text(json.dumps(report), encoding='utf-8')
            id1 = Path(tmp) / 'image/id1'
            staged = build_aga.install_chargen(stage, id1)
            self.assertEqual(staged['format'], 'AWQ2')
            self.assertEqual(len(staged['voices']), 10)
            self.assertEqual((id1 / 'sound/intro/chargenqa10.wav').read_bytes(),
                             (stage / 'id1/sound/intro/chargenqa10.wav').read_bytes())
            self.assertTrue((id1 / 'intro/chargenqa10.txt').is_file() and (id1 / 'sound/intro/chargenqa1.lip').is_file())
            (stage / 'id1/sound/intro/chargenqa5.wav').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'differs from its stage receipt'):
                build_aga.install_chargen(stage, Path(tmp) / 'image2/id1')

    def test_a_stage_of_its_own_read_by_the_image_only(self):
        import build_parallel
        self.assertEqual(build_parallel.DEPENDENCIES['chargen'], ())
        for name, deps in build_parallel.DEPENDENCIES.items():
            if name != 'image':
                self.assertNotIn('chargen', deps, name)
        source = (ROOT / 'tools/build.py').read_text(encoding='utf-8')
        self.assertIn("step = ('chargen', tool('prepare_chargen.py', *(['--ini', ini] if ini else []), "
                      "'--data-files', args.data_files,", source)
        self.assertIn("if name == 'image' and 'chargen' in names:", (ROOT / 'tools/build_parallel.py').read_text(encoding='utf-8'))

    def test_the_stage_command_names_the_game_data_and_ffmpeg(self):
        import build
        args = build.parser().parse_args([])
        args.data_files = Path('/owned/Data Files')
        (name, command), options = build.chargen_steps(args, lambda *a: ['python3', *a], Path('/run'),
                                                       {'ffmpeg': '/tools/ffmpeg'})
        self.assertEqual(name, 'chargen')
        self.assertEqual(command[command.index('--data-files') + 1], Path('/owned/Data Files'))
        self.assertEqual(command[command.index('--ffmpeg') + 1], '/tools/ffmpeg')
        self.assertEqual(options, ['--chargen', str(Path('/run') / 'chargen')])

    def test_the_install_ini_is_found_beside_data_files(self):
        import build
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'Morrowind' / 'Data Files'
            data.mkdir(parents=True)
            for name in ('Morrowind.esm', 'Morrowind.bsa'):
                (data / name).write_bytes(b'x')
            self.assertIsNone(build.install_ini(data))
            (data.parent / 'Morrowind.ini').write_text(ini(), encoding='cp1252')
            self.assertEqual(build.install_ini(data), data.parent / 'Morrowind.ini')

    def test_engine_offers_questions_only_when_built(self):
        source = (ROOT / 'engine/aga/src/aw_character.c').read_text(encoding='utf-8')
        self.assertIn('"character/questions.awq"', source)
        # the first way of the class choice window greyed out without the questions, not only a colour the font barely
        # shows (CHARGEN-BIRTHSIGN-REVIEW-58); taken only when the file has the ten questions
        self.assertIn('if(way==0 && quiz_available<=0)greyed(', source)
        self.assertIn('static int way_usable(int way){return way==0?quiz_available>0:', source)
        self.assertIn('if(quiz_load()){quiz_at=quiz_answer=0;', source)
        # both formats read; the voice played through the officer's speech path (aw_intro.c)
        self.assertIn('!memcmp(raw,"AWQ2",4)', source)
        self.assertIn('!memcmp(raw,"AWQ1",4)', source)
        intro = (ROOT / 'engine/aga/src/aw_intro.c').read_text(encoding='utf-8')
        self.assertIn('aw_chargen_voice=class_question_voice;aw_chargen_voice_stop=class_question_voice_stop;', intro)
        levelup = (ROOT / 'engine/aga/src/aw_levelup.c').read_text(encoding='utf-8')
        self.assertIn('aw_chargen_class_art=class_art_draw;', levelup)

    def test_engine_window_texts_match_the_stage(self):
        """The engine's order of the windows' texts is the stage's (WINDOW_TEXTS), one each."""
        import prepare_chargen
        import chargen_voices
        source = (ROOT / 'engine/aga/src/aw_character.c').read_text(encoding='utf-8')
        self.assertIn('enum {TEXT_QUESTIONS,TEXT_LIST,TEXT_OWN,TEXT_BACK,TEXT_REFLECT,TEXT_ACCEPT,TEXT_ANOTHER,WAY_TEXTS};', source)
        self.assertEqual(chargen_voices.WINDOW_TEXTS, (
            'sClassChoiceMenu1', 'sClassChoiceMenu2', 'sClassChoiceMenu3', 'sBack',
            'sMessageQuestionAnswer1', 'sMessageQuestionAnswer2', 'sMessageQuestionAnswer3'))
        self.assertIn('#define WAY_TEXT 64', source)
        self.assertEqual(chargen_voices.MAX_WINDOW_TEXT, 63)
        self.assertIn('#define QUIZ_TEXT %d' % prepare_chargen.MAX_TEXT, source)

    def test_the_ini_reader_other_stages_reach_keeps_its_code(self):
        """tools/prepare_levelup.py imports prepare_chargen.ini_sections, so the stages that reach it (combat, mwscript,
        alchemy, security) key that module's top and that function: the class step's new code lives in
        tools/chargen_voices.py, imported only inside build(), so their keys do not move."""
        import ast
        source = (ROOT / 'tools/prepare_chargen.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        # what runs on import (the stage keys' '<top>' unit: the module's statements, its docstring and every
        # function's default values) holds nothing of the class step
        top = [node for node in tree.body if not isinstance(node, ast.FunctionDef)]
        self.assertFalse([n for n in ast.walk(ast.Module(body=top, type_ignores=[]))
                          if isinstance(n, ast.Name) and n.id == 'chargen_voices'])
        self.assertNotIn('AWQ2', ast.get_docstring(tree))
        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        for function in functions.values():
            self.assertFalse(function.args.defaults or function.args.kw_defaults, function.name)
        self.assertIn('    import chargen_voices\n', source[source.index('def build_questions('):])
        self.assertNotIn('chargen_voices', ast.get_source_segment(source, functions['ini_sections']))


if __name__ == '__main__':
    unittest.main()
