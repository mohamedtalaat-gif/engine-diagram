"""The limits of the tool, tried at the limit and one over, with projects that are made from numbers alone."""
import copy
import os
import unittest

from engine_diagram import build, layout, rules
from engine_diagram.errors import Refusal

from . import support as S


class Project:
    """A made-up project in a work folder, with the diagram that draws it."""

    def __init__(self, n_layers, per_layer, fan, seed=0):
        self.w = S.Work()
        self.root = os.path.join(self.w.dir, 'p')
        os.makedirs(self.root)
        self.doc = S.big_project(self.root, n_layers, per_layer, fan, seed)

    def build(self, doc=None):
        return build.build(S.dumps(doc or self.doc), self.root)

    def close(self):
        self.w.close()


class AtTheLimit(unittest.TestCase):
    def test_twenty_layers_of_ten_boxes_with_hundreds_of_arrows_are_drawn_without_a_fault(self):
        p = Project(20, 10, 5)
        try:
            self.assertEqual((len(p.doc['layers']), len(p.doc['boxes'])), (rules.LIMITS['max_layers'], rules.LIMITS['max_boxes']))
            r = p.build()
            self.assertEqual(r['verdict'], 'verified')
            self.assertEqual(S.problems(r['svg']), [])
            self.assertLessEqual(max(r['size']), rules.LIMITS['max_canvas'])
        finally:
            p.close()

    def test_exactly_the_most_arrows_that_are_allowed_are_drawn(self):
        p = Project(20, 10, 5)
        try:
            doc = copy.deepcopy(p.doc)
            i = 0
            while len(doc['arrows']) < rules.LIMITS['max_arrows']:
                a = copy.deepcopy(doc['arrows'][i % 100])
                a['id'] += '-again%d' % i
                doc['arrows'].append(a)
                i += 1
            self.assertEqual(len(doc['arrows']), rules.LIMITS['max_arrows'])
            r = p.build(doc)
            self.assertEqual(r['verdict'], 'verified')
            self.assertEqual(S.problems(r['svg']), [])
        finally:
            p.close()

    def test_one_arrow_more_than_the_most_is_refused_before_the_code_is_read(self):
        p = Project(3, 4, 2)
        try:
            doc = copy.deepcopy(p.doc)
            for i in range(rules.LIMITS['max_arrows'] + 1):
                a = copy.deepcopy(doc['arrows'][0])
                a['id'] = 'x%d' % i
                doc['arrows'].append(a)
            with self.assertRaises(Refusal) as cm:
                p.build(doc)
            self.assertEqual(cm.exception.code, 'too-many-arrows')
            self.assertEqual(cm.exception.detail['found'], len(doc['arrows']))
        finally:
            p.close()

    def test_one_layer_more_or_one_box_more_than_the_most_is_refused(self):
        p = Project(20, 10, 1)
        try:
            doc = copy.deepcopy(p.doc)
            box = copy.deepcopy(doc['boxes'][0])
            box['id'] = 'one-more'
            doc['boxes'].append(box)
            with self.assertRaises(Refusal) as cm:
                p.build(doc)
            self.assertEqual(cm.exception.code, 'too-many-boxes')
            doc = copy.deepcopy(p.doc)
            doc['layers'].append({'id': 'l20', 'title': 'One more'})
            with self.assertRaises(Refusal) as cm:
                p.build(doc)
            self.assertEqual(cm.exception.code, 'too-many-layers')
        finally:
            p.close()

    def test_a_row_of_more_boxes_than_the_canvas_can_hold_is_refused_and_not_drawn(self):
        p = Project(1, 200, 0)
        try:
            with self.assertRaises(Refusal) as cm:
                p.build()
            self.assertEqual(cm.exception.code, 'canvas-too-large')
        finally:
            p.close()

    def test_a_row_of_sixty_boxes_is_drawn_within_the_canvas(self):
        p = Project(1, 60, 0)
        try:
            r = p.build()
            self.assertEqual(S.problems(r['svg']), [])
            self.assertLessEqual(r['size'][0], rules.LIMITS['max_canvas'])
        finally:
            p.close()

    def test_a_hundred_figures_are_drawn_and_one_more_is_refused(self):
        doc = copy.deepcopy(S.diagram('demo'))
        base = [f for f in doc['figures'] if f['id'] == 'f-mean'][0]
        doc['figures'] = []
        for i in range(rules.LIMITS['max_figures']):
            f = copy.deepcopy(base)
            f['id'] = 'f%d' % i
            f['label'] = 'f%d' % i
            doc['figures'].append(f)
        r = S.make('demo', doc)
        self.assertEqual(S.problems(r['svg']), [])
        f = copy.deepcopy(base)
        f['id'] = 'f-last'
        doc['figures'].append(f)
        with self.assertRaises(Refusal) as cm:
            S.make('demo', doc)
        self.assertEqual(cm.exception.code, 'too-many-figures')

    def test_a_label_of_the_longest_length_is_drawn_and_one_character_more_is_refused(self):
        d = copy.deepcopy(S.diagram('toy'))
        d['figures'][0]['label'] = 'x' * rules.LIMITS['max_label']
        self.assertEqual(S.problems(S.make('toy', d)['svg']), [])
        d['figures'][0]['label'] = 'x' * (rules.LIMITS['max_label'] + 1)
        with self.assertRaises(Refusal) as cm:
            S.make('toy', d)
        self.assertEqual(cm.exception.code, 'bad-label')

    def test_a_title_of_the_longest_length_is_drawn(self):
        d = copy.deepcopy(S.diagram('toy'))
        d['title'] = 'T' * rules.LIMITS['max_title']
        r = S.make('toy', d)
        self.assertEqual(S.problems(r['svg']), [])
        self.assertEqual(S.read_svg(r['svg'])['title'], d['title'])

    def test_three_figures_in_a_box_are_drawn_and_a_fourth_is_refused(self):
        d = copy.deepcopy(S.diagram('demo'))
        base = [f for f in d['figures'] if f['id'] == 'f-flow'][0]
        for i in range(2):
            f = copy.deepcopy(base)
            f['id'] = 'f-flow%d' % i
            d['figures'].append(f)
        r = S.make('demo', d)
        self.assertEqual(S.problems(r['svg']), [])
        texts = [b['texts'] for b in S.read_svg(r['svg'])['boxes'] if b['texts'][0]['text'] == 'pipeline'][0]
        self.assertEqual(len(texts), 4)
        f = copy.deepcopy(base)
        f['id'] = 'f-flow9'
        d['figures'].append(f)
        with self.assertRaises(Refusal) as cm:
            S.make('demo', d)
        self.assertEqual(cm.exception.code, 'too-many-figures')


