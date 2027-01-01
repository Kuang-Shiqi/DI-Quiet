import sys,os,queue,threading,ctypes,traceback,json,re
from pathlib import Path
import tkinter as tk
from tkinter import filedialog,messagebox
from tkinterdnd2 import TkinterDnD,DND_FILES,COPY,REFUSE_DROP
os.environ.pop('SD_ENABLE_ASIO',None)
import engine as en
from engine import np

BG='#10151c';PANEL='#19212c';FG='#eff5f7';DIM='#9bafc0';ACC='#72edca';BLUE='#93baff';LINE='#293544';ORANGE='#ffbf7a'
def clock(sec):return f'{int(sec)//60:02}:{sec%60:05.2f}'
class Player:
 def __init__(self):
  self.stream=None;self.pos=0;self.data=None;self.volume=.32;self.loop=False;self.finish=0;self.start=0
 def stop(self):
  if self.stream is not None:
   self.stream.abort();self.stream.close();self.stream=None
 def callback(self,out,frames,time,status):
  out.fill(0);data=self.data;i=0
  while i<frames and self.pos<self.finish:
   n=min(self.finish-self.pos,frames-i)
   out[i:i+n,:]=(data[self.pos:self.pos+n]*self.volume)[:,None]
   self.pos+=n;i+=n
   if self.pos==self.finish and self.loop:self.pos=self.start
 def play(self,rate):
  import sounddevice as sd
  self.stream=sd.OutputStream(samplerate=rate,channels=2,dtype='float32',callback=self.callback,latency='low')
  self.stream.start()

