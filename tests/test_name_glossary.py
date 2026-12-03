"""Name substitution: a known longer name must block a shorter prefix.

Run from the repository root:

    python -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from name_glossary import (compile_longer_name_pattern, compile_name_source_pattern,
                           substitute_names)


class LongerNameBoundaryTest(unittest.TestCase):

    def setUp(self):
        self.names = {"苏晚": "Tô Vãn"}
        self.pattern = compile_name_source_pattern(self.names)

    def test_known_longer_name_blocks_the_short_prefix(self):
        longer = compile_longer_name_pattern(self.names, {"苏晚情", "苏晚晴"})
        self.assertEqual(substitute_names("苏晚情说道", self.names, self.pattern, longer),
                         "苏晚情说道")

    def test_short_name_before_a_verb_still_substitutes(self):
        longer = compile_longer_name_pattern(self.names, {"苏晚情"})
        self.assertEqual(substitute_names("苏晚说道", self.names, self.pattern, longer),
                         " Tô Vãn 说道")

    def test_without_a_longer_pattern_the_old_behaviour_stays(self):
        self.assertEqual(substitute_names("苏晚情说道", self.names, self.pattern),
                         " Tô Vãn 情说道")

    def test_names_already_in_cfg_are_not_extra(self):
        self.assertIsNone(compile_longer_name_pattern(self.names, {"苏晚"}))

    def test_no_extra_names_gives_no_pattern(self):
        self.assertIsNone(compile_longer_name_pattern(self.names, set()))


if __name__ == "__main__":
    unittest.main()
