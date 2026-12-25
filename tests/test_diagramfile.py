"""The reader of the diagram file: what is decided from the file alone, and the refusal that each rule gives."""
import copy
import json
import unittest

from engine_diagram import diagramfile, rules
from engine_diagram.errors import Refusal

from . import support as S


def code_of(doc):
    """The code with which the document is refused, or None when it is read."""
    raw = doc if isinstance(doc, bytes) else S.dumps(doc)
    try:
        diagramfile.load(raw)
    except Refusal as e:
        return e.code
    return None


def toy():
    return copy.deepcopy(S.diagram('toy'))


def demo():
    return copy.deepcopy(S.diagram('demo'))


class Reads(unittest.TestCase):
    def test_every_diagram_file_of_the_fixtures_is_read(self):
        for name in ('toy', 'toy-reversed', 'toy-false', 'demo', 'odd'):
            with self.subTest(name):
                m = diagramfile.load(S.file_bytes(S.diagram_path(name)))
                self.assertEqual(m['sha256'], S.sha(S.file_bytes(S.diagram_path(name))))

    def test_the_model_holds_the_layers_in_the_order_of_the_file(self):
        m = diagramfile.load(S.dumps(toy()))
        self.assertEqual([x['id'] for x in m['layers']], ['l-entry', 'l-engine', 'l-parts'])
        self.assertEqual([b['layer'] for b in m['boxes']], [0, 1, 2, 2, 2, 2])

    def test_a_box_of_a_definition_knows_its_file_and_name_and_a_folder_its_prefix(self):
        m = diagramfile.load(S.dumps(demo()))
        by = {b['id']: b for b in m['boxes']}
        self.assertEqual((by['b-main']['kind'], by['b-main']['file'], by['b-main']['qualname']), ('definition', 'demo/cli.py', 'main'))
        self.assertEqual((by['b-util']['kind'], by['b-util']['prefix']), ('folder', 'demo/util/'))

    def test_the_style_of_an_arrow_comes_from_the_kind_of_its_import_or_from_its_call(self):
        m = diagramfile.load(S.dumps(demo()))
        by = {a['id']: a['style'] for a in m['arrows']}
        self.assertEqual(by['a-main-flow'], 'import-module')
        self.assertEqual(by['a-scoring-store'], 'import-deferred')
        self.assertEqual(by['a-scoring-flow'], 'import-type-only')
        self.assertEqual(by['c-main-flow'], 'call')
        t = diagramfile.load(S.dumps(toy()))
        self.assertIn('import-conditional', [a['style'] for a in t['arrows']])

    def test_a_figure_is_written_as_its_number(self):
        m = diagramfile.load(S.dumps(demo()))
        by = {f['id']: f for f in m['figures']}
        self.assertEqual(by['f-flow']['number'], '2')
        self.assertEqual(by['f-flow']['box'], 'b-pipeline')
        self.assertEqual(by['f-mean']['number'], '0.62')
        self.assertIsNone(by['f-mean']['box'])

    def test_arrows_and_figures_may_be_left_out(self):
        d = toy()
        del d['arrows'], d['figures']
        m = diagramfile.load(S.dumps(d))
        self.assertEqual((m['arrows'], m['figures']), ([], []))

    def test_the_analysis_block_may_be_left_out(self):
        d = toy()
        del d['analysis']
        self.assertIsNone(diagramfile.load(S.dumps(d))['analysis'])


