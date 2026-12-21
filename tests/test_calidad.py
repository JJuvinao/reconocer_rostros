import numpy as np
from PIL import Image, ImageFilter

from organizador.mapeo.calidad import compute_sharpness, evaluar_calidad
from organizador.mapeo.imagen import ampliar_caja
from organizador.mapeo.puntos import dibujar_puntos


def test_recorte_negro_es_fallido():
    negro = np.zeros((64, 64, 3), dtype=np.uint8)
    assert evaluar_calidad(negro) == "oscuro"


def test_recorte_sobreexpuesto_es_fallido():
    blanco = np.full((64, 64, 3), 250, dtype=np.uint8)
    assert evaluar_calidad(blanco) == "sobreexpuesto"


def test_recorte_borroso():
    # Imagen gris uniforme / muy desenfocada tiene varianza del Laplaciano ~ 0
    base = Image.new("RGB", (96, 96), color=(120, 120, 120))
    borrosa = base.filter(ImageFilter.GaussianBlur(radius=4))
    assert evaluar_calidad(np.asarray(borrosa)) == "borroso"


def test_recorte_pequeno():
    rng = np.random.default_rng(1)
    pequeno = rng.integers(80, 180, size=(50, 50, 3), dtype=np.uint8)
    assert evaluar_calidad(pequeno) == "muy_pequeno"


def test_recorte_bueno_devuelve_none():
    rng = np.random.default_rng(2)
    bueno = rng.integers(80, 180, size=(96, 96, 3), dtype=np.uint8)
    assert evaluar_calidad(bueno) is None


def test_dibujar_puntos():
    rng = np.random.default_rng(3)
    recorte = rng.integers(60, 200, size=(96, 96, 3), dtype=np.uint8)
    img_puntos = dibujar_puntos(Image.fromarray(recorte), [(20.0, 30.0), (50.0, 30.0)])
    assert img_puntos.size == (96, 96)


def test_ampliar_caja_respeta_los_limites():
    caja = (5, 5, 100, 100)
    x, y, w, h = ampliar_caja(caja, (120, 120), margen=0.25)
    assert x >= 0 and y >= 0
    assert x + w <= 120 and y + h <= 120


def test_ampliar_caja_agrega_margen():
    caja = (100, 100, 80, 80)
    x, y, w, h = ampliar_caja(caja, (400, 400), margen=0.25)
    # 0.25 * 80 = 20 por cada lado -> x=80, y=80, w=120, h=120
    assert (x, y, w, h) == (80, 80, 120, 120)


def test_nitidez_igual_a_distinta_resolucion():
    # Crear la misma imagen a 640x640 y su versión reducida a 160x160
    base = np.zeros((640, 640), dtype=np.uint8)
    base[::32, :] = 200
    base[:, ::32] = 200
    img_640 = np.stack([base, base, base], axis=-1)
    img_160 = np.asarray(Image.fromarray(img_640).resize((160, 160), Image.BOX))

    s_160 = compute_sharpness(img_160[:, :, 0])
    s_640 = compute_sharpness(img_640[:, :, 0])
    razon = s_160 / s_640 if s_640 else 0.0
    assert 0.5 <= razon <= 2.0
    assert evaluar_calidad(img_160) == evaluar_calidad(img_640)
