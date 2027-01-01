import os
for key in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']: os.environ[key]='2'
import numpy as np, warnings, pathlib, sys
from scipy import signal as sg, ndimage as nd, fft
from scipy.io import wavfile
warnings.filterwarnings('ignore',category=wavfile.WavFileWarning)
import argparse
r=44100
rng=np.random.default_rng(2027)
def read(f):
 rate,x=wavfile.read(f)
 if x.ndim!=1 or rate not in (44100,48000) or x.dtype.kind not in 'if':
  raise ValueError(f'Expected a 44.1/48 kHz mono PCM or float WAV: {f}')
 a=x.astype('f')
 if x.dtype.kind=='i': a/=2.**(x.dtype.itemsize*8-1)
 if len(a)<rate or not np.isfinite(a).all() or a.std()<1e-9:
  raise ValueError(f'Need one second or more of non-silent audio: {f}')
 return sg.resample_poly(a,147,160) if rate==48000 else a
N=2048; H=N//4; K=N//2+1
win=np.hanning(N+1)[:-1].astype('f')
def frames(x):
 return np.lib.stride_tricks.sliding_window_view(x,N)[::H]
def st(x):return fft.rfft(frames(x)*win)
def ist(z):
 t=fft.irfft(z)*win/1.5
 a=np.zeros((len(t)+3)*H,'f')
 for j in range(4): a[j*H:(j+len(t))*H]+=t[:,j*H:(j+1)*H].reshape(-1)
 return a
def avg(x,h,w):return nd.uniform_filter(x,(h,w),mode='nearest').clip(0)
def features(z,profile):
 p=abs(z)**2
 m=profile[None,:]+1e-15
 q=p/m
 def db(x):return np.log(x+1e-5).clip(-10,14)/5
 d=db(q)
 v=[d,db(m/avg(m,1,11))+0*d,db(m/m.mean())+0*d]
 for h,w in [(5,1),(15,1),(1,5),(5,5),(1,21),(9,15)]:
  v.extend([db(avg(q,h,w)),db(avg(p,h,w)/avg(m,1,w))])
 for j in [-2,-1,1,2]:
  v.extend([np.roll(d,j,0),np.roll(d,j,1)])
 for sl in [slice(0,55),slice(55,300),slice(300,None)]:
  v.append(db(q[:,sl].mean(1,keepdims=True))+0*d)
 v.append(np.sqrt(np.arange(K,dtype='f')/K)[None,:]+0*d)
 return np.stack(v,-1).reshape(-1,len(v))
def dsp(z,m):
 # Noise-normalized block shrinkage with short and long neighborhoods
 q=abs(z)**2/(m+1e-15)
 local=avg(q,5,3)
 sustained=avg(q,13,1)
 transient=avg(q,1,11)
 support=np.maximum(sustained,np.maximum(local,transient*.6))
 g=np.maximum(0,1-2.6/(support+1e-8))
 return z*g*np.maximum(0,1-1.35/(q+.01))
def predict(x,P):
 a=x
 cache=[]
 for w,b in zip(P[::2],P[1::2]):
  cache.append(a)
  a=a@w+b
  if w.shape[1]>1:a=np.maximum(.08*a,a)
 return 1/(1+np.exp(-a.clip(-25,25))),cache
