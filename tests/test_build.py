"""A build: the verdicts and what each leaves behind, the ledger that stands behind every item, the file that is written, and the checks that the
drawing of the layout is held to."""
import copy
import json
import os
import stat
import unittest

from engine_diagram import build, check, layout, rules, verify
from engine_diagram.errors import Refusal

from . import support as S


class Verdicts(unittest.TestCase):
    def test_a_diagram_whose_claims_are_all_verified_is_verified_and_is_drawn(self):
        for name in ('toy', 'toy-reversed', 'demo'):
            r = S.make(name)
            with self.subTest(name):
                self.assertEqual(r['verdict'], 'verified')
                self.assertEqual(r['summary']['not_checked'], 0)
                self.assertEqual(r['summary']['false'], 0)
                self.assertIsNotNone(r['svg'])

    def test_a_diagram_with_a_claim_that_the_tool_cannot_check_is_incomplete_and_is_drawn(self):
        r = S.make('odd')
        self.assertEqual(r['verdict'], 'incomplete')
        self.assertEqual((r['summary']['claims'], r['summary']['verified'], r['summary']['not_checked'], r['summary']['false']), (9, 5, 4, 0))
        self.assertIsNotNone(r['svg'])

    def test_a_diagram_with_a_false_claim_has_the_verdict_failed_and_no_drawing(self):
        r = S.make('toy-false')
        self.assertEqual(r['verdict'], 'failed')
        self.assertIsNone(r['svg'])
        self.assertEqual([i['id'] for i in r['items'] if i['result'] == 'false'], ['b-validator', 'a-false'])
        self.assertNotIn('svg_sha256', r)

    def test_a_claim_that_is_false_stops_the_drawing_even_when_all_the_others_are_verified(self):
        r = S.make('toy-false')
        self.assertEqual(r['summary']['verified'], r['summary']['claims'] - 2 - r['summary']['not_checked'])
        self.assertEqual(r['summary']['false'], 2)

    def test_every_false_item_names_the_reason_that_the_ledger_gives(self):
        r = S.make('toy-false')
        bad = {i['id']: i for i in r['items'] if i['result'] == 'false'}
        self.assertEqual((bad['a-false']['role'], bad['a-false']['type']), ('arrow', 'imports'))
        self.assertEqual((bad['b-validator']['role'], bad['b-validator']['type']), ('box', 'defines'))
        for item in bad.values():
            self.assertIsNotNone(item['reason'])

    def test_the_items_are_listed_boxes_then_arrows_then_figures_in_the_order_of_the_file(self):
        doc = S.diagram('demo')
        r = S.make('demo')
        want = [b['id'] for b in doc['boxes']] + [a['id'] for a in doc['arrows']] + [f['id'] for f in doc['figures']]
        self.assertEqual([i['id'] for i in r['items']], want)
        self.assertEqual([i['role'] for i in r['items']], ['box'] * len(doc['boxes']) + ['arrow'] * len(doc['arrows']) + ['figure'] * len(doc['figures']))

    def test_the_counts_of_the_parts_are_the_counts_of_the_file(self):
        doc = S.diagram('demo')
        r = S.make('demo')
        self.assertEqual((r['layers'], r['boxes'], r['arrows'], r['figures']), (len(doc['layers']), len(doc['boxes']), len(doc['arrows']), len(doc['figures'])))
        self.assertEqual(r['summary']['claims'], len(r['items']))


