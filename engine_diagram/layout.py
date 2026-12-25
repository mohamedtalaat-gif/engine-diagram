"""
The layout: from the model and the state of every item to a drawing, a plain dictionary of whole-pixel positions. The layers are rows
in the order of the file, the boxes of a row stand in the order of the file, and an arrow that crosses a row between its two boxes
passes through a free lane in that row. An arrow leaves a box straight, bends in the gap between two rows and enters straight, so that
no line of an arrow runs through a box. Nothing here is random and nothing depends on the machine. MIT licence.
"""
from fractions import Fraction

from . import rules
from .errors import Refusal

L = rules.LAYOUT


def text_width(text):
    return L['char_width'] * len(text)


def _wrap(text, chars):
    """The words of `text` set in lines of at most `chars` characters; a word longer than that stands alone."""
    lines = []
    line = ''
    for word in text.split(' '):
        if line and len(line) + 1 + len(word) > chars:
            lines.append(line)
            line = word
        else:
            line = word if not line else line + ' ' + word
    lines.append(line)
    return lines


def figure_line(figure, state):
    """The text of a figure: the number and its label when the claim is verified, the label and the words not checked otherwise."""
    if state == 'verified':
        return '%s %s' % (figure['number'], figure['label'])
    return '%s: %s' % (figure['label'], L['pill_text'])


def _rows_x(rows, widths):
    """{key: (left, width)} of the items of every row, relative to the left of the widest row, each row centred on the same axis; and the
    width of the widest row. A key is ('b', box id) or ('v', arrow id)."""
    totals = []
    for row in rows:
        totals.append(sum(widths[k] for k in row) + L['item_gap'] * (len(row) - 1))
    wide = max(totals) if totals else 0
    pos = {}
    for row, total in zip(rows, totals):
        x = (wide - total) // 2
        for k in row:
            pos[k] = (x, widths[k])
            x += widths[k] + L['item_gap']
    return pos, wide


def _slot_x(row, pos, s):
    """The x of the place before the item `s` of the row (after the last item when s is the length)."""
    if s == 0:
        return pos[row[0]][0] - L['item_gap'] // 2
    if s == len(row):
        left, w = pos[row[-1]]
        return left + w + L['item_gap'] // 2
    a_left, a_w = pos[row[s - 1]]
    return (a_left + a_w + pos[row[s]][0]) // 2


_PLACES = tuple(Fraction(n, d) for n, d in ((1, 2), (2, 5), (3, 5), (3, 10), (7, 10), (1, 5), (4, 5), (1, 10), (9, 10)))


def _point(p0, p1, p2, p3, t):
    """The point of a cubic curve at t (a Fraction), as whole numbers, by exact arithmetic."""
    u = 1 - t
    x = u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0]
    y = u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1]
    return int(round(x)), int(round(y))


def _rect_hit(a, b, margin=0):
    """True when two rectangles (x, y, w, h) overlap, each grown by `margin`."""
    return not (a[0] + a[2] + margin <= b[0] or b[0] + b[2] + margin <= a[0] or a[1] + a[3] + margin <= b[1] or b[1] + b[3] + margin <= a[1])


def build(model, states, footer_text):
    """The drawing of the model. `states` gives 'verified' or 'not-checked' for every id of an item, and `footer_text` is the list of the
    lines of the footer before they are wrapped. When a label of an arrow that is not checked finds no free place, every gap between two
    rows is made 24 px higher and the drawing is made again, up to three times."""
    for extra in range(0, L['gap_growth'] * (L['gap_tries'] + 1), L['gap_growth']):
        try:
            return _build(model, states, footer_text, extra)
        except Refusal as e:
            if e.code != 'label-no-room' or extra == L['gap_growth'] * L['gap_tries']:
                raise