class App:
 def __init__(self,w,job=None):
  self.w=w;self.job=job;self.sent=False
  w.tk.call('tk','scaling',1.34)
  w.title('DI Quiet   /   Studio 4');w.configure(bg=BG);w.geometry('990x704');w.minsize(900,675)
  self.player=Player();self.items=[];self.index=None;self.audio=[];self.busy=False;self.events=queue.Queue()
  self.rate=44100;self.span=None;self.drag=None;self.mode='Original';self.output=None;self.cancel=False
  self.mains=tk.StringVar(value='Auto');self.mix=tk.IntVar(value=95);self.keep=tk.IntVar(value=50)
  def frame(parent,side='top',fill='x',expand=False,**kw):
   f=tk.Frame(parent,bg=parent['bg']);f.pack(side=side,fill=fill,expand=expand,**kw);return f
  def text(parent,title,size=10,color=FG,bold=False,side='left',**kw):
   a=tk.Label(parent,text=title,font=('Segoe UI',size,'bold' if bold else 'normal'),bg=parent['bg'],fg=color,anchor='w')
   a.pack(side=side,**kw);return a
  def btn(parent,title,fn,hot=False,side='left',**kw):
   a=tk.Button(parent,text=title,command=fn,font=('Segoe UI',10,'bold'),bg=ACC if hot else LINE,fg=BG if hot else FG,
    padx=13,pady=7,relief='flat',bd=0,cursor='hand2',activebackground=BLUE,activeforeground=BG,disabledforeground='#657888')
   a.pack(side=side,padx=3,**kw);return a
  top=frame(w,padx=22,pady=13)
  text(top,'DI',21,ACC,True);text(top,'Quiet',21,FG,True)
  text(top,'   /   STUDIO   4',10,DIM,True)
  text(top,'REAPER   •   linked' if job else 'OFFLINE   /   MONO DI',9,ACC,True,'right')
  body=frame(w,fill='both',expand=True,padx=22)
  side=frame(body,'left','y',False,padx=(0,14));side.configure(bg=PANEL)
  text(side,'FILES',10,DIM,True,'top',anchor='w',padx=14,pady=(14,10))
  self.list=tk.Listbox(side,width=24,font=('Segoe UI',10),bg=PANEL,fg=FG,relief='flat',bd=0,highlightthickness=0,
    selectbackground='#285348',selectforeground=ACC,exportselection=False,activestyle='none')
  self.list.pack(fill='both',expand=True,padx=9);self.list.bind('<<ListboxSelect>>',self.pick)
  self.batch=btn(side,'Process queue',lambda:self.run(True),side='bottom',fill='x',pady=8)
  self.remove=btn(side,'Remove from list',self.discard,side='bottom',fill='x')
  self.addbutton=btn(side,'+   Add WAV files',self.browse,side='bottom',fill='x',pady=8)
  main=frame(body,'left','both',True)
  line=frame(main,pady=(0,9));self.title=text(line,'Drop guitar or bass WAVs',13,FG,True)
  self.info=text(line,'',9,DIM,False,'right')
  self.wave=tk.Canvas(main,height=164,bg='#0b1017',highlightthickness=1,highlightbackground=LINE,cursor='crosshair')
  self.wave.pack(fill='both',expand=True);self.wave.bind('<Configure>',lambda e:self.draw())
  self.wave.bind('<Button-1>',self.down);self.wave.bind('<B1-Motion>',self.motion);self.wave.bind('<ButtonRelease-1>',self.up)
  row=frame(main,pady=9)
  self.playbtn=btn(row,'Play',self.toggle);self.buttons={}
  for m in ('Original','Clean','Removed'):self.buttons[m]=btn(row,m,lambda m=m:self.switch(m))
  self.time=text(row,'00:00.00',10,DIM,False,'right')
  self.loop=tk.BooleanVar()
  tk.Checkbutton(row,text='Loop',variable=self.loop,bg=BG,fg=FG,selectcolor=LINE,activebackground=BG,activeforeground=ACC,command=self.setloop).pack(side='right')
  row=frame(main,pady=(0,9))
  self.auto=btn(row,'Find noise',self.find);self.listen=btn(row,'Hear profile',lambda:self.toggle(True))
  self.region=text(row,'Drag over pickup noise to set a profile',9,ACC,False,padx=6)
  panel=frame(main);panel.configure(bg=PANEL)
  row=frame(panel,padx=12,pady=(9,4));text(row,'Mains',10,DIM,True,padx=(0,8))
  self.radios=[]
  for v in ('Auto','50 Hz','60 Hz'):
   a=tk.Radiobutton(row,text=v,variable=self.mains,value=v,command=self.changed,indicatoron=False,font=('Segoe UI',10),
    bg=LINE,fg=FG,selectcolor='#245950',activebackground='#245950',activeforeground=FG,bd=0,padx=12,pady=4)
   a.pack(side='left',padx=2);self.radios.append(a)
  text(row,'Monitor',9,DIM,False,padx=(18,3))
  vol=tk.Scale(row,from_=0,to=100,orient='horizontal',length=110,showvalue=False,bg=PANEL,troughcolor=LINE,activebackground=ACC,bd=0,highlightthickness=0,command=lambda v:setattr(self.player,'volume',float(v)/100))
  vol.set(32);vol.pack(side='left')
  row=frame(panel,padx=12,pady=(2,10));self.scales=[]
  for name,var in [('Strength',self.mix),('Sustain',self.keep)]:
   text(row,name,10,DIM,True,padx=(4,6))
   a=tk.Scale(row,from_=0,to=100,variable=var,orient='horizontal',bg=PANEL,fg=FG,troughcolor=LINE,activebackground=ACC,highlightthickness=0,bd=0,showvalue=False)
   a.pack(side='left',expand=True,fill='x');self.scales.append(a)
   val=text(row,str(var.get()),10,FG,True,padx=6);val.config(width=3)
   var.trace_add('write',lambda *args,v=var,z=val:(z.config(text=str(v.get())),self.changed()))
  row=frame(main,pady=12)
  self.go=btn(row,'Process audio',self.run,True)
  self.folder=btn(row,'Show file',self.reveal)
  self.dragout=text(row,'   Drag cleaned WAV to DAW   ',10,DIM,True,'right',fill='x',expand=True,padx=(10,0))
  self.dragout.config(bg=PANEL,height=2,anchor='center');self.dragout.drag_source_register(1,DND_FILES)
  self.dragout.dnd_bind('<<DragInitCmd>>',self.export)
  self.apply=[]
  if job:
   row=frame(main,pady=(0,6))
   for opt,lab in [('take','Add as new take'),('track','Add as new track')]:
    self.apply.append(btn(row,lab,lambda v=opt:self.commit(v)))
  self.status=text(w,'Choose a WAV or drag files from Explorer. Originals stay untouched.',10,DIM,False,'bottom',fill='x',padx=22,pady=12)
  self.status.config(wraplength=840,justify='left')
  for z in [w,self.list,self.wave]:
   z.drop_target_register(DND_FILES);z.dnd_bind('<<Drop>>',self.drop)
  w.bind('<space>',lambda e:(self.toggle(),'break')[1]);w.protocol('WM_DELETE_WINDOW',self.close)
  self.sync();self.draw();w.after(50,self.tick)
 def setloop(self):self.player.loop=self.loop.get()
 def say(self,t,bad=False):self.status.config(text=t,fg=ORANGE if bad else DIM)
 def changed(self):
  if self.output:self.say('Settings changed. Process again to update the rendered file.')
 def sync(self):
  ready=bool(self.audio);clean=bool(self.output)
  def enable(b,ok):b.config(state='normal' if ok else 'disabled')
  for b in [self.auto,self.listen]:enable(b,ready and not self.busy)
  for b in [self.addbutton,self.remove,self.batch]:enable(b,not self.busy and not self.job)
  for b in self.radios+self.scales:enable(b,not self.busy)
  enable(self.go,self.busy or ready);self.go.config(text='Cancel queue' if self.busy else 'Process audio')
  enable(self.playbtn,ready);enable(self.folder,clean)
  for b in self.apply:enable(b,clean and not self.busy)
  for m,b in self.buttons.items():
   enable(b,clean or (ready and m=='Original'))
   b.config(bg='#245950' if self.mode==m else LINE,fg=ACC if self.mode==m else FG)
  self.dragout.config(fg=ACC if clean else DIM,cursor='hand2' if clean else 'arrow',bg='#183b36' if clean else PANEL)
 def export(self,event=None):
  if self.output and self.output.is_file():return (COPY,DND_FILES,(str(self.output),))
  return ((),(),())
 def reveal(self):
  import subprocess
  subprocess.Popen(['explorer.exe','/select,',str(self.output)])
 def browse(self):self.add(filedialog.askopenfilenames(filetypes=[('WAV audio','*.wav')]))
 def drop(self,e):
  if self.busy or self.job:return REFUSE_DROP
  self.add(self.w.tk.splitlist(e.data));return COPY
 def add(self,paths):
  pos=len(self.items)
  for x in paths:
   p=Path(x).resolve()
   if p.suffix.lower()=='.wav' and p.is_file() and not any(i['path']==p for i in self.items):
    self.items.append(dict(path=p,out=None,span=None,status='',error=False))
  if len(self.items)>pos:self.select(pos)
  elif paths:self.say('Choose a WAV that is not already listed.',True)
 def refresh(self):
  self.list.delete(0,'end')
  for i in self.items:
   self.list.insert('end',('!  ' if i['error'] else '✓  ' if i['out'] else '   ')+i['path'].name)
  if self.index is not None:self.list.selection_set(self.index);self.list.see(self.index)
 def pick(self,e):
  s=self.list.curselection()
  if s and not self.busy and s[0]!=self.index:self.select(s[0])
  elif self.busy:self.refresh()
 def discard(self):
  if self.index is None:return
  self.items.pop(self.index);self.select(min(self.index,len(self.items)-1) if self.items else None)
 def select(self,k):
  self.stop();self.index=k;self.output=None;self.audio=[];self.span=None;self.mode='Original';self.player.pos=0;self.player.data=None
  self.title.config(text='Drop guitar or bass WAVs');self.info.config(text='')
  if k is not None:
   item=self.items[k];p=item['path']
   try:
    rate,x=en.load(p);self.rate=rate;self.audio=[x]
    self.span=item['span'] or en.auto_span(x,rate);item['span']=self.span
    if item['out'] and item['out'].is_file():
     rr,y=en.load(item['out'])
     if rr==rate and len(y)==len(x):
      self.audio+=[y,x-y];self.output=item['out'];self.mode='Clean'
    self.player.data=self.audio[int(bool(self.output))]
    self.info.config(text=f'{rate/1000:g} kHz   /   {clock(len(x)/rate)}')
    self.say(item['status'] or ('Check the highlighted noise before processing.' if self.span else 'Drag over at least 0.25 s of muted strings.'),item['error'])
   except Exception as ex:item['error']=True;self.say(str(ex),True)
   self.title.config(text=p.name if len(p.name)<39 else p.name[:33]+'…wav')
  self.refresh();self.sync();self.draw()
 def switch(self,m):
  i=['Original','Clean','Removed'].index(m)
  if i<len(self.audio):
   self.player.data=self.audio[i];self.mode=m;self.sync();self.draw()
 def stop(self):
  self.player.stop();self.playbtn.config(text='Play')
 def toggle(self,profile=False):
  if not self.audio:return
  p=self.player
  if p.stream is not None:
   self.stop()
   if not profile:return
  if profile and not self.span:return
  if profile:self.switch('Original')
  p.start,p.finish=self.span if profile else (0,len(self.audio[0]))
  if profile or p.pos>=p.finish:p.pos=p.start
  try:p.play(self.rate);self.playbtn.config(text='Pause')
  except Exception as ex:self.stop();self.say('Preview unavailable. Check the Windows audio output. '+str(ex),True)
 def find(self):
  self.span=en.auto_span(self.audio[0],self.rate);self.items[self.index]['span']=self.span;self.draw();self.changed()
  if not self.span:self.say('No reliable pause. Drag over noise only.',True)
 def sample(self,e):return int(np.clip(e.x/max(1,self.wave.winfo_width()),0,1)*len(self.audio[0]))
 def down(self,e):
  if not self.audio:
   if not self.job and not self.busy:self.browse()
   return
  if not self.busy:self.drag=self.sample(e)
 def motion(self,e):
  if self.drag is not None:
   self.draw(tuple(sorted([self.drag,self.sample(e)])))
 def up(self,e):
  if self.drag is None:return
  a,b=sorted([self.drag,self.sample(e)]);self.drag=None
  if b-a<.04*self.rate:
   self.player.pos=a;self.player.start=0;self.player.finish=len(self.audio[0])
  elif b-a<.25*self.rate:self.say('Select at least 0.25 s of noise.',True)
  else:
   self.span=(a,min(b,a+self.rate));self.items[self.index]['span']=self.span
   self.say('Noise selection updated. Process again to apply it.')
  self.draw()
 def draw(self,span=None):
  z=self.wave;z.delete('all');w=z.winfo_width();h=z.winfo_height()
  if w<10:return
  if not self.audio:
   z.create_text(w/2,h/2-12,text='Drop WAV files here',fill=ACC,font=('Segoe UI',17,'bold'))
   z.create_text(w/2,h/2+22,text='Mono   /   44.1 to 96 kHz   /   Up to 10 minutes',fill=DIM,font=('Segoe UI',10))
   self.region.config(text='Drag across noise to set a profile');return
  x=self.player.data;n=len(x);span=span or self.span
  for i in range(9):
   a=i*w/8;z.create_line(a,0,a,h,fill='#202e3c')
   if i<8:z.create_text(a+5,h-11,anchor='w',text=f'{n/self.rate*i/8:.2f}',fill=DIM,font=('Segoe UI',8))
  if span:
   a,b=span;z.create_rectangle(w*a/n,0,w*b/n,h-22,fill='#343127',outline=ORANGE)
   self.region.config(text=f'Noise   {a/self.rate:.2f} – {b/self.rate:.2f} s')
  else:self.region.config(text='Select noise first')
  centre=(h-22)/2;step=max(1,n//w)
  idx=np.arange(0,n,step);lo=np.minimum.reduceat(x,idx);hi=np.maximum.reduceat(x,idx)
  scale=centre*.91/max(.00001,np.max(abs(self.audio[0])))
  for j,a,b in zip(idx*w/n,lo,hi):
   z.create_line(j,centre-a*scale+.5,j,centre-b*scale-.5,fill={'Original':BLUE,'Clean':ACC,'Removed':ORANGE}[self.mode])
  z.create_line(0,0,0,h-22,fill='white',tags='cursor')
 def run(self,allfiles=False):
  if self.busy:self.cancel=True;self.say('Stopping after the current file.');return
  if self.index is None:return
  self.stop();self.busy=True;self.cancel=False;self.sync()
  jobs=list(enumerate(self.items)) if allfiles else [(self.index,self.items[self.index])]
  opts=self.mains.get(),self.mix.get(),self.keep.get()
  def worker():
   for k,item in jobs:
    if self.cancel:break
    try:
     src=item['path'];rate,x=en.load(src);sp=item['span'] or en.auto_span(x,rate)
     def update(v):self.events.put(('progress',f'Processing {src.name}   /   {v:.0%}'))
     y,hz,lock,ratio=en.process(x,rate,sp,*opts,progress=update)
     dest=en.write(src,rate,y)
     info=('Spectral fallback' if lock<.35 else f'{hz} Hz   /   Hum tracking {lock:.0%}')+'   /   '+dest.name
     self.events.put(('result',k,dest,info,sp))
    except Exception as ex:self.events.put(('result',k,None,str(ex),None))
   self.events.put(('end',))
  threading.Thread(target=worker,daemon=True).start()
 def tick(self):
  p=self.player
  if self.audio:
   self.time.config(text=clock(p.pos/self.rate));a=self.wave.winfo_width()*p.pos/len(self.audio[0])
   self.wave.coords('cursor',a,0,a,self.wave.winfo_height()-22)
   if p.stream and p.pos>=p.finish:
    p.stream.stop();p.stream.close();p.stream=None;p.pos=0;self.playbtn.config(text='Play')
  while not self.events.empty():
   e=self.events.get()
   if e[0]=='progress':self.say(e[1])
   elif e[0]=='result':
    _,k,out,msg,sp=e;item=self.items[k];item.update(out=out,status=msg,error=out is None,span=sp or item['span']);self.refresh()
   else:
    self.busy=False;self.select(self.index)
    if any(i['error'] for i in self.items) and len(self.items)>1:self.say('Check items marked ! for errors.',True)
  self.w.after(50,self.tick)
 def commit(self,action):
  self.stop();self.send(action);self.close()
 def send(self,action):
  if self.job and not self.sent:
   dest=Path(os.environ['TEMP'])/('DIQuiet-'+self.job+'.txt')
   tmp=dest.with_suffix('.part')
   with tmp.open('x',encoding='utf8') as f:f.write(action+'\n'+(str(self.output) if action!='cancel' else ''))
   tmp.rename(dest)
   self.sent=True
 def close(self):
  if self.busy:self.cancel=True;self.say('Wait for this file to finish before closing.');return
  self.send('cancel');self.stop();self.w.destroy()

def smoke(app,src,report):
 # Hidden integration test. Exercise the actual queue, DSP and drag payload without opening an audio device.
 import sounddevice
 w=app.w
 w.update_idletasks()
 app.add([src])
 if not app.audio:raise RuntimeError(app.status.cget('text'))
 app.run()
 def verify():
  if app.busy:w.after(100,verify);return
  try:
   if not app.output:raise RuntimeError(app.status.cget('text'))
   app.switch('Removed');p=app.player;p.pos=0;p.start=0;p.finish=len(p.data)
   buf=np.empty((1024,2),'f');p.callback(buf,len(buf),None,None)
   assert np.isfinite(buf).all() and np.allclose(buf[:,0],app.audio[2][:1024]*p.volume)
   assert app.export()[2][0]==str(app.output)
   assert np.max(abs(app.audio[0]-app.audio[1]-app.audio[2]))<.000001
   Path(report).write_text(json.dumps(dict(output=str(app.output),status=app.status.cget('text'),frames=len(p.data),rate=app.rate,dnd=TkinterDnD.TkdndVersion)),encoding='utf8')
  except Exception:Path(report).write_text(traceback.format_exc())
  if app.job and app.output:app.commit('take')
  else:app.close()
 w.after(100,verify)

def main():
 import argparse
 q=argparse.ArgumentParser()
 q.add_argument('--job');q.add_argument('--test-report');q.add_argument('files',nargs='*')
 a=q.parse_args()
 if a.job and (not re.fullmatch('[0-9a-fA-F]{32}',a.job) or len(a.files)!=1):raise ValueError('Invalid REAPER request')
 if a.test_report and Path(a.test_report).exists():raise FileExistsError('Report exists')
 w=TkinterDnD.Tk()
 if a.test_report:w.withdraw()
 icon=Path(__file__).with_name('quiet.ico')
 if icon.exists():w.iconbitmap(str(icon))
 app=App(w,a.job)
 if a.test_report:smoke(app,a.files[0],a.test_report)
 elif a.files:app.add(a.files)
 w.mainloop()
if __name__=='__main__':
 try:main()
 except Exception:
  if '--test-report' in sys.argv:
   path=Path(sys.argv[sys.argv.index('--test-report')+1])
   if not path.exists():path.write_text(traceback.format_exc())
  else:ctypes.windll.user32.MessageBoxW(None,traceback.format_exc(),'DI Quiet Studio',16)
  raise
