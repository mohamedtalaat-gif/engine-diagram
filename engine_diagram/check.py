"""
The checks of the drawing before it is written: no two items overlap, nothing leaves the canvas, every text is inside the item that holds it,
and no line of an arrow runs through the inside of a box. A drawing that fails is refused and not repaired. The file that is written
is checked once more by the tests with a reader of its own, which shares nothing with this module. MIT licence.
"""
import bisect
import re

from . import rules
from .errors import Refusal
from .layout import text_width

L = rules.LAYOUT
_TOKEN = re.compile(r'([MVC])([-0-9 ]*)')


def rectangles(drawing):
    """[(what, id, x, y, w, h)] of everything that is drawn and must not overlap, apart from the bands that hold the boxes."""
    out = []
    t = drawing['title']
    out.append(('title', 'title', t['x'], t['y'], text_width(t['text']), L['line_height']))
    for b in drawing['bands']:
        out.append(('layer title', b['id'], b['title_x'], b['title_y'], text_width(b['title']), L['line_height']))
    for b in drawing['boxes']:
        out.append(('box', b['id'], b['x'], b['y'], b['w'], b['h']))
    for a in drawing['arrows']:
        if a['pill']:
            p = a['pill']
            out.append(('label', a['id'], p['x'], p['y'], p['w'], p['h']))
    for f in drawing['figures']:
        out.append(('figure', f['id'], f['x'], f['y'], f['w'], f['h']))
    for i, e in enumerate(drawing['legend']):
        out.append(('legend sample', i, e['x'], e['y'], L['legend_sample'], L['line_height']))
        out.append(('legend text', i, e['text_x'], e['text_y'], text_width(e['text']), L['line_height']))
    for i, line in enumerate(drawing['footer']):
        out.append(('footer', i, line['x'], line['y'], text_width(line['text']), L['line_height']))
    return out


def _hit(a, b):
    return a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]


def points(d):
    """The points of the path `d` (M, V and C only, whole numbers), a vertical stretch every 4 px and a curve in 16 steps."""
    pts = []
    x = y = 0
    for cmd, args in _TOKEN.findall(d):
        n = [int(v) for v in args.split()]
        if cmd == 'M':
            x, y = n
            pts.append((x, y))
        elif cmd == 'V':
            step = 4 if n[0] >= y else -4
            for yy in range(y, n[0], step):
                pts.append((x, yy))
            y = n[0]
            pts.append((x, y))
        else:
            x1, y1, x2, y2, x3, y3 = n
            for i in range(1, 17):
                t = i / 16
                u = 1 - t
                pts.append((u ** 3 * x + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t ** 3 * x3,
                            u ** 3 * y + 3 * u * u * t * y1 + 3 * u * t * t * y2 + t ** 3 * y3))
            x, y = x3, y3
    return pts


def check_drawing(drawing):
    """Raises Refusal('overlap') for the first fault found."""
    W, H = drawing['width'], drawing['height']
    rects = rectangles(drawing)
    for what, ident, x, y, w, h in rects:
        if x < 0 or y < 0 or x + w > W or y + h > H:
            raise Refusal('overlap', problem='outside the canvas', item=what, id=str(ident))
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            if _hit(rects[i], rects[j]):
                raise Refusal('overlap', problem='two items overlap', first='%s %s' % (rects[i][0], rects[i][1]), second='%s %s' % (rects[j][0], rects[j][1]))
    for b in drawing['boxes']:
        for t in b['lines']:
            if t['x'] < b['x'] or t['x'] + text_width(t['text']) > b['x'] + b['w'] or t['y'] < b['y'] or t['y'] + L['line_height'] > b['y'] + b['h']:
                raise Refusal('overlap', problem='a text leaves its box', id=b['id'])
    for a in drawing['arrows']:
        p = a['pill']
        if p and (p['text_x'] < p['x'] or p['text_x'] + text_width(L['pill_text']) > p['x'] + p['w']):
            raise Refusal('overlap', problem='a text leaves its label', id=a['id'])
    tops = [b['y'] for b in drawing['bands']]
    ends = [b['y'] + b['h'] for b in drawing['bands']]
    in_row = {}
    for b in drawing['boxes']:
        in_row.setdefault(b['layer'], []).append(b)
    for a in drawing['arrows']:
        for px, py in points(a['d']):
            k = bisect.bisect_right(tops, py) - 1
            if k < 0 or py > ends[k]:
                continue
            for b in in_row.get(k, ()):
                if b['x'] < px < b['x'] + b['w'] and b['y'] < py < b['y'] + b['h']:
                    raise Refusal('overlap', problem='a line runs through a box', arrow=a['id'], box=b['id'])
