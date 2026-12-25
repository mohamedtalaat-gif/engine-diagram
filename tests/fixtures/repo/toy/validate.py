"""The input gate."""
import re

_ALLOWED = re.compile(r'[A-Za-z0-9=#()+-]+')


class Validator:
    """Accepts a text that is not empty and holds only the allowed characters."""

    def check(self, text):
        return bool(text) and _ALLOWED.fullmatch(text) is not None


def count_allowed(text):
    return len(_ALLOWED.findall(text))
