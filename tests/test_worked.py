"""Worked examples: small drawings whose every number is worked out here by hand from the numbers of the design, and the drawing is held to
them. The larger tests hold the rules (nothing overlaps, every line starts and ends on a box); these hold the places, so that a space that is
one pixel narrower, a row that is ordered the other way or a bend that is made off the middle of its gap is a failure too."""
import unittest
from unittest import mock
from fractions import Fraction

from engine_diagram import check, layout, rules, svg
from engine_diagram.errors import Refusal

from . import support as S


def box(i, layer, label, qualname=None):
    return {'id': 'b%d' % i, 'role': 'box', 'layer': layer, 'label': label, 'kind': 'definition', 'file': 'a.py', 'qualname': qualname or label,
            'claim': {'type': 'defines'}}


def arrow(k, a, b, style='import-module', claim=None, ident=None):
    return {'id': ident or 'a%d' % k, 'role': 'arrow', 'from': a, 'to': b, 'style': style,
            'claim': claim or {'type': 'imports', 'kind': 'module'}}


def figure(k, label, number, box_id=None):
    return {'id': 'f%d' % k, 'role': 'figure', 'label': label, 'number': number, 'box': box_id, 'claim': {'type': 'count'}}


def model(layers, boxes, arrows=(), figures=(), title='T'):
    return {'title': title, 'layers': [{'id': 'l%d' % i, 'title': t} for i, t in enumerate(layers)], 'boxes': list(boxes), 'arrows': list(arrows),
            'figures': list(figures)}


def verified(m):
    return {i['id']: 'verified' for k in ('boxes', 'arrows', 'figures') for i in m[k]}


def drawn(m, states=None, footer=('foot',)):
    states = states or verified(m)
    return layout.build(m, states, list(footer)), states


class TwoLayers(unittest.TestCase):
    """Two layers, one box in each, one arrow down. Worked out from the design:
    the first band starts 24 below the title line (margin 24, line 16, so the line ends at 40), a band is 14 + row + 14 high, the gap between
    two bands is 64, the legend stands 32 below the last band, the footer 24 below the legend line, and the canvas ends 24 below the footer."""

    def setUp(self):
        self.m = model(['Top', 'Bottom'], [box(0, 0, 'alpha'), box(1, 1, 'beta')], [arrow(0, 'b0', 'b1')])
        self.d, self.states = drawn(self.m)

    def test_the_canvas_is_the_least_width_and_ends_a_margin_below_the_footer(self):
        # footer 320 = legend line 280 + 16 + 24; end 320 + 16 + 24 = 360
        self.assertEqual((self.d['width'], self.d['height']), (640, 360))

    def test_the_bands_are_a_gap_apart_and_each_is_a_row_of_a_box_and_two_paddings_high(self):
        self.assertEqual([(b['y'], b['h']) for b in self.d['bands']], [(64, 60), (188, 60)])
        self.assertEqual([b['title_y'] for b in self.d['bands']], [86, 210])

    def test_the_bands_take_the_tints_in_turn_and_the_shades_in_turn(self):
        self.assertEqual([(b['tint'], b['shade']) for b in self.d['bands']], [(0, 0), (1, 1)])

    def test_a_box_stands_on_the_axis_of_the_canvas_after_the_column_of_the_titles(self):
        # title column 8 * 6 + 12 = 60, origin 24 + 60 + (640 - 48 - 60 - 80) / 2 = 310
        self.assertEqual([(b['x'], b['y'], b['w'], b['h']) for b in self.d['boxes']], [(310, 78, 80, 32), (310, 202, 80, 32)])
        self.assertEqual([b['lines'] for b in self.d['boxes']], [[{'text': 'alpha', 'x': 330, 'y': 86}], [{'text': 'beta', 'x': 334, 'y': 210}]])

    def test_the_arrow_leaves_the_bottom_of_its_box_bends_in_the_middle_of_the_gap_and_ends_a_head_above_the_tip(self):
        a = self.d['arrows'][0]
        # bottom of the band at 124, top of the next at 188, the middle at 156; the tip is the top of the lower box, 202, the line ends 9 above
        self.assertEqual(a['d'], 'M350 110 V124 C350 156 350 156 350 188 V193')
        self.assertEqual(a['head'], {'x': 350, 'y': 202, 'dir': 'down'})
        self.assertIsNone(a['pill'])

    def test_the_legend_has_one_entry_per_line_style_used_and_stands_below_the_bands(self):
        self.assertEqual(self.d['legend'], [{'kind': 'line', 'style': 'import-module', 'text': 'import at module scope', 'width': 220,
                                             'x': 24, 'y': 280, 'text_x': 68, 'text_y': 280}])
        self.assertEqual(self.d['footer'], [{'text': 'foot', 'x': 24, 'y': 320}])

    def test_an_arrow_that_points_up_ends_at_the_bottom_of_the_upper_box_with_its_line_in_front_of_the_head(self):
        m = model(['Top', 'Bottom'], [box(0, 0, 'alpha'), box(1, 1, 'beta')], [arrow(0, 'b1', 'b0')])
        d, _ = drawn(m)
        a = d['arrows'][0]
        self.assertEqual(a['d'], 'M350 119 V124 C350 156 350 156 350 188 V202')
        self.assertEqual(a['head'], {'x': 350, 'y': 110, 'dir': 'up'})

    def test_the_svg_of_the_drawing_has_every_head_on_the_tip_with_the_shape_of_its_kind(self):
        data = svg.render(self.d, self.m, self.states, {'a': 1}, 'auto', 'x')
        s = S.read_svg(data)
        self.assertEqual(s['arrows'][0]['head'], '350,202 346,193 354,193')
        self.assertEqual(S.problems(data), [])


