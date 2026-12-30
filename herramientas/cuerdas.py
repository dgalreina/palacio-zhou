"""El sonido de la cítara de Yun (public/sonidos/citara.mp3): 25 cuerdas seguidas, una cada 3 segundos.
  python herramientas/cuerdas.py guzheng.mp3 public/sonidos/citara.mp3

Salen de cuerdas de verdad: «LOVELY CHINESE GUZHENG PLUCKED», de Pufermufin (https://freesound.org/s/396868/, CC0), que al empezar prueba las
suyas una a una. Se afinan a nuestra escala y se llevan del metal a la seda. El usuario la eligió entre dos el 30-12-2026: ni la fabricada con
números, que sonaba a cítara europea, ni el guzheng tal cual. Hace falta ffmpeg."""
import subprocess
import sys

import numpy as np
from scipy.signal import butter, filtfilt, iirnotch, sosfilt, sosfiltfilt

R = 32000
CADA = 3.0  # Lo mismo en src/cuerda.ts.
EMPIEZA = 0.1
# Las que suenan solas y limpias: nota (MIDI), segundo en que empieza y cuánto dura antes de que entre otra.
SUELTAS = {38: (129.08, 4.8), 48: (96.23, 2.2), 50: (89.42, 2.6), 53: (80.88, 2.75), 55: (74.49, 2.3), 57: (59.20, 4.8), 60: (43.98, 2.55), 65: (29.96, 2.8), 72: (17.22, 1.72), 74: (11.95, 2.8)}
GRAVE, NOTAS = 73.42, (1, 9 / 8, 81 / 64, 3 / 2, 27 / 16)  # Las de src/cuerda.ts.
en_midi = lambda hz: 69 + 12 * np.log2(hz / 440)


def filtro(orden, corte, tipo, s):
    return sosfilt(butter(orden, corte, tipo, fs=R, output="sos"), s)


def afinacion(s, m):
    """Los hercios de verdad de una nota que ronda `m`."""
    f = 440 * 2 ** ((m - 69) / 12)
    a, largo = s[int(0.12 * R):int(0.12 * R) + 12000], R / f
    v = {k: (a[:-k] * a[k:]).sum() / np.sqrt((a[:-k] ** 2).sum() * (a[k:] ** 2).sum()) for k in range(int(largo * 0.95) - 1, int(largo * 1.05) + 3)}
    b = max(v, key=v.get)
    x, y, z = v.get(b - 1, 0), v[b], v.get(b + 1, 0)
    return R / (b + (x - z) / (2 * (x - 2 * y + z)))


def limpiar(s, f):
    """Quita lo que resonaba por detrás al grabarla, de otras cuerdas: en las agudas era un zumbido grave tan fuerte como la nota."""
    s = sosfiltfilt(butter(6, 0.82 * f, "high", fs=R, output="sos"), s)
    F = np.fft.rfftfreq(1 << 18, 1 / R)
    lejos = np.abs(F / f - np.round(F / f)) * f
    ajeno = (lejos > np.maximum(7, 0.02 * F)) & (F > 0.7 * f) & (F < 3000)
    for _ in range(14):
        w = s[int(0.35 * R):int(1.7 * R)]
        S = np.abs(np.fft.rfft(w * np.hanning(len(w)), 1 << 18))
        i = np.argmax(S * ajeno)
        if S[i] < 0.012 * S.max():
            break
        s = filtfilt(*iirnotch(F[i], F[i] / 9, fs=R), s)
    return s


def seda(s, hz):
    """La seda pierde el brillo enseguida, da menos metal en el golpe y se apaga antes; la caja ancha devuelve los medios graves."""
    t = np.arange(len(s)) / R
    claro, oscuro, golpe = filtro(1, min(9 * hz, 3800), "low", s), filtro(2, max(1.7 * hz, min(4 * hz, 1500)), "low", s), np.exp(-t / 0.16)
    y = (claro * golpe + oscuro * (1 - golpe)) * np.exp(-t / 1.5)
    y[:90] *= np.linspace(0, 1, 90) ** 0.7
    for f, estrecho, suma in ((165, 1.2, 0.5), (330, 1.4, 0.35)):
        y = y + suma * filtro(1, [f / 2 ** (0.5 / estrecho), f * 2 ** (0.5 / estrecho)], "band", y)
    roce = np.random.default_rng(int(hz)).normal(size=len(s))  # La yema, al soltarla.
    return y + 0.10 * filtro(1, [500, 2200], "band", roce) * np.exp(-t / 0.012)


crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-t", "140", "-ac", "1", "-ar", str(R), "-f", "f32le", "-"], capture_output=True, check=True).stdout
todo = np.frombuffer(crudo, np.float32).astype(np.float64)
cuerdas = {}
for m, (desde, dura) in SUELTAS.items():
    s = todo[int((desde - 0.05) * R):int((desde + dura) * R)].copy()
    s = s[max(0, np.argmax(np.abs(s) > 0.12 * np.abs(s).max()) - 60):]
    s = sosfiltfilt(butter(2, 45, "high", fs=R, output="sos"), s)
    suya = afinacion(s, m)
    s = limpiar(s, suya)
    cola = int(0.35 * R)
    s[-cola:] *= np.linspace(1, 0, cola) ** 2
    s[:40] *= np.linspace(0, 1, 40)
    cuerdas[m] = (s / np.sqrt((s[:R // 3] ** 2).mean()), suya)

tira = np.zeros(int((EMPIEZA + CADA * 25) * R))
for k in range(25):
    hz = GRAVE * 2 ** (k // 5) * NOTAS[k % 5]
    s, suya = cuerdas[min(cuerdas, key=lambda q: abs(q - en_midi(hz)))]
    sitio = np.arange(0, len(s) - 1, hz / suya)
    y = seda(np.interp(sitio, np.arange(len(s)), s), hz)[:int((CADA - 0.15) * R)]
    cola = min(len(y), int(0.25 * R))
    y[-cola:] *= np.linspace(1, 0, cola)
    a = int((EMPIEZA + k * CADA) * R)
    tira[a:a + len(y)] = y
tira *= 0.9 / np.abs(tira).max()
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(R), "-ac", "1", "-i", "-", "-q:a", "4", "-map_metadata", "-1", sys.argv[2]], input=tira.astype("<f4").tobytes(), check=True)
primero = np.abs(tira[:R])
print("ASOMA", int(np.argmax(primero > 0.2 * primero.max())), "(src/cuerda.ts)", "picos", [round(float(np.abs(tira[int((EMPIEZA + k * CADA) * R):][:R]).max()), 2) for k in range(25)])
