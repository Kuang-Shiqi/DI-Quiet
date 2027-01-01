"""Package the Live effects and Windows runtime from the repository root."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

parser = argparse.ArgumentParser()
parser.add_argument("--runtime", type=Path, default=Path("dist/DIQuiet"))
runtime = parser.parse_args().runtime
if not (runtime / "DIQuiet.exe").is_file():
    parser.error("Build Studio first")

def tree(root):
    for path in sorted(root.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if "portaudio-binaries" in path.parts and path.name != "libportaudio64bit.dll":
            continue
        if path.suffix.lower() in ".wav .flac .mp3 .ogg .aif .aiff .rpp .ini .log .rpp-bak .reapeaks .env .bundle".split():
            raise ValueError(path)
        yield path

for full in (False, True):
    output = Path("DI-Quiet-Windows-x64.zip" if full else "DI-Quiet-Live.zip")
    files = [Path("LICENSE"), Path("START HERE.txt"), *tree(Path("Live"))]
    if full:
        files.extend(map(Path, ("README.md", "AGENT-README.md", "build.ps1", "package.py",
                                "requirements.txt", "test_engine.py", "test_training.py", ".gitignore")))
        for folder in ("Source", "Training", "REAPER", "docs", "Notices"):
            files.extend(tree(Path(folder)))
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=4) as archive:
        for path in files:
            archive.write(path, "DI Quiet/" + path.as_posix())
        if full:
            for path in tree(runtime):
                archive.write(path, "DI Quiet/DIQuiet/" + path.relative_to(runtime).as_posix())
    with ZipFile(output) as archive:
        archive.getinfo("DI Quiet/Live/DIQuietBalanced03.jsfx")
        if full:
            archive.getinfo("DI Quiet/DIQuiet/DIQuiet.exe")
        if archive.testzip() is not None:
            raise ValueError(output)
        print(output, len(archive.namelist()), output.stat().st_size)
