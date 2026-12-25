"""The file that is written: well-formed, no script, no link, no request, whole numbers, a text alternative, provenance without date or platform,
and the same bytes as the stored files that the generator makes."""
import json
import os
import re
import unittest

from engine_diagram import build, rules, svg
from engine_diagram.report import canonical

from . import support as S

NAMES = ('toy', 'toy-reversed', 'demo', 'odd')


def text_of(name, theme=None):
    return S.make(name, theme=theme)['svg'].decode('ascii')


class Form(unittest.TestCase):
    def test_the_file_is_ascii_well_formed_xml_with_one_svg_element_and_ends_with_a_new_line(self):
        for name in NAMES:
            data = S.make(name)['svg']
            with self.subTest(name):
                data.decode('ascii')
                self.assertTrue(data.startswith(b'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" '))
                self.assertTrue(data.endswith(b'</svg>\n'))
                self.assertEqual(S.read_svg(data)['root'].tag, S.NS + 'svg')
                self.assertNotIn(b'\r', data)
                self.assertNotIn(b'\t', data)

    def test_the_file_holds_no_script_no_link_no_request_and_no_handler(self):
        words = [b'<script', b'href', b'src=', b'url(', b'@import', b'<image', b'<use', b'<foreignObject', b'<a ', b'<iframe', b'<embed', b'<object',
                 b'javascript:', b'data:', b'xlink', b'<!DOCTYPE', b'<!ENTITY', b'<animate', b'<set ', b'@font-face', b'font-face']
        for name in NAMES:
            data = S.make(name)['svg']
            low = data.lower()
            with self.subTest(name):
                for w in words:
                    self.assertNotIn(w.lower(), low, w)
                self.assertIsNone(re.search(rb'\son[a-z]+\s*=', low))

    def test_the_only_address_in_the_file_is_the_name_of_the_namespace(self):
        for name in NAMES:
            data = S.make(name)['svg'].decode('ascii')
            found = re.findall(r'(?:https?|ftp|file|mailto|//)[:/][^\s"<>]*', data)
            with self.subTest(name):
                self.assertEqual(found, ['http://www.w3.org/2000/svg'])

    def test_no_attribute_holds_a_number_with_a_point_or_an_exponent(self):
        for name in NAMES:
            root = S.read_svg(S.make(name)['svg'])['root']
            with self.subTest(name):
                for el in root.iter():
                    for key in ('x', 'y', 'width', 'height', 'd', 'points', 'textLength', 'rx', 'viewBox'):
                        v = el.get(key)
                        if v is not None:
                            self.assertIsNone(re.search(r'\d[.eE]\d|\d[eE]-?\d|\.\d', v), (key, v))

    def test_the_file_is_a_few_ten_kilobytes_at_most_for_the_fixtures(self):
        for name in NAMES:
            self.assertLess(len(S.make(name)['svg']), 40000, name)

    def test_the_root_names_its_title_and_its_text_alternative(self):
        for name in NAMES:
            s = S.read_svg(S.make(name)['svg'])
            root = s['root']
            with self.subTest(name):
                self.assertEqual(root.get('role'), 'img')
                self.assertEqual(root.get('aria-labelledby'), 't d')
                ids = {el.get('id'): el for el in root.iter() if el.get('id')}
                self.assertEqual(ids['t'].tag, S.NS + 'title')
                self.assertEqual(ids['d'].tag, S.NS + 'desc')
                self.assertEqual(s['title'], S.diagram(name)['title'])

    def test_the_text_alternative_names_every_layer_every_box_with_its_state_and_every_arrow(self):
        doc = S.diagram('demo')
        s = S.read_svg(S.make('demo')['svg'])
        desc = s['desc']
        for layer in doc['layers']:
            self.assertIn('Layer %s:' % layer['title'], desc)
        for label in ('main', 'Service', 'pipeline', 'features', 'scoring', 'store', 'util', 'validate'):
            self.assertIn('%s (verified)' % label, desc)
        self.assertIn('main -> pipeline: import at module scope, verified', desc)
        self.assertIn('Service -> pipeline: call, verified', desc)
        self.assertIn('scoring -> store: deferred import, verified', desc)
        self.assertIn('scoring -> pipeline: import for type checking only, verified', desc)
        self.assertIn('0.62 mean score of the stored rows', desc)
        self.assertTrue(desc.startswith('Diagram How the demo service works. 27 claims: 27 verified, 0 not checked.'))

    def test_the_text_alternative_says_not_checked_where_a_state_is_not_checked(self):
        desc = S.read_svg(S.make('odd')['svg'])['desc']
        self.assertIn('Twice (not-checked)', desc)
        self.assertIn('dynamic -> target: call, not-checked', desc)
        self.assertIn('rows in the table: not checked', desc)

    def test_every_box_and_arrow_has_a_title_that_says_what_it_is(self):
        s = S.read_svg(S.make('demo')['svg'])
        titles = {b['title'] for b in s['boxes']}
        self.assertIn('main: definition main in demo/cli.py, verified', titles)
        self.assertIn('util: folder demo/util/, verified', titles)
        for a in s['arrows']:
            self.assertTrue(a['title'].endswith(', verified'))


