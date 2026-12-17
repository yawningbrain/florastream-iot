"""Make the firmware modules importable on regular Python.

tests/stubs provides a minimal fake of MicroPython's `machine` module.
"""

import os
import sys

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "firmware"))
sys.path.insert(0, os.path.join(HERE, "stubs"))
