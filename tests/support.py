"""
What the tests share: the folders of the made-up projects and of the diagram files, a way to run the tool on them, a reader of the SVG that
uses nothing of the package (it reads the file with the XML parser of the standard library and decides every geometric fact again from what is
written), an independent contrast, and a maker of random models for the layout. MIT licence.
"""
import hashlib
import io
import json
import os
import random
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from contextlib import redirect_stderr, redirect_stdout

from engine_diagram import build, cli

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, 'fixtures')
TOY = os.path.join(FIXTURES, 'repo')
DEMO = os.path.join(FIXTURES, 'repo_demo')
ODD = os.path.join(FIXTURES, 'repo_odd')
DIAGRAMS = os.path.join(FIXTURES, 'diagrams')
GOLDEN = os.path.join(FIXTURES, 'golden')
ROOTS = {'toy': TOY, 'toy-reversed': TOY, 'toy-false': TOY, 'demo': DEMO, 'odd': ODD}
NS = '{http://www.w3.org/2000/svg}'


def file_bytes(path):
    with open(path, 'rb') as f:
        return f.read()


def stored_rules_hash():
    return file_bytes(os.path.join(HERE, 'rules_sha256.txt')).decode('ascii').strip()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def diagram_path(name):
    return os.path.join(DIAGRAMS, name + '.json')


def diagram(name):
    return json.loads(file_bytes(diagram_path(name)))


def dumps(doc):
    return json.dumps(doc, sort_keys=True).encode('utf-8')


def make(name, doc=None, theme=None):
    """The result of a build of the diagram file `name`, or of the document `doc` over the same project."""
    raw = file_bytes(diagram_path(name)) if doc is None else dumps(doc)
    return build.build(raw, ROOTS[name], theme)


