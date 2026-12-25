"""The contrast of the colours. The numbers that the tool computes with fractions are compared with the formulas of WCAG 2.1 written again
in the support module with floating point, and every pair that the stylesheet puts on top of each other is in the list that is checked."""
import copy
import re
import unittest

from engine_diagram import colors, rules
from engine_diagram.errors import Refusal

from . import support as S


class Arithmetic(unittest.TestCase):
    def test_black_on_white_is_21_and_a_colour_on_itself_is_1(self):
        self.assertAlmostEqual(colors.contrast('#000000', '#ffffff'), 21.0, places=9)
        self.assertAlmostEqual(colors.contrast('#ffffff', '#000000'), 21.0, places=9)
        self.assertAlmostEqual(colors.contrast('#123456', '#123456'), 1.0, places=12)

    def test_the_known_ratio_of_767676_on_white_is_4_54(self):
        self.assertAlmostEqual(colors.contrast('#767676', '#ffffff'), 4.54, places=2)
        self.assertGreaterEqual(colors.contrast('#767676', '#ffffff'), 4.5)
        self.assertLess(colors.contrast('#777777', '#ffffff'), 4.5)

    def test_the_two_ways_of_computing_agree_on_every_pair_of_the_palette(self):
        for scheme in ('light', 'dark'):
            for name, fg, bg, needed in colors.pairs(scheme):
                self.assertAlmostEqual(colors.contrast(fg, bg), S.wcag_contrast(fg, bg), places=6, msg=name)

    def test_the_two_ways_agree_on_a_grid_of_colours(self):
        grid = [0, 1, 7, 13, 40, 99, 128, 200, 254, 255]
        for r in grid:
            for g in (0, 77, 255):
                for b in (0, 91, 255):
                    c = '#%02x%02x%02x' % (r, g, b)
                    self.assertAlmostEqual(colors.contrast(c, '#808080'), S.wcag_contrast(c, '#808080'), places=6)

    def test_the_ratio_does_not_depend_on_which_colour_is_first(self):
        self.assertEqual(colors.contrast('#0969da', '#ddf4ff'), colors.contrast('#ddf4ff', '#0969da'))

    def test_a_threshold_on_the_edge_is_decided_without_rounding(self):
        # #767676 on white is 4.5448 and #777777 is 4.4781: the first passes 4.5 and the second does not
        self.assertTrue(colors.contrast('#767676', '#ffffff') >= 4.5 > colors.contrast('#777777', '#ffffff'))

    def test_a_colour_that_is_not_written_as_six_hex_digits_is_not_read(self):
        for bad in ('fff', '#fff', '#ggg000', 'white', '', None, '#1234567', 7):
            with self.assertRaises((ValueError, TypeError)):
                colors.channels(bad)

    def test_channels_reads_the_three_numbers(self):
        self.assertEqual(colors.channels('#0a141e'), (10, 20, 30))


