"""
The command line. build checks the claims of a diagram file against a folder and writes the SVG. check does the same and writes none.
draft writes the blocks and the items of a diagram file for a folder as it is now. Exit status of build and check: 0 when every claim is
verified, 3 when a claim is false (nothing is drawn), 1 when none is false and one is not checked, 2 when the run is refused or the command
is wrong. MIT licence.
"""
import argparse
import json
import os
import sys

from . import build as build_module
from . import draft, rules
from .errors import Refusal
from .report import article, canonical, count

EXIT_OK, EXIT_INCOMPLETE, EXIT_USAGE, EXIT_FAILED = 0, 1, 2, 3
SHOWN = 20


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def _facts_options(p):
    p.add_argument('--source-root', action='append', default=None, metavar='DIR',
                   help='a folder inside the root from which imports are written (repeat for more; the default is the root)')
    p.add_argument('--exclude', action='append', default=None, metavar='PATTERN', help='leave out the files and folders that match this pattern (as code-facts does)')
    p.add_argument('--max-bytes', type=int, default=None, help='a Python file larger than this is not read')


def _parser():
    p = _Parser(prog=rules.TOOL, description='Draws a diagram of a Python project as one SVG file. Every box, arrow and figure is a claim that claims-ledger '
                'has checked against the code, and nothing is drawn when a claim is false.')
    p.add_argument('--version', action='store_true')
    sub = p.add_subparsers(dest='command', parser_class=_Parser)
    for name, helptext in (('build', 'check the claims of a diagram file against a folder and write the SVG'),
                           ('check', 'check the claims of a diagram file against a folder and write no SVG')):
        b = sub.add_parser(name, help=helptext)
        b.add_argument('diagram', help='the diagram file (JSON, format %s)' % rules.DIAGRAM_FORMAT)
        b.add_argument('--root', required=True, metavar='DIR', help='the folder that the diagram is about')
        b.add_argument('--max-data-bytes', type=int, default=None, help='a data file larger than this is not read')
        b.add_argument('--ledger', metavar='FILE', help='write the ledger of the claims here as JSON')
        b.add_argument('--json', action='store_true', help='print the result as JSON')
        if name == 'build':
            b.add_argument('--out', required=True, metavar='FILE', help='write the SVG here')
            b.add_argument('--theme', choices=list(rules.THEMES), default=rules.DEFAULTS['theme'],
                           help='auto follows the colour scheme of the viewer; light and dark fix it (default auto)')
    d = sub.add_parser('draft', help='write a block or an item for the folder as it is now')
    dsub = d.add_subparsers(dest='what', parser_class=_Parser)
    r = dsub.add_parser('repository', help='the blocks repository and analysis of a diagram file')
    r.add_argument('root')
    _facts_options(r)
    bx = dsub.add_parser('box', help='a box of one definition')
    bx.add_argument('root')
    bx.add_argument('file', help='the Python file, written from the root with /')
    bx.add_argument('qualname', help='the qualified name of the function or class')
    bx.add_argument('--id', required=True)
    bx.add_argument('--layer', required=True, help='the id of the layer of the box')
    bx.add_argument('--label', default=None, help='the name or the qualified name (default the name)')
    bx.add_argument('--kind', choices=['function', 'class'], default=None)
    _facts_options(bx)
    fo = dsub.add_parser('folder', help='a box of one folder')
    fo.add_argument('root')
    fo.add_argument('prefix', help='the folder, written from the root with / and a slash at the end')
    fo.add_argument('--id', required=True)
    fo.add_argument('--layer', required=True)
    fo.add_argument('--label', default=None, help='the path of the folder or its last part (default the last part)')
    _facts_options(fo)
    ar = dsub.add_parser('arrow', help='an arrow of one import or one call')
    ar.add_argument('root')
    ar.add_argument('kind', choices=['imports', 'calls'])
    ar.add_argument('tail_file', metavar='FROM_FILE', help='the file of the importer or the caller')
    ar.add_argument('head_file', metavar='TO_FILE', help='the file that is imported or called')
    ar.add_argument('--id', required=True)
    ar.add_argument('--from-box', required=True, dest='tail')
    ar.add_argument('--to-box', required=True, dest='head')
    ar.add_argument('--caller', default=None, help='for calls: the qualified name of the def that calls')
    ar.add_argument('--callee', default=None, help='for calls: the qualified name of the definition that is called')
    _facts_options(ar)
    fg = dsub.add_parser('figure', help='a figure that is a count below a folder')
    fg.add_argument('root')
    fg.add_argument('prefix', help='the folder, written from the root with / and a slash at the end')
    fg.add_argument('--of', required=True, choices=['files', 'functions', 'classes', 'imports', 'calls'])
    fg.add_argument('--id', required=True)
    fg.add_argument('--label', required=True)
    fg.add_argument('--box', default=None, help='the id of the box of that folder, when the figure stands in it')
    _facts_options(fg)
    return p


def _safe(text):
    """A string that can be printed whatever it holds: characters that are not ASCII are written as escapes."""
    return str(text).encode('ascii', 'backslashreplace').decode('ascii')


def _refused(name, e, err):
    err.write('%s: refused, %s: %s\n' % (_safe(name), e.code, rules.CODES[e.code]))
    for k, v in sorted(e.detail.items()):
        err.write('  %s: %s\n' % (k, _safe(v)))


