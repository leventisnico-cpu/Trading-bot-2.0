"""Run with `python apps/throughline` or `python throughline.pyz`."""
import sys

if sys.version_info < (3, 10):
    sys.exit("Throughline needs Python 3.10 or newer. Get it from https://www.python.org/downloads/")

from throughline.cli import main

if __name__ == "__main__":
    sys.exit(main())
