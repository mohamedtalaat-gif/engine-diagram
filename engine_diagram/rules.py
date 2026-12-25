"""
The fixed values of engine-diagram: the version, the limits, the definition of what is drawn, the sizes of the layout in pixels, the
palette of the light and the dark scheme, the closed list of codes with which a run is refused, and the lines that every diagram
says it does not check. Everything here that decides what a diagram looks like is part of the hash of the rules that every
diagram carries. MIT licence.
"""

VERSION = '1.0.0'

TOOL = 'engine-diagram'

# The version of claims-ledger that checks the claims. A diagram made from another version is refused, because the results of another
# version are not the results that these definitions were written and tested against.
LEDGER_VERSION = '1.0.1'

DIAGRAM_FORMAT = 'engine-diagram/1'
CLAIMS_FORMAT = 'claims-ledger/1'

LIMITS = {
    'max_diagram_bytes': 2000000,
    'max_depth': 32,
    'max_layers': 20,
    'max_boxes': 200,
    'max_arrows': 1000,
    'max_figures': 100,
    'max_figures_per_box': 3,
    'max_id': 80,
    'max_label': 40,
    'max_layer_title': 24,
    'max_title': 100,
    'max_canvas': 20000,
    'max_number_chars': 30,
}

THEMES = ('auto', 'light', 'dark')

DEFAULTS = {'theme': 'auto'}

# What each part of the file is, and which claims it may be made of. A box is one definition or one folder, an arrow is one import
# or one call, a figure is one count or one value.
ROLE_TYPES = {
    'box': ('defines', 'count'),
    'arrow': ('imports', 'calls'),
    'figure': ('count', 'value'),
}

RESULTS = ('verified', 'false', 'not-checked')
VERDICTS = ('verified', 'incomplete', 'failed')

# Sizes of the layout. One unit is one pixel of the user space of the SVG, 1/96 inch at a scale of 1. Every coordinate that is written
# is a whole number.
LAYOUT = {
    'font_size': 13,
    'char_width': 8,
    'line_height': 16,
    'margin': 24,
    'box_pad_x': 12,
    'box_pad_y': 8,
    'box_min_width': 80,
    'port_pitch': 16,
    'item_gap': 28,
    'lane_width': 24,
    'band_pad_y': 14,
    'gap_y': 64,
    'arc_base': 22,
    'arc_step': 12,
    'arc_depth_cap': 8,
    'arc_bump': 26,
    'arc_room': 16,
    'arrow_length': 9,
    'arrow_half': 4,
    'chevron_half': 5,
    'pill_pad_x': 6,
    'pill_height': 18,
    'figure_pad_x': 10,
    'figure_height': 24,
    'figure_gap': 12,
    'legend_sample': 36,
    'legend_gap': 8,
    'legend_entry_gap': 24,
    'min_canvas_width': 640,
    'title_col_pad': 12,
    'pill_text': 'not checked',
    'gap_growth': 24,
    'gap_tries': 3,
}

# The tint of a layer is the one at its position in the list, counted again from the first after the last.
TINTS = 6

# The colours, as hex of three channels. The text must have a contrast of 4.5 or more with what it stands on, a line, an outline and a
# sample of the legend 3 or more (WCAG 2.1, 1.4.3 and 1.4.11). The tests compute both for every pair that is drawn.
PALETTE = {
    'light': {
        'bg': '#ffffff', 'text': '#1f2328', 'muted': '#57606a', 'band_a': '#f6f8fa', 'band_b': '#eef1f5', 'band_text': '#3d444d',
        'import': '#24292f', 'call': '#0550ae', 'unchecked': '#6e7781', 'pill_fill': '#ffffff', 'pill_text': '#57606a',
        'figure_fill': '#ffffff', 'figure_stroke': '#6e7781', 'figure_text': '#1f2328',
        'tint_fill': ['#ddf4ff', '#dafbe1', '#fff8c5', '#fbefff', '#ffeff7', '#eaeef2'],
        'tint_stroke': ['#0969da', '#1a7f37', '#9a6700', '#8250df', '#bf3989', '#57606a'],
        'tint_text': ['#0a3069', '#0f3d1c', '#4d2d00', '#3c1e70', '#6e1a49', '#1f2328'],
    },
    'dark': {
        'bg': '#0d1117', 'text': '#e6edf3', 'muted': '#9198a1', 'band_a': '#161b22', 'band_b': '#1c2128', 'band_text': '#c9d1d9',
        'import': '#c9d1d9', 'call': '#79c0ff', 'unchecked': '#8b949e', 'pill_fill': '#0d1117', 'pill_text': '#9198a1',
        'figure_fill': '#0d1117', 'figure_stroke': '#8b949e', 'figure_text': '#e6edf3',
        'tint_fill': ['#0d2a4d', '#0f2d1c', '#3a2d00', '#2d1f4d', '#4d1f3a', '#21262d'],
        'tint_stroke': ['#58a6ff', '#3fb950', '#d29922', '#a371f7', '#db61a2', '#8b949e'],
        'tint_text': ['#cae8ff', '#aff5b4', '#f8e3a1', '#e2c5ff', '#ffd1ea', '#e6edf3'],
    },
}

