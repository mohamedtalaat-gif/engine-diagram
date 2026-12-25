"""The hash of the rules and the bytes that are hashed. A diagram holds no date, no machine and no absolute path. MIT licence."""
import hashlib
import json

from . import rules


def canonical(obj):
    """The object as bytes that are the same for the same content: sorted keys, no spaces, ASCII."""
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def rules_description():
    """Everything that decides what a diagram looks like apart from the claims and the files."""
    return {
        'quantity': rules.QUANTITY, 'ledger_version': rules.LEDGER_VERSION, 'diagram_format': rules.DIAGRAM_FORMAT,
        'claims_format': rules.CLAIMS_FORMAT, 'limits': rules.LIMITS, 'themes': list(rules.THEMES), 'defaults': rules.DEFAULTS,
        'role_types': {k: list(v) for k, v in rules.ROLE_TYPES.items()}, 'layout': rules.LAYOUT, 'tints': rules.TINTS,
        'palette': rules.PALETTE, 'min_text_contrast': rules.MIN_TEXT_CONTRAST, 'min_graphic_contrast': rules.MIN_GRAPHIC_CONTRAST,
        'styles': rules.STYLES, 'import_style': rules.IMPORT_STYLE, 'results': list(rules.RESULTS), 'verdicts': list(rules.VERDICTS),
        'codes': rules.CODES, 'not_checked': rules.NOT_CHECKED,
    }


def rules_sha256():
    return hashlib.sha256(canonical(rules_description())).hexdigest()


def count(n, word, many=None):
    """The number and the word in the form that goes with it: '1 claim', '2 claims', '2 boxes' (the plural is given when it is not word + s)."""
    return '%d %s' % (n, word if n == 1 else many or word + 's')


def article(word):
    """'a' or 'an' for the word that follows."""
    return 'an' if word[:1] in 'aeiou' else 'a'


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()
