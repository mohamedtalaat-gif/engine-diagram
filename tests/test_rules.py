"""The rules: the list of refusal codes is closed, each code is raised somewhere and tried by a test, the hash of the rules moves with every
number that decides a drawing, and the quantity is defined."""
import copy
import os
import re
import unittest

from engine_diagram import report, rules
from engine_diagram.errors import Refusal

from . import support as S

PACKAGE = os.path.join(os.path.dirname(S.HERE), 'engine_diagram')


def package_text():
    out = {}
    for n in sorted(os.listdir(PACKAGE)):
        if n.endswith('.py') and n != 'rules.py':
            out[n] = S.file_bytes(os.path.join(PACKAGE, n)).decode('utf-8')
    return out


def source_of_the_tests():
    out = {}
    for n in sorted(os.listdir(S.HERE)):
        if n.startswith('test_') and n.endswith('.py') and n != 'test_rules.py':
            out[n] = S.file_bytes(os.path.join(S.HERE, n)).decode('utf-8')
    return out


class Codes(unittest.TestCase):
    def test_a_code_that_is_not_in_the_list_cannot_be_raised(self):
        for bad in ('nothing', '', 'Overlap', 'overlap '):
            with self.assertRaises(ValueError):
                Refusal(bad)

    def test_a_refusal_holds_its_code_and_the_values_found(self):
        e = Refusal('bad-id', field='x', problem='y')
        self.assertEqual((e.code, e.detail), ('bad-id', {'field': 'x', 'problem': 'y'}))
        self.assertEqual(str(e), 'bad-id')
        self.assertIsInstance(e, Exception)

    def test_every_code_has_a_sentence_and_the_sentences_differ(self):
        self.assertEqual(len(rules.CODES), 38)
        for code, words in rules.CODES.items():
            self.assertIsInstance(words, str)
            self.assertGreaterEqual(len(words), 20, code)
            self.assertNotIn('\n', words)
            self.assertFalse(words.endswith('.'), code)
        self.assertEqual(len(set(rules.CODES.values())), len(rules.CODES))

    def test_every_code_is_written_in_lower_case_with_hyphens(self):
        for code in rules.CODES:
            self.assertIsNotNone(re.fullmatch(r'[a-z]+(-[a-z]+)*', code), code)

    def test_every_code_of_the_list_is_raised_somewhere_in_the_package(self):
        src = '\n'.join(package_text().values())
        for code in rules.CODES:
            self.assertIn("'%s'" % code, src, code)

    def test_every_code_that_the_package_raises_is_in_the_list(self):
        src = '\n'.join(package_text().values())
        used = set(re.findall(r"Refusal\('([a-z-]+)'", src)) | set(re.findall(r"_fail\('([a-z-]+)'", src))
        self.assertTrue(used <= set(rules.CODES), used - set(rules.CODES))
        self.assertGreater(len(used), 25)

    def test_every_code_is_tried_by_a_test_that_names_it(self):
        text = '\n'.join(source_of_the_tests().values())
        for code in rules.CODES:
            self.assertIn("'%s'" % code, text, code)

    def test_the_text_that_the_command_line_prints_for_a_code_is_the_sentence_of_the_list(self):
        w = S.Work()
        try:
            path = w.write('d.json', b'{')
            code, text, err = S.run(['check', path, '--root', S.TOY])
            self.assertIn(rules.CODES['diagram-not-json'], err)
        finally:
            w.close()

    def test_the_not_checked_list_has_four_items_with_the_ids_n1_to_n4(self):
        self.assertEqual([n['id'] for n in rules.NOT_CHECKED], ['n1', 'n2', 'n3', 'n4'])
        for n in rules.NOT_CHECKED:
            self.assertTrue(n['status'].startswith('not checked'), n)

    def test_every_drawing_carries_the_not_checked_list_in_its_metadata(self):
        import json
        for name in ('toy', 'odd'):
            meta = json.loads(S.read_svg(S.make(name)['svg'])['metadata'])
            self.assertEqual(meta['not_checked'], rules.NOT_CHECKED)


