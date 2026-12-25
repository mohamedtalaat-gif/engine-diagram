"""
Checks the drawing of a package of Python files against a reader that shares no code with the tool. For the folder given, the files below it are read
with the ast of the interpreter, and the imports between them are worked out again from the statements (an import of a module, a from-import of a module
or of a name that is a module of the folder, a relative import, and the packages that hold them). Then a diagram is made of the same folder in which every
file is a box (the first def or class of the file) and every import between two files is an arrow, the tool builds it, and the arrows that the tool
verified and drew are compared with the imports that were worked out. The drawing is also read again by the reader of the tests, which finds the arrows
and boxes from the file alone. Every difference is printed.

    python scripts/cross_check.py FOLDER [--package NAME ...] [--limit N]

FOLDER is the folder that holds the packages (for example the standard library of an interpreter); each package that is named, or each folder of FOLDER
that has an __init__.py when none is named, is copied without its tests to a work folder, and checked alone. Exit status 0 when every package agrees.
MIT licence.
"""
import argparse
import ast
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import tokenize

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from engine_diagram import build, draft, rules  # noqa: E402
from engine_diagram.errors import Refusal  # noqa: E402
from tests import support  # noqa: E402

SKIP = ('test', 'tests', 'idlelib', 'lib2to3', 'tkinter', 'turtledemo', 'site-packages', '__pycache__')
KINDS = ('module', 'conditional', 'deferred', 'type-only')


def lines_of(data):
    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    body = io.TextIOWrapper(io.BytesIO(data), encoding=encoding, newline=None).read().split('\n')
    if body and body[-1] == '':
        body.pop()
    return body


def copy_package(src, dst):
    """Copies the Python files of the package without the folders that hold tests; returns the list of files, written from `dst` with /."""
    out = []
    for folder, dirs, names in os.walk(src):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        for n in sorted(names):
            if n.endswith('.py'):
                rel = os.path.relpath(os.path.join(folder, n), os.path.dirname(src)).replace(os.sep, '/')
                target = os.path.join(dst, *rel.split('/'))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copyfile(os.path.join(folder, n), target)
                out.append(rel)
    return sorted(out)


def module_names(files):
    """{dotted module name: file} for the files, a package being its __init__.py."""
    mods = {}
    for f in files:
        parts = f[:-3].split('/')
        if parts[-1] == '__init__':
            parts = parts[:-1]
        mods['.'.join(parts)] = f
    return mods


def package_of(f):
    parts = f.split('/')[:-1]
    return parts


