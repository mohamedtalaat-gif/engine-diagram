"""
Reads the diagram file and gives the model that the rest of the tool works on. The file is read in the strict form (UTF-8, no
key twice, integers only, no deeper than the limit), and every rule that can be decided from the file alone is decided here: the
forms of the ids and labels, the layers of the boxes, the roles that a claim may take, the folders and the figures. What a claim
says about the code is not decided here; claims-ledger decides it. MIT licence.
"""
import json
import re

from . import report, rules
from .errors import Refusal

_ID = re.compile(r'[A-Za-z0-9._:-]+')
_TOP = ('format', 'title', 'repository', 'analysis', 'layers', 'boxes', 'arrows', 'figures')
_LAYER = ('id', 'title')
_BOX = ('id', 'layer', 'label', 'claim')
_ARROW = ('id', 'from', 'to', 'claim')
_FIGURE = ('id', 'label', 'claim', 'box')


class _Duplicate(Exception):
    pass


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise _Duplicate(k)
        out[k] = v
    return out


def _bad_constant(name):
    raise ValueError(name)


def _bad_number(text):
    # a number with a point or an exponent is not read; an integer with more digits than the limit is not read either
    raise ValueError(text)


def _int(text):
    if len(text) > rules.LIMITS['max_number_chars']:
        raise ValueError(text)
    return int(text)


def _too_deep(value, limit):
    """True when lists and objects are nested deeper than `limit`. It walks with a list of its own, so that no recursion limit is reached."""
    stack = [(value, 1)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, dict):
            children = item.values()
        elif isinstance(item, list):
            children = item
        else:
            continue
        if depth > limit:
            return True
        stack.extend((c, depth + 1) for c in children)
    return False


def parse(data):
    """The value of the strict JSON text `data` (bytes), or a Refusal."""
    if len(data) > rules.LIMITS['max_diagram_bytes']:
        raise Refusal('diagram-too-large', bytes=len(data), limit=rules.LIMITS['max_diagram_bytes'])
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        raise Refusal('diagram-not-json', problem='not UTF-8')
    if text.startswith('\ufeff'):
        raise Refusal('diagram-not-json', problem='starts with a byte order mark')
    try:
        value = json.loads(text, object_pairs_hook=_pairs, parse_float=_bad_number, parse_int=_int, parse_constant=_bad_constant)
    except _Duplicate as e:
        raise Refusal('diagram-duplicate-key', key=str(e)[:40])
    except RecursionError:
        raise Refusal('diagram-too-deep')
    except ValueError:
        raise Refusal('diagram-not-json', problem='not JSON, or a number that is not an integer')
    if _too_deep(value, rules.LIMITS['max_depth']):
        raise Refusal('diagram-too-deep')
    return value


def printable(text, longest):
    """True for a non-empty text of printable ASCII, no longer than `longest`."""
    return isinstance(text, str) and 1 <= len(text) <= longest and all(0x20 <= ord(c) <= 0x7e for c in text)


def valid_id(value):
    return isinstance(value, str) and 1 <= len(value) <= rules.LIMITS['max_id'] and _ID.fullmatch(value) is not None


def _fail(field, problem):
    raise Refusal('diagram-format', field=field, problem=problem)


def _exact(obj, keys, required, where):
    if not isinstance(obj, dict):
        _fail(where, 'not an object')
    for k in obj:
        if k not in keys:
            _fail(where + '.' + str(k)[:40], 'not allowed')
    for k in required:
        if k not in obj:
            _fail(where + '.' + k, 'missing')


def _id(obj, where):
    if not valid_id(obj['id']):
        raise Refusal('bad-id', field=where + '.id')


def _label(value, longest, where):
    if not printable(value, longest):
        raise Refusal('bad-label', field=where, longest=longest)


def _text(claim, name, where):
    v = claim.get(name)
    if not isinstance(v, str) or not v or len(v) > 512 or '\x00' in v:
        raise Refusal('claim-form', field=where + '.' + name)
    return v


def _claim(item, role, where):
    claim = item['claim']
    if not isinstance(claim, dict):
        raise Refusal('diagram-format', field=where + '.claim', problem='not an object')
    if 'id' in claim:
        raise Refusal('claim-has-id', field=where + '.claim')
    if claim.get('type') not in rules.ROLE_TYPES[role]:
        raise Refusal('claim-role', field=where + '.claim.type', role=role, allowed=list(rules.ROLE_TYPES[role]))
    return claim


