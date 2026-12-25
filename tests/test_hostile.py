"""Hostile input: diagram files, folders and output places that are made to break the tool. Each gives a refusal with a code of the closed list, a
claim that is not verified, or a drawing that passes the reader of the tests; none gives an exception that is not a refusal, and none reads or
writes a file outside the folders and files that were named."""
import copy
import json
import os
import unittest

from engine_diagram import build, draft, rules
from engine_diagram.errors import Refusal

from . import support as S


def outcome(raw, root=S.TOY):
    """('refused', code) or ('built', verdict)."""
    try:
        r = build.build(raw, root)
    except Refusal as e:
        assert e.code in rules.CODES
        return 'refused', e.code
    if r['svg'] is not None:
        assert S.problems(r['svg']) == []
    return 'built', r['verdict']


class Files(unittest.TestCase):
    def test_hostile_bytes_are_refused_and_never_raise(self):
        cases = [b'', b'\x00', b'\x00' * 1000, b'\xff' * 1000, b'{' * 100000, b'[' * 100000, b'"' * 5, b'{"a":' * 5000, b'null', b'true', b'1', b'""',
                 b'{"format":"engine-diagram/1"' + b',"x":1' * 100000 + b'}', b'{"a":"' + b'x' * 3000000 + b'"}', b'\xef\xbb\xbf{}', b'{}\n\n\n', b'   ',
                 b'{"format":"engine-diagram/1","format":"engine-diagram/1"}', json.dumps({'format': 'engine-diagram/1', 'title': '\u202e'}).encode(),
                 b'{"title":"\\ud800"}', b'{"title":"\\u0000"}', b'\xed\xa0\x80', b'{"\xc0\xaf":1}']
        for raw in cases:
            with self.subTest(raw[:30]):
                kind, code = outcome(raw)
                self.assertEqual(kind, 'refused')

    def test_a_lone_surrogate_or_a_nul_in_a_label_is_refused_as_a_bad_label(self):
        for text in ('\\ud800', '\\u0000', '\\u202e', '\\u2028', '\\u00a0', '\\ufeff'):
            raw = S.file_bytes(S.diagram_path('toy')).replace(b'"AUC of the run"', b'"' + text.encode() + b'"')
            with self.subTest(text):
                self.assertEqual(outcome(raw), ('refused', 'bad-label'))

    def test_labels_and_ids_made_to_look_like_other_things_are_drawn_as_plain_text_or_refused(self):
        for label in ('<script>alert(1)</script>', '"><svg onload=x>', '&#x41;', '&amp;lt;', ']]>', '<!--', '-->', '{{x}}', '${x}', '%s%s', '\\', "'", '`',
                      '../../x', 'file:///etc/passwd', 'http://x.example/', 'javascript:x', 'url(#a)', 'var(--x)'):
            d = copy.deepcopy(S.diagram('toy'))
            d['figures'][0]['label'] = label
            d['title'] = label
            r = S.make('toy', d)
            s = S.read_svg(r['svg'])
            with self.subTest(label):
                self.assertEqual(s['title'], label)
                self.assertEqual(S.problems(r['svg']), [])
                self.assertNotIn(b'<script', r['svg'].lower())
                self.assertEqual(len(S.read_svg(r['svg'])['root'].findall(S.NS + 'script')), 0)

    def test_an_id_that_looks_like_a_path_or_markup_is_refused(self):
        for bad in ('../x', 'a/b', '<x>', 'a"b', "a'b", 'a b', '\u00e9', 'a\x00', 'a\n', '$x', '#x', 'a,b', 'a;b', 'a=b'):
            d = copy.deepcopy(S.diagram('toy'))
            d['layers'][0]['id'] = bad
            d['boxes'][0]['layer'] = bad
            with self.subTest(bad):
                self.assertEqual(outcome(S.dumps(d)), ('refused', 'bad-id'))

    def test_numbers_made_to_break_the_reader_are_refused(self):
        base = S.dumps(S.diagram('toy'))[:-1]
        for text in (b'1' * 5000, b'-' + b'1' * 5000, b'0x10', b'01', b'+1', b'1_000', b'.5', b'5.', b'1e999', b'-0.0', b'\xd9\xa1', b'Infinity'):
            with self.subTest(text[:20]):
                self.assertEqual(outcome(base + b',"x":' + text + b'}')[0], 'refused')

    def test_a_deep_structure_is_refused_without_a_recursion_error(self):
        for n in (33, 100, 1000, 100000):
            raw = b'{"format":"engine-diagram/1","x":' + b'[' * n + b']' * n + b'}'
            self.assertEqual(outcome(raw)[0], 'refused')

    def test_a_large_but_valid_file_of_the_limit_size_is_read_in_a_short_time(self):
        d = S.diagram('toy')
        pad = ' ' * (rules.LIMITS['max_diagram_bytes'] - len(S.dumps(d)))
        raw = S.dumps(d)[:-1] + b'}' + pad.encode()
        self.assertEqual(len(raw), rules.LIMITS['max_diagram_bytes'])
        self.assertEqual(outcome(raw), ('built', 'verified'))
        self.assertEqual(outcome(raw + b' '), ('refused', 'diagram-too-large'))


