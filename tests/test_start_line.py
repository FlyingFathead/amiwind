"""The start line's options reach the game (ENGINE-ARGS-32).

The C library's start code hands main one argument on every start from a shell, so -heapmb, -surfcachesize, -chimcache and
-awserial were never found. The engine now takes these four, and nothing else, from AmigaOS's own copy of the line
(GetArgStr): a line that holds anything else, or an option without a right number, is not used at all. The rules are compiled
here on the host from the engine's own text: the line (sys_amiga.c), and the size and the fallback of the surface cache
(vid_amiga.c)."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYS = ROOT / 'engine/aga/src/sys_amiga.c'
QUAKEDEF = ROOT / 'engine/aga/src/quakedef.h'
VID = ROOT / 'engine/aga/src/vid_amiga.c'


def part(path, name):
    text = path.read_text(encoding='utf-8')
    found = re.search(r'/\* %s begin \*/\n(.*?)/\* %s end \*/' % (name, name), text, re.S)
    if not found:
        raise AssertionError('%s has no part %s' % (path.name, name))
    return found.group(1)


def least_heap():
    """The smallest -heapmb: the engine's own smallest memory in whole MiB, rounded up, and the line that says so in C."""
    bytes_ = int(re.search(r'^#define\s+MINIMUM_MEMORY\s+(0x[0-9a-fA-F]+)\s*$', QUAKEDEF.read_text(encoding='utf-8'), re.M).group(1), 16)
    rule = re.search(r'^#define AW_HEAP_LEAST_MB .*$', SYS.read_text(encoding='utf-8'), re.M).group(0)
    return -(-bytes_ // 1048576), '#define MINIMUM_MEMORY %#x\n%s\n' % (bytes_, rule)


def build(source, folder):
    path = Path(folder) / 'rule.c'
    path.write_text(source, encoding='utf-8')
    binary = Path(folder) / 'rule'
    subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                    '-o', str(binary), str(path)], check=True)
    return binary


