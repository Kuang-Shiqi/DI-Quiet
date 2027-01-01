from pathlib import Path
import numpy as np
import argparse
cli=argparse.ArgumentParser(description="Embed a 6-8-1 Live network in a copy of the Balanced JSFX.")
cli.add_argument("weights",type=Path)
cli.add_argument("output",type=Path)
args=cli.parse_args()
p=(Path(__file__).resolve().parents[1]/"Live/DIQuietBalanced03.jsfx").read_text()
w,b,u,d=list(np.load(args.weights,allow_pickle=False).values())
if [v.shape for v in (w,b,u,d)]!=[(6,8),(8,),(8,1),(1,)] or not all(np.isfinite(v).all() for v in (w,b,u,d)):
 raise ValueError("Invalid Live model")
def num(x):return f'({float(x):.9f})'
nn='function infer(a,b,c,d,e,f) local(y,z) (\n y='+num(d[0])+';\n'
for j in range(8):
 nn+=' z='+num(b[j])+''.join('+'+num(w[i,j])+'*'+h for i,h in enumerate('abcdef'))+'; y+='+num(u[j,0])+'*max(z,.08*z);\n'
nn+=' 1/(1+exp(-max(-25,min(25,y))));\n);\n'

end=p.index('N=256;',p.index('function infer'))
with args.output.open('x') as f:f.write(p[:p.index('function infer')]+nn+p[end:])
