"""
Module entry point for the FIPE crawler.

This allows the package to be executed as a module using:
    python -m fipe

It simply imports and runs the main function from main.py.
"""

from .main import main

if __name__ == '__main__':
    import sys
    sys.exit(main())