class Ledger(unittest.TestCase):
    def test_the_ledger_has_one_entry_for_each_item_with_the_id_of_the_item(self):
        r = S.make('demo')
        self.assertEqual([c['id'] for c in r['ledger']['claims']], [i['id'] for i in r['items']])

    def test_the_claims_that_are_handed_over_are_the_claims_of_the_items_and_nothing_else(self):
        from engine_diagram import diagramfile
        model = diagramfile.load(S.file_bytes(S.diagram_path('demo')))
        doc = json.loads(verify.claims_document(model))
        self.assertEqual(doc['format'], rules.CLAIMS_FORMAT)
        self.assertEqual(len(doc['claims']), len(verify.items(model)))
        for claim, item in zip(doc['claims'], verify.items(model)):
            self.assertEqual(claim['id'], item['id'])
            self.assertEqual(claim['type'], item['claim']['type'])
        by_id = {c['id']: c for c in doc['claims']}
        self.assertEqual(by_id['b-main']['shown'], 'main')
        self.assertNotIn('shown', by_id['b-util'])

    def test_the_claims_hash_in_the_drawing_is_the_hash_that_the_ledger_gives(self):
        r = S.make('demo')
        meta = json.loads(S.read_svg(r['svg'])['metadata'])
        self.assertEqual(meta['claims_sha256'], r['ledger']['provenance']['claims_sha256'])

    def test_the_ledger_version_that_is_needed_is_the_installed_one(self):
        from claims_ledger import rules as ledger_rules
        self.assertEqual(ledger_rules.VERSION, rules.LEDGER_VERSION)
        verify.check_ledger_version()

    def test_another_version_of_the_ledger_is_refused(self):
        from claims_ledger import rules as ledger_rules
        original = ledger_rules.VERSION
        try:
            ledger_rules.VERSION = '9.9.9'
            with self.assertRaises(Refusal) as cm:
                S.make('toy')
            self.assertEqual(cm.exception.code, 'ledger-version')
        finally:
            ledger_rules.VERSION = original

    def test_the_label_of_a_definition_box_that_is_not_the_name_makes_the_claim_false(self):
        doc = copy.deepcopy(S.diagram('toy'))
        doc['boxes'][0]['label'] = 'Main'
        r = S.make('toy', doc)
        self.assertEqual(r['verdict'], 'failed')
        self.assertEqual([i['id'] for i in r['items'] if i['result'] == 'false'], ['b-main'])
        self.assertEqual([i['reason'] for i in r['items'] if i['result'] == 'false'], ['label-differs'])

    def test_a_range_hash_that_does_not_match_makes_the_claim_false(self):
        doc = copy.deepcopy(S.diagram('toy'))
        doc['boxes'][0]['claim']['range_sha256'] = '0' * 64
        r = S.make('toy', doc)
        self.assertEqual(r['verdict'], 'failed')

    def test_a_figure_whose_number_is_not_the_number_found_is_false(self):
        doc = copy.deepcopy(S.diagram('demo'))
        doc['figures'][0]['claim']['equals'] = 99
        r = S.make('demo', doc)
        self.assertEqual(r['verdict'], 'failed')
        self.assertEqual([i['id'] for i in r['items'] if i['result'] == 'false'], [doc['figures'][0]['id']])

    def test_a_value_figure_that_is_not_the_value_found_is_false(self):
        doc = copy.deepcopy(S.diagram('toy'))
        doc['figures'][0]['claim']['expected'] = '0.9'
        self.assertEqual(S.make('toy', doc)['verdict'], 'failed')

    def test_an_input_hash_of_another_folder_is_refused_by_the_ledger_and_is_not_drawn(self):
        doc = copy.deepcopy(S.diagram('toy'))
        doc['repository']['input_sha256'] = '1' * 64
        with self.assertRaises(Refusal) as cm:
            S.make('toy', doc)
        self.assertEqual(cm.exception.code, 'ledger-refused')
        self.assertIn('ledger_code', cm.exception.detail)

    def test_a_folder_that_is_not_there_is_refused(self):
        with self.assertRaises(Refusal) as cm:
            build.build(S.file_bytes(S.diagram_path('toy')), os.path.join(S.FIXTURES, 'nowhere'))
        self.assertEqual(cm.exception.code, 'ledger-refused')

    def test_a_change_of_one_line_of_the_code_changes_the_hash_and_the_run_is_refused(self):
        w = S.Work(S.TOY)
        try:
            with open(os.path.join(w.root, 'toy', 'util.py'), 'ab') as f:
                f.write(b'\n# one more line\n')
            with self.assertRaises(Refusal) as cm:
                build.build(S.file_bytes(S.diagram_path('toy')), w.root)
            self.assertEqual(cm.exception.code, 'ledger-refused')
        finally:
            w.close()