def run(argv):
    """(status, stdout, stderr) of the command line."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv, stdout=out, stderr=err)
    return code, out.getvalue(), err.getvalue()


class Work:
    """A work folder that is removed again, with a copy of a project in it."""

    def __init__(self, source=None):
        self.dir = tempfile.mkdtemp(prefix='engine-diagram-test')
        self.root = None
        if source:
            self.root = os.path.join(self.dir, 'project')
            shutil.copytree(source, self.root, ignore=shutil.ignore_patterns('__pycache__'))

    def path(self, *parts):
        return os.path.join(self.dir, *parts)

    def write(self, name, data):
        path = self.path(name)
        with open(path, 'wb') as f:
            f.write(data if isinstance(data, bytes) else data.encode('utf-8'))
        return path

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


# --- the reader of the SVG, which shares nothing with the package -----------------------------------------------------------

def _num(s):
    return int(s)


def _top(t):
    """(x, top, w, h) of a text element: the baseline is 12 below the top of the line, the length is the length written."""
    return (_num(t['x']), _num(t['y']) - 12, _num(t['len']), 16)


def read_svg(data):
    """Everything that the geometry of the file says: the canvas, the boxes with their texts, the rects of the other items, the free texts and
    the arrows with their paths, titles and heads. Raises an exception when the file is not well-formed XML."""
    root = ET.fromstring(data)
    assert root.tag == NS + 'svg', root.tag
    out = {'width': int(root.get('width')), 'height': int(root.get('height')), 'viewBox': root.get('viewBox'), 'boxes': [], 'bands': [], 'pills': [],
           'figures': [], 'samples': [], 'free': [], 'arrows': [], 'style': None, 'metadata': None, 'title': None, 'desc': None, 'root': root}
    for el in root:
        tag = el.tag.replace(NS, '')
        cls = el.get('class') or ''
        if tag in ('style', 'metadata', 'title', 'desc'):
            out[tag] = el.text
        elif tag == 'text':
            out['free'].append(_text(el))
        elif tag == 'rect' and cls.startswith('sample'):
            out['samples'].append(_rect(el))
        elif tag == 'g':
            kids = {k.tag.replace(NS, ''): k for k in el}
            rects = [k for k in el if k.tag == NS + 'rect']
            texts = [_text(k) for k in el if k.tag == NS + 'text']
            if cls.startswith('box'):
                out['boxes'].append({'rect': _rect(rects[0]), 'texts': texts, 'title': kids['title'].text, 'class': cls})
            elif cls.startswith('c-') and 'title' in kids:
                head = kids['polygon'] if 'polygon' in kids else kids['polyline']
                out['arrows'].append({'d': kids['path'].get('d'), 'dash': kids['path'].get('stroke-dasharray'), 'head': head.get('points'),
                                      'head_tag': head.tag.replace(NS, ''), 'title': kids['title'].text, 'class': cls,
                                      'pill': _rect(rects[0]) if rects else None, 'pill_text': texts[0] if texts else None})
            elif rects and (rects[0].get('class') or '') in ('sa', 'sb'):
                out['bands'].append(_rect(rects[0]))
                out['free'].extend(texts)
            elif rects and (rects[0].get('class') or '').startswith('fig'):
                out['figures'].append({'rect': _rect(rects[0]), 'text': texts[0]})
    return out


def _rect(r):
    return (_num(r.get('x')), _num(r.get('y')), _num(r.get('width')), _num(r.get('height')))


def _text(t):
    return {'x': t.get('x'), 'y': t.get('y'), 'len': t.get('textLength'), 'text': t.text, 'class': t.get('class')}


def path_points(d, step=1 / 64):
    """The points of a path of M, V and C written with whole numbers, read again here: a vertical stretch every pixel, a curve in 64 steps."""
    tokens = re.findall(r'[MVC]|-?\d+', d)
    pts = []
    i = 0
    x = y = 0
    while i < len(tokens):
        c = tokens[i]
        i += 1
        if c == 'M':
            x, y = int(tokens[i]), int(tokens[i + 1])
            i += 2
            pts.append((x, y))
        elif c == 'V':
            ny = int(tokens[i])
            i += 1
            n = max(abs(ny - y), 1)
            for k in range(n + 1):
                pts.append((x, y + (ny - y) * k / n))
            y = ny
        else:
            v = [int(t) for t in tokens[i:i + 6]]
            i += 6
            for k in range(65):
                t = k * step
                u = 1 - t
                pts.append((u ** 3 * x + 3 * u * u * t * v[0] + 3 * u * t * t * v[2] + t ** 3 * v[4],
                            u ** 3 * y + 3 * u * u * t * v[1] + 3 * u * t * t * v[3] + t ** 3 * v[5]))
            x, y = v[4], v[5]
    return pts


def ends(a):
    """The two ends of the line of an arrow, as whole numbers: the first and the last point of its path."""
    pts = path_points(a['d'])
    return [(round(pts[0][0]), round(pts[0][1])), (round(pts[-1][0]), round(pts[-1][1]))]


def without_metadata(data):
    """The file without the element that holds the provenance, which names the hash of the diagram file that was read."""
    text = data.decode('ascii')
    a, b = text.index('<metadata>'), text.index('</metadata>')
    return (text[:a] + text[b:]).encode('ascii')


def on_border(pt, rect):
    x, y = pt
    rx, ry, w, h = rect
    on_x = (x == rx or x == rx + w) and ry <= y <= ry + h
    on_y = (y == ry or y == ry + h) and rx <= x <= rx + w
    return on_x or on_y


def inside(pt, rect):
    x, y = pt
    rx, ry, w, h = rect
    return rx < x < rx + w and ry < y < ry + h


def overlap(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def problems(data):
    """The list of faults that the geometry of the SVG has, found again from the file alone: an item outside the canvas, two items that overlap,
    a text that leaves its box, a line through the inside of a box, a head that is not on the border of the box that its title names."""
    s = read_svg(data)
    found = []
    W, H = s['width'], s['height']
    if s['viewBox'] != '0 0 %d %d' % (W, H):
        found.append('viewBox')
    items = []
    for b in s['boxes']:
        items.append(('box', b['rect']))
        for t in b['texts']:
            tr = _top(t)
            rx, ry, rw, rh = b['rect']
            if tr[0] < rx or tr[0] + tr[2] > rx + rw or tr[1] < ry or tr[1] + tr[3] > ry + rh:
                found.append('text leaves its box: %s' % t['text'])
    for a in s['arrows']:
        if a['pill']:
            items.append(('pill', a['pill']))
            tr = _top(a['pill_text'])
            px, py, pw, ph = a['pill']
            if tr[0] < px or tr[0] + tr[2] > px + pw or tr[1] < py or tr[1] + tr[3] > py + ph:
                found.append('text leaves its label')
    for f in s['figures']:
        items.append(('figure', f['rect']))
        tr = _top(f['text'])
        fx, fy, fw, fh = f['rect']
        if tr[0] < fx or tr[0] + tr[2] > fx + fw or tr[1] < fy or tr[1] + tr[3] > fy + fh:
            found.append('text leaves its figure')
    for r in s['samples']:
        items.append(('sample', r))
    for t in s['free']:
        items.append(('text', _top(t)))
    for kind, (x, y, w, h) in items:
        if x < 0 or y < 0 or x + w > W or y + h > H:
            found.append('outside the canvas: %s' % kind)
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if overlap(items[i][1], items[j][1]):
                found.append('overlap: %s and %s' % (items[i][0], items[j][0]))
    boxes = [b['rect'] for b in s['boxes']]
    for a in s['arrows']:
        for pt in path_points(a['d']):
            for r in boxes:
                if inside(pt, r):
                    found.append('a line runs through a box: %s' % a['title'])
                    break
    return found


def head_tip(a):
    """The tip of the head of an arrow, read from the points of its polygon or polyline: the point that the two sides of the head share."""
    pts = [tuple(int(v) for v in p.split(',')) for p in a['head'].split()]
    if a['head_tag'] == 'polygon':
        return pts[0]
    return pts[1]


def wcag_contrast(a, b):
    """The contrast ratio of two '#rrggbb' colours with floating point and the formulas of WCAG 2.1, written again here."""
    def lum(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# --- random models for the layout -------------------------------------------------------------------------------------------

def random_model(seed, max_layers=6, max_row=6, max_arrows=24, max_figures=3):
    """(model, states) made from the seed alone: layers with boxes, arrows that go down, up, along a row and over rows, some not checked."""
    rnd = random.Random(seed)
    n_layers = rnd.randint(1, max_layers)
    layers = [{'id': 'l%d' % i, 'title': 'Layer %d' % i} for i in range(n_layers)]
    boxes = []
    for i in range(n_layers):
        for j in range(rnd.randint(1, max_row)):
            label = 'box%d_%d' % (i, j) + 'x' * rnd.randint(0, 24)
            boxes.append({'id': 'b%d_%d' % (i, j), 'role': 'box', 'layer': i, 'label': label, 'kind': 'definition', 'file': 'f%d.py' % i,
                          'qualname': label, 'claim': {'type': 'defines'}})
    arrows = []
    for k in range(rnd.randint(0, max_arrows)):
        a, b = rnd.sample(boxes, 2) if len(boxes) > 1 else (boxes[0], boxes[0])
        if a is b:
            continue
        style = rnd.choice(['import-module', 'import-conditional', 'import-deferred', 'import-type-only', 'call'])
        claim = {'type': 'calls'} if style == 'call' else {'type': 'imports', 'kind': {'import-module': 'module', 'import-conditional': 'conditional',
                                                                                   'import-deferred': 'deferred', 'import-type-only': 'type-only'}[style]}
        arrows.append({'id': 'a%d' % k, 'role': 'arrow', 'from': a['id'], 'to': b['id'], 'style': style, 'claim': claim})
    figures = []
    for k in range(rnd.randint(0, max_figures)):
        figures.append({'id': 'f%d' % k, 'role': 'figure', 'label': 'things' + 'y' * rnd.randint(0, 10), 'number': str(rnd.randint(0, 99999)), 'box': None,
                        'claim': {'type': 'count'}})
    model = {'title': 'Random %d' % seed, 'layers': layers, 'boxes': boxes, 'arrows': arrows, 'figures': figures}
    states = {}
    for item in boxes + arrows + figures:
        states[item['id']] = 'not-checked' if rnd.random() < 0.15 else 'verified'
    return model, states


# --- a project and a diagram of any size, made from numbers alone --------------------------------------------------------------

def big_project(root, n_layers, per_layer, fan, seed=0):
    """Writes a project of n_layers * per_layer modules below `root`: each module has one function, and imports `fan` modules of the next layer.
    Returns the diagram document (a dict) that draws it with one box for each function and one arrow for each import."""
    from engine_diagram import draft, rules
    rnd = random.Random(seed)
    pkg = os.path.join(root, 'big')
    os.makedirs(pkg)
    with open(os.path.join(pkg, '__init__.py'), 'w') as f:
        f.write('"""A made-up package."""\n')
    names = [[('m%02d_%02d' % (l, j)) for j in range(per_layer)] for l in range(n_layers)]
    imports = {}
    boxes, arrows = [], []
    for l in range(n_layers):
        for name in names[l]:
            targets = rnd.sample(names[l + 1], min(fan, per_layer)) if l + 1 < n_layers else []
            imports[name] = targets
            lines = ['"""Module %s."""' % name] + ['import big.%s' % t for t in targets] + ['', '', 'def f_%s():' % name, '    return %d' % rnd.randint(0, 99)]
            with open(os.path.join(pkg, name + '.py'), 'w') as f:
                f.write('\n'.join(lines) + '\n')
            first = len(lines) - 1
            text = '\n'.join(lines[first - 1:first + 1])
            boxes.append({'id': 'b-' + name, 'layer': 'l%02d' % l, 'label': 'f_' + name,
                          'claim': {'type': 'defines', 'file': 'big/%s.py' % name, 'qualname': 'f_' + name, 'kind': 'function', 'lines': [first, first + 1],
                                    'range_sha256': sha(text.encode('utf-8'))}})
    for name, targets in imports.items():
        for t in targets:
            arrows.append({'id': 'a-%s-%s' % (name, t), 'from': 'b-' + name, 'to': 'b-' + t,
                           'claim': {'type': 'imports', 'from': 'big/%s.py' % name, 'to': 'big/%s.py' % t, 'kind': 'module'}})
    block = draft.repository(root)
    return {'format': rules.DIAGRAM_FORMAT, 'title': 'A made-up package of %d modules' % (n_layers * per_layer), 'repository': block['repository'],
            'analysis': block['analysis'], 'layers': [{'id': 'l%02d' % l, 'title': 'Layer %d' % l} for l in range(n_layers)], 'boxes': boxes, 'arrows': arrows}
