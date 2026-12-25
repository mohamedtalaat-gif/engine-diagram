"""The blend of the largest feature and the mean."""
from demo.util.maths import mean


def blend(values, weight):
    return weight * max(values) + (1 - weight) * mean(values)
