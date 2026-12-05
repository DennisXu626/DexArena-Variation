"""Backward-compatible rectangular desktop entry point."""
import sys
from tools.variation.cabinet_pouring.__main__ import main

if __name__ == "__main__":
    main(["rectangular", *sys.argv[1:]])