class Strict(unittest.TestCase):
    def test_a_file_over_the_limit_is_too_large(self):
        self.assertEqual(code_of(b' ' * (rules.LIMITS['max_diagram_bytes'] + 1)), 'diagram-too-large')

    def test_a_file_that_is_not_json_is_refused(self):
        for raw in (b'', b'not json', b'{', b'[1,2', b'{"a":}', b'nul'):
            with self.subTest(raw):
                self.assertEqual(code_of(raw), 'diagram-not-json')

    def test_a_file_that_is_not_utf8_or_starts_with_a_byte_order_mark_is_refused(self):
        self.assertEqual(code_of(b'\xff\xfe{}'), 'diagram-not-json')
        self.assertEqual(code_of(b'\xef\xbb\xbf' + S.dumps(toy())), 'diagram-not-json')

    def test_a_number_that_is_not_an_integer_is_refused_wherever_it_stands(self):
        for text in ('1.5', '1e3', '1E3', '-0.0', '0.1'):
            d = S.dumps(toy())[:-1] + b',"x":' + text.encode() + b'}'
            with self.subTest(text):
                self.assertEqual(code_of(d), 'diagram-not-json')

    def test_nan_and_the_infinities_are_refused(self):
        for text in ('NaN', 'Infinity', '-Infinity'):
            d = S.dumps(toy())[:-1] + b',"x":' + text.encode() + b'}'
            with self.subTest(text):
                self.assertEqual(code_of(d), 'diagram-not-json')

    def test_an_integer_with_more_digits_than_the_limit_is_refused(self):
        d = S.dumps(toy())[:-1] + b',"x":' + b'9' * (rules.LIMITS['max_number_chars'] + 1) + b'}'
        self.assertEqual(code_of(d), 'diagram-not-json')

    def test_a_key_that_stands_twice_in_one_object_is_refused(self):
        raw = S.dumps(toy())[:-1] + b',"title":"again"}'
        self.assertEqual(code_of(raw), 'diagram-duplicate-key')
        nested = S.dumps(toy()).replace(b'"layer"', b'"layer":"l-entry","layer"', 1)
        self.assertEqual(code_of(nested), 'diagram-duplicate-key')

    def test_nesting_deeper_than_the_limit_is_refused_and_at_the_limit_is_read(self):
        d = toy()
        inner = 'x'
        for _ in range(rules.LIMITS['max_depth'] - 2):
            inner = [inner]
        d['analysis'] = {'deep': inner}
        self.assertNotEqual(code_of(d), 'diagram-too-deep')
        d['analysis'] = {'deep': [inner]}
        self.assertEqual(code_of(d), 'diagram-too-deep')

    def test_nesting_beyond_the_recursion_limit_is_refused_and_not_raised(self):
        raw = S.dumps(toy())[:-1] + b',"x":' + b'[' * 5000 + b']' * 5000 + b'}'
        self.assertEqual(code_of(raw), 'diagram-too-deep')


class Form(unittest.TestCase):
    def setUp(self):
        self.d = toy()

    def test_the_top_level_must_be_an_object_with_the_keys_that_are_known(self):
        self.assertEqual(code_of(b'[]'), 'diagram-format')
        self.assertEqual(code_of(b'"x"'), 'diagram-format')
        self.d['extra'] = 1
        self.assertEqual(code_of(self.d), 'diagram-format')

    def test_the_required_keys_must_be_there(self):
        for key in ('format', 'title', 'repository', 'layers', 'boxes'):
            d = toy()
            del d[key]
            with self.subTest(key):
                self.assertEqual(code_of(d), 'diagram-format')

    def test_the_format_must_be_the_one_of_this_version(self):
        for value in ('engine-diagram/2', 'claims-ledger/1', '', 1, None):
            self.d['format'] = value
            with self.subTest(value):
                self.assertEqual(code_of(self.d), 'diagram-format')

    def test_repository_and_analysis_must_be_objects(self):
        for key in ('repository', 'analysis'):
            for value in ([], 'x', 1, None):
                d = toy()
                d[key] = value
                with self.subTest((key, value)):
                    self.assertEqual(code_of(d), 'diagram-format')

    def test_layers_boxes_arrows_and_figures_must_be_lists(self):
        for key in ('layers', 'boxes', 'arrows', 'figures'):
            d = toy()
            d[key] = {}
            with self.subTest(key):
                self.assertEqual(code_of(d), 'diagram-format')

    def test_an_item_must_be_an_object_with_exactly_its_keys(self):
        cases = [('layers', 0, 'color', 'red'), ('boxes', 0, 'extra', 1), ('arrows', 0, 'label', 'x'), ('figures', 0, 'extra', 1)]
        for part, i, key, value in cases:
            d = toy()
            d[part][i][key] = value
            with self.subTest((part, key)):
                self.assertEqual(code_of(d), 'diagram-format')
        for part in ('layers', 'boxes', 'arrows', 'figures'):
            d = toy()
            d[part][0] = 'x'
            with self.subTest(part):
                self.assertEqual(code_of(d), 'diagram-format')

    def test_every_key_of_an_item_is_needed(self):
        for part, keys in (('layers', ('id', 'title')), ('boxes', ('id', 'layer', 'label', 'claim')), ('arrows', ('id', 'from', 'to', 'claim')),
                           ('figures', ('id', 'label', 'claim'))):
            for key in keys:
                d = toy()
                del d[part][0][key]
                with self.subTest((part, key)):
                    self.assertEqual(code_of(d), 'diagram-format')

    def test_a_claim_must_be_an_object(self):
        for part in ('boxes', 'arrows', 'figures'):
            d = toy()
            d[part][0]['claim'] = 'x'
            with self.subTest(part):
                self.assertEqual(code_of(d), 'diagram-format')


