"""
Puts one fault at a time into a copy of the package and runs the tests on the copy. A fault that the tests do not catch (the run of the tests ends
with status 0) is reported as SURVIVED, and each of them is either caught by a test that I add or written down in the README as a change that no
check of mine can see. The faults are changes that I made by hand in one place each, of the kind that a slip in the source would be: a limit one
more, a comparison turned round, a name taken from the other end, a step left out. Each copy writes its own hash of the rules and its own golden
drawings from the changed code before the tests run, so that a stored value that no longer matches is not counted as a catch.

    python scripts/fault_exercise.py --check             looks that every place is found exactly once
    python scripts/fault_exercise.py RESULT.json [N ...] runs all faults, or the numbered ones, and writes the verdicts to RESULT.json

The tests of the budgets and of the README are left out of the copy: the first depend on the speed of the machine while eight copies run at once,
and the second compares the README with the text that it was made from. MIT licence.
"""
import collections
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEFT_OUT = ('test_budget.py', 'test_readme.py', 'test_faults.py')
WORKERS = 8
# The test files that are quick run first, so that a fault that they see ends the run of its copy early. The others follow in the order of their names.
FIRST = ('test_rules', 'test_diagramfile', 'test_edges', 'test_worked', 'test_contrast', 'test_draft', 'test_cli', 'test_build', 'test_svg', 'test_hostile',
         'test_cross_check')