def train():
 parser=argparse.ArgumentParser(description='Train on directories of clean DI and isolated interference.')
 parser.add_argument('clean',type=pathlib.Path)
 parser.add_argument('noise',type=pathlib.Path)
 parser.add_argument('output',type=pathlib.Path)
 parser.add_argument('--steps',type=int,default=1101)
 args=parser.parse_args()
 if args.steps<1 or args.output.suffix!='.npz' or args.output.exists():
  parser.error('Use positive steps and a new .npz output path.')
 guitars=[read(f) for f in sorted(args.clean.glob('*.wav'))]
 noises=[read(f) for f in sorted(args.noise.glob('*.wav'))]
 if not guitars or not noises:parser.error('Both folders need mono WAV files.')
 P=[]; T=20; length=(T+3)*H
 for it in range(args.steps):
  s=guitars[rng.integers(len(guitars))]
  off=rng.integers(len(s)-length)
  y=s[off:off+length].copy()
  y*=10**rng.uniform(-2,-1.4)/max(.005,y.std())
  if rng.random()<.2:y[:rng.integers(length)]=0
  n=rng.choice(len(noises))
  a=noises[n]
  a=np.roll(a,rng.integers(len(a))).copy()
  if rng.random()<.6:
   f=rng.choice([50,60])+rng.normal(0,.04)
   h=np.arange(1,98,2)
   t=np.arange(len(a))/r
   periodic=sg.resample(rng.normal(size=400),round(r/f))
   periodic=np.tile(periodic,len(a)//len(periodic)+1)[:len(a)]
   a+=a.std()*periodic*rng.uniform(.2,2)
  if rng.random()<.8:
   t=np.arange(len(a))/r
   buzz=np.zeros(len(a))
   for j in range(4):
    freq=rng.uniform(2200,7200)
    buzz+=np.sin(2*np.pi*freq*t+rng.uniform(.1,3)*np.sin(t*rng.uniform(2,40)))
   a+=a.std()*rng.uniform(.03,.5)*buzz
  a*=10**rng.uniform(-3.7,-2.45)/max(a.std(),1e-10)
  m=(abs(st(a))**2).mean(0)
  noise=a[:length]*10**rng.uniform(-.13,.14)
  z=st(y+noise); clean=st(y)
  x=features(z,m)
  if not P:
   for i,j in [(x.shape[1],32),(32,16),(16,1)]:
    P.extend([rng.normal(0,np.sqrt(1.5/i),(i,j)).astype('f'),np.zeros(j,'f')])
   M=[0]*len(P);V=M.copy()
  pred,cache=predict(x,P);g=pred.reshape(z.shape)
  # Complex spectral reconstruction with noise-dependent weighting
  err=z*g-clean
  # Extra weight on errors near the audible whine, penalize leakage in noise-dominated bins
  hz=np.arange(K,dtype='f')*r/N
  band=1+3*np.exp(-.5*((hz-4150)/1600)**2)
  weight=band/(abs(clean)**2+m[None,:]+1e-10)
  weight*=1+1.6*(abs(clean)**2<.4*m)
  grad=2*(z.conj()*err).real*weight/g.size
  # Differentiate through overlap-add and a clipping amp approximation
  drive=rng.uniform(60,240)
  out=np.tanh(drive*ist(z*g));target=np.tanh(drive*ist(clean))
  # Symmetric frequency weighting of nonlinear output error
  hz2=fft.rfftfreq(length,1/r)
  emphasis=1+4*np.exp(-.5*((hz2-4200)/1550)**2)
  da=fft.irfft(fft.rfft(out-target)*emphasis).astype('f')*(1-out*out)*drive/length
  grad+=4*(st(da).conj()*z).real*(2/N)/1.5
  dl=grad.reshape(-1,1)*pred*(1-pred)
  dl=np.clip(dl,-.005,.005)
  for j in [4,2,0]:
   v=cache[j//2];dx=dl@P[j].T
   for k,d in [(j,v.T@dl),(j+1,dl.sum(0))]:
    M[k]=.9*M[k]+.1*d;V[k]=.999*V[k]+.001*d*d
    P[k]-=(.002 if it<800 else .0006)*(M[k]/(1-.9**(it+1)))/(np.sqrt(V[k]/(1-.999**(it+1)))+1e-7)
   dl=dx*np.where(v>0,1.,.08).astype('f')
  if it%100==0:print(it,float(g.mean()),flush=True)
 with args.output.open('xb') as dest:np.savez(dest,*P)
if __name__=='__main__':train()
