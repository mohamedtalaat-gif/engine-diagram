"""The descriptors of a text."""
from .util import clamp


class DescriptorEngine:
    scale = 0.5

    def compute(self, text):
        weight = self._weight(text)
        return {'length': len(text), 'weight': clamp(weight * self.scale, 0.0, 10.0)}

    def _weight(self, text):
        return sum(ord(ch) % 7 for ch in text)

    @staticmethod
    def names():
        return ('length', 'weight')
