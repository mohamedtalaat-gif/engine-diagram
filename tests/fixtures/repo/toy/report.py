"""Writes a report."""
import json

from .util import pick

Row = tuple


def emit(rows):
    out = [str(r) for r in rows]
    print(json.dumps(out))


def render(kind, rows):
    table = {'json': emit}
    return pick(table, kind)(rows)


def quiet(rows):
    return len(rows)