class OneRow(unittest.TestCase):
    """One row of three boxes with three arrows over the row: a box of two lines (a figure in it), a box that is not checked, an arrow that is
    a call and is not checked, and an import that is conditional. Every number below was worked out by hand."""

    def setUp(self):
        self.m = model(['Only'], [box(0, 0, 'ab'), box(1, 0, 'cd'), box(2, 0, 'ef')],
                       [arrow(0, 'b0', 'b1'), arrow(1, 'b0', 'b2', 'call', {'type': 'calls'}),
                        arrow(2, 'b2', 'b1', 'import-conditional', {'type': 'imports', 'kind': 'conditional'})],
                       [figure(0, 'files', '7', 'b0')])
        self.states = dict(verified(self.m), b1='not-checked', a1='not-checked')
        self.d = layout.build(self.m, self.states, ['foot'])
        self.by = {b['id']: b for b in self.d['boxes']}
        self.arrows = {a['id']: a for a in self.d['arrows']}

    def test_the_boxes_have_the_width_of_their_longest_line_and_the_height_of_their_lines(self):
        # 'not checked' is 88 wide and 24 of padding make 112; the others take the least width, 80; two lines are 16 + 32 high
        self.assertEqual([(b['x'], b['w'], b['h']) for b in self.d['boxes']], [(164, 80, 48), (272, 112, 48), (412, 80, 32)])

    def test_a_box_is_centred_in_the_height_of_its_row_and_its_lines_are_a_line_apart(self):
        self.assertEqual([b['y'] for b in self.d['boxes']], [115, 115, 123])
        self.assertEqual(self.by['b0']['lines'], [{'text': 'ab', 'x': 196, 'y': 123}, {'text': '7 files', 'x': 176, 'y': 139}])
        self.assertEqual(self.by['b1']['lines'], [{'text': 'cd', 'x': 320, 'y': 123}, {'text': 'not checked', 'x': 284, 'y': 139}])

    def test_the_band_starts_below_the_room_that_the_highest_arc_and_its_label_need(self):
        # the highest arc is 48 high: (3 * 48 + 3) // 4 = 36, half a label 9 and the room 16 make 61
        self.assertEqual([(b['y'], b['h']) for b in self.d['bands']], [(101, 76)])

    def test_the_arcs_over_the_row_are_as_high_as_the_boxes_they_pass_and_the_rank_among_those_of_the_same_depth_make_them(self):
        # a0 passes no box: 22. a1 passes one: 22 + 12 = 34. a2 passes none and is the second of its depth: 22 + 26 = 48
        self.assertEqual(self.arrows['a0']['d'], 'M190 115 V101 C190 79 309 79 309 101 V106')
        self.assertEqual(self.arrows['a1']['d'], 'M217 115 V101 C217 67 438 67 438 101 V114')
        self.assertEqual(self.arrows['a2']['d'], 'M346 106 V101 C346 53 465 53 465 101 V123')

    def test_the_head_stands_on_the_box_that_the_arrow_goes_to_whichever_side_it_is_on(self):
        self.assertEqual(self.arrows['a0']['head'], {'x': 309, 'y': 115, 'dir': 'down'})
        self.assertEqual(self.arrows['a1']['head'], {'x': 438, 'y': 123, 'dir': 'down'})
        self.assertEqual(self.arrows['a2']['head'], {'x': 346, 'y': 115, 'dir': 'down'})

    def test_the_label_of_an_arrow_that_is_not_checked_stands_at_the_middle_of_its_first_bend_when_it_is_free(self):
        self.assertEqual(self.arrows['a1']['pill'], {'x': 278, 'y': 67, 'w': 100, 'h': 18, 'text_x': 284, 'text_y': 68})
        self.assertIsNone(self.arrows['a0']['pill'])
        self.assertEqual((self.arrows['a1']['style'], self.arrows['a0']['style'], self.arrows['a2']['style']),
                         ('not-checked', 'import-module', 'import-conditional'))

    def test_the_legend_is_in_the_order_of_the_styles_and_goes_on_to_a_new_row_when_an_entry_does_not_fit(self):
        got = [(e['kind'], e['style'], e['x'], e['y']) for e in self.d['legend']]
        self.assertEqual(got, [('line', 'import-module', 24, 209), ('line', 'import-conditional', 268, 209), ('line', 'not-checked', 480, 209),
                               ('box', 'not-checked', 24, 233)])

    def test_the_footer_stands_a_row_of_the_legend_and_a_space_below_it_and_the_canvas_a_margin_below_that(self):
        self.assertEqual(self.d['footer'], [{'text': 'foot', 'x': 24, 'y': 273}])
        self.assertEqual((self.d['width'], self.d['height']), (640, 313))

    def test_the_whole_is_free_of_faults_for_the_reader_of_the_tests(self):
        data = svg.render(self.d, self.m, self.states, {'a': 1}, 'auto', 'x')
        self.assertEqual(S.problems(data), [])
        check.check_drawing(self.d)


class Legend(unittest.TestCase):
    def test_an_entry_that_fits_the_row_exactly_stays_in_it(self):
        # the title makes the canvas 48 + 688 wide; the four entries (220, 188, 76, 132) and three gaps of 24 are 688 wide
        styles = (('import-module', {'type': 'imports', 'kind': 'module'}), ('import-conditional', {'type': 'imports', 'kind': 'conditional'}),
                  ('call', {'type': 'calls'}), ('not-checked', {'type': 'calls'}))
        m = model(['A'], [box(i, 0, 'box%d' % i) for i in range(5)],
                  [arrow(k, 'b%d' % k, 'b%d' % (k + 1), s, c) for k, (s, c) in enumerate(styles)], title='t' * 86)
        states = dict(verified(m), a3='not-checked')
        d = layout.build(m, states, ['foot'])
        self.assertEqual(d['width'], 736)
        self.assertEqual(len({e['y'] for e in d['legend']}), 1)
        self.assertEqual([e['x'] for e in d['legend']], [24, 268, 480, 580])
        self.assertEqual(d['legend'][-1]['x'] + d['legend'][-1]['width'], 24 + 688)

    def test_the_legend_lists_a_style_once_however_many_lines_use_it(self):
        m = model(['A'], [box(i, 0, 'box%d' % i) for i in range(4)], [arrow(k, 'b%d' % k, 'b%d' % (k + 1)) for k in range(3)])
        d, _ = drawn(m)
        self.assertEqual([e['style'] for e in d['legend']], ['import-module'])

    def test_a_drawing_without_arrows_and_with_every_box_checked_has_no_legend_and_its_footer_follows_the_bands(self):
        m = model(['A'], [box(0, 0, 'x')])
        d, _ = drawn(m)
        self.assertEqual(d['legend'], [])
        self.assertEqual(d['footer'][0]['y'], d['bands'][-1]['y'] + d['bands'][-1]['h'] + 32)


class Limits(unittest.TestCase):
    def test_a_canvas_as_wide_as_the_limit_is_drawn_and_one_title_character_more_is_refused_with_the_size_of_the_first_try(self):
        # the width is the title (8 a character) and two margins: 2494 characters make 20000
        two = [box(0, 0, 'x'), box(1, 1, 'y')]
        d, _ = drawn(model(['A', 'B'], two, [arrow(0, 'b0', 'b1')], title='t' * 2494))
        self.assertEqual(d['width'], rules.LIMITS['max_canvas'])
        with self.assertRaises(Refusal) as cm:
            drawn(model(['A', 'B'], two, [arrow(0, 'b0', 'b1')], title='t' * 2495))
        self.assertEqual(cm.exception.code, 'canvas-too-large')
        self.assertEqual((cm.exception.detail['width'], cm.exception.detail['height']), (20008, 360))

    def test_a_canvas_as_high_as_the_limit_is_drawn_and_one_line_more_is_refused(self):
        # two bands end at 248, the footer starts 32 below at 280, and a margin of 24 follows the last of its 16 px lines: 304 + 16 * 1231 = 20000
        two = [box(0, 0, 'x'), box(1, 1, 'y')]
        d, _ = drawn(model(['A', 'B'], two), footer=['w'] * 1231)
        self.assertEqual(d['height'], rules.LIMITS['max_canvas'])
        with self.assertRaises(Refusal) as cm:
            drawn(model(['A', 'B'], two), footer=['w'] * 1232)
        self.assertEqual(cm.exception.code, 'canvas-too-large')
        self.assertEqual(cm.exception.detail['height'], 20016)


