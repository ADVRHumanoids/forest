import sys
import unittest
from unittest.mock import patch

from forest.common import proc_utils


class CallProcessTests(unittest.TestCase):
    def test_large_output_does_not_deadlock(self):
        # more than the pipe buffer (64KB) written before exiting
        cmd = [sys.executable, '-c', 'print("x" * 1000000)']
        with patch.object(proc_utils, 'call_process_verbose', False):
            self.assertTrue(proc_utils.call_process(cmd, timeout=20))

    def test_large_output_failure(self):
        cmd = [sys.executable, '-c', 'print("x" * 1000000); raise SystemExit(3)']
        with patch.object(proc_utils, 'call_process_verbose', False), \
             patch.object(proc_utils.print_utils, 'log_file'):
            self.assertFalse(proc_utils.call_process(cmd, timeout=20, print_on_error=False))


if __name__ == '__main__':
    unittest.main()
