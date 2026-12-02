import contextlib
import io
import sys
import tempfile
import unittest
from unittest.mock import patch

from forest import main


class GrowMultipleRecipesTests(unittest.TestCase):
    def _grow(self, recipes, failing):
        built = []

        def install(pkg, **kwargs):
            built.append(pkg)
            return pkg not in failing

        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as workspace, \
             patch.object(main, '_forest_dirs') as dirs, \
             patch.object(main.Cookbook, 'get_available_recipes', return_value=recipes), \
             patch.object(main.Cookbook, 'set_recipe_basedir'), \
             patch.object(main, 'check_ws_file', return_value=True), \
             patch.object(main, 'write_setup_file'), \
             patch.object(main, 'install_package', side_effect=install), \
             patch.object(main.sudo_refresh, 'SudoRefresher'), \
             patch.object(sys, 'argv', ['forest', 'grow', *recipes, '--pwd', 'test']), \
             contextlib.redirect_stderr(stderr), \
             contextlib.redirect_stdout(io.StringIO()):
            dirs.rootdir = dirs.buildroot = dirs.installdir = workspace
            dirs.srcroot = dirs.recipesdir = workspace
            with self.assertRaises(SystemExit) as cm:
                main.main()
        return cm.exception.code, built, stderr.getvalue()

    def test_failure_stops_remaining_recipes(self):
        code, built, err = self._grow(['a', 'b', 'c'], failing={'b'})
        self.assertEqual(code, 1)
        self.assertEqual(built, ['a', 'b'])
        self.assertIn('failed to build b', err)

    def test_all_recipes_built_on_success(self):
        code, built, _ = self._grow(['a', 'b', 'c'], failing=set())
        self.assertEqual(code, 0)
        self.assertEqual(built, ['a', 'b', 'c'])


if __name__ == '__main__':
    unittest.main()