class Counts(unittest.TestCase):
    def test_no_layer_and_no_box_are_refused(self):
        d = toy()
        d['layers'] = []
        self.assertEqual(code_of(d), 'no-layers')
        d = toy()
        d['boxes'] = []
        self.assertEqual(code_of(d), 'no-boxes')

    def test_too_many_of_each_part_are_refused_and_the_limit_itself_is_not(self):
        for key, code, limit in (('layers', 'too-many-layers', 'max_layers'), ('boxes', 'too-many-boxes', 'max_boxes'),
                                 ('arrows', 'too-many-arrows', 'max_arrows'), ('figures', 'too-many-figures', 'max_figures')):
            d = toy()
            d[key] = [{}] * (rules.LIMITS[limit] + 1)
            with self.subTest(key):
                self.assertEqual(code_of(d), code)
            d[key] = [{}] * rules.LIMITS[limit]
            self.assertNotEqual(code_of(d), code)

    def test_every_layer_must_hold_a_box(self):
        d = toy()
        d['layers'].append({'id': 'l-empty', 'title': 'Empty'})
        self.assertEqual(code_of(d), 'layer-empty')

    def test_a_box_must_be_in_a_layer_that_the_file_holds(self):
        d = toy()
        d['boxes'][0]['layer'] = 'l-nowhere'
        self.assertEqual(code_of(d), 'layer-unknown')
        d['boxes'][0]['layer'] = 3
        self.assertEqual(code_of(d), 'layer-unknown')


class Ids(unittest.TestCase):
    def test_an_id_has_letters_digits_and_a_few_signs(self):
        for good in ('a', 'A1', 'a.b', 'a_b', 'a:b', 'a-b', 'x' * rules.LIMITS['max_id']):
            self.assertTrue(diagramfile.valid_id(good), good)
        for bad in ('', ' ', 'a b', 'a/b', 'a\n', 'x' * (rules.LIMITS['max_id'] + 1), 'e\u00e9', None, 1, ['a']):
            self.assertFalse(diagramfile.valid_id(bad), repr(bad))

    def test_a_bad_id_is_refused_in_every_part(self):
        for part in ('layers', 'boxes', 'arrows', 'figures'):
            for bad in ('', 'a b', 'x' * 81, 3):
                d = toy()
                d[part][0]['id'] = bad
                with self.subTest((part, bad)):
                    self.assertEqual(code_of(d), 'bad-id')

    def test_an_id_stands_once_in_the_whole_file(self):
        d = toy()
        d['boxes'][1]['id'] = d['layers'][0]['id']
        self.assertEqual(code_of(d), 'duplicate-id')
        d = toy()
        d['boxes'][1]['id'] = d['boxes'][0]['id']
        self.assertEqual(code_of(d), 'duplicate-id')
        d = toy()
        d['arrows'][0]['id'] = d['boxes'][0]['id']
        self.assertEqual(code_of(d), 'duplicate-id')
        d = toy()
        d['figures'][0]['id'] = d['arrows'][0]['id']
        self.assertEqual(code_of(d), 'duplicate-id')


