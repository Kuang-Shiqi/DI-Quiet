$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$python = ".\.venv\Scripts\python.exe"
if (!(Test-Path $python)) { throw "Set up .venv as described in README.md" }
& $python -m PyInstaller --noconfirm --onedir --windowed --name DIQuiet --distpath dist --icon Source\quiet.ico --exclude-module PySide6 --exclude-module PyQt5 --hidden-import _cffi_backend --add-data "Source\ear2.npz;." --add-data "Source\quiet.ico;." --add-data ".venv\Lib\site-packages\tkinterdnd2\tkdnd\win-x64;tkinterdnd2\tkdnd\win-x64" --add-binary ".venv\Lib\site-packages\_sounddevice_data\portaudio-binaries\libportaudio64bit.dll;_sounddevice_data\portaudio-binaries" Source\app.py
if ($LASTEXITCODE) { throw "PyInstaller failed" }
& $python package.py
if ($LASTEXITCODE) { throw "Archive verification failed" }