class Hash(unittest.TestCase):
    def test_the_hash_is_the_hash_of_the_canonical_description_and_is_stored(self):
        self.assertEqual(report.rules_sha256(), S.stored_rules_hash())
        self.assertEqual(report.rules_sha256(), S.sha(report.canonical(report.rules_description())))

    def test_every_number_of_the_layout_moves_the_hash(self):
        original = rules.LAYOUT
        base = report.rules_sha256()
        try:
            for key, value in original.items():
                rules.LAYOUT = dict(original)
                rules.LAYOUT[key] = value + 1 if isinstance(value, int) else value + 'x'
                with self.subTest(key):
                    self.assertNotEqual(report.rules_sha256(), base)
        finally:
            rules.LAYOUT = original
        self.assertEqual(report.rules_sha256(), base)

    def test_every_limit_moves_the_hash(self):
        original = rules.LIMITS
        base = report.rules_sha256()
        try:
            for key, value in original.items():
                rules.LIMITS = dict(original)
                rules.LIMITS[key] = value + 1
                with self.subTest(key):
                    self.assertNotEqual(report.rules_sha256(), base)
        finally:
            rules.LIMITS = original

    def test_every_colour_moves_the_hash(self):
        original = rules.PALETTE
        base = report.rules_sha256()
        try:
            for scheme in ('light', 'dark'):
                for key, value in original[scheme].items():
                    rules.PALETTE = copy.deepcopy(original)
                    if isinstance(value, list):
                        rules.PALETTE[scheme][key][0] = '#000001'
                    else:
                        rules.PALETTE[scheme][key] = '#000001'
                    with self.subTest((scheme, key)):
                        self.assertNotEqual(report.rules_sha256(), base)
        finally:
            rules.PALETTE = original

    def test_a_change_of_a_sentence_of_a_code_or_of_the_not_checked_list_moves_the_hash(self):
        base = report.rules_sha256()
        key = next(iter(rules.CODES))
        old = rules.CODES[key]
        try:
            rules.CODES[key] = old + '.'
            self.assertNotEqual(report.rules_sha256(), base)
        finally:
            rules.CODES[key] = old
        old = rules.NOT_CHECKED[0]['status']
        try:
            rules.NOT_CHECKED[0]['status'] = old + '.'
            self.assertNotEqual(report.rules_sha256(), base)
        finally:
            rules.NOT_CHECKED[0]['status'] = old
        self.assertEqual(report.rules_sha256(), base)

    def test_a_change_of_the_rules_changes_the_drawing_and_the_hash_in_it(self):
        original = rules.LAYOUT
        a = S.make('toy')['svg']
        try:
            rules.LAYOUT = dict(original, item_gap=original['item_gap'] + 2)
            from engine_diagram import layout, svg
            layout.L = rules.LAYOUT
            svg.L = rules.LAYOUT
            b = S.make('toy')['svg']
        finally:
            rules.LAYOUT = original
            from engine_diagram import layout, svg
            layout.L = original
            svg.L = original
        self.assertNotEqual(a, b)
        self.assertEqual(S.make('toy')['svg'], a)

    def test_the_description_holds_nothing_that_depends_on_the_machine(self):
        text = report.canonical(report.rules_description()).decode('ascii')
        for word in ('/Users', '/Volumes', '/home', 'darwin', 'linux', 'Windows'):
            self.assertNotIn(word, text)

    def test_the_canonical_form_has_sorted_keys_no_spaces_and_only_ascii(self):
        self.assertEqual(report.canonical({'b': 1, 'a': [1, 2], 'c': '\u00e9'}), b'{"a":[1,2],"b":1,"c":"\\u00e9"}')


class Quantity(unittest.TestCase):
    def test_the_quantity_is_defined_for_each_thing_that_is_drawn(self):
        for key in ('diagram', 'box', 'arrow', 'figure', 'layer', 'state', 'layout', 'text', 'contrast', 'overlap', 'verdict', 'provenance'):
            self.assertIn(key, rules.QUANTITY)
            self.assertGreater(len(rules.QUANTITY[key]), 30, key)

    def test_the_version_is_1_0_0_and_the_ledger_it_was_written_against_is_1_0_1(self):
        self.assertEqual((rules.VERSION, rules.LEDGER_VERSION), ('1.0.0', '1.0.1'))
        self.assertEqual(rules.TOOL, 'engine-diagram')
        self.assertEqual(rules.DIAGRAM_FORMAT, 'engine-diagram/1')

    def test_the_version_in_the_package_the_command_line_and_the_drawing_is_one(self):
        import engine_diagram
        code, text, err = S.run(['--version'])
        self.assertEqual(text.strip(), 'engine-diagram ' + rules.VERSION)
        self.assertEqual(engine_diagram.__version__, rules.VERSION)
        self.assertIn('engine-diagram %s |' % rules.VERSION, S.make('toy')['svg'].decode('ascii'))

    def test_the_styles_and_the_roles_are_closed_lists_that_the_package_uses(self):
        self.assertEqual(set(rules.IMPORT_STYLE), {'module', 'conditional', 'deferred', 'type-only'})
        self.assertEqual(set(rules.IMPORT_STYLE.values()) | {'call', 'not-checked'}, set(rules.STYLES))
        self.assertEqual(set(rules.ROLE_TYPES), {'box', 'arrow', 'figure'})
        self.assertEqual(rules.RESULTS, ('verified', 'false', 'not-checked'))
        self.assertEqual(rules.VERDICTS, ('verified', 'incomplete', 'failed'))
        self.assertEqual(rules.THEMES, ('auto', 'light', 'dark'))

    def test_the_dashes_of_the_styles_are_different_for_every_style_that_has_one(self):
        dashes = [v['dash'] for v in rules.STYLES.values() if v['dash']]
        self.assertEqual(len(dashes), len(set(dashes)))

    def test_the_glyph_width_and_the_line_height_are_whole_pixels(self):
        for key in ('char_width', 'line_height', 'font_size', 'margin', 'item_gap', 'lane_width'):
            self.assertIsInstance(rules.LAYOUT[key], int)

    def test_the_package_holds_no_floating_point_number_that_reaches_the_file(self):
        src = package_text()['svg.py']
        self.assertIsNone(re.search(r"%\.\d*f|%e|float\(", src))
        self.assertIsNone(re.search(r"%\.\d*f|%e|float\(", package_text()['layout.py']))