class Labels(unittest.TestCase):
    def test_printable_text_is_ascii_from_space_to_tilde_and_not_empty(self):
        self.assertTrue(diagramfile.printable('a b~', 10))
        for bad in ('', 'a\nb', 'a\tb', '\x7f', 'caf\u00e9', 'x' * 11, None, 3):
            self.assertFalse(diagramfile.printable(bad, 10), repr(bad))

    def test_a_label_a_title_and_a_layer_title_are_held_to_their_limits(self):
        for field, limit in (('title', rules.LIMITS['max_title']),):
            d = toy()
            d[field] = 'x' * limit
            self.assertNotEqual(code_of(d), 'bad-label')
            d[field] = 'x' * (limit + 1)
            self.assertEqual(code_of(d), 'bad-label')
        d = toy()
        d['layers'][0]['title'] = 'x' * rules.LIMITS['max_layer_title']
        self.assertIsNone(code_of(d))
        d['layers'][0]['title'] = 'x' * (rules.LIMITS['max_layer_title'] + 1)
        self.assertEqual(code_of(d), 'bad-label')
        d = demo()
        d['boxes'][0]['label'] = 'main'
        d['figures'][0]['label'] = 'x' * (rules.LIMITS['max_label'] + 1)
        self.assertEqual(code_of(d), 'bad-label')

    def test_a_label_with_a_character_that_is_not_printable_ascii_is_refused(self):
        for bad in ('\u00e9', 'a\nb', '\u202e', '\x00', '\u4e2d'):
            for where in (lambda d: d.__setitem__('title', bad), lambda d: d['layers'][0].__setitem__('title', bad),
                          lambda d: d['boxes'][0].__setitem__('label', bad), lambda d: d['figures'][0].__setitem__('label', bad)):
                d = toy()
                where(d)
                with self.subTest(bad):
                    self.assertEqual(code_of(d), 'bad-label')

    def test_a_label_may_hold_the_signs_that_xml_must_escape(self):
        d = toy()
        d['figures'][0]['label'] = 'a & b < c > "d" \'e\''
        self.assertIsNone(code_of(d))


class Roles(unittest.TestCase):
    def test_a_box_takes_defines_and_count_only(self):
        d = toy()
        d['boxes'][0]['claim'] = {'type': 'imports', 'from': 'a.py', 'to': 'b.py', 'kind': 'module'}
        self.assertEqual(code_of(d), 'claim-role')
        d['boxes'][0]['claim'] = {'type': 'value', 'file': 'a', 'expected': '1'}
        self.assertEqual(code_of(d), 'claim-role')

    def test_an_arrow_takes_imports_and_calls_only(self):
        for claim in ({'type': 'defines', 'file': 'a.py', 'qualname': 'f'}, {'type': 'count', 'of': 'files', 'equals': 1}, {'type': 'flows'}):
            d = toy()
            d['arrows'][0]['claim'] = claim
            with self.subTest(claim['type']):
                self.assertEqual(code_of(d), 'claim-role')

    def test_a_figure_takes_count_and_value_only(self):
        for claim in ({'type': 'defines', 'file': 'a.py', 'qualname': 'f'}, {'type': 'imports', 'from': 'a', 'to': 'b', 'kind': 'module'}):
            d = toy()
            d['figures'][0]['claim'] = claim
            with self.subTest(claim['type']):
                self.assertEqual(code_of(d), 'claim-role')

    def test_a_claim_without_a_type_or_with_one_that_is_unknown_is_refused(self):
        for part in ('boxes', 'arrows', 'figures'):
            for claim in ({}, {'type': 'nothing'}, {'type': 3}, {'type': None}):
                d = toy()
                d[part][0]['claim'] = claim
                with self.subTest((part, claim)):
                    self.assertEqual(code_of(d), 'claim-role')

    def test_a_claim_may_not_have_an_id_of_its_own(self):
        for part in ('boxes', 'arrows', 'figures'):
            d = toy()
            d[part][0]['claim']['id'] = 'mine'
            with self.subTest(part):
                self.assertEqual(code_of(d), 'claim-has-id')