class Claims(unittest.TestCase):
    def one_box(self, root, path, name='main'):
        block = draft.repository(root)
        return {'format': rules.DIAGRAM_FORMAT, 'title': 'T', 'repository': block['repository'], 'analysis': block['analysis'],
                'layers': [{'id': 'l', 'title': 'L'}],
                'boxes': [{'id': 'b', 'layer': 'l', 'label': name, 'claim': {'type': 'defines', 'file': path, 'qualname': name, 'kind': 'function',
                                                                           'lines': [1, 2], 'range_sha256': '0' * 64}}]}

    def test_a_file_outside_the_folder_is_never_read_and_the_claim_is_false(self):
        w = S.Work(S.TOY)
        try:
            with open(w.path('outside.py'), 'w') as f:
                f.write('def main(argv):\n    return 0\n')
            for path in ('../outside.py', '/etc/hosts', 'toy/../../outside.py', w.path('outside.py'), '..', '/'):
                r = build.build(S.dumps(self.one_box(w.root, path)), w.root)
                with self.subTest(path):
                    self.assertEqual(r['verdict'], 'failed')
                    self.assertIsNone(r['svg'])
        finally:
            w.close()

    def test_a_link_in_the_folder_to_a_file_outside_is_not_read(self):
        w = S.Work(S.TOY)
        try:
            with open(w.path('outside.py'), 'w') as f:
                f.write('def main(argv):\n    return 0\n')
            os.symlink(w.path('outside.py'), os.path.join(w.root, 'link.py'))
            r = build.build(S.dumps(self.one_box(w.root, 'link.py')), w.root)
            self.assertNotEqual(r['verdict'], 'verified')
            self.assertEqual([i['result'] for i in r['items']], ['not-checked'])
        finally:
            w.close()

    def test_names_of_files_written_in_another_way_are_not_the_file(self):
        for path in ('run.py/', './run.py', 'RUN.PY', 'run.py ', ' run.py', 'run.py\n', 'ru\u006e.py\u200b', 'toy//scoring.py', 'toy\\scoring.py'):
            r = build.build(S.dumps(self.one_box(S.TOY, path)), S.TOY)
            with self.subTest(path):
                self.assertNotEqual(r['verdict'], 'verified')

    def test_a_claim_of_a_type_that_the_ledger_has_and_the_part_does_not_take_is_refused(self):
        for claim in ({'type': 'flows'}, {'type': 'provenance'}, {'type': 'exists', 'file': 'run.py'}):
            d = copy.deepcopy(S.diagram('toy'))
            d['boxes'][0]['claim'] = claim
            self.assertEqual(outcome(S.dumps(d)), ('refused', 'claim-role'))

    def test_a_claim_with_a_key_that_the_ledger_does_not_know_is_not_drawn_as_verified(self):
        d = copy.deepcopy(S.diagram('toy'))
        d['boxes'][0]['claim']['colour'] = 'red'
        kind, what = outcome(S.dumps(d))
        self.assertTrue(kind == 'refused' or what != 'verified', (kind, what))

    def test_the_pin_of_the_folder_is_held_the_same_way_whatever_the_case_of_the_hash(self):
        d = copy.deepcopy(S.diagram('toy'))
        d['repository']['input_sha256'] = d['repository']['input_sha256'].upper()
        kind, what = outcome(S.dumps(d))
        self.assertTrue(kind == 'refused' or what != 'verified', (kind, what))


