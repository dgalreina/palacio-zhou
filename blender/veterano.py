"""La cara de Shen, un funcionario de unos 50 años: sus volúmenes, sus pliegues y su barba. La piel y las proporciones salen de
su retrato (retrato.py)."""

import numpy as np

import barba
import vestuario as v
from rostro import campana, suave

APERTURA = (0.0150, 0.0037, 0.0031, 0.0014)  # Ojos estrechos, de párpado pesado (ver rostro.APERTURA).
SEPARA = 0.0040


class Barba(barba.Joven):
    """Bigote poblado que cae por las comisuras, mosca bajo el labio y perilla en punta."""

    color = (0.021, 0.0165, 0.0145)
    cana = 0.10
    hondo = 0.012
    rugosidad = 0.85
    cuantos = (900, 1500)
    largo_bigote = (0.0062, 0.0098)
    largo_perilla = (0.016, 0.029)
    ancho_perilla = 0.0235
    junta = 0.30

    @staticmethod
    def guia(W):
        return (np.array([0.0006, 0.0060, 0.45 * W, 0.78 * W, W + 0.0008, W + 0.0020]),
                np.array([0.0108, 0.0114, 0.0104, 0.0082, 0.0028, -0.0038]),
                np.array([0.0036, 0.0045, 0.0047, 0.0042, 0.0032, 0.0018]))

    @staticmethod
    def menton(A, alto, labio):
        q = np.clip(alto / labio, 0, 1)
        ancho = np.interp(q, [0, 0.25, 0.45, 0.62, 1], [0.0205, 0.0205, 0.0165, 0.0090, 0.0070])
        barba_ = suave(ancho + 0.0030, ancho - 0.0050, A) * suave(labio - 0.0100, labio - 0.0140, alto) * (alto > -0.004)
        mosca = campana(A, 0.0052) * campana(alto - labio + 0.0088, 0.0022)
        return np.maximum(barba_, np.clip(1.3 * mosca, 0, 1))

    @staticmethod
    def acorta(x, alto):
        return (1 - 0.25 * min(abs(x) / 0.0220, 1)) * (1 - 0.72 * float(suave(0.002, 0.016, alto)))


# Volúmenes de la edad: (distancia al centro, altura, radios a lo ancho y a lo alto, cuánto sale o se hunde), en metros. La altura
# se mide desde el ojo (o), la nariz (n), la boca (b) o la barbilla (m).
VOLUMENES = (
    ("o", 0.050, -0.022, 0.017, 0.013, 0.0016),  # Pómulo.
    ("b", 0.048, 0.010, 0.012, 0.016, -0.0010),  # Mejilla hundida.
    ("m", 0.046, 0.018, 0.016, 0.016, 0.0020),  # Ángulo de la mandíbula.
    ("o", 0.033, -0.0145, 0.012, 0.0042, 0.0011),  # Bolsa del ojo.
    ("o", 0.031, -0.0215, 0.013, 0.0034, -0.0010),  # Y el surco que la cierra.
    ("m", 0.000, 0.006, 0.016, 0.012, 0.0022),  # Mentón.
    ("o", 0.068, 0.012, 0.010, 0.018, -0.0020),  # Sien.
    ("o", 0.034, 0.0080, 0.014, 0.0040, 0.0019),  # Párpado pesado.
)


def surco_nasal(A, Z, medidas):
    """Distancia con signo al pliegue que va de la aleta de la nariz a la comisura (positiva hacia la mejilla), y cuánto se nota."""
    arriba, abajo = medidas.nariz + 0.004, medidas.boca - 0.004
    q = np.clip((arriba - Z) / (arriba - abajo), 0, 1)
    x = 0.0180 + (medidas.semiboca + 0.0085 - 0.0180) * (0.35 * q + 0.65 * np.sin(q * np.pi / 2) ** 1.6)
    return A - x, suave(arriba + 0.004, arriba - 0.004, Z) * suave(abajo - 0.008, abajo + 0.006, Z)


def envejecer(cuerpo, medidas):
    """Cara ancha y huesuda, de mandíbula marcada, con los pliegues de los cuarenta y tantos."""
    en = {"o": medidas.ojo.z, "n": medidas.nariz, "b": medidas.boca, "m": medidas.barbilla}
    delante = medidas.fondo(0, medidas.nariz)
    for w in cuerpo.data.vertices:
        x, y, z = abs(w.co.x), w.co.y, w.co.z
        if x > 0.10 or not medidas.barbilla - 0.04 < z < medidas.ojo.z + 0.10 or y > delante + 0.115:
            continue
        pega = v.suave(delante + 0.115, delante + 0.080, y)
        sale = sum(s * float(campana(x - cx, rx) * campana(z - en[d] - cz, rz)) for d, cx, cz, rx, rz, s in VOLUMENES)
        lado, nota = surco_nasal(np.float64(x), np.float64(z), medidas)
        sale += 0.75 * float(nota) * (0.0017 * float(campana(lado - 0.0052, 0.0050)) - 0.0012 * float(campana(lado, 0.0022)))
        w.co += w.normal * sale * pega