@unittest.skipUnless(shutil.which('cc'), 'host C compiler required')
class StartLineTests(unittest.TestCase):
    """Sys_StartLine: what a line gives, in buffers of exactly the engine's size."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.least, rule = least_heap()
        cls.binary = build('#include <stdio.h>\n#include <string.h>\n#include <stdlib.h>\n' + rule + part(SYS, 'aw_start_line') + '''
int main(int argc, char **argv) {
    char (*text)[AW_START_LETTERS] = malloc(AW_START_OPTIONS*2*AW_START_LETTERS), *why = malloc(96);
    char **words = malloc((AW_START_OPTIONS*2 + 2) * sizeof(*words)), *line = argc > 1 ? strdup(argv[1]) : NULL;
    int n, i;
    memset(text, 'z', AW_START_OPTIONS*2*AW_START_LETTERS);
    words[0] = "AmiWind";
    n = Sys_StartLine(line, text, words, why, 96);
    printf("%d\\n%s\\n", n, why);
    for (i = 0; i < n; i++) printf("[%s]\\n", words[i]);
    printf("%s\\n", words[n] ? "open" : "closed");
    if (line && strcmp(line, argv[1])) return 3;
    free(text); free(words); free(why); free(line);
    return 0;
}
''', cls.folder.name)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def read(self, *line):
        out = subprocess.run([str(self.binary), *line], capture_output=True, text=True, check=True).stdout.split('\n')
        count = int(out[0])
        words = [row[1:-1] for row in out[2:2 + count]]
        self.assertEqual(out[2 + count], 'closed')
        self.assertEqual(words[0], 'AmiWind')
        return words[1:], out[1]

    def refused(self, line, *parts):
        words, why = self.read(line)
        self.assertEqual(words, [], line[:60])
        for text in parts:
            self.assertIn(text, why, line[:60])
        self.assertTrue(why, line[:60])
        self.assertLess(len(why), 95)

    def test_a_start_without_options(self):
        for line in ((), ('',), ('\n',), ('  \t \n',), (' \r\n',)):
            self.assertEqual(self.read(*line), ([], ''))

    def test_options_as_the_shell_hands_them_over(self):
        self.assertEqual(self.read('-surfcachesize 3072\n'), (['-surfcachesize', '3072'], ''))
        self.assertEqual(self.read('  -heapmb\t20   -awserial \r\n'), (['-heapmb', '20', '-awserial'], ''))
        self.assertEqual(self.read('-awserial -heapmb 20'), (['-awserial', '-heapmb', '20'], ''))      # no line end
        self.assertEqual(self.read('-heapmb 20\n-surfcachesize 1\n'), (['-heapmb', '20'], ''))          # one line only
        self.assertEqual(self.read('-heapmb 2047 -surfcachesize 16384 -chimcache 1048576 -awserial\n'),
                         (['-heapmb', '2047', '-surfcachesize', '16384', '-chimcache', '1048576', '-awserial'], ''))

    def test_the_numbers(self):
        for option, good, bad in (('-heapmb', ('6', '20', '2047', '0032'), ('0', '1', '5', '005', '2048', '-1', '20MB', '6.5', '+6', '""')),
                                  ('-surfcachesize', ('512', '3072', '16384'), ('0', '511', '16385', '12x')),
                                  ('-chimcache', ('0', '256', '32768', '1048576'), ('1', '255', '1048577', '00x', '-0'))):
            for value in good:
                self.assertEqual(self.read('%s %s\n' % (option, value)), ([option, value], ''))
            for value in bad + ('9' * 15, '9' * 16, '9' * 400, '0' * 16, '-awserial'):
                self.refused('%s %s\n' % (option, value), option, 'needs a whole number')
        self.assertIn('0 or from 256 to 1048576', self.read('-chimcache 5')[1])

    def test_a_heap_too_small_for_the_game_is_refused_with_the_whole_line(self):
        """Host_Init stops below MINIMUM_MEMORY however much is free: a line that asks for less is not used, nor any part of it."""
        self.assertEqual(self.least, 6)
        for value in range(0, self.least):
            self.refused('-heapmb %d\n' % value, '-heapmb needs a whole number from 6 to 2047')
            self.refused('-awserial -heapmb %d\n' % value, '-heapmb needs a whole number from 6 to 2047')
            self.refused('-heapmb %d -awserial\n' % value, '-heapmb needs a whole number from 6 to 2047')
        self.assertEqual(self.read('-awserial -heapmb 6\n'), (['-awserial', '-heapmb', '6'], ''))
        text = SYS.read_text(encoding='utf-8')
        self.assertIn('value < AW_HEAP_LEAST_MB || value > 2047', text)     # Sys_HeapArgument: a line from the library itself
        host = (ROOT / 'engine/aga/src/host.c').read_text(encoding='utf-8')
        self.assertIn('if (parms->memsize < minimum_memory)', host)

    def test_an_option_without_its_number_is_not_used(self):
        """-chimcache alone counted as -chimcache 0: it turned the cache beside the heap off."""
        for line in ('-chimcache', '-chimcache \n', '-awserial -heapmb\n', '-heapmb 20 -surfcachesize\n'):
            self.refused(line, 'needs a whole number')

    def test_every_option_of_the_engine_that_is_not_ours_is_refused(self):
        """Lines written while every option was ignored must not start to do things: -record writes over quake.vcr."""
        found = set()
        for path in sorted((ROOT / 'engine/aga/src').rglob('*')):
            if path.suffix in ('.c', '.h', '.inc'):
                found.update(re.findall(r'COM_CheckParm ?\("(-\w+)"\)', path.read_text(encoding='utf-8', errors='replace')))
        self.assertIn('-record', found)
        self.assertGreater(len(found), 25)
        ours = {'-surfcachesize', '-chimcache', '-awserial'}
        self.assertLessEqual(ours, found)
        for option in sorted(found - ours) + ['+exec', '+map', 'prison', '-HEAPMB', '-heapm', '-heapmbs', '"-heapmb"']:
            self.refused(option + '\n', 'is not a start option')
            self.refused('-heapmb 20 %s 1\n' % option, 'is not a start option')
            self.refused('%s 1 -heapmb 20\n' % option, 'is not a start option')

    def test_long_and_repeated_lines(self):
        self.refused('-heapmb 20 -heapmb 21\n', '-heapmb', 'twice')
        self.refused('-awserial -awserial\n', 'twice')
        self.refused('x' * 5000, 'is not a start option', 'x' * 24)
        self.refused(' '.join(['w%d' % i for i in range(23)]) + ' -listen 1\n', '"w0"')
        self.assertEqual(self.read(' ' * 3000 + '-heapmb' + ' ' * 3000 + '20' + ' ' * 3000), (['-heapmb', '20'], ''))


class StartOrderTests(unittest.TestCase):
    """main's own text: the boot volume, then the line, then the heap; a Workbench start and a line the library cut keep their words."""

    def test_the_order_and_the_three_ways_to_start(self):
        text = SYS.read_text(encoding='utf-8')
        body = text[text.index('int main(int argc, char *argv[])'):]
        order = ['AW_WaitBootVolumeValidated();', 'if (argc == 0) { argc = 1; argv = start_argv; }', 'else if (argc == 1)',
                 'Sys_StartLine((const char *)GetArgStr()', 'Sys_Init(Sys_HeapArgument(argc, argv));', 'COM_InitArgv(argc, argv);',
                 'Host_Init(&quakeparms);', 'The start line is not used: %s', 'Start options: %s']
        places = [body.index(step) for step in order]
        self.assertEqual(places, sorted(places))
        self.assertEqual(body.count('GetArgStr()'), 1)          # more than one word from the library: used as they are
        # the line is read, and a refused one answered, before the recording and the network look for their options
        host = (ROOT / 'engine/aga/src/host.c').read_text(encoding='utf-8')
        init = host[host.index('void Host_Init (quakeparms_t *parms)'):]
        self.assertLess(init.index('Host_InitVCR'), init.index('Host_InitLocal'))

    def test_the_room_for_the_words(self):
        text = SYS.read_text(encoding='utf-8')
        options = int(re.search(r'#define AW_START_OPTIONS (\d+)', text).group(1))
        letters = int(re.search(r'#define AW_START_LETTERS (\d+)', text).group(1))
        table = re.search(r'aw_start_options\[AW_START_OPTIONS\] = \{\n(.*?)\n\};', text, re.S).group(1)
        names = re.findall(r'\{"(-\w+)", \w+, (\d+), [01]\}', table)
        self.assertEqual(len(names), options)
        for name, high in names:
            self.assertLess(max(len(name), len(high)), letters)
        kept = int(re.search(r'#define MAX_NUM_ARGVS\s+(\d+)', (ROOT / 'engine/aga/src/quakedef.h').read_text(encoding='utf-8')).group(1))
        self.assertLess(options*2 + 1, kept)
        # the same ranges as the code that reads the options
        vid = VID.read_text(encoding='utf-8')
        self.assertEqual(dict(names)['-surfcachesize'], re.search(r'#define AW_SURFCACHE_KB_MAX (\d+)', vid).group(1))
        self.assertIn('{"-surfcachesize", %s,' % re.search(r'#define AW_SURFCACHE_KB_MIN (\d+)', vid).group(1), text)
        self.assertIn('cache_bytes = (long)Q_atoi (com_argv[p+1]) * 1024;', (ROOT / 'engine/aga/src/chim/chim_world.c').read_text(encoding='utf-8'))
        self.assertLess(int(dict(names)['-chimcache']) * 1024, 2**31)


