"""The names of the steps."""
from demo.util.text import clean

STAGES = ('features', 'score', 'store')


def stage_names():
    return [clean(s) for s in STAGES]
