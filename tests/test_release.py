import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from release import create_candidate, inspect_source, release, validate_candidate
from release import (INHERITED_PREFIXES, WHITESPACE_BASELINE, check_source_whitespace,
                     load_whitespace_baseline, whitespace_baseline, whitespace_baseline_record,
                     write_whitespace_baseline)

INHERITED = 'docs/aga/COPYING.NEWLIB'
LEGACY = b'Historical text \nClean line\n\n'


def fixture(root):
    root.mkdir()
    (root / "tools").mkdir()
    (root / "README.md").write_text("Synthetic source fixture\n")
    (root / "pyproject.toml").write_text('[project]\nversion = "0.1.0"\n')
    (root / "VERSION").write_text('0.1.0\n')
    (root / "tools/release-files.json").write_text(json.dumps(["README.md", "VERSION", "pyproject.toml", "tools/release-files.json"]))


# Variables that point git at a repository other than the one in the working directory. Exported by a caller (a
# shell that runs the tests from a linked worktree), they would send a test's git init and git add into that
# repository and rewrite its configuration and index. A test's own throwaway repository is made with them removed.
REPOSITORY_VARIABLES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY")


def own_git(*args):
    """Runs git for a test's own throwaway repository, never for one the caller's environment names."""
    env = {name: value for name, value in os.environ.items() if name not in REPOSITORY_VARIABLES}
    return subprocess.run(["git", *args], check=True, env=env)


def own_checkout(root, *tracked):
    """Makes ROOT a git checkout of its own and tracks the paths TRACKED (relative to ROOT) in it."""
    own_git("init", "-q", str(root))
    if tracked:
        own_git("-C", str(root), "add", "--", *tracked)


def tree_bytes(top):
    """Every path under TOP with its bytes (None for a folder): equal before and after = nothing was written."""
    return {path.relative_to(top).as_posix(): None if path.is_dir() else path.read_bytes()
            for path in sorted(top.rglob("*"))}


def ledger(root, state="released", other=None):
    """A CHIM inclusion ledger in the fixture (tools/chim_inclusion.py): VERSION's entry in STATE (None: no entry),
    and OTHER (another version) as released."""
    evidence = {"cells": {}, "archive_sha256": "a" * 64, "evidence_sha256": "b" * 64}
    builds = [dict(evidence, version="v" + (root / "VERSION").read_text().strip(), state=state)] if state else []
    builds += [dict(evidence, version=other, state="released")] if other else []
    (root / "amiwind-toolkit").mkdir(exist_ok=True)
    (root / "amiwind-toolkit/chim-inclusion.json").write_text(
        json.dumps({"format": "aw-chim-inclusion-1", "builds": builds}) + "\n")
    files = json.loads((root / "tools/release-files.json").read_text())
    (root / "tools/release-files.json").write_text(json.dumps(files + ["amiwind-toolkit/chim-inclusion.json"]))


