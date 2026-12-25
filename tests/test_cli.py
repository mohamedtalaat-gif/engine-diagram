"""The command line: the commands, the exit status of each verdict, what is printed, and what is written."""
import json
import os
import subprocess
import sys
import unittest

from engine_diagram import cli, rules

from . import support as S

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build_args(name, out, *more):
    return ['build', S.diagram_path(name), '--root', S.ROOTS[name], '--out', out] + list(more)


class Exit(unittest.TestCase):
    def setUp(self):
        self.w = S.Work()

    def tearDown(self):
        self.w.close()

    def test_a_verified_diagram_exits_with_0_and_writes_the_file(self):
        out = self.w.path('d.svg')
        code, text, err = S.run(build_args('demo', out))
        self.assertEqual((code, err), (0, ''))
        self.assertTrue(os.path.isfile(out))
        self.assertIn('demo.json: verified', text)

    def test_a_diagram_with_a_claim_not_checked_exits_with_1_and_writes_the_file(self):
        out = self.w.path('d.svg')
        code, text, err = S.run(build_args('odd', out))
        self.assertEqual((code, err), (1, ''))
        self.assertTrue(os.path.isfile(out))
        self.assertIn('odd.json: incomplete', text)

    def test_a_diagram_with_a_false_claim_exits_with_3_and_writes_no_file(self):
        out = self.w.path('d.svg')
        code, text, err = S.run(build_args('toy-false', out))
        self.assertEqual((code, err), (3, ''))
        self.assertFalse(os.path.exists(out))
        self.assertIn('nothing drawn: a claim is false', text)
        self.assertIn('false: a-false (imports of an arrow)', text)

    def test_a_false_claim_leaves_a_file_that_was_there_before_as_it_was(self):
        out = self.w.write('d.svg', b'old')
        code, _, _ = S.run(build_args('toy-false', out))
        self.assertEqual(code, 3)
        self.assertEqual(S.file_bytes(out), b'old')

    def test_a_refused_run_exits_with_2_names_the_code_and_writes_nothing(self):
        out = self.w.path('d.svg')
        bad = self.w.write('bad.json', b'{not json')
        code, text, err = S.run(['build', bad, '--root', S.TOY, '--out', out])
        self.assertEqual((code, text), (2, ''))
        self.assertIn('refused, diagram-not-json', err)
        self.assertFalse(os.path.exists(out))

    def test_a_command_that_is_wrong_exits_with_2_and_says_what_is_wrong(self):
        for argv in ([], ['nothing'], ['build'], ['build', 'x.json'], ['build', 'x.json', '--root', 'r'], ['draft'], ['draft', 'nothing'],
                     ['build', 'a', '--root', 'r', '--out', 'o', '--theme', 'pink'], ['check', 'a', '--root', 'r', '--out', 'o'],
                     ['draft', 'box', 'r', 'f.py'], ['--nothing']):
            code, text, err = S.run(argv)
            with self.subTest(argv):
                self.assertEqual(code, 2)
                self.assertEqual(text, '')
                self.assertTrue(err)

    def test_the_status_of_a_check_is_the_status_of_a_build_and_it_writes_no_file(self):
        for name, want in (('demo', 0), ('odd', 1), ('toy-false', 3)):
            code, text, err = S.run(['check', S.diagram_path(name), '--root', S.ROOTS[name]])
            with self.subTest(name):
                self.assertEqual((code, err), (want, ''))
                if name != 'toy-false':
                    self.assertIn('(not written)', text)

    def test_the_version_and_the_help_exit_with_0(self):
        code, text, err = S.run(['--version'])
        self.assertEqual((code, text.strip()), (0, 'engine-diagram ' + rules.VERSION))
        code, text, err = S.run(['--help'])
        self.assertEqual(code, 0)

    def test_the_exit_status_of_the_program_is_the_status_of_main(self):
        p = subprocess.run([sys.executable, '-m', 'engine_diagram', 'build', S.diagram_path('toy-false'), '--root', S.TOY, '--out', self.w.path('x.svg')],
                           capture_output=True, text=True, cwd=HERE, env=dict(os.environ, PYTHONPATH=os.pathsep.join([HERE] + sys.path)), timeout=120)
        self.assertEqual(p.returncode, 3)
        p = subprocess.run([sys.executable, '-m', 'engine_diagram', 'build'], capture_output=True, text=True, cwd=HERE,
                           env=dict(os.environ, PYTHONPATH=os.pathsep.join([HERE] + sys.path)), timeout=120)
        self.assertEqual(p.returncode, 2)


