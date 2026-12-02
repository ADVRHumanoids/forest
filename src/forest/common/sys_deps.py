"""
Utilities for installing system-level and pip dependencies declared in recipes
via ``system_depends`` and ``pip_depends`` fields.

Supported package managers (``--pkg-manager`` CLI flag):
  apt    – Debian/Ubuntu  (default on Linux if not overridden)
  dnf    – Fedora / RHEL
  brew   – macOS Homebrew
  conda  – Anaconda/Miniconda
  pacman – Arch Linux
"""

from __future__ import annotations

import os
import shutil
import sys

from forest.common import proc_utils
from forest.common.eval_handler import EvalHandler

# Global override set by main.py when --pkg-manager is passed
pkg_manager_override: str | None = None


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _detect_pkg_manager() -> str:
    """Pick a sensible default based on what is available on PATH."""
    if pkg_manager_override is not None:
        return pkg_manager_override

    candidates = ['apt', 'dnf', 'pacman', 'brew', 'conda']
    for name in candidates:
        if shutil.which(name) is not None:
            return name

    return 'apt'  # last resort

def _system_check_installed_cmd(manager: str, packages: list[str]) -> list[str]:
    """Return the command list to check if *packages* are installed with *manager*."""
    cmds = {
        'apt':    ['dpkg', '-s'] + packages,
        'dnf':    ['rpm', '-q'] + packages,
        'pacman': ['pacman', '-Q'] + packages,
        'brew':   ['brew', 'list'] + packages,
        'conda':  ['conda', 'list'] + packages,
    }
    if manager not in cmds:
        raise ValueError(f"Unknown package manager '{manager}'. "
                         f"Supported: {', '.join(cmds)}")
    return cmds[manager]


def _system_install_cmd(manager: str, packages: list[str]) -> list[str]:
    """Return the command list to install *packages* with *manager*."""
    cmds = {
        'apt':    ['sudo', 'apt', 'install', '-y'] + packages,
        'dnf':    ['sudo', 'dnf', 'install', '-y'] + packages,
        'pacman': ['sudo', 'pacman', '-S', '--noconfirm'] + packages,
        'brew':   ['brew', 'install'] + packages,
        'conda':  ['conda', 'install', '-y'] + packages,
    }
    if manager not in cmds:
        raise ValueError(f"Unknown package manager '{manager}'. "
                         f"Supported: {', '.join(cmds)}")
    return cmds[manager]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def install_system_deps(packages: list[str], verbose: bool = False) -> bool:
    """Install *packages* using the system package manager."""
    if not packages:
        return True

    manager = _detect_pkg_manager()
    packages = [EvalHandler.instance().echo(pkg) for pkg in packages]  # expand env vars in package names
    
    # check if packages are already installed
    cmd = _system_check_installed_cmd(manager, packages)
    if proc_utils.call_process(args=cmd, verbose=verbose, print_on_error=False):
        return True
    
    print(f'[sys_deps] installing system packages via {manager}: {packages}')
    cmd = _system_install_cmd(manager, packages)
    print(f'[sys_deps] running {" ".join(cmd)} (this may take a while)')
    return proc_utils.call_process(args=cmd, verbose=verbose, print_on_error=True)


def install_pip_deps(packages: list[str], verbose: bool = False) -> bool:
    """Install *packages* via pip (uses the running interpreter)."""
    if not packages:
        return True

    cmd = ['python', '-m', 'pip', 'install'] + packages
    print(f'[sys_deps] running {" ".join(cmd)} (this may take a while)')
    return proc_utils.call_process(args=cmd, verbose=verbose)


# ---------------------------------------------------------------------------
# rosdep
# ---------------------------------------------------------------------------

_ROSDEP_DEFAULT_LIST = '/etc/ros/rosdep/sources.list.d/20-default.list'
_IGNORE_MARKERS = ('CATKIN_IGNORE', 'COLCON_IGNORE', 'AMENT_IGNORE')


def _rosdep_cache_dir() -> str:
    ros_home = os.environ.get('ROS_HOME', os.path.expanduser('~/.ros'))
    return os.path.join(ros_home, 'rosdep', 'sources.cache')


def check_rosdep_ready() -> str | None:
    """Return an error message if rosdep is missing, not initialised
    (``rosdep init``) or not updated (``rosdep update``); None if ready."""
    if shutil.which('rosdep') is None:
        return ('rosdep not found; install it (e.g. "sudo apt install python3-rosdep")')

    if not os.path.isfile(_ROSDEP_DEFAULT_LIST):
        return (f'rosdep is not initialised ({_ROSDEP_DEFAULT_LIST} missing); '
                'run "sudo rosdep init" first')

    cache = _rosdep_cache_dir()
    if not os.path.isdir(cache) or not os.listdir(cache):
        return f'rosdep database not found in {cache}; run "rosdep update" first'

    return None


def has_ros_packages(srcdir: str) -> bool:
    """True if *srcdir* contains a package.xml at any depth (nested packages
    included); directories with a *_IGNORE marker and .git are skipped."""
    for root, dirs, files in os.walk(srcdir):
        if any(m in files for m in _IGNORE_MARKERS):
            dirs[:] = []
            continue
        if 'package.xml' in files:
            return True
        dirs[:] = [d for d in dirs if d != '.git']
    return False


def install_rosdep_deps(srcdir: str, verbose: bool = False) -> bool:
    """Run ``rosdep install`` on all ROS packages found (recursively) in
    *srcdir*. Succeeds trivially if there are none."""
    if not has_ros_packages(srcdir):
        return True

    cmd = ['rosdep', 'install', '--from-paths', srcdir, '--ignore-src', '-y']
    distro = os.environ.get('ROS_DISTRO')
    if distro:
        cmd += ['--rosdistro', distro]

    print(f'[sys_deps] running {" ".join(cmd)} (this may take a while)')
    return proc_utils.call_process(args=cmd, verbose=verbose, print_on_error=True)