class Release(unittest.TestCase):
    def test_only_project_authored_source_graphic_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            fixture(root)
            name = 'docs/images/amiwind-shared-sky-build-comparison.svg'
            (root / name).parent.mkdir(parents=True)
            (root / name).write_text('<svg xmlns="http://www.w3.org/2000/svg"/>\n')
            listing = root / 'tools/release-files.json'
            base = json.loads(listing.read_text())
            listing.write_text(json.dumps(base + [name]) + '\n')
            inspect_source(root)
            (root / name).write_bytes(b'not text\0')
            with self.assertRaisesRegex(ValueError, 'binary or oversized'):
                inspect_source(root)
            (root / name).unlink()
            other = 'docs/images/unreviewed.svg'
            (root / other).write_text('<svg/>\n')
            listing.write_text(json.dumps(base + [other]) + '\n')
            with self.assertRaisesRegex(ValueError, 'Unexpected distributable'):
                inspect_source(root)

    def test_only_selected_bounded_documentation_clip_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"repo"
            fixture(root)
            media = root/'docs/images'
            media.mkdir(parents=True)
            name = 'docs/images/amiwind-v0.0.23-dev2-port.gif'
            allowlist = root/'tools/release-files.json'
            paths = json.loads(allowlist.read_text()) + ['.gitignore']
            (root/'.gitignore').write_text('*.gif\n!/' + name + '\n')
            allowlist.write_text(json.dumps(paths + [name]) + '\n')
            (root/name).write_bytes(b'GIF89a\0')
            inspect_source(root)
            for invalid in (b'not a GIF', b'GIF89a' + b'\0'*4194304):
                (root/name).write_bytes(invalid)
                with self.assertRaisesRegex(ValueError, 'Invalid public GIF'):
                    inspect_source(root)
            other = 'docs/images/unreviewed.gif'
            allowlist.write_text(json.dumps(paths + [other]) + '\n')
            (root/name).unlink()
            (root/other).write_bytes(b'GIF89a\0')
            with self.assertRaisesRegex(ValueError, 'Unexpected distributable'):
                inspect_source(root)

    def test_save_fixture_is_only_the_reviewed_file(self):
        # SAVE-IMPORT-57 (review 20261228T090544Z): the packaged Hors save is the reviewed file, pinned by the
        # builder's digest; another file, a truncated one or a one-byte edit with a valid header is refused
        reviewed = (Path(__file__).resolve().parents[1] / 'config/hors-super.aws').read_bytes()
        digest = 'df8e92317eecd28b3ea21c91f5fadbf6c1d7e00f7eea6752aed43ad123cf1d38'
        self.assertEqual((len(reviewed), hashlib.sha256(reviewed).hexdigest()), (47137, digest))
        changed = bytearray(reviewed)
        changed[len(changed) // 2] ^= 1
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            fixture(root)
            name = 'config/hors-super.aws'
            (root / 'config').mkdir()
            listing = root / 'tools/release-files.json'
            listing.write_text(json.dumps(json.loads(listing.read_text()) + [name]) + '\n')
            (root / name).write_bytes(reviewed)
            self.assertEqual(inspect_source(root)[name], reviewed)
            for label, data in (('replaced by another save of its size', b'AWS4' + b'\1' * (len(reviewed) - 4)),
                                ('one byte changed', bytes(changed)),
                                ('the header alone', b'AWS4'),
                                ('truncated to half', reviewed[:len(reviewed) // 2]),
                                ('one byte short', reviewed[:-1]),
                                ('one byte more', reviewed + b'\0'),
                                ('another magic', b'AWS3' + reviewed[4:])):
                with self.subTest(label):
                    (root / name).write_bytes(data)
                    with self.assertRaisesRegex(ValueError, 'Invalid save fixture: config/hors-super.aws'):
                        inspect_source(root)
            (root / name).write_bytes(reviewed)
            self.assertEqual(inspect_source(root)[name], reviewed)
        import release as packaging
        self.assertEqual(packaging.SAVE_FIXTURE_SHA256, {name: digest})
        self.assertEqual(packaging.SAVE_FIXTURES, {name})

    def test_selected_screenshot_requires_tracking_exception(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'repo';fixture(root)
            name='docs/images/amiwind-v0.0.24-rc3-dagoth.png'
            (root/name).parent.mkdir(parents=True);(root/name).write_bytes(b'\x89PNG\r\n\x1a\n')
            (root/'.gitignore').write_text('*.png\n')
            listing=root/'tools/release-files.json'
            listing.write_text(json.dumps(json.loads(listing.read_text())+[name,'.gitignore'])+'\n')
            with self.assertRaisesRegex(ValueError,'gitignore exception'):inspect_source(root)
            (root/'.gitignore').write_text('*.png\n!/'+name+'\n')
            inspect_source(root)

    def test_original_reference_screenshot_is_not_public_documentation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            fixture(root)
            name = 'docs/images/amiwind-v0.0.33-fix-ship-light-openmw.png'
            (root / name).parent.mkdir(parents=True)
            (root / name).write_bytes(b'\x89PNG\r\n\x1a\n')
            (root / '.gitignore').write_text('*.png\n!/' + name + '\n')
            listing = root / 'tools/release-files.json'
            listing.write_text(json.dumps(json.loads(listing.read_text()) + [name, '.gitignore']) + '\n')
            with self.assertRaisesRegex(ValueError, 'Unexpected distributable'):
                inspect_source(root)

    def test_unknown_content_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"repo"
            fixture(root)
            (root / "accidental.mp3").write_bytes(b"example")
            with self.assertRaises(ValueError):
                inspect_source(root)

    def test_reproducible_archive_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"repo"
            fixture(root)
            a, b = Path(tmp)/"a.zip", Path(tmp)/"b.zip"
            create_candidate(root, a)
            create_candidate(root, b)
            self.assertEqual(hashlib.sha256(a.read_bytes()).digest(), hashlib.sha256(b.read_bytes()).digest())
            self.assertEqual(validate_candidate(root, a)["status"], "passed")
            unpacked = Path(tmp)/"unpacked"
            with zipfile.ZipFile(a) as z:
                z.extractall(unpacked)
            self.assertEqual(set(inspect_source(unpacked/"amiwind")), set(inspect_source(root)))
            with zipfile.ZipFile(a, "a") as z:
                z.writestr("amiwind/extra.dat", b"test")
            with self.assertRaises(ValueError):
                validate_candidate(root, a)

    def test_existing_release_is_immutable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, workspace = Path(tmp)/"repo", Path(tmp)/"workspace"
            fixture(root)
            ledger(root, "released")
            first = release(root, workspace)
            before = Path(first["archive"]).read_bytes()
            with self.assertRaises(ValueError):
                release(root, workspace)
            self.assertEqual(before, Path(first["archive"]).read_bytes())

    def test_a_release_the_inclusion_ledger_lacks_is_refused(self):
        # TRACKER-INCLUSION-NOT-RUN-SINCE-44-48: rc and final need their version in the ledger as released
        for version, state, refused in (("0.1.0", None, "lacks v0.1.0"), ("0.1.0", "packaged", "only as packaged"),
                                        ("0.1.0-rc1", None, "lacks v0.1.0-rc1"), ("0.1.0-dev1", None, None)):
            with self.subTest(version=version, state=state), tempfile.TemporaryDirectory() as tmp:
                root, workspace = Path(tmp)/"repo", Path(tmp)/"workspace"
                fixture(root)
                (root / "VERSION").write_text(version + "\n")
                ledger(root, state, "v9.9.9")
                if refused:
                    with self.assertRaisesRegex(ValueError, "Release refused: .*" + refused):
                        release(root, workspace)
                    self.assertFalse((workspace / "releases").exists() and any((workspace / "releases").iterdir()))
                else:
                    self.assertEqual(release(root, workspace)["status"], "passed")

    def test_whitespace_blocks_inspection_and_packaging(self):
        for bad in (b'word \n', b'word\t\n', b' \n', b'    \n', b' \tword\n', b'word\n\n'):
            with self.subTest(source=bad), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / 'repo'
                fixture(root)
                (root / 'README.md').write_bytes(bad)
                with self.assertRaisesRegex(ValueError, 'whitespace check failed'):
                    inspect_source(root)
                candidate = Path(tmp) / 'candidate.zip'
                with self.assertRaisesRegex(ValueError, 'whitespace check failed'):
                    create_candidate(root, candidate)
                self.assertFalse(candidate.exists())

    # RELEASE-WS-BASELINE-VERSION-33: inherited files are recognised from the last PUBLISHED release
    # (docs/WHITESPACE-BASELINE.json), not from a docs/releases/patches/PATCH-v<VERSION>.json made per VERSION.
    def inherited_fixture(self, root, version='0.1.0'):
        fixture(root)
        (root / 'VERSION').write_text(version + '\n')
        (root / 'pyproject.toml').write_text(f'[project]\nversion = "{version}"\n')
        (root / 'docs/aga').mkdir(parents=True)
        (root / INHERITED).write_bytes(LEGACY)
        record = {'note': 'test', 'release': '0.0.32', 'commit': 'a' * 40,
                  'files': {INHERITED: hashlib.sha256(LEGACY).hexdigest()}}
        (root / WHITESPACE_BASELINE).write_text(json.dumps(record, indent=2) + '\n')
        allowlist = root / 'tools/release-files.json'
        allowlist.write_text(json.dumps(json.loads(allowlist.read_text()) + [INHERITED, WHITESPACE_BASELINE]) + '\n')

    def test_new_version_needs_no_patch_file_for_unchanged_inherited_files(self):
        for version in ('0.1.0', '0.0.33-dev1', '0.0.34'):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / 'repo'
                self.inherited_fixture(root, version)
                self.assertEqual(list((root / 'docs').glob('PATCH-*')), [])
                self.assertEqual(list((root / 'docs' / 'releases' / 'patches').glob('PATCH-*')), [])
                inspect_source(root)
                candidate = Path(tmp) / 'candidate.zip'
                create_candidate(root, candidate)
                self.assertEqual(validate_candidate(root, candidate)['status'], 'passed')

    def test_new_whitespace_in_our_own_file_still_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            self.inherited_fixture(root)
            (root / 'README.md').write_bytes(b'Synthetic source fixture \n')
            with self.assertRaisesRegex(ValueError, r'README\.md:1: trailing whitespace') as caught:
                inspect_source(root)
            self.assertNotIn(INHERITED, str(caught.exception))

    def test_edited_inherited_file_is_checked_in_full(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            self.inherited_fixture(root)
            (root / INHERITED).write_bytes(LEGACY.replace(b'Clean line', b'Edited line'))
            with self.assertRaises(ValueError) as caught:
                inspect_source(root)
            # The untouched historical defects count once the file is edited.
            self.assertIn(f'{INHERITED}:1: trailing whitespace', str(caught.exception))
            self.assertIn(f'{INHERITED}:3: blank line at EOF', str(caught.exception))

    def test_baseline_never_exempts_project_authored_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            self.inherited_fixture(root)
            own = b'Synthetic source fixture \n'
            (root / 'README.md').write_bytes(own)
            record = json.loads((root / WHITESPACE_BASELINE).read_text())
            record['files']['README.md'] = hashlib.sha256(own).hexdigest()
            (root / WHITESPACE_BASELINE).write_text(json.dumps(record, indent=2) + '\n')
            with self.assertRaisesRegex(ValueError, r'README\.md:1: trailing whitespace'):
                inspect_source(root)

    def test_patch_file_is_not_a_whitespace_baseline_and_missing_baseline_says_what_to_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            self.inherited_fixture(root)
            (root / WHITESPACE_BASELINE).unlink()
            patch_name = 'docs/releases/patches/PATCH-v0.1.0.json'
            (root / patch_name).parent.mkdir(parents=True)
            (root / patch_name).write_text(json.dumps({'base_files': {
                INHERITED: {'sha256': hashlib.sha256(LEGACY).hexdigest()}}}) + '\n')
            allowlist = root / 'tools/release-files.json'
            names = [n for n in json.loads(allowlist.read_text()) if n != WHITESPACE_BASELINE] + [patch_name]
            allowlist.write_text(json.dumps(names) + '\n')
            with self.assertRaisesRegex(ValueError, r'is missing.*release\.py --whitespace-baseline v<LAST PUBLISHED'):
                inspect_source(root)

    def test_invalid_baseline_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'repo'
            self.inherited_fixture(root)
            (root / WHITESPACE_BASELINE).write_text(json.dumps({'release': '0.0.32', 'commit': 'a' * 40,
                                                                'files': {INHERITED: 'not-a-hash'}}) + '\n')
            with self.assertRaisesRegex(ValueError, 'Invalid docs/WHITESPACE-BASELINE.json'):
                inspect_source(root)

    def test_engine_file_exemption_and_full_check_after_edit(self):
        name = 'engine/aga/src/example.c'
        record = {'release': '0.0.32', 'commit': 'b' * 40, 'files': {name: hashlib.sha256(LEGACY).hexdigest()}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'docs').mkdir()
            (root / WHITESPACE_BASELINE).write_text(json.dumps(record) + '\n')
            check_source_whitespace(root, {name: LEGACY})
            with self.assertRaisesRegex(ValueError, 'example.c:1: trailing whitespace'):
                check_source_whitespace(root, {name: LEGACY + b'new\n'})

    def test_repository_baseline_is_keyed_to_a_published_release(self):
        root = Path(__file__).resolve().parents[1]
        record = load_whitespace_baseline(root)
        self.assertIsNotNone(record, 'docs/WHITESPACE-BASELINE.json is required')
        self.assertRegex(record['release'], r'^\d+\.\d+\.\d+$', 'baseline must be a published final release')
        self.assertEqual(list(record['files']), sorted(record['files']))
        for name in record['files']:
            self.assertTrue(name.startswith(INHERITED_PREFIXES), name)
        self.assertIn(WHITESPACE_BASELINE, json.loads((root / 'tools/release-files.json').read_text()))
        # The writer refuses any commit its release tag does not name. Where git and the tag are present
        # (a developer clone), the file must also equal a fresh write; the offline gate image has no git.
        tag = f'v{record["release"]}'
        if shutil.which('git') and (root / '.git').exists() and not subprocess.run(
                ['git', '-C', str(root), 'rev-parse', '--verify', '--quiet', tag + '^{commit}'],
                capture_output=True).returncode:
            self.assertEqual(whitespace_baseline(root, tag), record,
                             f'stale: run python3 tools/release.py --whitespace-baseline {tag}')

    def test_baseline_record_requires_the_published_tag_and_lists_only_inherited_defects(self):
        blobs = {'VERSION': b'0.1.0\n', 'engine/aga/src/old.c': LEGACY, 'engine/aga/src/clean.c': b'int x;\n',
                 'docs/aga/COPYING.NEWLIB': LEGACY, 'docs/notes.md': b'Own text \n', 'tools/own.py': LEGACY,
                 'engine/aga/src/data.bin': b'\0 \n'}
        with self.assertRaisesRegex(ValueError, 'not the published release: tag v0.1.0'):
            whitespace_baseline_record(blobs, 'c' * 40, '')
        with self.assertRaisesRegex(ValueError, 'not the published release'):
            whitespace_baseline_record(blobs, 'c' * 40, 'd' * 40)
        record = whitespace_baseline_record(blobs, 'c' * 40, 'c' * 40)
        digest = hashlib.sha256(LEGACY).hexdigest()
        self.assertEqual(record['release'], '0.1.0')
        self.assertEqual(record['files'], {'docs/aga/COPYING.NEWLIB': digest, 'engine/aga/src/old.c': digest})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'docs').mkdir()
            (root / WHITESPACE_BASELINE).write_text(json.dumps(record) + '\n')
            check_source_whitespace(root, {'engine/aga/src/old.c': LEGACY, 'VERSION': b'0.2.0-dev1\n'})

    def test_baseline_writer_writes_lf_json_and_reports_the_release(self):
        record = {'note': 'n', 'release': '0.1.0', 'commit': 'c' * 40,
                  'files': {'engine/aga/src/old.c': hashlib.sha256(LEGACY).hexdigest()}}
        with tempfile.TemporaryDirectory() as tmp, mock.patch('release.whitespace_baseline', return_value=record):
            root = Path(tmp)
            (root / 'docs').mkdir()
            result = write_whitespace_baseline(root, 'v0.1.0')
            raw = (root / WHITESPACE_BASELINE).read_bytes()
            self.assertNotIn(b'\r', raw)
            self.assertTrue(raw.endswith(b'}\n'))
            self.assertEqual(json.loads(raw), record)
            self.assertEqual(load_whitespace_baseline(root), record)
            self.assertEqual(result['inherited_files'], 1)


class TestListing(unittest.TestCase):
    """OPS-GATE-UNLISTED-TESTS-36: the gate stages only the files of tools/release-files.json, so a test source
    missing from the list never runs (TEST-GODMODE-UNLISTED-36). The check names every such file."""

    def test_unlisted_test_sources_are_named(self):
        import release as module
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            fixture(root)
            names = json.loads((root / "tools/release-files.json").read_text())
            (root / "tests/native").mkdir(parents=True)
            (root / "tests/__pycache__").mkdir()
            for name in ("tests/test_listed.py", "tests/test_new.py", "tests/native/probe.c",
                         "tests/__pycache__/test_new.py", "tests/fixture.txt"):
                (root / name).write_text("x = 1\n")
            (root / "tools/release-files.json").write_text(json.dumps(names + ["tests/test_listed.py"]))
            self.assertEqual(module.unlisted_test_files(root), ["tests/native/probe.c", "tests/test_new.py"])
            with self.assertRaisesRegex(ValueError, "tests/native/probe.c, tests/test_new.py"):
                module.check_test_listing(root)
            with mock.patch.dict(module.UNLISTED_TESTS_ALLOWED, {"tests/native/probe.c": "documented reason"}):
                self.assertEqual(module.unlisted_test_files(root), ["tests/test_new.py"])

    def test_git_checkout_counts_tracked_and_untracked_but_not_ignored_files(self):
        import release as module
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            fixture(root)
            (root / "tests").mkdir()
            (root / ".gitignore").write_text("tests/ignored_*.py\n")
            for name in ("tests/test_tracked.py", "tests/test_untracked.py", "tests/ignored_scratch.py"):
                (root / name).write_text("x = 1\n")
            (root / ".git").mkdir()
            listing = b"tests/test_tracked.py\0tests/test_untracked.py\0tests/gone.py\0"
            with mock.patch.object(module.subprocess, "check_output", return_value=listing) as git:
                self.assertEqual(module.unlisted_test_files(root), ["tests/test_tracked.py", "tests/test_untracked.py"])
            self.assertIn("--others", git.call_args[0][0])
            self.assertIn("--exclude-standard", git.call_args[0][0])
            if shutil.which("git"):  # the same with a real git checkout (the gate images may have no git)
                shutil.rmtree(root / ".git")
                own_checkout(root, "tests/test_tracked.py")
                self.assertEqual(module.unlisted_test_files(root), ["tests/test_tracked.py", "tests/test_untracked.py"])

    def test_own_checkout_leaves_the_callers_repository_alone(self):
        """GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE exported by the caller (here a decoy repository) never reach the
        git that makes a test's own checkout: every call runs without them, the decoy keeps every byte and the
        checkout is made where the test asks. Without git in the image the calls are recorded, not run."""
        have_git = bool(shutil.which("git"))
        real_run, calls = subprocess.run, []

        def record(command, **options):
            calls.append((command, options.get("env")))
            return real_run(command, **options) if have_git else subprocess.CompletedProcess(command, 0)

        with tempfile.TemporaryDirectory() as tmp:
            decoy, root = Path(tmp) / "decoy", Path(tmp) / "repo"
            decoy.mkdir()
            (decoy / "kept.txt").write_text("decoy\n")
            if have_git:
                own_checkout(decoy, "kept.txt")
            else:
                (decoy / ".git").mkdir()
                (decoy / ".git/config").write_text("[core]\n\trepositoryformatversion = 0\n")
                (decoy / ".git/index").write_bytes(b"decoy index\n")
            before = tree_bytes(decoy)
            self.assertIn(".git/index", before)
            fixture(root)
            (root / "tests").mkdir()
            (root / "tests/test_tracked.py").write_text("x = 1\n")
            leaked = {"GIT_DIR": str(decoy / ".git"), "GIT_WORK_TREE": str(decoy),
                      "GIT_INDEX_FILE": str(decoy / ".git/index")}
            with mock.patch.dict(os.environ, leaked), mock.patch.object(subprocess, "run", side_effect=record):
                own_checkout(root, "tests/test_tracked.py")
            self.assertEqual(len(calls), 2)
            for command, env in calls:
                self.assertIsNotNone(env, command)
                self.assertFalse(set(leaked) & set(env), command)
                self.assertEqual(env.get("PATH"), os.environ.get("PATH"), command)
            self.assertEqual(tree_bytes(decoy), before, "the caller's repository was written")
            if have_git:
                self.assertTrue((root / ".git/index").is_file(), "the test's own checkout was not made")

    def test_every_test_source_of_this_checkout_is_listed(self):
        import release as module
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(module.unlisted_test_files(root), [],
                         "add these test files to tools/release-files.json: the gate stages only listed files")
