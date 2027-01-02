#!/bin/sh
# Shell callers share the same validation and repository resolution as Python.
set -eu
[ "$#" = 2 ] || exit 1
exec python3 "$(dirname "$0")/game_config.py" "$1" "$2"