class Folders(unittest.TestCase):
    def test_a_folder_that_is_a_file_or_missing_or_empty_is_refused_by_the_ledger(self):
        w = S.Work()
        try:
            os.mkdir(w.path('empty'))
            for root in (S.diagram_path('toy'), w.path('nothing'), w.path('empty'), ''):
                with self.subTest(root):
                    self.assertEqual(outcome(S.file_bytes(S.diagram_path('toy')), root), ('refused', 'ledger-refused'))
        finally:
            w.close()

    def test_a_folder_with_a_python_file_that_cannot_be_parsed_is_not_a_crash(self):
        r = build.build(S.file_bytes(S.diagram_path('odd')), S.ODD)
        self.assertEqual(r['verdict'], 'incomplete')

    def test_a_folder_with_a_file_name_that_is_not_ascii_or_not_utf8_is_drawn_or_refused_and_is_not_a_crash(self):
        w = S.Work(S.TOY)
        try:
            with open(os.path.join(os.fsencode(w.root), b'caf\xc3\xa9.py'), 'wb') as f:
                f.write(b'y = 2\n')
            try:
                with open(os.path.join(os.fsencode(w.root), b'bad\xff.py'), 'wb') as f:
                    f.write(b'x = 1\n')
            except OSError:
                pass
            doc = copy.deepcopy(S.diagram('toy'))
            block = draft.repository(w.root)
            doc['repository'], doc['analysis'] = block['repository'], block['analysis']
            kind, what = outcome(S.dumps(doc), w.root)
            self.assertTrue((kind, what) == ('refused', 'ledger-refused') or what in ('verified', 'incomplete'), (kind, what))
        except Refusal as e:
            self.assertIn(e.code, ('draft-refused',))
        finally:
            w.close()

    def test_the_folder_is_not_changed_by_a_run_that_is_refused_either(self):
        w = S.Work(S.TOY)
        try:
            def state():
                out = {}
                for root, dirs, files in os.walk(w.root):
                    for f in files:
                        out[os.path.join(root, f)] = (S.sha(S.file_bytes(os.path.join(root, f))), os.stat(os.path.join(root, f)).st_mtime_ns)
                    for d in dirs:
                        out[os.path.join(root, d)] = None
                return out
            before = state()
            outcome(b'{bad', w.root)
            outcome(S.dumps(S.diagram('toy-false')), w.root)
            outcome(S.dumps(S.diagram('toy')), w.root)
            self.assertEqual(state(), before)
        finally:
            w.close()


