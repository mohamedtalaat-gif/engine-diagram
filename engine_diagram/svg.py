"""
Writes the drawing as one SVG file. The file holds no script, no link, no font file, no picture and no address that is fetched; its
colours are set by a style element for the light scheme and the dark scheme, and every number in it is a whole number, so that
the same drawing gives the same bytes on every machine. MIT licence.
"""
from . import report, rules
from .layout import figure_line, text_width

L = rules.LAYOUT
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
BASELINE = L['line_height'] - 4

_COLORS = ('bg', 'text', 'muted', 'band_a', 'band_b', 'band_text', 'import', 'call', 'unchecked', 'pill_fill', 'pill_text',
           'figure_fill', 'figure_stroke', 'figure_text')


def esc(text):
    """The text for the content of an element. No attribute of the file holds a text that came from outside, so quotes are not escaped."""
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def plain(text, longest=80):
    """Text that came from a claim, made safe to print: printable ASCII only, and no longer than `longest`."""
    out = ''.join(c if 0x20 <= ord(c) <= 0x7e else '?' for c in text)
    return out if len(out) <= longest else out[:longest - 3] + '...'


def _vars(scheme):
    p = rules.PALETTE[scheme]
    parts = ['--%s:%s' % (k.replace('_', '-'), p[k]) for k in _COLORS]
    for i in range(rules.TINTS):
        parts.append('--tf%d:%s;--ts%d:%s;--tt%d:%s' % (i, p['tint_fill'][i], i, p['tint_stroke'][i], i, p['tint_text'][i]))
    return ';'.join(parts)


def stylesheet(theme):
    """The style element: the colours of the scheme, or of both schemes with the dark one under the media query, and the rules."""
    if theme == 'light':
        head = 'svg{%s}' % _vars('light')
    elif theme == 'dark':
        head = 'svg{%s}' % _vars('dark')
    else:
        head = 'svg{%s}@media (prefers-color-scheme:dark){svg{%s}}' % (_vars('light'), _vars('dark'))
    tints = ''.join('.t%d rect{fill:var(--tf%d);stroke:var(--ts%d)}.t%d text{fill:var(--tt%d)}' % (i, i, i, i, i) for i in range(rules.TINTS))
    body = (
        '.bg{fill:var(--bg)}text{fill:var(--text)}.muted{fill:var(--muted)}'
        '.sa{fill:var(--band-a)}.sb{fill:var(--band-b)}.bt{fill:var(--band-text)}'
        '.box rect{stroke-width:1.5}.nc rect{stroke-dasharray:5 3}'
        '.l{fill:none;stroke:currentColor;stroke-width:1.5}.tri{fill:currentColor;stroke:none}.chev{fill:none;stroke:currentColor;stroke-width:1.5}'
        '.c-import{color:var(--import)}.c-call{color:var(--call)}.c-unchecked{color:var(--unchecked)}'
        '.pill{fill:var(--pill-fill);stroke:var(--unchecked)}.pill-text{fill:var(--pill-text)}'
        '.fig{fill:var(--figure-fill);stroke:var(--figure-stroke)}.fig-text{fill:var(--figure-text)}.fig.ncf{stroke-dasharray:5 3}'
        '.sample{fill:var(--figure-fill);stroke:var(--figure-stroke);stroke-width:1.5}.sample.ncf{stroke-dasharray:5 3}'
    )
    return head + tints + body


def _text(x, y, text, cls=None, extra=''):
    """A text element whose top is at y, set to the width that was checked."""
    c = ' class="%s"' % cls if cls else ''
    return '<text x="%d" y="%d"%s textLength="%d" lengthAdjust="spacing"%s>%s</text>' % (x, y + BASELINE, c, text_width(text), extra, esc(text))


def _head(h, shape, color_class):
    """The head of an arrow: a filled triangle for an import, two strokes for a call. `h` is the tip and the direction it points."""
    x, y, d = h['x'], h['y'], h['dir']
    n, half, c = L['arrow_length'], L['arrow_half'], L['chevron_half']
    if shape == 'triangle':
        if d == 'down':
            pts = '%d,%d %d,%d %d,%d' % (x, y, x - half, y - n, x + half, y - n)
        elif d == 'up':
            pts = '%d,%d %d,%d %d,%d' % (x, y, x - half, y + n, x + half, y + n)
        else:
            pts = '%d,%d %d,%d %d,%d' % (x, y, x - n, y - half, x - n, y + half)
        return '<polygon class="tri" points="%s"/>' % pts
    m = n - 1
    if d == 'down':
        pts = '%d,%d %d,%d %d,%d' % (x - c, y - m, x, y, x + c, y - m)
    elif d == 'up':
        pts = '%d,%d %d,%d %d,%d' % (x - c, y + m, x, y, x + c, y + m)
    else:
        pts = '%d,%d %d,%d %d,%d' % (x - m, y - c, x, y, x - m, y + c)
    return '<polyline class="chev" points="%s"/>' % pts


def _arrow_class(style, claim_type):
    """(color class, dash, head shape) of an arrow: an arrow that is not checked has its own colour and dash, and the head of its claim."""
    spec = rules.STYLES[style]
    if style == 'not-checked':
        return 'c-unchecked', spec['dash'], 'chevron' if claim_type == 'calls' else 'triangle'
    return 'c-' + spec['color'], spec['dash'], spec['head']


def _line_attrs(dash):
    return ' stroke-dasharray="%s"' % dash if dash else ''


