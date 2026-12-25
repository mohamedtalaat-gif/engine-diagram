"""The scorer."""
from typing import TYPE_CHECKING

from demo.scoring.blend import blend
from demo.util.maths import clamp

if TYPE_CHECKING:
    from demo.pipeline.stages import stage_names


class Scorer:
    def score(self, feats):
        return clamp(blend(list(feats.values()), 0.6), 0, 100)

    def explain(self, request):
        from demo.store.files import load
        return load(request)
