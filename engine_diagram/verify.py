"""
Makes the claims file of a diagram, hands it to claims-ledger with the folder, and gives back the ledger and the state of every item.
This module reads nothing of the code and decides nothing about it. MIT licence.
"""
from claims_ledger import ledger as claims_ledger_ledger
from claims_ledger import rules as claims_ledger_rules
from claims_ledger.errors import Refusal as LedgerRefusal

from . import report, rules
from .errors import Refusal


def check_ledger_version():
    if claims_ledger_rules.VERSION != rules.LEDGER_VERSION:
        raise Refusal('ledger-version', found=claims_ledger_rules.VERSION, needed=rules.LEDGER_VERSION)


def items(model):
    """Every item of the model in the order of the file: boxes, then arrows, then figures."""
    return list(model['boxes']) + list(model['arrows']) + list(model['figures'])


def claims_document(model):
    """The claims file, as bytes, whose claims are the claims of the items. The id of an item is the id of its claim, and the label
    of a box of a definition is the name that the claim shows."""
    claims = []
    for item in items(model):
        claim = dict(item['claim'])
        claim['id'] = item['id']
        if item['role'] == 'box' and item['kind'] == 'definition':
            claim['shown'] = item['label']
        claims.append(claim)
    doc = {'format': rules.CLAIMS_FORMAT, 'repository': model['repository'], 'claims': claims}
    if model['analysis'] is not None:
        doc['analysis'] = model['analysis']
    return report.canonical(doc)


def run(model, root, max_data_bytes=None):
    """(ledger, {item id: ledger entry}). Raises Refusal('ledger-refused') when claims-ledger refuses the run."""
    check_ledger_version()
    raw = claims_document(model)
    try:
        result = claims_ledger_ledger.verify(raw, root, max_data_bytes)
    except LedgerRefusal as e:
        detail = {k: str(v)[:80] for k, v in sorted(e.detail.items())}
        raise Refusal('ledger-refused', ledger_code=e.code, ledger_detail=detail)
    return result, {e['id']: e for e in result['claims']}
