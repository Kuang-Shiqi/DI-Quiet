# DI Quiet developer handover

See [setup and tests](README.md) and [model training](Training/README.md). Run test_engine.py and test_training.py before packaging. Use only synthetic or consented fixtures. Keep recordings, paths, bridge jobs and private training sets out of releases.

## Signal path

- Live/DIQuietBalanced03.jsfx is the self-contained REAPER baseline. It analyzes 256 samples, uses a causal embedded model and reports 160 samples of delay. Compare Experimental/Fast (128) and Quality (256) on the same input. Verify delay compensation after changing windowing. Check dry alignment, profile capture and the Removed difference with gates bypassed. Missing profile means pass-through. Left input feeds both outputs.
- Source/app.py handles the Studio queue, playback, drag and drop and linked REAPER jobs. Source/engine.py and ear2.npz perform offline cleanup at 44.1 kHz. Preserve original rate, sample count and source WAV. Weak phase lock or short profiles trigger spectral fallback. Sustain only affects the tail gate when active. A real 48 kHz bass recording exposed an earlier weak-lock pass-through bug. Check that Removed contains interference and that Clean differs from Dry when a real noise profile is present.
- Keep REAPER beside DIQuiet in the extracted Windows bundle. The Lua action passes paths through temporary job files. It checks identity, rate and duration and processes the whole source. Test a trimmed item, take selection, muted-track insertion and undo in a disposable project. Check that no track FX are printed.

## Listening baseline

One listener compared controlled DI mixtures and a driven approximation. Earlier Live builds crackled. Fast reduced the crackle but left some, and Quality could leave a steady buzz. Studio was preferred on the note and riff comparisons. Balanced was playable on notes. Riff results varied, though one later comparison sounded close to the original. Keep Balanced as the live benchmark. These are development observations on limited material.

An older Studio model cut high-note tails. Sustained narrow peak protection helped. On one 496 Hz note, the last 200 ms lost about 0.1 dB of fundamental with Balanced versus 1.7 dB with Fast. Repeat on other pitches, especially near mains harmonics. Listen for buzz bursts, missing pick attacks and shortened sustain. Randomize labels and compare dry reference, noisy input and processed audio at matched gain with and without the same amp chain. Avoid normalizing each tail separately.

## Field test for 50 Hz and 60 Hz

1. Real 50 Hz pickup recordings remain a priority. Synthetic 50 Hz tests only check the pipeline. Capture continuous unprocessed mono DI with two seconds of muted strings at playing volume, isolated high and low notes, long decays, a riff and rests. Repeat with a different orientation. Avoid clipping.
2. Compare Auto, forced local frequency and the other frequency as a control. Relearn Live each time. Use the same noise-only segment in Studio. Check tracking and harmonics as well as broadband noise. Auto can misclassify odd-harmonic energy. Switching supplies may produce unrelated tones.
3. Log pickup, sample rate, buffer size, profile region, mains setting, CPU and dropouts at 64/128/256 samples. Reported plugin delay excludes device round trip. Validate physical monitoring separately.
4. Run python Source/interaction.py guitar.wav noise.wav fresh_folder with same-rate mono 44.1 or 48 kHz inputs. Compare each processed mixture against its matching clean target. Drives 0, 6 and 18 test linear summation and two tanh stages. Compare f(s+n) with f(s)+f(n) to expose interaction terms. Synthetic mixtures cannot establish pickup or preamp linearity. Test real captures at several input gains with unchanged downstream processing.

## Release checks

Run build.ps1 from the documented environment. Inspect both archives, test the extracted executable with a disposable WAV and check the Live JSFX in REAPER. Verify no personal identifiers, session files or credentials enter Git history or archives. Retain third-party notices and use a GitHub noreply author address.
