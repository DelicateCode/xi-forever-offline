"""Tests for the macOS 15 build-only compatibility edit."""
import unittest

import prepare_server as compat


class ParserTests(unittest.TestCase):
    def test_only_double_is_adapted(self):
        integer = compat.BEFORE.replace("0.0", "0")
        source = compat.HEADER + integer + compat.BEFORE
        result = compat.adapt(source)
        self.assertIn(integer, result)
        self.assertEqual(result.count("fast_float::from_chars"), 1)
        self.assertIn("#include <fast_float/fast_float.h>", result)
        self.assertIn("val = 0.0;", result)
        self.assertEqual(compat.adapt(result), result)

    def test_no_matching_api_is_unchanged(self):
        self.assertEqual(compat.adapt("new implementation"), "new implementation")

    def test_unrecognized_or_duplicate_parser_stops(self):
        for source in (compat.HEADER + compat.BEFORE.replace("val", "value"),
                       compat.BEFORE, compat.HEADER + 2 * compat.BEFORE):
            with self.assertRaises(ValueError):
                compat.adapt(source)