class Written(unittest.TestCase):
    def test_write_file_writes_all_of_the_bytes_and_leaves_no_other_file_behind(self):
        w = S.Work()
        try:
            build.write_file(w.path('a.svg'), b'abc')
            self.assertEqual(S.file_bytes(w.path('a.svg')), b'abc')
            self.assertEqual(os.listdir(w.dir), ['a.svg'])
        finally:
            w.close()

    def test_a_file_that_was_there_is_replaced_whole_and_a_failure_keeps_the_old_one(self):
        w = S.Work()
        try:
            path = w.write('a.svg', b'old')
            build.write_file(path, b'new')
            self.assertEqual(S.file_bytes(path), b'new')
            with self.assertRaises(Refusal) as cm:
                build.write_file(os.path.join(w.dir, 'no folder', 'a.svg'), b'x')
            self.assertEqual(cm.exception.code, 'output-unwritable')
            self.assertEqual(S.file_bytes(path), b'new')
        finally:
            w.close()

    def test_a_folder_that_cannot_be_written_to_is_refused_and_leaves_nothing(self):
        w = S.Work()
        try:
            os.mkdir(w.path('ro'))
            os.chmod(w.path('ro'), stat.S_IRUSR | stat.S_IXUSR)
            target = w.path('ro', 'a.svg')
            if hasattr(os, 'geteuid') and os.geteuid() == 0:
                # the root user can write to any folder, so the place is one below a file instead
                w.write('file', b'x')
                target = w.path('file', 'a.svg')
            with self.assertRaises(Refusal) as cm:
                build.write_file(target, b'x')
            self.assertEqual(cm.exception.code, 'output-unwritable')
            self.assertEqual(os.listdir(w.path('ro')), [])
            os.chmod(w.path('ro'), stat.S_IRWXU)
        finally:
            w.close()

    def test_the_name_of_the_folder_is_not_in_the_detail_of_a_refusal_only_the_name_of_the_file(self):
        with self.assertRaises(Refusal) as cm:
            build.write_file('/nonexistent-folder-for-the-test/a.svg', b'x')
        self.assertEqual(cm.exception.detail, {'path': 'a.svg'})

    def test_a_diagram_file_that_is_not_there_or_is_a_folder_is_refused(self):
        w = S.Work()
        try:
            for path in (w.path('nothing.json'), w.dir):
                with self.assertRaises(Refusal) as cm:
                    build.read_diagram_file(path)
                self.assertEqual(cm.exception.code, 'diagram-unreadable')
        finally:
            w.close()

    def test_a_diagram_file_is_read_up_to_one_byte_over_the_limit(self):
        w = S.Work()
        try:
            path = w.write('big.json', b' ' * (rules.LIMITS['max_diagram_bytes'] + 10))
            data = build.read_diagram_file(path)
            self.assertEqual(len(data), rules.LIMITS['max_diagram_bytes'] + 1)
        finally:
            w.close()


