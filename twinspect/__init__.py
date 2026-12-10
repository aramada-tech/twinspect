"""Twinspect - compare two folders or two files, see what differs, copy across with undo.

The engine (this package) returns plain dicts; the window (server.py + web/) and the command line (cli.py) are thin.
Standard library only.
"""
from .version import FULL as __version__  # noqa: F401