# (file of the package, the text to change, the text to put in its place, what the fault is)
F = [
    # rules.py: the limits
    ('rules.py', "    'max_diagram_bytes': 2000000,", "    'max_diagram_bytes': 2000001,", 'a diagram file one byte larger than the limit is read'),
    ('rules.py', "    'max_depth': 32,", "    'max_depth': 33,", 'a diagram file nested one level deeper'),
    ('rules.py', "    'max_layers': 20,", "    'max_layers': 21,", 'one layer more than the limit'),
    ('rules.py', "    'max_boxes': 200,", "    'max_boxes': 201,", 'one box more than the limit'),
    ('rules.py', "    'max_arrows': 1000,", "    'max_arrows': 1001,", 'one arrow more than the limit'),
    ('rules.py', "    'max_figures': 100,", "    'max_figures': 101,", 'one figure more than the limit'),
    ('rules.py', "    'max_figures_per_box': 3,", "    'max_figures_per_box': 4,", 'four figures in a box'),
    ('rules.py', "    'max_id': 80,", "    'max_id': 81,", 'an id one character longer'),
    ('rules.py', "    'max_label': 40,", "    'max_label': 41,", 'a label one character longer'),
    ('rules.py', "    'max_layer_title': 24,", "    'max_layer_title': 25,", 'a layer title one character longer'),
    ('rules.py', "    'max_title': 100,", "    'max_title': 101,", 'a title one character longer'),
    ('rules.py', "    'max_canvas': 20000,", "    'max_canvas': 20001,", 'a canvas one pixel larger than the limit'),
    ('rules.py', "    'max_number_chars': 30,", "    'max_number_chars': 31,", 'a number of 31 characters'),
    ('rules.py', "LEDGER_VERSION = '1.0.1'", "LEDGER_VERSION = '1.0.0'", 'the version of claims-ledger that is needed is 1.0.0'),
    ('rules.py', "    'box': ('defines', 'count'),", "    'box': ('defines', 'count', 'value'),", 'a box may be a value'),
    ('rules.py', "    'arrow': ('imports', 'calls'),", "    'arrow': ('imports',),", 'an arrow may not be a call'),
    ('rules.py', "    'figure': ('count', 'value'),", "    'figure': ('count',),", 'a figure may not be a value'),
    ('rules.py', "RESULTS = ('verified', 'false', 'not-checked')", "RESULTS = ('verified', 'not-checked', 'false')", 'the results in another order'),
    ('rules.py', "VERDICTS = ('verified', 'incomplete', 'failed')", "VERDICTS = ('verified', 'failed', 'incomplete')", 'the verdicts in another order'),
    # rules.py: the layout sizes
    ('rules.py', "    'font_size': 13,", "    'font_size': 14,", 'a font of 14 px'),
    ('rules.py', "    'char_width': 8,", "    'char_width': 9,", 'a character 9 px wide'),
    ('rules.py', "    'line_height': 16,", "    'line_height': 17,", 'a line 17 px high'),
    ('rules.py', "    'margin': 24,", "    'margin': 25,", 'a margin of 25 px'),
    ('rules.py', "    'box_pad_x': 12,", "    'box_pad_x': 13,", 'a box padded 13 px at the sides'),
    ('rules.py', "    'box_pad_y': 8,", "    'box_pad_y': 9,", 'a box padded 9 px above and below'),
    ('rules.py', "    'box_min_width': 80,", "    'box_min_width': 81,", 'a box at least 81 px wide'),
    ('rules.py', "    'port_pitch': 16,", "    'port_pitch': 17,", 'a port every 17 px'),
    ('rules.py', "    'item_gap': 28,", "    'item_gap': 29,", 'a gap of 29 px between two items'),
    ('rules.py', "    'lane_width': 24,", "    'lane_width': 25,", 'a lane 25 px wide'),
    ('rules.py', "    'band_pad_y': 14,", "    'band_pad_y': 15,", 'a band padded 15 px'),
    ('rules.py', "    'gap_y': 64,", "    'gap_y': 65,", 'a gap of 65 px between two rows'),
    ('rules.py', "    'arc_base': 22,", "    'arc_base': 23,", 'an arc 23 px high at the least'),
    ('rules.py', "    'arc_step': 12,", "    'arc_step': 13,", 'an arc 13 px higher for every box passed'),
    ('rules.py', "    'arc_depth_cap': 8,", "    'arc_depth_cap': 9,", 'the arc grows with up to nine boxes'),
    ('rules.py', "    'arc_bump': 26,", "    'arc_bump': 27,", 'an arc 27 px higher than the one before'),
    ('rules.py', "    'arc_room': 16,", "    'arc_room': 17,", 'room of 17 px above an arc'),
    ('rules.py', "    'arrow_length': 9,", "    'arrow_length': 10,", 'a head 10 px long'),
    ('rules.py', "    'arrow_half': 4,", "    'arrow_half': 5,", 'a head 10 px wide'),
    ('rules.py', "    'chevron_half': 5,", "    'chevron_half': 6,", 'a chevron 12 px wide'),
    ('rules.py', "    'pill_pad_x': 6,", "    'pill_pad_x': 7,", 'a label padded 7 px'),
    ('rules.py', "    'pill_height': 18,", "    'pill_height': 19,", 'a label 19 px high'),
    ('rules.py', "    'figure_pad_x': 10,", "    'figure_pad_x': 11,", 'a figure padded 11 px'),
    ('rules.py', "    'figure_height': 24,", "    'figure_height': 25,", 'a figure 25 px high'),
    ('rules.py', "    'figure_gap': 12,", "    'figure_gap': 13,", 'a gap of 13 px between figures'),
    ('rules.py', "    'legend_sample': 36,", "    'legend_sample': 37,", 'a sample of the legend 37 px wide'),
    ('rules.py', "    'legend_gap': 8,", "    'legend_gap': 9,", 'a gap of 9 px beside a sample'),
    ('rules.py', "    'legend_entry_gap': 24,", "    'legend_entry_gap': 25,", 'a gap of 25 px between two entries of the legend'),
    ('rules.py', "    'min_canvas_width': 640,", "    'min_canvas_width': 641,", 'a canvas at least 641 px wide'),
    ('rules.py', "    'title_col_pad': 12,", "    'title_col_pad': 13,", 'the column of the layer titles 13 px wider'),
    ('rules.py', "    'pill_text': 'not checked',", "    'pill_text': 'not verified',", 'the words on a label are not verified'),
    ('rules.py', "    'gap_growth': 24,", "    'gap_growth': 25,", 'the gaps grow by 25 px'),
    ('rules.py', "    'gap_tries': 3,", "    'gap_tries': 2,", 'the gaps grow twice at the most'),
    ('rules.py', "TINTS = 6", "TINTS = 5", 'five tints'),
    ('rules.py', "MIN_TEXT_CONTRAST = 4.5", "MIN_TEXT_CONTRAST = 4.4", 'text needs a contrast of 4.4'),
    ('rules.py', "MIN_GRAPHIC_CONTRAST = 3.0", "MIN_GRAPHIC_CONTRAST = 2.9", 'a line needs a contrast of 2.9'),
    ('rules.py', "'import-conditional': {'dash': '6 4',", "'import-conditional': {'dash': '6 5',", 'the dash of a conditional import'),
    ('rules.py', "'call': {'dash': '', 'color': 'call', 'head': 'chevron',", "'call': {'dash': '', 'color': 'call', 'head': 'triangle',", 'a call with the head of an import'),
    ('rules.py', "IMPORT_STYLE = {'module': 'import-module', 'conditional': 'import-conditional',", "IMPORT_STYLE = {'module': 'import-module', 'conditional': 'import-deferred',",
     'a conditional import drawn as a deferred one'),
    ('rules.py', "        'figure_fill': '#ffffff', 'figure_stroke': '#6e7781', 'figure_text': '#1f2328',", "        'figure_fill': '#ffffff', 'figure_stroke': '#a8b0b8', 'figure_text': '#1f2328',",
     'a figure outline of the light scheme below the contrast'),
    ('rules.py', "'unchecked': '#8b949e'", "'unchecked': '#484f58'", 'the colour of what is not checked in the dark scheme is nearly the page'),
    # errors.py and report.py
    ('errors.py', "        if code not in rules.CODES:", "        if code not in rules.CODES and False:", 'a code that is not in the closed list is accepted'),
    ('report.py', "json.dumps(obj, sort_keys=True,", "json.dumps(obj, sort_keys=False,", 'the keys of the hashed bytes are not sorted'),
    ('report.py', "separators=(',', ':'), ensure_ascii=True)", "separators=(', ', ': '), ensure_ascii=True)", 'spaces in the hashed bytes'),
    ('report.py', "separators=(',', ':'), ensure_ascii=True)", "separators=(',', ':'), ensure_ascii=False)", 'the hashed bytes are not ASCII'),
    ('report.py', "'palette': rules.PALETTE, ", "", 'the palette is not part of the hash of the rules'),
    ('report.py', "'layout': rules.LAYOUT, ", "", 'the layout is not part of the hash of the rules'),
    ('report.py', "'quantity': rules.QUANTITY, ", "", 'the definitions are not part of the hash of the rules'),
    ('report.py', "'codes': rules.CODES, ", "", 'the codes are not part of the hash of the rules'),
    # colors.py
    ('colors.py', "    if c <= Fraction(3928, 100000):", "    if c <= Fraction(3929, 100000):", 'the switch of the transfer curve moved'),
    ('colors.py', "return c / Fraction(1292, 100)", "return c / Fraction(1293, 100)", 'the linear part of the transfer curve'),
    ('colors.py', "(((float(c) + 0.055) / 1.055) ** 2.4)", "(((float(c) + 0.055) / 1.055) ** 2.3)", 'the exponent of the transfer curve'),
    ('colors.py', "Fraction(2126, 10000) * r", "Fraction(2127, 10000) * r", 'the weight of red'),
    ('colors.py', "Fraction(7152, 10000) * g", "Fraction(7153, 10000) * g", 'the weight of green'),
    ('colors.py', "Fraction(722, 10000) * b", "Fraction(723, 10000) * b", 'the weight of blue'),
    ('colors.py', "return float((hi + Fraction(5, 100)) / (lo + Fraction(5, 100)))", "return float((hi + Fraction(6, 100)) / (lo + Fraction(6, 100)))", 'the offset of the contrast'),
    ('colors.py', "hi, lo = (la, lb) if la >= lb else (lb, la)", "hi, lo = (la, lb)", 'the larger luminance is not taken first'),
    ('colors.py', "            if ratio < needed:", "            if ratio <= needed:", 'a contrast that is exactly the limit fails'),
    ('colors.py', "    for scheme in ('light', 'dark'):\n        for name, fg, bg, needed in pairs(scheme):", "    for scheme in ('light',):\n        for name, fg, bg, needed in pairs(scheme):",
     'the dark scheme is not checked'),
    ('colors.py', "    for band in ('band_a', 'band_b'):", "    for band in ('band_a',):", 'the second band is not checked'),
    ('colors.py', "        out.append(('label of tint %d' % i, p['tint_text'][i], p['tint_fill'][i], text))", "        out.append(('label of tint %d' % i, p['tint_text'][i], p['tint_fill'][i], graphic))",
     'the text of a box needs only the contrast of a line'),
    ('colors.py', "    out.append(('pill text', p['pill_text'], p['pill_fill'], text))", "", 'the words of a label are not checked'),
    ('colors.py', "    out.append(('figure text', p['figure_text'], p['figure_fill'], text))", "", 'the text of a figure is not checked'),
    ('colors.py', "    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))", "    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 4))", 'the blue channel is read from the wrong place'),
    # diagramfile.py
    ('diagramfile.py', "_ID = re.compile(r'[A-Za-z0-9._:-]+')", "_ID = re.compile(r'[A-Za-z0-9._:/-]+')", 'a slash is allowed in an id'),
    ('diagramfile.py', "_ID = re.compile(r'[A-Za-z0-9._:-]+')", "_ID = re.compile(r'[A-Za-z0-9_:-]+')", 'a point is not allowed in an id'),
    ('diagramfile.py', "_ID.fullmatch(value) is not None", "_ID.match(value) is not None", 'an id that only starts well is accepted'),
    ('diagramfile.py', "1 <= len(value) <= rules.LIMITS['max_id']", "1 <= len(value) < rules.LIMITS['max_id']", 'an id of the longest length is refused'),
    ('diagramfile.py', "    return isinstance(text, str) and 1 <= len(text) <= longest and all(0x20 <= ord(c) <= 0x7e for c in text)",
     "    return isinstance(text, str) and 1 <= len(text) <= longest and all(0x20 <= ord(c) <= 0x7f for c in text)", 'a delete character is printable'),
    ('diagramfile.py', "    return isinstance(text, str) and 1 <= len(text) <= longest and all(0x20 <= ord(c) <= 0x7e for c in text)",
     "    return isinstance(text, str) and 1 <= len(text) < longest and all(0x20 <= ord(c) <= 0x7e for c in text)", 'a label of the longest length is refused'),
    ('diagramfile.py', "    return isinstance(text, str) and 1 <= len(text) <= longest and all(0x20 <= ord(c) <= 0x7e for c in text)",
     "    return isinstance(text, str) and 0 <= len(text) <= longest and all(0x20 <= ord(c) <= 0x7e for c in text)", 'an empty label is accepted'),
    ('diagramfile.py', "    return isinstance(text, str) and 1 <= len(text) <= longest and all(0x20 <= ord(c) <= 0x7e for c in text)",
     "    return isinstance(text, str) and 1 <= len(text) <= longest and all(0x1f <= ord(c) <= 0x7e for c in text)", 'a unit separator is printable'),
    ('diagramfile.py', "    if len(text) > rules.LIMITS['max_number_chars']:", "    if len(text) >= rules.LIMITS['max_number_chars']:", 'a number of the longest length is refused'),
    ('diagramfile.py', "        if depth > limit:", "        if depth >= limit:", 'nesting exactly as deep as the limit is refused'),
    ('diagramfile.py', "    if len(data) > rules.LIMITS['max_diagram_bytes']:", "    if len(data) >= rules.LIMITS['max_diagram_bytes']:", 'a file of exactly the limit is refused'),
    ('diagramfile.py', "if text.startswith('\\ufeff'):", "if text.startswith('\\ufeffx'):", 'a byte order mark is accepted'),
    ('diagramfile.py', "parse_constant=_bad_constant", "parse_constant=float", 'NaN and Infinity are read'),
    ('diagramfile.py', "parse_float=_bad_number", "parse_float=float", 'a number with a point is read'),
    ('diagramfile.py', "object_pairs_hook=_pairs", "object_pairs_hook=dict", 'a key twice is read'),
    ('diagramfile.py', "    except RecursionError:\n        raise Refusal('diagram-too-deep')", "    except RecursionError:\n        raise Refusal('diagram-not-json', problem='x')",
     'a file too deep for the reader is called not JSON'),
    ('diagramfile.py', "        text = data.decode('utf-8')", "        text = data.decode('latin-1')", 'the bytes are read as Latin-1'),
    ('diagramfile.py', "    if not isinstance(obj, dict):\n        _fail(where, 'not an object')", "    if not isinstance(obj, (dict, list)):\n        _fail(where, 'not an object')",
     'a list is taken for an object'),
    ('diagramfile.py', "        if k not in keys:\n            _fail(where + '.' + str(k)[:40], 'not allowed')", "        if k not in keys and False:\n            _fail(where + '.' + str(k)[:40], 'not allowed')",
     'a key that is not allowed is accepted'),
    ('diagramfile.py', "    for k in required:\n        if k not in obj:", "    for k in required[1:]:\n        if k not in obj:", 'the first required key is not required'),
    ('diagramfile.py', "    if 'id' in claim:", "    if 'ident' in claim:", 'a claim with an id of its own is accepted'),
    ('diagramfile.py', "    if claim.get('type') not in rules.ROLE_TYPES[role]:", "    if claim.get('type') not in rules.ROLE_TYPES['box']:", 'the kinds of claim are those of a box for every role'),
    ('diagramfile.py', "    if not isinstance(v, str) or not v or len(v) > 512 or '\\x00' in v:", "    if not isinstance(v, str) or not v or len(v) > 513 or '\\x00' in v:", 'a text of the claim one character longer'),
    ('diagramfile.py', "    if not isinstance(v, str) or not v or len(v) > 512 or '\\x00' in v:", "    if not isinstance(v, str) or not v or len(v) > 512:", 'a NUL in a text of the claim'),
    ('diagramfile.py', "    if not isinstance(v, str) or not v or len(v) > 512 or '\\x00' in v:", "    if not isinstance(v, str) or len(v) > 512 or '\\x00' in v:", 'an empty text of the claim'),
    ('diagramfile.py', "and len(prefix) <= 512 and '\\x00' not in prefix and not prefix.startswith('/')", "and len(prefix) <= 513 and '\\x00' not in prefix and not prefix.startswith('/')",
     'a folder one character longer'),
    ('diagramfile.py', "and len(prefix) <= 512 and '\\x00' not in prefix and not prefix.startswith('/')", "and len(prefix) <= 512 and not prefix.startswith('/')", 'a NUL in a folder'),
    ('diagramfile.py', "and len(prefix) <= 512 and '\\x00' not in prefix and not prefix.startswith('/')", "and len(prefix) <= 512 and '\\x00' not in prefix",
     'a folder that starts with a slash'),
    ('diagramfile.py', "all(part not in ('', '.', '..') for part in prefix[:-1].split('/'))", "all(part not in ('', '.') for part in prefix[:-1].split('/'))", 'a folder with a part ..'),
    ('diagramfile.py', "all(part not in ('', '.', '..') for part in prefix[:-1].split('/'))", "all(part not in ('.', '..') for part in prefix[:-1].split('/'))", 'a folder with an empty part'),
    ('diagramfile.py', "        ok = (prefix.endswith('/') and", "        ok = (prefix.endswith('') and", 'a folder that does not end with a slash'),
    ('diagramfile.py', "    if not ok or isinstance(n, bool) or not isinstance(n, int) or n < 1:", "    if not ok or isinstance(n, bool) or not isinstance(n, int) or n < 0:", 'a folder with no file'),
    ('diagramfile.py', "    if not ok or isinstance(n, bool) or not isinstance(n, int) or n < 1:", "    if not ok or not isinstance(n, int) or n < 1:", 'true is a count of files'),
    ('diagramfile.py', "ok = claim.get('of') == 'files' and isinstance(where_claim, dict) and list(where_claim) == ['path_prefix']",
     "ok = claim.get('of') in ('files', 'functions') and isinstance(where_claim, dict) and list(where_claim) == ['path_prefix']", 'a box of a folder counts functions'),
    ('diagramfile.py', "and isinstance(where_claim, dict) and list(where_claim) == ['path_prefix']", "and isinstance(where_claim, dict)", 'a folder with another key in where'),
    ('diagramfile.py', "        ok = isinstance(pp, list) and len(pp) == 1 and isinstance(pp[0], str)", "        ok = isinstance(pp, list) and len(pp) >= 1 and isinstance(pp[0], str)", 'a folder of two prefixes'),
    ('diagramfile.py', "    if box['label'] not in (name, name.rsplit('/', 1)[-1]):", "    if box['label'] not in (name,):", 'the last part of the folder is not a label'),
    ('diagramfile.py', "    if box['label'] not in (name, name.rsplit('/', 1)[-1]):", "    if box['label'] not in (name.rsplit('/', 1)[-1],):", 'the whole path of the folder is not a label'),
    ('diagramfile.py', "    if box['label'] not in (name, name.rsplit('/', 1)[-1]):", "    if False:", 'any label of a folder'),
    ('diagramfile.py', "    return path.startswith(box['prefix'])", "    return path.startswith(box['prefix'].rstrip('/'))", 'a file of a folder with the same start belongs to the folder'),
    ('diagramfile.py', "        return path == box['file']", "        return path.startswith(box['file'])", 'a file with the same start is the file of the box'),
    ('diagramfile.py', "        return qualname == box['qualname'] or qualname.startswith(box['qualname'] + '.')", "        return qualname == box['qualname'] or qualname.startswith(box['qualname'])",
     'a name with the same start is inside the definition'),
    ('diagramfile.py', "        return qualname == box['qualname'] or qualname.startswith(box['qualname'] + '.')", "        return qualname == box['qualname']", 'a def inside the definition is not inside'),
    ('diagramfile.py', "        if not contains(tail, a):\n", "        if not contains(head, a):\n", 'the file of the importer is held against the head'),
    ('diagramfile.py', "        if not contains(head, b):\n", "        if not contains(tail, b):\n", 'the file that is imported is held against the tail'),
    ('diagramfile.py', "field=where + '.claim.from', end='tail'", "field=where + '.claim.from', end='head'", 'the end named for a wrong importer'),
    ('diagramfile.py', "        arrow['style'] = rules.IMPORT_STYLE[kind]", "        arrow['style'] = 'import-module'", 'every import is drawn as a module import'),
    ('diagramfile.py', "        if not isinstance(kind, str) or kind not in rules.IMPORT_STYLE:", "        if not isinstance(kind, str):", 'a kind of import that does not exist'),
    ('diagramfile.py', "    if not contains(tail, a) or not within(tail, caller):", "    if not contains(tail, a):", 'a caller that is not inside the tail is accepted'),
    ('diagramfile.py', "    if not contains(head, b) or not within(head, callee):", "    if not contains(head, b):", 'a callee that is not inside the head is accepted'),
    ('diagramfile.py', "    if not contains(tail, a) or not within(tail, caller):", "    if not contains(head, a) or not within(tail, caller):", 'the caller file is held against the head'),
    ('diagramfile.py', "    callee = _text(target, 'qualname', where + '.claim.to')", "    callee = _text(target, 'qualname', where + '.claim')", 'the callee is read from another place'),
    ('diagramfile.py', "        if isinstance(n, bool) or not isinstance(n, int) or n < 0:\n            raise Refusal('claim-form', field=where + '.claim.equals')",
     "        if isinstance(n, bool) or not isinstance(n, int) or n < 1:\n            raise Refusal('claim-form', field=where + '.claim.equals')", 'a count of 0 is not a figure'),
    ('diagramfile.py', "    if not printable(v, rules.LIMITS['max_number_chars']):", "    if not printable(v, rules.LIMITS['max_label']):", 'a value as long as a label'),
    ('diagramfile.py', "    if 'analysis' in top and not isinstance(top['analysis'], dict):", "    if False:", 'an analysis that is not an object'),
    ('diagramfile.py', "            if len(top[name]) > rules.LIMITS[limit]:", "            if len(top[name]) >= rules.LIMITS[limit]:", 'the last item of the limit is refused'),
    ('diagramfile.py', "    if not top['layers']:", "    if False:", 'no layers is accepted'),
    ('diagramfile.py', "    if not top['boxes']:", "    if False:", 'no boxes is accepted'),
    ('diagramfile.py', "        if obj['id'] in seen:", "        if obj['id'] in seen and False:", 'an id that is used twice'),
    ('diagramfile.py', "        if not isinstance(box['layer'], str) or box['layer'] not in layer_index:", "        if not isinstance(box['layer'], str):", 'a box in a layer that is not there'),
    ('diagramfile.py', "        if not any(b['layer'] == i for b in box_list):", "        if not any(b['layer'] >= i for b in box_list):", 'an empty layer before a layer with a box'),
    ('diagramfile.py', "            if not isinstance(arrow[end], str) or arrow[end] not in boxes:", "            if not isinstance(arrow[end], str):", 'an arrow to a box that is not there'),
    ('diagramfile.py', "        if arrow['from'] == arrow['to']:", "        if arrow['from'] == arrow['to'] and False:", 'an arrow from a box to itself'),
    ('diagramfile.py', "            if not isinstance(figure['box'], str) or figure['box'] not in boxes:", "            if not isinstance(figure['box'], str):", 'a figure in a box that is not there'),
    ('diagramfile.py', "            if box['kind'] != 'folder':", "            if box['kind'] == 'zzz':", 'a figure in the box of a definition'),
    ('diagramfile.py', "            if claim['type'] != 'count' or claim.get('where') != {'path_prefix': [box['prefix']]}:", "            if claim.get('where') != {'path_prefix': [box['prefix']]}:",
     'a value in a box'),
    ('diagramfile.py', "            if claim['type'] != 'count' or claim.get('where') != {'path_prefix': [box['prefix']]}:", "            if claim['type'] != 'count':",
     'a count of another folder in a box'),
    ('diagramfile.py', "            if per_box[box['id']] > rules.LIMITS['max_figures_per_box']:", "            if per_box[box['id']] >= rules.LIMITS['max_figures_per_box']:", 'the third figure in a box is refused'),
    ('diagramfile.py', "            per_box[box['id']] = per_box.get(box['id'], 0) + 1", "            per_box[box['id']] = per_box.get(box['id'], 0)", 'figures in a box are not counted'),
    ('diagramfile.py', "        _exact(figure, _FIGURE, ('id', 'label', 'claim'), where)", "        _exact(figure, _FIGURE, ('id', 'label'), where)", 'a figure without a claim'),
    ('diagramfile.py', "        (_definition_box if claim['type'] == 'defines' else _folder_box)(row, where)", "        (_definition_box if claim['type'] != 'defines' else _folder_box)(row, where)",
     'the two kinds of box are read the other way round'),
    ('diagramfile.py', "        figure['number'] = str(n)", "        figure['number'] = '{:,}'.format(n)", 'a count written with a separator between the thousands'),
    ('diagramfile.py', "    figure['number'] = v", "    figure['number'] = v.strip()", 'a value written without its spaces'),
    # verify.py
    ('verify.py', "    if claims_ledger_rules.VERSION != rules.LEDGER_VERSION:", "    if claims_ledger_rules.VERSION == rules.LEDGER_VERSION and False:", 'any version of claims-ledger is accepted'),
    ('verify.py', "            claim['shown'] = item['label']", "            pass", 'the label of a box is not held against the name'),
    ('verify.py', "        if item['role'] == 'box' and item['kind'] == 'definition':", "        if item['role'] == 'box':", 'the label of a folder is shown to the ledger'),
    ('verify.py', "        claim['id'] = item['id']", "        claim['id'] = item['id'] + 'x'", 'the claim has another id than its item'),
    ('verify.py', "    if model['analysis'] is not None:", "    if True:", 'an analysis that is not there is written as null'),
    ('verify.py', "    doc = {'format': rules.CLAIMS_FORMAT, 'repository': model['repository'], 'claims': claims}", "    doc = {'format': rules.CLAIMS_FORMAT, 'repository': model['repository'], 'claims': claims[::-1]}",
     'the claims are handed over in the other order'),
    ('verify.py', "    return list(model['boxes']) + list(model['arrows']) + list(model['figures'])", "    return list(model['arrows']) + list(model['boxes']) + list(model['figures'])",
     'the items in another order'),
    ('verify.py', "        detail = {k: str(v)[:80] for k, v in sorted(e.detail.items())}", "        detail = {}", 'the detail of a refusal of the ledger is dropped'),
    ('verify.py', "raise Refusal('ledger-refused', ledger_code=e.code,", "raise Refusal('ledger-refused', ledger_code='x',", 'the code of the ledger is dropped'),
    # build.py
    ('build.py', "    if theme not in rules.THEMES:", "    if theme not in rules.THEMES and False:", 'a theme that does not exist'),
    ('build.py', "    if ledger['verdict'] == 'failed':\n        return result", "    if ledger['verdict'] == 'zzz':\n        return result", 'a diagram is drawn when a claim is false'),
    ('build.py', "    colors.check_palette()", "    pass", 'the palette is not checked before drawing'),
    ('build.py', "    check.check_drawing(drawing)", "    pass", 'the drawing is not checked before it is written'),
    ('build.py', "            return f.read(rules.LIMITS['max_diagram_bytes'] + 1)", "            return f.read(rules.LIMITS['max_diagram_bytes'])", 'a file that is too large is cut and read'),
    ('build.py', "            return f.read(rules.LIMITS['max_diagram_bytes'] + 1)", "            return f.read()", 'a file is read whole whatever its size'),
    ('build.py', "        if not os.path.isfile(path):", "        if os.path.isdir(path):", 'a path that is not a file is read'),
    ('build.py', "'parameters': {'theme': theme}", "'parameters': {}", 'the theme is not part of the provenance'),
    ('build.py', "'claims_sha256': ledger['provenance']['claims_sha256']", "'claims_sha256': model['sha256']", 'the hash of the claims is the hash of the diagram file'),
    ('build.py', "'diagram_sha256': model['sha256']", "'diagram_sha256': ledger['provenance']['claims_sha256']", 'the hash of the diagram file is the hash of the claims'),
    ('build.py', "'rules_sha256': report.rules_sha256()", "'rules_sha256': ledger['provenance']['rules_sha256']", 'the hash of the rules is the one of the ledger'),
    ('build.py', "        'not_checked': rules.NOT_CHECKED,\n", "        'not_checked': [],\n", 'what is not checked is left out of the file'),
    ('build.py', "        pin.append('revision %s%s' % (rep['revision'][:12], '' if rep['revision_checked'] else ' (not checked)'))", "        pin.append('revision %s%s' % (rep['revision'][:12], ''))",
     'a revision that was not checked is not said so'),
    ('build.py', "        pin.append('revision %s%s' % (rep['revision'][:12],", "        pin.append('revision %s%s' % (rep['revision'][:11],", 'a revision cut to 11 characters'),
    ('build.py', "        pin.append('input %s' % rep['input_sha256'][:12])", "        pin.append('input %s' % rep['input_sha256'][:11])", 'an input hash cut to 11 characters'),
    ('build.py', "    if rep['input_sha256'] is not None:", "    if False:", 'the input hash is not in the footer'),
    ('build.py', "report.count(summary['claims'], 'claim'), summary['verified'],\n                                                               summary['not_checked'], summary['false']),",
     "report.count(summary['claims'], 'claim'), summary['verified'],\n                                                               summary['false'], summary['not_checked']),", 'the counts of the footer in the wrong order'),
    ('build.py', "        '%s %s | %s: %d verified", "        '%s %s | %s: %d seen", 'the footer says seen and not verified'),
    ('report.py', "    return '%d %s' % (n, word if n == 1 else many or word + 's')", "    return '%d %s' % (n, word + 's')", 'a count of one in the plural'),
    ('report.py', "    return '%d %s' % (n, word if n == 1 else many or word + 's')", "    return '%d %s' % (n, word if n == 1 else word + 's')", 'a plural that is given is not used'),
    ('report.py', "    return 'an' if word[:1] in 'aeiou' else 'a'", "    return 'a'", 'an before a word that starts with a vowel is a'),
    ('build.py', "    result['size'] = (drawing['width'], drawing['height'])", "    result['size'] = (drawing['height'], drawing['width'])", 'the size the other way round'),
    ('build.py', "        e = entries[item['id']]\n        out.append", "        e = entries[item['id']]\n        e = dict(e, reason=None)\n        out.append", 'the reasons are dropped'),
    ('build.py', "            os.replace(tmp, path)", "            os.rename(tmp, path + '.x')", 'the file is written to another place'),
    ('build.py', "    folder = os.path.dirname(os.path.abspath(path))", "    folder = tempfile.gettempdir()", 'the temporary file is made in another folder'),
    ('build.py', "    except (OSError, ValueError):\n        raise Refusal('output-unwritable'", "    except OSError:\n        raise Refusal('output-unwritable'", 'a name that no file can have raises an error'),
    ('build.py', "path=os.path.basename(path)[:80].replace('\\0', '?')", "path=path", 'the whole path is told in the refusal'),
    # layout.py
    ('layout.py', "    return '%s %s' % (figure['number'], figure['label'])", "    return '%s %s' % (figure['label'], figure['number'])", 'a figure written label first'),
    ('layout.py', "    return '%s: %s' % (figure['label'], L['pill_text'])", "    return '%s %s' % (figure['label'], L['pill_text'])", 'a figure not checked written without the colon'),
    ('layout.py', "        if line and len(line) + 1 + len(word) > chars:", "        if line and len(line) + 1 + len(word) >= chars:", 'a line one character shorter'),
    ('layout.py', "        x = (wide - total) // 2", "        x = (wide - total) // 3", 'the rows are not centred'),
    ('layout.py', "        return pos[row[0]][0] - L['item_gap'] // 2", "        return pos[row[0]][0] + L['item_gap'] // 2", 'the place before the first item'),
    ('layout.py', "        return left + w + L['item_gap'] // 2", "        return left + w - L['item_gap'] // 2", 'the place after the last item'),
    ('layout.py', "    return (a_left + a_w + pos[row[s]][0]) // 2", "    return (a_left + pos[row[s]][0]) // 2", 'the place between two items'),
    ('layout.py', "    return int(round(x)), int(round(y))", "    return int(x), int(y)", 'a point of a curve cut and not rounded'),
    ('layout.py', "    return not (a[0] + a[2] + margin <= b[0] or", "    return not (a[0] + a[2] + margin < b[0] or", 'two rectangles that touch overlap'),
    ('layout.py', "    for extra in range(0, L['gap_growth'] * (L['gap_tries'] + 1), L['gap_growth']):", "    for extra in range(0, L['gap_growth'] * L['gap_tries'], L['gap_growth']):",
     'the gaps grow one time less'),
    ('layout.py', "            if e.code != 'label-no-room' or extra == L['gap_growth'] * L['gap_tries']:", "            if e.code != 'label-no-room':", 'a label with no room tries again for ever'),
    ('layout.py', "            if e.code != 'label-no-room' or extra == L['gap_growth'] * L['gap_tries']:", "            if extra == L['gap_growth'] * L['gap_tries']:",
     'any refusal is tried again'),
    ('layout.py', "        ls = [b['label']]\n        if states[b['id']] != 'verified':", "        ls = [b['label']]\n        if states[b['id']] == 'zzz':", 'a box that is not checked does not say so'),
    ('layout.py', "        ls.extend(figure_line(f, states[f['id']]) for f in figs_of.get(b['id'], []))", "        ls.extend(figure_line(f, states[f['id']]) for f in figs_of.get(b['id'], [])[:1])",
     'only the first figure of a box'),
    ('layout.py', "if la < lb else (a['to'], a['from'])", "if la > lb else (a['to'], a['from'])", 'the upper end of an arrow is taken the other way'),
    ('layout.py', "            left, right = (a['from'], a['to']) if order_in_row[a['from']] < order_in_row[a['to']] else (a['to'], a['from'])",
     "            left, right = (a['from'], a['to']) if order_in_row[a['from']] > order_in_row[a['to']] else (a['to'], a['from'])", 'the left end of an arrow in a row is taken the other way'),
    ('layout.py', "            top_count[left] += 1\n            top_count[right] += 1", "            top_count[left] += 1", 'the entries of the right end of an arc are not counted'),
    ('layout.py', "            bottom_count[upper] += 1\n            top_count[lower] += 1", "            bottom_count[upper] += 1", 'the entries at the top of the lower box are not counted'),
    ('layout.py', "        w = max(L['box_min_width'], max(text_width(t) for t in lines[b['id']]) + 2 * L['box_pad_x'],", "        w = max(L['box_min_width'], max(text_width(t) for t in lines[b['id']]) + L['box_pad_x'],",
     'a box padded on one side only'),
    ('layout.py', "                (max(top_count[b['id']], bottom_count[b['id']]) + 1) * L['port_pitch'])", "                (max(top_count[b['id']], bottom_count[b['id']])) * L['port_pitch'])",
     'a box with room for one entry too few'),
    ('layout.py', "                (max(top_count[b['id']], bottom_count[b['id']]) + 1) * L['port_pitch'])", "                (top_count[b['id']] + 1) * L['port_pitch'])", 'room for the entries at the top only'),
    ('layout.py', "        heights[b['id']] = 2 * L['box_pad_y'] + L['line_height'] * len(lines[b['id']])", "        heights[b['id']] = L['box_pad_y'] + L['line_height'] * len(lines[b['id']])",
     'a box padded above only'),
    ('layout.py', "    for a in sorted((a for a in arrows if geo[a['id']]['kind'] == 'span'), key=lambda a: a['id']):", "    for a in (a for a in arrows if geo[a['id']]['kind'] == 'span'):",
     'the lanes are made in the order of the file'),
    ('layout.py', "        for j in range(up + 1, lo):\n            pos, _ = _rows_x(rows, widths)", "        for j in range(up + 1, lo - 1):\n            pos, _ = _rows_x(rows, widths)",
     'no lane in the last row that an arrow crosses'),
    ('layout.py', "            target = cu + (cl - cu) * (j - up) // (lo - up)", "            target = cu", 'a lane at the centre of the upper box'),
    ('layout.py', "            best = min(range(len(rows[j]) + 1), key=lambda s: (abs(_slot_x(rows[j], pos, s) - target), s))", "            best = min(range(len(rows[j]) + 1), key=lambda s: (abs(_slot_x(rows[j], pos, s) - target), -s))",
     'a lane at the right when two places are as near'),
    ('layout.py', "            best = min(range(len(rows[j]) + 1), key=lambda s: (abs(_slot_x(rows[j], pos, s) - target), s))", "            best = 0", 'a lane always at the left'),
    ('layout.py', "            widths[('v', a['id'], j)] = L['lane_width']", "            widths[('v', a['id'], j)] = 0", 'a lane without width'),
    ('layout.py', "    for a in sorted(arrows, key=lambda a: a['id']):\n        g = geo[a['id']]\n        if g['kind'] == 'row':", "    for a in arrows:\n        g = geo[a['id']]\n        if g['kind'] == 'row':",
     'arcs ranked in the order of the file'),
    ('layout.py', "            depth = row.index(('b', g['right'])) - row.index(('b', g['left'])) - 1", "            depth = row.index(('b', g['right'])) - row.index(('b', g['left']))",
     'an arc that counts the boxes passed one too many'),
    ('layout.py', "            k = rank.get((layer, depth), 0)\n            rank[(layer, depth)] = k + 1", "            k = rank.get((layer, depth), 0)\n            rank[(layer, depth)] = k", 'arcs of one depth at one height'),
    ('layout.py', "            k = rank.get((layer, depth), 0)", "            k = rank.get((layer, 0), 0)", 'arcs ranked together whatever the depth'),
    ('layout.py', "            h = L['arc_base'] + L['arc_step'] * min(depth, L['arc_depth_cap']) + L['arc_bump'] * k", "            h = L['arc_base'] + L['arc_step'] * depth + L['arc_bump'] * k",
     'an arc that grows with every box passed'),
    ('layout.py', "            room[layer] = max(room[layer], (3 * h + 3) // 4 + L['pill_height'] // 2 + L['arc_room'])", "            room[layer] = max(room[layer], (3 * h + 3) // 4 + L['pill_height'] // 2)",
     'no room above an arc for its neighbours'),
    ('layout.py', "            room[layer] = max(room[layer], (3 * h + 3) // 4 + L['pill_height'] // 2 + L['arc_room'])", "            room[layer] = max(room[layer], (3 * h + 3) // 4 + L['arc_room'])",
     'no room above an arc for its label'),
    ('layout.py', "            room[layer] = max(room[layer], (3 * h + 3) // 4 + L['pill_height'] // 2 + L['arc_room'])", "            room[layer] = max(room[layer], (h + 3) // 4 + L['pill_height'] // 2 + L['arc_room'])",
     'room above an arc for a quarter of its height only'),
    ('layout.py', "    title_col = max(text_width(layer['title']) for layer in model['layers']) + L['title_col_pad']", "    title_col = text_width(model['layers'][0]['title']) + L['title_col_pad']",
     'the column of the titles as wide as the first title'),
    ('layout.py', "    fig_w = [text_width(t) + 2 * L['figure_pad_x'] for t in fig_texts]", "    fig_w = [text_width(t) + L['figure_pad_x'] for t in fig_texts]", 'a figure padded on one side'),
    ('layout.py', "    pill_w = text_width(L['pill_text']) + 2 * L['pill_pad_x']\n    side =", "    pill_w = text_width(L['pill_text'])\n    side =", 'a label on the edge with no padding'),
    ('layout.py', "    side = pill_w // 2 - L['margin'] + 1 if any(states[a['id']] != 'verified' for a in arrows) else 0", "    side = 0", 'no room at the right for a label'),
    ('layout.py', "    side = pill_w // 2 - L['margin'] + 1 if any(", "    side = pill_w // 2 - L['margin'] if any(", 'room at the right one pixel short'),
    ('layout.py', "    need_w = max([L['min_canvas_width'], 2 * L['margin'] + title_col + wide + side, 2 * L['margin'] + title_w]", "    need_w = max([L['min_canvas_width'], 2 * L['margin'] + title_col + wide + side]",
     'the title may be wider than the canvas'),
    ('layout.py', "+ [2 * L['margin'] + w for w in fig_w + legend_w])", "+ [2 * L['margin'] + w for w in fig_w])", 'the legend may be wider than the canvas'),
    ('layout.py', "+ [2 * L['margin'] + w for w in fig_w + legend_w])", "+ [2 * L['margin'] + w for w in legend_w])", 'the figures may be wider than the canvas'),
    ('layout.py', "    origin = L['margin'] + title_col + (canvas_w - 2 * L['margin'] - title_col - wide - side) // 2", "    origin = L['margin'] + title_col",
     'the rows are not centred in the canvas'),
    ('layout.py', "    y = L['margin'] + L['line_height']\n    bands = []", "    y = L['margin']\n    bands = []", 'the first row starts at the title'),
    ('layout.py', "        before = max(L['gap_y'] + extra if i else 24, room[i])", "        before = max(L['gap_y'] if i else 24, room[i])", 'the gaps do not grow'),
    ('layout.py', "        before = max(L['gap_y'] + extra if i else 24, room[i])", "        before = L['gap_y'] + extra if i else 24", 'no room for the arcs above a row'),
    ('layout.py', "        before = max(L['gap_y'] + extra if i else 24, room[i])", "        before = max(L['gap_y'] + extra if i else 0, room[i])", 'the first row starts at the title with no gap'),
    ('layout.py', "        row_h = max(heights[k[1]] for k in rows[i] if k[0] == 'b')\n        top = y + before", "        row_h = heights[[k[1] for k in rows[i] if k[0] == 'b'][0]]\n        top = y + before",
     'the row as high as its first box'),
    ('layout.py', "        h = 2 * L['band_pad_y'] + row_h\n", "        h = L['band_pad_y'] + row_h\n", 'a band padded below only'),
    ('layout.py', "                      'shade': i % 2,", "                      'shade': 0,", 'every band of one shade'),
    ('layout.py', "'tint': i % rules.TINTS,\n                      'shade'", "'tint': 0,\n                      'shade'", 'every band of one tint'),
    ('layout.py', "            by = band['y'] + L['band_pad_y'] + (row_h - h) // 2", "            by = band['y'] + L['band_pad_y']", 'the boxes stand at the top of their row'),
    ('layout.py', "                tops.append({'x': bx + (w - text_width(text)) // 2,", "                tops.append({'x': bx + L['box_pad_x'],", 'the text of a box at the left'),
    ('layout.py', "'y': by + L['box_pad_y'] + j * L['line_height'], 'text': text})", "'y': by + L['box_pad_y'] + j * (L['line_height'] + 1), 'text': text})", 'the lines of a box one pixel apart'),
    ('layout.py', "            entries.setdefault((g['left'], 'top'), []).append((rb['x'] + rb['w'] // 2, a['id']))", "            entries.setdefault((g['left'], 'top'), []).append((lb['x'] + lb['w'] // 2, a['id']))",
     'the order of the entries of an arc by the wrong box'),
    ('layout.py', "            entries.setdefault((g['right'], 'top'), []).append((lb['x'] + lb['w'] // 2, a['id']))", "            entries.setdefault((g['right'], 'top'), []).append((rb['x'] + rb['w'] // 2, a['id']))",
     'the order of the entries of the right end of an arc by the wrong box'),
    ('layout.py', "            first = lane_cx(lanes[boxes[g['upper']]['layer'] + 1]) if lanes else lb['x'] + lb['w'] // 2", "            first = lb['x'] + lb['w'] // 2",
     'the order of the entries below a box ignores the lane'),
    ('layout.py', "            last = lane_cx(lanes[boxes[g['lower']]['layer'] - 1]) if lanes else ub['x'] + ub['w'] // 2", "            last = ub['x'] + ub['w'] // 2",
     'the order of the entries above a box ignores the lane'),
    ('layout.py', "        lst.sort()\n        b = box_out[bid]", "        lst.sort(reverse=True)\n        b = box_out[bid]", 'the entries of an edge in the opposite order'),
    ('layout.py', "            port[(aid, bid, side)] = b['x'] + (b['w'] * (i + 1)) // (len(lst) + 1)", "            port[(aid, bid, side)] = b['x'] + (b['w'] * (i + 1)) // len(lst)", 'the entries not evenly spread'),
    ('layout.py', "            port[(aid, bid, side)] = b['x'] + (b['w'] * (i + 1)) // (len(lst) + 1)", "            port[(aid, bid, side)] = b['x'] + (b['w'] * (i + 1)) // (len(lst) + 2)", 'the entries spread over too short a stretch'),
    ('layout.py', "        style = a['style'] if state == 'verified' else 'not-checked'\n        if g['kind'] == 'row':", "        style = a['style']\n        if g['kind'] == 'row':", 'an arrow that is not checked keeps its style'),
    ('layout.py', "            head_left = g['head'] == g['left']", "            head_left = g['head'] != g['left']", 'the head of an arc at the other end'),
    ('layout.py', "            y0 = lb['y'] - (L['arrow_length'] if head_left else 0)", "            y0 = lb['y'] - (0 if head_left else L['arrow_length'])", 'the line of an arc ends at the wrong end of the head'),
    ('layout.py', "            y1 = rb['y'] - (0 if head_left else L['arrow_length'])", "            y1 = rb['y'] - (L['arrow_length'] if head_left else 0)", 'the other end of an arc'),
    ('layout.py', "            head = {'x': xa if head_left else xb, 'y': lb['y'] if head_left else rb['y'], 'dir': 'down'}", "            head = {'x': xa if head_left else xb, 'y': lb['y'], 'dir': 'down'}",
     'the head of an arc at the height of the left box'),
    ('layout.py', "            head_lower = g['head'] == g['lower']", "            head_lower = g['head'] != g['lower']", 'the head of an arrow at the other end'),
    ('layout.py', "            y0 = ub['y'] + ub['h'] + (0 if head_lower else L['arrow_length'])", "            y0 = ub['y'] + ub['h'] + (L['arrow_length'] if head_lower else 0)", 'the line of an arrow starts at the wrong end'),
    ('layout.py', "            for k in range(up, lo):\n                yb = bands[k]['y'] + bands[k]['h']", "            for k in range(up, lo - 1):\n                yb = bands[k]['y'] + bands[k]['h']", 'an arrow that stops one gap early'),
    ('layout.py', "                ym = (yb + yn) // 2", "                ym = (yb + 2 * yn) // 3", 'a bend off the middle of the gap'),
    ('layout.py', "                nx = lane_cx(g['lanes'][k + 1]) if k + 1 < lo else port[(a['id'], g['lower'], 'top')]", "                nx = port[(a['id'], g['lower'], 'top')]",
     'an arrow that goes to its end at once'),
    ('layout.py', "                    d += ' V%d' % (bands[k + 1]['y'] + bands[k + 1]['h'])", "                    d += ' V%d' % (bands[k + 1]['y'] + bands[k + 1]['h'] - 1)", 'an arrow that leaves a lane one pixel early'),
    ('layout.py', "            y1 = lb['y'] - (L['arrow_length'] if head_lower else 0)", "            y1 = lb['y'] - (0 if head_lower else L['arrow_length'])", 'the line of an arrow ends at the wrong end'),
    ('layout.py', "                head = {'x': port[(a['id'], g['upper'], 'bottom')], 'y': ub['y'] + ub['h'], 'dir': 'up'}", "                head = {'x': port[(a['id'], g['upper'], 'bottom')], 'y': ub['y'], 'dir': 'up'}",
     'the head that points up at the top of the box'),
    ('layout.py', "                head = {'x': x, 'y': lb['y'], 'dir': 'down'}", "                head = {'x': x, 'y': lb['y'], 'dir': 'up'}", 'the head of a downward arrow points up'),
    ('layout.py', "            order = [curves[0]] + ([curves[-1]] + curves[1:-1] if len(curves) > 1 else [])", "            order = [curves[0]]", 'a label is tried at the first bend only'),
    ('layout.py', "            order = [curves[0]] + ([curves[-1]] + curves[1:-1] if len(curves) > 1 else [])", "            order = [curves[0]] + ([curves[-1]] if len(curves) > 1 else [])",
     'a label is tried at the first and last bend only'),
    ('layout.py', "                    if rect[0] >= 0 and rect[0] + w <= canvas_w and not any(_rect_hit(rect, other) for other in solid + pills):", "                    if rect[0] >= 0 and rect[0] + w <= canvas_w and not any(_rect_hit(rect, other) for other in solid):",
     'a label may lie on another label'),
    ('layout.py', "                    if rect[0] >= 0 and rect[0] + w <= canvas_w and not any(_rect_hit(rect, other) for other in solid + pills):", "                    if rect[0] >= 0 and rect[0] + w <= canvas_w and not any(_rect_hit(rect, other) for other in pills):",
     'a label may lie on a box'),
    ('layout.py', "                    if rect[0] >= 0 and rect[0] + w <= canvas_w and", "                    if rect[0] + w <= canvas_w and", 'a label may leave the canvas at the left'),
    ('layout.py', "                    if rect[0] >= 0 and rect[0] + w <= canvas_w and", "                    if rect[0] >= 0 and", 'a label may leave the canvas at the right'),
    ('layout.py', "                    if rect[0] >= 0 and rect[0] + w <= canvas_w and", "                    if rect[0] > 0 and rect[0] + w <= canvas_w and", 'a label at the very edge is refused'),
    ('layout.py', "            if pill is None:\n                raise Refusal('label-no-room', id=a['id'])", "            if pill is None:\n                pill = {'x': 0, 'y': 0, 'w': w, 'h': L['pill_height'], 'text_x': L['pill_pad_x'], 'text_y': 0}",
     'a label with no room is put in the corner'),
    ('layout.py', "    y += L['gap_y'] // 2\n    fig_out = []", "    y += L['gap_y'] // 3\n    fig_out = []", 'the row of figures too near the layers'),
    ('layout.py', "        if used and used + L['figure_gap'] + w > inner:", "        if used and used + L['figure_gap'] + w >= inner:", 'a figure that just fits goes to the next row'),
    ('layout.py', "            y += L['figure_height'] + L['figure_gap']\n            used = 0\n        fx", "            y += L['figure_height']\n            used = 0\n        fx", 'rows of figures with no gap'),
    ('layout.py', "        fx = L['margin'] + used + (L['figure_gap'] if used else 0)", "        fx = L['margin'] + used", 'figures with no gap'),
    ('layout.py', "        y += L['figure_height'] + L['gap_y'] // 2", "        y += L['figure_height']", 'the legend too near the figures'),
    ('layout.py', "        if used and used + L['legend_entry_gap'] + e['width'] > inner:", "        if used and used + L['legend_entry_gap'] + e['width'] >= inner:", 'an entry of the legend that just fits goes to the next row'),
    ('layout.py', "            row_y += L['line_height'] + 8\n", "            row_y += L['line_height']\n", 'rows of the legend with no gap'),
    ('layout.py', "        ex = L['margin'] + used + (L['legend_entry_gap'] if used else 0)", "        ex = L['margin'] + used", 'entries of the legend with no gap'),
    ('layout.py', "        y = row_y + L['line_height'] + 24", "        y = row_y + L['line_height'] + 8", 'the footer too near the legend'),
    ('layout.py', "        footer.extend(_wrap(text, inner // L['char_width']))", "        footer.extend(_wrap(text, inner // L['char_width'] + 1))", 'a line of the footer that is too long'),
    ('layout.py', "    canvas_h = y + len(footer) * L['line_height'] + L['margin']", "    canvas_h = y + len(footer) * L['line_height']", 'no margin below the footer'),
    ('layout.py', "    if canvas_w > rules.LIMITS['max_canvas'] or canvas_h > rules.LIMITS['max_canvas']:", "    if canvas_w > rules.LIMITS['max_canvas']:", 'a canvas too high'),
    ('layout.py', "    if canvas_w > rules.LIMITS['max_canvas'] or canvas_h > rules.LIMITS['max_canvas']:", "    if canvas_w >= rules.LIMITS['max_canvas'] or canvas_h >= rules.LIMITS['max_canvas']:",
     'a canvas of exactly the limit is refused'),
    ('layout.py', "            'boxes': [box_out[b['id']] for b in model['boxes']],", "            'boxes': [box_out[b['id']] for b in reversed(model['boxes'])],", 'the boxes in the other order'),
    ('layout.py', "        if s not in used:\n            used.append(s)", "        used.append(s)", 'an entry of the legend for every arrow'),
    ('layout.py', "    for s in rules.STYLES:\n        if s in used:", "    for s in reversed(list(rules.STYLES)):\n        if s in used:", 'the legend in the other order'),
    ('layout.py', "    if any(states[b['id']] != 'verified' for b in model['boxes']):\n        out.append", "    if any(states[b['id']] != 'verified' for b in model['boxes']) or True:\n        out.append",
     'the legend always has an entry for a box not checked'),
    # check.py
    ('check.py', "    return a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]", "    return a[2] <= b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]",
     'two items that touch at the right overlap'),
    ('check.py', "    return a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]", "    return a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] <= b[3] + b[5] and b[3] < a[3] + a[5]",
     'two items that touch below overlap'),
    ('check.py', "    return a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]", "    return a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5]",
     'two items that differ in height overlap'),
    ('check.py', "        if x < 0 or y < 0 or x + w > W or y + h > H:", "        if x < 0 or y < 0 or x + w >= W or y + h > H:", 'an item at the right edge is outside'),
    ('check.py', "        if x < 0 or y < 0 or x + w > W or y + h > H:", "        if x < 0 or y < 0 or x + w > W or y + h >= H:", 'an item at the bottom edge is outside'),
    ('check.py', "        if x < 0 or y < 0 or x + w > W or y + h > H:", "        if x <= 0 or y < 0 or x + w > W or y + h > H:", 'an item at the left edge is outside'),
    ('check.py', "        if x < 0 or y < 0 or x + w > W or y + h > H:", "        if x < 0 or y < 0 or x + w > W:", 'an item below the canvas'),
    ('check.py', "        if x < 0 or y < 0 or x + w > W or y + h > H:", "        if x < 0 or x + w > W or y + h > H:", 'an item above the canvas'),
    ('check.py', "    for i in range(len(rects)):\n        for j in range(i + 1, len(rects)):", "    for i in range(len(rects)):\n        for j in range(i + 2, len(rects)):", 'an item is not held against the next one'),
    ('check.py', "            if t['x'] < b['x'] or t['x'] + text_width(t['text']) > b['x'] + b['w'] or t['y'] < b['y'] or t['y'] + L['line_height'] > b['y'] + b['h']:",
     "            if t['x'] < b['x'] or t['y'] < b['y'] or t['y'] + L['line_height'] > b['y'] + b['h']:", 'a text that leaves its box at the right'),
    ('check.py', "            if t['x'] < b['x'] or t['x'] + text_width(t['text']) > b['x'] + b['w'] or t['y'] < b['y'] or t['y'] + L['line_height'] > b['y'] + b['h']:",
     "            if t['x'] < b['x'] or t['x'] + text_width(t['text']) > b['x'] + b['w'] or t['y'] < b['y']:", 'a text that leaves its box below'),
    ('check.py', "        if p and (p['text_x'] < p['x'] or p['text_x'] + text_width(L['pill_text']) > p['x'] + p['w']):", "        if p and (p['text_x'] < p['x']):", 'a text that leaves its label at the right'),
    ('check.py', "            step = 4 if n[0] >= y else -4", "            step = 40 if n[0] >= y else -40", 'a line is looked at every 40 px'),
    ('check.py', "            step = 4 if n[0] >= y else -4", "            step = 4 if n[0] >= y else 4", 'a line that goes up is not looked at'),
    ('check.py', "            for i in range(1, 17):", "            for i in range(1, 3):", 'a curve is looked at in two steps'),
    ('check.py', "    tops = [b['y'] for b in drawing['bands']]\n    ends = [b['y'] + b['h'] for b in drawing['bands']]", "    tops = [b['y'] for b in drawing['bands']]\n    ends = [b['y'] + b['h'] + 40 for b in drawing['bands']]",
     'a line is looked at 40 px below the row'),
    ('check.py', "                if b['x'] < px < b['x'] + b['w'] and b['y'] < py < b['y'] + b['h']:", "                if b['x'] <= px <= b['x'] + b['w'] and b['y'] <= py <= b['y'] + b['h']:", 'a line that touches a box runs through it'),
    ('check.py', "                if b['x'] < px < b['x'] + b['w'] and b['y'] < py < b['y'] + b['h']:", "                if b['x'] < px < b['x'] + b['w']:", 'a line at the height of a row runs through a box'),
    ('check.py', "            k = bisect.bisect_right(tops, py) - 1", "            k = bisect.bisect_left(tops, py) - 1", 'the row of a point of a line found with the wrong side'),
    ('check.py', "    out.append(('title', 'title', t['x'], t['y'], text_width(t['text']), L['line_height']))", "", 'the title is not held against the other items'),
    ('check.py', "        out.append(('layer title', b['id'], b['title_x'], b['title_y'], text_width(b['title']), L['line_height']))", "", 'a layer title is not held against the boxes'),
    ('check.py', "        out.append(('footer', i, line['x'], line['y'], text_width(line['text']), L['line_height']))", "", 'a line of the footer is not held against the other items'),
    ('check.py', "        out.append(('legend text', i, e['text_x'], e['text_y'], text_width(e['text']), L['line_height']))", "", 'the text of the legend is not held against the other items'),
    ('check.py', "        out.append(('figure', f['id'], f['x'], f['y'], f['w'], f['h']))", "", 'a figure is not held against the other items'),
    ('check.py', "            out.append(('label', a['id'], p['x'], p['y'], p['w'], p['h']))", "", 'a label is not held against the other items'),
    # svg.py
    ('svg.py', "    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')", "    return text.replace('<', '&lt;').replace('>', '&gt;').replace('&', '&amp;')", 'the ampersand is escaped last'),
    ('svg.py', "    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')", "    return text.replace('&', '&amp;').replace('<', '&lt;')", 'a greater-than sign is not escaped'),
    ('svg.py', "    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')", "    return text.replace('&', '&amp;').replace('>', '&gt;')", 'a less-than sign is not escaped'),
    ('svg.py', "    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')", "    return text.replace('<', '&lt;').replace('>', '&gt;')", 'an ampersand is not escaped'),
    ('svg.py', "    out = ''.join(c if 0x20 <= ord(c) <= 0x7e else '?' for c in text)", "    out = ''.join(c if 0x20 <= ord(c) <= 0x7f else '?' for c in text)", 'a delete character is written'),
    ('svg.py', "    out = ''.join(c if 0x20 <= ord(c) <= 0x7e else '?' for c in text)", "    out = ''.join(c if 0x1f <= ord(c) <= 0x7e else '?' for c in text)", 'a unit separator is written'),
    ('svg.py', "    return out if len(out) <= longest else out[:longest - 3] + '...'", "    return out if len(out) < longest else out[:longest - 3] + '...'", 'a text of exactly the longest length is cut'),
    ('svg.py', "    return out if len(out) <= longest else out[:longest - 3] + '...'", "    return out if len(out) <= longest else out[:longest - 2] + '...'", 'a cut text one character too long'),
    ('svg.py', "    return out if len(out) <= longest else out[:longest - 3] + '...'", "    return out", 'a text that came from a claim is not cut'),
    ('svg.py', "BASELINE = L['line_height'] - 4", "BASELINE = L['line_height'] - 3", 'the baseline of a text one pixel lower'),
    ('svg.py', "'<text x=\"%d\" y=\"%d\"%s textLength=\"%d\" lengthAdjust=\"spacing\"%s>%s</text>'", "'<text x=\"%d\" y=\"%d\"%s textLength=\"%d\"%s>%s</text>'", 'a text without lengthAdjust'),
    ('svg.py', "x, y + BASELINE, c, text_width(text), extra, esc(text))", "x, y + BASELINE, c, text_width(text) + 1, extra, esc(text))", 'a text that is one pixel wider than the width that was checked'),
    ('svg.py', "        head = 'svg{%s}' % _vars('light')\n    elif theme == 'dark':", "        head = 'svg{%s}' % _vars('dark')\n    elif theme == 'dark':", 'the light theme with the dark colours'),
    ('svg.py', "        head = 'svg{%s}@media (prefers-color-scheme:dark){svg{%s}}' % (_vars('light'), _vars('dark'))", "        head = 'svg{%s}@media (prefers-color-scheme:dark){svg{%s}}' % (_vars('dark'), _vars('light'))",
     'the two schemes the other way round'),
    ('svg.py', "(prefers-color-scheme:dark)", "(prefers-color-scheme:light)", 'the dark colours under the light query'),
    ('svg.py', "'.box rect{stroke-width:1.5}.nc rect{stroke-dasharray:5 3}'", "'.box rect{stroke-width:1.5}.nc rect{stroke-dasharray:5}'", 'the dash of a box that is not checked'),
    ('svg.py', "'.box rect{stroke-width:1.5}.nc rect{stroke-dasharray:5 3}'", "'.box rect{stroke-width:1.5}'", 'a box that is not checked has a solid outline'),
    ('svg.py', "'.fig{fill:var(--figure-fill);stroke:var(--figure-stroke)}.fig-text{fill:var(--figure-text)}.fig.ncf{stroke-dasharray:5 3}'", "'.fig{fill:var(--figure-fill);stroke:var(--figure-stroke)}.fig-text{fill:var(--figure-text)}'",
     'a figure that is not checked has a solid outline'),
    ('svg.py', "'.c-import{color:var(--import)}.c-call{color:var(--call)}.c-unchecked{color:var(--unchecked)}'", "'.c-import{color:var(--import)}.c-call{color:var(--import)}.c-unchecked{color:var(--unchecked)}'",
     'a call in the colour of an import'),
    ('svg.py', "        return 'c-unchecked', spec['dash'], 'chevron' if claim_type == 'calls' else 'triangle'", "        return 'c-unchecked', spec['dash'], 'triangle'", 'a call that is not checked with the head of an import'),
    ('svg.py', "        return 'c-unchecked', spec['dash'], 'chevron' if claim_type == 'calls' else 'triangle'", "        return 'c-unchecked', spec['dash'], 'chevron' if claim_type == 'imports' else 'triangle'",
     'the heads of a call and an import not checked turned round'),
    ('svg.py', "    return ' stroke-dasharray=\"%s\"' % dash if dash else ''", "    return ''", 'no dash on any line'),
    ('svg.py', "            pts = '%d,%d %d,%d %d,%d' % (x, y, x - half, y - n, x + half, y - n)", "            pts = '%d,%d %d,%d %d,%d' % (x, y, x - half, y - n + 1, x + half, y - n + 1)", 'the head of an arrow pointing down is one pixel short'),
    ('svg.py', "            pts = '%d,%d %d,%d %d,%d' % (x, y, x - half, y + n, x + half, y + n)", "            pts = '%d,%d %d,%d %d,%d' % (x, y, x - half, y - n, x + half, y - n)", 'the head of an arrow pointing up is drawn below the tip'),
    ('svg.py', "            pts = '%d,%d %d,%d %d,%d' % (x, y, x - n, y - half, x - n, y + half)", "            pts = '%d,%d %d,%d %d,%d' % (x, y, x - n, y - half, x - n, y + half + 1)", 'the head of the legend is one pixel wider at one side'),
    ('svg.py', "    m = n - 1\n", "    m = n\n", 'a chevron as long as a triangle'),
    ('svg.py', "        pts = '%d,%d %d,%d %d,%d' % (x - c, y - m, x, y, x + c, y - m)", "        pts = '%d,%d %d,%d %d,%d' % (x - c, y + m, x, y, x + c, y + m)", 'a chevron pointing down opens downwards'),
    ('svg.py', "        pts = '%d,%d %d,%d %d,%d' % (x - c, y + m, x, y, x + c, y + m)", "        pts = '%d,%d %d,%d %d,%d' % (x - c, y - m, x, y, x + c, y - m)", 'a chevron pointing up opens upwards'),
    ('svg.py', "        pts = '%d,%d %d,%d %d,%d' % (x - m, y - c, x, y, x - m, y + c)", "        pts = '%d,%d %d,%d %d,%d' % (x - m, y - c, x, y, x - m, y + c + 1)", 'a chevron of the legend is one pixel wider at one side'),
    ('svg.py', "'ab'[b['shade']]", "'ba'[b['shade']]", 'the shades of the bands the other way round'),
    ('svg.py', "        cls = 'box t%d%s' % (b['tint'], '' if b['state'] == 'verified' else ' nc')", "        cls = 'box t%d%s' % (b['tint'], ' nc' if b['state'] == 'verified' else '')", 'a box that is not checked drawn in full and the other way round'),
    ('svg.py', "            '' if f['state'] == 'verified' else ' ncf', f['x']", "            ' ncf' if f['state'] == 'verified' else '', f['x']", 'a figure that is not checked drawn in full and the other way round'),
    ('svg.py', "        what = ('definition %s in %s' % (item['qualname'], item['file']) if item['kind'] == 'definition' else 'folder %s' % item['prefix'])", "        what = ('definition %s in %s' % (item['file'], item['qualname']) if item['kind'] == 'definition' else 'folder %s' % item['prefix'])",
     'the file and the name of a definition turned round in the tooltip'),
    ('svg.py', "        if a['pill']:\n            p = a['pill']\n            out.append('<rect class=\"pill\"", "        if a['pill'] and False:\n            p = a['pill']\n            out.append('<rect class=\"pill\"", 'the label of an arrow that is not checked is not written'),
    ('svg.py', "        out.append(_text(e['text_x'], e['text_y'], e['text'], 'muted') + '\\n')", "        out.append(_text(e['text_x'], e['text_y'], e['text'], 'fig-text') + '\\n')", 'the legend text in the colour of a figure'),
    ('svg.py', "        out.append(_text(line['x'], line['y'], line['text'], 'muted') + '\\n')", "        out.append(_text(line['x'], line['y'], line['text']) + '\\n')", 'the footer in the colour of the text'),
    ('svg.py', "    out.append('<metadata>%s</metadata>\\n' % esc(report.canonical(provenance).decode('ascii')))", "    out.append('<metadata>%s</metadata>\\n' % esc(report.canonical(provenance).decode('ascii')[:-1]))", 'the provenance is cut by one character'),
    ('svg.py', "    out.append('<desc id=\"d\">%s</desc>\\n' % esc(describe(model, states, summary_line)))", "    out.append('<desc id=\"d\">%s</desc>\\n' % esc(summary_line))", 'the text alternative says the summary only'),
    ('svg.py', "role=\"img\" aria-labelledby=\"t d\" '", "role=\"img\" aria-labelledby=\"t\" '", 'the description is not part of the name of the picture'),
    ('svg.py', "    out.append('<title id=\"t\">%s</title>\\n' % esc(model['title']))", "    out.append('<title id=\"t\">%s</title>\\n' % esc(model['title'] + ' '))", 'a space after the title'),
    ('svg.py', "'font-family=\"%s\" font-size=\"%d\">\\n' % (W, H, W, H, FONT, L['font_size']))", "'font-family=\"%s\" font-size=\"%d\">\\n' % (W, H, W, H, FONT, L['font_size'] + 1))", 'the font one pixel larger in the file'),
    ('svg.py', "    return ''.join(out).encode('ascii')", "    return ''.join(out).encode('utf-8')", 'the file written as UTF-8'),
    ('svg.py', "        parts.append('Layer %s: %s.' % (layer['title'], names))", "        parts.append('Layer %s: %s' % (layer['title'], names))", 'no full stop after a layer in the text alternative'),
    ('svg.py', "    if model['arrows']:\n        parts.append('Arrows: '", "    if False:\n        parts.append('Arrows: '", 'the arrows are not in the text alternative'),
    ('svg.py', "    if model['figures']:\n        parts.append('Figures: '", "    if False:\n        parts.append('Figures: '", 'the figures are not in the text alternative'),
    ('svg.py', "    return '%s -> %s: %s, %s' % (boxes[a['from']]['label'], boxes[a['to']]['label'], kind, state)", "    return '%s -> %s: %s, %s' % (boxes[a['to']]['label'], boxes[a['from']]['label'], kind, state)",
     'the ends of an arrow turned round in the words'),
    ('svg.py', "        kind = {'module': 'import at module scope', 'conditional': 'conditional import', 'deferred': 'deferred import',", "        kind = {'module': 'import at module scope', 'conditional': 'deferred import', 'deferred': 'conditional import',",
     'a conditional import called deferred in the words'),
    # cli.py
    ('cli.py', "EXIT_OK, EXIT_INCOMPLETE, EXIT_USAGE, EXIT_FAILED = 0, 1, 2, 3", "EXIT_OK, EXIT_INCOMPLETE, EXIT_USAGE, EXIT_FAILED = 0, 1, 2, 2", 'a false claim exits with 2'),
    ('cli.py', "EXIT_OK, EXIT_INCOMPLETE, EXIT_USAGE, EXIT_FAILED = 0, 1, 2, 3", "EXIT_OK, EXIT_INCOMPLETE, EXIT_USAGE, EXIT_FAILED = 0, 1, 3, 3", 'a refusal exits with 3'),
    ('cli.py', "EXIT_OK, EXIT_INCOMPLETE, EXIT_USAGE, EXIT_FAILED = 0, 1, 2, 3", "EXIT_OK, EXIT_INCOMPLETE, EXIT_USAGE, EXIT_FAILED = 0, 0, 2, 3", 'a diagram with a claim not checked exits with 0'),
    ('cli.py', "SHOWN = 20", "SHOWN = 21", 'one more item shown'),
    ('cli.py', "    return {'verified': EXIT_OK, 'failed': EXIT_FAILED}.get(result['verdict'], EXIT_INCOMPLETE)", "    return {'verified': EXIT_OK, 'failed': EXIT_FAILED}.get(result['verdict'], EXIT_OK)", 'an incomplete diagram exits with 0'),
    ('cli.py', "        if args.command == 'build' and result['svg'] is not None:", "        if result['svg'] is not None:", 'check writes the drawing'),
    ('cli.py', "        if args.command == 'build' and result['svg'] is not None:", "        if args.command == 'build':", 'build writes when nothing was drawn'),
    ('cli.py', "        if args.ledger:\n", "        if args.ledger and args.command == 'build':\n", 'check does not write the ledger'),
    ('cli.py', "        _distinct(args)\n", "", 'the files that are written are not held against the diagram file'),
    ('cli.py', "            key = os.path.realpath(path)", "            key = os.path.abspath(path)", 'two names of one file by a link are taken for two files'),
    ('cli.py', "        if key in seen:\n            raise Refusal('output-unwritable'", "        if key in seen and kind != 'ledger':\n            raise Refusal('output-unwritable'", 'the ledger may be written over the drawing'),
    ('cli.py', "        if key in seen:\n            raise Refusal('output-unwritable'", "        if key in seen and kind != 'out':\n            raise Refusal('output-unwritable'", 'the drawing may be written over the diagram file'),
    ('cli.py', "    named = [('diagram', args.diagram)] + [(k, v) for k, v in (('out', getattr(args, 'out', None)), ('ledger', args.ledger)) if v]", "    named = [('diagram', args.diagram)] + [(k, v) for k, v in (('out', getattr(args, 'out', None)),) if v]",
     'the ledger may be written over the diagram file'),
    ('cli.py', "        _refused(args.diagram, e, err)\n        return EXIT_USAGE", "        _refused(args.diagram, e, err)\n        return EXIT_FAILED", 'a refusal of a run exits with 3'),
    ('cli.py', "    if args.json:\n        out.write(", "    if not args.json:\n        out.write(", 'json is written without --json'),
    ('cli.py', "'written': written}", "'written': True}", 'the result says written when it was not'),
    ('cli.py', "            'figures': r['figures'], 'svg': None if r['svg'] is None else", "            'figures': r['figures'], 'svg': {} if r['svg'] is None else", 'an empty drawing in the json when none was drawn'),
    ('cli.py', "        for c in rows[:SHOWN]:", "        for c in rows[:SHOWN - 1]:", 'one item fewer shown'),
    ('cli.py', "        if len(rows) > SHOWN:", "        if len(rows) >= SHOWN:", 'the line of the rest written when exactly the shown number'),
    ('cli.py', "    for result, label in (('false', 'false'), ('not-checked', 'not checked')):", "    for result, label in (('false', 'false'),):", 'the items not checked are not listed'),
    ('cli.py', "    elif r['verdict'] == 'failed':\n        out.write('  nothing drawn: a claim is false\\n')", "    elif r['verdict'] == 'failed':\n        pass", 'a failed run does not say that nothing was drawn'),
    ('cli.py', "'' if written else ' (not written)'", "''", 'a drawing that was not written is not said so'),
    ('cli.py', "    for n in rules.NOT_CHECKED:\n        out.write(", "    for n in rules.NOT_CHECKED[:1]:\n        out.write(", 'only the first thing that is not checked is written'),
    ('cli.py', "        return 0 if e.code in (0, None) else EXIT_USAGE", "        return 0", 'a wrong command exits with 0'),
    ('cli.py', "    if args.version:\n        out.write('%s %s\\n' % (rules.TOOL, rules.VERSION))", "    if args.version:\n        out.write('%s %s\\n' % (rules.TOOL, rules.LEDGER_VERSION))", 'the version of the ledger as the version of the tool'),
    ('cli.py', "    err.write('give a command: build, check or draft\\n')\n    return EXIT_USAGE", "    err.write('give a command: build, check or draft\\n')\n    return EXIT_OK", 'no command exits with 0'),
    ('cli.py', "            if args.kind == 'calls' and (args.caller is None or args.callee is None):", "            if args.kind == 'calls' and (args.caller is None and args.callee is None):", 'a call with only one of the two names'),
    ('cli.py', "        opts = (args.source_root, args.exclude, args.max_bytes)", "        opts = (None, None, None)", 'the options of the facts are dropped'),
    ('cli.py', "    err.write('%s: refused, %s: %s\\n' % (_safe(name), e.code, rules.CODES[e.code]))", "    err.write('%s: refused, %s\\n' % (_safe(name), e.code))", 'a refusal without the words of its code'),
    ('cli.py', "    for k, v in sorted(e.detail.items()):\n        err.write(", "    for k, v in e.detail.items():\n        err.write(", 'the detail in the order that it was made'),
    ('cli.py', "    return str(text).encode('ascii', 'backslashreplace').decode('ascii')", "    return str(text)", 'a name that is not ASCII is printed as it is'),
    # draft.py
    ('draft.py', "    if value is not None and not diagramfile.printable(value, rules.LIMITS['max_label']):", "    if value is not None and not diagramfile.printable(value, rules.LIMITS['max_label'] + 1):", 'a label of 41 characters is drafted'),
    ('draft.py', "    if not diagramfile.valid_id(value):\n        raise Refusal('draft-bad-id')", "    if not isinstance(value, str):\n        raise Refusal('draft-bad-id')", 'any string is an id for a drafted item'),
    ('draft.py', "    if not diagramfile.valid_id(value):\n        raise Refusal('bad-id', field='layer')", "    if not isinstance(value, str):\n        raise Refusal('bad-id', field='layer')", 'any string is a layer for a drafted item'),
    ('draft.py', "    claim.pop('id')\n", "    claim.pop('id', None)\n    claim['id'] = item_id\n", 'a drafted box keeps an id in its claim'),
    ('draft.py', "'label': qualname.rsplit('.', 1)[-1] if label is None else label, 'claim': claim}", "'label': qualname if label is None else label, 'claim': claim}", 'the label of a drafted box is the whole name'),
    ('draft.py', "'label': name.rsplit('/', 1)[-1] if label is None else label, 'claim': claim}", "'label': name if label is None else label, 'claim': claim}", 'the label of a drafted folder is the whole path'),
    ('draft.py', "    claim['equals'] = n\n    name = prefix[:-1]", "    claim['equals'] = n + 1\n    name = prefix[:-1]", 'a drafted folder with one file too many'),
    ('draft.py', "    claim['equals'] = n\n    item = {'id': item_id, 'label': label, 'claim': claim}", "    claim['equals'] = n + 1\n    item = {'id': item_id, 'label': label, 'claim': claim}", 'a drafted figure with a number too large'),
    ('draft.py', "    diagramfile.load(_one_box_file(item, block))", "    pass", 'a drafted folder is not held to the rules of the file'),
    ('draft.py', "    claim = {'type': 'count', 'of': 'files', 'equals': 0, 'where': {'path_prefix': [prefix]}}", "    claim = {'type': 'count', 'of': 'functions', 'equals': 0, 'where': {'path_prefix': [prefix]}}", 'a drafted folder counts functions'),
    ('draft.py', "        names = ('module', 'conditional', 'deferred', 'type-only')", "        names = ('type-only', 'deferred', 'conditional', 'module')", 'the kinds of import tried in the other order'),
    ('draft.py', "        raise Refusal('draft-edge-missing', kind='imports')", "        return {'id': item_id, 'from': tail, 'to': head, 'claim': {'type': 'imports', 'from': tail_file, 'to': head_file, 'kind': 'module'}}", 'an import that is not there is drafted'),
    ('draft.py', "    if entry['result'] != 'verified':\n        raise Refusal('draft-edge-missing', kind='calls', reason=entry['reason'])", "    if entry['result'] == 'false':\n        raise Refusal('draft-edge-missing', kind='calls', reason=entry['reason'])",
     'a call that is not checked is drafted'),
    ('draft.py', "    claim = {'type': 'calls', 'file': tail_file, 'caller': caller, 'to': {'file': head_file, 'qualname': callee}}", "    claim = {'type': 'calls', 'file': head_file, 'caller': caller, 'to': {'file': tail_file, 'qualname': callee}}",
     'a drafted call with the files turned round'),
    ('draft.py', "    if of not in ('files', 'functions', 'classes', 'imports', 'calls'):", "    if of not in ('files', 'functions', 'classes', 'imports', 'calls', 'lines'):", 'a figure of lines is drafted'),
    ('draft.py', "    if box_id is not None:\n        item['box'] = box_id", "    if box_id is not None:\n        pass", 'a drafted figure leaves out its box'),
    ('draft.py', "    if not diagramfile.printable(label, rules.LIMITS['max_label']):\n        raise Refusal('bad-label', field='label')", "    if not isinstance(label, str):\n        raise Refusal('bad-label', field='label')", 'a drafted figure with a label that is not printable'),
    ('draft.py', "    if probe['result'] == 'not-checked' or not isinstance(n, int):\n        raise Refusal('draft-refused', ledger_code=probe['reason'] or 'no-count')\n    claim['equals'] = n\n    name",
     "    if not isinstance(n, int):\n        raise Refusal('draft-refused', ledger_code=probe['reason'] or 'no-count')\n    claim['equals'] = n\n    name", 'a count not checked is drafted as a folder'),
]
ALL = F