class Footer(unittest.TestCase):
    def summary(self, c, v, n, f):
        return {'claims': c, 'verified': v, 'not_checked': n, 'false': f}

    def test_the_footer_says_the_version_the_counts_the_pin_and_what_is_not_checked(self):
        prov = {'repository': {'revision': None, 'revision_checked': False, 'input_sha256': 'ab' * 32}}
        lines = build.footer_lines(self.summary(10, 7, 3, 0), prov)
        self.assertEqual(lines[0], 'engine-diagram %s | 10 claims: 7 verified, 3 not checked, 0 false' % rules.VERSION)
        self.assertEqual(lines[1], 'input abababababab')
        self.assertEqual(lines[2], 'layers as declared (not checked) | an arrow that is not drawn says nothing')

    def test_a_revision_that_was_not_checked_says_so_and_one_that_was_does_not(self):
        rev = 'f' * 40
        lines = build.footer_lines(self.summary(1, 1, 0, 0), {'repository': {'revision': rev, 'revision_checked': False, 'input_sha256': 'a' * 64}})
        self.assertEqual(lines[1], 'revision ffffffffffff (not checked) | input aaaaaaaaaaaa')
        lines = build.footer_lines(self.summary(1, 1, 0, 0), {'repository': {'revision': rev, 'revision_checked': True, 'input_sha256': None}})
        self.assertEqual(lines[1], 'revision ffffffffffff')

    def test_the_footer_of_a_drawing_is_the_footer_of_its_counts(self):
        s = S.read_svg(S.make('demo')['svg'])
        text = [t['text'] for t in s['free'] if t['class'] == 'muted'][-3:]
        self.assertEqual(text[0], 'engine-diagram 1.0.0 | 27 claims: 27 verified, 0 not checked, 0 false')


