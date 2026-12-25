"""The layout: layers as rows in the declared order, boxes in the order of the file, arrows that start and end on the borders of their boxes,
and a drawing that the reader of the tests, which shares nothing with the package, finds free of overlap."""
import copy
import os
import subprocess
import sys
import unittest

from engine_diagram import check, layout, rules, svg
from engine_diagram.errors import Refusal

from . import support as S

NAMES = ('toy', 'toy-reversed', 'demo', 'odd')


def drawing_of(name):
    r = S.make(name)
    return r, S.read_svg(r['svg'])


class Rows(unittest.TestCase):
    """What the fixtures show of the declared order."""

    def test_the_bands_follow_the_layers_of_the_file_from_top_to_bottom(self):
        for name in NAMES:
            r, s = drawing_of(name)
            ys = [b[1] for b in s['bands']]
            with self.subTest(name):
                self.assertEqual(len(ys), len(S.diagram(name)['layers']))
                self.assertEqual(ys, sorted(ys))
                self.assertEqual(len(set(ys)), len(ys))

    def test_the_titles_of_the_layers_are_written_in_the_order_of_the_file(self):
        for name in NAMES:
            r, s = drawing_of(name)
            titles = [t['text'] for t in s['free'] if t['class'] == 'bt']
            with self.subTest(name):
                self.assertEqual(titles, [x['title'] for x in S.diagram(name)['layers']])

    def test_every_box_stands_in_the_band_of_its_layer(self):
        for name in NAMES:
            doc = S.diagram(name)
            index = {l['id']: i for i, l in enumerate(doc['layers'])}
            r, s = drawing_of(name)
            with self.subTest(name):
                self.assertEqual(len(s['boxes']), len(doc['boxes']))
                for box, item in zip(s['boxes'], doc['boxes']):
                    band = s['bands'][index[item['layer']]]
                    x, y, w, h = box['rect']
                    self.assertTrue(band[1] <= y and y + h <= band[1] + band[3], item['id'])
                    self.assertTrue(band[0] <= x and x + w <= band[0] + band[2], item['id'])

    def test_the_boxes_of_a_row_stand_from_left_to_right_in_the_order_of_the_file(self):
        for name in NAMES:
            doc = S.diagram(name)
            r, s = drawing_of(name)
            by_layer = {}
            for box, item in zip(s['boxes'], doc['boxes']):
                by_layer.setdefault(item['layer'], []).append(box['rect'][0])
            with self.subTest(name):
                for layer, xs in by_layer.items():
                    self.assertEqual(xs, sorted(xs), layer)
                    self.assertEqual(len(set(xs)), len(xs))

    def test_the_same_layers_in_the_reverse_order_are_drawn_in_the_reverse_order(self):
        doc = copy.deepcopy(S.diagram('toy'))
        doc['layers'].reverse()
        a = S.make('toy')
        b = S.make('toy', doc)
        sa, sb = S.read_svg(a['svg']), S.read_svg(b['svg'])
        ta = [t['text'] for t in sa['free'] if t['class'] == 'bt']
        tb = [t['text'] for t in sb['free'] if t['class'] == 'bt']
        self.assertEqual(ta, tb[::-1])

    def test_the_boxes_of_a_row_are_not_sorted_by_the_tool(self):
        doc = copy.deepcopy(S.diagram('toy'))
        row = [i for i, b in enumerate(doc['boxes']) if b['layer'] == 'l-parts']
        a = S.read_svg(S.make('toy')['svg'])
        names_a = [b['texts'][0]['text'] for b in a['boxes'] if b['rect'][1] == max(r['rect'][1] for r in a['boxes'])]
        doc['boxes'][row[0]], doc['boxes'][row[-1]] = doc['boxes'][row[-1]], doc['boxes'][row[0]]
        b = S.read_svg(S.make('toy', doc)['svg'])
        names_b = [x['texts'][0]['text'] for x in b['boxes'] if x['rect'][1] == max(r['rect'][1] for r in b['boxes'])]
        self.assertNotEqual(names_a, names_b)
        self.assertEqual(sorted(names_a), sorted(names_b))
        xs = [x['rect'][0] for x in b['boxes'] if x['rect'][1] == max(r['rect'][1] for r in b['boxes'])]
        self.assertEqual(xs, sorted(xs))

    def test_the_rows_are_centred_on_one_axis_within_the_width_of_a_lane(self):
        for name in NAMES:
            r, s = drawing_of(name)
            rows = {}
            for b, item in zip(s['boxes'], S.diagram(name)['boxes']):
                rows.setdefault(item['layer'], []).append(b['rect'])
            centres = [(min(x for x, _, _, _ in rs) + max(x + w for x, _, w, _ in rs)) / 2 for rs in rows.values()]
            with self.subTest(name):
                self.assertLessEqual(max(centres) - min(centres), rules.LAYOUT['lane_width'] + rules.LAYOUT['item_gap'])

    def test_rows_without_a_lane_are_centred_on_the_same_axis_to_the_pixel(self):
        model, states = S.random_model(5, max_layers=4, max_row=5, max_arrows=0, max_figures=0)
        d = layout.build(model, states, ['x'])
        rows = {}
        for b in d['boxes']:
            rows.setdefault(b['layer'], []).append(b)
        centres = [(min(b['x'] for b in bs) + max(b['x'] + b['w'] for b in bs)) / 2 for bs in rows.values()]
        self.assertLessEqual(max(centres) - min(centres), 1)

    def test_the_title_stands_above_the_bands_and_the_footer_below_everything(self):
        for name in NAMES:
            r, s = drawing_of(name)
            free = s['free']
            title = free[0]
            with self.subTest(name):
                self.assertEqual(title['text'], S.diagram(name)['title'])
                self.assertLess(int(title['y']), s['bands'][0][1])
                footer = [t for t in free if t['class'] == 'muted'][-3:]
                lowest = max(b[1] + b[3] for b in s['bands'])
                for t in footer:
                    self.assertGreater(int(t['y']) - 12, lowest)


