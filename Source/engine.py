import os
for key in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']: os.environ[key]='2'
import numpy as np, warnings, pathlib, sys
from scipy import signal as sg, ndimage as nd, fft
from scipy.io import wavfile
warnings.filterwarnings('ignore',category=wavfile.WavFileWarning)
r=44100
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
def predict(x,P):
 a=x
 cache=[]
 for w,b in zip(P[::2],P[1::2]):
  cache.append(a)
  a=a@w+b
  if w.shape[1]>1:a=np.maximum(.08*a,a)
 return 1/(1+np.exp(-a.clip(-25,25))),cache
def cancel(x,mains):
 k=dict(nperseg=4096,noverlap=3072)
 f,t,X=sg.stft(x,r,**k)
 h=np.arange(1,112,2);b=np.round(h*mains*4096/r).astype(int)
 ph=np.exp(2j*np.pi*h[:,None]*mains*t)
 v=X[b]*ph.conj()
 l=(t>.05)&(t<.95)
 w=np.median(abs(v[:,l]),axis=1)
 rot=np.exp(1j*np.outer(h,np.arange(-512,512)*np.pi/512))
 def match(z):
  q=v*z.conj()[:,None]
  a=(q/(abs(q)+1e-20))*np.minimum(1,(w[:,None]*1.7/(abs(v)+1e-20))**2)*np.minimum(1,w[:,None]/.00004)
  sc=(rot.conj().T@a).real
  idx=[]
  for i in range(len(t)):
   j=sc[:,i].argmax()
   # Reacquire after the prepended calibration segment or a sustained loss of phase.
   if idx and i!=int(np.searchsorted(t,1.05)):
    d=np.arange(-6,7);inds=(idx[-1]+d)%1024
    local=inds[(sc[inds,i]-.06*d*d).argmax()]
    if sc[local,i]>7 or sc[j,i]<14 or i%6: j=local
   idx.append(j)
  score=sc[idx,np.arange(len(t))]
  return np.unwrap(np.angle(rot[0,idx])),score
 theta,score=match(v[:,l][:,0])
 for _ in range(2):
  u=np.exp(1j*h[:,None]*theta)
  z=(v[:,l]*u[:,l].conj()).mean(1)
  theta,score=match(z);theta=nd.gaussian_filter1d(theta,2)
 # Suppress cancellation when measured harmonics no longer support the template
 confidence=nd.gaussian_filter1d(np.clip((nd.maximum_filter1d(nd.median_filter(score,5),11)-8)/9,0,1),1.2)
 d=(np.arange(4096)-2048)/r
 B=np.fft.fft(np.exp(2j*np.pi*h[:,None]*mains*d)*np.hanning(4097)[:-1])/2048
 Z=z/B[np.arange(len(h)),b]
 pred=B[:,:2049].T@(Z[:,None]*np.exp(1j*h[:,None]*theta)*ph)
 return sg.istft(X-.97*pred*confidence,r,**k)[1][:len(x)].astype('f'),np.interp(np.arange(len(x))/r,t,confidence).astype('f')
def sustain(a,mains,protection,short):
 x,c=(a,np.zeros_like(a)) if short else cancel(a,mains)
 m=np.maximum((abs(st(x[:r]))**2).mean(0),.035*(abs(st(a[:r]))**2).mean(0))
 z=st(np.pad(x,(N,N)))
 q=abs(z)**2/(m+1e-15)
 old=1-1/(1+.25*np.maximum(0,q/1.5-1)**2)
 mask=predict(features(z,m),WEIGHTS)[0].reshape(z.shape)
 freq=np.arange(K)*r/N
 band=np.exp(-.5*((freq-4400)/1950)**2)
 # Preserve brief strong attacks but suppress persistent low-level noise between harmonics.
 onset=np.clip((np.log1p(avg(q,1,21))-np.log1p(avg(q,9,21)))/2,0,1)
 g=old**.45*mask**(.55+.85*band*(1-onset))
 g+=np.clip((np.log1p(q)-2.0)/1.5,0,1)*(1.14-g).clip(0)*band
 evidence=nd.maximum_filter1d((q[:,:160]>25).mean(1),7)
 # Keep a narrow, sustained peak audible even after the wider attack fades.
 stable=nd.median_filter(nd.maximum_filter1d(q[:,3:160],3,axis=1),size=(9,1)).max(1)
 support=np.clip(np.log2(np.maximum(stable,1)/60)/2,0,1)
 gate=np.maximum(np.clip((evidence-.026)/.06,0,1),support)
 gate=nd.gaussian_filter1d(gate,1.3)[:,None]
 g*=gate+(1-gate)*max(0,protection-.5)*1.6
 wet=ist(z*g)[N:N+len(a)]
 # Use a conservative spectral path wherever harmonic tracking is weak.
 # Recompute from the raw mixture to avoid subtracting an uncertain template.
 if np.min(c)<.99:
  raw=st(np.pad(a,(N,N)))
  power=(abs(st(a[:r]))**2).mean(0)
  q=abs(raw)**2/(power+1e-15)
  mask=predict(features(raw,power),WEIGHTS)[0].reshape(raw.shape)
  gain=(1-1/(1+.25*np.maximum(0,q/1.5-1)**2))**.45*mask**(.55+.85*band*(1-onset))
  gain+=np.clip((np.log1p(q)-2)/1.5,0,1)*(1.14-gain).clip(0)*band
  floor=.035+.09*protection
  fallback=ist(raw*(floor+(1-floor)*gain))[N:N+len(a)]
  wet=wet*c+fallback*(1-c)
 return wet.astype('f'),c