class Design(unittest.TestCase):
    """The numbers of the design, written here once more as plain numbers. A change of one of them is a change of the design, and it is made here, in the
    README and in the rules together, so that no number moves by a slip."""

    def test_the_limits_are_the_numbers_of_the_design(self):
        self.assertEqual(rules.LIMITS, {
            'max_diagram_bytes': 2000000, 'max_depth': 32, 'max_layers': 20, 'max_boxes': 200, 'max_arrows': 1000, 'max_figures': 100,
            'max_figures_per_box': 3, 'max_id': 80, 'max_label': 40, 'max_layer_title': 24, 'max_title': 100, 'max_canvas': 20000, 'max_number_chars': 30})

    def test_the_sizes_of_the_layout_are_the_numbers_of_the_design(self):
        self.assertEqual(rules.LAYOUT, {
            'font_size': 13, 'char_width': 8, 'line_height': 16, 'margin': 24, 'box_pad_x': 12, 'box_pad_y': 8, 'box_min_width': 80, 'port_pitch': 16,
            'item_gap': 28, 'lane_width': 24, 'band_pad_y': 14, 'gap_y': 64, 'arc_base': 22, 'arc_step': 12, 'arc_depth_cap': 8, 'arc_bump': 26,
            'arc_room': 16, 'arrow_length': 9, 'arrow_half': 4, 'chevron_half': 5, 'pill_pad_x': 6, 'pill_height': 18, 'figure_pad_x': 10,
            'figure_height': 24, 'figure_gap': 12, 'legend_sample': 36, 'legend_gap': 8, 'legend_entry_gap': 24, 'min_canvas_width': 640,
            'title_col_pad': 12, 'pill_text': 'not checked', 'gap_growth': 24, 'gap_tries': 3})

    def test_the_sizes_that_the_quantity_states_are_the_sizes_of_the_layout(self):
        text = rules.QUANTITY['layout']
        L = rules.LAYOUT
        for fragment in ('a gap of %d px between two items' % L['item_gap'], 'a monospace font of %d px at %d px a character' % (L['font_size'], L['char_width']),
                         'arrows over the same number of boxes are %d px higher' % L['arc_bump'], 'every gap between two rows is made %d px higher' % L['gap_growth'],
                         'up to three times'):
            self.assertIn(fragment, text)
        self.assertEqual(L['gap_tries'], 3)

    def test_the_contrast_that_is_needed_the_tints_and_the_roles_are_the_numbers_of_the_design(self):
        self.assertEqual((rules.MIN_TEXT_CONTRAST, rules.MIN_GRAPHIC_CONTRAST, rules.TINTS), (4.5, 3.0, 6))
        self.assertEqual(rules.ROLE_TYPES, {'box': ('defines', 'count'), 'arrow': ('imports', 'calls'), 'figure': ('count', 'value')})
        self.assertEqual(rules.DEFAULTS, {'theme': 'auto'})
        self.assertEqual((rules.DIAGRAM_FORMAT, rules.CLAIMS_FORMAT), ('engine-diagram/1', 'claims-ledger/1'))

    def test_the_styles_of_the_lines_are_the_ones_of_the_design(self):
        self.assertEqual({k: (v['dash'], v['color'], v['head']) for k, v in rules.STYLES.items()}, {
            'import-module': ('', 'import', 'triangle'), 'import-conditional': ('6 4', 'import', 'triangle'), 'import-deferred': ('2 4', 'import', 'triangle'),
            'import-type-only': ('1 4', 'import', 'triangle'), 'call': ('', 'call', 'chevron'), 'not-checked': ('3 3', 'unchecked', 'same')})
        self.assertEqual(rules.IMPORT_STYLE, {'module': 'import-module', 'conditional': 'import-conditional', 'deferred': 'import-deferred', 'type-only': 'import-type-only'})

    def test_the_four_things_that_are_not_checked_are_the_four_of_the_design(self):
        self.assertEqual([n['id'] for n in rules.NOT_CHECKED], ['n1', 'n2', 'n3', 'n4'])
        self.assertEqual([n['item'] for n in rules.NOT_CHECKED], ['which layer a box belongs to', 'that every arrow is drawn', 'how a viewer draws the file',
                                                                   'everything that claims-ledger and code-facts do not check'])


if __name__ == '__main__':
    unittest.main()