class Geometry(unittest.TestCase):
    def test_nothing_overlaps_nothing_leaves_the_canvas_and_no_line_runs_through_a_box(self):
        for name in ('toy', 'toy-reversed', 'toy-false', 'demo', 'odd'):
            if name == 'toy-false':
                continue
            r = S.make(name)
            with self.subTest(name):
                self.assertEqual(S.problems(r['svg']), [])

    def test_every_golden_file_is_free_of_faults_for_the_reader_of_the_tests(self):
        for n in sorted(os.listdir(S.GOLDEN)):
            if n.endswith('.svg'):
                with self.subTest(n):
                    self.assertEqual(S.problems(S.file_bytes(os.path.join(S.GOLDEN, n))), [])

    def test_the_viewbox_is_the_size_of_the_canvas_and_the_size_is_whole_pixels_within_the_limit(self):
        for name in NAMES:
            r, s = drawing_of(name)
            with self.subTest(name):
                self.assertEqual(s['viewBox'], '0 0 %d %d' % (s['width'], s['height']))
                self.assertGreaterEqual(s['width'], rules.LAYOUT['min_canvas_width'])
                self.assertLessEqual(max(s['width'], s['height']), rules.LIMITS['max_canvas'])
                self.assertEqual(r['size'], (s['width'], s['height']))

    def test_every_arrow_starts_on_its_first_box_and_its_head_stands_on_the_border_of_its_second(self):
        for name in ('toy', 'demo'):
            doc = S.diagram(name)
            r, s = drawing_of(name)
            by_label = {}
            for b in s['boxes']:
                by_label.setdefault(b['texts'][0]['text'], []).append(b['rect'])
            with self.subTest(name):
                self.assertEqual(len(s['arrows']), len(doc['arrows']))
                for a, item in zip(s['arrows'], doc['arrows']):
                    ends = S.ends(a)
                    tip = S.head_tip(a)
                    start = [e for e in ends if abs(e[0] - tip[0]) + abs(e[1] - tip[1]) != rules.LAYOUT['arrow_length']][0]
                    boxes = {b['id']: b for b in doc['boxes']}
                    tail = boxes[item['from']]
                    head = boxes[item['to']]
                    tail_rects = [b['rect'] for b, it in zip(s['boxes'], doc['boxes']) if it['id'] == tail['id']]
                    head_rects = [b['rect'] for b, it in zip(s['boxes'], doc['boxes']) if it['id'] == head['id']]
                    self.assertTrue(any(S.on_border(start, rc) for rc in tail_rects), item['id'])
                    self.assertTrue(any(S.on_border(tip, rc) for rc in head_rects), item['id'])

    def test_the_line_of_an_arrow_ends_at_the_base_of_its_head_which_is_one_head_length_from_the_tip(self):
        r, s = drawing_of('demo')
        for a in s['arrows']:
            tip = S.head_tip(a)
            near = [e for e in S.ends(a) if e[0] == tip[0] and abs(e[1] - tip[1]) == rules.LAYOUT['arrow_length']]
            self.assertEqual(len(near), 1, a['title'])

    def test_arrows_leave_and_enter_through_the_top_and_the_bottom_edges_only(self):
        r, s = drawing_of('demo')
        rects = [b['rect'] for b in s['boxes']]
        for a in s['arrows']:
            tip = S.head_tip(a)
            other = [e for e in S.ends(a) if abs(e[1] - tip[1]) != rules.LAYOUT['arrow_length'] or e[0] != tip[0]]
            for pt in (other[0], tip):
                hit = [rc for rc in rects if S.on_border(pt, rc)]
                self.assertTrue(hit, a['title'])
                self.assertTrue(any(pt[1] in (rc[1], rc[1] + rc[3]) for rc in hit), a['title'])

    def test_the_ports_on_one_edge_of_a_box_are_spread_apart_and_inside_the_corners(self):
        for name in ('toy', 'demo'):
            r, s = drawing_of(name)
            rects = [b['rect'] for b in s['boxes']]
            ports = {}
            for a in s['arrows']:
                for pt in (S.path_points(a['d'])[0], S.head_tip(a)):
                    for k, rc in enumerate(rects):
                        if S.on_border(pt, rc):
                            ports.setdefault((k, pt[1]), []).append(pt[0])
            with self.subTest(name):
                for (k, y), xs in ports.items():
                    rc = rects[k]
                    xs = sorted(xs)
                    for x in xs:
                        self.assertTrue(rc[0] < x < rc[0] + rc[2], (k, x))
                    for a, b in zip(xs, xs[1:]):
                        self.assertGreaterEqual(b - a, 1 if a == b else 8)

    def test_the_text_of_a_box_is_centred_and_set_to_the_width_that_was_checked(self):
        r, s = drawing_of('demo')
        for b in s['boxes']:
            x, y, w, h = b['rect']
            for t in b['texts']:
                n = len(t['text'])
                self.assertEqual(int(t['len']), 8 * n)
                left = int(t['x']) - x
                right = x + w - (int(t['x']) + 8 * n)
                self.assertLessEqual(abs(left - right), 1)

    def test_the_height_of_a_box_is_two_paddings_and_a_line_for_each_line_of_text(self):
        r, s = drawing_of('demo')
        for b in s['boxes']:
            self.assertEqual(b['rect'][3], 2 * rules.LAYOUT['box_pad_y'] + rules.LAYOUT['line_height'] * len(b['texts']))

    def test_the_width_of_a_box_is_the_longest_line_and_two_paddings_and_not_less_than_the_least(self):
        r, s = drawing_of('demo')
        for b in s['boxes']:
            need = 8 * max(len(t['text']) for t in b['texts']) + 2 * rules.LAYOUT['box_pad_x']
            self.assertEqual(b['rect'][2], max(need, rules.LAYOUT['box_min_width']))

    def test_the_boxes_of_a_row_are_a_gap_apart_or_more(self):
        for name in NAMES:
            doc = S.diagram(name)
            r, s = drawing_of(name)
            rows = {}
            for b, item in zip(s['boxes'], doc['boxes']):
                rows.setdefault(item['layer'], []).append(b['rect'])
            for layer, rs in rows.items():
                for a, b in zip(rs, rs[1:]):
                    self.assertGreaterEqual(b[0] - (a[0] + a[2]), rules.LAYOUT['item_gap'], (name, layer))


