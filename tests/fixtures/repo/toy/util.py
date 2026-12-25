"""Small helpers."""


def clamp(x, low, high):
    return max(low, min(high, x))


def pick(table, key):
    return table[key]


def shout(text):
    return text.upper()
