#!/bin/zsh
# One gentle PS tap from the rest pose (see tap.py for the sequence and rest rules).
# Usage: ./tap.sh [--depth N] [--snap photo.png]
cd "${0:A:h}"
.venv/bin/python3 tap.py "$@"
