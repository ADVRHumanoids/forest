import unittest
from types import SimpleNamespace
from unittest.mock import mock_open, patch

from forest.common.eval_handler import EvalHandler
from forest.common.package import Package


class GitTagTests(unittest.TestCase):
    @patch.object(EvalHandler, '_instance', None)
    @patch.object(EvalHandler, 'Locals', SimpleNamespace)
    @patch.object(EvalHandler, 'echo', str)
    def test_numeric_refs_preserve_their_spelling(self):
        recipe = """\
clone:
  type: git
  server: github.com
  repository: example/project.git
  tag: 20.10
  tag_if:
    stable: 0012
  recursive: false
"""
        for modes, expected in [(set(), '20.10'), ({'stable'}, '0012')]:
            with self.subTest(modes=modes), patch.object(EvalHandler, 'modes', modes), \
                    patch('forest.common.package.open', mock_open(read_data=recipe)):
                fetcher = Package.from_file('project.yaml').fetcher
                self.assertEqual(fetcher.tag, expected)
                self.assertIs(fetcher.recursive, False)


if __name__ == '__main__':
    unittest.main()