def _build(model, states, footer_text, extra):
    boxes = {b['id']: b for b in model['boxes']}
    arrows = model['arrows']
    n_layers = len(model['layers'])

    # the lines of every box: its label, the words not checked, and its figures
    figs_of = {}
    stray = []
    for f in model['figures']:
        if f['box'] is None:
            stray.append(f)
        else:
            figs_of.setdefault(f['box'], []).append(f)
    lines = {}
    for b in model['boxes']:
        ls = [b['label']]
        if states[b['id']] != 'verified':
            ls.append(L['pill_text'])
        ls.extend(figure_line(f, states[f['id']]) for f in figs_of.get(b['id'], []))
        lines[b['id']] = ls

    # which end of an arrow is the upper one, and how many entries every edge of a box has
    order_in_row = {}
    rows = [[] for _ in range(n_layers)]
    for b in model['boxes']:
        order_in_row[b['id']] = len(rows[b['layer']])
        rows[b['layer']].append(('b', b['id']))
    top_count = {b: 0 for b in boxes}
    bottom_count = {b: 0 for b in boxes}
    geo = {}
    for a in arrows:
        la, lb = boxes[a['from']]['layer'], boxes[a['to']]['layer']
        if la == lb:
            left, right = (a['from'], a['to']) if order_in_row[a['from']] < order_in_row[a['to']] else (a['to'], a['from'])
            geo[a['id']] = {'kind': 'row', 'left': left, 'right': right, 'head': a['to']}
            top_count[left] += 1
            top_count[right] += 1
        else:
            upper, lower = (a['from'], a['to']) if la < lb else (a['to'], a['from'])
            geo[a['id']] = {'kind': 'span', 'upper': upper, 'lower': lower, 'head': a['to']}
            bottom_count[upper] += 1
            top_count[lower] += 1

    widths = {}
    heights = {}
    for b in model['boxes']:
        w = max(L['box_min_width'], max(text_width(t) for t in lines[b['id']]) + 2 * L['box_pad_x'],
                (max(top_count[b['id']], bottom_count[b['id']]) + 1) * L['port_pitch'])
        widths[('b', b['id'])] = w
        heights[b['id']] = 2 * L['box_pad_y'] + L['line_height'] * len(lines[b['id']])

    # a free lane in every row that an arrow crosses between its two boxes, at the place nearest to the straight line between the boxes
    for a in sorted((a for a in arrows if geo[a['id']]['kind'] == 'span'), key=lambda a: a['id']):
        g = geo[a['id']]
        up, lo = boxes[g['upper']]['layer'], boxes[g['lower']]['layer']
        g['lanes'] = {}
        for j in range(up + 1, lo):
            pos, _ = _rows_x(rows, widths)
            cu = pos[('b', g['upper'])][0] + pos[('b', g['upper'])][1] // 2
            cl = pos[('b', g['lower'])][0] + pos[('b', g['lower'])][1] // 2
            target = cu + (cl - cu) * (j - up) // (lo - up)
            best = min(range(len(rows[j]) + 1), key=lambda s: (abs(_slot_x(rows[j], pos, s) - target), s))
            rows[j].insert(best, ('v', a['id'], j))
            widths[('v', a['id'], j)] = L['lane_width']
            g['lanes'][j] = ('v', a['id'], j)

    pos, wide = _rows_x(rows, widths)

    # arcs over a row and the room that they need above it
    arc_h = {}
    room = [0] * n_layers
    rank = {}
    for a in sorted(arrows, key=lambda a: a['id']):
        g = geo[a['id']]
        if g['kind'] == 'row':
            layer = boxes[g['left']]['layer']
            row = rows[layer]
            depth = row.index(('b', g['right'])) - row.index(('b', g['left'])) - 1
            k = rank.get((layer, depth), 0)
            rank[(layer, depth)] = k + 1
            h = L['arc_base'] + L['arc_step'] * min(depth, L['arc_depth_cap']) + L['arc_bump'] * k
            arc_h[a['id']] = h
            room[layer] = max(room[layer], (3 * h + 3) // 4 + L['pill_height'] // 2 + L['arc_room'])

    # sizes of the sides
    title_col = max(text_width(layer['title']) for layer in model['layers']) + L['title_col_pad']
    title_w = text_width(model['title'])
    fig_texts = [figure_line(f, states[f['id']]) for f in stray]
    fig_w = [text_width(t) + 2 * L['figure_pad_x'] for t in fig_texts]
    legend = _legend(model, arrows, states)
    legend_w = [e['width'] for e in legend]
    pill_w = text_width(L['pill_text']) + 2 * L['pill_pad_x']
    side = pill_w // 2 - L['margin'] + 1 if any(states[a['id']] != 'verified' for a in arrows) else 0
    need_w = max([L['min_canvas_width'], 2 * L['margin'] + title_col + wide + side, 2 * L['margin'] + title_w] + [2 * L['margin'] + w for w in fig_w + legend_w])
    canvas_w = need_w
    origin = L['margin'] + title_col + (canvas_w - 2 * L['margin'] - title_col - wide - side) // 2

    # rows from the top
    y = L['margin'] + L['line_height']
    bands = []
    for i, layer in enumerate(model['layers']):
        before = max(L['gap_y'] + extra if i else 24, room[i])
        row_h = max(heights[k[1]] for k in rows[i] if k[0] == 'b')
        top = y + before
        h = 2 * L['band_pad_y'] + row_h
        bands.append({'id': layer['id'], 'title': layer['title'], 'x': 0, 'y': top, 'w': canvas_w, 'h': h, 'tint': i % rules.TINTS,
                      'shade': i % 2, 'title_x': L['margin'], 'title_y': top + (h - L['line_height']) // 2})
        y = top + h

    box_out = {}
    for i, row in enumerate(rows):
        band = bands[i]
        row_h = band['h'] - 2 * L['band_pad_y']
        for k in row:
            if k[0] != 'b':
                continue
            bid = k[1]
            left, w = pos[k]
            h = heights[bid]
            bx = origin + left
            by = band['y'] + L['band_pad_y'] + (row_h - h) // 2
            tops = []
            for j, text in enumerate(lines[bid]):
                tops.append({'x': bx + (w - text_width(text)) // 2, 'y': by + L['box_pad_y'] + j * L['line_height'], 'text': text})
            box_out[bid] = {'id': bid, 'x': bx, 'y': by, 'w': w, 'h': h, 'tint': i % rules.TINTS, 'state': states[bid], 'lines': tops,
                            'layer': i}

    def lane_cx(key):
        left, w = pos[key]
        return origin + left + w // 2

    # the entries of every edge of a box, in the order of the boxes at the other ends
    entries = {}
    for a in arrows:
        g = geo[a['id']]
        if g['kind'] == 'row':
            lb, rb = box_out[g['left']], box_out[g['right']]
            entries.setdefault((g['left'], 'top'), []).append((rb['x'] + rb['w'] // 2, a['id']))
            entries.setdefault((g['right'], 'top'), []).append((lb['x'] + lb['w'] // 2, a['id']))
        else:
            ub, lb = box_out[g['upper']], box_out[g['lower']]
            lanes = g.get('lanes', {})
            first = lane_cx(lanes[boxes[g['upper']]['layer'] + 1]) if lanes else lb['x'] + lb['w'] // 2
            last = lane_cx(lanes[boxes[g['lower']]['layer'] - 1]) if lanes else ub['x'] + ub['w'] // 2
            entries.setdefault((g['upper'], 'bottom'), []).append((first, a['id']))
            entries.setdefault((g['lower'], 'top'), []).append((last, a['id']))
    port = {}
    for (bid, side), lst in entries.items():
        lst.sort()
        b = box_out[bid]
        for i, (_, aid) in enumerate(lst):
            port[(aid, bid, side)] = b['x'] + (b['w'] * (i + 1)) // (len(lst) + 1)

    # the lines
    arrow_out = []
    pills = []
    solid = [(b['x'], b['y'], b['w'], b['h']) for b in box_out.values()]
    solid += [(t['x'], t['y'], text_width(t['text']), L['line_height']) for t in
              [{'x': bd['title_x'], 'y': bd['title_y'], 'text': bd['title']} for bd in bands]]
    for a in arrows:
        g = geo[a['id']]
        state = states[a['id']]
        style = a['style'] if state == 'verified' else 'not-checked'
        if g['kind'] == 'row':
            lb, rb = box_out[g['left']], box_out[g['right']]
            xa, xb = port[(a['id'], g['left'], 'top')], port[(a['id'], g['right'], 'top')]
            band_top = bands[lb['layer']]['y']
            h = arc_h[a['id']]
            head_left = g['head'] == g['left']
            y0 = lb['y'] - (L['arrow_length'] if head_left else 0)
            y1 = rb['y'] - (0 if head_left else L['arrow_length'])
            d = 'M%d %d V%d C%d %d %d %d %d %d V%d' % (xa, y0, band_top, xa, band_top - h, xb, band_top - h, xb, band_top, y1)
            head = {'x': xa if head_left else xb, 'y': lb['y'] if head_left else rb['y'], 'dir': 'down'}
            curves = [((xa, band_top), (xa, band_top - h), (xb, band_top - h), (xb, band_top))]
        else:
            ub, lb = box_out[g['upper']], box_out[g['lower']]
            up, lo = ub['layer'], lb['layer']
            head_lower = g['head'] == g['lower']
            x = port[(a['id'], g['upper'], 'bottom')]
            y0 = ub['y'] + ub['h'] + (0 if head_lower else L['arrow_length'])
            d = 'M%d %d' % (x, y0)
            curves = []
            for k in range(up, lo):
                yb = bands[k]['y'] + bands[k]['h']
                yn = bands[k + 1]['y']
                ym = (yb + yn) // 2
                nx = lane_cx(g['lanes'][k + 1]) if k + 1 < lo else port[(a['id'], g['lower'], 'top')]
                d += ' V%d C%d %d %d %d %d %d' % (yb, x, ym, nx, ym, nx, yn)
                curves.append(((x, yb), (x, ym), (nx, ym), (nx, yn)))
                if k + 1 < lo:
                    d += ' V%d' % (bands[k + 1]['y'] + bands[k + 1]['h'])
                x = nx
            y1 = lb['y'] - (L['arrow_length'] if head_lower else 0)
            d += ' V%d' % y1
            if head_lower:
                head = {'x': x, 'y': lb['y'], 'dir': 'down'}
            else:
                head = {'x': port[(a['id'], g['upper'], 'bottom')], 'y': ub['y'] + ub['h'], 'dir': 'up'}
        pill = None
        if state != 'verified':
            w = text_width(L['pill_text']) + 2 * L['pill_pad_x']
            # the places for the label: along the first bend, then the last, then the others, at the middle first and then on both sides of it
            order = [curves[0]] + ([curves[-1]] + curves[1:-1] if len(curves) > 1 else [])
            for curve in order:
                for t in _PLACES:
                    cx, cy = _point(*curve, t)
                    rect = (cx - w // 2, cy - L['pill_height'] // 2, w, L['pill_height'])
                    if rect[0] >= 0 and rect[0] + w <= canvas_w and not any(_rect_hit(rect, other) for other in solid + pills):
                        pill = {'x': rect[0], 'y': rect[1], 'w': w, 'h': L['pill_height'], 'text_x': rect[0] + L['pill_pad_x'],
                                'text_y': rect[1] + (L['pill_height'] - L['line_height']) // 2}
                        pills.append(rect)
                        break
                if pill is not None:
                    break
            if pill is None:
                raise Refusal('label-no-room', id=a['id'])
        arrow_out.append({'id': a['id'], 'from': a['from'], 'to': a['to'], 'd': d, 'head': head, 'style': style, 'claim_type': a['claim']['type'],
                          'state': state, 'pill': pill})

    # the row of figures, the legend and the footer
    y += L['gap_y'] // 2
    fig_out = []
    x = L['margin']
    inner = canvas_w - 2 * L['margin']
    used = 0
    for f, text, w in zip(stray, fig_texts, fig_w):
        if used and used + L['figure_gap'] + w > inner:
            y += L['figure_height'] + L['figure_gap']
            used = 0
        fx = L['margin'] + used + (L['figure_gap'] if used else 0)
        fig_out.append({'id': f['id'], 'x': fx, 'y': y, 'w': w, 'h': L['figure_height'], 'text': text, 'state': states[f['id']],
                        'text_x': fx + L['figure_pad_x'], 'text_y': y + (L['figure_height'] - L['line_height']) // 2})
        used += w + (L['figure_gap'] if used else 0)
    if fig_out:
        y += L['figure_height'] + L['gap_y'] // 2

    legend_out = []
    used = 0
    row_y = y
    for e in legend:
        if used and used + L['legend_entry_gap'] + e['width'] > inner:
            row_y += L['line_height'] + 8
            used = 0
        ex = L['margin'] + used + (L['legend_entry_gap'] if used else 0)
        legend_out.append(dict(e, x=ex, y=row_y, text_x=ex + L['legend_sample'] + L['legend_gap'], text_y=row_y))
        used += e['width'] + (L['legend_entry_gap'] if used else 0)
    if legend_out:
        y = row_y + L['line_height'] + 24

    footer = []
    for text in footer_text:
        footer.extend(_wrap(text, inner // L['char_width']))
    footer_out = [{'x': L['margin'], 'y': y + i * L['line_height'], 'text': t} for i, t in enumerate(footer)]
    canvas_h = y + len(footer) * L['line_height'] + L['margin']
    if canvas_w > rules.LIMITS['max_canvas'] or canvas_h > rules.LIMITS['max_canvas']:
        raise Refusal('canvas-too-large', width=canvas_w, height=canvas_h, limit=rules.LIMITS['max_canvas'])

    return {'width': canvas_w, 'height': canvas_h, 'title': {'x': L['margin'], 'y': L['margin'], 'text': model['title']}, 'bands': bands,
            'boxes': [box_out[b['id']] for b in model['boxes']], 'arrows': arrow_out, 'figures': fig_out, 'legend': legend_out,
            'footer': footer_out}


def _legend(model, arrows, states):
    """The entries of the legend: one for every style of line and every state of box that the drawing uses, in a fixed order."""
    used = []
    for a in arrows:
        s = a['style'] if states[a['id']] == 'verified' else 'not-checked'
        if s not in used:
            used.append(s)
    out = []
    for s in rules.STYLES:
        if s in used:
            out.append({'kind': 'line', 'style': s, 'text': rules.STYLES[s]['what'],
                        'width': L['legend_sample'] + L['legend_gap'] + text_width(rules.STYLES[s]['what'])})
    if any(states[b['id']] != 'verified' for b in model['boxes']):
        out.append({'kind': 'box', 'style': 'not-checked', 'text': 'box that is not checked',
                    'width': L['legend_sample'] + L['legend_gap'] + text_width('box that is not checked')})
    return out