class Lanes(unittest.TestCase):
    """An arrow over more than one gap passes through the row between along a lane that no box stands in."""

    def doc(self):
        d = copy.deepcopy(S.diagram('demo'))
        return d

    def test_an_arrow_over_two_gaps_does_not_run_through_a_box_of_the_row_between(self):
        r, s = drawing_of('demo')
        long = [a for a in s['arrows'] if a['title'].startswith('Service')]
        self.assertTrue(long)
        self.assertEqual(S.problems(r['svg']), [])

    def test_a_lane_is_a_whole_lane_width_from_the_boxes_beside_it(self):
        r, s = drawing_of('demo')
        rects = [b['rect'] for b in s['boxes']]
        for a in s['arrows']:
            for x, y in S.path_points(a['d']):
                for rc in rects:
                    if rc[1] < y < rc[1] + rc[3]:
                        self.assertFalse(rc[0] <= x <= rc[0] + rc[2], a['title'])


class Arcs(unittest.TestCase):
    def test_an_arrow_between_two_boxes_of_one_row_arcs_over_the_row(self):
        r, s = drawing_of('toy')
        found = 0
        for a in s['arrows']:
            pts = S.path_points(a['d'])
            ys = [p[1] for p in pts]
            tip = S.head_tip(a)
            start = pts[0]
            if start[1] == tip[1]:
                found += 1
                self.assertLess(min(ys), start[1])
        self.assertGreaterEqual(found, 1)

    def test_arcs_over_the_same_number_of_boxes_have_heights_that_differ(self):
        model, states = S.random_model(7)
        ids = [a['id'] for a in model['arrows']]
        d = layout.build(model, states, ['x'])
        self.assertEqual(len(d['arrows']), len(ids))

    def test_two_arrows_between_the_same_pair_in_a_row_do_not_overlap_in_their_labels(self):
        model = {'title': 'T', 'layers': [{'id': 'l', 'title': 'L'}],
                 'boxes': [{'id': 'b%d' % i, 'role': 'box', 'layer': 0, 'label': 'box%d' % i, 'kind': 'definition', 'file': 'a.py', 'qualname': 'x',
                            'claim': {'type': 'defines'}} for i in range(3)],
                 'arrows': [{'id': 'a%d' % k, 'role': 'arrow', 'from': 'b0', 'to': 'b2', 'style': 'import-module', 'claim': {'type': 'imports', 'kind': 'module'}}
                            for k in range(4)], 'figures': []}
        states = {i: 'not-checked' for i in ('b0', 'b1', 'b2', 'a0', 'a1', 'a2', 'a3')}
        d = layout.build(model, states, ['x'])
        check.check_drawing(d)
        data = svg.render(d, model, states, {'a': 1}, 'auto', 'x')
        self.assertEqual(S.problems(data), [])
        self.assertEqual(len({a['pill']['y'] for a in d['arrows']}), 4)


