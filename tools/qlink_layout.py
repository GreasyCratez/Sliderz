"""The shared layout check with the touch switches named as what they are: python tools/qlink_layout.py"""
import subprocess
import sys
from pathlib import Path

import panel

root = Path(__file__).resolve().parents[1]
args = []
for i, p in enumerate(panel.params):
    if p[6] in ("choice", "bool") and not p[0].startswith("c_") and p[0] not in ("psrc", "tap"):
        args += ["--allow", "%d:touch switch, not on a knob by design" % i]
sys.exit(subprocess.call([sys.executable, str(root.parents[1] / "briefs/rack-wave/qlink_check.py"), str(root), "--layout"] + args))
