"""Runs the steps in order."""
from demo.features.build import build_features
from demo.scoring.model import Scorer
from demo.store.files import save


def run_pipeline(request):
    feats = build_features(request)
    value = Scorer().score(feats)
    save(request, value)
    return value
