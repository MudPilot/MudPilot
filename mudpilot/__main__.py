import os
import sys

if "--overview" in sys.argv[1:]:
    # (0.8.201) the All characters window on its own: python -m mudpilot --overview
    from .overview import main
else:
    # (0.8.227.16) opened straight from source on a fresh install (no launcher to ask): where to keep characters —
    # asked before config works out its folders. Installs with data\ beside them never see this.
    from . import datahome
    _app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if not os.environ.get("MUDPILOT_LAUNCHER") and datahome.needs_choice(_app_dir):
        if datahome.ask_folder(_app_dir) is None:
            sys.exit(0)
    from .app import main

main()
