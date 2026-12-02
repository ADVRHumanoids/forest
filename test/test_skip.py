import io
import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from forest.common import install
from forest.common.dependency import Dependency


class SkipTests(unittest.TestCase):
    """--skip and --skip-rebuild on dependencies of a package."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.buildroot = os.path.join(self.tmp.name, 'build')
        os.makedirs(self.buildroot)
        install._build_cache.clear()
        self.addCleanup(install._build_cache.clear)
        log = patch('forest.common.print_utils.log_file', new_callable=io.StringIO)
        log.start()
        self.addCleanup(log.stop)

    def _run(self, built_dirs=(), installed=(), **kwargs):
        """Install 'top' (depends on dep) and return names of packages fetched."""
        for name in built_dirs:
            os.makedirs(os.path.join(self.buildroot, name))
        fetched = []

        def from_name(name):
            pkg = Mock()
            pkg.name = name
            pkg.depends = [Dependency('dep')] if name == 'top' else []
            pkg.system_depends = pkg.pip_depends = None
            pkg.fetcher.fetch.side_effect = lambda d, n=name: fetched.append(n) or True
            pkg.builder.build.return_value = True
            return pkg

        with patch.object(install.package.Package, 'from_name', side_effect=from_name), \
             patch.object(install.CmakeTools, 'find_package',
                          side_effect=lambda n, **kw: n in installed), \
             patch('builtins.print'):
            ok = install.install_package('top', self.tmp.name, self.buildroot,
                                         self.tmp.name, 'Release', 1, **kwargs)
        self.assertTrue(ok)
        return fetched

    def test_default_builds_existing_dep(self):
        self.assertEqual(self._run(built_dirs=['dep']), ['dep', 'top'])

    def test_skip_ignores_dep_even_if_missing(self):
        self.assertEqual(self._run(skip={'dep'}), ['top'])

    def test_skip_ignores_dep_with_build_dir(self):
        self.assertEqual(self._run(built_dirs=['dep'], skip={'dep'}), ['top'])

    def test_skip_rebuild_does_not_rebuild_built_dep(self):
        self.assertEqual(self._run(built_dirs=['dep'], skip_rebuild={'dep'}), ['top'])

    def test_skip_rebuild_builds_missing_dep(self):
        self.assertEqual(self._run(skip_rebuild={'dep'}), ['dep', 'top'])

    def test_skip_rebuild_unlisted_dep_still_rebuilt(self):
        self.assertEqual(self._run(built_dirs=['dep'], skip_rebuild={'other'}),
                         ['dep', 'top'])

    def test_skip_rebuild_all_does_not_rebuild_built_dep(self):
        self.assertEqual(self._run(built_dirs=['dep'], skip_rebuild=True), ['top'])

    def test_skip_rebuild_all_builds_missing_dep(self):
        self.assertEqual(self._run(skip_rebuild=True), ['dep', 'top'])

    def test_skip_never_applies_to_requested_package(self):
        self.assertEqual(self._run(skip={'top'}, skip_rebuild={'top'}), ['dep', 'top'])


if __name__ == '__main__':
    unittest.main()