class Lanes(unittest.TestCase):
    """An arrow over a row between its two boxes passes through a lane that is put at the place nearest to the straight line between the boxes."""

    def test_a_lane_is_put_between_two_boxes_when_that_is_nearest_to_the_straight_line(self):
        # Top: one box. Mid: two boxes of 80 and a gap of 28; the middle of the gap is the axis. Bottom: one box under the first.
        # The row of Mid holds 80, a lane of 24 and 80 with a gap of 28 each side: 240 wide. Origin 24 + 36 + (640 - 48 - 36 - 240) / 2 = 218.
        # Top and Bottom are 80 wide in 240: left 80, so x 298 and a middle of 338, which is the middle of the lane, 218 + 108 + 12.
        m = model(['Top', 'Mid', 'Bot'], [box(0, 0, 'u'), box(1, 1, 'p'), box(2, 1, 'q'), box(3, 2, 'v')], [arrow(0, 'b0', 'b3')])
        d, _ = drawn(m)
        by = {b['id']: b for b in d['boxes']}
        self.assertEqual((by['b1']['x'], by['b2']['x']), (218, 378))
        # bands: 64..124, 188..248, 312..372; the bends are in the middle of the two gaps, at 156 and 280; the line leaves the lane at the foot of the band
        self.assertEqual(d['arrows'][0]['d'], 'M338 110 V124 C338 156 338 156 338 188 V248 V248 C338 280 338 280 338 312 V317')

    def test_a_lane_that_is_as_near_at_the_left_as_at_the_right_is_put_at_the_left(self):
        # Mid has one box under the axis; the lane at its left and at its right are both 54 from the line. The row is 24 + 28 + 80 = 132 wide,
        # the origin is 24 + 36 + (640 - 48 - 36 - 132) / 2 = 272, the lane stands at 272 + 12 = 284 and the box at 272 + 52 = 324.
        m = model(['Top', 'Mid', 'Bot'], [box(0, 0, 'u'), box(1, 1, 'p'), box(2, 2, 'v')], [arrow(0, 'b0', 'b2')])
        d, _ = drawn(m)
        by = {b['id']: b for b in d['boxes']}
        self.assertEqual(by['b1']['x'], 324)
        self.assertEqual(d['arrows'][0]['d'], 'M338 110 V124 C338 156 284 156 284 188 V248 V248 C284 280 338 280 338 312 V317')

    def test_a_lane_that_is_nearest_at_the_right_end_of_a_row_is_put_after_the_last_box(self):
        # the boxes of Top and Bot are wide enough to put the straight line right of the only box of Mid; the lane is then at its right
        m = model(['Top', 'Mid', 'Bot'], [box(0, 0, 'x' * 30), box(1, 0, 'y'), box(2, 1, 'p'), box(3, 2, 'z' * 30), box(4, 2, 'w')],
                  [arrow(0, 'b1', 'b4')])
        d, _ = drawn(m)
        by = {b['id']: b for b in d['boxes']}
        lane_x = int(d['arrows'][0]['d'].split()[5])
        self.assertGreater(lane_x, by['b2']['x'] + by['b2']['w'])
        self.assertEqual(lane_x - (by['b2']['x'] + by['b2']['w']), 28 + 12)

    def test_a_lane_that_is_nearest_before_the_first_box_of_a_row_is_put_there(self):
        m = model(['Top', 'Mid', 'Bot'], [box(0, 0, 'y'), box(1, 0, 'x' * 30), box(2, 1, 'p'), box(3, 2, 'w'), box(4, 2, 'z' * 30)],
                  [arrow(0, 'b0', 'b3')])
        d, _ = drawn(m)
        by = {b['id']: b for b in d['boxes']}
        lane_x = int(d['arrows'][0]['d'].split()[5])
        self.assertLess(lane_x, by['b2']['x'])
        self.assertEqual(by['b2']['x'] - lane_x, 28 + 12)

    def test_two_arrows_over_the_same_row_are_given_their_lanes_in_the_order_of_their_ids_and_not_the_order_of_the_file(self):
        boxes = [box(0, 0, 'u'), box(1, 1, 'p'), box(2, 1, 'q'), box(3, 2, 'v')]
        first = model(['Top', 'Mid', 'Bot'], boxes, [arrow(0, 'b0', 'b3', ident='x1'), arrow(1, 'b0', 'b3', ident='x2')])
        second = model(['Top', 'Mid', 'Bot'], boxes, [arrow(1, 'b0', 'b3', ident='x2'), arrow(0, 'b0', 'b3', ident='x1')])
        a, _ = drawn(first)
        b, _ = drawn(second)
        by_id = lambda d: {x['id']: x['d'] for x in d['arrows']}  # noqa: E731
        self.assertEqual(by_id(a), by_id(b))

    def test_the_entries_below_a_box_are_in_the_order_of_the_first_stretch_of_each_arrow_which_is_a_lane_where_there_is_one(self):
        # b0 sends an arrow to b3 over a lane and one to b1 at the left; the lane is at the axis, b1 is left of it, so the arrow to b1 leaves first
        m = model(['Top', 'Mid', 'Bot'], [box(0, 0, 'u'), box(1, 1, 'p'), box(2, 1, 'q'), box(3, 2, 'v')],
                  [arrow(0, 'b0', 'b3', ident='a'), arrow(1, 'b0', 'b1', ident='b')])
        d, _ = drawn(m)
        starts = {x['id']: int(x['d'].split()[0][1:]) for x in d['arrows']}
        self.assertLess(starts['b'], starts['a'])
        # the same with the arrow to b2 at the right of the lane
        m = model(['Top', 'Mid', 'Bot'], [box(0, 0, 'u'), box(1, 1, 'p'), box(2, 1, 'q'), box(3, 2, 'v')],
                  [arrow(0, 'b0', 'b3', ident='b'), arrow(1, 'b0', 'b2', ident='a')])
        d, _ = drawn(m)
        starts = {x['id']: int(x['d'].split()[0][1:]) for x in d['arrows']}
        self.assertLess(starts['b'], starts['a'])

    def test_the_entries_above_a_box_are_in_the_order_of_the_last_stretch_of_each_arrow(self):
        m = model(['Top', 'Mid', 'Bot'], [box(0, 0, 'u'), box(1, 1, 'p'), box(2, 1, 'q'), box(3, 2, 'v')],
                  [arrow(0, 'b0', 'b3', ident='a'), arrow(1, 'b1', 'b3', ident='b')])
        d, _ = drawn(m)
        ends = {x['id']: x['head']['x'] for x in d['arrows']}
        self.assertLess(ends['b'], ends['a'])