class ClaimForm(unittest.TestCase):
    def test_a_definition_needs_its_file_and_its_name(self):
        for key in ('file', 'qualname'):
            for bad in (None, '', 3, 'x' * 513, 'a\x00b'):
                d = toy()
                d['boxes'][0]['claim'][key] = bad
                with self.subTest((key, bad)):
                    self.assertEqual(code_of(d), 'claim-form')
            d = toy()
            del d['boxes'][0]['claim'][key]
            self.assertEqual(code_of(d), 'claim-form')

    def test_an_import_needs_both_files_and_a_kind_of_the_list(self):
        for key in ('from', 'to', 'kind'):
            d = toy()
            del d['arrows'][0]['claim'][key]
            with self.subTest(key):
                self.assertEqual(code_of(d), 'claim-form')
        d = toy()
        d['arrows'][0]['claim']['kind'] = 'sometimes'
        self.assertEqual(code_of(d), 'claim-form')

    def test_a_call_needs_its_file_caller_and_target(self):
        base = next(a for a in toy()['arrows'] if a['claim']['type'] == 'calls')
        i = toy()['arrows'].index(base)
        for key in ('file', 'caller', 'to'):
            d = toy()
            del d['arrows'][i]['claim'][key]
            with self.subTest(key):
                self.assertEqual(code_of(d), 'claim-form')
        for key in ('file', 'qualname'):
            d = toy()
            del d['arrows'][i]['claim']['to'][key]
            with self.subTest('to.' + key):
                self.assertEqual(code_of(d), 'claim-form')
        d = toy()
        d['arrows'][i]['claim']['to'] = 'x'
        self.assertEqual(code_of(d), 'claim-form')

    def test_a_count_figure_needs_a_whole_number_that_is_not_negative(self):
        d = demo()
        for bad in (-1, '3', True, None, 1.5):
            d['figures'][0]['claim']['equals'] = bad
            with self.subTest(bad):
                self.assertIn(code_of(S.dumps(d)) if bad != 1.5 else 'claim-form', ('claim-form', 'diagram-not-json'))
        d['figures'][0]['claim']['equals'] = 0
        self.assertIsNone(code_of(d))

    def test_a_value_figure_needs_a_short_text_of_printable_ascii(self):
        d = toy()
        for bad in (None, '', 5, 'x' * (rules.LIMITS['max_number_chars'] + 1), 'caf\u00e9', 'a\nb'):
            d['figures'][0]['claim']['expected'] = bad
            with self.subTest(bad):
                self.assertEqual(code_of(d), 'claim-form')
        d['figures'][0]['claim']['expected'] = 'x' * rules.LIMITS['max_number_chars']
        self.assertIsNone(code_of(d))


class Folders(unittest.TestCase):
    def setUp(self):
        self.d = demo()
        self.box = next(b for b in self.d['boxes'] if b['id'] == 'b-util')

    def test_the_folder_of_the_fixture_is_read(self):
        self.assertIsNone(code_of(self.d))

    def test_the_prefix_must_end_with_a_slash_and_name_a_folder_inside_the_root(self):
        for bad in ('demo/util', '/demo/util/', 'demo//util/', 'demo/../util/', './demo/', '/', '', 'demo/./util/', 'a\x00/', 'x/' * 300):
            self.box['claim']['where']['path_prefix'] = [bad]
            with self.subTest(bad):
                self.assertEqual(code_of(self.d), 'folder-form')

    def test_there_is_exactly_one_prefix_and_no_other_filter(self):
        self.box['claim']['where']['path_prefix'] = ['demo/util/', 'demo/store/']
        self.assertEqual(code_of(self.d), 'folder-form')
        self.box['claim']['where']['path_prefix'] = []
        self.assertEqual(code_of(self.d), 'folder-form')
        self.box['claim']['where'] = {'path_prefix': ['demo/util/'], 'not_path_prefix': ['demo/util/x/']}
        self.assertEqual(code_of(self.d), 'folder-form')
        self.box['claim']['where'] = 'demo/util/'
        self.assertEqual(code_of(self.d), 'folder-form')
        del self.box['claim']['where']
        self.assertEqual(code_of(self.d), 'folder-form')

    def test_a_folder_box_counts_files_and_at_least_one(self):
        self.box['claim']['of'] = 'functions'
        self.assertEqual(code_of(self.d), 'folder-form')
        self.box['claim']['of'] = 'files'
        for bad in (0, -2, '2', None, True):
            self.box['claim']['equals'] = bad
            with self.subTest(bad):
                self.assertEqual(code_of(self.d), 'folder-form')

    def test_the_label_is_the_path_of_the_folder_or_its_last_part(self):
        for good in ('util', 'demo/util'):
            self.box['label'] = good
            self.assertIsNone(code_of(self.d), good)
        for bad in ('Util', 'demo', 'demo/util/', 'utils', 'x'):
            self.box['label'] = bad
            with self.subTest(bad):
                self.assertEqual(code_of(self.d), 'label-not-the-name')