def what_arrow(model, a, state):
    """The words that say what an arrow is, for the tooltip and for the text alternative."""
    boxes = {b['id']: b for b in model['boxes']}
    claim = a['claim']
    if claim['type'] == 'imports':
        kind = {'module': 'import at module scope', 'conditional': 'conditional import', 'deferred': 'deferred import',
                'type-only': 'import for type checking only'}[claim['kind']]
    else:
        kind = 'call'
    return '%s -> %s: %s, %s' % (boxes[a['from']]['label'], boxes[a['to']]['label'], kind, state)


def describe(model, states, summary_line):
    """The text alternative of the diagram: the layers with their boxes, and every arrow with its state."""
    parts = [summary_line]
    for i, layer in enumerate(model['layers']):
        names = ', '.join('%s (%s)' % (b['label'], states[b['id']]) for b in model['boxes'] if b['layer'] == i)
        parts.append('Layer %s: %s.' % (layer['title'], names))
    if model['arrows']:
        parts.append('Arrows: ' + '; '.join(what_arrow(model, a, states[a['id']]) for a in model['arrows']) + '.')
    if model['figures']:
        parts.append('Figures: ' + '; '.join('%s' % figure_line(f, states[f['id']]) for f in model['figures']) + '.')
    return ' '.join(parts)


def render(drawing, model, states, provenance, theme, summary_line):
    """The bytes of the SVG file."""
    W, H = drawing['width'], drawing['height']
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n']
    out.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-labelledby="t d" '
               'font-family="%s" font-size="%d">\n' % (W, H, W, H, FONT, L['font_size']))
    out.append('<title id="t">%s</title>\n' % esc(model['title']))
    out.append('<desc id="d">%s</desc>\n' % esc(describe(model, states, summary_line)))
    out.append('<metadata>%s</metadata>\n' % esc(report.canonical(provenance).decode('ascii')))
    out.append('<style>%s</style>\n' % stylesheet(theme))
    out.append('<rect class="bg" x="0" y="0" width="%d" height="%d"/>\n' % (W, H))
    out.append(_text(drawing['title']['x'], drawing['title']['y'], drawing['title']['text'], extra=' font-weight="bold"') + '\n')
    for b in drawing['bands']:
        out.append('<g><rect class="%s" x="%d" y="%d" width="%d" height="%d"/>%s</g>\n' % (
            's' + 'ab'[b['shade']], b['x'], b['y'], b['w'], b['h'], _text(b['title_x'], b['title_y'], b['title'], 'bt')))
    labels = {b['id']: b['label'] for b in model['boxes']}
    by_id = {a['id']: a for a in model['arrows']}
    box_items = {b['id']: b for b in model['boxes']}
    for a in drawing['arrows']:
        color, dash, shape = _arrow_class(a['style'], a['claim_type'])
        item = by_id[a['id']]
        out.append('<g class="%s"><title>%s</title><path class="l" d="%s"%s/>%s' % (
            color, esc(what_arrow(model, item, a['state'])), a['d'], _line_attrs(dash), _head(a['head'], shape, color)))
        if a['pill']:
            p = a['pill']
            out.append('<rect class="pill" x="%d" y="%d" width="%d" height="%d" rx="9"/>%s' % (
                p['x'], p['y'], p['w'], p['h'], _text(p['text_x'], p['text_y'], L['pill_text'], 'pill-text')))
        out.append('</g>\n')
    for b in drawing['boxes']:
        item = box_items[b['id']]
        cls = 'box t%d%s' % (b['tint'], '' if b['state'] == 'verified' else ' nc')
        what = ('definition %s in %s' % (item['qualname'], item['file']) if item['kind'] == 'definition' else 'folder %s' % item['prefix'])
        out.append('<g class="%s"><title>%s</title><rect x="%d" y="%d" width="%d" height="%d" rx="4"/>' % (
            cls, esc('%s: %s, %s' % (labels[b['id']], plain(what, 160), b['state'])), b['x'], b['y'], b['w'], b['h']))
        for t in b['lines']:
            out.append(_text(t['x'], t['y'], t['text']))
        out.append('</g>\n')
    for f in drawing['figures']:
        out.append('<g><rect class="fig%s" x="%d" y="%d" width="%d" height="%d" rx="4"/>%s</g>\n' % (
            '' if f['state'] == 'verified' else ' ncf', f['x'], f['y'], f['w'], f['h'], _text(f['text_x'], f['text_y'], f['text'], 'fig-text')))
    for e in drawing['legend']:
        cy = e['y'] + L['line_height'] // 2
        if e['kind'] == 'line':
            color, dash, shape = _arrow_class(e['style'], 'calls' if e['style'] == 'call' else 'imports')
            tip = {'x': e['x'] + L['legend_sample'], 'y': cy, 'dir': 'right'}
            out.append('<g class="%s"><path class="l" d="M%d %dH%d"%s/>%s</g>' % (
                color, e['x'], cy, e['x'] + L['legend_sample'] - L['arrow_length'], _line_attrs(dash), _head(tip, shape, color)))
        else:
            out.append('<rect class="sample ncf" x="%d" y="%d" width="%d" height="%d" rx="3"/>' % (
                e['x'] + 6, cy - 7, L['legend_sample'] - 12, 14))
        out.append(_text(e['text_x'], e['text_y'], e['text'], 'muted') + '\n')
    for line in drawing['footer']:
        out.append(_text(line['x'], line['y'], line['text'], 'muted') + '\n')
    out.append('</svg>\n')
    return ''.join(out).encode('ascii')