class Entries(unittest.TestCase):
    """Arcs over one row of three boxes, with the ids of the arrows against the order of the places that they go to."""

    def setUp(self):
        boxes = [box(0, 0, 'ab'), box(1, 0, 'cd'), box(2, 0, 'ef')]
        arrows = [arrow(2, 'b0', 'b1', ident='a2'), arrow(1, 'b0', 'b2', ident='a1'), arrow(0, 'b1', 'b2', ident='a0')]
        self.m = model(['Only'], boxes, arrows)
        self.d, self.states = drawn(self.m)
        self.by = {a['id']: a['d'] for a in self.d['arrows']}

    def test_the_boxes_stand_194_302_and_410_and_80_wide_with_room_for_two_entries(self):
        self.assertEqual([(b['x'], b['w']) for b in self.d['boxes']], [(194, 80), (302, 80), (410, 80)])

    def test_the_entries_on_an_edge_are_in_the_order_of_the_boxes_at_the_other_ends_and_a_third_apart_in_the_width(self):
        # b0: a2 (to b1) then a1 (to b2) at 194 + 26 and 194 + 53; b1: a2 (from b0) then a0 (to b2); b2: a1 (from b0) then a0 (from b1)
        self.assertEqual(self.by['a2'], 'M220 115 V101 C220 53 328 53 328 101 V106')
        self.assertEqual(self.by['a1'], 'M247 115 V101 C247 67 436 67 436 101 V106')
        self.assertEqual(self.by['a0'], 'M355 115 V101 C355 79 463 79 463 101 V106')

    def test_the_arcs_are_ranked_in_the_order_of_the_ids_among_those_that_pass_the_same_number_of_boxes(self):
        # a0 and a2 pass no box: a0 is the first of its depth (22 high) and a2 the second (48); a1 passes one (34)
        heights = {k: 101 - int(v.split()[4]) for k, v in self.by.items()}
        self.assertEqual(heights, {'a0': 22, 'a1': 34, 'a2': 48})

    def test_an_arc_over_nine_boxes_is_as_high_as_one_over_eight_and_not_higher(self):
        def height(n):
            m = model(['Only'], [box(i, 0, 'b%d' % i) for i in range(n + 2)], [arrow(0, 'b0', 'b%d' % (n + 1))])
            d, _ = drawn(m)
            return d['bands'][0]['y'] - int(d['arrows'][0]['d'].split()[4])
        self.assertEqual([height(n) for n in (0, 1, 7, 8, 9, 10)], [22, 34, 106, 118, 118, 118])


class Widths(unittest.TestCase):
    def test_a_box_is_as_wide_as_the_entries_on_its_widest_edge_need_when_they_are_more_than_four(self):
        # five arrows leave u downwards, five arcs end at sink, five arrows end at low; each needs a pitch of 16 and one more is left over: 96
        row1 = [box(i + 1, 1, 'l%d' % i) for i in range(5)] + [box(6, 1, 'sink')]
        arrows = [arrow(i, 'b0', 'b%d' % (i + 1), ident='d%d' % i) for i in range(5)]
        arrows += [arrow(i, 'b%d' % (i + 1), 'b6', ident='e%d' % i) for i in range(5)]
        arrows += [arrow(i, 'b%d' % (i + 1), 'b7', ident='f%d' % i) for i in range(5)]
        m = model(['A', 'B', 'C'], [box(0, 0, 'u')] + row1 + [box(7, 2, 'low')], arrows)
        d, _ = drawn(m)
        widths = {b['id']: b['w'] for b in d['boxes']}
        self.assertEqual(widths['b0'], 96)
        self.assertEqual(widths['b6'], 96)
        self.assertEqual(widths['b7'], 96)
        self.assertEqual([widths['b%d' % i] for i in range(1, 6)], [80] * 5)

    def test_four_entries_leave_the_least_width_and_five_make_it_wider(self):
        for n, wanted in ((4, 80), (5, 96)):
            row1 = [box(i + 1, 1, 'l%d' % i) for i in range(n)]
            m = model(['A', 'B'], [box(0, 0, 'u')] + row1, [arrow(i, 'b0', 'b%d' % (i + 1)) for i in range(n)])
            d, _ = drawn(m)
            with self.subTest(n):
                self.assertEqual(d['boxes'][0]['w'], wanted)


class Rows(unittest.TestCase):
    def test_a_row_is_as_high_as_its_tallest_box_even_when_that_is_not_the_first(self):
        m = model(['Only'], [box(0, 0, 'ab'), box(1, 0, 'cd')], figures=[figure(0, 'files', '1', 'b1'), figure(1, 'classes', '2', 'b1')])
        d, _ = drawn(m)
        self.assertEqual([b['h'] for b in d['boxes']], [32, 64])
        self.assertEqual(d['bands'][0]['h'], 28 + 64)
        self.assertEqual([b['y'] for b in d['boxes']], [64 + 14 + 16, 64 + 14])


class Figures(unittest.TestCase):
    def test_the_figures_stand_in_a_row_below_the_bands_each_padded_on_both_sides_and_a_gap_apart(self):
        m = model(['Top', 'Bottom'], [box(0, 0, 'alpha'), box(1, 1, 'beta')], [arrow(0, 'b0', 'b1')],
                  [figure(0, 'files', '3'), figure(1, 'mean score', '0.62')])
        d, _ = drawn(m)
        # bands end at 248, the row stands 32 below, the figures are 24 high; 7 and 15 characters make 56 and 120 and two paddings of 10
        self.assertEqual([(f['x'], f['y'], f['w'], f['h']) for f in d['figures']], [(24, 280, 76, 24), (112, 280, 140, 24)])
        self.assertEqual([(f['text'], f['text_x'], f['text_y']) for f in d['figures']], [('3 files', 34, 284), ('0.62 mean score', 122, 284)])
        # the legend stands 24 + 32 below the row of figures, the footer 40 below the legend, the canvas 40 below the footer
        self.assertEqual(d['legend'][0]['y'], 336)
        self.assertEqual((d['footer'][0]['y'], d['height']), (376, 416))

    def test_a_figure_that_fits_the_row_exactly_stays_in_it_and_the_next_goes_below_at_a_height_and_a_gap(self):
        # three boxes with names of 40 characters are 3 * 344 and two gaps of 28 wide; the title column is 8 + 12; the canvas is 48 + 20 + 1088;
        # two figures of 66 characters are 2 * (528 + 20) and a gap of 12 wide: 1108, which is the width inside the margins
        m = model(['L'], [box(i, 0, chr(97 + i) * 40) for i in range(3)], figures=[figure(0, 'x' * 35, '1' * 30), figure(1, 'y' * 35, '2' * 30),
                                                                                    figure(2, 'z', '3')])
        d, _ = drawn(m)
        self.assertEqual(d['width'], 1156)
        f = d['figures']
        self.assertEqual([(x['x'], x['w']) for x in f[:2]], [(24, 548), (584, 548)])
        self.assertEqual(f[0]['y'], f[1]['y'])
        self.assertEqual((f[2]['x'], f[2]['y'] - f[0]['y']), (24, 24 + 12))

    def test_a_footer_line_is_cut_at_the_last_space_that_leaves_it_inside_the_margins(self):
        m = model(['A'], [box(0, 0, 'x')])
        d, _ = drawn(m, footer=['a' * 73 + ' b'])
        self.assertEqual([t['text'] for t in d['footer']], ['a' * 73, 'b'])
        d, _ = drawn(m, footer=['a' * 72 + ' b'])
        self.assertEqual([t['text'] for t in d['footer']], ['a' * 72 + ' b'])


