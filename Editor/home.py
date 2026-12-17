"""Where the user's own things live: settings, projects, game files and builds.

Run from the source that is the DevKit folder; as the .exe it is the folder the .exe is in.
"""
import sys
from pathlib import Path

HOME = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