def detect(a):
 p=abs(fft.rfft(a[:r]*np.hanning(r)))**2
 scores=[]
 for hz in (50,60):
  centers=np.arange(1,48,2)*hz
  scores.append(sum(np.max(p[centers[:,None]+np.arange(-2,3)],axis=1)))
 return (50,60)[int(np.argmax(scores))],max(scores)/(min(scores)+1e-24)

from pathlib import Path
import math
WEIGHTS=list(np.load(Path(__file__).with_name('ear2.npz')).values())

def load(src):
 if Path(src).stat().st_size>300_000_000: raise ValueError('File too large. Use a mono DI up to 10 minutes.')
 rate,x=wavfile.read(src)
 if x.ndim==2 and x.shape[1]==2 and np.array_equal(x[:,0],x[:,1]):x=x[:,0]
 if rate not in (44100,48000,88200,96000) or x.ndim!=1 or x.dtype.kind not in 'if':
  raise ValueError('Use mono PCM or float WAV at 44.1, 48, 88.2 or 96 kHz. Split stereo channels first.')
 if not rate<=len(x)<=600*rate:raise ValueError('Use a WAV between 1 second and 10 minutes.')
 a=x.astype('f')
 if x.dtype.kind=='i':a/=2.**(x.dtype.itemsize*8-1)
 if not np.all(np.isfinite(a)) or np.max(abs(a))>16:raise ValueError('Invalid or excessively hot WAV.')
 return rate,a

def auto_span(x,rate):
 # Score groups of 50 ms cells, excluding digital silence and very low pre-roll.
 h=rate//20
 cells=x[:len(x)//h*h].reshape(-1,h)
 level=20*np.log10(cells.std(1)+1e-12)
 width=min(20,len(level))
 valid=(level>-95)&(level<-36)
 for w in [width,12,6]:
  b=np.lib.stride_tricks.sliding_window_view(level,w)
  ok=np.lib.stride_tricks.sliding_window_view(valid,w).all(1)&(np.ptp(b,1)<10)
  if ok.any():
   score=b.mean(1)+2*b.std(1)
   i=int(np.argmin(np.where(ok,score,np.inf)))
   return i*h,(i+w)*h
 return None

def resamp(x,src,dst):
 if src==dst:return x
 g=math.gcd(src,dst)
 return sg.resample_poly(x,dst//g,src//g).astype('f')

def process(x,rate,span,mode='Auto',strength=95,protection=50,progress=lambda _:None):
 if span is None:raise ValueError('Select a noise-only section of at least 0.25 s. No reliable quiet section found.')
 lo,hi=span
 if not 0<=lo<hi<=len(x) or hi-lo<rate//4:raise ValueError('Select at least 0.25 s of pickup noise.')
 if x[lo:hi].std()<1e-8:raise ValueError('The selection is silent. Select real pickup noise.')
 if x[lo:hi].std()>.04:raise ValueError('Profile too loud. Choose a quieter noise-only region.')
 a=resamp(x,rate,r)
 profile=resamp(x[lo:min(hi,lo+rate)],rate,r)
 short=len(profile)<r-1
 profile=np.resize(profile,r)
 hz,ratio=detect(profile)
 if mode!='Auto':hz=int(str(mode)[:2])
 # Fixed memory for analysis. Only the centre of each overlapping block is used.
 y=np.empty_like(a);lock=0
 for i in range(0,len(a),8*r):
  end=min(len(a),i+8*r);start=max(0,i-r);stop=min(len(a),end+r)
  raw=a[start:stop]
  # For short selections use only the spectral path. Tiling changes hum phase.
  block=np.r_[profile,raw]
  result,c=sustain(block,hz,protection/100,short)
  sl=slice(r+i-start,r+end-start)
  y[i:end]=result[sl]
  lock+=c[sl].sum()
  if i:
   # Blend neighbouring predictions over 100 ms around the seam.
   n=min(r//10,end-i)
   blend=np.linspace(0,1,n,dtype='f')
   y[i:i+n]=last[:n]*(1-blend)+y[i:i+n]*blend
  last=result[r+end-start:r+end-start+r//10].copy()
  progress(end/len(a))
 clean=x-resamp(a-y,r,rate)[:len(x)]*(strength/100)
 if not np.isfinite(clean).all() or len(clean)!=len(x):raise RuntimeError('Audio validation failed.')
 return clean.astype('f'),hz,float(lock/len(a)),ratio

def write(src,rate,x,directory=None):
 src=Path(src);folder=Path(directory) if directory else src.parent
 for i in range(1000):
  dest=folder/(src.stem+' - DI Quiet'+(f' {i+1}' if i else '')+'.wav')
  try:fp=dest.open('xb')
  except FileExistsError:continue
  with fp:wavfile.write(fp,rate,x.astype('f'))
  return dest
 raise FileExistsError('Too many copies in this folder.')