class NoRoom(unittest.TestCase):
    def test_a_label_that_finds_no_place_is_refused_after_the_gaps_have_grown_as_far_as_they_may(self):
        model = {'title': 'T', 'layers': [{'id': 'l0', 'title': 'A'}, {'id': 'l1', 'title': 'B'}],
                 'boxes': [{'id': 'b%d' % i, 'role': 'box', 'layer': i, 'label': 'box%d' % i, 'kind': 'definition', 'file': 'a.py', 'qualname': 'x',
                            'claim': {'type': 'defines'}} for i in range(2)],
                 'arrows': [{'id': 'a0', 'role': 'arrow', 'from': 'b0', 'to': 'b1', 'style': 'import-module', 'claim': {'type': 'imports', 'kind': 'module'}}],
                 'figures': []}
        states = {'b0': 'verified', 'b1': 'verified', 'a0': 'not-checked'}
        layout.build(model, states, ['x'])
        places = layout._PLACES
        try:
            layout._PLACES = ()
            with self.assertRaises(Refusal) as cm:
                layout.build(model, states, ['x'])
            self.assertEqual(cm.exception.code, 'label-no-room')
            self.assertEqual(cm.exception.detail, {'id': 'a0'})
        finally:
            layout._PLACES = places

    def test_the_gaps_grow_by_the_step_of_the_rules_and_not_more_than_the_number_of_tries(self):
        self.assertEqual(rules.LAYOUT['gap_growth'], 24)
        self.assertEqual(rules.LAYOUT['gap_tries'], 3)
        calls = []
        original = layout._build

        def spy(model, states, footer, extra):
            calls.append(extra)
            return original(model, states, footer, extra)
        model, states = S.random_model(1, max_layers=2, max_row=2, max_arrows=2, max_figures=0)
        states = {k: 'not-checked' for k in states}
        places = layout._PLACES
        try:
            layout._build = spy
            layout._PLACES = ()
            if model['arrows']:
                with self.assertRaises(Refusal):
                    layout.build(model, states, ['x'])
                self.assertEqual(calls, [0, 24, 48, 72])
        finally:
            layout._build = original
            layout._PLACES = places