class Escapes(unittest.TestCase):
    def doc(self, label):
        d = S.diagram('toy')
        d['title'] = label
        d['figures'][0]['label'] = label
        return d

    def test_a_title_and_a_label_with_signs_that_xml_escapes_come_out_as_the_same_text_again(self):
        label = 'a & b < c > d "e" \'f\' &amp; &lt;'
        r = S.make('toy', self.doc(label))
        s = S.read_svg(r['svg'])
        self.assertEqual(s['title'], label)
        self.assertIn(label, [f['text']['text'] for f in s['figures']][0])
        self.assertIn('a &amp; b &lt; c &gt; d "e"', r['svg'].decode('ascii'))

    def test_a_label_that_looks_like_markup_does_not_make_an_element(self):
        label = '</text><script>x</script>'
        r = S.make('toy', self.doc(label))
        self.assertNotIn(b'<script', r['svg'].lower())
        self.assertEqual(S.read_svg(r['svg'])['title'], label)

    def test_esc_escapes_three_signs_and_leaves_the_rest(self):
        self.assertEqual(svg.esc('&<>"\''), '&amp;&lt;&gt;"\'')
        self.assertEqual(svg.esc('&amp;'), '&amp;amp;')
        self.assertEqual(svg.esc(''), '')

    def test_plain_makes_text_from_a_claim_printable_and_short(self):
        self.assertEqual(svg.plain('a\u00e9b'), 'a?b')
        self.assertEqual(svg.plain('x' * 100, 10), 'xxxxxxx...')
        self.assertEqual(svg.plain('abc', 3), 'abc')
        self.assertEqual(svg.plain('\n\t'), '??')


class Metadata(unittest.TestCase):
    def meta(self, name, theme=None):
        return json.loads(S.read_svg(S.make(name, theme=theme)['svg'])['metadata'])

    def test_the_metadata_is_the_canonical_json_of_the_provenance(self):
        data = S.make('demo')['svg']
        m = S.read_svg(data)['metadata']
        self.assertEqual(m.encode('ascii'), canonical(json.loads(m)))

    def test_it_holds_the_tool_and_its_version_the_hashes_and_the_parameters(self):
        m = self.meta('demo')
        self.assertEqual((m['tool'], m['tool_version']), ('engine-diagram', rules.VERSION))
        self.assertEqual(m['diagram_sha256'], S.sha(S.file_bytes(S.diagram_path('demo'))))
        self.assertEqual(m['rules_sha256'], S.stored_rules_hash())
        self.assertEqual(m['parameters'], {'theme': 'auto'})
        self.assertEqual(m['verdict'], 'verified')
        self.assertEqual(m['summary'], {'claims': 27, 'verified': 27, 'not_checked': 0, 'false': 0})
        self.assertEqual(m['repository']['input_sha256'], S.make('demo')['ledger']['provenance']['repository']['input_sha256'])
        self.assertEqual(m['ledger']['tool_version'], rules.LEDGER_VERSION)
        self.assertEqual([n['id'] for n in m['not_checked']], ['n1', 'n2', 'n3', 'n4'])

    def test_the_theme_is_a_parameter_and_changes_the_hash_of_the_file(self):
        self.assertEqual(self.meta('toy', 'light')['parameters'], {'theme': 'light'})
        self.assertEqual(self.meta('toy', 'dark')['parameters'], {'theme': 'dark'})
        self.assertNotEqual(text_of('toy', 'light'), text_of('toy', 'dark'))

    def test_it_holds_no_date_no_platform_no_host_and_no_path(self):
        m = json.dumps(self.meta('demo'))
        for word in ('date', 'time', 'platform', 'machine', 'hostname', 'user', 'system', 'python', 'darwin', 'linux', 'windows', '/Volumes', '/Users', '/home'):
            self.assertNotIn(word, m.lower() if word.islower() else m, word)
        self.assertIsNone(re.search(r'20\d\d-\d\d-\d\d', m))

    def test_the_input_hash_of_the_folder_is_in_it_and_the_folder_path_is_not(self):
        data = S.make('demo')['svg'].decode('ascii')
        self.assertNotIn(S.DEMO, data)
        self.assertNotIn(os.path.basename(S.DEMO) + '/', data)
        self.assertIn(S.make('demo')['ledger']['provenance']['repository']['input_sha256'], data)