class Text(unittest.TestCase):
    def setUp(self):
        self.w = S.Work()

    def tearDown(self):
        self.w.close()

    def test_the_text_lists_the_counts_the_drawing_and_what_is_not_checked(self):
        code, text, err = S.run(build_args('odd', self.w.path('d.svg')))
        lines = text.splitlines()
        self.assertEqual(lines[0], '%s: incomplete' % S.diagram_path('odd'))
        self.assertEqual(lines[1], '  2 layers, 5 boxes, 2 arrows, 2 figures')
        self.assertEqual(lines[2], '  9 claims: 5 verified, 0 false, 4 not checked')
        self.assertTrue(any(l.startswith('  not checked: b-twice (defines of a box): ') for l in lines))
        self.assertTrue(any(l.startswith('  drawing ') and 'bytes, sha256 ' in l for l in lines))
        self.assertTrue(any(l.startswith('  claims ') for l in lines))
        for n in rules.NOT_CHECKED:
            self.assertIn('  not checked: %s: %s' % (n['item'], n['status']), lines)

    def test_the_hash_that_is_printed_is_the_hash_of_the_file_that_is_written(self):
        out = self.w.path('d.svg')
        code, text, err = S.run(build_args('demo', out))
        self.assertIn('sha256 ' + S.sha(S.file_bytes(out)), text)
        self.assertIn('%d bytes' % len(S.file_bytes(out)), text)

    def test_only_twenty_items_of_a_kind_are_listed_and_the_rest_are_counted(self):
        r = {'summary': {'claims': 30, 'verified': 0, 'false': 0, 'not_checked': 30}, 'verdict': 'incomplete', 'layers': 1, 'boxes': 30, 'arrows': 0, 'figures': 0,
             'items': [{'id': 'b%d' % i, 'role': 'box', 'type': 'defines', 'result': 'not-checked', 'reason': 'x'} for i in range(30)],
             'svg': None, 'ledger': {'provenance': {'claims_sha256': '0' * 64}}}
        import io
        out = io.StringIO()
        cli._text('t', r, out, False)
        lines = out.getvalue().splitlines()
        self.assertEqual(sum(1 for l in lines if l.startswith('  not checked: b')), 20)
        self.assertIn('  not checked: 10 more', lines)

    def test_a_name_that_is_not_ascii_is_printed_as_escapes(self):
        self.assertEqual(cli._safe('a\u00e9\u202e'), 'a\\xe9\\u202e')
        self.assertEqual(cli._safe('plain'), 'plain')

    def test_the_text_of_a_refusal_names_the_code_the_words_and_the_values_found(self):
        bad = self.w.write('bad.json', b'{"format": "engine-diagram/2"}')
        code, text, err = S.run(['check', bad, '--root', S.TOY])
        lines = err.splitlines()
        self.assertEqual(code, 2)
        self.assertEqual(lines[0], '%s: refused, diagram-format: %s' % (bad, rules.CODES['diagram-format']))
        self.assertTrue(any(l.startswith('  field: ') for l in lines))

    def test_a_file_name_with_a_character_that_is_not_ascii_does_not_break_the_message(self):
        code, text, err = S.run(['check', self.w.path('\u00e9\u4e2d.json'), '--root', S.TOY])
        self.assertEqual(code, 2)
        err.encode('ascii')
        self.assertIn('diagram-unreadable', err)


class Json(unittest.TestCase):
    def test_the_json_holds_the_verdict_the_counts_the_items_and_the_drawing(self):
        w = S.Work()
        try:
            out = w.path('d.svg')
            code, text, err = S.run(build_args('odd', out, '--json'))
            r = json.loads(text)
            self.assertEqual(code, 1)
            self.assertEqual(r['verdict'], 'incomplete')
            self.assertEqual((r['layers'], r['boxes'], r['arrows'], r['figures']), (2, 5, 2, 2))
            self.assertEqual(r['summary']['claims'], 9)
            self.assertEqual(len(r['items']), 9)
            self.assertEqual(r['svg']['sha256'], S.sha(S.file_bytes(out)))
            self.assertEqual(r['svg']['bytes'], len(S.file_bytes(out)))
            self.assertTrue(r['svg']['written'])
            self.assertEqual(set(r), {'verdict', 'summary', 'items', 'layers', 'boxes', 'arrows', 'figures', 'svg', 'claims_sha256'})
        finally:
            w.close()

    def test_the_json_of_a_check_says_that_nothing_was_written(self):
        code, text, err = S.run(['check', S.diagram_path('demo'), '--root', S.DEMO, '--json'])
        self.assertEqual(json.loads(text)['svg']['written'], False)

    def test_the_json_of_a_false_diagram_has_no_drawing(self):
        code, text, err = S.run(['check', S.diagram_path('toy-false'), '--root', S.TOY, '--json'])
        self.assertEqual(code, 3)
        self.assertIsNone(json.loads(text)['svg'])

    def test_the_json_is_ascii_with_sorted_keys(self):
        code, text, err = S.run(['check', S.diagram_path('demo'), '--root', S.DEMO, '--json'])
        text.encode('ascii')
        r = json.loads(text)
        self.assertEqual(text, json.dumps(r, sort_keys=True, indent=2, ensure_ascii=True) + '\n')


