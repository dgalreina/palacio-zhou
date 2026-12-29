import numpy as np, wave, sys
R=32000; rng=np.random.default_rng(7)
def modos(dur,lista):
    t=np.arange(int(R*dur))/R; y=np.zeros_like(t)
    for f,a,tau,cae in lista:
        fase=2*np.pi*np.cumsum(f*(1+cae*np.exp(-t/.05)))/R
        y+=a*np.exp(-t/tau)*np.sin(fase+rng.uniform(0,6))
    return t,y*np.minimum(1,t/.002)
def banda(x,a,b):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/R); X*=1/(1+(a/np.maximum(f,1))**4)/(1+(f/b)**4); return np.fft.irfft(X,len(x))
def tambor(fuerza):
    # Piel tensa sobre caja de madera: sus modos no son armónicos. Los de 170-420 Hz son los que saca el altavoz del móvil.
    f=78*(1+rng.normal(0,.004))
    t,y=modos(1.6,[(f,.5,.42,.10),(f*1.59,.6,.3,.07),(f*2.14,.75,.25,.05),(f*2.65,.6,.2,.04),(f*3.16,.45,.15,.03),(f*4.06,.28,.1,.02),(f*5.4,.1,.05,0)])
    golpe=banda(rng.normal(0,1,len(t))*np.exp(-t/.014),180,1500)
    return fuerza*(y+1.5*golpe)
def campana(fuerza):
    # Campana china, de boca de almendra: se apaga antes que una redonda y casi no ondula.
    f=196
    lista=[(f*.997,.5,1.5,0),(f,.6,1.7,0),(f*2.02,.75,1.15,0),(f*2.74,.42,.8,0),(f*3.81,.34,.55,0),(f*5.13,.2,.35,0),(f*6.7,.12,.2,0),(f*8.9,.07,.1,0)]
    t,y=modos(5.5,lista)
    return fuerza*(y+.5*banda(rng.normal(0,1,len(t))*np.exp(-t/.01),300,2500))
def poner(golpes,dur):
    y=np.zeros(int(R*dur))
    for c,g in golpes:
        i=int(c*R); n=min(len(g),len(y)-i); y[i:i+n]+=g[:n]
    return y
def lejos(y,b):
    # Al aire libre: rebotes en los muros y una cola corta y sorda.
    n=int(R*2.2); h=np.zeros(n); h[0]=1
    for ms,a in [(37,.3),(171,.24),(304,.17),(520,.1),(790,.06)]: h[int(R*ms/1000)]+=a
    t=np.arange(n)/R; h+=.018*rng.normal(0,1,n)*np.exp(-t/.4)*(t>.03)
    m=len(y)+n; z=np.fft.irfft(np.fft.rfft(y,m)*np.fft.rfft(h,m),m)[:len(y)]
    return banda(z,60,b)
def guardar(n,y):
    y=y/np.abs(y).max()*.89; k=int(R*.6); y[-k:]*=np.linspace(1,0,k)**2
    w=wave.open(n,'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes((y*32767).astype('<i2').tobytes()); w.close()
    X=np.abs(np.fft.rfft(y))**2; f=np.fft.rfftfreq(len(y),1/R)
    print(n,len(y)/R,'s; energía >150 Hz:',round(X[f>150].sum()/X.sum(),2),'rms',round(float(np.sqrt((y**2).mean())),3))
cs=[0,1.35,2.7,3.75,4.65,5.4,6.6]
guardar('tambor.wav',lejos(poner([(.05+c+rng.normal(0,.012),tambor(a)) for c,a in zip(cs,[.8,.86,.9,.8,.85,.9,1])],9.2),1700))
guardar('campana.wav',lejos(poner([(.05+c,campana(a)) for c,a in [(0,.9),(2.9,.95),(5.8,1)]],11.5),2600))
