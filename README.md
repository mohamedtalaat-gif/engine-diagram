# engine-diagram

A Python package and a command line that draw a diagram of a Python project as one SVG file. Every box on the diagram is one definition or one folder, every arrow is one import or one call, and every number is one count or one value. Each of them is a claim, and [claims-ledger](https://github.com/mohamedtalaat-gif/claims-ledger) checks it against the code at the pin that the diagram file names. The code is read and never run, and nothing is repaired: a claim that holds is drawn in full, a claim that cannot be decided is drawn dashed with the words "not checked", and when a claim is false nothing is drawn and the exit status is 3. The file has no script, no link, no font file and no picture, it asks for nothing when it is opened, it follows the light or dark colour scheme of the viewer, and the same diagram file and the same code give the same bytes on every machine. It needs Python 3.10 or later and claims-ledger 1.0.1, which brings [code-facts](https://github.com/mohamedtalaat-gif/code-facts) 1.0.1, and both need only the standard library.

![How the demo service works: four layers, eight boxes, thirteen arrows and six figures, drawn from the made-up project in tests/fixtures/repo_demo](tests/fixtures/golden/demo.auto.svg)

```bash
python -m pip install .     # in a clone of this repository; pip fetches claims-ledger 1.0.1 and code-facts 1.0.1 from their repositories
```

The picture above is the file that this command writes:

```bash
python -m engine_diagram build tests/fixtures/diagrams/demo.json --root tests/fixtures/repo_demo --out demo.svg
```

```
tests/fixtures/diagrams/demo.json: verified
  4 layers, 8 boxes, 13 arrows, 6 figures
  27 claims: 27 verified, 0 false, 0 not checked
  drawing 640 x 768, 12509 bytes, sha256 cd0b61d06e046966c306ee796c5f6e70ef28db545064808462bb1b91ae05e473
  claims 21715883ab00b9cd9b36b5e61c3cf19cee6cca52b49d4300c9cc758d30a2031a
  not checked: which layer a box belongs to: not checked; the layers are drawn as the file declares them
  not checked: that every arrow is drawn: not checked; only the arrows of the file are drawn, and an arrow that is not drawn says nothing
  not checked: how a viewer draws the file: not checked; the geometry of the file is checked, and the font that a viewer uses is not
  not checked: everything that claims-ledger and code-facts do not check: not checked here either; a claim that they leave open is drawn as not checked
```

`tests/fixtures/diagrams/demo.json` holds the four layers, the eight boxes, the thirteen arrows and the six figures, and each of them has a claim about the made-up project in `tests/fixtures/repo_demo`. The last four lines say what the tool never checks. They are written into every drawing as well, so that a drawing cannot be read as saying more than it checks.

When a claim cannot be decided, the item is still drawn, and it says so. The diagram of `tests/fixtures/diagrams/odd.json` has four such claims: a name that two definitions share, a call that code-facts leaves open, a count over a file that could not be read, and a value in a spreadsheet. The exit status is 1.

```bash
python -m engine_diagram build tests/fixtures/diagrams/odd.json --root tests/fixtures/repo_odd --out odd.svg
```

```
tests/fixtures/diagrams/odd.json: incomplete
  2 layers, 5 boxes, 2 arrows, 2 figures
  9 claims: 5 verified, 0 false, 4 not checked
  not checked: b-twice (defines of a box): definition-hidden
  not checked: c-open (calls of an arrow): open-calls
  not checked: f-odd (count of a figure): scope-incomplete
  not checked: f-xlsx (value of a figure): format-unsupported
  drawing 640 x 531, 8043 bytes, sha256 97aa745361f8b1b414f2fc7e1678d8c76d7efeb89ab5dc529f6805816a654d6d
  claims 8b5469e68072c25b76ff34603ec334faba024deedb0086e09eb5fa0f6d73a9dc
  not checked: which layer a box belongs to: not checked; the layers are drawn as the file declares them
  not checked: that every arrow is drawn: not checked; only the arrows of the file are drawn, and an arrow that is not drawn says nothing
  not checked: how a viewer draws the file: not checked; the geometry of the file is checked, and the font that a viewer uses is not
  not checked: everything that claims-ledger and code-facts do not check: not checked here either; a claim that they leave open is drawn as not checked
```

![The same kind of diagram with four claims that are not checked: dashed boxes, dashed arrows with the words not checked, and a figure without its number](tests/fixtures/golden/odd.auto.svg)

When a claim is false, nothing is drawn, no file is written, and the exit status is 3:

```bash
python -m engine_diagram build tests/fixtures/diagrams/toy-false.json --root tests/fixtures/repo --out false.svg
```

```
tests/fixtures/diagrams/toy-false.json: failed
  3 layers, 6 boxes, 12 arrows, 1 figure
  19 claims: 17 verified, 2 false, 0 not checked
  false: b-validator (defines of a box): range-hash-differs
  false: a-false (imports of an arrow): edge-missing
  nothing drawn: a claim is false
  claims 2abb843d781515e530e7800715cb2ded3efe62fb8c0885a79dc05f30456097bd
  not checked: which layer a box belongs to: not checked; the layers are drawn as the file declares them
  not checked: that every arrow is drawn: not checked; only the arrows of the file are drawn, and an arrow that is not drawn says nothing
  not checked: how a viewer draws the file: not checked; the geometry of the file is checked, and the font that a viewer uses is not
  not checked: everything that claims-ledger and code-facts do not check: not checked here either; a claim that they leave open is drawn as not checked
```

A run that cannot be carried out is refused with one code of a closed list, and the exit status is 2:

```bash
python -m engine_diagram build tests/fixtures/diagrams/demo.json --root tests/fixtures/nowhere --out nowhere.svg
```

```
tests/fixtures/diagrams/demo.json: refused, ledger-refused: claims-ledger refused the claims; the detail gives its code
  ledger_code: root-missing
  ledger_detail: {}
```

| Command | Meaning |
| --- | --- |
| `build DIAGRAM --root DIR --out FILE` | check the claims of the diagram file against the folder and write the SVG |
| `build ... --theme auto`, `light`, `dark` | `auto` follows the colour scheme of the viewer, and it is the default; `light` and `dark` fix it |
| `check DIAGRAM --root DIR` | check the claims and write no SVG |
| `build ... --ledger FILE`, `check ... --ledger FILE` | write the ledger of claims-ledger here as JSON, with a line feed at the end |
| `build ... --json`, `check ... --json` | print the result as JSON |
| `build ... --max-data-bytes N`, `check ... --max-data-bytes N` | a data file larger than this is not read |
| `draft repository ROOT` | the blocks `repository` and `analysis` of a diagram file for the folder as it is now |
| `draft box ROOT FILE QUALNAME --id ID --layer LAYER` | a box of one definition, with its lines and their hash; `--label` and `--kind` change the label and pick a function or a class |
| `draft folder ROOT PREFIX --id ID --layer LAYER` | a box of one folder, with the number of files that code-facts reads in it |
| `draft arrow ROOT imports FROM_FILE TO_FILE --id ID --from-box BOX --to-box BOX` | an arrow of one import, of the first kind that is found |
| `draft arrow ROOT calls FROM_FILE TO_FILE --id ID --from-box BOX --to-box BOX --caller NAME --callee NAME` | an arrow of one call |
| `draft figure ROOT PREFIX --of KIND --id ID --label TEXT` | a figure that is the number of files, functions, classes, imports or calls below a folder; `--box` puts it in the box of that folder |
| `draft ... --source-root DIR`, `--exclude PATTERN`, `--max-bytes N` | the options of code-facts for the folder, as it takes them |
| `--version` | print the version |

The exit status of `build` and `check` is 0 when every claim is verified, 3 when a claim is false, 1 when no claim is false and one is not checked, and 2 when the run is refused or the command is wrong. A drawing that is not verified never exits with 0. Every `draft` command checks what it drafts with claims-ledger before it gives it back, so a drafted item is verified at the moment it is drafted.

## The diagram file

A diagram file is JSON of the strict form: UTF-8, integers only (no number with a point or an exponent, no NaN), no key twice in one object, nesting at most 32 levels deep, and at most 2000000 bytes. It has at most 20 layers, 200 boxes, 1000 arrows and 100 figures, and at most 3 figures stand in one box. A file that does not have this form is refused as a whole.

```json
{
  "format": "engine-diagram/1",
  "title": "<at most 100 printable ASCII characters>",
  "repository": {"revision": "<40 hex characters>", "input_sha256": "<64 hex characters>"},
  "analysis": {"source_roots": ["."], "exclude": [], "max_bytes": 5000000},
  "layers": [{"id": "...", "title": "..."}],
  "boxes": [{"id": "...", "layer": "<id of a layer>", "label": "...", "claim": {}}],
  "arrows": [{"id": "...", "from": "<id of a box>", "to": "<id of a box>", "claim": {}}],
  "figures": [{"id": "...", "label": "...", "claim": {}, "box": "<id of a box>"}]
}
```

`repository` and `analysis` are those of a claims file of claims-ledger: the pin of the folder by the commit that `.git/HEAD` names, by the input hash of code-facts, or by both, and the options of code-facts that the claims were written with. `arrows`, `figures`, `analysis` and the `box` of a figure are optional. An id is made of letters, digits and `. _ : -`, at most 80 characters, and is used once in the file, whether it names a layer, a box, an arrow or a figure. A label is printable ASCII of at most 40 characters, the title of a layer at most 24. The id of an item is the id of its claim, so a claim of this file has no id of its own.

The layers are the rows of the drawing, from top to bottom in the order of the file, and the boxes of a layer stand from left to right in the order of the file. The tool does not move a box to make fewer lines cross, because which layer a box belongs to, and in which order, is what its author wrote.

| Part | Claim | Example from `tests/fixtures/diagrams/demo.json` |
| --- | --- | --- |
| box of a definition | `defines` | `{"claim": {"file": "demo/cli.py", "kind": "function", "lines": [7, 9], "qualname": "main", "range_sha256": "fd0364715f20887a15758ce4a2b5f1df1aae2781af01e68978c749cb3332c7f6", "type": "defines"}, "id": "b-main", "label": "main", "layer": "l-ui"}` |
| box of a folder | `count` of `files` | `{"claim": {"equals": 3, "of": "files", "type": "count", "where": {"path_prefix": ["demo/pipeline/"]}}, "id": "b-pipeline", "label": "pipeline", "layer": "l-flow"}` |
| arrow of an import | `imports` | `{"claim": {"from": "demo/cli.py", "kind": "module", "to": "demo/pipeline/runner.py", "type": "imports"}, "from": "b-main", "id": "a-main-flow", "to": "b-pipeline"}` |
| arrow of a call | `calls` | `{"claim": {"caller": "main", "file": "demo/cli.py", "to": {"file": "demo/pipeline/runner.py", "qualname": "run_pipeline"}, "type": "calls"}, "from": "b-main", "id": "c-main-flow", "to": "b-pipeline"}` |
| figure that is a number of things | `count` | `{"box": "b-pipeline", "claim": {"equals": 2, "of": "functions", "type": "count", "where": {"path_prefix": ["demo/pipeline/"]}}, "id": "f-flow", "label": "functions"}` |
| figure that is one value | `value` | `{"claim": {"compare": "number", "expected": "0.62", "file": "data/summary.json", "pointer": "/mean_score", "type": "value"}, "id": "f-mean", "label": "mean score of the stored rows"}` |

A box of a definition has the label that the claim shows: the name or the qualified name. A box of a folder is a count of the files whose path starts with the folder, at least one, and its label is the path of the folder or its last part. The claim of an arrow has to name files, and for a call definitions, that the two boxes hold, and an arrow is never drawn between two boxes that its claim does not name. A figure in a box is a count of that folder alone. A figure that is not in a box stands in the row of figures below the layers.

## What the numbers are

**Diagram.** One SVG file made of boxes, arrows and figures. Every box, arrow and figure is one item with an id of its own and one claim, and nothing else is drawn that says something about the code. The claim is checked by claims-ledger from the files at the revision or the input hash that the file pins. A diagram is drawn only when no claim is false.

**Box.** One definition or one folder. A box of a definition is a claim of the kind defines, and its label is the name or the qualified name that the claim shows. A box of a folder is a claim of the kind count of files whose path starts with the folder, with at least one file, and its label is the path of the folder or its last part.

**Arrow.** One import or one call, from the box at its tail to the box at its head. An arrow of an import is a claim of the kind imports from a file of the first box to a file of the second; an arrow of a call is a claim of the kind calls from a def of the first box to a def of the second. A claim that names other files or other definitions than the two boxes holds is refused, and an arrow is never drawn between two boxes that its claim does not name.

**Figure.** One number with its label. A figure is a claim of the kind count or value. The number written is the number of the claim, and it is written only when the claim is verified. A count that is about a folder may stand in the box of that folder, and then the filter of the count is that folder alone; every other figure stands in the row of figures below the layers.

**Layer.** A row of the diagram. The layers are drawn in the order of the file, from top to bottom, and the boxes of a layer from left to right in the order of the file. Which layer a box is in is what the author wrote, and it is not checked.

**State.** verified: the claim of the item was recomputed and holds; the item is drawn in full. not checked: the claim could not be decided; the item is drawn with a dashed outline or line and the words not checked beside it, and the figure is written without its number. false: the claim does not hold; nothing is drawn.

**Layout.** Boxes sit in rows, one row for every layer, centred on one axis, with a gap of 28 px between two items and the label of a box set in a monospace font of 13 px at 8 px a character. An arrow leaves the bottom or the top of a box, runs straight to the edge of its row, bends in the gap between two rows and enters the row of the other box straight. An arrow over more than one gap passes through a free lane in every row between. An arrow between two boxes of one row runs over the row, and arrows over the same number of boxes are 26 px higher one after the other, in the order of their ids. The entries of one edge of a box are spread evenly along it in the order of the boxes at the other ends. When a label of an arrow that is not checked finds no free place, every gap between two rows is made 24 px higher, up to three times. All numbers are whole pixels, so that the file is the same on every machine.

**Text.** A label is printable ASCII. Its width is 8 px a character, and it is set with that length, so that the width that was checked is the width that is drawn, whatever the font that replaces the monospace one.

**Contrast.** The contrast of two colours is the ratio of WCAG 2.1: (L1 + 0.05) / (L2 + 0.05), with L the relative luminance of the colour in sRGB and L1 the larger. Text has at least 4.5 against what it stands on, and an outline, a line and a sample of the legend have at least 3, in the light scheme and in the dark one.

**Overlap.** No box, label, figure, entry of the legend or line of the footer overlaps another or leaves the canvas, and no line of an arrow runs through the inside of a box. This is checked on the drawing before the file is written, and a drawing that fails is refused and not repaired.

**Verdict.** verified: every claim is verified and the diagram is drawn. incomplete: no claim is false and at least one is not checked; the diagram is drawn and says so. failed: at least one claim is false; nothing is drawn. The exit status is 0, 1 and 3 in that order, and 2 when the run is refused or the command is wrong.

**Provenance.** The file holds the hash of the diagram file, the hash of the claims that were made from it, the pin and the version of the code that was read, the version of the tool and the hash of its rules. It holds no date and no machine, so the same files give the same bytes anywhere.

## The problems

A whole run that cannot be carried out is refused with one code of this closed list, 38 codes. A claim that is false or not checked is not one of these: it is an item of the ledger with the reason that claims-ledger gives it.

| Code | Meaning |
| --- | --- |
| `diagram-unreadable` | the diagram file is not there, is not a file, or cannot be read |
| `diagram-too-large` | the diagram file is larger than the limit |
| `diagram-not-json` | the diagram file is not JSON of the strict form that is read: UTF-8, no NaN, no number that is not an integer |
| `diagram-too-deep` | the diagram file nests deeper than the limit |
| `diagram-duplicate-key` | an object of the diagram file has one key twice |
| `diagram-format` | the diagram file does not have the form of engine-diagram/1; the detail names the field |
| `no-layers` | the diagram file holds no layer |
| `no-boxes` | the diagram file holds no box |
| `too-many-layers` | the diagram file holds more layers than the limit |
| `too-many-boxes` | the diagram file holds more boxes than the limit |
| `too-many-arrows` | the diagram file holds more arrows than the limit |
| `too-many-figures` | the diagram file holds more figures than the limit |
| `bad-id` | an id is not of the form that an id has: letters, digits and . _ : -, at most 80 characters |
| `duplicate-id` | two layers, boxes, arrows or figures have the same id |
| `bad-label` | a label or a title is empty, too long, or not printable ASCII |
| `layer-unknown` | a box is in a layer that the file does not hold |
| `layer-empty` | a layer holds no box |
| `box-unknown` | an arrow or a figure names a box that the file does not hold |
| `arrow-to-itself` | an arrow has the same box at both ends |
| `claim-role` | the claim of an item is of a kind that this part of the file does not take |
| `claim-has-id` | a claim of the file has an id of its own; the id of the item is the id of the claim |
| `claim-form` | a claim lacks a field that the binding needs, or the field is not of its form |
| `folder-form` | the folder of a box is not written as a path that ends with a slash, or its count is not at least one file |
| `label-not-the-name` | the label of a box of a folder is neither the path of the folder nor its last part |
| `arrow-not-between-its-boxes` | the claim of an arrow does not name files or definitions that the two boxes hold |
| `figure-not-about-its-box` | a figure in a box is not a count of the folder of that box alone |
| `figure-box-not-folder` | a figure is in a box that is not a box of a folder |
| `ledger-refused` | claims-ledger refused the claims; the detail gives its code |
| `ledger-version` | the claims-ledger that is installed is not the version that these definitions were written against |
| `bad-option` | an option has a value that is not allowed |
| `canvas-too-large` | the drawing is wider or higher than the limit |
| `label-no-room` | a label of an arrow that is not checked finds no free place |
| `overlap` | the drawing has two items that overlap, an item outside the canvas, or a line through a box; this is a fault of the layout, and the drawing is not written |
| `contrast` | a pair of colours of the palette is below the contrast that is needed; this is a fault of the palette, and the drawing is not written |
| `output-unwritable` | the drawing cannot be written to the place given |
| `draft-bad-id` | the id for a drafted item is not of the form that an id has |
| `draft-refused` | claims-ledger refused to draft the claim; the detail gives its code |
| `draft-edge-missing` | no import or call of that kind from the first file to the second was found |

## The file

The file is `<svg>` with `role="img"`, a `<title>` (the title of the diagram), a `<desc>` that is a text alternative (the layers with their boxes and the state of each, every arrow with its ends, its kind and its state, and every figure), a `<metadata>` element with the provenance, a `<style>` element, and the drawing. Every coordinate is a whole number. Every text is set with a `textLength` of 8 px a character, so that the width that was checked is the width that is drawn. An arrow that is not checked has a dashed line in a grey of its own and a small label with the words "not checked" on its line.

The provenance in `<metadata>` is canonical JSON: the SHA-256 of the diagram file, the SHA-256 of the claims that were made from it, the pin and the version and the rules hash of code-facts and of claims-ledger, the version of the tool, the SHA-256 of its rules (the definitions above, the limits, the sizes, the palette, the closed lists and the lines "not checked"), the theme, the counts of claims and the four things that are not checked. It holds no date, no platform and no path, so the same diagram file and the same files give the same bytes on any machine. For the diagram above: `tool_version` 1.0.0, `rules_sha256` cc6501ed6af064ae1895aa273cc301bf0085f6839faa2c9baad827a1062d5651, `diagram_sha256` 23ef94ce3af1ff352d397008ec200fc3f326b748fb826ea24f94bb2ca4b371cf, `claims_sha256` 21715883ab00b9cd9b36b5e61c3cf19cee6cca52b49d4300c9cc758d30a2031a, and the SHA-256 of the file cd0b61d06e046966c306ee796c5f6e70ef28db545064808462bb1b91ae05e473.

The footer of the drawing says the tool and its version, the number of claims and how many are verified, not checked and false, the pin that was read (`revision` with "(not checked)" when it was not read from the folder, and the first 12 characters of the input hash), and that the layers are as declared and that an arrow that is not drawn says nothing.

`--theme auto` writes the colours of the light scheme and, under `@media (prefers-color-scheme:dark)`, the colours of the dark scheme, as CSS variables in the `<style>` element, so that one file serves both. `light` and `dark` write one scheme only. Both schemes were checked for contrast (WCAG 2.1): every text has at least 4.5 against what it stands on, and every outline, line and sample of the legend at least 3. The contrast is computed with fractions, so that a pair on the edge of a limit is not decided by a rounding. A drawing that fails a check of overlap (two boxes, labels, figures, legend entries or lines of the footer that overlap, anything outside the canvas, a line through a box) is refused and not repaired.

## From Python

```python
from engine_diagram import build, report

with open("tests/fixtures/diagrams/demo.json", "rb") as f:
    result = build.build(f.read(), "tests/fixtures/repo_demo")
result["verdict"]                       # "verified"
result["summary"]["verified"]           # 27
len(result["svg"])                      # 12509, the bytes of the file, the same on every machine
```

`build.build(diagram_bytes, root, theme=None, max_data_bytes=None)` returns a plain dictionary (`verdict`, `ledger`, `items`, `summary`, `svg` and `svg_sha256`, `size`) and raises `engine_diagram.errors.Refusal` when the run cannot be carried out; the exception has the `code` and the values found in `detail`. `svg` is `None` when a claim is false. `build.write_file(path, data)` writes the bytes all at once or not at all. `engine_diagram.draft` holds the five drafts of the command line.

## Tests

`python scripts/check_test_count.py tests` runs every test file and counts the test functions in them. The count has to equal the number that the runner reports as run and as passed (491 of 491), and a test that is skipped is a failure. The suite passes on Python 3.10, 3.12 and 3.13.

- `test_diagramfile.py`, `test_rules.py`, `test_edges.py`: the form of the diagram file field by field and what each refusal says, the closed list of codes (each one raised somewhere and tried by a test), the numbers of the design written once more as plain numbers, the hash of the rules and what moves it, and the edges of each rule: the longest label and the one more, a number of 30 digits and of 31, a folder of 512 characters and of 513, a byte order mark, a file that is not UTF-8, and the exit status of each way out.
- `test_draft.py`: the five drafts, each checked by claims-ledger before it is given back, and held to the rules of the file.
- `test_build.py`, `test_cli.py`: the verdicts and what each leaves behind, the ledger that stands behind every item, the exit status of every command, the text that is printed, a run in a child process, and what is written and what is not.
- `test_layout.py`, `test_worked.py`, `test_svg.py`, `test_contrast.py`: the layers as rows in the declared order, boxes in the order of the file, arrows that start and end on the borders of their boxes; small drawings in which every coordinate, every lane, every bend and every place of a label was worked out by hand from the numbers of the design and is held exactly; the file well formed, with no script, no link and no request, whole numbers only, a text alternative, provenance without date or platform, and the same bytes as the stored drawings; and the contrast of every pair of colours of both schemes against the formulas of WCAG 2.1 written again in floating point. A reader of the SVG that shares no code with the package decides every geometric fact again from what is written in the file.
- `test_hostile.py`: diagram files, folders and output places that are made to break the tool: links that leave the root, a name that no file can have, an output that is the diagram file, a diagram file that is a folder, huge numbers, nesting deeper than the stack.
- `test_fuzz.py`: diagram files changed at random from fixed seeds, as parsed documents and as bytes, and random models for the layout; the result is a refusal with a code of the closed list or a drawing that the reader finds free of faults, and an exception that is not a refusal is a failure.
- `test_limits.py`: every limit tried at its number and at one more, with the largest diagram that the limits allow (20 layers, 200 boxes, 950 and 1000 arrows).
- `test_cross_check.py`: the resolver of `scripts/cross_check.py` on small projects whose imports are known.
- `test_faults.py`: the list of the changes of `scripts/fault_exercise.py`: every place is in the source once, no description is used twice, and every change that is said to make no difference names a test that exists.
- `test_budget.py`: the budgets of the section on limits.
- `test_readme.py`: the tables, commands, numbers and counts of this file are the real ones.

To see whether the tests would notice a mistake, I changed the package in 415 ways by hand, each one in one place (a limit, a size of the layout, a comparison made inclusive or exclusive, a condition turned round, a coordinate taken from the other end, a step left out), and ran the tests on a copy for each change (`scripts/fault_exercise.py`). The tests caught 403 of them, on each of Python 3.10, 3.12 and 3.13. For the other 12 I could find no drawing, no diagram file and no refusal that the change alters, and the script lists each of them with the reason and the name of the test that holds the reason (`EQUIVALENT` in `scripts/fault_exercise.py`; `tests/test_faults.py` checks that every name is a test that exists). Nine of the reasons are proofs from the rules and the layout: a number that no channel of 8 bits can reach, a check that another check makes unnecessary, a width that no figure or entry of the legend can reach, a room above the boxes that a label cannot use. The other three, for a label that leaves the canvas at the left or at the right or stands at its very edge, rest on the room that I measured in the tightest drawing that I could build, and they are not proved for every drawing.

`scripts/cross_check.py` compares the drawing with the interpreter on any folder of packages: for each package it works out the imports between its files again from the syntax tree, with a resolver of its own that shares no code with the tool, draws every file as a box and every import as an arrow, builds the diagram, and compares the arrows that were drawn with the imports that were worked out. It is not part of the test run, and nothing of the package needs it. `scripts/make_fixtures.py` writes the fixture files, the stored drawings and the hash of the rules, and the tests check that what is on disk is what the script writes.

## Limits

These numbers were measured once, on one Mac, and are kept in `tests/reference/measured.json`. The tests check that this file states them; they do not measure them again, except the budgets.

- **A claim says what its author wrote.** The tool checks that the claim of a box, an arrow or a figure is true of the files. It does not check that the layer a box is drawn in is the layer it belongs to, and it does not check that a line that is not in the file does not exist: an arrow that is not drawn says nothing. Both are written into every drawing as "not checked".
- **The order is the order of the file.** The tool does not look for an order of the boxes that makes fewer lines cross. An arrow between two layers leaves the bottom or the top of its box, bends in the gap between two rows and enters straight, and passes through a lane of free space in every row between; an arrow between two boxes of one layer runs as an arc over the row. The lines cross where the order that the author wrote makes them cross.
- **A drawing can be too large.** The canvas is at most 20,000 px wide and high. The largest that the limits allow, 20 layers of 10 boxes with 950 arrows, is drawn on a canvas of 1,496 x 2,624 px and 327,365 bytes, with no fault found by the reader of the tests. 200 boxes in one layer are too wide and are refused with `canvas-too-large`.
- **A label that finds no place is refused.** When the words "not checked" of an arrow find no free place on its line, every gap between two rows is made 24 px higher, up to three times, and then the run is refused with `label-no-room`. Among 3,000 random models of up to 6 layers, 6 boxes in a layer and 24 arrows, 2,999 were drawn at the first try, one needed the gaps raised, and none was refused with `label-no-room`; `tests/test_worked.py` holds a model that needs the gaps raised.
- **Text is set at 8 px a character.** The width of a text that was checked for overlap is 8 px for every character, and the file sets that length with `textLength`, so that a font that is narrower or wider than that is spaced to fit. I measured one viewer: in Chromium 156 on a Mac a character of the monospace fonts at 13 px is 7.83 px wide in Menlo and 7.80 px in Courier New and Monaco, and a text of 40 characters is 313 px long by itself and 320 px with the length that the file sets (the space between two glyphs grows by 0.17 px; the glyphs keep their size). I did not measure Safari, Firefox, a converter to PDF or PNG, or an editor such as Inkscape, so how they draw the file is not checked.
- **The dark scheme is a media query.** `auto` puts the dark colours under `@media (prefers-color-scheme:dark)`; a viewer that does not apply it to an SVG shows the light colours. The contrast of both schemes is computed for every pair, and I looked at both in one browser; I did not look at them in other viewers.
- **The text alternative was not tried with a screen reader.** The file has `role="img"`, a title and a description that lists the layers, the boxes, the arrows and the figures with their states.
- **Whatever code-facts and claims-ledger do not decide, the diagram does not decide.** A call that code-facts leaves open for a reason that could hide the callee makes an arrow of a call "not checked", never false; a class name bound by more than one class statement in one scope is listed once, so a box for it is "not checked"; a file that the Python that runs the tool cannot parse makes a count over it "not checked". The kind `flows` of claims-ledger is not accepted in a diagram file.
- **The code is only read.** The diagram shows the imports and calls that the syntax shows, and nothing that is decided when the code runs.
- **Budgets**, measured with `scripts/measure_budget.py` and then held by `tests/test_budget.py` at the limit of the last column. A limit of time is about ten times the measured time and not less than one second, the limit of memory is about four times the measured peak, and a limit of size is about one and a half times the measured size, so that a slower machine does not fail a correct tool and a change that makes it ten times slower does.

  | What | Python 3.10 | Python 3.13 | Limit in the test |
  | --- | --- | --- | --- |
  | Build of the made-up project of 8 boxes and 13 arrows, time | 5 ms | 5 ms | 1.00 s |
  | Same, size of the drawing | 12,509 bytes | 12,509 bytes | 19,000 bytes |
  | Largest diagram that the limits allow (20 layers, 200 boxes, 950 arrows), time | 0.07 s | 0.07 s | 2.00 s |
  | Same, size of the drawing | 327,365 bytes | 327,365 bytes | 500,000 bytes |
  | Same, size of the drawing for an arrow | 345 bytes | 345 bytes | 520 bytes |
  | Layout, checks and writing of 200 boxes and 950 arrows, without the ledger, time | 0.03 s | 0.03 s | 1.00 s |
  | The package asyncio of the standard library, time | 0.09 s | 0.13 s | 2.00 s |
  | Same, size of the drawing | 53,107 bytes | 56,127 bytes | 85,000 bytes |
  | Peak memory of the command for the largest diagram | 30 MB | 33 MB | 140 MB |

  Each time is that of a build in a new process, the least of three. The package `asyncio` has 31 boxes and 101 arrows under Python 3.13 (one box for each of its files that holds a definition and one arrow for each import between two of them) and 29 boxes and 93 arrows under Python 3.10, so the two columns are not the same drawing. The test reads the peak memory of the new process from the process itself: from `/proc/self/status` (`VmHWM`) on Linux, and from `getrusage` on a Mac.
- **Comparison with the interpreter.** `scripts/cross_check.py` draws every package of a library as a diagram, one box for each file that holds a definition and one arrow for each import between two of them, in the kind that claims-ledger verifies, builds it, and compares the arrows that were drawn, and the drawing itself as the reader of the tests finds it, with the imports that a resolver of its own works out from the syntax tree. I ran it on copies of the standard library and on two trees of my own work that are not published (counts only, no names), and every drawing agreed with the reference:

| Folder | Python | Packages | Files read | Boxes | Arrows | Differ |
| --- | --- | --- | --- | --- | --- | --- |
| standard library 3.11 | 3.10, 3.12 and 3.13 | 28 | 397 | 363 | 563 | 0 |
| standard library 3.14 | 3.10 | 33 | 406 | 360 | 470 | 0 |
| standard library 3.14 | 3.12 and 3.13 | 33 | 406 | 361 | 473 | 0 |
| first private tree | 3.10, 3.12 and 3.13 | 1 | 58 | 46 | 103 | 0 |
| second private tree | 3.10, 3.12 and 3.13 | 1 | 190 | 181 | 623 | 0 |

- I ran the tests on a Mac. The workflow runs them on Linux with Python 3.10, 3.12 and 3.13. I did not run them on Windows, and I did not measure a run over a network folder or on a slow disk.

## Data and credits

The projects and the diagram files in the tests are made up. The standard library files that the budgets and the cross check read are those of the Python that runs them. The tool reads code only through [claims-ledger](https://github.com/mohamedtalaat-gif/claims-ledger) and [code-facts](https://github.com/mohamedtalaat-gif/code-facts) (MIT licence).

## Licence

MIT, see `LICENSE`.
