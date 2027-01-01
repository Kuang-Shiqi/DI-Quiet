from pathlib import Path
import sys, tempfile
sys.path.insert(0,str(Path(__file__).parent/'Source'))
import engine as e
import numpy as np

for sr,hz in [(44100,60),(48000,50)]:
    t=np.arange(2*sr)/sr
    n=sum(np.sin(2*np.pi*hz*k*t)*.001/k for k in range(1,30,2))
    x=(n+(t>1)*.05*np.sin(2*np.pi*247*t)).astype('f')
    assert e.auto_span(x,sr)
    out,detected,lock,ratio=e.process(x,sr,(0,sr))
    assert detected==hz and len(out)==len(x) and np.isfinite(out).all()
    assert np.std(out[:sr//2])<np.std(x[:sr//2])
    dry,*_=e.process(x,sr,(0,sr//2),strength=0)
    assert np.array_equal(x,dry)
    with tempfile.TemporaryDirectory() as temp:
        f=Path(temp)/'test.wav'
        a=e.write(f,sr,out)
        b=e.write(f,sr,out)
        assert a!=b and not f.exists()
        rate,data=e.load(a)
        assert rate==sr and np.array_equal(out,data)
    print(sr,hz,'OK')