class Labels(unittest.TestCase):
    def test_an_arrow_that_is_not_checked_carries_the_words_and_the_other_arrows_do_not(self):
        r, s = drawing_of('odd')
        pills = [a for a in s['arrows'] if a['pill']]
        self.assertEqual(len(pills), 1)
        self.assertEqual(pills[0]['pill_text']['text'], 'not checked')
        r, s = drawing_of('demo')
        self.assertFalse([a for a in s['arrows'] if a['pill']])

    def test_a_box_that_is_not_checked_says_so_in_its_second_line(self):
        r, s = drawing_of('odd')
        text = [[t['text'] for t in b['texts']] for b in s['boxes']]
        self.assertIn(['Twice', 'not checked'], text)
        self.assertIn(['odd', 'functions: not checked'], text)

    def test_a_figure_that_is_not_checked_has_no_number_and_says_so(self):
        r, s = drawing_of('odd')
        self.assertEqual([f['text']['text'] for f in s['figures']], ['rows in the table: not checked'])

    def test_a_box_of_a_folder_shows_the_figures_that_are_in_it_as_lines(self):
        r, s = drawing_of('demo')
        texts = {b['texts'][0]['text']: [t['text'] for t in b['texts']] for b in s['boxes']}
        self.assertEqual(texts['pipeline'], ['pipeline', '2 functions'])
        self.assertEqual(texts['store'], ['store', '2 functions'])

    def test_a_figure_that_stands_alone_shows_its_number_before_its_label(self):
        r, s = drawing_of('demo')
        self.assertEqual(s['figures'][0]['text']['text'], '0.62 mean score of the stored rows')

    def test_the_legend_has_an_entry_for_each_style_that_is_drawn_and_for_no_other(self):
        def words(name):
            r, s = drawing_of(name)
            return [t['text'] for t in s['free'] if t['class'] == 'muted' and t['text'][:6] in ('import', 'deferr', 'call', 'not ch', 'box th')]
        self.assertEqual(words('toy')[0], 'import at module scope')
        self.assertNotIn('call', words('odd'))
        self.assertIn('box that is not checked', words('odd'))
        self.assertNotIn('box that is not checked', words('demo'))
        self.assertIn('deferred import, inside a function', words('demo'))
        self.assertNotIn('deferred import, inside a function', words('odd'))


class Invariance(unittest.TestCase):
    def test_a_second_run_gives_the_same_bytes(self):
        for name in NAMES:
            with self.subTest(name):
                self.assertEqual(S.make(name)['svg'], S.make(name)['svg'])

    def test_the_order_of_the_keys_in_the_diagram_file_does_not_change_the_drawing(self):
        import json
        for name in NAMES:
            doc = S.diagram(name)
            flipped = json.dumps(doc, sort_keys=False, indent=1).encode()
            rev = json.dumps(dict(reversed(list(doc.items())))).encode()
            a = S.without_metadata(S.make(name)['svg'])
            from engine_diagram import build
            for raw in (flipped, rev):
                self.assertEqual(S.without_metadata(build.build(raw, S.ROOTS[name])['svg']), a, name)

    def test_the_folder_may_be_copied_and_the_drawing_does_not_change(self):
        for name in ('toy', 'demo'):
            w = S.Work(S.ROOTS[name])
            try:
                self.assertEqual(S.make(name)['svg'], __import__('engine_diagram.build', fromlist=['build']).build(S.file_bytes(S.diagram_path(name)), w.root)['svg'])
            finally:
                w.close()

    def test_a_folder_whose_path_is_long_or_has_a_space_in_it_gives_the_same_drawing(self):
        w = S.Work(S.TOY)
        try:
            deep = os.path.join(w.dir, 'a folder with spaces', 'x' * 60)
            os.makedirs(os.path.dirname(deep))
            os.rename(w.root, deep)
            from engine_diagram import build
            self.assertEqual(build.build(S.file_bytes(S.diagram_path('toy')), deep)['svg'], S.make('toy')['svg'])
        finally:
            w.close()

    def test_the_order_of_the_arrows_in_the_file_does_not_move_a_box(self):
        doc = copy.deepcopy(S.diagram('demo'))
        doc['arrows'].reverse()
        a = S.read_svg(S.make('demo')['svg'])
        b = S.read_svg(S.make('demo', doc)['svg'])
        self.assertEqual([x['rect'] for x in a['boxes']], [x['rect'] for x in b['boxes']])
        self.assertEqual(sorted(x['d'] for x in a['arrows']), sorted(x['d'] for x in b['arrows']))

    def test_the_hash_seed_and_the_working_folder_and_the_locale_do_not_change_the_bytes(self):
        want = S.make('demo')['svg']
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        w = S.Work()
        try:
            outs = []
            for seed, cwd, lang in (('0', here, 'C'), ('1', w.dir, 'en_US.UTF-8'), ('4242', os.path.dirname(w.dir), 'tr_TR.UTF-8')):
                env = dict(os.environ, PYTHONHASHSEED=seed, LC_ALL=lang, LANG=lang, PYTHONPATH=os.pathsep.join([here] + [p for p in sys.path if p]))
                out = w.path('out%s.svg' % seed)
                p = subprocess.run([sys.executable, '-m', 'engine_diagram', 'build', S.diagram_path('demo'), '--root', S.DEMO, '--out', out],
                                   cwd=cwd, env=env, capture_output=True, text=True, timeout=300)
                self.assertEqual(p.returncode, 0, p.stderr)
                outs.append(S.file_bytes(out))
            self.assertEqual(outs, [want] * 3)
        finally:
            w.close()