def targets(root, f, tree, mods):
    """The files of the folder that the imports of file f name, as {file: True}. Written again here, from the statements, and not from code-facts."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                parts = a.name.split('.')
                while parts and '.'.join(parts) not in mods:
                    parts.pop()
                if parts:
                    found.add(mods['.'.join(parts)])
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package_of(f)
                up = node.level - 1
                if up > len(base):
                    continue
                base = base[:len(base) - up]
                base = base + (node.module.split('.') if node.module else [])
            else:
                base = node.module.split('.') if node.module else []
            name = '.'.join(base)
            subs = [a for a in node.names if a.name != '*' and '.'.join(base + [a.name]) in mods]
            others = [a for a in node.names if a.name == '*' or '.'.join(base + [a.name]) not in mods]
            # a from-import that names nothing but modules of the folder is an import of those modules; a name that is taken from the package
            # itself (or a star) is an import of the package
            if name in mods and (others or not subs):
                found.add(mods[name])
            for a in subs:
                found.add(mods['.'.join(base + [a.name])])
    found.discard(f)
    return found


def first_def(tree, lines):
    """(qualname, kind, line, end_line, hash) of the first def or class at the top of the file, or None."""
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            a, b = node.lineno, node.end_lineno
            h = hashlib.sha256('\n'.join(lines[a - 1:b]).encode('utf-8')).hexdigest()
            return node.name, 'class' if isinstance(node, ast.ClassDef) else 'function', a, b, h
    return None


def draw_package(src, work):
    """Copies the package, makes its diagram, builds it. Returns a dict with what was found (see main) and the SVG bytes."""
    root = os.path.join(work, 'root')
    os.makedirs(root)
    files = copy_package(src, root)
    mods = module_names(files)
    trees, defs, edges = {}, {}, {}
    for f in files:
        with open(os.path.join(root, *f.split('/')), 'rb') as fh:
            data = fh.read()
        try:
            tree = ast.parse(data)
            lines = lines_of(data)
        except (SyntaxError, ValueError, UnicodeError, RecursionError):
            continue
        trees[f] = tree
        d = first_def(tree, lines)
        if d:
            defs[f] = d
    for f, tree in trees.items():
        edges[f] = {t for t in targets(root, f, tree, mods) if t in defs} if f in defs else set()
    drawable = sorted(defs)
    block = draft.repository(root)
    # the layers: the length of the longest path from a file that no other file imports, with the edges that close a cycle left out
    depth = {f: 0 for f in drawable}
    order = sorted(drawable)
    state = {}
    back = set()

    def walk(start):
        todo = [(start, iter(sorted(edges[start])))]
        state[start] = 1
        while todo:
            node, it = todo[-1]
            for nxt in it:
                if state.get(nxt) == 1:
                    back.add((node, nxt))
                elif nxt not in state:
                    state[nxt] = 1
                    todo.append((nxt, iter(sorted(edges[nxt]))))
                    break
            else:
                state[node] = 2
                todo.pop()
    for f in order:
        if f not in state:
            walk(f)
    changed = True
    rounds = 0
    while changed and rounds < len(drawable) + 2:
        changed = False
        rounds += 1
        for f in drawable:
            for t in edges[f]:
                if (f, t) not in back and depth[t] < depth[f] + 1:
                    depth[t] = depth[f] + 1
                    changed = True
    levels = sorted(set(depth.values()))
    layers = [{'id': 'l%d' % i, 'title': 'Depth %d' % i} for i, _ in enumerate(levels)]
    index = {d: i for i, d in enumerate(levels)}
    boxes, arrows = [], []
    # an id is at most 80 characters, which the path of a file can be longer than, so the ids are numbers
    box_id = {f: 'b%d' % i for i, f in enumerate(drawable)}
    for f in drawable:
        name, kind, a, b, h = defs[f]
        boxes.append({'id': box_id[f], 'layer': 'l%d' % index[depth[f]], 'label': name,
                      'claim': {'type': 'defines', 'file': f, 'qualname': name, 'kind': kind, 'lines': [a, b], 'range_sha256': h}})
    for f in drawable:
        for t in sorted(edges[f]):
            arrows.append({'id': 'a%d' % len(arrows), 'from': box_id[f], 'to': box_id[t],
                           'claim': {'type': 'imports', 'from': f, 'to': t, 'kind': 'module'}})
    return {'root': root, 'files': files, 'mods': mods, 'defs': defs, 'edges': edges, 'boxes': boxes, 'arrows': arrows, 'layers': layers, 'block': block}


def try_kinds(info):
    """Each import of the folder is tried as every kind in one run of the ledger. Returns {(from, to): kind or None}."""
    from claims_ledger import ledger
    claims = []
    pairs = []
    for f in sorted(info['edges']):
        for t in sorted(info['edges'][f]):
            pairs.append((f, t))
    for i, (f, t) in enumerate(pairs):
        for k in KINDS:
            claims.append({'id': 'c%d-%s' % (i, k), 'type': 'imports', 'from': f, 'to': t, 'kind': k})
    if not claims:
        return {}
    doc = {'format': rules.CLAIMS_FORMAT, 'repository': info['block']['repository'], 'analysis': info['block']['analysis'], 'claims': claims}
    r = ledger.verify(json.dumps(doc).encode('utf-8'), info['root'])
    state = {c['id']: c['result'] for c in r['claims']}
    out = {}
    for i, pair in enumerate(pairs):
        found = [k for k in KINDS if state['c%d-%s' % (i, k)] == 'verified']
        out[pair] = found[0] if found else None
    return out


def check_package(src, work, name):
    """The comparison for one package. Returns (lines to print, ok, (files, boxes, arrows))."""
    info = draw_package(src, work)
    out = []
    kinds = try_kinds(info)
    unverified = sorted(p for p, k in kinds.items() if k is None)
    for (f, t), k in kinds.items():
        if k:
            for a in info['arrows']:
                if a['claim']['from'] == f and a['claim']['to'] == t:
                    a['claim']['kind'] = k
    doc = {'format': rules.DIAGRAM_FORMAT, 'title': 'Package %s' % name, 'repository': info['block']['repository'], 'analysis': info['block']['analysis'],
           'layers': info['layers'], 'boxes': info['boxes'], 'arrows': [a for a in info['arrows'] if kinds.get((a['claim']['from'], a['claim']['to']))]}
    ok = True
    n_boxes, n_arrows = len(doc['boxes']), len(doc['arrows'])
    if not doc['boxes']:
        return ['%s: no file with a def' % name], True, (len(info['files']), 0, 0)
    try:
        r = build.build(json.dumps(doc).encode('utf-8'), info['root'])
    except Refusal as e:
        return ['%s: REFUSED %s %s' % (name, e.code, e.detail)], False, (len(info['files']), n_boxes, n_arrows)
    if r['verdict'] != 'verified':
        ok = False
        out.append('%s: verdict %s' % (name, r['verdict']))
    s = support.read_svg(r['svg'])
    problems = support.problems(r['svg'])
    drawn = {tuple(a['title'].split(':')[0].split(' -> ')) for a in s['arrows']}
    want = {(info['defs'][a['claim']['from']][0], info['defs'][a['claim']['to']][0]) for a in doc['arrows']}
    # a label can stand for more than one file; compare the counts of the arrows and of the boxes as well
    if len(s['arrows']) != n_arrows or len(s['boxes']) != n_boxes:
        ok = False
        out.append('%s: drawn %d boxes and %d arrows, expected %d and %d' % (name, len(s['boxes']), len(s['arrows']), n_boxes, n_arrows))
    if drawn != want:
        ok = False
        out.append('%s: the pairs that are drawn differ from the pairs that were worked out: %s' % (name, sorted(drawn ^ want)[:5]))
    if problems:
        ok = False
        out.append('%s: the drawing has faults: %s' % (name, problems[:3]))
    if unverified:
        ok = False
        out.append('%s: %d imports that the statements show are not verified as any kind by the ledger: %s' % (name, len(unverified), unverified[:3]))
    out.insert(0, '%s: %d files, %d boxes, %d arrows, canvas %dx%d, %d bytes%s' % (
        name, len(info['files']), n_boxes, n_arrows, r['size'][0], r['size'][1], len(r['svg']), ' (agrees)' if ok else ' (DIFFERS)'))
    return out, ok, (len(info['files']), n_boxes, n_arrows)


def main(argv):
    p = argparse.ArgumentParser(description='Checks the drawing of packages against a reader of its own.')
    p.add_argument('folder')
    p.add_argument('--package', action='append', default=None)
    p.add_argument('--limit', type=int, default=None, help='check at most this many packages')
    args = p.parse_args(argv)
    names = args.package
    if names is None:
        names = sorted(n for n in os.listdir(args.folder) if os.path.isfile(os.path.join(args.folder, n, '__init__.py')) and n not in SKIP)
    if args.limit:
        names = names[:args.limit]
    bad = 0
    total = [0, 0, 0]
    for n in names:
        with tempfile.TemporaryDirectory() as work:
            lines, ok, counts = check_package(os.path.join(args.folder, n), work, n)
        for l in lines:
            print(l)
        bad += 0 if ok else 1
        total = [a + b for a, b in zip(total, counts)]
    print('%d packages, %d files, %d boxes, %d arrows, %d differ' % (len(names), total[0], total[1], total[2], bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
