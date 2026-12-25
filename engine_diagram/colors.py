"""
The contrast of two colours by WCAG 2.1, and the check of every pair of colours that the drawing uses, in both schemes. The
arithmetic is exact (fractions), so that a ratio on the edge of a limit is not decided by a rounding. MIT licence.
"""
from fractions import Fraction

from . import rules
from .errors import Refusal


def channels(color):
    """(r, g, b) of '#rrggbb', each 0 to 255."""
    if not (isinstance(color, str) and len(color) == 7 and color[0] == '#'):
        raise ValueError('not a colour: %r' % (color,))
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _linear(v):
    c = Fraction(v, 255)
    if c <= Fraction(3928, 100000):
        return c / Fraction(1292, 100)
    # ((c + 0.055) / 1.055) ** 2.4 has no exact form; the power is taken in floating point and made a fraction of 12 digits, which is
    # finer than any limit that is compared with
    return Fraction(round((((float(c) + 0.055) / 1.055) ** 2.4) * 10 ** 12), 10 ** 12)


def luminance(color):
    r, g, b = (_linear(v) for v in channels(color))
    return Fraction(2126, 10000) * r + Fraction(7152, 10000) * g + Fraction(722, 10000) * b


def contrast(a, b):
    """The contrast ratio of two colours, as a float of the exact quotient."""
    la, lb = luminance(a), luminance(b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return float((hi + Fraction(5, 100)) / (lo + Fraction(5, 100)))


def pairs(scheme):
    """[(name, foreground, background, needed)] for every pair of colours that is drawn in the scheme."""
    p = rules.PALETTE[scheme]
    text, graphic = rules.MIN_TEXT_CONTRAST, rules.MIN_GRAPHIC_CONTRAST
    out = [('title and footer on the page', p['text'], p['bg'], text), ('muted text on the page', p['muted'], p['bg'], text)]
    for band in ('band_a', 'band_b'):
        out.append(('layer title on ' + band, p['band_text'], p[band], text))
        for k in ('import', 'call', 'unchecked'):
            out.append(('%s line on %s' % (k, band), p[k], p[band], graphic))
        for i in range(rules.TINTS):
            out.append(('outline %d on %s' % (i, band), p['tint_stroke'][i], p[band], graphic))
    for k in ('import', 'call', 'unchecked'):
        out.append(('%s line on the page' % k, p[k], p['bg'], graphic))
    for i in range(rules.TINTS):
        out.append(('label of tint %d' % i, p['tint_text'][i], p['tint_fill'][i], text))
        out.append(('outline of tint %d on its fill' % i, p['tint_stroke'][i], p['tint_fill'][i], graphic))
    out.append(('figure text', p['figure_text'], p['figure_fill'], text))
    out.append(('figure outline on the page', p['figure_stroke'], p['bg'], graphic))
    out.append(('pill text', p['pill_text'], p['pill_fill'], text))
    return out


def check_palette():
    """Raises Refusal('contrast') for the first pair below the contrast that it needs."""
    for scheme in ('light', 'dark'):
        for name, fg, bg, needed in pairs(scheme):
            ratio = contrast(fg, bg)
            if ratio < needed:
                raise Refusal('contrast', scheme=scheme, pair=name, ratio=round(ratio, 2), needed=needed)
