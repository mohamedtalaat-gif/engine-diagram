"""The edges of the rules: a number that is exactly the limit, a byte that is just printable, a refusal that must say where it stands, and the
places where one module hands a decision to another. Each test holds one edge that the larger tests pass over."""
import copy
import io
import json
import os
import unittest
from fractions import Fraction
from unittest import mock

from engine_diagram import build, check, cli, colors, diagramfile, draft, report, rules, svg, verify
from engine_diagram.errors import Refusal

from . import support as S


def refusal(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except Refusal as e:
        return e
    return None


def toy():
    return copy.deepcopy(S.diagram('toy'))


def demo():
    return copy.deepcopy(S.diagram('demo'))


def only_boxes():
    """The toy diagram without its arrows and figures, so that a box can be changed without an arrow that no longer fits it."""
    d = toy()
    d.pop('arrows', None)
    d.pop('figures', None)
    return d


class Reading(unittest.TestCase):
    def test_a_character_is_printable_from_the_space_to_the_tilde_and_not_beyond_either_end(self):
        for code, wanted in ((0x1f, False), (0x20, True), (0x7e, True), (0x7f, False), (0x80, False), (0xe9, False)):
            with self.subTest(hex(code)):
                self.assertEqual(diagramfile.printable('a' + chr(code) + 'b', 10), wanted)

    def test_a_text_is_printable_at_the_longest_length_and_not_beyond_it_and_never_empty_or_not_text(self):
        self.assertTrue(diagramfile.printable('a' * 10, 10))
        self.assertFalse(diagramfile.printable('a' * 11, 10))
        self.assertFalse(diagramfile.printable('', 10))
        self.assertFalse(diagramfile.printable(7, 10))
        self.assertFalse(diagramfile.printable(None, 10))

    def test_an_integer_of_the_longest_length_is_read_and_one_digit_more_is_refused(self):
        n = rules.LIMITS['max_number_chars']
        self.assertEqual(diagramfile.parse(b'{"x":' + b'1' * n + b'}'), {'x': int('1' * n)})
        e = refusal(diagramfile.parse, b'{"x":' + b'1' * (n + 1) + b'}')
        self.assertEqual(e.code, 'diagram-not-json')

    def test_a_byte_order_mark_is_refused_for_what_it_is(self):
        e = refusal(diagramfile.parse, b'\xef\xbb\xbf{}')
        self.assertEqual((e.code, e.detail['problem']), ('diagram-not-json', 'starts with a byte order mark'))

    def test_bytes_that_are_not_utf8_are_refused_for_what_they_are_and_are_not_read_in_another_coding(self):
        e = refusal(diagramfile.parse, b'{"x":"caf\xe9"}')
        self.assertEqual((e.code, e.detail['problem']), ('diagram-not-json', 'not UTF-8'))

    def test_a_file_that_is_too_deep_for_the_reader_is_called_too_deep_and_not_called_not_json(self):
        e = refusal(diagramfile.parse, b'[' * 200000 + b']' * 200000)
        self.assertEqual(e.code, 'diagram-too-deep')

    def test_a_list_where_an_object_is_needed_is_refused_as_not_an_object_at_the_top_and_in_a_box(self):
        e = refusal(diagramfile.load, b'[]')
        self.assertEqual((e.code, e.detail['field'], e.detail['problem']), ('diagram-format', 'diagram', 'not an object'))
        d = toy()
        d['boxes'][0] = []
        e = refusal(diagramfile.load, S.dumps(d))
        self.assertEqual((e.code, e.detail['field'], e.detail['problem']), ('diagram-format', 'boxes[0]', 'not an object'))

    def test_a_folder_is_read_with_a_prefix_of_512_characters_and_refused_with_513(self):
        def with_prefix(prefix):
            d = only_boxes()
            name = prefix[:-1].rsplit('/', 1)[-1]
            d['boxes'][0] = {'id': d['boxes'][0]['id'], 'layer': d['boxes'][0]['layer'], 'label': name,
                             'claim': {'type': 'count', 'of': 'files', 'equals': 1, 'where': {'path_prefix': [prefix]}}}
            return refusal(diagramfile.load, S.dumps(d))
        part = 'a' * 10 + '/'
        longest = part * 46 + 'bbbbb/'
        self.assertEqual(len(longest), 512)
        self.assertIsNone(with_prefix(longest))
        e = with_prefix(part * 46 + 'bbbbbb/')
        self.assertEqual(e.code, 'folder-form')

    def test_a_folder_that_starts_with_a_slash_is_refused(self):
        d = only_boxes()
        d['boxes'][0] = {'id': d['boxes'][0]['id'], 'layer': d['boxes'][0]['layer'], 'label': 'x',
                         'claim': {'type': 'count', 'of': 'files', 'equals': 1, 'where': {'path_prefix': ['/x/']}}}
        self.assertEqual(refusal(diagramfile.load, S.dumps(d)).code, 'folder-form')
        d['boxes'][0]['claim']['where']['path_prefix'] = ['x/']
        self.assertIsNone(refusal(diagramfile.load, S.dumps(d)))

    def test_a_call_without_the_name_of_the_callee_is_refused_at_the_place_where_the_name_belongs(self):
        d = demo()
        index = [i for i, a in enumerate(d['arrows']) if a['id'] == 'c-main-flow'][0]
        del d['arrows'][index]['claim']['to']['qualname']
        e = refusal(diagramfile.load, S.dumps(d))
        self.assertEqual((e.code, e.detail['field']), ('claim-form', 'arrows[%d].claim.to.qualname' % index))

    def test_a_layer_without_a_box_is_refused_even_when_a_later_layer_has_one(self):
        d = toy()
        d['layers'].insert(0, {'id': 'l-empty', 'title': 'Empty'})
        e = refusal(diagramfile.load, S.dumps(d))
        self.assertEqual((e.code, e.detail['layer']), ('layer-empty', 'l-empty'))

    def test_a_figure_of_a_value_cannot_stand_in_a_folder_box_even_when_its_claim_names_the_folder(self):
        d = demo()
        box = [b for b in d['boxes'] if b['id'] == 'b-pipeline'][0]
        d['figures'].append({'id': 'f-value-in-box', 'label': 'value', 'box': 'b-pipeline',
                             'claim': {'type': 'value', 'expected': '1', 'where': box['claim']['where']}})
        e = refusal(diagramfile.load, S.dumps(d))
        self.assertEqual(e.code, 'figure-not-about-its-box')

    def test_a_count_is_written_as_its_digits_only(self):
        d = demo()
        for f in d['figures']:
            if f['id'] == 'f-flow':
                f['claim']['equals'] = 1234567
        m = diagramfile.load(S.dumps(d))
        self.assertEqual({f['id']: f['number'] for f in m['figures']}['f-flow'], '1234567')

    def test_a_value_is_written_as_the_text_that_the_claim_expects_with_its_spaces(self):
        d = demo()
        for f in d['figures']:
            if f['id'] == 'f-mean':
                f['claim']['expected'] = ' 0.62 '
        m = diagramfile.load(S.dumps(d))
        self.assertEqual({f['id']: f['number'] for f in m['figures']}['f-mean'], ' 0.62 ')


class Handing(unittest.TestCase):
    """What one module hands to another, held at the place where it is handed."""

    def test_the_hash_of_the_rules_holds_the_definitions_of_the_quantity(self):
        before = report.rules_sha256()
        self.assertEqual(report.rules_description()['quantity'], rules.QUANTITY)
        with mock.patch.dict(rules.QUANTITY, {'diagram': rules.QUANTITY['diagram'] + ' x'}):
            self.assertNotEqual(report.rules_sha256(), before)
        self.assertEqual(report.rules_sha256(), before)

    def test_the_claims_file_has_no_analysis_when_the_diagram_file_has_none_and_has_it_when_it_has(self):
        d = toy()
        d.pop('analysis', None)
        m = diagramfile.load(S.dumps(d))
        self.assertIsNone(m['analysis'])
        self.assertEqual(sorted(json.loads(verify.claims_document(m))), ['claims', 'format', 'repository'])
        d['analysis'] = S.diagram('toy')['analysis']
        m = diagramfile.load(S.dumps(d))
        self.assertEqual(json.loads(verify.claims_document(m))['analysis'], d['analysis'])

    def test_a_refusal_of_the_ledger_keeps_its_code_and_what_it_found(self):
        raw = S.file_bytes(S.diagram_path('toy'))
        e = refusal(build.build, raw, S.TOY, None, 5)
        self.assertEqual((e.code, e.detail['ledger_code']), ('ledger-refused', 'bad-option'))
        self.assertEqual(e.detail['ledger_detail']['option'], 'max_data_bytes')
        e = refusal(build.build, raw, '/nonexistent-folder-for-the-test')
        self.assertEqual((e.code, e.detail['ledger_code']), ('ledger-refused', 'root-missing'))

    def test_the_palette_is_checked_before_a_drawing_is_made_and_the_drawing_before_it_is_returned(self):
        raw = S.file_bytes(S.diagram_path('toy'))
        with mock.patch.object(colors, 'check_palette', side_effect=Refusal('contrast', scheme='light', pair='p', ratio=1, needed=2)):
            self.assertEqual(refusal(build.build, raw, S.TOY).code, 'contrast')
        with mock.patch.object(check, 'check_drawing', side_effect=Refusal('overlap', problem='x')):
            self.assertEqual(refusal(build.build, raw, S.TOY).code, 'overlap')

    def test_a_palette_with_a_ratio_exactly_at_the_limit_passes_and_one_hair_under_it_does_not(self):
        with mock.patch.object(colors, 'pairs', return_value=[('x', '#000000', '#ffffff', 21.0)]):
            colors.check_palette()
        with mock.patch.object(colors, 'pairs', return_value=[('x', '#000000', '#ffffff', 21.0000001)]):
            self.assertEqual(refusal(colors.check_palette).code, 'contrast')

    def test_the_switch_of_the_transfer_curve_is_between_two_values_that_no_eight_bit_channel_reaches(self):
        # 0.03928 and 0.03929 give the same curve for every channel value, so a change of the last digit cannot show in any contrast
        for v in range(256):
            c = Fraction(v, 255)
            self.assertEqual(c <= Fraction(3928, 100000), c <= Fraction(3929, 100000), v)

    def test_a_path_that_is_not_a_file_is_not_read_whether_it_is_a_folder_a_device_or_missing(self):
        for path in (S.TOY, os.devnull, os.path.join(S.TOY, 'nothing-here')):
            with self.subTest(path):
                e = refusal(build.read_diagram_file, path)
                self.assertEqual((e.code, e.detail['problem']), ('diagram-unreadable', 'not a file'))

    def test_the_file_is_written_by_way_of_a_temporary_file_in_the_folder_of_the_output(self):
        w = S.Work()
        try:
            seen = []
            real = build.tempfile.mkstemp

            def spy(*args, **kw):
                seen.append(kw.get('dir'))
                return real(*args, **kw)
            with mock.patch.object(build.tempfile, 'mkstemp', side_effect=spy):
                build.write_file(w.path('out.svg'), b'x')
            self.assertEqual([os.path.realpath(p) for p in seen], [os.path.realpath(w.dir)])
            self.assertEqual(os.listdir(w.dir), ['out.svg'])
        finally:
            w.close()

    def test_a_text_that_is_not_ascii_never_reaches_the_file_and_the_writer_stops(self):
        r = S.make('toy')
        model = diagramfile.load(S.file_bytes(S.diagram_path('toy')))
        from engine_diagram import layout
        states = {e['id']: e['result'] for e in r['ledger']['claims']}
        drawing = layout.build(model, states, ['x'])
        drawing['title']['text'] = 'caf\u00e9'
        with self.assertRaises(UnicodeEncodeError):
            svg.render(drawing, model, states, {'a': 1}, 'auto', 'x')

    def test_a_character_beyond_the_tilde_is_written_as_a_question_mark_and_so_is_every_control_character(self):
        self.assertEqual(svg.plain('a\x7fb\x1fc\x00d\u00e9e'), 'a?b?c?d?e')
        self.assertEqual(svg.plain('a ~'), 'a ~')
        self.assertEqual(svg.plain('x' * 90, 80), 'x' * 77 + '...')
        self.assertEqual(svg.plain('x' * 80, 80), 'x' * 80)


class Wording(unittest.TestCase):
    def test_a_count_of_one_is_written_in_the_singular_and_every_other_in_the_plural_and_a_plural_that_is_given_is_used(self):
        self.assertEqual([report.count(n, 'claim') for n in (0, 1, 2)], ['0 claims', '1 claim', '2 claims'])
        self.assertEqual([report.count(n, 'box', 'boxes') for n in (0, 1, 2)], ['0 boxes', '1 box', '2 boxes'])

    def test_a_word_that_starts_with_a_vowel_has_an_and_the_others_have_a(self):
        self.assertEqual([report.article(w) for w in ('arrow', 'box', 'figure', 'item', 'olive', 'umbrella')], ['an', 'a', 'a', 'an', 'an', 'an'])

    def test_the_text_of_a_run_with_one_of_each_says_one_box_one_claim_and_an_arrow(self):
        r = {'verdict': 'failed', 'layers': 1, 'boxes': 1, 'arrows': 1, 'figures': 1, 'svg': None,
             'items': [{'id': 'a', 'role': 'arrow', 'type': 'imports', 'result': 'false', 'reason': 'edge-missing'},
                       {'id': 'b', 'role': 'box', 'type': 'defines', 'result': 'not-checked', 'reason': 'definition-hidden'}],
             'summary': {'claims': 1, 'verified': 0, 'false': 1, 'not_checked': 0}, 'ledger': {'provenance': {'claims_sha256': 'c' * 64}}}
        out = io.StringIO()
        cli._text('d.json', r, out, False)
        lines = out.getvalue().splitlines()
        self.assertEqual(lines[1:3], ['  1 layer, 1 box, 1 arrow, 1 figure', '  1 claim: 0 verified, 1 false, 0 not checked'])
        self.assertIn('  false: a (imports of an arrow): edge-missing', lines)
        self.assertIn('  not checked: b (defines of a box): definition-hidden', lines)

    def test_the_footer_and_the_text_alternative_say_one_claim_for_one(self):
        self.assertEqual(report.count(1, 'claim'), '1 claim')
        raw = S.file_bytes(S.diagram_path('toy'))
        r = build.build(raw, S.TOY)
        self.assertIn('%d claims' % r['summary']['claims'], r['svg'].decode('ascii'))


class Commands(unittest.TestCase):
    def test_a_stop_of_the_parser_with_a_status_is_a_wrong_command_and_one_without_is_not(self):
        for status, wanted in ((0, 0), (None, 0), (2, 2), (1, 2)):
            with mock.patch.object(cli._Parser, 'parse_args', side_effect=SystemExit(status)):
                out, err = io.StringIO(), io.StringIO()
                with self.subTest(status):
                    self.assertEqual(cli.main(['x'], stdout=out, stderr=err), wanted)

    def test_a_call_arrow_with_one_of_the_two_names_is_refused_whichever_is_missing(self):
        base = ['draft', 'arrow', S.TOY, 'calls', 'run.py', 'toy/scoring.py', '--id', 'a', '--from-box', 'x', '--to-box', 'y']
        for extra in (['--caller', 'main'], ['--callee', 'ScoringEngine']):
            code, text, err = S.run(base + extra)
            with self.subTest(extra):
                self.assertEqual((code, text), (2, ''))
                self.assertIn('--caller and --callee', err)

    def test_the_options_of_the_facts_reach_the_draft_from_the_command_line(self):
        code, plain, err = S.run(['draft', 'repository', S.DEMO])
        self.assertEqual(code, 0, err)
        code, cut, err = S.run(['draft', 'repository', S.DEMO, '--exclude', 'demo/util/*'])
        self.assertEqual(code, 0, err)
        self.assertNotEqual(json.loads(plain)['repository']['input_sha256'], json.loads(cut)['repository']['input_sha256'])
        self.assertEqual(json.loads(cut)['analysis']['exclude'], ['demo/util/*'])
        code, text, err = S.run(['draft', 'repository', S.DEMO, '--max-bytes', '5'])
        self.assertEqual(code, 2)
        self.assertIn('max_bytes', err)

    def test_a_refusal_is_printed_with_what_was_found_in_the_order_of_the_names(self):
        err = io.StringIO()
        cli._refused('d.json', Refusal('overlap', problem='p', item='i', id='x'), err)
        lines = err.getvalue().splitlines()
        self.assertEqual(lines[1:], ['  id: x', '  item: i', '  problem: p'])

    def test_the_list_of_what_is_not_checked_shows_twenty_and_says_how_many_more_only_when_there_are_more(self):
        def result(n):
            items = [{'id': 'i%d' % k, 'role': 'box', 'type': 'defines', 'result': 'not-checked', 'reason': 'r'} for k in range(n)]
            return {'verdict': 'incomplete', 'layers': 1, 'boxes': n, 'arrows': 0, 'figures': 0, 'items': items, 'svg': None,
                    'summary': {'claims': n, 'verified': 0, 'false': 0, 'not_checked': n},
                    'ledger': {'provenance': {'claims_sha256': 'c' * 64}}}
        for n, more in ((cli.SHOWN, None), (cli.SHOWN + 1, '  not checked: 1 more')):
            out = io.StringIO()
            cli._text('d.json', result(n), out, False)
            lines = out.getvalue().splitlines()
            with self.subTest(n):
                self.assertEqual(len([ln for ln in lines if ln.startswith('  not checked: i')]), cli.SHOWN)
                self.assertEqual('  not checked: 1 more' in lines, more is not None)
                self.assertFalse(any(ln.endswith(' more') for ln in lines) and more is None)


class Drafts(unittest.TestCase):
    def test_a_call_that_the_ledger_cannot_decide_is_not_drafted(self):
        e = refusal(draft.arrow, S.ODD, 'c', 'b-dynamic', 'b-target', 'calls', 'odd/dynamic.py', 'odd/dynamic.py', 'dynamic', 'target')
        self.assertEqual((e.code, e.detail['kind'], e.detail['reason']), ('draft-edge-missing', 'calls', 'open-calls'))

    def test_a_folder_whose_count_the_ledger_cannot_decide_is_not_drafted(self):
        w = S.Work(S.TOY)
        try:
            with open(os.path.join(w.root, 'toy', 'big.py'), 'w') as f:
                f.write('x = 1\n# ' + 'y' * 2000 + '\n')
            e = refusal(draft.folder, w.root, 'x', 'l', 'toy/', None, None, None, 1000)
            self.assertEqual((e.code, e.detail['ledger_code']), ('draft-refused', 'scope-incomplete'))
            item = draft.folder(w.root, 'x', 'l', 'toy/')
            self.assertEqual(item['claim']['equals'], 7)
        finally:
            w.close()


if __name__ == '__main__':
    unittest.main()