def _text(name, r, out, written):
    s = r['summary']
    out.write('%s: %s\n' % (_safe(name), r['verdict']))
    out.write('  %s, %s, %s, %s\n' % (count(r['layers'], 'layer'), count(r['boxes'], 'box', 'boxes'), count(r['arrows'], 'arrow'), count(r['figures'], 'figure')))
    out.write('  %s: %d verified, %d false, %d not checked\n' % (count(s['claims'], 'claim'), s['verified'], s['false'], s['not_checked']))
    for result, label in (('false', 'false'), ('not-checked', 'not checked')):
        rows = [c for c in r['items'] if c['result'] == result]
        for c in rows[:SHOWN]:
            out.write('  %s: %s (%s of %s %s): %s\n' % (label, c['id'], c['type'], article(c['role']), c['role'], c['reason']))
        if len(rows) > SHOWN:
            out.write('  %s: %d more\n' % (label, len(rows) - SHOWN))
    if r['svg'] is not None:
        out.write('  drawing %d x %d, %d bytes, sha256 %s%s\n' % (r['size'][0], r['size'][1], len(r['svg']), r['svg_sha256'], '' if written else ' (not written)'))
    elif r['verdict'] == 'failed':
        out.write('  nothing drawn: a claim is false\n')
    p = r['ledger']['provenance']
    out.write('  claims %s\n' % p['claims_sha256'])
    for n in rules.NOT_CHECKED:
        out.write('  not checked: %s: %s\n' % (n['item'], n['status']))


def _json(r, written):
    return {'verdict': r['verdict'], 'summary': r['summary'], 'items': r['items'], 'layers': r['layers'], 'boxes': r['boxes'], 'arrows': r['arrows'],
            'figures': r['figures'], 'svg': None if r['svg'] is None else {'bytes': len(r['svg']), 'sha256': r['svg_sha256'], 'width': r['size'][0],
                                                                         'height': r['size'][1], 'written': written},
            'claims_sha256': r['ledger']['provenance']['claims_sha256']}


def _distinct(args):
    """The files that are written are not the diagram file and are not one file twice: a run does not overwrite what it reads or its own output."""
    named = [('diagram', args.diagram)] + [(k, v) for k, v in (('out', getattr(args, 'out', None)), ('ledger', args.ledger)) if v]
    seen = {}
    for kind, path in named:
        try:
            key = os.path.realpath(path)
        except (OSError, ValueError):
            continue
        if key in seen:
            raise Refusal('output-unwritable', path=os.path.basename(path)[:80], problem='the same file as the %s' % seen[key])
        seen[key] = kind


def _build(args, out, err):
    try:
        _distinct(args)
        diagram = build_module.read_diagram_file(args.diagram)
        result = build_module.build(diagram, args.root, getattr(args, 'theme', None), args.max_data_bytes)
        written = False
        if args.command == 'build' and result['svg'] is not None:
            build_module.write_file(args.out, result['svg'])
            written = True
        if args.ledger:
            build_module.write_file(args.ledger, canonical(result['ledger']) + b'\n')
    except Refusal as e:
        _refused(args.diagram, e, err)
        return EXIT_USAGE
    if args.json:
        out.write(json.dumps(_json(result, written), sort_keys=True, indent=2, ensure_ascii=True) + '\n')
    else:
        _text(args.diagram, result, out, written)
    return {'verified': EXIT_OK, 'failed': EXIT_FAILED}.get(result['verdict'], EXIT_INCOMPLETE)


def _draft(args, out, err):
    try:
        opts = (args.source_root, args.exclude, args.max_bytes)
        if args.what == 'repository':
            block = draft.repository(args.root, *opts)
        elif args.what == 'box':
            block = draft.box(args.root, args.id, args.layer, args.file, args.qualname, args.label, args.kind, *opts)
        elif args.what == 'folder':
            block = draft.folder(args.root, args.id, args.layer, args.prefix, args.label, *opts)
        elif args.what == 'arrow':
            if args.kind == 'calls' and (args.caller is None or args.callee is None):
                raise ValueError('an arrow of a call needs --caller and --callee')
            block = draft.arrow(args.root, args.id, args.tail, args.head, args.kind, args.tail_file, args.head_file, args.caller, args.callee, *opts)
        else:
            block = draft.figure(args.root, args.id, args.label, args.of, args.prefix, args.box, *opts)
    except Refusal as e:
        _refused(args.root, e, err)
        return EXIT_USAGE
    except ValueError as e:
        err.write('%s\n' % e)
        return EXIT_USAGE
    out.write(json.dumps(block, sort_keys=True, indent=2, ensure_ascii=True) + '\n')
    return EXIT_OK


def main(argv=None, stdout=None, stderr=None):
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    try:
        args = _parser().parse_args(argv)
    except ValueError as e:
        err.write('%s\n' % e)
        return EXIT_USAGE
    except SystemExit as e:
        return 0 if e.code in (0, None) else EXIT_USAGE
    if args.version:
        out.write('%s %s\n' % (rules.TOOL, rules.VERSION))
        return EXIT_OK
    if args.command in ('build', 'check'):
        return _build(args, out, err)
    if args.command == 'draft' and args.what:
        return _draft(args, out, err)
    err.write('give a command: build, check or draft\n')
    return EXIT_USAGE
