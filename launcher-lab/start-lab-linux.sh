#!/bin/sh
# Starts the LAB launcher on Linux / Steam Deck with the kit's own launcher program (its built-in Python, Tk and Pillow).
# Put launcher-lab in the kit folder (beside XI-Forever-Offline), close the usual launcher, then run this script.
cd "$(dirname "$0")/.." || exit 1
exec ./XI-Forever-Offline --run launcher-lab/launcher_gui.pyw
