"""Entry point of the packed Twinspect.exe (PyInstaller). The folder dialog runs as `Twinspect.exe -c <code>`."""
import multiprocessing
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp-servers", "twinspect"))

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from twinspect.cli import main
    sys.exit(main())