def blank(w=200, h=100):
    """A drawing with nothing in it, to put one thing or two in and ask the check about them."""
    return {'width': w, 'height': h, 'title': {'x': 0, 'y': 0, 'text': ''}, 'bands': [], 'boxes': [], 'arrows': [], 'figures': [], 'legend': [],
            'footer': []}


def fig(x, y, w=20, h=16, ident='f'):
    return {'id': ident, 'x': x, 'y': y, 'w': w, 'h': h}


def problem(drawing):
    try:
        check.check_drawing(drawing)
    except Refusal as e:
        assert e.code == 'overlap', e.code
        return e.detail
    return None


class Checks(unittest.TestCase):
    """What the check of the drawing lets through and what it stops, at the edges."""

    def test_an_item_that_touches_the_edges_of_the_canvas_is_inside_and_one_pixel_beyond_is_outside(self):
        for x, y, outside in ((0, 0, False), (180, 0, False), (0, 84, False), (-1, 0, True), (181, 0, True), (0, -1, True), (0, 85, True)):
            d = blank()
            d['figures'] = [fig(x, y)]
            with self.subTest((x, y)):
                found = problem(d)
                self.assertEqual(found is not None, outside)
                if outside:
                    self.assertEqual(found['problem'], 'outside the canvas')

    def test_two_items_that_only_touch_are_not_overlapping_and_one_pixel_of_overlap_is_found(self):
        d = blank()
        d['figures'] = [fig(0, 40, 20, 16, 'a'), fig(20, 40, 20, 16, 'b'), fig(0, 56, 20, 16, 'c')]
        self.assertIsNone(problem(d))
        d['figures'][1]['x'] = 19
        self.assertEqual(problem(d)['problem'], 'two items overlap')

    def test_the_title_the_text_of_the_legend_and_a_label_are_held_against_the_other_items(self):
        d = blank()
        d['title'] = {'x': 10, 'y': 10, 'text': 'abc'}
        d['figures'] = [fig(20, 12)]
        self.assertEqual({problem(d)['first'], problem(d)['second']}, {'title title', 'figure f'})
        d = blank()
        d['legend'] = [{'x': 100, 'y': 60, 'text_x': 144, 'text_y': 60, 'text': 'abcd'}]
        d['figures'] = [fig(150, 62)]
        self.assertEqual({problem(d)['first'], problem(d)['second']}, {'legend text 0', 'figure f'})
        d = blank()
        d['arrows'] = [{'id': 'a', 'd': 'M0 0', 'pill': {'x': 0, 'y': 40, 'w': 100, 'h': 18, 'text_x': 6, 'text_y': 41}}]
        d['figures'] = [fig(50, 45)]
        self.assertEqual({problem(d)['first'], problem(d)['second']}, {'label a', 'figure f'})

    def test_a_text_that_ends_below_its_box_is_found_and_one_that_ends_on_the_edge_is_not(self):
        for y, outside in ((14, False), (15, True)):
            d = blank()
            d['boxes'] = [{'id': 'b', 'x': 10, 'y': 10, 'w': 100, 'h': 20, 'layer': 0, 'lines': [{'x': 20, 'y': y, 'text': 'ab'}]}]
            with self.subTest(y):
                found = problem(d)
                self.assertEqual(found is not None, outside)
                if outside:
                    self.assertEqual(found['problem'], 'a text leaves its box')

    def test_the_text_of_a_label_that_ends_at_the_right_edge_of_it_is_inside_and_one_pixel_beyond_is_not(self):
        for text_x, outside in ((12, False), (13, True)):
            d = blank()
            d['arrows'] = [{'id': 'a', 'd': 'M0 0', 'pill': {'x': 0, 'y': 40, 'w': 100, 'h': 18, 'text_x': text_x, 'text_y': 41}}]
            with self.subTest(text_x):
                found = problem(d)
                self.assertEqual(found is not None, outside)
                if outside:
                    self.assertEqual(found['problem'], 'a text leaves its label')

    def test_a_line_through_a_box_is_found_going_down_and_going_up(self):
        for d_text in ('M50 5 V95', 'M50 95 V5'):
            d = blank()
            d['bands'] = [{'id': 'l', 'title': '', 'title_x': 0, 'title_y': 0, 'x': 0, 'y': 0, 'w': 200, 'h': 100}]
            d['boxes'] = [{'id': 'b', 'x': 40, 'y': 40, 'w': 30, 'h': 20, 'layer': 0, 'lines': []}]
            d['arrows'] = [{'id': 'a', 'd': d_text, 'pill': None}]
            with self.subTest(d_text):
                found = problem(d)
                self.assertEqual((found['problem'], found['box']), ('a line runs through a box', 'b'))

    def test_a_line_beside_a_box_and_a_line_along_its_side_are_not_through_it(self):
        for d_text in ('M39 5 V95', 'M40 5 V95', 'M70 5 V95'):
            d = blank()
            d['bands'] = [{'id': 'l', 'title': '', 'title_x': 0, 'title_y': 0, 'x': 0, 'y': 0, 'w': 200, 'h': 100}]
            d['boxes'] = [{'id': 'b', 'x': 40, 'y': 40, 'w': 30, 'h': 20, 'layer': 0, 'lines': []}]
            d['arrows'] = [{'id': 'a', 'd': d_text, 'pill': None}]
            with self.subTest(d_text):
                self.assertIsNone(problem(d))

    def test_a_curve_is_looked_at_all_along_and_not_at_its_beginning_only(self):
        p0, p1, p2, p3 = (0, 0), (0, 60), (100, 30), (100, 90)
        t = Fraction(15, 16)
        u = 1 - t
        px = u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0]
        py = u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]
        d = blank()
        d['bands'] = [{'id': 'l', 'title': '', 'title_x': 0, 'title_y': 0, 'x': 0, 'y': 0, 'w': 200, 'h': 100}]
        d['boxes'] = [{'id': 'b', 'x': int(px) - 2, 'y': int(py) - 2, 'w': 4, 'h': 4, 'layer': 0, 'lines': []}]
        d['arrows'] = [{'id': 'a', 'd': 'M0 0 C0 60 100 30 100 90', 'pill': None}]
        self.assertEqual(problem(d)['problem'], 'a line runs through a box')


