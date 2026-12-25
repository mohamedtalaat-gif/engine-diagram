"""
Measures what a run costs, on the machine that runs it: the time (of a build in a new process) and the size of the drawing for the made-up projects, for the largest diagram that
the limits allow (20 layers, 200 boxes, 950 arrows), for the biggest package of the library of the interpreter, the time of the layout alone for
200 boxes and 1000 arrows, and the peak memory of the command. The tests of the budget use these functions and compare them with the limits written
in tests/test_budget.py. Run it to see the numbers, or with --json to get them as one JSON object:

    python scripts/measure_budget.py [--json]

MIT licence.
"""
import json
import os
import subprocess
import sys
import sysconfig
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from engine_diagram import build, check, layout, svg  # noqa: E402
from tests import support  # noqa: E402
sys.path.insert(0, HERE)
import cross_check  # noqa: E402

STDLIB = sysconfig.get_paths()['stdlib']


def best_of(n, f):
    best, out = None, None
    for _ in range(n):
        start = time.perf_counter()
        out = f()
        took = time.perf_counter() - start
        best = took if best is None or took < best else best
    return best, out


def cold_build(raw, root, times=3):
    """The least time of `times` builds, each in a new process that has already imported the package, so that no reading of the code is remembered from
    an earlier build (claims-ledger remembers what it read in one process). Returns (seconds, bytes of the drawing, verdict, boxes, arrows, claims)."""
    code = ('import sys, time\n'
            'from engine_diagram import build\n'
            'raw = open(sys.argv[1], "rb").read()\n'
            't = time.perf_counter()\n'
            'r = build.build(raw, sys.argv[2])\n'
            'print(time.perf_counter() - t, len(r["svg"]), r["verdict"], r["boxes"], r["arrows"], r["summary"]["claims"])\n')
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join([ROOT] + [p for p in env.get('PYTHONPATH', '').split(os.pathsep) if p])
    best = None
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'd.json')
        with open(path, 'wb') as f:
            f.write(raw)
        for _ in range(times):
            r = subprocess.run([sys.executable, '-c', code, path, root], capture_output=True, text=True, env=env, cwd=tempfile.gettempdir())
            if r.returncode != 0:
                raise RuntimeError(r.stderr[-300:])
            f = r.stdout.split()
            row = (float(f[0]), int(f[1]), f[2], int(f[3]), int(f[4]), int(f[5]))
            best = row if best is None or row[0] < best[0] else best
    return best


def made_up(name):
    """Time and size of a build of one of the diagrams of the tests."""
    seconds, size, verdict, boxes, arrows, claims = cold_build(support.file_bytes(support.diagram_path(name)), support.ROOTS[name])
    return {'seconds': seconds, 'bytes': size, 'boxes': boxes, 'arrows': arrows, 'claims': claims, 'verdict': verdict}


def largest():
    """The largest project that the limits allow: 20 layers of 10 boxes and 950 arrows."""
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, 'p')
        os.makedirs(root)
        doc = support.big_project(root, 20, 10, 5)
        raw = support.dumps(doc)
        seconds, size, verdict, boxes, arrows, claims = cold_build(raw, root)
        r = build.build(raw, root)
        return {'seconds': seconds, 'bytes': size, 'boxes': boxes, 'arrows': arrows, 'claims': claims, 'width': r['size'][0], 'height': r['size'][1],
                'verdict': verdict, 'problems': len(support.problems(r['svg'])), 'bytes_per_arrow': size / arrows}


def layout_only():
    """The layout, the checks of the drawing and the writing of the file, for 200 boxes and 1000 arrows that are all verified, without the ledger."""
    model, states = support.random_model(5, max_layers=1, max_row=1, max_arrows=0, max_figures=0)
    model['layers'] = [{'id': 'l%d' % i, 'title': 'L%d' % i} for i in range(20)]
    model['boxes'] = [{'id': 'b%d_%d' % (i, j), 'role': 'box', 'layer': i, 'label': 'box%d_%d' % (i, j), 'kind': 'definition', 'file': 'a.py', 'qualname': 'x',
                       'claim': {'type': 'defines'}} for i in range(20) for j in range(10)]
    arrows = []
    k = 0
    for i in range(19):
        for j in range(10):
            for t in range(5):
                arrows.append({'id': 'a%d' % k, 'role': 'arrow', 'from': 'b%d_%d' % (i, j), 'to': 'b%d_%d' % (i + 1, (j + 3 * t) % 10), 'style': 'import-module',
                               'claim': {'type': 'imports', 'kind': 'module'}})
                k += 1
    model['arrows'] = arrows[:1000]
    model['figures'] = []
    states = {i['id']: 'verified' for i in model['boxes'] + model['arrows']}

    def run():
        d = layout.build(model, states, ['x'])
        check.check_drawing(d)
        return svg.render(d, model, states, {'a': 1}, 'auto', 'x')
    seconds, data = best_of(3, run)
    return {'seconds': seconds, 'bytes': len(data), 'boxes': 200, 'arrows': len(model['arrows'])}