def _folder(claim, where):
    """The prefix of a box of a folder: one prefix that ends with a slash, and at least one file."""
    where_claim = claim.get('where')
    ok = claim.get('of') == 'files' and isinstance(where_claim, dict) and list(where_claim) == ['path_prefix']
    prefix = None
    if ok:
        pp = where_claim['path_prefix']
        ok = isinstance(pp, list) and len(pp) == 1 and isinstance(pp[0], str)
        prefix = pp[0] if ok else None
    if ok:
        ok = (prefix.endswith('/') and len(prefix) <= 512 and '\x00' not in prefix and not prefix.startswith('/')
              and all(part not in ('', '.', '..') for part in prefix[:-1].split('/')))
    n = claim.get('equals')
    if not ok or isinstance(n, bool) or not isinstance(n, int) or n < 1:
        raise Refusal('folder-form', field=where + '.claim')
    return prefix


def _definition_box(box, where):
    claim = box['claim']
    box['kind'] = 'definition'
    box['file'] = _text(claim, 'file', where + '.claim')
    box['qualname'] = _text(claim, 'qualname', where + '.claim')


def _folder_box(box, where):
    prefix = _folder(box['claim'], where)
    name = prefix[:-1]
    if box['label'] not in (name, name.rsplit('/', 1)[-1]):
        raise Refusal('label-not-the-name', field=where + '.label')
    box['kind'] = 'folder'
    box['prefix'] = prefix


def contains(box, path):
    """True when the file `path` belongs to what the box stands for."""
    if box['kind'] == 'definition':
        return path == box['file']
    return path.startswith(box['prefix'])


def within(box, qualname):
    """True when the qualified name belongs to what the box stands for: the definition itself or a def inside it. A box of a folder holds any."""
    if box['kind'] == 'definition':
        return qualname == box['qualname'] or qualname.startswith(box['qualname'] + '.')
    return True


def _bind_arrow(arrow, boxes, where):
    claim = arrow['claim']
    tail, head = boxes[arrow['from']], boxes[arrow['to']]
    if claim['type'] == 'imports':
        a, b = _text(claim, 'from', where + '.claim'), _text(claim, 'to', where + '.claim')
        if not contains(tail, a):
            raise Refusal('arrow-not-between-its-boxes', field=where + '.claim.from', end='tail')
        if not contains(head, b):
            raise Refusal('arrow-not-between-its-boxes', field=where + '.claim.to', end='head')
        kind = claim.get('kind')
        if not isinstance(kind, str) or kind not in rules.IMPORT_STYLE:
            raise Refusal('claim-form', field=where + '.claim.kind')
        arrow['style'] = rules.IMPORT_STYLE[kind]
        return
    a = _text(claim, 'file', where + '.claim')
    caller = _text(claim, 'caller', where + '.claim')
    target = claim.get('to')
    if not isinstance(target, dict):
        raise Refusal('claim-form', field=where + '.claim.to')
    b = _text(target, 'file', where + '.claim.to')
    callee = _text(target, 'qualname', where + '.claim.to')
    if not contains(tail, a) or not within(tail, caller):
        raise Refusal('arrow-not-between-its-boxes', field=where + '.claim', end='tail')
    if not contains(head, b) or not within(head, callee):
        raise Refusal('arrow-not-between-its-boxes', field=where + '.claim.to', end='head')
    arrow['style'] = 'call'


def _figure_text(figure, where):
    """The number as it is written: a count as its digits, a value as the text that the claim expects."""
    claim = figure['claim']
    if claim['type'] == 'count':
        n = claim.get('equals')
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise Refusal('claim-form', field=where + '.claim.equals')
        figure['number'] = str(n)
        return
    v = claim.get('expected')
    if not printable(v, rules.LIMITS['max_number_chars']):
        raise Refusal('claim-form', field=where + '.claim.expected')
    figure['number'] = v