MIN_TEXT_CONTRAST = 4.5
MIN_GRAPHIC_CONTRAST = 3.0

# How an arrow is drawn: the style of its line and the shape of its head. The style of an arrow that is not checked is the last one.
STYLES = {
    'import-module': {'dash': '', 'color': 'import', 'head': 'triangle', 'what': 'import at module scope'},
    'import-conditional': {'dash': '6 4', 'color': 'import', 'head': 'triangle', 'what': 'conditional import'},
    'import-deferred': {'dash': '2 4', 'color': 'import', 'head': 'triangle', 'what': 'deferred import, inside a function'},
    'import-type-only': {'dash': '1 4', 'color': 'import', 'head': 'triangle', 'what': 'import for type checking only'},
    'call': {'dash': '', 'color': 'call', 'head': 'chevron', 'what': 'call'},
    'not-checked': {'dash': '3 3', 'color': 'unchecked', 'head': 'same', 'what': 'not checked'},
}
IMPORT_STYLE = {'module': 'import-module', 'conditional': 'import-conditional', 'deferred': 'import-deferred', 'type-only': 'import-type-only'}

# What is drawn, and from what. It is written into the rules hash and into the README from this one place.
QUANTITY = {
    'diagram': (
        'One SVG file made of boxes, arrows and figures. Every box, arrow and figure is one item with an id of its own and one claim, '
        'and nothing else is drawn that says something about the code. The claim is checked by claims-ledger from the files at the '
        'revision or the input hash that the file pins. A diagram is drawn only when no claim is false.'),
    'box': (
        'One definition or one folder. A box of a definition is a claim of the kind defines, and its label is the name or the qualified '
        'name that the claim shows. A box of a folder is a claim of the kind count of files whose path starts with the folder, with at '
        'least one file, and its label is the path of the folder or its last part.'),
    'arrow': (
        'One import or one call, from the box at its tail to the box at its head. An arrow of an import is a claim of the kind imports '
        'from a file of the first box to a file of the second; an arrow of a call is a claim of the kind calls from a def of the '
        'first box to a def of the second. A claim that names other files or other definitions than the two boxes holds is refused, '
        'and an arrow is never drawn between two boxes that its claim does not name.'),
    'figure': (
        'One number with its label. A figure is a claim of the kind count or value. The number written is the number of the claim, and '
        'it is written only when the claim is verified. A count that is about a folder may stand in the box of that folder, and then '
        'the filter of the count is that folder alone; every other figure stands in the row of figures below the layers.'),
    'layer': (
        'A row of the diagram. The layers are drawn in the order of the file, from top to bottom, and the boxes of a layer from left '
        'to right in the order of the file. Which layer a box is in is what the author wrote, and it is not checked.'),
    'state': (
        'verified: the claim of the item was recomputed and holds; the item is drawn in full. not checked: the claim could not be '
        'decided; the item is drawn with a dashed outline or line and the words not checked beside it, and the figure is written '
        'without its number. false: the claim does not hold; nothing is drawn.'),
    'layout': (
        'Boxes sit in rows, one row for every layer, centred on one axis, with a gap of 28 px between two items and the label of '
        'a box set in a monospace font of 13 px at 8 px a character. An arrow leaves the bottom or the top of a box, runs straight '
        'to the edge of its row, bends in the gap between two rows and enters the row of the other box straight. An arrow over '
        'more than one gap passes through a free lane in every row between. An arrow between two boxes of one row runs over the '
        'row, and arrows over the same number of boxes are 26 px higher one after the other, in the order of their ids. The entries of one edge of a box are spread evenly along it in the order of the boxes at the other ends. When a label of an '
        'arrow that is not checked finds no free place, every gap between two rows is made 24 px higher, up to three times. All numbers '
        'are whole pixels, so that the file is the same on every machine.'),
    'text': (
        'A label is printable ASCII. Its width is 8 px a character, and it is set with that length, so that the width that was '
        'checked is the width that is drawn, whatever the font that replaces the monospace one.'),
    'contrast': (
        'The contrast of two colours is the ratio of WCAG 2.1: (L1 + 0.05) / (L2 + 0.05), with L the relative luminance of the colour '
        'in sRGB and L1 the larger. Text has at least 4.5 against what it stands on, and an outline, a line and a sample of the legend '
        'have at least 3, in the light scheme and in the dark one.'),
    'overlap': (
        'No box, label, figure, entry of the legend or line of the footer overlaps another or leaves the canvas, and no line of an '
        'arrow runs through the inside of a box. This is checked on the drawing before the file is written, and a drawing that fails '
        'is refused and not repaired.'),
    'verdict': (
        'verified: every claim is verified and the diagram is drawn. incomplete: no claim is false and at least one is not checked; the '
        'diagram is drawn and says so. failed: at least one claim is false; nothing is drawn. The exit status is 0, 1 and 3 in that '
        'order, and 2 when the run is refused or the command is wrong.'),
    'provenance': (
        'The file holds the hash of the diagram file, the hash of the claims that were made from it, the pin and the version of the code '
        'that was read, the version of the tool and the hash of its rules. It holds no date and no machine, so the same files give the '
        'same bytes anywhere.'),
}

