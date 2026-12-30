"""De los retratos y de la cabeza de serie, blender/retratos/yun.json. python datos.py [perfil.npy]"""
import sys,json,numpy as np
from PIL import Image
R="blender/retratos/"
D=.0605
OV=[10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109]
par=json.load(open("pares.json"))
f=np.load("yun-frente.npy")[:468,:2]; m=np.load("s-frente.npy")[:468,:2]; p=np.load("yun-lado.npy")
n=900; mm=np.stack([(m[:,0]-n/2)/n*.30,-(m[:,1]-n/2)/n*.30-.030],1)
L,Rr=(f[33]+f[133])/2,(f[362]+f[263])/2; e=Rr-L; d=np.hypot(*e); u=e/d; w=np.array([-u[1],u[0]]); c=(L+Rr)/2; k=D/d
t=np.stack([(f-c)@u*k,-(f-c)@w*k],1); s=t[par]*[-1,1]; sim=(t+s)/2; meta=sim+(t-sim)*.35
# el perfil: a que altura cae cada punto, con los del centro y los del lado que se ve
q=[i for i in range(468) if meta[i,0]>-.003 and meta[i,0]<.05]
A=np.column_stack([p[q,1],np.ones(len(q))]); (a,b),*_=np.linalg.lstsq(A,meta[q,1],rcond=None); r=A@[a,b]-meta[q,1]; bien=np.abs(r)<2*r.std(); (a,b),*_=np.linalg.lstsq(A[bien],meta[q,1][bien],rcond=None)
esc=-a; print("perfil m/px",esc,"cero",b,"desvio mm",r.std()*1000,"frente m/px",k)
OJOX=262+.00625/esc-14; print("OJOX",OJOX)
fondo=[[i,round(float((p[i,0]-OJOX)*esc),5),round(float(p[i,0]),1),round(float(p[i,1]),1)] for i in range(468) if meta[i,0]>-.003]
H=json.load(open("hondo.json")); fondo=[[q[0],H[q[0]],*q[2:]] for q in fondo]
# contorno
g=np.asarray(Image.open("yun-lado.png").convert("RGB")).astype(float); bg=np.array([g[y,5:90].mean(0) for y in range(1024)])
con=[]
for y in range(180,775,4):
    x=np.where(np.abs(g[y]-bg[y]).sum(-1)>45)[0]; x=x[x>95]; con.append((b-esc*y,(x[0]-OJOX)*esc))
np.save("contorno.npy",np.array(con)); print("contorno",[tuple(np.round(np.array(q)*1000,1)) for q in con[::12]])
P=[((495,420),(635,368)),((550,480),(677,430)),((465,583),(580,565)),((465,500),(565,490)),((535,520),(660,490)),((460,440),(590,400)),((395,810),(405,765)),((452,950),(455,960)),((682,690),(735,690)),((745,900),(800,860))]
V=[[340,330],[400,330],[440,400],[470,520],[520,560],[545,480],[580,400],[635,362],[685,420],[690,520],[690,600],[735,690],[760,800],[860,980],[460,985],[440,880],[400,765],[300,790],[215,770],[205,720],[255,650],[250,560],[300,470],[345,420]]
J={"malla":mm.round(5).tolist(),"meta":meta.round(5).tolist(),"foto":f.round(2).tolist(),"contorno":OV,
 "lado":{"malla":[[round((x-500)*3e-4+.075,5),round((500-y)*3e-4-.02,5)] for (x,y),_ in P],"foto":[list(map(float,z)) for _,z in P],"vale":V},
 "perfil":(json.load(open("perfil.json")) if len(sys.argv)>1 else [[.1,0],[-.2,0]]),"fondo":fondo}
json.dump(J,open(R+"yun.json","w"),separators=(",",":")); print("PERFIL_FOTO",(round(esc,7),(round(OJOX,1),round(b,4))))
for a_,b_ in (("frente","yun"),("lado","yun-lado")): Image.open(f"yun-{a_}.png").convert("RGB").save(R+b_+".webp",quality=92)
x=lambda q,i:(q[i]*1000).round(1).tolist()
for n_,i in dict(ojo=[362,263],sup=386,inf=374,boca=[13,291],nariz=1,menton=152,pom=454).items(): print(n_,"serie",x(mm,i),"meta",x(meta,i))
