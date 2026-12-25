"""Arithmetic helpers."""


def mean(values):
    return sum(values) / len(values)


def clamp(x, low, high):
    return max(low, min(high, x))
