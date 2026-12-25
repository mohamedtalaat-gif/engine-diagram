"""The budgets of time, size and memory. The numbers were measured with scripts/measure_budget.py on the machine that I work on (a Mac with Python 3.10,
3.12 and 3.13) and are stored in tests/reference/measured.json; the limits here are about ten times the time (and not less than one second), half again
the size and about four times the memory, so that a slow runner does not fail a correct tool and a change that makes it ten times slower or its drawing half
again as large does. MIT licence."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import measure_budget as mb  # noqa: E402

LIMITS = {
    'toy_seconds': 1.0, 'demo_seconds': 1.0, 'demo_bytes': 19000, 'largest_seconds': 2.0, 'largest_bytes': 500000, 'largest_bytes_per_arrow': 520,
    'layout_seconds': 1.0, 'package_seconds': 2.0, 'package_bytes': 85000, 'memory_bytes': 140e6,
}


def measured():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'measured.json')) as f:
        return json.load(f)


class Budget(unittest.TestCase):
    def test_the_small_diagrams_are_built_within_the_time_and_the_size(self):
        r = mb.made_up('toy')
        self.assertEqual((r['boxes'], r['arrows'], r['verdict']), (6, 11, 'verified'))
        self.assertLess(r['seconds'], LIMITS['toy_seconds'])
        r = mb.made_up('demo')
        self.assertEqual((r['boxes'], r['arrows'], r['verdict']), (8, 13, 'verified'))
        self.assertLess(r['seconds'], LIMITS['demo_seconds'])
        self.assertLess(r['bytes'], LIMITS['demo_bytes'])

    def test_the_largest_diagram_that_the_limits_allow_is_built_within_the_time_and_the_size(self):
        r = mb.largest()
        self.assertEqual((r['boxes'], r['arrows'], r['claims'], r['verdict'], r['problems']), (200, 950, 1150, 'verified', 0))
        self.assertLess(r['seconds'], LIMITS['largest_seconds'])
        self.assertLess(r['bytes'], LIMITS['largest_bytes'])
        self.assertLess(r['bytes_per_arrow'], LIMITS['largest_bytes_per_arrow'])
        self.assertLessEqual(max(r['width'], r['height']), 20000)

    def test_the_layout_the_checks_and_the_writing_of_two_hundred_boxes_and_a_thousand_arrows(self):
        r = mb.layout_only()
        self.assertEqual((r['boxes'], r['arrows']), (200, 950))
        self.assertLess(r['seconds'], LIMITS['layout_seconds'])

    def test_a_package_of_the_library_of_the_interpreter_is_built_within_the_time_and_the_size(self):
        r = mb.biggest_package()
        self.assertGreaterEqual(r['boxes'], 25)
        self.assertGreaterEqual(r['arrows'], 80)
        self.assertEqual(r['verdict'], 'verified')
        self.assertLess(r['seconds'], LIMITS['package_seconds'])
        self.assertLess(r['bytes'], LIMITS['package_bytes'])

    def test_the_command_that_builds_the_largest_diagram_stays_within_the_memory(self):
        self.assertLess(mb.peak_memory_bytes(), LIMITS['memory_bytes'])


class Stored(unittest.TestCase):
    def test_the_stored_numbers_are_inside_the_limits_that_are_tested(self):
        b = measured()['budget']
        for key, limit in LIMITS.items():
            for version, value in b[key].items():
                self.assertLess(value, limit, (key, version))

    def test_the_limits_are_not_far_above_the_numbers_so_that_they_would_catch_a_change(self):
        b = measured()['budget']
        for key in ('demo_bytes', 'largest_bytes', 'package_bytes', 'largest_bytes_per_arrow'):
            worst = max(b[key].values())
            self.assertLess(LIMITS[key] / worst, 2.0, key)
        self.assertLess(LIMITS['memory_bytes'] / max(b['memory_bytes'].values()), 6.0)

    def test_the_numbers_were_measured_for_three_versions_of_python(self):
        for key, by_version in measured()['budget'].items():
            self.assertEqual(sorted(by_version), ['3.10', '3.12', '3.13'], key)

    def test_the_measured_text_width_of_the_fonts_is_below_the_width_that_is_drawn(self):
        f = measured()['fonts']
        for name, advance in f['advance_px_per_character'].items():
            self.assertLessEqual(advance, f['drawn_px_per_character'], name)
            self.assertGreater(advance, 7.0, name)


if __name__ == '__main__':
    unittest.main()