def biggest_package(name='asyncio'):
    """The package of the library of the interpreter that has the most boxes of those that are drawn, built through the tool."""
    src = os.path.join(STDLIB, name)
    with tempfile.TemporaryDirectory() as work:
        info = cross_check.draw_package(src, work)
        kinds = cross_check.try_kinds(info)
        for (f, t), k in kinds.items():
            if k:
                for a in info['arrows']:
                    if a['claim']['from'] == f and a['claim']['to'] == t:
                        a['claim']['kind'] = k
        doc = {'format': 'engine-diagram/1', 'title': 'Package %s' % name, 'repository': info['block']['repository'], 'analysis': info['block']['analysis'],
               'layers': info['layers'], 'boxes': info['boxes'], 'arrows': [a for a in info['arrows'] if kinds.get((a['claim']['from'], a['claim']['to']))]}
        raw = support.dumps(doc)
        seconds, size, verdict, boxes, arrows, claims = cold_build(raw, info['root'])
        r = build.build(raw, info['root'])
        return {'package': name, 'seconds': seconds, 'bytes': size, 'boxes': boxes, 'arrows': arrows, 'verdict': verdict, 'width': r['size'][0],
                'height': r['size'][1]}


def peak_memory_bytes():
    """The peak memory, in bytes, of a new process that builds the largest diagram that the limits allow."""
    # On Linux the peak that getrusage gives for a new process also holds the size of the process that started it, so the process
    # reads its own peak from the kernel instead (VmHWM, in kilobytes). macOS gives the peak of the new process alone, in bytes.
    with tempfile.TemporaryDirectory() as d:
        root = os.path.join(d, 'p')
        os.makedirs(root)
        doc = support.big_project(root, 20, 10, 5)
        path = os.path.join(d, 'd.json')
        with open(path, 'wb') as f:
            f.write(support.dumps(doc))
        code = ('import io, sys\n'
                'from engine_diagram import cli\n'
                'out = io.StringIO()\n'
                'code = cli.main(sys.argv[1:], stdout=out, stderr=out)\n'
                'peak = None\n'
                'if sys.platform.startswith("linux"):\n'
                '    for line in open("/proc/self/status"):\n'
                '        if line.startswith("VmHWM:"):\n'
                '            peak = int(line.split()[1]) * 1024\n'
                'if peak is None:\n'
                '    import resource\n'
                '    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)\n'
                'print(code, peak)\n')
        env = dict(os.environ)
        env['PYTHONPATH'] = os.pathsep.join([ROOT] + [p for p in env.get('PYTHONPATH', '').split(os.pathsep) if p])
        r = subprocess.run([sys.executable, '-c', code, 'build', path, '--root', root, '--out', os.path.join(d, 'o.svg')], capture_output=True, env=env,
                           cwd=tempfile.gettempdir())
    status, peak = r.stdout.split()[-2:]
    if int(status) != 0:
        raise RuntimeError('the command ended with %s: %s' % (status, r.stderr[-300:]))
    return int(peak)


def rounded(d):
    return {k: round(v, 3) if isinstance(v, float) else v for k, v in d.items()}


def measure():
    """All the numbers of one run, as one dictionary."""
    toy, demo, big, lay, pkg = made_up('toy'), made_up('demo'), largest(), layout_only(), biggest_package()
    return {'python': '%d.%d' % sys.version_info[:2], 'platform': sys.platform, 'toy_seconds': toy['seconds'], 'demo_seconds': demo['seconds'],
            'demo_bytes': demo['bytes'], 'largest_seconds': big['seconds'], 'largest_bytes': big['bytes'], 'largest_bytes_per_arrow': big['bytes_per_arrow'],
            'layout_seconds': lay['seconds'], 'package_seconds': pkg['seconds'], 'package_bytes': pkg['bytes'], 'memory_bytes': peak_memory_bytes()}


def main():
    if sys.argv[1:] == ['--json']:
        print(json.dumps(measure(), indent=2, sort_keys=True))
        return
    print('python', '%d.%d.%d' % sys.version_info[:3], sys.platform)
    print('  made-up project, 6 boxes and 11 arrows:', rounded(made_up('toy')))
    print('  made-up project, 8 boxes and 13 arrows:', rounded(made_up('demo')))
    print('  largest that the limits allow, 200 boxes and 950 arrows:', rounded(largest()))
    print('  layout, checks and writing alone, 200 boxes and 1000 arrows:', rounded(layout_only()))
    print('  the package asyncio of the library of the interpreter:', rounded(biggest_package()))
    print('  peak memory of a new process that builds the largest diagram: %.0f MB' % (peak_memory_bytes() / 1e6))


if __name__ == '__main__':
    main()
