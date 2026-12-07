"""Entry point for running from source and for the Nuitka build.

Kept apart from the package name on purpose: on a case-insensitive file system a root
file named like the package collides with it (Gelkansoft lesson, PasteGuard).
"""
import sys

from webproof.main import main

if __name__ == "__main__":
    sys.exit(main())
