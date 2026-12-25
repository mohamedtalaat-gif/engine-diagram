"""The cross check of the drawing against a reading of the imports that shares no code with the tool, tried on the made-up projects and on small
projects whose imports are known."""
import ast
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import cross_check as cc  # noqa: E402

from . import support as S  # noqa: E402


def edges(files):
    """{file: set of the files that it imports} for a dictionary of {path: source}."""
    mods = cc.module_names(sorted(files))
    return {f: cc.targets(None, f, ast.parse(src), mods) for f, src in files.items()}


class Resolver(unittest.TestCase):
    def test_an_import_of_a_module_names_the_longest_module_of_the_folder(self):
        e = edges({'p/__init__.py': '', 'p/a.py': 'import p.b.c\nimport os', 'p/b/__init__.py': '', 'p/b/c.py': ''})
        self.assertEqual(e['p/a.py'], {'p/b/c.py'})

    def test_an_import_of_a_package_names_its_init_file(self):
        e = edges({'p/__init__.py': '', 'p/a.py': 'import p', 'p/b/__init__.py': ''})
        self.assertEqual(e['p/a.py'], {'p/__init__.py'})

    def test_a_from_import_of_names_that_are_modules_names_those_modules_and_not_the_package(self):
        e = edges({'p/__init__.py': '', 'p/a.py': 'from p import b, c', 'p/b.py': '', 'p/c.py': ''})
        self.assertEqual(e['p/a.py'], {'p/b.py', 'p/c.py'})

    def test_a_from_import_of_a_name_that_is_not_a_module_names_the_package_and_the_modules_beside_it(self):
        e = edges({'p/__init__.py': 'x = 1', 'p/a.py': 'from p import b, x', 'p/b.py': ''})
        self.assertEqual(e['p/a.py'], {'p/__init__.py', 'p/b.py'})

    def test_a_star_import_names_the_package(self):
        e = edges({'p/__init__.py': '', 'p/a.py': 'from p import *'})
        self.assertEqual(e['p/a.py'], {'p/__init__.py'})

    def test_a_relative_import_is_resolved_from_the_package_of_the_file(self):
        e = edges({'p/__init__.py': '', 'p/a.py': 'from . import b\nfrom .c import f\nfrom .. import zzz', 'p/b.py': '', 'p/c.py': 'def f(): pass',
                   'p/q/__init__.py': '', 'p/q/d.py': 'from .. import b\nfrom ..c import f\nfrom . import e', 'p/q/e.py': ''})
        self.assertEqual(e['p/a.py'], {'p/b.py', 'p/c.py'})
        self.assertEqual(e['p/q/d.py'], {'p/b.py', 'p/c.py', 'p/q/e.py'})

    def test_a_relative_import_that_leaves_the_folder_names_nothing(self):
        e = edges({'p/__init__.py': '', 'p/a.py': 'from ... import x\nfrom .... import y'})
        self.assertEqual(e['p/a.py'], set())

    def test_an_import_inside_a_function_or_a_condition_counts_as_well(self):
        e = edges({'p/__init__.py': '', 'p/a.py': 'def f():\n    import p.b\nif 1:\n    from p import c', 'p/b.py': '', 'p/c.py': ''})
        self.assertEqual(e['p/a.py'], {'p/b.py', 'p/c.py'})

    def test_a_file_does_not_import_itself(self):
        e = edges({'p/__init__.py': '', 'p/a.py': 'import p.a\nfrom p import a'})
        self.assertEqual(e['p/a.py'], set())

    def test_the_first_def_of_a_file_is_the_first_def_or_class_at_its_top(self):
        src = 'import os\nx = 1\n\n\nclass A:\n    def m(self):\n        pass\n\n\ndef f():\n    pass\n'
        name, kind, a, b, h = cc.first_def(ast.parse(src), cc.lines_of(src.encode()))
        self.assertEqual((name, kind, a, b), ('A', 'class', 5, 7))
        self.assertIsNone(cc.first_def(ast.parse('x = 1\n'), ['x = 1']))


