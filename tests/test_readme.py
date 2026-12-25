"""What the README states as a number, a list, a table or an example is what the code, the stored measurements and the commands give.
The timings and the results of the long comparisons cannot be measured by a test; the README states the ones that are kept in
tests/reference/measured.json, and the test checks that. MIT licence."""
import contextlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

from engine_diagram import build, layout, rules
from engine_diagram.errors import Refusal

from . import support, test_budget

ROOT = os.path.dirname(support.HERE)
FIXTURES = support.FIXTURES
WORDS = {4: 'four', 8: 'eight', 13: 'thirteen', 6: 'six'}


def readme():
    with open(os.path.join(ROOT, 'README.md'), encoding='utf-8') as f:
        return f.read()


def measured():
    with open(os.path.join(ROOT, 'tests', 'reference', 'measured.json'), encoding='utf-8') as f:
        return json.load(f)


def script(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, 'scripts', name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def table(text, header):
    """The rows of the table whose header row starts with `header`, as lists of cells."""
    out, on = [], False
    for line in text.split('\n'):
        if line.strip().startswith('| ' + header):
            on = True
            continue
        if on:
            if not line.strip().startswith('|'):
                break
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if set(cells[0]) <= set('- '):
                continue
            out.append(cells)
    return out


def blocks(text):
    """[(language, content)] of the fenced blocks."""
    return [(g[1], g[2]) for g in re.findall(r'^( *)```(\w*)\n(.*?)^\1```', text, re.S | re.M)]


def environment():
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join([ROOT] + [p for p in env.get('PYTHONPATH', '').split(os.pathsep) if p])
    return env


def tool(*args):
    return subprocess.run([sys.executable, '-m', 'engine_diagram'] + list(args), cwd=ROOT, env=environment(), capture_output=True, text=True, timeout=120)


def with_out(words, path):
    """The words of a command of the README with the file that follows --out put in a folder that the test owns."""
    words = list(words)
    words[words.index('--out') + 1] = path
    return words


class Examples(unittest.TestCase):
    def test_every_command_of_the_readme_gives_the_text_and_the_exit_status_that_are_stated_with_it(self):
        found = blocks(readme())
        statuses = []
        with tempfile.TemporaryDirectory() as work:
            for i, (lang, content) in enumerate(found):
                if lang == 'bash' and content.startswith('python -m engine_diagram build'):
                    p = tool(*with_out(content.split()[3:], os.path.join(work, 'out.svg')))
                    self.assertEqual((p.stdout or p.stderr).rstrip('\n'), found[i + 1][1].rstrip('\n'), content)
                    statuses.append(p.returncode)
                    self.assertEqual(os.path.exists(os.path.join(work, 'out.svg')), p.returncode in (0, 1), content)
                    if os.path.exists(os.path.join(work, 'out.svg')):
                        os.remove(os.path.join(work, 'out.svg'))
        self.assertEqual(statuses, [0, 1, 3, 2])

    def test_the_pictures_of_the_readme_are_the_drawings_that_the_commands_write(self):
        text = readme()
        pictures = re.findall(r'!\[[^\]]*\]\(([^)]+)\)', text)
        self.assertEqual(pictures, ['tests/fixtures/golden/demo.auto.svg', 'tests/fixtures/golden/odd.auto.svg'])
        with tempfile.TemporaryDirectory() as work:
            for name, root in (('demo', 'repo_demo'), ('odd', 'repo_odd')):
                out = os.path.join(work, name + '.svg')
                tool('build', os.path.join('tests', 'fixtures', 'diagrams', name + '.json'), '--root', os.path.join('tests', 'fixtures', root), '--out', out)
                self.assertEqual(support.file_bytes(out), support.file_bytes(os.path.join(support.GOLDEN, name + '.auto.svg')), name)
        for alt in re.findall(r'!\[([^\]]*)\]', text):
            self.assertTrue(alt.strip())

    def test_the_counts_that_the_text_gives_for_the_example_files_are_those_of_the_files(self):
        text = readme()
        demo = support.diagram('demo')
        counts = [len(demo[k]) for k in ('layers', 'boxes', 'arrows', 'figures')]
        self.assertEqual(counts, [4, 8, 13, 6])
        self.assertIn('%s layers, %s boxes, %s arrows and %s figures' % tuple(WORDS[n] for n in counts), text)
        self.assertIn('holds the %s layers, the %s boxes, the %s arrows and the %s figures' % tuple(WORDS[n] for n in counts), text)
        odd = build.build(support.file_bytes(support.diagram_path('odd')), support.ODD)
        self.assertEqual((odd['verdict'], odd['summary']['not_checked']), ('incomplete', 4))
        self.assertIn('has four such claims', text)

    def test_the_example_items_are_those_of_the_stored_diagram_file(self):
        demo = support.diagram('demo')
        byid = {i['id']: i for k in ('boxes', 'arrows', 'figures') for i in demo[k]}
        rows = table(readme(), 'Part')
        self.assertEqual([r[0] for r in rows], ['box of a definition', 'box of a folder', 'arrow of an import', 'arrow of a call',
                                                 'figure that is a number of things', 'figure that is one value'])
        for row, ident in zip(rows, ('b-main', 'b-pipeline', 'a-main-flow', 'c-main-flow', 'f-flow', 'f-mean')):
            self.assertEqual(json.loads(row[2].strip('`')), byid[ident])
            self.assertEqual(row[1].strip('`').split('`')[0], byid[ident]['claim']['type'])

    def test_the_hashes_and_the_sizes_of_the_example_are_those_of_a_run(self):
        r = support.make('demo')
        meta = json.loads(support.read_svg(r['svg'])['metadata'])
        text = readme()
        for value in (rules.VERSION, meta['rules_sha256'], meta['diagram_sha256'], meta['claims_sha256'], r['svg_sha256'], str(len(r['svg']))):
            self.assertIn(value, text)
        self.assertEqual(r['svg'], support.file_bytes(os.path.join(support.GOLDEN, 'demo.auto.svg')))
        self.assertEqual((r['verdict'], r['summary']['verified']), ('verified', 27))
        self.assertIn('result["verdict"]                       # "verified"', text)
        self.assertIn('result["summary"]["verified"]           # 27', text)
        self.assertIn('len(result["svg"])                      # %d,' % len(r['svg']), text)

    def test_the_python_example_of_the_readme_runs(self):
        code = [content for lang, content in blocks(readme()) if lang == 'python'][0]
        names = {}
        before = os.getcwd()
        os.chdir(ROOT)
        try:
            exec(compile(code, 'README.md', 'exec'), names)
        finally:
            os.chdir(before)
        self.assertEqual(names['result']['verdict'], 'verified')
        self.assertEqual(len(names['result']['svg']), len(support.file_bytes(os.path.join(support.GOLDEN, 'demo.auto.svg'))))


class Tables(unittest.TestCase):
    def test_the_table_of_codes_is_the_closed_list_with_its_meanings(self):
        self.assertEqual(table(readme(), 'Code'), [['`%s`' % k, v] for k, v in rules.CODES.items()])
        self.assertIn('%d codes' % len(rules.CODES), readme())

    def test_each_definition_of_what_the_numbers_are_is_the_text_of_the_rules(self):
        text = readme()
        for key, value in rules.QUANTITY.items():
            self.assertIn('**%s.** %s\n' % (key.capitalize(), value), text, key)

    def test_the_limits_that_are_written_in_the_text_are_the_limits_of_the_rules(self):
        text, lim = readme(), rules.LIMITS
        for fragment in ('nesting at most %d levels deep' % lim['max_depth'], 'at most %d bytes' % lim['max_diagram_bytes'],
                         'at most %d layers, %d boxes, %d arrows and %d figures' % (lim['max_layers'], lim['max_boxes'], lim['max_arrows'], lim['max_figures']),
                         'at most %d figures stand in one box' % lim['max_figures_per_box'], 'at most %d characters' % lim['max_id'],
                         'printable ASCII of at most %d characters' % lim['max_label'], 'the title of a layer at most %d' % lim['max_layer_title'],
                         'at most %d printable ASCII characters' % lim['max_title'], 'at most {:,} px wide and high'.format(lim['max_canvas'])):
            self.assertIn(fragment, text)

    def test_the_layout_numbers_that_the_text_states_are_those_of_the_rules(self):
        text = readme()
        self.assertEqual(rules.LAYOUT['gap_tries'], 3)
        self.assertIn('every gap between two rows is made %d px higher, up to three times' % rules.LAYOUT['gap_growth'], text)
        self.assertIn('Text is set at %d px a character' % rules.LAYOUT['char_width'], text)
        self.assertIn('a text of 40 characters', text)

    def test_the_options_of_the_table_of_commands_are_those_of_the_parser(self):
        rows = table(readme(), 'Command')
        self.assertEqual(len(rows), 14)
        helps = {'build': tool('build', '--help').stdout, 'check': tool('check', '--help').stdout, 'repository': tool('draft', 'repository', '--help').stdout,
                 'box': tool('draft', 'box', '--help').stdout, 'folder': tool('draft', 'folder', '--help').stdout, 'imports': tool('draft', 'arrow', '--help').stdout,
                 'figure': tool('draft', 'figure', '--help').stdout, 'top': tool('--help').stdout}
        for kind in ('build', 'check'):
            for option in ('--root', '--json', '--ledger', '--max-data-bytes'):
                self.assertIn(option, helps[kind])
        for option in ('--out', '--theme'):
            self.assertIn(option, helps['build'])
        for name in ('box', 'folder', 'figure', 'imports'):
            for option in ('--id', '--source-root', '--exclude', '--max-bytes'):
                self.assertIn(option, helps[name])
        for option in ('--layer', '--label', '--kind'):
            self.assertIn(option, helps['box'])
        self.assertIn('--layer', helps['folder'])
        for option in ('--from-box', '--to-box', '--caller', '--callee'):
            self.assertIn(option, helps['imports'])
        for option in ('--of', '--box', '--label'):
            self.assertIn(option, helps['figure'])
        self.assertIn('--version', helps['top'])
        text = ' '.join(cell for row in rows for cell in row)
        for option in ('--root', '--out', '--theme', '--json', '--ledger', '--max-data-bytes', '--id', '--layer', '--label', '--kind', '--of', '--box',
                       '--from-box', '--to-box', '--caller', '--callee', '--source-root', '--exclude', '--max-bytes', '--version'):
            self.assertIn(option, text)
        for theme in ('auto', 'light', 'dark'):
            self.assertIn('`%s`' % theme, text)
        self.assertEqual(tool('--version').stdout, '%s %s\n' % (rules.TOOL, rules.VERSION))

    def test_the_exit_statuses_of_the_text_are_those_of_the_commands(self):
        with tempfile.TemporaryDirectory() as work:
            out = os.path.join(work, 'x.svg')
            got = {name: tool('check', os.path.join('tests', 'fixtures', 'diagrams', name + '.json'), '--root', os.path.join('tests', 'fixtures', root)).returncode
                   for name, root in (('demo', 'repo_demo'), ('odd', 'repo_odd'), ('toy-false', 'repo'))}
            got['wrong'] = tool('build', 'x', '--root', 'y', '--out', out, '--theme', 'purple').returncode
        self.assertEqual(got, {'demo': 0, 'odd': 1, 'toy-false': 3, 'wrong': 2})
        self.assertIn('The exit status of `build` and `check` is 0 when every claim is verified, 3 when a claim is false, 1 when no claim is false and one is not checked, '
                      'and 2 when the run is refused or the command is wrong.', readme())


class Measured(unittest.TestCase):
    def test_the_number_of_tests_is_the_number_that_the_files_declare(self):
        n = script('check_test_count').declared(os.path.join(ROOT, 'tests'))
        self.assertIn('(%d of %d)' % (n, n), readme())

    def test_the_floor_of_the_workflow_is_not_above_the_number_of_tests_and_not_far_below(self):
        with open(os.path.join(ROOT, '.github', 'workflows', 'test.yml'), encoding='utf-8') as f:
            floor = int(re.search(r'--min (\d+)', f.read()).group(1))
        n = script('check_test_count').declared(os.path.join(ROOT, 'tests'))
        self.assertLessEqual(floor, n)
        self.assertGreaterEqual(floor, n - 40)

    def test_the_faults_that_the_readme_counts_are_those_of_the_script_and_the_stored_result(self):
        faults = script('fault_exercise')
        n, equivalent = len(faults.ALL), len(faults.EQUIVALENT)
        stored = measured()['faults']
        self.assertEqual((stored['total'], stored['equivalent'], stored['caught']), (n, equivalent, n - equivalent))
        text = readme()
        self.assertIn('in %d ways by hand' % n, text)
        self.assertIn('The tests caught %d of them' % (n - equivalent), text)
        self.assertIn('For the other %d I could find no drawing' % equivalent, text)
        self.assertEqual(stored['python'], ['3.10', '3.12', '3.13'])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(faults.check_places(), 0)

    def test_the_budget_table_states_the_measured_numbers_and_the_limits_of_the_test(self):
        m = measured()
        rows = table(readme(), 'What')
        formats = {'ms': lambda v: '%.0f ms' % (v * 1000), 's': lambda v: '%.2f s' % v, 'bytes': lambda v: '{:,} bytes'.format(int(round(v))),
                   'mb': lambda v: '%d MB' % round(v / 1e6)}
        keys = [('demo_seconds', 'ms'), ('demo_bytes', 'bytes'), ('largest_seconds', 's'), ('largest_bytes', 'bytes'), ('largest_bytes_per_arrow', 'bytes'),
                ('layout_seconds', 's'), ('package_seconds', 's'), ('package_bytes', 'bytes'), ('memory_bytes', 'mb')]
        self.assertEqual(len(rows), len(keys))
        for row, (key, fmt) in zip(rows, keys):
            f = formats[fmt]
            limit = formats['s' if fmt == 'ms' else fmt](test_budget.LIMITS[key])
            self.assertEqual(row[1:], [f(m['budget'][key]['3.10']), f(m['budget'][key]['3.13']), limit], key)

    def test_a_limit_of_time_is_at_least_seven_times_the_measured_time_and_a_limit_of_memory_at_least_twice_the_peak(self):
        for key, both in measured()['budget'].items():
            worst = max(both.values())
            limit = test_budget.LIMITS.get(key)
            if limit is None:
                continue
            if key.endswith('seconds'):
                self.assertGreaterEqual(limit, 7 * worst, key)
            elif key == 'memory_bytes':
                self.assertGreaterEqual(limit, 2 * worst, key)
            else:
                self.assertGreaterEqual(limit, 1.2 * worst, key)

    def test_the_size_of_the_largest_diagram_and_the_shape_of_the_package_are_those_of_a_run(self):
        m = measured()
        text = readme()
        largest = test_budget.mb.largest()
        self.assertEqual((largest['width'], largest['height'], largest['bytes']), (m['largest']['width'], m['largest']['height'], m['budget']['largest_bytes']['3.13']))
        self.assertIn('drawn on a canvas of %s x %s px and %s bytes' % ('{:,}'.format(largest['width']), '{:,}'.format(largest['height']), '{:,}'.format(largest['bytes'])), text)
        for version in ('3.10', '3.13'):
            shape = m['package'][version]
            self.assertTrue(shape['boxes'] > 0 and shape['arrows'] > 0)
        here = '%d.%d' % sys.version_info[:2]
        if here in m['package']:
            package = test_budget.mb.biggest_package()
            self.assertEqual((package['boxes'], package['arrows']), (m['package'][here]['boxes'], m['package'][here]['arrows']))
        self.assertIn('has %d boxes and %d arrows under Python 3.13' % (m['package']['3.13']['boxes'], m['package']['3.13']['arrows']), text)
        self.assertIn('%d boxes and %d arrows under Python 3.10' % (m['package']['3.10']['boxes'], m['package']['3.10']['arrows']), text)

    def test_the_text_width_of_the_viewer_is_the_measured_one(self):
        f = measured()['fonts']
        text = readme()
        self.assertEqual(f['viewer'], 'Chromium 156 on macOS')
        self.assertIn('Chromium 156 on a Mac', text)
        self.assertIn('%.2f px wide in Menlo and %.2f px in Courier New and Monaco' % (f['advance_px_per_character']['Menlo'], f['advance_px_per_character']['Courier New']), text)
        self.assertEqual(f['advance_px_per_character']['Courier New'], f['advance_px_per_character']['Monaco'])
        forty = f['text_of_40_characters_with_textLength']
        self.assertIn('a text of 40 characters is %d px long by itself and %d px with the length that the file sets' % (round(forty['natural_px']), forty['box_px']), text)
        self.assertIn('grows by %.2f px' % (f['drawn_px_per_character'] - f['advance_px_per_character']['Menlo']), text)

    def test_the_comparison_with_the_interpreter_is_the_stored_one(self):
        m = measured()
        rows = table(readme(), 'Folder')
        self.assertEqual(rows, [[r[0], r[1]] + ['{:,}'.format(v) for v in r[2:]] for r in m['cross_rows']])
        self.assertEqual(len(rows), len(m['cross_rows']))
        for row in m['cross_rows']:
            self.assertEqual(row[-1], 0)
            self.assertTrue(row[0].startswith(('standard library 3.1', 'first private tree', 'second private tree')), row[0])
        covered = {}
        for row in m['cross_rows']:
            covered.setdefault(row[0], set()).update(v for v in ('3.10', '3.12', '3.13') if v in row[1])
        self.assertEqual({k: sorted(v) for k, v in covered.items()}, {k: ['3.10', '3.12', '3.13'] for k in covered})

    def test_the_random_models_that_the_text_counts_are_those_of_a_run(self):
        counts = {'first': 0, 'raised': 0, 'refused': 0}
        for seed in range(3000):
            model, states = support.random_model(seed)
            try:
                layout._build(model, states, ['footer'], 0)
                counts['first'] += 1
            except Refusal:
                try:
                    layout.build(model, states, ['footer'])
                    counts['raised'] += 1
                except Refusal:
                    counts['refused'] += 1
        self.assertEqual(counts, {'first': 2999, 'raised': 1, 'refused': 0})
        self.assertIn('Among 3,000 random models of up to 6 layers, 6 boxes in a layer and 24 arrows, 2,999 were drawn at the first try, one needed the gaps raised, '
                      'and none was refused with `label-no-room`', readme())


class Words(unittest.TestCase):
    def test_the_readme_has_no_long_dash_no_local_path_no_name_of_a_tool_and_no_group_word(self):
        text = readme()
        for dash in ('\u2013', '\u2014'):
            self.assertNotIn(dash, text)
        for bad in ('/Us' + 'ers/', '/Vol' + 'umes/', 'C:\\', '@private' + 'relay', '.cla' + 'ude'):
            self.assertNotIn(bad, text)
        lower = text.lower()
        for name in (''.join(p) for p in (('cla', 'ude'), ('anth', 'ropic'), ('open', 'ai'), ('copi', 'lot'), ('chat', 'gpt'), ('son', 'net'), ('op', 'us'))):
            self.assertNotIn(name, lower)
        words = set(re.findall(r"[a-z']+", lower))
        for word in (''.join(p) for p in (('w', 'e'), ('o', 'ur'), ('o', 'urs'), ('u', 's'), ('w', "e're"), ('w', "e've"), ('maint', 'ainers'), ('contrib', 'utors'))):
            self.assertNotIn(word, words)
        self.assertNotIn('took no code from other tools', lower)
        for stock in ('seamless', 'robust', 'leverage', 'delve', 'comprehensive'):
            self.assertNotIn(stock, lower)

    def test_the_readme_links_only_to_the_public_repositories_of_the_two_tools_that_it_needs(self):
        links = sorted(set(re.findall(r'https?://[^\s)>\]]+', readme())))
        self.assertEqual(links, ['https://github.com/mohamedtalaat-gif/claims-ledger', 'https://github.com/mohamedtalaat-gif/code-facts'])


if __name__ == '__main__':
    unittest.main()
