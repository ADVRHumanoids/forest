import os
import tempfile
import unittest
from unittest.mock import patch

from forest.common import sys_deps


def _touch(*parts):
    path = os.path.join(*parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').close()


class HasRosPackagesTests(unittest.TestCase):
    def test_top_level(self):
        with tempfile.TemporaryDirectory() as d:
            _touch(d, 'package.xml')
            self.assertTrue(sys_deps.has_ros_packages(d))

    def test_nested(self):
        with tempfile.TemporaryDirectory() as d:
            _touch(d, 'a', 'b', 'pkg', 'package.xml')
            self.assertTrue(sys_deps.has_ros_packages(d))

    def test_none(self):
        with tempfile.TemporaryDirectory() as d:
            _touch(d, 'src', 'main.cpp')
            self.assertFalse(sys_deps.has_ros_packages(d))

    def test_ignored_and_git(self):
        with tempfile.TemporaryDirectory() as d:
            _touch(d, 'ign', 'COLCON_IGNORE')
            _touch(d, 'ign', 'sub', 'package.xml')
            _touch(d, '.git', 'package.xml')
            self.assertFalse(sys_deps.has_ros_packages(d))


class CheckReadyTests(unittest.TestCase):
    def test_missing_binary(self):
        with patch('shutil.which', return_value=None):
            self.assertIn('not found', sys_deps.check_rosdep_ready())

    def test_not_initialised(self):
        with patch('shutil.which', return_value='/usr/bin/rosdep'), \
             patch.object(sys_deps, '_ROSDEP_DEFAULT_LIST', '/nonexistent/20-default.list'):
            self.assertIn('rosdep init', sys_deps.check_rosdep_ready())

    def test_not_updated(self):
        with tempfile.TemporaryDirectory() as d:
            lst = os.path.join(d, '20-default.list')
            open(lst, 'w').close()
            with patch('shutil.which', return_value='/usr/bin/rosdep'), \
                 patch.object(sys_deps, '_ROSDEP_DEFAULT_LIST', lst), \
                 patch.dict(os.environ, {'ROS_HOME': d}):
                self.assertIn('rosdep update', sys_deps.check_rosdep_ready())

    def test_ready(self):
        with tempfile.TemporaryDirectory() as d:
            lst = os.path.join(d, '20-default.list')
            open(lst, 'w').close()
            _touch(d, 'rosdep', 'sources.cache', 'index')
            with patch('shutil.which', return_value='/usr/bin/rosdep'), \
                 patch.object(sys_deps, '_ROSDEP_DEFAULT_LIST', lst), \
                 patch.dict(os.environ, {'ROS_HOME': d}):
                self.assertIsNone(sys_deps.check_rosdep_ready())


class InstallRosdepTests(unittest.TestCase):
    def test_command(self):
        with tempfile.TemporaryDirectory() as d, \
             patch.dict(os.environ, {'ROS_DISTRO': 'noetic'}), \
             patch.object(sys_deps.proc_utils, 'call_process', return_value=True) as cp:
            _touch(d, 'x', 'package.xml')
            self.assertTrue(sys_deps.install_rosdep_deps(d))
            args = cp.call_args.kwargs['args']
            self.assertEqual(args[:2], ['rosdep', 'install'])
            self.assertIn(d, args)
            self.assertEqual(args[-2:], ['--rosdistro', 'noetic'])

    def test_skip_without_packages(self):
        with tempfile.TemporaryDirectory() as d, \
             patch.object(sys_deps.proc_utils, 'call_process') as cp:
            self.assertTrue(sys_deps.install_rosdep_deps(d))
            cp.assert_not_called()


if __name__ == '__main__':
    unittest.main()
