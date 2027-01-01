# DI Quiet

Guitar and bass pickup noise reduction for REAPER and recorded WAVs. Start with **Live** to monitor while playing. Use **Studio** to clean up a take after recording. Both run locally.

[Download for Windows x64](https://github.com/Kuang-Shiqi/DI-Quiet/releases/latest/download/DI-Quiet-Windows-x64.zip) · [Live JSFX only](https://github.com/Kuang-Shiqi/DI-Quiet/releases/latest/download/DI-Quiet-Live.zip) · [English / 中文 quick start](START%20HERE.txt) · [Agent handover](AGENT-README.md)

| | Live Balanced 0.3 | Studio 4 beta |
|---|---|---|
| Where it runs | REAPER track FX | Standalone Windows x64 app |
| Best for | Playing and tracking a mono instrument | Reviewing and cleaning recorded DI |
| Noise sample | Learn one second with strings muted | Select 0.25 to 1 second on the waveform |
| Output | 160 samples of added processing delay | A new 32-bit float WAV at the original rate and length |
| Requirements | REAPER with JSFX | Extract the full Windows ZIP. No Python installation required |

![Studio showing a cleaned synthetic test signal and the region used for the noise profile](docs/studio.png)

## Play through Live

1. In REAPER, open **Options → Show REAPER resource path**. Copy [DIQuietBalanced03.jsfx](Live/DIQuietBalanced03.jsfx) into the **Effects** folder. Refresh the FX browser.
2. Add **DI Quiet Balanced 0.3** as a normal track effect before the amp. Use a mono instrument input and record dry. This effect reads the left input and sends mono to both outputs.
3. With monitoring active, keep the guitar volume at playing level and mute the strings. Set **Capture → Learn 1 second**. Wait for **Profile active**. Repeat after changing the pickup, gain, mains setting or sample rate.
4. Compare **Clean**, **Dry** and **Removed** at low volume. Bypass any downstream gate when checking the difference. Without a valid profile, Clean equals Dry and Removed is silent.

The plugin reports 160 samples, about 3.63 ms at 44.1 kHz or 3.33 ms at 48 kHz. Interface buffers and other FX add delay. Use a real monitoring test to assess dropouts. The [experimental variants](Live/Experimental) trade off latency and detail.

## Process a recording in Studio

Extract the ZIP and open **DIQuiet/DIQuiet.exe**. Keep the adjacent runtime folder intact. This is an unsigned beta.

1. Drop one or more WAVs onto the window. Play the orange area with **Hear profile**. Select a new area if you hear a note, a pick attack or digital silence.
2. Choose **Auto**, **50 Hz** or **60 Hz**, then **Process audio** or **Process queue**.
3. Switch between Original, Clean and Removed. Drag the green output area back into your DAW. Originals remain in place. Keep the new file alongside any project that references it.

![Studio before processing with the first second selected on a synthetic input](docs/profile.png)

Studio accepts 1 second to 10 minutes of mono PCM or float WAV at 44.1, 48, 88.2 or 96 kHz. Analysis runs at 44.1 kHz. Short profiles and weak hum tracking use spectral fallback. Verify the result on soft playing and long notes. Auto can select a quiet note by mistake.

### Optional REAPER action

Load [Process selected DI](REAPER/DI%20Quiet%20-%20Process%20selected%20DI.lua) from the **extracted Windows package** via **Actions → Show action list → New action → Load ReaScript**. Select one plain mono WAV item and run the action. After processing, add a take or a muted track. Press **T** to cycle takes. Bypass Live when comparing processed takes to avoid double processing.

## Build and test

Use 64-bit Windows, Python 3.12 and Tk 8.6. Run in PowerShell from the repository root.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe test_engine.py
.\.venv\Scripts\python.exe test_training.py
.\build.ps1
~~~

The build produces the standalone app and two ZIPs. See [Training](Training/README.md) to train on your own recordings. Only synthetic test signals are needed for the automated tests. This repository contains no session audio.

## Project status and license

This is an experimental release. The [handover](AGENT-README.md) describes the listening tests, known limitations and remaining field tests. Reports with sample rate, mains setting, pickup type, buffer size and a description of the artifact are welcome. Only share audio you have permission to publish.

DI Quiet code and included model weights are available under the [MIT License](LICENSE). Bundled dependencies retain their own [notices](Notices).