class Writing(unittest.TestCase):
    """What the writer of the file puts in it, held at the edges: the baseline, the length, the shapes of the heads, the dashes and the classes."""

    def one_row(self):
        m = model(['Only'], [box(0, 0, 'ab'), box(1, 0, 'cd'), box(2, 0, 'ef')],
                  [arrow(0, 'b0', 'b1'), arrow(1, 'b0', 'b2', 'call', {'type': 'calls'}),
                   arrow(2, 'b2', 'b1', 'import-conditional', {'type': 'imports', 'kind': 'conditional'})], [figure(0, 'files', '7', 'b0')])
        states = dict(verified(m), b1='not-checked', a1='not-checked')
        d = layout.build(m, states, ['foot'])
        return m, states, d, svg.render(d, m, states, {'a': 1}, 'auto', 'x')

    def test_a_text_is_written_with_its_baseline_twelve_below_its_top_and_the_length_that_was_checked(self):
        m, states, d, data = self.one_row()
        text = data.decode('ascii')
        self.assertIn('<text x="196" y="135" textLength="16" lengthAdjust="spacing">ab</text>', text)
        self.assertEqual(text.count('textLength="'), text.count('lengthAdjust="spacing"'))

    def test_the_file_is_ascii_has_the_font_size_of_the_design_and_the_canvas_as_its_view(self):
        m, states, d, data = self.one_row()
        text = data.decode('ascii')
        self.assertIn('width="640" height="313" viewBox="0 0 640 313"', text)
        self.assertIn('font-size="13"', text)

    def test_a_head_is_a_triangle_nine_long_and_eight_wide_for_an_import_and_two_strokes_for_a_call(self):
        down, up, right = ({'x': 100, 'y': 50, 'dir': k} for k in ('down', 'up', 'right'))
        self.assertEqual(svg._head(down, 'triangle', 'c'), '<polygon class="tri" points="100,50 96,41 104,41"/>')
        self.assertEqual(svg._head(up, 'triangle', 'c'), '<polygon class="tri" points="100,50 96,59 104,59"/>')
        self.assertEqual(svg._head(right, 'triangle', 'c'), '<polygon class="tri" points="100,50 91,46 91,54"/>')
        self.assertEqual(svg._head(down, 'chevron', 'c'), '<polyline class="chev" points="95,42 100,50 105,42"/>')
        self.assertEqual(svg._head(up, 'chevron', 'c'), '<polyline class="chev" points="95,58 100,50 105,58"/>')
        self.assertEqual(svg._head(right, 'chevron', 'c'), '<polyline class="chev" points="92,45 100,50 92,55"/>')

    def test_every_style_has_its_dash_its_colour_and_its_head_and_one_that_is_not_checked_keeps_the_head_of_its_claim(self):
        styles = [('import-module', {'type': 'imports', 'kind': 'module'}, 'verified'), ('import-conditional', {'type': 'imports', 'kind': 'conditional'}, 'verified'),
                  ('import-deferred', {'type': 'imports', 'kind': 'deferred'}, 'verified'), ('import-type-only', {'type': 'imports', 'kind': 'type-only'}, 'verified'),
                  ('call', {'type': 'calls'}, 'verified'), ('import-module', {'type': 'imports', 'kind': 'module'}, 'not-checked'),
                  ('call', {'type': 'calls'}, 'not-checked')]
        m = model(['A'], [box(i, 0, 'box%d' % i) for i in range(8)], [arrow(k, 'b%d' % k, 'b%d' % (k + 1), st, c) for k, (st, c, _) in enumerate(styles)])
        states = dict(verified(m))
        for k, (_, _, state) in enumerate(styles):
            states['a%d' % k] = state
        data = svg.render(layout.build(m, states, ['foot']), m, states, {'a': 1}, 'auto', 'x')
        got = [(a['class'], a['dash'], a['head_tag']) for a in S.read_svg(data)['arrows']]
        self.assertEqual(got, [('c-import', None, 'polygon'), ('c-import', '6 4', 'polygon'), ('c-import', '2 4', 'polygon'), ('c-import', '1 4', 'polygon'),
                               ('c-call', None, 'polyline'), ('c-unchecked', '3 3', 'polygon'), ('c-unchecked', '3 3', 'polyline')])

    def test_a_box_and_a_figure_that_are_not_checked_are_dashed_and_the_others_are_not(self):
        m, states, d, data = self.one_row()
        text = data.decode('ascii')
        self.assertEqual(text.count('<g class="box t0">'), 2)
        self.assertEqual(text.count('<g class="box t0 nc">'), 1)
        m = model(['A'], [box(0, 0, 'x')], figures=[figure(0, 'a', '1'), figure(1, 'b', '2')])
        states = dict(verified(m), f1='not-checked')
        data = svg.render(layout.build(m, states, ['foot']), m, states, {'a': 1}, 'auto', 'x').decode('ascii')
        import re
        self.assertEqual(re.findall(r'<rect class="(fig[^"]*)"', data), ['fig', 'fig ncf'])
        style = svg.stylesheet('auto')
        for rule in ('.nc rect{stroke-dasharray:5 3}', '.fig.ncf{stroke-dasharray:5 3}', '.sample.ncf{stroke-dasharray:5 3}',
                     '.c-import{color:var(--import)}', '.c-call{color:var(--call)}', '.c-unchecked{color:var(--unchecked)}'):
            self.assertIn(rule, style)

    def test_the_bands_are_written_in_two_shades_in_turn_starting_with_the_first(self):
        m, states, d, data = self.one_row()
        m3 = model(['A', 'B', 'C'], [box(0, 0, 'x'), box(1, 1, 'y'), box(2, 2, 'z')])
        text = svg.render(layout.build(m3, verified(m3), ['f']), m3, verified(m3), {'a': 1}, 'auto', 'x').decode('ascii')
        import re
        self.assertEqual(re.findall(r'<rect class="s([ab])" ', text), ['a', 'b', 'a'])

    def test_a_scheme_gives_its_own_colours_and_auto_gives_the_light_ones_first_and_the_dark_ones_under_the_media_query(self):
        import re
        light, dark = rules.PALETTE['light']['bg'], rules.PALETTE['dark']['bg']
        self.assertNotEqual(light, dark)
        a = re.match(r'svg\{([^}]*)\}', svg.stylesheet('light')).group(1)
        b = re.match(r'svg\{([^}]*)\}', svg.stylesheet('dark')).group(1)
        self.assertIn('--bg:' + light, a)
        self.assertIn('--bg:' + dark, b)
        m = re.match(r'svg\{([^}]*)\}@media \(prefers-color-scheme:dark\)\{svg\{([^}]*)\}\}', svg.stylesheet('auto'))
        self.assertIn('--bg:' + light, m.group(1))
        self.assertIn('--bg:' + dark, m.group(2))

    def test_the_text_alternative_names_every_layer_with_its_boxes_and_a_full_stop_after_each_and_then_the_arrows(self):
        m = model(['Top', 'Bottom'], [box(0, 0, 'alpha'), box(1, 1, 'beta')], [arrow(0, 'b0', 'b1')])
        text = svg.describe(m, verified(m), 'S.')
        self.assertEqual(text, 'S. Layer Top: alpha (verified). Layer Bottom: beta (verified). '
                               'Arrows: alpha -> beta: import at module scope, verified.')