class Wide(unittest.TestCase):
    def test_a_long_run_of_arrows_over_many_layers_makes_lanes_and_a_wide_drawing_that_is_still_checked(self):
        model, states = S.random_model(3, max_layers=1, max_row=1, max_arrows=0, max_figures=0)
        model['layers'] = [{'id': 'l%d' % i, 'title': 'L%d' % i} for i in range(20)]
        model['boxes'] = [{'id': 'b%d' % i, 'role': 'box', 'layer': i, 'label': 'box%d' % i, 'kind': 'definition', 'file': 'a.py', 'qualname': 'x',
                           'claim': {'type': 'defines'}} for i in range(20)]
        model['arrows'] = [{'id': 'a%d' % k, 'role': 'arrow', 'from': 'b0', 'to': 'b19', 'style': 'import-module', 'claim': {'type': 'imports', 'kind': 'module'}}
                           for k in range(200)]
        states = {i['id']: 'verified' for i in model['boxes'] + model['arrows']}
        try:
            d = layout.build(model, states, ['x'])
        except Refusal as e:
            self.assertEqual(e.code, 'canvas-too-large')
        else:
            self.assertLessEqual(d['width'], rules.LIMITS['max_canvas'])
            from engine_diagram import check
            check.check_drawing(d)

    def test_a_canvas_over_the_limit_in_height_is_refused(self):
        model, states = S.random_model(3, max_layers=1, max_row=1, max_arrows=0, max_figures=0)
        n = 400
        model['layers'] = [{'id': 'l%d' % i, 'title': 'L%d' % i} for i in range(n)]
        model['boxes'] = [{'id': 'b%d' % i, 'role': 'box', 'layer': i, 'label': 'box%d' % i, 'kind': 'definition', 'file': 'a.py', 'qualname': 'x',
                           'claim': {'type': 'defines'}} for i in range(n)]
        model['arrows'], model['figures'] = [], []
        states = {b['id']: 'verified' for b in model['boxes']}
        with self.assertRaises(Refusal) as cm:
            layout.build(model, states, ['x'])
        self.assertEqual(cm.exception.code, 'canvas-too-large')


if __name__ == '__main__':
    unittest.main()
