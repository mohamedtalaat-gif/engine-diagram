"""Keeps a score under the cleaned request."""
from demo.util.text import clean

_DB = {}


def save(request, value):
    _DB[clean(request)] = value


def load(request):
    return _DB.get(clean(request))
