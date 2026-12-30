"""The probe in a checked build (bounds and undefined behaviour trap, stack protector, unsigned char as on ARM):
python tools/sanitize.py. Every part but the processor cost."""
import subprocess
import sys

import probe

exe = probe.root / "build" / "probe_checked.exe"
subprocess.run(probe.find_zig() + ["c++", "-std=c++17", "-O1", "-g", "-fsanitize=undefined", "-fstack-protector-all", "-funsigned-char",
                                   "-D_USE_MATH_DEFINES", "-w", "-I" + str(probe.sdk / "framework"), "-o", str(exe),
                                   str(probe.root / "tests/probe.cpp")], check=True)
n = int(subprocess.run([str(exe), "--parts"], capture_output=True, text=True).stdout)
res = probe.spread(exe, [["--part", i + 1] for i in range(n - 1)])
for i, (code, text) in enumerate(res):
    bad = [l for l in text.splitlines() if l.startswith("FAIL")]
    print("part %2d exit %d, %d PASS, %d FAIL" % (i + 1, code, sum(l.startswith("PASS") for l in text.splitlines()), len(bad)))
    for l in bad:
        print("    " + l)
    if code not in (0, 1):
        print(text[-2000:])
sys.exit(1 if any(c for c, _ in res) else 0)
