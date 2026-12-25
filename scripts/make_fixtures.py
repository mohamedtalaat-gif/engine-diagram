"""
Makes the fixtures of the tests from the package: the two made-up projects that are not copies of the toy project (a layered demo and a
project with a file that does not parse), the diagram files over the three projects, the SVG files that the tool writes from them, the
ledger of one of them, and the hash of the rules. With --check it writes nothing and says which file is not the file that the tool makes
now. MIT licence.
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from engine_diagram import build, draft, report  # noqa: E402

FIXTURES = os.path.join(ROOT, 'tests', 'fixtures')

DEMO = {
    'demo/__init__.py': '"""A made-up scoring service, the stand-in for a project of layers."""\n',
    'demo/cli.py': '''"""The command line of the demo."""
import sys

from demo.pipeline.runner import run_pipeline


def main(argv):
    results = [run_pipeline(arg) for arg in argv]
    return len(results)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
''',
    'demo/api.py': '''"""The service that answers one request."""
from demo import schema
from demo.pipeline.runner import run_pipeline


class Service:
    def handle(self, request):
        schema.validate(request)
        return run_pipeline(request)
''',
    'demo/schema.py': '''"""The form of a request."""


def validate(request):
    if not isinstance(request, str):
        raise ValueError('a request is text')
    return request
''',
    'demo/pipeline/__init__.py': '"""The steps from a request to a stored score."""\n',
    'demo/pipeline/runner.py': '''"""Runs the steps in order."""
from demo.features.build import build_features
from demo.scoring.model import Scorer
from demo.store.files import save


def run_pipeline(request):
    feats = build_features(request)
    value = Scorer().score(feats)
    save(request, value)
    return value
''',
    'demo/pipeline/stages.py': '''"""The names of the steps."""
from demo.util.text import clean

STAGES = ('features', 'score', 'store')


def stage_names():
    return [clean(s) for s in STAGES]
''',
    'demo/features/__init__.py': '"""What is read from a request."""\n',
    'demo/features/build.py': '''"""Builds the features of a request."""
from demo.features.rules import rule_names
from demo.util.maths import mean


def build_features(request):
    names = rule_names()
    return {name: mean([len(request), len(name)]) for name in names}
''',
    'demo/features/rules.py': '''"""The rules that make features."""
RULES = ('length', 'words', 'digits')


def rule_names():
    return list(RULES)


def count_rules():
    return len(RULES)
''',
    'demo/scoring/__init__.py': '"""How the features become one score."""\n',
    'demo/scoring/model.py': '''"""The scorer."""
from typing import TYPE_CHECKING

from demo.scoring.blend import blend
from demo.util.maths import clamp

if TYPE_CHECKING:
    from demo.pipeline.stages import stage_names


class Scorer:
    def score(self, feats):
        return clamp(blend(list(feats.values()), 0.6), 0, 100)

    def explain(self, request):
        from demo.store.files import load
        return load(request)
''',
    'demo/scoring/blend.py': '''"""The blend of the largest feature and the mean."""
from demo.util.maths import mean


def blend(values, weight):
    return weight * max(values) + (1 - weight) * mean(values)
''',
    'demo/store/__init__.py': '"""Where scores are kept."""\n',
    'demo/store/files.py': '''"""Keeps a score under the cleaned request."""
from demo.util.text import clean

_DB = {}


def save(request, value):
    _DB[clean(request)] = value


def load(request):
    return _DB.get(clean(request))
''',
    'demo/util/__init__.py': '"""Small helpers."""\n',
    'demo/util/maths.py': '''"""Arithmetic helpers."""


def mean(values):
    return sum(values) / len(values)


def clamp(x, low, high):
    return max(low, min(high, x))
''',
    'demo/util/text.py': '''"""Text helpers."""


def clean(text):
    return ' '.join(text.split()).lower()
''',
    'data/summary.json': '{"mean_score": 0.62, "rows": 120}\n',
}

ODD = {
    'odd/__init__.py': '"""A made-up project with files that code-facts cannot fully read."""\n',
    'odd/good.py': '''"""A file that reads fine."""


def fine():
    return 1


def other():
    return fine()
''',
    'odd/broken.py': 'def broken(:\n    pass\n',
    'odd/twice.py': '''"""A class name that is bound twice in one scope."""


class Twice:
    first = 1


class Twice:
    second = 2
''',
    'odd/dynamic.py': '''"""A caller whose call is left open."""
from odd.good import fine


def target():
    return 2


def dynamic(obj):
    return obj.run()
''',
    'data/table.xlsx': 'not a table that is read\n',
}


def tree(root, files):
    for rel, text in files.items():
        path = os.path.join(root, *rel.split('/'))
        yield path, text.encode('utf-8')


def _diagram(title, block, layers, boxes, arrows=(), figures=()):
    return {'format': 'engine-diagram/1', 'title': title, 'repository': block['repository'], 'analysis': block['analysis'],
            'layers': [{'id': i, 'title': t} for i, t in layers], 'boxes': list(boxes), 'arrows': list(arrows), 'figures': list(figures)}


def toy_diagram(root):
    block = draft.repository(root)
    boxes = [draft.box(root, 'b-main', 'l-entry', 'run.py', 'main'),
             draft.box(root, 'b-engine', 'l-engine', 'toy/scoring.py', 'ScoringEngine'),
             draft.box(root, 'b-validator', 'l-parts', 'toy/validate.py', 'Validator'),
             draft.box(root, 'b-desc', 'l-parts', 'toy/descriptors.py', 'DescriptorEngine'),
             draft.box(root, 'b-render', 'l-parts', 'toy/report.py', 'render'),
             draft.box(root, 'b-clamp', 'l-parts', 'toy/util.py', 'clamp')]
    imp = [('a1', 'main', 'engine', 'run.py', 'toy/scoring.py'), ('a2', 'main', 'validator', 'run.py', 'toy/validate.py'),
           ('a3', 'main', 'render', 'run.py', 'toy/report.py'), ('a4', 'engine', 'desc', 'toy/scoring.py', 'toy/descriptors.py'),
           ('a5', 'engine', 'clamp', 'toy/scoring.py', 'toy/util.py'), ('a6', 'engine', 'validator', 'toy/scoring.py', 'toy/validate.py'),
           ('a7', 'engine', 'render', 'toy/scoring.py', 'toy/report.py'), ('a8', 'desc', 'clamp', 'toy/descriptors.py', 'toy/util.py'),
           ('a9', 'render', 'clamp', 'toy/report.py', 'toy/util.py')]
    arrows = [draft.arrow(root, i, 'b-' + a, 'b-' + b, 'imports', fa, fb) for i, a, b, fa, fb in imp]
    arrows.append(draft.arrow(root, 'c1', 'b-main', 'b-engine', 'calls', 'run.py', 'toy/scoring.py', 'main', 'ScoringEngine'))
    arrows.append(draft.arrow(root, 'c2', 'b-main', 'b-validator', 'calls', 'run.py', 'toy/validate.py', 'main', 'Validator'))
    figures = [{'id': 'f-auc', 'label': 'AUC of the run', 'claim': {'type': 'value', 'file': 'data/summary.json', 'pointer': '/model/auc',
                                                                  'compare': 'number', 'expected': '0.8734'}}]
    return _diagram('How the toy scorer is put together', block, [('l-entry', 'Entry'), ('l-engine', 'Engine'), ('l-parts', 'Parts')], boxes, arrows, figures)


def reversed_diagram(toy):
    d = json.loads(json.dumps(toy))
    d['title'] = 'The same scorer with the layers turned over'
    d['layers'] = list(reversed(d['layers']))
    return d


def false_diagram(toy):
    """The toy diagram with two claims that do not hold: an import that is not there, and a box whose lines do not hash to the hash given."""
    d = json.loads(json.dumps(toy))
    d['title'] = 'A diagram with claims that do not hold'
    d['arrows'].append({'id': 'a-false', 'from': 'b-main', 'to': 'b-clamp', 'claim': {'type': 'imports', 'from': 'run.py', 'to': 'toy/util.py', 'kind': 'module'}})
    d['boxes'][2]['claim']['range_sha256'] = '0' * 64
    return d


def demo_diagram(root):
    block = draft.repository(root)
    boxes = [draft.box(root, 'b-main', 'l-ui', 'demo/cli.py', 'main'),
             draft.box(root, 'b-service', 'l-ui', 'demo/api.py', 'Service'),
             draft.folder(root, 'b-pipeline', 'l-flow', 'demo/pipeline/'),
             draft.folder(root, 'b-features', 'l-models', 'demo/features/'),
             draft.folder(root, 'b-scoring', 'l-models', 'demo/scoring/'),
             draft.folder(root, 'b-store', 'l-base', 'demo/store/'),
             draft.folder(root, 'b-util', 'l-base', 'demo/util/'),
             draft.box(root, 'b-validate', 'l-base', 'demo/schema.py', 'validate')]
    runner = 'demo/pipeline/runner.py'
    arrows = [
        draft.arrow(root, 'a-main-flow', 'b-main', 'b-pipeline', 'imports', 'demo/cli.py', runner),
        draft.arrow(root, 'a-service-flow', 'b-service', 'b-pipeline', 'imports', 'demo/api.py', runner),
        draft.arrow(root, 'a-service-validate', 'b-service', 'b-validate', 'imports', 'demo/api.py', 'demo/schema.py'),
        draft.arrow(root, 'a-flow-features', 'b-pipeline', 'b-features', 'imports', runner, 'demo/features/build.py'),
        draft.arrow(root, 'a-flow-scoring', 'b-pipeline', 'b-scoring', 'imports', runner, 'demo/scoring/model.py'),
        draft.arrow(root, 'a-flow-store', 'b-pipeline', 'b-store', 'imports', runner, 'demo/store/files.py'),
        draft.arrow(root, 'a-features-util', 'b-features', 'b-util', 'imports', 'demo/features/build.py', 'demo/util/maths.py'),
        draft.arrow(root, 'a-scoring-util', 'b-scoring', 'b-util', 'imports', 'demo/scoring/model.py', 'demo/util/maths.py'),
        draft.arrow(root, 'a-store-util', 'b-store', 'b-util', 'imports', 'demo/store/files.py', 'demo/util/text.py'),
        draft.arrow(root, 'a-scoring-store', 'b-scoring', 'b-store', 'imports', 'demo/scoring/model.py', 'demo/store/files.py'),
        draft.arrow(root, 'a-scoring-flow', 'b-scoring', 'b-pipeline', 'imports', 'demo/scoring/model.py', 'demo/pipeline/stages.py'),
        draft.arrow(root, 'c-main-flow', 'b-main', 'b-pipeline', 'calls', 'demo/cli.py', runner, 'main', 'run_pipeline'),
        draft.arrow(root, 'c-service-flow', 'b-service', 'b-pipeline', 'calls', 'demo/api.py', runner, 'Service.handle', 'run_pipeline'),
    ]
    figures = [draft.figure(root, 'f-flow', 'functions', 'functions', 'demo/pipeline/', 'b-pipeline'),
               draft.figure(root, 'f-features', 'functions', 'functions', 'demo/features/', 'b-features'),
               draft.figure(root, 'f-scoring', 'functions', 'functions', 'demo/scoring/', 'b-scoring'),
               draft.figure(root, 'f-store', 'functions', 'functions', 'demo/store/', 'b-store'),
               draft.figure(root, 'f-util', 'functions', 'functions', 'demo/util/', 'b-util'),
               {'id': 'f-mean', 'label': 'mean score of the stored rows', 'claim': {'type': 'value', 'file': 'data/summary.json', 'pointer': '/mean_score',
                                                                                    'compare': 'number', 'expected': '0.62'}}]
    layers = [('l-ui', 'Interface'), ('l-flow', 'Pipeline'), ('l-models', 'Models'), ('l-base', 'Foundations')]
    return _diagram('How the demo service works', block, layers, boxes, arrows, figures)


def odd_diagram(root):
    block = draft.repository(root)
    lines = ODD['odd/twice.py'].split('\n')
    twice = hashlib.sha256('\n'.join(lines[3:5]).encode('utf-8')).hexdigest()
    boxes = [draft.box(root, 'b-fine', 'l-one', 'odd/good.py', 'fine'),
             {'id': 'b-twice', 'layer': 'l-one', 'label': 'Twice', 'claim': {'type': 'defines', 'file': 'odd/twice.py', 'qualname': 'Twice', 'kind': 'class',
                                                                              'lines': [4, 5], 'range_sha256': twice}},
             draft.box(root, 'b-dynamic', 'l-one', 'odd/dynamic.py', 'dynamic'),
             draft.folder(root, 'b-odd', 'l-two', 'odd/'),
             draft.box(root, 'b-target', 'l-two', 'odd/dynamic.py', 'target')]
    arrows = [draft.arrow(root, 'a-dynamic-fine', 'b-dynamic', 'b-fine', 'imports', 'odd/dynamic.py', 'odd/good.py'),
              {'id': 'c-open', 'from': 'b-dynamic', 'to': 'b-target', 'claim': {'type': 'calls', 'file': 'odd/dynamic.py', 'caller': 'dynamic',
                                                                                'to': {'file': 'odd/dynamic.py', 'qualname': 'target'}}}]
    figures = [{'id': 'f-odd', 'label': 'functions', 'box': 'b-odd', 'claim': {'type': 'count', 'of': 'functions', 'equals': 6, 'where': {'path_prefix': ['odd/']}}},
               {'id': 'f-xlsx', 'label': 'rows in the table', 'claim': {'type': 'value', 'file': 'data/table.xlsx', 'row': 1, 'column': 'a', 'compare': 'text', 'expected': '1'}}]
    return _diagram('A project that is only partly read', block, [('l-one', 'One'), ('l-two', 'Two')], boxes, arrows, figures)


def dump(obj):
    return (json.dumps(obj, indent=1, sort_keys=True) + '\n').encode('ascii')


def outputs():
    """{path: bytes} of every fixture that this script makes."""
    out = {}
    toy_root = os.path.join(FIXTURES, 'repo')
    demo_root = os.path.join(FIXTURES, 'repo_demo')
    odd_root = os.path.join(FIXTURES, 'repo_odd')
    toy = toy_diagram(toy_root)
    diagrams = {'toy': (toy, toy_root), 'toy-reversed': (reversed_diagram(toy), toy_root), 'toy-false': (false_diagram(toy), toy_root),
                'demo': (demo_diagram(demo_root), demo_root), 'odd': (odd_diagram(odd_root), odd_root)}
    for name, (doc, root) in diagrams.items():
        raw = dump(doc)
        out[os.path.join(FIXTURES, 'diagrams', name + '.json')] = raw
        themes = ('auto', 'light', 'dark') if name == 'toy' else ('auto',)
        for theme in themes:
            r = build.build(raw, root, theme)
            if r['svg'] is not None:
                out[os.path.join(FIXTURES, 'golden', '%s.%s.svg' % (name, theme))] = r['svg']
            if name in ('toy', 'odd') and theme == 'auto':
                out[os.path.join(FIXTURES, 'golden', name + '.ledger.json')] = report.canonical(r['ledger']) + b'\n'
    out[os.path.join(ROOT, 'tests', 'rules_sha256.txt')] = (report.rules_sha256() + '\n').encode('ascii')
    return out


def trees():
    """{path: bytes} of the files of the two made-up projects, which the diagrams are made from."""
    out = {}
    for name, files in (('repo_demo', DEMO), ('repo_odd', ODD)):
        for path, data in tree(os.path.join(FIXTURES, name), files):
            out[path] = data
    return out


def main(argv):
    check = '--check' in argv
    made = trees()
    if not check:
        for path, data in made.items():
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as f:
                f.write(data)
    made.update(outputs())
    bad = 0
    for path, data in sorted(made.items()):
        rel = os.path.relpath(path, ROOT)
        try:
            with open(path, 'rb') as f:
                same = f.read() == data
        except OSError:
            same = False
        if check:
            if not same:
                print('differs: %s' % rel)
                bad += 1
        elif not same:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'wb') as f:
                f.write(data)
            print('written: %s' % rel)
    if check:
        print('%d files, %d differ' % (len(made), bad))
        return 1 if bad else 0
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
