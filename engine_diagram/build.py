"""
From a diagram file and a folder to the SVG: the claims are made and checked, a claim that is false stops the run, and the rest is drawn.
Nothing in the drawing comes from anywhere but the diagram file and the ledger. MIT licence.
"""
import os
import tempfile

from . import check, colors, diagramfile, layout, report, rules, svg, verify
from .errors import Refusal


def read_diagram_file(path):
    """The bytes of the diagram file."""
    try:
        if not os.path.isfile(path):
            raise Refusal('diagram-unreadable', problem='not a file')
        with open(path, 'rb') as f:
            return f.read(rules.LIMITS['max_diagram_bytes'] + 1)
    except (OSError, ValueError):
        raise Refusal('diagram-unreadable', problem='cannot be read')


def _items(model, entries):
    out = []
    for item in verify.items(model):
        e = entries[item['id']]
        out.append({'id': item['id'], 'role': item['role'], 'type': item['claim']['type'], 'result': e['result'], 'reason': e['reason']})
    return out


def footer_lines(summary, provenance):
    rep = provenance['repository']
    pin = []
    if rep['revision'] is not None:
        pin.append('revision %s%s' % (rep['revision'][:12], '' if rep['revision_checked'] else ' (not checked)'))
    if rep['input_sha256'] is not None:
        pin.append('input %s' % rep['input_sha256'][:12])
    return [
        '%s %s | %s: %d verified, %d not checked, %d false' % (rules.TOOL, rules.VERSION, report.count(summary['claims'], 'claim'), summary['verified'],
                                                               summary['not_checked'], summary['false']),
        ' | '.join(pin),
        'layers as declared (not checked) | an arrow that is not drawn says nothing',
    ]


def build(diagram_bytes, root, theme=None, max_data_bytes=None):
    """The result of a build: the verdict, the ledger, the items with their results, and the SVG as bytes (None when a claim is false)."""
    theme = rules.DEFAULTS['theme'] if theme is None else theme
    if theme not in rules.THEMES:
        raise Refusal('bad-option', option='theme', problem='one of %s' % ', '.join(rules.THEMES))
    model = diagramfile.load(diagram_bytes)
    ledger, entries = verify.run(model, root, max_data_bytes)
    items = _items(model, entries)
    summary = ledger['summary']
    result = {'verdict': ledger['verdict'], 'ledger': ledger, 'items': items, 'summary': summary, 'svg': None, 'title': model['title'],
              'layers': len(model['layers']), 'boxes': len(model['boxes']), 'arrows': len(model['arrows']), 'figures': len(model['figures'])}
    if ledger['verdict'] == 'failed':
        return result
    colors.check_palette()
    states = {e['id']: e['result'] for e in ledger['claims']}
    provenance = {
        'tool': rules.TOOL, 'tool_version': rules.VERSION, 'rules_sha256': report.rules_sha256(), 'diagram_sha256': model['sha256'],
        'claims_sha256': ledger['provenance']['claims_sha256'], 'parameters': {'theme': theme}, 'verdict': ledger['verdict'],
        'summary': {'claims': summary['claims'], 'verified': summary['verified'], 'not_checked': summary['not_checked'], 'false': summary['false']},
        'repository': ledger['provenance']['repository'], 'facts': ledger['provenance']['facts'],
        'ledger': {'tool_version': ledger['provenance']['tool_version'], 'rules_sha256': ledger['provenance']['rules_sha256']},
        'not_checked': rules.NOT_CHECKED,
    }
    drawing = layout.build(model, states, footer_lines(summary, provenance))
    check.check_drawing(drawing)
    line = 'Diagram %s. %s: %d verified, %d not checked.' % (model['title'], report.count(summary['claims'], 'claim'), summary['verified'], summary['not_checked'])
    data = svg.render(drawing, model, states, provenance, theme, line)
    result['svg'] = data
    result['svg_sha256'] = report.sha256_hex(data)
    result['size'] = (drawing['width'], drawing['height'])
    return result


def write_file(path, data):
    """Writes the bytes to the place given, all at once: a file that was there before is replaced only when the new one is whole."""
    folder = os.path.dirname(os.path.abspath(path))
    try:
        fd, tmp = tempfile.mkstemp(prefix='.engine-diagram-', dir=folder)
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(data)
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    except (OSError, ValueError):
        raise Refusal('output-unwritable', path=os.path.basename(path)[:80].replace('\0', '?'))
