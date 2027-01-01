# Train your own models

Use the Python environment in the main README. Supply two directories of your own mono WAVs, signed PCM or float at 44.1 or 48 kHz. Each file must contain at least one second of non-silent audio. Keep data and checkpoints outside Git.

- **clean** contains dry guitar or bass DI. Include attacks, held notes, quiet releases and riffs.
- **noise** contains isolated continuous pickup interference. Record several orientations and different power sources. Keep strings muted and the instrument volume up.
- Reserve entire instruments, sessions and noise recordings for validation before training. Mixing the same noise into two guitars does not create independent noise tests.

~~~powershell
mkdir checkpoints
.\.venv\Scripts\python.exe Training/train_studio.py data/clean data/noise checkpoints/studio.npz
.\.venv\Scripts\python.exe Training/train_live.py data/clean data/noise checkpoints/live.npz
.\.venv\Scripts\python.exe Training/embed_live.py checkpoints/live.npz checkpoints/Balanced-test.jsfx
~~~

The scripts load the input folders into memory. Start small and use `--steps 3` for a smoke test. Studio defaults to 1,101 updates and Live to 2,201. Both scripts require a fresh output filename. Use the Studio checkpoint as ear2.npz in a separate copy of Source. The embedder writes a new Balanced JSFX with a 6–8–1 causal network. The experimental Fast model uses different analysis settings.

The trainers use synthetic mixtures of the supplied recordings, added periodic signals and drifting tones. Objectives include spectral reconstruction and a nonlinear tanh stage with extra weighting around 4 kHz. The clipping approximation is only a training proxy. The public scripts replace private dataset selection with directory arguments. The original training recordings are excluded, so expect different weights. Evaluate before replacing a shipped checkpoint.