class Faults(unittest.TestCase):
    """The checks of the layout refuse a drawing that has a fault, and the file is not written."""

    def drawing(self):
        model, states = S.random_model(11, max_layers=3, max_row=3, max_arrows=6, max_figures=1)
        return layout.build(model, states, ['x']), model, states

    def test_a_clean_drawing_passes(self):
        d, _, _ = self.drawing()
        check.check_drawing(d)

    def test_a_box_moved_onto_another_box_is_refused(self):
        d, _, _ = self.drawing()
        a, b = d['boxes'][0], d['boxes'][1]
        b['x'], b['y'] = a['x'], a['y']
        with self.assertRaises(Refusal) as cm:
            check.check_drawing(d)
        self.assertEqual(cm.exception.code, 'overlap')

    def test_a_box_that_leaves_the_canvas_is_refused_on_each_side(self):
        for key, value in (('x', -1), ('y', -1), ('x', 100000), ('y', 100000)):
            d, _, _ = self.drawing()
            d['boxes'][0][key] = value
            with self.subTest((key, value)):
                with self.assertRaises(Refusal) as cm:
                    check.check_drawing(d)
                self.assertEqual(cm.exception.code, 'overlap')

    def test_a_text_that_is_wider_than_its_box_is_refused(self):
        d, _, _ = self.drawing()
        d['boxes'][0]['lines'][0]['text'] += 'x' * 40
        with self.assertRaises(Refusal) as cm:
            check.check_drawing(d)
        self.assertEqual(cm.exception.code, 'overlap')

    def test_a_line_that_runs_through_a_box_is_refused(self):
        model = {'title': 'T', 'layers': [{'id': 'l0', 'title': 'A'}, {'id': 'l1', 'title': 'B'}, {'id': 'l2', 'title': 'C'}],
                 'boxes': [{'id': 'b%d' % i, 'role': 'box', 'layer': i, 'label': 'box%d' % i, 'kind': 'definition', 'file': 'a.py', 'qualname': 'x',
                            'claim': {'type': 'defines'}} for i in range(3)],
                 'arrows': [{'id': 'a0', 'role': 'arrow', 'from': 'b0', 'to': 'b2', 'style': 'import-module', 'claim': {'type': 'imports', 'kind': 'module'}}],
                 'figures': []}
        states = {i: 'verified' for i in ('b0', 'b1', 'b2', 'a0')}
        d = layout.build(model, states, ['x'])
        check.check_drawing(d)
        mid = d['boxes'][1]
        d['arrows'][0]['d'] = 'M%d %dV%d' % (mid['x'] + mid['w'] // 2, d['boxes'][0]['y'] + d['boxes'][0]['h'], d['boxes'][2]['y'])
        with self.assertRaises(Refusal) as cm:
            check.check_drawing(d)
        self.assertEqual(cm.exception.detail['problem'], 'a line runs through a box')

    def test_a_label_on_an_arrow_that_moves_onto_a_box_is_refused(self):
        seed = 2
        model, states = S.random_model(seed, max_layers=2, max_row=3, max_arrows=4, max_figures=0)
        while not model['arrows']:
            seed += 1
            model, states = S.random_model(seed, max_layers=2, max_row=3, max_arrows=4, max_figures=0)
        states = {k: 'not-checked' for k in states}
        d = layout.build(model, states, ['x'])
        check.check_drawing(d)
        a = [x for x in d['arrows'] if x['pill']][0]
        b = d['boxes'][0]
        a['pill']['x'], a['pill']['y'] = b['x'], b['y']
        with self.assertRaises(Refusal):
            check.check_drawing(d)

    def test_two_figures_moved_onto_each_other_are_refused(self):
        model, states = S.random_model(4, max_layers=1, max_row=1, max_arrows=0, max_figures=3)
        while len(model['figures']) < 2:
            model, states = S.random_model(S.random.Random(4).randint(0, 999), max_layers=1, max_row=1, max_arrows=0, max_figures=3)
        d = layout.build(model, states, ['x'])
        d['figures'][1]['x'], d['figures'][1]['y'] = d['figures'][0]['x'], d['figures'][0]['y']
        with self.assertRaises(Refusal):
            check.check_drawing(d)

    def test_the_reader_of_the_tests_finds_the_same_faults_in_the_written_file(self):
        r = S.make('demo')
        self.assertEqual(S.problems(r['svg']), [])
        text = r['svg'].decode('ascii')
        moved = text.replace('<rect x="288" y="202"', '<rect x="276" y="78"', 1)
        self.assertNotEqual(moved, text)
        self.assertTrue(S.problems(moved.encode('ascii')))
        wide = text.replace('textLength="32"', 'textLength="320"', 1)
        self.assertTrue(S.problems(wide.encode('ascii')))
        outside = text.replace('viewBox="0 0 ', 'viewBox="0 5 ', 1)
        self.assertTrue(S.problems(outside.encode('ascii')))

    def test_check_points_reads_a_path_the_same_way_as_the_reader_of_the_tests(self):
        d = 'M10 20V40C10 60 50 60 50 80V90'
        a = check.points(d)
        b = S.path_points(d)
        self.assertEqual(a[0], b[0])
        self.assertEqual(a[-1], tuple(b[-1]))
        self.assertTrue(all(abs(x - 10) < 1e-9 for x, y in a[:5]))
        self.assertEqual(max(p[1] for p in a), 90)
        self.assertEqual(max(p[1] for p in b), 90)


class Unchanged(unittest.TestCase):
    def test_a_build_does_not_change_the_diagram_file_or_the_folder(self):
        before = {}
        for root, _, files in os.walk(S.DEMO):
            for f in files:
                p = os.path.join(root, f)
                before[p] = S.sha(S.file_bytes(p))
        diagram = S.sha(S.file_bytes(S.diagram_path('demo')))
        S.make('demo')
        after = {}
        for root, _, files in os.walk(S.DEMO):
            for f in files:
                p = os.path.join(root, f)
                after[p] = S.sha(S.file_bytes(p))
        self.assertEqual(before, after)
        self.assertEqual(diagram, S.sha(S.file_bytes(S.diagram_path('demo'))))

    def test_the_result_of_a_build_holds_the_same_svg_as_the_one_that_the_command_writes(self):
        w = S.Work()
        try:
            code, out, err = S.run(['build', S.diagram_path('demo'), '--root', S.DEMO, '--out', w.path('d.svg')])
            self.assertEqual(code, 0, err)
            self.assertEqual(S.file_bytes(w.path('d.svg')), S.make('demo')['svg'])
            self.assertIn('sha256 ' + S.sha(S.make('demo')['svg']), out)
        finally:
            w.close()


if __name__ == '__main__':
    unittest.main()