# The closed list of codes with which a whole run is refused.
CODES = {
    'diagram-unreadable': 'the diagram file is not there, is not a file, or cannot be read',
    'diagram-too-large': 'the diagram file is larger than the limit',
    'diagram-not-json': 'the diagram file is not JSON of the strict form that is read: UTF-8, no NaN, no number that is not an integer',
    'diagram-too-deep': 'the diagram file nests deeper than the limit',
    'diagram-duplicate-key': 'an object of the diagram file has one key twice',
    'diagram-format': 'the diagram file does not have the form of engine-diagram/1; the detail names the field',
    'no-layers': 'the diagram file holds no layer',
    'no-boxes': 'the diagram file holds no box',
    'too-many-layers': 'the diagram file holds more layers than the limit',
    'too-many-boxes': 'the diagram file holds more boxes than the limit',
    'too-many-arrows': 'the diagram file holds more arrows than the limit',
    'too-many-figures': 'the diagram file holds more figures than the limit',
    'bad-id': 'an id is not of the form that an id has: letters, digits and . _ : -, at most 80 characters',
    'duplicate-id': 'two layers, boxes, arrows or figures have the same id',
    'bad-label': 'a label or a title is empty, too long, or not printable ASCII',
    'layer-unknown': 'a box is in a layer that the file does not hold',
    'layer-empty': 'a layer holds no box',
    'box-unknown': 'an arrow or a figure names a box that the file does not hold',
    'arrow-to-itself': 'an arrow has the same box at both ends',
    'claim-role': 'the claim of an item is of a kind that this part of the file does not take',
    'claim-has-id': 'a claim of the file has an id of its own; the id of the item is the id of the claim',
    'claim-form': 'a claim lacks a field that the binding needs, or the field is not of its form',
    'folder-form': 'the folder of a box is not written as a path that ends with a slash, or its count is not at least one file',
    'label-not-the-name': 'the label of a box of a folder is neither the path of the folder nor its last part',
    'arrow-not-between-its-boxes': 'the claim of an arrow does not name files or definitions that the two boxes hold',
    'figure-not-about-its-box': 'a figure in a box is not a count of the folder of that box alone',
    'figure-box-not-folder': 'a figure is in a box that is not a box of a folder',
    'ledger-refused': 'claims-ledger refused the claims; the detail gives its code',
    'ledger-version': 'the claims-ledger that is installed is not the version that these definitions were written against',
    'bad-option': 'an option has a value that is not allowed',
    'canvas-too-large': 'the drawing is wider or higher than the limit',
    'label-no-room': 'a label of an arrow that is not checked finds no free place',
    'overlap': 'the drawing has two items that overlap, an item outside the canvas, or a line through a box; this is a fault of the layout, and the drawing is not written',
    'contrast': 'a pair of colours of the palette is below the contrast that is needed; this is a fault of the palette, and the drawing is not written',
    'output-unwritable': 'the drawing cannot be written to the place given',
    'draft-bad-id': 'the id for a drafted item is not of the form that an id has',
    'draft-refused': 'claims-ledger refused to draft the claim; the detail gives its code',
    'draft-edge-missing': 'no import or call of that kind from the first file to the second was found',
}

# What the tool does not do. Each item is written into every diagram.
NOT_CHECKED = [
    {'id': 'n1', 'item': 'which layer a box belongs to',
     'status': 'not checked; the layers are drawn as the file declares them'},
    {'id': 'n2', 'item': 'that every arrow is drawn',
     'status': 'not checked; only the arrows of the file are drawn, and an arrow that is not drawn says nothing'},
    {'id': 'n3', 'item': 'how a viewer draws the file',
     'status': 'not checked; the geometry of the file is checked, and the font that a viewer uses is not'},
    {'id': 'n4', 'item': 'everything that claims-ledger and code-facts do not check',
     'status': 'not checked here either; a claim that they leave open is drawn as not checked'},
]