# A change that no drawing or refusal of the tool can show, and the reason that it cannot. Each reason is held by a test that is named with it,
# so that it is not only my word. Nothing else in this list is left standing.
EQUIVALENT = {
    'the switch of the transfer curve moved': 'no channel of 0 to 255 divided by 255 lies between 0.03928 and 0.03929 '
                                              '(tests.test_edges.Handing.test_the_switch_of_the_transfer_curve_is_between_two_values_that_no_eight_bit_channel_reaches)',
    'a folder that starts with a slash': 'the check that no part of the folder is empty refuses a folder that starts with a slash all the same '
                                         '(tests.test_edges.Reading.test_a_folder_that_starts_with_a_slash_is_refused)',
    'a count not checked is drafted as a folder': 'claims-ledger gives no count for a claim that it did not check, so the count is not a whole number then '
                                                  '(tests.test_edges.Drafts.test_a_folder_whose_count_the_ledger_cannot_decide_is_not_drafted)',
    'the legend may be wider than the canvas': 'no entry of the legend is as wide as the least canvas '
                                               '(tests.test_worked.Labels.test_nothing_that_a_drawing_holds_can_be_wider_than_the_least_canvas)',
    'the figures may be wider than the canvas': 'no figure is as wide as the least canvas '
                                                '(tests.test_worked.Labels.test_nothing_that_a_drawing_holds_can_be_wider_than_the_least_canvas)',
    'a label may lie on a box': 'a label reaches less than 3.1 px into a band, and a box or a title stands 14 px or more inside it '
                                '(tests.test_worked.Labels.test_a_label_at_any_of_its_places_reaches_less_than_the_room_that_a_band_leaves_above_its_boxes)',
    'a label may leave the canvas at the left': 'in the tightest drawing that I could build a label at any of its places stays 8 px inside the canvas '
                                                '(tests.test_worked.Labels.test_in_the_tightest_drawing_at_the_left_a_label_at_any_place_stays_8_px_inside_the_canvas)',
    'a label may leave the canvas at the right': 'in the tightest drawing that I could build a label at any of its places stays 15 px inside the canvas '
                                                 '(tests.test_worked.Labels.test_in_the_tightest_drawing_at_the_right_a_label_at_any_place_stays_15_px_inside_the_canvas)',
    'a label at the very edge is refused': 'in the tightest drawing that I could build the least room at the left is 8 px, so no label stands at 0 '
                                           '(tests.test_worked.Labels.test_in_the_tightest_drawing_at_the_left_a_label_at_any_place_stays_8_px_inside_the_canvas)',
    'an entry of the legend for every arrow': 'the legend takes the styles of the table in the order of the table and writes an entry for each style that is in use, '
                                              'so a style that is in the list twice is still written once',
    'a line is looked at 40 px below the row': 'a box stands inside its band, so no point below the band lies inside a box '
                                               '(tests.test_layout.Rows.test_every_box_stands_in_the_band_of_its_layer)',
    'the row of a point of a line found with the wrong side': 'a box stands 14 px below the top of its band, so a point on the top of a band lies inside no box '
                                                              '(tests.test_layout.Rows.test_every_box_stands_in_the_band_of_its_layer)',
}



