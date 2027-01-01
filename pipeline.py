#!/usr/bin/env python3
"""Backwards-compatible shim: the implementation lives in the asset_gen package.

Use `asset-gen` after installing the package, or keep running this file from
a checkout — it adds src/ to the path when the package is not installed.
"""
import sys
from pathlib import Path

try:
    import asset_gen.cli  # noqa: F401
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    import asset_gen.cli  # noqa: F401

from asset_gen.cli import *  # noqa: F401,F403
from asset_gen.cli import main

if __name__ == "__main__":
    sys.exit(main())