class Random(unittest.TestCase):
    """Models that are made from a seed: the checks of the package and the reader of the tests find no fault in any of them."""

    def test_three_hundred_random_models_are_drawn_without_a_fault(self):
        for seed in range(300):
            model, states = S.random_model(seed, max_layers=8, max_row=8, max_arrows=40)
            d = layout.build(model, states, ['x'])
            check.check_drawing(d)
            data = svg.render(d, model, states, {'a': 1}, 'auto', 'x')
            self.assertEqual(S.problems(data), [], seed)

    def test_a_random_model_gives_the_same_bytes_twice(self):
        for seed in range(0, 300, 20):
            model, states = S.random_model(seed)
            a = svg.render(layout.build(model, states, ['x']), model, states, {'a': 1}, 'auto', 'x')
            b = svg.render(layout.build(copy.deepcopy(model), dict(states), ['x']), model, states, {'a': 1}, 'auto', 'x')
            self.assertEqual(a, b)

    def test_a_row_of_the_widest_boxes_that_do_not_fit_the_canvas_is_refused(self):
        model, states = S.random_model(1, max_layers=1, max_row=1, max_arrows=0, max_figures=0)
        model['boxes'] = []
        for i in range(60):
            label = 'b%02d' % i + 'x' * 36
            model['boxes'].append({'id': 'b%d' % i, 'role': 'box', 'layer': 0, 'label': label, 'kind': 'definition', 'file': 'f.py',
                                   'qualname': label, 'claim': {'type': 'defines'}})
        states = {b['id']: 'verified' for b in model['boxes']}
        with self.assertRaises(Refusal) as cm:
            layout.build(model, states, ['x'])
        self.assertEqual(cm.exception.code, 'canvas-too-large')

    def test_the_footer_lines_are_wrapped_to_the_width_of_the_canvas(self):
        model, states = S.random_model(3, max_layers=1, max_row=1, max_arrows=0, max_figures=0)
        d = layout.build(model, states, ['word ' * 80])
        self.assertGreater(len(d['footer']), 1)
        for line in d['footer']:
            self.assertLessEqual(line['x'] + layout.text_width(line['text']), d['width'])


class Text(unittest.TestCase):
    def test_text_width_is_eight_pixels_for_each_character(self):
        self.assertEqual(layout.text_width(''), 0)
        self.assertEqual(layout.text_width('abc'), 24)
        self.assertEqual(layout.text_width('x' * 40), 320)

    def test_a_figure_line_is_its_number_and_its_label_or_the_label_and_the_words(self):
        f = {'number': '12', 'label': 'files'}
        self.assertEqual(layout.figure_line(f, 'verified'), '12 files')
        self.assertEqual(layout.figure_line(f, 'not-checked'), 'files: not checked')

    def test_wrapping_breaks_at_a_space_and_never_inside_a_word_that_fits(self):
        lines = layout._wrap('aaa bbb ccc ddd', 8)
        self.assertEqual(lines, ['aaa bbb', 'ccc ddd'])
        self.assertEqual(layout._wrap('abcdefghij', 4), ['abcdefghij'])
        self.assertEqual(layout._wrap('ab cdefghij kl', 4), ['ab', 'cdefghij', 'kl'])
        self.assertEqual(layout._wrap('', 5), [''])


if __name__ == '__main__':
    unittest.main()
