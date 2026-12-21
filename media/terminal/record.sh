#!/bin/bash
# Records media/terminal/demo.cast from real runs. See README.md in this folder.
type_cmd() { printf '\033[1;32m$\033[0m '; for ((i=0;i<${#1};i++)); do printf '%s' "${1:i:1}"; sleep 0.04; done; sleep 0.4; printf '\n'; }
cd "$(dirname "$0")/../.."
type_cmd "python3 -B examples/rounding.py"
python3 -B examples/rounding.py
sleep 3; echo
type_cmd "python3 examples/comparison/demo.py"
python3 examples/comparison/demo.py
sleep 4