@unittest.skipUnless(shutil.which('cc'), 'host C compiler required')
class SurfaceCacheOptionTests(unittest.TestCase):
    """-surfcachesize KB: used as asked inside the range, the built size otherwise; before, any text became a size."""

    def asked(self, *args):
        source = '''#include <stdio.h>
#include <string.h>
static int com_argc; static char **com_argv;
#define Con_Printf printf
static int COM_CheckParm(char *parm){int i;for(i=1;i<com_argc;i++)if(!strcmp(parm,com_argv[i]))return i;return 0;}
''' + part(VID, 'aw_surfcache_asked') + '''
int main(int argc,char **argv){com_argc=argc;com_argv=argv;printf("bytes %d\\n",AW_SurfaceCacheAsked());return 0;}
'''
        with tempfile.TemporaryDirectory() as tmp:
            return subprocess.run([str(build(source, tmp)), *args], capture_output=True, text=True, check=True).stdout

    def test_the_range(self):
        self.assertEqual(self.asked(), 'bytes 0\n')
        self.assertEqual(self.asked('-surfcachesize', '3072'), 'bytes 3145728\n')
        self.assertEqual(self.asked('-surfcachesize', '512'), 'bytes 524288\n')
        self.assertEqual(self.asked('-surfcachesize', '16384'), 'bytes 16777216\n')
        for bad in ('0', '511', '16385', '99999999999999', '12x', '-1', 'big', ''):
            out = self.asked('-surfcachesize', bad)
            self.assertIn('takes a whole number of KB from 512 to 16384', out, bad)
            self.assertTrue(out.endswith('bytes 0\n'), bad)
        self.assertTrue(self.asked('-surfcachesize').endswith('bytes 0\n'))

    def taken(self, free, *args):
        """the cache AW_SurfaceCacheTake gets with so many bytes free, and what it says"""
        source = '''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned char byte;
static int com_argc; static char **com_argv; static long room;
#define Con_Printf printf
static int COM_CheckParm(char *parm){int i;for(i=1;i<com_argc;i++)if(!strcmp(parm,com_argv[i]))return i;return 0;}
static void *AW_TryMalloc(unsigned long n){return (long)n>room?NULL:malloc(n);}
#define AW_SURFCACHE_DEFAULT (2048*1024)
static int AW_SurfaceCacheBefore(int width,int height){return (width*height/(320*200))*256*1024*2;}
''' + part(VID, 'aw_surfcache_asked') + part(VID, 'aw_surfcache_take') + '''
int main(int argc,char **argv){int got=0;byte *p;room=atol(argv[1]);com_argc=argc-1;com_argv=argv+1;
p=AW_SurfaceCacheTake(320,200,&got);printf("%s %d\\n",p?"took":"none",got);free(p);return 0;}
'''
        with tempfile.TemporaryDirectory() as tmp:
            return subprocess.run([str(build(source, tmp)), str(free), *args], capture_output=True, text=True, check=True).stdout

    def test_an_asked_size_that_is_not_free_falls_to_the_built_one(self):
        """It fell to 512 KB, a quarter of the built size, although the built size was free."""
        mb = 1 << 20
        self.assertEqual(self.taken(8*mb), 'took 2097152\n')                       # nothing asked: nothing said
        self.assertEqual(self.taken(8*mb, '-surfcachesize', '3072'), 'Surface cache: 3072 KB\ntook 3145728\n')
        out = self.taken(5*mb//2, '-surfcachesize', '3072')
        self.assertIn('Surface cache: 3072 KB not free, trying 2048 KB', out)
        self.assertTrue(out.endswith('Surface cache: 2048 KB\ntook 2097152\n'), out)
        out = self.taken(mb, '-surfcachesize', '3072')
        self.assertIn('2048 KB not free, trying 512 KB', out)
        self.assertTrue(out.endswith('took 524288\n'), out)
        self.assertIn('Surface cache: 2048 KB not free, trying 512 KB', self.taken(mb))
        self.assertTrue(self.taken(mb).endswith('took 524288\n'))
        self.assertTrue(self.taken(1000).endswith('none 524288\n'))


if __name__ == '__main__':
    unittest.main()