class Themes(unittest.TestCase):
    def test_auto_holds_one_media_query_for_the_dark_scheme_and_light_and_dark_hold_none(self):
        self.assertEqual(text_of('toy', 'auto').count('@media (prefers-color-scheme:dark)'), 1)
        self.assertNotIn('@media', text_of('toy', 'light'))
        self.assertNotIn('@media', text_of('toy', 'dark'))

    def test_the_default_theme_is_auto(self):
        self.assertEqual(text_of('toy'), text_of('toy', 'auto'))

    def test_light_and_dark_differ_only_in_the_style_and_the_metadata(self):
        def rest(t):
            return re.sub(r'<style>.*?</style>|<metadata>.*?</metadata>', '', t, flags=re.S)
        self.assertEqual(rest(text_of('toy', 'light')), rest(text_of('toy', 'dark')))
        self.assertEqual(rest(text_of('toy', 'light')), rest(text_of('toy', 'auto')))

    def test_every_colour_in_the_file_is_a_colour_of_the_palette(self):
        allowed = set()
        for scheme in rules.PALETTE.values():
            for v in scheme.values():
                allowed.update(v if isinstance(v, list) else [v])
        for theme in ('auto', 'light', 'dark'):
            used = set(re.findall(r'#[0-9a-fA-F]{3,8}\b', text_of('toy', theme)))
            self.assertTrue(used <= allowed, (theme, used - allowed))

    def test_no_colour_stands_in_the_drawing_outside_the_style(self):
        t = text_of('demo')
        body = re.sub(r'<style>.*?</style>', '', t, flags=re.S)
        self.assertIsNone(re.search(r'#[0-9a-fA-F]{6}\b', re.sub(r'<metadata>.*?</metadata>', '', body, flags=re.S)))

    def test_a_theme_that_is_not_one_of_the_three_is_refused(self):
        from engine_diagram.errors import Refusal
        for bad in ('Light', 'blue', '', 'AUTO'):
            with self.assertRaises(Refusal) as cm:
                build.build(S.file_bytes(S.diagram_path('toy')), S.TOY, bad)
            self.assertEqual(cm.exception.code, 'bad-option')


class Stored(unittest.TestCase):
    """The files that the generator stores are the files that the tool makes now."""

    def test_the_stored_drawings_are_the_drawings_that_the_tool_makes(self):
        for n in sorted(os.listdir(S.GOLDEN)):
            if not n.endswith('.svg'):
                continue
            name, theme, _ = n.split('.')
            with self.subTest(n):
                self.assertEqual(S.file_bytes(os.path.join(S.GOLDEN, n)), S.make(name, theme=theme)['svg'])

    def test_the_stored_ledgers_are_the_ledgers_that_the_tool_makes(self):
        for name in ('toy', 'odd'):
            with self.subTest(name):
                self.assertEqual(S.file_bytes(os.path.join(S.GOLDEN, name + '.ledger.json')), canonical(S.make(name)['ledger']) + b'\n')

    def test_the_stored_hash_of_the_rules_is_the_hash_that_the_tool_makes(self):
        from engine_diagram import report
        self.assertEqual(S.stored_rules_hash(), report.rules_sha256())


if __name__ == '__main__':
    unittest.main()