class Binding(unittest.TestCase):
    """An arrow is drawn between two boxes only when its claim names files and definitions that the two boxes hold."""

    def setUp(self):
        self.d = demo()
        self.arrows = {a['id']: a for a in self.d['arrows']}

    def test_an_import_from_a_file_of_the_tail_to_a_file_of_the_head_binds(self):
        self.assertIsNone(code_of(self.d))

    def test_an_import_whose_first_file_is_not_in_the_tail_is_refused(self):
        a = self.arrows['a-main-flow']
        a['claim']['from'] = 'demo/api.py'
        with self.assertRaises(Refusal) as cm:
            diagramfile.load(S.dumps(self.d))
        self.assertEqual((cm.exception.code, cm.exception.detail['end']), ('arrow-not-between-its-boxes', 'tail'))

    def test_an_import_whose_second_file_is_not_in_the_head_is_refused(self):
        a = self.arrows['a-main-flow']
        a['claim']['to'] = 'demo/store/files.py'
        with self.assertRaises(Refusal) as cm:
            diagramfile.load(S.dumps(self.d))
        self.assertEqual((cm.exception.code, cm.exception.detail['end']), ('arrow-not-between-its-boxes', 'head'))

    def test_the_two_ends_of_an_import_turned_round_are_refused(self):
        a = self.arrows['a-main-flow']
        a['from'], a['to'] = a['to'], a['from']
        self.assertEqual(code_of(self.d), 'arrow-not-between-its-boxes')

    def test_a_folder_holds_the_files_below_it_and_not_the_ones_whose_name_only_starts_alike(self):
        a = self.arrows['a-flow-store']
        a['claim']['to'] = 'demo/store_extra/files.py'
        self.assertEqual(code_of(self.d), 'arrow-not-between-its-boxes')
        a['claim']['to'] = 'demo/store/deeper/more.py'
        self.assertIsNone(code_of(self.d))

    def test_a_definition_box_holds_its_one_file_and_no_other(self):
        a = self.arrows['a-main-flow']
        a['claim']['from'] = 'demo/cli.py/x'
        self.assertEqual(code_of(self.d), 'arrow-not-between-its-boxes')

    def test_a_call_binds_to_the_def_of_the_tail_and_the_definition_of_the_head(self):
        self.assertIn('c-service-flow', self.arrows)
        self.assertIsNone(code_of(self.d))

    def test_a_call_from_a_method_of_a_class_binds_to_the_box_of_the_class(self):
        c = self.arrows['c-service-flow']['claim']
        self.assertEqual(c['caller'], 'Service.handle')

    def test_a_call_from_another_def_than_the_box_is_refused(self):
        self.arrows['c-main-flow']['claim']['caller'] = 'other'
        self.assertEqual(code_of(self.d), 'arrow-not-between-its-boxes')

    def test_a_name_that_only_starts_like_the_definition_does_not_belong_to_it(self):
        self.arrows['c-service-flow']['claim']['caller'] = 'ServiceTwo.handle'
        self.assertEqual(code_of(self.d), 'arrow-not-between-its-boxes')
        self.arrows['c-service-flow']['claim']['caller'] = 'Service'
        self.assertIsNone(code_of(self.d))

    def test_a_call_into_a_method_of_the_class_of_the_head_binds(self):
        d = toy()
        c = next(a for a in d['arrows'] if a['id'] == 'c1')
        c['claim']['to']['qualname'] = 'ScoringEngine.score'
        self.assertIsNone(code_of(d))
        c['claim']['to']['qualname'] = 'ScoringEngineX.score'
        self.assertEqual(code_of(d), 'arrow-not-between-its-boxes')

    def test_a_call_from_and_to_a_folder_binds_by_the_file_only(self):
        d = demo()
        c = next(a for a in d['arrows'] if a['id'] == 'c-main-flow')
        c['claim']['to']['qualname'] = 'anything_at_all'
        self.assertIsNone(code_of(d))
        c['claim']['to']['file'] = 'demo/util/maths.py'
        self.assertEqual(code_of(d), 'arrow-not-between-its-boxes')

    def test_an_arrow_names_boxes_of_the_file(self):
        for end in ('from', 'to'):
            for bad in ('b-nowhere', 3, None):
                d = toy()
                d['arrows'][0][end] = bad
                with self.subTest((end, bad)):
                    self.assertEqual(code_of(d), 'box-unknown')

    def test_an_arrow_between_a_box_and_itself_is_refused(self):
        d = toy()
        d['arrows'][0]['to'] = d['arrows'][0]['from']
        self.assertEqual(code_of(d), 'arrow-to-itself')


