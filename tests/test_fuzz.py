"""A seeded fuzz run. The diagram files of the fixtures are changed at random, as parsed documents and as bytes, and every change is built. The
result is a refusal with a code of the closed list, or a drawing that the reader of the tests finds free of faults. An exception that is not a refusal
is a failure. The seeds are written in the file, so that a failure can be made again."""
import copy
import json
import random
import unittest

from engine_diagram import build, rules
from engine_diagram.errors import Refusal

from . import support as S

SEEDS = 1500
WEIRD = [None, True, False, 0, -1, 1, 2 ** 70, '', ' ', 'x', 'x' * 300, '\u00e9', '\u202e', '../x', [], [1], {}, {'a': 1}, [[]], '0' * 64, 'ab' * 40, 'run.py', 'toy/']


def paths(node, prefix=()):
    """Every place in a document: the tuples of keys and indexes that lead to a value."""
    yield prefix
    if isinstance(node, dict):
        for k, v in node.items():
            yield from paths(v, prefix + (k,))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from paths(v, prefix + (i,))


def get(doc, path):
    for k in path:
        doc = doc[k]
    return doc


def mutate(doc, rnd):
    """A copy of the document with one to three random changes."""
    doc = copy.deepcopy(doc)
    for _ in range(rnd.randint(1, 3)):
        where = [p for p in paths(doc) if p]
        if not where:
            break
        path = rnd.choice(where)
        parent = get(doc, path[:-1])
        key = path[-1]
        op = rnd.choice(['delete', 'set', 'set', 'swap-type', 'duplicate', 'rename', 'copy-from'])
        if op == 'delete':
            del parent[key]
        elif op == 'set':
            parent[key] = rnd.choice(WEIRD)
        elif op == 'swap-type':
            v = parent[key]
            parent[key] = [v] if not isinstance(v, list) else (v[0] if v else {})
        elif op == 'duplicate' and isinstance(parent, list):
            parent.insert(key, copy.deepcopy(parent[key]))
        elif op == 'rename' and isinstance(parent, dict):
            parent[str(key) + 'x'] = parent.pop(key)
        elif op == 'copy-from':
            other = rnd.choice(where)
            try:
                parent[key] = copy.deepcopy(get(doc, other))
            except (KeyError, IndexError, TypeError):
                pass
    return doc


def mutate_bytes(raw, rnd):
    raw = bytearray(raw)
    for _ in range(rnd.randint(1, 4)):
        op = rnd.choice(['flip', 'delete', 'insert', 'truncate', 'repeat'])
        if not raw:
            break
        i = rnd.randrange(len(raw))
        if op == 'flip':
            raw[i] ^= 1 << rnd.randrange(8)
        elif op == 'delete':
            del raw[i:i + rnd.randint(1, 8)]
        elif op == 'insert':
            raw[i:i] = bytes(rnd.randrange(256) for _ in range(rnd.randint(1, 4)))
        elif op == 'truncate':
            del raw[i:]
        else:
            raw[i:i] = raw[i:i + 20]
    return bytes(raw)


class Fuzz(unittest.TestCase):
    def check(self, raw, root, label):
        try:
            r = build.build(raw, root)
        except Refusal as e:
            self.assertIn(e.code, rules.CODES, label)
            return 'refused'
        except Exception as e:
            self.fail('%s raised %s: %s' % (label, type(e).__name__, str(e)[:200]))
        if r['svg'] is None:
            self.assertEqual(r['verdict'], 'failed', label)
            return 'failed'
        self.assertEqual(S.problems(r['svg']), [], label)
        return 'drawn'

    def test_documents_that_are_changed_at_random(self):
        names = ['toy', 'toy-reversed', 'demo', 'odd']
        counts = {'refused': 0, 'failed': 0, 'drawn': 0}
        for seed in range(SEEDS):
            rnd = random.Random(seed)
            name = names[seed % len(names)]
            doc = mutate(S.diagram(name), rnd)
            try:
                raw = json.dumps(doc).encode('utf-8')
            except (TypeError, ValueError):
                continue
            counts[self.check(raw, S.ROOTS[name], 'seed %d (%s)' % (seed, name))] += 1
        self.assertGreater(counts['refused'], 100)
        self.assertGreater(counts['drawn'] + counts['failed'], 20)

    def test_bytes_that_are_changed_at_random(self):
        names = ['toy', 'demo', 'odd']
        for seed in range(SEEDS):
            rnd = random.Random(10 ** 6 + seed)
            name = names[seed % len(names)]
            raw = mutate_bytes(S.file_bytes(S.diagram_path(name)), rnd)
            self.check(raw, S.ROOTS[name], 'byte seed %d (%s)' % (seed, name))

    def test_the_folder_is_changed_at_random_and_the_diagram_stays(self):
        import os
        for seed in range(60):
            rnd = random.Random(2 * 10 ** 6 + seed)
            w = S.Work(S.DEMO)
            try:
                files = sorted(os.path.join(r, f) for r, _, fs in os.walk(w.root) for f in fs if f.endswith('.py'))
                path = rnd.choice(files)
                data = S.file_bytes(path)
                op = rnd.choice(['truncate', 'flip', 'delete-file', 'append', 'empty'])
                if op == 'truncate':
                    data = data[:rnd.randrange(len(data))]
                elif op == 'flip':
                    b = bytearray(data)
                    b[rnd.randrange(len(b))] ^= 0x20
                    data = bytes(b)
                elif op == 'append':
                    data += b'\nx = ('
                elif op == 'empty':
                    data = b''
                if op == 'delete-file':
                    os.unlink(path)
                else:
                    with open(path, 'wb') as f:
                        f.write(data)
                self.check(S.file_bytes(S.diagram_path('demo')), w.root, 'folder seed %d (%s)' % (seed, op))
            finally:
                w.close()

    def test_arguments_that_are_chosen_at_random_give_a_status_of_the_list(self):
        words = ['build', 'check', 'draft', 'box', 'folder', 'arrow', 'figure', 'repository', '--root', '--out', '--theme', '--json', '--ledger', '--id',
                 '--layer', '--of', '--label', 'x', 'dark', 'files', 'toy/', 'run.py', S.TOY, S.diagram_path('toy'), '-1', '0', '--version', '--help']
        for seed in range(300):
            rnd = random.Random(3 * 10 ** 6 + seed)
            argv = [rnd.choice(words) for _ in range(rnd.randint(0, 7))]
            if '--help' in argv:
                continue
            code, text, err = S.run(argv)
            self.assertIn(code, (0, 1, 2, 3), argv)

    def test_random_models_for_the_layout_are_drawn_without_a_fault_for_a_few_thousand_seeds(self):
        from engine_diagram import check, layout, svg
        for seed in range(1000, 1600):
            model, states = S.random_model(seed, max_layers=7, max_row=7, max_arrows=30)
            data = svg.render(layout.build(model, states, ['x']), model, states, {'a': 1}, 'auto', 'x')
            self.assertEqual(S.problems(data), [], seed)
            check.check_drawing(layout.build(model, states, ['x']))


if __name__ == '__main__':
    unittest.main()