def rects_of(d):
    """Everything in a drawing that a label must not overlap, as (name, x, y, w, h): the boxes, the titles of the layers and the other labels."""
    out = [('box ' + b['id'], b['x'], b['y'], b['w'], b['h']) for b in d['boxes']]
    out += [('title ' + b['id'], b['title_x'], b['title_y'], 8 * len(b['title']), 16) for b in d['bands']]
    out += [('label ' + a['id'], a['pill']['x'], a['pill']['y'], a['pill']['w'], a['pill']['h']) for a in d['arrows'] if a['pill']]
    return out


def disjoint(a, b):
    return a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1] or a[2] + a[4] <= b[2] or b[2] + b[4] <= a[2]


def explicit(rows, arrows, unchecked=()):
    """A model from the lengths of the labels of the boxes row by row and the arrows as (id, from, to), all of them imports of a module."""
    boxes, k = [], 0
    for layer, row in enumerate(rows):
        for n in row:
            boxes.append(box(k, layer, ('b%d' % k).ljust(n, 'x')))
            k += 1
    m = model(['Layer %d' % i for i in range(len(rows))], boxes, [arrow(0, 'b%d' % f, 'b%d' % t, ident=i) for i, f, t in arrows])
    states = dict(verified(m), **{i: 'not-checked' for i in unchecked})
    return m, states