def where_of(i):
    return os.path.join(ROOT, 'engine_diagram', ALL[i][0])


def check_places():
    """Looks that the place of every fault is in its file exactly once, and that the new text differs from the old."""
    bad = 0
    for i, (name, old, new, what) in enumerate(ALL):
        with open(where_of(i), encoding='utf-8') as f:
            text = f.read()
        n = text.count(old)
        if n != 1 or old == new:
            print(i, 'NOMATCH' if n == 0 else 'AMBIGUOUS' if n > 1 else 'SAME', '|', name, '|', what)
            bad += 1
    whats = {f[3] for f in ALL}
    for k in EQUIVALENT:
        if k not in whats:
            print('not a fault:', k)
            bad += 1
    print('%d faults, %d with a place that is not found once' % (len(ALL), bad))
    return bad


def run_one(i):
    name, old, new, what = ALL[i]
    work = tempfile.mkdtemp(prefix='fault')
    try:
        copy = os.path.join(work, 'copy')
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns('.git', '__pycache__', '*.egg-info', 'dist', 'build'))
        path = os.path.join(copy, 'engine_diagram', name)
        with open(path, encoding='utf-8') as f:
            text = f.read()
        if old not in text:
            return i, 'NOMATCH', what
        if text.count(old) != 1:
            return i, 'AMBIGUOUS', what
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text.replace(old, new, 1))
        env = dict(os.environ)
        env['PYTHONPATH'] = os.pathsep.join([copy] + [p for p in env.get('PYTHONPATH', '').split(os.pathsep) if p and p != ROOT and p != '.'])
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        # The copy writes its own hash of the rules and its own golden drawings from the changed code, so that a stored value that no
        # longer matches does not count as a catch. When the changed code cannot do that, the stored files stay as they are.
        try:
            subprocess.run([sys.executable, 'scripts/make_fixtures.py'], cwd=copy, env=env, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            pass
        names = sorted(n[:-3] for n in os.listdir(os.path.join(copy, 'tests')) if n.startswith('test_') and n.endswith('.py') and n not in LEFT_OUT)
        tests = ['tests.' + n for n in FIRST if n in names] + ['tests.' + n for n in names if n not in FIRST]
        try:
            p = subprocess.run([sys.executable, '-m', 'unittest', '-f'] + tests, cwd=copy, env=env, capture_output=True, text=True, timeout=900)
        except subprocess.TimeoutExpired:
            return i, 'TIMEOUT', what
        if p.returncode == 0:
            return i, 'SURVIVED', what
        first = [line for line in p.stderr.splitlines() if line.startswith(('FAIL:', 'ERROR:'))][:1]
        return i, 'caught', what + ' | ' + (first[0] if first else p.stderr.strip().splitlines()[-1][:100])
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(argv):
    if argv[1:] == ['--check']:
        return 1 if check_places() else 0
    out = argv[1]
    only = [int(a) for a in argv[2:]] or range(len(ALL))
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for i, verdict, what in pool.map(run_one, only):
            if verdict == 'SURVIVED' and ALL[i][3] in EQUIVALENT:
                verdict = 'EQUIVALENT'
            results[i] = (verdict, what)
            print(i, verdict, '|', what, flush=True)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump({str(k): v for k, v in results.items()}, f, indent=1)
    print(dict(collections.Counter(v for v, _ in results.values())), 'of', len(results))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
