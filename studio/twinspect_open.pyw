"""Starts Twinspect's command line from anywhere - git (difftool / mergetool) and the Explorer menu run this file.
Any arguments go to `twinspect` as they are: difftool A B, merge BASE LOCAL REMOTE -o MERGED, pick PATH."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mcp-servers", "twinspect"))
from twinspect.cli import main  # noqa: E402

sys.exit(main(sys.argv[1:]))