class Labels(unittest.TestCase):
    """The places that a label of an arrow that is not checked is tried at, and what lets it grow the gaps."""

    def all_unchecked(self, m):
        return dict(verified(m), **{a['id']: 'not-checked' for a in m['arrows']})

    def test_five_arrows_between_the_same_two_boxes_all_find_a_place_for_their_label_without_the_gaps_growing(self):
        m, _ = explicit(((5,), (5,), (5,)), [('p%d' % i, 0, 2) for i in range(5)])
        states = self.all_unchecked(m)
        d = layout._build(m, states, ['foot'], 0)
        rs = rects_of(d)
        self.assertEqual(len([r for r in rs if r[0].startswith('label')]), 5)
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                self.assertTrue(disjoint(rs[i], rs[j]), (rs[i][0], rs[j][0]))

    def test_forty_two_arrows_from_two_boxes_to_one_find_places_for_their_labels_along_all_the_bends_without_growing_the_gaps(self):
        m, _ = explicit(((16, 8), (5,), (8,), (20,)), [('a%02d' % k, k % 2, 4) for k in range(42)])
        states = self.all_unchecked(m)
        d = layout._build(m, states, ['foot'], 0)
        rs = rects_of(d)
        self.assertEqual(len([r for r in rs if r[0].startswith('label')]), 42)
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                self.assertTrue(disjoint(rs[i], rs[j]), (rs[i][0], rs[j][0]))

    def test_when_a_label_finds_no_place_every_gap_is_made_24_higher_until_it_does(self):
        rows = ((7, 15, 21), (18, 18, 11, 15), (14, 19), (16, 16, 6, 24))
        arrows = [('a0', 3, 6), ('a1', 11, 8), ('a2', 7, 2), ('a3', 5, 1), ('a4', 3, 1), ('a5', 8, 7)]
        m, states = explicit(rows, arrows, unchecked=('a0', 'a2', 'a3', 'b2', 'b3', 'b5'))
        with self.assertRaises(Refusal) as cm:
            layout._build(m, states, ['foot'], 0)
        self.assertEqual((cm.exception.code, cm.exception.detail['id']), ('label-no-room', 'a3'))
        d = layout.build(m, states, ['foot'])
        gaps = [b['y'] - (a['y'] + a['h']) for a, b in zip(d['bands'], d['bands'][1:])]
        self.assertTrue(all(g >= 88 for g in gaps[1:]))
        self.assertEqual(layout._build(m, states, ['foot'], 24)['bands'], d['bands'])

    def test_a_label_may_touch_the_edge_of_another_item_and_not_overlap_it(self):
        rows = ((17,), (22, 17, 16), (15, 16, 24), (26,))
        arrows = [('a0', 1, 7), ('a1', 0, 4), ('a2', 3, 6), ('a3', 1, 6), ('a4', 7, 3), ('a5', 1, 7), ('a6', 7, 5), ('a7', 1, 4)]
        m, states = explicit(rows, arrows, unchecked=('a0', 'a1', 'a5', 'a7', 'b0'))
        d = layout.build(m, states, ['foot'])
        pill = {a['id']: a['pill'] for a in d['arrows'] if a['pill']}['a7']
        self.assertEqual((pill['x'], pill['y']), (100, 297))
        mine = ('label a7', pill['x'], pill['y'], pill['w'], pill['h'])
        others = [r for r in rects_of(d) if r[0] != mine[0]]
        self.assertTrue(all(disjoint(mine, r) for r in others))
        touching = [r[0] for r in others if (mine[1] + mine[3] == r[1] or r[1] + r[3] == mine[1]) and mine[2] < r[2] + r[4] and r[2] < mine[2] + mine[4]
                    or (mine[2] + mine[4] == r[2] or r[2] + r[4] == mine[2]) and mine[1] < r[1] + r[3] and r[1] < mine[1] + mine[3]]
        self.assertTrue(touching)

    def test_a_label_at_any_of_its_places_reaches_less_than_the_room_that_a_band_leaves_above_its_boxes(self):
        # the nearest place to the end of a bend is at a tenth of its way; there the curve of an arc is 3 * t * (1 - t) * 22 = 5.94 above the band and
        # the curve of a bend between two bands 8.6 below the box that it leaves, so a label (half of 18 is 9) reaches less than 3.1 px into a band, and
        # a box or a title stands 14 px inside it
        tenth = Fraction(1, 10)
        arc = 3 * tenth * (1 - tenth) * rules.LAYOUT['arc_base']
        bend = (1 - tenth) ** 2 * tenth * 3 * Fraction(rules.LAYOUT['gap_y'], 2) + (1 - tenth) * tenth ** 2 * 3 * Fraction(rules.LAYOUT['gap_y'], 2)
        half = Fraction(rules.LAYOUT['pill_height'], 2)
        self.assertLess(half - arc, rules.LAYOUT['band_pad_y'])
        self.assertLess(half - bend, rules.LAYOUT['band_pad_y'])
        self.assertEqual(min(layout._PLACES), tenth)
        self.assertEqual(max(layout._PLACES), 1 - tenth)
        least_band = rules.LAYOUT['line_height'] + 2 * rules.LAYOUT['box_pad_y'] + 2 * rules.LAYOUT['band_pad_y']
        self.assertGreaterEqual((least_band - rules.LAYOUT['line_height']) // 2, rules.LAYOUT['band_pad_y'])

    def room_at_the_sides(self, rows, arrow):
        """The least room that is left at the left and at the right of a label that is tried at each of its places alone."""
        m, states = explicit(rows, [arrow], unchecked=(arrow[0],))
        for i, layer in enumerate(m['layers']):
            layer['title'] = chr(65 + i)
        left = right = None
        for place in layout._PLACES:
            with mock.patch.object(layout, '_PLACES', (place,)):
                d = layout._build(m, states, ['foot'], 0)
            pill = d['arrows'][0]['pill']
            left = pill['x'] if left is None else min(left, pill['x'])
            right = d['width'] - pill['x'] - pill['w'] if right is None else min(right, d['width'] - pill['x'] - pill['w'])
        return left, right

    def test_in_the_tightest_drawing_at_the_left_a_label_at_any_place_stays_8_px_inside_the_canvas(self):
        # one letter for each title, three rows as wide as each other, and the only arrow from the first box of the first row to the first box of the
        # last row, so that its lane stands before the first box of the row between, as near the left side as a lane can
        left, right = self.room_at_the_sides(((5, 40, 40, 25), (40, 40, 40), (5, 40, 40, 25)), ('a', 0, 7))
        self.assertEqual(left, 8)
        self.assertEqual(right, 1071)

    def test_in_the_tightest_drawing_at_the_right_a_label_at_any_place_stays_15_px_inside_the_canvas(self):
        left, right = self.room_at_the_sides(((25, 40, 40, 5), (40, 40, 40), (25, 40, 40, 5)), ('a', 3, 10))
        self.assertEqual(left, 1064)
        self.assertEqual(right, 15)

    def test_nothing_that_a_drawing_holds_can_be_wider_than_the_least_canvas(self):
        longest_figure = 8 * (rules.LIMITS['max_number_chars'] + 1 + rules.LIMITS['max_label']) + 2 * rules.LAYOUT['figure_pad_x']
        widest_entry = max(rules.LAYOUT['legend_sample'] + rules.LAYOUT['legend_gap'] + 8 * len(e['what']) for e in rules.STYLES.values())
        widest_entry = max(widest_entry, rules.LAYOUT['legend_sample'] + rules.LAYOUT['legend_gap'] + 8 * len('box that is not checked'))
        self.assertLessEqual(2 * rules.LAYOUT['margin'] + longest_figure, rules.LAYOUT['min_canvas_width'])
        self.assertLessEqual(2 * rules.LAYOUT['margin'] + widest_entry, rules.LAYOUT['min_canvas_width'])


class Slots(unittest.TestCase):
    """The lane of an arrow over a row stands at the free place nearest to the straight line between its boxes, and the left one of two."""

    def test_the_lane_stands_at_the_nearest_of_the_places_before_between_and_after_the_boxes_of_the_row(self):
        checked = 0
        for n0 in (1, 2, 3):
            for n2 in (1, 2, 3):
                for n1 in (1, 2, 3):
                    for wide_at in range(n1 + 1):
                        for i0 in range(n0):
                            for i2 in range(n2):
                                row1 = [10 if k != wide_at else 40 for k in range(n1)]
                                rows = [[8] * n0, row1, [8] * n2]
                                tail = i0
                                head = n0 + n1 + i2
                                m, states = explicit(rows, [('x', tail, head)])
                                free = explicit(rows, [])[0]
                                d = layout.build(m, states, ['foot'])
                                f = layout.build(free, verified(free), ['foot'])
                                with self.subTest((n0, n1, n2, wide_at, i0, i2)):
                                    self.check_slot(d, f, m, n0, n1, tail, head)
                                    checked += 1
        self.assertGreater(checked, 300)

    def check_slot(self, d, f, m, n0, n1, tail, head):
        fb = {b['id']: b for b in f['boxes']}
        row1 = [fb['b%d' % k] for k in range(n0, n0 + n1)]
        cu = fb['b%d' % tail]['x'] + fb['b%d' % tail]['w'] // 2
        cl = fb['b%d' % head]['x'] + fb['b%d' % head]['w'] // 2
        target = cu + (cl - cu) // 2
        slots = [row1[0]['x'] - 14] + [(a['x'] + a['w'] + b['x']) // 2 for a, b in zip(row1, row1[1:])] + [row1[-1]['x'] + row1[-1]['w'] + 14]
        wanted = min(range(len(slots)), key=lambda s: (abs(slots[s] - target), s))
        lane_x = int(d['arrows'][0]['d'].split()[5])
        db = {b['id']: b for b in d['boxes']}
        got = len([k for k in range(n0, n0 + n1) if db['b%d' % k]['x'] + db['b%d' % k]['w'] // 2 < lane_x])
        self.assertEqual(got, wanted)


class Crossing(unittest.TestCase):
    def test_two_arrows_between_the_same_two_boxes_through_two_lanes_do_not_cross(self):
        rows = ((9,), (19,), (30, 16, 30))
        m, states = explicit(rows, [('a0', 0, 4), ('a1', 0, 2), ('a2', 0, 4)])
        d = layout.build(m, states, ['foot'])
        paths = {a['id']: S.path_points(a['d']) for a in d['arrows']}

        def x_at(points, y):
            for (x0, y0), (x1, y1) in zip(points, points[1:]):
                if y0 != y1 and min(y0, y1) <= y <= max(y0, y1):
                    return x0 + (x1 - x0) * (y - y0) / (y1 - y0)
            return None
        a, c = paths['a0'], paths['a2']
        signs = set()
        for y in range(130, 330):
            xa, xc = x_at(a, y), x_at(c, y)
            if xa is not None and xc is not None and abs(xa - xc) > 0.5:
                signs.add(xa < xc)
        self.assertEqual(len(signs), 1)


if __name__ == '__main__':
    unittest.main()