class Ledger(unittest.TestCase):
    def test_the_ledger_file_is_the_canonical_ledger_and_is_written_for_a_false_diagram_too(self):
        w = S.Work()
        try:
            for name, want in (('toy', 0), ('toy-false', 3)):
                path = w.path(name + '.ledger.json')
                code, text, err = S.run(['check', S.diagram_path(name), '--root', S.ROOTS[name], '--ledger', path])
                self.assertEqual(code, want)
                ledger = json.loads(S.file_bytes(path))
                self.assertEqual(ledger['verdict'], 'verified' if want == 0 else 'failed')
            self.assertEqual(S.file_bytes(w.path('toy.ledger.json')), S.file_bytes(os.path.join(S.GOLDEN, 'toy.ledger.json')))
        finally:
            w.close()

    def test_the_theme_option_is_given_to_the_build_and_checked_by_the_parser(self):
        w = S.Work()
        try:
            for theme in rules.THEMES:
                out = w.path(theme + '.svg')
                code, text, err = S.run(build_args('toy', out, '--theme', theme))
                self.assertEqual(code, 0)
                self.assertEqual(S.file_bytes(out), S.file_bytes(os.path.join(S.GOLDEN, 'toy.%s.svg' % theme)))
        finally:
            w.close()

    def test_a_limit_for_the_data_files_that_is_too_small_is_refused_by_the_ledger(self):
        code, text, err = S.run(['check', S.diagram_path('toy'), '--root', S.TOY, '--max-data-bytes', '0'])
        self.assertEqual(code, 2)
        self.assertIn('refused', err)


class Output(unittest.TestCase):
    def test_nothing_is_written_outside_the_file_that_was_named(self):
        w = S.Work()
        try:
            os.mkdir(w.path('out'))
            before = set(os.listdir(w.dir))
            code, text, err = S.run(build_args('demo', w.path('out', 'd.svg')))
            self.assertEqual(code, 0)
            self.assertEqual(set(os.listdir(w.dir)), before)
            self.assertEqual(os.listdir(w.path('out')), ['d.svg'])
        finally:
            w.close()

    def test_a_folder_that_is_not_there_for_the_output_is_refused_with_2(self):
        w = S.Work()
        try:
            code, text, err = S.run(build_args('demo', w.path('nowhere', 'd.svg')))
            self.assertEqual(code, 2)
            self.assertIn('output-unwritable', err)
        finally:
            w.close()

    def test_the_output_may_be_the_diagram_file_name_with_another_ending_in_the_same_folder(self):
        w = S.Work()
        try:
            path = w.write('mine.json', S.file_bytes(S.diagram_path('toy')))
            code, text, err = S.run(['build', path, '--root', S.TOY, '--out', w.path('mine.svg')])
            self.assertEqual(code, 0)
            self.assertEqual(sorted(os.listdir(w.dir)), ['mine.json', 'mine.svg'])
        finally:
            w.close()

    def test_the_program_reads_nothing_from_the_standard_input_and_needs_no_network(self):
        w = S.Work()
        try:
            env = dict(os.environ, PYTHONPATH=os.pathsep.join([HERE] + sys.path), http_proxy='http://127.0.0.1:9', https_proxy='http://127.0.0.1:9')
            p = subprocess.run([sys.executable, '-m', 'engine_diagram'] + build_args('toy', w.path('d.svg')), stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, cwd=w.dir, env=env, timeout=120)
            self.assertEqual(p.returncode, 0, p.stderr)
        finally:
            w.close()


if __name__ == '__main__':
    unittest.main()
