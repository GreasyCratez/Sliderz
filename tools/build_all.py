"""Builds and checks everything: python tools/build_all.py [--skin-only]

contract -> bank -> native build -> skin -> logo check -> tile and icon -> full SDK build (arm32 + arm64, validator) ->
host_sim, preset report, UI previews -> probe (parts side by side, two at a time). Levels are in tools/bank_levels.json
(python tools/bank.py --level re-measures them). The plates, caps and cords are baked separately and kept:
python tools/panel_paint.py, then blender -b -P tools/render_plates.py -- --all.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sdk = Path(os.environ.get("MPC_SDK", root.parents[1])).resolve()
hand = Path(os.environ.get("GC_HANDBOOK", sdk / "plugins/GreasyCratez-Handbook"))
py = sys.executable
os.environ.setdefault("ZIG_GLOBAL_CACHE_DIR", str(sdk / ".sdk-tools" / "zig-cache"))
os.environ.setdefault("ZIG_LOCAL_CACHE_DIR", str(root / "build" / "zig-cache"))
os.environ.setdefault("PYTHONIOENCODING", "utf-8")


def run(*args, log=None, check=True):
    r = subprocess.run([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode(errors="replace")
    print("> " + " ".join(Path(str(a)).name for a in args) + "\n" + out, flush=True)
    if log:
        Path("build/" + log).write_text(out, encoding="utf-8")
    if check:
        r.check_returncode()
    return out


def main():
    ext = ".exe" if os.name == "nt" else ""
    dll = "build/native/sliderz." + ("dll" if ext else "dylib" if sys.platform == "darwin" else "so")
    Path("build").mkdir(exist_ok=True)
    run(py, "tools/panel.py")
    run(py, "tools/bank.py")
    shutil.rmtree("skins", ignore_errors=True)
    run(py, sdk / "tools/build.py", root, "--target", "native", log="native.log")
    run(py, "tools/make_skin.py", "build/params.json", "skins", "--preview", "docs/skin-preview", log="skin.log")
    if (hand / "tools/logo_check.py").exists():
        run(py, hand / "tools/logo_check.py", root)
    run(py, sdk / "tools/make_tile.py", root, "--background", "build/tile_art.png", "--font", "tools/fonts/TitilliumWeb-Black.ttf", "--dim", "0",
        "--blur", "0", "--accent", "#e8862c", "--preview", "build/grid.png")
    run(py, sdk / "tools/build.py", root, log="sdk.log")
    if "--skin-only" in sys.argv:
        run(py, sdk / "tools/preview_ui.py", root, log="preview.log")
        return
    run(sdk / ".sdk-tools" / ("host_sim" + ext), dll, "test", "--wav", "build/test.wav", log="host.log")
    report = sdk / ".sdk-tools" / ("preset_report_check" + ext)
    if report.exists():
        run(report, dll, log="preset.log")
    else:
        print("preset_report_check is not built")
    run(py, sdk / "tools/preview_ui.py", root, log="preview.log")
    run(py, "tools/probe.py", log="probe.log", check=False)      # alone: it also measures the processor cost
    Path("docs/screenshots").mkdir(parents=True, exist_ok=True)
    shutil.copy("docs/skin-preview/1-SLIDERZ-big.png", "docs/screenshots/sliderz.png")
    shutil.copy("docs/skin-preview/1-SLIDERZ-small.png", "docs/screenshots/sliderz-small.png")
    print("Sliderz: build and checks done.")


if __name__ == "__main__":
    main()
