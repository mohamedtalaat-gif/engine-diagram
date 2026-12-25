"""Builds the features of a request."""
from demo.features.rules import rule_names
from demo.util.maths import mean


def build_features(request):
    names = rule_names()
    return {name: mean([len(request), len(name)]) for name in names}