class Palette(unittest.TestCase):
    def test_every_pair_of_both_schemes_reaches_the_contrast_that_it_needs(self):
        for scheme in ('light', 'dark'):
            for name, fg, bg, needed in colors.pairs(scheme):
                self.assertGreaterEqual(S.wcag_contrast(fg, bg), needed, (scheme, name))

    def test_the_limits_are_the_ones_of_wcag_for_text_and_for_graphics(self):
        self.assertEqual(rules.MIN_TEXT_CONTRAST, 4.5)
        self.assertEqual(rules.MIN_GRAPHIC_CONTRAST, 3.0)

    def test_text_pairs_need_the_text_limit_and_line_pairs_the_graphic_limit(self):
        for scheme in ('light', 'dark'):
            for name, fg, bg, needed in colors.pairs(scheme):
                if 'line' in name or 'outline' in name:
                    self.assertEqual(needed, 3.0, name)
                else:
                    self.assertEqual(needed, 4.5, name)

    def test_check_palette_passes_for_the_palette_of_the_tool(self):
        colors.check_palette()

    def test_a_palette_with_one_pair_below_its_limit_is_refused_whichever_pair_it_is(self):
        original = rules.PALETTE
        try:
            for scheme in ('light', 'dark'):
                for key in ('text', 'muted', 'band_text', 'import', 'call', 'unchecked', 'pill_text', 'figure_text', 'figure_stroke'):
                    rules.PALETTE = copy.deepcopy(original)
                    rules.PALETTE[scheme][key] = rules.PALETTE[scheme]['bg']
                    with self.subTest((scheme, key)):
                        with self.assertRaises(Refusal) as cm:
                            colors.check_palette()
                        self.assertEqual(cm.exception.code, 'contrast')
                        self.assertEqual(cm.exception.detail['scheme'], scheme)
                for i in range(rules.TINTS):
                    for key in ('tint_text', 'tint_stroke'):
                        rules.PALETTE = copy.deepcopy(original)
                        rules.PALETTE[scheme][key][i] = rules.PALETTE[scheme]['tint_fill'][i]
                        with self.subTest((scheme, key, i)):
                            with self.assertRaises(Refusal):
                                colors.check_palette()
        finally:
            rules.PALETTE = original

    def test_a_pair_just_at_the_limit_passes_and_just_below_it_is_refused(self):
        original = rules.PALETTE
        try:
            rules.PALETTE = copy.deepcopy(original)
            rules.PALETTE['light']['bg'] = '#ffffff'
            rules.PALETTE['light']['muted'] = '#767676'
            colors.check_palette()
            rules.PALETTE['light']['muted'] = '#777777'
            with self.assertRaises(Refusal):
                colors.check_palette()
        finally:
            rules.PALETTE = original

    def test_the_two_schemes_have_the_same_keys_and_six_tints_each(self):
        self.assertEqual(set(rules.PALETTE['light']), set(rules.PALETTE['dark']))
        for scheme in rules.PALETTE.values():
            for key in ('tint_fill', 'tint_stroke', 'tint_text'):
                self.assertEqual(len(scheme[key]), rules.TINTS)

    def test_every_colour_is_written_as_six_lowercase_hex_digits(self):
        for scheme in rules.PALETTE.values():
            for v in scheme.values():
                for c in (v if isinstance(v, list) else [v]):
                    self.assertIsNotNone(re.fullmatch(r'#[0-9a-f]{6}', c), c)

    def test_text_on_the_page_is_far_above_the_limit_in_both_schemes(self):
        for scheme in ('light', 'dark'):
            p = rules.PALETTE[scheme]
            self.assertGreater(S.wcag_contrast(p['text'], p['bg']), 12)


class Covered(unittest.TestCase):
    """Every colour that the stylesheet puts as a text colour or a line colour on a background is in the pairs that are checked."""

    def pairs(self, scheme):
        return {(fg, bg) for _, fg, bg, _ in colors.pairs(scheme)}

    def test_each_text_rule_of_the_stylesheet_has_its_pair(self):
        for scheme in ('light', 'dark'):
            p = rules.PALETTE[scheme]
            have = self.pairs(scheme)
            wanted = [(p['text'], p['bg']), (p['muted'], p['bg']), (p['band_text'], p['band_a']), (p['band_text'], p['band_b']),
                      (p['pill_text'], p['pill_fill']), (p['figure_text'], p['figure_fill'])]
            wanted += [(p['tint_text'][i], p['tint_fill'][i]) for i in range(rules.TINTS)]
            for pair in wanted:
                self.assertIn(pair, have, (scheme, pair))

    def test_each_line_colour_has_a_pair_on_the_page_and_on_both_bands(self):
        for scheme in ('light', 'dark'):
            p = rules.PALETTE[scheme]
            have = self.pairs(scheme)
            for k in ('import', 'call', 'unchecked'):
                for bg in ('bg', 'band_a', 'band_b'):
                    self.assertIn((p[k], p[bg]), have, (scheme, k, bg))
            for i in range(rules.TINTS):
                self.assertIn((p['tint_stroke'][i], p['band_a']), have)
                self.assertIn((p['tint_stroke'][i], p['band_b']), have)
                self.assertIn((p['tint_stroke'][i], p['tint_fill'][i]), have)

    def test_the_stylesheet_gives_text_inside_a_box_the_text_colour_of_its_tint(self):
        css = S.read_svg(S.make('toy')['svg'])['style']
        for i in range(rules.TINTS):
            self.assertIn('.t%d rect{fill:var(--tf%d);stroke:var(--ts%d)}.t%d text{fill:var(--tt%d)}' % (i, i, i, i, i), css)

    def test_the_stylesheet_of_each_scheme_defines_every_variable_that_a_rule_uses(self):
        for theme in ('light', 'dark', 'auto'):
            css = S.read_svg(S.make('toy', theme=theme)['svg'])['style']
            used = set(re.findall(r'var\(--([a-z0-9-]+)\)', css))
            defined = set(re.findall(r'--([a-z0-9-]+):', css))
            self.assertTrue(used <= defined, (theme, used - defined))


if __name__ == '__main__':
    unittest.main()
