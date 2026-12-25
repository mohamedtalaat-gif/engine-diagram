"""
Drafts: the blocks and the items of a diagram file for a folder as it is now. Each item is checked by claims-ledger before it is given
back, so that a drafted item is verified at the moment it is drafted. MIT licence.
"""
import json

from claims_ledger import ledger as claims_ledger_ledger
from claims_ledger.errors import Refusal as LedgerRefusal

from . import diagramfile, report, rules, verify
from .errors import Refusal


def _ledger_refusal(e):
    return Refusal('draft-refused', ledger_code=e.code, ledger_detail={k: str(v)[:80] for k, v in sorted(e.detail.items())})


def _id(value):
    if not diagramfile.valid_id(value):
        raise Refusal('draft-bad-id')


def _layer(value):
    if not diagramfile.valid_id(value):
        raise Refusal('bad-id', field='layer')


def _label(value):
    if value is not None and not diagramfile.printable(value, rules.LIMITS['max_label']):
        raise Refusal('bad-label', field='label')


def repository(root, source_roots=None, exclude=None, max_bytes=None):
    """The blocks repository and analysis of a diagram file."""
    verify.check_ledger_version()
    try:
        return claims_ledger_ledger.draft_repository(root, source_roots, exclude, max_bytes)
    except LedgerRefusal as e:
        raise _ledger_refusal(e)


def _verified(root, block, claims):
    """The entries of the claims, checked against the folder with the blocks of the drafted file."""
    doc = {'format': rules.CLAIMS_FORMAT, 'repository': block['repository'], 'analysis': block['analysis'], 'claims': claims}
    try:
        return {e['id']: e for e in claims_ledger_ledger.verify(report.canonical(doc), root)['claims']}
    except LedgerRefusal as e:
        raise _ledger_refusal(e)


def box(root, item_id, layer, path, qualname, label=None, kind=None, source_roots=None, exclude=None, max_bytes=None):
    """A box of a definition."""
    verify.check_ledger_version()
    _id(item_id)
    _layer(layer)
    _label(label)
    try:
        claim = claims_ledger_ledger.draft_defines(root, item_id, path, qualname, kind, source_roots, exclude, max_bytes)
    except LedgerRefusal as e:
        raise _ledger_refusal(e)
    claim.pop('id')
    item = {'id': item_id, 'layer': layer, 'label': qualname.rsplit('.', 1)[-1] if label is None else label, 'claim': claim}
    return item


def folder(root, item_id, layer, prefix, label=None, source_roots=None, exclude=None, max_bytes=None):
    """A box of a folder, with the number of files that code-facts reads in it."""
    verify.check_ledger_version()
    _id(item_id)
    _layer(layer)
    _label(label)
    block = repository(root, source_roots, exclude, max_bytes)
    claim = {'type': 'count', 'of': 'files', 'equals': 0, 'where': {'path_prefix': [prefix]}}
    probe = _verified(root, block, [dict(claim, id='probe')])['probe']
    n = probe['evidence'].get('counted')
    if probe['result'] == 'not-checked' or not isinstance(n, int):
        raise Refusal('draft-refused', ledger_code=probe['reason'] or 'no-count')
    claim['equals'] = n
    name = prefix[:-1]
    item = {'id': item_id, 'layer': layer, 'label': name.rsplit('/', 1)[-1] if label is None else label, 'claim': claim}
    diagramfile.load(_one_box_file(item, block))
    return item


def _one_box_file(item, block):
    """A diagram file of one layer and one box, to hold a drafted box to the rules of the file."""
    doc = {'format': rules.DIAGRAM_FORMAT, 'title': 'draft', 'repository': block['repository'], 'analysis': block['analysis'],
           'layers': [{'id': item['layer'], 'title': 'draft'}], 'boxes': [item]}
    return json.dumps(doc).encode('utf-8')


def arrow(root, item_id, tail, head, kind, tail_file, head_file, caller=None, callee=None, source_roots=None, exclude=None, max_bytes=None):
    """An arrow of an import (kind 'imports') or of a call (kind 'calls') from file to file. The import kind is the first of module, conditional,
    deferred and type-only that is found."""
    verify.check_ledger_version()
    _id(item_id)
    block = repository(root, source_roots, exclude, max_bytes)
    if kind == 'imports':
        names = ('module', 'conditional', 'deferred', 'type-only')
        claims = [{'id': 'k%d' % i, 'type': 'imports', 'from': tail_file, 'to': head_file, 'kind': k} for i, k in enumerate(names)]
        found = _verified(root, block, claims)
        for i, k in enumerate(names):
            if found['k%d' % i]['result'] == 'verified':
                return {'id': item_id, 'from': tail, 'to': head, 'claim': {'type': 'imports', 'from': tail_file, 'to': head_file, 'kind': k}}
        raise Refusal('draft-edge-missing', kind='imports')
    claim = {'type': 'calls', 'file': tail_file, 'caller': caller, 'to': {'file': head_file, 'qualname': callee}}
    entry = _verified(root, block, [dict(claim, id='probe')])['probe']
    if entry['result'] != 'verified':
        raise Refusal('draft-edge-missing', kind='calls', reason=entry['reason'])
    return {'id': item_id, 'from': tail, 'to': head, 'claim': claim}


def figure(root, item_id, label, of, prefix, box_id=None, source_roots=None, exclude=None, max_bytes=None):
    """A figure that is the number of functions, classes, imports, calls or files below a folder."""
    verify.check_ledger_version()
    _id(item_id)
    if not diagramfile.printable(label, rules.LIMITS['max_label']):
        raise Refusal('bad-label', field='label')
    if of not in ('files', 'functions', 'classes', 'imports', 'calls'):
        raise Refusal('bad-option', option='of', problem='one of files, functions, classes, imports, calls')
    block = repository(root, source_roots, exclude, max_bytes)
    claim = {'type': 'count', 'of': of, 'equals': 0, 'where': {'path_prefix': [prefix]}}
    probe = _verified(root, block, [dict(claim, id='probe')])['probe']
    n = probe['evidence'].get('counted')
    if probe['result'] == 'not-checked' or not isinstance(n, int):
        raise Refusal('draft-refused', ledger_code=probe['reason'] or 'no-count')
    claim['equals'] = n
    item = {'id': item_id, 'label': label, 'claim': claim}
    if box_id is not None:
        item['box'] = box_id
    return item
