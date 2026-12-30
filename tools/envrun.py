"""Run a command with temp folders and compiler caches on F: (C: is nearly full). Used under heavy.py, whose own lock
folder must stay in the normal temp folder, so the change is made here, for the child only."""
import os
import subprocess
import sys

for k in ("TMP", "TEMP", "TMPDIR"):
    os.environ[k] = r"F:\mpc-tmp\sliderz"
os.environ["ZIG_LOCAL_CACHE_DIR"] = r"F:\mpc-tmp\sliderz\zig-local"
os.environ["ZIG_GLOBAL_CACHE_DIR"] = r"F:\mpc-tmp\zig-global"
os.environ["PYTHONUTF8"] = "1"
for d in (os.environ["TMP"], os.environ["ZIG_LOCAL_CACHE_DIR"], os.environ["ZIG_GLOBAL_CACHE_DIR"]):
    os.makedirs(d, exist_ok=True)
sys.exit(subprocess.call(sys.argv[1:]))