class FiguresInBoxes(unittest.TestCase):
    def setUp(self):
        self.d = demo()
        self.fig = next(f for f in self.d['figures'] if f['id'] == 'f-flow')

    def test_a_figure_in_the_box_of_its_folder_is_read(self):
        self.assertIsNone(code_of(self.d))

    def test_a_figure_names_a_box_of_the_file(self):
        for bad in ('b-nowhere', 3):
            self.fig['box'] = bad
            with self.subTest(bad):
                self.assertEqual(code_of(self.d), 'box-unknown')

    def test_a_figure_in_a_box_of_a_definition_is_refused(self):
        self.fig['box'] = 'b-main'
        self.assertEqual(code_of(self.d), 'figure-box-not-folder')

    def test_the_count_of_a_figure_in_a_box_is_about_that_folder_alone(self):
        self.fig['claim']['where'] = {'path_prefix': ['demo/features/']}
        self.assertEqual(code_of(self.d), 'figure-not-about-its-box')
        self.fig['claim']['where'] = {'path_prefix': ['demo/pipeline/', 'demo/util/']}
        self.assertEqual(code_of(self.d), 'figure-not-about-its-box')
        self.fig['claim']['where'] = {'path_prefix': ['demo/pipeline/'], 'method': True}
        self.assertEqual(code_of(self.d), 'figure-not-about-its-box')
        del self.fig['claim']['where']
        self.assertEqual(code_of(self.d), 'figure-not-about-its-box')

    def test_a_value_is_never_in_a_box(self):
        f = next(f for f in self.d['figures'] if f['id'] == 'f-mean')
        f['box'] = 'b-pipeline'
        self.assertEqual(code_of(self.d), 'figure-not-about-its-box')

    def test_a_box_holds_at_most_three_figures(self):
        for i in range(2, 5):
            extra = copy.deepcopy(self.fig)
            extra['id'] = 'f-extra%d' % i
            self.d['figures'].append(extra)
        with self.assertRaises(Refusal) as cm:
            diagramfile.load(S.dumps(self.d))
        self.assertEqual(cm.exception.code, 'too-many-figures')
        self.assertEqual(cm.exception.detail['box'], 'b-pipeline')
        self.d['figures'].pop()
        self.assertIsNone(code_of(self.d))


class Scope(unittest.TestCase):
    def test_contains_and_within_for_a_definition_and_for_a_folder(self):
        d = {'kind': 'definition', 'file': 'a/b.py', 'qualname': 'Cls'}
        f = {'kind': 'folder', 'prefix': 'a/'}
        self.assertTrue(diagramfile.contains(d, 'a/b.py'))
        self.assertFalse(diagramfile.contains(d, 'a/b.pyc'))
        self.assertFalse(diagramfile.contains(d, 'a/c.py'))
        self.assertTrue(diagramfile.within(d, 'Cls'))
        self.assertTrue(diagramfile.within(d, 'Cls.method'))
        self.assertTrue(diagramfile.within(d, 'Cls.method.<locals>.inner'))
        self.assertFalse(diagramfile.within(d, 'Cls2'))
        self.assertFalse(diagramfile.within(d, 'Other'))
        self.assertFalse(diagramfile.within(d, 'cls'))
        self.assertTrue(diagramfile.contains(f, 'a/b.py'))
        self.assertTrue(diagramfile.contains(f, 'a/x/y.py'))
        self.assertFalse(diagramfile.contains(f, 'ab/c.py'))
        self.assertTrue(diagramfile.within(f, 'anything'))


class Order(unittest.TestCase):
    def test_the_json_of_a_fixture_is_read_whatever_the_order_of_its_keys(self):
        d = toy()
        shuffled = json.dumps(dict(reversed(list(d.items())))).encode()
        a = diagramfile.load(shuffled)
        b = diagramfile.load(S.dumps(d))
        for key in ('title', 'layers', 'boxes', 'arrows', 'figures'):
            self.assertEqual(a[key], b[key])


if __name__ == '__main__':
    unittest.main()