def load(data):
    """The model of the diagram file given as bytes."""
    top = parse(data)
    _exact(top, _TOP, ('format', 'title', 'repository', 'layers', 'boxes'), 'diagram')
    if top['format'] != rules.DIAGRAM_FORMAT:
        _fail('diagram.format', 'not %s' % rules.DIAGRAM_FORMAT)
    _label(top['title'], rules.LIMITS['max_title'], 'diagram.title')
    if not isinstance(top['repository'], dict):
        _fail('diagram.repository', 'not an object')
    if 'analysis' in top and not isinstance(top['analysis'], dict):
        _fail('diagram.analysis', 'not an object')
    for name, code, limit in (('layers', 'too-many-layers', 'max_layers'), ('boxes', 'too-many-boxes', 'max_boxes'),
                              ('arrows', 'too-many-arrows', 'max_arrows'), ('figures', 'too-many-figures', 'max_figures')):
        if name in top:
            if not isinstance(top[name], list):
                _fail('diagram.' + name, 'not a list')
            if len(top[name]) > rules.LIMITS[limit]:
                raise Refusal(code, found=len(top[name]), limit=rules.LIMITS[limit])
    if not top['layers']:
        raise Refusal('no-layers')
    if not top['boxes']:
        raise Refusal('no-boxes')
    seen = set()

    def take(obj, where):
        _id(obj, where)
        if obj['id'] in seen:
            raise Refusal('duplicate-id', id=obj['id'])
        seen.add(obj['id'])

    layers = []
    for i, layer in enumerate(top['layers']):
        where = 'layers[%d]' % i
        _exact(layer, _LAYER, _LAYER, where)
        take(layer, where)
        _label(layer['title'], rules.LIMITS['max_layer_title'], where + '.title')
        layers.append({'id': layer['id'], 'title': layer['title']})
    layer_index = {layer['id']: i for i, layer in enumerate(layers)}

    boxes = {}
    box_list = []
    for i, box in enumerate(top['boxes']):
        where = 'boxes[%d]' % i
        _exact(box, _BOX, _BOX, where)
        take(box, where)
        if not isinstance(box['layer'], str) or box['layer'] not in layer_index:
            raise Refusal('layer-unknown', field=where + '.layer')
        _label(box['label'], rules.LIMITS['max_label'], where + '.label')
        claim = _claim(box, 'box', where)
        row = {'id': box['id'], 'role': 'box', 'layer': layer_index[box['layer']], 'label': box['label'], 'claim': claim}
        (_definition_box if claim['type'] == 'defines' else _folder_box)(row, where)
        boxes[row['id']] = row
        box_list.append(row)
    for i in range(len(layers)):
        if not any(b['layer'] == i for b in box_list):
            raise Refusal('layer-empty', layer=layers[i]['id'])

    arrows = []
    for i, arrow in enumerate(top.get('arrows', [])):
        where = 'arrows[%d]' % i
        _exact(arrow, _ARROW, _ARROW, where)
        take(arrow, where)
        for end in ('from', 'to'):
            if not isinstance(arrow[end], str) or arrow[end] not in boxes:
                raise Refusal('box-unknown', field=where + '.' + end)
        if arrow['from'] == arrow['to']:
            raise Refusal('arrow-to-itself', id=arrow['id'])
        claim = _claim(arrow, 'arrow', where)
        row = {'id': arrow['id'], 'role': 'arrow', 'from': arrow['from'], 'to': arrow['to'], 'claim': claim}
        _bind_arrow(row, boxes, where)
        arrows.append(row)

    figures = []
    per_box = {}
    for i, figure in enumerate(top.get('figures', [])):
        where = 'figures[%d]' % i
        _exact(figure, _FIGURE, ('id', 'label', 'claim'), where)
        take(figure, where)
        _label(figure['label'], rules.LIMITS['max_label'], where + '.label')
        claim = _claim(figure, 'figure', where)
        row = {'id': figure['id'], 'role': 'figure', 'label': figure['label'], 'claim': claim, 'box': None}
        _figure_text(row, where)
        if 'box' in figure:
            if not isinstance(figure['box'], str) or figure['box'] not in boxes:
                raise Refusal('box-unknown', field=where + '.box')
            box = boxes[figure['box']]
            if box['kind'] != 'folder':
                raise Refusal('figure-box-not-folder', field=where + '.box')
            if claim['type'] != 'count' or claim.get('where') != {'path_prefix': [box['prefix']]}:
                raise Refusal('figure-not-about-its-box', field=where + '.claim')
            per_box[box['id']] = per_box.get(box['id'], 0) + 1
            if per_box[box['id']] > rules.LIMITS['max_figures_per_box']:
                raise Refusal('too-many-figures', box=box['id'], limit=rules.LIMITS['max_figures_per_box'])
            row['box'] = box['id']
        figures.append(row)

    return {
        'sha256': report.sha256_hex(data), 'title': top['title'], 'repository': top['repository'], 'analysis': top.get('analysis'),
        'layers': layers, 'boxes': box_list, 'arrows': arrows, 'figures': figures,
    }