class Packages(unittest.TestCase):
    def test_the_made_up_packages_agree(self):
        for src, name, boxes, arrows in ((os.path.join(S.DEMO, 'demo'), 'demo', 8, None), (os.path.join(S.TOY, 'toy'), 'toy', None, None)):
            with tempfile.TemporaryDirectory() as work:
                lines, ok, counts = cc.check_package(src, work, name)
            with self.subTest(name):
                self.assertTrue(ok, lines)
                self.assertTrue(lines[0].endswith('(agrees)'), lines)
                if boxes:
                    self.assertGreaterEqual(counts[1], 1)

    def test_a_package_with_a_cycle_a_nested_folder_and_a_deferred_import_is_drawn_and_agrees(self):
        w = S.Work()
        try:
            root = os.path.join(w.dir, 'src')
            for rel, text in (('pk/__init__.py', 'from . import a\n'), ('pk/a.py', 'from pk import b\n\n\ndef fa():\n    return b.fb()\n'),
                              ('pk/b.py', 'def fb():\n    from pk import a\n    return a\n'), ('pk/sub/__init__.py', 'import pk.a\n\n\ndef g():\n    pass\n'),
                              ('pk/sub/c.py', 'from .. import b\nimport pk.sub\n\n\ndef h():\n    pass\n')):
                os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
                with open(os.path.join(root, rel), 'w') as f:
                    f.write(text)
            os.makedirs(w.path('work'))
            lines, ok, counts = cc.check_package(os.path.join(root, 'pk'), w.path('work'), 'pk')
            self.assertTrue(ok, lines)
            self.assertEqual(counts[1], 4)
            self.assertGreaterEqual(counts[2], 5)
        finally:
            w.close()

    def test_a_package_whose_files_have_long_paths_is_drawn_with_short_ids_and_agrees(self):
        w = S.Work()
        try:
            root = os.path.join(w.dir, 'src')
            deep = 'pk/' + '/'.join('folder_with_a_long_name_%d' % i for i in range(3))
            for rel, text in (('pk/__init__.py', ''), (deep + '/__init__.py', ''), (deep + '/first_module_with_a_long_name.py', 'def one():\n    pass\n'),
                              (deep + '/second_module_with_a_long_name.py', 'from . import first_module_with_a_long_name\n\n\ndef two():\n    pass\n')):
                os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
                with open(os.path.join(root, rel), 'w') as f:
                    f.write(text)
            self.assertGreater(len(deep + '/second_module_with_a_long_name'), 80)
            os.makedirs(w.path('work'))
            info = cc.draw_package(os.path.join(root, 'pk'), w.path('work'))
            self.assertTrue(info['arrows'])
            self.assertTrue(all(len(i['id']) <= 80 for i in info['boxes'] + info['arrows']))
            os.makedirs(w.path('work2'))
            lines, ok, counts = cc.check_package(os.path.join(root, 'pk'), w.path('work2'), 'pk')
            self.assertTrue(ok, lines)
            self.assertGreaterEqual(counts[2], 1)
        finally:
            w.close()

    def test_a_package_whose_import_is_not_verified_as_any_kind_is_reported_as_differing(self):
        original = cc.try_kinds
        cc.try_kinds = lambda info: {pair: None for f in info['edges'] for pair in [(f, t) for t in info['edges'][f]]}
        try:
            with tempfile.TemporaryDirectory() as work:
                lines, ok, counts = cc.check_package(os.path.join(S.DEMO, 'demo'), work, 'demo')
        finally:
            cc.try_kinds = original
        self.assertFalse(ok)
        self.assertTrue(any('not verified as any kind' in l for l in lines), lines)

    def test_the_layers_follow_the_length_of_the_longest_path_and_an_edge_that_closes_a_cycle_points_up(self):
        with tempfile.TemporaryDirectory() as work:
            info = cc.draw_package(os.path.join(S.DEMO, 'demo'), work)
        index = {l['id']: i for i, l in enumerate(info['layers'])}
        layer = {b['id']: index[b['layer']] for b in info['boxes']}
        self.assertEqual(sorted(set(layer.values())), list(range(len(info['layers']))))
        up = [a['id'] for a in info['arrows'] if layer[a['to']] <= layer[a['from']]]
        self.assertLessEqual(len(up), 1, up)
        self.assertGreaterEqual(len(info['layers']), 3)


if __name__ == '__main__':
    unittest.main()
