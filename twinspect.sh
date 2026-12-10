#!/bin/sh
# Twinspect - open the window, or: ./twinspect.sh LEFT RIGHT ; ./twinspect.sh compare L R
cd "$(dirname "$0")" && exec python3 -m twinspect "$@"
