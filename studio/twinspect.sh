#!/bin/sh
# Twinspect - open the window, or: ./twinspect.sh LEFT RIGHT ; ./twinspect.sh compare L R
cd "$(dirname "$0")/../mcp-servers/twinspect" && exec python3 -m twinspect "$@"
