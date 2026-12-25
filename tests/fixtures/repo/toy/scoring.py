"""The scorer: it combines the descriptors into one number."""
from typing import TYPE_CHECKING

from . import util
from .descriptors import DescriptorEngine

if TYPE_CHECKING:
    from .report import Row

try:
    from .validate import count_allowed
except ImportError:
    count_allowed = None


class ScoringEngine:
    def __init__(self):
        self.engine = DescriptorEngine()

    def score(self, text):
        values = self.engine.compute(text)
        return self._combine(values)

    def _combine(self, values):
        return round(util.clamp(values['weight'] + values['length'], 0, 100), 2)

    def explain(self, text):
        from .validate import Validator
        return Validator().check(text)
