"""Profundidad de cada punto con frente (X conocido), tres cuartos y perfil. Escribe fondo3.json: profundidad desde los ojos, hacia atras."""
import json,numpy as np
from scipy.optimize import least_squares
R="blender/retratos/"
J=json.load(open(R+"yun.json")); M=np.array(J["meta"])
t=np.load("yun-tres.npy")[:468,:2]; l=np.load("yun-lado.npy")[:468,:2]; par=np.array(json.load(open("pares.json")))
X,Z=M.T; cerca=X>-.003  # el lado izquierdo de ella (+x) es el que se ve
def esc(p,q):
    A=np.column_stack([p[q,1],np.ones(q.sum())]); a,b=np.linalg.lstsq(A,Z[q],rcond=None)[0]; return -a,b
# prof simetrica: uno por pareja
rep=np.minimum(np.arange(468),par); u,inv=np.unique(rep,return_inverse=True)
kt,_=esc(t,np.ones(468,bool)); kl,_=esc(l,cerca)
print("escala",kt,kl)
xt,xl=t[:,0]*kt,l[:,0]*kl
visto=np.ones(468,bool); 
ini=np.load("yun-frente.npy")[:468,2]*J and None if False else (l[:,0]-l[cerca,0].mean())*kl
Y0=np.zeros(len(u)); np.add.at(Y0,inv,np.where(cerca,ini,0)); c=np.bincount(inv,cerca); Y0/=np.maximum(c,1)
ojo=np.array([33,133,362,263])
def desh(v): return v[:len(u)][inv],v[len(u):]
def res(v):
    Y,g=desh(v); th,ph,ct,cl,st,sl,pt,pl=g
    a=st*(X*np.cos(th)*1+Y*np.sin(th))+ct+pt*Z-xt
    b=sl*(X*np.cos(ph)*1+Y*np.sin(ph))+cl+pl*Z-xl
    lejos=np.where(X<-.02,.35,1.0)
    return np.r_[a*lejos*1000,b[cerca]*1000,(Y[ojo].mean())*1000,(st-1)*300,(sl-1)*300,pt*20,pl*20]
v0=np.r_[Y0,np.radians(40),np.radians(88),xt.mean(),xl[cerca].mean(),1,1,0,0]
r=least_squares(res,v0,loss="soft_l1",f_scale=1.5); Y,g=desh(r.x)
print("giros",np.degrees(g[:2]).round(1),"esc",g[4:6].round(3),"incl",g[6:].round(3)); e=res(r.x); print("error mm 3/4",np.sqrt((e[:468]**2).mean()).round(2),"lado",np.sqrt((e[468:468+cerca.sum()]**2).mean()).round(2))
viejo={int(q[0]):q[1] for q in J["fondo"]}
for n,i in dict(nariz=1,entrecejo=168,nasion=6,ceja_fuera=300,ceja_medio=334,ojo_dentro=362,ojo_fuera=263,pomulo=330,pomulo2=280,pomulo3=352,cara=454,comisura=291,menton=152,mandibula=397,angulo=361,frente=10,sien=251,sien2=284).items(): print(n,"x",(X[i]*1000).round(1),"z",(Z[i]*1000).round(1),"fondo antes",round(viejo.get(i,np.nan)*1000,1),"ahora",(Y[i]*1000).round(1))
json.dump([[i,round(float(Y[i]),5)] for i in range(468)],open("fondo3.json","w"))
