#!/usr/bin/env python3
"""Tests for the glob to regular expression conversion function."""

import re
import unittest

from dfvfs.lib import glob2regex

from tests import test_lib


class Glob2RegexTest(test_lib.BaseTestCase):
    """Tests for the glob to regular expression conversion function."""

    _TEST_CASES = [
        ("plain.txt", ["plain.txt"], ["plain.txt\n", "xplain.txt", "plain.txtx"]),
        ("*.txt", ["plain.txt", ".txt", "a/b.txt"], ["plain.txtx"]),
        ("plain?.txt", ["plain1.txt", "plainA.txt"], ["plain.txt", "plain12.txt"]),
        ("plain[?].txt", ["plain?.txt"], ["plain1.txt"]),
        ("plai[nN].txt", ["plain.txt", "plaiN.txt"], ["plaiX.txt"]),
        ("plai[!nN].txt", ["plaiX.txt"], ["plain.txt", "plaiN.txt"]),
        ("plai[nN.txt", ["plai[nN.txt"], ["plain.txt"]),
        ("plain.(jpg|txt)", ["plain.(jpg|txt)"], ["plain.jpg", "plain.txt"]),
        (".^$*+?{}\\[]|()", [".^$*+?{}\\[]|()", ".^$abc+?{}\\[]|()"], ["x"]),
        ("plai[^nN].txt", ["plai^.txt", "plain.txt"], ["plaiX.txt"]),
        ("!%&`~:", ["!%&`~:"], ["!%&`~"]),
        ("[.^$*+?{}\\|()]", [".", "\\", "|", "("], ["a"]),
        ("[\\]]", ["\\]"], ["\\", "]", "a"]),
        ("[]]", ["]"], ["a"]),
        ("a****b", ["ab", "axxxb"], ["ac"]),
        ("[a--b]", ["b"], ["a", "-", "c"]),
        ("[a&&b]", ["a", "&", "b"], ["c"]),
        ("foo\\/bar", ["foo\\/bar"], ["foo/bar"]),
    ]

    def testGlob2Regex(self):
        """Tests the Glob2Regex function."""
        for glob_pattern, matches, non_matches in self._TEST_CASES:
            regex = glob2regex.Glob2Regex(glob_pattern)
            compiled = re.compile(regex, flags=re.DOTALL | re.UNICODE)
            for candidate in matches:
                self.assertIsNotNone(
                    compiled.fullmatch(candidate),
                    f"Expected glob {glob_pattern!r} ({regex!r}) to match "
                    f"{candidate!r}",
                )
            for candidate in non_matches:
                self.assertIsNone(
                    compiled.fullmatch(candidate),
                    f"Expected glob {glob_pattern!r} ({regex!r}) not to match "
                    f"{candidate!r}",
                )

        with self.assertRaises(ValueError):
            glob2regex.Glob2Regex(None)


if __name__ == "__main__":
    unittest.main()
