"""The drafts: each item that is drafted is checked by claims-ledger before it is given back, and what is drafted is held to the rules of the file."""
import json
import unittest

from engine_diagram import diagramfile, draft, rules
from engine_diagram.errors import Refusal

from . import support as S


def code_of(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except Refusal as e:
        return e.code
    return None


class Repository(unittest.TestCase):
    def test_the_block_holds_the_input_hash_of_the_folder_and_the_analysis_settings(self):
        b = draft.repository(S.TOY)
        self.assertEqual(b['repository']['input_sha256'], '330ffaf1b59942d3cc8e2be8b0fa418a42b73eb841711c308a5824cf44fd6b63')
        self.assertIn('analysis', b)

    def test_the_block_of_a_folder_is_the_block_that_the_diagram_file_holds(self):
        for name in ('toy', 'demo', 'odd'):
            doc = S.diagram(name)
            b = draft.repository(S.ROOTS[name])
            with self.subTest(name):
                self.assertEqual(b['repository'], doc['repository'])
                self.assertEqual(b['analysis'], doc.get('analysis', b['analysis']))

    def test_the_options_of_the_facts_are_passed_on(self):
        a = draft.repository(S.DEMO)
        b = draft.repository(S.DEMO, exclude=['demo/util/*'])
        self.assertNotEqual(a['repository']['input_sha256'], b['repository']['input_sha256'])

    def test_a_folder_that_is_not_there_is_refused_with_the_code_of_the_ledger(self):
        with self.assertRaises(Refusal) as cm:
            draft.repository('/nonexistent-folder-for-the-test')
        self.assertEqual(cm.exception.code, 'draft-refused')
        self.assertEqual(cm.exception.detail['ledger_code'], 'root-missing')


class Boxes(unittest.TestCase):
    def test_a_box_of_a_function_holds_the_lines_and_the_hash_of_its_range(self):
        item = draft.box(S.TOY, 'b-main', 'l-entry', 'run.py', 'main')
        self.assertEqual((item['id'], item['layer'], item['label']), ('b-main', 'l-entry', 'main'))
        self.assertEqual(item['claim']['type'], 'defines')
        self.assertEqual(item['claim']['lines'], [9, 18])
        self.assertNotIn('id', item['claim'])
        self.assertEqual(len(item['claim']['range_sha256']), 64)

    def test_the_drafted_box_is_the_box_of_the_stored_diagram(self):
        item = draft.box(S.TOY, 'b-main', 'l-entry', 'run.py', 'main')
        stored = [b for b in S.diagram('toy')['boxes'] if b['id'] == 'b-main'][0]
        self.assertEqual(item, stored)

    def test_the_label_is_the_name_unless_another_is_given(self):
        self.assertEqual(draft.box(S.TOY, 'b', 'l', 'toy/scoring.py', 'ScoringEngine')['label'], 'ScoringEngine')
        self.assertEqual(draft.box(S.DEMO, 'b', 'l', 'demo/api.py', 'Service.handle')['label'], 'handle')
        self.assertEqual(draft.box(S.DEMO, 'b', 'l', 'demo/api.py', 'Service.handle', 'Service.handle')['label'], 'Service.handle')

    def test_a_definition_that_is_not_there_is_refused_by_the_ledger(self):
        for path, name in (('run.py', 'nothing'), ('nothing.py', 'main'), ('toy/scoring.py', 'main')):
            with self.subTest((path, name)):
                self.assertEqual(code_of(draft.box, S.TOY, 'b', 'l', path, name), 'draft-refused')

    def test_a_name_that_is_bound_twice_is_drafted_from_the_binding_that_is_in_force_and_the_first_one_is_not_checked(self):
        item = draft.box(S.ODD, 'b', 'l', 'odd/twice.py', 'Twice')
        self.assertEqual(item['claim']['lines'], [8, 9])
        stored = [b for b in S.diagram('odd')['boxes'] if b['id'] == 'b-twice'][0]
        self.assertEqual(stored['claim']['lines'], [4, 5])

    def test_a_bad_id_a_bad_layer_and_a_bad_label_are_refused_before_the_ledger_is_asked(self):
        self.assertEqual(code_of(draft.box, S.TOY, 'b b', 'l', 'run.py', 'main'), 'draft-bad-id')
        self.assertEqual(code_of(draft.box, S.TOY, '', 'l', 'run.py', 'main'), 'draft-bad-id')
        self.assertEqual(code_of(draft.box, S.TOY, 'b', 'l l', 'run.py', 'main'), 'bad-id')
        self.assertEqual(code_of(draft.box, S.TOY, 'b', 'l', 'run.py', 'main', 'caf\u00e9'), 'bad-label')
        self.assertEqual(code_of(draft.box, S.TOY, 'b', 'l', 'run.py', 'main', 'x' * 41), 'bad-label')

    def test_the_item_is_read_by_the_reader_of_the_file(self):
        item = draft.box(S.TOY, 'b-main', 'l-a', 'run.py', 'main')
        block = draft.repository(S.TOY)
        diagramfile.load(draft._one_box_file(item, block))


class Folders(unittest.TestCase):
    def test_a_folder_box_holds_the_number_of_files_that_code_facts_reads(self):
        item = draft.folder(S.TOY, 'b-toy', 'l-a', 'toy/')
        self.assertEqual(item['claim'], {'type': 'count', 'of': 'files', 'equals': 6, 'where': {'path_prefix': ['toy/']}})
        self.assertEqual(item['label'], 'toy')

    def test_the_label_of_a_nested_folder_is_its_last_part_or_the_label_that_is_given(self):
        self.assertEqual(draft.folder(S.DEMO, 'b', 'l', 'demo/util/')['label'], 'util')
        self.assertEqual(draft.folder(S.DEMO, 'b', 'l', 'demo/util/', 'demo/util')['label'], 'demo/util')

    def test_a_folder_without_a_file_is_refused(self):
        self.assertEqual(code_of(draft.folder, S.TOY, 'b', 'l', 'nothing/'), 'folder-form')

    def test_a_prefix_without_the_slash_is_refused_by_the_rules_of_the_file(self):
        self.assertEqual(code_of(draft.folder, S.TOY, 'b', 'l', 'toy'), 'folder-form')

    def test_a_label_that_is_not_the_name_of_the_folder_is_refused(self):
        self.assertEqual(code_of(draft.folder, S.TOY, 'b', 'l', 'toy/', 'other'), 'label-not-the-name')

    def test_a_drafted_folder_is_the_folder_of_the_stored_diagram(self):
        item = draft.folder(S.DEMO, 'b-util', 'l-base', 'demo/util/')
        stored = [b for b in S.diagram('demo')['boxes'] if b['id'] == 'b-util'][0]
        self.assertEqual(item, stored)


class Arrows(unittest.TestCase):
    def test_an_import_takes_the_first_kind_that_the_ledger_verifies(self):
        item = draft.arrow(S.TOY, 'a', 'b-main', 'b-engine', 'imports', 'run.py', 'toy/scoring.py')
        self.assertEqual(item['claim'], {'type': 'imports', 'from': 'run.py', 'to': 'toy/scoring.py', 'kind': 'module'})
        self.assertEqual((item['from'], item['to']), ('b-main', 'b-engine'))

    def test_the_kinds_that_are_not_module_are_found_where_they_are(self):
        kinds = {a['id']: a['claim']['kind'] for a in S.diagram('toy')['arrows'] if a['claim']['type'] == 'imports'}
        for a in S.diagram('toy')['arrows']:
            if a['claim']['type'] != 'imports':
                continue
            item = draft.arrow(S.TOY, a['id'], a['from'], a['to'], 'imports', a['claim']['from'], a['claim']['to'])
            self.assertEqual(item['claim']['kind'], kinds[a['id']], a['id'])
        self.assertTrue({'module', 'conditional', 'type-only'} <= set(kinds.values()))

    def test_an_import_that_the_code_does_not_make_is_refused(self):
        self.assertEqual(code_of(draft.arrow, S.TOY, 'a', 'x', 'y', 'imports', 'run.py', 'toy/util.py'), 'draft-edge-missing')

    def test_a_call_needs_the_caller_and_the_callee_and_is_checked(self):
        item = draft.arrow(S.TOY, 'c1', 'b-main', 'b-engine', 'calls', 'run.py', 'toy/scoring.py', 'main', 'ScoringEngine')
        stored = [a for a in S.diagram('toy')['arrows'] if a['id'] == 'c1'][0]
        self.assertEqual(item, stored)

    def test_a_call_that_is_not_made_is_refused_with_the_reason_of_the_ledger(self):
        with self.assertRaises(Refusal) as cm:
            draft.arrow(S.TOY, 'c', 'x', 'y', 'calls', 'run.py', 'toy/scoring.py', 'main', 'Nothing')
        self.assertEqual(cm.exception.code, 'draft-edge-missing')
        self.assertEqual(cm.exception.detail['kind'], 'calls')

    def test_a_bad_id_is_refused(self):
        self.assertEqual(code_of(draft.arrow, S.TOY, 'a a', 'x', 'y', 'imports', 'run.py', 'toy/scoring.py'), 'draft-bad-id')


class Figures(unittest.TestCase):
    def test_a_figure_is_the_count_below_a_folder(self):
        item = draft.figure(S.TOY, 'f', 'functions', 'functions', 'toy/')
        self.assertEqual(item, {'id': 'f', 'label': 'functions', 'claim': {'type': 'count', 'of': 'functions', 'equals': 15, 'where': {'path_prefix': ['toy/']}}})

    def test_a_figure_in_a_box_names_the_box(self):
        item = draft.figure(S.DEMO, 'f-flow', 'functions', 'functions', 'demo/pipeline/', 'b-pipeline')
        self.assertEqual(item['box'], 'b-pipeline')
        stored = [f for f in S.diagram('demo')['figures'] if f['id'] == 'f-flow'][0]
        self.assertEqual(item, stored)

    def test_every_kind_of_count_can_be_drafted(self):
        for of in ('files', 'functions', 'classes', 'imports', 'calls'):
            item = draft.figure(S.DEMO, 'f', of, of, 'demo/')
            self.assertIsInstance(item['claim']['equals'], int, of)

    def test_a_kind_that_is_not_one_of_the_five_and_a_label_that_is_not_printable_are_refused(self):
        self.assertEqual(code_of(draft.figure, S.DEMO, 'f', 'x', 'lines', 'demo/'), 'bad-option')
        self.assertEqual(code_of(draft.figure, S.DEMO, 'f', 'caf\u00e9', 'files', 'demo/'), 'bad-label')
        self.assertEqual(code_of(draft.figure, S.DEMO, 'f', '', 'files', 'demo/'), 'bad-label')

    def test_a_prefix_in_which_nothing_is_read_gives_the_count_zero(self):
        item = draft.figure(S.DEMO, 'f', 'nothing', 'files', 'nowhere/')
        self.assertEqual(item['claim']['equals'], 0)


class Cli(unittest.TestCase):
    def test_every_draft_command_prints_the_json_of_the_item(self):
        cases = [(['draft', 'repository', S.TOY], 'repository'),
                 (['draft', 'box', S.TOY, 'run.py', 'main', '--id', 'b', '--layer', 'l'], 'claim'),
                 (['draft', 'folder', S.TOY, 'toy/', '--id', 'b', '--layer', 'l'], 'claim'),
                 (['draft', 'arrow', S.TOY, 'imports', 'run.py', 'toy/scoring.py', '--id', 'a', '--from-box', 'x', '--to-box', 'y'], 'claim'),
                 (['draft', 'figure', S.TOY, 'toy/', '--of', 'functions', '--id', 'f', '--label', 'functions'], 'claim')]
        for argv, key in cases:
            code, text, err = S.run(argv)
            with self.subTest(argv[1]):
                self.assertEqual((code, err), (0, ''))
                self.assertIn(key, json.loads(text))

    def test_a_call_arrow_needs_the_caller_and_the_callee(self):
        code, text, err = S.run(['draft', 'arrow', S.TOY, 'calls', 'run.py', 'toy/scoring.py', '--id', 'a', '--from-box', 'x', '--to-box', 'y'])
        self.assertEqual(code, 2)
        self.assertIn('--caller and --callee', err)
        code, text, err = S.run(['draft', 'arrow', S.TOY, 'calls', 'run.py', 'toy/scoring.py', '--id', 'a', '--from-box', 'x', '--to-box', 'y',
                                 '--caller', 'main', '--callee', 'ScoringEngine'])
        self.assertEqual(code, 0)

    def test_a_refused_draft_exits_with_2_and_prints_the_code(self):
        code, text, err = S.run(['draft', 'folder', S.TOY, 'nothing/', '--id', 'b', '--layer', 'l'])
        self.assertEqual((code, text), (2, ''))
        self.assertIn('folder-form', err)

    def test_the_draft_prints_json_that_is_the_same_as_the_item_that_the_api_gives(self):
        code, text, err = S.run(['draft', 'box', S.TOY, 'run.py', 'main', '--id', 'b-main', '--layer', 'l-entry'])
        self.assertEqual(json.loads(text), draft.box(S.TOY, 'b-main', 'l-entry', 'run.py', 'main'))

    def test_the_facts_options_are_accepted_by_every_draft_that_reads_the_code(self):
        code, text, err = S.run(['draft', 'repository', S.DEMO, '--exclude', 'demo/util/*', '--max-bytes', '100000', '--source-root', '.'])
        self.assertEqual(code, 0, err)

    def test_a_draft_of_a_diagram_that_is_then_built_is_verified(self):
        w = S.Work()
        try:
            block = draft.repository(S.TOY)
            doc = {'format': rules.DIAGRAM_FORMAT, 'title': 'Drafted', 'repository': block['repository'], 'analysis': block['analysis'],
                   'layers': [{'id': 'l1', 'title': 'Top'}, {'id': 'l2', 'title': 'Bottom'}],
                   'boxes': [draft.box(S.TOY, 'b1', 'l1', 'run.py', 'main'), draft.box(S.TOY, 'b2', 'l2', 'toy/scoring.py', 'ScoringEngine')],
                   'arrows': [draft.arrow(S.TOY, 'a1', 'b1', 'b2', 'imports', 'run.py', 'toy/scoring.py')], 'figures': [draft.figure(S.TOY, 'f1', 'files', 'files', 'toy/')]}
            path = w.write('d.json', json.dumps(doc))
            code, text, err = S.run(['build', path, '--root', S.TOY, '--out', w.path('d.svg')])
            self.assertEqual((code, err), (0, ''))
            self.assertEqual(S.problems(S.file_bytes(w.path('d.svg'))), [])
        finally:
            w.close()


if __name__ == '__main__':
    unittest.main()
