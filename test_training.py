"""Small, deterministic training and embedding check without real recordings."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
import numpy as np
from scipy.io import wavfile

def run(name,*args):
    subprocess.run([sys.executable,'Training/'+name+'.py',*args],check=True)

with TemporaryDirectory() as temp:
    d=Path(temp)
    t=np.arange(48000)/48000
    for name,f in [('clean',220),('noise',60)]:
        (d/name).mkdir()
        wavfile.write(d/name/'test.wav',48000,(.03*np.sin(2*np.pi*f*t)).astype('f'))
    for model,size in [('studio',1441),('live',65)]:
        dest=d/(model+'.npz')
        run('train_'+model,d/'clean',d/'noise',dest,'--steps','3')
        with np.load(dest) as z:
            assert sum(x.size for x in z.values())==size
            assert all(np.isfinite(x).all() for x in z.values())
    run('embed_live',d/'live.npz',d/'test.jsfx')
    text=(d/'test.jsfx').read_text()
    assert text.count('function infer(')==1 and 'delayN=160' in text
    print('Studio, Live and embedding OK')
