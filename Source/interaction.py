"""Compare additive and nonlinear contamination, using two local mono WAVs at the same rate."""
from pathlib import Path
import argparse
import numpy as np
from scipy.io import wavfile
def load(f):
 rate,a=wavfile.read(f)
 if a.ndim!=1 or rate not in (44100,48000) or a.dtype.kind not in "if":
  raise ValueError("Expected 44.1 or 48 kHz mono PCM or float WAV")
 return rate,a.astype(float)/(2**(a.dtype.itemsize*8-1) if a.dtype.kind=='i' else 1)
def rms(a):return np.sqrt(np.mean(a*a))
def save(path,r,a):
 with path.open('xb') as f:wavfile.write(f,r,a.astype('f'))
def main():
 p=argparse.ArgumentParser()
 p.add_argument('guitar');p.add_argument('noise');p.add_argument('folder',type=Path)
 args=p.parse_args()
 r,s=load(args.guitar);rr,n=load(args.noise)
 if r!=rr:raise ValueError('Sample rates must match')
 L=min(len(s)+2*r,len(n),r*30)
 if L<3*r:raise ValueError('Need at least 1 s guitar and 3 s noise')
 s=np.r_[np.zeros(2*r),s[:L-2*r]];n=n[:L]
 if min(rms(s),rms(n[:r]))<1e-8:raise ValueError('Silent input')
 s=s*(.12/np.max(abs(s)));n=n*(.002/rms(n[:r]))
 if max(abs(n))>.08:raise ValueError('Noise has strong peaks. Check the noise-only input.')
 args.folder.mkdir(exist_ok=False)
 for drive in (0,6,18):
  def f(x):return x if drive==0 else np.tanh(drive*x)/drive
  target=f(s);mix=f(s+n)
  interaction=mix-target-f(n)
  print(drive,'interaction RMS dBFS',round(20*np.log10(rms(interaction[2*r:])+1e-15),1))
  save(args.folder/f'd{drive}-target.wav',r,target)
  save(args.folder/f'd{drive}-mix.wav',r,mix)
if __name__=='__main__':main()