class Outputs(unittest.TestCase):
    def setUp(self):
        self.w = S.Work()

    def tearDown(self):
        self.w.close()

    def test_a_path_with_a_nul_is_refused_not_raised(self):
        code, text, err = S.run(['build', S.diagram_path('toy'), '--root', S.TOY, '--out', self.w.path('a\0b.svg')])
        self.assertEqual(code, 2)
        self.assertIn('output-unwritable', err)

    def test_an_output_that_is_a_folder_is_refused(self):
        os.mkdir(self.w.path('d.svg'))
        code, text, err = S.run(['build', S.diagram_path('toy'), '--root', S.TOY, '--out', self.w.path('d.svg')])
        self.assertEqual(code, 2)
        self.assertIn('output-unwritable', err)
        self.assertTrue(os.path.isdir(self.w.path('d.svg')))

    def test_an_output_that_is_the_diagram_file_is_refused_and_the_file_is_kept(self):
        path = self.w.write('d.json', S.file_bytes(S.diagram_path('toy')))
        code, text, err = S.run(['build', path, '--root', S.TOY, '--out', path])
        self.assertEqual(code, 2)
        self.assertIn('the same file as the diagram', err)
        self.assertEqual(S.file_bytes(path), S.file_bytes(S.diagram_path('toy')))

    def test_an_output_that_is_a_link_to_the_diagram_file_is_refused_as_well(self):
        path = self.w.write('d.json', S.file_bytes(S.diagram_path('toy')))
        os.symlink(path, self.w.path('link.svg'))
        code, text, err = S.run(['build', path, '--root', S.TOY, '--out', self.w.path('link.svg')])
        self.assertEqual(code, 2)
        self.assertEqual(S.file_bytes(path), S.file_bytes(S.diagram_path('toy')))

    def test_the_drawing_and_the_ledger_cannot_be_one_file(self):
        out = self.w.path('same.out')
        code, text, err = S.run(['build', S.diagram_path('toy'), '--root', S.TOY, '--out', out, '--ledger', out])
        self.assertEqual(code, 2)
        self.assertFalse(os.path.exists(out))

    def test_the_ledger_cannot_be_the_diagram_file_either(self):
        path = self.w.write('d.json', S.file_bytes(S.diagram_path('toy')))
        code, text, err = S.run(['check', path, '--root', S.TOY, '--ledger', path])
        self.assertEqual(code, 2)
        self.assertEqual(S.file_bytes(path), S.file_bytes(S.diagram_path('toy')))

    def test_an_output_file_that_is_a_link_is_replaced_by_a_file_and_the_target_is_not_written_through(self):
        target = self.w.write('target.txt', b'keep')
        os.symlink(target, self.w.path('d.svg'))
        code, text, err = S.run(['build', S.diagram_path('toy'), '--root', S.TOY, '--out', self.w.path('d.svg')])
        self.assertEqual(code, 0)
        self.assertEqual(S.file_bytes(target), b'keep')
        self.assertFalse(os.path.islink(self.w.path('d.svg')))

    def test_the_temporary_file_is_removed_when_the_replace_fails(self):
        os.mkdir(self.w.path('d.svg'))
        S.run(['build', S.diagram_path('toy'), '--root', S.TOY, '--out', self.w.path('d.svg')])
        self.assertEqual(os.listdir(self.w.dir), ['d.svg'])


class Arguments(unittest.TestCase):
    def test_odd_arguments_give_2_and_never_an_exception(self):
        for argv in (['build', '', '--root', '', '--out', ''], ['check', '\0', '--root', S.TOY], ['check', S.diagram_path('toy'), '--root', '\0'],
                     ['check', S.diagram_path('toy'), '--root', S.TOY, '--max-data-bytes', '-1'], ['check', S.diagram_path('toy'), '--root', S.TOY, '--max-data-bytes', 'x'],
                     ['draft', 'box', S.TOY, 'run.py', 'main', '--id', '', '--layer', 'l'], ['draft', 'repository', S.TOY, '--max-bytes', '0'],
                     ['draft', 'repository', S.TOY, '--max-bytes', '-5'], ['draft', 'repository', S.TOY, '--exclude', ''],
                     ['draft', 'figure', S.TOY, 'toy/', '--of', 'lines', '--id', 'f', '--label', 'x'], ['-', '-'], ['build', '--root'], ['\u00e9']):
            try:
                code, text, err = S.run(argv)
            except Exception as e:
                self.fail('%r raised %r' % (argv, e))
            with self.subTest(argv):
                self.assertIn(code, (0, 1, 2, 3))
                if code == 2:
                    self.assertTrue(err)

    def test_an_argument_that_is_not_ascii_in_the_message_is_escaped(self):
        code, text, err = S.run(['check', '/\u00e9\u202e.json', '--root', S.TOY])
        err.encode('ascii')


if __name__ == '__main__':
    unittest.main()
